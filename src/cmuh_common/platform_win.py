# -*- coding: utf-8 -*-
"""Windows 平台工具。搬自原主程式 line 672-705、8748-8763。"""
import contextlib
import ctypes
import logging
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from ctypes import wintypes
from dataclasses import dataclass

from cmuh_common.paths import is_frozen

# GetSystemMetrics 索引（multi-monitor 用）
_SM_CXSCREEN = 0          # 主螢幕寬（實體像素）
_SM_CYSCREEN = 1          # 主螢幕高
_SM_CMONITORS = 80        # 螢幕數量
_SM_XVIRTUALSCREEN = 76   # 虛擬桌面左上角 X（副螢幕在左/上方時為負）
_SM_YVIRTUALSCREEN = 77   # 虛擬桌面左上角 Y
_SM_CXVIRTUALSCREEN = 78  # 虛擬桌面總寬（含所有螢幕）
_SM_CYVIRTUALSCREEN = 79  # 虛擬桌面總高
_SHELL_EXECUTE_SUCCESS_MIN = 32
_MONITORINFOF_PRIMARY = 0x00000001
_DISPLAY_DEVICE_MIRRORING_DRIVER = 0x00000008
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010


@dataclass(frozen=True, slots=True)
class MonitorRect:
    left: int
    top: int
    width: int
    height: int
    is_primary: bool = False

    @property
    def area(self) -> int:
        return self.width * self.height


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


class _DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("DeviceName", wintypes.WCHAR * 32),
        ("DeviceString", wintypes.WCHAR * 128),
        ("StateFlags", wintypes.DWORD),
        ("DeviceID", wintypes.WCHAR * 128),
        ("DeviceKey", wintypes.WCHAR * 128),
    ]


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _shell_execute_succeeded(result) -> bool:
    try:
        return int(result) > _SHELL_EXECUTE_SUCCESS_MIN
    except (TypeError, ValueError):
        return False


def _show_admin_relaunch_error(result) -> None:
    message = (
        "無法以系統管理員身分重新啟動程式。\n\n"
        "請在 UAC 視窗按「是」，或右鍵程式後選擇「以系統管理員身分執行」。\n"
        f"Windows 錯誤碼：{result}"
    )
    try:
        ctypes.windll.user32.MessageBoxW(
            0, message, "程式啟動失敗", 0x10 | 0x1000,
        )
    except Exception:
        logging.error(message)


def run_as_admin() -> None:
    """若非管理員則以 UAC 提權重啟（會 sys.exit(0) 結束本進程）。"""
    if is_admin():
        return
    try:
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, _admin_relaunch_params(sys.argv), None, 1
        )
    except Exception as e:
        logging.error("run_as_admin 失敗: %s", e)
        _show_admin_relaunch_error(type(e).__name__)
        return
    if not _shell_execute_succeeded(result):
        logging.error("run_as_admin ShellExecuteW 失敗: %s", result)
        _show_admin_relaunch_error(result)
        return
    sys.exit(0)


def _admin_relaunch_params(argv=None, *, frozen=None) -> str:
    """Build ShellExecuteW params with Windows-safe quoting.

    [2026-07-27 review] .exe(PyInstaller frozen)模式下 sys.executable 就是程式本身，
    argv[0] 也是同一個 exe —— 全部帶進 params 會變成
    `app.exe "C:\\...\\app.exe" --background`，把自己的路徑當成第一個引數傳給自己。
    `paths.restart_self` 早就分兩種模式處理(frozen 時 `[sys.executable] + args`)，
    這裡沿用同一條規則以免兩處行為不一致。
    (目前 repo 沒有 .spec / 打包腳本，實務上跑 .pyw；此為與既有模式對齊的一致性修正。)
    """
    args = list(argv if argv is not None else sys.argv)
    # ★[外審 P1-02] UAC 提權也要走固定 launcher★
    #   `sys.argv[0]` 在 runpy 之後是 `versions/<V1>/src/main.py`。
    #   使用者按下「是」的那一刻若 current.txt 已切到 V2,提權後的行程
    #   仍然跑 V1,而且不會再讀一次指標、也不會重跑開機復原。
    #   這與已修好的 `restart_self()` 是同一個問題,只是漏了這條路。
    #   ★只有拿到【通過驗證的】固定 launcher 才替換★ 沒釘住(過渡期、直接跑
    #   src、測試明確傳 argv)一律照舊 —— 否則會把呼叫端指定的第一個引數蓋掉。
    if args and not (is_frozen() if frozen is None else frozen):
        try:
            from cmuh_common.paths import pinned_launcher
            _pinned = pinned_launcher()
            if _pinned:
                args[0] = _pinned
        except Exception:  # noqa: BLE001  取不到就照舊,不可以擋住提權
            pass
    if is_frozen() if frozen is None else frozen:
        args = args[1:]
    return subprocess.list2cmdline(args)


