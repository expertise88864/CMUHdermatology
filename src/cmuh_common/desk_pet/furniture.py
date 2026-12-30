"""毛囊小窩的家具與背景：名稱、怎麼得到、像素圖（使用者 2026-12-24：以陪伴、收集為主）。

圖直接用程式畫在小格子上，外框自動描；1 格和小蟎的 1 格一樣大。
"""
from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date
from functools import lru_cache
from typing import TYPE_CHECKING, Any, NamedTuple

from ..game_feats import GIFTS
from . import festivals, fish_book, seasons, talk, trip_book
from .sprites import BASE_PAL

if TYPE_CHECKING:
    from .model import PetState

ROOM_W, ROOM_H, FLOOR = 168, 72, 44             # 小窩有幾格寬、高；第幾列開始是地板
OUTLINE = "#4A2F24"
_CARDS = ("bigtwo", "pickred", "sevens", "colorcard", "bridge")
_BOARDS = ("gomoku", "xiangqi", "checkers")


class Thing(NamedTuple):
    id: str
    name: str
    how: str                                        # 怎麼得到
    need: int
    count: Callable[[PetState, date], int]          # 現在做到多少
    size: tuple[int, int] = (0, 0)
    wall: bool = False                              # 掛在牆上；其他放地上


def days(state: PetState, today: date) -> int:
    """一起幾天了（第一天算 1）。"""
    try:
        return max(1, (today - date.fromisoformat(state.met_on)).days + 1)
    except ValueError:
        return 1


def _stat(name: str) -> Callable[[PetState, date], int]:
    return lambda state, _today: int(state.stats.get(name, 0))


def _wins(*games: str) -> Callable[[PetState, date], int]:
    return lambda state, _today: sum(state.wins.get(game, 0) for game in games)


def _bond(state: PetState, _today: date) -> int:
    return max((talk.bond_level(p.bond) for p in state.pets + state.family), default=1)


def _dex(state: PetState, _today: date) -> int:
    return sum(len(state.unlocked.get(kind, [])) for kind in ("varieties", "items", "foods"))


def _feast(name: str) -> Callable[[PetState, date], int]:
    return lambda _state, today: int(festivals.active_holiday(today) == name)


def _souvenirs(state: PetState, _today: date) -> int:
    return len(state.trips["things"])


def _presents(state: PetState, _today: date) -> int:
    return len(state.trips["gifts"])


def _toured(place: str) -> tuple[int, Callable[[PetState, date], int]]:
    """那個地方的明信片一共幾張、已經帶回來幾張。"""
    cards = {c.id for c in trip_book.CARDS if c.place == place}
    return len(cards), lambda state, _today: len(cards & set(state.trips["cards"]))


def _have(_state: PetState, _today: date) -> int:
    return 1


THINGS = (
    Thing("bed", "小床", "一開始就有", 1, _have, (30, 11)),
    Thing("rug", "圓地毯", "一開始就有", 1, _have, (36, 7)),
    Thing("cushion", "坐墊", "一開始就有", 1, _have, (15, 6)),
    Thing("plant", "盆栽", "一起 7 天", 7, days, (11, 20)),
    Thing("window", "圓窗", "一起 14 天", 14, days, (19, 19), True),
    Thing("tank", "魚缸", "一起 30 天", 30, days, (22, 19)),
    Thing("lamp", "立燈", "累積吃 20 餐", 20, _stat("meals_total"), (13, 27)),
    Thing("clock", "時鐘", "累積摸摸 100 次", 100, _stat("pats_total"), (11, 11), True),
    Thing("player", "唱片機", "一起跳舞 20 次", 20, _stat("dances_total"), (17, 17)),
    Thing("balls", "球池", "接到 20 次球或玩具", 20, _stat("plays_total"), (29, 12)),
    Thing("fridge", "小冰箱", "給點心 20 次", 20, _stat("snacks_total"), (13, 20)),
    Thing("photo", "全家福", "養成 2 隻成蟲", 2, _stat("adults_raised"), (19, 14), True),
    Thing("album", "相框", "相簿有 3 張照片", 3, lambda state, _today: len(state.album), (28, 22), True),
    Thing("tent", "小帳篷", "親密度到 Lv5", 5, _bond, (32, 24)),
    Thing("scope", "顯微鏡", "圖鑑收集 20 項", 20, _dex, (13, 19)),
    Thing("cards", "撲克牌桌", "牌類遊戲贏 5 局", 5, _wins(*_CARDS), (23, 14)),
    Thing("tiles", "麻將積木", "麻將贏 3 局", 3, _wins("mahjong"), (21, 17)),
    Thing("board", "棋桌", "五子棋、象棋或跳棋贏 3 盤", 3, _wins(*_BOARDS), (23, 12)),
    Thing("flag", "小紅旗", "踩地雷過關 3 次", 3, _wins("minesweeper"), (12, 20)),
    Thing("shelf", "書架", "數獨完成 5 題", 5, _wins("sudoku"), (20, 25)),
    Thing("frame", "格子畫", "數織完成 5 題", 5, _wins("nonogram"), (15, 15), True),
    *(Thing(f"mural_{key}", name, f"數織拼好大圖「{name}」", 1, _wins(f"mural_{key}"), (32, 22), True)
      for key, name in (("snow", "下雪的晚上"), ("sea", "海邊的黃昏"), ("garden", "小蟎的花園"), ("deep", "海底潛水艇"),
                        ("market", "逛夜市"), ("train", "過山的火車"), ("window", "下雨天的貓"), ("space", "小蟎上太空"))),
    Thing("dice", "骰子凳", "骰子撲克贏 3 局", 3, _wins("dicepoker"), (12, 12)),
    Thing("slot", "小拉霸", "拉霸中獎 30 次", 30, _wins("slots"), (17, 22)),
    Thing("ledge", "層板", "旅行帶回 3 樣小東西", 3, _souvenirs, (34, 4), True),
    Thing("cabinet", "展示櫃", "朋友送了 5 樣東西", 5, _presents, (34, 27)),
    Thing("feast", "晚宴餐桌", "小蟎晚宴破案 1 次", 1, _wins("dinner"), (27, 15)),
    Thing("cases", "案件板", "小蟎晚宴破案 5 次", 5, _wins("dinner"), (30, 19), True),
    Thing("lens", "放大鏡", "推理晚宴贏 1 次", 1, _wins("deduction"), (13, 18)),
    Thing("mailbox", "信箱", "戀愛遊戲看過 1 種結局", 1, _wins("romance"), (13, 21)),
    Thing("trophy", "獎盃", "各種遊戲一共贏 50 局", 50, lambda s, _t: sum(n for g, n in s.wins.items() if g not in ("slots", "romance", "feats") and not g.startswith("mural_")), (13, 16)),
    Thing("medals", "獎牌牆", f"遊戲成就加段位滿 {GIFTS['medals'][0]}", GIFTS["medals"][0], _wins("feats"), (21, 12), True),
    Thing("arcade", "大型電玩", f"遊戲成就加段位滿 {GIFTS['arcade'][0]}", GIFTS["arcade"][0], _wins("feats"), (15, 28)),
    Thing("lantern", "紅燈籠", "春節", 1, _feast("cny"), (11, 17), True),
    Thing("moon", "月亮燈", "中秋節", 1, _feast("moon"), (15, 15), True),
    Thing("pumpkin", "南瓜燈", "萬聖節", 1, _feast("hallo"), (15, 13)),
    Thing("tree", "聖誕樹", "聖誕節", 1, _feast("xmas"), (21, 29)),
)
WALLS = (
    Thing("skin", "暖皮膚", "一開始就有", 1, _have),
    Thing("mint", "薄荷條紋", "親密度到 Lv3", 3, _bond),
    Thing("night", "星空", "累積吃 60 餐", 60, _stat("meals_total")),
    Thing("wood", "小木屋", "一起 60 天", 60, days),
    Thing("sea", "海邊", "一起 100 天", 100, days),
    Thing("snow", "雪地", "聖誕節", 1, _feast("xmas")),
    Thing("garden", "花園", "數織拼好大圖「小蟎的花園」", 1, _wins("mural_garden")),
    Thing("deep", "海底", "數織拼好大圖「海底潛水艇」", 1, _wins("mural_deep")),
    Thing("forest", "頭皮森林", "帶回頭皮森林的每一張明信片", *_toured("scalp")),
    Thing("desert", "手掌沙漠", "帶回手掌沙漠的每一張明信片", *_toured("hand")),
)
#: 可以放小東西的平面：（左, 右, 比家具最下面高幾格）；左右從家具中間算
TOPS: dict[str, tuple[tuple[int, int, int], ...]] = {
    "ledge": ((-16, 16, 5),), "cabinet": ((-16, 16, 28), (-15, 15, 14), (-15, 15, 2)), "shelf": ((-9, 9, 26),), "fridge": ((-6, 6, 21),), "arcade": ((-7, 7, 29),), "dice": ((-5, 5, 13),)}
