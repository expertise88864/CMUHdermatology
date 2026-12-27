"""休閒模式每個遊戲的小圖：同一塊暖灰底，中間放那個遊戲自己的牌、棋子或盤面（`cardart` 畫的）。"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from . import cardart
from .tablegames import checkers_art

GROUND = "#EFEDEA"                                  # 和 ui_theme.HAIRLINE 同色，圖不會搶過文字
_WOOD, _WOOD_LINE = "#E3C492", "#8A6A3C"
_INK, _BLUE, _RED = "#3E3A36", "#2B5F8C", "#C0392B"


class _Picture:
    """寬 180、高 104 的畫布，座標用這個大小，實際照 `scale` 放大。"""
    W, H = 180, 104
    SS = 3

    def __init__(self, scale: float) -> None:
        from PIL import Image, ImageDraw
        self.scale, self.k = scale, scale * self.SS
        self.image = Image.new("RGBA", (round(self.W * self.k), round(self.H * self.k)), cardart._rgb(GROUND) + (255,))
        self.draw = ImageDraw.Draw(self.image)
        self._sharp: list[tuple[Any, float, float]] = []

    def at(self, *values: float) -> list[float]:
        return [v * self.k for v in values]

    def paste(self, picture: Any, x: float, y: float, angle: float = 0) -> None:
        """牌、棋子：中心放在 (x, y)；本身已經抗鋸齒，最後才貼，不再縮放一次。"""
        from PIL import Image
        if angle:
            picture = picture.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        self._sharp.append((picture, x, y))

    def size(self, value: float) -> int:
        return max(8, round(value * self.scale))

    def box(self, x: float, y: float, w: float, h: float, fill: str, line: str = "", round_: float = 0, wide: float = 1) -> None:
        self.draw.rounded_rectangle(self.at(x, y, x + w, y + h), round_ * self.k, fill=fill, outline=line or None,
                                    width=max(1, round(wide * self.k)))

    def dot(self, x: float, y: float, r: float, fill: str, line: str = "", wide: float = 1) -> None:
        self.draw.ellipse(self.at(x - r, y - r, x + r, y + r), fill=fill, outline=line or None, width=max(1, round(wide * self.k)))

    def line(self, *points: float, fill: str, wide: float = 1) -> None:
        self.draw.line(self.at(*points), fill=fill, width=max(1, round(wide * self.k)), joint="curve")

    def text(self, x: float, y: float, text: str, size: float, fill: str = _INK) -> None:
        self.draw.text((x * self.k, y * self.k), text, font=cardart._font(round(size * self.k), "segoeuib.ttf", "arialbd.ttf"),
                       fill=fill, anchor="mm")

    def finish(self) -> Any:
        from PIL import Image
        out = self.image.resize((round(self.W * self.scale), round(self.H * self.scale)), Image.Resampling.LANCZOS)
        for picture, x, y in self._sharp:
            out.alpha_composite(picture, (round(x * self.scale - picture.width / 2), round(y * self.scale - picture.height / 2)))
        return out


def _cards(p: _Picture, cards: tuple[tuple[int, int], ...], spread: float, step: float, h: float = 74) -> None:
    middle = (len(cards) - 1) / 2
    for n, (rank, suit) in enumerate(cards):
        off = n - middle
        p.paste(cardart.poker(rank, suit, p.size(h * .7), p.size(h)), 90 + off * step, 54 + abs(off) ** 2 * spread * .13, -off * spread)


def _colorcard(p: _Picture) -> None:
    for n, (colour, face) in enumerate(((0, "7"), (1, "3"), (3, "轉"))):
        p.paste(cardart.color_card(colour, face, p.size(50), p.size(72)), 90 + (n - 1) * 34, 54 + abs(n - 1) * 3, -(n - 1) * 12)


def _mahjong(p: _Picture) -> None:
    for n, tile in enumerate((31, 32, 13)):                  # 中、發、五筒
        picture = cardart.mahjong(tile, p.size(42), p.size(58))
        if picture is not None:
            p.paste(picture, 90 + (n - 1) * 44, 52)


def _minesweeper(p: _Picture) -> None:
    cells = (".1##", ".2F#", "123#")
    colours = {"1": "#1565c0", "2": "#2e7d32", "3": "#c62828"}
    for r, row in enumerate(cells):
        for c, cell in enumerate(row):
            x, y = 41 + c * 25, 15 + r * 25
            p.box(x, y, 23, 23, "#FFFFFF" if cell not in "#F" else "#B9C6CD", round_=3)
            if cell in colours:
                p.text(x + 11.5, y + 11.5, cell, 14, colours[cell])
            if cell == "F":
                p.line(x + 9, y + 5, x + 9, y + 18, fill=_INK, wide=1.8)
                p.draw.polygon(p.at(x + 9, y + 4.5, x + 18, y + 8.5, x + 9, y + 12.5), fill=_RED)


def _board(p: _Picture, step: float) -> None:
    p.box(26, 0, 128, 104, _WOOD)
    for n in range(7):
        p.line(26, 12 + n * step, 154, 12 + n * step, fill=_WOOD_LINE, wide=.8)
        p.line(30 + n * step, 0, 30 + n * step, 104, fill=_WOOD_LINE, wide=.8)


def _gomoku(p: _Picture) -> None:
    _board(p, 20)
    for c, r, black in ((1, 3, 1), (2, 2, 1), (3, 1, 1), (4, 0, 1), (2, 3, 0), (3, 2, 0), (4, 2, 0), (3, 3, 0)):
        x, y = 30 + c * 20, 12 + r * 20
        p.dot(x + .8, y + 1.4, 9, "#B8955E")
        p.dot(x, y, 9, "#262422" if black else "#FBFAF7", "" if black else "#B9B3A8", .7)
        p.dot(x - 3, y - 3.4, 2.4, "#6B6762" if black else "#FFFFFF")


def _xiangqi(p: _Picture) -> None:
    p.box(26, 0, 128, 104, _WOOD)
    for y in (20, 84):
        p.line(26, y, 154, y, fill=_WOOD_LINE, wide=.9)
    for x in (58, 122):
        p.line(x, 0, x, 104, fill=_WOOD_LINE, wide=.9)
    p.line(26, 52, 154, 52, fill=_WOOD_LINE, wide=.9)
    for name, red, x, y in (("帥", True, 122, 52), ("車", False, 58, 52)):
        p.paste(cardart.xiangqi_piece(name, red, p.size(54)), x, y)


def _checkers(p: _Picture) -> None:
    p.dot(90, 52, 78, "#D9B27C")
    for c, r, colour in ((0, 0, ""), (1, 0, "sapphire"), (2, 0, "sapphire"), (-.5, 1, "ruby"), (.5, 1, ""), (1.5, 1, "sapphire"),
                         (2.5, 1, ""), (0, 2, "ruby"), (1, 2, "ruby"), (2, 2, "")):
        x, y = 62 + c * 28, 27 + r * 25
        p.dot(x, y, 7, "#B98E55")
        if colour:
            p.paste(checkers_art.marble(colour, p.size(23)), x, y)


def _sudoku(p: _Picture) -> None:
    p.box(48, 10, 84, 84, "#FFFFFF", _INK, wide=2)
    for n in (1, 2):
        p.line(48 + n * 28, 10, 48 + n * 28, 94, fill="#B0BEC5", wide=1)
        p.line(48, 10 + n * 28, 132, 10 + n * 28, fill="#B0BEC5", wide=1)
    for c, r, digit in ((0, 0, "5"), (1, 0, "3"), (2, 1, "9"), (0, 1, "6"), (2, 2, "8"), (1, 2, "1")):
        p.text(62 + c * 28, 24 + r * 28, digit, 19, _BLUE if digit in "91" else _INK)


def _nonogram(p: _Picture) -> None:
    rows = (".#.#.", "#####", "#####", ".###.", "..#..")
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            p.box(58 + c * 15, 22 + r * 15, 14, 14, _INK if cell == "#" else "#FFFFFF", round_=1)
        p.text(46, 29 + r * 15, " ".join(str(len(run)) for run in row.split(".") if run), 9, "#8A857F")
    for c, count in enumerate((2, 4, 4, 4, 2)):
        p.text(65 + c * 15, 14, str(count), 9, "#8A857F")


def _romance(p: _Picture) -> None:
    p.box(38, 20, 104, 64, "#FFFFFF", "#D8D2CA", 4)                      # 信封，封口是一顆心
    p.line(39, 23, 90, 60, 141, 23, fill="#D8D2CA", wide=1.6)
    heart = [(90 + 1.15 * 16 * math.sin(t / 30 * math.pi) ** 3,
              56 - 1.15 * (13 * math.cos(t / 30 * math.pi) - 5 * math.cos(t / 15 * math.pi) - 2 * math.cos(t / 10 * math.pi)
                           - math.cos(t / 7.5 * math.pi))) for t in range(60)]
    p.draw.polygon([v * p.k for point in heart for v in point], fill="#C4576B")


def _deduction(p: _Picture) -> None:
    p.draw.polygon(p.at(38, 62, 96, 44, 106, 58, 106, 62), fill="#F3E3C8")       # 被咬了一口的蛋糕
    p.box(38, 62, 68, 22, "#E9CFA3")
    p.box(38, 70, 68, 5, "#C4576B")
    p.dot(80, 42, 6, _RED)
    p.dot(106, 72, 10, GROUND)
    p.line(128, 66, 146, 86, fill="#6B4A2E", wide=7)                          # 放大鏡
    p.dot(114, 50, 21, "#FFFFFF", _INK, 4)
    p.text(114, 50, "?", 24, _BLUE)


def _dinner(p: _Picture) -> None:
    from .desk_pet import catalog, nest, sprites
    from PIL import Image
    for n, (variety, ate) in enumerate((("cream", False), ("matcha", True), ("strawberry", False), ("night", False), ("cow", False), ("sunny", True))):
        x, y = 22 + n % 3 * 47, 10 + n // 3 * 44
        p.box(x, y, 42, 39, "#F3DAD1" if ate else "#FFFDF6", "#B8604E" if ate else "#CDB88F", 5, 1.5)
        mite = nest.cells(sprites.Look(catalog.ADULT, variety, "happy" if ate else "normal"))
        k = max(1, round(p.scale * 1.2))
        p.paste(mite.resize((mite.width * k, mite.height * k), Image.Resampling.NEAREST), x + 21, y + 21)


def _dice(p: _Picture) -> None:
    spots = {5: ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)), 6: ((-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1))}
    for x, face in ((60, 5), (120, 6)):
        p.box(x - 24, 30, 50, 50, "#D8D2CA", round_=9)
        p.box(x - 25, 27, 50, 50, "#FFFFFF", "#CFC9C1", 9)
        for dx, dy in spots[face]:
            p.dot(x + dx * 13, 52 + dy * 13, 4.6, _INK)


def _slots(p: _Picture) -> None:
    p.box(30, 20, 120, 64, "#5B3A66", round_=8)
    for n in range(3):
        p.box(37 + n * 36.5, 27, 33, 50, "#FFFFFF", round_=4)
        p.text(53.5 + n * 36.5, 52, "7", 34, _RED)


_DRAW: dict[str, Callable[[_Picture], None]] = {
    "bigtwo": lambda p: _cards(p, ((13, 2), (1, 0), (2, 3)), 13, 34),
    "pickred": lambda p: _cards(p, ((9, 2), (1, 1)), 10, 46),
    "sevens": lambda p: _cards(p, ((6, 3), (7, 3), (8, 3)), 0, 46, 68),
    "bridge": lambda p: _cards(p, ((1, 3), (13, 3), (12, 2), (11, 1), (10, 0)), 9, 25, 72),
    "colorcard": _colorcard, "mahjong": _mahjong, "minesweeper": _minesweeper, "gomoku": _gomoku, "xiangqi": _xiangqi,
    "checkers": _checkers, "sudoku": _sudoku, "nonogram": _nonogram, "romance": _romance, "deduction": _deduction, "dinner": _dinner,
    "dicepoker": _dice, "slots": _slots,
}


def picture(game_id: str, scale: float) -> Any:
    """這個遊戲的小圖（PIL，寬高是 180×104 乘上 `scale`）。"""
    p = _Picture(scale)
    _DRAW[game_id](p)
    return p.finish()
