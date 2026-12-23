"""部位圖：點哪裡就只列那裡的代碼。這個診斷沒有代碼的部位是淡灰色，點不到。

像面對面看病人：圖的左邊是病人的右邊。頭放大畫，因為臉上的部位最多。
"""
from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from typing import Any

from cmuh_common import ui_theme as theme

from . import sites

WIDTH, HEIGHT, _MIDDLE_X = 330, 420, 118
_FILL, _EDGE, _NONE, _NONE_EDGE = theme.PICKED.fill, "#8FB0CC", "#F3F1EF", "#E6E2DE"
_HOVER = "#B4CFE8"
#: 在 330×418 的格子裡：部位、圓角、各個角。右邊的部位照著中線翻過去就是左邊
_SHAPES: tuple[tuple[str, int, tuple[int, ...]], ...] = (
    ("neck", 3, (104, 104, 132, 104, 135, 126, 146, 131, 90, 131, 101, 126)),
    ("ear_r", 5, (68, 50, 76, 48, 80, 78, 72, 76)),
    ("face", 14, (80, 46, 156, 46, 154, 88, 136, 112, 118, 116, 100, 112, 82, 88)),
    ("forehead", 4, (84, 31, 100, 25, 118, 23, 136, 25, 152, 31, 155, 50, 81, 50)),
    ("scalp", 12, (76, 52, 74, 26, 90, 8, 118, 2, 146, 8, 162, 26, 160, 52, 154, 30, 136, 23, 118, 21, 100, 23, 82, 30)),
    ("eyelid_r", 4, (89, 62, 96, 56, 107, 57, 111, 64, 102, 68, 93, 67)),
    ("nose", 4, (115, 59, 121, 59, 127, 82, 118, 86, 109, 82)),
    ("lip", 4, (103, 96, 113, 92, 118, 94, 123, 92, 133, 96, 118, 104)),
    ("chest", 7, (87, 133, 149, 133, 151, 160, 147, 186, 89, 186, 85, 160)),
    ("shoulder_r", 10, (85, 133, 64, 138, 53, 152, 51, 166, 75, 164, 83, 154)),
    ("axilla_r", 2, (77, 166, 83, 158, 87, 180, 80, 184)),
    ("upperarm_r", 5, (51, 168, 75, 166, 73, 206, 49, 204)),
    ("elbow_r", 5, (48, 206, 73, 208, 71, 224, 45, 222)),
    ("forearm_r", 5, (45, 224, 71, 226, 60, 264, 38, 261)),
    ("wrist_r", 3, (37, 263, 59, 266, 57, 276, 35, 273)),
    ("hand_r", 6, (34, 275, 58, 278, 57, 300, 31, 298)),
    ("finger_r", 6, (31, 300, 57, 302, 51, 324, 33, 321)),
    ("abdomen", 6, (89, 188, 147, 188, 149, 210, 153, 232, 83, 232, 87, 210)),
    ("hip_r", 5, (82, 234, 98, 234, 96, 262, 77, 262)),
    ("groin", 3, (100, 234, 136, 234, 128, 248, 108, 248)),
    ("genital", 5, (108, 250, 128, 250, 124, 268, 112, 268)),
    ("thigh_r", 6, (77, 264, 97, 264, 114, 272, 110, 322, 83, 322)),
    ("knee_r", 5, (83, 324, 110, 324, 107, 342, 84, 342)),
    ("lowerleg_r", 7, (83, 344, 107, 344, 105, 362, 101, 384, 88, 384, 82, 362)),
    ("ankle_r", 3, (88, 386, 101, 386, 102, 394, 87, 394)),
    ("foot_r", 4, (86, 396, 103, 396, 104, 407, 78, 407)),
    ("toe_r", 4, (77, 409, 104, 409, 104, 418, 74, 418)),
    ("back", 9, (238, 180, 294, 180, 291, 206, 289, 226, 292, 252, 240, 252, 243, 226, 241, 206)),
    ("buttock", 9, (240, 254, 292, 254, 297, 276, 294, 290, 238, 290, 235, 276)),
)
#: 背面只為了看得出是人；不能點
_PLAIN = ((16, (250, 128, 282, 128, 284, 154, 276, 168, 256, 168, 248, 154)), (2, (258, 169, 274, 169, 276, 178, 256, 178)),
          (8, (236, 181, 225, 188, 220, 222, 212, 268, 221, 270, 233, 226, 239, 208)),
          (8, (296, 181, 307, 188, 312, 222, 320, 268, 311, 270, 299, 226, 293, 208)),
          (6, (239, 292, 265, 292, 263, 330, 257, 372, 247, 372, 239, 330)),
          (6, (267, 292, 293, 292, 293, 330, 285, 372, 275, 372, 269, 330)))


