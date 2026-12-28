"""旅行明信片的畫紙：天空、地面和各地方常用的東西（`trip_art`、`trip_art_far` 共用）。純畫圖，不碰 Tk。"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import nest

WIDE, TALL = 48, 42                                         # 和 `showcase` 一樣
LAND = 31                                                  # 地面從第幾列開始

DAY, DAWN, DUSK, NIGHT = ("#bfe3f2", "#d8eff5", "#eef8f6"), ("#f6b98f", "#fbd3a6", "#fdeccb"), ("#8a6fa8", "#d98f94", "#f5c79a"), ("#1d2547", "#2a3563", "#3c4a7d")
BEIGE, MILK = ("#e2c49c", "#ecd5b2", "#f3e4cb"), ("#cfe8ee", "#e3f3f4", "#f5fbfa")
SKIN, SKIN_LOW, SKIN_EDGE = "#f3cda9", "#e3ae86", "#c98d66"
HAIR, HAIR_LIGHT, HAIR_DARK = "#5a3a2c", "#83583f", "#38231b"
SEA, SEA_LIGHT, SEA_DEEP = "#7fc4d8", "#c9eaf0", "#4f9cba"


class Page:
    def __init__(self, sky: tuple[str, str, str], ground: str = SKIN, low: str = SKIN_LOW, edge: str = SKIN_EDGE, land: int = LAND) -> None:
        from PIL import Image, ImageDraw
        self.image = Image.new("RGBA", (WIDE, TALL), sky[0])
        self.d, self.land = ImageDraw.Draw(self.image), land
        self.tone: Callable[[tuple[int, int, int]], tuple[int, int, int]] | None = None     # 季節明信片：之後畫的顏色都調一點
        third = land // 3
        for n, colour in enumerate(sky):
            self.box(0, n * third, WIDE, land, colour)
        for n in (1, 2):                                    # 天空交界疏疏地混一列，不要一條硬線
            for x in range(n % 2, WIDE, 2):
                self.dot(x, n * third, sky[n - 1])
        self.box(0, land, WIDE, TALL, ground)
        self.box(0, land, WIDE, land + 1, edge)
        self.box(0, land + 5, WIDE, TALL, low)

    def ink(self, colour: str) -> Any:
        return self.tone((int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16))) if self.tone is not None else colour

    def dot(self, x: float, y: float, colour: str) -> None:
        self.d.point((round(x), round(y)), fill=self.ink(colour))

    def box(self, x: float, y: float, right: float, bottom: float, colour: str) -> None:
        left, top, right, bottom = round(x), round(y), round(right), round(bottom)
        if right > left and bottom > top:
            self.d.rectangle((left, top, right - 1, bottom - 1), fill=self.ink(colour))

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

    def shape(self, colour: str, *points: tuple[float, float]) -> None:
        self.d.polygon([(round(x), round(y)) for x, y in points], fill=self.ink(colour))

    def curve(self, colour: str, points: Any, wide: int = 1, tall: int = 1) -> None:
        """一點一點連過去的線。"""
        for x, y in points:
            self.box(round(x), round(y), round(x) + wide, round(y) + tall, colour)

    # ── 各地方常用的 ──
    def board(self, x: int, y: int, right: int, bottom: int, foot: int) -> None:
        """路邊的告示牌；字另外點。"""
        middle = (x + right) // 2
        self.box(middle - 1, bottom, middle + 1, foot, "#8a5426")
        self.box(x, y, right, bottom, "#4a2f24")
        self.box(x + 1, y + 1, right - 1, bottom - 1, "#fff3dc")

    def cloud(self, x: float, y: float, k: float = 1.0, colour: str = "#ffffff", low: str = "#dcebf0") -> None:
        for grown, tone in ((0.0, low), (-.9, colour)):
            for dx, dy, r in ((-4, 1, 3), (0, -1, 4), (4.5, 1, 2.8)):
                self.disc(x + dx * k, y + dy * k + grown * .6, r * k + grown, tone)

    def steam(self, where: Any, colour: str = "#ffffff") -> None:
        for x, y in where:
            for n in range(6):
                self.dot(x + (n // 2) % 2, y - n, colour)

    def dunes(self, top: int = 27) -> None:
        """手掌：一層一層的沙丘，沒有毛孔。"""
        for n, (x, r, ry, colour) in enumerate(((8, 24, 8, "#edc095"), (42, 22, 9, "#f0c79d"), (22, 30, 6, SKIN))):
            self.disc(x, top + 9 + n * 2, r, SKIN_EDGE, ry)
            self.disc(x, top + 9 + n * 2 + 1, r - .6, colour, ry)
        self.box(0, top + 10, WIDE, TALL, SKIN)
        for x, y, w in ((4, 36, 9), (30, 38, 12), (16, 40, 7)):
            self.box(x, y, x + w, y + 1, SKIN_LOW)

    def nailplate(self, right: int, top: int, thick: int = 4) -> None:
        """從左邊伸出來的指甲：上面亮、邊邊白、下面透著粉紅。"""
        self.box(0, top, right, top + thick, "#f7b9b4")
        self.box(0, top, right, top + 1, "#ffe3df")
        self.box(0, top + thick - 1, right, top + thick, "#dd9490")
        self.box(right - 9, top, right, top + thick, "#fdf3ea")
        self.box(right - 9, top + thick - 1, right, top + thick, "#d9c7b6")
        self.box(0, top + thick, right - 11, TALL, SKIN)
        self.box(0, top + thick, right - 11, top + thick + 1, SKIN_EDGE)
        for y in range(top + thick, TALL):
            self.box(right - 12, y, right - 11, y + 1, SKIN_EDGE)

    def hair(self, x: int, top: int, wide: int = 3, lean: float = 0, colour: str = HAIR, light: str = HAIR_LIGHT, dark: str = HAIR_DARK) -> None:
        """一根頭髮；`lean` 是頂端偏多少格。根部有一圈毛囊。"""
        foot = self.land + 2
        for y in range(top, foot):
            shift = lean * ((foot - y) / max(1, foot - top)) ** 1.6
            self.box(x + shift, y, x + shift + wide, y + 1, colour)
            self.dot(x + shift, y, light)
            self.dot(x + shift + wide - 1, y, dark)
        self.box(x - 1, foot - 1, x + wide + 1, foot + 1, SKIN_EDGE)

    def forest(self, back: bool = True) -> None:
        if back:
            for x in (3, 13, 22, 33, 43):
                self.hair(x, 0, 2, 0, "#9b7a68", "#b0917f", "#86685a")
        for x in (-1, 8, 38, 45):
            self.hair(x, 0)

    def pores(self, where: tuple[int, ...] = (5, 16, 29, 42)) -> None:
        for n, x in enumerate(where):
            y = self.land + 4 + n % 2 * 3
            self.box(x, y, x + 3, y + 1, SKIN_EDGE)

    def puddle(self, x: int, y: int, wide: int) -> None:
        self.disc(x, y, wide, "#f2d98a", 2)
        self.box(x - wide * .5, y - 1, x + wide * .2, y, "#fff6cf")

    def sea(self, top: int = 24, colour: str = SEA, light: str = SEA_LIGHT, deep: str = SEA_DEEP) -> None:
        self.box(0, top, WIDE, TALL, colour)
        self.box(0, top + 9, WIDE, TALL, deep)
        for n, y in enumerate(range(top + 1, TALL, 4)):
            for x in range(n * 5 % 9, WIDE, 11):
                self.box(x, y, x + 5, y + 1, light)

    def shore(self, top: int = 34) -> None:
        self.box(0, top, WIDE, TALL, SKIN)
        self.box(0, top, WIDE, top + 1, "#fff8ec")
        self.box(0, top + 5, WIDE, TALL, SKIN_LOW)

    def lash(self, x: int, foot: int, tall: int, bend: int, colour: str = HAIR_DARK) -> None:
        """一根往外彎的睫毛，像椰子樹。"""
        for n in range(tall):
            shift = bend * (n / tall) ** 2.2
            thick = 2 if n < tall * .6 else 1
            self.box(x + shift, foot - n, x + shift + thick, foot - n + 1, colour)
        self.box(x - 1, foot, x + 3, foot + 1, SKIN_EDGE)

    def ear(self, x: float, y: float, k: float = 1.0, *, inside: bool = True) -> None:
        """一座耳朵山；`inside` 是從前面看（有耳廓和洞口），不然是背面，光光的一面。"""
        self.disc(x, y, 10 * k, SKIN_EDGE, 13 * k)
        self.disc(x - 1 * k, y + 10 * k, 5.6 * k, SKIN_EDGE, 6 * k)
        self.disc(x, y, 10 * k - 1.1, SKIN, 13 * k - 1.1)
        self.disc(x - 1 * k, y + 10 * k, 5.6 * k - 1.1, SKIN, 6 * k - 1.1)
        if inside:
            self.disc(x + .6 * k, y - .6 * k, 6.6 * k, SKIN_LOW, 9.4 * k)
            self.disc(x + 1.8 * k, y + .6 * k, 4.6 * k, SKIN, 6.8 * k)
            self.disc(x + .2 * k, y + 2.6 * k, 2.5 * k, "#8f5a45", 2.9 * k)
        else:
            self.disc(x + 3 * k, y - 3 * k, 3.4 * k, "#fbe0c6", 6.4 * k)

    def finish(self) -> Any:
        return self.image


Mite = Callable[..., None]
