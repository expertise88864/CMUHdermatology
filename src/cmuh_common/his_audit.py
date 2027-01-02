# -*- coding: utf-8 -*-
"""HIS 熱鍵的操作紀錄與改版偵測。

* 改版偵測（金絲雀）：找到 HIS 主視窗時比對標題上的版本。不同就寄信通知一次，
  不擋熱鍵、不跳視窗（使用者定案 2026-07-17），而且只由啟用守護程式的電腦寄；
* 選單編號：`_his_menu_id` 依版本查 `his_contract`；讀不到版本又有歧義時回 0，呼叫端不送指令；
* 操作紀錄：`_record_his_action` 只把紀錄放進佇列，寫檔在背景，絕不拖慢熱鍵。紀錄裡不得有病人識別資料；
* 健康檢查：紀錄檔不完整、寫入失敗或回讀不符時寄信給開發者。
"""
from __future__ import annotations

import ctypes
import logging
import os
import random
import re
import threading
import time
from ctypes import wintypes
from datetime import date, datetime, timedelta
from queue import Queue

from cmuh_common import his_contract as _HIS_CONTRACT
from cmuh_common.action_ledger import (
    LEDGER_FILENAME as _LEDGER_FILENAME,
    OUTCOME_MISMATCH as _LEDGER_MISMATCH,
    ActionLedger as _ActionLedger,
)
from cmuh_common.alert_dedupe import AlertDeduper as _AlertDeduper
from cmuh_common.alert_mail import _send_alert_email_via_smtp
from cmuh_common.atomic_io import (
    atomic_write_json as _atomic_write_json,
    safe_load_json_ex as _safe_load_json_ex,
)
from cmuh_common.audit_events import (
    render as _ev_render,
    to_field_payload as _ev_to_field_payload,
)
from cmuh_common.contract_canary import (
    ACTION_NOTIFY as _CANARY_ACTION_NOTIFY,
    ACTION_PROCEED as _CANARY_ACTION_PROCEED,
    BASELINE_FILENAME as _CANARY_BASELINE_FILENAME,
    POLICY_NOTIFY_ONLY as _CANARY_POLICY_NOTIFY_ONLY,
    ContractBaseline as _ContractBaseline,
    compare_fingerprint as _canary_compare,
    policy_action as _canary_policy_action,
)
from cmuh_common.his_text import _wm_gettext_timeout
from cmuh_common.his_window import get_window_text_with_timeout as _his_title_of
from cmuh_common.hotkey_state import check_stop, SubsystemInterrupted
from cmuh_common.paths import get_conf_path
from cmuh_common.patient_locator import (
    INDEX_FILENAME as _LOCATOR_INDEX_FILENAME,
    MAX_CONTROLS_TO_SCAN as _LOCATOR_MAX_CONTROLS,
    SCAN_PER_CONTROL_TIMEOUT_MS as _LOCATOR_CONTROL_TIMEOUT_MS,
    SCAN_TOTAL_BUDGET_SEC as _LOCATOR_SCAN_BUDGET_SEC,
    format_for_log as _format_patient_locator_safe,
    append_index as _append_locator_index,
    format_for_alert as _format_patient_locator,
    parse_banner as _parse_patient_banner,
)
from cmuh_common.settings_defaults import (
    developer_alert_recipients as _developer_alert_recipients_shared,
)
from cmuh_common.version import CURRENT_VERSION

# HIS 版本守門（偵測 + 警示）。選單 command id 是對特定版本硬編碼校正的，改版曾整批位移，
# 舊 id 會觸發到別的選單功能。主視窗 title 的版本與校正版本不同 → 記 WARNING。
# 刻意只警示、不硬停 F 鍵：版本字串誤判時會讓整組熱鍵失效。title 沒有可辨識版本 → 不動作。
# 值與校正沿革都在 cmuh_common.his_contract：下次改版只改那一支（CALIBRATED_VERSION、必要時 MENU_ID_*、
# CALIBRATION_HISTORY）。本處保留同名別名。
_HIS_CALIBRATED_VERSION = _HIS_CONTRACT.CALIBRATED_VERSION

_HIS_VERSION_RE = re.compile(r"[Vv]\.?\s*(\d{6,8})")
# [金絲雀 2026-07-17] 另抓含尾碼的完整版本(V.1150629.01 → 1150629.01)。主版本相同但尾碼
# 不同(.01→.02)也可能是改版;但尾碼比對【只在基線本身帶尾碼時】才生效(見 sample_his_current_fp)
# ,故隱性硬編碼基線(只有主版本、無尾碼)不會一開機就因尾碼把 F 鍵全擋死。
_HIS_VERSION_FULL_RE = re.compile(r"[Vv]\.?\s*(\d{6,8}(?:\.\d{1,3})*)")

# 契約金絲雀：HIS 寫入面
# 院方改版會讓 F 鍵打到別的選單功能 → 寫錯病歷，所以比對主視窗版本與基線（選單多 owner-draw，版本字串最可靠）。
# 偵測到改版怎麼辦，由下面這個單一宣告決定：NOTIFY_ONLY（使用者定案），只寄信、不擋寫入、不跳窗。
# 要改回擋寫入：把 _HIS_CANARY_POLICY 改成 POLICY_BLOCK_ON_DRIFT，並在 _sample_his_write_contract 對 ACTION_BLOCK
# 加擋下路徑，不要在別處偷接 gate。
_CANARY_HIS_SURFACE = "his_menu"
_HIS_CANARY_POLICY = _CANARY_POLICY_NOTIFY_ONLY

