"""桌面上除了小蟎以外的小視窗：可以拖的食物、球和飛盤、泡泡、逗貓棒、籤卡。

和小蟎一樣無邊框、置頂、不搶焦點，建立後登記到 GUARD，熱鍵期間一起藏。
"""
from __future__ import annotations

import math
import random
import time
from typing import TYPE_CHECKING, Optional

from ..platform_win import set_no_activate
from ..platform_win import toplevel_hwnd as _hwnd_of
from ..ui_theme import plain_points
from . import catalog
from .desk import cursor_pos, destroy_quietly, move_window
from .overlay import GUARD

if TYPE_CHECKING:
    from .window import DeskPetController, PetView

KEY = "#ff00fe"              # 色鍵（透明）;任何圖都不會用到這個顏色
FONT = "Microsoft JhengHei UI"
GRAVITY = 1500.0             # px/s²
FLING_SCALE = 0.45           # 甩出去只用滑鼠速度的一部分(使用者 2026-12-04:原本太快)
FLING_MAX = 900.0            # 甩出去的最大速度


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
        self.returned = False                    # 牠丟回來給你的：等你撿，不再去追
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
        self.held_by, self.returned = None, False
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
        try:
            self.win.configure(bg=KEY)
            self.cv = tk.Canvas(self.win, width=w, height=h, bg=KEY, highlightthickness=0, bd=0, cursor=cursor)
            self.cv.pack()
        except Exception:
            self.destroy()                                  # 做到一半的視窗沒有人收得到
            raise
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
        cv.create_text(self.W / 2, y, text=title, font=(FONT, plain_points(cv, 10), "bold"), fill="#8a5a44", anchor="n")
        y += 22
        cv.create_text(self.W / 2, y, text=fortune.rank, font=(FONT, plain_points(cv, 24), "bold"), fill="#c62828", anchor="n")
        y += 44
        t = cv.create_text(self.W / 2, y, text=fortune.message, font=(FONT, plain_points(cv, 10)), fill="#3a2820", anchor="n",
                           width=self.W - 28, justify="center")
        y = cv.bbox(t)[3] + 10
        for label, value in (("幸運小物", fortune.item), ("幸運色", fortune.color), ("小叮嚀", fortune.tip)):
            cv.create_text(18, y, text=f"{label}：{value}", font=(FONT, plain_points(cv, 9)), fill="#5b4033", anchor="nw")
            y += 19
        y += 4
        cv.create_text(self.W / 2, y, text="（點一下收起來）", font=(FONT, plain_points(cv, 8)), fill="#a08878", anchor="n")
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
        destroy_quietly(self.win)
