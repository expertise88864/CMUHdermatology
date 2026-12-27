"""旅行地圖：主人躺著睡覺，從旁邊看過去就是一座島，十個地方都在上面（使用者 2026-12-27）。

沒去過的地方蓋著雲；去過以後雲散掉，走過的路一段一段接起來。點一個地方看從那裡帶回來什麼。
"""
from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from functools import lru_cache
from typing import Any, NamedTuple

from .. import ui_theme as theme
from . import nest, sprites, trip_book, trips
from .trip_page import HAIR, HAIR_LIGHT, SKIN, SKIN_EDGE, SKIN_LOW

WIDE, TALL = 182, 62
_ISLE, _LEFT = 158, 12                                      # 島有多寬、從第幾格開始
_LIT = "#fbe0c6"
_GROUND = 55
_FINGERS = (6, 97), (10, 101), (14, 99), (18, 94)           # 舉起來的手：每根手指在第幾列、伸到哪裡


class _Spot(NamedTuple):
    x: int                          # 站的地方
    y: int
    label: tuple[int, int, str]     # 名字寫在哪裡、對齊哪一邊


SPOTS = {
    "scalp": _Spot(24, 30, (2, 13, "w")), "tzone": _Spot(39, 18, (33, 4, "center")), "lash": _Spot(51, 24, (37, 57, "w")), "ear": _Spot(43, 40, (3, 57, "w")),
    "alar": _Spot(63, 9, (52, 4, "w")), "armpit": _Spot(99, 34, (105, 27, "w")), "hand": _Spot(88, 7, (88, 26, "center")), "nail": _Spot(110, 9, (119, 5, "w")),
    "navel": _Spot(119, 32, (127, 19, "w")), "sole": _Spot(163, 42, (179, 57, "e")),
}


@lru_cache(maxsize=1)
def _land() -> Any:
    """整座島。"""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (WIDE, TALL), "#cfe6ee")
    draw = ImageDraw.Draw(image)
    for n, colour in enumerate(("#d3e9f0", "#dbeef3", "#e4f3f5", "#edf7f6")):
        draw.rectangle((0, n * 11, WIDE, n * 11 + 11), fill=colour)
    draw.rectangle((0, 44, WIDE, TALL), fill="#f3f7f3")
    for x, y in ((84, 14), (143, 8), (171, 27)):            # 雲
        draw.ellipse((x - 6, y, x + 6, y + 4), fill="#ffffff")
        draw.ellipse((x - 3, y - 2, x + 3, y + 3), fill="#ffffff")
    draw.rectangle((0, _GROUND, WIDE, TALL), fill="#d7dfe9")          # 床單
    draw.rectangle((0, _GROUND, WIDE, _GROUND), fill="#b9c5d6")
    for x in range(5, WIDE, 23):
        draw.line((x, _GROUND + 3, x + 8, _GROUND + 4), fill="#c6d0de")
    draw.ellipse((4, 45, 74, 63), fill="#a9bdd6")                       # 枕頭
    draw.ellipse((5, 46, 73, 62), fill="#eef3f8")
    isle = _isle()
    image.paste(isle, (_LEFT, 0), isle)
    return image