# 不再保留「最近裁決/現況指紋」的可變全域——安全關鍵路徑(寫入 gate、重新校正)
# 與設定頁顯示都【自足即時採樣】(用當下 hwnd 的 title 現算),徹底免除跨緒覆寫/清空競態。
_his_canary_warned = False      # 疑似改版警告只記一次 log(避免洗版),非競態敏感
# [金絲雀 2026-07-17 使用者定案] 改版時【不擋自動寫入、不跳窗】,只寄信通知一次(每個偵測到
# 的現況版本一次,避免洗版)。notified=寄信成功、終局去重;inflight=同版本寄送中(擋並發、
# 避免每次找視窗堆一條 60s 逾時背景緒);兩者共用同一 lock(去重跨緒安全)。
_his_drift_notified_versions: set = set()
_his_drift_inflight_versions: set = set()
_his_drift_notify_lock = threading.Lock()
# [GPT-5.6 P2-03] 改版通知去重【持久化】:notified 集合是記憶體,重啟(更新/watchdog/閒置
# 重啟很頻繁)就清空 → 同一改版版本會被重新通知。改成把「已成功通知」寫進 settings 檔,
# 重啟後載回,避免每次重啟都重寄。無收件人時每版本只記一次 log(免每次找視窗都堆一條緒)。
HIS_DRIFT_NOTIFIED_FILENAME = "his_drift_notified.json"
HIS_DRIFT_NOTIFIED_RETAIN_DAYS = 120     # 改版罕見,120 天足夠涵蓋一次改版週期,不會膨脹
_his_drift_no_recipient_logged: set = set()
_his_drift_persist_loaded = False
_his_drift_persist_lock = threading.Lock()   # 序列化持久化檔的讀-改-寫,不與 notify_lock 互卡
# 寄信成功但持久化失敗(磁碟被防毒/備份鎖住等)的版本 → 不重寄,但留待下次偵測
# 時補寫,直到真的落地。否則:記憶體已標記已通知(本 process 不再寄)、磁碟卻沒記 → 重啟後重寄。
_his_drift_persist_pending: set = set()
_his_drift_persist_retry_inflight: set = set()   # 補寫進行中(擋並發、避免每次找視窗堆一條緒)
# 找視窗時快照的 (HIS 完整版本, 金絲雀裁決),供稽核在【動作當下】O(1) 取用。
# 刻意是單一 tuple(整體換掉)→ 讀取端不會拿到撕裂的組合;這只餵稽核紀錄,不參與任何
# 安全決策(故與「gate 不得讀可變全域」的結論不衝突)。
_his_last_sample: tuple = ("", "")
_contract_baseline_singleton = None


def _contract_baseline() -> "_ContractBaseline":
    global _contract_baseline_singleton
    if _contract_baseline_singleton is None:
        _contract_baseline_singleton = _ContractBaseline(
            get_conf_path(_CANARY_BASELINE_FILENAME))
    return _contract_baseline_singleton


# ── 外部動作稽核帳本(ExternalActionGateway 第一片,2026-07-17)──
# 使用者定案「改版不擋只通知」後,預防性控制沒了 → 補償控制是【偵測性】紀錄:每次真的動到
# HIS 都留一筆(值、當下 HIS 版本、金絲雀裁決、回讀結果),事後查得出寫了什麼。帳本落在
# settings/(已 gitignore,不會進 public repo);【不得】寫入病人明文識別資料。
_action_ledger_singleton = None
_action_ledger_lock = threading.Lock()


def _action_ledger() -> "_ActionLedger":
    global _action_ledger_singleton
    with _action_ledger_lock:
        if _action_ledger_singleton is None:
            _action_ledger_singleton = _ActionLedger(
                get_conf_path(_LEDGER_FILENAME))
        return _action_ledger_singleton


# 稽核【絕不可阻塞熱鍵】。「不拋例外」不等於「不阻塞」:取 HIS title 會等到
# WIN_ENUM_TIMEOUT_SEC(3s)、寫檔/輪替/搶鎖也可能卡住,而 _record_his_action 被夾在「已送
# 出完成指令」與「開始輪詢 popup」之間 —— 檔案 IO 一卡就把做到一半的臨床自動化懸住。故:
# 熱鍵緒只做 O(1) 入列;取 title 與所有檔案 IO 都在背景寫入緒。佇列滿就【丟棄並回報】,
# 絕不等待(寧可少一筆稽核,也不可拖住 F 鍵)。
_LEDGER_QUEUE_MAX = 256
_ledger_queue: "Queue" = Queue(maxsize=_LEDGER_QUEUE_MAX)
_ledger_writer_started = False
_ledger_writer_lock = threading.Lock()
_ledger_dropped = 0            # 佇列滿被丟棄(未入列)
_ledger_write_failures = 0     # 已入列但 record() 落地失敗(磁碟拒寫/硬上限)
# 已落地、但 anchor 沒更新成功 → 這幾筆【無法證明
# 沒被截尾】。與 write_failures 分開計:那個是「沒寫進去」,這個是「寫進去了但
# 證不了完整」,混在一起會讓兩種問題都失焦。
# 兩個計數,不是一個:anchor 記的是【累計】末筆 seq/hash,所以
# 後來任何一次成功的 anchor 更新,就把先前那幾筆也一起證明了 —— 只留一個永不歸零
# 的計數,會讓一次短暫失敗之後【每一次】健康檢查都報「有紀錄無法證明完整」並持續
# 寄信,而那時鏈其實已經完整。故:
#   _ledger_unanchored       目前【尚未被任何 anchor 涵蓋】的筆數 → 成功即歸零
#   _ledger_anchor_incidents 本次執行發生過幾次(只增,供 log 判斷是否常態性失敗)
_ledger_unanchored = 0
_ledger_anchor_incidents = 0
# [GPT-5.6 P2-05] 交易關聯 ID:同一次 F 鍵按下(一個 subsystem run)產生的所有稽核紀錄
# 共用一組 correlation_id,事後才回答得出「這筆 UVB 寫回和哪次 51019、哪次 F11 完成是同一
# 個病人流程」。每次熱鍵在新 thread 跑(run_subsystem_in_thread.wrapper),故用 thread-local
# 天然逐次隔離;由 wrapper 設定、_record_his_action 讀取(兩者同在該熱鍵緒上)。
_his_correlation = threading.local()
# Per-process session nonce。correlation id 的 token 部分是
# self._subsystem_token,每次啟動都從 0 重數,而帳本 settings/action_ledger.jsonl
# 是跨重啟持久化的 —— 少了 nonce,今天這個 process 的 "F11#42" 會與明天重開後另
# 一位病人的 "F11#42" 在帳本裡撞成同一 id,事後分群把不相干的流程併在一起,正好
# 廢掉這個欄位存在的理由。加一組 process 唯一的前綴(啟動時戳+隨機尾碼,依審查建議;
# time/random 皆已 import,免加 uuid 相依)。兩次啟動要撞需同一秒 AND 同一 24-bit
# 隨機值 —— 對稽核分群而言可忽略。
_SESSION_NONCE = f"{int(time.time()):x}{random.randint(0, 0xFFFFFF):06x}"


def _current_correlation_id() -> str:
    return getattr(_his_correlation, "cid", "") or ""


# 稽核健康通知去重：同一問題摘要每個 process 只寄一次；mismatch 即時信以 (action, 日期) 去重。
# 「已寄」只在【寄成功後】才記：先記再寄的話，一次暫時性 SMTP 失敗就把該問題永久滅音。
# 用 AlertDeduper（inflight 擋並發，sent 才是終局去重），新增一種告警只要再開一個實例。
_AUDIT_HEALTH_ALERTS = _AlertDeduper("audit-health")
_MISMATCH_ALERTS = _AlertDeduper("audit-mismatch")


