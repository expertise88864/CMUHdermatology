"""旅行明信片的畫（`trip_book` 有 36 張）。和相簿的照片一樣大，所以圖鑑、展示台直接能用。純畫圖，不碰 Tk。

每張是：天空、地面、那個地方的東西、牠自己，最後是郵票框。牠用自己現在的品種和衣服入鏡。
"""
from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Any

from . import nest, poses, sprites, trip_book

WIDE, TALL = 48, 42                                         # 和 `showcase` 一樣
_LAND = 31                                                  # 地面從第幾列開始

_DAY, _DAWN, _DUSK, _NIGHT = ("#bfe3f2", "#d8eff5", "#eef8f6"), ("#f6b98f", "#fbd3a6", "#fdeccb"), ("#8a6fa8", "#d98f94", "#f5c79a"), ("#1d2547", "#2a3563", "#3c4a7d")
_BEIGE, _MILK = ("#e2c49c", "#ecd5b2", "#f3e4cb"), ("#cfe8ee", "#e3f3f4", "#f5fbfa")
_SKIN, _SKIN_LOW, _SKIN_EDGE = "#f3cda9", "#e3ae86", "#c98d66"
_HAIR, _HAIR_LIGHT, _HAIR_DARK = "#5a3a2c", "#83583f", "#38231b"
_SEA, _SEA_LIGHT, _SEA_DEEP = "#7fc4d8", "#c9eaf0", "#4f9cba"


