"""小蟎的視窗用到的 Windows 小工具：滑鼠在哪、多久沒動、螢幕多大、哪個視窗在下面、搬視窗。

不是 Windows 或查不到時都安靜退回預設值。
"""
from __future__ import annotations

import logging
from typing import Optional

IDLE_CRAWL_SECS = 15.0       # 鍵盤滑鼠閒置這麼久才開始慢慢爬(使用者 2026-12-04)
IDLE_CRAWL_MAX = 30 * 60.0   # 閒置超過 30 分鐘(人不在)就停下來,省電


def _user32():
    try:
        import ctypes
        return ctypes.windll.user32
    except Exception:  # noqa: BLE001
        return None


_IDLE_API = None


def input_idle_seconds() -> Optional[float]:
    """距離最後一次鍵盤/滑鼠輸入幾秒(GetLastInputInfo);查不到回 None(當作有人在用,不爬)。
    綁在自己的 WinDLL 上,不動共用的 ctypes.windll.user32。"""
    global _IDLE_API
    try:
        import ctypes
        from ctypes import wintypes
        if _IDLE_API is None:
            class _LII(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
            u = ctypes.WinDLL("user32")
            k = ctypes.WinDLL("kernel32")
            u.GetLastInputInfo.argtypes = [ctypes.POINTER(_LII)]
            u.GetLastInputInfo.restype = wintypes.BOOL
            k.GetTickCount.argtypes = []
            k.GetTickCount.restype = wintypes.DWORD
            _IDLE_API = (u.GetLastInputInfo, k.GetTickCount, _LII)
        get_last, tick, lii = _IDLE_API
        info = lii()
        info.cbSize = ctypes.sizeof(lii)
        if not get_last(ctypes.byref(info)):
            return None
        return ((int(tick()) - int(info.dwTime)) & 0xFFFFFFFF) / 1000.0
    except Exception:  # noqa: BLE001
        return None


def user_away(idle: Optional[float]) -> bool:
    """有人在用電腦(或查不到)→ False;閒置 15 秒到 30 分鐘 → True(慢慢爬)。純函式。"""
    return idle is not None and IDLE_CRAWL_SECS <= idle < IDLE_CRAWL_MAX


def foreground_window() -> int:
    u = _user32()
    try:
        return int(u.GetForegroundWindow()) if u else 0
    except Exception:  # noqa: BLE001
        return 0


def restore_foreground(hwnd: int) -> None:
    u = _user32()
    if not u or not hwnd:
        return
    try:
        if u.IsWindow(hwnd) and int(u.GetForegroundWindow() or 0) != hwnd:
            u.SetForegroundWindow(hwnd)
    except Exception:  # noqa: BLE001
        logging.debug("[桌面寵物] 還原前景視窗失敗", exc_info=True)


def work_area() -> tuple:
    """主螢幕扣掉工作列的範圍 （left, top, right, bottom）。"""
    try:
        import ctypes
        from ctypes import wintypes
        rc = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
            return rc.left, rc.top, rc.right, rc.bottom
    except Exception:  # noqa: BLE001
        pass
    return 0, 0, 1280, 720


def free_edges(wa: tuple) -> tuple:
    """(左邊可以探頭, 右邊可以探頭):工作區的左右邊就是整個虛擬桌面的邊才算(旁邊沒有別的螢幕)。"""
    u = _user32()
    if u is None:
        return False, False
    try:
        vx, vw = int(u.GetSystemMetrics(76)), int(u.GetSystemMetrics(78))   # SM_XVIRTUALSCREEN / SM_CXVIRTUALSCREEN
        if vw <= 0:
            return False, False
        return wa[0] <= vx, wa[2] >= vx + vw
    except Exception:  # noqa: BLE001
        return False, False


def window_rect(hwnd: int) -> Optional[tuple]:
    """看得見、沒縮小的視窗 → (left, top, right, bottom);否則 None。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            return None
        rc = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(rc)):
            return None
        return rc.left, rc.top, rc.right, rc.bottom
    except Exception:  # noqa: BLE001
        return None


def window_top_below(x: int, y: int, own: set) -> Optional[tuple]:
    """放開寵物時，正下方最近、而且在那一點看得到的視窗上緣 → (hwnd, top);沒有回 None。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.WindowFromPoint.restype = wintypes.HWND
        u.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        u.GetAncestor.restype = wintypes.HWND
        found: list = []
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, _lp):
            h = int(hwnd or 0)
            if h and h not in own and u.GetWindowTextLengthW(h) > 0:
                r = window_rect(h)
                if r and r[2] - r[0] >= 150 and r[0] + 8 <= x <= r[2] - 8 and r[1] >= y - 2:
                    found.append((r[1], h))
            return True

        u.EnumWindows(proto(_cb), 0)
        for top, h in sorted(found):
            root = int(u.GetAncestor(u.WindowFromPoint(wintypes.POINT(x, top + 4)), 2) or 0)
            if root == h:
                return h, top
    except Exception:  # noqa: BLE001
        logging.debug("[桌面寵物] 找視窗上緣失敗", exc_info=True)
    return None


def destroy_quietly(widget) -> None:
    try:
        widget.destroy()
    except Exception:  # noqa: BLE001
        pass


def move_window(hwnd: int, x: int, y: int) -> bool:
    """搬視窗但不啟用它、維持置頂(SetWindowPos + SWP_NOACTIVATE)。比 Tk geometry 快很多。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = wintypes.BOOL
        # HWND_TOPMOST = -1;SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        return bool(u.SetWindowPos(hwnd, wintypes.HWND(-1), x, y, 0, 0, 0x0001 | 0x0010 | 0x0200))
    except Exception:  # noqa: BLE001
        return False


def button_down() -> bool:
    """滑鼠左鍵（左撇子是右鍵）現在按著；查不到當作按著。"""
    u = _user32()
    try:
        return bool(u.GetAsyncKeyState(2 if u.GetSystemMetrics(23) else 1) & 0x8000) if u else True
    except Exception:  # noqa: BLE001
        return True


def cursor_pos() -> Optional[tuple]:
    try:
        import ctypes
        from ctypes import wintypes
        pt = wintypes.POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return pt.x, pt.y
    except Exception:  # noqa: BLE001
        pass
    return None
