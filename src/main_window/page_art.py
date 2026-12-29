"""左側選單的實心圖示和最上面的小標誌（使用者 2026-12-29：去掉細線圖示的樣板感）。

圖自己畫，不用系統的圖示字型：每台電腦都一樣，也不會因為 Windows 版本不同少掉幾個。
畫在 24×24 的格子上，先畫大再縮小，邊緣才平滑；同一種顏色、大小只畫一次。
"""
from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from typing import Any

GRID, SS = 24, 8
#: 標誌的墨色和膚色圓點
MARK_INK, MARK_SKIN = "#3A3A3A", "#D8A184"


class _Pen:
    """在遮罩上畫實心的形狀；`cut` 是挖掉。座標用 24×24 的格子。"""

    def __init__(self, scale: float) -> None:
        from PIL import Image, ImageDraw
        self.scale = scale
        side = round(GRID * scale)
        self.mask = Image.new("L", (side, side), 0)
        self._draw = ImageDraw.Draw(self.mask)

    def box(self, x0: float, y0: float, x1: float, y1: float, r: float = 0, cut: bool = False) -> None:
        s = self.scale
        self._draw.rounded_rectangle((x0 * s, y0 * s, x1 * s - 1, y1 * s - 1), r * s, fill=0 if cut else 255)

    def dot(self, x: float, y: float, r: float, cut: bool = False) -> None:
        s = self.scale
        self._draw.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=0 if cut else 255)

    def shape(self, *points: tuple[float, float], cut: bool = False) -> None:
        self._draw.polygon([(x * self.scale, y * self.scale) for x, y in points], fill=0 if cut else 255)

    def stroke(self, x0: float, y0: float, x1: float, y1: float, wide: float, cut: bool = False) -> None:
        s = self.scale
        self._draw.line((x0 * s, y0 * s, x1 * s, y1 * s), fill=0 if cut else 255, width=round(wide * s))
        self.dot(x0, y0, wide / 2, cut)
        self.dot(x1, y1, wide / 2, cut)


def _calendar(p: _Pen) -> None:
    p.box(3, 4.5, 21, 21.5, 2.6)
    p.box(3, 9, 21, 10.4, cut=True)
    for x in (7.6, 16.4):
        p.stroke(x, 2.6, x, 5.6, 4.0, cut=True)
        p.stroke(x, 3, x, 6, 2.1)
    for x in (6.6, 10.8, 15.0):
        for y in (12.6, 16.6):
            p.box(x, y, x + 2.5, y + 2.4, 0.4, cut=True)


def _paper(p: _Pen) -> None:
    p.box(4.5, 2, 19.5, 22, 2.2)
    p.shape((13.6, 1), (21, 1), (21, 8.4), cut=True)
    p.shape((14.6, 2.2), (14.6, 7.4), (19.5, 7.4))
    for y, end in ((11.2, 16.2), (14.6, 16.2), (18, 12.4)):
        p.stroke(8, y, end, y, 1.5, cut=True)


def _people(p: _Pen) -> None:
    p.dot(16.6, 8.6, 3.2)
    p.box(11.5, 13.2, 22.4, 24, 5)
    p.dot(8.8, 7.6, 5.2, cut=True)
    p.box(0.6, 12.2, 17.0, 26, 7, cut=True)
    p.dot(8.8, 7.6, 4)
    p.box(1.8, 13.4, 15.8, 26, 6)
    p.box(0, 20.6, 24, 24, cut=True)


def _bus(p: _Pen) -> None:
    p.box(3, 2.8, 21, 18.8, 3)
    p.box(5.2, 6.4, 18.8, 12.2, 0.8, cut=True)
    p.dot(7.2, 15.5, 1.3, cut=True)
    p.dot(16.8, 15.5, 1.3, cut=True)
    p.box(4.8, 18, 8.4, 21.6, 1)
    p.box(15.6, 18, 19.2, 21.6, 1)


def _wrench(p: _Pen) -> None:
    p.dot(16, 8, 5.9)
    p.stroke(13.2, 10.8, 5.4, 18.6, 4.6)
    p.shape((15.3, 8.7), (15.0, 4.6), (20.4, -0.8), (24.8, 3.6), (19.4, 9.0), cut=True)
    p.dot(5.6, 18.4, 0.95, cut=True)


def _keyboard(p: _Pen) -> None:
    p.box(1.6, 5, 22.4, 19, 2.4)
    for y in (8, 11.4):
        for n in range(5):
            p.box(4.4 + n * 3.3, y, 6.4 + n * 3.3, y + 1.9, 0.4, cut=True)
    p.box(7.6, 14.9, 16.4, 16.7, 0.7, cut=True)


