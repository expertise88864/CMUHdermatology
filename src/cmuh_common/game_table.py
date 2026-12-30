"""遊戲視窗共用的東西：下方的說明列、座位牌、選項按鈕、滑鼠移過去的反應、出牌時滑到桌上。

都畫在遊戲自己的畫布上，用同一套基準座標；`win` 是遊戲視窗（要有 cv、s、ox、oy、kd、hits、fx、fs）。
"""
from __future__ import annotations

import re
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from types import SimpleNamespace
from typing import Any, NamedTuple

from . import cardart, game_art, game_motion, ui_widgets
from . import ui_theme as theme

FONT = "Microsoft JhengHei UI"
WOOD_SHADE = "#2b1e17"                      # 說明列：桌子前緣的深木色
LOW = "#f2b06a"                             # 名牌上要注意的字（快出完了）
LIFT = 9                                    # 滑鼠移過去，牌往上浮多少


# ── 下方的說明列 ──────────────────────────────────────────────────────

def foot_bar(win: Any, kd: float, shade: str = "", one_line: bool = False) -> tuple[Any, Any]:
    """一行說明，下面一列按鈕；回傳 (說明的標籤, 按鈕列)。說明再長也不會把按鈕擠出視窗。

    `one_line`：按鈕少的遊戲，說明在左、按鈕在右排成一行；說明太長會折成兩行，高度不變。

    `shade` 是桌面的顏色：說明列接著同一個顏色，不會像桌子下面多一條白紙。
    """
    name = ground(win, shade or theme.SURFACE)
    box = ttk.Frame(win, padding=(int(14 * kd), int(8 * kd), int(12 * kd), int(10 * kd)), style=f"{name}.TFrame")
    box.pack(side="bottom", fill="x")
    if one_line:
        box.configure(padding=(int(20 * kd), int(12 * kd), int(16 * kd), int(12 * kd)))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, minsize=int(44 * kd))
        message = ttk.Label(box, text="", font=(FONT, 12), padding=0, style=f"{name}.TLabel")
        message.grid(row=0, column=0, sticky="w")
        foot = ttk.Frame(box, style=f"{name}.TFrame")
        foot.grid(row=0, column=1, sticky="e", padx=(int(12 * kd), 0))
        box.bind("<Configure>", lambda e: message.configure(wraplength=max(120, e.width - foot.winfo_reqwidth() - int(52 * kd))))
        return message, foot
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
        plain, over, down, edge = (cardart._mix(shade, "#fff5e1", part) for part in (.09, .19, .04, .27))
        ui_widgets.coloured_ground(win, name, shade, (plain, over, down), ("#e9bc62", "#f4cd7c", "#cfa24a"), "#f1e7d3", edge,
                                   primary_ink="#33240a", ground_ink="#f6ecd8", field_ink=theme.INK)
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
    """說明列的顏色：有桌子的是桌子前緣的深木色，其他和背景一樣。"""
    return WOOD_SHADE if felt else ground


def foot_style(foot: Any, kind: str = "TButton") -> str:
    """放在說明列裡的東西要用的樣式：圓角外面才會是說明列的顏色。"""
    return str(foot.cget("style")).replace("TFrame", kind)


class More:
    """「更多」按鈕：不常按的都收在這裡。`fill(選單)` 每次打開前重新填。"""

    def __init__(self, win: Any, foot: Any, fill: Callable[[tk.Menu], None]) -> None:
        self._fill, self._font = fill, (FONT, 11)
        self.menu = tk.Menu(win, tearoff=0, font=self._font)
        self._button = ttk.Button(foot, text="更多", command=self.open, width=6, style=foot_style(foot))
        self._button.pack(side="right", padx=(0, 6))

    def refill(self) -> tk.Menu:
        self.menu.delete(0, "end")
        for child in self.menu.winfo_children():
            child.destroy()
        self._values: list[tk.StringVar] = []                              # 沒留著的話，打勾會不見
        self._fill(self.menu)
        return self.menu

    def open(self) -> None:
        menu = self.refill()
        menu.update_idletasks()
        menu.tk_popup(self._button.winfo_rootx(), max(0, self._button.winfo_rooty() - menu.winfo_reqheight() - 4))

    def choices(self, title: str, options: dict[Any, str], now: Any, pick: Callable[[Any], None]) -> None:
        """一個子選單，現在用的那一項打勾。"""
        sub = tk.Menu(self.menu, tearoff=0, font=self._font)
        value = tk.StringVar(sub, str(now))
        self._values.append(value)
        for key, name in options.items():
            sub.add_radiobutton(label=name, value=key, variable=value, command=lambda key=key: pick(key))
        self.menu.add_cascade(label=f"{title}：{options.get(now, '')}", menu=sub)