def audit_health_check(notify: bool = True) -> dict:
    """[GPT-5.6 批次三] 稽核健康檢查:驗證帳本完整性 + 彙整本次執行的遺失計數。

    讓稽核從「被動鑑識」變成「主動偵測」:verify 失敗/有遺失 → 寄信(同一問題寄成功後
    每個 process 只寄一次;寄失敗下次檢查重試)。供開機檢查、每日排程與設定頁按鈕共用。
    同步檔案 IO,【勿】在 UI/熱鍵緒直接呼叫(排程與按鈕都丟背景)。不拋。

    走 ActionLedger.health_check(持寫入鎖)而非模組級快照:與寫入/輪替並行
    時裸讀檔案會看到「新紀錄+舊 anchor」的暫態 → 誤報竄改、寄假警報。"""
    snap = _action_ledger().health_check(dropped=_ledger_dropped,
                                         write_failures=_ledger_write_failures)
    # anchor 失敗不影響 verify(鏈本身仍完好),但它代表「這幾筆無法證明
    # 沒被截尾」—— 必須出現在摘要裡,否則使用者只會看到一切正常。
    # 用 _ledger_unanchored(尚未被涵蓋的筆數)而非歷史次數:後來成功的 anchor
    # 已經把先前那幾筆一起證明了,不該永遠報警。
    if _ledger_unanchored:
        snap = dict(snap)
        snap["unanchored"] = _ledger_unanchored
        snap["ok"] = False
        # level 不可留在 "ok":`snap.get("level") or "warn"` 會把
        #   既有的 "ok" 原樣留下 → 設定頁顯示綠色 ✅ 卻是一次失敗的健康檢查。
        #   已是 "error" 就保留(比 warn 嚴重),其餘一律升到 "warn"。
        snap["level"] = "error" if snap.get("level") == "error" else "warn"
        snap["summary"] = (
            f"{snap.get('summary', '')}；另有 {_ledger_unanchored} 筆已寫入但"
            f"anchor 更新失敗(該幾筆無法證明未被截尾)").lstrip("；")
    try:
        if snap["ok"]:
            logging.info("[audit-health] %s", snap["summary"])
            return snap
        logging.warning("[audit-health][%s] %s", snap["level"], snap["summary"])
        if not notify:
            return snap
        # [2026-07-28 擴充性] inflight / 終局去重 / 失敗重試的樣板改用共用去重器,
        # 四條告警路徑不再各寫一份。語意不變:寄成功才終局去重,失敗或無收件人
        # → 下次檢查重試。
        def _send() -> bool:
            recipients = _developer_alert_recipients()
            if not recipients:
                return False
            level_tag = "帳本異常" if snap["level"] == "error" else "紀錄遺失"
            return bool(_send_alert_email_via_smtp(
                f"[皮膚科自動化] 稽核{level_tag}:{_machine_name_safe()}",
                f"外部動作稽核帳本健康檢查未通過。\n\n{snap['summary']}\n\n"
                f"層級:{snap['level']}(error=帳本無法證明完整/偵測性控制已失效;"
                f"warn=帳本完整但本次執行有動作沒被記到)\n"
                f"(同一問題此信只寄一次;詳見 log 與 settings/{_LEDGER_FILENAME})",
                recipients, category="system"))

        _AUDIT_HEALTH_ALERTS.send_once(snap["summary"], _send)
    except Exception:
        logging.debug("[audit-health] 通知失敗(不影響檢查結果)", exc_info=True)
    return snap


def _sample_patient_locator(main_hwnd: int = 0):
    """列舉 HIS 主視窗子控件，找出病人資訊橫幅並擷取【白名單】定位欄位。

    標題列只有版本號，診間、診號在上方獨立橫幅（2026-07-28 使用者：要查得出是哪一位有錯誤）。
    僅供稽核異常時定位；2026-10-01 使用者要求照光熱鍵不再辨識病人橫幅。列舉子視窗有成本，醫院電腦須量測。
    用內容過濾而非 class 名稱識別，改版時比較不會整組失效；只讀不寫，誤判頂多拿不到定位資訊。
    姓名/生日不會離開這個函式，`parse_banner` 只回白名單 dict。
    絕不拋、絕不阻塞（WM_GETTEXT 走既有的逾時版本）。
    """
    if not main_hwnd:
        return None
    children: list = []

    _EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @_EnumProc
    def _cb(child, _lparam):
        children.append(int(child))
        return len(children) < _LOCATOR_MAX_CONTROLS

    try:
        ctypes.windll.user32.EnumChildWindows(main_hwnd, _cb, 0)
    except Exception:
        logging.debug("[locator] EnumChildWindows 例外", exc_info=True)
        return None
    # 這裡跑在熱鍵緒,而 mismatch 的典型成因就是 HIS 沒回應。
    #   預設 2.5 秒 × 400 個控件 ≈ 1,000 秒,期間所有熱鍵全被鎖住。
    #   → 單控件逾時壓到 120ms、整體 2 秒 deadline、每圈檢查 F12。
    #   抓不到定位資訊只是「查不到是哪個病人」,鎖住熱鍵卻是診間停擺,孰輕孰重很清楚。
    _deadline = time.monotonic() + _LOCATOR_SCAN_BUDGET_SEC
    for hwnd in children:
        if time.monotonic() > _deadline:
            logging.info("[locator] 掃描超過 %.1fs 預算 → 放棄取定位資訊(不拖住熱鍵)",
                         _LOCATOR_SCAN_BUDGET_SEC)
            return None
        # [2026-08-02 補審第 2 次] F12 只中止【採樣】,不可往上拋
        #   check_stop() 丟 SubsystemInterrupted,而本函式是從 _record_his_action
        #   的 mismatch 分支呼叫的 —— 拋出去會被那裡的廣義 except 吞掉,
        #   結果整筆稽核紀錄、定位索引與告警信【全部消失】。那比不檢查 F12 更糟:
        #   醫師按取消,系統就把「剛剛寫錯了」這件事一起忘掉。
        try:
            check_stop()
        except SubsystemInterrupted:
            logging.info("[locator] F12 取消 → 中止取定位資訊(稽核紀錄照常寫入)")
            return None
        try:
            text = _wm_gettext_timeout(hwnd, timeout_ms=_LOCATOR_CONTROL_TIMEOUT_MS)
        except Exception:
            continue
        try:
            loc = _parse_patient_banner(text)
        except Exception:
            logging.debug("[locator] 橫幅解析例外", exc_info=True)
            continue
        if loc:
            return loc
    logging.info("[locator] 掃過 %d 個控件仍找不到病人資訊橫幅"
                 "(院方改版或當下沒開病歷?)", len(children))
    return None


def _machine_name_safe() -> str:
    try:
        return str(os.environ.get("COMPUTERNAME") or "本機")
    except Exception:
        return "本機"


