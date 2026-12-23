"""右鍵選單開著時，點別的地方就收起來。

Windows 只在選單的程式是前景時才會自己收；寵物視窗不搶焦點（`WS_EX_NOACTIVATE`），
點到別的程式時選單收不到通知，會一直留在畫面上。所以自己看滑鼠：在選單外面按下就收。
選單開著時 Tk 的定時器照常執行，而且在同一條執行緒，才能用 `EndMenu`。
"""
from __future__ import annotations

import ctypes
import logging
import time
from collections.abc import Callable
from ctypes import wintypes
from typing import Any, Protocol

_EVERY_MS = 25
_AGAIN = 0.3                                # 收起來的那一下右鍵也會送到寵物身上，不能因此又打開
_LEFT, _RIGHT, _MIDDLE, _ESC = 0x01, 0x02, 0x04, 0x1B


class _Input(Protocol):
    def pressed(self) -> set[int]: ...
    def over_menu(self) -> bool: ...
    def close(self) -> None: ...


class _Windows:
    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32")
        self._user32.GetAsyncKeyState.restype = ctypes.c_short
        self._user32.WindowFromPoint.argtypes = [wintypes.POINT]
        self._user32.WindowFromPoint.restype = wintypes.HWND
        self._user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]

    def pressed(self) -> set[int]:
        """現在按著、或上次問過之後按過的鍵。"""
        return {key for key in (_LEFT, _RIGHT, _MIDDLE, _ESC) if self._user32.GetAsyncKeyState(key)}

    def over_menu(self) -> bool:
        spot, name = wintypes.POINT(), ctypes.create_unicode_buffer(16)
        self._user32.GetCursorPos(ctypes.byref(spot))
        self._user32.GetClassNameW(self._user32.WindowFromPoint(spot), name, len(name))
        return name.value == "#32768"                       # Windows 選單的視窗類別，子選單也是

    def close(self) -> None:
        self._user32.EndMenu()


class MenuWatch:
    """`show()` 顯示一個選單，關掉才返回；回傳有沒有真的打開。"""

    def __init__(self, root: Any, hands: Callable[[], _Input] = _Windows,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._root, self._hands, self._clock = root, hands, clock
        self._open, self._closed_at = False, float("-inf")
        self._held: set[int] = set()

    @property
    def ready(self) -> bool:
        """現在可不可以打開：還開著、或剛被這一下點擊收起來時不行。"""
        return not self._open and self._clock() - self._closed_at > _AGAIN

    def show(self, popup: Callable[[], None]) -> None:
        self._open, job = True, None
        try:
            hands = self._hands()
            self._held = hands.pressed()                    # 打開選單的那一下右鍵可能還按著
            job = self._root.after(_EVERY_MS, lambda: self._look(hands))
        except Exception:  # noqa: BLE001  非 Windows：照系統原本的方式收
            logging.debug("[桌面寵物] 不能偵測選單外的點擊", exc_info=True)
        try:
            popup()
        finally:
            self._open, self._closed_at = False, self._clock()
            if job is not None:
                self._root.after_cancel(job)

    def _look(self, hands: _Input) -> None:
        if not self._open:
            return
        now = hands.pressed()
        new, self._held = now - self._held, now
        if _ESC in new or (new and not hands.over_menu()):
            hands.close()
            return
        self._root.after(_EVERY_MS, lambda: self._look(hands))
