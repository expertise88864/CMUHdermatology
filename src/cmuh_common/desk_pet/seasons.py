"""一年裡會變的小地方：窗外、小床的被子、捲著睡時蓋什麼（使用者 2026-12-28）。

只看日期，不連網路。只在那幾天會演的小事在 `season_acts`。
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Any

from . import festivals
from .trip_seasons import season

RAIN = "rain"                                               # 梅雨：五月中到六月中
MOON = "full"                                               # 中秋前一週到當天，窗外的月亮特別大
QUILT, MAT = "quilt", "mat"

_COVER = {"spring": "#A9CBA0", RAIN: "#A9CBA0", "summer": "#C9DDD6", "autumn": "#D8A066", MOON: "#D8A066", "winter": "#C4685F"}
_SPOTS = {"spring": "#F4E3E4", RAIN: "#F4E3E4", "autumn": "#C58646", MOON: "#C58646", "winter": "#F0D9C4"}


def scene(today: date) -> str:
    """現在的窗外：春、梅雨、夏、秋、中秋、冬。"""
    if festivals.active_holiday(today) == "moon":
        return MOON
    if (5, 15) <= (today.month, today.day) <= (6, 15):
        return RAIN
    return season(today)


def cover(today: date) -> str:
    """看診中捲著睡：冬天蓋小被子，夏天睡涼蓆。"""
    return {"winter": QUILT, "summer": MAT}.get(season(today), "")


# ── 小窩 ──────────────────────────────────────────────────────────────

def bedcover(which: str, x: int) -> str:
    """小床被子這一欄的顏色；沒有指定季節是原本的藍色。"""
    return _SPOTS[which] if which in _SPOTS and x % 5 == 1 else _COVER.get(which, "#8FB3CF")


def _rgb(colour: str) -> tuple[int, int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16), 255


def furnish(name: str, image: Any, which: str, sky: dict[str, str], beat: int) -> Any:
    """小床換被子、窗外換風景；`sky` 是這個時候玻璃、雲、太陽各變成什麼顏色。其他家具照舊。"""
    draw = {"bed": _bed, "window": _window}.get(name)
    if not which or draw is None:
        return image
    out = image.copy()
    draw(out, which, sky, max(0, beat))
    return out


def _bed(image: Any, which: str, _sky: dict[str, str], _beat: int) -> None:
    px, blue = image.load(), _rgb("#8FB3CF")
    for y in range(image.height):
        for x in range(image.width):
            if px[x, y] == blue:
                px[x, y] = _rgb(bedcover(which, x) if y % 2 else _COVER[which])


def _window(image: Any, which: str, sky: dict[str, str], beat: int) -> None:
    px = image.load()
    glass, cloud, sun = (_rgb(sky.get(c, c)) for c in ("#A8D3EA", "#FFFFFF", "#FFE08A"))
    seen = {(x, y) for y in range(image.height) for x in range(image.width) if px[x, y] in (glass, cloud, sun)}
    dark = sum(glass[:3]) < 330

    def put(x: int, y: int, colour: str) -> None:
        if (x, y) in seen:
            px[x, y] = _rgb(colour)
    if which == RAIN:
        for x, y in seen:
            px[x, y] = _rgb(("#3B465C" if dark else "#B7C6CC") if y < 9 else ("#46536B" if dark else "#CBD6D8"))
        for n in range(12):
            x, y = 2 + n * 5 % 16, 1 + (n * 7 + beat * 3) % 15
            put(x, y, "#9FB6C6" if dark else "#7F9DB0")
            put(x, y + 1, "#9FB6C6" if dark else "#7F9DB0")
        return
    if which == MOON and dark:
        for x, y in seen:
            px[x, y] = glass if (x - 12.5) ** 2 + (y - 6.5) ** 2 > 14 else _rgb("#FFF0B8")
        return
    if which == "winter":
        for x, y in seen:
            if px[x, y] == glass:
                px[x, y] = _rgb("#2C3B5E" if dark else "#BFD0DE")
            if y > 14:
                px[x, y] = _rgb("#C9D5E8" if dark else "#FFFFFF")
        spots, colours = 9, ("#FFFFFF",)
    elif which == "spring":
        spots, colours = 6, ("#F39AB3", "#F9C6D2")
        for x, y in ((4, 15), (5, 14), (12, 15), (13, 15), (13, 14)):
            put(x, y, "#F39AB3")
    elif which == "summer":
        for dx, dy in ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (1, -1), (2, -1), (3, -1), (2, -2), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1)):
            put(3 + dx, 13 + dy, sky.get("#FFFFFF", "#FFFFFF"))
        return
    else:                                                   # 秋天，還有中秋的白天
        spots, colours = 6, ("#C9571F", "#E39A3B")
    for n in range(spots):
        put(3 + n * 5 % 13, 2 + (n * 7 + beat) % 13, colours[n % len(colours)])


# ── 捲著睡時蓋的 ──────────────────────────────────────────────────────

COLOURS = {"+": "#c4685f", "=": "#a9534d", "*": "#f0d9c4", "~": "#cfc48e", "^": "#a89c66"}       # 不和衣服、食物的字元撞在一起


@lru_cache(maxsize=1)
def mat() -> tuple[tuple[int, int, str], ...]:
    """涼蓆：貼著地面的一長條。"""
    return tuple((x, y, "^" if y == 30 or x % 4 == 0 else "~") for x in range(4, 37) for y in (29, 30))
