# -*- coding: utf-8 -*-
"""休閒模式的小遊戲 → 桌面寵物的事件通道（使用者 2026-12-04：小遊戲贏了小蟎會一起慶祝）。

遊戲只呼叫 emit()，寵物有開才會收到;沒有人訂閱時什麼都不做。
都在 Tk 主執行緒上呼叫;任何訂閱者出錯都不影響遊戲本身。
"""
from __future__ import annotations

import logging
from typing import Callable

_listeners: list = []


def subscribe(fn: Callable[[str, dict], None]) -> None:
    if fn not in _listeners:
        _listeners.append(fn)


def unsubscribe(fn: Callable[[str, dict], None]) -> None:
    try:
        _listeners.remove(fn)
    except ValueError:
        pass


def emit(kind: str, **info) -> None:
    """kind:"minesweeper" / "gomoku"。info:counted(沒用提示)、record(破紀錄)、level、streak。"""
    for fn in list(_listeners):
        try:
            fn(kind, dict(info))
        except Exception:  # noqa: BLE001 — 寵物出錯不能影響遊戲
            logging.debug("[小遊戲事件] 訂閱者處理失敗", exc_info=True)