# ── 滑鼠移過去 ────────────────────────────────────────────────────────

class Hover:
    """能按的地方游標變成手；登記過的牌會浮起來、按鈕會變亮。畫面重畫後照目前的滑鼠位置接著顯示。"""

    def __init__(self, win: Any) -> None:
        self._win, self._at = win, (-1.0, -1.0)
        self._marks: dict[tuple[float, ...], tuple[str, str, str]] = {}
        self._now: tuple[str, str, str] | None = None
        self._later: dict[str, Callable[[], None]] = {}
        self._motion = game_motion.of(win)
        self._keyed = False                                          # 正在用方向鍵選：畫一圈框
        win.cv.bind("<Motion>", self._moved, add="+")
        win.cv.bind("<Leave>", self._left, add="+")

    def lift(self, box: tuple[float, float, float, float], tag: str, note: str = "") -> None:
        """滑鼠在 `box` 裡時，`tag` 的圖往上浮；`note` 是同時顯示的說明（平常藏著）。"""
        self._marks[box] = "lift", tag, note

    def light(self, box: tuple[float, float, float, float], tag: str, draw: Callable[[], None] | None = None) -> None:
        """滑鼠在 `box` 裡時，顯示藏起來的 `tag`；給了 `draw` 就等滑鼠第一次過去才畫。"""
        self._marks[box] = "light", tag, ""
        if draw is not None:
            self._later[tag] = draw

    def clear(self) -> None:
        """畫布清掉了，重新登記。"""
        self._marks.clear()
        self._later.clear()
        self._now = None
        self._motion.forget()

    def again(self) -> None:
        """重畫之後：滑鼠下面那張本來就浮著，直接放在浮起來的位置。"""
        self._point(*self._at, now=True)
        if self._keyed:
            self._ring()

    # ── 用鍵盤玩 ──
    def keys(self) -> None:
        """方向鍵在能按的東西之間移動，空白鍵按下去。在遊戲綁自己的按鍵之前叫；遊戲自己用了左右或空白鍵，這裡就整組不作用。"""
        top = self._win.win
        for key, dx, dy in (("<Right>", 1, 0), ("<Up>", 0, -1), ("<Down>", 0, 1)):
            top.bind(key, lambda e, dx=dx, dy=dy: self.step(dx, dy) if self._mine(e) else None)
        self._own = {"<Left>": top.bind("<Left>", lambda e: self.step(-1, 0) if self._mine(e) else None),
                     "<space>": top.bind("<space>", lambda e: self.press() if self._mine(e) else None)}

    def _mine(self, event: Any) -> bool:
        """按鈕、選單拿著焦點時，按鍵是給它們的。"""
        top = self._win.win
        return event.widget in (top, self._win.cv) and not self._win.fx.active and all(own in top.bind(key) for key, own in self._own.items())

    def step(self, dx: int, dy: int) -> None:
        """往這個方向最近的一個；第一下從滑鼠的位置（不在畫面上就從最下面一排）找最近的。"""
        win = self._win
        spots = [(spot, box) for box in dict.fromkeys(spot[:4] for spot in win.hits) if (spot := self._spot(box))]
        if not spots:
            return
        now = self._box() if self._keyed else None
        if now is None:
            low = max(spot[1] for spot, _box in spots)
            x, y = ((self._at[0] - win.ox) / win.s, (self._at[1] - win.oy) / win.s) if self._at[0] >= 0 else (
                sum(spot[0] for spot, _box in spots) / len(spots), low)
            best = min(spots, key=lambda one: abs(one[0][0] - x) + 3 * abs(one[0][1] - y))
        else:
            x, y = self._spot(now) or ((now[0] + now[2]) / 2, (now[1] + now[3]) / 2)
            ahead = [one for one in spots if (one[0][0] - x) * dx + (one[0][1] - y) * dy > 1]
            if not ahead:
                return
            best = min(ahead, key=lambda one: abs(one[0][0] - x) * (1 if dx else 2.5) + abs(one[0][1] - y) * (1 if dy else 2.5))
        self._keyed = True
        self._at = best[0][0] * win.s + win.ox, best[0][1] * win.s + win.oy
        self._point(*self._at)
        self._ring()

    def press(self) -> None:
        if self._keyed and self._box() is not None:
            self._win._click(SimpleNamespace(x=self._at[0], y=self._at[1]))

    def _box(self) -> tuple[float, float, float, float] | None:
        win = self._win
        x, y = (self._at[0] - win.ox) / win.s, (self._at[1] - win.oy) / win.s
        return next((spot[:4] for spot in reversed(win.hits) if spot[0] <= x <= spot[2] and spot[1] <= y <= spot[3]), None)

    def _spot(self, box: tuple[float, float, float, float]) -> tuple[float, float] | None:
        """這一格露在外面、按得到的一點；整個被蓋住是 None。"""
        x1, y1, x2, y2 = box
        for x in ((x1 + x2) / 2, x1 + 6, x2 - 6):
            y = (y1 + y2) / 2
            top = next(spot[:4] for spot in reversed(self._win.hits) if spot[0] <= x <= spot[2] and spot[1] <= y <= spot[3])
            if top == box:
                return x, y
        return None

    def _ring(self) -> None:
        win, box = self._win, self._box()
        win.cv.delete("keyring")
        if not self._keyed or box is None or win.fx.active:
            return
        mark = self._marks.get(box)
        up = LIFT if mark is not None and mark[0] == "lift" else 0
        x1, x2 = (v * win.s + win.ox for v in (box[0] - 3, box[2] + 3))
        y1, y2 = (v * win.s + win.oy for v in (box[1] - 3 - up, box[3] + 3 - up))
        win.cv.create_rectangle(x1, y1, x2, y2, outline="#e9bc62", width=max(2, round(2 * win.s)), tags="keyring")

    def _moved(self, event: Any) -> None:
        if self._keyed:
            self._keyed = False
            self._win.cv.delete("keyring")
        self._at = event.x, event.y
        self._point(event.x, event.y)

    def _left(self, _event: Any) -> None:
        if self._keyed:                                              # 用鍵盤選的時候，滑鼠離開視窗不算
            return
        self._at = -1.0, -1.0
        self._point(-1.0, -1.0)

    def _point(self, px: float, py: float, now: bool = False) -> None:
        win = self._win
        x, y = (px - win.ox) / win.s, (py - win.oy) / win.s
        box = None
        if px >= 0 and not win.fx.active:
            box = next((spot[:4] for spot in reversed(win.hits) if spot[0] <= x <= spot[2] and spot[1] <= y <= spot[3]), None)
        theme.hand(win.cv, box is not None)
        mark = self._marks.get(box) if box is not None else None
        if mark != self._now:
            self._show(self._now, False, now)
            self._show(mark, True, now)
            self._now = mark

    def _show(self, mark: tuple[str, str, str] | None, on: bool, now: bool) -> None:
        if mark is None:
            return
        kind, tag, note = mark
        if note:
            self._win.cv.itemconfigure(note, state="normal" if on else "hidden")
        if kind == "light":
            if on and (draw := self._later.pop(tag, None)) is not None:
                draw()
            self._win.cv.itemconfigure(tag, state="normal" if on else "hidden")
        else:
            self._motion.lift(tag, LIFT if on else 0, now=now)


