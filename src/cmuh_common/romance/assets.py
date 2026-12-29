# -*- coding: utf-8 -*-
"""戀愛遊戲圖檔:共用資料夾、第一次打開遊戲時才下載(使用者 2026-12-29)。

以前每張圖是一個 base64 的 .py,跟程式一起走線上更新:約 40 MB、佔更新量八成多,第一次更新很久;
版本目錄又各留一份(最多三份)。現在:
  - 圖檔放 `<app>/assets/romance/<art|cg>/<名字>.webp`,所有版本共用一份;
  - 程式只帶索引 asset_index.INDEX(大小與 SHA256),更新清單(manifest)不含圖;
  - 沒有人玩的電腦不下載(約 28 MB)。遊戲視窗開著時才抓,畫面上有說明和進度條(ui.py);關掉就停,下次接著抓;
  - 沒抓到的圖,遊戲用原本「讀不到圖」的簡化畫面照常玩,抓到就換上;
  - 舊版已經下載過的圖(base64 的 .py)直接搬過來,不重新下載。
只用標準庫 + requests;任何失敗都不影響其他功能。下載內容一定要通過 SHA256 才會存檔。
"""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import re
import threading
import time
from typing import Callable, Optional

from .asset_index import INDEX

URL = "https://raw.githubusercontent.com/expertise88864/CMUHdermatology/main/assets/romance/{key}.webp?v={sha}"
TIMEOUT = (5, 20)
WORKERS = 4                          # 同時抓幾張
FAIL_LIMIT = 5                       # 連續失敗幾張就先休息(醫院防火牆、斷線)
BACKOFF = 1800
MIN_FREE = 200 * 1024 * 1024         # 磁碟剩不到這麼多就不抓

_SRC_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_lock = threading.Lock()
_ok: dict = {}                       # key → (mtime_ns, size):驗過內容的檔
_wanted: list = []                   # 畫面上正要用、但還沒有的圖(先抓)
_have: set = set()                   # 看過已經在磁碟上的 key(算進度不用每次查 394 個檔)
asked: set = set()                   # 上一次重畫時缺的圖(遊戲視窗用:抓到就重畫)


# ── 讀取 ──
def store_dir() -> str:
    from cmuh_common.paths import get_assets_dir
    return os.path.join(get_assets_dir(), "romance")


def _dirs() -> tuple:
    """先找程式資料夾,再找原始碼旁邊(開發機、git 安裝)。"""
    return store_dir(), os.path.join(os.path.dirname(_SRC_DIR), "assets", "romance")


def _file(key: str) -> Optional[str]:
    """這張圖完整的檔案路徑;沒有、或大小不對(寫到一半、被改過)回 None。"""
    entry = INDEX.get(key)
    if entry is None:
        return None
    for d in _dirs():
        p = os.path.join(d, *key.split("/")) + ".webp"
        try:
            if os.path.getsize(p) == entry[0]:
                return p
        except OSError:
            continue
    return None


def has(key: str) -> bool:
    return _file(key) is not None


def load(key: str) -> Optional[bytes]:
    """圖檔內容(第一次讀會核對 SHA256)。還沒下載就排到最前面去抓,先回 None。"""
    p = _file(key)
    if p is None:
        want(key)
        return None
    try:
        st = os.stat(p)
        with open(p, "rb") as f:
            data = f.read()
    except OSError:
        return None
    mark = (st.st_mtime_ns, st.st_size)
    if _ok.get(p) != mark:
        if hashlib.sha256(data).hexdigest() != INDEX[key][1]:
            logging.warning("[遊戲圖片] %s 內容不對,刪掉重抓", key)
            try:
                os.remove(p)
            except OSError:
                pass
            want(key)
            return None
        _ok[p] = mark
    return data


def names(kind: str) -> list:
    """索引裡這一類的所有名字(不管下載了沒)。"""
    return sorted(k.split("/", 1)[1] for k in INDEX if k.startswith(kind + "/"))


def _listed() -> set:
    """資料夾裡看得到名字的圖。列一次就好,不必為了還沒下載的 394 張一張一張問(每次 25–50 毫秒,畫面會停)。"""
    out = set()
    for d in _dirs():
        for kind in {k.split("/", 1)[0] for k in INDEX}:
            try:
                out.update(f"{kind}/{name[:-5]}" for name in os.listdir(os.path.join(d, kind)) if name.endswith(".webp"))
            except OSError:
                continue
    return out