class _Page:
    def __init__(self, sky: tuple[str, str, str], ground: str = _SKIN, low: str = _SKIN_LOW, edge: str = _SKIN_EDGE, land: int = _LAND) -> None:
        from PIL import Image, ImageDraw
        self.image = Image.new("RGBA", (WIDE, TALL), sky[0])
        self.d, self.land = ImageDraw.Draw(self.image), land
        third = land // 3
        for n, colour in enumerate(sky):
            self.box(0, n * third, WIDE, land, colour)
        for n in (1, 2):                                    # 天空交界疏疏地混一列，不要一條硬線
            for x in range(n % 2, WIDE, 2):
                self.dot(x, n * third, sky[n - 1])
        self.box(0, land, WIDE, TALL, ground)
        self.box(0, land, WIDE, land + 1, edge)
        self.box(0, land + 5, WIDE, TALL, low)

    def dot(self, x: float, y: float, colour: str) -> None:
        self.d.point((round(x), round(y)), fill=colour)

    def box(self, x: float, y: float, right: float, bottom: float, colour: str) -> None:
        if right > x and bottom > y:
            self.d.rectangle((round(x), round(y), round(right) - 1, round(bottom) - 1), fill=colour)

    def disc(self, x: float, y: float, r: float, colour: str, ry: float = 0) -> None:
        ry = ry or r
        for yy in range(TALL):
            for xx in range(WIDE):
                if ((xx + .5 - x) / r) ** 2 + ((yy + .5 - y) / ry) ** 2 <= 1:
                    self.dot(xx, yy, colour)

    def dots(self, where: Any, colour: str) -> None:
        for x, y in where:
            self.dot(x, y, colour)

    def stamp(self, rows: tuple[str, ...], x: int, y: int) -> None:
        image = nest.small(rows)
        self.image.paste(image, (x, y), image)

    # ── 各地方常用的 ──
    def hair(self, x: int, top: int, wide: int = 3, lean: float = 0, colour: str = _HAIR, light: str = _HAIR_LIGHT, dark: str = _HAIR_DARK) -> None:
        """一根頭髮；`lean` 是頂端偏多少格。根部有一圈毛囊。"""
        foot = self.land + 2
        for y in range(top, foot):
            shift = lean * ((foot - y) / max(1, foot - top)) ** 1.6
            self.box(x + shift, y, x + shift + wide, y + 1, colour)
            self.dot(x + shift, y, light)
            self.dot(x + shift + wide - 1, y, dark)
        self.box(x - 1, foot - 1, x + wide + 1, foot + 1, _SKIN_EDGE)

    def forest(self, back: bool = True) -> None:
        if back:
            for x in (3, 13, 22, 33, 43):
                self.hair(x, 0, 2, 0, "#9b7a68", "#b0917f", "#86685a")
        for x in (-1, 8, 38, 45):
            self.hair(x, 0)

    def pores(self, where: tuple[int, ...] = (5, 16, 29, 42)) -> None:
        for n, x in enumerate(where):
            y = self.land + 4 + n % 2 * 3
            self.box(x, y, x + 3, y + 1, _SKIN_EDGE)

    def puddle(self, x: int, y: int, wide: int) -> None:
        self.disc(x, y, wide, "#f2d98a", 2)
        self.box(x - wide * .5, y - 1, x + wide * .2, y, "#fff6cf")

    def sea(self, top: int = 24, colour: str = _SEA, light: str = _SEA_LIGHT, deep: str = _SEA_DEEP) -> None:
        self.box(0, top, WIDE, TALL, colour)
        self.box(0, top + 9, WIDE, TALL, deep)
        for n, y in enumerate(range(top + 1, TALL, 4)):
            for x in range(n * 5 % 9, WIDE, 11):
                self.box(x, y, x + 5, y + 1, light)

    def shore(self, top: int = 34) -> None:
        self.box(0, top, WIDE, TALL, _SKIN)
        self.box(0, top, WIDE, top + 1, "#fff8ec")
        self.box(0, top + 5, WIDE, TALL, _SKIN_LOW)

    def lash(self, x: int, foot: int, tall: int, bend: int, colour: str = _HAIR_DARK) -> None:
        """一根往外彎的睫毛，像椰子樹。"""
        for n in range(tall):
            shift = bend * (n / tall) ** 2.2
            thick = 2 if n < tall * .6 else 1
            self.box(x + shift, foot - n, x + shift + thick, foot - n + 1, colour)
        self.box(x - 1, foot, x + 3, foot + 1, _SKIN_EDGE)

    def ear(self, x: float, y: float, k: float = 1.0, *, inside: bool = True) -> None:
        """一座耳朵山；`inside` 是從前面看（有耳廓和洞口），不然是背面，光光的一面。"""
        self.disc(x, y, 10 * k, _SKIN_EDGE, 13 * k)
        self.disc(x - 1 * k, y + 10 * k, 5.6 * k, _SKIN_EDGE, 6 * k)
        self.disc(x, y, 10 * k - 1.1, _SKIN, 13 * k - 1.1)
        self.disc(x - 1 * k, y + 10 * k, 5.6 * k - 1.1, _SKIN, 6 * k - 1.1)
        if inside:
            self.disc(x + .6 * k, y - .6 * k, 6.6 * k, _SKIN_LOW, 9.4 * k)
            self.disc(x + 1.8 * k, y + .6 * k, 4.6 * k, _SKIN, 6.8 * k)
            self.disc(x + .2 * k, y + 2.6 * k, 2.5 * k, "#8f5a45", 2.9 * k)
        else:
            self.disc(x + 3 * k, y - 3 * k, 3.4 * k, "#fbe0c6", 6.4 * k)

    def star(self, x: int, y: int, colour: str = "#fff3b8") -> None:
        self.dot(x, y, colour)

    def finish(self) -> Any:
        return self.image


Mite = Callable[..., None]


