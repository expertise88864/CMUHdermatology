# -*- coding: utf-8 -*-
"""[O22] 用 SQLite 取代 cache_clinic_counts.json 的大型 JSON 寫入。

優勢：
  - 增量寫入：只更新變動的醫師×日期 row，不必每次 74KB 全檔重寫
  - 原子性：SQLite 每次 commit 是原子的，不會半寫入損毀
  - 自動升級：開檔時若舊 .json 存在，一次性 import 後刪除

API（與原 _save_cache/load_cached_data 介面相容）：
  - load_clinic_counts() -> dict[doc_no, dict[date, list]]
  - save_clinic_counts(all_doctors_data, *, only_doctor_no=None)
"""
from __future__ import annotations

import glob
import json
import logging
import os
import sqlite3
import threading
import time
from collections.abc import Callable
from copy import deepcopy
from datetime import date, datetime
from typing import Any, Optional

from cmuh_common.atomic_io import atomic_write_json, safe_load_json, safe_load_json_ex
from cmuh_common.paths import get_settings_dir

DB_FILE_NAME = "clinic_counts.sqlite"
LEGACY_JSON_NAME = "cache_clinic_counts.json"

_db_lock = threading.RLock()
_initialized = False
# 【效能 2026-05-21】單例連線。原本每次 load/save/vacuum 都 sqlite3.connect()
# + 兩個 PRAGMA = ~15-25ms 開銷。改成 module 級單例（check_same_thread=False
# + _db_lock 序列化）後，每次呼叫省 ~15-25ms，高頻寫入時段累計可省 100ms+。
# WAL header 寫一次就持久（journal_mode 是 db file metadata），不必每次 set。
_conn_cached: Optional[sqlite3.Connection] = None


def _db_path() -> str:
    return os.path.join(get_settings_dir(), DB_FILE_NAME)


def _legacy_json_path() -> str:
    return os.path.join(get_settings_dir(), LEGACY_JSON_NAME)


def _get_conn() -> sqlite3.Connection:
    """取得共享連線（thread-safe — 呼叫端必須在 _db_lock 內）。

    PRAGMA WAL/synchronous 只在連線建立時 set 一次。SQLite 將 journal_mode 寫進
    db file header，所以即使 process 重啟，WAL 模式仍然啟用。"""
    global _conn_cached
    if _conn_cached is None:
        _conn_cached = sqlite3.connect(
            _db_path(), timeout=10.0, isolation_level=None,
            check_same_thread=False,
        )
        try:
            _conn_cached.execute("PRAGMA journal_mode=WAL;")
            _conn_cached.execute("PRAGMA synchronous=NORMAL;")
        except sqlite3.Error:
            logging.debug("SQLite PRAGMA 設定失敗", exc_info=True)
    return _conn_cached