# ── 出牌滑到桌上 ──────────────────────────────────────────────────────

class Slide:
    """已經畫在定位的圖，從別的地方飛進來（`game_motion`）。下一次重畫就停；點得到的位置從頭到尾都是定位。"""

    def __init__(self, win: Any) -> None:
        self._motion = game_motion.of(win)

    @property
    def _job(self) -> str:
        return self._motion._job if self._motion.busy else ""

    def stop(self) -> None:
        self._motion.stop()

    def come(self, tag: str, dx: float, dy: float) -> None:
        """`dx`、`dy`：從定位的哪一邊過來（基準座標）。視窗沒顯示時直接在定位。"""
        self._motion.fly(tag, dx, dy, key="slide")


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


def _halo(size: int, turn: bool) -> Any:
    """圓臉後面：平常是影子；輪到誰，誰就有一圈金邊和一小片暖光。"""
    def make() -> Any:
        from PIL import Image, ImageDraw, ImageFilter
        n, middle, r = size * 3, size * 1.5, size / 2
        out = Image.new("RGBA", (n, n))
        if turn:
            glow = Image.new("RGBA", (n, n), (*cardart._rgb("#ffe2a4"), 0))
            glow.putalpha(cardart._lamp(n, n, middle, middle, middle, middle, .42))
            out.alpha_composite(glow)
        shade = Image.new("L", (n, n))
        ImageDraw.Draw(shade).ellipse((middle - r, middle - r + size * .06, middle + r, middle + r + size * .06), fill=150)
        dark = Image.new("RGBA", (n, n), (4, 9, 8, 0))
        dark.putalpha(shade.filter(ImageFilter.GaussianBlur(size * .06)))
        out.alpha_composite(dark)
        if turn:
            k = 4
            ring = Image.new("L", (n * k, n * k))
            edge = (r + size * .055) * k
            ImageDraw.Draw(ring).ellipse((middle * k - edge, middle * k - edge, middle * k + edge, middle * k + edge), fill=255)
            out.paste(cardart._rgb("#e9bc62"), (0, 0), ring.resize((n, n), Image.Resampling.LANCZOS))
        return out
    return game_art._cached("halo", make, size, turn)


