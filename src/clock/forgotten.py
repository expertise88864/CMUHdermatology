# -*- coding: utf-8 -*-
"""忘了關的打卡設定視窗：視窗開著時背景不會打卡，太久沒有動就自己關掉。"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, time as clock_time
from typing import Any

from cmuh_common.clock_glance import DAYS

IDLE, IDLE_DUE = 300, 60        # 秒；正好在有勾的打卡時段時短一點
EVERY_MS = 20_000


def due(accounts: Sequence[Mapping[str, Any]], windows: Mapping[str, tuple[clock_time, clock_time]], now: datetime) -> bool:
    """現在是不是有人勾了、正在打卡的時段。"""
    return now.weekday() < 6 and any(
        start <= now.time() <= end and any(one.get("schedule", {}).get(f"{DAYS[now.weekday()]}_{name}") for one in accounts)
        for name, (start, end) in windows.items())


class Forgotten:
    """`check` 每 20 秒跑一次；有修改還沒儲存時不關，只提醒一次。"""

    def __init__(self, window: tk.Tk, windows: Mapping[str, tuple[clock_time, clock_time]], *, accounts: Callable[[], Sequence[Mapping[str, Any]]],
                 refresh: Callable[[], None], edited: Callable[[], bool], close: Callable[[], None], tell: Callable[[str, list[str]], object]) -> None:
        self.window, self.windows, self.accounts = window, windows, accounts
        self.refresh, self.edited, self.close, self.tell = refresh, edited, close, tell
        self.touched, self.told = time.monotonic(), False
        for event in ("<Key>", "<Button>", "<Motion>"):
            window.bind_all(event, self._touch, add="+")
        window.after(EVERY_MS, self._again)

    def _touch(self, _event: object = None) -> None:
        self.touched = time.monotonic()

    def _again(self) -> None:
        self.refresh()
        if not self.check(datetime.now(), time.monotonic() - self.touched):
            self.window.after(EVERY_MS, self._again)

    def check(self, now: datetime, idle: float) -> bool:
        """該關就關，回傳有沒有關。"""
        accounts = self.accounts()
        if not accounts or idle < (IDLE_DUE if due(accounts, self.windows, now) else IDLE):
            return False
        if not self.edited():
            logging.info("[autoclock] 設定視窗太久沒有動，自動關閉，回背景打卡")
            self.close()
            return True
        if not self.told:
            self.told = True
            self.tell("設定視窗開著時不會打卡", ["有修改還沒儲存。請按「儲存」，再關閉視窗。"])
        return False
