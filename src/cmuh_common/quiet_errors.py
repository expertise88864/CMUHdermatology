"""略過的錯誤留一行紀錄：哪裡、哪一種錯誤、第幾次。

程式有些地方失敗了可以照常往下走（視窗剛好關掉、圖示放不上去），但完全不記，之後查問題就沒有線索。
只記錯誤的種類和系統代碼，不記錯誤的內容：內容可能帶著視窗文字、檔名、病人資料。
"""
from __future__ import annotations

import logging
import sys
import threading

_lock = threading.Lock()
_seen: dict[tuple[str, str], int] = {}


def note(where: str) -> None:
    """在 `except` 裡呼叫。`where` 寫死在程式裡，不可以帶變數。同一處的同一種錯誤只在第 1、10、100…次記。"""
    try:
        error = sys.exc_info()[1]
        kind = type(error).__name__
        code = next((n for name in ("winerror", "errno") if isinstance(n := getattr(error, name, None), int)), None)
        if code is not None:
            kind += f" {code}"
        with _lock:
            times = _seen[where, kind] = _seen.get((where, kind), 0) + 1
        if str(times).strip("0") == "1":
            logging.getLogger(__name__).info("[略過] %s：%s（第 %d 次）", where, kind, times)
    except Exception:
        return                                  # 留紀錄失敗不能變成新的問題
