"""旅行明信片的畫，後六個地方：鼻翼、腋下、手掌、指甲、肚臍、腳底（前四個在 `trip_art`）。純畫圖，不碰 Tk。

`tiny` 是遠遠的、很小的一隻，用在風景很大的那幾張；`mite` 和 `trip_art` 一樣是平常的大小。
"""
from __future__ import annotations

import math
from collections.abc import Callable

from . import poses
from .trip_page import DAWN, DAY, DUSK, HAIR, HAIR_DARK, HAIR_LIGHT, MILK, NIGHT, SKIN, SKIN_EDGE, SKIN_LOW, TALL, WIDE, Mite, Page

_LIT = "#fbe0c6"                                            # 皮膚照到光的那一面
_CAVE = "#6d4335"
_POND, _POND_LIT, _POND_LOW = "#9fd3d6", "#dff3f1", "#74b3ba"
_WOOD, _WOOD_LIT, _INK, _RED = "#8a5426", "#c88a4a", "#4a2f24", "#e2473f"


def _wing(p: Page, x: float = 24, y: float = 16, k: float = 1.0) -> None:
    """鼻子的下半部：中間一座山，兩邊各一個洞。"""
    p.disc(x - 12 * k, y + 1 * k, 10 * k, SKIN_EDGE, 9 * k)
    p.disc(x + 12 * k, y + 1 * k, 10 * k, SKIN_EDGE, 9 * k)
    p.disc(x, y - 3 * k, 13 * k, SKIN_EDGE, 14 * k)
    p.disc(x - 12 * k, y + 1 * k, 10 * k - 1, SKIN, 9 * k - 1)
    p.disc(x + 12 * k, y + 1 * k, 10 * k - 1, SKIN, 9 * k - 1)
    p.disc(x, y - 3 * k, 13 * k - 1, SKIN, 14 * k - 1)
    p.disc(x - 3 * k, y - 7 * k, 4 * k, _LIT, 6 * k)
    for side in (-1, 1):
        p.disc(x + side * 9 * k, y + 5 * k, 5.4 * k, SKIN_LOW, 4.4 * k)
        p.disc(x + side * 9 * k, y + 5.6 * k, 4.4 * k, _CAVE, 3.6 * k)


