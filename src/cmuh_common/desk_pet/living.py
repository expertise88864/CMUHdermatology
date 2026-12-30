"""小窩裡的小蟎怎麼用家具：睡小床、泡球池、看魚、跟著唱片跳舞（使用者 2026-12-25：更細緻、更有質感）。

只是看起來的樣子：不影響親密度、長大和收集，也不碰 Tk。座標和 `nest` 一樣是像素圖的格子。
"""
from __future__ import annotations

import random
from collections.abc import Collection, Sequence
from dataclasses import replace
from functools import lru_cache
from typing import Any, NamedTuple

from . import backs, furniture, seasons, sprites, traits
from .nest import cells

BY, ON, IN, PEEK = "旁邊", "上面", "裡面", "探頭"
FLOATS = {"z": ("111", "001", "010", "100", "111"), "note": ("0110", "0101", "0100", "1100", "1100"), "heart": ("01010", "11111", "11111", "01110", "00100"),
          "bit": ("010", "111", "010")}
_INK = {"z": "#7C87B5", "note": "#4F7FA3", "heart": "#D9635A", "bit": "#E0A83C"}


class Use(NamedTuple):
    way: str
    mood: str                   # 用的時候的表情（`sprites.Look.mood`）
    mark: str                   # 頭上飄出來的小符號
    line: str                   # 偶爾說的話
    hop: bool = False           # 跟著動


USES = {
    "bed": Use(IN, "sleep", "z", "被子好暖…"),
    "tent": Use(PEEK, "happy", "", "這裡是秘密基地"),
    "balls": Use(IN, "happy", "bit", "噗通！", True),
    "cushion": Use(ON, "normal", "", "這個位子剛剛好"),
    "rug": Use(ON, "sleep", "z", "地毯軟軟的"),
    "dice": Use(BY, "happy", "bit", "我猜是六點"),
    "tank": Use(BY, "wow", "", "那隻魚在看我"),
    "window": Use(BY, "normal", "", "外面天氣好嗎？"),
    "photo": Use(BY, "happy", "heart", "大家都在裡面耶"),
    "player": Use(BY, "happy", "note", "這首我會跳！", True),
    "fridge": Use(BY, "chomp", "", "只看一下，不會偷吃"),
    "scope": Use(BY, "wow", "", "哇，看到親戚了"),
    "lens": Use(BY, "wow", "", "線索在哪裡呢"),
    "shelf": Use(BY, "normal", "", "看到第三頁了"),
    "feast": Use(BY, "chomp", "", "這道是主菜"),
    "cases": Use(BY, "normal", "", "這條線連到我？"),
    "cabinet": Use(BY, "happy", "", "這些我都記得在哪裡撿的"),
    "arcade": Use(BY, "wow", "bit", "差一點就破關了", True),
    "slot": Use(BY, "wow", "bit", "再一次就好"),
    "board": Use(BY, "normal", "", "換誰下了？"),
    "cards": Use(BY, "happy", "", "我有一對三"),
    "tiles": Use(BY, "happy", "", "疊得好高"),
    "mailbox": Use(BY, "happy", "heart", "有我的信嗎？"),
    "plant": Use(BY, "normal", "", "又長高一點了"),
    "tree": Use(BY, "happy", "bit", "亮晶晶的"),
}
_LOVES = {"cuddly": ("rug", "cushion", "photo"), "glutton": ("fridge", "feast"), "lively": ("balls", "arcade", "player", "dice"), "sleepy": ("bed", "rug", "tent"),
          "shy": ("tent", "player", "shelf", "cabinet"), "curious": ("tank", "scope", "lens", "window", "shelf", "cases")}


def choose(items: Sequence[Sequence], taken: Collection[str], nature: str, light: str, rng: Any = random, fond: str = "") -> str:
    """下一件想用的家具；有人在用的不搶；`fond` 是牠最愛的位子。空字串是「隨便走走」。"""
    free = [row[0] for row in items if row[0] in USES and row[0] not in taken]
    if not free or rng.random() < .35:
        return ""
    weights = [(5 if name == fond else 1) * (3 if name in _LOVES.get(nature, ()) else 1) * (3 if light == furniture.NIGHT and USES[name].mood == "sleep" else 1) for name in free]
    return rng.choices(free, weights)[0]