def _scalp(p: _Page, card: str, mite: Mite) -> None:
    if card == "gate":
        p.forest()
        p.box(16, 9, 34, 17, "#4a2f24")
        p.box(17, 10, 33, 16, "#d9b77a")
        p.box(19, 12, 31, 13, "#8a5426")
        p.box(21, 14, 29, 15, "#8a5426")
        p.box(18, 17, 19, 32, "#8a5426")
        p.box(31, 17, 32, 32, "#8a5426")
        mite(25, 38)
    elif card == "fallen":
        p.forest()
        p.box(9, 30, 47, 33, _HAIR)
        p.box(9, 30, 47, 31, _HAIR_LIGHT)
        p.box(5, 30, 9, 33, _SKIN_EDGE)
        p.box(3, 32, 7, 34, _SKIN_EDGE)
        p.box(4, 28, 6, 32, _HAIR_LIGHT)
        mite(26, 31, mood="wow")
    elif card == "snow":
        p.forest()
        p.box(0, p.land, WIDE, TALL, "#f4f1ea")
        p.box(0, p.land + 6, WIDE, TALL, "#e2dcd0")
        p.dots(((3, 5), (12, 11), (20, 4), (29, 13), (36, 7), (44, 16), (6, 20), (17, 22), (41, 25), (31, 2), (24, 17), (14, 28)), "#ffffff")
        p.disc(38, 33, 5, "#cfc7b8")
        p.disc(38, 33, 4.3, "#ffffff")
        p.disc(38, 26, 3.8, "#cfc7b8")
        p.disc(38, 26, 3.1, "#ffffff")
        p.dots(((37, 25), (39, 25)), "#2b1d17")
        p.dot(38, 27, "#f58e2a")
        mite(17, 38, mood="happy")
    elif card == "whorl":
        p.box(0, 0, WIDE, TALL, _SKIN)
        import math
        for arm in range(9):
            for step in range(5, 46):
                angle, r = arm * math.tau / 9 + step * .055, step * .8
                x, y = 24 + math.cos(angle) * r, 17 + math.sin(angle) * r * .72
                p.box(x, y, x + 2, y + 1, _HAIR if step % 9 else _HAIR_LIGHT)
        p.disc(24, 17, 4.5, _SKIN_LOW, 3.2)
        p.disc(24, 17, 2.4, _SKIN_EDGE, 1.6)
        mite(24, 39, mood="wow")
    elif card == "wash":
        p.forest()
        for x, y, r in ((9, 7, 6), (17, 3, 5), (25, 6, 6), (35, 3, 6), (43, 8, 6), (2, 12, 4)):
            p.disc(x, y, r, "#bfe4f2")
            p.disc(x, y - .6, r - .9, "#ffffff")
            p.dot(x - r * .4, y - r * .4, "#dff2f8")
        p.dots(((6, 18), (15, 14), (15, 15), (28, 16), (28, 17), (41, 19), (41, 20), (33, 23), (21, 24)), "#7fc4d8")
        mite(25, 38, mood="happy")
        p.disc(28, 19, 3.2, "#bfe4f2")
        p.disc(28, 18.6, 2.4, "#ffffff")
    elif card == "dryer":
        for x in (1, 9, 18, 38, 45):
            p.hair(x, 2, 3, 13)
        for y, x in ((6, 2), (12, 14), (18, 4), (24, 24), (9, 30), (27, 9)):
            p.box(x, y, x + 9, y + 1, "#fff3dc")
        mite(27, 38, mood="wow")
    elif card == "owl":
        p.dots(((5, 3), (17, 6), (29, 3), (41, 9), (24, 11), (12, 14)), "#fff3b8")
        for y in range(2, 14):                              # 彎彎的月亮
            for x in range(31, 43):
                if (x - 37) ** 2 + (y - 8) ** 2 <= 25 and (x - 35) ** 2 + (y - 7) ** 2 > 19:
                    p.dot(x, y, "#fff3b8")
        for x in (0, 9, 42):
            p.hair(x, 0, 3, 0, "#2a2233", "#44405c", "#1a1524")
        p.box(0, p.land, WIDE, TALL, "#7b6672")
        p.box(0, p.land + 5, WIDE, TALL, "#5e4d5c")
        mite(26, 38, pose=poses.CURL, mood="sleep")
        for n, (x, y) in enumerate(((35, 21), (38, 17), (42, 14))):
            p.box(x, y, x + 2 + n // 2, y + 1, "#bfe3ff")
            p.box(x, y + 2, x + 2 + n // 2, y + 3, "#bfe3ff")
            p.dot(x + (1 if n < 2 else 1), y + 1, "#bfe3ff")
    elif card == "top":
        p.box(0, 34, WIDE, TALL, "#a77d63")
        for x in range(0, WIDE, 3):
            p.box(x, 31 + x * 7 % 4, x + 2, TALL, _HAIR if x % 2 else _HAIR_LIGHT)
        p.disc(41, 24, 6.5, _SKIN_EDGE, 9)
        p.disc(41, 24, 5.4, _SKIN, 8)
        p.disc(42, 24, 3, _SKIN_LOW, 5)
        p.disc(8, 7, 4, "#fff3b8")
        p.box(17, 27, 20, TALL, _HAIR)
        p.box(17, 27, 18, TALL, _HAIR_LIGHT)
        mite(18, 28, pose=poses.STAND, mood="happy")
    else:                                                   # 流星
        for x in (0, 7, 41, 46):
            p.hair(x, 4, 3, 0, "#2a2233", "#44405c", "#1a1524")
        p.dots(((14, 4), (22, 9), (31, 3), (36, 13), (17, 15)), "#fff3b8")
        for n in range(11):
            p.box(44 - n * 1.7, 4 + n, 45.7 - n * 1.7 + (n < 3), 5 + n, ("#ffffff", "#fff3b8", "#c9b98f", "#8d84a0")[min(3, n // 3)])
        p.box(0, p.land, WIDE, TALL, "#7b6672")
        p.box(0, p.land + 5, WIDE, TALL, "#5e4d5c")
        mite(15, 38, pose=poses.STAND, mood="wow")


def _tzone(p: _Page, card: str, mite: Mite) -> None:
    if card == "sheet":
        p.pores()
        for y in range(3, 25):
            p.box(10 + (24 - y) * .5, y, 40 + (24 - y) * .3, y + 1, "#6fa3dc" if (y // 2) % 2 else "#7fb0e4")
        p.box(9, 24, 40, 26, "#4f86d9")
        p.dots(((17, 18), (23, 14), (30, 20), (35, 9)), "#4f7fbd")
        p.puddle(24, 33, 11)
        mite(23, 40, mood="wow")
        return
    if card in ("glow", "rainbow"):
        p.disc(24, 7, 5, "#fff3b8")
        p.disc(24, 7, 3.6, "#ffffff")
        if card == "rainbow":
            for n, colour in enumerate(("#e2473f", "#f58e2a", "#f6c445", "#5cae5a", "#4f86d9", "#8a5cd6")):
                for x in range(WIDE * 3):
                    xx, r = x / 3, 21 - n
                    if abs(xx - 24) < r:
                        p.dot(xx, 32 - (r * r - (xx - 24) ** 2) ** .5, colour)
        p.pores((4, 40))
        for x, y, w in ((10, 34, 8), (36, 33, 9), (24, 39, 12)):
            p.puddle(x, y, w)
        for x, y in ((9, 26), (38, 25)) if card == "glow" else ():
            p.box(x, y - 2, x + 1, y + 3, "#ffffff")
            p.box(x - 2, y, x + 3, y + 1, "#ffffff")
        mite(24, 38, mood="happy", **({"acc": "shades"} if card == "glow" else {}))
    elif card == "spring":
        p.pores((2, 43))
        p.disc(24, 36, 19, _SKIN_EDGE, 5)
        p.disc(24, 36.4, 17.5, "#f2d98a", 4.2)
        mite(24, 40, mood="happy", sink=8)
        p.box(8, 35, 40, 37, "#f7e4a3")
        p.box(12, 36, 22, 37, "#fff6cf")
        for x, y in ((8, 24), (14, 18), (38, 22), (43, 15)):
            for n in range(6):
                p.dot(x + (n // 2) % 2, y - n, "#ffffff")
    elif card == "mine":
        p.disc(34, 32, 11, _SKIN_EDGE, 10)
        p.disc(34, 33, 8.6, "#3a2216", 8)
        p.disc(34, 30, 6, "#57484a", 4.4)
        p.disc(33, 29, 4, "#7a686a", 2.4)
        p.box(0, 38, WIDE, TALL, _SKIN_LOW)
        p.box(3, 13, 18, 20, "#4a2f24")
        p.box(4, 14, 17, 19, "#fff3b8")
        for n in range(5):
            p.dot(8 + n, 14 + n, "#e2473f")
            p.dot(12 - n, 14 + n, "#e2473f")
        p.box(10, 20, 12, 31, "#8a5426")
        mite(15, 39)
    elif card == "dust":
        p.box(0, 0, WIDE, p.land, "#e8cfa9")
        for n, (x, y, w) in enumerate(((2, 4, 20), (26, 2, 18), (10, 9, 28), (0, 14, 17), (28, 16, 20), (6, 21, 26), (34, 24, 12))):
            p.box(x, y, x + w, y + 2, ("#f3e2c6", "#d9ba8d")[n % 2])
        p.dots([(x * 7 % WIDE, x * 11 % 30) for x in range(26)], "#c9a475")
        p.pores()
        mite(24, 38, acc="mask")
    elif card == "dawn":
        p.disc(24, 21, 9, "#fff3b8")
        p.disc(24, 21, 7, "#fffbe6")
        for y in range(18, TALL):
            half = (y - 17) * 1.5 + 5
            p.box(24 - half, y, 24 + half, y + 1, _SKIN if y < 34 else _SKIN_LOW)
        p.box(20, 18, 28, 19, _SKIN_EDGE)
        p.box(20, 20, 24, 22, "#fff0dd")
        mite(24, 41, mood="sleep", pose=poses.CURL)
    elif card == "flats":
        for x in (3, 19, 35):
            p.box(x, 9, x + 11, 33, _SKIN_EDGE)
            p.box(x + 1, 10, x + 10, 33, "#f7dcc0")
            for n, y in enumerate((12, 19, 26)):
                lit = (x + n) % 3
                p.box(x + 3, y, x + 8, y + 5, _SKIN_EDGE)
                p.box(x + 4, y + 1, x + 7, y + 4, "#ffe08a" if lit else "#7f6a86")
        p.box(23, 27, 26, 30, "#f9adc0")
        p.dots(((24, 28), (26, 25), (29, 22), (28, 23), (28, 24), (29, 25)), "#2a2430")
        mite(12, 41, pose=poses.LOAF)
        mite(37, 41, mood="happy", left=True, variety="matcha", plain=True)
    else:                                                   # 皺眉變成山谷
        for n, x in enumerate((8, 20, 32)):
            for y in range(12 + n % 2 * 3, 35):
                half = (y - 10) * .32
                p.box(x + 5 - half, y, x + 5 + half, y + 1, _SKIN if n % 2 else "#ecbf98")
                p.dot(x + 5 + half - 1, y, _SKIN_EDGE)
        p.box(0, 34, WIDE, TALL, _SKIN_LOW)
        mite(24, 40, mood="wow")


def _lash(p: _Page, card: str, mite: Mite) -> None:
    if card == "shining":
        p.dots(((6, 4), (15, 8), (27, 3), (40, 7), (33, 12)), "#fff3b8")
        p.sea(20, "#2f63b8", "#8fe0ff", "#244a92")
        p.dots([(x * 13 % WIDE, 21 + x * 7 % 13) for x in range(22)], "#c6f4ff")
        p.box(30, 3, 42, 19, "#141a33")
        p.box(31, 4, 41, 18, "#a8e4ff")
        p.box(33, 6, 39, 7, "#ffffff")
        p.box(33, 9, 39, 13, "#ffffff")
    else:
        p.sea()
    if card == "wave":
        for x in range(0, 30):
            top = 9 + ((x - 6) / 5) ** 2 * .7
            p.box(x, top, x + 1, 36, _SEA_DEEP if x % 5 else _SEA)
            p.box(x, top, x + 1, top + 2, "#ffffff")
        p.disc(26, 15, 4, "#ffffff")
        p.disc(26.5, 16.5, 2.6, _SEA_LIGHT)
        p.shore(35)
        p.lash(40, 36, 29, -7)
        mite(34, 40, mood="wow")
        return
    if card == "tide":
        p.sea(13)
        p.lash(6, 36, 26, -5)
        p.lash(43, 36, 24, 4)
        p.disc(26, 7, 4, _SEA_DEEP, 5)
        p.disc(26, 7.4, 3, _SEA_LIGHT, 3.8)
        p.box(8, 32, 41, 36, "#8a5426")
        p.box(8, 32, 41, 33, "#c88a4a")
        mite(24, 33, mood="happy")
        return
    if card == "mirror":
        p.disc(24, 21, 13, "#ffffff", 11)
        p.disc(24, 21, 9, "#7d5a45", 8.6)
        p.disc(24, 21, 5.6, "#2b1d17", 5.4)
        p.disc(21, 17.6, 2.2, "#ffffff")
        p.shore(35)
        mite(24, 41, pose=poses.LOAF)
        return
    p.shore()
    if card == "palm":
        for x, bend, tall in ((4, -5, 27), (14, 12, 30), (40, 8, 28), (33, -9, 22)):
            p.lash(x, 36, tall, bend)
        p.disc(40, 6, 3.4, "#fff3b8")
        mite(24, 40, mood="sleep", pose=poses.CURL)
    elif card == "paint":
        for x, bend in ((4, -4), (42, 5), (33, 6)):
            p.lash(x, 36, 28, bend, "#141018")
        for y in range(4, 27):                              # 大刷子
            p.box(10, y, 13, y + 1, "#2a2430")
            if y % 3:
                p.box(8, y, 15, y + 1, "#2a2430")
        p.box(10, 0, 13, 4, "#e8577e")
        p.dots(((9, 28), (9, 29), (13, 30), (14, 28)), "#2a2430")
        mite(25, 40, mood="wow")
    elif card == "clamp":
        p.lash(6, 36, 24, 14)
        p.lash(13, 36, 22, 13)
        for x in range(16, 44):
            top = 6 + ((x - 30) / 14) ** 2 * 7
            p.box(x, top, x + 1, top + 3, "#8b98a6")
            p.dot(x, top, "#dfe7ee")
            p.box(x, top + 6, x + 1, top + 8, "#5f6b78")
        p.box(42, 8, 46, 24, "#8b98a6")
        p.box(42, 8, 43, 24, "#dfe7ee")
        mite(28, 40)
    elif card == "fishing":
        p.disc(8, 6, 3.6, "#fff3b8")
        p.lash(43, 36, 27, 3)
        for n in range(15):
            p.box(26 - n, 24 - n * .8, 28 - n, 25 - n * .8, "#8a5426")
        p.box(11, 13, 12, 29, "#ffffff")
        p.disc(11.5, 30, 2.6, "#f9adc0", 1.8)
        p.dot(11, 29, "#ffffff")
        mite(31, 40, left=True)
    elif card == "dusk":
        p.disc(24, 23, 7, "#ffd98a")
        p.sea(24, "#b98aa5", "#ffe0b0", "#8d6b95")
        p.shore()
        for x, bend in ((3, -3), (10, 3), (38, -3), (44, 4)):
            p.lash(x, 36, 21, bend)
        mite(24, 40, pose=poses.LOAF, mood="sleep")
    else:                                                   # 會發光的海
        mite(15, 40, pose=poses.STAND, mood="happy")


def _ear(p: _Page, card: str, mite: Mite) -> None:
    if card == "path":
        import math
        p.ear(9, 14, .95, inside=False)
        p.disc(36, 35, 23, _SKIN_EDGE, 25)
        p.disc(36, 35, 22, _SKIN, 24)
        for y in range(11, TALL):                           # 路彎彎地爬上山坡
            x, half = 35 + math.sin((y - 11) * .42) * (3 + (y - 11) * .32), 1 + (y - 11) * .09
            p.box(x - half - 1, y, x + half + 1, y + 1, _SKIN_EDGE)
            p.box(x - half, y, x + half, y + 1, "#fff3dc")
        mite(12, 41)
    elif card == "shell":
        p.ear(24, 15, 1.1)
        for n, (x, y) in enumerate(((4, 13), (8, 21), (40, 12), (43, 21))):
            for i, up in enumerate((0, -1, -1, 0, 1, 1)):   # 海的聲音
                p.dot(x + i - 2, y + up, _SEA_DEEP if n % 2 else _SEA)
        mite(10, 41, mood="wow")
    elif card == "strap":
        p.ear(33, 17, 1.1, inside=False)
        for n in range(27):                                 # 繩子繞過山頂，另一頭往左拉
            p.box(n, 9 + ((n - 13) / 13) ** 2 * -4 + 4, n + 1, 11 + ((n - 13) / 13) ** 2 * -4 + 4, "#ffffff")
            p.dot(n, 11 + ((n - 13) / 13) ** 2 * -4 + 4, "#b8c7d0")
        for x, colour in ((5, "#f9adc0"), (14, "#8cc4dc")):
            p.box(x, 14, x + 7, 23, colour)
            p.box(x, 16, x + 7, 17, "#ffffff")
            p.box(x, 20, x + 7, 21, "#ffffff")
        mite(33, 41, mood="happy")
    elif card == "bridge":
        p.ear(38, 32, 1.05, inside=False)
        p.box(0, 21, 40, 25, "#2a2430")
        p.box(0, 21, 40, 22, "#5b5468")
        for n in range(9):
            p.box(39 + n * .6, 23 + n, 43 + n * .6, 24 + n, "#2a2430")
        p.box(0, 17, 5, 39, "#2a2430")
        p.box(0, 19, 4, 37, "#ffffff")
        for n in range(8):
            p.dot(3 - n % 4, 22 + n, "#bfe3f2")
        mite(22, 22, mood="happy")
    elif card == "ring":
        p.disc(24, 1, 16, _SKIN_EDGE, 10)
        p.disc(24, 0, 15, _SKIN, 9.8)
        p.disc(24, 7, 1.4, _SKIN_EDGE)
        p.disc(24, 21, 12, "#c99a35", 13)
        p.disc(24, 21, 10, "#f6c445", 11)
        p.disc(24, 21, 8.6, _DAY[1], 9.6)
        p.dots(((15, 15), (15, 16), (16, 14)), "#fffbe6")
        for x in (6, 41):
            for y in (17, 21, 25):
                p.box(x - (y == 21), y, x + 2, y + 1, "#ffffff")
        mite(24, 32, mood="happy")
    elif card == "lobe":
        p.disc(40, 9, 17, _SKIN_EDGE, 22)
        p.disc(40, 8.4, 15.8, _SKIN, 21)
        p.disc(42, 6, 7, "#fbe0c6", 13)
        for x, y in ((8, 28), (12, 30), (16, 28)):          # 彈起來的線
            p.box(x, y, x + 1, y + 4, _SKIN_EDGE)
        mite(12, 26, pose=poses.STAND, mood="happy")
    elif card == "phone":
        p.ear(33, 17, 1.05)
        p.box(3, 2, 19, 34, "#141a33")
        p.box(4, 4, 18, 32, "#a8e4ff")
        p.disc(11, 12, 3.6, "#ffffff")
        p.box(7, 19, 15, 20, "#ffffff")
        p.disc(11, 27, 2.2, "#e2473f")
        for y in (9, 15, 21):
            p.box(20, y, 23, y + 1, "#f58e2a")
        mite(30, 41, mood="wow")
    elif card == "steth":
        p.ear(9, 14, .95)
        p.ear(39, 14, .95)
        for n in range(17):                                 # 兩根管子在中間接起來
            y = 16 + (1 - ((n - 8) / 8) ** 2) * 4
            p.box(15 + n, y, 17 + n, y + 2, "#3d5a80")
        p.box(10, 15, 16, 17, "#8b98a6")
        p.box(32, 15, 38, 17, "#8b98a6")
        p.box(23, 21, 25, 32, "#3d5a80")
        p.disc(24, 34, 4.4, "#5f6b78")
        p.disc(24, 33.6, 3.2, "#dfe7ee")
        p.dots([(x + dx, y + dy) for x, y in ((24, 7), (30, 27)) for dx, dy in ((-1, 0), (1, 0), (-2, 1), (-1, 1), (0, 1), (1, 1), (2, 1), (-1, 2), (0, 2), (1, 2), (0, 3))], "#e2473f")
        mite(6, 41, mood="happy")
    else:                                                   # 悄悄話
        p.dots(((4, 4), (22, 3), (31, 8), (27, 15)), "#fff3b8")
        p.ear(12, 16, 1.05)
        p.disc(43, 17, 6, "#c9566a", 3.2)
        p.disc(40.6, 14.6, 1.6, "#c9566a")
        p.disc(45.4, 14.6, 1.6, "#c9566a")
        p.box(37, 17, WIDE, 18, "#8f3347")
        for x in (25, 29, 33):
            p.box(x, 17, x + 2, 19, "#ffffff")
        mite(29, 41, mood="wow")


_SKY = {"whisper": _DUSK, "phone": _MILK, "strap": _DAWN, "owl": _NIGHT, "meteor": _NIGHT, "shining": _NIGHT, "dawn": _DAWN, "dusk": _DUSK, "dust": _BEIGE, "dryer": _DAWN, "snow": _MILK, "wash": _MILK, "palm": _DAY, "paint": _DAWN}
_DRAW = {"scalp": _scalp, "tzone": _tzone, "lash": _lash, "ear": _ear}


def picture(card_id: str, who: tuple[int, str, dict[str, str]] = (4, "cream", {})) -> Any:
    """一張明信片（`WIDE`×`TALL`，每格 1 點）。`who`：階段、品種、穿什麼。"""
    stage, variety, outfit = who
    return _picture(card_id, max(1, stage), variety, tuple(sorted((k, v) for k, v in outfit.items() if v)))


@lru_cache(maxsize=96)
def _picture(card_id: str, stage: int, variety: str, outfit: tuple[tuple[str, str], ...]) -> Any:
    card = trip_book.CARD[card_id]
    page = _Page(_SKY.get(card_id, _DAY))

    def mite(x: int, feet: int, *, mood: str = "normal", pose: str = "", left: bool = False, sink: int = 0, variety: str = variety, plain: bool = False, **wear: str) -> None:
        worn: dict[str, Any] = {**dict(() if plain else outfit), **wear}
        body = nest.cells(sprites.Look(stage, variety, mood, pose=pose, **worn), left)
        if sink:
            body = body.crop((0, 0, body.width, body.height - sink))
            feet -= sink
        page.image.paste(body, (x - body.width // 2, feet - body.height), body)

    _DRAW[card.place](page, card_id, mite)
    for x in range(0, WIDE, 3):                             # 郵票的齒
        page.box(x, 0, x + 1, 1, "#fffdf6")
        page.box(x, TALL - 1, x + 1, TALL, "#fffdf6")
    for y in range(0, TALL, 3):
        page.box(0, y, 1, y + 1, "#fffdf6")
        page.box(WIDE - 1, y, WIDE, y + 1, "#fffdf6")
    return page.finish()


@lru_cache(maxsize=8)
def unseen(place: str) -> Any:
    """還沒帶回來的明信片：只看得到是哪個地方，淡淡的。"""
    from PIL import Image
    page = _Page(_DAY)
    if place == "scalp":
        page.forest()
    elif place == "tzone":
        page.pores()
        page.puddle(24, 35, 12)
    elif place == "ear":
        page.ear(24, 16, 1.1)
    else:
        page.sea()
        page.shore()
        page.lash(6, 36, 24, -4)
        page.lash(40, 36, 26, 6)
    grey = page.image.convert("L").convert("RGBA")
    return Image.blend(grey, Image.new("RGBA", grey.size, "#f1ede7"), .72)


def show(kind: str, item: str, who: tuple[int, str, dict[str, str]]) -> Any:
    """放大看時的圖：明信片、小東西，或是牠說給你聽。"""
    if kind == "card":
        return picture(item, who)
    from PIL import Image
    if kind == "thing":
        page = Image.new("RGBA", (WIDE, TALL), "#f6ecdc")
        thing = nest.small(trip_book.THING[item].rows)
        thing = thing.resize((thing.width * 3, thing.height * 3), Image.Resampling.NEAREST)
        from PIL import ImageDraw
        ImageDraw.Draw(page).ellipse((WIDE // 2 - 12, 34, WIDE // 2 + 11, 38), fill="#e3d3bb")
        page.paste(thing, ((WIDE - thing.width) // 2, 36 - thing.height), thing)
        return page
    from . import showcase
    page = showcase.floor("skin").copy()
    stage, variety, outfit = who
    worn: dict[str, Any] = {k: v for k, v in outfit.items() if v}
    body = nest.cells(sprites.Look(max(1, stage), variety, "happy", pose=poses.STAND, **worn))
    page.paste(body, (3, showcase.FEET - body.height), body)
    bubble = nest.small(STORY_ROWS)
    page.paste(bubble, (WIDE - bubble.width - 3, 4), bubble)
    return page


STORY_ROWS = (".oooooooo.", "oWWWWWWWWo", "oWWWWWWWWo", "oWkkWkkWko", "oWkkWkkWko", "oWWWWWWWWo", ".ooWWoooo.", "..oWo.....", "..oo......")
CARD_ROWS = ("ooooooooo", "oWWWWWWWo", "oWMMMMYWo", "oWMMMMMWo", "oWGGMGGWo", "oWGGGGGWo", "oWWWWWWWo", "ooooooooo")