def set_dpi_awareness() -> None:
    """設定 DPI 感知為「系統層級」(System-DPI-aware)。

    [2026-06-05] 由 per-monitor(2) 改為 system(1)。原因:本套件 UI 走 Tkinter,而 Tk
    不會處理 WM_DPICHANGED —— 在 per-monitor 模式下,視窗被搬到「與主螢幕不同 DPI」的
    副螢幕時不會重新縮放,版面就會跑掉(家用 4K 主 + HD 副最明顯)。改成 system-aware
    後,Windows 會自動 bitmap 縮放整個視窗到副螢幕的 DPI(略軟但版面正確不破)。
    主螢幕的實體像素座標在兩種模式下相同,故 F 鍵座標式自動化不受影響;診間若是兩個
    同解析度 HD 螢幕則完全無差異。
    """
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()  # 舊 API,等效 system-aware
        except Exception:
            pass


def _display_device_is_mirror_driver(user32, device_name: str) -> bool:
    """Return true only when Windows explicitly marks a display as mirrored."""
    enum_devices = getattr(user32, "EnumDisplayDevicesW", None)
    if not callable(enum_devices):
        return False
    try:
        device = _DISPLAY_DEVICEW()
        device.cb = ctypes.sizeof(device)
        if not enum_devices(device_name, 0, ctypes.byref(device), 0):
            return False
        return bool(int(device.StateFlags) & _DISPLAY_DEVICE_MIRRORING_DRIVER)
    except Exception:
        return False


def _display_device_has_physical_monitor_id(user32, device_name: str) -> bool | None:
    """Return physical PnP status when the driver exposes a child monitor ID."""
    enum_devices = getattr(user32, "EnumDisplayDevicesW", None)
    if not callable(enum_devices):
        return None
    try:
        device = _DISPLAY_DEVICEW()
        device.cb = ctypes.sizeof(device)
        if not enum_devices(device_name, 0, ctypes.byref(device), 0):
            return None
        device_id = str(device.DeviceID or "").upper()
        if not device_id:
            return None
        return device_id.startswith("MONITOR\\")
    except Exception:
        return None


def get_active_physical_monitors() -> list[MonitorRect]:
    """Enumerate active desktop monitors, excluding mirror display drivers."""
    if os.name != "nt":
        return []
    try:
        user32 = ctypes.windll.user32
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL,
            wintypes.HANDLE,
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.RECT),
            wintypes.LPARAM,
        )
        monitors = []

        def _collect(hmonitor, _hdc, _rect, _data):
            info = _MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(info)
            if not user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
                return True
            if _display_device_is_mirror_driver(user32, info.szDevice):
                return True
            if _display_device_has_physical_monitor_id(user32, info.szDevice) is False:
                return True
            rect = info.rcMonitor
            width = int(rect.right - rect.left)
            height = int(rect.bottom - rect.top)
            if width > 0 and height > 0:
                monitors.append(MonitorRect(
                    left=int(rect.left),
                    top=int(rect.top),
                    width=width,
                    height=height,
                    is_primary=bool(int(info.dwFlags) & _MONITORINFOF_PRIMARY),
                ))
            return True

        callback = callback_type(_collect)
        if not user32.EnumDisplayMonitors(None, None, callback, 0):
            return []
        return sorted(
            monitors,
            key=lambda item: (not item.is_primary, item.left, item.top),
        )
    except Exception:
        logging.debug("Unable to enumerate active physical monitors", exc_info=True)
        return []


def choose_preferred_monitor(monitors) -> MonitorRect | None:
    """Prefer the primary monitor; fall back to the largest available.

    [2026-07-08 使用者需求] 改為「主螢幕優先」（原本偏好最大的副螢幕）：診間主程式要在
    主螢幕開啟，不要切到副螢幕。此函式只被主視窗/開場 splash 的定位使用。"""
    rows = [m for m in monitors if isinstance(m, MonitorRect) and m.area > 0]
    if not rows:
        return None
    primary = [m for m in rows if m.is_primary]
    candidates = primary or rows
    return sorted(candidates, key=lambda m: (-m.area, m.left, m.top))[0]


def get_preferred_monitor_rect() -> MonitorRect | None:
    """Return the preferred monitor for opening the main desktop window."""
    return choose_preferred_monitor(get_active_physical_monitors())