def seat(win: Any, x: float, y: float, w: float, number: int, name: str, note: str, count: str = "", *, turn: bool = False,
         right: bool = False, note_ink: str = "") -> None:
    """一個人：圓臉、名字、一行說明，名字旁邊是分數。`right`：靠右排，臉在最右邊。輪到誰，誰的臉有金邊和暖光。"""
    canvas, size = win.cv, SEAT_H - 2
    side = x + w - size if right else x
    try:
        cardart.draw_centred(win, side + size / 2, y + size / 2, _halo(cardart.px(win, size), turn))
    except ImportError:                             # 沒有 Pillow：只有字
        pass
    if not portrait(win, side, y, number, size):
        canvas.create_oval(side, y, side + size, y + size, outline="#e9bc62" if turn else "#7fa893", width=2)
    way, anchor = (-1, "e") if right else (1, "w")
    at = side - 11 if right else side + size + 11
    middle = y + size / 2
    title = canvas.create_text(at, middle - (10 if note else 0), text=name, anchor=anchor, fill="#ffe2a4" if turn else "#fbf5e6",
                               font=(FONT, win.fs(12), "bold"))
    if count:
        left, _top, end, _bottom = canvas.bbox(title)               # 這時還沒放大：量到的是字的實際大小
        canvas.create_text(at + way * ((end - left) / win.s + 9), middle - (10 if note else 0), text=count, anchor=anchor, fill="#e9bc62",
                           font=(FONT, win.fs(12), "bold"))
    if note:
        canvas.create_text(at, middle + 12, text=note, anchor=anchor, fill=note_ink or "#c6d6c9", font=(FONT, win.fs(9)))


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
    if command is None:
        game_art.draw_panel(win, x, y, w, h, *colours)
    else:
        face, tag, box = f"face{len(win.hits)}", f"light{len(win.hits)}", (x, y, x + w, y + h)
        game_art.draw_panel(win, x, y, w, h, *colours, tag=face)
        bright = [cardart._mix(c, "#ffffff" if on else tone.on[1], .14) for c in colours]
        win.hover.light(box, tag, lambda: game_art.draw_over(win, face, w, h, *bright, name=tag))
        win.hit(*box, command)
    fill = ink or (("#ffffff" if tone is not GOLD else tone.ink) if on else tone.ink)
    if command is None and not on:
        fill = cardart._mix(fill, colours[1], .6)
    win.cv.create_text(x + w / 2, y + h * (.42 if small else .5), text=text, fill=fill, justify="center",
                       font=(FONT, win.fs(size), "bold" if on or size > 12 else "normal"))
    if small:
        win.cv.create_text(x + w / 2, y + h * .8, text=small, fill=cardart._mix(fill, colours[1], .45), font=(FONT, win.fs(8)))


