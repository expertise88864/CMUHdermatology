"""遊戲視窗共用的東西：下方的說明列、座位牌、選項按鈕、滑鼠移過去的反應、出牌時滑到桌上。

都畫在遊戲自己的畫布上，用同一套基準座標；`win` 是遊戲視窗（要有 cv、s、ox、oy、kd、hits、fx、fs）。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any, NamedTuple

from . import cardart, game_art, ui_widgets
from . import ui_theme as theme

FONT = "Microsoft JhengHei UI"
LIFT = 9                                    # 滑鼠移過去，牌往上浮多少
_SLIDE_MS, _FRAME_MS = 180, 15


# ── 下方的說明列 ──────────────────────────────────────────────────────

def foot_bar(win: Any, kd: float, shade: str = "") -> tuple[Any, Any]:
    """一行說明，下面一列按鈕；回傳 (說明的標籤, 按鈕列)。說明再長也不會把按鈕擠出視窗。

    `shade` 是桌面的顏色：說明列接著同一個顏色，不會像桌子下面多一條白紙。
    """
    name = ground(win, shade or theme.SURFACE)
    box = ttk.Frame(win, padding=(int(14 * kd), int(8 * kd), int(12 * kd), int(10 * kd)), style=f"{name}.TFrame")
    box.pack(side="bottom", fill="x")
    message = ttk.Label(box, text="", font=(FONT, 11), padding=0, wraplength=int(520 * kd), style=f"{name}.TLabel")
    message.pack(side="top", anchor="w")
    foot = ttk.Frame(box, style=f"{name}.TFrame")
    foot.pack(side="top", fill="x", pady=(int(6 * kd), 0))
    return message, foot


def ground(win: Any, shade: str) -> str:
    """準備放在 `shade` 這個底色上的一組樣式，回傳名稱（`{名稱}.TFrame`、`.TLabel`、`.TButton`……）。"""
    name = f"Foot{shade[1:]}"
    style = ttk.Style(win)
    dark = sum(int(shade[i:i + 2], 16) * part for i, part in ((1, .3), (3, .59), (5, .11))) < 128
    style.configure(f"{name}.TFrame", background=shade)
    style.configure(f"{name}.TLabel", background=shade, foreground="#f6ecd8" if dark else theme.INK)
    if dark:
        ui_widgets.coloured_ground(win, name, shade, ("#f5ebd6", "#fffaf0", "#e2d3b4"), ("#eebb4a", "#f8cf6e", "#d29f2e"), "#3f2f25", ground_ink="#f6ecd8")
    else:
        over, down, edge = (cardart._mix(shade, "#000000", part) for part in (.03, .1, .16))
        ui_widgets.coloured_ground(win, name, shade, ("#ffffff", over, down), ("#35699a", "#234e75", "#1b3d5c"), theme.INK, edge,
                                   primary_ink=theme.SURFACE)
    return name


def put_on(part: Any, name: str) -> None:
    """`part` 和裡面的每個 ttk 元件都換成 `ground` 那一組樣式。"""
    kind = part.winfo_class()
    if kind in ("TFrame", "TLabel", "TButton", "TCombobox", "TSpinbox", "TCheckbutton"):
        part.configure(style=f"{name}.{kind}")
    for child in part.winfo_children():
        put_on(child, name)


def foot_shade(ground: str, felt: object) -> str:
    """說明列的顏色：木桌是桌邊的深木色，絨布桌深一點，其他和背景一樣。"""
    return "#3a2313" if felt == "wood" else cardart._mix(ground, "#000000", .3) if felt else ground


def foot_style(foot: Any, kind: str = "TButton") -> str:
    """放在說明列裡的東西要用的樣式：圓角外面才會是說明列的顏色。"""
    return str(foot.cget("style")).replace("TFrame", kind)


# ── 滑鼠移過去 ────────────────────────────────────────────────────────

class Hover:
    """能按的地方游標變成手；登記過的牌會浮起來、按鈕會變亮。畫面重畫後照目前的滑鼠位置接著顯示。"""

    def __init__(self, win: Any) -> None:
        self._win, self._at = win, (-1.0, -1.0)
        self._marks: dict[tuple[float, ...], tuple[str, str]] = {}
        self._now: tuple[str, str] | None = None
        win.cv.bind("<Motion>", self._moved, add="+")
        win.cv.bind("<Leave>", self._left, add="+")

    def lift(self, box: tuple[float, float, float, float], tag: str) -> None:
        """滑鼠在 `box` 裡時，`tag` 的圖往上浮。"""
        self._marks[box] = "lift", tag

    def light(self, box: tuple[float, float, float, float], tag: str) -> None:
        """滑鼠在 `box` 裡時，顯示藏起來的 `tag`。"""
        self._marks[box] = "light", tag

    def clear(self) -> None:
        """畫布清掉了，重新登記。"""
        self._marks.clear()
        self._now = None

    def again(self) -> None:
        self._point(*self._at)

    def _moved(self, event: Any) -> None:
        self._at = event.x, event.y
        self._point(event.x, event.y)

    def _left(self, _event: Any) -> None:
        self._at = -1.0, -1.0
        self._point(-1.0, -1.0)

    def _point(self, px: float, py: float) -> None:
        win = self._win
        x, y = (px - win.ox) / win.s, (py - win.oy) / win.s
        box = None
        if px >= 0 and not win.fx.active:
            box = next((spot[:4] for spot in reversed(win.hits) if spot[0] <= x <= spot[2] and spot[1] <= y <= spot[3]), None)
        theme.hand(win.cv, box is not None)
        mark = self._marks.get(box) if box is not None else None
        if mark != self._now:
            self._show(self._now, False)
            self._show(mark, True)
            self._now = mark

    def _show(self, mark: tuple[str, str] | None, on: bool) -> None:
        if mark is None:
            return
        kind, tag = mark
        if kind == "light":
            self._win.cv.itemconfigure(tag, state="normal" if on else "hidden")
        else:
            self._win.cv.move(tag, 0, (-LIFT if on else LIFT) * self._win.s)


# ── 出牌滑到桌上 ──────────────────────────────────────────────────────

class Slide:
    """已經畫在定位的圖，從別的地方滑進來。下一次重畫就停；點得到的位置從頭到尾都是定位。"""

    def __init__(self, win: Any) -> None:
        self._win, self._job = win, ""
        win.cv.bind("<Destroy>", lambda _event: self.stop(), add="+")          # 滑到一半關掉視窗：計時器不會跟著消失

    def stop(self) -> None:
        if self._job:
            self._win.cv.after_cancel(self._job)
            self._job = ""

    def come(self, tag: str, dx: float, dy: float) -> None:
        """`dx`、`dy`：從定位的哪一邊過來（基準座標）。視窗沒顯示時直接在定位。"""
        self.stop()
        canvas = self._win.cv
        if not canvas.winfo_viewable():
            return
        dx, dy = dx * self._win.s, dy * self._win.s
        frames = _SLIDE_MS // _FRAME_MS
        canvas.move(tag, dx, dy)

        def step(n: int, left: float) -> None:
            now = (1 - n / frames) ** 3                              # 剩下多少路：一開始快，到了慢下來
            canvas.move(tag, dx * (now - left), dy * (now - left))
            self._job = canvas.after(_FRAME_MS, step, n + 1, now) if n < frames else ""
        self._job = canvas.after(_FRAME_MS, step, 1, 1.0)


# ── 座位牌 ────────────────────────────────────────────────────────────

class _Face(NamedTuple):
    variety: str
    hat: str = ""
    acc: str = ""


#: 座位 0～3 的小蟎：你、右家、對家、左家
_FACES = _Face("cream", hat="crown"), _Face("strawberry", hat="headband"), _Face("cocoa", acc="scarf"), _Face("mint", hat="grad")
SEAT_H = 46


def _portrait(seat: int, size: int) -> Any:
    """圓框裡的小蟎。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        from .desk_pet import catalog, nest, sprites
        face = _FACES[seat]
        mite = nest.cells(sprites.Look(catalog.ADULT, face.variety, "normal", hat=face.hat, acc=face.acc), False)
        k = 4
        n = size * k
        disc = Image.new("RGBA", (n, n))
        ImageDraw.Draw(disc).ellipse((0, 0, n - 1, n - 1), fill="#f6eeda")
        step = max(1, round(n * 1.5 / mite.width))                    # 只露出頭（在右邊），小小的也看得清楚
        mite = mite.resize((mite.width * step, mite.height * step), Image.Resampling.NEAREST)
        disc.paste(mite, (round(n * .93) - mite.width, round(n * .92) - mite.height), mite)
        ring = Image.new("L", (n, n))
        ImageDraw.Draw(ring).ellipse((0, 0, n - 1, n - 1), fill=255)
        disc.putalpha(Image.composite(disc.getchannel("A"), Image.new("L", (n, n)), ring))
        ImageDraw.Draw(disc).ellipse((k // 2, k // 2, n - k // 2, n - k // 2), outline="#c9b48a", width=k)
        return disc.resize((size, size), Image.Resampling.LANCZOS)
    return game_art._cached("portrait", make, seat, size)


def _seat_plate(w: int, h: int, turn: bool, shade: str) -> Any:
    def make() -> Any:
        edge = "#f0c14b" if turn else cardart._mix(shade, "#ffffff", .28)
        big, _pad, k = game_art._plate(w, h, cardart._mix(shade, "#ffffff", .1), cardart._mix(shade, "#000000", .12), edge, h / 2, 2, turn)
        return game_art._small(big, k)
    return game_art._cached("seat", make, w, h, turn, shade)


def seat(win: Any, x: float, y: float, w: float, number: int, name: str, note: str, count: str = "", *, turn: bool = False,
         shade: str = "#164a35") -> None:
    """一個人的名牌：小蟎、名字、一行說明，右邊是張數或分數。輪到誰，誰的名牌就有金邊。"""
    canvas, h = win.cv, SEAT_H
    wpx, hpx = cardart.px(win, w), cardart.px(win, h)
    if not cardart.draw_image(win, x, y, _seat_plate(wpx, hpx, turn, shade), wpx):
        canvas.create_rectangle(x, y, x + w, y + h, fill=shade, outline="#f0c14b" if turn else "#7fa893")
    left = x + h + 4 if portrait(win, x + 4, y + 4, number, h - 8) else x + 14
    bright = "#ffe082" if turn else "#ffffff"
    middle = y + h / 2
    canvas.create_text(left, middle - (9 if note else 0), text=name, anchor="w", fill=bright, font=(FONT, win.fs(11.5), "bold"))
    if note:
        canvas.create_text(left, middle + 10, text=note, anchor="w", fill="#c4dccf", font=(FONT, win.fs(8.5)))
    if count:
        canvas.create_text(x + w - 16, middle, text=count, anchor="e", fill=bright, font=(FONT, win.fs(12), "bold"))


# ── 按鈕 ──────────────────────────────────────────────────────────────

class Tone(NamedTuple):
    """一組按鈕的顏色：選中的上、下、邊；沒選的上、下、邊；字。"""
    on: tuple[str, str, str]
    off: tuple[str, str, str]
    ink: str


WOOD = Tone(("#96745f", "#7a5a48", "#5f4436"), ("#fffaf0", "#f6ead0", "#cbb58c"), "#4a372c")
BLUE = Tone(("#35699a", "#234e75", "#1b3d5c"), ("#ffffff", "#f1f5f8", "#b9c7d3"), "#22303c")
RED = Tone(("#c4503f", "#9c3728", "#7d2a1e"), ("#fffaf0", "#f6ead0", "#cbb58c"), "#4a372c")
GOLD = Tone(("#ffd873", "#eda92a", "#a8730f"), ("#fffaf0", "#f6ead0", "#cbb58c"), "#3b2a10")


def button(win: Any, x: float, y: float, w: float, h: float, text: str, command: Callable[[], None] | None, *, tone: Tone = WOOD,
           on: bool = False, size: float = 10.5, small: str = "", ink: str = "") -> None:
    """畫布上的按鈕；`on` 是選中的。`small` 是下面一行小字，`command` 是 None 時按不下去。"""
    colours = tone.on if on else tone.off
    game_art.draw_panel(win, x, y, w, h, *colours)
    if command is not None:
        tag, box = f"light{len(win.hits)}", (x, y, x + w, y + h)
        before = set(win.cv.find_all())
        game_art.draw_panel(win, x, y, w, h, *(cardart._mix(c, "#ffffff" if on else tone.on[1], .14) for c in colours))
        for item in set(win.cv.find_all()) - before:
            win.cv.itemconfigure(item, state="hidden", tags=tag)
        win.hover.light(box, tag)
        win.hit(*box, command)
    fill = ink or (("#ffffff" if tone is not GOLD else tone.ink) if on else tone.ink)
    if command is None and not on:
        fill = cardart._mix(fill, colours[1], .6)
    win.cv.create_text(x + w / 2, y + h * (.42 if small else .5), text=text, fill=fill, justify="center",
                       font=(FONT, win.fs(size), "bold" if on or size > 12 else "normal"))
    if small:
        win.cv.create_text(x + w / 2, y + h * .8, text=small, fill=cardart._mix(fill, colours[1], .45), font=(FONT, win.fs(8)))


def heading(win: Any, x: float, y: float, text: str, tone: Tone = WOOD) -> None:
    win.cv.create_text(x, y, text=text, anchor="w", fill=tone.ink, font=(FONT, win.fs(11), "bold"))


def lane(win: Any, x: float, y: float, w: float, h: float) -> None:
    """絨布上淺淺凹下去的一條，牌排在裡面。"""
    def make() -> Any:
        from PIL import Image, ImageDraw
        k = 3
        big = Image.new("RGBA", (wpx * k, hpx * k))
        ImageDraw.Draw(big).rounded_rectangle((0, 0, wpx * k - 1, hpx * k - 1), 9 * k, fill=(0, 0, 0, 34), outline=(255, 255, 255, 30), width=k)
        return big.resize((wpx, hpx), Image.Resampling.LANCZOS)
    wpx, hpx = cardart.px(win, w), cardart.px(win, h)
    try:
        picture = game_art._cached("lane", make, wpx, hpx)
    except ImportError:                             # 沒有 Pillow：不畫底
        return
    cardart.draw_image(win, x, y, picture, wpx)


def portrait(win: Any, x: float, y: float, number: int, size: float) -> bool:
    """圓框裡的小蟎；畫不出來（沒有 Pillow）回傳 False。"""
    try:
        pixels = cardart.px(win, size)
        return bool(cardart.draw_image(win, x, y, _portrait(number, pixels), pixels))
    except ImportError:
        return False


def slot(win: Any, x: float, y: float, w: float, h: float, text: str = "") -> None:
    """桌上放牌的位置：比絨布深一點的圓角框。"""
    r, canvas = 7, win.cv
    points = [x + r, y, x + w - r, y, x + w, y, x + w, y + r, x + w, y + h - r, x + w, y + h, x + w - r, y + h, x + r, y + h, x, y + h,
              x, y + h - r, x, y + r, x, y]
    canvas.create_polygon(points, smooth=True, fill="", outline="#6fa287", width=max(1, round(1.4 * win.s)))
    if text:
        canvas.create_text(x + w / 2, y + h / 2, text=text, fill="#cfe8d8", justify="center", font=(FONT, win.fs(11)))


def screen_scale(win: tk.Misc) -> float:
    """Windows 把畫面放大幾倍。"""
    try:
        return max(1.0, float(win.tk.call("tk", "scaling")) / (96 / 72))
    except tk.TclError:
        return 1.0