def _tk_toplevel_hwnd(root) -> int:
    """Return Tk's outermost HWND so SetWindowPos moves the framed window."""
    hwnd = int(root.winfo_id())
    if os.name != "nt":
        return hwnd
    try:
        user32 = ctypes.windll.user32
        for _ in range(8):
            parent = int(user32.GetParent(hwnd) or 0)
            if not parent:
                break
            hwnd = parent
    except Exception:
        logging.debug("Unable to resolve Tk top-level HWND", exc_info=True)
    return hwnd


def move_tk_window_to_monitor(root, monitor: MonitorRect) -> bool:
    """Move a Tk window to exact virtual-desktop coordinates."""
    try:
        root.update_idletasks()
        if os.name == "nt":
            hwnd = _tk_toplevel_hwnd(root)
            if hwnd and ctypes.windll.user32.SetWindowPos(
                hwnd,
                0,
                monitor.left,
                monitor.top,
                monitor.width,
                monitor.height,
                _SWP_NOZORDER | _SWP_NOACTIVATE,
            ):
                return True
    except Exception:
        logging.debug("Unable to position Tk window with SetWindowPos", exc_info=True)
    try:
        root.geometry(
            f"{monitor.width}x{monitor.height}"
            f"{monitor.left:+d}{monitor.top:+d}"
        )
        return True
    except Exception:
        logging.debug("Unable to position Tk window with geometry", exc_info=True)
        return False


def place_tk_window_on_preferred_monitor(
    root,
    *,
    fallback_geometry: str = "1280x720",
) -> MonitorRect | None:
    """Move a Tk window to a real secondary display when available and maximize."""
    monitor = get_preferred_monitor_rect()
    moved = monitor is not None and move_tk_window_to_monitor(root, monitor)
    if not moved:
        try:
            root.geometry(fallback_geometry)
        except Exception:
            logging.debug("Unable to apply fallback Tk geometry", exc_info=True)
    try:
        if root.state() != "withdrawn":
            root.state("zoomed")
    except Exception:
        logging.debug("Unable to maximize Tk window", exc_info=True)
    return monitor


def toplevel_hwnd(tk_window) -> int:
    """Tk 視窗最外層的 HWND；拿不到時回 0。

    用 GetAncestor(GA_ROOT)：沒有外框的視窗用 GetParent 往上找會找到桌面。
    """
    try:
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        user32.GetAncestor.restype = wintypes.HWND
        wid = tk_window.winfo_id()
        return int(user32.GetAncestor(wid, 2) or wid)
    except Exception:
        return 0


def set_no_activate(tk_window) -> bool:
    """點了不會變成作用中的視窗、不出現在 Alt+Tab（WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW）。"""
    try:
        user32 = ctypes.windll.user32
        long_ptr = ctypes.c_ssize_t
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = long_ptr
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr]
        set_long.restype = long_ptr
        hwnd = toplevel_hwnd(tk_window)
        if not hwnd:
            return False
        set_long(hwnd, -20, get_long(hwnd, -20) | 0x08000000 | 0x00000080)
        return True
    except Exception:
        logging.debug("設定視窗不搶焦點失敗", exc_info=True)
        return False


class _WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    ]


_SW_SHOWNORMAL, _SW_SHOWMINIMIZED, _SW_SHOWMAXIMIZED = 1, 2, 3
_WPF_RESTORETOMAXIMIZED = 2


def read_window_place(tk_window) -> tuple[tuple[int, int, int, int], bool] | None:
    """（沒有放到最大時的左, 上, 右, 下；是否最大化）。縮小中也讀得到縮小前的樣子。"""
    placement = _WINDOWPLACEMENT(length=ctypes.sizeof(_WINDOWPLACEMENT))
    try:
        user32 = ctypes.windll.user32
        user32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
        if not user32.GetWindowPlacement(toplevel_hwnd(tk_window), ctypes.byref(placement)):
            return None
    except Exception:
        logging.debug("讀不到視窗位置", exc_info=True)
        return None
    rect = placement.rcNormalPosition
    maximised = placement.showCmd == _SW_SHOWMAXIMIZED or (
        placement.showCmd == _SW_SHOWMINIMIZED and bool(placement.flags & _WPF_RESTORETOMAXIMIZED))
    return (rect.left, rect.top, rect.right, rect.bottom), maximised


def set_window_place(tk_window, place: tuple[int, int, int, int], maximised: bool) -> bool:
    """放回 `read_window_place` 讀到的樣子；最大化時會放在原本那個螢幕。"""
    placement = _WINDOWPLACEMENT(length=ctypes.sizeof(_WINDOWPLACEMENT),
                                 showCmd=_SW_SHOWMAXIMIZED if maximised else _SW_SHOWNORMAL,
                                 rcNormalPosition=wintypes.RECT(*place))
    try:
        user32 = ctypes.windll.user32
        user32.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
        return bool(user32.SetWindowPlacement(toplevel_hwnd(tk_window), ctypes.byref(placement)))
    except Exception:
        logging.debug("放不回視窗位置", exc_info=True)
        return False