BY_ID = {t.id: t for t in THINGS}
WALL_BY_ID = {t.id: t for t in WALLS}


class Pen:
    """在格子上畫。座標都是格子編號，頭尾都包含。"""

    def __init__(self) -> None:
        from PIL import Image, ImageDraw
        self.image = Image.new("RGBA", (44, 44))
        self._draw = ImageDraw.Draw(self.image)

    def box(self, x0: int, y0: int, x1: int, y1: int, colour: str) -> None:
        self._draw.rectangle((x0 + 1, y0 + 1, x1 + 1, y1 + 1), fill=colour)

    def oval(self, x0: int, y0: int, x1: int, y1: int, colour: str) -> None:
        self._draw.ellipse((x0 + 1, y0 + 1, x1 + 1, y1 + 1), fill=colour)

    def shape(self, colour: str, *points: tuple[int, int]) -> None:
        self._draw.polygon([(x + 1, y + 1) for x, y in points], fill=colour)

    def dots(self, colour: str, *points: tuple[int, int]) -> None:
        for x, y in points:
            self.image.putpixel((x + 1, y + 1), tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (255,))

    def outlined(self) -> Any:
        from PIL import Image, ImageChops
        solid = self.image.getchannel("A")
        around = solid
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            around = ImageChops.lighter(around, ImageChops.offset(solid, dx, dy))
        out = Image.new("RGBA", self.image.size)
        out.paste(OUTLINE, (0, 0, *self.image.size), around)
        out.alpha_composite(self.image)
        return out


def _bed(p: Pen) -> None:
    p.box(0, 2, 2, 12, "#A9713F")
    p.box(27, 5, 29, 12, "#A9713F")
    p.box(3, 8, 26, 10, "#C58B52")
    p.box(3, 5, 26, 8, "#F4F1EA")
    p.box(11, 5, 26, 9, "#8FB3CF")
    p.box(11, 5, 12, 9, "#F4F1EA")
    p.oval(3, 3, 10, 7, "#FFFFFF")


def _rug(p: Pen) -> None:
    p.oval(0, 0, 35, 6, "#C9796B")
    p.oval(3, 1, 32, 5, "#EFD9C0")
    p.oval(8, 2, 27, 4, "#C9796B")


def _cushion(p: Pen) -> None:
    p.oval(0, 0, 14, 5, "#D9A441")
    p.oval(2, 0, 12, 3, "#EBC06A")
    p.dots("#A87726", (7, 1))


def _plant(p: Pen) -> None:
    for points in (((6, 12), (1, 3), (4, 2)), ((6, 12), (11, 4), (8, 2)), ((5, 12), (6, 0), (8, 12))):
        p.shape("#4F8F57", *points)
    p.dots("#7DB97F", (3, 5), (6, 3), (6, 6), (9, 6), (4, 8))
    p.shape("#C4714B", (2, 12), (10, 12), (9, 19), (3, 19))
    p.box(1, 12, 11, 13, "#DB8A61")


def _window(p: Pen, beat: int = 0) -> None:
    p.oval(0, 0, 18, 18, "#A9713F")
    p.oval(2, 2, 16, 16, "#A8D3EA")
    drift = (0, 1, 2, 1, 0, -1)[beat]                              # 雲慢慢飄
    p.oval(4 + drift, 9, 11 + drift, 13, "#FFFFFF")
    p.oval(10, 4, 14, 8, "#FFE08A")
    p.box(9, 2, 9, 16, "#A9713F")
    p.box(2, 9, 16, 9, "#A9713F")


def _minnow(p: Pen, fish: fish_book.Fish, x: int, y: int, left: bool) -> None:
    """魚缸裡的一小條：看顏色認得出是哪一種。"""
    body, second = (BASE_PAL[c] for c in fish_book.colours(fish))
    far = 4 + (fish.size == fish_book.BIG)
    p.oval(x, y, x + far, y + 3, body)
    tail = (x + far, x + far + 2) if left else (x, x - 2)
    p.shape(second, (tail[0], y + 1), (tail[1], y), (tail[1], y + 3))
    p.box(x + 2, y + 2, x + 3, y + 2, second)
    p.dots("#2B1D17", (x + 1 if left else x + far - 1, y + 1))


