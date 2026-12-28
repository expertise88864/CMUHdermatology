"""季節明信片的天氣：換天空、整張調一點顏色，再加上雲、雨、花瓣、落葉、雪。純畫圖，不碰 Tk。

不重畫原本那一張：`trip_art` 照常畫，畫到小蟎以前叫一次 `dress`。這時天空和地都有了、牠還沒進來，
所以加上去的東西都在牠後面，不會蓋到臉。哪裡是地、哪裡是水，直接從畫好的格子看。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any, NamedTuple

from .trip_page import BEIGE, DAWN, DAY, DUSK, MILK, TALL, WIDE, Page

_RGB = tuple[int, int, int]
_PLAIN = {(int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)) for c in (*DAY, *MILK, *DAWN, *DUSK, *BEIGE)}


class Air(NamedTuple):
    sky: tuple[str, str, str]
    tint: str                                               # 整張往這個顏色靠
    much: float
    wear: dict[str, str] = {}                               # 牠那一格沒穿東西時，加這一件


AIRS = {
    "petals": Air(("#c3e4ee", "#dff0ee", "#fbecef"), "#ffd9dc", .08),
    "drizzle": Air(("#a9bfc4", "#c2d2d1", "#dbe4de"), "#9fb9b4", .2),
    "sun": Air(("#5fb4e6", "#8fcff0", "#cdebf7"), "#ffe9a6", .1),
    "storm": Air(("#4d5f7a", "#6b7f97", "#94a5b3"), "#56688a", .32),
    "leaves": Air(("#f0aa72", "#f7cc97", "#fdebcb"), "#e8974a", .16),
    "moon": Air(("#232a55", "#3b3f74", "#6a5f8f"), "#3a3a70", .42),
    "snow": Air(("#a9bccd", "#c8d6e1", "#e6edf2"), "#c3d5e6", .24, {"acc": "scarf"}),
    "stars": Air(("#131c3c", "#1f2c56", "#33457a"), "#26386e", .5, {"acc": "scarf"}),
}


def rgb(colour: str) -> _RGB:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def tone(air: Air) -> Callable[[_RGB], _RGB]:
    to, k = rgb(air.tint), air.much

    def mix(c: _RGB) -> _RGB:
        return round(c[0] + (to[0] - c[0]) * k), round(c[1] + (to[1] - c[1]) * k), round(c[2] + (to[2] - c[2]) * k)
    return mix


class _Scene:
    """畫好的那一張裡，哪裡是天空、哪裡是地面。"""

    def __init__(self, page: Page, air: Air) -> None:
        self.page = page
        self.px: Any = page.image.load()
        skies = {rgb(c) for c in air.sky}
        for x in range(WIDE):                               # 有幾張自己又塗了一塊天空：一起換掉
            for y in range(TALL):
                if self.px[x, y][:3] in _PLAIN:
                    self.px[x, y] = (*rgb(air.sky[min(2, y // (page.land // 3))]), 255)
        solid = {(x, y) for x in range(WIDE) for y in range(TALL) if self.px[x, y][:3] not in skies}
        self.land = self._grow({(x, TALL - 1) for x in range(WIDE)} & solid, solid)
        rest = solid - self.land                            # 飄在天上的：太陽、雲拿掉，換這個季節的；小東西留著
        while rest:
            piece = self._grow({next(iter(rest))}, rest)
            rest -= piece
            if len(piece) >= 14 and min(self.px[q][0] for q in piece) >= 205:
                for x, y in piece:
                    self.px[x, y] = (*rgb(air.sky[min(2, y // (page.land // 3))]), 255)
            else:
                self.land |= piece
        self.top = [next((y for y in range(TALL) if (x, y) in self.land), TALL) for x in range(WIDE)]

    @staticmethod
    def _grow(start: set[tuple[int, int]], among: set[tuple[int, int]]) -> set[tuple[int, int]]:
        seen, todo = set(start), list(start)
        while todo:
            x, y = todo.pop()
            for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if spot in among and spot not in seen:
                    seen.add(spot)
                    todo.append(spot)
        return seen

    def sky(self, x: int, y: int) -> bool:
        return 0 <= x < WIDE and 0 <= y < TALL and (x, y) not in self.land

    def skin(self, x: int, y: int) -> bool:
        """能長草、積葉子的地：皮膚色的，不是水、不是毛、不是牌子。"""
        if not (0 <= x < WIDE and 0 <= y < TALL) or (x, y) not in self.land:
            return False
        r, g, b, *_ = self.px[x, y]
        return bool(r > 150 and r >= g > b and r - b > 30)

    def put(self, x: int, y: int, colour: str, where: Callable[[int, int], bool]) -> None:
        if where(x, y):
            self.px[x, y] = (*rgb(colour), 255)


def dress(page: Page, name: str, seed: str) -> None:
    """把畫到一半的明信片換成那個天氣。"""
    air, rng = AIRS[name], random.Random(seed)
    scene = _Scene(page, air)
    mix = tone(air)
    skin = {(x, y) for x, y in scene.land if scene.skin(x, y)}
    for x, y in scene.land:
        scene.px[x, y] = (*mix(scene.px[x, y][:3]), 255)
    page.tone = mix                                         # 之後才畫的（牠前面的東西）也跟著調
    _DRAW[name](scene, skin, rng)


def _scatter(rng: random.Random, n: int, low: int, high: int) -> list[tuple[int, int]]:
    """平均散開的 `n` 個點：一格一格輪著放，不會擠在一起。"""
    step = WIDE / n
    return [(int(step * k + rng.uniform(.1, .9) * step), rng.randrange(low, high)) for k in rng.sample(range(n), n)]


def _cloud(s: _Scene, x: int, y: int, k: float, light: str, low: str) -> None:
    for grown, colour in ((0.0, low), (-.9, light)):
        for dx, dy, r in ((-6, 1, 3.2), (-2, -2, 4), (3, -1, 4.4), (7, 1.4, 2.8)):
            cx, cy, rr = x + dx * k, y + dy * k + grown * .7, r * k + grown
            for yy in range(int(cy - rr) - 1, int(cy + rr) + 2):
                for xx in range(int(cx - rr) - 1, int(cx + rr) + 2):
                    if (xx - cx) ** 2 + (yy - cy) ** 2 <= rr * rr and yy <= y + 2 * k:
                        s.put(xx, yy, colour, s.sky)


def _round(s: _Scene, x: int, y: int, r: float, colour: str) -> None:
    for yy in range(int(y - r) - 1, int(y + r) + 2):
        for xx in range(int(x - r) - 1, int(x + r) + 2):
            if (xx - x) ** 2 + (yy - y) ** 2 <= r * r:
                s.put(xx, yy, colour, s.sky)


def _open(s: _Scene, wide: int = 9) -> int:
    """天空哪裡最空：放月亮、太陽的中間那一欄。"""
    return max(range(wide // 2 + 2, WIDE - wide // 2 - 2), key=lambda x: (sum(s.sky(xx, y) for xx in range(x - wide // 2, x + wide // 2 + 1) for y in range(3, 14)), x))


def _petals(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    for n, (x, y) in enumerate(_scatter(rng, 13, 2, 27)):
        s.put(x, y, "#f58fae", s.sky)
        s.put(x + 1, y + n % 2, "#fbc3d2", s.sky)
    _ground(s, skin, rng, 9, (("#f7a8bd",), ("#f7a8bd", "#fbc9d6")))
    _sprouts(s, skin, rng)


def _sprouts(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    """地上冒出來的小草，有幾棵開花。"""
    tops = [x for x in range(3, WIDE - 3) if (x, s.top[x]) in skin and s.top[x] >= 24 and abs(s.top[x] - s.top[x - 1]) < 2]
    chosen: list[int] = []
    for x in rng.sample(tops, len(tops)):
        if len(chosen) < 6 and all(abs(x - o) >= 5 for o in chosen):
            chosen.append(x)
    for n, x in enumerate(chosen):
        y = s.top[x]
        for dx, dy, colour in ((0, -1, "#5b9a58"), (0, -2, "#76b56b"), (-1, -2, "#76b56b"), (1, -1, "#4d8a4e")):
            s.put(x + dx, y + dy, colour, lambda *_: True)
        if n % 2 == 0:
            for dx, dy, colour in ((0, -4, "#ffffff"), (-1, -3, "#ffffff"), (1, -3, "#ffffff"), (0, -3, "#f6c445")):
                s.put(x + dx, y + dy, colour, lambda *_: True)


def _ground(s: _Scene, skin: set[tuple[int, int]], rng: random.Random, n: int, kinds: tuple[tuple[str, ...], ...]) -> None:
    """落在地上的：每一種是橫的幾格顏色。"""
    spots = sorted((x, y) for x, y in skin if y >= s.top[x] and y > 24)
    taken: list[tuple[int, int]] = []
    for x, y in rng.sample(spots, len(spots)):
        if len(taken) >= n:
            return
        if all(abs(x - a) + abs(y - b) >= 6 for a, b in taken):
            taken.append((x, y))
            for dx, colour in enumerate(kinds[len(taken) % len(kinds)]):
                if (x + dx, y) in skin:
                    s.px[x + dx, y] = (*rgb(colour), 255)


def _rain(s: _Scene, rng: random.Random, n: int, long: int, colour: str) -> None:
    for x, y in (*_scatter(rng, n, 0, 13), *_scatter(rng, n, 12, 28)):
        for k in range(long):
            s.put(x - k // 2, y + k, colour, lambda xx, yy: 0 <= xx < WIDE and yy < 33)


def _drizzle(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    for x, y, k in ((9, 4, 1.0), (27, 3, 1.15), (43, 5, .9)):
        _cloud(s, x, y, k, "#d5dedd", "#b4c3c5")
    _rain(s, rng, 9, 3, "#e9f3f2")
    _sprouts(s, skin, rng)
    _splash(s, rng, "#8fb0b5", "#c9dcdd")


def _splash(s: _Scene, rng: random.Random, water: str, light: str) -> None:
    """地上的小水窪。"""
    for x, y, wide in ((3, 38, 7), (37, 36, 8), (20, 40, 6)):
        for dx in range(wide):
            s.put(x + dx, y, water, lambda *_: True)
            if 0 < dx < wide - 1:
                s.put(x + dx, y - 1, light if dx < wide // 2 else water, lambda *_: True)


def _storm(s: _Scene, _skin: set[tuple[int, int]], rng: random.Random) -> None:
    for x, y, k in ((6, 4, 1.2), (24, 3, 1.4), (42, 4, 1.25)):
        _cloud(s, x, y, k, "#5a6b84", "#3c4b64")
    at = _open(s)
    for dx, y in ((1, 8), (0, 9), (0, 10), (-1, 11), (1, 11), (0, 11), (1, 12), (0, 13), (0, 14), (-1, 15)):
        s.put(at + dx, y, "#ffe58a", s.sky)
    _rain(s, rng, 13, 5, "#c4d6e6")
    _splash(s, rng, "#7d95b3", "#b9cbdd")


def _sun(s: _Scene, _skin: set[tuple[int, int]], _rng: random.Random) -> None:
    at = _open(s)
    _round(s, at, 8, 5.6, "#fff0a8")
    _round(s, at, 8, 4.2, "#fffbe2")
    for dx, dy in ((0, -8), (8, 0), (-8, 0), (6, -6), (-6, -6), (6, 6), (-6, 6), (0, 8)):
        s.put(at + dx, 8 + dy, "#fff0a8", s.sky)
    side = 9 if at > WIDE // 2 else 39
    _cloud(s, side, 21, 1.15, "#ffffff", "#cfe6f2")
    _cloud(s, side + (3 if side < 24 else -3), 15, .95, "#ffffff", "#e3f1f8")


def _leaves(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    for n, (x, y) in enumerate(_scatter(rng, 12, 2, 27)):
        dark, light = (("#a8451f", "#d9702c"), ("#b5661c", "#eda73a"))[n % 2]
        for dx, dy, colour in ((0, 0, light), (1, 0, dark), (n % 2, 1, dark)):
            s.put(x + dx, y + dy, colour, s.sky)
    _ground(s, skin, rng, 15, (("#c9571f", "#e08a35"), ("#a8451f", "#c9571f", "#e0a03a"), ("#d98a2a",)))


def _moon(s: _Scene, _skin: set[tuple[int, int]], rng: random.Random) -> None:
    for x, y in _scatter(rng, 9, 2, 20):
        s.put(x, y, "#cfc9ee", s.sky)
    at = _open(s)
    _round(s, at, 9, 6.6, "#6f6794")
    _round(s, at, 9, 5.4, "#fff1bd")
    for dx, dy in ((-2, -2), (-1, -2), (2, 1), (-1, 2), (0, 2), (-2, -1)):
        s.put(at + dx, 9 + dy, "#eed68f", s.sky)
    water = [(x, y) for x, y in s.land if y > 26 and s.px[x, y][2] > s.px[x, y][0] + 25]
    if len(water) > 80:                                     # 有水的地方，水裡也有一個
        middle, low = sum(x for x, _y in water) // len(water), sum(y for _x, y in water) // len(water)
        for dy, wide in ((-2, 2), (-1, 4), (0, 3), (1, 4), (2, 2)):
            for dx in range(-wide + dy % 2, wide):
                s.put(middle + dx, low + dy, "#e6dcb4", lambda x, y: (x, y) in s.land)


def _white(s: _Scene, skin: set[tuple[int, int]], light: str, low: str) -> None:
    """積雪：每一欄最上面蓋一層，皮膚的地方厚一點。水上不積。"""
    for x in range(WIDE):
        y = s.top[x]
        if y >= TALL or y <= 1:
            continue
        r, g, b, *_ = s.px[x, y]
        if b > r + 12:
            continue
        deep = 1 + ((x, y) in skin) + ((x, y) in skin and x * 7 % 5 < 2)
        for k in range(deep):
            s.put(x, y + k, light if k < deep - 1 or deep == 1 else low, lambda *_: True)


def _snow(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    _white(s, skin, "#ffffff", "#dbe6ef")
    _ground(s, {q for q in skin if q[1] > s.top[q[0]] + 3}, rng, 8, (("#f4f8fb", "#ffffff", "#f4f8fb"), ("#ffffff", "#e6eef4")))
    for n, (x, y) in enumerate(_scatter(rng, 20, 1, 29)):
        s.put(x, y, "#ffffff", s.sky)
        if n % 5 == 0:
            for dx, dy in ((1, 0), (0, 1), (1, 1)):
                s.put(x + dx, y + dy, "#ffffff", s.sky)


def _stars(s: _Scene, skin: set[tuple[int, int]], rng: random.Random) -> None:
    for n, (x, y) in enumerate((*_scatter(rng, 14, 2, 13), *_scatter(rng, 8, 12, 26))):
        s.put(x, y, "#fff3b8" if n % 3 else "#dfe8ff", s.sky)
        if n % 7 == 0:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                s.put(x + dx, y + dy, "#8e97c8", s.sky)
    _white(s, skin, "#c9d5f0", "#97a7d0")


_DRAW: dict[str, Callable[[_Scene, set[tuple[int, int]], random.Random], None]] = {
    "petals": _petals, "drizzle": _drizzle, "sun": _sun, "storm": _storm, "leaves": _leaves, "moon": _moon, "snow": _snow, "stars": _stars,
}


def wearing(name: str, outfit: dict[str, Any]) -> dict[str, Any]:
    """冷的時候圍上圍巾；那一格你已經幫牠穿了東西就不換。"""
    return {k: v for k, v in AIRS[name].wear.items() if not outfit.get(k)}