def _isle() -> Any:
    """睡著的主人，從旁邊看。"""
    from PIL import Image, ImageDraw
    image = Image.new("RGBA", (_ISLE, TALL))
    body = Image.new("L", (_ISLE, TALL))
    pen = ImageDraw.Draw(body)
    pen.ellipse((9, 17, 55, 54), fill=255)                              # 頭
    pen.polygon(((42, 21), (45, 18), (49, 9), (52, 9), (55, 14), (55, 18), (53, 20), (56, 22), (57, 25), (54, 27), (57, 29), (56, 32), (57, 37), (50, 42)), fill=255)   # 鼻子、嘴、下巴
    pen.polygon(((46, 37), (62, 37), (62, 54), (40, 54)), fill=255)     # 脖子
    pen.polygon(((58, 37), (64, 32), (78, 30), (92, 34), (100, 31), (112, 31), (120, 37), (122, 54), (58, 54)), fill=255)  # 身體
    pen.polygon(((69, 36), (72, 14), (80, 13), (83, 36)), fill=255)     # 舉起來的手臂
    pen.ellipse((68, 5, 86, 21), fill=255)
    for y, end in _FINGERS:
        pen.rectangle((80, y, end - 1, y + 2), fill=255)
        pen.rectangle((end, y, end, y + 1), fill=255)
    pen.polygon(((114, 38), (128, 36), (142, 40), (146, 54), (112, 54)), fill=255)          # 腿
    pen.polygon(((138, 54), (139, 33), (142, 28), (147, 28), (150, 34), (152, 48), (149, 54)), fill=255)                    # 腳
    edge = Image.new("L", (_ISLE, TALL))
    solid: Any = body.load()
    line: Any = edge.load()
    for y in range(TALL):
        for x in range(_ISLE):
            if not solid[x, y] and any(0 <= x + a < _ISLE and 0 <= y + b < TALL and solid[x + a, y + b] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                line[x, y] = 255
    image.paste(SKIN_EDGE, (0, 0, _ISLE, TALL), edge)
    image.paste(SKIN, (0, 0, _ISLE, TALL), body)
    top = {x: next((y for y in range(TALL) if solid[x, y]), TALL) for x in range(_ISLE)}
    for y in range(TALL):                                               # 上面亮、下面暗
        for x in range(_ISLE):
            if solid[x, y]:
                deep = y - top[x]
                if deep < 2 or (deep == 2 and (x + y) % 2):
                    image.putpixel((x, y), _rgb(_LIT))
                elif y > 48 or (y == 48 and x % 2):
                    image.putpixel((x, y), _rgb(SKIN_LOW))
    draw = ImageDraw.Draw(image)
    for n in range(17):                                                 # 頭皮森林
        a = math.radians(118 + n * 8.5)
        x, y = 32 + 23 * math.cos(a), 35.5 - 18.5 * math.sin(a)
        far = 5 + n * 5 % 3
        draw.line((x + 1, y, x + 1 + far * math.cos(a), y - far * math.sin(a) + 2), fill=HAIR_LIGHT)
        draw.line((x, y, x + far * math.cos(a), y - far * math.sin(a) + 2), fill=HAIR)
    draw.ellipse((26, 34, 36, 46), fill=SKIN_EDGE)                      # 耳朵
    draw.ellipse((27, 35, 35, 45), fill=_LIT)
    draw.arc((29, 37, 35, 44), 90, 330, fill=SKIN_EDGE)
    draw.line(((36, 26), (38, 27), (41, 26), (42, 24)), fill="#5a3a2c")         # 閉著的眼睛和睫毛
    for x, y, dx in ((37, 28, -1), (40, 28, 0), (43, 26, 1)):
        draw.line((x, y, x + dx, y + 2), fill="#3a2820")
    draw.line(((28, 22), (31, 21), (34, 21)), fill=HAIR)                # 眉毛
    draw.line((52, 27, 55, 27), fill="#c46a62")                         # 嘴
    draw.ellipse((42, 32, 48, 36), fill="#f6b8a4")
    draw.ellipse((52, 15, 53, 17), fill="#a86a50")                      # 鼻孔、鼻翼
    draw.arc((48, 13, 54, 19), 70, 200, fill=SKIN_EDGE)
    for x, y, size in ((61, 17, 3), (66, 11, 2)):                       # 睡得很熟
        draw.line(((x, y), (x + size, y), (x, y + size), (x + size, y + size)), fill="#8ea6c0")
    draw.line((83, 33, 88, 37), fill=SKIN_EDGE)                         # 腋下
    for x in (84, 86, 88):
        draw.point(((x, 34), (x + 1, 35)), fill=HAIR)
    for y, end in _FINGERS:                                             # 手指、指甲
        draw.line((83, y + 3, end - 1, y + 3), fill=SKIN_EDGE)
        draw.rectangle((end - 4, y, end - 1, y + 1), fill="#f7b9b4")
        draw.rectangle((end, y, end, y + 1), fill="#ffffff")
    draw.line((72, 9, 79, 13), fill=SKIN_EDGE)                          # 掌紋
    draw.line((71, 13, 77, 17), fill=SKIN_EDGE)
    draw.ellipse((102, 32, 112, 36), fill=SKIN_EDGE)                    # 肚臍湖
    draw.ellipse((103, 32, 111, 35), fill="#9fd3d6")
    draw.line((105, 33, 108, 33), fill="#dff3f1")
    for x in range(114, 138):                                           # 褲子
        for y in range(TALL):
            if solid[x, y] and x > 114 + (54 - y) * .15:
                image.putpixel((x, y), _rgb("#7d9cc0" if y - top[x] < 3 else "#6785ad" if y < 49 else "#587499"))
    for x, y in ((141, 29), (143, 28), (146, 28)):                      # 腳趾
        draw.line((x, y, x, y + 2), fill=SKIN_EDGE)
    for y in range(35, 53, 3):                                          # 腳底的紋
        draw.line((148, y, 150, y + 1), fill=SKIN_EDGE)
    return image


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


@lru_cache(maxsize=24)
def picture(count: int) -> Any:
    """出門 `count` 次時的地圖：開放了的地方看得到，走過的路有虛線，其他蓋著雲。"""
    from PIL import ImageDraw
    image = _land().copy()
    draw = ImageDraw.Draw(image)
    known = [p.id for p in trip_book.PLACES if count >= p.opens]
    for a, b in zip(known, known[1:], strict=False):                                  # 照開放的順序連起來
        (x0, y0, _), (x1, y1, _) = SPOTS[a], SPOTS[b]
        far = max(1, round(math.hypot(x1 - x0, y1 - y0) / 3))
        for n in range(1, far):
            t = n / far
            draw.point((round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t - math.sin(t * math.pi) * min(6, far * .8))), fill="#d8453a")
    for place in trip_book.PLACES:
        x, y, _label = SPOTS[place.id]
        if place.id in known:
            draw.rectangle((x, y - 8, x, y), fill="#4a2f24")             # 插一枝小旗
            draw.polygon(((x + 1, y - 8), (x + 6, y - 6), (x + 1, y - 4)), fill="#d8453a")
            draw.line((x + 1, y - 8, x + 3, y - 7), fill="#f0787a")
            continue
        for grown, colour in ((1.0, "#c3d3dc"), (0.0, "#ffffff")):
            for dx, dy, r in ((-6, 1, 4), (0, -2, 5), (6, 1, 4), (0, 3, 5)):
                draw.ellipse((x + dx - r - grown, y + dy - r * .7 - grown, x + dx + r + grown, y + dy + r * .7 + grown), fill=colour)
    return image


