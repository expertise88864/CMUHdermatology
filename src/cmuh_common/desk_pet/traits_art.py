# -*- coding: utf-8 -*-
"""十五個品種自己的樣子（使用者 2026-12-28）：頭上長的、尾巴、身體的輪廓。

`traits` 決定什麼時候畫，這裡只有圖和畫法。身體上另外長出來的（葉子、樹枝、繩子）是第 4 種部位：
衣服、環紋、花紋都不會染到它。字元和 `sprites.BASE_PAL`、品種的顏色相同。純函式。
"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sprites import _Grid

EXTRA = 4
# 頭上：左右置中；`DOWN` 是最下面一列在頭頂往下第幾列
HEAD = {
    "matcha": ("......G......",
               ".....GG......",
               ".GG..Gg...GG.",
               "GGgG.Gg.GGgGG",
               ".GGgGggGGgGG.",
               "...GGggGGG...",
               ".....gg......"),
    "mint": (".JJJ.....JJJ.",
             "JJjJJ...JJjJJ",
             "JJJjJJ.JJjJJJ",
             ".JJJjJJJjJJJ.",
             "..JJJjJjJJJ..",
             "....JJjJJ...."),
    "sesame": ("..hb...",
               ".hbbx..",
               ".bxbb..",
               ".bbbb..",
               "..bb..."),
    "cocoa": (".WWWWW......",
              ".WWWWWd.....",
              ".WWWWWd.WWWW",
              ".WWWWWd.WWWd",
              ".dddddd.WWWd",
              "CCCCCCCCdddd",
              "CcCCCCCcCCCC",
              ".CC..CC..CC."),
    "strawberry": (".......gg....",
                   "......gg.....",
                   ".G....gG...G.",
                   ".GGG.GGG.GGG.",
                   "..GGGGgGGGG..",
                   ".GGgGGgGGgGG.",
                   "GG..GG.GG..GG"),
    "redpacket": ("Y.......Y",
                  "Y..yyy..Y",
                  "YYyyyyyYY",
                  ".YYYyYYQ.",
                  "..YYYQQ.."),
    "gold": ("....y....",
             "....y....",
             "...yyy...",
             "yyyyyyyyy",
             ".yywyyyY.",
             "..yyyYY..",
             "..yYYYY..",
             ".yYY.YYY.",
             ".yY...YY."),
    "zongmite": ("g.........g",
                 "GG.......Gg",
                 "gGG.....GGg",
                 ".gGG...GGg.",
                 "..gGG.GGg..",
                 "...gGGGg..."),
    "lanternmite": ("...YYY...",
                    "..Y...Y..",
                    "..Y...Y..",
                    "..YYYYY..",
                    ".YYyYYYQ.",
                    ".YYYYYQQ."),
}
DOWN = {"matcha": 0, "mint": 1, "sesame": 0, "cocoa": 1, "strawberry": 2, "redpacket": 0, "gold": 2, "zongmite": 1, "lanternmite": 1}
# 尾巴：右下角接在尾巴尖；`OVER` 是往右多蓋過幾格（掛在背的上方）
OVER = {"heartmite": 2}
TAIL = {
    "brevis": ("bb.....",
               ".bbb...",
               ".bbbbb.",
               "..bbbbb",
               "...bbbb"),
    "matcha": ("T.T.T.T",
               "TTTTTTT",
               "TyTyTyT",
               ".TTTTT.",
               "..CCC..",
               "..TyB..",
               "..TyB..",
               "..TyB..",
               "...bbbb"),
    "mint": ("..J....",
             ".JJJ...",
             "JJjJJ..",
             ".JjJJJ.",
             ".JJjJ..",
             "..JjJJ.",
             "...Jjbb",
             "....bbb"),
    "cocoa": ("..bbbb.",
              ".bbbbbb",
              "bbb..bb",
              "bb.....",
              "bb.....",
              "bb.....",
              "bb.....",
              "bbb..bb",
              ".bbbbbb",
              "..bbbb."),
    "sunny": ("...qqq.",
              ".qqqqq.",
              "qqbbb..",
              ".qqbbb.",
              "qqqbbbb",
              "..qqbbb",
              "....bbb"),
    "gold": ("bb.....",
             ".bbb...",
             "..bbb..",
             "bb.bbb.",
             ".bbbbbb",
             "...bbbb",
             "bbbbbbb",
             "..bbbbb"),
    "lanternmite": (".YYYYY.",
                    "Y......",
                    "YY.....",
                    "RR.....",
                    "RDR....",
                    "RDR....",
                    "RDR....",
                    "R.R...."),
    "heartmite": (".KK...KK.",
                  "KKKK.KKKK",
                  "KPKKKKKKK",
                  "KPKKKKKKK",
                  ".KKKKKKK.",
                  "..KKKKK..",
                  "...KKK...",
                  "....K....",
                  "....b....",
                  "....b....",
                  "....bb...",
                  ".....bb.."),
}


def disc(g: _Grid, cx: float, cy: float, rx: float, ry: float = 0, part: int = 2, shade: float = .5) -> None:
    """一顆圓的，下面有陰影。"""
    ry = ry or rx
    for y in range(max(0, int(cy - ry) - 1), min(g.h, int(cy + ry) + 2)):
        for x in range(max(0, int(cx - rx) - 1), min(g.w, int(cx + rx) + 2)):
            dx, dy = (x + .5 - cx) / rx, (y + .5 - cy) / ry
            if dx * dx + dy * dy <= 1:
                g.set(x, y, "s" if dy > shade else "b", part)


def clear(g: _Grid, before: float) -> None:
    """身形完全不同的：先把原來的長身體拿掉。"""
    for y in range(g.h):
        for x in range(round(before)):
            if g.pt(x, y) == 2:
                g.a[y * g.w + x], g.part[y * g.w + x] = None, 0


def box(g: _Grid, left: float, top: float, right: float, bottom: float) -> None:
    """紅包袋：四四方方，上面有蓋口和一枚金色的封口。"""
    x0, x1, y0, y1 = round(left), round(right), round(top), round(bottom)
    middle, flap = (x0 + x1) / 2, min(6, (y1 - y0) // 2)
    for y in range(y0, y1):
        for x in range(x0, x1):
            fold = int(flap * (1 - abs(x + .5 - middle) / (middle - x0)))
            g.set(x, y, "s" if y >= y1 - 2 else "D" if y - y0 == fold else "b" if y - y0 < fold else "R", 2)
    for dx in range(-2, 2):
        for dy in range(-2, 2):
            if abs(dx + .5) + abs(dy + .5) < 3:
                g.set(int(middle) + dx, y0 + flap + dy, "y" if (dx, dy) in ((-1, -1), (-1, 0)) else "Q" if dy == 1 else "Y", EXTRA)


def dumpling(g: _Grid, cx: float, top: float, half: float, bottom: float) -> None:
    """粽子：圓角的三角形，粽葉斜斜包過來，中間綁棉繩。"""
    y0, y1 = round(top), round(bottom)
    knot = y0 + round((y1 - y0) * .58)
    for y in range(y0, y1):
        t = (y + .5 - y0) / (y1 - y0)
        wide = half * (.2 + .84 * t) - (1.4 if y == y1 - 1 else .8 if y == y0 else 0)
        for x in range(round(cx - wide), round(cx + wide)):
            lean = (x + .5 - cx) / half - .55 * (t - .3)
            g.set(x, y, "g" if abs(lean) < .05 else "s" if lean > 0 or y >= y1 - 2 else "b", 2)
            if y == knot:
                g.set(x, y, "T", EXTRA)
    for dy, row in enumerate(("yy.yy", "yTyTy", ".yyy.", "yT.Ty", "y...y")):
        for dx, c in enumerate(row):
            if c != ".":
                g.set(int(cx) - 2 + dx, knot - 2 + dy, c, EXTRA)


LEAF = ("..J..",
        ".JJJ.",
        "JJjJJ",
        "JJjJJ",
        "JJjJJ",
        ".JjJ.",
        ".jjJ.")


def stamp(g: _Grid, rows: tuple[str, ...], right: int, bottom: int, part: int) -> None:
    """右下角對著 `right`、`bottom`。"""
    for j, row in enumerate(reversed(rows)):
        for i, c in enumerate(reversed(row)):
            if c != ".":
                g.set(right - i, bottom - j, c, part)


def twig(g: _Grid, x: float, y: float) -> None:
    """雪人的樹枝手：往左上伸，前面分岔。"""
    for dx, dy in ((1, 1), (0, 0), (-1, -1), (-2, -2), (-3, -3), (-4, -3), (-5, -3), (-6, -4), (-3, -4), (-3, -5), (-3, -6), (-2, -7)):
        g.set(x + dx, y + dy, "n", EXTRA)


def ribbon(g: _Grid, x: int, y: int) -> None:
    """彩虹尾巴：六色緞帶往上飄。"""
    top = max(3, y - 18)
    for yy in range(top, y + 1):
        t = (y - yy) / 18
        left = x - 5 - 1.8 * math.sin(t * 5.2) + 3 * max(0, .2 - t) / .2
        for i, c in enumerate("ROYGUV"):
            if yy >= top + 2 or i not in ((2, 3), (2, 3))[yy - top]:
                g.set(max(1, math.floor(left + .5)) + i, yy, c, EXTRA)


def rays(g: _Grid, x: int, top: int) -> None:
    """早起的太陽：頭的四周一圈光芒。"""
    cx, cy = x + .5, top + 6.8
    for yy in range(1, g.h):
        for xx in range(1, g.w - 1):
            dx, dy = xx + .5 - cx, yy + .5 - cy
            far, turn = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) + 90
            near = turn - round(turn / 40) * 40
            if 6.4 < far < 11.4 and abs(turn) < 100 and abs(math.sin(math.radians(near))) * far < (11.8 - far) * .5 + .1:
                g.set(xx, yy, "q" if far < 9 else "O", EXTRA)


def fluff(g: _Grid, x: int, y: int) -> None:
    """兔子的毛球尾巴。"""
    for dx, dy, r in ((-2, -5, 3.3), (-4, -6, 1.6), (-1, -8, 1.8), (-4, -3, 1.6)):
        disc(g, x + dx, y + dy, r, part=EXTRA, shade=.45)


def bead(g: _Grid, x: int, y: int) -> None:
    """芝麻球的尾巴也是一顆小的。"""
    disc(g, x - 1.5, y - 2, 3.4, part=EXTRA)
    for dx, dy in ((-3, -3), (-1, -5), (0, -2), (-2, 0)):
        g.set(x + dx, y + dy, "x", EXTRA)


def muffs(g: _Grid, x: int, top: int) -> None:
    """雪人的耳罩。"""
    cx, cy = x + .5, top + 6.8
    for yy in range(1, round(cy)):
        for xx in range(g.w):
            if 6.5 < math.hypot(xx + .5 - cx, yy + .5 - cy) <= 7.4:
                g.set(xx, yy, "U", EXTRA)
    for side in (-6.8, 6.8):
        for yy in range(g.h):
            for xx in range(g.w):
                far = math.hypot(xx + .5 - cx - side, yy + .5 - cy + 1.5)
                if far <= 2.3 and g.get(xx, yy) != "O":              # 不蓋到紅蘿蔔鼻子
                    g.set(xx, yy, "M" if xx + .5 < cx + side + .6 and yy < cy - 1.5 else "N", EXTRA)


def _brevis(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    disc(g, x0 + 6.5, ground - 6 * sy, 6, 6 * sy)


def _mint(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    long = hx - x0
    for t, high in ((.33, 7), (.68, 9.6)):
        stamp(g, LEAF, round(x0 + long * t) + 1, round(ground - high * sy), EXTRA)


def _sesame(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    clear(g, hx - 6)
    long = hx - x0
    r = long * .36
    disc(g, x0 + long * .7, ground - 4.6 * sy, 4, 4.6 * sy)        # 脖子
    disc(g, x0 + r, ground - r * sy, r, r * sy)


def _cocoa(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    left, right, top = round(x0 + 2), round(hx - 3), round(ground - 12 * sy)
    for y in range(top, ground):
        for x in range(left + (y == ground - 1), right):
            g.set(x, y, "s" if y >= ground - 3 or x == left else "b", 2)
    for i, x in enumerate(range(left - 1, right)):               # 杯口的奶泡
        for y in range(top - (1, 2, 2, 1)[i % 4], top + (2, 1, 1, 2, 3)[i % 5]):
            g.set(x, y, "W" if y < top + 1 else "y", EXTRA)


def _strawberry(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    neck = round(hx - 4)
    clear(g, hx - 6)
    for x in range(round(x0), neck):
        t = min(1, (x + .5 - x0) / (neck - x0) * 1.25)
        r = 7.4 * sy * math.sin(t * math.pi / 2) ** .7
        for y in range(g.h):
            dy = y + .5 - (ground - r - (1 - t) * 2)
            if abs(dy) <= r:
                g.set(x, y, "s" if dy > r * .5 else "b", 2)


def _redpacket(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    box(g, x0 - 1, ground - 14 * sy, hx - 4, ground)


def _snow(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    long = hx - x0
    clear(g, hx - 6)
    disc(g, x0 + long * .12, ground - 3.7 * sy, 3.7, 3.7 * sy)
    disc(g, x0 + long * .5, ground - 5.5 * sy, 5.6, 5.5 * sy)
    twig(g, x0 + long * .4, ground - 11 * sy)


def _lantern(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    long = hx - x0
    clear(g, hx - 6)
    cx, cy, rx, ry = x0 + long * .54, ground - 7.4 * sy, long * .37, 7.4 * sy
    disc(g, cx, cy, rx, ry)
    for x in range(round(cx - rx), round(cx + rx)):              # 直的燈籠骨，越靠邊越密
        if round(math.asin(max(-1, min(1, (x + .5 - cx) / rx))) * 4) % 2:
            for y in range(g.h):
                if g.pt(x, y) == 2 and g.get(x, y) == "b":
                    g.set(x, y, "r")
    for y in range(round(cy - 3 * sy), round(cy + 4 * sy)):
        g.set(round(cx - rx) - 1, y, "Y", EXTRA)
        g.set(round(cx - rx), y, "Q", EXTRA)


def _zong(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    clear(g, hx - 6)
    dumpling(g, x0 + 9, ground - 17 * sy, 9.6, ground)


def _moon(g: _Grid, x0: float, hx: float, sy: float, ground: int) -> None:
    disc(g, x0 + 9, ground - 5.4 * sy, 5.6, 5.4 * sy)


BODY: dict[str, Callable] = {"brevis": _brevis, "mint": _mint, "sesame": _sesame, "cocoa": _cocoa, "strawberry": _strawberry, "redpacket": _redpacket,
                             "snow": _snow, "lanternmite": _lantern, "zongmite": _zong, "moonmite": _moon}
TAILS: dict[str, Callable] = {"rainbow": ribbon, "moonmite": fluff, "sesame": bead}
HEADS: dict[str, Callable] = {"sunny": rays, "snow": muffs}
FLAT = frozenset({"redpacket", "cocoa", "zongmite"})             # 背上緣不畫亮點


def trunk(g: _Grid, variety: str, cx: float, cy: float, rx: float, ry: float) -> None:
    """其他姿勢的身體（一顆橢圓）換成這個品種的形狀。"""
    if variety == "redpacket":
        box(g, cx - rx, cy - ry, cx + rx, cy + ry)
    elif variety == "zongmite":
        dumpling(g, cx, cy - ry - 3, rx + 2.4, cy + ry)
    elif variety == "snow":
        twig(g, max(8, cx - rx * .8), cy - ry * .5)
    elif variety == "mint":
        stamp(g, LEAF, round(cx - rx * .55), round(cy - ry * .45), EXTRA)


# 蛋殼上的花紋：左上角在 (14, 16)，只是一點提示，外形和臉每一顆都一樣
EGG = {
    "brevis": ("", "", "", "", "", "", "", "", "", "rrrrrrrrrrrr", "", "..rrrrrrrr"),
    "matcha": ("", "...r..r..r", "...r..r..r", "...r..r..r", "....r.r.r", "", "", "", "", "", "...r.r.r.r", "....r.r.r"),
    "mint": ("", "....r...r", "...r...r", "..r...r...r", ".....r...r", "....r...r", "", "", "", "..r...r...r", ".r...r...r", "....r...r"),
    "grape": ("", "", ".....rr", ".....rr.rr", "..rr....rr", "..rr.rr", ".....rr", "", "", "", "..rr....rr", "..rr.rr.rr", ".....rr"),
    "sesame": ("", "......x", "...x", "........x", ".....x", "..x.......x", "", "", "", ".x........x", "....x..x", "", ".....x..x"),
    "cocoa": ("...cccccc", "..cccccccc", ".cccccccccc", ".ccc.ccc.cc", "..c...c...c", "......c"),
    "strawberry": ("", ".....x..x", "", "...x..x..x", "", ".x........x", "", "", "", "..x.......x", "....x..x", "", ".....x..x"),
    "tiger": ("", "", "rrr......rrr", "", "", "rrr......rrr", "", "", "", "", "rrr......rrr"),
    "sunny": ("", ".....hh", "...h.hh.h", "....hhhh", "...h.hh.h", ".....hh", "", "", "", "", "rrrrrrrrrrrr", "rrrrrrrrrrrr", "rrrrrrrrrrrr"),
    "night": ("", ".......x", "......xxx", "...x...x", "", ".........x", "", "", "", "..x", "", ".......x"),
    "gold": ("", "......h", "......h", "....hhhhh", "......h", "......h", "", "", "", "..h.......h", ".hhh.....hhh", "..h.......h"),
    "cow": ("", "......xxx", "......xxxx", ".......xx", ".xx", ".xxx", "", "", "", "........xxx", "..x.....xxxx", "..xx.....xx"),
    "cloud": ("", "......rr", "...rrr..r", "..r......r", "..rrrrrrr", "", "", "", "", ".......rrr", ".rr...r...r", "r..r..rrrr"),
    "redpacket": ("", "", "", "x..........x", ".xx......xx", "...xx..xx", "", "", "", "", "....x..x", "", ".....xx"),
    "ghost": ("", "", "", "", "", "", "", "", "", "", ".rr..rr..rr", "r..rr..rr..r", "rrrrrrrrrrrr"),
    "snow": ("", ".......r", ".....r.r.r", "......rrr", ".....r.r.r", ".......r", "", "", "", "..r", ".rrr....r", "..r....rrr", "........r"),
    "lanternmite": ("..r..rr..r", "..r..rr..r", ".r...rr...r", ".r...rr...r", ".r...rr...r", ".r...rr...r", ".r...rr...r", "", "", ".r...rr...r", ".r...rr...r", "..r..rr..r", "..r..rr..r"),
    "heartmite": ("", "....x.x", "....xxx", ".....x", ".........", "", "", "", "", ".x.x....x.x", ".xxx....xxx", "..x......x"),
    "zongmite": ("..r......r", "...r....r", "....r..r", ".....rr", ".....rr", "....r..r", "", "", "", ".r........r", "r..........r"),
    "moonmite": ("", ".....rrrr", "....rr", "....rr", "....rr", ".....rrrr", "", "", "", "", "..r......r"),
    "snail": ("", "....rrrr", "...r....r", "...r.rr.r", "...r.r..r", "....r.rr", "", "", "", "", "rrrrrrrrrrrr"),
    "dino": ("", ".....r", "....rrr", "", ".......r", "......rrr", "", "", "", "..r......r", ".rrr....rrr"),
    "squirrel": ("", "....rrrr", "...rrrrrr", "...x.x.x.x", "....rrrr", ".....rr", "", "", "", ".rr", ".rr.....rr", "........rr"),
    "robot": ("", "..r......r", "", "..rrrrrrrr", "", "", "", "", "", "rrrrrrrrrrrr", "...r..r..r", "rrrrrrrrrrrr"),
    "whale": ("", ".....r.r", "...r..r..r", "......r", "......r", "", "", "", "", "ssssssssssss", "ssssssssssss", "ssssssssssss", "ssssssssssss"),
    "mushroom": ("", "...rr..rr", "...rr..rr", "", ".rr..rr..rr", ".rr..rr..rr", "", "", "", "....rrrr", "....rrrr"),
    "cactus": (".....x", "...x....x", "", "..x...x...x", "", "....x...x", "", "", "", ".x...x...x", "", "...x...x", ".....x"),
    "butterfly": ("", "..rr....rr", ".rrrr..rrrr", ".rrrrrrrrrr", "..rrr..rrr", "...r....r", "", "", "", "..r......r", "...r....r"),
    "icecream": ("...r.r.r", "....r.r", "...r.r.r", "....r.r", "...r.r.r", "", "", "", "", "..r.r.r.r", "...r.r.r", "..r.r.r.r", "...r.r.r"),
    "deer": ("", "...hh", "...hh..hh", ".......hh", ".hh", ".hh......hh", "", "", "", "..hh....hh", "..hh....hh", ".....hh", ".....hh"),
    "rainbow": ("", "....R..Y", "", "..G....U", ".....V...O", "", "", "", "", ".O...G...R", "", "...U...V"),
}


def shell(g: _Grid, variety: str) -> bool:
    """蛋殼的花紋；沒有自己花紋的回 False。"""
    for j, row in enumerate(EGG.get(variety, ())):
        for i, c in enumerate(row):
            if c != "." and g.pt(14 + i, 16 + j) == 1:
                g.set(14 + i, 16 + j, c)
    return variety in EGG