def _monitor_info(handle) -> _MONITORINFOEXW | None:
    info = _MONITORINFOEXW()
    info.cbSize = ctypes.sizeof(info)
    user32 = ctypes.windll.user32
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
    return info if user32.GetMonitorInfoW(handle, ctypes.byref(info)) else None


def work_area(tk_window) -> tuple[int, int, int, int]:
    """不含工作列的範圍（左, 上, 右, 下）：視窗看得見時是它所在的螢幕，否則是主螢幕。"""
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HMONITOR
        shown = bool(tk_window.winfo_viewable())
        info = _monitor_info(user32.MonitorFromWindow(toplevel_hwnd(tk_window) if shown else None, 2 if shown else 1))
        if info is not None:
            rect = info.rcWork
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        logging.debug("查不到螢幕的可用範圍", exc_info=True)
    return 0, 0, tk_window.winfo_screenwidth(), tk_window.winfo_screenheight() - 48


def get_monitor_count() -> int:
    """螢幕數量（偵測不到時回 1）。"""
    if os.name != 'nt':
        return 1
    monitors = get_active_physical_monitors()
    if monitors:
        return len(monitors)
    try:
        return max(1, int(ctypes.windll.user32.GetSystemMetrics(_SM_CMONITORS)))
    except Exception:
        return 1


def get_primary_monitor_size() -> tuple:
    """主螢幕實體像素 (width, height)。偵測失敗時回 (0, 0)。

    注意：在多螢幕環境，這回的是「主螢幕」而非虛擬桌面 —
    座標式自動化(寫死 1920×1080 座標、像素判斷)都以主螢幕為基準。
    """
    if os.name != 'nt':
        return (0, 0)
    try:
        u = ctypes.windll.user32
        return (int(u.GetSystemMetrics(_SM_CXSCREEN)),
                int(u.GetSystemMetrics(_SM_CYSCREEN)))
    except Exception:
        return (0, 0)


def get_virtual_screen_rect() -> tuple:
    """整個虛擬桌面(涵蓋所有螢幕)的 (left, top, width, height)。

    left/top 在副螢幕位於主螢幕左方/上方時會是「負值」。
    用於需要橫跨所有螢幕的 overlay(例：重開機倒數警示)。
    偵測失敗時退回主螢幕大小。
    """
    if os.name == 'nt':
        try:
            u = ctypes.windll.user32
            x = int(u.GetSystemMetrics(_SM_XVIRTUALSCREEN))
            y = int(u.GetSystemMetrics(_SM_YVIRTUALSCREEN))
            w = int(u.GetSystemMetrics(_SM_CXVIRTUALSCREEN))
            h = int(u.GetSystemMetrics(_SM_CYVIRTUALSCREEN))
            if w > 0 and h > 0:
                return (x, y, w, h)
        except Exception:
            pass
    pw, ph = get_primary_monitor_size()
    return (0, 0, pw or 1920, ph or 1080)


def foreground_window_on_primary() -> bool:
    """前景視窗的中心點是否落在「主螢幕」範圍內。

    座標式自動化(scheduler 的 F3/F4/F10/F11)寫死了主螢幕座標，
    若使用者把醫院系統視窗拖到副螢幕，點擊會打到主螢幕的錯誤位置。
    本函式作為執行前的安全守衛。

    設計為 fail-open：單螢幕、偵測不到、或任何例外，一律回 True(不阻擋)，
    只有在「明確判定前景視窗中心不在主螢幕」時才回 False。
    """
    if os.name != 'nt':
        return True
    try:
        u = ctypes.windll.user32
        if get_monitor_count() <= 1:
            return True
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return True
        rect = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        prim_w, prim_h = get_primary_monitor_size()
        if prim_w <= 0 or prim_h <= 0:
            return True
        cx = (rect.left + rect.right) // 2
        cy = (rect.top + rect.bottom) // 2
        return (0 <= cx < prim_w) and (0 <= cy < prim_h)
    except Exception:
        return True