def _notify_audit_mismatch(action: str, detail: str, locator=None,
                           ts: str = "", expected: str = "") -> None:
    """回讀 mismatch 的即時通知：自動化寫的值與 HIS 讀回的不一致，正是「改版寫錯病歷」的第一時間訊號。
    醫師端已有警告視窗，這封信給維護者。同功能同日去重；背景 daemon 緒寄，不卡帳本寫入緒。

    locator = 病人定位資訊（白名單擷取）。索引檔的寫入在去重【之前】：去重擋掉的是信，不是紀錄，
    否則同一天第二個出問題的病人查不到。索引與稽核帳本分開，帳本仍不存病人明文識別。
    """
    _loc_text = _format_patient_locator(locator)
    try:
        _append_locator_index(
            get_conf_path(_LOCATOR_INDEX_FILENAME),
            ts=ts or datetime.now().isoformat(timespec="seconds"),
            action=str(action), detail=str(detail), locator=locator)
    except Exception:
        logging.debug("[locator] 索引寫入失敗(不影響告警)", exc_info=True)
    # 一般 log 不可寫病歷號
    #   automation_ui.log 是容量輪替(5MB×3)、沒有 30 天期限,而且常被整包交給
    #   開發者除錯 —— 本檔第 ~3996 行早就明訂病歷號不得寫進這個 log。
    #   這裡只留診間/診號(定位夠用),病歷號留在有明確保存期限的定位索引與告警信。
    logging.warning("[audit] 回讀不符:%s | 預期 %s | %s | 病人定位:%s"
                    "(完整定位含病歷號請查 settings/%s)",
                    action, expected or "(未提供)", detail,
                    _format_patient_locator_safe(locator), _LOCATOR_INDEX_FILENAME)

    key = f"{action}|{date.today().isoformat()}"
    # 先佔 inflight —— 必須在 spawn【之前】同步佔,否則兩次呼叫之間會各堆
    # 一條 60 秒逾時的寄信緒。寄成功才終局去重:寄失敗要能在下一次 mismatch 時重試,
    # 不可一次 SMTP 故障就把該功能整天滅音。這套語意改由共用去重器保證。
    if not _MISMATCH_ALERTS.claim(key):
        return

    def _bg():
        sent_ok = False
        try:
            recipients = _developer_alert_recipients()
            if recipients:
                sent_ok = bool(_send_alert_email_via_smtp(
                    f"[皮膚科自動化] 回讀不符:{action}",
                    f"自動化寫入後回讀驗證不一致(該次寫入已依既有流程中止/警告醫師)。\n\n"
                    f"功能:{action}\n"
                    # 原本只印回讀值,看不出「本來要寫什麼」——
                    # 少了預期值就分不出是「寫錯」還是「讀錯/根本沒寫進去」。
                    f"預期寫入:{expected or '(未提供)'}\n"
                    f"實際回讀:{detail}\n"
                    f"病人定位:{_loc_text}\n"
                    f"時間:{ts or '(未提供)'}\n電腦:{_machine_name_safe()}\n\n"
                    f"這通常代表 HIS 改版/欄位位移 —— 請核對後到「設定」的「系統檢查」按「新版沒問題」。\n"
                    f"(同一功能同一天只寄一次;但【每一筆】都會記進 "
                    f"settings/{_LOCATOR_INDEX_FILENAME},同一天後續的病人請查該檔。)",
                    recipients))
        except Exception:
            logging.debug("[audit-health] mismatch 通知寄信失敗", exc_info=True)
        finally:
            _MISMATCH_ALERTS.release(key, sent_ok)

    try:
        threading.Thread(target=_bg, daemon=True, name="audit-mismatch-mail").start()
    except Exception:
        _MISMATCH_ALERTS.release(key, False)   # 緒沒起來 → 歸還,下次還能重試
        logging.debug("[audit-health] mismatch 通知緒啟動失敗", exc_info=True)


def _ledger_writer_loop(q=None) -> None:
    """背景寫入緒:只做落檔(鎖/輪替/寫檔)。這裡阻塞不影響臨床流程。
    版本/裁決已在入列時就快照好,這裡不再做任何 Win32 採樣。

    q:綁定的佇列(啟動時決定,不每圈重讀全域 —— 否則測試/重設全域時,舊的寫入緒會跑去
    消費新的佇列)。收到 None 哨兵即收工。"""
    q = q if q is not None else _ledger_queue
    while True:
        try:
            item = q.get()
        except Exception:
            logging.debug("[ledger] 取佇列失敗", exc_info=True)
            continue
        try:
            if item is None:            # 哨兵 → 收工
                return
            # 項目多了第 5 個欄位(病人定位資訊,不進帳本)。
            # 容忍 4 元素的舊格式:關機排空時佇列裡可能還有改版前入列的項目。
            if len(item) >= 5:
                surface, action, fields, ts, locator = item[:5]
            else:
                surface, action, fields, ts = item
                locator = None
            # [GPT-5.6 第三輪] record() 回 False = 這筆稽核【沒有落地】(磁碟拒寫/硬上限)。
            # 原本丟棄回傳值 → 關機 flush 看 task_done 以為都寫完了、遺失無人知。至少要
            # 計數 + warning(完整的 audit health 面板待後續批次)。
            _res = _action_ledger().record(surface, action, ts=ts, **fields)
            if not _res:
                global _ledger_write_failures
                _ledger_write_failures += 1
                logging.warning("[ledger] 稽核寫入失敗(未落地,累計 %d 筆):%s %s",
                                _ledger_write_failures, surface, action)
            else:
                # getattr 預設 True:測試會把 record 換成回 bool 的 stub;
                # 「不知道 anchor 狀態」不該被算成一筆 anchor 失敗(假警報)。
                global _ledger_unanchored, _ledger_anchor_incidents
                if getattr(_res, "anchor_written", True):
                    _ledger_unanchored = 0       # 這次的 anchor 把先前那幾筆也涵蓋了
                else:
                    _ledger_unanchored += 1
                    _ledger_anchor_incidents += 1
                    logging.warning(
                        "[ledger] 稽核已寫入但 anchor 更新失敗(目前 %d 筆無法證明"
                        "完整;本次執行累計發生 %d 次):%s %s",
                        _ledger_unanchored, _ledger_anchor_incidents,
                        surface, action)
            # [批次三] 回讀不符 → 即時通知維護者(醫師端警告視窗在呼叫點既有;這封信
            # 讓改版寫錯不用等人翻帳本才發現)。async 寄,不卡本寫入緒。
            if str(fields.get("outcome", "")) == _LEDGER_MISMATCH:
                # 告警信/log/定位索引必須走【和帳本同一個】正規化：先過 `to_field_payload()` 再 `render()`。
                # 直接 `str()` 的話，誤傳的採樣原文在帳本會記成 violation（內容不落地），卻從這三個出口漏出去。
                _notify_audit_mismatch(
                    action,
                    _ev_render(_ev_to_field_payload(
                        "detail", fields.get("detail", ""))),
                    locator=locator, ts=ts,
                    expected=_ev_render(_ev_to_field_payload(
                        "value", fields.get("value", ""))))
        except Exception:
            logging.debug("[ledger] 背景寫入失敗(不影響操作)", exc_info=True)
        finally:
            try:
                q.task_done()
            except Exception:
                pass