def _close_cached_conn() -> None:
    """關閉快取連線（atexit / 測試用）。"""
    global _conn_cached
    if _conn_cached is not None:
        try:
            _conn_cached.close()
        except sqlite3.Error:
            pass
        _conn_cached = None


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS clinic_counts (
            doc_no    TEXT NOT NULL,
            date_iso  TEXT NOT NULL,
            payload   TEXT NOT NULL,
            updated_at REAL NOT NULL,
            PRIMARY KEY (doc_no, date_iso)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_doc ON clinic_counts(doc_no)
    """)


def _migrate_legacy_json_if_present(conn: sqlite3.Connection) -> bool:
    """若舊 cache_clinic_counts.json 存在，匯入後刪除。回傳是否有匯入。"""
    legacy = _legacy_json_path()
    if not os.path.isfile(legacy):
        return False
    raw = safe_load_json(legacy, default=None)
    if raw is None:
        logging.warning("[O22] 舊 JSON 損壞或讀取失敗，已由 safe_load_json 備份或略過")
        return False

    if not isinstance(raw, dict):
        ts = time.strftime("%Y%m%d_%H%M%S")
        try:
            os.replace(legacy, f"{legacy}.invalid-{ts}")
        except OSError:
            pass
        return False

    now = time.time()
    rows = []
    for doc_no, doc_data in raw.items():
        if not isinstance(doc_data, dict) or "error" in doc_data:
            continue
        for date_key, payload in doc_data.items():
            try:
                rows.append((str(doc_no), str(date_key),
                             json.dumps(payload, ensure_ascii=False, default=_json_default), now))
            except Exception:
                logging.debug("[O22] 跳過異常 row", exc_info=True)
                continue

    if rows:
        with conn:
            conn.executemany(
                "INSERT OR REPLACE INTO clinic_counts(doc_no, date_iso, payload, updated_at) VALUES (?, ?, ?, ?)",
                rows,
            )
        logging.info("[O22] 已從 cache_clinic_counts.json 匯入 %d 筆 → SQLite", len(rows))

    # 把舊 JSON 改名做備份（保留 7 天，cache_cleanup 之後會自動清掉）
    try:
        os.replace(legacy, legacy + ".migrated.bak")
    except OSError:
        try:
            os.remove(legacy)
        except OSError:
            pass
    return True


def _json_default(o: Any):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(f"Type {type(o)} not JSON serializable")


def _ensure_initialized() -> bool:
    global _initialized
    if _initialized:
        return True
    with _db_lock:
        if _initialized:
            return True
        try:
            conn = _get_conn()
            _ensure_schema(conn)
            _migrate_legacy_json_if_present(conn)
            _initialized = True
            return True
        except sqlite3.DatabaseError as e:
            # [stability] DB 檔損壞(斷電/磁碟壞軌/被外部程式截斷)時，原本每次啟動都
            # 在此 except 失敗 → clinic-counts 快取永久壞掉、永不恢復。改為：隔離損壞
            # 檔(連同 -wal/-shm sidecar)成 .corrupt-<ts>，重建一個空 DB，讓快取自我
            # 修復(僅丟失歷史樣本，會重新累積)。
            # ★[2026-07-27 review] 這裡是【唯一會毀掉整份歷史快取】的路徑，
            #   所以必須先用 _is_corruption_error 分流：'database is locked'/'busy'
            #   只是暫時鎖競爭(自我重啟時舊 process 還沒放手、設定目錄在
            #   網路碟/OneDrive 卡住…)，把它當損壞就會在一次偶發等逾時後
            #   把 30 天的門診人數全部隔離掉。暫時性 → 本次停用快取即可，
            #   下次啟動自然重試。★
            if not _is_corruption_error(e):
                logging.error(
                    "[O22] SQLite 初始化遇到暫時性鎖競爭(%s)：本次停用門診人數快取，"
                    "【不】隔離資料檔，下次啟動會自動重試", e, exc_info=True)
                _close_cached_conn()
                return False
            logging.error("[O22] SQLite 疑似損壞(%s)，隔離舊檔並重建空 DB", e,
                          exc_info=True)
            _close_cached_conn()
            try:
                ts = time.strftime("%Y%m%d_%H%M%S")
                base = _db_path()
                # ★[2026-07-27 外審 P3] 三種結局要分開記，而且主 DB 與 sidecar
                #   不可混為一談：改名=救援副本還在、直接刪除=救不回來、
                #   搬不走=資料原封不動。只有【主 DB】真的被移走時，
                #   「歷史快取丟失」才是事實。★
                renamed, deleted, stuck = [], [], []
                for suffix in ("", "-wal", "-shm"):
                    p = base + suffix
                    if not os.path.exists(p):
                        continue
                    label = suffix or "主DB"
                    try:
                        os.replace(p, f"{p}.corrupt-{ts}")
                        renamed.append(label)
                    except OSError:
                        try:
                            os.remove(p)
                            deleted.append(label)
                        except OSError:
                            stuck.append(label)
                            logging.debug("[O22] 移除損壞檔失敗 %s", p,
                                          exc_info=True)
                conn = _get_conn()
                _ensure_schema(conn)
                _initialized = True
                detail = "改名保留=%s、直接刪除=%s、搬不走=%s" % (
                    renamed or "無", deleted or "無", stuck or "無")
                if "主DB" in renamed:
                    logging.warning(
                        "[O22] 主 DB 已隔離為 .corrupt-%s 並重建空 clinic_counts DB"
                        "（歷史快取丟失，將重新累積；救援副本仍在磁碟上）；%s",
                        ts, detail)
                elif "主DB" in deleted:
                    logging.warning(
                        "[O22] 主 DB 改名失敗、已直接刪除並重建空 clinic_counts DB"
                        "（歷史快取丟失且【沒有】救援副本）；%s", detail)
                else:
                    # 主 DB 搬不走(Windows 上被開啟的檔案不能改名)＝原封不動，
                    # 不可謊報「已重建空 DB、歷史丟失」。
                    logging.warning(
                        "[O22] 主 DB 檔搬不走(可能仍被占用)，但本次已能正常開啟；"
                        "資料未動，繼續沿用；%s", detail)
                return True
            except Exception:
                logging.error("[O22] SQLite 損壞後重建失敗", exc_info=True)
                _close_cached_conn()
                return False
        except Exception:
            logging.error("[O22] SQLite 初始化失敗", exc_info=True)
            _close_cached_conn()
            return False


#: SQLite 自己說「這個檔的內容壞了」時用的訊息。★正面表列★ ——
#: 只有引擎親口確認 image 壞掉,才允許走那條會毀掉整份歷史快取的路。
_CORRUPTION_MARKERS = (
    "database disk image is malformed",   # SQLITE_CORRUPT
    "file is not a database",             # SQLITE_NOTADB
    "file is encrypted or is not a database",
    "malformed database schema",
    "database corruption",
)


def _is_corruption_error(exc: BaseException) -> bool:
    """這個例外是否★證明★ DB 檔的內容壞了(才可以隔離重建)。

    ★[外審第四輪 R4-P2-03] 原本是【反面表列】,範圍太寬★
    舊判準是「只要是 DatabaseError,訊息裡沒有 lock/busy 就算損壞」。
    但 `sqlite3.OperationalError` 還涵蓋一整類【設備/權限/我們自己的錯】:

        database or disk is full
        attempt to write a readonly database
        disk I/O error
        unable to open database file

    以及非 Operational 的 `ProgrammingError` / `IntegrityError`
    (那是★我們自己的 SQL 寫錯★)。它們全都會被判成「損壞」,
    然後走進唯一會毀資料的那條路:改名隔離 → 改名失敗就 `os.remove` 刪掉。
    也就是說,磁碟暫時出問題(或我們自己改壞一句 SQL)可以把一份★完全健康★、
    存著 30 天門診人數的 DB 直接刪除。
    ★「無法使用」不等於「內容已腐化」★ —— 與這個 repo 一貫的
    「unknown ≠ false」是同一條不變式。

    改成正面表列:引擎親口說 image 壞了才算數;其餘一律當「這次用不了」,
    由呼叫端停用本次快取、下次啟動自然重試(可逆、不毀資料)。
    ★誠實邊界★:訊息比對仍然是字串判斷,但這裡問的是 SQLite★自己★的
    錯誤字串(穩定的公開文案),不是別人的 UI 人話;而且判錯的方向是
    ★保守★的 —— 認不出來就不刪。
    """
    if not isinstance(exc, sqlite3.DatabaseError):
        return False
    msg = str(exc).lower()
    return any(m in msg for m in _CORRUPTION_MARKERS)


def _reset_for_corruption(where: str, exc: BaseException) -> None:
    """[stability r4] 執行期(非啟動時)偵測到 DB 損壞 → 關閉連線並清 _initialized，
    讓下一次呼叫重走 _ensure_initialized 的隔離+重建路徑。

    原本 _initialized 一旦 True 永久 latch，啟動後才損壞(磁碟壞軌/被外部截斷/WAL 損壞)
    時 save/load 的 except 只記 log、不復原 → 快取永久壞死直到 process 重啟。此函式把
    『執行期損壞』導回既有的『啟動期損壞』復原機制。"""
    global _initialized
    with _db_lock:
        logging.error("[O22] %s 偵測到 SQLite 疑似損壞(%s) → 關閉連線，下次呼叫將隔離重建",
                      where, exc)
        _close_cached_conn()
        _initialized = False


def _normalize_date_key(k) -> Optional[str]:
    """將 dict key 轉為 ISO 日期字串。"""
    if isinstance(k, (date, datetime)):
        return k.isoformat() if isinstance(k, date) and not isinstance(k, datetime) \
            else k.date().isoformat()
    if isinstance(k, str):
        # 嘗試解析（容忍非標準鍵）
        try:
            date.fromisoformat(k)
            return k
        except ValueError:
            return k  # 非日期 key 也存著
    return None


def load_clinic_counts(*, since_date: Optional[str] = None) -> dict:
    """載入 clinic counts。回傳 {doc_no: {date_iso: payload, ...}}。

    Args:
        since_date: ISO date string (YYYY-MM-DD)；只載 date_iso >= since_date 的 row。
                    None = 載全部。冷啟動建議傳今天的日期，省 100-300ms。
    """
    out: dict[str, dict[str, Any]] = {}
    _when.clear()
    _taken.clear()
    _recovered.clear()
    if not _ensure_initialized():
        return _with_late(out, since_date)
    try:
        with _db_lock:
            conn = _get_conn()
            if since_date:
                cur = conn.execute(
                    "SELECT doc_no, date_iso, payload, updated_at FROM clinic_counts WHERE date_iso >= ?",
                    (since_date,))
            else:
                cur = conn.execute("SELECT doc_no, date_iso, payload, updated_at FROM clinic_counts")
            for doc_no, date_iso, payload_str, updated_at in cur.fetchall():
                try:
                    payload = json.loads(payload_str)
                except Exception:
                    continue
                out.setdefault(doc_no, {})[date_iso] = payload
                _when[doc_no, date_iso] = updated_at
    except Exception as e:
        logging.error("[O22] load_clinic_counts 失敗", exc_info=True)
        if _is_corruption_error(e):
            _reset_for_corruption("load_clinic_counts", e)
    return _with_late(out, since_date)


def save_clinic_counts(all_doctors_data: dict,
                       *, only_doctor_no: Optional[str] = None) -> bool:
    """儲存 clinic counts。回傳 False 表示沒有寫進去。

    Args:
        all_doctors_data: {doc_no: {date_or_str: appointments}}
        only_doctor_no: 若指定，僅更新該醫師的所有日期 row（其他醫師原 row 保留）。
                        明確傳入空 dict 代表查詢成功但無門診，會清掉該醫師舊 row。
    """
    if not _ensure_initialized():
        return False
    if not isinstance(all_doctors_data, dict):
        return True
    now, when = time.time(), getattr(all_doctors_data, "when", {})
    rows = []
    selected_doctor_no = (
        str(only_doctor_no) if only_doctor_no is not None else None
    )
    selected_doctor_has_valid_data = False
    # ★[外審第四輪 R4-P3-03] 「寫不進去」不可以被讀成「確定沒有」★
    #   只要有任何一筆該寫的東西沒能變成 row(payload 序列化失敗、日期鍵
    #   解析不出來),這一次就★不是★一份完整的查詢結果 —— 拿它去
    #   DELETE 舊 row 等於用「我不知道」覆蓋掉「上次確實知道的」。
    selected_doctor_dropped = 0
    for doc_no, doc_data in all_doctors_data.items():
        normalized_doc_no = str(doc_no)
        if selected_doctor_no is not None and normalized_doc_no != selected_doctor_no:
            continue
        if not isinstance(doc_data, dict) or "error" in doc_data:
            continue
        if selected_doctor_no is not None:
            selected_doctor_has_valid_data = True
        for k, payload in doc_data.items():
            date_iso = _normalize_date_key(k)
            if date_iso is None:
                if selected_doctor_no is not None:
                    selected_doctor_dropped += 1
                continue
            try:
                payload_str = json.dumps(payload, ensure_ascii=False, default=_json_default)
            except Exception:
                logging.debug("[O22] 跳過無法序列化的 payload", exc_info=True)
                if selected_doctor_no is not None:
                    selected_doctor_dropped += 1
                continue
            rows.append((normalized_doc_no, str(date_iso), payload_str, when.get((normalized_doc_no, str(date_iso)), now)))

    # ★只有【確定完整】的結果才有資格整組取代★(R4-P3-03)
    #   `only_doctor_no` 的契約是「用這次的查詢結果整組換掉這位醫師的 row」,
    #   而 DELETE 是不可逆的。掉了任何一筆時退回★只 UPSERT 不 DELETE★:
    #   寫得進去的更新、寫不進去的那幾天沿用舊值。
    #   失效方向因此是「留著一列可能過期的快取」,而不是
    #   「把一位醫師的整段歷史清成空的」—— 前者看得出來,後者無聲。
    should_clear_selected_doctor = (
        selected_doctor_no is not None and selected_doctor_has_valid_data
        and not selected_doctor_dropped
    )
    if selected_doctor_dropped:
        logging.warning(
            "[O22] %s 這次有 %d 筆寫不進快取(序列化/日期鍵)→ ★不清舊 row★"
            "(避免把『寫不進去』記成『查到沒有』)",
            selected_doctor_no, selected_doctor_dropped)
    if not rows and not should_clear_selected_doctor:
        return True
    try:
        with _db_lock:
            conn = _get_conn()
            conn.execute("BEGIN")
            try:
                if should_clear_selected_doctor:
                    conn.execute(
                        "DELETE FROM clinic_counts WHERE doc_no = ?",
                        (selected_doctor_no,),
                    )
                # 全量寫入時不 DELETE 全部（保留歷史 row 以避免 race condition），用 UPSERT
                conn.executemany(
                    "INSERT OR REPLACE INTO clinic_counts(doc_no, date_iso, payload, updated_at) "
                    "VALUES (?, ?, ?, ?)",
                    rows,
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return True
    except Exception as e:
        logging.error("[O22] save_clinic_counts 失敗", exc_info=True)
        if _is_corruption_error(e):
            _reset_for_corruption("save_clinic_counts", e)
        return False


#: 還沒存進去的那一份（最多一份，最新的）；存成功才拿掉。
_waiting: list[dict] = []
_saving = False
_waiting_lock = threading.Lock()
#: 一次只有一個在存，舊的才不會蓋掉新的。
_one_at_a_time = threading.Lock()


def save_soon(all_doctors_data: dict, submit: Callable[[Callable[[], None]], Any]) -> None:
    """在背景存：資料庫被別的程式鎖住時最多要等 10 秒，畫面不能跟著停。

    `all_doctors_data` 要是一份快照。寫到一半又來新的，寫完接著寫最後那一份，不會排成一長串。"""
    global _saving
    with _waiting_lock:
        _waiting[:] = [all_doctors_data]
        if _saving:
            return
        _saving = True
    try:
        submit(_save_waiting).add_done_callback(_save_ended)
    except Exception:
        with _waiting_lock:
            _saving = False
        raise


def _save_ended(future: Any) -> None:
    """背景佇列滿了或要關程式了，這件工作根本沒做：下一次更新時要能再排。"""
    global _saving
    if future.cancelled() or future.exception() is not None:
        with _waiting_lock:
            _saving = False


def _save_waiting() -> None:
    """存到沒有更新的為止。存不進去就留著，下一次更新或關閉程式時再存。"""
    global _saving
    while True:
        with _one_at_a_time:
            with _waiting_lock:
                if not _waiting:
                    _saving = False
                    return
                data = _waiting[-1]
            try:
                done = save_clinic_counts(data) is not False
            except Exception:
                logging.exception("[O22] 背景儲存人數失敗")
                done = False
            with _waiting_lock:
                if _waiting and _waiting[-1] is data:           # 存的時候又來了新的，就接著存新的
                    if not done:
                        _saving = False
                        return
                    _waiting.clear()
                    _drop_late()


def finish_saving(patience: float = 2.0) -> bool:
    """關閉、重新開啟以前：最後那一份存完。資料庫被鎖住時最多等 `patience` 秒，不能讓程式關不掉。"""
    until = time.monotonic() + patience

    def run() -> None:
        _save_waiting()
        while _waiting and time.monotonic() < until:
            time.sleep(0.1)
            _save_waiting()
    worker = threading.Thread(target=run, name="save-counts-before-exit", daemon=True)
    worker.start()
    worker.join(patience)
    with _waiting_lock:
        data = _waiting[-1] if _waiting else None
        if data is None:
            return True
        # 握著鎖寫：那條執行緒剛好存完也要等這一份寫好，才會把它刪掉
        try:
            _leave_beside(data)
            logging.warning("[O22] 關閉前資料庫一直被鎖住，人數另外存一份，下次開啟接回來")
        except Exception:
            logging.warning("[O22] 關閉前人數沒有存完，下次開啟先顯示前一次的人數", exc_info=True)
    return False


#: 每位醫師每一天的人數是什麼時候查到的：從檔案讀到的照檔案，這次開啟以後查到的由 `fetched` 記。
_when: dict[tuple[str, str], float] = {}
#: 已經接回來的另存檔，和從裡面接回來的每一筆：都存好才刪
_taken: list[str] = []
_recovered: dict[tuple[str, str], Any] = {}


class Counts(dict):
    """要存的整份快照，連同當時每一筆是什麼時候查到的：沒有重新查的存了也不會看起來像剛查到的。"""

    def __init__(self, data: dict) -> None:
        super().__init__(data)
        self.when = dict(_when)
        for (doc, day), numbers in list(_recovered.items()):    # 重新查只查到別天時，接回來的這一天已經不在畫面上
            days = self.get(doc)
            if not isinstance(days, dict) or "error" in days:
                days = self[doc] = {}
            if day not in {_normalize_date_key(key) or str(key) for key in days}:
                days[day] = numbers


def fetched(doc_no: Any, days: dict) -> None:
    """剛剛從院方查到這位醫師這幾天的人數。和換上新人數、拍快照用同一把鎖。"""
    now = time.time()
    for day, numbers in days.items():
        key = str(doc_no), _normalize_date_key(day) or str(day)
        _when[key] = now
        if key in _recovered:
            _recovered[key] = deepcopy(numbers)


def _leave_beside(data: dict) -> None:
    """關閉時資料庫被鎖住：另外存一份，每次都用新的檔名，不蓋掉還沒讀到的。"""
    now, when = time.time(), getattr(data, "when", {})
    rows = {str(doc): {(key := _normalize_date_key(day) or str(day)): [when.get((str(doc), key), now), numbers] for day, numbers in days.items()}
            for doc, days in data.items() if isinstance(days, dict) and "error" not in days}
    atomic_write_json(f"{_db_path()}.late-{time.time_ns()}.json", rows, indent=None, default=_json_default)
    _drop_late()


def _with_late(rows: dict, since_date: Optional[str]) -> dict:
    """上次關閉時另外存的：查到的時間比資料庫裡的新才用。暫時讀不到的留著，下次開啟再看。"""
    for path in glob.glob(glob.escape(_db_path()) + ".late-*.json"):
        data, status = safe_load_json_ex(path, default=None)
        if status == "error":
            logging.warning("[O22] 上次另外存的人數暫時讀不到，下次開啟再看")
            continue
        for doc, days in data.items() if isinstance(data, dict) else ():
            for day, kept in days.items() if isinstance(days, dict) else ():
                if not isinstance(kept, list) or len(kept) != 2 or not isinstance(kept[0], (int, float)):
                    continue                    # 不是這個程式寫的樣子
                if kept[0] > _when.get((doc, day), 0) and (not since_date or day >= since_date):
                    _when[doc, day], rows.setdefault(doc, {})[day] = kept
                    _recovered[doc, day] = kept[1]
        if not since_date:
            _taken.append(path)
    return rows


def _drop_late() -> None:
    _recovered.clear()
    while _taken:
        path = _taken.pop()
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        except OSError:                         # 下次開啟會再看到，那時它比資料庫舊，不會用
            logging.debug("[O22] 另存的人數刪不掉", exc_info=True)


def vacuum_old_entries(*, older_than_days: int = 30) -> int:
    """清掉超過 N 天的 row（看更老的 date_iso）。回傳刪除筆數。"""
    if not _ensure_initialized():
        return 0
    cutoff = (datetime.now().date() - _date_offset(older_than_days)).isoformat()
    try:
        with _db_lock:
            conn = _get_conn()
            cur = conn.execute("DELETE FROM clinic_counts WHERE date_iso < ?", (cutoff,))
            return cur.rowcount or 0
    except Exception:
        logging.error("[O22] vacuum_old_entries 失敗", exc_info=True)
        return 0


def _date_offset(days: int):
    from datetime import timedelta
    return timedelta(days=days)


def get_size_bytes() -> int:
    p = _db_path()
    return os.path.getsize(p) if os.path.isfile(p) else 0
