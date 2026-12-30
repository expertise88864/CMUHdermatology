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
from typing import Any, Callable, Optional

from .. import fun_events
from ..platform_win import set_no_activate
from ..platform_win import toplevel_hwnd as _hwnd_of
from ..ui_theme import plain_points
from . import acts, album, catalog, faces, feel, life, lines, model, nature, poses, quirks, riddles, sprites, talk, trips
from . import fortune as fortune_mod
from . import offwork as offwork_mod
from .desk import (
    IDLE_CRAWL_MAX,
    IDLE_CRAWL_SECS,
    button_down,
    cursor_pos,
    destroy_quietly,
    foreground_window,
    free_edges,
    input_idle_seconds,
    move_window,
    restore_foreground,
    user_away,
    window_rect,
    window_top_below,
    work_area,
)
from .festivals import holiday_info
from .life_view import LifeMixin, LifeView
from .meals import SLOT_LABEL, clock_slot, real_clinic_slots
from .menu_watch import MenuWatch
from .moves import BITES, MotionView, bitten
from .overlay import GUARD
from .play_view import PlayMixin, PlayView
from .toys import FLING_MAX, FLING_SCALE, FONT, GRAVITY, KEY, Ball, FoodToken, FortuneCard, SoapBubble, TeaserWand, fling_velocity  # noqa: F401 — 其他地方從這裡拿
from .trip_view import TripMixin, held