def _game(p: _Pen) -> None:
    p.box(2.2, 6.2, 21.8, 16.6, 5.2)
    p.shape((2.4, 11), (8.8, 15.6), (6.2, 20.0), (3.2, 20.4), (1.2, 18.2))
    p.shape((21.6, 11), (15.2, 15.6), (17.8, 20.0), (20.8, 20.4), (22.8, 18.2))
    p.dot(3.9, 17.8, 2.7)
    p.dot(20.1, 17.8, 2.7)
    p.stroke(5.6, 11, 9.8, 11, 1.7, cut=True)
    p.stroke(7.7, 8.9, 7.7, 13.1, 1.7, cut=True)
    p.dot(15.2, 12.4, 1.25, cut=True)
    p.dot(17.9, 9.7, 1.25, cut=True)


def _gear(p: _Pen) -> None:
    for n in range(8):
        a = math.pi * n / 4
        tooth = ((6, -0.42), (10.4, -0.23), (10.4, 0.23), (6, 0.42))        # 半徑、角度
        p.shape(*((12 + r * math.cos(a + turn), 12 + r * math.sin(a + turn)) for r, turn in tooth))
    p.dot(12, 12, 7.7)
    p.dot(12, 12, 3.2, cut=True)


DRAWN: dict[str, Callable[[_Pen], None]] = {
    "總覽": _calendar, "診斷書": _paper, "門診動態": _people, "接駁車資訊": _bus, "小工具": _wrench, "縮寫速寫": _keyboard, "休閒模式": _game, "設定": _gear}


class PageArt:
    """畫好的圖示，照名稱、大小、顏色記著。"""

    def __init__(self, widget: tk.Misc) -> None:
        self._widget, self._kept = widget, {}      # type: tk.Misc, dict[Any, Any]

    def _photo(self, key: Any, make: Callable[[], Any]) -> Any:
        if key not in self._kept:
            from PIL import ImageTk
            self._kept[key] = ImageTk.PhotoImage(make(), master=self._widget)
        return self._kept[key]

    def icon(self, name: str, size: int, ink: str) -> Any:
        def make() -> Any:
            from PIL import Image
            pen = _Pen(size * SS / GRID)
            DRAWN[name](pen)
            picture = Image.new("RGBA", (size, size), ink)
            picture.putalpha(pen.mask.resize((size, size), Image.Resampling.LANCZOS))
            return picture
        return self._photo((name, size, ink), make)

    def mark(self, size: int) -> Any:
        """C、Y、J 和一個膚色圓點，各佔田字的一格：和 chendermatologist.com 的標誌同一套畫法（使用者指定 2026-12-29）。

        整個標誌 200 寬，一格 92，格距 108；`w` 是線的粗細，畫得小時要粗一點，字才不會斷掉。
        """
        def make() -> Any:
            from PIL import Image, ImageDraw
            big, cell, step, w = size * SS, 92, 108, 14 if size >= 48 else 18
            picture = Image.new("RGB", (big, big), MARK_INK)
            alpha = Image.new("L", (big, big), 0)
            letters, k, r = ImageDraw.Draw(alpha), big / 200, cell / 2

            def box(column: int, row: int, x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
                return (column * step + x0) * k, (row * step + y0) * k, (column * step + x1) * k, (row * step + y1) * k

            letters.arc(box(0, 0, 0, 0, cell, cell), 90, 270, fill=255, width=round(w * k))
            letters.rectangle(box(0, 0, r, 0, cell, w), fill=255)
            letters.rectangle(box(0, 0, r, cell - w, cell, cell), fill=255)
            drop = 54.0
            side = w * math.hypot(r, drop) / drop                       # 斜線沿著上緣量的粗細
            arms = ((0, 0), (side, 0), (r, drop - side * drop / r), (cell - side, 0), (cell, 0), (r, drop))
            letters.polygon([((step + x) * k, y * k) for x, y in arms], fill=255)
            letters.rectangle(box(1, 0, r - w / 2, 64, r + w / 2, cell), fill=255)
            letters.arc(box(0, 1, 0, 0, cell, cell), 0, 180, fill=255, width=round(w * k))
            letters.rectangle(box(0, 1, 40, 0, cell, w), fill=255)
            letters.rectangle(box(0, 1, cell - w, 0, cell, r), fill=255)
            spot = box(1, 1, 0, 0, cell, cell)
            letters.ellipse(spot, fill=255)
            ImageDraw.Draw(picture).rectangle(spot, fill=MARK_SKIN)
            picture.putalpha(alpha)
            return picture.resize((size, size), Image.Resampling.LANCZOS)
        return self._photo(("mark", size), make)