def _alar(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "cave":
        _wing(p, 24, 13, 1.15)
        for x in (12, 15, 33, 36):                          # 洞口的草
            p.box(x, 17, x + 1, 21, HAIR_DARK)
        for x, y, w in ((3, 27, 9), (9, 29, 7), (33, 27, 10), (38, 29, 7)):
            p.box(x, y, x + w, y + 1, "#ffffff")
            p.dot(x + w, y - 1, "#ffffff")
        mite(25, 40, mood="wow")
    elif card == "fall":
        p.box(0, 0, WIDE, 15, SKIN)
        p.box(0, 14, WIDE, 15, SKIN_EDGE)
        p.box(0, 11, WIDE, 14, SKIN_LOW)
        p.disc(13, 9, 9, _CAVE, 6)
        for x, tall in ((9, 26), (11, 27), (13, 27), (15, 26), (17, 26)):
            p.box(x, 11, x + 2, tall + 8, ("#9fd8ea", "#c9eaf0")[x // 2 % 2])
        p.box(12, 12, 13, 33, "#ffffff")
        p.disc(13, 36, 15, "#7fc4d8", 4)
        p.disc(13, 35, 9, "#c9eaf0", 2)
        p.dots(((5, 30), (22, 29), (4, 26), (23, 25), (7, 33), (20, 32)), "#ffffff")
        mite(34, 40, mood="wow", left=True)
    elif card == "tissue":
        _wing(p, 26, 33, 1.15)
        p.shape("#c4d3da", (6, 0), (47, 0), (44, 13), (38, 10), (34, 20), (27, 14), (21, 22), (15, 12), (10, 16))
        p.shape("#ffffff", (7, 0), (46, 0), (43, 11), (38, 8), (34, 18), (27, 12), (21, 20), (15, 10), (11, 14))
        for x, y, tall in ((15, 2, 7), (27, 1, 10), (38, 1, 6), (21, 6, 11), (33, 5, 10)):
            p.box(x, y, x + 1, y + tall, "#dbe6ea")
        p.box(0, 38, WIDE, TALL, SKIN_LOW)
        tiny(7, 40)
    elif card == "strip":
        p.pores((3, 12, 21, 30, 39))
        for x in (3, 12, 21, 30, 39):                       # 空下來的洞口
            p.disc(x + 1.5, 34, 2.4, SKIN_EDGE, 1.4)
            p.disc(x + 1.5, 34.2, 1.6, _CAVE, .9)
        for n in range(42):                                 # 貼紙從右邊撕起來，底下站著一排
            y = 17 - (n / 41) ** 1.7 * 14
            if n % 7 == 3:
                p.box(3 + n, y + 4, 6 + n, y + 11, SKIN_EDGE)
                p.box(3 + n, y + 4, 5 + n, y + 10, "#f2d98a")
                p.box(3 + n, y + 9, 6 + n, y + 11, "#3a2216")
            p.box(3 + n, y, 4 + n, y + 4, "#ffffff")
            p.dot(3 + n, y, "#c4d3da")
            p.dot(3 + n, y + 3, "#dbe6ea")
        tiny(12, 40)
    elif card == "powder":
        p.box(0, 0, WIDE, 34, MILK[1])
        p.shape(SKIN_EDGE, (-1, 8), (9, 8), (22, 38), (22, TALL), (-1, TALL))
        p.shape(SKIN, (-1, 9), (8, 9), (21, 38), (21, TALL), (-1, TALL))
        p.shape(SKIN_EDGE, (WIDE, 5), (40, 5), (26, 38), (26, TALL), (WIDE, TALL))
        p.shape(_LIT, (WIDE, 6), (41, 6), (27, 38), (27, TALL), (WIDE, TALL))
        p.shape("#d9b98d", (12, 18), (24, 33), (36, 18), (31, TALL), (17, TALL))
        p.shape("#f6e8cf", (13, 18), (24, 32), (35, 18), (32, 29), (24, 36), (16, 29))
        p.disc(24, 4, 8, "#d98f94", 3.6)
        p.disc(24, 3, 7, "#f9adc0", 2.8)
        p.dots(((14, 9), (19, 12), (24, 11), (29, 13), (34, 10), (22, 16), (27, 18), (17, 15), (24, 22), (30, 16)), "#e8cfa9")
        tiny(24, 38)
    elif card == "stud":
        p.dots(((5, 4), (14, 9), (22, 3), (9, 16), (3, 23), (20, 14)), "#fff3b8")
        p.disc(44, 20, 24, "#4a3b4d", 22)
        p.disc(45, 20, 23.4, "#8f7482", 21)
        p.disc(47, 14, 12, "#a88c96", 12)
        p.box(0, 31, WIDE, TALL, "#7b6672")
        p.box(0, 36, WIDE, TALL, "#5e4d5c")
        for n in range(1, 6):
            for dx, dy in ((n, 0), (-n, 0), (0, n), (0, -n)):
                p.dot(31 + dx, 14 + dy, "#ffffff" if n < 4 else "#bfe3ff")
        p.shape("#8cc4dc", (31, 11), (34, 14), (31, 17), (28, 14))
        p.shape("#ffffff", (31, 12), (32, 13), (31, 14), (30, 13))
        mite(17, 40, pose=poses.LOAF, mood="happy")
    elif card == "laugh":
        for side, x in ((-1, 0), (1, 48)):
            p.disc(x, 24, 18, SKIN_EDGE, 22)
            p.disc(x, 24, 17, SKIN, 21)
            p.disc(x - side * 3, 19, 6, "#f6b3a4", 4)
        for side in (-1, 1):                                # 笑起來的紋
            p.curve(SKIN_EDGE, [(24 + side * (13 - (n - 7) ** 2 * .07), 2 + n) for n in range(14)])
        p.box(0, 37, WIDE, TALL, SKIN_LOW)
        for x in (15, 24, 33):
            p.curve("#f58e2a", [(x + dx, 6 + abs(dx)) for dx in (-2, -1, 0, 1, 2)])
        mite(24, 40, mood="happy")
    elif card == "smell":
        _wing(p, 12, 11, .95)
        p.disc(37, 31, 10, "#3d6aa8", 7)
        p.box(26, 24, WIDE, 29, "#eef8f6")
        p.disc(37, 29, 10, "#6fa3dc", 2.6)
        p.disc(37, 26, 9, "#ffffff", 4.6)
        p.dots(((32, 25), (37, 23), (41, 26), (35, 27), (44, 27)), "#dbe6ea")
        p.disc(37, 24.5, 1.8, _RED)
        p.box(32, 37, 42, 39, "#3d5a80")
        for k in range(3):                                  # 香味一路飄進山洞
            p.curve(("#f5b86b", "#f58e2a", "#fbd3a6")[k], [(34 - n, 15 + k * 2 + math.sin(n * .5 + k) * 1.6) for n in range(9 + k)])
        mite(12, 41, mood="chomp")
    else:                                                   # 做雲的工廠
        p.box(0, 31, WIDE, TALL, "#f4f1ea")
        p.box(0, 37, WIDE, TALL, "#e2dcd0")
        _wing(p, 2, 15, .95)
        p.cloud(20, 20, .45, low="#a9c6d3")
        for x, y, rx, ry in ((31, 10.4, 10, 4.4), (39, 9, 5.4, 5.4)):       # 最前面那朵：像一隻蟎
            p.disc(x, y, rx, "#a9c6d3", ry)
        for x, y, rx, ry in ((31, 10, 9, 3.6), (39, 8.6, 4.5, 4.5)):
            p.disc(x, y, rx, "#ffffff", ry)
        p.dots(((38, 8), (41, 8)), "#7894a1")
        p.dots(((25, 15), (29, 15), (33, 15), (37, 15)), "#ffffff")
        p.dots(((16, 5), (45, 18), (26, 22), (22, 27), (46, 27), (12, 3)), "#ffffff")
        mite(33, 40, pose=poses.LOAF, mood="happy")


def _curl(p: Page, x: int, top: int, bottom: int, wave: float = 2.2, colour: str = HAIR, light: str = HAIR_LIGHT) -> None:
    """捲捲的毛，從天花板垂下來。"""
    for y in range(top, bottom):
        shift = math.sin((y - top) * .55 + x) * wave * (y - top) / max(1, bottom - top)
        p.box(x + shift, y, x + shift + 2, y + 1, colour)
        p.dot(x + shift, y, light)


def _roof(p: Page, low: int = 8) -> None:
    """手臂放下來的樣子：頭上一整片。"""
    p.disc(24, -14, 44, SKIN_EDGE, 14 + low)
    p.disc(24, -15, 44, SKIN, 14 + low)
    p.disc(24, -17, 40, _LIT, 11 + low)


def _armpit(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "steam":
        _roof(p)
        for x in (6, 14, 34, 42):
            _curl(p, x, 5, 15)
        p.disc(24, 36, 22, "#8b7a6d", 6)
        p.disc(24, 36, 20, _POND, 5)
        for x, y, r in ((3, 34, 4), (9, 39, 3.4), (45, 34, 4), (40, 39, 3.6)):
            p.disc(x, y, r, "#6f6258", r * .7)
            p.disc(x - .4, y - .6, r - 1, "#a89a8c", r * .7 - 1)
        mite(24, 40, mood="happy", sink=8)
        p.box(9, 36, 39, 37, _POND_LIT)
        p.box(11, 38, 36, 40, _POND_LOW)
        p.box(20, 38, 30, 39, _POND)
        p.steam(((11, 27), (18, 21), (36, 27), (42, 22), (30, 18)))
        p.box(26, 21, 32, 23, "#ffffff")                    # 頭上一條毛巾
        p.box(26, 22, 32, 23, "#f9adc0")
    elif card == "jungle":
        p.box(0, 0, WIDE, 31, "#cfe3d3")
        p.box(0, 0, WIDE, 12, "#b4d2bd")
        for x in (7, 19, 31, 42):
            _curl(p, x, 0, 27, 3, "#9aa88f", "#b5c1a9")
        _roof(p, 2)
        for x in (2, 13, 36, 45):
            _curl(p, x, 2, 33, 2.6)
            for y in range(9, 30, 6):         # 黃黃的苔包住樹幹
                shift = math.sin((y - 2) * .55 + x) * 2.6 * (y - 2) / 31
                p.disc(x + shift + 1, y, 2.2, "#c99a35", 1.8)
                p.disc(x + shift + .8, y - .3, 1.4, "#f6d98a", 1.1)
        p.dots(((9, 14), (9, 15), (23, 9), (23, 10), (29, 17), (29, 18), (41, 24), (41, 25), (19, 22), (19, 23)), "#6fb7cf")
        mite(24, 40, mood="wow")
    elif card == "roll":
        p.dots(((4, 4), (10, 9), (3, 15), (14, 3)), "#8cc4dc")
        p.box(20, 0, 46, 9, "#4f86d9")
        p.box(20, 8, 46, 10, "#3a68ad")
        p.box(23, 2, 26, 7, "#9cc0f0")
        p.disc(33, 18, 13, "#9fb4bf")
        p.disc(33, 18, 12, "#eef3f5")
        p.disc(29, 13, 4, "#ffffff")
        p.disc(37, 24, 6, "#d5e0e5", 4)
        p.box(20, 32, WIDE, 34, "#c9eaf0")
        p.box(24, 35, WIDE, 36, "#dff3f7")
        for x, y in ((18, 26), (16, 21), (19, 14)):
            p.box(x - 3, y, x, y + 1, "#ffffff")
        mite(14, 40, mood="wow", left=True)
    elif card == "thermo":
        _roof(p, 6)
        for n in range(34):                                 # 斜斜的玻璃棒
            x, y = 12 + n * .72, 2 + n
            p.box(x - 1, y, x + 6, y + 1, "#8ba2ad")
            p.box(x, y, x + 5, y + 1, "#eaf6fa")
            p.box(x + 2, y, x + 3, y + 1, _RED if n > 10 else "#c4d3da")
            if n % 4 == 0 and n < 26:
                p.box(x + 3, y, x + 5, y + 1, "#5f6b78")
        p.disc(38, 36, 4.4, "#8ba2ad")
        p.disc(38, 36, 3.4, _RED)
        p.dot(37, 35, "#ffb3a8")
        mite(16, 41, mood="happy")
    elif card == "razor":
        for x in range(1, 17, 3):
            p.box(x, 26 + x % 2, x + 1, 32, HAIR)
        p.shape("#3a68ad", (36, 13), (WIDE, 0), (WIDE, 9), (40, 19))
        p.shape("#4f86d9", (36, 12), (46, 0), (WIDE, 0), (WIDE, 4), (39, 15))
        p.box(23, 16, 45, 30, "#33475f")
        p.box(24, 17, 44, 19, "#7fd0c4")
        for y in (20, 22, 24, 26, 28):
            p.box(24, y, 44, y + 1, "#dfe7ee")
        for x in (24, 30, 37, 43):
            p.box(x, 31, x + 1, 32, HAIR_LIGHT)
        for x, y in ((12, 14), (17, 9), (5, 12), (10, 6), (19, 17), (3, 19)):
            p.curve(HAIR, [(x, y), (x + 1, y - 1), (x + 2, y - 1), (x + 3, y)])
        mite(13, 41, mood="wow", left=True)
    elif card == "laser":
        p.box(0, 0, WIDE, 31, "#f3dfe0")
        for x, burnt in ((3, 0), (9, 1), (17, 1), (25, 0), (33, 0), (42, 0)):
            p.hair(x, 27 if burnt else 14, 2)
        p.box(5, 0, 22, 8, "#5f6b78")
        p.box(6, 0, 21, 7, "#eaf0f3")
        p.box(8, 7, 19, 10, "#3d5a80")
        for y in range(10, 32):
            half = 3 + (y - 10) * .12
            p.box(13.5 - half, y, 13.5 + half, y + 1, ("#ff9aa8", "#ffc2ca")[y % 2])
            p.box(13, y, 14, y + 1, "#ffffff")
        p.steam(((7, 24), (20, 24)), "#b9a7a8")
        p.dots(((4, 30), (22, 13), (3, 12), (24, 9), (22, 28)), "#ffb84d")
        mite(34, 41, acc="shades", left=True)
    elif card == "taxi":
        p.dots(((5, 3), (28, 5), (40, 3), (35, 11)), "#fff3b8")
        for x, top, wide in ((14, 14, 7), (22, 9, 6), (29, 16, 8), (38, 11, 9)):
            p.box(x, top, x + wide, 31, "#2b3458")
            for yy in range(top + 2, 29, 4):
                for xx in range(x + 1, x + wide - 1, 3):
                    p.dot(xx, yy, "#ffe08a" if (xx + yy) % 3 else "#4b5a8a")
        p.box(0, 31, WIDE, TALL, "#454a63")
        p.box(0, 31, WIDE, 32, "#6a7090")
        p.box(16, 28, 34, 34, "#f6c445")                    # 計程車
        p.box(20, 24, 30, 28, "#f6c445")
        p.box(21, 25, 25, 28, "#bfe3f2")
        p.box(26, 25, 29, 28, "#bfe3f2")
        p.box(23, 22, 27, 24, "#ffffff")
        p.box(16, 33, 34, 34, "#c99a35")
        for x in (20, 30):
            p.disc(x, 34.5, 2.2, "#22202c")
        p.dot(33, 30, "#ffffff")
        p.shape(SKIN_EDGE, (-1, 0), (10, 0), (8, 14), (13, 30), (10, 41), (-1, 41))      # 舉起來的手臂
        p.shape(SKIN, (-1, 0), (9, 0), (7, 14), (12, 30), (9, 41), (-1, 41))
        for x, y in ((3, 18), (6, 21), (3, 25), (7, 27)):
            p.curve(HAIR, [(x, y), (x + 1, y + 1), (x + 1, y + 2), (x + 2, y + 3)])
        for x, y in ((12, 8), (16, 5), (11, 12)):
            p.box(x, y, x + 6, y + 1, "#8fa0c8")
        tiny(7, 17)
    elif card == "wool":
        p.box(0, 0, WIDE, 19, "#a82e2a")
        for y in range(0, 18, 3):                           # 一針一針的毛線
            for x in range(0, WIDE, 4):
                colour = "#fff3dc" if y in (6, 9) and (x // 4 + y // 3) % 2 else "#d9443d"
                p.dots(((x, y), (x + 1, y + 1), (x + 2, y + 1), (x + 3, y), (x, y + 1), (x + 3, y + 1)), colour)
        for x in range(0, WIDE, 6):
            p.box(x, 18, x + 4, 21, "#d9443d")
            p.box(x, 20, x + 4, 21, "#a82e2a")
        p.curve("#d9443d", [(38 + math.sin(n * .7) * 1.5, 21 + n) for n in range(9)])
        p.disc(39, 34, 4.4, "#a82e2a")
        p.disc(39, 33.6, 3.6, "#d9443d")
        p.curve("#a82e2a", [(37 + n, 32 + (n % 3)) for n in range(5)])
        p.curve("#f08a7f", [(36 + n, 35 - (n % 3)) for n in range(5)])
        mite(19, 40, acc="scarf", mood="happy")
    else:                                                   # 珊瑚紅的晚上
        p.box(0, 0, WIDE, TALL, "#231a3d")
        p.box(0, 10, WIDE, 31, "#2f2352")
        p.box(12, 0, 36, 6, "#0f0d1c")
        p.box(14, 5, 34, 7, "#b79cff")
        for y in range(7, 33):
            half = 10 + (y - 7) * .55
            for x in range(WIDE):
                if abs(x - 24) < half and (x + y) % 2 == 0:
                    p.dot(x, y, "#4b3a86")
        p.box(0, 31, WIDE, TALL, "#4a2b52")
        for x, y, r in ((7, 34, 7), (24, 37, 11), (41, 34, 8), (14, 40, 6), (36, 40, 7)):
            p.disc(x, y, r, "#c2405a", r * .4)
            p.disc(x, y, r - 1.6, "#ff6f61", r * .4 - .8)
        p.dots(((3, 33), (24, 36), (30, 38), (43, 33), (12, 39)), "#ffd0bd")
        for x in (1, 10, 40, 46):
            _curl(p, x, 12, 32, 2, "#171028", "#4b3a86")
        mite(24, 39, mood="wow")


def _hand(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "desert":
        p.disc(38, 9, 5, "#fff3b8")
        p.disc(38, 9, 3.8, "#ffffff")
        p.dunes()
        p.board(3, 14, 22, 24, 35)
        p.disc(8, 19, 2.4, SKIN_EDGE)                       # 毛囊，畫了一條槓
        p.disc(8, 19, 1.4, "#fff3dc")
        p.box(8, 15, 9, 18, HAIR)
        p.curve(_RED, [(5 + n, 22 - n) for n in range(7)])
        p.box(13, 17, 20, 18, "#8a7460")
        p.box(13, 20, 18, 21, "#8a7460")
        mite(32, 40)
    elif card == "rivers":
        p.box(0, 0, WIDE, TALL, SKIN)
        for x, y, w in ((3, 4, 6), (39, 31, 7), (20, 2, 8), (3, 33, 7), (30, 38, 6), (41, 14, 5), (24, 33, 5)):
            p.box(x, y, x + w, y + 1, "#ecbf98")
        for points in ([(n, 12 - ((n - 6) / 41) ** 2 * 10) for n in range(6, 48)], [(n, 15 + (n / 42) ** 1.6 * 13) for n in range(5, 42)],
                       [(6 + math.sin(n / 26 * 2.6) * 17, 16 + n) for n in range(2, 27)]):
            p.curve(SKIN_EDGE, points, 4, 4)
            p.curve("#a96b49", [(x + 1, y + 1) for x, y in points], 2, 2)
            p.curve(_LIT, [(x, y + 4) for x, y in points], 4, 1)
        p.dots([(38 - n * 2, 17 - (n % 3)) for n in range(9)], _RED)     # 走過的路，繞來繞去
        p.dots(((20, 13), (22, 11), (25, 12), (24, 14)), _RED)
        tiny(41, 19)
    elif card == "stage":
        p.box(0, 0, WIDE, 31, "#3a2a4a")
        for x, lean in ((8, 10), (38, -8)):                 # 舞台燈
            for y in range(0, 33):
                half = 1.5 + y * .3
                for xx in range(int(x + lean * y / 33 - half), int(x + lean * y / 33 + half)):
                    if (xx + y) % 2:
                        p.dot(xx, y, "#f5d98f")
        p.box(4, 0, 12, 3, "#1d1730")
        p.box(34, 0, 42, 3, "#1d1730")
        p.dunes()
        for x, y in ((5, 33), (15, 31), (34, 32), (43, 34), (39, 39), (9, 39)):
            p.disc(x, y, 2.6, "#5fa8c6")
            p.disc(x, y - .3, 1.8, "#a8dcec")
            p.dot(x - 1, y - 1, "#ffffff")
        p.box(21, 12, 27, 18, "#8b98a6")                    # 麥克風
        p.box(22, 11, 26, 19, "#8b98a6")
        p.dots(((22, 13), (24, 13), (23, 15), (25, 15), (22, 17), (24, 17)), "#dfe7ee")
        p.box(23, 19, 25, 31, "#4b4a5c")
        mite(24, 41, mood="wow")
    elif card == "rinse":
        p.dunes()
        p.box(28, 0, WIDE, 5, "#8b98a6")
        p.box(28, 0, WIDE, 1, "#dfe7ee")
        p.box(27, 3, 34, 9, "#8b98a6")
        p.box(28, 3, 29, 9, "#dfe7ee")
        for y in range(9, 34):
            p.box(28, y, 33, y + 1, "#a8dcec" if y % 4 else "#ffffff")
        for x, y, r in ((8, 8, 4), (17, 14, 3), (5, 20, 3), (41, 14, 3.4), (22, 5, 2.6), (43, 24, 2.6), (13, 25, 2.4)):
            p.disc(x, y, r, "#a9cfe0")
            p.disc(x, y, r - .9, "#eef9fc")
            p.dot(x - 1, y - 1, "#ffffff")
        for x in range(0, WIDE, 5):
            p.disc(x + 2, 37 + x % 3, 3.4, "#d3e6ed")
            p.disc(x + 2, 36.6 + x % 3, 2.8, "#ffffff")
        mite(20, 39, mood="happy")
    elif card == "glove":
        p.box(0, 0, WIDE, 31, "#5b95d6")
        for x in range(-4, WIDE, 11):                       # 繃緊的皺褶
            p.curve("#87b7ea", [(x + n * .5, n) for n in range(28)], 2)
            p.curve("#447bbd", [(x + 5 + n * .4, n) for n in range(4, 30)])
        for x in (4, 15, 26, 37):
            p.disc(x + 4, 0, 5.4, "#447bbd", 9)
            p.disc(x + 4, -1, 4.6, "#6fa6e2", 9)
        p.dunes()
        p.dots(((8, 27), (8, 28), (40, 25), (40, 26), (21, 24), (21, 25)), "#cfe8ff")
        mite(24, 40, pose=poses.LOAF, mood="sleep")
        p.dots(((35, 24), (35, 25), (37, 22), (37, 23)), "#cfe8ff")
    elif card == "cream":
        p.dunes()
        p.shape("#c4527a", (26, 0), (47, 0), (42, 12), (33, 12))
        p.shape("#f9adc0", (28, 0), (45, 0), (41, 11), (34, 11))
        p.box(31, 3, 42, 6, "#ffffff")
        p.box(34, 12, 41, 15, "#ffffff")
        p.box(34, 14, 41, 15, "#d3dce3")
        for n, y in enumerate(range(15, 30)):
            x = 37 + math.sin(n * .8) * 1.4
            p.box(x - 2, y, x + 2, y + 1, "#ffffff")
            p.dot(x + 1, y, "#e6e0d6")
        for y, wide in ((36, 11), (33, 8), (30, 5)):
            p.disc(37, y, wide, "#d9d2c6", 2.8)
            p.disc(37, y - .6, wide - .8, "#ffffff", 2.4)
        mite(16, 41, mood="happy")
    elif card == "callus":
        p.disc(26, 38, 23, SKIN_EDGE, 20)
        p.disc(26, 38.8, 22, "#e9c08d", 19)
        for r in (17, 12, 7):
            p.curve("#d3a26c", [(26 + math.cos(a / 20) * r, 40 - math.sin(a / 20) * r * .85) for a in range(8, 55)])
        for n in range(24):                                 # 山頂靠著一枝筆
            x, y = 33 + n * .62, 18 - n
            p.box(x, y, x + 5, y + 1, "#3d5a99")
            p.dot(x + 1, y, "#8fb0ea")
        p.shape("#d9b77a", (33, 19), (38, 19), (32, 24))
        p.dots(((32, 24), (31, 24)), "#2a2430")
        for x, y, colour in ((12, 24, _RED), (22, 19, "#4f86d9"), (29, 27, "#5cae5a"), (18, 31, "#f6c445")):
            p.box(x, y, x + 6, y + 5, _INK)
            p.box(x + 1, y, x + 5, y + 4, "#fff3dc")
            p.shape(colour, (x - 1, y), (x + 6, y), (x + 3, y - 3))
            p.box(x + 2, y + 2, x + 4, y + 4, _WOOD)
        p.box(0, 39, WIDE, TALL, SKIN_LOW)
        tiny(8, 40)
    elif card == "shake":
        p.box(0, 0, WIDE, TALL, "#fdeccb")
        for x, y, r in ((7, 9, 7), (19, 11, 7.4), (31, 11, 7.4), (42, 9, 7)):       # 對面那隻手的四根手指
            p.disc(x, y, r, "#a8714f", r)
            p.disc(x, y - .6, r - 1, "#d9a37c", r - 1)
            p.disc(x - 1, y + 1, r - 4, "#e6b793", r - 4)
        p.box(0, 0, WIDE, 8, "#d9a37c")
        for x in (13, 25, 37):
            p.box(x, 2, x + 1, 10, "#a8714f")
        p.box(0, 32, WIDE, TALL, SKIN)
        p.box(0, 32, WIDE, 33, SKIN_EDGE)
        p.box(0, 38, WIDE, TALL, SKIN_LOW)
        heart = ((-1, 0), (1, 0), (-2, 1), (-1, 1), (0, 1), (1, 1), (2, 1), (-1, 2), (0, 2), (1, 2), (0, 3))
        p.dots([(x + dx, y + dy) for x, y in ((6, 23), (43, 25)) for dx, dy in heart], "#e8577e")
        mite(24, 40, mood="happy")
    else:                                                   # 海市蜃樓
        p.disc(8, 8, 4.4, "#fff3b8")
        p.dunes(29)
        for y in range(3, 31):                              # 一棵樹，連毛囊都有；熱氣讓它一條一條錯開
            shift, lean = (0, 0, 1, 1)[y // 2 % 4], ((31 - y) / 28) ** 1.7 * 7
            p.box(33 + shift + lean, y, 37 + shift + lean, y + 1, "#9c7f74" if y % 4 < 2 else "#b49a90")
            p.dot(33 + shift + lean, y, "#d2bfb5")
        for y, half in ((25, 4), (26, 5), (27, 6), (28, 6), (29, 5)):
            p.box(35 - half + y % 2, y, 35 + half + y % 2, y + 1, "#dba98c" if y % 2 else "#edc8ae")
        for y in (30, 32, 34):
            p.box(25 + y % 4, y, 45 - y % 4, y + 1, "#d8eff5")
        mite(14, 41, pose=poses.STAND, mood="wow")


def _nail(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "cliff":
        p.box(0, 31, WIDE, TALL, DAY[2])
        p.nailplate(33, 19)
        for y, x in ((26, 13), (31, 17), (36, 11)):
            p.box(x - 9, y, x, y + 1, SKIN_LOW)
        p.cloud(41, 31, .75)
        p.cloud(28, 39, .7)
        for x, y in ((38, 8), (43, 12), (10, 6)):           # 遠遠的鳥
            p.dots(((x - 2, y - 1), (x - 1, y), (x, y + 1), (x + 1, y), (x + 2, y - 1)), "#6f8a99")
        tiny(26, 19)
    elif card == "lunula":
        p.dots(((6, 4), (16, 9), (30, 5), (41, 10), (37, 17), (9, 15)), "#fff3b8")
        p.box(0, 28, WIDE, TALL, "#e59f9f")
        p.disc(24, 29, 17, "#fff3e4", 12)
        p.box(0, 29, WIDE, TALL, "#f0b3ae")
        p.box(0, 28, WIDE, 29, "#c97f80")
        p.box(8, 31, 40, 32, "#f9d2cc")
        p.box(13, 34, 35, 35, "#f9d2cc")
        mite(24, 40, pose=poses.LOAF, mood="happy")
    elif card == "polish":
        p.nailplate(46, 30, 12)
        p.box(0, 30, 27, 38, "#d13a3f")
        p.box(0, 30, 27, 32, "#f0787a")
        p.box(25, 31, 30, 36, "#d13a3f")
        p.box(27, 0, 35, 9, "#2a2430")
        p.box(28, 0, 29, 9, "#6b6478")
        p.box(29, 9, 33, 17, "#8b98a6")
        for y in range(17, 31):
            half = 3 + (y - 17) * .22
            p.box(31 - half, y, 31 + half, y + 1, "#d13a3f" if y > 22 else "#5a4038")
            p.dot(31 - half + 1, y, "#f0787a" if y > 22 else "#8a6b5f")
        mite(12, 31, mood="wow", left=True)
        p.dots(((40, 33), (40, 34), (42, 37)), "#d13a3f")
    elif card == "clip":
        p.nailplate(28, 25)
        p.shape("#5f6b78", (31, 5), (WIDE, 2), (WIDE, 20), (40, 20), (31, 25))
        p.shape("#b9c6cf", (32, 6), (WIDE, 3), (WIDE, 15), (39, 17), (32, 22))
        p.shape("#dfe7ee", (33, 7), (WIDE, 4), (WIDE, 6), (34, 10))
        p.shape("#5f6b78", (31, 32), (40, 35), (WIDE, 34), (WIDE, TALL), (31, TALL))
        p.shape("#b9c6cf", (32, 34), (40, 37), (WIDE, 36), (WIDE, TALL), (32, TALL))
        for n in range(11):                                 # 飛走的那一塊
            p.box(13 + n, 7 + (n - 5) ** 2 * .2, 14 + n, 10 + (n - 5) ** 2 * .16, "#fdf3ea")
            p.dot(13 + n, 7 + (n - 5) ** 2 * .2, "#b88f8a")
        for x, y in ((9, 16), (11, 19), (26, 15), (28, 18)):
            p.box(x, y, x + 2, y + 1, "#ffffff")
        tiny(10, 25)
    elif card == "cloudy":
        p.box(0, 15, WIDE, TALL, "#f3b3ad")
        p.box(0, 15, WIDE, 16, "#ffe9e4")
        p.box(0, 16, WIDE, 18, "#fbd3cc")
        for x in range(3, WIDE, 7):
            p.box(x, 18, x + 1, TALL, "#efa8a2")
        p.box(0, 38, WIDE, TALL, "#e59f9f")
        for x, y, r in ((17, 31, 5), (24, 28, 6.6), (32, 31, 5)):
            p.disc(x, y, r + 1, "#f9d9d3", r * .66 + 1)
            p.disc(x, y, r, "#fffaf5", r * .66)
        p.dots(((22, 28), (27, 28)), "#c97f80")
        p.curve("#c97f80", [(23, 30), (24, 31), (25, 31), (26, 30)])
        p.cloud(38, 6, .7)
        tiny(17, 15)
        p.dots(((23, 19), (24, 21)), "#fffaf5")
    elif card == "typing":
        p.box(0, 24, WIDE, TALL, "#4b5563")
        p.box(0, 24, WIDE, 25, "#6b7686")
        for row, y in enumerate((27, 35)):
            for n in range(6):
                x = n * 9 - row * 4
                down = 1 if (row, n) == (0, 4) else 0
                p.box(x, y + down, x + 8, y + 7, "#2b3340")
                p.box(x, y + down, x + 8, y + 5 + down, "#eef2f5")
                p.box(x + 2, y + 1 + down, x + 5, y + 3 + down, "#8b98a6")
        p.shape(SKIN_EDGE, (31, 0), (47, 0), (45, 19), (41, 25), (36, 25), (32, 19))
        p.shape(SKIN, (32, 0), (46, 0), (44, 18), (41, 24), (37, 24), (33, 18))
        p.shape("#f7b9b4", (34, 8), (43, 8), (42, 19), (40, 23), (37, 23), (35, 19))
        p.box(36, 21, 42, 24, "#fdf3ea")
        p.box(36, 10, 37, 17, "#ffe3df")
        for x, y in ((28, 20), (27, 24), (47, 22)):
            p.box(x - 3, y, x, y + 1, "#f58e2a")
        mite(15, 28, pose=poses.STAND, mood="happy")
    elif card == "splinter":
        p.box(0, 0, WIDE, 31, DAY[1])
        p.box(30, 25, WIDE, 34, "#f7b9b4")
        p.box(30, 25, WIDE, 26, "#ffe3df")
        p.box(29, 25, 30, 34, SKIN_EDGE)
        p.shape(SKIN_EDGE, (28, 34), (30, 27), (9, 8), (5, 9), (22, 33))         # 翹起來的一條
        p.shape(SKIN, (27, 33), (29, 28), (10, 10), (7, 10), (23, 32))
        p.curve(_LIT, [(10 + n, 11 + n * .95) for n in range(17)], 2)
        p.box(21, 32, 30, 34, "#e08a82")
        p.board(34, 8, 47, 17, 26)
        p.curve(_RED, [(37 + n, 10 + n * .7) for n in range(8)])
        p.curve(_RED, [(44 - n, 10 + n * .7) for n in range(8)])
        for x, y in ((3, 15), (6, 18)):
            p.box(x, y, x + 1, y + 3, "#f58e2a")
        tiny(9, 38)
    elif card == "ruler":
        p.nailplate(46, 24, 6)
        p.box(25, 24, 26, 30, _RED)
        p.box(29, 24, 30, 30, "#b88f8a")
        p.box(20, 31, 47, 38, "#c99a35")                    # 尺
        p.box(21, 32, 46, 37, "#f6d98a")
        for n in range(12):
            p.box(23 + n * 2, 32, 24 + n * 2, 35 if n % 3 == 1 else 34, _WOOD)
        p.box(25, 12, 26, 24, _WOOD)                        # 插一枝小旗
        p.shape(_RED, (26, 12), (33, 15), (26, 18))
        p.disc(41, 8, 4, "#fff3b8")
        tiny(15, 24)
    else:                                                   # 懸崖上的星空
        p.box(0, 0, WIDE, TALL, "#1c1238")
        p.disc(24, 6, 30, "#43278a", 20)
        p.disc(24, 2, 24, "#6b45c4", 13)
        for x in (9, 19, 29, 39):
            p.box(x - 3, 1, x + 3, 3, "#d9c8ff")
            p.box(x - 1, 1, x + 1, 2, "#ffffff")
        p.box(0, 28, 44, 33, "#2a1f5e")
        p.box(0, 28, 44, 29, "#8f78e0")
        p.box(0, 33, 36, TALL, "#5e4668")
        p.dots(((3, 30), (9, 31), (15, 30), (22, 32), (28, 30), (34, 31), (40, 30), (6, 32), (19, 31), (37, 32)), "#ffffff")
        p.dots(((5, 30), (12, 31), (25, 31), (31, 32), (42, 31)), "#ffe08a")
        p.dots(((17, 32), (30, 30), (39, 32)), "#ff9ad0")
        for x, y in ((6, 16), (43, 18), (14, 22), (36, 23)):
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                p.dot(x + dx, y + dy, "#ffffff" if not dx and not dy else "#b79cff")
        mite(24, 29, acc="shades", mood="happy")


def _pool(p: Page, x: float, y: float, r: float, k: float = .34) -> None:
    p.disc(x, y, r + 2, SKIN_EDGE, (r + 2) * k)
    p.disc(x, y + .6, r + .8, "#b87a55", (r + .8) * k)
    p.disc(x, y + 1, r, _POND_LOW, r * k)
    p.disc(x, y + 1.6, r - 1, _POND, r * k - .8)


def _navel(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "lake":
        p.box(0, 17, WIDE, TALL, SKIN)
        p.disc(24, 21, 40, SKIN_EDGE, 5)
        p.disc(24, 22, 40, _LIT, 5)
        p.box(0, 22, WIDE, TALL, SKIN)
        for x, y, w in ((2, 24, 8), (38, 25, 7), (1, 37, 6), (40, 38, 6)):
            p.box(x, y, x + w, y + 1, SKIN_LOW)
        _pool(p, 25, 32, 15)
        p.box(16, 31, 25, 32, _POND_LIT)
        p.box(27, 34, 34, 35, _POND_LIT)
        p.disc(8, 7, 4, "#fff3b8")
        p.cloud(36, 9, .8)
        tiny(8, 28)
    elif card == "island":
        p.box(0, 18, WIDE, TALL, _POND)
        p.box(0, 18, WIDE, 19, SKIN_EDGE)
        p.box(0, 14, WIDE, 18, SKIN)
        for n, y in enumerate(range(21, TALL, 4)):
            for x in range(n * 5 % 9, WIDE, 12):
                p.box(x, y, x + 5, y + 1, _POND_LIT)
        for x, y, r in ((12, 34, 6), (20, 32, 7), (29, 32, 7.5), (37, 34, 5.5), (25, 36, 9)):
            p.disc(x, y, r, "#6d87a6", r * .72)
        for x, y, r in ((12, 33, 5), (20, 31, 6), (29, 31, 6.4), (37, 33, 4.5), (25, 35, 8)):
            p.disc(x, y, r, "#9db4cd", r * .72)
        p.dots(((9, 32), (15, 35), (22, 29), (33, 30), (38, 33), (31, 36), (18, 37)), "#d3deea")
        p.dots(((11, 35), (27, 38), (35, 35), (21, 33)), "#c9566a")
        mite(24, 34, mood="happy")
    elif card == "buffet":
        p.disc(24, 44, 30, SKIN_EDGE, 27)
        p.disc(24, 45, 29.4, SKIN, 27)
        p.disc(16, 36, 13, _LIT, 11)
        p.disc(24, 19, 6, SKIN_EDGE, 1.8)
        p.disc(24, 19.4, 5, _POND, 1.2)
        for x, y, kind in ((5, 5, 0), (40, 4, 1), (43, 16, 2), (2, 17, 1)):        # 天上飛過的菜
            if kind == 0:
                p.box(x, y, x + 8, y + 4, "#ffffff")
                p.box(x, y - 1, x + 8, y + 1, "#f58e2a")
                p.dots(((x + 2, y), (x + 5, y - 1)), "#ffd0a8")
            elif kind == 1:
                p.shape("#e8577e", (x, y), (x + 5, y + 1), (x + 2, y + 6))
                p.box(x, y - 1, x + 3, y + 1, "#5cae5a")
            else:
                p.disc(x, y, 3, "#c88a4a")
                p.disc(x, y - .6, 2, "#5c3322", 1.4)
        tiny(12, 26)
        p.curve(SKIN_EDGE, [(38 + n * .3, 32 + n) for n in range(6)])
    elif card == "belt":
        p.box(0, 0, WIDE, 31, MILK[1])
        p.disc(24, 31, 44, SKIN_EDGE, 18)
        p.disc(24, 32, 44, SKIN, 18)
        _pool(p, 24, 19, 6)
        p.box(0, 28, WIDE, 38, _INK)
        p.box(0, 29, WIDE, 37, _WOOD)
        p.box(0, 29, WIDE, 30, _WOOD_LIT)
        p.dots([(x, 35) for x in range(1, WIDE, 3)], _WOOD_LIT)
        p.box(29, 26, 40, 40, "#a8813a")
        p.box(30, 27, 39, 39, "#f0c75a")
        p.box(32, 30, 37, 36, _WOOD)
        p.box(31, 32, 41, 34, "#a8813a")
        for x in (6, 12, 18):
            p.disc(x + .5, 33, 1.2, "#3a2216")
        p.dots(((24, 33), (25, 33)), "#3a2216")
        tiny(12, 28)
    elif card == "stone":
        p.box(0, 0, WIDE, TALL, SKIN_LOW)
        p.box(0, 0, WIDE, 7, DAY[0])
        p.box(0, 7, WIDE, 8, SKIN_EDGE)
        p.box(0, 8, WIDE, 11, SKIN)
        for y in range(7, TALL):
            half = 10 + (y - 7) * .28
            p.box(24 - half - 1, y, 24 + half + 1, y + 1, SKIN_EDGE)
            p.box(24 - half, y, 24 + half, y + 1, "#4b8d98" if y < 20 else "#35707e" if y < 31 else "#28586a")
        p.box(14, 9, 34, 10, _POND_LIT)
        p.disc(32, 36, 7.4, "#17131a", 5.4)
        p.disc(32, 35.6, 6.4, "#3a3340", 4.6)
        p.disc(30, 33.6, 2.2, "#6d6475", 1.4)
        for n in range(1, 9):                               # 手電筒的光
            p.box(19 + n, 30 - n * .3, 20 + n, 32 + n * .5, "#7fb3a8" if n % 2 else "#a5cfb7")
        for x, y in ((14, 24), (13, 19), (15, 14)):
            p.disc(x, y, 1.3, "#bfe3ea")
        tiny(18, 37)
    elif card == "quake":
        for n in range(3):
            y = 20 + n * 7
            p.curve(SKIN_EDGE, [(x, y + math.sin(x * .45 + n * 2) * 2) for x in range(WIDE)])
            for x in range(WIDE):
                top = y + 1 + math.sin(x * .45 + n * 2) * 2
                p.box(x, top, x + 1, TALL, (_LIT, SKIN, SKIN_LOW)[n])
        _pool(p, 34, 31, 9)
        p.dots(((26, 25), (30, 22), (35, 23), (41, 24), (44, 27)), _POND_LOW)
        p.dots(((30, 21), (41, 23)), _POND_LIT)
        for x, y in ((6, 6), (16, 3), (40, 8)):             # 笑聲
            p.box(x - 3, y, x, y + 1, "#f58e2a")
            p.box(x + 1, y, x + 4, y + 1, "#f58e2a")
            p.curve("#f58e2a", [(x - 3 + n, y + 2 + (1 if 1 < n < 6 else 0)) for n in range(8)])
        mite(17, 29, mood="wow")
        for x in (8, 26):
            p.box(x, 31, x + 1, 34, SKIN_EDGE)
    elif card == "probe":
        p.box(0, 0, WIDE, 26, "#22303c")
        for y in range(2, 25):                              # 扇形的影像
            half = 4 + (y - 2) * .75
            for x in range(WIDE):
                if abs(x - 24) < half:
                    p.dot(x, y, ("#3e5261", "#5a7080", "#2f414e", "#6f8594")[(x * 3 + y * 5 + x * y) % 4])
        p.disc(28, 15, 5, "#141c24", 4)
        p.disc(28, 17, 1.8, "#e6eef2", 1.2)
        p.box(27, 19, 30, 25, "#141c24")
        p.box(0, 26, WIDE, TALL, SKIN)
        p.box(0, 26, WIDE, 27, SKIN_EDGE)
        p.disc(24, 36, 23, "#6fb7d8", 6)
        p.disc(24, 35.4, 22, "#a8dcec", 5)
        p.box(8, 33, 20, 34, "#e9f7fb")
        p.shape("#5f6b78", (27, 27), (46, 27), (43, 36), (30, 36))
        p.shape("#eef2f5", (28, 28), (45, 28), (42, 34), (31, 34))
        p.box(30, 34, 43, 36, "#3d5a80")
        p.curve("#eef2f5", [(40 + n, 27 - n * .9) for n in range(8)], 2, 2)
        mite(15, 41, mood="happy")
    elif card == "factory":
        p.dots(((5, 4), (14, 8), (28, 3), (38, 7), (44, 12)), "#fff3b8")
        p.disc(36, 9, 4.4, "#f6e3a1")
        p.box(0, 18, WIDE, TALL, "#7b6672")
        p.box(0, 18, WIDE, 19, "#a58c98")
        p.disc(24, 21, 13, "#4a3b4d", 3)
        p.disc(24, 21.4, 12, "#5a7ea3", 2.4)
        p.box(20, 21, 28, 22, "#f6e3a1")
        p.box(3, 26, 45, 40, "#4a3b4d")                     # 切開看，底下在上班
        p.box(4, 27, 44, 39, "#c98a82")
        for x, y, r in ((12, 33, 4.4), (22, 32, 3.6)):
            for a in range(8):
                p.box(x + math.cos(a * math.pi / 4) * r - 1, y + math.sin(a * math.pi / 4) * r - 1, x + math.cos(a * math.pi / 4) * r + 1, y + math.sin(a * math.pi / 4) * r + 1, "#8d4f50")
            p.disc(x, y, r, "#8d4f50")
            p.disc(x, y, r - 1.6, "#e6b3a6")
        p.box(29, 34, 43, 36, "#8d4f50")
        for x in (30, 35, 40):
            p.disc(x + .5, 32.5, 1.8, "#fff3dc")
        p.dots([(x, 36) for x in range(29, 43, 2)], "#e6b3a6")
        for x in (8, 41):
            p.box(x, 22, x + 1, 25, "#fff3b8")
        tiny(12, 19)
    else:                                                   # 以前的路
        p.box(0, 0, WIDE, TALL, NIGHT[0])
        p.box(0, 14, WIDE, 34, NIGHT[1])
        p.dots(((4, 5), (12, 12), (7, 21), (17, 4), (41, 22), (44, 30), (3, 30), (23, 15), (45, 6)), "#fff3b8")
        p.disc(36, 9, 9, "#e8c98a")
        p.disc(36, 9, 8, "#fbe8b8")
        p.disc(33.6, 7, 3, "#fff6dc")
        p.box(0, 34, WIDE, TALL, "#7b6672")
        p.box(0, 34, WIDE, 35, "#a58c98")
        _pool(p, 21, 37, 9, .3)
        for n in range(27):                                 # 兩股轉在一起，接到另一個人那邊
            x, y = 21 + (n / 26) ** 1.5 * 11 + math.sin(n * .25) * 2.5, 37 - n
            turn = math.sin(n * .9) * 1.6
            p.box(x + turn - 1, y, x + turn + 1, y + 1, "#f2a7a0")
            p.box(x - turn - 1, y, x - turn + 1, y + 1, "#ffd9c9" if n % 2 else "#c97f9b")
        tiny(8, 37)


def _toes(p: Page, top: float, colour: str = SKIN, edge: str = SKIN_EDGE) -> None:
    for x, r in ((8, 9), (20, 6), (29.5, 5.2), (38, 4.8), (45, 4.2)):
        p.disc(x, top + (9 - r) * .6, r, edge, r * 1.15)
        p.disc(x, top + (9 - r) * .6 + .5, r - 1, colour, r * 1.15 - 1)
        p.disc(x - r * .2, top + (9 - r) * .6 - r * .5, r * .45, _LIT, r * .4)


def _sole(p: Page, card: str, mite: Mite, tiny: Mite) -> None:
    if card == "south":
        p.box(0, 0, WIDE, 24, DAY[1])
        p.box(0, 24, WIDE, TALL, DAY[2])
        for y, colour in ((22, _LIT), (26, "#f0c79d"), (30, SKIN), (34, "#e8b78f"), (38, SKIN_LOW)):          # 一層疊一層
            p.box(0, y, 38, TALL, colour)
            p.box(0, y, 38, y + 1, SKIN_EDGE)
            for x in range((y * 3) % 9, 36, 9):
                p.box(x, y + 2, x + 4, y + 3, "#dba97e")
        p.box(37, 22, 38, TALL, SKIN_EDGE)
        p.box(38, 38, WIDE, TALL, "#a9cba0")
        p.box(38, 37, WIDE, 38, "#7fa877")
        p.board(29, 9, 37, 16, 23)
        p.box(32, 11, 34, 12, _RED)
        p.shape(_RED, (31, 12), (35, 12), (33, 14))
        p.cloud(42, 12, .55)
        p.cloud(9, 5, .6)
        mite(15, 23, pose=poses.LOAF, mood="happy")
    elif card == "furrow":
        p.box(0, 0, WIDE, 14, DAY[1])
        p.box(0, 14, WIDE, TALL, SKIN)
        for n in range(-9, 15):                             # 田埂往遠處收
            for y in range(14, TALL):
                spread = 2.2 + (y - 14) * .2
                x = 24 + (n - 2.5) * spread
                p.box(x, y, x + spread * .45, y + 1, SKIN_EDGE if n % 2 else "#e6b48c")
        p.box(0, 14, WIDE, 15, SKIN_EDGE)
        p.disc(32, 20, 14, "#2f3a48")
        p.disc(32, 20, 12.4, "#fff6e6")
        p.disc(32, 20, 11, "#fbe3cf")
        for n in range(-3, 4):                              # 圓窗裡放大：咖啡色都在溝裡
            x = 32 + n * 4
            tall = max(0, 121 - (n * 4) ** 2) ** .5
            p.box(x, 20 - tall + 1, x + 1, 20 + tall - 1, "#9a6a45")
        for a in range(8):
            p.dot(32 + math.cos(a * math.pi / 4 + .3) * 12.4, 20 + math.sin(a * math.pi / 4 + .3) * 12.4, "#fff3b8")
        mite(15, 41, mood="wow")
    elif card == "shoe":
        p.box(0, 0, WIDE, TALL, "#3a3240")
        p.box(0, 4, WIDE, 28, "#4b4152")
        for x, y in ((8, 7), (17, 5), (26, 4), (35, 4)):    # 鞋帶孔透進來的光
            for n in range(24):
                for xx in range(int(x - n * .18), int(x + 2 + n * .18)):
                    if (xx + n) % 2 and y + n < 33:
                        p.dot(xx + n * .15, y + n, "#7a6b62")
            p.disc(x + 1, y, 2.2, "#9aa5ad")
            p.disc(x + 1, y, 1.3, "#fff3b8")
        p.dots([(x, 12 + x % 2) for x in range(0, WIDE, 3)], "#6b5e73")
        p.box(0, 33, WIDE, TALL, "#c7a27c")
        p.box(0, 33, WIDE, 34, "#e2c49c")
        p.box(0, 38, WIDE, TALL, "#a98259")
        for x in range(2, WIDE, 6):
            p.dot(x, 36, "#a98259")
        mite(24, 40, pose=poses.CURL, mood="sleep")
    elif card == "sock":
        p.box(0, 0, WIDE, TALL, "#6f86b5")
        for y in range(0, TALL, 8):
            p.box(0, y, WIDE, y + 4, "#f4efe4")
        for y in range(0, TALL, 2):
            for x in range(y // 2 % 2, WIDE, 3):
                p.dot(x, y, "#5c72a0" if y % 8 >= 4 else "#dfd8c8")
        p.disc(30, 15, 13, "#3c4a70", 11)
        for a in range(16):
            p.dot(30 + math.cos(a * math.pi / 8) * 13.4, 15 + math.sin(a * math.pi / 8) * 11.4, "#f4efe4")
        p.disc(30, 15, 11.6, DAWN[1], 9.6)
        p.disc(30, 21, 6, "#fff3b8", 5)
        p.disc(30, 21, 4, "#ffffff", 3.4)
        for x in range(18, 43):
            if ((x - 30) / 11.6) ** 2 < .82:
                p.box(x, 21, x + 1, 15 + 9.6 * (1 - ((x + .5 - 30) / 11.6) ** 2) ** .5, "#d98f6a")
        p.disc(27, 25, 8, SKIN_EDGE, 9)                     # 探出來的大拇趾
        p.disc(27, 25.4, 7, SKIN, 8.2)
        p.disc(28, 20.6, 4.2, "#f9c9c2", 2.8)
        p.box(26, 19, 29, 20, "#ffffff")
        for x in range(0, WIDE):
            for y in range(28, 36):
                if abs(x - 27) < 9 and ((x + .5 - 30) / 13) ** 2 + ((y + .5 - 15) / 11) ** 2 > 1:
                    p.dot(x, y, "#f4efe4" if y % 8 < 4 else "#6f86b5")
        mite(14, 41, mood="happy")
    elif card == "canyon":
        p.box(0, 0, WIDE, 20, MILK[0])
        p.box(0, 19, WIDE, TALL, "#edd0b0")
        p.box(0, 19, WIDE, 20, SKIN_EDGE)
        for y in range(19, TALL):                           # 一條很深的裂縫
            middle, half = 32 + math.sin(y * .6) * 1.6, 3 + (y - 19) * .28
            p.box(middle - half - 1, y, middle + half + 1, y + 1, SKIN_EDGE)
            p.box(middle - half, y, middle + half, y + 1, "#b86a58" if y < 33 else "#8f4a42")
        for x, y in ((6, 26), (16, 23), (43, 27)):
            p.curve(SKIN_EDGE, [(x, y), (x + 1, y + 1), (x + 1, y + 2), (x + 2, y + 3), (x + 4, y + 3), (x + 3, y + 5)])
        p.box(24, 22, 41, 25, "#c4d3da")                    # 乳霜鋪的橋
        p.box(24, 21, 41, 24, "#ffffff")
        p.dots(((5, 5), (13, 10), (22, 4), (31, 12), (40, 6), (45, 13), (8, 15)), "#ffffff")
        p.box(38, 6, 46, 15, "#8cc4dc")
        p.box(38, 4, 46, 7, "#ffffff")
        p.box(40, 10, 44, 12, "#ffffff")
        p.box(37, 15, 47, 19, MILK[0])
        tiny(31, 21)
    elif card == "beach":
        p.box(0, 0, WIDE, TALL, DAY[1])
        p.box(0, 13, WIDE, 20, "#7fc4d8")
        for x in range(1, WIDE, 9):
            p.box(x, 15 + x % 3, x + 5, 16 + x % 3, "#c9eaf0")
        _toes(p, 20)
        p.box(0, 28, WIDE, TALL, "#f0dba8")
        for n, x in enumerate((15.5, 25, 34, 41.6)):        # 腳趾縫裡一小堆沙
            p.disc(x, 28, 4 - n * .4, "#f0dba8", 6 - n)
        p.dots([(x * 7 % WIDE, 27 + x * 5 % 14) for x in range(34)], "#cfae72")
        p.dots([(x * 11 % WIDE, 28 + x * 3 % 13) for x in range(20)], "#fff6d8")
        p.box(40, 33, 41, 39, "#8a5426")                    # 小陽傘
        p.shape(_RED, (34, 34), (47, 34), (40, 28))
        p.shape("#ffffff", (38, 34), (43, 34), (40, 28))
        mite(19, 40, mood="happy", acc="shades")
    elif card == "feather":
        for n in range(44):                                 # 一根大羽毛
            x, y = 2 + n, 27 - n * .5 + math.sin(n * .08) * 2
            half = math.sin(min(1.0, max(0, n - 7) / 36) * 2.7) * 8
            if n > 7:
                for yy in range(int(y - half), int(y + half * .75) + 1):
                    p.dot(x, yy, "#dbe6ea" if (n + yy) % 5 == 0 else "#ffffff")
                p.dot(x, y - half, "#a9bdc6")
                p.dot(x, y + half * .75, "#a9bdc6")
            p.box(x, y, x + 1, y + 1, "#8ba2ad")
        p.disc(24, 50, 40, SKIN_EDGE, 17)
        p.disc(24, 50.6, 40, SKIN, 17)
        for x, y in ((7, 36), (13, 34), (34, 34), (41, 36)):
            p.box(x, y - 4, x + 1, y, "#f58e2a")
        tiny(24, 30)
        for x in (20, 26):
            p.box(x, 33, x + 3, 34, SKIN_EDGE)
    elif card == "brick":
        p.box(0, 0, WIDE, 26, NIGHT[1])
        p.box(32, 3, 45, 17, "#4a3b4d")
        p.box(33, 4, 44, 16, "#3c4a7d")
        p.disc(40, 8, 2.6, "#f6e3a1")
        p.box(38, 4, 39, 16, "#4a3b4d")
        p.box(0, 26, WIDE, TALL, "#5b5468")
        for y in (26, 31, 38):
            p.box(0, y, WIDE, y + 1, "#7a7288")
        for x in (6, 22, 38):
            p.box(x, 26, x + 1, TALL, "#4b455a")
        p.disc(13, 0, 19, "#3a2a3a", 14)                    # 正要踩下來的腳
        p.disc(13, -1, 18, "#c89a7e", 13.6)
        p.disc(9, 3, 8, "#d8ad92", 5)
        p.curve("#a87a62", [(5 + n, 9 + math.sin(n * .4)) for n in range(14)])
        for x in (14, 23, 32):
            p.box(x, 25, x + 6, 29, "#7a1f1c")
            p.box(x + 1, 25, x + 5, 28, "#e2473f")
            p.box(x + 1, 25, x + 5, 26, "#ff8a7e")
        p.box(11, 28, 41, 38, "#7a1f1c")
        p.box(12, 28, 40, 37, "#d13a34")
        p.box(12, 28, 40, 30, "#f0695e")
        p.box(11, 38, 43, 39, "#3f3a4c")
        tiny(29, 25)
        for x in (12, 18):
            p.box(x, 17, x + 1, 21, "#f6c445")
    else:                                                   # 脫掉鞋子
        p.disc(37, 17, 6, "#fff3b8")
        p.disc(37, 17, 4.4, "#ffffff")
        p.box(0, 22, WIDE, TALL, "#8fbf7f")
        p.disc(10, 25, 20, "#7bad6d", 5)
        p.box(0, 27, WIDE, TALL, "#86b976")
        for x in range(0, WIDE, 2):
            tall = 2 + x * 5 % 4
            p.box(x, 29 - tall, x + 1, 30, "#5f9455")
        p.dots(((5, 26), (17, 25), (29, 26), (41, 25)), "#ffffff")
        for x, colour in ((3, "#4f86d9"), (10, "#4f86d9")):         # 脫在旁邊的拖鞋
            p.disc(x + 3, 21, 3, "#33507f", 1.8)
            p.disc(x + 3, 20.6, 2.4, "#f4efe4", 1.2)
            p.curve(colour, [(x + 1, 21), (x + 2, 20), (x + 3, 19), (x + 4, 20), (x + 5, 21)])
        mite(26, 40, pose=poses.LOAF, mood="happy")
        for x in range(1, WIDE, 3):
            tall = 3 + x * 7 % 4
            p.box(x, TALL - tall, x + 1, TALL, "#4d8147")
        p.dots(((8, 36), (13, 38), (38, 37), (44, 36)), "#e9fbff")
        p.dots(((11, 33), (42, 32)), "#f6c445")


def empty(p: Page, place: str) -> None:
    """還沒帶回明信片時：只有那個地方的地形。"""
    if place == "alar":
        _wing(p, 24, 17, 1.2)
    elif place == "armpit":
        _roof(p)
        for x in (5, 14, 24, 34, 42):
            _curl(p, x, 4, 26)
    elif place == "hand":
        p.dunes()
        p.disc(37, 9, 5, "#fff3b8")
    elif place == "nail":
        p.box(0, 31, WIDE, TALL, DAY[2])
        p.nailplate(34, 20)
    elif place == "navel":
        p.box(0, 19, WIDE, TALL, SKIN)
        p.box(0, 19, WIDE, 20, SKIN_EDGE)
        _pool(p, 24, 31, 15)
    else:
        _toes(p, 22)
        p.box(0, 30, WIDE, TALL, SKIN)


SKY = {"tissue": MILK, "strip": DAWN, "stud": NIGHT, "laugh": DAWN, "breath": MILK, "steam": DAWN, "roll": MILK, "thermo": MILK, "razor": MILK, "taxi": NIGHT, "wool": MILK,
       "desert": DAWN, "cream": MILK, "callus": DAWN, "mirage": DAWN, "lunula": DUSK, "typing": MILK, "factory": NIGHT, "feather": MILK, "brick": NIGHT, "barefoot": DAWN, "buffet": DAWN}
DRAW: dict[str, Callable[..., None]] = {"alar": _alar, "armpit": _armpit, "hand": _hand, "nail": _nail, "navel": _navel, "sole": _sole}