def missing() -> list:
    left, out = [k for k in INDEX if k not in _have], []
    listed = _listed() if left else set()
    for k in left:
        if k in listed and has(k):
            _have.add(k)
        else:
            out.append(k)
    return out


def progress() -> tuple:
    """(已經有的張數, 全部張數)。"""
    return len(INDEX) - len(missing()), len(INDEX)


def amount() -> tuple:
    """(已經有的位元組數, 全部位元組數)。"""
    total = sum(size for size, _sha in INDEX.values())
    return total - sum(INDEX[k][0] for k in missing()), total


def want(key: str) -> None:
    if key not in INDEX:
        return
    _have.discard(key)
    asked.add(key)
    with _lock:
        if key not in _wanted:
            _wanted.append(key)
    if _downloader is not None:
        _downloader.again()                      # 都抓完、執行緒收工(或正要收工)的時候才發現有一張壞了


# ── 存檔 ──
def _store(key: str, data: bytes) -> bool:
    size, sha = INDEX[key]
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        return False
    dst = os.path.join(store_dir(), *key.split("/")) + ".webp"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = f"{dst}.{os.getpid()}-{threading.get_ident()}.part"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dst)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    return True


_PACKED = re.compile(r'^    "([A-Za-z0-9+/=]+)"$', re.M)


def migrate_legacy() -> int:
    """舊版的 base64 圖檔(.py)→ 共用資料夾。回傳搬了幾張;只補缺的,舊檔不動(舊版本還可能在用)。"""
    need = missing()
    if not need:
        return 0
    from cmuh_common.paths import get_app_dir
    app = get_app_dir()
    trees = [_SRC_DIR, os.path.join(app, "src")]
    versions = os.path.join(app, "versions")
    try:
        trees += [os.path.join(versions, n, "src") for n in sorted(os.listdir(versions), reverse=True)]
    except OSError:
        pass
    n = 0
    for key in need:
        kind, name = key.split("/", 1)
        for tree in trees:
            p = os.path.join(tree, "cmuh_common", "romance", f"{kind}_pack", name + ".py")
            try:
                with open(p, encoding="utf-8") as f:
                    data = base64.b64decode("".join(_PACKED.findall(f.read())))
                if _store(key, data):
                    n += 1
                    break
            except (OSError, ValueError):
                continue
    if n:
        logging.info("[遊戲圖片] 從舊版搬了 %d 張到共用資料夾(不用重新下載)", n)
    return n


# ── 背景下載 ──
def _rank(key: str) -> int:
    """先抓第二季會用到的(新遊戲從這裡開始),再抓舊版故事的。"""
    name = key.split("/", 1)[1]
    return 0 if name.startswith(("bg_", "ph_")) else 1 if name.startswith("s2_") else 2