def last_place(state: Any) -> str:
    """最近一次帶東西回來的地方。"""
    book = state.trips
    if book["waiting"]:
        return trips.Find(*book["waiting"][-1]).place
    seen = [(day, trip_book.CARD[k].place) for k, day in book["cards"].items()] + [(day, trip_book.THING[k].place) for k, day in book["things"].items()]
    return max(seen)[1] if seen else trip_book.PLACES[0].id


class TripMap(tk.Canvas):
    """點得到的地圖；`pick` 收到地方的代號。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, k: int, pick: Callable[[str], None]) -> None:
        super().__init__(parent, width=WIDE * k, height=TALL * k, highlightthickness=0, background="#edf7f6")
        self._fonts, self._k, self._pick = fonts, k, pick
        self._photo: Any = None
        self._mite: Any = None
        self.chosen = ""
        self.bind("<ButtonRelease-1>", lambda e: self._clicked(e.x, e.y))
        self.bind("<Motion>", lambda e: theme.hand(self, bool(self.at(e.x, e.y))))

    def show(self, state: Any, chosen: str, look: sprites.Look) -> None:
        from PIL import Image, ImageTk
        k, fonts, book = self._k, self._fonts, state.trips
        self.chosen = chosen
        self.delete("all")
        image = picture(min(max(1, book["count"]), trip_book.PLACES[-1].opens))
        self._photo = ImageTk.PhotoImage(image.resize((WIDE * k, TALL * k), Image.Resampling.NEAREST), master=self)
        self.create_image(0, 0, anchor="nw", image=self._photo)
        body = nest.cells(look)
        small = max(1, k // 2)
        self._mite = ImageTk.PhotoImage(body.resize((body.width * small, body.height * small), Image.Resampling.NEAREST), master=self)
        here = SPOTS[last_place(state)]
        if book["count"] and not book["away"]:
            self.create_image((here.x - 5) * k, max((here.y + 1) * k, self._mite.height() + 1), anchor="s", image=self._mite)
        for spot in SPOTS.values():                                     # 名字和旗子之間一條細線
            self.create_line((spot.x + .5) * k, spot.y * k, (spot.label[0] + {"w": 8, "e": -8, "center": 0}[spot.label[2]]) * k, spot.label[1] * k, fill="#A08F78", dash=(2, 3))
        for place in trip_book.PLACES:
            spot, (at, up, side) = SPOTS[place.id], SPOTS[place.id].label
            known = book["count"] >= place.opens
            got, most = trips.total(place.id) - trips.left_there(book, place.id), trips.total(place.id)
            text = f"{place.name} {got}/{most}" if known else f"第 {place.opens} 次出門"
            on = place.id == chosen
            words = self.create_text(at * k, up * k, text=text, anchor=side,  # type: ignore[arg-type]
                                      font=fonts.get(12.5, bold=on), fill=theme.INK if known else theme.MUTED, tags=f"place:{place.id}")
            x0, y0, x1, y1 = self.bbox(words)
            fill = "#FFF3C9" if on else "#FFFFFF" if known else "#EEF2F3"
            theme.rounded(self, x0 - fonts.px(6), y0 - fonts.px(2), x1 + fonts.px(6), y1 + fonts.px(2), fonts.px(5), fill,
                          "#B98631" if on or got == most else "#D5CEC4", tags=f"place:{place.id}")
            self.tag_raise(words)
            if on and known:
                self.create_oval((spot.x - 2) * k, (spot.y - 1) * k, (spot.x + 3) * k, (spot.y + 2) * k, outline="#B98631", width=max(2, k // 2))

    def at(self, x: float, y: float) -> str:
        """這一點是哪個地方：名字，或附近的站。"""
        for item in self.find_overlapping(x, y, x, y):
            for tag in self.gettags(item):
                if tag.startswith("place:"):
                    return tag[6:]
        near = min(SPOTS, key=lambda p: math.hypot(SPOTS[p].x * self._k - x, SPOTS[p].y * self._k - y))
        return near if math.hypot(SPOTS[near].x * self._k - x, SPOTS[near].y * self._k - y) < 6 * self._k else ""

    def _clicked(self, x: float, y: float) -> None:
        if place := self.at(x, y):
            self._pick(place)