def set_app_user_model_id(app_id: str = "CMUH.Dermatology.OutpatientTools.1") -> None:
    """Windows 工作列 / Alt+Tab 使用獨立 AppID。"""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def get_idle_duration() -> float:
    """系統閒置秒數。搬自原主程式 line 1036-1048，供自動重開機判斷。

    [review C2 2026-06-12] GetTickCount 回繞修正：ctypes 預設 restype=c_int(signed)，
    開機 24.8 天後 tick 高位元為 1 → 回傳負值 → millis 變大負數 → 閒置秒數永遠 <0
    → 「閒置自動重開機」永遠不觸發(而正是因為沒重開機才會走到這一步，形成死循環，
    需手動重開才能解)。與 hotkey_guardian.system_idle_seconds 相同的 &0xFFFFFFFF
    無號 32-bit 環算術(同檔早已修過同款 bug)。"""
    if os.name != 'nt':
        return 0.0
    lii = _LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    tick = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    millis = (tick - lii.dwTime) & 0xFFFFFFFF
    return millis / 1000.0


def tick_delta(tick_now: int, tick_then: int) -> int:
    """GetTickCount 為 32 位元、約 49.7 天回繞 → 無號差值（回繞後仍正確）。

    [P2-06 第三刀 2026-07-31] 從 main.py 搬入 —— 本模組已經有
    `get_idle_duration()`／`_LASTINPUTINFO`，同一族。
    """
    return (tick_now - tick_then) & 0xFFFFFFFF


def bring_up_window(title_starts: str) -> bool:
    """把別的程序已經開著的視窗叫到前面（使用者 2026-12-28：再點一次圖示就看得到）。找不到回 False。"""
    found: list[int] = []
    try:
        user32 = ctypes.WinDLL("user32")
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def look(hwnd, _data):
            text = ctypes.create_unicode_buffer(260)
            user32.GetWindowTextW(wintypes.HWND(hwnd), text, 260)
            kind = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(wintypes.HWND(hwnd), kind, 64)
            if text.value.startswith(title_starts) and kind.value == "TkTopLevel" and user32.IsWindowVisible(wintypes.HWND(hwnd)):
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(proto(look), 0)
        if not found:
            return False
        window = wintypes.HWND(found[0])
        if user32.IsIconic(window):
            user32.ShowWindowAsync(window, 9)            # SW_RESTORE；用 Async，對方正忙也不會卡住這邊
        user32.SetForegroundWindow(window)
        return True
    except Exception:
        logging.debug("叫不出已經開著的視窗", exc_info=True)
        return False


def process_age() -> float:
    """這個程式打開多久了（秒）；讀不到回 0。"""
    try:
        import psutil
        return max(0.0, time.time() - psutil.Process().create_time())
    except Exception:
        logging.debug("讀不到程式的開始時間", exc_info=True)
        return 0.0


def started_by_task() -> bool:
    """這個程式是不是由 Windows 工作排程（開機自動啟動）打開的；使用者自己點的回 False。"""
    try:
        import psutil
        parent = psutil.Process().parent()
        return parent is not None and parent.name().lower() in ("svchost.exe", "taskeng.exe", "taskhostw.exe")
    except Exception:
        logging.debug("看不出是誰打開程式的", exc_info=True)
        return False


_NORMAL_PRIORITY, _BELOW_NORMAL_PRIORITY = 0x20, 0x4000
_giving_way_lock = threading.Lock()
_giving_way = 0
_lowered = False


def _priority(change_to: int = 0) -> int:
    """這支程式現在的優先等級；`change_to` 有給就改。問不到回 0。"""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetPriorityClass.argtypes, kernel.GetPriorityClass.restype = [wintypes.HANDLE], wintypes.DWORD
    kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    me = kernel.GetCurrentProcess()
    if change_to and not kernel.SetPriorityClass(me, change_to):
        return 0
    return int(kernel.GetPriorityClass(me))


@contextlib.contextmanager
def giving_way() -> Iterator[None]:
    """長時間計算時讓別的程式（HIS）先用電腦；做完、停止或出錯都會恢復。可以同時有好幾個在算。"""
    global _giving_way, _lowered
    with _giving_way_lock:
        _giving_way += 1
        if _giving_way == 1:
            try:
                _lowered = _priority() == _NORMAL_PRIORITY and _priority(_BELOW_NORMAL_PRIORITY) == _BELOW_NORMAL_PRIORITY
            except Exception:  # noqa: BLE001 — 只是禮讓，改不了就照常算
                logging.debug("優先等級改不了，照常計算", exc_info=True)
    try:
        yield
    finally:
        with _giving_way_lock:
            _giving_way -= 1
            if _giving_way == 0 and _lowered:
                _lowered = False
                try:
                    _priority(_NORMAL_PRIORITY)
                except Exception:  # noqa: BLE001
                    logging.warning("優先等級沒有恢復，這個視窗可能會比較慢，重開就好", exc_info=True)
