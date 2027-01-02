"""會診輪詢的兩個判斷：這幾張會診是不是已經寄過，讀不到清單的信多久寄一封。"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from typing import Any

from .atomic_io import atomic_write_json, safe_load_json

EVERY = 3600.0              # 清單一直讀不到：第一封馬上寄，之後最多每小時一封（使用者定案 2027-01-02）
DAYS_BACK = 3               # 寄出後還沒記下來就結束的，往前找幾天


def already_mailed(ledger: Any, keys_on: Callable[[datetime], Iterable[str]], now: datetime) -> str:
    """「delivered」：這幾張會診的信確定寄到了；「open」：還在寄、或還不知道有沒有寄到（最多 24 小時，回查會結案）；空的：還沒寄。

    鑰匙裡有日期：晚上寄到、程式在記下來之前就結束的，隔天早上算出來是另一把，所以也看前幾天的。
    帳本讀不到時照常寄，寧可多寄一封。"""
    if ledger is None:
        return ""
    try:
        days = [tuple(keys_on(now - timedelta(days=back))) for back in range(DAYS_BACK + 1)]
        if any(ledger.occurrence_delivered(keys) for keys in days):
            return "delivered"
        return "open" if any(ledger.served_occurrence_keys(keys) for keys in days) else ""
    except Exception:
        logging.warning("[poll] 查不出這幾張會診寄過沒有，照常寄", exc_info=True)
        return ""


class Unreadable:
    """清單讀不到的通知：存在檔案裡，重開程式也不會重新算。"""

    def __init__(self, path: str, now: Callable[[], float] = time.time) -> None:
        self._path, self._now = path, now

    def due(self) -> bool:
        saved = safe_load_json(self._path, {})
        told = saved.get("told") if isinstance(saved, dict) else None
        if not isinstance(told, (int, float)):
            return True
        return not 0 <= self._now() - told < EVERY          # 時間在未來：電腦的時鐘調過，不能因此一直不寄

    def told(self) -> None:
        try:
            atomic_write_json(self._path, {"told": self._now()})
        except OSError:
            logging.warning("[poll] 存不了「已經通知過清單讀不到」，下一輪可能再寄一次", exc_info=True)
