# -*- coding: utf-8 -*-
"""常常更新的 JSON 檔：內容放在記憶體，隔幾秒才合併寫一次（使用者 2026-12-28「速度」）。

門診燈號每一輪、每一間都要更新歷史和統計，以前每次都整個檔讀兩次、寫一次，用越久檔案越大。
改成改記憶體裡的，`WAIT` 秒內的改動一起寫。突然斷電最多少這幾秒；正常關閉和重新開啟以前會先寫完（`flush_all`）。

規則：
- 交給 `put` 的內容之後不可以再改（要改就放一份新的），寫檔的執行緒才不會寫到改一半的東西。
- 讀不到檔案（防毒、備份鎖住）和「沒有這個檔案」是兩回事：讀不到就丟 `OSError`，不能當成空的寫回去。
- 寫不進去時留在記憶體，等一下再試；`failing` 讓呼叫的人知道。
- 要關閉了還是寫不進去，就另外存成旁邊的「.late」，下次開啟時接回來。
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

from cmuh_common.atomic_io import atomic_write_json, safe_load_json_ex

WAIT = 5.0
RETRY = 30.0
_NOTHING: Any = object()
_files: dict[str, MergedJson] = {}
_files_lock = threading.Lock()


class MergedJson:
    """一個檔案。`empty` 是檔案不存在或壞掉時的內容。"""

    def __init__(self, path: str, empty: type[dict] | type[list]) -> None:
        self.path, self._empty = path, empty
        self._late = path + ".late"              # 上次關閉時寫不進原檔，另外存的那一份
        self._has_late = os.path.exists(self._late)
        self._lock = threading.Lock()            # 只保護下面幾個欄位，寫檔時不拿著
        self._writing = threading.Lock()         # 一次只有一個在寫，順序才不會顛倒
        self._data: Any = _NOTHING
        self._seen: tuple[int, int] | None = None
        self._dirty = False
        self._timer: threading.Timer | None = None
        self.failing = False

    def _stamp(self) -> tuple[int, int] | None:
        try:
            found = os.stat(self.path)
        except OSError:
            return None
        return found.st_mtime_ns, found.st_size

    def read(self) -> Any:
        """現在的內容。別人改過檔案（還原設定）時重新讀；讀不到（包括上次另存的那一份）丟 `OSError`。"""
        with self._lock:
            stamp = self._stamp()
            if self._data is _NOTHING or not self._dirty and stamp != self._seen:
                data, status = safe_load_json_ex(self.path, default=None)
                if status == "error":
                    raise OSError(f"暫時讀不到 {os.path.basename(self.path)}")
                late = self._take_late(stamp) if self._has_late else None
                self._data = late if late is not None else data if isinstance(data, self._empty) else self._empty()
                self._seen = stamp
                if late is not None:
                    self._dirty = True
                    self._plan(WAIT)
            return self._data

    def _take_late(self, stamp: tuple[int, int] | None) -> Any:
        """上次關閉時另外存的，比原檔新才用；原檔後來又寫過（還原設定）就不用。呼叫時要握著 `_lock`。
        暫時讀不到就丟 `OSError`：拿舊的原檔去改再存，會把另存的那一份蓋掉。"""
        try:
            newer = stamp is None or os.stat(self._late).st_mtime_ns >= stamp[0]
        except FileNotFoundError:
            self._has_late = False
            return None
        data, status = safe_load_json_ex(self._late, default=None) if newer else (None, "")
        if status == "error":
            raise OSError(f"暫時讀不到 {os.path.basename(self._late)}")
        if isinstance(data, self._empty):
            return data                          # 寫回原檔以後才刪掉
        self._drop_late()
        return None

    def _drop_late(self) -> None:
        self._has_late = False
        try:
            os.unlink(self._late)
        except OSError:
            logging.debug("[存檔] 另存的 %s 刪不掉", os.path.basename(self._late), exc_info=True)

    def leave_beside(self) -> bool:
        """要關閉了、原檔還是寫不進去：另外存一份。"""
        with self._writing, self._lock:
            if not self._dirty:
                return True
            data = self._data
        try:
            atomic_write_json(self._late, data, indent=None, separators=(",", ":"))
            self._has_late = True
            return True
        except Exception:  # noqa: BLE001 — 磁碟滿了或整個資料夾都不能寫
            logging.debug("[存檔] %s 另存也寫不進去", os.path.basename(self.path), exc_info=True)
            return False

    def put(self, data: Any, *, now: bool = False) -> None:
        """換成新的內容。`now`：使用者正在等結果，馬上寫；寫不進去就恢復原狀並丟出例外。"""
        with self._lock:
            before, was_dirty = self._data, self._dirty
            self._data, self._dirty = data, True
            if not now:
                self._plan(WAIT)
                return
        try:
            self._write()
        except Exception:
            with self._lock:
                if self._data is data:
                    self._data, self._dirty = before, was_dirty
            raise

    def _plan(self, wait: float) -> None:
        """呼叫時要握著 `_lock`。"""
        if self._timer is None:
            self._timer = threading.Timer(wait, self._due)
            self._timer.daemon = True
            self._timer.start()

    def _due(self) -> None:
        with self._lock:
            self._timer = None
        self.flush()

    def flush(self) -> bool:
        """有還沒寫的就寫。寫不進去回 False，等一下自己再試。"""
        try:
            self._write()
        except Exception:  # noqa: BLE001 — 寫不進去不能影響看診畫面
            logging.debug("[存檔] %s 寫不進去", os.path.basename(self.path), exc_info=True)
            with self._lock:
                self._plan(RETRY)
            return False
        return True

    def _write(self) -> None:
        with self._writing:
            with self._lock:
                if not self._dirty:
                    return
                data = self._data
            try:
                atomic_write_json(self.path, data, indent=None, separators=(",", ":"))
            except Exception:
                self.failing = True
                raise
            with self._lock:
                self.failing = False
                self._seen = self._stamp()
                if self._data is data:           # 寫的時候又換過，就留給下一次
                    self._dirty = False
                if self._has_late:
                    self._drop_late()


def merged(path: str, empty: type[dict] | type[list]) -> MergedJson:
    """同一個路徑永遠是同一份。"""
    with _files_lock:
        if path not in _files:
            _files[path] = MergedJson(path, empty)
        return _files[path]


def flush_all(patience: float = 2.0) -> list[str]:
    """關閉、重新開啟以前：還沒寫的全部寫完。

    檔案剛好被別的程式（防毒、備份）鎖住時，`patience` 秒內一直重試；還是寫不進去就另存一份，下次開啟接回來。
    回傳連另存都不行的檔名（磁碟滿了），也留在紀錄裡。"""
    with _files_lock:
        files = list(_files.values())
    until = time.monotonic() + patience
    while (files := [one for one in files if not one.flush()]) and time.monotonic() < until:
        time.sleep(0.1)
    if files:
        logging.warning("[存檔] 關閉前寫不進原檔，另外存一份：%s", "、".join(os.path.basename(one.path) for one in files))
    left = [os.path.basename(one.path) for one in files if not one.leave_beside()]
    if left:
        logging.warning("[存檔] 關閉前寫不進去，最後幾秒的紀錄沒有存到：%s", "、".join(left))
    return left