def _round(points: tuple[int, ...], radius: float, scale: float) -> list[float]:
    """把每個角修圓。"""
    corners = list(zip(points[::2], points[1::2], strict=True))
    line: list[float] = []
    for n, (x, y) in enumerate(corners):
        ends = []
        for ox, oy in (corners[n - 1], corners[(n + 1) % len(corners)]):
            far = math.hypot(ox - x, oy - y)
            part = min(radius, far / 2) / far
            ends.append((x + (ox - x) * part, y + (oy - y) * part))
        (ax, ay), (bx, by) = ends
        for step in range(6):
            t = step / 5
            line += [((1 - t) ** 2 * ax + 2 * t * (1 - t) * x + t * t * bx) * scale,
                     ((1 - t) ** 2 * ay + 2 * t * (1 - t) * y + t * t * by) * scale]
    return line


def _shapes() -> list[tuple[str, int, tuple[int, ...]]]:
    found = []
    for name, radius, points in _SHAPES:
        found.append((name, radius, points))
        if name.endswith("_r"):
            flipped = tuple(2 * _MIDDLE_X - p if n % 2 == 0 else p for n, p in enumerate(points))
            found.append((name[:-1] + "l", radius, flipped))
    return found


class BodyMap(tk.Canvas):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, picked: Callable[[str], None]) -> None:
        """`picked`：點到的部位；再點一次同一個就是取消，傳空字串。"""
        super().__init__(parent, background=theme.SURFACE, highlightthickness=0, width=fonts.px(WIDTH),
                         height=fonts.px(HEIGHT + 24))
        self._picked, self.region, self._counts, self._shown = picked, "", dict[str, int](), 0
        scale = fonts.px(1000) / 1000
        for radius, points in _PLAIN:
            self.create_polygon(_round(points, radius, scale), fill=_NONE, outline=_NONE_EDGE)
        for name, radius, points in _shapes():
            self.create_polygon(_round(points, radius, scale), width=1, tags=(name,))
            self.tag_bind(name, "<Enter>", lambda _e, n=name: self._hover(n))
            self.tag_bind(name, "<Leave>", lambda _e: self._hover(""))
            self.tag_bind(name, "<Button-1>", lambda _e, n=name: self._click(n))
        small = fonts.get(12)
        for x, y, text in ((26, 126, "病人右側"), (204, 126, "左側"), (266, 114, "背面")):
            self.create_text(x * scale, y * scale, text=text, font=small, fill=theme.MUTED)
        self._note = self.create_text(WIDTH * scale / 2, (HEIGHT + 13) * scale, font=fonts.get(13), fill=theme.INK)

    def show(self, counts: dict[str, int], region: str, highlighted: int = 0) -> None:
        """`counts`：每個部位有幾個代碼；`highlighted`：清單裡選到的那個代碼是哪些部位。"""
        self._counts, self.region, self._shown = counts, region, highlighted
        for name in sites.REGIONS:
            self._paint(name)
        self._hover("")

    def _paint(self, name: str, hover: bool = False) -> None:
        if not self._counts.get(name):
            fill, edge = _NONE, _NONE_EDGE
        elif name == self.region or not self.region and self._shown & sites.bit(name):
            fill, edge = theme.LINK, theme.LINK
        else:
            fill, edge = _HOVER if hover else _FILL, _EDGE
        self.itemconfigure(name, fill=fill, outline=edge)

    def _hover(self, name: str) -> None:
        for region in sites.REGIONS:
            self._paint(region, region == name)
        count = self._counts.get(name, 0)
        self.configure(cursor="hand2" if count else "")
        shown = name or self.region
        text = "點圖選部位" if not shown else f"{sites.label(shown)}，{self._counts.get(shown, 0)} 個代碼" if (
            self._counts.get(shown)) else f"{sites.label(shown)}沒有這個診斷的代碼"
        self.itemconfigure(self._note, text=text, fill=theme.INK if shown else theme.MUTED)

    def _click(self, name: str) -> Any:
        if self._counts.get(name):
            self._picked("" if name == self.region else name)