TICK_FAST_MS = 33            # 有東西在動(拖曳、甩出去、走路):約 30 fps
TICK_SLOW_MS = 100           # 大家都在發呆/睡覺:10 fps,省電
TICK_CLINIC_MS = 250         # 看診中大家都捲著:更慢
STATUS_SECS = 30.0           # 每 30 秒看一次門診燈號
SAVE_SECS = 20.0             # 有變更時最多每 20 秒存一次
NAP_SECS = IDLE_CRAWL_MAX     # 閒置這麼久:打瞌睡(使用者 2026-12-04)
WELCOME_SECS = 10 * 60.0     # 離開超過 10 分鐘,回來時說「歡迎回來」
POKE_WINDOW = 6.0            # 這幾秒內戳太多下會鬧脾氣
POKE_LIMIT = 5
GRUMPY_SECS = 8.0
TOP = 46                     # 視窗上方留給對話泡泡/特效的高度
_MAX_ERRORS = 30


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
        small = tk.PhotoImage(master=self.master, width=sp.w, height=sp.h)
        small.put(" ".join("{" + " ".join(c or bg or KEY for c in sp.px[y * sp.w:(y + 1) * sp.w]) + "}" for y in range(sp.h)))
        if not bg:                                              # 疊在別的圖上面的：空的地方真的透明
            for n, c in enumerate(sp.px):
                if not c:
                    small.tk.call(small, "transparency", "set", n % sp.w, n // sp.w, 1)
        img = small.zoom(scale) if scale > 1 else small         # 先畫小張再放大，比一格一格填快很多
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

BOUNCE_MIN_VY = 380.0        # 落地速度超過這個就彈一下
ACTIVE_STATES = frozenset({"walk", "fall", "slide", "drag", "dance", "spin", "chase", "goto", "eat", "evolve",
                           "peek_go", "peek", "peek_back", "ball", "bubble", "wand"})
WALK_LOOK_STATES = frozenset({"walk", "chase", "goto", "peek_go", "peek_back", "ball", "bubble", "wand"})
JUMP_VY = 520.0              # 跳起來接飛盤/戳泡泡/撲逗貓棒的初速(約跳 90 px)
JUMP_REACH = 95.0            # 頭頂上方多高以內的東西,牠會跳起來碰


LET_GO_SECS = .6             # 拖著時滑鼠鍵沒按著這麼久，就當作放手
PEEK_EVERY = 40 * 60.0       # 多久才再到螢幕邊緣探頭一次
SOCIAL_SECS = (240.0, 540.0)     # 兩隻碰面以後，隔多久才再打招呼、貼貼、追著跑
FIRST_MEALS = 2              # 餵過幾餐以前，開診時床邊立牌子說可以餵
KNOWS_FEEDING = 20           # 餵過幾餐以後，肚子餓了不再加一句「右鍵餵我」
_COMFORT = ("差一點點而已！", "沒關係，再來一局？", "{owner}已經很棒了", "（拍拍）", "我陪你再玩一次")


def two_lines(text: str) -> str:
    """從最靠近中間的標點後面折行；沒有標點就從正中間。"""
    middle = len(text) / 2
    stops = [n for n, letter in enumerate(text, 1) if letter in "，。！？、：；」" and n < len(text) and text[n] not in "，。！？、：；」"]
    at = min(stops, key=lambda n: abs(n - middle), default=0)
    if not len(text) * .25 <= at <= len(text) * .75:
        at = round(middle)
    return text[:at].rstrip() + "\n" + text[at:].lstrip()


class PetView(PlayView, MotionView, LifeView):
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
        self.asked = ""                          # 這個泡泡在問你：下面有 `choices` 幾個按鈕（字、按了是什麼），一排兩個
        self.choices: tuple[tuple[str, str], ...] = ()
        self.answers: list[tuple[float, float, float, float, str]] = []
        self.riddle: Optional[riddles.Riddle] = None                 # 出給你猜、還沒說答案的那一題
        self.telling = False                     # 笑話講到一半：點一下就講下一句
        self.parts: list = []
        self.food: Optional[dict] = None
        self.evo_from: Optional[int] = None
        self.evo_t = 0.0
        self.sink = 1.0 if ctl.state.hidden else 0.0
        self.wob = 0.0
        self._live()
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
        self.breath = 0.0                        # 呼吸：每 4 秒一次
        self.blink = 3.0 + random.random() * 4   # 幾秒後眨眼；負的是正在眨
        self.rest = ""                           # 發呆時的姿勢：站著或趴著
        self.rest_t = 60.0 + random.random() * 120
        self._motion_start()
        self._img_at = (-1.0, -1.0)
        self._held_on = True                     # 手上的東西現在有沒有顯示
        self._sign = ""                          # 床邊小牌子上的字（看診中）
        self._sign_items: list = []
        self._joke_items: list = []              # 另一邊的「聽笑話」小牌子，和上面那塊各立各的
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
        self.held_item = self.cv.create_image(0, 0, anchor="sw", state="hidden")
        self.bubble_items: list = []
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<Motion>", lambda e: self._stroked(ctl.mono(), e.x_root))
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
        mood, sy, walk, frame, pose, gaze = self.mood, 1.0, False, self.frame, "", ""
        st = self.state
        if p.hungry and p.stage > 0 and mood == "normal":
            mood = "sad"
        if p.stage:
            pose, mood, frame, gaze = self._bearing(st, mood, frame)
        if p.hungry and p.stage > 0 and not pose:
            sy = .8
        if st in WALK_LOOK_STATES or st == "play" and self.stepping:
            walk = True
            if st in ("chase", "ball"):
                mood = "happy"
        elif st == "flop":                       # 看完一節:癱平
            sy, mood = .72, "happy"
        elif st in ("fall", "slide") and (abs(self.vx) > 200 or self.vy < -150):
            mood = "wow"
        elif st == "eat" and p.stage:
            mood, sy = self._eating()
        elif st in ("dance", "spin"):
            b = self.beat % 4
            sy = 1.12 if b in (0, 2) else .88
            walk, frame, mood = True, b % 2, "happy"
        stage = p.stage
        if st == "evolve" and self.evo_from is not None and int(self.evo_t / .1) % 2 == 0:
            stage = self.evo_from
        o = self.ctl.outfit_cache(p)
        if self.spring.moving:
            sy *= self.spring.tall
        elif st in ("idle", "offer") and stage and not p.hungry and pose not in (poses.CURL, poses.HOLD) and self._breathing():
            sy = 1.05                                # 吸氣
        if stage == 0:
            pose = gaze = ""
            o = {"hat": o.get("hat", "")}
        tail, ears = self._carriage(mood, walk) if stage else (0, 0)
        crack = stage == 0 and p.growth >= catalog.STAGES[0].need - 1
        return sprites.Look(stage=stage, variety=p.variety, mood=mood, frame=frame, walk=walk,
                            sy=round(sy, 2), hat=o.get("hat", ""), cloth=o.get("cloth", ""),
                            feet=o.get("feet", ""), acc=o.get("acc", ""), back=o.get("back", ""), mark=o.get("mark", ""), crack=crack, pose=pose, gaze=gaze, tail=tail, ears=ears,
                            cover=self.cover if pose == poses.CURL and st in ("curl", "sleep") else "")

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
        hop -= int(self._hop() * sc)
        look = self.look()
        self._settle(look)
        look = self._ease(look)
        key = (look, self.dir < 0)
        if key != self._img_key:
            self._img_key = key
            self.cv.itemconfigure(self.img_item, image=self.ctl.images.look(look, sc, mirrored=self.dir < 0))
        sink = max(self.sink, self.hide_depth) * sprites.BASELINE_ROW * sc
        left = self.w / 2 - sprites.GW * sc / 2 + wob
        at = (left, TOP + hop + sink)
        if at != self._img_at:                              # 沒動就不叫畫面重排，閒著時省一半
            self._img_at = at
            self.cv.coords(self.img_item, *at)
        self._place_held(look, left, TOP + sink)
        self.move_now()

    def _place_held(self, look: "sprites.Look", left: float, top: float) -> None:
        """手上或旁邊的東西：正在演的，或站著等你看時帶回來的那一樣。"""
        if self._place_prop(look, left, top):
            self._held_on = True
            return
        rows = held(self.ctl.state) if self.state == "back" and look.stage else ()
        if not rows:
            if self._held_on:
                self.cv.itemconfigure(self.held_item, state="hidden")
                self._held_on = False
            return
        self._held_on = True
        sc = self.ctl.scale
        x, y = poses.hand(look)
        if self.dir < 0:
            x = sprites.GW - x
        self.cv.itemconfigure(self.held_item, image=self.ctl.images.rows(rows, sc), state="normal", anchor="sw" if self.dir > 0 else "se")
        self.cv.coords(self.held_item, left + x * sc, top + (y - look.frame) * sc)

    def sign(self, text: str) -> None:
        """看診中要告訴你的事，寫在床邊的小牌子上，不動也不說話；空的是收起來。"""
        if text == self._sign and bool(self._sign_items) == bool(text):
            return
        self._sign = text
        for item in self._sign_items:
            self.cv.delete(item)
        self._sign_items = self._board(text) if text and self.sink <= 0 else []

    def joke_sign(self, text: str) -> None:
        """沒回答的笑話：床的另一邊立一塊牌子，點牌子才講；空的是收起來。"""
        for item in self._joke_items:
            self.cv.delete(item)
        self._joke_items = self._board(text, right=True) if text else []

    def _board(self, text: str, right: bool = False) -> list:
        base = TOP + sprites.BASELINE_ROW * self.ctl.scale
        words = self.cv.create_text(self.w - 6 if right else 6, base - 27, text=text, font=(FONT, plain_points(self.cv, 9)), fill="#5b4033", anchor="ne" if right else "nw")
        x1, y1, x2, y2 = self.cv.bbox(words)
        post = self.cv.create_line((x1 + x2) / 2, y2, (x1 + x2) / 2, base - 1, fill="#8a6b55", width=3)
        board = self.cv.create_rectangle(x1 - 4, y1 - 2, x2 + 4, y2 + 2, fill="#fbf3e4", outline="#8a6b55", width=2)
        self.cv.tag_raise(words)
        return [post, board, words]

    # ── 對話泡泡 / 特效 ──
    def say(self, text: str, secs: float = 2.4) -> None:
        if text and len(self.bubbles) < 4:
            self.bubbles.append((text, secs))

    def _draw_bubble(self, text: Optional[str]) -> None:
        for it in self.bubble_items:
            self.cv.delete(it)
        self.bubble_items, self.bubble_text, self.answers = [], text or "", []
        if not text or self.sink > 0:
            return
        asking = text == self.asked
        t = self.cv.create_text(0, 0, text=text, font=(FONT, plain_points(self.cv, 10)), fill="#3a2820", anchor="nw", width=0)
        x1, y1, x2, y2 = self.cv.bbox(t)
        if x2 - x1 > self.w - 18:                  # 一行放不下：折成兩行，不要被視窗邊緣切掉
            self.cv.itemconfigure(t, text=two_lines(text), width=self.w - 18)
            x1, y1, x2, y2 = self.cv.bbox(t)
        tw, th = x2 - x1, y2 - y1
        lines_of = (len(self.choices) + 1) // 2 if asking else 0
        if asking:                                 # 下面放按鈕，一排兩個
            tw, th = max(tw, 118 if lines_of < 2 else 168), th + 3 + 24 * lines_of
        h = self.top()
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
        if asking:
            wide = (tw - 8) / 2
            for n, (word, what) in enumerate(self.choices):
                left, top = bx + 7 + n % 2 * (wide + 8), by + th + 5 - 24 * (lines_of - n // 2)
                self.bubble_items.append(self.cv.create_rectangle(left, top, left + wide, top + 21, fill="#f7dfb0" if what in ("yes", "answer") else "#f3ece1", outline="#8a6b55"))
                self.bubble_items.append(self.cv.create_text(left + wide / 2, top + 10, text=word, font=(FONT, plain_points(self.cv, 10)), fill="#3a2820"))
                self.answers.append((left, top, left + wide, top + 21, what))

    def emit(self, kind: str, n: int = 1) -> None:
        if self.sink > 0:
            return
        sc = self.ctl.scale
        hw, h = self.extent()
        base = TOP + sprites.BASELINE_ROW * sc
        for _ in range(n):
            img = self.ctl.images.rows(catalog.PARTICLES.get(kind) or acts.MARKS[kind], max(2, sc - 1))
            side = random.random() * 2 - 1
            x = self.w / 2 + side * hw * .7
            y = base - h * (.6 + random.random() * .3 if kind == "sweat" else .95 + random.random() * .15)      # 從頭頂冒出來，不蓋在臉上
            vx, vy, secs = side * 9, -20 - random.random() * 25, 1.1 + random.random() * .5
            if kind == "crumb":                          # 嘴邊掉下來的碎屑
                x, y, vx, vy, secs = self.w / 2 + self.dir * hw * .9, base - h * .3, self.dir * (4 + random.random() * 10), 26, .4
            if kind == "puff":                           # 腳邊的灰塵往兩旁散開
                side = 1 if len(self.parts) % 2 else -1
                x, y, vx, vy, secs = self.w / 2 + side * hw * .8, base - 5, side * (26 + random.random() * 22), -9, .55
            it = self.cv.create_image(x, y, image=img, anchor="center")
            self.parts.append({"it": it, "x": x, "y": y, "vx": vx, "vy": vy, "life": secs, "age": 0.0})

    # ── 滑鼠:拖曳 / 甩出去 / 點一下 / 雙擊 ──
    def _press(self, e) -> None:
        if self.state == "hiding":                 # 捉迷藏:點到就找到了
            self.drag = None
            self.ctl.found(self)
            return
        if self.ctl.play_press(self):              # 正在玩遊戲:這一下是遊戲的
            self.drag = None
            return
        now = time.monotonic()
        self.drag = {"x": e.x_root, "y": e.y_root, "moved": False, "ox": e.x_root - self.x,
                     "oy": e.y_root - self.y, "loose": 0.0, "hit": self._joke_hit(getattr(e, "x", -1), getattr(e, "y", -1)), "riddle": self.riddle, "samples": [(now, float(e.x_root), float(e.y_root))]}

    def _motion(self, e) -> None:
        d = self.drag
        if not d:
            return
        if not d["moved"] and abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) > 4:
            d["moved"] = True
            self.state, self.act = "drag", None
            self.held_at, self.swing = None, feel.Swing()
            self.ctl.lifted(self)
            self.surface = self.surface_rect = self.cand = None
            self.goal = None
            self.peek = None                   # 從探頭的位置被抓走:就從這裡開始拖
            if self.food is not None:          # 吃到一半被抓走:食物直接算吃完
                self.food = None
                self.cv.itemconfigure(self.food_item, state="hidden")
            self.ctl.wake_fast()
        if d["moved"]:
            now = time.monotonic()
            d["loose"] = 0.0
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
        elif d and self.ctl.joke_clicked(self, d.get("hit", ""), d.get("riddle")):
            pass
        elif d and self.state != "spin":
            self.ctl.pat(self, zone=self.zone_at(getattr(e, "x", self.w / 2)))

    def _joke_hit(self, x: float, y: float) -> str:
        """按下去的那一刻按到什麼：按鈕是 `choices` 裡的那個字，牌子是 "sign"，都不是是空的。放開時問題可能已經收掉了，所以先記著。"""
        for left, top, right, bottom, what in self.answers:
            if left <= x <= right and top <= y <= bottom:
                return what
        if self._joke_items:
            left, top, right, bottom = self.cv.bbox(self._joke_items[1])
            if left <= x <= right and top <= y <= bottom:
                return "sign"
        return ""

    def _lost_grip(self, dt: float) -> None:
        """拖著的時候視窗被藏起來（熱鍵、鎖定畫面），Windows 不會說你放手了：滑鼠鍵早就沒按著，就當作放手。"""
        if self.drag is None:
            if self.state == "drag":
                self.ctl.drop(self)
            return
        self.drag["loose"] = 0.0 if button_down() else self.drag["loose"] + dt
        if self.drag["loose"] > LET_GO_SECS:
            moved, self.drag = self.drag["moved"], None
            if moved:
                self.ctl.drop(self)

    def zone_at(self, cx: float) -> str:
        """點在畫布 x = cx:面向那一側的前段是「頭」,其餘是「身體」(圖的頭朝 dir 那邊)。"""
        hw, _h = self.extent()
        return "head" if (cx - self.w / 2) * self.dir > hw * .15 else "body"

    def _double(self, _e) -> None:
        if not self.ctl.play_press(self):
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
        self.impact = max(self.impact, self.vy)
        if self.vy > BOUNCE_MIN_VY:
            self._thud(self.vy)
            self.vy = -self.vy * .38
            self.vx *= .7
            return
        self._thud(self.vy)
        self.vy = 0.0
        self.surface, self.surface_rect, self.cand = hwnd, rect, None
        if self.food is not None:
            self.state, self.t = "eat", 0.0
        elif abs(self.vx) > 40:
            self.state = "slide"
        else:
            self.vx = 0.0
            self.state, self.t = "idle", .6
        speed, self.impact = self.impact, 0.0
        if self.tossed:
            self.tossed = False
            ctl.put_down(self, speed)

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
        for attr in ("mood_t", "wob", "social_cd", "tease_cd", "jump_cd"):
            setattr(self, attr, getattr(self, attr) - dt)
        if self.mood_t <= 0 and self.mood != "normal":
            self.mood = "normal"
        hungry = self.pet.hungry and self.pet.stage > 0
        speed = (14 if hungry else 28) * (sc / 3) * (1 if self.pet.stage == catalog.ADULT else .8)
        crawl = speed * .4 * acts.WALK[self.pet.nature]    # 閒置時的慢慢爬(約 11 px/s，看性格)
        self.ft += dt
        self.breath += dt
        self.blink -= dt
        self._lost_grip(dt)
        self._step_life(dt)
        self._step_motion(dt)
        st = self.state
        if st in ("idle", "walk", "chase", "goto") and ctl.quiet and self.pet.stage > 0:      # 看診中不走、不追、不去找別隻，站一下就捲起來
            self.goal = None
            self.state, self.t = "idle", (min(self.t, 1.5) if st == "idle" else 1.0) - dt
            if self.t <= .3:
                self.state, self.rest = "curl", ""
        elif st == "curl":
            if not ctl.quiet:
                self.state, self.t = "idle", 1.0
        elif st == "pillow":
            self.t -= dt
            if self.t <= 0:
                self.state, self.frame = "curl" if ctl.quiet else "idle", 0
        elif st == "back":
            self.t -= dt
            if self.t <= 0 or not ctl.state.trips["waiting"]:
                self.state, self.t = "idle", 1.0
        elif st == "idle":
            if self.pet.stage == 0:
                if not ctl.quiet and random.random() < dt * .25:
                    self.wob = .5
            else:
                self.t -= dt / nature.BY_ID[self.pet.nature].pace
                self.rest_t -= dt
                if self.rest_t <= 0:                       # 站久了換個姿勢：坐著、趴著、捲著，看性格
                    self.rest, self.rest_t = acts.rest(self.pet.nature, ctl.rng), 120.0 + random.random() * 240
                if self.t <= 0:
                    r = random.random()
                    side = ctl.peek_side(self) if ctl.user_away and r < .1 else 0
                    if side:                            # 沒人在用:偶爾爬到螢幕邊緣探頭
                        self.state, self.dir, self.t = "peek_go", side, 0.0
                    elif ctl.user_away and r < .75:     # 沒人在用電腦才慢慢爬
                        self.state, self.t, self.rest, self.rest_t = "walk", 3 + random.random() * 6, "", min(self.rest_t, 25.0)
                        home = ctl.homeward(self)
                        if home and random.random() < .7:
                            self.dir = home
                        elif random.random() < .4:
                            self.dir *= -1
                    elif r > (.8 if ctl.user_away else .996):   # 有人在用電腦：一小時轉身幾次就好，不要在眼角一直動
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
                ctl.danced(self)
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
                elif int(self.t / .4 + .5) > BITES - f["bites"] and f["bites"] > 0:
                    f["bites"] -= 1
                    self.emit("crumb", 1)
                self._draw_food()
                if f["landed"] and self.t > 1.8:
                    self.food = None
                    self.cv.itemconfigure(self.food_item, state="hidden")
                    self.mood, self.mood_t = "happy", 1.2
                    self.emit("heart", 3)
                    if f["kind"] == "shiny":
                        self.shiny_until = now_mono + 30 * 60
                    self.fed_at = now_mono
                    if f["kind"] == "sebum":
                        ctl.touch(self, "munch", 2.4)
                    else:
                        self.say(f"好吃！{catalog.FOOD_BY_ID[f['kind']].name}")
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
            if not ctl.quiet and random.random() < dt * .3:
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
        elif self.surface is None and self.state in ("idle", "curl", "sleep") and self.y < ctl.floor_y() - 2:
            if ctl.quiet:                            # 拖到一半被別的事打斷，停在半空中：看診中直接放回地上
                lo, hi = ctl.bounds(self)
                self.x, self.y = min(max(self.x, lo), hi), ctl.floor_y()
            else:
                self.state, self.vx, self.vy = "fall", 0.0, 0.0
        # 閃亮皮脂 / 金閃 / 彩虹
        v = catalog.VARIETY_BY_ID[self.pet.variety]
        if not ctl.quiet and (self.shiny_until > now_mono or (v.shine and self.pet.stage == catalog.ADULT)) \
                and random.random() < dt * .8:
            self.emit("spark")
        # 泡泡
        if self.bubble_t > 0:
            self.bubble_t -= dt
            if self.bubble_t <= 0:
                missed = bool(self.answers)
                self._draw_bubble(None)
                self.telling = self.telling and bool(self.bubbles)
                if missed:
                    ctl.joke_missed(self)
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
        if ctl.quiet or not ctl.user_away:
            pk, self.peek = self.peek, None
            if st == "peek" and pk is not None:
                self.x = pk["x0"]
                self.squash = .15
                if not ctl.quiet:
                    self.say(life.pick(ctl.state, lines.FOUND, ctl.rng), 1.6)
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
                ctl._timers["peek"] = ctl.mono() + PEEK_EVERY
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
                    self.say(life.pick(ctl.state, lines.PEEK, ctl.rng), 1.8)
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
        return (self.state in ACTIVE_STATES or self._hurry() or bool(self.parts) or self.wob > 0
                or 0 < self.sink < 1 or self.sink != (1.0 if self.ctl.state.hidden else 0.0))

    def _draw_food(self) -> None:
        f = self.food
        if f is None:
            return
        size = max(2, self.ctl.scale - 1)
        img = self.ctl.images.rows(bitten(catalog.FOOD_BY_ID[f["kind"]].rows, BITES - f["bites"], self.dir > 0), size)
        self.cv.itemconfigure(self.food_item, image=img, state="normal" if f["bites"] > 0 else "hidden")
        self.cv.coords(self.food_item, f["x"] - 4 * size, f["y"] - 8 * size)

    def start_eating(self, kind: str, *, at_mouth: bool = False) -> None:
        sc = self.ctl.scale
        hw, _ = self.extent()
        fx = self.w / 2 + self.dir * min(self.w / 2 - 20, hw + 6)
        base = TOP + sprites.BASELINE_ROW * sc - sc
        self.food = {"kind": kind, "x": fx, "y": base if at_mouth else 4.0, "vy": 0.0, "floor": base,
                     "landed": at_mouth, "bites": BITES}
        self.goal = None
        if self.state in ("drag", "fall"):
            return
        self.state, self.t = "eat", 0.0


# ── 控制器 ────────────────────────────────────────────────────────────

class DeskPetController(PlayMixin, LifeMixin, TripMixin):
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
        self._menu_watch = MenuWatch(root)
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

    def refresh_wins(self) -> list:
        """重讀各遊戲贏了幾次；因此拿到的家具一起回報（一次很多件時只說件數）。"""
        from ..game_records import wins
        folder = os.path.dirname(self.state_path)
        self.state.wins = wins(lambda name: os.path.join(folder, name))
        events = model.check_unlocks(self.state, self.today())
        if events:
            self.mark()
        return events if len(events) < 3 else [model.Event("unlock", None, f"小窩和衣櫃多了 {len(events)} 件東西")]

    def mark(self) -> None:
        self._dirty = True
        self._outfits.clear()

    def outfit_cache(self, p: model.Pet) -> dict:
        """每格都要的服裝結果快取一下(節日判斷一天才變一次)。`mark` 是天生的記號，跟著一起走。"""
        day = self.today().isoformat()
        if day != self._outfit_day:
            self._outfit_day = day
            self._outfits.clear()
        key = (p.id, p.stage, tuple(sorted(p.outfit.items())), p.hatched_on, p.mark)
        o = self._outfits.get(key)
        if o is None:
            o = model.effective_outfit(self.state, p, self.today()) | {"mark": p.mark if p.stage else ""}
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
                        "social": mono + 1}
        self._life_start(mono)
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
        self._trip_stop()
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

    def _move_in(self) -> None:
        """螢幕換了大小或少了一個：把留在外面的接回來，站回新的地板。"""
        for v in self.views.values():
            if v.state in ("drag", "fall") or v.surface is not None:
                continue
            lo, hi = self.bounds(v)
            v.peek, v.goal = None, None
            v.x, v.y = min(max(v.x, lo), hi), self.floor_y()
            if v.state in ("goto", "peek_go", "peek", "peek_back"):
                v.state, v.t = "idle", 1.0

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
                spot = life.spot(self.state, p.id)       # 你上次把牠放在哪裡，就從那裡出來
                if spot is not None:
                    x = min(right - 80, left + spot * (right - left))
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
        if self.find_card is not None:
            out.add(self.find_card.hwnd)
        if self.ball is not None:
            out.add(self.ball.hwnd)
        out.update(getattr(b, "hwnd", 0) for b in self.bubbles)
        if self.wand is not None:
            out.add(getattr(self.wand, "hwnd", 0))
        if self.game is not None:
            out.update({getattr(self.game.board, "hwnd", 0), getattr(self.game, "hwnd", 0)} - {0})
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
    def mono(self) -> float:
        return time.monotonic()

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
            dt = min(.3 if self.quiet else .1, max(0.0, mono - self._last_mono))
            self._last_mono = mono
            if self._due("status", mono, STATUS_SECS):
                self._poll_status()
            if self._due("wa", mono, 5.0):
                before, self._wa = self._wa, work_area()
                self._edges = free_edges(self._wa)
                if self._wa != before:
                    self._move_in()
                for v in self.views.values():
                    if v.sink < 1:
                        v.move_now(force=True)          # 重申置頂
            idle = self.idle_seconds()
            self.user_away = user_away(idle)
            self._track_away(idle)
            self._track_cursor(mono)
            if self.user_away and not self.quiet and self._due("social", mono, 1.0):   # 互相走過去也算爬,一樣等沒人在用
                self._social()
            self._alone_poll(mono)
            self._life_tick(mono, dt, idle)
            for v in list(self.views.values()):
                v.step(dt, mono)
            if self.token is not None:
                self.token.step(dt)
            if self.ball is not None:
                if self.ball.step(dt) == "expire":
                    self.remove_ball()
                else:
                    self._fetch()
                    self._chase_ball()
            self._play_toys(dt)
            self._step_game(dt)
            if self._dirty and self._due("save", mono, SAVE_SECS):
                self.save()
            fast = (self.token is not None or (self.ball is not None and not self.ball.resting)
                    or bool(self.bubbles) or self.wand is not None or self.game_moving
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
            self._after = self.root.after(TICK_FAST_MS if fast else TICK_CLINIC_MS if self.quiet else TICK_SLOW_MS, self._tick)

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
        if not self.state.tease or self.state.hidden or self.quiet:
            return
        travel = sum(abs(b[1] - a[1]) + abs(b[2] - a[2])
                     for a, b in zip(self._cursor_hist, self._cursor_hist[1:], strict=False))
        if travel < 60:
            return
        for v in self.views.values():
            if (v.pet.stage > 0 and not v.busy and v.tease_cd <= 0 and v.sink == 0
                    and self._near(v, cur, 150) and mono - v.rub.last > .4):         # 手在牠身上是在摸，不是在逗
                v.state, v.t = "chase", 4.0
                if self.rng.random() < .35:
                    v.say(self.rng.choice(("抓得到嗎？", "等等我～", "嘿嘿")), 1.5)
                break

    def _near(self, v: PetView, pt: tuple, reach: float) -> bool:
        _hw, h = v.extent()
        return abs(pt[0] - v.x) < reach and v.y - h - 120 < pt[1] < v.y + 30

    def _cursor_near_pet(self) -> bool:
        return (not self.quiet and self.state.tease and self.cursor is not None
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
                cd = self.rng.uniform(*SOCIAL_SECS)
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
            hello = life.pick(self.state, dict(lines.MEET), self.rng)
            a.say(hello, 1.8)
            b.say(dict(lines.MEET)[hello], 1.8)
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
                if self.rng.random() < .6:                          # 靠在一起，不一定要說話
                    b.say(life.pick(self.state, lines.CUDDLE, self.rng), 1.8)
            b.walk_to(a.x + side * (ahw + bhw) * .55, then=_cuddle)
        else:
            lo, hi = self.bounds(b)
            away = 1 if b.x >= a.x else -1
            target = min(max(b.x + away * 220, lo), hi)
            b.walk_to(target, speed=2.0, timeout=3.0)
            bhw, _ = b.extent()

            def _caught() -> None:
                a.say(life.pick(self.state, lines.CAUGHT, self.rng), 1.6)
                b.emit("heart")
            a.walk_to(b.x, follow=b, offset=-away * bhw, speed=2.2, timeout=3.2, then=_caught)

    def on_hatch(self, egg: PetView) -> None:
        egg.say(f"你好，我是{egg.pet.name}", 2.4)
        for v in self.views.values():
            if self.quiet or v is egg or v.pet.stage == 0 or v.busy or v.surface != egg.surface:
                continue
            side = 1 if v.x > egg.x else -1
            ehw, _ = egg.extent()

            def _welcome(v=v) -> None:
                v.say("歡迎你！", 1.8)
                v.emit("heart", 2)
            v.walk_to(egg.x + side * (ehw + 40), then=_welcome)

    def _poll_status(self, first: bool = False) -> None:
        try:
            statuses = self.status_provider() or []
            self._has_rooms = bool(statuses)
        except Exception:  # noqa: BLE001
            logging.debug("[桌面寵物] 取門診狀態失敗", exc_info=True)
            statuses = []                                    # 有沒有填診間沿用上一次知道的
        self.state.no_rooms = not self._has_rooms
        now = self._now()
        today = now.date().isoformat()
        before = set(self.state.meals.get("seen", [])) if self.state.meals.get("date") == today else set()
        events = model.tick_meals(self.state, now, real_clinic_slots(statuses))
        events += model.check_unlocks(self.state, now.date())
        if events:
            self.mark()
        self._show_events(events, unasked=True)
        cur = clock_slot(now)
        seen = set(self.state.meals.get("seen", []))
        fresh = offwork_mod.clinic_progress(statuses)
        clinic = self._clinic_day(today)
        # 查不到的看診中診間先沿用;一直查不到的記在 unresolved(不知道看完沒)
        progress = offwork_mod.carry_over(fresh, clinic["rooms"], now, clinic["unresolved"])
        talker = self._talker()
        if talker is not None and not first:
            last = self._last_slot
            # 換節的「辛苦了」:那一節還在看(拖班)、上一輪還在看(交給關診判斷說)、或已經說過,就不用時鐘說
            if (last is not None and last[0] == today and last[1] != cur and last[1] in before
                    and last[1] not in offwork_mod.running_slots(progress)
                    and last[1] not in clinic["running"] and last[1] not in clinic["ended"]):
                clinic["ended"].add(last[1])
                if not self._away():
                    self._session_over(talker, talk.session_end_line(SLOT_LABEL[last[1]], self.state.owner), last[1], bool(offwork_mod.running_slots(progress)))
        self._last_slot = (today, cur)
        if self._greeted != today:
            self._greeted = today
            hol, is_day = holiday_info(now.date())
            if hol and is_day:
                for v in self.views.values():
                    v.say(f"是{catalog.HOLIDAY_BY_ID[hol].name}耶！", 2.6)
            elif hol and talker is not None and (key := f"soon:{hol}:{now.year}") not in self.state.life["told"]:      # 一個節日說一次就好
                self.state.life["told"].append(key)
                self.mark()
                talker.say(f"{catalog.HOLIDAY_BY_ID[hol].name}快到了！", 2.6)
        if first:
            v = next(iter(self.views.values()), None)
            if v is not None:
                for text, secs in self._hello(v.pet, now):
                    v.say(text, secs)
        self._daily_fun(now, progress, fresh, first, unknown=offwork_mod.unknown_rooms(statuses),
                        clinic_today=bool(seen) and self.state.meals.get("date") == today)
        if self.quiet and self.views and self.state.stats.get("meals_total", 0) < FIRST_MEALS and model.feed_status(self.state, now)[0]:
            v = next(iter(self.views.values()))
            if v.pet.stage == 0:
                v.sign(v._sign or "右鍵餵我")                             # 剛養的人還不知道開診就能餵

    def _hello(self, pet: model.Pet, now: datetime) -> list[tuple[str, float]]:
        """剛出來的第一句：該知道的先說，知道了就只是打招呼。"""
        ok, _ = model.feed_status(self.state, now)
        if pet.stage == 0:
            left = f"再 {catalog.STAGES[0].need - pet.growth} 餐就孵出來"
            return [(f"{self.state.owner}好！我還是一顆蛋", 3.0), (f"{'' if ok else '開診後' if self._has_rooms else '平日上班時間'}按右鍵餵我，{left}", 6.0)]
        if ok:
            return [("肚子餓了～右鍵餵我" if self.state.stats.get("meals_total", 0) < KNOWS_FEEDING else life.pick(self.state, lines.HUNGRY, self.rng), 2.6)]
        if self.state.stats.get("meals_total", 0) < 2 * FIRST_MEALS + 2:
            return [(f"{self.state.owner}好！右鍵看看我", 2.6)]
        return [(life.pick(self.state, lines.HELLO, self.rng).format(owner=self.state.owner), 2.6)]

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
        if self.state.fortune_seen != key and slot in offwork_mod.running_slots(progress):
            self.state.fortune_seen = key              # 已經在看診了：這一節不自動跳，右鍵隨時可以抽
            self.mark()
        elif self.state.fortune_seen != key and night_ok and not self.state.hidden and self.views and not offwork_mod.running_slots(progress):      # 上一節還在看也不跳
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
            if s in finished:
                trips.session_ended(self.state, s, now)
            if clinic["pending"]:
                if s in finished and not blocking:
                    clinic["pending"] = False
                    self._celebrate_now(today)
            elif talker is not None and s in finished:
                if not self._away() or running:             # 出門的那一隻回來，會自己說話
                    self._session_over(talker, offwork_mod.session_done_line(s, self.state.owner), s, bool(running))
                if not running:
                    self._cheer(small=True)
                if self._traveller() is None and not running:
                    self.root.after(2300, self._flop)
            elif talker is not None and (not self._away() or running):
                self._session_over(talker, talk.session_end_line(SLOT_LABEL[s], self.state.owner), s, bool(running))
        clinic["running"] = running
        self._progress = progress
        self._trip_poll(now, running, bool(fresh) and not blocking)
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
                self.notice(talker, offwork_mod.wait_line(n), f"剩 {n} 位" if n else "看完了")
        if not clinic_today:               # 今天沒有真的門診(週日、休診):不倒數
            return
        if self._offwork_said[0] != today:
            self._offwork_said = (today, set())
        said_t = self._offwork_said[1]
        for kind, m in offwork_mod.due(now, self.state.offwork, said_t, self.state.offwork_done):
            if kind == "left":
                said_t.add(m)
                if talker is not None:
                    self.notice(talker, offwork_mod.line(m), f"剩 {m} 分")
            elif running or not fresh or blocking:
                # 時間到了但還在看診 —— 或這一輪根本沒查到新鮮資料、不知道看完沒 ——
                # 先不放煙火(一天只有一次),等真的關診或下一輪有新鮮資料再說
                if not clinic["pending"]:
                    clinic["pending"] = True
                    if talker is not None:
                        rest = f"還有 {waiting} 位，" if running and waiting else ""
                        self.notice(talker, f"下班時間到了，{rest}再撐一下！", f"剩 {waiting} 位" if waiting else "快好了", 3.5)
            else:
                self._celebrate_now(today)

    def _session_over(self, talker: PetView, text: str, slot: int, running: bool) -> None:
        """一節看完了；另一節還在看，就只立牌子，不說話。"""
        if running:
            talker.sign(f"{SLOT_LABEL[slot]}看完")
        else:
            talker.say(text, 3.0)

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
        views[0].say(life.pick(self.state, lines.OFFWORK, self.rng).format(owner=self.state.owner), 3.5)
        self._fireworks()
        self.wake_fast()

    def set_offwork(self, hhmm: str) -> None:
        """改下班時間;改了之後今天可以重新倒數。"""
        self.state.offwork = offwork_mod.normalize(hhmm)
        self.state.offwork_done = ""
        self._offwork_said = ("", set())
        self._clinic["pending"] = False
        self.mark()

    def remember(self, events=()) -> list:
        """值得留念的事：相簿多一張照片。照片夠多會拿到相框，回傳新拿到的東西。"""
        if not album.keep(self.state, self.today(), events, model.effective_outfit):
            return []
        self._dirty = True
        return model.check_unlocks(self.state, self.today())

    def welcome(self, guest) -> None:
        """牌友來作客：第一次來會合照。"""
        if album.visited(self.state, guest, self.today(), model.effective_outfit):
            self._dirty = True
            model.check_unlocks(self.state, self.today())

    def _come_home(self, now: datetime) -> None:
        super()._come_home(now)
        waiting, won = self._waiting_words, self._won_quiet
        self._life_start(self.mono())
        self._offer_soon()
        talker = self._talker()
        if won and talker is not None and not self.state.hidden:
            talker.say("剛剛那一局贏得漂亮，我有看到喔" if won == 1 else f"剛剛贏了 {won} 局，我有看到喔", 3.0)
        self._waiting_words = waiting
        self._show_events([], unasked=True)

    def _recall(self, on: bool) -> None:
        super()._recall(on)
        if not on:
            life.forget(self.state)

    def _show_events(self, events, unasked: bool = False) -> None:
        """`unasked`：不是你剛剛做了什麼，是時間到了自己發生的；看診中先記著，看完再說。"""
        events = [*events, *self.remember(events)]
        if unasked:
            events = self._hold_words(events)
        first = next(iter(self.views.values()), None)
        for e in events:
            if e.kind in ("fed", "info", "snack"):
                continue
            v = self._view(e.pet_id) if e.pet_id is not None else first
            if v is not None:
                v.say(e.text.format(owner=self.state.owner) if e.kind == "liked" else e.text, 2.6)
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
        if target is not None:
            life.add(self.state, "hand_fed", self.today())
            self._learned(target)
        if tok is not None:
            tok.destroy()
        if kind in catalog.SNACKS:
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
            self.token = FoodToken(self, quirks.served(self._now(), clock_slot(self._now())), v.x, v.y - h - 70)
        v.say("點心來了～拖給我（點一下也可以）", 3.0)
        self.wake_fast()

    def snack(self, target: Optional[PetView] = None) -> None:
        ok, events = model.give_snack(self.state, self._now())
        food = next((e.value for e in events if e.kind == "snack"), catalog.SNACK.id)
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
                v.start_eating(food, at_mouth=v is target)
        self._show_events(events)
        for v in self.views.values():
            if quirks.of(v.pet, "snack") == food:
                self.discover(v, "snack")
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
            if v is not None and v._sign == "右鍵餵我":
                v.sign("")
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
        self._smelled()
        self.save()
        self.wake_fast()

    # ── 互動 ──
    def pat(self, v: PetView, zone: str = "body") -> None:
        """點一下:摸頭 → 瞇眼享受;摸身體 → 怕癢跳一下;幾秒內戳太多下 → 鬧脾氣跳開(使用者 2026-12-04)。"""
        now = time.monotonic()
        if self._poke_quiet(v) or self._take_offer(v):
            return
        if v.state == "act":
            v.act, v.state, v.t = None, "idle", 1.0
        if v.state in ("sleep", "flop"):
            if v.state == "sleep":
                v.say("嗯…醒了")
                self.discover(v, "sleep")
            v.state, v.t, v.napping = "idle", 1.0, False
        if now < v.grumpy_until:
            v.mood, v.mood_t = faces.SULKY, 1.0
            v.say("哼！", 1.0)
            return
        v.pokes = [t for t in v.pokes if now - t <= POKE_WINDOW] + [now]
        if v.pet.stage > 0 and len(v.pokes) >= POKE_LIMIT:
            v.pokes, v.grumpy_until = [], now + GRUMPY_SECS
            v.mood, v.mood_t = faces.SULKY, 3.0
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
            self.touch(v, "head", 1.6, .6)
        else:
            v.mood, v.mood_t = "wow", 1.0
            v.emit("heart", 2)
            self.touch(v, "body", 1.4, .6)
            if not v.busy:
                v.state, v.vx, v.vy = "fall", 0.0, -170.0
                v.cand = (v.surface, v.surface_rect) if v.surface is not None and v.surface_rect else None
        trips.rubbed(self.state, zone == "head")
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
            self.discover(v, "sleep")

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
        v.state, v.tossed, v.impact = "fall", True, 0.0
        v.y = min(v.y, self.floor_y())
        v.flung = abs(vx) > 600 or vy < -600
        if v.flung:
            self.touch(v, "fling", 1.2)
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
        life.played(self.state, kind, self.today())
        self.mark()
        v.say("去接飛盤囉～" if kind == "frisbee" else life.pick(self.state, lines.CHASE, self.rng), 1.6)
        self._loved(v, kind)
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
        v.mood, v.mood_t = faces.PROUD, 2.0
        v.emit("heart", 2)
        v.say(self.rng.choice(("接到了！", "好球！", "再丟一次～")), 1.8)
        for o in self.views.values():
            if o is not v and o.state == "ball":
                o.state, o.t = "idle", 1.0
        self._show_events(model.record_play(self.state, v.pet, self.today()))
        self._learned(v)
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
        life.played(self.state, "bubble", self.today())
        self.mark()
        v.say("呼～泡泡！", 1.4)
        self._loved(v, "bubble")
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
        life.played(self.state, "wand", self.today())
        if (v := next(iter(self._players()), None)) is not None:
            self._loved(v, "wand")
        self.mark()
        self.wake_fast()

    def remove_wand(self) -> None:
        if self.wand is not None:
            w, self.wand = self.wand, None
            w.destroy()

    def clear_toys(self) -> None:
        self.end_game()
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
        life.played(self.state, "hide", self.today())
        self.mark()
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
        if b is None or b.held_by is not None or b.drag is not None or b.returned:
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
            v.say(life.pick(self.state, lines.GOT, self.rng), 1.8)
            for o in self.views.values():
                if o is not v and o.state == "ball":
                    o.state, o.t = "idle", 1.0
            self._show_events(model.record_play(self.state, v.pet, self.today()))
            self._learned(v)
            self.mark()

    # ── 螢幕邊緣探頭 ──
    def peek_side(self, v: PetView) -> int:
        """回 -1/1(往哪邊探頭)或 0(不探):成長過、站在地上、那一邊沒接別的螢幕、同時只一隻。"""
        if v.pet.stage == 0 or v.surface is not None or self.mono() < self._timers.get("peek", 0.0):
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
        if away >= WELCOME_SECS and talker is not None and not self.state.hidden and not self.quiet:   # 看診中不說話
            life.add(self.state, "returns", self.today())
            self.mark()
            if life.knows(self.state, "wave") and talker.pet.stage and talker.state == "idle":
                talker.play(acts.WAVE)
            if woke:
                talker.say("（伸懶腰）", 1.4)
            gone = f"{int(away // 60)} 分鐘" if away < 7200 else f"{int(away // 3600)} 小時"
            talker.say(f"歡迎回來～離開了 {gone}", 3.0)
            talker.emit("heart", 2)
            self.wake_fast()

    # ── 小遊戲贏了 ──
    def _on_game(self, kind: str, info: dict) -> None:
        """每個遊戲結束都會來：贏了一起慶祝，輸了安慰一句（使用者 2026-12-24）。"""
        if not self.state.enabled:
            return
        if info.get("result", "win") != "win":
            talker = self._talker()
            if talker is not None and not self.state.hidden and not self.quiet and info["result"] == "loss":
                talker.say(self.rng.choice(_COMFORT).format(owner=self.state.owner), 2.6)
                self.wake_fast()
            return
        events = model.record_game(self.state, kind, self.today(), counted=bool(info.get("counted")),
                                   level=str(info.get("level") or "")) + self.refresh_wins()
        self.mark()
        events = [*events, *self.remember(events)]
        self.save()
        if self.quiet:                                       # 看診中繼續睡：不跳舞不說話，看完再說
            self._won_quiet += 1
            self._show_events(events, unasked=True)
            return
        talker = self._talker()
        if self.state.hidden or talker is None:
            return
        record = bool(info.get("record"))
        streak = int(info.get("streak") or 0)
        if kind == "minesweeper":
            line = "破紀錄了！太強了～" if record else "過關了！好厲害～"
        elif streak >= 3:
            line = f"{streak} 連勝！{self.state.owner}好強"
        else:
            line = life.pick(self.state, lines.CHEERS.get(kind, lines.WON), self.rng).format(owner=self.state.owner)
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
        if self.state.hidden or self.quiet:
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
            self.close_find(again=False)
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
    def _settings_menu(self, parent: Any, now: datetime) -> Any:
        """不常改的幾項：下班倒數、追滑鼠、笑話、大小。

        選項的變數由各項的 command 抓著：被回收的話，Tk 會把變數清掉，選單就看不出目前選哪一個。"""
        import tkinter as tk
        m = tk.Menu(parent, tearoff=0, font=(FONT, 10))
        off = tk.Menu(m, tearoff=0, font=(FONT, 10))
        off.add_command(label=offwork_mod.label(now, self.state.offwork), state="disabled")
        for line in offwork_mod.progress_lines(self._progress) or ["門診進度：目前沒有看診中的診間"]:
            off.add_command(label=line, state="disabled")
        off.add_separator()
        off_var = tk.StringVar(value=self.state.offwork)
        for hhmm in offwork_mod.PRESETS:
            off.add_radiobutton(label=hhmm + ("（預設）" if hhmm == offwork_mod.DEFAULT else ""),
                                value=hhmm, variable=off_var, command=lambda: self.set_offwork(off_var.get()))
        off.add_radiobutton(label="關閉", value="", variable=off_var, command=lambda: self.set_offwork(off_var.get()))
        m.add_cascade(label="下班倒數與門診進度", menu=off)
        tease_var = tk.BooleanVar(value=self.state.tease)
        m.add_checkbutton(label="滑鼠在旁邊晃，牠會追", variable=tease_var,
                          command=lambda: self.set_tease(tease_var.get()))
        joke_var = tk.BooleanVar(value=self.state.life["joke"]["on"])
        m.add_checkbutton(label="每個診次問一次要不要聽笑話或猜謎", variable=joke_var, command=lambda: self.set_jokes(joke_var.get()))
        offer_var = tk.BooleanVar(value=self.state.life["play"]["offer"])
        m.add_checkbutton(label="有空的時候，牠會拿玩具來找你", variable=offer_var, command=lambda: self.set_offers(offer_var.get()))
        size = tk.Menu(m, tearoff=0, font=(FONT, 10))
        size_var = tk.IntVar(value=self.scale)
        size.add_radiobutton(label="3 倍（預設）", value=3, variable=size_var, command=lambda: self.set_scale(size_var.get()))
        size.add_radiobutton(label="4 倍", value=4, variable=size_var, command=lambda: self.set_scale(size_var.get()))
        m.add_cascade(label="大小", menu=size)
        return m

    def open_menu(self, v: PetView, x: int, y: int) -> None:
        import tkinter as tk
        if not self._menu_watch.ready:      # 選單開著時再按一次右鍵：只是要收起來
            return
        prev = foreground_window()
        now = self._now()
        ok, label = model.feed_status(self.state, now)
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
        self._game_menu(play, v)
        m.add_command(label="講一個笑話", command=lambda: self.tell_joke(v), state=grown)
        m.add_command(label="出一題給我猜", command=lambda: self.ask_riddle(v), state=grown)
        m.add_cascade(label="陪牠玩", menu=play)
        if p.stage == catalog.ADULT and self.egg_ready():
            m.add_command(label=f"換新的蛋出來養（{p.name}回毛囊休息）", command=lambda: self.swap_egg(p.id))
        m.add_command(label="跳舞", command=lambda: self.dance(v), state="normal" if p.stage else "disabled")
        m.add_command(label="摸摸", command=lambda: self.pat(v))
        m.add_command(label="叫醒" if v.state == "sleep" else "睡覺", command=lambda: self.toggle_sleep(v))
        m.add_separator()
        m.add_command(label="毛囊小窩…", command=self.open_nest)
        if p.stage:
            m.add_command(label=f"{p.name}的小檔案…（知道 {len(p.found)}/{len(quirks.KINDS)}）", command=lambda: self.open_profile(p.id))
        m.add_command(label="衣櫃、改名與稱呼…", command=lambda: self.open_wardrobe(p.id))
        have, total = model.dex_progress(self.state)
        m.add_command(label=f"圖鑑與毛囊家族…（{have}/{total}）", command=self.open_dex)
        self._trip_menu(m, v)
        self._life_menu(m)
        m.add_command(label="小蟎相簿…", command=lambda: self.open_dex("album"))
        m.add_command(label="再抽一支籤", command=lambda: self.show_fortune(v))
        m.add_cascade(label="設定", menu=self._settings_menu(m, now))
        m.add_separator()
        m.add_command(label="全部收回毛囊（右下角小毛孔點一下叫回來）", command=lambda: self.set_hidden(True))
        m.add_command(label="關閉寵物模式", command=self.disable_by_user)
        dialogs_before = len(self._dialogs)

        def _give_focus_back() -> None:
            # 選單選的是「開衣櫃/圖鑑」→ 使用者要操作那個對話框，不搶回來
            if len(self._dialogs) <= dialogs_before:
                restore_foreground(prev)

        try:
            self._menu_watch.show(lambda: m.tk_popup(x, y))     # Windows 上是原生選單：關掉才返回
        finally:
            try:
                m.grab_release()
            except Exception:  # noqa: BLE001
                pass
            if prev and prev not in self.own_hwnds():
                self.root.after(30, _give_focus_back)
            # 用完就銷毀(外審 P3:每開一次都留一個選單與回呼);等選到的指令執行完再銷毀
            self.root.after(500, lambda: destroy_quietly(m))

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
        from .rooms import WardrobeDialog
        WardrobeDialog(self, pet_id)

    def open_profile(self, pet_id: int) -> None:
        from .profile import ProfileWindow
        ProfileWindow(self, pet_id)

    def open_dex(self, tab: str = "varieties") -> None:
        from .rooms import DexDialog
        DexDialog(self, tab)

    def open_nest(self) -> None:
        from .rooms import NestWindow
        NestWindow(self)