def spot(name: str, x: int, y: int, body: int, came_from: float) -> tuple[int, int, bool]:
    """用這件家具時站在哪裡：（中間的 x, 腳在第幾列, 面向左邊）。`body` 是小蟎有幾格寬。"""
    thing, way = furniture.BY_ID[name], USES[name].way
    if way in (IN, PEEK):
        return x, y, name == "bed"                              # 枕頭在左邊
    if way == ON or thing.wall:
        return x, 60 if thing.wall else y - 2, came_from > x
    apart = (thing.size[0] + body) // 2 - 2
    room = {left: x + (apart if left else -apart) for left in (True, False)}            # 站右邊就面向左
    fits = {left: body // 2 <= at <= furniture.ROOM_W - body // 2 for left, at in room.items()}
    left = came_from > x if fits[True] == fits[False] else fits[True]
    return max(body // 2, min(furniture.ROOM_W - body // 2, room[left])), max(y, furniture.FLOOR + 8), left


def _overhang(look: sprites.Look) -> int:
    """臉前面還有幾格是光芒、耳朵：要對齊的是臉，不是最前面那一格。"""
    if look.hat:
        return 0
    sprite = sprites.render(look)
    front = max(x for x in range(sprite.w) if any(sprite.at(x, y) for y in range(sprite.h)))
    plain = sprites.render(sprites.Look(look.stage))
    return max(0, front - max(x for x in range(plain.w) if any(plain.at(x, y) for y in range(plain.h))))


@lru_cache(maxsize=128)
def inside(name: str, look: sprites.Look, light: str, beat: int = 0, season: str = "", tucked: bool = False) -> Any:
    """躺進小床、泡在球池、從帳篷探頭：家具連同裡面的小蟎，大小和家具對齊（下面切齊，左右置中）。
    `tucked`：小床靠著右邊的牆，尾巴收進被子裡。"""
    from PIL import Image, ImageDraw
    thing = furniture.lit_picture(name, light, -1, season)
    if name == "bed":                                           # 背上的先放下來才好睡
        look = replace(look, back=backs.PUT_DOWN)
    body = cells(look, name == "bed")
    over = _overhang(look)
    out = Image.new("RGBA", (max(thing.width, body.width) + (12 if name == "bed" else 4), thing.height + 16))
    left, top = (out.width - thing.width) // 2, out.height - thing.height
    if name == "tent":                                          # 只從門口露出臉
        door = Image.new("L", out.size)
        ImageDraw.Draw(door).polygon([(left + 1 + px, top + 1 + py) for px, py in ((15, 8), (16, 8), (20, 23), (11, 23))], fill=255)
        out.alpha_composite(thing, (left, top))
        face = Image.new("RGBA", out.size)
        face.alpha_composite(body, (left + 23 - body.width + over, out.height - body.height - 1))
        out.paste(face, (0, 0), Image.composite(face.getchannel("A"), Image.new("L", out.size), door))
        return out
    out.alpha_composite(thing, (left, top))
    if name == "balls":
        out.alpha_composite(body, ((out.width - body.width) // 2, out.height - body.height - 5 - beat % 2))
        front = thing.crop((0, 5, thing.width, thing.height))
        out.alpha_composite(front, (left, top + 5))
        for n, colour in enumerate(("#D9635A", "#EBC06A", "#6FA4C9", "#7DB97F")):       # 前面還有幾顆球蓋住腳
            x, y = left + 2 + n * 8, top + 1 + (n + beat) % 2
            ImageDraw.Draw(out).ellipse((x, y, x + 5, y + 5), fill=_dim(colour, light), outline=furniture.OUTLINE)
        return out
    floor, at = out.height - 5, max(0, left + 3 - over)
    body = body.crop((0, 0, min(body.width, left + 29 - at) if tucked else body.width, body.height - 3))        # 小床：腳縮起來，頭在枕頭上，被子蓋到脖子
    out.alpha_composite(body, (at, floor - body.height))
    draw = ImageDraw.Draw(out)
    neck, foot, last, solid = left + 13, left + 28, 0, body.getchannel("A")
    for x in range(neck, foot + 1):
        column = solid.crop((x - at, 0, x - at + 1, body.height)).getbbox() if x - at < body.width else None
        last = max(last, floor - 15, min(floor - 5, floor - body.height + column[1] - 1 - beat % 2 if column else floor))        # 一呼一吸；頭上長的露在被子外面
        draw.line((x, last, x, floor), fill=_dim("#F4F1EA" if x < neck + 3 else seasons.bedcover(season, x), light))
        draw.point((x, last), fill=furniture.OUTLINE)
    if tucked:                                                                          # 被子的床尾那一邊
        draw.line((foot + 1, last + 1, foot + 1, floor), fill=furniture.OUTLINE)
    draw.line((neck - 1, floor - min(body.height, 14) + 5, neck - 1, floor), fill=furniture.OUTLINE)
    return out


def in_bed(look: sprites.Look, light: str, beat: int, x: float, season: str = "") -> tuple[Any, bool]:
    """睡在擺在 `x` 的小床上：身形和原味不同的品種，會伸到房間外面時才收進被子，其他的都不變。
    回傳圖和有沒有收。"""
    image = inside("bed", look, light, beat, season)
    tucked = look.variety != "cream" and traits.grown(look.stage) and x + image.getchannel("A").getbbox()[2] - image.width / 2 > furniture.ROOM_W
    return (inside("bed", look, light, beat, season, True) if tucked else image), tucked


def _dim(colour: str, light: str) -> tuple[int, int, int]:
    from PIL import Image
    return furniture.tinted(Image.new("RGB", (1, 1), colour), light).getpixel((0, 0))


@lru_cache(maxsize=None)
def floating(mark: str) -> Any:
    """頭上飄的小符號。"""
    from PIL import Image
    rows = FLOATS[mark]
    image = Image.new("RGBA", (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, on in enumerate(row):
            if on == "1":
                image.paste(_INK[mark], (x, y, x + 1, y + 1))
    return image
