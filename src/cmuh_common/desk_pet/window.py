# -*- coding: utf-8 -*-
"""小蟎的桌面視窗（Windows / tkinter）。

★不搶焦點★:每隻寵物是一個無邊框、置頂、色鍵透明的 Toplevel，一律加 WS_EX_NOACTIVATE
—— 點牠、拖牠都不會把輸入焦點從 HIS 搶走（F8 快速輸入打進「目前有焦點的視窗」）。
右鍵選單會暫時取得焦點，所以選單關掉後把焦點還給原本的視窗。
透明的地方（色鍵）點擊會穿過去，不擋後面的程式。

★出錯不拖累主程式★:每個 tick 都包在 try 裡;連續出錯就自己關掉寵物，
熱鍵、門診刷新照常。動畫每 100 ms 一格，只換圖、移視窗，成本很低。
"""
from __future__ import annotations

import logging
import math
import os
import random
import time
from collections import OrderedDict
from datetime import datetime
from typing import Callable, Optional

from . import catalog, model, sprites, talk
from . import fortune as fortune_mod
from . import offwork as offwork_mod
from .festivals import holiday_info
from .meals import SLOT_LABEL, clock_slot, real_clinic_slots
from .overlay import GUARD
from .. import fun_events

KEY = "#ff00fe"              # 色鍵（透明）;任何圖都不會用到這個顏色
TICK_FAST_MS = 33            # 有東西在動(拖曳、甩出去、走路):約 30 fps
TICK_SLOW_MS = 100           # 大家都在發呆/睡覺:10 fps,省電
STATUS_SECS = 30.0           # 每 30 秒看一次門診燈號
SAVE_SECS = 20.0             # 有變更時最多每 20 秒存一次
CHAT_SECS = (150.0, 300.0)   # 每 2.5–5 分鐘有一隻隨口說句話
IDLE_CRAWL_SECS = 15.0       # 鍵盤滑鼠閒置這麼久才開始慢慢爬(使用者 2026-12-04)
IDLE_CRAWL_MAX = 30 * 60.0   # 閒置超過 30 分鐘(人不在)就停下來,省電
NAP_SECS = IDLE_CRAWL_MAX     # 閒置這麼久:打瞌睡(使用者 2026-12-04)
WELCOME_SECS = 10 * 60.0     # 離開超過 10 分鐘,回來時說「歡迎回來」
BUSY_WAIT = 15               # 看診中的診間合計待診這麼多人:小蟎緊張冒汗
POKE_WINDOW = 6.0            # 這幾秒內戳太多下會鬧脾氣
POKE_LIMIT = 5
GRUMPY_SECS = 8.0
TOP = 46                     # 視窗上方留給對話泡泡/特效的高度
FONT = "Microsoft JhengHei UI"
_MAX_ERRORS = 30


# ── Win32 小工具（非 Windows 或失敗時安靜退回） ─────────────────────────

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


def _hwnd_of(tk_window) -> int:
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        u.GetAncestor.restype = wintypes.HWND
        wid = tk_window.winfo_id()
        return int(u.GetAncestor(wid, 2) or wid)
    except Exception:  # noqa: BLE001
        return 0