def _ensure_ledger_writer() -> None:
    global _ledger_writer_started
    if _ledger_writer_started:
        return
    with _ledger_writer_lock:
        if _ledger_writer_started:
            return
        threading.Thread(target=_ledger_writer_loop, args=(_ledger_queue,),
                         daemon=True, name="action-ledger-writer").start()
        _ledger_writer_started = True


# 關閉前排空稽核佇列的上限(秒)。夠久到寫完少量積壓,又不會讓使用者點 X 後枯等。
_LEDGER_FLUSH_TIMEOUT_SEC = 2.0
_ledger_shutting_down = False


def _flush_ledger_before_exit(timeout: float = _LEDGER_FLUSH_TIMEOUT_SEC) -> bool:
    """os._exit(0) 前把佇列中的稽核紀錄盡量寫完(daemon 緒會被直接砍掉)。

    【必須等到 task_done】而不是 queue.empty():最後一筆被取走的瞬間佇列就空了,但
    ActionLedger.record() 可能還在寫 —— 那時 os._exit 會把寫到一半的動作砍掉。故等
    unfinished_tasks 歸零(= 真的寫完),並停止收新項目。有硬逾時,絕不拖延關閉。"""
    global _ledger_shutting_down
    try:
        _ledger_shutting_down = True          # 不再收新的稽核項目
        if not _ledger_writer_started:
            return _ledger_queue.unfinished_tasks == 0
        deadline = time.time() + max(0.0, float(timeout))
        with _ledger_queue.all_tasks_done:
            while _ledger_queue.unfinished_tasks:
                remaining = deadline - time.time()
                if remaining <= 0:
                    logging.warning("[ledger] 關閉前排空逾時,尚有 %d 筆稽核未寫入",
                                    _ledger_queue.unfinished_tasks)
                    return False
                _ledger_queue.all_tasks_done.wait(remaining)
        return True
    except Exception:
        logging.debug("[ledger] 關閉前排空失敗(忽略)", exc_info=True)
        return False


def _record_his_action(surface: str, action: str, main_hwnd: int = 0,
                       **fields) -> None:
    """記一筆 HIS 外部動作（非同步）。補上【動作當下】的 HIS 版本與金絲雀裁決。

    絕不阻塞、絕不拋：熱鍵緒只做 O(1)（讀快照 + 入列），寫檔在背景緒。
    版本/裁決取自 _his_last_sample，不在此採樣：不會等 3s，也不會在佇列積壓時記到 HIS 重啟後的新版本。
    main_hwnd 僅為呼叫端相容保留。
    【不得傳入 PII】：value/detail 只放醫令代碼/劑量/療程數；病歷號、姓名、卡號，以及採樣到的 HIS 欄位原文
    （可能誤抓到識別資料）一律不得傳入。
    """
    global _ledger_dropped
    try:
        if _ledger_shutting_down:
            # 關閉排空中 → 不再收新項目(否則排空永遠追不上、拖延關閉)
            return
        if "his_version" not in fields or "canary" not in fields:
            ver, canary = _his_last_sample          # 單次 tuple 讀取,不會撕裂
            fields.setdefault("his_version", ver)
            fields.setdefault("canary", canary)
        fields.setdefault("app_version", str(CURRENT_VERSION))
        # 同一次熱鍵流程的所有紀錄共用 correlation_id(在熱鍵緒讀 thread-local,
        # 非空才設 → 非熱鍵路徑呼叫時留空,不硬塞)。
        _cid = _current_correlation_id()
        if _cid:
            fields.setdefault("correlation_id", _cid)
        ts = datetime.now().isoformat(timespec="seconds")   # 動作發生當下的時間
        # [2026-07-28 使用者] 回讀不符時,在【動作當下】採樣病人定位資訊 —— 這是
        # 唯一能保證抓到正確病人的時機(背景緒稍後才採樣可能已經換病人了)。
        # 不進 fields fields 會落進 hash-chain 稽核帳本,而帳本明訂不存病人明文
        #   識別;定位資訊走佇列的獨立欄位,只給告警信與定位索引檔用。
        # 只在 mismatch 時採樣:列舉子視窗有成本,不可放進正常路徑。
        locator = None
        if str(fields.get("outcome", "")) == _LEDGER_MISMATCH:
            locator = _sample_patient_locator(main_hwnd)
        _ensure_ledger_writer()
        _ledger_queue.put_nowait(
            (str(surface), str(action), dict(fields), ts, locator))
    except Exception:
        # 佇列滿(Full)或其他任何問題 → 丟棄,絕不等待
        _ledger_dropped += 1
        logging.warning("[ledger] 稽核紀錄入列失敗/佇列滿 → 丟棄(累計 %d 筆)",
                        _ledger_dropped)


def _his_title_version(title: str):
    """從主視窗 title 取 HIS 主版本號(6-8 位數字,如 1150629);找不到回 None。純函式,好測。"""
    m = _HIS_VERSION_RE.search(title or "")
    return m.group(1) if m else None


def _his_title_version_full(title: str):
    """[金絲雀 2026-07-17] 取含尾碼的完整版本(如 1150629.01);無尾碼時等同主版本;找不到回 None。
    純函式。尾碼是否納入 DRIFT 判定,取決於基線是否帶尾碼(見 sample_his_current_fp)。"""
    m = _HIS_VERSION_FULL_RE.search(title or "")
    return m.group(1) if m else None


def _code_calibration_supersedes(machine_calibrated_at) -> bool:
    """程式碼的校正是不是比這台機器上那一次「重新校正」**更晚做的**。

    比的是哪一次驗證比較新（機器的 `calibrated_at` 對 `CALIBRATION_HISTORY[0].date`），不是 HIS 版本號大小：
    仍停在舊版的機器今天實測完按「重新校正」，版本號比較會讓按鈕變成謊報成功的空操作。
    比不出來一律回 False（保留機器基線）：使用者親手按過的校正不可以被無聲蓋掉。
    要真的去解析日期：`0000-00-00` 長度剛好 10 卻不是日期，只檢查形狀會讓程式碼無條件接手。
    """
    try:
        code_day = date.fromisoformat(
            str(_HIS_CONTRACT.CALIBRATION_HISTORY[0].date).strip())
        machine_day = date.fromisoformat(
            str(machine_calibrated_at or "").strip()[:10])
    except (AttributeError, IndexError, TypeError, ValueError):
        return False
    return code_day > machine_day


