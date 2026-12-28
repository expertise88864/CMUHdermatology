# -*- coding: utf-8 -*-
"""品種自己的樣子：耳朵、角、尾巴、身體的輪廓（使用者 2026-12-28）。若蟲開始長出來，成蟲完整。

`sprites._body` 和 `poses` 畫好身體後來這裡加，之後才描邊，看起來是長出來的。戴帽子時頭上的不畫。純函式。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import limbs, sprites, traits_art

if TYPE_CHECKING:
    from .sprites import _Grid

EXTRA = traits_art.EXTRA
# 頭上：最下面一列畫在頭頂往下第三列，左右對稱
HEAD = {
    "night": (".b.........b.",
              ".bb.......bb.",
              ".bPb.....bPb.",
              ".bPPb...bPPb.",
              ".bPPbb.bbPPb.",
              ".bbbb...bbbb."),
    "tiger": (".bbb.....bbb.",
              "bbPbb...bbPbb",
              "bPPPb...bPPPb",
              "bbPbb...bbPbb",
              ".bbb.....bbb."),
    "cow": ("....y.....y....",
            "....yy...yy....",
            ".....yy.yy.....",
            "xxx.........xxx",
            "xPPx.......xPPx",
            ".xxx.......xxx."),
    "grape": ("......nn...",
              "..GG.nn....",
              ".GGGGnGGG..",
              "GGgGGGGgGG.",
              ".GGG..GGG.."),
    **traits_art.HEAD,
}
# 尾巴：右下角接在尾巴尖
TAIL = {
    "night": (".bbb...",
              "bb.bb..",
              "bb..b..",
              "bb.....",
              ".bb....",
              ".bbb...",
              "..bb...",
              "..bbb..",
              "...bbb.",
              "....bbb"),
    "tiger": (".rrr...",
              ".rrr...",
              ".bbb...",
              ".bbb...",
              ".rrr...",
              ".bbb...",
              ".bbbb..",
              "..rrr..",
              "..bbbb.",
              "...bbbb"),
    "cow": (".xxx...",
            "xxxxx..",
            "xxxxx..",
            ".xxx...",
            "..b....",
            "..b....",
            "..bb...",
            "...bb..",
            "....bb."),
    "ghost": ("..b....",
              ".bb....",
              ".bb....",
              ".bbb...",
              "..bbb..",
              "..bbbb.",
              "...bbbb",
              "...bbbb"),
    **traits_art.TAIL,
}
FLOATS = frozenset({"ghost"})                               # 沒有腳，下襬是波浪


def _puff(g: _Grid, cx: float, cy: float, r: float, part: int = 2, rim: bool = False) -> None:
    """一團圓的。`rim`：邊緣深一圈，疊在一起時一顆一顆分得出來。"""
    for y in range(g.h):
        for x in range(g.w):
            dx, dy = x + .5 - cx, y + .5 - cy
            far = dx * dx + dy * dy
            if far <= r * r:
                edge = far > (r - 1) ** 2 and dx + dy > 0 if rim else dy > r * .5
                g.set(x, y, "s" if edge else "h" if (dx + r * .3) ** 2 + (dy + r * .35) ** 2 <= .8 else "b", part)


def grown(stage: int) -> bool:
    return stage >= 3


def _tufts(g: _Grid, cx: float, cy: float, rx: float, ry: float, part: int, size: float) -> None:
    """雲朵：上半圈鼓起來一團一團的。"""
    for dx, dy in ((-.8, -.55), (0, -.95), (.7, -.68)):
        _puff(g, sprites._r(cx + rx * dx), sprites._r(cy + ry * dy), size, part)


def hem(g: _Grid, left: int, right: int, ground: int) -> None:
    """幽靈：從身體最下面往下接到 `ground` 列，邊緣是波浪。"""
    for x in range(left, right):
        low = max((y for y in range(g.h) if g.pt(x, y)), default=None)
        if low is not None:
            end = ground + (1, 2, 2, 1, 0)[x % 5]
            for y in range(low - 1, end):
                g.set(x, y, "s" if y >= end - 1 else "b", 2)


def shape(g: _Grid, variety: str, x0: float, hx: float, hy: float, r: float, ground: int, lying: bool = False) -> None:
    """平常站著的樣子：身體的輪廓。"""
    long = hx - x0
    traits_new.shape(g, variety, x0, hx, hy, r, ground)
    if variety == "cloud":
        for t, h in ((.02, 5), (.29, 8), (.56, 10)):
            _puff(g, sprites._r(x0 + long * t), ground - h, 3.2)
        _tufts(g, hx, hy, r, r, 1, 3.2)
    elif variety == "grape":
        for t, h, size in ((.5, 9.8, 2.7), (.27, 8.2, 2.7), (.05, 6.0, 2.7), (.62, 6.4, 2.8), (.39, 5.0, 2.8), (.15, 2.7, 2.7), (.55, 2.2, 2.7)):
            _puff(g, x0 + long * t, ground - h, size, rim=True)
    elif variety in traits_art.BODY:
        traits_art.BODY[variety](g, x0, hx, (ground - hy) / r, ground)
    elif variety in FLOATS:
        hem(g, sprites._r(x0) + 2, sprites._r(hx + r * .8), ground - 2 * lying)


def ball(g: _Grid, variety: str, cx: float, cy: float, rx: float, ry: float, part: int) -> None:
    """其他姿勢的身體和頭是一顆一顆圓的：這裡加上這個品種的輪廓。"""
    traits_new.ball(g, variety, cx, cy, rx, ry, part)
    if variety == "cloud" and min(rx, ry) > 4:
        _tufts(g, cx, cy, rx, ry, part, 3.2 if part == 1 else 2.9)
    elif variety == "grape" and part == 2 and min(rx, ry) > 3:
        for dx, dy in ((0, -.7), (-.7, -.35), (.7, -.35), (0, .05), (-.65, .45), (.65, .45), (0, .75)):
            _puff(g, cx + rx * dx, cy + ry * dy, min(2.8, ry * .5), rim=True)
    elif part == 2 and min(rx, ry) > 3.8:
        traits_art.trunk(g, variety, cx, cy, rx, ry)


def head(g: _Grid, variety: str, x: int, top: int, ears: int = 0) -> None:
    """頭上長的。太高、會超出畫面的（站起來的時候）往下坐一點。"""
    rows = limbs.ears(HEAD.get(variety, ()), variety, ears)
    y = top + (1 if variety == "grape" else traits_art.DOWN.get(variety, 3))
    if variety in traits_art.HEADS:
        traits_art.HEADS[variety](g, x, top)
    elif rows and variety in traits_new.HEAD:                   # 角、觸角：抽掉幾列
        sprites._stamp(g, traits_new.squeezed(rows, y), x, y)
    elif rows:
        sprites._stamp(g, rows, x, max(y, len(rows)))


def has_head(variety: str) -> bool:
    return variety in HEAD or variety in traits_art.HEADS


def has_tail(variety: str) -> bool:
    return variety in TAIL or variety in traits_art.TAILS


def tail(g: _Grid, variety: str, x: int, y: int, how: int = 0, part: int = EXTRA) -> None:
    """`x`、`y` 是尾巴尖那一格；`how` 是擺到哪裡（`limbs`）。"""
    if variety in traits_art.TAILS:
        traits_art.TAILS[variety](g, x, y)
        return
    still = TAIL.get(variety, ())
    rows = limbs.tail(still, how)
    if rows:                                                    # 往身體那邊擺，根部留在原地
        traits_art.stamp(g, rows, x + traits_art.OVER.get(variety, 0) + max(map(len, rows)) - max(map(len, still)), y, part)


from . import traits_new  # noqa: E402 — 新品種的頭、尾巴、身形，那邊會把自己的加進 HEAD 和 TAIL
