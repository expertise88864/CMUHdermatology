"""接駁車頁的圖：路線圖的底圖、路線、卡片和小標籤。

Tk 的 Canvas 畫斜線和圓角會有鋸齒，所以這些先用 Pillow 畫成三倍大再縮小；文字仍由 Tk 寫，才清楚。
同樣的圖只畫一次（`Pictures`），滑鼠移動時不用重畫。
"""
from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable, Sequence
from typing import Any

SS = 3                                              # 先畫三倍大，縮小後邊緣就平滑
GROUND, ROAD = "#E8EEF3", "#FFFFFF"                 # 路線圖的底、路
CAMPUS, PATH = "#F8FAFC", "#E3EAF1"                 # 院區、院區裡的路
RUNS, OVER_TODAY = "#A9B8C6", "#C5CFD9"             # 沒選到的路線：今天還有車、今天沒有車
BLUE, DEEP = "#2B5F8C", "#234E75"
TRACK = "#D3E0EB"                                   # 停靠站那條線還沒走到的部分
_Point = tuple[float, float]


def _rgba(colour: str, alpha: int = 255) -> tuple[int, int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16), alpha


class Sheet:
    """一張透明的紙；座標用畫面上的像素，`left`、`top` 是這張紙的左上角。"""

    def __init__(self, width: float, height: float, left: float = 0, top: float = 0) -> None:
        from PIL import Image, ImageDraw
        self.size, self.left, self.top = (max(1, round(width)), max(1, round(height))), left, top
        self.image = Image.new("RGBA", (self.size[0] * SS, self.size[1] * SS), (255, 255, 255, 0))
        self.draw = ImageDraw.Draw(self.image)

    def at(self, points: Sequence[_Point]) -> list[_Point]:
        return [((x - self.left) * SS, (y - self.top) * SS) for x, y in points]

    def line(self, points: Sequence[_Point], colour: str, width: float) -> None:
        spots, r = self.at(points), width * SS / 2
        self.draw.line(spots, fill=colour, width=max(1, round(width * SS)), joint="curve")
        for x, y in (spots[0], spots[-1]):
            self.draw.ellipse((x - r, y - r, x + r, y + r), fill=colour)

    def dashes(self, points: Sequence[_Point], colour: str, width: float, dash: float, gap: float) -> None:
        """虛線。"""
        piece, left, on = [points[0]], dash, True
        for a, b in zip(points, points[1:], strict=False):
            far = max(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5, 1e-6)
            done = 0.0
            while far - done > left:
                done += left
                spot = (a[0] + (b[0] - a[0]) * done / far, a[1] + (b[1] - a[1]) * done / far)
                if on:
                    self.line([*piece, spot], colour, width)
                piece, on = [spot], not on
                left = dash if on else gap
            left -= far - done
            piece.append(b)
        if on and len(piece) > 1:
            self.line(piece, colour, width)

    def box(self, x0: float, y0: float, x1: float, y1: float, radius: float, fill: str, edge: str = "", wide: float = 1) -> None:
        (a, b), (c, d) = self.at([(x0, y0), (x1, y1)])
        self.draw.rounded_rectangle((a, b, c - 1, d - 1), radius * SS, fill=fill or None, outline=edge or None, width=max(1, round(wide * SS)))

    def ring(self, at: _Point, r: float, fill: str, edge: str = "", wide: float = 1) -> None:
        ((x, y),), r = self.at([at]), r * SS
        self.draw.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=edge or None, width=max(1, round(wide * SS)))

    def north(self, at: _Point, r: float, colour: str) -> None:
        """指北的箭頭。"""
        x, y = at
        self.draw.polygon(self.at([(x, y - r), (x + r * 0.62, y + r * 0.7), (x, y + r * 0.32), (x - r * 0.62, y + r * 0.7)]), fill=colour)

    def shade(self, x0: float, y0: float, x1: float, y1: float, radius: float, soft: float, strength: int) -> None:
        """柔和的影子；本來就是糊的，所以用原本大小模糊再放大，快很多。只算影子那一塊。"""
        from PIL import Image, ImageDraw, ImageFilter
        room = soft * 3
        left, top = max(0, int(x0 - self.left - room)), max(0, int(y0 - self.top - room))
        right, low = min(self.size[0], int(x1 - self.left + room) + 1), min(self.size[1], int(y1 - self.top + room) + 1)
        dark = Image.new("L", (right - left, low - top), 0)
        ImageDraw.Draw(dark).rounded_rectangle(
            (x0 - self.left - left, y0 - self.top - top, x1 - self.left - left, y1 - self.top - top), radius, fill=strength)
        dark = dark.filter(ImageFilter.GaussianBlur(soft)).resize((dark.width * SS, dark.height * SS), Image.Resampling.BILINEAR)
        layer = Image.new("RGBA", dark.size, _rgba(DEEP))
        layer.putalpha(dark)
        self.image.alpha_composite(layer, (left * SS, top * SS))

    def done(self, paper: str = "") -> Any:
        """縮成畫面上的大小。大張的圖給 `paper`（後面的底色）就沒有透明的地方，Tk 貼得比較快。"""
        from PIL import Image
        small = self.image.reduce(SS)
        if not paper:
            return small
        flat = Image.new("RGBA", small.size, paper)
        flat.alpha_composite(small)
        return flat.convert("RGB")