def _his_write_baseline_fp() -> dict:
    """HIS 寫入契約基線指紋：優先使用者校正過的基線檔；無則以硬編碼校正版本為隱性基線。

    程式碼的校正比機器那次校正【更晚】時，以程式碼為準（2026-08-27 使用者定案）：否則曾經按過「重新校正」的
    每台機器都要再按一次，不按就一直收改版通知。之後使用者再按一次，又會蓋回機器的基線。
    已登記的版本依版本取用 id（見 `_his_write_verdict_for`），這裡只適用【沒登記】的版本；
    仍停在舊版的機器會被判為改版而通知，那正是它該收到的警告。
    """
    rec = _contract_baseline().info(_CANARY_HIS_SURFACE)
    fp = (rec or {}).get("fingerprint")
    if isinstance(fp, dict) and fp.get("title_version"):
        if _code_calibration_supersedes((rec or {}).get("calibrated_at")):
            return {"title_version": _HIS_CALIBRATED_VERSION}
        return fp
    return {"title_version": _HIS_CALIBRATED_VERSION}


def sample_his_current_fp(title: str):
    """從 title 採樣 HIS 寫入契約現況指紋;採不到版本回 None(→ 裁決 UNKNOWN,不擋)。純函式。

    [金絲雀 2026-07-17] 除主版本 title_version(1150629)外,另存含尾碼的 title_version_full
    (1150629.01)。compare_fingerprint 以【基線的鍵】為比對範圍,而隱性硬編碼基線只含
    title_version → 尾碼預設【不】比對(不會一開機就把 F 鍵全擋死);唯有使用者在實機
    「重新校正」把現況(含 full)寫進基線後,尾碼變動(.01→.02)才會被判 DRIFT。這樣
    既補上 GPT 指出的尾碼 false-negative,又不冒盲抓尾碼把熱鍵全擋死的風險。"""
    ver = _his_title_version(title)
    if ver is None:
        return None
    fp = {"title_version": ver}
    full = _his_title_version_full(title)
    if full is not None:
        fp["title_version_full"] = full
    return fp


def _his_write_verdict_for(title: str):
    """純函式:給 title 算 HIS 寫入契約裁決(現況 vs 基線)。gate/顯示/校正共用,無副作用。"""
    current = sample_his_current_fp(title)
    baseline = _his_write_baseline_fp()
    # [2026-11-25 使用者] 已登記 id 的版本(各機可能不同)都算已校正,不是改版。
    # 主版本與基線相同時仍照基線比對(保留「重新校正」的尾碼敏感度)。
    ver = (current or {}).get("title_version")
    if (ver in _HIS_CONTRACT.MENU_IDS_BY_VERSION
            and ver != baseline.get("title_version")):
        baseline = {"title_version": ver}
    return _canary_compare(_CANARY_HIS_SURFACE, baseline, current)


# [使用者定案 2026-07-20] 金絲雀改版偵測、稽核健康/回讀不符等「開發者維護訊息」只寄給
# 開發者本人,【不】寄給止掛提醒那組臨床收件人(改版訊息不該騷擾其他醫師)。
# 名單在本機設定 settings/mail_contacts.json,見 cmuh_common.mail_contacts;
# consult_query 也用同一份。
def _developer_alert_recipients() -> list:
    """開發者維護通知（金絲雀改版、稽核健康/mismatch）的收件人 = 開發者本人。
    與臨床止掛提醒收件人（AutomationApp.alert_email_recipients，走 `load_threshold_settings()`）刻意分開。
    """
    return _developer_alert_recipients_shared()


def _his_drift_current_version(verdict) -> str:
    """從裁決取現況版本(顯示用)。
    優先用含尾碼的完整版本(title_version_full)—— 否則同主版本的點版(如 1150714.01
    與 1150714.02)會共用同一 key、後者被去重吃掉、漏通知。無 full 差異則退主版本,再退 detail。"""
    cur_major = None
    for ch in (verdict.changes or []):
        if not ch:
            continue
        if ch[0] == "title_version_full":
            return str(ch[2])
        if ch[0] == "title_version":
            cur_major = str(ch[2])
    if cur_major is not None:
        return cur_major
    return verdict.detail or "unknown"


def _his_drift_notify_key(verdict) -> str:
    """通知去重/持久化 key = 現況版本 @ 基線版本。
    含【基線】的用意:使用者重新校正後(基線變),若對新基線仍偵測到改版,視為新情況、
    允許再通知一次,不會被舊記錄永久壓住(否則校正到一半的錯基線會讓真改版靜音)。"""
    cur = _his_drift_current_version(verdict)
    base = ""
    for ch in (verdict.changes or []):
        if not ch:
            continue
        if ch[0] == "title_version_full":
            base = str(ch[1])
            break
        if ch[0] == "title_version":
            base = str(ch[1])
    return f"{cur}@{base}"


def _load_his_drift_notified() -> tuple:
    """讀持久化的『已通知改版版本』{ver_key: iso_ts},剪掉超過保留天數的舊項。不拋。
    回 (dict, transient_error):transient_error=True 代表【暫時性】讀取失敗(檔案被防毒/備份
    軟體鎖住等,原檔通常仍完好)—— 呼叫端【不可】拿回傳的空 dict 去覆寫原檔、也不該把它
    當權威而標記 seed 完成(那會把已通知記錄清成空 → 重啟重寄)。missing/corrupt 則非暫時,
    回空 dict + False(檔案已不存在/已被 backup 移走,可安全覆寫)。"""
    d, status = _safe_load_json_ex(get_conf_path(HIS_DRIFT_NOTIFIED_FILENAME),
                                   default={})
    if status == "error":
        return ({}, True)
    if not isinstance(d, dict):
        return ({}, False)
    cutoff = (date.today()
              - timedelta(days=HIS_DRIFT_NOTIFIED_RETAIN_DAYS)).isoformat()
    return ({str(k): str(v) for k, v in d.items()
             if isinstance(v, str) and v[:10] >= cutoff}, False)


def _seed_his_drift_notified_once() -> bool:
    """把磁碟記錄載入記憶體集合(冪等)→ 重啟後同一改版版本不再重寄。
    檔案 IO 在 persist_lock 內做,只把結果快速塞進 notify_lock 保護的集合(鎖序 persist→notify,
    無其他路徑反向,故不會死鎖)。開機背景任務先跑;偵測到改版時也會呼叫作為後備。

    暫時性讀取失敗(transient)時【不標記完成】—— 否則把暫時讀不到當成「沒有任何
    已通知記錄」,會讓先前已通知的版本重寄。下次呼叫會再試。回是否已成功載入(供呼叫端在
    載不進來時延後通知,避免以空集合為權威而重寄)。"""
    global _his_drift_persist_loaded
    with _his_drift_persist_lock:
        if _his_drift_persist_loaded:
            return True
        d, transient = _load_his_drift_notified()
        with _his_drift_notify_lock:
            _his_drift_notified_versions.update(d.keys())
        if not transient:
            _his_drift_persist_loaded = True
        return _his_drift_persist_loaded


