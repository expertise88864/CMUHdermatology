# -*- coding: utf-8 -*-
"""F9／F10 同意書：確認 HIS 真的好了就往下走，不固定停頓（使用者 2026-12-30）。

點擊和按鍵都是排進 HIS 自己的佇列、依序處理，所以不必等畫面重繪；真正要確認的是
「HIS 手上的事做完了沒」「選項真的選到了沒」「片語真的帶回了沒」。
"""
from __future__ import annotations

import ctypes
import logging
import time
from collections.abc import Callable
from typing import Any

from cmuh_common.his_text import _wm_gettext_timeout_ex, _wm_settext_timeout
from cmuh_common.his_window import enum_direct_children, send_message_timeout_ex
from cmuh_common.hotkey_state import check_stop

_WM_NULL, _BM_GETCHECK = 0x0000, 0x00F0


def wait_until(ready: Callable[[], Any], seconds: float, every: float = 0.02) -> bool:
    """每 `every` 秒看一次，好了就回 True，最多等 `seconds` 秒；F12 隨時可以停。"""
    end = time.monotonic() + seconds
    while True:
        check_stop()
        if ready():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(every)


def settle(hwnd: int, label: str, seconds: float = 3.0) -> bool:
    """等 HIS 做完手上的事：它要回到等訊息的狀態，才會回這個空訊息。沒回應就回 False（不可以往下走）。"""
    if wait_until(lambda: send_message_timeout_ex(hwnd, _WM_NULL, 0, 0, timeout_ms=300)[0], seconds):
        return True
    logging.warning("[%s] HIS %.0f 秒沒有回應 → 不往下走", label, seconds)
    return False


def _on(radio: int) -> bool:
    ok, state = send_message_timeout_ex(radio, _BM_GETCHECK, 0, 0, timeout_ms=300)
    return ok and state == 1


def radio_chosen(radio: int, group: list[int], label: str, seconds: float = 1.5) -> bool:
    """點了 `radio` 之後確認它真的被選到；沒有確認到就回 False（不可以送出）。

    整組都沒有回答誰被選到，也算沒有確認到（使用者 2026-12-30）；紀錄檔分開寫，才知道是點錯還是 HIS 改了。
    """
    if radio and wait_until(lambda: _on(radio), seconds):
        return True
    if any(_on(one) for one in group if one != radio):
        logging.warning("[%s] 選到的是別的選項 → 不往下走", label)
    else:
        logging.warning("[%s] 讀不到選項有沒有選到 → 不往下走", label)
    return False


def page_in_front(sheet: int, label: str) -> bool:
    """「開立電子」開的是最前面那一頁選到的項目，按之前再確認一次這一頁沒有被換掉。"""
    pages = enum_direct_children(ctypes.windll.user32.GetParent(sheet), "TTabSheet")
    if pages and pages[0] == sheet:             # 最前面的排第一
        return True
    logging.warning("[%s] 分頁被換掉了 → 不往下走", label)
    return False


def emptied(edit: int, label: str, seconds: float = 1.0) -> bool:
    """選片語之前欄位要是空的，之後有字才代表片語帶回了。HIS 又填進舊內容就再清一次；清不掉回 False。"""
    def empty() -> bool:
        text, read = _wm_gettext_timeout_ex(edit)
        if read and text.strip():
            _wm_settext_timeout(edit, "")
        return read and not text.strip()

    if wait_until(empty, seconds):
        return True
    logging.warning("[%s] 欄位清不掉 → 不往下走", label)
    return False


def came_back(edit: int, label: str, seconds: float = 1.0) -> bool:
    """片語帶回之後，原本清空的欄位要有字；一直是空的就回 False（不可以送出）。內容不寫進紀錄檔。"""
    def has_text() -> bool:
        text, read = _wm_gettext_timeout_ex(edit)
        return read and bool(text.strip())

    if wait_until(has_text, seconds):
        return True
    logging.warning("[%s] 片語視窗關了，但欄位還是空的 → 不往下走", label)
    return False