def _tank(p: Pen, beat: int = 0) -> None:
    """平常是一條橘的、一條黃的；釣過魚以後換成最近釣到的三種。"""
    beat, code = beat % 12, beat // 12
    x, left = ((4, True), (3, True), (2, True), (4, False), (5, False), (7, False), (9, False), (10, False), (9, True), (8, True), (7, True), (5, True))[beat]
    p.box(0, 0, 21, 14, "#CFE8F1")
    p.box(1, 3, 20, 13, "#86C3DD")
    p.box(1, 12, 20, 13, "#E3CC98")
    caught = fish_book.in_tank(code)
    if not caught:
        p.oval(x, 5, x + 4, 8, "#F08A45")
        tail = (x + 4, x + 6) if left else (x, x - 2)
        p.shape("#F08A45", (tail[0], 6), (tail[1], 5), (tail[1], 8))
        p.dots("#2B1D17", (x + 1 if left else x + 3, 6))
        p.oval(13, 8, 16, 10, "#F3D25C")
    for fish, (fx, fy, way) in zip(caught, ((x if len(caught) < 3 else 1 + x // 3, 4, left), (13 - x, 8, not left), (12 + x // 5, 3, True)), strict=False):
        _minnow(p, fish, fx, fy, way)
    p.shape("#4F8F57", (17, 12), (18, 5), (19, 12))
    rise = beat % 6
    p.dots("#FFFFFF", (3, 3), (12, 9 - rise), (13, 4 + (3 - rise) % 6))
    p.box(1, 15, 20, 18, "#8A5A38")


def _lamp(p: Pen) -> None:
    p.shape("#F6D98B", (3, 0), (9, 0), (12, 9), (0, 9))
    p.box(1, 8, 11, 9, "#E0B354")
    p.box(6, 10, 6, 24, "#7A5A44")
    p.box(3, 25, 9, 26, "#7A5A44")


def _clock(p: Pen, beat: int = 36) -> None:
    p.oval(0, 0, 10, 10, "#7F9CB5")
    p.oval(2, 2, 8, 8, "#FFFFFF")
    for turn, far in ((beat % 12 / 12, 3), (beat / 144, 2)):       # 分針、時針：真正的時間
        for n in range(far + 1):
            p.dots("#2B1D17", (round(5 + n * math.sin(turn * math.tau)), round(5 - n * math.cos(turn * math.tau))))


def _player(p: Pen) -> None:
    p.shape("#E0B354", (9, 7), (6, 0), (16, 3))
    p.oval(5, 0, 11, 5, "#F2CF78")
    p.box(11, 5, 12, 9, "#B98631")
    p.box(0, 10, 16, 16, "#8A5A38")
    p.box(1, 9, 12, 10, "#2B2B2B")
    p.box(2, 12, 14, 14, "#B47B4D")
    p.dots("#F2CF78", (4, 13), (8, 13), (12, 13))


def _balls(p: Pen) -> None:
    for n, colour in enumerate(("#D9635A", "#EBC06A", "#6FA4C9", "#7DB97F", "#D9635A", "#EBC06A", "#6FA4C9")):
        p.oval(1 + n * 4 - n // 6, n % 2, 5 + n * 4 - n // 6, 4 + n % 2, colour)
    p.box(0, 4, 28, 11, "#8FB3CF")
    p.box(0, 4, 28, 5, "#B9D2E4")


def _fridge(p: Pen) -> None:
    p.box(0, 0, 12, 19, "#B8D8C8")
    p.box(0, 7, 12, 7, "#7FA894")
    p.box(9, 3, 10, 5, "#FFFFFF")
    p.box(9, 9, 10, 13, "#FFFFFF")
    p.dots("#D9635A", (3, 3), (2, 3), (3, 4))


def _photo(p: Pen) -> None:
    p.box(0, 0, 18, 13, "#B98631")
    p.box(2, 2, 16, 11, "#F8F0EA")
    for x, colour in ((3, "#E8CBA4"), (8, "#A7CF9A"), (12, "#F2B8C6")):
        p.oval(x, 6, x + 4, 10, colour)
        p.dots("#2B1D17", (x + 1, 8), (x + 3, 8))


def _mural(key: str) -> Callable[..., None]:
    """數織的大圖，一格就是一點，外面一圈木框；掛起來以後畫裡的雪會下、海會動。"""
    def draw(p: Pen, beat: int = -1) -> None:
        from ..tablegames.nonogram_pictures import COLOURS, murals
        p.box(0, 0, 31, 21, "#A9713F")
        cells = next(m.cells for m in murals() if m.key == key)
        for i, c in enumerate(cells):
            p.dots(COLOURS[c.upper()], (1 + i % 30, 1 + i // 30))
        if beat < 0:
            return
        if key == "snow":                                           # 只下在天空的地方，不蓋到房子
            for n in range(9):
                x, y = (n * 7 + 2 + beat // 4 % 2) % 30, (n * 11 + beat) % 12
                if cells[y * 30 + x].upper() == "I":
                    p.dots("#FFFFFF", (1 + x, 1 + y))
        elif key == "garden":                                       # 一隻蝴蝶繞圈
            x, y = 14 + round(9 * math.cos(beat * math.tau / 12)), 5 + round(3 * math.sin(beat * math.tau / 6))
            p.dots("#8b62c4", (x, y - beat % 2), (x + 2, y - beat % 2))
            p.dots("#3a3530", (x + 1, y))
        else:                                                       # 海面的反光、海底的泡泡
            for i, c in enumerate(cells):
                x, y = i % 30, i // 30
                if c.upper() in "UB" and (key == "sea" and (x + y * 5 + beat // 2) % 12 == 0 or key == "deep" and x % 9 == 4 and (y + beat) % 12 == x % 5):
                    p.dots("#cdeaf5", (1 + x, 1 + y))
    return draw


def _album(p: Pen) -> None:
    """還沒放照片的相框；掛在牆上時裡面換成真的照片（`album.framed`）。"""
    p.box(0, 0, 27, 21, "#8A5A3C")
    p.box(1, 1, 26, 20, "#B07A50")
    p.box(2, 2, 25, 19, "#F4E3D3")
    p.box(2, 15, 25, 19, "#D9B89A")
    p.oval(8, 8, 18, 16, "#FFF3DF")
    p.dots("#2B1D17", (13, 11), (16, 11))


def _tent(p: Pen) -> None:
    p.shape("#E8B75B", (15, 0), (16, 0), (31, 23), (0, 23))
    p.shape("#C98B34", (15, 0), (16, 0), (20, 23), (11, 23))
    p.shape("#5A3A28", (15, 8), (16, 8), (20, 23), (11, 23))
    p.dots("#FFF3D0", (7, 16), (5, 20), (24, 16), (26, 20), (11, 11), (21, 11))


def _scope(p: Pen) -> None:
    p.box(1, 16, 13, 18, "#5C6B78")
    p.box(10, 5, 12, 16, "#5C6B78")
    p.box(5, 3, 12, 6, "#7F909E")
    p.box(4, 0, 7, 8, "#E9EDF0")
    p.box(5, 9, 6, 10, "#9FB0BD")
    p.box(1, 12, 10, 13, "#7F909E")
    p.dots("#D77FA1", (5, 11), (6, 11))


def _table(p: Pen, top: str, feet: int) -> None:
    p.box(0, 4, 22, 7, top)
    for x in (2, 18):
        p.box(x, 8, x + 2, feet, "#8A5A38")


def _cards(p: Pen) -> None:
    _table(p, "#3F7A5A", 13)
    for x, colour in ((3, "#C0392B"), (9, "#2B1D17"), (15, "#C0392B")):
        p.box(x, 0, x + 4, 5, "#FFFFFF")
        p.dots(colour, (x + 2, 1), (x + 1, 2), (x + 2, 2), (x + 3, 2), (x + 2, 3))


def _tiles(p: Pen) -> None:
    for x, y in ((0, 9), (7, 9), (14, 9), (7, 0)):
        p.box(x, y, x + 6, y + 6, "#FBF7EA")
        p.box(x, y + 7, x + 6, y + 7, "#2E8B62")
    p.box(3, 10, 3, 14, "#C0392B")
    p.box(1, 11, 5, 12, "#C0392B")
    p.box(8, 11, 12, 11, "#2E8B62")
    p.box(8, 13, 12, 13, "#2E8B62")
    p.oval(15, 10, 19, 14, "#2B5F8C")
    p.oval(8, 1, 12, 5, "#C0392B")
    p.dots("#FBF7EA", (17, 12), (10, 3))


def _board(p: Pen) -> None:
    _table(p, "#D9A864", 12)
    p.box(1, 3, 21, 4, "#E9C48A")
    for x, colour in ((3, "#2B2B2B"), (8, "#FFFFFF"), (13, "#2B2B2B"), (17, "#FFFFFF")):
        p.oval(x, 1, x + 3, 3, colour)


def _flag(p: Pen) -> None:
    p.shape("#D8453A", (3, 0), (11, 4), (3, 8))
    p.box(2, 0, 2, 16, "#5A3A28")
    p.oval(0, 15, 6, 19, "#A8B8C0")


def _shelf(p: Pen) -> None:
    p.box(0, 0, 19, 24, "#A9713F")
    colours = "#C9584C", "#5E8FB5", "#E0B354", "#6FA277", "#A98BBF", "#E9E2D4"
    for row in range(3):
        top = 2 + row * 8
        p.box(2, top, 17, top + 5, "#6E4527")
        for n in range(5 if row != 1 else 3):
            p.box(2 + n * 3, top + (n + row) % 2, 4 + n * 3, top + 5, colours[(n * 2 + row) % 6])


def _frame(p: Pen) -> None:
    p.box(0, 0, 14, 14, "#5A3A28")
    p.box(1, 1, 13, 13, "#FFFFFF")
    for x0, y0, x1, y1 in ((3, 4, 5, 5), (8, 4, 10, 5), (2, 6, 11, 7), (3, 8, 10, 8), (4, 9, 9, 9), (5, 10, 8, 10), (6, 11, 7, 11)):
        p.box(x0, y0, x1, y1, "#B5525F")


def _dice(p: Pen) -> None:
    p.box(0, 0, 11, 11, "#FFFFFF")
    p.box(0, 10, 11, 11, "#D8D3CC")
    for x, y in ((2, 2), (8, 2), (5, 5), (2, 8), (8, 8)):
        p.box(x, y, x + 1, y + (0 if y == 8 else 1), "#C0392B" if (x, y) == (5, 5) else "#2B1D17")


def _slot(p: Pen) -> None:
    p.box(0, 2, 13, 21, "#8E3B4A")
    p.box(3, 0, 10, 2, "#E0B354")
    p.box(2, 5, 11, 11, "#FFFFFF")
    for x in (3, 6, 9):
        p.box(x, 6, x + 1, 6, "#D8453A")
        p.box(x + 1, 7, x + 1, 9, "#D8453A")
    p.box(3, 16, 10, 18, "#5B2430")
    p.box(15, 5, 15, 13, "#9AA5AD")
    p.oval(14, 3, 16, 5, "#D8453A")


def _ledge(p: Pen) -> None:
    p.box(0, 0, 33, 1, "#C58B52")
    p.box(0, 1, 33, 1, "#A9713F")
    for x in (5, 27):
        p.box(x, 2, x + 1, 3, "#8A5A38")


def _cabinet(p: Pen) -> None:
    p.box(0, 0, 33, 26, "#A9713F")
    p.box(0, 0, 33, 0, "#D9A870")
    for top in (2, 15):
        p.box(2, top, 31, top + 10, "#6E4527")
        p.box(2, top, 31, top + 1, "#5A3720")
        p.box(2, top + 11, 31, top + 11, "#C58B52")


def _dinner(p: Pen, beat: int = 0) -> None:
    """長桌、桌巾、一根蠟燭；中間那道菜每破一個案子就換一道。"""
    p.box(0, 7, 26, 11, "#F4F1EA")
    p.box(0, 7, 26, 7, "#FFFFFF")
    for x in range(0, 27, 4):
        p.box(x, 11, x + 1, 11, "#C9584C")
    p.box(2, 12, 3, 14, "#8A5A38")
    p.box(23, 12, 24, 14, "#8A5A38")
    p.box(4, 3, 4, 6, "#FBF3DC")
    p.dots("#F6B93B", (4, 2))
    p.dots("#FFE9A8", (4, 1))
    p.box(21, 4, 23, 5, "#B5525F")
    p.dots("#D7E6EC", (22, 6))
    p.oval(8, 5, 18, 7, "#C9D3DA")
    dish = beat % 6
    if dish == 0:                                                   # 還蓋著的銀罩
        p.oval(9, 1, 17, 8, "#B9C6CF")
        p.box(8, 6, 18, 7, "#8FA0AC")
        p.dots("#FFFFFF", (11, 3), (12, 2))
        p.dots("#8FA0AC", (13, 0))
    elif dish == 1:                                                 # 烤雞
        p.oval(9, 1, 17, 6, "#C98A3E")
        p.oval(10, 1, 15, 3, "#E3AE62")
        p.box(17, 3, 18, 4, "#F4F1EA")
    elif dish == 2:                                                 # 蛋糕
        p.box(9, 2, 17, 6, "#F9ADC0")
        p.box(9, 2, 17, 3, "#FFFFFF")
        p.dots("#D8453A", (11, 1), (13, 1), (15, 1))
    elif dish == 3:                                                 # 一條魚
        p.oval(8, 2, 16, 6, "#7FA8BF")
        p.shape("#7FA8BF", (15, 4), (18, 2), (18, 6))
        p.dots("#2B1D17", (10, 4))
    elif dish == 4:                                                 # 布丁
        p.shape("#F6D67A", (11, 1), (15, 1), (17, 6), (9, 6))
        p.box(11, 1, 15, 2, "#8A4B20")
    else:                                                           # 水果塔
        p.oval(8, 3, 18, 7, "#D9A864")
        for x, y, colour in ((9, 2, "#D8453A"), (12, 1, "#7DB97F"), (15, 2, "#8B62C4")):
            p.oval(x, y, x + 2, y + 2, colour)


def _cases(p: Pen, beat: int = 5) -> None:
    """軟木板：每破一個案子多一張紙，用紅線連起來。"""
    p.box(0, 0, 29, 18, "#8A5A38")
    p.box(1, 1, 28, 17, "#D9B077")
    p.dots("#C0955C", (4, 15), (12, 9), (20, 15), (26, 8), (9, 2), (18, 9), (27, 16))
    spots = (3, 3), (12, 2), (21, 3), (3, 11), (12, 11), (21, 11)
    notes = min(beat, len(spots) * 3)
    for a, b in zip(range(6), range(1, 6), strict=False):
        if b < notes:                                               # 紅線
            (x0, y0), (x1, y1) = spots[a], spots[b]
            for n in range(13):
                p.dots("#C9584C", (round(x0 + 2 + (x1 - x0) * n / 12), round(y0 + (y1 - y0) * n / 12)))
    for n in range(notes):
        x, y = spots[n % 6]
        x, y = x + n // 6, y + n // 6
        p.box(x, y, x + 4, y + 4, ("#FFFFFF", "#F6E3A1", "#CFE8F1")[(n + n // 6) % 3])
        p.dots("#9A8D7E", (x + 1, y + 2), (x + 2, y + 2), (x + 1, y + 3), (x + 3, y + 3))
        p.dots("#D8453A", (x + 2, y))


def _lens(p: Pen) -> None:
    p.oval(0, 0, 12, 12, "#8A5A38")
    p.oval(2, 2, 10, 10, "#CFE8F1")
    p.dots("#FFFFFF", (4, 4), (5, 3), (4, 5))
    p.box(5, 12, 7, 17, "#8A5A38")


def _mailbox(p: Pen) -> None:
    p.box(5, 10, 7, 20, "#8A5A38")
    p.box(0, 2, 12, 10, "#C9584C")
    p.box(1, 1, 11, 1, "#C9584C")
    p.box(2, 4, 8, 8, "#FFFFFF")
    p.dots("#B5525F", (4, 5), (6, 5), (4, 6), (5, 6), (6, 6), (5, 7))
    p.box(10, 0, 11, 4, "#E0B354")


def _trophy(p: Pen) -> None:
    p.box(0, 1, 12, 5, "#D9A441")
    p.box(2, 2, 10, 4, "#F6D67A")
    p.box(3, 0, 9, 8, "#EBC06A")
    p.box(4, 1, 5, 6, "#FFF1C2")
    p.box(5, 9, 7, 11, "#D9A441")
    p.box(2, 12, 10, 15, "#6E4527")


def _medals(p: Pen) -> None:
    p.box(0, 0, 20, 1, "#8A5A38")
    for x, ribbon, medal in ((1, "#4F7FB0", "#C9D1D6"), (8, "#C9584C", "#F0C75A"), (15, "#5F9A6B", "#D29A6A")):
        p.shape(ribbon, (x, 2), (x + 4, 2), (x + 2, 7))
        p.oval(x, 7, x + 4, 11, medal)
        p.dots("#FFFFFF", (x + 1, 8))


def _arcade(p: Pen, beat: int = 0) -> None:
    p.box(0, 0, 14, 27, "#4B4A73")
    p.box(1, 1, 13, 4, "#F0C75A")
    p.box(3, 2, 11, 3, "#C9584C")
    p.box(2, 6, 12, 14, "#1F2A33")
    p.dots("#7DD3A0", *((x + beat % 2, y) for x, y in ((3, 8), (5, 8), (7, 8), (9, 8), (4, 9), (6, 9), (8, 9))))
    p.dots("#F6D67A", (6 + beat % 2, 13), (7, 12 - beat % 3))
    p.box(0, 16, 14, 19, "#6B6A9C")
    p.box(3, 15, 3, 17, "#D9D5CC")
    p.dots("#D8453A", (3, 15))
    p.dots("#F0C75A", (8, 17), (11, 17))
    p.box(5, 22, 9, 24, "#34335A")


def _lantern(p: Pen) -> None:
    p.box(5, 0, 5, 2, "#B98631")
    p.oval(0, 3, 10, 12, "#D8453A")
    p.box(3, 2, 7, 3, "#E0B354")
    p.box(3, 12, 7, 12, "#E0B354")
    p.box(5, 4, 5, 11, "#F08A7F")
    p.box(5, 13, 5, 16, "#E0B354")


def _moon(p: Pen) -> None:
    p.oval(0, 0, 14, 14, "#F6D98B")
    p.oval(3, 3, 6, 6, "#E8C168")
    p.oval(8, 8, 11, 11, "#E8C168")
    p.oval(9, 3, 11, 5, "#E8C168")


def _pumpkin(p: Pen) -> None:
    p.box(6, 0, 8, 2, "#4F8F57")
    p.oval(0, 2, 14, 12, "#E9812F")
    p.oval(4, 2, 10, 12, "#F29A4B")
    p.shape("#5A2C10", (3, 6), (5, 6), (4, 4))
    p.shape("#5A2C10", (9, 6), (11, 6), (10, 4))
    p.box(4, 9, 10, 9, "#5A2C10")
    p.dots("#5A2C10", (3, 8), (11, 8))


def _tree(p: Pen, beat: int = 0) -> None:
    p.box(9, 24, 11, 28, "#8A5A38")
    for top, wide in ((13, 10), (8, 8), (3, 6)):
        p.shape("#3F7F55", (10, top - 2), (10 + wide, top + 10), (10 - wide, top + 10))
    lights = "#D8453A", "#F6D67A"
    p.dots(lights[beat % 2], (6, 21), (14, 19), (9, 15), (12, 11))
    p.dots(lights[1 - beat % 2], (13, 22), (7, 17), (11, 17), (8, 11), (4, 23), (16, 23))
    p.shape("#F6D67A", (10, 0), (12, 3), (8, 3))


_DRAW: dict[str, Callable[..., None]] = {
    "bed": _bed, "rug": _rug, "cushion": _cushion, "plant": _plant, "window": _window, "tank": _tank, "lamp": _lamp,
    "clock": _clock, "player": _player, "balls": _balls, "fridge": _fridge, "photo": _photo, "album": _album, **{t.id: _mural(t.id[6:]) for t in THINGS if t.id.startswith("mural_")}, "tent": _tent, "scope": _scope,
    "cards": _cards, "tiles": _tiles, "board": _board, "flag": _flag, "shelf": _shelf, "frame": _frame, "dice": _dice,
    "slot": _slot, "ledge": _ledge, "cabinet": _cabinet, "feast": _dinner, "cases": _cases, "lens": _lens, "mailbox": _mailbox, "trophy": _trophy, "medals": _medals, "arcade": _arcade, "lantern": _lantern, "moon": _moon,
    "pumpkin": _pumpkin, "tree": _tree}

#: 會動的家具有幾種樣子（`picture` 的 `beat`）；時鐘是十二小時、每五分鐘一種
BEATS = {"tank": 12, "window": 6, "arcade": 6, "tree": 2, "clock": 144, **{f"mural_{key}": 12 for key in ("snow", "sea", "garden", "deep")}}


def beat_of(thing_id: str, step: int, hour: int, minute: int) -> int:
    """現在是第幾種樣子；不會動的是 -1。`step` 大約半秒加 1。"""
    if thing_id == "clock":
        return hour % 12 * 12 + minute // 5
    return step // (12 if thing_id == "window" else 1) % BEATS[thing_id] if thing_id in BEATS else -1


@lru_cache(maxsize=512)
def picture(thing_id: str, beat: int = -1) -> Any:
    """一件家具（每格 1 點的 Pillow 圖，四邊多 1 格外框，空白切掉）。"""
    pen = Pen()
    _DRAW[thing_id](pen, *(() if beat < 0 else (beat,)))
    image = pen.outlined()
    return image.crop(image.getbbox())


@lru_cache(maxsize=None)
def room(wall_id: str) -> Any:
    """空房間（每格 1 點）。"""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (ROOM_W, ROOM_H))
    draw = ImageDraw.Draw(image)

    def fill(top: str, line: str, floor: str, grain: str) -> None:
        draw.rectangle((0, 0, ROOM_W, FLOOR), fill=top)
        draw.rectangle((0, FLOOR, ROOM_W, ROOM_H), fill=floor)
        draw.rectangle((0, FLOOR, ROOM_W, FLOOR), fill=line)
        for n in range(26):                                         # 地板上零星的紋路
            x, y = (n * 37 + 9) % ROOM_W, FLOOR + 4 + (n * 11) % (ROOM_H - FLOOR - 6)
            draw.rectangle((x, y, x + 3 + n % 3, y), fill=grain)

    if wall_id == "mint":
        fill("#E3EFE8", "#A9C7B8", "#E6D3B8", "#D3BB99")
        for x in range(0, ROOM_W, 12):
            draw.rectangle((x, 0, x + 5, FLOOR - 1), fill="#D3E6DB")
    elif wall_id == "night":
        fill("#2C3A5C", "#1E2843", "#56618A", "#4A5479")
        for n in range(48):
            draw.point(((n * 53 + 7) % ROOM_W, (n * 17 + 3) % (FLOOR - 3)), fill="#FFF3C4" if n % 4 else "#FFFFFF")
        draw.ellipse((140, 5, 150, 15), fill="#F6E3A1")
        draw.ellipse((143, 4, 152, 13), fill="#2C3A5C")
    elif wall_id == "wood":
        fill("#D9B48A", "#8A5A38", "#B98A5C", "#A5764A")
        for y in range(6, FLOOR, 7):
            draw.rectangle((0, y, ROOM_W, y), fill="#C59C6E")
    elif wall_id == "sea":
        fill("#CBE6F2", "#EFE0B8", "#EFDDB0", "#DDC690")
        draw.rectangle((0, 24, ROOM_W, FLOOR - 1), fill="#7DB9D6")
        for n in range(20):
            x, y = (n * 29 + 4) % ROOM_W, 26 + (n * 5) % 16
            draw.rectangle((x, y, x + 5, y), fill="#B4DBEB")
        draw.ellipse((14, 4, 32, 10), fill="#FFFFFF")
        draw.ellipse((22, 2, 40, 10), fill="#FFFFFF")
    elif wall_id == "snow":
        fill("#C9DAE8", "#FFFFFF", "#F4F8FB", "#DDE8F0")
        for x, tall in ((10, 20), (26, 13), (136, 16), (156, 22)):
            draw.polygon(((x, FLOOR - tall), (x + 7, FLOOR), (x - 7, FLOOR)), fill="#8FAFC0")
        for n in range(48):
            draw.point(((n * 41 + 5) % ROOM_W, (n * 13 + 2) % (FLOOR - 2)), fill="#FFFFFF")
    elif wall_id == "garden":
        fill("#CFE8F4", "#7FB36B", "#9CCB82", "#86B96F")
        for x, y, wide in ((30, 7, 16), (96, 11, 20), (140, 5, 14)):
            draw.ellipse((x, y, x + wide, y + 5), fill="#FFFFFF")
            draw.ellipse((x + 4, y - 2, x + wide - 5, y + 4), fill="#FFFFFF")
        for n in range(15):                                         # 一整排樹籬
            draw.ellipse((n * 12 - 6, 27 + n * 5 % 4, n * 12 + 10, 48), fill="#7DB573")
        draw.rectangle((0, 36, ROOM_W, FLOOR - 1), fill="#6BA566")
        for n in range(22):
            x, y = (n * 31 + 5) % ROOM_W, 32 + n * 7 % 11
            draw.rectangle((x, y, x + 1, y + 1), fill=("#F2B8C6", "#FFFFFF", "#F6D67A")[n % 3])
        for n in range(18):
            x, y = (n * 29 + 3) % ROOM_W, FLOOR + 4 + n * 7 % 22
            draw.point(((x, y), (x + 1, y - 1), (x + 2, y)), fill="#76AB62")
    elif wall_id == "deep":
        fill("#4E9CC4", "#C9B27E", "#E3D09C", "#CDB67E")
        for n, colour in enumerate(("#63AFD2", "#5AA6CB", "#4E9CC4", "#4390B9", "#3985AE")):
            draw.rectangle((0, n * 9, ROOM_W, n * 9 + 8), fill=colour)
        for x in (24, 70, 124):                                     # 從海面照下來的光
            draw.polygon(((x, 0), (x + 10, 0), (x + 2, FLOOR - 1), (x - 18, FLOOR - 1)), fill="#6CB6D6")
        for n, x in enumerate((6, 13, 44, 104, 111, 152, 160)):     # 海草
            for y in range(FLOOR - 9 - n * 5 % 12, FLOOR):
                sway = (0, 1, 1, 0, -1, -1)[(y + n) % 6]
                draw.rectangle((x + sway, y, x + sway + 1, y), fill="#3E8E6E" if n % 2 else "#4FA57C")
        for n in range(16):
            draw.point(((n * 43 + 9) % ROOM_W, n * 11 % (FLOOR - 6)), fill="#D5EEF7")
    elif wall_id == "forest":
        fill("#F3DCC6", "#C98D63", "#EFC6A4", "#DDA982")
        for n in range(19):                                         # 遠的淡、近的深，一根一根長出來
            x, near = 3 + n * 9 + n * 5 % 4, n % 3
            lean, wide = (-3, 2, 4, -2)[n % 4], (1, 2, 3)[near]
            for y in range(0, FLOOR):
                at = x + round(lean * (FLOOR - y) / FLOOR)
                draw.rectangle((at, y, at + wide - 1, y), fill=("#DDBFA6", "#B98A6C", "#7A5644")[near])
                if near == 2:
                    draw.point((at, y), fill="#9A735C")
            draw.ellipse((x - 3, FLOOR - 2, x + wide + 2, FLOOR + 2), fill="#C98D63" if near else "#E0B596")
    elif wall_id == "desert":
        fill("#FBE3BF", "#D9A273", "#F0C79D", "#DDAC80")
        draw.rectangle((0, 0, ROOM_W, 9), fill="#F9CFA4")
        draw.rectangle((0, 10, ROOM_W, 19), fill="#FBDAB2")
        draw.ellipse((126, 5, 138, 17), fill="#FFF6D6")
        for x, y, wide, colour in ((-30, 28, 90, "#EFC79B"), (90, 26, 100, "#EDC294"), (30, 32, 100, "#E8B887"), (-20, 37, 70, "#E2AE7C"), (110, 36, 90, "#E2AE7C")):
            draw.ellipse((x, y, x + wide, y + 34), fill=colour)
        draw.rectangle((0, FLOOR + 1, ROOM_W, ROOM_H), fill="#F0C79D")
        for n in range(14):                                         # 風吹出來的紋，也是掌紋
            x, y = (n * 41 + 6) % ROOM_W, FLOOR + 5 + n * 7 % 21
            draw.rectangle((x, y, x + 7, y), fill="#DDAC80")
            draw.rectangle((x + 8, y + 1, x + 12, y + 1), fill="#DDAC80")
    else:
        fill("#F8E9DF", "#D9AE97", "#EFCDB9", "#E0B49C")
        for n in range(84):                                         # 淡淡的毛孔花紋
            draw.point((4 + n % 14 * 12 + n // 14 % 2 * 6, 3 + n // 14 * 5), fill="#EFD8CB")
        for x, lean in ((7, 4), (161, -5), (150, -3)):                # 毛囊裡的毛
            draw.line((x, FLOOR + 1, x + lean, 8 + abs(lean) * 2), fill="#8A6251", width=1)
    return image


# ── 光線（只改看起來的樣子，和規則無關）──────────────────────────────

DAY, DUSK, NIGHT = "day", "dusk", "night"
NEAR = "near"                                                       # 晚上，但旁邊有燈
_TINT = {DUSK: (255, 228, 204), NIGHT: (158, 144, 166), NEAR: (244, 214, 186)}
_SKY = {DUSK: {"#A8D3EA": "#F2B391", "#FFFFFF": "#FBDCC6", "#FFE08A": "#F0874A"}, NIGHT: {"#A8D3EA": "#2F3F66", "#FFFFFF": "#46587F", "#FFE08A": "#F6E3A1"}}
OUTDOORS = {"sea", "snow", "night", "garden", "deep", "forest", "desert"}
_REACH = {"lamp": 46, "tree": 40, "lantern": 40, "moon": 32, "arcade": 26, "tank": 26, "pumpkin": 26, "feast": 22}
_SHINES = {"lamp": 7, "lantern": 8, "tank": 8, "tree": 14, "arcade": 10, "moon": 7, "pumpkin": 7, "feast": 4}       # 晚上會發光的；光的中心在上面算下來第幾格


def light_at(hour: int) -> str:
    return DAY if 6 <= hour < 17 else DUSK if 17 <= hour < 19 else NIGHT


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def tinted(image: Any, light: str) -> Any:
    """傍晚偏暖、晚上變暗；透明的地方不變。"""
    from PIL import Image, ImageChops
    if light not in _TINT:
        return image
    out = ImageChops.multiply(image.convert("RGB"), Image.new("RGB", image.size, _TINT[light]))
    if image.mode == "RGBA":
        out.putalpha(image.getchannel("A"))
    return out


@lru_cache(maxsize=512)
def lit_picture(thing_id: str, light: str, beat: int = -1, season: str = "") -> Any:
    """一件家具在這個時候的樣子（`season` 見 `seasons.scene`），連同影子（下面多一列，見 `grounded`）。"""
    image = picture(thing_id, beat)
    if season and thing_id == "bed":
        image = seasons.furnish(thing_id, image, season, {}, beat)
    if thing_id == "window" and light in _SKY:
        from PIL import Image
        inside = image
        for old, new in _SKY[light].items():
            glass = Image.new("L", image.size)
            glass.putdata([255 * (inside.getpixel((n % image.width, n // image.width)) == (*_rgb(old), 255)) for n in range(image.width * image.height)])
            image = Image.composite(Image.new("RGBA", image.size, new), image, glass)
    elif light != DAY and (thing_id not in _SHINES or thing_id == "feast"):
        image = tinted(image, light)
    if season and thing_id == "window":
        image = seasons.furnish(thing_id, image, season, _SKY.get(light, {}), beat)
    return hung(image) if BY_ID[thing_id].wall else image if thing_id == "rug" else grounded(image)


def grounded(image: Any) -> Any:
    """站在地上的東西：腳邊一道淡淡的影子，圖的大小不變。"""
    from PIL import Image, ImageDraw
    feet = image.crop((0, max(0, image.height - 3), image.width, image.height)).getbbox()
    if feet is None:
        return image
    out = Image.new("RGBA", image.size)
    ImageDraw.Draw(out).ellipse((feet[0] - 1, image.height - 3, feet[2], image.height + 1), fill=(60, 34, 26, 62))
    out.alpha_composite(image)
    return out


def hung(image: Any) -> Any:
    """掛在牆上的東西：影子往右下偏一格，圖的大小不變。"""
    from PIL import Image
    out = Image.new("RGBA", image.size)
    shade = Image.new("RGBA", image.size, (60, 34, 26, 60))
    out.paste(shade, (1, 1), image.getchannel("A"))
    out.alpha_composite(image)
    return out


@lru_cache(maxsize=None)
def lit_room(wall_id: str, light: str) -> Any:
    """空房間加上光：牆面上亮下暗、踢腳板、地板的木紋由遠到近，角落暗一點。"""
    from PIL import Image, ImageDraw
    image = tinted(room(wall_id), light if wall_id != "night" else DAY).convert("RGBA")
    veil = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(veil)
    for n in range(4):                                              # 牆：一階一階往下變暗，和像素圖同一種畫法
        draw.rectangle((0, FLOOR - 16 + n * 4, ROOM_W, FLOOR - 1), fill=(70, 40, 30, 5 + n * 5))
    for n in range(4):                                              # 兩邊的角落
        for x0, x1 in ((0, 11 - n * 3), (ROOM_W - 12 + n * 3, ROOM_W)):
            draw.rectangle((x0, 0, x1, FLOOR - 1), fill=(70, 40, 30, 4 + n * 3))
    if wall_id not in OUTDOORS:
        bright = 1.0 if light == DAY else .7 if light == DUSK else .4
        if wall_id != "wood":                                       # 腰板：一片一片的木板，上面一道亮邊
            draw.rectangle((0, FLOOR - 13, ROOM_W, FLOOR - 1), fill=(120, 74, 52, 26))
            draw.rectangle((0, FLOOR - 13, ROOM_W, FLOOR - 13), fill=(255, 255, 255, round(170 * bright)))
            for x in range(6, ROOM_W, 13):
                draw.rectangle((x, FLOOR - 12, x, FLOOR - 4), fill=(90, 50, 35, 44))
                draw.rectangle((x + 1, FLOOR - 12, x + 1, FLOOR - 4), fill=(255, 255, 255, round(60 * bright)))
        draw.rectangle((0, FLOOR - 3, ROOM_W, FLOOR - 1), fill=(255, 255, 255, round(100 * bright)))      # 踢腳板
        draw.rectangle((0, FLOOR - 3, ROOM_W, FLOOR - 3), fill=(255, 255, 255, round(160 * bright)))
        for n, (y, tall) in enumerate(((FLOOR + 5, 5), (FLOOR + 12, 7), (FLOOR + 20, 8), (ROOM_H, 8))):       # 木板的縫：越近的越寬
            draw.rectangle((0, y, ROOM_W, y), fill=(90, 50, 35, 46))
            draw.rectangle((0, y + 1, ROOM_W, y + 1), fill=(255, 255, 255, round(38 * bright)))
            for x in range(11 + n * 17 % 29, ROOM_W, 34 + n * 5):
                draw.rectangle((x, y - tall + 1, x, y - 1), fill=(90, 50, 35, 46))
    for n in range(3):                                              # 牆腳下的地板比較暗
        draw.rectangle((0, FLOOR + 1, ROOM_W, FLOOR + 1 + n), fill=(70, 40, 30, 16))
    draw.rectangle((0, ROOM_H - 9, ROOM_W, ROOM_H), fill=(255, 255, 255, 18))
    image.alpha_composite(veil)
    return image.convert("RGB")


_GRID = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)       # 4×4 的網點：一格一格疏開，不用半透明的圓


@lru_cache(maxsize=None)
def glow(thing_id: str, light: str, hour: int = 12) -> tuple[Any, int] | None:
    """這件家具照出來的光：（圖, 光的中心在家具最下面往上幾格）。白天的窗戶是地上的陽光，跟著時間由左走到右，圖最上面是第 `FLOOR + 2` 列、高度記成 -1。"""
    from PIL import Image, ImageDraw
    if thing_id == "window" and light != NIGHT:
        image = Image.new("RGBA", (64, 22))
        draw = ImageDraw.Draw(image)
        warm = (255, 249, 206, 185) if light == DAY else (255, 164, 92, 140)
        lean = round((max(7, min(18, hour)) - 12.5) * 2.6)                  # 早上往左斜，下午往右斜
        for top, bottom in ((0, 7), (9, 18)):                               # 四格玻璃，中間是窗框的影子
            for left in (22, 32):
                draw.polygon([(round(left + x + lean * y / 18), y) for x, y in ((0, top), (8, top), (8, bottom), (0, bottom))], fill=warm)
        return image, -1
    if light == DAY or thing_id not in _SHINES:
        return None
    big = _REACH[thing_id]
    image = Image.new("RGBA", (big * 2 + 1, big * 2 + 1))
    strong, dots = 1.0 if light == NIGHT else .45, []
    for y in range(-big, big + 1):
        for x in range(-big, big + 1):
            near = max(0.0, 1 - math.hypot(x, y) / big) * 6
            step = int(near) + ((near - int(near)) * 16 > _GRID[(y % 4) * 4 + x % 4])       # 六階，階和階之間用網點過渡
            dots.append((255, 196, 118, round(min(step, 6) * 21 * strong)))
    image.putdata(dots)
    return image, BY_ID[thing_id].size[1] + 2 - _SHINES[thing_id]


def glow_spot(thing_id: str, light: str, x: int, y: int, hour: int = 12) -> tuple[Any, int, int] | None:
    """光畫在哪裡：（圖, 左, 上）。`x`、`y` 是家具中間和最下面那一格。"""
    shine = glow(thing_id, light, hour if thing_id == "window" else 12)
    if shine is None:
        return None
    image, up = shine
    return image, x - image.width // 2, FLOOR + 2 if up < 0 else y + 2 - up - image.height // 2


def near_light(items: Any, x: int, y: int, light: str) -> str:
    """晚上放在燈旁邊的東西照得到光。"""
    if light != NIGHT:
        return light
    for name, at, bottom in items:
        if name in _SHINES and math.hypot(x - at, y - 8 - (bottom + 2 - (BY_ID[name].size[1] + 2 - _SHINES[name]))) < _REACH[name] * .62:
            return NEAR
    return NIGHT