def _persist_his_drift_notified(ver_key: str) -> bool:
    """把某改版版本標記為『已通知』寫入磁碟(讀-改-寫在 persist_lock 內序列化,附時間戳、
    順帶剪舊)。回是否成功持久化。檔案 IO 不持 notify_lock,不拖住找視窗/熱鍵去重檢查。不拋。

    讀到暫時性錯誤 →【不覆寫】(否則用只含新 key 的 dict 清掉既有記錄);寫失敗
    也回 False,呼叫端把 key 留在 pending、下次偵測時(不重寄)再補寫。"""
    try:
        with _his_drift_persist_lock:
            d, transient = _load_his_drift_notified()
            if transient:
                return False        # 原檔可能完好 → 不可用殘缺 dict 覆寫
            d[str(ver_key)] = datetime.now().isoformat(timespec="seconds")
            _atomic_write_json(get_conf_path(HIS_DRIFT_NOTIFIED_FILENAME), d)
            return True
    except Exception:
        logging.debug("[金絲雀] 寫入已通知改版記錄失敗(留待重試)", exc_info=True)
        return False


def _retry_pending_his_drift_persist(ver_key: str) -> None:
    """某版本先前寄成功但持久化失敗(留在 pending)→ 補寫一次(不重寄)。
    補寫是檔案 IO(讀-改-寫 + 可能觸發 0.55s 重試),【不可】在找視窗/熱鍵路徑同步做 →
    丟背景 daemon 緒。retry_inflight 擋並發,避免每次找視窗都堆一條補寫緒。寫成功清 pending。"""
    with _his_drift_notify_lock:
        if (ver_key not in _his_drift_persist_pending
                or ver_key in _his_drift_persist_retry_inflight):
            return
        _his_drift_persist_retry_inflight.add(ver_key)

    def _bg() -> None:
        try:
            if _persist_his_drift_notified(ver_key):
                with _his_drift_notify_lock:
                    _his_drift_persist_pending.discard(ver_key)
        finally:
            with _his_drift_notify_lock:
                _his_drift_persist_retry_inflight.discard(ver_key)

    try:
        threading.Thread(target=_bg, daemon=True,
                         name="canary-drift-persist-retry").start()
    except Exception:
        with _his_drift_notify_lock:
            _his_drift_persist_retry_inflight.discard(ver_key)
        logging.debug("[金絲雀] 持久化補寫緒啟動失敗(下次再試)", exc_info=True)


# [2026-07-23 使用者] 金絲雀「HIS 改版」通知的寄件閘:只由【本機啟用 watchdog】的電腦寄出。
_his_drift_watchdog_gate_logged = False


def _watchdog_enabled_on_this_machine() -> bool:
    """本機 watchdog 總開關(settings/watchdog_config.json 的 master_enabled)是否啟用。
    讀取失敗一律回 False —— 保守:寧可這台不寄,也不要因讀取例外讓每台機器又都改回亂寄。"""
    try:
        from cmuh_common.watchdog_core import load_config as _wd_load
        return bool(_wd_load().get("master_enabled", False))
    except Exception:
        logging.debug("[金絲雀] 讀 watchdog master_enabled 失敗 → 視為未啟用,不寄改版通知",
                      exc_info=True)
        return False


def _seed_his_drift_notified_if_watchdog() -> None:
    """開機預載去重狀態的 watchdog gate。只有【本機啟用 watchdog】(=會寄改版通知
    的機器)才需要把 his_drift_notified.json 載回記憶體;非 watchdog 機完全【不碰】該檔——不
    seed、不會因壞檔被 safe_load_json_ex 改名成 .corrupt-*,與 _notify_his_drift 的寄件 gate
    契約一致(非 watchdog 機不參與改版通知的任何持久化狀態)。"""
    if _watchdog_enabled_on_this_machine():
        _seed_his_drift_notified_once()


