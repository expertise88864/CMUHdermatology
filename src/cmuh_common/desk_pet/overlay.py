# -*- coding: utf-8 -*-
"""熱鍵動作執行期間把桌面寵物的視窗全部藏起來(外審 2026-12-04 P1)。

為什麼:部分熱鍵是「確認螢幕上那一點屬於 HIS 欄位 → 實體點擊 → Ctrl+A → 打字」,
還有的是擷取螢幕像素(轉診預掛表格、照光卡號 OCR)。寵物會動,若在確認之後、點擊之前
爬到那一點,點擊就會落在寵物身上(寵物不搶焦點 → 焦點留在 HIS 上一個欄位,值打錯欄);
寵物的深色輪廓也會被當成表格文字。所以熱鍵動作一開始就把寵物、食物、毛孔、寵物對話框
都藏起來,做完才放回來。

藏不好(主執行緒卡住 0.5 秒以上)時 hidden() 給 False,呼叫端中止這次熱鍵,不冒險點擊/取樣。
F8(快速輸入)不經過這裡:它只對「當下焦點」打字,藏掉正在用的寵物對話框反而會讓焦點跳走。

執行緒安全:熱鍵動作跑在背景執行緒,藏起來只用 Win32(ShowWindowAsync / IsWindowVisible),
不碰 Tk。主執行緒的動畫看到 suspended 就暫停,不會在藏起來的期間把視窗叫回來。

[外審 2026-12-04 第 3 輪] 放回來【不】從背景執行緒非同步送出:那樣「放回」會排在視窗的
訊息佇列裡,下一個熱鍵若剛好在它生效前開始,會看到寵物仍藏著就放行,接著寵物冒出來。
改成 resume() 只記下「待放回」,由主執行緒(寵物動畫 tick)在鎖內同步 ShowWindow;
suspend() 也拿同一把鎖,所以兩者不會交錯:放回已完成 → suspend 看到看得見、照常藏並等;
還沒放回 → suspend 把待放回清單收回來,視窗本來就藏著。

Win32 函式用自己的 WinDLL 實例綁定,不改 ctypes.windll.user32 共用函式物件的 argtypes。
"""
from __future__ import annotations

import contextlib
import logging
import threading
import time

_SW_HIDE = 0
_SW_SHOWNOACTIVATE = 4
HIDE_WAIT_S = 0.5

_U32 = None


def _user32():
    global _U32
    if _U32 is not None:
        return _U32
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        for name in ("IsWindow", "IsWindowVisible", "ShowWindowAsync", "ShowWindow"):
            fn = getattr(u, name)
            fn.argtypes = [wintypes.HWND] + ([ctypes.c_int] if name.startswith("Show") else [])
            fn.restype = wintypes.BOOL
        _U32 = u
        return u
    except Exception:  # noqa: BLE001
        return None


class OverlayGuard:
    def __init__(self) -> None:
        # RLock:主執行緒在 restore_pending() 持鎖 ShowWindow 時,視窗訊息可能回頭呼叫 register()
        self._lock = threading.RLock()
        self._hwnds: set = set()
        self._count = 0
        self._hidden_by_us: set = set()
        self._pending_restore: set = set()

    def register(self, hwnd: int) -> None:
        if hwnd:
            with self._lock:
                self._hwnds.add(int(hwnd))

    def unregister(self, hwnd: int) -> None:
        h = int(hwnd or 0)
        with self._lock:
            self._hwnds.discard(h)
            self._hidden_by_us.discard(h)
            self._pending_restore.discard(h)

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
            if u is None:
                # 沒有 Win32(非 Windows):也不會有寵物視窗
                return not self._hwnds
            if self._count == 1:
                # 上一次還沒放回的視窗本來就藏著:收回來,這次做完再一起放回
                hidden = set(self._pending_restore)
                self._pending_restore = set()
                for h in self._hwnds:
                    try:
                        if u.IsWindow(h) and u.IsWindowVisible(h):
                            hidden.add(h)
                            u.ShowWindowAsync(h, _SW_HIDE)
                    except Exception:  # noqa: BLE001
                        logging.debug("[桌面寵物] 暫時藏視窗失敗", exc_info=True)
                self._hidden_by_us = hidden
        deadline = time.monotonic() + wait
        while not self._none_visible(u):
            if time.monotonic() >= deadline:
                logging.warning("[桌面寵物] 熱鍵開始時寵物視窗沒能在 %.1f 秒內藏好", wait)
                return False
            time.sleep(.01)
        return True

    def resume(self) -> None:
        """熱鍵做完:只記下待放回,實際放回由主執行緒的 restore_pending() 做。"""
        with self._lock:
            if self._count == 0:
                return
            self._count -= 1
            if self._count:
                return
            self._pending_restore |= self._hidden_by_us
            self._hidden_by_us = set()

    def restore_pending(self) -> None:
        """主執行緒(擁有這些視窗的執行緒)呼叫:沒有熱鍵在跑時把藏起來的視窗同步放回。

        在鎖內同步 ShowWindow → 放回完成前 suspend() 進不來;放回後 suspend() 一定看得到。"""
        u = _user32()
        with self._lock:
            if self._count or not self._pending_restore or u is None:
                return
            pending, self._pending_restore = self._pending_restore, set()
            for h in pending:
                try:
                    if u.IsWindow(h):
                        u.ShowWindow(h, _SW_SHOWNOACTIVATE)
                except Exception:  # noqa: BLE001
                    logging.debug("[桌面寵物] 放回視窗失敗", exc_info=True)

    @contextlib.contextmanager
    def admit(self):
        """主執行緒要建立「會自己冒出來」的新視窗(例如籤卡)時用:

            with GUARD.admit() as ok:
                if ok: 建立視窗並 register(...)

        持鎖期間熱鍵的 suspend() 進不來 → 建好、登記好之後 suspend 一定看得到它、會把它藏起來;
        ok 為 False = 熱鍵正在進行,不要建立(等下一輪再說)。[外審 2026-12-04 第 2 批 P1]"""
        with self._lock:
            yield self._count == 0

    @contextlib.contextmanager
    def hidden(self):
        """with GUARD.hidden() as ok: —— ok 為 False 時寵物還看得見,呼叫端要中止。"""
        ok = self.suspend()
        try:
            yield ok
        finally:
            self.resume()

    @contextlib.contextmanager
    def shown(self):
        """在 hidden() 裡面：等使用者選東西的時候先讓寵物出來，離開時再藏好。

            with GUARD.shown() as away: 等使用者
            if not away(): 中止            # 寵物還看得見，不能點 HIS

        離開時一定會再藏一次（中途例外也一樣），和外面的 hidden() 才對得起來。"""
        hidden = [False]
        with self._lock:
            ours = self._count > 0
        if ours:
            self.resume()
        try:
            yield lambda: hidden[0]
        finally:
            hidden[0] = self.suspend() if ours else True


GUARD = OverlayGuard()