def set_no_activate(tk_window) -> bool:
    """加上 WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW:點了不會變成作用中視窗、不出現在 Alt+Tab。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        long_ptr = ctypes.c_ssize_t
        get_long = getattr(u, "GetWindowLongPtrW", u.GetWindowLongW)
        set_long = getattr(u, "SetWindowLongPtrW", u.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = long_ptr
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr]
        set_long.restype = long_ptr
        hwnd = _hwnd_of(tk_window)
        if not hwnd:
            return False
        ex = get_long(hwnd, -20)
        ex |= 0x08000000 | 0x00000080          # NOACTIVATE | TOOLWINDOW
        set_long(hwnd, -20, ex)
        return True
    except Exception:  # noqa: BLE001
        logging.debug("[桌面寵物] 設定不搶焦點失敗", exc_info=True)
        return False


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


def _destroy_quietly(widget) -> None:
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


# ── 圖片快取 ──────────────────────────────────────────────────────────

class ImageCache:
    """Sprite → 放大的 tk.PhotoImage（透明處填色鍵）。LRU，避免無限長大。"""

    def __init__(self, master, limit: int = 500) -> None:
        self.master = master
        self.limit = limit
        self._d: OrderedDict = OrderedDict()

    def photo(self, sp: "sprites.Sprite", scale: int, key=None, bg: str = KEY):
        import tkinter as tk
        k = (key, scale, bg) if key is not None else None
        if k is not None and k in self._d:
            self._d.move_to_end(k)
            return self._d[k]
        img = tk.PhotoImage(master=self.master, width=sp.w * scale, height=sp.h * scale)
        rows = []
        for y in range(sp.h):
            row = []
            for x in range(sp.w):
                c = sp.at(x, y) or bg
                row.extend([c] * scale)
            line = "{" + " ".join(row) + "}"
            rows.extend([line] * scale)
        img.put(" ".join(rows))
        if k is not None:
            self._d[k] = img
            while len(self._d) > self.limit:
                self._d.popitem(last=False)
        return img

    def look(self, look: "sprites.Look", scale: int, mirrored: bool, bg: str = KEY):
        key = ("look", look, mirrored)
        k = (key, scale, bg)
        if k in self._d:
            self._d.move_to_end(k)
            return self._d[k]
        sp = sprites.render(look)
        return self.photo(sp.mirrored() if mirrored else sp, scale, key=key, bg=bg)

    def rows(self, rows, scale: int, bg: str = KEY):
        return self.photo(sprites.render_rows(rows), scale, key=("rows", rows), bg=bg)

    def clear(self) -> None:
        self._d.clear()


# ── 一隻寵物的畫面 ────────────────────────────────────────────────────

GRAVITY = 1500.0             # px/s²
BOUNCE_MIN_VY = 380.0        # 落地速度超過這個就彈一下
FLING_SCALE = 0.45           # 甩出去只用滑鼠速度的一部分(使用者 2026-12-04:原本太快)
FLING_MAX = 900.0            # 甩出去的最大速度
ACTIVE_STATES = frozenset({"walk", "fall", "slide", "drag", "dance", "spin", "chase", "goto", "eat", "evolve",
                           "peek_go", "peek", "peek_back", "ball", "bubble", "wand"})
WALK_LOOK_STATES = frozenset({"walk", "chase", "goto", "peek_go", "peek_back", "ball", "bubble", "wand"})
JUMP_VY = 520.0              # 跳起來接飛盤/戳泡泡/撲逗貓棒的初速(約跳 90 px)
JUMP_REACH = 95.0            # 頭頂上方多高以內的東西,牠會跳起來碰


def fling_velocity(samples) -> tuple:
    """拖曳最後約 80 ms 的 (秒, x, y) 取樣 → 放手時的 (vx, vy):滑鼠速度 × FLING_SCALE,
    夾在 ±FLING_MAX。純函式。"""
    if len(samples) < 2:
        return 0.0, 0.0
    t1, x1, y1 = samples[-1]
    t0, x0, y0 = samples[0]
    for s in samples:
        if t1 - s[0] <= .08:
            t0, x0, y0 = s
            break
    span = t1 - t0
    if span <= 1e-3:
        return 0.0, 0.0

    def _clamp(v: float) -> float:
        return max(-FLING_MAX, min(FLING_MAX, v * FLING_SCALE))
    return _clamp((x1 - x0) / span), _clamp((y1 - y0) / span)


class PetView:
    def __init__(self, ctl: "DeskPetController", pet: model.Pet, x: float, y: float) -> None:
        import tkinter as tk
        self.ctl = ctl
        self.pet = pet
        sc = ctl.scale
        self.w = sprites.GW * sc + 130
        self.h = TOP + sprites.BASELINE_ROW * sc
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.dir = random.choice((-1, 1))
        self.state = "idle"
        self.t = 1.0 + random.random() * 2
        self.frame = 0
        self.ft = 0.0
        self.mood, self.mood_t = "normal", 0.0
        self.surface: Optional[int] = None       # 站在某個視窗上緣時是那個 hwnd
        self.surface_rect: Optional[tuple] = None
        self.cand: Optional[tuple] = None        # 掉落中:可能降落的 (hwnd, rect)
        self.surf_check = 1.0
        self.bubbles: list = []
        self.bubble_t = 0.0
        self.parts: list = []
        self.food: Optional[dict] = None
        self.evo_from: Optional[int] = None
        self.evo_t = 0.0
        self.sink = 1.0 if ctl.state.hidden else 0.0
        self.wob = 0.0
        self.squash = 0.0
        self.beat = -1
        self.dance_t = 0.0
        self.drag: Optional[dict] = None
        self.goal: Optional[dict] = None
        self.social_cd = 20 + random.random() * 30
        self.tease_cd = 0.0
        self.shiny_until = 0.0
        self.napping = False                     # 人不在時自己睡著的(回來會自己醒)
        self.pokes: list = []                    # 最近被點的時間(戳太多會鬧脾氣)
        self.grumpy_until = 0.0
        self.peek: Optional[dict] = None         # 在螢幕邊緣探頭:{"side", "x0", "out", "said"}
        self.hide_depth = 0.0                    # 捉迷藏:陷進地面的比例(0 = 沒在躲)
        self.jump_cd = 0.0                       # 跳完要等一下才能再跳
        self._pos: Optional[tuple] = None
        self._img_key = None
        self.win = tk.Toplevel(ctl.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-transparentcolor", KEY)
        except Exception:  # noqa: BLE001
            logging.debug("[桌面寵物] 視窗屬性設定失敗", exc_info=True)
        self._apply_alpha()
        self.win.configure(bg=KEY)
        self.cv = tk.Canvas(self.win, width=self.w, height=self.h, bg=KEY, highlightthickness=0, bd=0)
        self.cv.pack()
        self.img_item = self.cv.create_image(0, 0, anchor="nw")
        self.food_item = self.cv.create_image(0, 0, anchor="nw", state="hidden")
        self.bubble_items: list = []
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Double-Button-1>", self._double)
        self.cv.bind("<Button-3>", self._menu)
        self.win.geometry(f"{self.w}x{self.h}+{int(self.x - self.w / 2)}+{int(self.y - self.h)}")
        if self.sink < 1:
            self.win.deiconify()
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = _hwnd_of(self.win)
        GUARD.register(self.hwnd)
        self._place()

    def _apply_alpha(self) -> None:
        v = catalog.VARIETY_BY_ID[self.pet.variety]
        try:
            self.win.attributes("-alpha", .82 if v.ghost and self.pet.stage == catalog.ADULT else 1.0)
        except Exception:  # noqa: BLE001
            pass

    # ── 外觀 ──
    def extent(self) -> tuple:
        hw, h = sprites.body_extent(self.pet.stage, self.pet.variety)
        return hw * self.ctl.scale, h * self.ctl.scale

    @property
    def busy(self) -> bool:
        return self.state not in ("idle", "walk")

    def look(self) -> "sprites.Look":
        p = self.pet
        mood, sy, walk, frame = self.mood, 1.0, False, self.frame
        if p.hungry and p.stage > 0:
            sy = .8
            if mood == "normal":
                mood = "sad"
        st = self.state
        if st in WALK_LOOK_STATES:
            walk = True
            if st in ("chase", "ball"):
                mood = "happy"
        elif st == "flop":                       # 看完一節:癱平
            sy, mood = .72, "happy"
        elif st == "drag":
            walk, frame, mood = True, int(time.monotonic() * 14) % 2, "wow"
        elif st in ("fall", "slide") and (abs(self.vx) > 200 or self.vy < -150):
            mood = "wow"
        elif st == "sleep":
            mood = "sleep"
        elif st == "eat":
            mood = "chomp" if int(self.t / .2) % 2 else "happy"
        elif st in ("dance", "spin"):
            b = self.beat % 4
            sy = 1.12 if b in (0, 2) else .88
            walk, frame, mood = True, b % 2, "happy"
        if self.squash > 0:
            sy *= .86
        stage = p.stage
        if st == "evolve" and self.evo_from is not None and int(self.evo_t / .1) % 2 == 0:
            stage = self.evo_from
        o = self.ctl.outfit_cache(p)
        if stage == 0:
            o = {"hat": o.get("hat", ""), "cloth": "", "feet": "", "acc": ""}
        crack = stage == 0 and p.growth >= catalog.STAGES[0].need - 1
        return sprites.Look(stage=stage, variety=p.variety, mood=mood, frame=frame, walk=walk,
                            sy=round(sy, 2), hat=o.get("hat", ""), cloth=o.get("cloth", ""),
                            feet=o.get("feet", ""), acc=o.get("acc", ""), crack=crack)

    def move_now(self, force: bool = False) -> None:
        """把視窗搬到 (x, y)。用 SetWindowPos(不啟用、維持置頂),拖曳時每個滑鼠事件都直接搬。"""
        pos = (int(self.x - self.w / 2), int(self.y - self.h))
        if pos == self._pos and not force:
            return
        self._pos = pos
        if not (self.hwnd and move_window(self.hwnd, pos[0], pos[1])):
            try:
                self.win.geometry(f"+{pos[0]}+{pos[1]}")
            except Exception:  # noqa: BLE001
                pass

    def _place(self) -> None:
        sc = self.ctl.scale
        hop = -3 * sc if self.state in ("dance", "spin") and self.beat % 4 in (0, 2) else 0
        wob = (sc if int(self.wob / .08) % 2 else -sc) if self.wob > 0 and self.pet.stage == 0 else 0
        look = self.look()
        key = (look, self.dir < 0)
        if key != self._img_key:
            self._img_key = key
            self.cv.itemconfigure(self.img_item, image=self.ctl.images.look(look, sc, mirrored=self.dir < 0))
        sink = max(self.sink, self.hide_depth) * sprites.BASELINE_ROW * sc
        self.cv.coords(self.img_item, self.w / 2 - sprites.GW * sc / 2 + wob, TOP + hop + sink)
        self.move_now()

    # ── 對話泡泡 / 特效 ──
    def say(self, text: str, secs: float = 2.4) -> None:
        if text and len(self.bubbles) < 4:
            self.bubbles.append((text, secs))

    def _draw_bubble(self, text: Optional[str]) -> None:
        for it in self.bubble_items:
            self.cv.delete(it)
        self.bubble_items = []
        if not text or self.sink > 0:
            return
        t = self.cv.create_text(0, 0, text=text, font=(FONT, 10), fill="#3a2820", anchor="nw")
        x1, y1, x2, y2 = self.cv.bbox(t)
        tw, th = x2 - x1, y2 - y1
        _hw, h = self.extent()
        bw = tw + 14
        bx = max(1, min(self.w - bw - 1, self.w / 2 - bw / 2))
        by = max(1, TOP + sprites.BASELINE_ROW * self.ctl.scale - h - th - 22)
        r = self.cv.create_rectangle(bx, by, bx + bw, by + th + 8, fill="#fffdf9", outline="#4a2f24", width=2)
        tail_x = self.w / 2
        tail = self.cv.create_polygon(tail_x - 5, by + th + 7, tail_x, by + th + 14, tail_x + 5, by + th + 7,
                                      fill="#fffdf9", outline="#4a2f24", width=2)
        cover = self.cv.create_line(tail_x - 4, by + th + 7, tail_x + 4, by + th + 7, fill="#fffdf9", width=2)
        self.cv.coords(t, bx + 7, by + 4)
        self.cv.tag_raise(t)
        self.bubble_items = [r, tail, cover, t]

    def emit(self, kind: str, n: int = 1) -> None:
        if self.sink > 0:
            return
        sc = self.ctl.scale
        hw, h = self.extent()
        base = TOP + sprites.BASELINE_ROW * sc
        for _ in range(n):
            img = self.ctl.images.rows(catalog.PARTICLES[kind], max(2, sc - 1))
            x = self.w / 2 + (random.random() - .5) * hw * 1.4
            y = base - h * (.6 + random.random() * .3)
            it = self.cv.create_image(x, y, image=img, anchor="center")
            self.parts.append({"it": it, "x": x, "y": y, "vx": (random.random() - .5) * 18,
                               "vy": -20 - random.random() * 25, "life": 1.1 + random.random() * .5, "age": 0.0})

    # ── 滑鼠:拖曳 / 甩出去 / 點一下 / 雙擊 ──
    def _press(self, e) -> None:
        if self.state == "hiding":                 # 捉迷藏:點到就找到了
            self.drag = None
            self.ctl.found(self)
            return
        now = time.monotonic()
        self.drag = {"x": e.x_root, "y": e.y_root, "moved": False, "ox": e.x_root - self.x,
                     "oy": e.y_root - self.y, "samples": [(now, float(e.x_root), float(e.y_root))]}

    def _motion(self, e) -> None:
        d = self.drag
        if not d:
            return
        if not d["moved"] and abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) > 4:
            d["moved"] = True
            self.state = "drag"
            self.surface = self.surface_rect = self.cand = None
            self.goal = None
            self.peek = None                   # 從探頭的位置被抓走:就從這裡開始拖
            if self.food is not None:          # 吃到一半被抓走:食物直接算吃完
                self.food = None
                self.cv.itemconfigure(self.food_item, state="hidden")
            self.ctl.wake_fast()
        if d["moved"]:
            now = time.monotonic()
            d["samples"].append((now, float(e.x_root), float(e.y_root)))
            if len(d["samples"]) > 12:
                del d["samples"][:-12]
            self.x = e.x_root - d["ox"]
            self.y = e.y_root - d["oy"]
            self.move_now()                    # 不等下一格:滑鼠動就跟著動

    def _release(self, e) -> None:
        d, self.drag = self.drag, None
        if d and d["moved"]:
            vx, vy = fling_velocity(d["samples"])
            self.ctl.drop(self, vx, vy)
        elif d and self.state != "spin":
            self.ctl.pat(self, zone=self.zone_at(getattr(e, "x", self.w / 2)))

    def zone_at(self, cx: float) -> str:
        """點在畫布 x = cx:面向那一側的前段是「頭」,其餘是「身體」(圖的頭朝 dir 那邊)。"""
        hw, _h = self.extent()
        return "head" if (cx - self.w / 2) * self.dir > hw * .15 else "body"

    def _double(self, _e) -> None:
        self.ctl.spin(self)

    def _menu(self, e) -> None:
        self.ctl.open_menu(self, e.x_root, e.y_root)

    def destroy(self) -> None:
        GUARD.unregister(self.hwnd)
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass

    # ── 移動輔助 ──
    def walk_to(self, x: float, *, follow: Optional["PetView"] = None, offset: float = 0.0,
                speed: float = 1.4, then: Optional[Callable] = None, timeout: float = 6.0) -> None:
        if self.pet.stage == 0 or self.state in ("drag", "fall", "eat", "evolve"):
            return
        self.goal = {"x": x, "follow": follow, "offset": offset, "speed": speed, "then": then, "t": timeout}
        self.state = "goto"

    def _walk_toward(self, tx: float, speed: float, dt: float) -> bool:
        lo, hi = self.ctl.bounds(self)
        tx = min(max(tx, lo), hi)
        dx = tx - self.x
        if abs(dx) <= 3:
            return True
        self.dir = 1 if dx > 0 else -1
        self.x += self.dir * min(abs(dx), speed * dt)
        if self.ft > .12:
            self.ft, self.frame = 0.0, self.frame ^ 1
        return False

    def _physics(self, dt: float) -> None:
        ctl = self.ctl
        hw, h = self.extent()
        prev_y = self.y
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        left, top, right, _bottom = ctl._wa
        if self.x < left + hw:
            self.x, self.vx = left + hw, abs(self.vx) * .5
        elif self.x > right - hw:
            self.x, self.vx = right - hw, -abs(self.vx) * .5
        if self.y - h < top:
            self.y, self.vy = top + h, abs(self.vy) * .3
        if self.vy <= 0:
            return
        land, hwnd, rect = ctl.floor_y(), None, None
        if self.cand is not None:
            c_hwnd, c_rect = self.cand
            if c_rect[0] + 8 <= self.x <= c_rect[2] - 8 and prev_y <= c_rect[1] + 1 <= self.y + self.vy * dt + 1:
                land, hwnd, rect = float(c_rect[1]), c_hwnd, c_rect
        if self.y < land:
            return
        self.y = land
        if self.vy > BOUNCE_MIN_VY:
            self.vy = -self.vy * .38
            self.vx *= .7
            self.squash = .12
            return
        self.vy = 0.0
        self.squash = .15
        self.surface, self.surface_rect, self.cand = hwnd, rect, None
        if self.food is not None:
            self.state, self.t = "eat", 0.0
        elif abs(self.vx) > 40:
            self.state = "slide"
        else:
            self.vx = 0.0
            self.state, self.t = "idle", .6

    # ── 每一格 ──
    def step(self, dt: float, now_mono: float) -> None:  # noqa: C901 — 狀態機
        ctl, sc = self.ctl, self.ctl.scale
        target_sink = 1.0 if ctl.state.hidden else 0.0
        if self.sink != target_sink:
            self.sink = max(0.0, min(1.0, self.sink + (dt * 2.5 if target_sink else -dt * 2.5)))
            if self.sink >= 1:
                self.win.withdraw()
            elif self.win.state() == "withdrawn":
                self.win.deiconify()
                set_no_activate(self.win)
                self.move_now(force=True)
        if self.sink >= 1:
            return
        if self.peek is not None and self.state not in ("peek", "peek_back"):
            self.x, self.peek = self.peek["x0"], None    # 探頭被別的動作打斷(跳舞、餵食…):回到螢幕內
        for attr in ("mood_t", "wob", "squash", "social_cd", "tease_cd", "jump_cd"):
            setattr(self, attr, getattr(self, attr) - dt)
        if self.mood_t <= 0 and self.mood != "normal":
            self.mood = "normal"
        hungry = self.pet.hungry and self.pet.stage > 0
        speed = (14 if hungry else 28) * (sc / 3) * (1 if self.pet.stage == catalog.ADULT else .8)
        crawl = speed * .4                         # 閒置時的慢慢爬(約 11 px/s)
        self.ft += dt
        st = self.state
        if st == "idle":
            if self.pet.stage == 0:
                if random.random() < dt * .25:
                    self.wob = .5
            else:
                self.t -= dt
                if self.t <= 0:
                    r = random.random()
                    side = ctl.peek_side(self) if ctl.user_away and r < .1 else 0
                    if side:                            # 沒人在用:偶爾爬到螢幕邊緣探頭
                        self.state, self.dir, self.t = "peek_go", side, 0.0
                    elif ctl.user_away and r < .75:     # 沒人在用電腦才慢慢爬
                        self.state, self.t = "walk", 3 + random.random() * 6
                        if random.random() < .4:
                            self.dir *= -1
                    elif r < .85:
                        self.dir *= -1
                        self.t = 1.5 + random.random() * 2
                    else:
                        self.t = 1 + random.random() * 2.5
        elif st == "walk" and not ctl.user_away:   # 有人回來用鍵盤滑鼠:馬上停下來
            self.state, self.t = "idle", 1.5 + random.random() * 2
        elif st in ("peek_go", "peek", "peek_back"):
            self._step_peek(dt, crawl)
        elif st == "ball":
            b = ctl.ball
            if b is None or b.held_by is not None or b.drag is not None:
                self.state, self.t = "idle", 1.0
            else:
                self._walk_toward(b.x, speed * 2.2, dt)
                ctl.try_catch(self)
        elif st in ("bubble", "wand"):
            tx = ctl.toy_target_x(self, st)
            if tx is None:
                self.state, self.t = "idle", 1.0
            else:
                self._walk_toward(tx, speed * (2.6 if st == "wand" else 2.0), dt)
        elif st == "hiding":
            pass
        elif st == "flop":
            self.t -= dt
            if self.t <= 0:
                self.state, self.t, self.squash = "idle", 1.0, .15
        elif st == "walk":
            if self.ft > .28:
                self.ft, self.frame = 0.0, self.frame ^ 1
            self.x += self.dir * crawl * dt
            self.t -= dt
            lo, hi = ctl.bounds(self)
            if self.x < lo or self.x > hi:
                if self.surface is not None and random.random() < .3:
                    self.surface = self.surface_rect = None
                    self.state, self.vx, self.vy = "fall", self.dir * 40.0, 0.0
                    self.say("哇啊", 1.0)
                else:
                    self.x = min(max(self.x, lo), hi)
                    self.dir *= -1
            if self.state == "walk" and self.t <= 0:
                self.state, self.t = "idle", 1 + random.random() * 2
        elif st == "fall":
            self._physics(dt)
        elif st == "slide":
            self.x += self.vx * dt
            self.vx *= max(0.0, 1 - 6 * dt)
            lo, hi = ctl.bounds(self)
            if self.x < lo or self.x > hi:
                self.x = min(max(self.x, lo), hi)
                self.vx = -self.vx * .4
            if abs(self.vx) < 15:
                self.vx = 0.0
                self.state, self.t = "idle", 1.0
                if random.random() < .5:
                    self.say(random.choice(("好暈～", "再來一次！", "嚇我一跳")), 1.6)
        elif st == "dance":
            self.dance_t -= dt
            self.t += dt
            beat = int(self.t / .22)
            if beat != self.beat:
                self.beat = beat
                if beat % 4 == 3:
                    self.dir *= -1
                if beat % 2 == 0:
                    self.emit("note")
            if self.dance_t <= 0:
                self.state, self.t, self.mood = "idle", 1.0, "normal"
                self.say("跳完了！", 1.4)
        elif st == "spin":
            self.dance_t -= dt
            self.t += dt
            beat = int(self.t / .1)
            if beat != self.beat:
                self.beat = beat
                self.dir *= -1
                if beat % 3 == 0:
                    self.emit("spark")
            if self.dance_t <= 0:
                self.state, self.t, self.mood, self.mood_t = "idle", 1.0, "happy", 1.0
        elif st == "chase":
            cur = ctl.cursor
            self.t -= dt
            if cur is None or self.t <= 0 or ctl.cursor_still_for(1.6):
                self.state, self.t, self.tease_cd = "idle", 1.0, 15.0
                self.mood, self.mood_t = "happy", 1.0
            elif self._walk_toward(cur[0], speed * 2.4, dt) and random.random() < dt * 2:
                self.emit("heart")
        elif st == "goto" and not ctl.user_away:   # 互相走過去/歡迎也算爬:有人在用就取消,不跑回呼
            self.goal = None
            self.state, self.t = "idle", 1.5
        elif st == "goto":
            g = self.goal
            if g is None:
                self.state = "idle"
            else:
                g["t"] -= dt
                tx = g["x"]
                if g["follow"] is not None:
                    tx = g["follow"].x + g["offset"]
                arrived = self._walk_toward(tx, speed * g["speed"], dt)
                if arrived or g["t"] <= 0:
                    self.goal = None
                    self.state, self.t = "idle", 1.5
                    if arrived and g["then"] is not None:
                        try:
                            g["then"]()
                        except Exception:  # noqa: BLE001
                            logging.debug("[桌面寵物] goto 回呼失敗", exc_info=True)
        elif st == "eat":
            self.t += dt
            f = self.food
            if f is not None:
                if not f["landed"]:
                    f["y"] += f["vy"] * dt
                    f["vy"] += 600 * dt
                    if f["y"] >= f["floor"]:
                        f["y"], f["landed"] = f["floor"], True
                    self.t = 0.0
                elif int(self.t / .5) > 3 - f["bites"] and f["bites"] > 0:
                    f["bites"] -= 1
                self._draw_food()
                if f["landed"] and self.t > 1.6:
                    self.food = None
                    self.cv.itemconfigure(self.food_item, state="hidden")
                    self.mood, self.mood_t = "happy", 1.2
                    self.emit("heart", 3)
                    if f["kind"] == "shiny":
                        self.shiny_until = now_mono + 30 * 60
                    self.say("好飽～" if f["kind"] == "sebum" else f"好吃！{catalog.FOOD_BY_ID[f['kind']].name}")
                    if self.evo_from is not None:
                        self.state, self.evo_t = "evolve", 1.3
                    else:
                        self.state, self.t = "idle", 1.4
            else:
                self.state, self.t = "idle", 1.0
        elif st == "evolve":
            self.evo_t -= dt
            if random.random() < dt * 10:
                self.emit("spark")
            if self.evo_t <= 0:
                hatched = self.evo_from == 0
                self.evo_from = None
                self.state, self.t = "idle", 1.0
                self.emit("spark", 6)
                self._apply_alpha()
                if hatched:
                    ctl.on_hatch(self)
        elif st == "sleep":
            if random.random() < dt * .9:
                self.emit("z")
        # 站在視窗上緣:視窗移動就跟著走,不見了就掉下來
        self.surf_check -= dt
        if self.surface is not None and self.surf_check <= 0 and self.state not in ("drag", "fall"):
            self.surf_check = 1.0
            r = window_rect(self.surface)
            if r is None:
                self.surface = self.surface_rect = None
                self.state, self.vx, self.vy = "fall", 0.0, 0.0
            elif self.surface_rect and r != self.surface_rect:
                self.x += r[0] - self.surface_rect[0]
                self.y = float(r[1])
                self.surface_rect = r
        # 門診很忙:偶爾冒一滴汗
        if ctl.clinic_busy and self.pet.stage > 0 and self.state != "sleep" and random.random() < dt * .25:
            self.emit("sweat")
        # 閃亮皮脂 / 金閃 / 彩虹
        v = catalog.VARIETY_BY_ID[self.pet.variety]
        if (self.shiny_until > now_mono or (v.shine and self.pet.stage == catalog.ADULT)) \
                and random.random() < dt * .8:
            self.emit("spark")
        # 泡泡
        if self.bubble_t > 0:
            self.bubble_t -= dt
            if self.bubble_t <= 0:
                self._draw_bubble(None)
        if self.bubble_t <= 0 and self.bubbles:
            text, secs = self.bubbles.pop(0)
            self.bubble_t = secs
            self._draw_bubble(text)
        # 特效
        alive = []
        for p in self.parts:
            p["age"] += dt
            if p["age"] >= p["life"]:
                self.cv.delete(p["it"])
                continue
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            self.cv.coords(p["it"], p["x"], p["y"])
            alive.append(p)
        self.parts = alive
        self._place()

    def _step_peek(self, dt: float, crawl: float) -> None:
        """探頭:爬到邊緣 → 往外退到只露出頭 → 待一下 → 爬回來。有人一動就「被發現了」跳回來。"""
        ctl, st = self.ctl, self.state
        lo, hi = ctl.bounds(self)
        if not ctl.user_away:
            pk, self.peek = self.peek, None
            if st == "peek" and pk is not None:
                self.x = pk["x0"]
                self.squash = .15
                self.say("被發現了！", 1.6)
            elif st == "peek_back" and pk is not None:
                self.x = pk["x0"]
            self.state, self.t = "idle", 1.5
            return
        if self.ft > .28:
            self.ft, self.frame = 0.0, self.frame ^ 1
        if st == "peek_go":
            self.x += self.dir * crawl * dt
            if self.x <= lo or self.x >= hi:
                side = -1 if self.x <= lo else 1
                self.x = lo if side < 0 else hi
                hw, _h = self.extent()
                self.peek = {"side": side, "x0": self.x, "out": self.x + side * hw * 1.1, "said": False}
                self.dir = -side                     # 臉朝螢幕裡面
                self.state, self.t = "peek", 6 + random.random() * 6
            return
        pk = self.peek
        if pk is None:
            self.state, self.t = "idle", 1.0
            return
        if st == "peek":
            out = pk["out"]
            if abs(out - self.x) > 1:
                self.x += max(-abs(out - self.x), min(abs(out - self.x), crawl * 1.5 * dt)) * pk["side"]
            elif not pk["said"]:
                pk["said"] = True
                if random.random() < .5:
                    self.say(random.choice(("（偷看）", "嘿嘿", "在忙嗎？")), 1.8)
            self.t -= dt
            if self.t <= 0:
                self.state = "peek_back"
            return
        self.x -= pk["side"] * min(abs(self.x - pk["x0"]), crawl * dt)
        if abs(self.x - pk["x0"]) <= 1:
            self.x, self.peek = pk["x0"], None
            self.state, self.t = "idle", 1.5

    @property
    def animating(self) -> bool:
        return (self.state in ACTIVE_STATES or bool(self.parts) or self.wob > 0
                or 0 < self.sink < 1 or self.sink != (1.0 if self.ctl.state.hidden else 0.0))

    def _draw_food(self) -> None:
        f = self.food
        if f is None:
            return
        sc = max(2, self.ctl.scale - 1)
        size = max(1, sc - (3 - f["bites"]) // 2) if f["bites"] > 0 else 1
        img = self.ctl.images.rows(catalog.FOOD_BY_ID[f["kind"]].rows, size)
        self.cv.itemconfigure(self.food_item, image=img, state="normal" if f["bites"] > 0 else "hidden")
        self.cv.coords(self.food_item, f["x"] - 4 * size, f["y"] - 8 * size)

    def start_eating(self, kind: str, *, at_mouth: bool = False) -> None:
        sc = self.ctl.scale
        hw, _ = self.extent()
        fx = self.w / 2 + self.dir * min(self.w / 2 - 20, hw + 6)
        base = TOP + sprites.BASELINE_ROW * sc - sc
        self.food = {"kind": kind, "x": fx, "y": base if at_mouth else 4.0, "vy": 0.0, "floor": base,
                     "landed": at_mouth, "bites": 3}
        self.goal = None
        if self.state in ("drag", "fall"):
            return
        self.state, self.t = "eat", 0.0


# ── 可以拖的食物 ──────────────────────────────────────────────────────

class FoodToken:
    """選「餵食」後出現在寵物頭上的食物:拖到哪一隻嘴邊就給牠吃;點一下或放著 25 秒就自動餵。"""

    TIMEOUT = 25.0

    def __init__(self, ctl: "DeskPetController", kind: str, x: float, y: float) -> None:
        import tkinter as tk
        self.ctl = ctl
        self.kind = kind
        self.x, self.y = x, y
        self.age = 0.0
        self.drag: Optional[dict] = None
        scale = max(3, ctl.scale)
        self.size = 8 * scale + 8
        img = ctl.images.rows(catalog.FOOD_BY_ID[kind].rows, scale)
        self.win = tk.Toplevel(ctl.root)
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-transparentcolor", KEY)
        except Exception:  # noqa: BLE001
            pass
        self.win.configure(bg=KEY)
        self.cv = tk.Canvas(self.win, width=self.size, height=self.size, bg=KEY, highlightthickness=0,
                            bd=0, cursor="hand2")
        self.cv.pack()
        self.cv.create_image(4, 4, image=img, anchor="nw")
        self._img = img
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self._place(0.0)
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = _hwnd_of(self.win)
        GUARD.register(self.hwnd)

    def _place(self, bob: float) -> None:
        x, y = int(self.x - self.size / 2), int(self.y - self.size / 2 + bob)
        if not (getattr(self, "hwnd", 0) and move_window(self.hwnd, x, y)):
            self.win.geometry(f"{self.size}x{self.size}+{x}+{y}")

    def step(self, dt: float) -> None:
        if self.drag is not None:
            return
        self.age += dt
        if self.age >= self.TIMEOUT:
            self.ctl.feed_from_token(None)
            return
        self._place(math.sin(self.age * 5) * 4)

    def _press(self, e) -> None:
        self.drag = {"x": e.x_root, "y": e.y_root, "ox": e.x_root - self.x, "oy": e.y_root - self.y,
                     "moved": False}

    def _motion(self, e) -> None:
        d = self.drag
        if not d:
            return
        if abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) > 4:
            d["moved"] = True
        if d["moved"]:
            self.x, self.y = e.x_root - d["ox"], e.y_root - d["oy"]
            self._place(0.0)
            self.ctl.wake_fast()

    def _release(self, _e) -> None:
        d, self.drag = self.drag, None
        if d and d["moved"]:
            v = self.ctl.view_near(self.x, self.y)
            if v is not None:
                self.ctl.feed_from_token(v)
            else:
                self.age = min(self.age, self.TIMEOUT - 10)   # 放在空地上:再等 10 秒
        else:
            self.ctl.feed_from_token(None)

    def destroy(self) -> None:
        GUARD.unregister(getattr(self, "hwnd", 0))
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass


class Ball:
    """右鍵「丟球給牠玩」的小球(使用者 2026-12-04):在螢幕上彈、滾,小蟎會追;抓到就頂在頭上,
    抓起球再甩出去可以一直玩。沒人理 40 秒、或頂在頭上 30 秒就收起來。不搶焦點、熱鍵期間一起藏。"""

    REST_LIMIT = 40.0
    HOLD_LIMIT = 30.0

    def __init__(self, ctl: "DeskPetController", x: float, y: float, vx: float, vy: float,
                 kind: str = "ball") -> None:
        import tkinter as tk
        self.ctl = ctl
        self.kind = kind                         # ball / frisbee(飛盤:在空中滑翔,小蟎會跳起來接)
        self.r = 4 * ctl.scale
        self.size = int(2 * self.r * (1.8 if kind == "frisbee" else 1)) + 6
        self.air_catch = False                   # 在空中被接住的(小蟎落地前不算掉)
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.held_by: Optional[PetView] = None
        self.hold_t = 0.0
        self.rest_t = 0.0
        self.drag: Optional[dict] = None
        self.win = tk.Toplevel(ctl.root)
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-transparentcolor", KEY)
        except Exception:  # noqa: BLE001
            pass
        self.win.configure(bg=KEY)
        self.cv = tk.Canvas(self.win, width=self.size, height=self.size, bg=KEY, highlightthickness=0,
                            bd=0, cursor="hand2")
        self.cv.pack()
        c, r = self.size / 2, self.r
        if kind == "frisbee":
            rx, ry = r * 1.8, r * .7
            self.cv.create_oval(c - rx, c - ry, c + rx, c + ry, fill="#4fc3f7", outline="#4a2f24", width=2)
            self.cv.create_oval(c - rx * .55, c - ry * .5, c + rx * .55, c + ry * .5, outline="#ffffff", width=2)
        else:
            self.cv.create_oval(c - r, c - r, c + r, c + r, fill="#ff7a6b", outline="#4a2f24", width=2)
            self.cv.create_arc(c - r + 2, c - r + 2, c + r - 2, c + r - 2, start=100, extent=70,
                               style="arc", outline="#ffffff", width=2)
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self._place()
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = _hwnd_of(self.win)
        GUARD.register(self.hwnd)

    @property
    def resting(self) -> bool:
        return self.held_by is None and self.drag is None and self.vx == 0 and self.vy == 0

    @property
    def airborne(self) -> bool:
        return self.held_by is None and self.drag is None and self.y + self.r < self.ctl.floor_y() - 1

    def _place(self) -> None:
        x, y = int(self.x - self.size / 2), int(self.y - self.size / 2)
        if not (getattr(self, "hwnd", 0) and move_window(self.hwnd, x, y)):
            self.win.geometry(f"{self.size}x{self.size}+{x}+{y}")

    def step(self, dt: float) -> Optional[str]:
        """回 "expire" 代表該收起來了。"""
        if self.drag is not None:
            return None
        v = self.held_by
        if v is not None:
            if v.state != "fall":
                self.air_catch = False
            falling = v.state == "fall" and not self.air_catch
            if v.sink > 0 or v.state == "drag" or falling or self.ctl.views.get(v.pet.id) is not v:
                self.held_by = None              # 被抓走/收起來:球掉下來
                self.vx, self.vy = 0.0, -120.0
            else:
                hw, h = v.extent()
                self.x, self.y = v.x + v.dir * hw * .35, v.y - h - self.r + 2
                self.hold_t += dt
                self._place()
                return "expire" if self.hold_t >= self.HOLD_LIMIT else None
        left, top, right, _b = self.ctl._wa
        floor = self.ctl.floor_y()
        if not (self.vy == 0 and self.y + self.r >= floor - .5):   # 停在地上就不再加重力(慢節奏也不會一直微彈)
            self.vy += GRAVITY * dt * (.22 if self.kind == "frisbee" else 1)
        if self.kind == "frisbee" and self.y + self.r < floor - 1:  # 飛盤:滑翔(往下掉得慢、水平慢慢減速)
            self.vx *= max(0.0, 1 - .3 * dt)
            if self.vy > 0:
                self.vy *= max(0.0, 1 - 1.5 * dt)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < left + self.r:
            self.x, self.vx = left + self.r, abs(self.vx) * .7
        elif self.x > right - self.r:
            self.x, self.vx = right - self.r, -abs(self.vx) * .7
        if self.y < top + self.r:
            self.y, self.vy = top + self.r, abs(self.vy) * .5
        if self.y + self.r >= floor:
            self.y = floor - self.r
            if self.kind == "frisbee":               # 飛盤落地不彈,滑一下就停
                self.vy = 0.0
                self.vx *= max(0.0, 1 - 5 * dt)
                if abs(self.vx) < 6:
                    self.vx = 0.0
            elif self.vy > 120:
                self.vy = -self.vy * .55
            else:
                self.vy = 0.0
                self.vx *= max(0.0, 1 - 1.6 * dt)
                if abs(self.vx) < 6:
                    self.vx = 0.0
        if self.resting:
            self.rest_t += dt
        else:
            self.rest_t = 0.0
        self._place()
        return "expire" if self.rest_t >= self.REST_LIMIT else None

    def _press(self, e) -> None:
        now = time.monotonic()
        self.held_by = None
        self.hold_t = self.rest_t = 0.0
        self.drag = {"x": e.x_root, "y": e.y_root, "ox": e.x_root - self.x, "oy": e.y_root - self.y,
                     "moved": False, "samples": [(now, float(e.x_root), float(e.y_root))]}
        self.vx = self.vy = 0.0

    def _motion(self, e) -> None:
        d = self.drag
        if not d:
            return
        if abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) > 4:
            d["moved"] = True
        if d["moved"]:
            d["samples"].append((time.monotonic(), float(e.x_root), float(e.y_root)))
            del d["samples"][:-12]
            self.x, self.y = e.x_root - d["ox"], e.y_root - d["oy"]
            self._place()
            self.ctl.wake_fast()

    def _release(self, _e) -> None:
        d, self.drag = self.drag, None
        if d and d["moved"]:
            self.vx, self.vy = fling_velocity(d["samples"])
        else:                                    # 點一下:踢出去
            self.vx = random.choice((-1, 1)) * (300 + random.random() * 200)
            self.vy = -420.0
        self.ctl.wake_fast()

    def destroy(self) -> None:
        GUARD.unregister(getattr(self, "hwnd", 0))
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass


class _ToyWindow:
    """小玩具共用:無邊框、置頂、色鍵透明、不搶焦點、熱鍵期間一起藏。"""

    def _make(self, ctl: "DeskPetController", w: int, h: int, cursor: str = "hand2"):
        import tkinter as tk
        self.ctl = ctl
        self.w, self.h = w, h
        self.win = tk.Toplevel(ctl.root)
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-transparentcolor", KEY)
        except Exception:  # noqa: BLE001
            pass
        self.win.configure(bg=KEY)
        self.cv = tk.Canvas(self.win, width=w, height=h, bg=KEY, highlightthickness=0, bd=0, cursor=cursor)
        self.cv.pack()
        return self.cv

    def _show(self, x: float, y: float) -> None:
        self.place(x, y)
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = _hwnd_of(self.win)
        GUARD.register(self.hwnd)

    def place(self, x: float, y: float) -> None:
        px, py = int(x - self.w / 2), int(y - self.h / 2)
        if not (getattr(self, "hwnd", 0) and move_window(self.hwnd, px, py)):
            self.win.geometry(f"{self.w}x{self.h}+{px}+{py}")

    def destroy(self) -> None:
        GUARD.unregister(getattr(self, "hwnd", 0))
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass


class SoapBubble(_ToyWindow):
    """吹泡泡(使用者 2026-12-08):慢慢往上飄、左右晃;小蟎跳起來戳破,或你點一下也會破。"""

    LIFE = 14.0

    def __init__(self, ctl: "DeskPetController", x: float, y: float, rng: random.Random) -> None:
        self.r = (4 + rng.random() * 3) * ctl.scale
        size = int(self.r * 2 + 6)
        cv = self._make(ctl, size, size)
        c, r = size / 2, self.r
        cv.create_oval(c - r, c - r, c + r, c + r, outline="#7fc8f8", width=2)
        cv.create_arc(c - r * .7, c - r * .7, c + r * .7, c + r * .7, start=100, extent=60, style="arc",
                      outline="#ffffff", width=2)
        cv.bind("<ButtonPress-1>", lambda _e: ctl.pop_bubble(self, None))
        self.x, self.y = x, y
        self.vy = -(26 + rng.random() * 22)
        self.phase = rng.random() * 6.28
        self.age = 0.0
        self._show(x, y)

    def step(self, dt: float) -> bool:
        """回 False 代表飄走了(太高或太久)。"""
        self.age += dt
        self.x += math.sin(self.age * 1.8 + self.phase) * 22 * dt
        self.y += self.vy * dt
        self.place(self.x, self.y)
        return self.age < self.LIFE and self.y > self.ctl._wa[1] + self.r


class TeaserWand(_ToyWindow):
    """逗貓棒(使用者 2026-12-08):跟著滑鼠走,羽毛那端在游標右上方(不擋住點擊)。"""

    LIFE = 20.0

    def __init__(self, ctl: "DeskPetController") -> None:
        cv = self._make(ctl, 46, 60, cursor="arrow")
        cv.create_line(4, 58, 30, 20, fill="#8d6e63", width=3)
        for k, col in enumerate(("#f48fb1", "#ce93d8", "#ffcc80")):
            cv.create_oval(22 + k * 4, 4 + k * 5, 42 + k * 2, 22 + k * 4, fill=col, outline="")
        self.age = 0.0
        self.x = self.y = 0.0
        cur = cursor_pos() or (0, 0)
        self.follow(cur)
        self._show(self.x, self.y)

    def follow(self, cur: tuple) -> None:
        self.x, self.y = cur[0] + 30, cur[1] - 34

    @property
    def tip(self) -> tuple:
        return self.x + 10, self.y - 14


class FortuneCard:
    """今日運勢的籤:出現在小蟎頭上,點一下或 25 秒後收起來。

    跟寵物一樣無邊框、置頂、WS_EX_NOACTIVATE —— 自動跳出來也不會搶走 HIS 的輸入焦點;
    熱鍵期間由 GUARD 一起藏起來。"""

    TIMEOUT_MS = 25_000
    W = 250

    def __init__(self, ctl: "DeskPetController", fortune, anchor_x: float, anchor_top: float,
                 title: str = "今日運勢") -> None:
        import tkinter as tk
        self.ctl = ctl
        self.win = tk.Toplevel(ctl.root)
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except Exception:  # noqa: BLE001
            pass
        self.win.configure(bg="#4a2f24")
        cv = tk.Canvas(self.win, width=self.W, height=10, bg="#fff8ef", highlightthickness=2,
                       highlightbackground="#4a2f24", bd=0, cursor="hand2")
        cv.pack()
        y = 10
        cv.create_text(self.W / 2, y, text=title, font=(FONT, 10, "bold"), fill="#8a5a44", anchor="n")
        y += 22
        cv.create_text(self.W / 2, y, text=fortune.rank, font=(FONT, 24, "bold"), fill="#c62828", anchor="n")
        y += 44
        t = cv.create_text(self.W / 2, y, text=fortune.message, font=(FONT, 10), fill="#3a2820", anchor="n",
                           width=self.W - 28, justify="center")
        y = cv.bbox(t)[3] + 10
        for label, value in (("幸運小物", fortune.item), ("幸運色", fortune.color), ("小叮嚀", fortune.tip)):
            cv.create_text(18, y, text=f"{label}：{value}", font=(FONT, 9), fill="#5b4033", anchor="nw")
            y += 19
        y += 4
        cv.create_text(self.W / 2, y, text="（點一下收起來）", font=(FONT, 8), fill="#a08878", anchor="n")
        self.h = y + 22
        cv.configure(height=self.h)
        cv.bind("<Button-1>", lambda _e: self.ctl.close_fortune())
        self.cv = cv
        left, top, right, _bottom = ctl._wa
        x = int(min(max(left + 4, anchor_x - self.W / 2), right - self.W - 4))
        yy = int(max(top + 4, anchor_top - self.h - 8))
        self.win.geometry(f"{self.W + 4}x{self.h + 4}+{x}+{yy}")
        self.win.update_idletasks()
        set_no_activate(self.win)
        self.hwnd = _hwnd_of(self.win)
        GUARD.register(self.hwnd)
        self._timer = ctl.root.after(self.TIMEOUT_MS, ctl.close_fortune)

    def destroy(self) -> None:
        GUARD.unregister(getattr(self, "hwnd", 0))
        try:
            self.ctl.root.after_cancel(self._timer)
        except Exception:  # noqa: BLE001
            pass
        _destroy_quietly(self.win)


# ── 控制器 ────────────────────────────────────────────────────────────

class DeskPetController:
    """主程式只跟這個類別說話:set_enabled / shutdown。"""

    def __init__(self, root, *, state_path: str, status_provider: Callable[[], list],
                 on_user_disable: Optional[Callable[[], None]] = None,
                 now: Callable[[], datetime] = datetime.now, rng: Optional[random.Random] = None) -> None:
        self.root = root
        self.state_path = state_path
        self.status_provider = status_provider
        self.on_user_disable = on_user_disable
        self._now = now
        self.rng = rng or random.Random()
        self.views: dict = {}
        self.images = ImageCache(root)
        self.token: Optional[FoodToken] = None
        self.cursor: Optional[tuple] = None
        self._cursor_moved_at = 0.0
        self._cursor_hist: list = []
        self._after = None
        self._dirty = False
        self._errors = 0
        self._last_mono = time.monotonic()
        self._timers: dict = {}
        self._pore = None
        self._dialogs: list = []
        self._greeted = ""
        self._last_slot: Optional[tuple] = None
        self.card: Optional[FortuneCard] = None
        self._offwork_said: tuple = ("", set())      # (哪一天, 已經提醒過的分鐘數)
        self._clinic: dict = {}                      # 當天門診進度的記憶(見 _clinic_day)
        self._progress: list = []                    # 上一輪的門診進度(右鍵選單顯示)
        self._outfits: dict = {}
        self._outfit_day = ""
        self._wa = work_area()
        self.idle_seconds: Callable[[], Optional[float]] = input_idle_seconds
        self.user_away = False                       # 鍵盤滑鼠閒置 15 秒以上(見 user_away)
        self._has_rooms = True                       # 這台電腦有設定追蹤的診間
        self.ball: Optional[Ball] = None
        self.bubbles: list = []                      # 吹出來的泡泡(SoapBubble)
        self.wand: Optional[TeaserWand] = None
        self.hide: Optional[dict] = None             # 捉迷藏:{"pet": id, "t": 剩幾秒}
        self.clinic_busy = False                     # 看診中待診很多(小蟎冒汗)
        self._edges = (False, False)                 # 螢幕左右邊可不可以探頭
        self._away_max = 0.0                         # 這次離開最久閒置了幾秒
        self._napping = False
        self._can_save = True
        self.state = self._load()

    # ── 存讀檔 ──
    def today(self):
        return self._now().date()

    def _load(self) -> model.PetState:
        from ..atomic_io import safe_load_json_ex
        data, status = safe_load_json_ex(self.state_path, None)
        if status == "error":       # 暫時讀不到(被鎖住):不可用預設值覆蓋使用者的寵物
            self._can_save = False
            logging.warning("[桌面寵物] 狀態檔暫時讀不到，本次不存檔以免覆蓋")
        if status != "ok":
            return model.new_state(self.today(), self.rng)
        return model.state_from_dict(data, self.today(), self.rng)

    def save(self) -> None:
        if not self._can_save:
            return
        try:
            from ..atomic_io import atomic_write_json
            atomic_write_json(self.state_path, self.state.to_dict())
            self._dirty = False
        except Exception:  # noqa: BLE001
            logging.warning("[桌面寵物] 存檔失敗", exc_info=True)

    def mark(self) -> None:
        self._dirty = True
        self._outfits.clear()

    def outfit_cache(self, p: model.Pet) -> dict:
        """每格都要的服裝結果快取一下(節日判斷一天才變一次)。"""
        day = self.today().isoformat()
        if day != self._outfit_day:
            self._outfit_day = day
            self._outfits.clear()
        key = (p.id, p.stage, tuple(sorted(p.outfit.items())), p.hatched_on)
        o = self._outfits.get(key)
        if o is None:
            o = model.effective_outfit(self.state, p, self.today())
            self._outfits[key] = o
        return o

    # ── 開關 ──
    @property
    def enabled(self) -> bool:
        return bool(self.state.enabled)

    @property
    def scale(self) -> int:
        return 4 if self.state.scale == 4 else 3

    def set_enabled(self, on: bool) -> None:
        self.state.enabled = bool(on)
        if on:
            self.start()
        else:
            self.stop()
        self.save()

    def start(self) -> None:
        if self._after is not None:
            return
        self._wa = work_area()
        self._errors = 0
        # [外審 第 2 批第 4 輪] 重新打開寵物模式:前一段的門診進度記憶作廢、從頭觀察(跟主程式重開一樣)。
        # 關著的期間主程式可能已經看到某一節關診、改輪詢下一節;留著舊的「看診中」會永遠等不到
        # 那一節的回報,變成「沒確認」而擋掉當天的下班煙火。
        self._clinic = {}
        self._edges = free_edges(self._wa)
        self._away_max, self._napping = 0.0, False
        fun_events.subscribe(self._on_game)
        self._sync_views()
        self._poll_status(first=True)
        self._update_pore()
        mono = time.monotonic()
        self._last_mono = mono
        self._timers = {"status": mono + STATUS_SECS, "save": mono + SAVE_SECS, "wa": mono + 5,
                        "social": mono + 1, "chat": mono + self.rng.uniform(*CHAT_SECS)}
        self._after = self.root.after(TICK_SLOW_MS, self._tick)

    def stop(self) -> None:
        if self._after is not None:
            try:
                self.root.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = None
        fun_events.unsubscribe(self._on_game)
        if self.token is not None:
            self.token.destroy()
            self.token = None
        self.remove_ball()
        self.clear_toys()
        self.close_fortune()
        for v in list(self.views.values()):
            v.destroy()
        self.views.clear()
        for d in list(self._dialogs):
            try:
                d.destroy()
            except Exception:  # noqa: BLE001
                pass
        self._dialogs.clear()
        if self._pore is not None:
            GUARD.unregister(getattr(self, "_pore_hwnd", 0))
            try:
                self._pore.destroy()
            except Exception:  # noqa: BLE001
                pass
            self._pore = None

    def shutdown(self) -> None:
        self.stop()
        if self._dirty:
            self.save()

    # ── 視窗同步 ──
    def floor_y(self) -> float:
        return float(self._wa[3])

    def bounds(self, v: PetView) -> tuple:
        hw, _ = v.extent()
        if v.surface is not None and v.surface_rect:
            return v.surface_rect[0] + 10, v.surface_rect[2] - 10
        return self._wa[0] + hw, self._wa[2] - hw

    def _sync_views(self) -> None:
        ids = {p.id for p in self.state.pets}
        for pid in list(self.views):
            if pid not in ids:
                self.views.pop(pid).destroy()
        left, _t, right, _b = self._wa
        for i, p in enumerate(self.state.pets):
            v = self.views.get(p.id)
            if v is not None and v.pet is not p:
                v.pet = p
            if v is None:
                x = right - 160 - i * 170 - self.rng.random() * 40
                self.views[p.id] = PetView(self, p, max(left + 80, x), self.floor_y())

    def rebuild(self) -> None:
        for v in list(self.views.values()):
            v.destroy()
        self.views.clear()
        self.images.clear()
        self._sync_views()

    def own_hwnds(self) -> set:
        out = {v.hwnd for v in self.views.values()}
        if self.token is not None:
            out.add(self.token.hwnd)
        if self.card is not None:
            out.add(self.card.hwnd)
        if self.ball is not None:
            out.add(self.ball.hwnd)
        out.update(getattr(b, "hwnd", 0) for b in self.bubbles)
        if self.wand is not None:
            out.add(getattr(self.wand, "hwnd", 0))
        return out

    def _view(self, pid) -> Optional[PetView]:
        return self.views.get(pid)

    def wake_fast(self) -> None:
        """有東西在動:下一格馬上用快節奏(拖曳、甩出去要順)。"""
        if self._after is not None:
            try:
                self.root.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = self.root.after(TICK_FAST_MS, self._tick)

    # ── tick ──
    def _due(self, name: str, mono: float, every: float) -> bool:
        if mono >= self._timers.get(name, 0.0):
            self._timers[name] = mono + every
            return True
        return False

    def _tick(self) -> None:
        self._after = None
        fast = False
        GUARD.restore_pending()        # 熱鍵剛做完:在主執行緒同步放回(外審第 3 輪)
        if GUARD.suspended:            # 熱鍵動作中:寵物藏著,動畫暫停,不要把視窗叫回來
            self._last_mono = time.monotonic()
            if self.state.enabled:
                self._after = self.root.after(TICK_SLOW_MS, self._tick)
            return
        try:
            mono = time.monotonic()
            dt = min(.1, max(0.0, mono - self._last_mono))
            self._last_mono = mono
            if self._due("status", mono, STATUS_SECS):
                self._poll_status()
            if self._due("wa", mono, 5.0):
                self._wa = work_area()
                self._edges = free_edges(self._wa)
                for v in self.views.values():
                    if v.sink < 1:
                        v.move_now(force=True)          # 重申置頂
            idle = self.idle_seconds()
            self.user_away = user_away(idle)
            self._track_away(idle)
            self._track_cursor(mono)
            if self.user_away and self._due("social", mono, 1.0):   # 互相走過去也算爬,一樣等沒人在用
                self._social()
            if mono >= self._timers.get("chat", 0.0):
                self._timers["chat"] = mono + self.rng.uniform(*CHAT_SECS)
                self._chat()
            for v in list(self.views.values()):
                v.step(dt, mono)
            if self.token is not None:
                self.token.step(dt)
            if self.ball is not None:
                if self.ball.step(dt) == "expire":
                    self.remove_ball()
                else:
                    self._chase_ball()
            self._play_toys(dt)
            if self._dirty and self._due("save", mono, SAVE_SECS):
                self.save()
            fast = (self.token is not None or (self.ball is not None and not self.ball.resting)
                    or bool(self.bubbles) or self.wand is not None
                    or any(v.animating for v in self.views.values())
                    or self._cursor_near_pet())
            self._errors = 0
        except Exception:  # noqa: BLE001
            self._errors += 1
            logging.warning("[桌面寵物] tick 失敗（%d）", self._errors, exc_info=True)
            if self._errors >= _MAX_ERRORS:
                logging.error("[桌面寵物] 連續出錯，先關掉寵物;主程式不受影響")
                self.stop()
                return
        if self.state.enabled:
            self._after = self.root.after(TICK_FAST_MS if fast else TICK_SLOW_MS, self._tick)

    # ── 滑鼠逗牠玩 ──
    def _track_cursor(self, mono: float) -> None:
        cur = cursor_pos()
        if cur is None:
            self.cursor = None
            return
        if self.cursor is None or abs(cur[0] - self.cursor[0]) + abs(cur[1] - self.cursor[1]) > 2:
            self._cursor_moved_at = mono
            self._cursor_hist.append((mono, cur[0], cur[1]))
        self._cursor_hist = [h for h in self._cursor_hist if mono - h[0] <= .7]
        self.cursor = cur
        if not self.state.tease or self.state.hidden:
            return
        travel = sum(abs(b[1] - a[1]) + abs(b[2] - a[2])
                     for a, b in zip(self._cursor_hist, self._cursor_hist[1:], strict=False))
        if travel < 60:
            return
        for v in self.views.values():
            if (v.pet.stage > 0 and not v.busy and v.tease_cd <= 0 and v.sink == 0
                    and self._near(v, cur, 150)):
                v.state, v.t = "chase", 4.0
                if self.rng.random() < .35:
                    v.say(self.rng.choice(("抓得到嗎？", "等等我～", "嘿嘿")), 1.5)
                break

    def _near(self, v: PetView, pt: tuple, reach: float) -> bool:
        _hw, h = v.extent()
        return abs(pt[0] - v.x) < reach and v.y - h - 120 < pt[1] < v.y + 30

    def _cursor_near_pet(self) -> bool:
        return (self.state.tease and self.cursor is not None
                and any(self._near(v, self.cursor, 220) for v in self.views.values() if v.sink == 0))

    def cursor_still_for(self, secs: float) -> bool:
        return time.monotonic() - self._cursor_moved_at >= secs

    # ── 寵物之間 ──
    def _social(self) -> None:
        vs = [v for v in self.views.values() if v.sink == 0 and not v.busy and v.social_cd <= 0]
        for i, a in enumerate(vs):
            for b in vs[i + 1:]:
                if a.surface != b.surface or abs(a.y - b.y) > 6:
                    continue
                ahw, _ = a.extent()
                bhw, _ = b.extent()
                if abs(a.x - b.x) > ahw + bhw + 40:
                    continue
                if a.pet.stage == 0 and b.pet.stage == 0:
                    continue
                cd = self.rng.uniform(40, 90)
                a.social_cd = b.social_cd = cd
                self._interact(a, b)
                return

    def _interact(self, a: PetView, b: PetView) -> None:
        if b.pet.stage == 0 or a.pet.stage == 0:
            big, egg = (a, b) if b.pet.stage == 0 else (b, a)

            def _pat_egg() -> None:
                big.dir = 1 if egg.x > big.x else -1
                egg.wob = .6
                egg.emit("heart", 2)
                big.say(self.rng.choice(("要快點長大喔", "乖乖～", "我會保護你")), 1.8)
            ehw, _ = egg.extent()
            side = 1 if big.x > egg.x else -1
            big.walk_to(egg.x + side * (ehw + 10), then=_pat_egg)
            return
        kind = self.rng.choice(("greet", "cuddle", "chase"))
        if kind == "greet":
            a.dir, b.dir = (1 if b.x > a.x else -1), (1 if a.x > b.x else -1)
            a.state = b.state = "idle"
            a.t = b.t = 1.6
            a.say(self.rng.choice(("嗨！", "你好～", "一起玩？")), 1.6)
            b.say(self.rng.choice(("嗨嗨", "好呀！", "哈囉～")), 1.6)
            a.emit("heart")
        elif kind == "cuddle":
            ahw, _ = a.extent()
            bhw, _ = b.extent()
            side = 1 if b.x >= a.x else -1

            def _cuddle() -> None:
                b.dir = -side
                a.dir = side
                for v in (a, b):
                    v.mood, v.mood_t = "happy", 2.0
                    v.emit("heart", 2)
                b.say("貼貼～", 1.6)
            b.walk_to(a.x + side * (ahw + bhw) * .55, then=_cuddle)
        else:
            lo, hi = self.bounds(b)
            away = 1 if b.x >= a.x else -1
            target = min(max(b.x + away * 220, lo), hi)
            b.walk_to(target, speed=2.0, timeout=3.0)
            bhw, _ = b.extent()

            def _caught() -> None:
                a.say("抓到了！", 1.4)
                b.emit("heart")
            a.walk_to(b.x, follow=b, offset=-away * bhw, speed=2.2, timeout=3.2, then=_caught)

    def on_hatch(self, egg: PetView) -> None:
        egg.say("孵出來了！", 2.2)
        for v in self.views.values():
            if v is egg or v.pet.stage == 0 or v.busy or v.surface != egg.surface:
                continue
            side = 1 if v.x > egg.x else -1
            ehw, _ = egg.extent()

            def _welcome(v=v) -> None:
                v.say("歡迎你！", 1.8)
                v.emit("heart", 2)
            v.walk_to(egg.x + side * (ehw + 40), then=_welcome)

    def _chat(self) -> None:
        cands = [v for v in self.views.values() if v.pet.stage > 0 and not v.busy and v.sink == 0
                 and not v.bubbles and v.bubble_t <= 0]
        if not cands:
            return
        v = self.rng.choice(cands)
        v.say(talk.pick_line(v.pet.bond, self._now(), self.state.owner, v.pet.name, self.rng), 3.0)

    def _poll_status(self, first: bool = False) -> None:
        try:
            statuses = self.status_provider() or []
        except Exception:  # noqa: BLE001
            logging.debug("[桌面寵物] 取門診狀態失敗", exc_info=True)
            statuses = []
        self._has_rooms = bool(statuses)
        now = self._now()
        today = now.date().isoformat()
        before = set(self.state.meals.get("seen", [])) if self.state.meals.get("date") == today else set()
        events = model.tick_meals(self.state, now, real_clinic_slots(statuses))
        events += model.check_unlocks(self.state, now.date())
        if events:
            self.mark()
        self._show_events(events)
        cur = clock_slot(now)
        seen = set(self.state.meals.get("seen", []))
        fresh = offwork_mod.clinic_progress(statuses)
        clinic = self._clinic_day(today)
        # 查不到的看診中診間先沿用;一直查不到的記在 unresolved(不知道看完沒)
        progress = offwork_mod.carry_over(fresh, clinic["rooms"], now, clinic["unresolved"])
        talker = self._talker()
        if talker is not None and not first:
            if cur in seen and cur not in before:
                talker.say(talk.session_start_line(SLOT_LABEL[cur]), 2.8)
            last = self._last_slot
            # 換節的「辛苦了」:那一節還在看(拖班)、上一輪還在看(交給關診判斷說)、或已經說過,就不用時鐘說
            if (last is not None and last[0] == today and last[1] != cur and last[1] in before
                    and last[1] not in offwork_mod.running_slots(progress)
                    and last[1] not in clinic["running"] and last[1] not in clinic["ended"]):
                clinic["ended"].add(last[1])
                talker.say(talk.session_end_line(SLOT_LABEL[last[1]], self.state.owner), 3.0)
        self._last_slot = (today, cur)
        if self._greeted != today:
            self._greeted = today
            hol, is_day = holiday_info(now.date())
            if hol:
                name = catalog.HOLIDAY_BY_ID[hol].name
                for v in self.views.values():
                    v.say(f"是{name}耶！" if is_day else f"{name}快到了！", 2.6)
        if first:
            v = next(iter(self.views.values()), None)
            if v is not None:
                ok, _ = model.feed_status(self.state, now)
                v.say("肚子餓了～右鍵餵我" if ok else f"{self.state.owner}好！右鍵看看我", 2.6)
        self._daily_fun(now, progress, fresh, first, unknown=offwork_mod.unknown_rooms(statuses),
                        clinic_today=bool(seen) and self.state.meals.get("date") == today)

    # ── 今日運勢 / 下班倒數與門診進度 ──
    def _talker(self) -> Optional[PetView]:
        return next((x for x in self.views.values() if x.pet.stage > 0), None) or \
            next(iter(self.views.values()), None)

    def _clinic_day(self, today: str) -> dict:
        """當天的門診進度記憶(換日就重來):上一輪在看的節次、各節說過的待診門檻、已說過看完的節次、
        下班時間到了但還在看(等關診再放煙火)。"""
        if self._clinic.get("day") != today:
            self._clinic = {"day": today, "running": set(), "wait_said": {}, "ended": set(), "pending": False,
                            "rooms": {}, "unresolved": set()}
        return self._clinic

    def _daily_fun(self, now: datetime, progress: list, fresh: list, first: bool, *,
                   clinic_today: bool, unknown: Optional[set] = None) -> None:
        """progress = 合併沿用後的進度(判斷還在不在看);fresh = 這一輪真的查到的(放煙火的證據);
        unknown = 這一輪資料不可靠的診間(還沒查到/錯誤/快取顯示還在看),跟「沒確認」一樣擋煙火與合計。"""
        today = now.date().isoformat()
        slot = clock_slot(now)
        key = f"{today}|{slot}"
        # 今日運勢:早診、午診各自動跳一次(下午才上班的人也抽得到);夜診只在真的有夜診時跳,
        # 免得 17:30 換節時沒有夜診的人也跳一張籤、跟下班煙火擠在一起
        night_ok = slot != 3 or 3 in set(self.state.meals.get("seen", []))
        if self.state.fortune_seen != key and night_ok and not self.state.hidden and self.views:
            if self.show_fortune(auto_slot=slot):      # 熱鍵進行中沒跳 → 下一輪再跳
                self.state.fortune_seen = key
                self.mark()
        clinic = self._clinic_day(today)
        talker = self._talker()
        running = offwork_mod.running_slots(progress)
        # 還有「沒確認」的診間:合計人數當不知道(不能只加總查得到的,外審第 2 批第 3 輪)
        blocking = set(clinic["unresolved"]) | set(unknown or ())
        unresolved_slots = {k[1] for k in blocking}
        waiting = None if unresolved_slots else offwork_mod.waiting_total(progress)
        # 門診心情:看診中合計待診很多 → 冒汗,每一節說一次加油(剛開程式時只記下不說)
        self.clinic_busy = bool(running) and waiting is not None and waiting >= BUSY_WAIT
        busy_said = clinic.setdefault("busy_said", set())
        if self.clinic_busy and max(running) not in busy_said:
            busy_said.add(max(running))
            if not first and talker is not None:
                talker.say(f"好多人在等，{self.state.owner}加油！", 3.0)
        # 上一輪還在看的節次結束了:
        # - 診間全部關診 →「看完了」並跳一下;
        # - 資料不見了(沒有關診旗標)但時鐘已經過了那一節 → 照時鐘換節的說法「結束了」;
        # - 資料不見了、時鐘還在那一節 → 先不說,等換節時由時鐘說。
        # 下班時間已到在等關診 → 只有這一輪真的查到「全部關診」才放煙火(沒有證據就繼續等)。
        finished = offwork_mod.finished_slots(progress)
        for s in sorted(clinic["running"] - running):
            if s in clinic["ended"] or (s not in finished and s == slot):
                continue
            clinic["ended"].add(s)
            if clinic["pending"]:
                if s in finished and not blocking:
                    clinic["pending"] = False
                    self._celebrate_now(today)
            elif talker is not None and s in finished:
                talker.say(offwork_mod.session_done_line(s, self.state.owner), 3.0)
                self._cheer(small=True)
                self.root.after(2300, self._flop)
            elif talker is not None:
                talker.say(talk.session_end_line(SLOT_LABEL[s], self.state.owner), 3.0)
        clinic["running"] = running
        self._progress = progress
        if clinic["pending"] and fresh and not running and not blocking:
            # 等關診的期間沒收到乾淨的「全部關診」,但這一輪有查到新鮮資料、確定已經沒有在看的診間
            # (這一輪沒有新鮮資料、或還有一直查不到的診間,就不算,避免查詢失敗就放煙火)
            clinic["pending"] = False
            self._celebrate_now(today)
        # 待診降到 10/5/1/0 位各說一次(每一節分開算;剛開程式時只記下不說)
        for s in running:
            said = clinic["wait_said"].setdefault(s, set())
            w = (None if s in unresolved_slots or 0 in unresolved_slots
                 else offwork_mod.waiting_total([p for p in progress if p.slot == s]))
            n = offwork_mod.wait_due(w, said)
            if n is not None and not first and talker is not None:
                talker.say(offwork_mod.wait_line(n), 3.0)
        if not clinic_today:               # 今天沒有真的門診(週日、休診):不倒數
            return
        if self._offwork_said[0] != today:
            self._offwork_said = (today, set())
        said_t = self._offwork_said[1]
        for kind, m in offwork_mod.due(now, self.state.offwork, said_t, self.state.offwork_done):
            if kind == "left":
                said_t.add(m)
                if talker is not None:
                    extra = f"（還有 {waiting} 位）" if running and waiting else ""
                    talker.say(offwork_mod.line(m) + extra, 3.0)
            elif running or not fresh or blocking:
                # 時間到了但還在看診 —— 或這一輪根本沒查到新鮮資料、不知道看完沒 ——
                # 先不放煙火(一天只有一次),等真的關診或下一輪有新鮮資料再說
                if not clinic["pending"]:
                    clinic["pending"] = True
                    if talker is not None:
                        rest = f"還有 {waiting} 位，" if running and waiting else ""
                        talker.say(f"下班時間到了，{rest}再撐一下！", 3.5)
            else:
                self._celebrate_now(today)

    def _celebrate_now(self, today: str) -> None:
        self.state.offwork_done = today
        self.mark()
        self.celebrate_offwork()

    def show_fortune(self, v: Optional[PetView] = None, *, auto_slot: int = 0) -> bool:
        """秀一支籤,有秀出來回 True。auto_slot = 這一節自動跳的(同一節固定、節日大吉);
        0 = 右鍵「再抽一支」(每次新的)。熱鍵進行中不秀(見 GUARD.admit)。"""
        v = v or next(iter(self.views.values()), None)
        if v is None or self.state.hidden:
            return False
        day = self.today()
        if auto_slot:
            hol, is_day = holiday_info(day)
            holiday = catalog.HOLIDAY_BY_ID[hol].name if hol and is_day else ""
            f = fortune_mod.draw(day, self.state.fortune_salt, holiday, key=str(auto_slot))
            title = f"{SLOT_LABEL.get(auto_slot, '今日')}運勢"
        else:
            f = fortune_mod.draw(day, self.state.fortune_salt, key=f"extra{self.rng.randrange(1 << 30)}")
            title = "再抽一支"
        self.close_fortune()
        _hw, h = v.extent()
        # 持 GUARD 的鎖建立並登記:熱鍵的 suspend 不會夾在「籤卡出現」與「登記」之間
        with GUARD.admit() as ok:
            if not ok:
                return False
            try:
                self.card = FortuneCard(self, f, v.x, v.y - h, title=title)
            except Exception:  # noqa: BLE001
                logging.debug("[桌面寵物] 今日運勢顯示失敗", exc_info=True)
                self.card = None
                return False
        v.say(f"抽到{f.rank}！", 2.6)
        v.emit("spark", 3)
        return True

    def _cheer(self, small: bool) -> None:
        """一節看完:能跳的小蟎跳一下、冒星星(不算進跳舞次數與親密度)。"""
        if self.state.hidden:
            return
        for v in self.views.values():
            if v.pet.stage > 0 and v.state in ("eat", "evolve", "drag", "fall"):
                pass                             # 吃到一半/進化中/拖著/飛著:不打斷,只冒星星
            elif v.pet.stage > 0:
                v.state, v.dance_t, v.t, v.beat = "dance", 2.0 if small else 4.0, 0.0, -1
            else:
                v.wob = 1.0 if small else 1.5
            v.emit("spark", 2)
        self.wake_fast()

    def close_fortune(self) -> None:
        if self.card is not None:
            card, self.card = self.card, None
            card.destroy()

    def celebrate_offwork(self) -> None:
        """下班時間到:全部的小蟎一起跳舞、放煙火(不算進跳舞次數與親密度)。"""
        views = list(self.views.values())
        if not views or self.state.hidden:
            return
        self._cheer(small=False)
        views[0].say(f"下班囉！{self.state.owner}今天辛苦了～", 3.5)
        self._fireworks()
        self.wake_fast()

    def set_offwork(self, hhmm: str) -> None:
        """改下班時間;改了之後今天可以重新倒數。"""
        self.state.offwork = offwork_mod.normalize(hhmm)
        self.state.offwork_done = ""
        self._offwork_said = ("", set())
        self._clinic["pending"] = False
        self.mark()

    def _show_events(self, events) -> None:
        first = next(iter(self.views.values()), None)
        for e in events:
            if e.kind in ("fed", "info", "snack"):
                continue
            v = self._view(e.pet_id) if e.pet_id is not None else first
            if v is not None:
                v.say(e.text, 2.6)
                if e.kind == "bond":
                    v.emit("heart", 4)

    # ── 餵食 ──
    def offer_food(self, v: PetView) -> None:
        """選單「餵食」:食物出現在牠頭上,拖給誰就誰先吃;點一下或放著也會自動餵。"""
        ok, why = model.feed_status(self.state, self._now())
        if not ok:
            v.say(why)
            return
        if self.token is not None:
            return
        kind = model.meal_food(self.state, self.today(), self.rng)
        _hw, h = v.extent()
        with GUARD.admit() as ok:                  # 同籤卡:熱鍵進行中不冒出新視窗
            if not ok:
                return
            self.token = FoodToken(self, kind, v.x, v.y - h - 70)
        v.say("把食物拖給我～（點一下也可以）", 3.0)
        for w in self.views.values():
            if w.pet.stage > 0 and not w.busy:
                w.dir = 1 if v.x > w.x else -1
                w.mood, w.mood_t = "happy", 2.0
        self.wake_fast()

    def view_near(self, x: float, y: float) -> Optional[PetView]:
        best, best_d = None, 1e9
        for v in self.views.values():
            if v.sink > 0 or v.pet.stage == 0:
                continue
            hw, h = v.extent()
            d = abs(v.x - x)
            if d < hw + 50 and v.y - h - 80 < y < v.y + 40 and d < best_d:
                best, best_d = v, d
        return best

    def feed_from_token(self, target: Optional[PetView]) -> None:
        tok, self.token = self.token, None
        kind = tok.kind if tok is not None else None
        if tok is not None:
            tok.destroy()
        if kind == catalog.SNACK.id:
            self.snack(target=target)
        else:
            self.feed(target=target, kind=kind)

    # ── 點心(沒開診時;只加親密度) ──
    def offer_snack(self, v: PetView) -> None:
        ok, why = model.snack_status(self.state, self._now())
        if not ok:
            if why:
                v.say(why)
            return
        if self.token is not None:
            return
        _hw, h = v.extent()
        with GUARD.admit() as admitted:
            if not admitted:
                return
            self.token = FoodToken(self, catalog.SNACK.id, v.x, v.y - h - 70)
        v.say("點心來了～拖給我（點一下也可以）", 3.0)
        self.wake_fast()

    def snack(self, target: Optional[PetView] = None) -> None:
        ok, events = model.give_snack(self.state, self._now())
        if not ok:
            v = target or next(iter(self.views.values()), None)
            info = [e for e in events if e.kind == "info"]
            if v is not None and info:
                v.say(info[0].text)
            self._show_events([e for e in events if e.kind != "info"])
            return
        self.mark()
        for v in self.views.values():
            if v.pet.stage == 0:
                v.wob = .6
            else:
                v.start_eating(catalog.SNACK.id, at_mouth=v is target)
        self._show_events(events)
        self.save()
        self.wake_fast()

    def feed(self, target: Optional[PetView] = None, kind: Optional[str] = None) -> None:
        old = {p.id: p.stage for p in self.state.pets}
        food, events = model.feed(self.state, self._now(), self.rng, food=kind)
        if food is None:
            v = target or next(iter(self.views.values()), None)
            if v is not None and events:
                v.say(events[0].text)
            return
        self.mark()
        self._sync_views()
        for p in self.state.pets:
            v = self.views.get(p.id)
            if v is None or p.id not in old:
                continue
            if p.stage != old[p.id]:
                v.evo_from = old[p.id]
            if old[p.id] == 0:
                if v.evo_from is not None:
                    v.state, v.evo_t = "evolve", 1.3
                else:
                    v.wob = .6
            else:
                v.start_eating(food, at_mouth=v is target)
        self._show_events(events)
        self.save()
        self.wake_fast()

    # ── 互動 ──
    def pat(self, v: PetView, zone: str = "body") -> None:
        """點一下:摸頭 → 瞇眼享受;摸身體 → 怕癢跳一下;幾秒內戳太多下 → 鬧脾氣跳開(使用者 2026-12-04)。"""
        now = time.monotonic()
        if v.state in ("sleep", "flop"):
            if v.state == "sleep":
                v.say("嗯…醒了")
            v.state, v.t, v.napping = "idle", 1.0, False
        if now < v.grumpy_until:
            v.mood, v.mood_t = "sad", 1.0
            v.say("哼！", 1.0)
            return
        v.pokes = [t for t in v.pokes if now - t <= POKE_WINDOW] + [now]
        if v.pet.stage > 0 and len(v.pokes) >= POKE_LIMIT:
            v.pokes, v.grumpy_until = [], now + GRUMPY_SECS
            v.mood, v.mood_t = "sad", 3.0
            v.say("不要一直戳啦！", 2.0)
            if not v.busy:
                side = 1 if self.cursor is None or self.cursor[0] < v.x else -1
                v.dir = side
                v.state, v.vx, v.vy = "fall", side * 260.0, -220.0
                v.cand = (v.surface, v.surface_rect) if v.surface is not None and v.surface_rect else None
            self.wake_fast()
            return
        if v.pet.stage == 0:
            v.mood, v.mood_t = "happy", 1.0
            v.emit("heart", 3)
            v.wob = .6
        elif zone == "head":
            v.mood, v.mood_t = "happy", 1.8
            v.emit("heart", 3)
            v.squash = .12
            if self.rng.random() < .6:
                v.say(self.rng.choice(("好舒服～", "呼嚕呼嚕", "再摸一下嘛")), 1.6)
        else:
            v.mood, v.mood_t = "wow", 1.0
            v.emit("heart", 2)
            if self.rng.random() < .6:
                v.say(self.rng.choice(("好癢！", "嘻嘻不要啦", "哈哈哈")), 1.4)
            if not v.busy:
                v.state, v.vx, v.vy = "fall", 0.0, -170.0
                v.cand = (v.surface, v.surface_rect) if v.surface is not None and v.surface_rect else None
        self._show_events(model.record_pat(self.state, v.pet, self.today()))
        self.mark()
        self.wake_fast()

    def spin(self, v: PetView) -> None:
        """雙擊:開心地轉圈。"""
        if v.pet.stage == 0:
            v.wob = .8
            return
        if v.state in ("drag", "eat", "evolve"):
            return
        if v.state == "fall":
            v.vy = 0.0
            v.y = v.cand[1][1] if v.cand else self.floor_y()
            if v.cand:
                v.surface, v.surface_rect = v.cand
        v.state, v.dance_t, v.t, v.beat = "spin", .9, 0.0, -1
        v.say(self.rng.choice(("轉圈圈～", "咻～", "好開心！")), 1.4)
        self.wake_fast()

    def dance(self, v: PetView) -> None:
        if v.pet.stage == 0:
            v.say("蛋還不會跳舞")
            return
        v.state, v.dance_t, v.t, v.beat = "dance", 3.2, 0.0, -1
        self._show_events(model.record_dance(self.state, v.pet, self.today()))
        self.mark()
        self.wake_fast()

    def toggle_sleep(self, v: PetView) -> None:
        if v.state == "sleep":
            v.state, v.t = "idle", 1.0
            v.say("早安！")
        else:
            v.state = "sleep"
            v.say("呼…", 1.2)

    def drop(self, v: PetView, vx: float = 0.0, vy: float = 0.0) -> None:
        """放手:照甩的速度飛出去;下方有視窗就可能降落在它的上緣。"""
        hit = window_top_below(int(v.x), int(v.y), self.own_hwnds())
        v.cand = None
        if hit is not None:
            hwnd, _top = hit
            rect = window_rect(hwnd)
            if rect is not None:
                v.cand = (hwnd, rect)
        v.vx, v.vy = vx, vy
        v.state = "fall"
        v.y = min(v.y, self.floor_y())
        if abs(vx) > 600 or vy < -600:
            v.say(self.rng.choice(("哇～飛起來了", "咻——", "啊啊啊")), 1.2)
        self.wake_fast()

    # ── 丟球 ──
    def throw_ball(self, v: PetView, kind: str = "ball") -> None:
        if self.state.hidden:
            return
        self.remove_ball()
        _hw, h = v.extent()
        side = 1 if v.x < (self._wa[0] + self._wa[2]) / 2 else -1
        if kind == "frisbee":                      # 飛盤:飛得遠、飛得平
            vx, vy = side * (560 + self.rng.random() * 200), -300.0
        else:
            vx, vy = side * (420 + self.rng.random() * 180), -520.0
        with GUARD.admit() as ok:                  # 熱鍵進行中不冒出新視窗
            if not ok:
                return
            self.ball = Ball(self, v.x, v.y - h - 20, vx, vy, kind=kind)
        v.say("去接飛盤囉～" if kind == "frisbee" else "去撿球囉～", 1.6)
        self.wake_fast()

    # ── 飛盤、泡泡、逗貓棒、捉迷藏(使用者 2026-12-08) ──
    def _players(self) -> list:
        """可以玩玩具的:長大了、沒收回毛囊、站在地上、沒在躲。"""
        return [v for v in self.views.values() if v.pet.stage > 0 and v.sink == 0 and v.surface is None
                and v.state != "hiding" and v.hide_depth == 0]

    def _jump(self, v: PetView) -> None:
        v.state, v.vx, v.vy, v.cand = "fall", 0.0, -JUMP_VY, None
        v.jump_cd = 1.1
        v.squash = .1

    def _head(self, v: PetView) -> tuple:
        hw, h = v.extent()
        return v.x + v.dir * hw * .3, v.y - h * .6

    def _can_jump_at(self, v: PetView, x: float, y: float, reach_x: float) -> bool:
        hw, h = v.extent()
        return (v.jump_cd <= 0 and v.state not in ("fall", "drag", "eat", "evolve", "sleep", "hiding")
                and abs(x - v.x) < hw + reach_x and v.y - h - JUMP_REACH < y < v.y - h + 8)

    def _play_toys(self, dt: float) -> None:
        # 飛盤:從頭上飛過就跳起來接
        b = self.ball
        if b is not None and b.kind == "frisbee" and b.airborne:
            for v in self._players():
                hx, hy = self._head(v)
                hw, _h = v.extent()
                if v.state == "fall" and math.hypot(b.x - hx, b.y - hy) < b.r * 1.6 + hw * .6:
                    self._catch(v, air=True)
                    break
                if self._can_jump_at(v, b.x, b.y, 40):
                    self._jump(v)
        # 泡泡:追過去、跳起來戳破
        alive = []
        for bub in self.bubbles:
            if not bub.step(dt):
                bub.destroy()
                continue
            alive.append(bub)
        self.bubbles = alive
        for bub in list(self.bubbles):
            for v in self._players():
                hx, hy = self._head(v)
                hw, _h = v.extent()
                if math.hypot(bub.x - hx, bub.y - hy) < bub.r + hw * .5:
                    self.pop_bubble(bub, v)
                    break
                if self._can_jump_at(v, bub.x, bub.y, 30):
                    self._jump(v)
        # 逗貓棒:跟著滑鼠,小蟎追、跳起來撲
        w = self.wand
        if w is not None:
            w.age += dt
            if w.age >= w.LIFE:
                self.remove_wand()
            else:
                cur = self.cursor or cursor_pos()
                if cur is not None:
                    w.follow(cur)
                    w.place(w.x, w.y)
                tx, ty = w.tip
                for v in self._players():
                    hx, hy = self._head(v)
                    if v.state == "fall" and math.hypot(tx - hx, ty - hy) < 40 and v.jump_cd > .6:
                        if self.rng.random() < .5:
                            v.say(self.rng.choice(("抓到了！", "喵～", "嘿！")), 1.0)
                        v.emit("heart", 1)
                        v.jump_cd = .5                      # 一次撲到只算一下
                        self._show_events(model.record_play(self.state, v.pet, self.today()))
                        self.mark()
                    elif self._can_jump_at(v, tx, ty, 30):
                        self._jump(v)
        # 追的對象:泡泡/逗貓棒(站著發呆或走路的才去追)
        for v in self._players():
            if v.state in ("idle", "walk", "flop", "bubble", "wand"):
                want = "wand" if self.wand is not None else ("bubble" if self.bubbles else "")
                if want and v.state != want:
                    v.state = want
        # 捉迷藏計時
        if self.hide is not None:
            self.hide["t"] -= dt
            if self.hide["t"] <= 0:
                self._end_hide(found=False)

    def toy_target_x(self, v: PetView, kind: str) -> Optional[float]:
        if kind == "wand":
            return self.wand.tip[0] if self.wand is not None else None
        if not self.bubbles:
            return None
        return min(self.bubbles, key=lambda b: abs(b.x - v.x)).x

    def _catch(self, v: PetView, air: bool = False) -> None:
        b = self.ball
        if b is None:
            return
        b.held_by, b.hold_t, b.vx, b.vy, b.air_catch = v, 0.0, 0.0, 0.0, air
        v.mood, v.mood_t = "happy", 2.0
        v.emit("heart", 2)
        v.say(self.rng.choice(("接到了！", "好球！", "再丟一次～")), 1.8)
        for o in self.views.values():
            if o is not v and o.state == "ball":
                o.state, o.t = "idle", 1.0
        self._show_events(model.record_play(self.state, v.pet, self.today()))
        self.mark()

    def blow_bubbles(self, v: PetView) -> None:
        if self.state.hidden:
            return
        _hw, h = v.extent()
        with GUARD.admit() as ok:
            if not ok:
                return
            for k in range(6):
                if len(self.bubbles) >= 14:
                    break
                self.bubbles.append(SoapBubble(self, v.x + v.dir * (20 + k * 14), v.y - h - 10 - k * 8, self.rng))
        v.say("呼～泡泡！", 1.4)
        self.wake_fast()

    def pop_bubble(self, bub: SoapBubble, v: Optional[PetView]) -> None:
        if bub not in self.bubbles:
            return
        self.bubbles.remove(bub)
        bub.destroy()
        if v is not None:
            v.emit("heart", 1)
            if self.rng.random() < .35:
                v.say(self.rng.choice(("啵！", "破了～", "嘿嘿")), 1.0)
            self._show_events(model.record_play(self.state, v.pet, self.today()))
            self.mark()

    def toggle_wand(self) -> None:
        if self.wand is not None:
            self.remove_wand()
            return
        if self.state.hidden:
            return
        with GUARD.admit() as ok:
            if not ok:
                return
            self.wand = TeaserWand(self)
        self.wake_fast()

    def remove_wand(self) -> None:
        if self.wand is not None:
            w, self.wand = self.wand, None
            w.destroy()

    def clear_toys(self) -> None:
        for b in self.bubbles:
            b.destroy()
        self.bubbles = []
        self.remove_wand()
        if self.hide is not None:
            self._end_hide(found=None)

    HIDE_SECS = 30.0

    def start_hide(self, v: PetView) -> None:
        """捉迷藏:這隻躲到地面下只露出頭頂,30 秒內點到牠就贏。"""
        if self.state.hidden or v.pet.stage == 0 or self.hide is not None:
            return
        lo, hi = self.bounds(v)
        v.goal, v.peek, v.surface, v.surface_rect, v.cand = None, None, None, None, None
        v.x = lo + self.rng.random() * max(1.0, hi - lo)
        v.y = self.floor_y()
        v.vx = v.vy = 0.0
        v.state, v.hide_depth = "hiding", self.hide_depth_for(v)
        v._draw_bubble(None)
        v.bubbles.clear()
        v.move_now(force=True)
        self.hide = {"pet": v.pet.id, "t": self.HIDE_SECS}
        for o in self.views.values():
            if o is not v and o.pet.stage > 0:
                o.say("1、2、3…（偷看）", 2.0)
        self.wake_fast()

    HIDE_SHOW = .35                              # 捉迷藏時露出身體高度的幾成(外審:每個階段都要看得到頭)

    def hide_depth_for(self, v: PetView) -> float:
        """陷進地面的比例:只露出身體最上面 HIDE_SHOW 那一段(依這個階段實際的身高算)。"""
        _hw, h = v.extent()
        full = sprites.BASELINE_ROW * self.scale
        return max(0.0, min(.9, h * (1 - self.HIDE_SHOW) / full))

    def found(self, v: PetView) -> None:
        if self.hide is None or self.hide.get("pet") != v.pet.id:
            v.state, v.hide_depth = "idle", 0.0
            return
        self._end_hide(found=True)

    def _end_hide(self, found: Optional[bool]) -> None:
        """found:True 找到了、False 時間到、None 中途收掉(不記戰績)。"""
        h, self.hide = self.hide, None
        if h is None:
            return
        v = self.views.get(h["pet"])
        if v is not None:
            v.hide_depth = 0.0
            v.state, v.t = "idle", 1.0
            if found is not None:
                self._jump(v)
                v.say("被你找到了！" if found else "找不到我吧～嘿嘿", 2.0)
                v.emit("heart" if found else "spark", 3)
        if found is not None:
            try:
                from .. import game_records
                path = os.path.join(os.path.dirname(os.path.abspath(self.state_path)), game_records.GENERIC_FILE)
                game_records.record(path, "hideseek", "win" if found else "loss")
            except Exception:  # noqa: BLE001
                logging.debug("[桌面寵物] 捉迷藏記戰績失敗", exc_info=True)
        self.wake_fast()

    def remove_ball(self) -> None:
        if self.ball is not None:
            b, self.ball = self.ball, None
            b.destroy()

    def _chase_ball(self) -> None:
        b = self.ball
        if b is None or b.held_by is not None or b.drag is not None:
            return
        for v in self.views.values():
            if (v.pet.stage > 0 and v.sink == 0 and v.surface is None
                    and v.state in ("idle", "walk", "flop")):
                v.state = "ball"

    def try_catch(self, v: PetView) -> None:
        b = self.ball
        if b is None or b.held_by is not None or b.drag is not None:
            return
        hw, _h = v.extent()
        if abs(b.x - v.x) < hw * .8 + b.r and b.y + b.r >= v.y - 4 and abs(b.vy) < 80 and abs(b.vx) < 500:
            b.held_by, b.hold_t, b.vx, b.vy = v, 0.0, 0.0, 0.0
            v.state, v.t = "idle", 2.0
            v.mood, v.mood_t = "happy", 2.0
            v.emit("heart", 2)
            v.say(self.rng.choice(("抓到了！", "我的！", "再丟一次～")), 1.8)
            for o in self.views.values():
                if o is not v and o.state == "ball":
                    o.state, o.t = "idle", 1.0
            self._show_events(model.record_play(self.state, v.pet, self.today()))
            self.mark()

    # ── 螢幕邊緣探頭 ──
    def peek_side(self, v: PetView) -> int:
        """回 -1/1(往哪邊探頭)或 0(不探):成長過、站在地上、那一邊沒接別的螢幕、同時只一隻。"""
        if v.pet.stage == 0 or v.surface is not None:
            return 0
        if any(o.peek is not None or o.state in ("peek_go", "peek", "peek_back")
               for o in self.views.values() if o is not v):
            return 0
        left, right = self._edges
        if not (left or right):
            return 0
        if left and right:
            lo, hi = self.bounds(v)
            return -1 if v.x - lo < hi - v.x else 1
        return -1 if left else 1

    # ── 人不在 / 回來 ──
    def _track_away(self, idle: Optional[float]) -> None:
        """閒置 30 分鐘:打瞌睡;離開 10 分鐘以上回來:伸懶腰、說歡迎回來(使用者 2026-12-04)。"""
        if idle is None:
            return
        if idle >= IDLE_CRAWL_SECS:
            self._away_max = max(self._away_max, idle)
            if idle >= NAP_SECS:                 # 每一隻各自看:手上的動作做完了再睡
                self._napping = True
                for v in self.views.values():
                    if (not v.napping and v.pet.stage > 0
                            and v.state in ("idle", "walk", "peek_go", "peek", "peek_back", "flop")):
                        if v.peek is not None:
                            v.x, v.peek = v.peek["x0"], None
                        v.state, v.napping = "sleep", True
            return
        if self._away_max <= 0:
            return
        away, self._away_max = self._away_max, 0.0
        self._napping = False
        woke = False
        for v in self.views.values():
            if v.napping:
                v.napping = False
                if v.state == "sleep":
                    v.state, v.t, v.squash = "idle", 1.0, .2
                    woke = True
        talker = self._talker()
        if away >= WELCOME_SECS and talker is not None and not self.state.hidden:
            if woke:
                talker.say("（伸懶腰）", 1.4)
            talker.say(f"歡迎回來～離開了 {int(away // 60)} 分鐘", 3.0)
            talker.emit("heart", 2)
            self.wake_fast()

    # ── 小遊戲贏了 ──
    def _on_game(self, kind: str, info: dict) -> None:
        if not self.state.enabled:
            return
        events = model.record_game(self.state, kind, self.today(), counted=bool(info.get("counted")),
                                   level=str(info.get("level") or ""))
        self.mark()
        self.save()
        talker = self._talker()
        if self.state.hidden or talker is None:
            return
        record = bool(info.get("record"))
        streak = int(info.get("streak") or 0)
        if kind == "minesweeper":
            line = "破紀錄了！太強了～" if record else "過關了！好厲害～"
        else:
            line = f"{streak} 連勝！{self.state.owner}好強" if streak >= 3 else "贏了電腦！好厲害～"
        big = record or streak >= 3
        self._cheer(small=not big)
        talker.say(line, 3.0)
        if big:
            self._fireworks()
        self._show_events(events)

    def _fireworks(self) -> None:
        for k, delay in enumerate((0, 600, 1200, 1800)):
            kind = "spark" if k % 2 == 0 else "heart"
            self.root.after(delay, lambda kind=kind: [x.emit(kind, 3) for x in list(self.views.values())])

    # ── 一節看完:癱一下 ──
    def _flop(self) -> None:
        if self.state.hidden:
            return
        said = False
        for v in self.views.values():
            if v.pet.stage > 0 and v.state in ("idle", "walk", "dance"):
                v.state, v.t = "flop", 8.0
                if not said:
                    v.say("呼～癱一下", 2.0)
                    said = True

    def set_hidden(self, hidden: bool) -> None:
        self.state.hidden = bool(hidden)
        if hidden and self.token is not None:
            self.token.destroy()
            self.token = None
        if hidden:
            self.remove_ball()
            self.clear_toys()
        if hidden:
            self.close_fortune()
        self.mark()
        self.save()
        self._update_pore()
        self.wake_fast()

    def set_scale(self, scale: int) -> None:
        self.state.scale = 4 if scale == 4 else 3
        self.mark()
        self.rebuild()

    def set_tease(self, on: bool) -> None:
        self.state.tease = bool(on)
        self.mark()

    def disable_by_user(self) -> None:
        self.set_enabled(False)
        if self.on_user_disable:
            try:
                self.on_user_disable()
            except Exception:  # noqa: BLE001
                logging.debug("[桌面寵物] 同步勾選框失敗", exc_info=True)

    # ── 收回毛囊時，右下角留一個小毛孔可以點回來 ──
    def _update_pore(self) -> None:
        import tkinter as tk
        if not self.state.hidden:
            if self._pore is not None:
                GUARD.unregister(getattr(self, "_pore_hwnd", 0))
                self._pore.destroy()
                self._pore = None
            return
        if self._pore is not None:
            return
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
            w.attributes("-transparentcolor", KEY)
        except Exception:  # noqa: BLE001
            pass
        w.configure(bg=KEY)
        cv = tk.Canvas(w, width=46, height=22, bg=KEY, highlightthickness=0, bd=0, cursor="hand2")
        cv.pack()
        cv.create_oval(3, 6, 43, 20, fill="#5a3a2c", outline="#3a2216", width=2)
        cv.create_oval(11, 9, 35, 17, fill="#2a1a13", outline="")
        cv.bind("<Button-1>", lambda _e: self.set_hidden(False))
        _left, _top, right, bottom = self._wa
        w.geometry(f"46x22+{right - 70}+{bottom - 26}")
        w.update_idletasks()
        set_no_activate(w)
        self._pore = w
        self._pore_hwnd = _hwnd_of(w)
        GUARD.register(self._pore_hwnd)

    # ── 右鍵選單 ──
    def open_menu(self, v: PetView, x: int, y: int) -> None:
        import tkinter as tk
        prev = foreground_window()
        now = self._now()
        ok, label = model.feed_status(self.state, now)
        if not ok and not self._has_rooms:
            label = "餵食（總覽要先填診間，開診後才能餵）"
        if self.token is not None:
            ok, label = False, "食物在頭上，拖給我吃～"
        p = v.pet
        name = catalog.VARIETY_BY_ID[p.variety].name if p.stage == catalog.ADULT else catalog.STAGES[p.stage].name
        m = tk.Menu(self.root, tearoff=0, font=(FONT, 10))
        m.add_command(label=f"{p.name}・{name}{'・肚子餓' if p.hungry else ''}", state="disabled")
        m.add_command(label=f"親密度 {talk.hearts(p.bond)}", state="disabled")
        m.add_separator()
        m.add_command(label=label, command=lambda: self.offer_food(v), state="normal" if ok else "disabled")
        s_ok, s_label = model.snack_status(self.state, now)
        if s_label and self.token is None:
            m.add_command(label=s_label, command=lambda: self.offer_snack(v),
                          state="normal" if s_ok else "disabled")
        play = tk.Menu(m, tearoff=0, font=(FONT, 10))
        grown = "normal" if p.stage else "disabled"
        if self.ball is None:
            play.add_command(label="丟球", command=lambda: self.throw_ball(v), state=grown)
            play.add_command(label="丟飛盤", command=lambda: self.throw_ball(v, "frisbee"), state=grown)
        else:
            play.add_command(label="把球／飛盤收起來", command=self.remove_ball)
        play.add_command(label="吹泡泡", command=lambda: self.blow_bubbles(v), state=grown)
        play.add_command(label="收起逗貓棒" if self.wand is not None else "逗貓棒（跟著滑鼠 20 秒）",
                         command=self.toggle_wand)
        play.add_command(label="捉迷藏（30 秒內找到牠）", command=lambda: self.start_hide(v),
                         state="normal" if p.stage and self.hide is None else "disabled")
        m.add_cascade(label="陪牠玩", menu=play)
        m.add_command(label="跳舞", command=lambda: self.dance(v), state="normal" if p.stage else "disabled")
        m.add_command(label="摸摸", command=lambda: self.pat(v))
        m.add_command(label="叫醒" if v.state == "sleep" else "睡覺", command=lambda: self.toggle_sleep(v))
        m.add_separator()
        m.add_command(label="衣櫃、改名與稱呼…", command=lambda: self.open_wardrobe(p.id))
        have, total = model.dex_progress(self.state)
        m.add_command(label=f"圖鑑與毛囊家族…（{have}/{total}）", command=self.open_dex)
        m.add_command(label="再抽一支籤", command=lambda: self.show_fortune(v))
        off = tk.Menu(m, tearoff=0, font=(FONT, 10))
        off.add_command(label=offwork_mod.label(now, self.state.offwork), state="disabled")
        for line in offwork_mod.progress_lines(self._progress) or ["門診進度：目前沒有看診中的診間"]:
            off.add_command(label=line, state="disabled")
        off.add_separator()
        off_var = tk.StringVar(value=self.state.offwork)
        for hhmm in offwork_mod.PRESETS:
            off.add_radiobutton(label=hhmm + ("（預設）" if hhmm == offwork_mod.DEFAULT else ""),
                                value=hhmm, variable=off_var, command=lambda t=hhmm: self.set_offwork(t))
        off.add_radiobutton(label="關閉", value="", variable=off_var, command=lambda: self.set_offwork(""))
        m.add_cascade(label="下班倒數與門診進度", menu=off)
        tease_var = tk.BooleanVar(value=self.state.tease)
        m.add_checkbutton(label="滑鼠在旁邊晃，牠會追", variable=tease_var,
                          command=lambda: self.set_tease(tease_var.get()))
        size = tk.Menu(m, tearoff=0, font=(FONT, 10))
        size.add_radiobutton(label="3 倍（預設）", command=lambda: self.set_scale(3))
        size.add_radiobutton(label="4 倍", command=lambda: self.set_scale(4))
        m.add_cascade(label="大小", menu=size)
        m.add_separator()
        m.add_command(label="全部收回毛囊（右下角小毛孔點一下叫回來）", command=lambda: self.set_hidden(True))
        m.add_command(label="關閉寵物模式", command=self.disable_by_user)
        dialogs_before = len(self._dialogs)

        def _give_focus_back() -> None:
            # 選單選的是「開衣櫃/圖鑑」→ 使用者要操作那個對話框，不搶回來
            if len(self._dialogs) <= dialogs_before:
                restore_foreground(prev)

        try:
            m.tk_popup(x, y)          # Windows 上是原生選單：關掉才返回
        finally:
            try:
                m.grab_release()
            except Exception:  # noqa: BLE001
                pass
            if prev and prev not in self.own_hwnds():
                self.root.after(30, _give_focus_back)
            # 用完就銷毀(外審 P3:每開一次都留一個選單與回呼);等選到的指令執行完再銷毀
            self.root.after(500, lambda: _destroy_quietly(m))

    # ── 對話框 ──
    def _dialog(self, title: str):
        import tkinter as tk
        d = tk.Toplevel(self.root)
        d.title(title)
        d.attributes("-topmost", True)
        d.configure(bg="#f4f7f6")
        self._dialogs.append(d)
        d.update_idletasks()
        dh = _hwnd_of(d)
        GUARD.register(dh)                 # 置頂的寵物對話框,熱鍵期間也要藏

        def _gone(_e=None, dd=d, hh=dh):
            GUARD.unregister(hh)
            if dd in self._dialogs:
                self._dialogs.remove(dd)
        d.bind("<Destroy>", lambda e, dd=d: _gone() if e.widget is dd else None)
        return d

    def open_wardrobe(self, pet_id: int) -> None:
        WardrobeDialog(self, pet_id)

    def open_dex(self) -> None:
        DexDialog(self)


# ── 衣櫃 ──────────────────────────────────────────────────────────────

class WardrobeDialog:
    def __init__(self, ctl: DeskPetController, pet_id: int) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.ctl = ctl
        self.d = ctl._dialog("小蟎的衣櫃")
        self.pets = list(ctl.state.pets)
        self.pet_var = tk.StringVar()
        top = ttk.Frame(self.d, padding=10)
        top.pack(fill="both", expand=True)
        ttk.Label(top, text="寵物：").grid(row=0, column=0, sticky="w")
        self.pet_box = ttk.Combobox(top, textvariable=self.pet_var, state="readonly", width=16,
                                    values=[p.name for p in self.pets])
        self.pet_box.grid(row=0, column=1, sticky="w", pady=2)
        self.pet_box.bind("<<ComboboxSelected>>", lambda _e: self._load())
        self.pic = tk.Canvas(top, width=sprites.GW * 4, height=sprites.GH * 4, bg="#e3ecea",
                             highlightthickness=0)
        self.pic.grid(row=1, column=0, columnspan=2, pady=8)
        self.pic_item = self.pic.create_image(0, 0, anchor="nw")
        ttk.Label(top, text="名字：").grid(row=2, column=0, sticky="w")
        self.name_var = tk.StringVar()
        nf = ttk.Frame(top)
        nf.grid(row=2, column=1, sticky="w")
        ttk.Entry(nf, textvariable=self.name_var, width=12).pack(side="left")
        ttk.Button(nf, text="改名", command=self._rename).pack(side="left", padx=4)
        self.boxes: dict = {}
        for i, (slot, label) in enumerate(catalog.SLOT_NAMES.items()):
            ttk.Label(top, text=f"{label}:").grid(row=3 + i, column=0, sticky="w")
            var = tk.StringVar()
            box = ttk.Combobox(top, textvariable=var, state="readonly", width=16)
            box.grid(row=3 + i, column=1, sticky="w", pady=2)
            box.bind("<<ComboboxSelected>>", lambda _e, s=slot: self._choose(s))
            self.boxes[slot] = (box, var)
        ttk.Label(top, text="親密度：").grid(row=7, column=0, sticky="w")
        self.bond_lbl = ttk.Label(top, text="", foreground="#e8577e")
        self.bond_lbl.grid(row=7, column=1, sticky="w")
        ttk.Label(top, text="牠叫你：").grid(row=8, column=0, sticky="w")
        self.owner_var = tk.StringVar(value=ctl.state.owner)
        of = ttk.Frame(top)
        of.grid(row=8, column=1, sticky="w")
        ttk.Entry(of, textvariable=self.owner_var, width=12).pack(side="left")
        ttk.Button(of, text="設定", command=self._set_owner).pack(side="left", padx=4)
        ttk.Label(top, text=("還沒解鎖的衣服在圖鑑可以看到條件。\n節日前一週起，沒戴帽子的話會自動戴上節日帽。\n"
                             "親密度：餵食、點心、摸摸、跳舞、丟球、小遊戲贏了都會增加，越高說的話越多。"),
                  foreground="#5b6a68").grid(row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(top, text="完成", command=self.d.destroy).grid(row=10, column=1, sticky="e", pady=(8, 0))
        idx = next((i for i, p in enumerate(self.pets) if p.id == pet_id), 0)
        if self.pets:
            self.pet_box.current(idx)
        self._load()

    def _pet(self) -> Optional[model.Pet]:
        i = self.pet_box.current()
        return self.pets[i] if 0 <= i < len(self.pets) else None

    def _load(self) -> None:
        p = self._pet()
        if p is None:
            return
        self.name_var.set(p.name)
        self.bond_lbl.configure(text=f"{talk.hearts(p.bond)}  Lv{talk.bond_level(p.bond)}")
        st = self.ctl.state
        for slot, (box, var) in self.boxes.items():
            items = [it for it in catalog.ALL_ITEMS if it.slot == slot and st.has("items", it.id)]
            names = ["（不穿）"] + [it.name for it in items]
            box.configure(values=names, state="readonly" if (p.stage > 0 or slot == "hat") else "disabled")
            box._items = [""] + [it.id for it in items]   # type: ignore[attr-defined]
            cur = p.outfit.get(slot, "")
            var.set(names[box._items.index(cur)] if cur in box._items else names[0])  # type: ignore[attr-defined]
        self._draw()

    def _draw(self) -> None:
        p = self._pet()
        if p is None:
            return
        o = model.effective_outfit(self.ctl.state, p, self.ctl.today())
        look = sprites.Look(stage=p.stage, variety=p.variety, mood="happy", hat=o["hat"], cloth=o["cloth"],
                            feet=o["feet"], acc=o["acc"])
        self._img = self.ctl.images.look(look, 4, mirrored=False, bg="#e3ecea")
        self.pic.itemconfigure(self.pic_item, image=self._img)

    def _choose(self, slot: str) -> None:
        p = self._pet()
        box, _var = self.boxes[slot]
        i = box.current()
        if p is None or i < 0:
            return
        if model.set_outfit(self.ctl.state, p, slot, box._items[i]):  # type: ignore[attr-defined]
            self.ctl.mark()
            v = self.ctl.views.get(p.id)
            if v is not None:
                v.say("好看嗎？", 1.6)
        self._draw()

    def _set_owner(self) -> None:
        if model.set_owner(self.ctl.state, self.owner_var.get()):
            self.ctl.mark()
            self.owner_var.set(self.ctl.state.owner)
            p = self._pet()
            v = self.ctl.views.get(p.id) if p is not None else None
            if v is not None:
                v.say(f"知道了，{self.ctl.state.owner}！", 1.8)

    def _rename(self) -> None:
        p = self._pet()
        if p is not None and model.rename(p, self.name_var.get()):
            self.ctl.mark()
            self.pet_box.configure(values=[x.name for x in self.pets])
            self.pet_box.current(self.pets.index(p))


def _item_look(it: "catalog.Item") -> "sprites.Look":
    """穿著這一件的成蟲(圖鑑用)。"""
    return sprites.Look(stage=catalog.ADULT, mood="happy" if it.slot != "acc" else "normal",
                        hat=it.id if it.slot == "hat" else "", cloth=it.id if it.slot == "cloth" else "",
                        feet=it.id if it.slot == "feet" else "", acc=it.id if it.slot == "acc" else "")


# ── 圖鑑與毛囊家族 ────────────────────────────────────────────────────

class DexDialog:
    CELL_BG = "#e3ecea"

    def __init__(self, ctl: DeskPetController) -> None:
        from tkinter import ttk
        self.ctl = ctl
        self.d = ctl._dialog("小蟎圖鑑")
        self.d.geometry("760x560")
        self._imgs: list = []
        have, total = model.dex_progress(ctl.state)
        ttk.Label(self.d, text=f"已收集 {have} / {total}", font=(FONT, 12, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
        self.nb = ttk.Notebook(self.d)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)
        st = ctl.state
        self._grid_tab("品種", [(sprites.Look(stage=catalog.ADULT, variety=v.id), st.has("varieties", v.id),
                                 v.name, f"{v.kind}:{v.how}" + (f"\n{v.fact}" if v.fact else ""))
                                for v in catalog.VARIETIES])
        self._grid_tab("成長", [(sprites.Look(stage=i), st.has("stages", i),
                                 s.name + (f"（{s.legs} 對腳）" if s.legs else ""), s.fact)
                                for i, s in enumerate(catalog.STAGES)])
        for slot, label in catalog.SLOT_NAMES.items():
            items = [it for it in catalog.ALL_ITEMS if it.slot == slot]
            self._grid_tab(label, [(_item_look(it), st.has("items", it.id),
                                    it.name, f"解鎖：{it.unlock}") for it in items])
        self._grid_tab("食物", [(f.rows, st.has("foods", f.id), f.name,
                                 f"出現：{f.unlock}" + (f"\n{f.fact}" if f.fact else "")) for f in catalog.FOODS])
        self.family_tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.family_tab, text="毛囊家族")
        self._family()

    def _scroll_area(self, title: str):
        import tkinter as tk
        from tkinter import ttk
        outer = ttk.Frame(self.nb)
        self.nb.add(outer, text=title)
        cv = tk.Canvas(outer, bg="#f4f7f6", highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        inner = tk.Frame(cv, bg="#f4f7f6")
        inner.bind("<Configure>", lambda _e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window(0, 0, window=inner, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        cv.bind("<MouseWheel>", lambda e: cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        return inner

    def _grid_tab(self, title: str, entries) -> None:
        import tkinter as tk
        inner = self._scroll_area(title)
        for i, (look, unlocked, name, desc) in enumerate(entries):
            cell = tk.Frame(inner, bg="#ffffff", bd=1, relief="solid", padx=6, pady=6)
            cell.grid(row=i // 4, column=i % 4, padx=5, pady=5, sticky="nsew")
            if isinstance(look, sprites.Look):
                sp = sprites.render(look)
                scale = 2
            else:
                sp = sprites.render_rows(look)
                scale = 5
            if not unlocked:
                sp = sprites.silhouette(sp)
            img = self.ctl.images.photo(sp, scale, bg=self.CELL_BG)
            self._imgs.append(img)
            tk.Label(cell, image=img, bg=self.CELL_BG).pack()
            tk.Label(cell, text=name if unlocked else "???", bg="#ffffff",
                     font=(FONT, 10, "bold")).pack(anchor="w")
            tk.Label(cell, text=desc if unlocked or not desc.startswith(("普通", "照顧", "稀有", "節日", "隱藏"))
                     else desc.split("\n")[0], bg="#ffffff", fg="#5b6a68", font=(FONT, 9),
                     wraplength=150, justify="left").pack(anchor="w")

    def _family(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        for w in self.family_tab.winfo_children():
            w.destroy()
        st = self.ctl.state
        ttk.Label(self.family_tab, text=f"畫面上（{len(st.pets)}/{catalog.MAX_ON_SCREEN})",
                  font=(FONT, 11, "bold")).pack(anchor="w")
        for p in st.pets:
            self._row(self.family_tab, p, "送回毛囊", lambda pid=p.id: self._send(pid),
                      enabled=len(st.pets) > 1)
        ttk.Label(self.family_tab, text=f"毛囊家族裡在休息的（{len(st.family)})",
                  font=(FONT, 11, "bold")).pack(anchor="w", pady=(10, 0))
        if len(st.pets) >= catalog.MAX_ON_SCREEN:
            ttk.Label(self.family_tab, text="畫面已滿 3 隻：帶出來時會和下面選的那隻交換。",
                      foreground="#5b6a68").pack(anchor="w")
            self.swap_var = tk.StringVar(value=st.pets[0].name)
            ttk.Combobox(self.family_tab, textvariable=self.swap_var, state="readonly", width=14,
                         values=[p.name for p in st.pets]).pack(anchor="w", pady=2)
        box = self._scroll_frame(self.family_tab)
        for i, p in enumerate(st.family):
            self._row(box, p, "帶出來", lambda idx=i: self._bring(idx), enabled=True)
        if not st.family:
            ttk.Label(box, text="還沒有。成蟲每吃 8 餐會生一顆蛋，畫面滿了就會住進這裡。",
                      foreground="#5b6a68").pack(anchor="w")

    def _scroll_frame(self, parent):
        import tkinter as tk
        from tkinter import ttk
        holder = ttk.Frame(parent)
        holder.pack(fill="both", expand=True)
        cv = tk.Canvas(holder, highlightthickness=0, height=220)
        sb = ttk.Scrollbar(holder, orient="vertical", command=cv.yview)
        inner = ttk.Frame(cv)
        inner.bind("<Configure>", lambda _e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window(0, 0, window=inner, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return inner

    def _row(self, parent, p: model.Pet, btn: str, cmd, *, enabled: bool) -> None:
        import tkinter as tk
        from tkinter import ttk
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        img = self.ctl.images.look(sprites.Look(stage=p.stage, variety=p.variety), 1, mirrored=False,
                                   bg="#f4f7f6")
        self._imgs.append(img)
        tk.Label(row, image=img).pack(side="left")
        kind = catalog.VARIETY_BY_ID[p.variety].name if p.stage == catalog.ADULT else catalog.STAGES[p.stage].name
        ttk.Label(row, text=f"{p.name}・{kind}", width=18).pack(side="left", padx=6)
        ttk.Label(row, text=talk.hearts(p.bond), foreground="#e8577e").pack(side="left", padx=(0, 6))
        b = ttk.Button(row, text=btn, command=cmd)
        b.pack(side="left")
        if not enabled:
            b.state(["disabled"])

    def _send(self, pid: int) -> None:
        if model.send_to_family(self.ctl.state, pid):
            self.ctl.mark()
            self.ctl._sync_views()
        self._family()

    def _bring(self, idx: int) -> None:
        st = self.ctl.state
        swap = None
        if len(st.pets) >= catalog.MAX_ON_SCREEN:
            name = getattr(self, "swap_var", None)
            swap = next((p.id for p in st.pets if name is not None and p.name == name.get()), None)
        if model.bring_out(st, idx, swap):
            self.ctl.mark()
            self.ctl._sync_views()
        self._family()