def _notify_his_drift(verdict) -> None:
    """偵測到 HIS 改版 → 寄信通知一次（每個現況版本只寄一次），但不擋自動寫入、不跳警告視窗
    （2026-07-17 使用者定案：誤擋 + 每按一次跳窗比偶發改版更難用，改版風險由醫師現場判斷）。
    寄信丟背景 daemon 緒，SMTP 逾時可達 60s，絕不可卡住熱鍵。

    「已通知」只在寄信成功後才記，失敗則釋放、留待下次重試；in-flight 集合鎖住同版本同時只寄一次。
    去重跨重啟持久化（_persist_his_drift_notified），key 含基線（_his_drift_notify_key）。
    無收件人時不起緒，只每版本記一次 log，否則每次找視窗都堆一條立即結束的緒。
    """
    global _his_drift_watchdog_gate_logged
    # [2026-07-23 使用者] 只有本機啟用 watchdog 才寄 HIS 改版通知。HIS 改版是【全域事件】,
    # 每台診間機都會各自偵測到 → 不 gate 的話開發者信箱會被 N 台灌同一封信。watchdog
    # master_enabled 是 per-machine opt-in(常開的那台主機才勾)→ 天然收斂成單一寄件來源。
    # 取捨:若那台 watchdog 機當下沒開,這封改版通知就沒人寄(使用者接受:寧可單一來源偶
    # 爾漏,也不要 N 台狂寄)。 本機【本地】的偵測 warning(_sample_his_write_contract 的
    # _his_canary_warned)不受影響,現場診斷仍在;此處被 gate 掉時另記一次 process 級 log。
    if not _watchdog_enabled_on_this_machine():
        if not _his_drift_watchdog_gate_logged:
            _his_drift_watchdog_gate_logged = True
            logging.info("[金絲雀] 偵測到 HIS 改版,但本機未啟用 watchdog → 不寄改版通知"
                         "(由 watchdog 主機統一寄,避免多台重複灌信)。")
        return
    if not _seed_his_drift_notified_once():        # 冪等;開機背景已載,這裡後備
        # 持久化去重狀態這次載不進來(檔案暫時被鎖)→ 本次【不寄】,避免把已通知
        # 的版本重寄。改版是持久狀態,下次找視窗會再試 seed,載到後才寄(頂多延後幾次)。
        logging.debug("[金絲雀] 去重狀態暫時載不進 → 本次延後改版通知,避免重寄")
        return
    ver = _his_drift_current_version(verdict)      # 顯示用
    ver_key = _his_drift_notify_key(verdict)       # 去重/持久化用(現況@基線)
    with _his_drift_notify_lock:
        already = ver_key in _his_drift_notified_versions
        inflight = ver_key in _his_drift_inflight_versions
    if inflight:
        return
    if already:
        # 已寄過(本 process);若當初持久化失敗留在 pending → 這次(不重寄)補寫一次
        _retry_pending_his_drift_persist(ver_key)
        return
    # 收件人檢查便宜(讀 JSON)且只在偵測到改版(罕見)才走到 → 同步檢查;沒收件人
    # 就【不起緒】,每版本記一次 log。有收件人才進 in-flight + 起背景緒寄(SMTP 才是慢的)。
    recipients = _developer_alert_recipients()
    if not recipients:
        with _his_drift_notify_lock:
            if ver_key not in _his_drift_no_recipient_logged:
                _his_drift_no_recipient_logged.add(ver_key)
                logging.warning("[金絲雀] 偵測到改版(%s)但未設定通知收件人 → 無法寄信;"
                                "請於設定頁設定止掛提醒收件人", ver)
        return
    with _his_drift_notify_lock:
        if (ver_key in _his_drift_notified_versions
                or ver_key in _his_drift_inflight_versions):
            return
        _his_drift_inflight_versions.add(ver_key)

    subject = f"[皮膚科自動化] 偵測到 HIS 主視窗改版:{ver}"
    body = (f"HIS 主視窗版本與金絲雀校正基線不符。\n\n{verdict.human()}\n\n"
            f"F 鍵自動化【未被擋下、仍照常執行】(依使用者設定:改版只通知、不停用)。\n"
            f"請盡快核對 F1–F11 選單 id 是否仍正確;若功能異常,請先手動停用該熱鍵,並更新"
            f"校正版本(_HIS_CALIBRATED_VERSION)或到「設定」的「系統檢查」按「新版沒問題」。\n\n"
            f"(同一版本此信只寄一次;跨重啟亦不重寄。)")

    def _bg() -> None:
        ok = False
        try:
            ok = bool(_send_alert_email_via_smtp(subject, body, list(recipients),
                                                category="system"))
        except Exception:
            logging.debug("[金絲雀] 改版通知寄信失敗(不影響操作),稍後重試", exc_info=True)
        finally:
            with _his_drift_notify_lock:
                _his_drift_inflight_versions.discard(ver_key)
                if ok:   # 只有真的寄成功才標記「已通知」,失敗留待重試
                    _his_drift_notified_versions.add(ver_key)
            if ok:       # 持久化在鎖外(檔案 IO 不拖住去重檢查)
                if not _persist_his_drift_notified(ver_key):
                    # 寄成功但沒能持久化 → 記憶體已標記(本 process 不再寄),留 pending
                    # 下次偵測時補寫;否則重啟後磁碟無記錄 → 重寄。
                    with _his_drift_notify_lock:
                        _his_drift_persist_pending.add(ver_key)

    try:
        threading.Thread(target=_bg, daemon=True, name="canary-drift-mail").start()
    except Exception:
        # 連背景緒都起不了 → 釋放 in-flight,讓下次找視窗可重試(不永久卡住通知)
        with _his_drift_notify_lock:
            _his_drift_inflight_versions.discard(ver_key)
        logging.debug("[金絲雀] 通知背景緒啟動失敗(稍後重試)", exc_info=True)


def _sample_his_write_contract(title: str) -> None:
    """[金絲雀 2026-07-17 使用者定案] 找到主視窗時採樣裁決:偵測到院方改版(DRIFT)→ 記一次
    warning log + 【寄信通知一次】(每個新版本一次);【不擋自動寫入、不跳窗】——誤擋+洗版
    比偶發改版更難用,改版風險由醫師現場判斷兜底(發現功能異常自行停用)。

    順手把「版本 + 裁決」快照進 _his_last_sample:稽核要記的是【動作當下】的
    版本,不能等背景緒稍後自己去採樣(佇列積壓時 HIS 可能已重啟/升版,會記到錯的版本,
    甚至撞到 hwnd 重用)。這裡本來就在每次找視窗時執行,快取等於動作前一刻的真實版本。"""
    global _his_canary_warned, _his_last_sample
    v = _his_write_verdict_for(title)
    # 單一 tuple 指派 → 讀取端不會拿到撕裂的 (版本, 裁決) 組合
    _his_last_sample = (_his_title_version_full(title) or "", v.status)
    # 裁決(v.status,事實)→ 套政策 → 動作。現行政策 NOTIFY_ONLY 下:DRIFT→NOTIFY、
    # 其餘→PROCEED。走 policy_action 而非 v.is_drift 直判,是為了讓「政策」真的驅動行為
    # (未來改 POLICY_BLOCK_ON_DRIFT,這裡才會收到 ACTION_BLOCK 而需要加擋下路徑)。
    action = _canary_policy_action(v.status, _HIS_CANARY_POLICY)
    if action == _CANARY_ACTION_PROCEED:
        return
    if action == _CANARY_ACTION_NOTIFY:
        if not _his_canary_warned:
            _his_canary_warned = True
            logging.warning("[金絲雀] %s", v.human())
        _notify_his_drift(v)
    # ACTION_BLOCK:NOTIFY_ONLY 政策下不會走到;未來改擋寫入政策時在此加擋下訊號。


def _his_menu_id(name: str, main_hwnd: int) -> int:
    """這個 HIS 視窗要送的選單 id(F1~F5 代碼輸入、F9/F10 同意書、F11 完成不印)。

    [2026-11-25 使用者] 各台電腦的 HIS 版本可能不同 → 依標題版本查 his_contract。
    標題這次讀不到 → 用剛才找視窗時的版本快照;都沒有 → 預設版本。

    都讀不到版本、這台也沒有用本機快速修正指定版本,而且各登記版本對
    這個功能的 id 不一致 → 回 0(不送):猜錯 = 熱鍵打到別的功能。呼叫端把 0 當成送出失敗。"""
    ver = (_his_title_version(_his_title_of(main_hwnd))
           or _his_title_version(f"V.{_his_last_sample[0]}"))
    if not ver and not _HIS_CONTRACT.machine_calibrated() and _HIS_CONTRACT.unambiguous_id(name) is None:
        logging.warning("[his-contract] 讀不到 HIS 版本,各版本的 %s 不一致 → 不送(避免打到別的功能)", name)
        return 0
    menu_id = _HIS_CONTRACT.menu_ids_for(ver)[name]
    logging.info("[his-contract] HIS 版本 %s → %s=%s", ver or "(讀不到)", name, menu_id)
    return menu_id
