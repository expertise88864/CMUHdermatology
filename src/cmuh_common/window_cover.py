"""這一塊畫面是不是整個被別的視窗蓋住：蓋住時動畫可以先停（使用者 2026-12-31：看得到就一定要會動）。

只有一種情況算蓋住：上面有「一個」實心的視窗，把整塊完全遮起來（看診時多半是醫院系統）。
半透明的、有洞的、Windows 自己藏起來的、問不出來的，全部當作看得到——寧可多畫，不可以停著不動。
"""
from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes
from typing import Any, NamedTuple

_PREVIOUS, _ROOT = 3, 2                     # GW_HWNDPREV（往上一層）、GA_ROOT
_EXSTYLE = -20
_PER_MONITOR = -4                           # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
#: 畫面上看得穿的：分層、不擋滑鼠、直接交給顯示卡畫（可能是透明的）
_SEE_THROUGH = 0x00080000 | 0x00000020 | 0x00200000
_FRAME_BOUNDS, _CLOAKED = 9, 14
_MOST = 2000                                # 視窗疊了這麼多還沒走完：當作看得到


class Box(NamedTuple):
    left: int
    top: int
    right: int
    bottom: int

    def holds(self, other: Box) -> bool:
        return self.left <= other.left and self.top <= other.top and self.right >= other.right and self.bottom >= other.bottom


def _user32() -> Any:
    user32: Any = ctypes.WinDLL("user32")
    for name in ("GetWindow", "GetAncestor"):
        call = getattr(user32, name)
        call.argtypes, call.restype = (wintypes.HWND, wintypes.UINT), wintypes.HWND
    for name in ("IsWindowVisible", "IsIconic"):
        getattr(user32, name).argtypes = (wintypes.HWND,)
    user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.GetWindowRgnBox.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    return user32


def _solid_above(top: int) -> Iterator[Box]:
    """疊在 `top` 上面的每一個實心視窗，占了螢幕的哪一塊。"""
    user32, dwm = _user32(), ctypes.WinDLL("dwmapi")
    dwm.DwmGetWindowAttribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    dwm.DwmGetWindowAttribute.restype = ctypes.c_long
    hwnd, rect, hidden = user32.GetWindow(top, _PREVIOUS), wintypes.RECT(), wintypes.DWORD()
    for _ in range(_MOST):
        if not hwnd:
            return
        if (user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd) and not user32.GetWindowLongW(hwnd, _EXSTYLE) & _SEE_THROUGH
                and not user32.GetWindowRgnBox(hwnd, ctypes.byref(rect))            # 裁過形狀的視窗，長方形不等於實際蓋住的
                and dwm.DwmGetWindowAttribute(hwnd, _CLOAKED, ctypes.byref(hidden), ctypes.sizeof(hidden)) == 0 and not hidden.value
                and dwm.DwmGetWindowAttribute(hwnd, _FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)) == 0):
            yield Box(rect.left, rect.top, rect.right, rect.bottom)
        hwnd = user32.GetWindow(hwnd, _PREVIOUS)


@contextmanager
def _true_pixels() -> Iterator[None]:
    """這段期間位置都用螢幕真正的點。兩個螢幕縮放比例不同時，Tk 和 Windows 平常給的是換算過的數字，外框（DWM）卻不是，
    兩種混著比會把看得到的當成蓋住。（2026-12-31 實測：`LogicalToPhysicalPointForPerMonitorDPI` 在這裡不會換算。）"""
    user32: Any = ctypes.WinDLL("user32")
    switch = user32.SetThreadDpiAwarenessContext
    switch.argtypes, switch.restype = (ctypes.c_void_p,), ctypes.c_void_p
    before = switch(_PER_MONITOR)
    if not before:
        raise OSError("不能換成每個螢幕各自的點")
    try:
        yield
    finally:
        switch(before)


def _place(hwnd: int) -> Box:
    rect = wintypes.RECT()
    if not _user32().GetWindowRect(hwnd, ctypes.byref(rect)):
        raise OSError("問不到位置")
    return Box(rect.left, rect.top, rect.right, rect.bottom)


def covered(widget: tk.Misc) -> bool:
    """整塊都被另一個視窗蓋住。只能在畫面執行緒問；約 0.1 毫秒，每半秒問一次就好。"""
    if sys.platform != "win32":
        return False
    try:
        mine = widget.winfo_id()
        with _true_pixels():
            me = _place(mine)
            return any(above.holds(me) for above in _solid_above(_user32().GetAncestor(mine, _ROOT)))
    except (OSError, AttributeError, ValueError, tk.TclError):
        return False


__all__ = ["Box", "covered"]
