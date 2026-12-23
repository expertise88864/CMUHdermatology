"""把畫面畫在螢幕外再存成圖：匿名資料、暫存設定夾、不連網、不註冊熱鍵、不搶焦點。"""

import ctypes, os, sys, tempfile
from ctypes import wintypes

ROOT = os.environ["UI_ROOT"]
OUT = os.environ["UI_OUT"]
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.argv = [os.path.join(ROOT, "src", "x.py")]
from cmuh_common import paths

APP = tempfile.mkdtemp(prefix="cmuh_ui_")
os.makedirs(APP + "/settings", exist_ok=True)
paths.get_app_dir = lambda: APP
import socket


def _no(*a, **k):
    raise OSError("offline harness")


socket.socket.connect = _no
socket.create_connection = _no
socket.getaddrinfo = _no
import tkinter as tk, functools, builtins

print = functools.partial(builtins.print, flush=True)
_TL = tk.Toplevel.__init__


def _tl(self, *a, **k):
    _TL(self, *a, **k)
    try:
        self.attributes("-alpha", 0.004)
    except Exception:
        pass


tk.Toplevel.__init__ = _tl
_TK = tk.Tk.__init__
#: 假裝是這種螢幕：UI_SCREEN=1280x1024（沒寫就是 1920x1080），UI_DPI=120 是 Windows 放大 125%
SCREEN = tuple(int(n) for n in os.environ.get("UI_SCREEN", "1920x1080").split("x"))
DPI = int(os.environ.get("UI_DPI", "96"))
tk.Misc.winfo_screenwidth = lambda self: SCREEN[0]
tk.Misc.winfo_screenheight = lambda self: SCREEN[1]


def _tk(self, *a, **k):
    _TK(self, *a, **k)
    self.tk.call("tk", "scaling", DPI / 72)


tk.Tk.__init__ = _tk
from tkinter import messagebox

messagebox._show = lambda *a, **k: print("DIALOG", a[:2]) or "ok"
import subprocess

_P = subprocess.Popen


class NoPopen(_P):
    def __init__(self, *a, **k):
        raise OSError("no subprocess in harness")


subprocess.Popen = NoPopen
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
u.GetWindowDC.restype = wintypes.HDC
u.GetWindowDC.argtypes = [wintypes.HWND]
g.CreateCompatibleDC.restype = wintypes.HDC
g.CreateCompatibleDC.argtypes = [wintypes.HDC]
g.CreateCompatibleBitmap.restype = wintypes.HBITMAP
g.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
g.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
g.SelectObject.restype = wintypes.HANDLE
u.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
g.GetDIBits.argtypes = [
    wintypes.HDC,
    wintypes.HBITMAP,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.UINT,
]
u.GetParent.argtypes = [wintypes.HWND]
u.GetParent.restype = wintypes.HWND
u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
u.GetAncestor.restype = wintypes.HWND


class BI(ctypes.Structure):
    _fields_ = [
        ("s", wintypes.DWORD),
        ("w", wintypes.LONG),
        ("h", wintypes.LONG),
        ("p", wintypes.WORD),
        ("b", wintypes.WORD),
        ("c", wintypes.DWORD),
        ("i", wintypes.DWORD),
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
        ("u", wintypes.DWORD),
        ("m", wintypes.DWORD),
    ]


def shot(win, name):
    ghost(win)
    win.update()
    u.RedrawWindow(wintypes.HWND(u.GetAncestor(win.winfo_id(), 2)), None, None, 0x185)
    win.update()
    for _ in range(4):
        win.update()
    h = u.GetAncestor(win.winfo_id(), 2)
    r = wintypes.RECT()
    u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))
    w, ht = r.right - r.left, r.bottom - r.top
    dc = u.GetWindowDC(h)
    m = g.CreateCompatibleDC(dc)
    b = g.CreateCompatibleBitmap(dc, w, ht)
    g.SelectObject(m, b)
    u.PrintWindow(h, m, 2)
    bi = BI(ctypes.sizeof(BI), w, -ht, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * ht * 4)
    g.GetDIBits(m, b, 0, ht, buf, ctypes.byref(bi), 0)
    Image.frombuffer("RGB", (w, ht), buf, "raw", "BGRX", 0, 1).save(f"{OUT}/{name}.png")
    print("shot", name, w, ht)


def ghost(win):
    """透明、滑鼠穿透、不取得焦點、墊底。"""
    h = u.GetAncestor(win.winfo_id(), 2)
    ex = u.GetWindowLongW(wintypes.HWND(h), -20)
    u.SetWindowLongW(wintypes.HWND(h), -20, ex | 0x80000 | 0x20 | 0x08000000 | 0x80)
    u.SetLayeredWindowAttributes(wintypes.HWND(h), 0, 1, 2)
    u.SetWindowPos(wintypes.HWND(h), wintypes.HWND(1), 0, 0, 0, 0, 0x13)


def off(win, w, h):
    win.withdraw()
    win.overrideredirect(True)
    win.attributes("-alpha", 0.004)
    win.geometry(f"{w}x{h}+0+0")
    win.update_idletasks()
    ghost(win)
    win.deiconify()
    win.lift = lambda *a: None
    ghost(win)
    win.update()


DOCS = [
    ("D0001", "林書宇"),
    ("D0002", "陳怡安"),
    ("D0003", "張以恩"),
    ("D0004", "吳承翰"),
    ("D0005", "黃品睿"),
    ("D0006", "許若晴"),
    ("D0007", "蔡明哲"),
    ("D0008", "鄭雅文"),
]