class Standing(NamedTuple):
    """總分表的一列。"""
    seat: int
    name: str
    note: str
    change: int                                 # 這一局的增減
    total: int


def standings(win: Any, centre: float, y: float, title: str, rows: list[Standing], *, side: str = "", last: str = "這局", foot: float = 0) -> float:
    """總分表，左右以 `centre` 置中；`rows` 由高到低，`foot` 是下面留給按鈕的高度。回傳底邊。"""
    cv, w, h = win.cv, 460, 246 + foot
    x = centre - w / 2
    ink, soft = "#3b2f25", "#8a7460"
    game_art.draw_panel(win, x, y, w, h)
    cv.create_text(x + 26, y + 30, text=title, anchor="w", fill=ink, font=(FONT, win.fs(13), "bold"))
    if side:
        cv.create_text(x + 144, y + 31, text=side, anchor="w", fill=soft, font=(FONT, win.fs(9.5)))
    for text, at in ((last, 336), ("總分", 432)):
        cv.create_text(x + at, y + 31, text=text, anchor="e", fill=soft, font=(FONT, win.fs(9.5)))
    for k, row in enumerate(rows):
        middle = y + 72 + k * 42
        if k:
            cv.create_line(x + 24, middle - 21, x + w - 24, middle - 21, fill="#e2d3b0")
        portrait(win, x + 24, middle - 16, row.seat, 32)
        cv.create_text(x + 68, middle, text=row.name, anchor="w", fill=ink, font=(FONT, win.fs(11.5), "bold" if row.seat == 0 else "normal"))
        cv.create_text(x + 134, middle, text=row.note, anchor="w", fill=soft, font=(FONT, win.fs(9.5)))
        cv.create_text(x + 336, middle, text=f"{row.change:+d}" if row.change else "0", anchor="e",
                       fill="#2f6b4f" if row.change > 0 else "#a13a2c" if row.change else soft, font=(FONT, win.fs(11.5)))
        cv.create_text(x + 432, middle, text=f"{row.total:+d}" if row.total else "0", anchor="e", fill=ink, font=(FONT, win.fs(13), "bold"))
    return y + h


_wrapped: dict[tuple[str, int, float, float], str] = {}


def wrap(win: Any, text: str, size: float, wide: float) -> str:
    """折成幾行，盡量斷在標點後面；標點不會跑到行首，數字和單位不拆開。`wide` 是基準座標的寬度。

    同樣的字、同樣的大小折過就記著：量字很慢，畫面每重畫一次都會再問一遍。"""
    room = wide * win.s
    key = text, win.fs(size), room, float(win.cv.winfo_fpixels("1i"))
    if key not in _wrapped:
        if len(_wrapped) >= 500:
            _wrapped.clear()
        _wrapped[key] = _fold(win, text, size, room)
    return _wrapped[key]


def _fold(win: Any, text: str, size: float, room: float) -> str:
    from tkinter import font as tkfont
    measure = tkfont.Font(root=win.cv, font=(FONT, win.fs(size))).measure
    lines, line = [], ""
    for phrase in re.findall(r"[^，。：、？！]+[，。：、？！]*|[，。：、？！]+", text):
        if line and measure((line + phrase).rstrip()) > room:
            lines.append(line.rstrip())
            line = ""
        for piece in re.findall(r"\s?\d+\s?[^\s，。：、？！]?[，。：、？！]*|.[，。：、？！]*", phrase):
            if line and measure((line + piece).rstrip()) > room:
                lines.append(line.rstrip())
                line = piece.lstrip()
            else:
                line += piece
    return "\n".join([*lines, line.rstrip()])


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