class Downloader:
    """有人要(boost)才開執行緒抓缺的圖;沒有人要、或都抓完了,執行緒就結束。"""

    def __init__(self, *, fetch: Optional[Callable[[str], bytes]] = None) -> None:
        self.fetch = fetch or self._http
        self.until_backoff = 0.0
        self._boosts: set = set()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._busy: set = set()
        self._defer: dict = {}                         # 這張抓失敗 → 什麼時候才再試(不擋其他張)
        self._migrated = threading.Event()
        self._fails = 0
        self._session = threading.local()
        self._threads: dict = {}                       # 第幾條 → 正在跑的執行緒
        self._life = threading.Lock()                  # 「要不要收工」和「要不要開新的」不能同時決定
        self._asks = 0                                 # 又有圖要抓的次數:查「都抓完了嗎」的途中變了,就要重查

    # 控制
    def start(self) -> None:
        with self._life:
            for i in range(WORKERS):
                if i not in self._threads:
                    t = self._threads[i] = threading.Thread(target=self._run, args=(i,), name=f"romance-assets-{i}", daemon=True)
                    t.start()

    def _leave(self, worker: int) -> bool:
        """這一條可以收工了嗎(可以就登記離開)。"""
        with self._life:
            asks = self._asks
        done = not missing()
        with self._life:
            if self._stop.is_set() or not self._boosts or (done and asks == self._asks):
                self._threads.pop(worker, None)
                return True
        return False

    def again(self) -> None:
        """又發現一張要抓的。"""
        with self._life:
            self._asks += 1
            wanted = bool(self._boosts)
        if wanted:
            self.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def boost(self, who: str, on: bool = True) -> None:
        """who(遊戲視窗)要抓 / 不用了。重新要求時,連線失敗的休息時間也取消。"""
        if on:
            with self._life:
                self._boosts.add(who)
            self._fails, self.until_backoff = 0, 0.0
            with _lock:
                self._defer.clear()
            self.start()
        else:
            with self._life:
                self._boosts.discard(who)
        self._wake.set()

    @property
    def boosted(self) -> bool:
        return bool(self._boosts)

    @property
    def resting(self) -> bool:
        return time.monotonic() < self.until_backoff

    @property
    def stuck(self) -> bool:
        """現在抓不動:整體在休息,或剩下的每一張都剛失敗過(給畫面說明用)。"""
        if self.resting:
            return True
        now = time.monotonic()
        with _lock:
            defer = dict(self._defer)
        left = missing()
        return bool(left) and all(defer.get(k, 0.0) > now for k in left)

    # 執行
    def _pause(self, seconds: float) -> None:
        self._wake.wait(seconds)
        if not self._stop.is_set():
            self._wake.clear()

    def _next(self) -> Optional[str]:
        with _lock:
            now = time.monotonic()
            ready = [k for k in _wanted if k not in self._busy and self._defer.get(k, 0.0) <= now and not has(k)]
            key = ready[0] if ready else None
            _wanted[:] = ready[1:]
            if key is None:
                left = [k for k in missing() if k not in self._busy and self._defer.get(k, 0.0) <= now]
                key = min(left, key=_rank) if left else None
            if key is not None:
                self._busy.add(key)
            return key

    def _run(self, worker: int) -> None:
        if worker == 0 and not self._migrated.is_set():
            try:
                migrate_legacy()
            except Exception:  # noqa: BLE001
                logging.debug("[遊戲圖片] 搬舊圖失敗", exc_info=True)
            self._migrated.set()
        while not self._stop.is_set() and not self._migrated.wait(1.0):   # 先搬舊圖,免得重抓已經有的
            pass
        while not self._leave(worker):
            try:
                if self.resting or not self.step():
                    self._pause(5)
            except Exception:  # noqa: BLE001 — 下載不可以影響主程式
                logging.debug("[遊戲圖片] 下載例外", exc_info=True)
                self._pause(60)

    def step(self) -> bool:
        """抓一張;沒有要抓的或失敗回 False。"""
        key = self._next()
        if key is None:
            return False
        try:
            import shutil
            base = store_dir()
            os.makedirs(base, exist_ok=True)
            if shutil.disk_usage(base).free < MIN_FREE:
                raise OSError("磁碟空間不足")
            if not _store(key, self.fetch(key)):
                raise ValueError("內容跟索引不符(GitHub 上可能已經是更新的版本)")
        except Exception as e:  # noqa: BLE001
            self._fails += 1
            with _lock:
                self._defer[key] = time.monotonic() + BACKOFF     # 這張晚點再試,先抓別張
            logging.info("[遊戲圖片] %s 沒抓到:%s", key, e)
            if self._fails >= FAIL_LIMIT:
                self.until_backoff = time.monotonic() + BACKOFF
                logging.info("[遊戲圖片] 連續 %d 張失敗,%d 分鐘後再試", self._fails, BACKOFF // 60)
            return False
        finally:
            with _lock:
                self._busy.discard(key)
        self._fails = 0
        if not missing():
            logging.info("[遊戲圖片] 全部 %d 張都下載好了", len(INDEX))
        return True

    def _http(self, key: str) -> bytes:
        s = getattr(self._session, "s", None)
        if s is None:
            import requests
            s = self._session.s = requests.Session()
        r = s.get(URL.format(key=key, sha=INDEX[key][1][:16]), timeout=TIMEOUT)
        r.raise_for_status()
        return r.content


_downloader: Optional[Downloader] = None


def downloader() -> Downloader:
    """整個程式共用一個;還沒有人 boost 之前什麼都不做。"""
    global _downloader
    if _downloader is None:
        _downloader = Downloader()
    return _downloader
