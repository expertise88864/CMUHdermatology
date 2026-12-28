"""圖鑑每一格的畫片：各自的背景、最好看的姿勢，分組，和「第一次是誰」（使用者 2026-12-28）。

以前每一格都是同一個姿勢放在白底上，只差顏色。現在一種一個小場景，遠遠看就分得出來。只畫圖和算字，不碰 Tk。
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from typing import Any

from . import catalog, furniture, nest, newcomers, showcase
from .sprites import Look

WIDE, TALL = 40, 32                                         # 畫片幾格寬、高
_FLOOR = 26                                                 # 地面從第幾列開始
_FEET = 29
_GREY = "#cfc9c1"                                           # 還沒拿到的底色

#: 品種 →（姿勢, 表情, 場景）
_SHOW: dict[str, tuple[str, str, str]] = {
    "cream": ("", "normal", "hills"), "brevis": ("sit", "normal", "hills"), "matcha": ("sit", "happy", "leaves"), "mint": ("stand", "happy", "leaves"),
    "grape": ("", "happy", "hills"), "sesame": ("sit", "normal", "table"), "cocoa": ("curl", "sleep", "table"), "strawberry": ("shy", "normal", "flowers"),
    "tiger": ("stretch", "happy", "grass"), "sunny": ("stretch", "happy", "sun"), "night": ("sit", "normal", "stars"), "gold": ("stand", "happy", "sparks"),
    "cow": ("", "normal", "grass"), "cloud": ("curl", "sleep", "sky"), "redpacket": ("stand", "happy", "lights"), "ghost": ("", "wow", "stars"),
    "snow": ("stand", "normal", "snow"), "lanternmite": ("sit", "happy", "lights"), "heartmite": ("shy", "normal", "hearts"), "zongmite": ("sit", "normal", "table"),
    "moonmite": ("sit", "normal", "moon"), "rainbow": ("", "happy", "sky"), "snail": ("", "normal", "grass"), "dino": ("", "happy", "hills"),
    "squirrel": ("sit", "happy", "leaves"), "robot": ("stand", "happy", "grid"), "whale": ("", "happy", "waves"), "mushroom": ("sit", "normal", "grass"),
    "cactus": ("", "normal", "dunes"), "butterfly": ("sit", "happy", "flowers"), "icecream": ("sit", "happy", "sun"), "deer": ("sit", "normal", "fall"),
}
_TURNS = (("", "happy"), ("sit", "normal"), ("stand", "happy"), ("curl", "sleep"), ("stretch", "happy"), ("belly", "happy"), ("shy", "normal"))


def favourite(variety: str) -> Look:
    pose, mood, _scene = _SHOW.get(variety, ("", "normal", "hills"))
    return Look(catalog.ADULT, variety, mood, pose=pose)


def turned(look: Look, n: int) -> Look:
    """點大圖換姿勢：第 `n` 次是哪一個；0 是原來的，轉一輪回到原來的。"""
    others = [(pose, mood) for pose, mood in _TURNS if pose != look.pose]
    n %= len(others) + 1
    return look if not n else replace(look, pose=others[n - 1][0], mood=others[n - 1][1])


# ── 背景 ──────────────────────────────────────────────────────────────

def _mix(colour: tuple[int, ...], keep: float, other: tuple[int, ...] = (255, 255, 255)) -> tuple[int, int, int]:
    r, g, b = (round(a * keep + o * (1 - keep)) for a, o in zip(colour[:3], other, strict=False))
    return r, g, b


def _rgb(colour: str) -> tuple[int, int, int]:
    r, g, b = bytes.fromhex(colour[1:])
    return r, g, b


_DOTS = ((4, 5), (11, 9), (18, 3), (27, 7), (35, 4), (7, 16), (33, 14), (22, 12), (37, 20), (2, 22))
_BITS = {                                                   # 飄在背景裡的小圖案
    "stars": ("..1..", ".111.", "..1.."), "snow": ("1.1", ".1.", "1.1"), "hearts": ("1.1", "111", ".1."), "fall": ("1.1", "111", "111", ".1."), "leaves": (".11", "111", "11."),
    "flowers": (".1.", "121", ".1."), "sparks": ("..1..", "..1..", "11211", "..1..", "..1.."), "lights": ("11", "11"), "grid": ("1",)}


@lru_cache(maxsize=64)
def scene(kind: str, tint: str) -> Any:
    """一張空的畫片：淡淡的品種顏色，加上一種很淺的圖案。"""
    from PIL import Image, ImageDraw
    base = _rgb(tint)
    back, mark, ground, line = _mix(base, .22), _mix(base, .42), _mix(base, .48), _mix(base, .7)
    image = Image.new("RGBA", (WIDE, TALL), back)
    draw = ImageDraw.Draw(image)
    if kind == "hills":
        draw.ellipse((-8, 15, 20, 45), fill=mark)
        draw.ellipse((17, 18, 48, 48), fill=_mix(base, .34))
    elif kind == "dunes":
        draw.polygon([(0, 26), (10, 15), (24, 26)], fill=mark)
        draw.polygon([(16, 26), (30, 18), (44, 26)], fill=_mix(base, .34))
        draw.ellipse((29, 3, 35, 9), fill="#fff6dc")
    elif kind == "waves":
        for row, y in enumerate((8, 14, 20)):
            for x in range(-(row * 3 % 8), WIDE, 8):
                draw.arc((x, y, x + 7, y + 5), 180, 360, fill=mark)
    elif kind == "sky":
        for x, y in ((3, 6), (25, 3), (29, 14)):
            draw.ellipse((x, y, x + 9, y + 4), fill="#ffffff")
            draw.ellipse((x + 2, y - 2, x + 7, y + 3), fill="#ffffff")
    elif kind in ("sun", "moon"):
        draw.ellipse((26, 2, 36, 12), fill="#fff3c4" if kind == "sun" else "#fffdf2", outline=mark)
        if kind == "sun":
            for x0, y0, x1, y1 in ((31, 14, 31, 16), (23, 7, 21, 7), (24, 13, 22, 15), (24, 1, 22, 0), (38, 13, 39, 14)):
                draw.line((x0, y0, x1, y1), fill=mark)
    elif kind == "table":
        for y in range(0, _FLOOR, 4):
            for x in range(y % 8 // 4 * 4, WIDE, 8):
                draw.rectangle((x, y, x + 3, y + 3), fill=_mix(base, .3))
    elif kind == "lights":
        draw.line((0, 2, 10, 5, 20, 3, 30, 5, 39, 2), fill=line)
    for n, (x, y) in enumerate(_DOTS if kind in _BITS and kind != "grid" else ()):
        if kind == "lights":
            if n > 5:
                break
            x, y = 2 + n * 7, 5 + n % 2
        for dy, row in enumerate(_BITS[kind]):
            for dx, c in enumerate(row):
                if c != "." and x + dx < WIDE:
                    image.putpixel((x + dx, y + dy), (*((255, 250, 226) if c == "2" or kind in ("stars", "snow", "lights") and n % 2 else mark), 255))
    if kind == "grid":
        for y in range(3, _FLOOR, 6):
            draw.line((0, y, WIDE, y), fill=_mix(base, .32))
        for x in range(3, WIDE, 6):
            draw.line((x, 0, x, _FLOOR), fill=_mix(base, .32))
    draw.rectangle((0, _FLOOR, WIDE, TALL), fill=ground)
    draw.line((0, _FLOOR, WIDE, _FLOOR), fill=line)
    if kind in ("grass", "flowers", "fall", "leaves"):
        for x in range(1, WIDE, 5):
            draw.line((x, _FLOOR - 1 - x % 3 // 2, x, _FLOOR), fill=line)
    return _corners(image)


def _corners(image: Any) -> Any:
    """四個角圓一點。"""
    for x, y in ((0, 0), (WIDE - 1, 0), (0, TALL - 1), (WIDE - 1, TALL - 1)):
        image.putpixel((x, y), (0, 0, 0, 0))
    return image


def _put(image: Any, body: Any, up: int = 0) -> Any:
    image.alpha_composite(furniture.grounded(body), (max(0, (WIDE - body.width) // 2), max(0, _FEET + 1 - body.height - up)))
    return image


# ── 一格一格 ──────────────────────────────────────────────────────────

@lru_cache(maxsize=128)
def variety(kind: str) -> Any:
    v = catalog.VARIETY_BY_ID[kind]
    return _put(scene(_SHOW.get(kind, ("", "", "hills"))[2], v.pal["b"] if kind not in _PALE else _PALE[kind]).copy(), nest.cells(favourite(kind)))


#: 身體接近白色的：背景另外給顏色，牠才跳得出來
_PALE = {"cow": "#8fbf7a", "cloud": "#7fb2e6", "snow": "#7fa6d0", "ghost": "#7d7fc0", "moonmite": "#8a86b8", "rainbow": "#86bfe0", "sesame": "#c9a27a", "mushroom": "#8fae6a", "snail": "#e0a070",
         "butterfly": "#a5c86f", "robot": "#6fb0c0", "night": "#5a63a8", "cocoa": "#d8b48a", "cactus": "#e6b65c", "whale": "#7fc4dc", "redpacket": "#f0b84a", "gold": "#d88a5a", "sunny": "#8cc4e8",
         "tiger": "#a9c46c", "icecream": "#f5b48c", "deer": "#e08a50", "squirrel": "#b8a04c", "dino": "#e8c06a", "lanternmite": "#6a6aa8", "zongmite": "#e0c890"}


def _shadow(body: Any) -> Any:
    """淺灰底上看得清楚的影子。"""
    from PIL import Image
    out = Image.new("RGBA", body.size, (211, 205, 197, 255))
    out.putalpha(body.getchannel("A"))
    return out


@lru_cache(maxsize=128)
def waiting(kind: str) -> Any:
    """還沒收集到的品種：灰底上牠的蛋，後面是長大以後淡淡的影子。"""
    image = scene("plain", _GREY).copy()
    body = _shadow(nest.cells(favourite(kind)))
    image.alpha_composite(body, (WIDE - body.width - 1, max(0, _FEET - body.height)))
    egg = furniture.grounded(showcase.egg(kind))
    image.alpha_composite(egg, (2, _FEET + 1 - egg.height))
    return image


#: 很小的東西放大來看：(放大幾倍, 從上面還是下面開始)
_ZOOM = {"hat": (2, "top"), "acc": (2, "top"), "feet": (3, "bottom")}


def item_look(name: str) -> Look:
    """穿這一件的樣子。"""
    slot = catalog.ITEM_BY_ID[name].slot
    pose = "sit" if slot == "cloth" or name in ("backpack", "wings") else ""
    return replace(Look(catalog.ADULT, "cream", "normal" if slot == "acc" else "happy", pose=pose), **{slot: name})


@lru_cache(maxsize=256)
def item(name: str, have: bool) -> Any:
    one, look = catalog.ITEM_BY_ID[name], item_look(name)
    image = scene("hills" if have else "plain", "#8fb7c9" if have else _GREY).copy()
    body = nest.cells(look) if have else showcase.only(look, one.slot)
    if one.slot not in _ZOOM:
        return _put(image, body)
    k, side = _ZOOM[one.slot]
    big = body.resize((body.width * k, body.height * k), 0)
    left = max(0, big.width - WIDE + (2 if side == "top" else -3))
    if side == "top":
        image.alpha_composite(big.crop((left, 0, min(big.width, left + WIDE), min(big.height, TALL - 2))), (0, 2))
    else:
        image.alpha_composite(big.crop((left, big.height - _FEET + 1, big.width, big.height)), (0, 1))
    return _corners(image)


@lru_cache(maxsize=64)
def food(name: str, have: bool) -> Any:
    from PIL import Image
    image = scene("table" if have else "plain", "#8fc0b8" if have else _GREY).copy()
    one = nest.small(catalog.FOOD_BY_ID[name].rows)
    one = one if have else _shadow(one)
    big = one.resize((one.width * 3, one.height * 3), Image.Resampling.NEAREST)
    image.alpha_composite(big, ((WIDE - big.width) // 2, max(1, _FEET - big.height)))
    return image


@lru_cache(maxsize=16)
def stage(n: int, have: bool) -> Any:
    body = nest.cells(Look(n))
    return _put(scene("hills" if have else "plain", "#8fb7c9" if have else _GREY).copy(), body if have else _shadow(body))


# ── 整套 ──────────────────────────────────────────────────────────────

def set_look(n: int) -> Look:
    wear = {catalog.ITEM_BY_ID[name].slot: name for name in newcomers.SETS[n][1]}
    return replace(Look(catalog.ADULT, "cream", "happy", pose="" if "umbrella" in wear.values() else "sit"), **wear)


@lru_cache(maxsize=16)
def whole_set(n: int, have: bool) -> Any:
    if not have:
        return _put(scene("plain", _GREY).copy(), set_preview(n))
    kind, tint = (("waves", "#7fb2d8"), ("stars", "#7d86c8"), ("dunes", "#dcb070"), ("lights", "#c98aa0"))[n % 4]
    return _put(scene(kind, tint).copy(), nest.cells(set_look(n)))


def set_preview(n: int) -> Any:
    """還沒齊的整套：衣服有顏色，小蟎是影子。"""
    return showcase.only(set_look(n), *(catalog.ITEM_BY_ID[name].slot for name in newcomers.SETS[n][1]))


def owned(state: Any, n: int) -> list[str]:
    return [name for name in newcomers.SETS[n][1] if state.has("items", name)]


def set_words(state: Any, n: int, ready: str = "都有了，衣櫃的「整套」可以一次穿上。") -> str:
    names = {name: catalog.ITEM_BY_ID[name].name for name in newcomers.SETS[n][1]}
    left = [names[name] for name in names if not state.has("items", name)]
    if len(left) == len(names):
        return f"{'、'.join(left)}。都拿到以後可以一次穿上。"
    return f"{'、'.join(names.values())}。" + (f"還差{'、'.join(left)}。" if left else ready)


# ── 分組 ──────────────────────────────────────────────────────────────

KINDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "all": ("全部", ()), "plain": ("平常的蛋", ("普通蛋", "稀有蛋", "隱藏")), "care": ("照顧方式", ("照顧方式",)), "season": ("節日和季節", ("節日蛋", "季節蛋")), "away": ("旅行和朋友", ("旅行蛋", "朋友蛋"))}


def varieties(group: str) -> list[catalog.Variety]:
    kinds = KINDS[group][1]
    return [v for v in catalog.VARIETIES if not kinds or v.kind in kinds]


def items(group: str) -> list[catalog.Item]:
    return [i for i in catalog.ALL_ITEMS if group in ("all", i.slot)]


# ── 第一次 ────────────────────────────────────────────────────────────

def first(state: Any, kind: str) -> str:
    """第一隻是誰、哪一天長大的。看相簿；相簿裡沒有就不寫，不用猜的。"""
    grown = f":{catalog.ADULT}"
    photo = next((p for p in state.album if p["key"].startswith("grow:") and p["key"].endswith(grown) and p["who"][0][1] == kind), None)
    if photo is None:
        return ""
    return f"第一隻：{photo['text'].partition('長成')[0]}，{photo['day'].replace('-', '/')} 長大。"
