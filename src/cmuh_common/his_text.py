# -*- coding: utf-8 -*-
"""讀寫 HIS 欄位文字：一律帶逾時，HIS 卡住時放棄，不會把熱鍵一起拖死。

`_wm_gettext_timeout_ex` 會分辨「欄位是空的」和「這次沒讀到」；會影響寫入的判斷
要用這一支，沒讀到就停下來，不能當成空欄位。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import ctypes
import logging

from cmuh_common.his_window import send_message_timeout_ex as _send_message_timeout_ex

def _wm_settext_timeout(hwnd: int, text: str, timeout_ms: int = 2500) -> int:
    """WM_SETTEXT，但走 SendMessageTimeout(SMTO_ABORTIFHUNG)。

    [stability] 原本裸 SendMessageW(WM_SETTEXT) 對跨行程視窗是同步阻塞：醫院
    Delphi app 的 GUI 緒卡住(server roundtrip freeze / modal)時會無限期卡住
    hotkey 工作緒 → run_subsystem 的 finally 跑不到 → _subsystem_running 永遠
    True → 之後所有熱鍵失效。改走帶逾時的版本，最多等 timeout_ms 就放棄。
    透過 _send_message_timeout 傳「字串緩衝位址」(OS 會跨行程 marshal WM_SETTEXT)。
    回傳 LRESULT（成功為非 0）。"""
    try:
        buf = ctypes.create_unicode_buffer(text or "")
        addr = ctypes.cast(buf, ctypes.c_void_p).value or 0
        return int(_send_message_timeout(hwnd, 0x000C, 0, addr,
                                         timeout_ms=timeout_ms))  # WM_SETTEXT
    except Exception:
        logging.debug("_wm_settext_timeout 失敗 hwnd=%s", hwnd, exc_info=True)
        return 0


def _wm_gettext_timeout_ex(hwnd: int, timeout_ms: int = 2500):
    """同 _wm_gettext_timeout,但額外回傳「這次讀取有沒有成功」。回 (text, ok)。

    [2026-07-26 審查] 舊介面對【逾時/視窗凍住】與【欄位真的是空的】都回 ""——
    呼叫端無法區分,於是「讀不到」被當成「欄位是空的」而放行寫入(見 _set_療程_only
    的原值合理性檢查)。ok=False 代表「不知道欄位裡是什麼」,呼叫端該保守中止。
    """
    try:
        ok, n = _send_message_timeout_ex(hwnd, 0x000E, 0, 0,
                                         timeout_ms=timeout_ms)  # WM_GETTEXTLENGTH
        if not ok:
            return "", False
        try:
            n = int(n)
        except (TypeError, ValueError):
            n = 0
        if n <= 0:
            return "", True          # 真的是空欄位(訊息有回應)
        buf = ctypes.create_unicode_buffer(n + 1)
        addr = ctypes.cast(buf, ctypes.c_void_p).value or 0
        ok2, _ = _send_message_timeout_ex(hwnd, 0x000D, n + 1, addr,
                                          timeout_ms=timeout_ms)  # WM_GETTEXT
        if not ok2:
            return "", False
        return (buf.value or ""), True
    except Exception:
        logging.debug("_wm_gettext_timeout 失敗 hwnd=%s", hwnd, exc_info=True)
        return "", False


def _wm_gettext_timeout(hwnd: int, timeout_ms: int = 2500) -> str:
    """WM_GETTEXTLENGTH + WM_GETTEXT，走 SendMessageTimeout(SMTO_ABORTIFHUNG)。
    理由同 _wm_settext_timeout（避免讀文字時被凍住的醫院 app 永久阻塞）。
    無法區分「讀取失敗」與「空欄位」;需要區分請用 _wm_gettext_timeout_ex。"""
    return _wm_gettext_timeout_ex(hwnd, timeout_ms)[0]


def _send_message_timeout(hwnd: int, msg: int, wparam: int, lparam: int,
                           timeout_ms: int = 2000) -> int:
    """SendMessage with timeout — 防止對方視窗 hang 住卡死我們的 thread。
    SMTO_ABORTIFHUNG=0x0002 | SMTO_NORMAL=0x0000.

    [fix] 結果用 c_size_t（=DWORD_PTR，64 位元下 8 bytes）。原因：
    ctypes.windll.user32 是 process 全域共用物件，cmuh_common.abbrev_engine 的
    原生欄位取代會把 SendMessageTimeoutW.argtypes[6] 設成 POINTER(c_size_t)。
    一旦縮寫功能（使用者多半開著）碰過原生欄位，這裡若用 c_long → byref 型別
    不符 → ctypes.ArgumentError（症狀：F9/F10 點「局麻」radio 時整個流程當掉，
    且與螢幕解析度無關）。用 c_size_t 對「有設/沒設 argtypes」兩種情況都正確。"""
    return _send_message_timeout_ex(hwnd, msg, wparam, lparam,
                                    timeout_ms=timeout_ms)[1]
