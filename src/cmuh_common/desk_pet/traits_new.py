"""新品種的頭、尾巴和身形（使用者 2026-12-28）。`traits` 讀進去和原來的一起用；背上的殼、翅膀、大尾巴在 `backs`。

字元和 `traits` 相同，A E F H 是品種自己的顏色（`newcomers`）。純函式。
"""
from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from . import sprites, traits

if TYPE_CHECKING:
    from .sprites import _Grid

HEAD = {
    "snail": ("bb.....bb",
              "be.....be",
              "bb.....bb",
              ".b.....b.",
              ".b.....b.",
              ".b.....b.",
              "..b...b..",
              "..b...b.."),
    "dino": ("....A........",
             "...AAA...A...",
             "..AAEE..AAA..",
             "..AEEE.AAEE.."),
    "squirrel": ("..b........b..",
                 "..bb......bb..",
                 ".bbAb....bAbb.",
                 ".bAAb....bAAb.",
                 ".bbb......bbb."),
    "robot": ("...AA...",
              "..AAAA..",
              "..AAAA..",
              "...ss...",
              "...ss...",
              "..ssss..",
              ".ssssss."),
    "whale": ("..MM...MM..",
              ".MUUM.MUUM.",
              "MU..UMU..UM",
              "M....U....M",
              ".....U.....",
              ".....U.....",
              "....MUM....",
              "....MMM...."),
    "mushroom": ("......AAAAAA......",
                 "....AAAHAAAAAA....",
                 "..AAAAAHAAAAAAAA..",
                 ".AAHAAHHHAAAHAAAA.",
                 ".AHHHAAHAAAHHHAAAE",
                 "AAAHAAAHAAAAHAAAEE",
                 "AAAAAAAAAAAAAAEEEE",
                 ".EEEEEEEEEEEEEEEE."),
    "cactus": ("....AA.....",
               ".AA.AA.AA..",
               ".AAAEEAAA..",
               "...AEEA....",
               "..AAAAAA...",
               "..AA..AA..."),
    "butterfly": ("FF.........FF",
                  "FF.........FF",
                  ".F.........F.",
                  "..F.......F..",
                  "...F.....F...",
                  "....F...F....",
                  "....F...F...."),
    "icecream": (".......ww......",
                 "......wbbb.....",
                 ".....wbbb......",
                 "....wbbbbss....",
                 "....sssssss....",
                 "..wwbbbbbbbss..",
                 "..sssssssssss..",
                 ".wwbbbbbbbbbbs.",
                 "wbbbbbbbbbbbbbs",
                 ".sssssssssssss."),
    "deer": ("A...A.....A...A",
             "A...A.....A...A",
             "AA.AA.....AA.AA",
             ".AAA...E...AAA.",
             "..AA..EFE..AA..",
             "b..AA.EEE.AA..b",
             "bbb.A..F..A.bbb",
             ".bb.........bb."),
}
TAIL = {
    "dino": (".A.....",
             "AAAb...",
             ".bbb...",
             "..bbb..",
             "..bbbb.",
             "...bbbb",
             "....bbb"),
    "whale": ("bb..bb.",
              "bbbbbb.",
              ".bbbb..",
              "..bbb..",
              "..bbbb.",
              "...bbbb",
              "....bbb"),
    "deer": (".ww....",
             "wwww...",
             "wwwwb..",
             ".wwbbb.",
             "...bbbb"),
}


def shape(g: _Grid, variety: str, x0: float, hx: float, hy: float, r: float, ground: int) -> None:
    """平常站著的身形。"""
    if variety == "whale":                                   # 圓鼓鼓的背，一路到尾巴
        for t, up, size in ((.2, 4.6, 4.2), (.45, 6, 5.6), (.7, 6.4, 6)):
            _smooth(g, x0 + (hx - x0) * t, ground - up, size, up)
    elif variety == "icecream":                              # 餅乾杯：靠近頭的杯口寬，往尾巴收尖
        for t, up in ((.35, 4), (.6, 5.6), (.78, 7)):
            _smooth(g, x0 + (hx - x0) * t, ground - up, up, up)
    elif variety == "robot":
        _box(g, sprites._r(hx - r), sprites._r(hy - r), sprites._r(hx + r) - 1, ground - 1, 1)
        for n in range(3):                                   # 身體是一節一節的鐵箱
            left = sprites._r(x0 + (hx - r - x0) * n / 3) + (n > 0)
            _box(g, left, ground - 6 - n, sprites._r(x0 + (hx - r - x0) * (n + 1) / 3) - 1, ground - 1, 2)
            g.set(left, ground - 4, "r", 2)


def ball(g: _Grid, variety: str, cx: float, cy: float, rx: float, ry: float, part: int) -> None:
    """其他姿勢的頭和身體。"""
    if variety == "robot" and min(rx, ry) > 4:
        _box(g, sprites._r(cx - rx), sprites._r(cy - ry), sprites._r(cx + rx) - 1, sprites._r(cy + ry) - 1, part)


def _smooth(g: _Grid, cx: float, cy: float, r: float, belly: float) -> None:
    for y in range(g.h):
        for x in range(g.w):
            if (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= r * r and y <= sprites.YB and not g.pt(x, y) == 1:
                g.set(x, y, "s" if y > cy + belly * .3 else "b", 2)


def _box(g: _Grid, left: int, top: int, right: int, bottom: int, part: int) -> None:
    for y in range(max(1, top), bottom + 1):
        for x in range(left, right + 1):
            if x in (left, right) and y in (top, bottom):
                continue
            if part == 2 or not g.pt(x, y) or g.pt(x, y) == 2:
                g.set(x, y, "h" if y == top or x == left and part == 1 else "s" if y >= bottom - 1 or x == right else "b", part)


def waffle(g: _Grid) -> None:
    """霜淇淋的身體是餅乾杯：斜的格紋。衣服不動。"""
    for i, c in enumerate(g.a):
        if g.part[i] == 2 and c in ("b", "s", "r", "h"):
            x, y = i % g.w, i // g.w
            g.a[i] = "E" if (x + y) % 4 == 0 or (x - y) % 4 == 0 else "H" if c == "h" else "A"


traits.HEAD.update(HEAD)
traits.TAIL.update(TAIL)


@lru_cache(maxsize=128)
def squeezed(rows: tuple[str, ...], room: int) -> tuple[str, ...]:
    """高帽子、長觸角站起來時上面只剩 `room` 列：抽掉和下一列最像的幾列，帽頂才不會被切掉。"""
    kept = list(rows)
    while len(kept) > max(4, room):
        same = [sum(a == b for a, b in zip(kept[n], kept[n + 1], strict=False)) for n in range(1, len(kept) - 2)]
        del kept[1 + same.index(max(same))]
    return tuple(kept)
