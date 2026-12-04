# -*- coding: utf-8 -*-
"""熱鍵動作執行期間把桌面寵物的視窗全部藏起來(外審 2026-12-04 P1)。

為什麼:部分熱鍵是「確認螢幕上那一點屬於 HIS 欄位 → 實體點擊 → Ctrl+A → 打字」,
還有的是擷取螢幕像素(轉診預掛表格、照光卡號 OCR)。寵物會動,若在確認之後、點擊之前
爬到那一點,點擊就會落在寵物身上(寵物不搶焦點 → 焦點留在 HIS 上一個欄位,值打錯欄);
寵物的深色輪廓也會被當成表格文字。所以熱鍵動作一開始就把寵物、食物、毛孔、寵物對話框
都藏起來,做完才放回來。

藏不好(主執行緒卡住 0.5 秒以上)時 hidden() 給 False,呼叫端中止這次熱鍵,不冒險點擊/取樣。
F8(快速輸入)不經過這裡:它只對「當下焦點」打字,藏掉正在用的寵物對話框反而會讓焦點跳走。

執行緒安全:熱鍵動作跑在背景執行緒,這裡只用 Win32(ShowWindowAsync / IsWindowVisible),
不碰 Tk。主執行緒的動畫看到 suspended 就暫停,不會在藏起來的期間把視窗叫回來。
"""
from __future__ import annotations

import contextlib
import logging
import threading
import time

_SW_HIDE = 0
_SW_SHOWNOACTIVATE = 4
HIDE_WAIT_S = 0.5


def _user32():
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        for name in ("IsWindow", "IsWindowVisible", "ShowWindowAsync"):
            fn = getattr(u, name)
            fn.argtypes = [wintypes.HWND] + ([ctypes.c_int] if name == "ShowWindowAsync" else [])
            fn.restype = wintypes.BOOL
        return u
    except Exception:  # noqa: BLE001
        return None


class OverlayGuard:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hwnds: set = set()
        self._count = 0
        self._hidden_by_us: set = set()

    def register(self, hwnd: int) -> None:
        if hwnd:
            with self._lock:
                self._hwnds.add(int(hwnd))

    def unregister(self, hwnd: int) -> None:
        with self._lock:
            self._hwnds.discard(int(hwnd or 0))
            self._hidden_by_us.discard(int(hwnd or 0))

    @property
    def suspended(self) -> bool:
        with self._lock:
            return self._count > 0

    def _none_visible(self, u) -> bool:
        with self._lock:
            hwnds = list(self._hwnds)
        try:
            return not any(u.IsWindow(h) and u.IsWindowVisible(h) for h in hwnds)
        except Exception:  # noqa: BLE001
            return False

    def suspend(self, wait: float = HIDE_WAIT_S) -> bool:
        """藏起所有登記的視窗,最多等 wait 秒直到真的看不見(主執行緒要處理訊息才會藏)。

        回傳 True = 確認沒有任何寵物視窗看得見;False = 逾時或讀不到狀態。
        [外審 2026-12-04 第 2 輪] 呼叫端看到 False 必須中止要點擊或擷取螢幕的動作。"""
        u = _user32()
        with self._lock:
            self._count += 1
            nested = self._count > 1
            if u is None:
                # 沒有 Win32(非 Windows):也不會有寵物視窗
                return not self._hwnds
        if nested:
            deadline = time.monotonic() + wait
            while not self._none_visible(u):
                if time.monotonic() >= deadline:
                    return False
                time.sleep(.01)
            return True
        with self._lock:
            visible = set()
            for h in self._hwnds:
                try:
                    if u.IsWindow(h) and u.IsWindowVisible(h):
                        visible.add(h)
                        u.ShowWindowAsync(h, _SW_HIDE)
                except Exception:  # noqa: BLE001
                    logging.debug("[桌面寵物] 暫時藏視窗失敗", exc_info=True)
            self._hidden_by_us = visible
        deadline = time.monotonic() + wait
        while not self._none_visible(u):
            if time.monotonic() >= deadline:
                logging.warning("[桌面寵物] 熱鍵開始時寵物視窗沒能在 %.1f 秒內藏好", wait)
                return False
            time.sleep(.01)
        return True

    def resume(self) -> None:
        u = _user32()
        with self._lock:
            if self._count == 0:
                return
            self._count -= 1
            if self._count or u is None:
                return
            for h in self._hidden_by_us:
                try:
                    if u.IsWindow(h):
                        u.ShowWindowAsync(h, _SW_SHOWNOACTIVATE)
                except Exception:  # noqa: BLE001
                    logging.debug("[桌面寵物] 放回視窗失敗", exc_info=True)
            self._hidden_by_us = set()

    @contextlib.contextmanager
    def hidden(self):
        """with GUARD.hidden() as ok: —— ok 為 False 時寵物還看得見,呼叫端要中止。"""
        ok = self.suspend()
        try:
            yield ok
        finally:
            self.resume()


GUARD = OverlayGuard()