class Pictures:
    """畫過的圖留著，同樣的不再畫；只留最近的一些，改視窗大小時不會越積越多。"""

    def __init__(self, master: tk.Misc, keep: int = 60) -> None:
        self._master, self._keep, self._made = master, keep, dict[Any, Any]()

    def get(self, key: Any, make: Callable[[], Any]) -> Any:
        photo = self._made.pop(key, None)
        if photo is None:
            from PIL import ImageTk
            photo = ImageTk.PhotoImage(make(), master=self._master)
        self._made[key] = photo
        while len(self._made) > self._keep:
            self._made.pop(next(iter(self._made)))
        return photo


def card(width: int, height: int, radius: float, fill: str, edge: str = "", wide: float = 1, lift: float = 0) -> Any:
    """圓角卡片；`lift` 大於 0 時有影子，圖的四邊各多留 `lift` 的兩倍。"""
    room = lift * 2
    sheet = Sheet(width + room * 2, height + room * 2, -room, -room)
    if lift:
        sheet.shade(0, lift * 0.5, width, height + lift * 0.5, radius, lift * 0.6, 60)
    sheet.box(0, 0, width, height, radius, fill, edge, wide)
    return sheet.done()


def board(width: int, height: int, radius: float, fill: str, strip: float) -> Any:
    """倒數看板：底色，加上下面深一點的一條（寫接著的班次）。"""
    from PIL import Image, ImageChops, ImageDraw
    sheet = Sheet(width, height)
    sheet.box(0, 0, width, height, radius, fill)
    dark = Image.new("L", sheet.image.size, 0)
    ImageDraw.Draw(dark).rectangle((0, (height - strip) * SS, width * SS, height * SS), fill=34)
    layer = Image.new("RGBA", sheet.image.size, (0, 0, 0, 255))
    layer.putalpha(ImageChops.multiply(dark, sheet.image.getchannel("A")))
    sheet.image.alpha_composite(layer)
    return sheet.done("#FFFFFF")


def clock(width: int, height: int, radius: float, at: _Point, r: float, second: int) -> Any:
    """時鐘：和路線圖同一塊底色，外圈是一條路線，圓點一分鐘走一圈，就是秒針。"""
    def spot(turn: float, far: float) -> _Point:
        return at[0] + math.sin(turn * math.tau) * far, at[1] - math.cos(turn * math.tau) * far

    sheet = Sheet(width, height)
    sheet.box(0, 0, width, height, radius, GROUND)
    thick = r * 0.085
    sheet.ring(at, r + thick * 1.6, ROAD)
    sheet.ring(at, r + thick / 2, PATH)
    sheet.ring(at, r - thick / 2, ROAD)
    if second:
        sheet.line([spot(n / 240, r) for n in range(second * 4 + 1)], BLUE, thick)
    x, y = spot(second / 60, r)
    ball = thick * 1.25
    sheet.shade(x - ball, y - ball * 0.8, x + ball, y + ball * 1.2, ball, ball * 0.25, 120)
    sheet.ring((x, y), ball, "#FFFFFF", BLUE, ball * 0.36)
    return sheet.done("#FFFFFF")


def track(width: float, thick: float) -> Any:
    """停靠站那條淡色的線。"""
    sheet = Sheet(width + thick, thick, -thick / 2, -thick / 2)
    sheet.line([(0, 0), (width, 0)], TRACK, thick)
    return sheet.done()


def stop(r: float, fill: str) -> Any:
    sheet = Sheet(r * 3, r * 3, -r * 1.5, -r * 1.5)
    sheet.ring((0, 0), r, fill, BLUE, r * 0.38)
    return sheet.done()


def dot(r: float) -> Any:
    """沿著路線走的圓點：白底藍圈，有一點影子，在粗線上也看得清楚。"""
    room = r * 1.7
    sheet = Sheet(room * 2, room * 2, -room, -room)
    sheet.shade(-r, -r + r * 0.25, r, r + r * 0.25, r, r * 0.22, 130)
    sheet.ring((0, 0), r, "#FFFFFF", BLUE, r * 0.34)
    return sheet.done()
