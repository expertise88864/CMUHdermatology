"""毛囊小窩的規則與畫面：擺哪些家具、放哪裡、下一個目標是什麼（使用者 2026-12-24）。不碰 Tk。

座標的單位是像素圖的一格；每件家具記中間的 x 和最下面的 y。
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from . import furniture, sprites
from .furniture import FLOOR, ROOM_H, ROOM_W, Thing

if TYPE_CHECKING:
    from .model import PetState

FEET = 61                                        # 小蟎站在第幾列
_FLAT = {"rug"}                                  # 平鋪在地上，永遠在最下面


def fresh() -> dict:
    return {"wall": "skin", "items": [["bed", 24, 53], ["rug", 84, 65], ["cushion", 142, 56]]}


def clean(raw: Any, state: PetState) -> dict:
    """讀檔：只留認得、已經拿到、沒有重複的。"""
    if not isinstance(raw, dict):
        return fresh()
    wall = raw.get("wall")
    out: dict = {"wall": wall if isinstance(wall, str) and state.has("walls", wall) else "skin", "items": []}
    items = raw.get("items")
    for row in items if isinstance(items, list) else []:
        if (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str) and all(type(v) is int for v in row[1:])
                and row[0] in furniture.BY_ID and state.has("furniture", row[0]) and not placed(out, row[0])):
            out["items"].append([row[0], *_inside(furniture.BY_ID[row[0]], row[1], row[2])])
    if isinstance(raw.get("photo"), str):                       # 相框裡選了哪張照片
        out["photo"] = raw["photo"][:40]
    return out


def placed(nest: dict, thing_id: str) -> bool:
    return any(row[0] == thing_id for row in nest["items"])


def _inside(thing: Thing, x: int, y: int) -> tuple[int, int]:
    """留在房間裡；牆上的不會掉到地上，地上的不會浮起來。"""
    half = (thing.size[0] + 1) // 2
    top, bottom = (thing.size[1] + 1, FLOOR - 1) if thing.wall else (FLOOR + 3, ROOM_H - 1)
    return max(half, min(ROOM_W - half, x)), max(top, min(bottom, y))


def put(state: PetState, thing_id: str) -> bool:
    """擺出來，放在最空的地方。"""
    thing = furniture.BY_ID.get(thing_id)
    if thing is None or not state.has("furniture", thing_id) or placed(state.nest, thing_id):
        return False
    y = 28 if thing.wall else 53
    rivals = [row for row in state.nest["items"] if furniture.BY_ID[row[0]].wall == thing.wall and row[0] not in _FLAT]

    def room(x: int) -> float:
        return min((abs(x - row[1]) - (thing.size[0] + furniture.BY_ID[row[0]].size[0]) / 2 for row in rivals), default=99)

    half = (thing.size[0] + 1) // 2
    x = max(range(half, ROOM_W - half + 1, 2), key=lambda x: (min(room(x), 3), -abs(x - ROOM_W // 2)))
    state.nest["items"].append([thing_id, *_inside(thing, x, max(y, thing.size[1] + 1) if thing.wall else y)])
    return True


def take_away(state: PetState, thing_id: str) -> bool:
    before = len(state.nest["items"])
    state.nest["items"] = [row for row in state.nest["items"] if row[0] != thing_id]
    return len(state.nest["items"]) < before


def move(state: PetState, thing_id: str, x: int, y: int) -> tuple[int, int] | None:
    for row in state.nest["items"]:
        if row[0] == thing_id:
            row[1:] = _inside(furniture.BY_ID[thing_id], x, y)
            return row[1], row[2]
    return None


def set_wall(state: PetState, wall_id: str) -> bool:
    if not state.has("walls", wall_id):
        return False
    state.nest["wall"] = wall_id
    return True


def depth(row: list) -> tuple[int, int]:
    """誰畫在前面：牆上 → 平鋪 → 地上，越下面越前面。"""
    thing = furniture.BY_ID[row[0]]
    return (0 if thing.wall else 1 if row[0] in _FLAT else 2), row[2]


# ── 下一個目標 ────────────────────────────────────────────────────────

def goals(state: PetState, today: date) -> list[tuple[str, Thing, int]]:
    """還沒拿到的家具與背景，最接近的在前面；節日限定的不算目標。回傳（種類, 東西, 做到多少）。"""
    out = [(kind, thing, min(thing.need, thing.count(state, today)))
           for kind, things in (("furniture", furniture.THINGS), ("walls", furniture.WALLS)) for thing in things
           if not state.has(kind, thing.id) and thing.need > 1]
    out += [(kind, thing, 0) for kind, things in (("furniture", furniture.THINGS), ("walls", furniture.WALLS)) for thing in things
            if not state.has(kind, thing.id) and thing.need == 1 and thing.how not in _FEASTS]
    return sorted(out, key=lambda row: -row[2] / row[1].need)


_FEASTS = {"春節", "中秋節", "萬聖節", "聖誕節"}


def earned(state: PetState, today: date) -> list[tuple[str, Thing]]:
    """條件已經做到的家具與背景。"""
    return [(kind, thing) for kind, things in (("furniture", furniture.THINGS), ("walls", furniture.WALLS)) for thing in things
            if state.has(kind, thing.id) or thing.count(state, today) >= thing.need]


# ── 畫面 ──────────────────────────────────────────────────────────────

@lru_cache(maxsize=256)
def cells(look: sprites.Look, mirrored: bool = False) -> Any:
    """小蟎的 Pillow 圖，每格 1 點，四周的空白切掉。"""
    from PIL import Image
    return _cut(sprites.render(look).mirrored() if mirrored else sprites.render(look), Image)


def _cut(sprite: sprites.Sprite, image_module: Any) -> Any:
    image = image_module.new("RGBA", (sprite.w, sprite.h))
    image.putdata([(0, 0, 0, 0) if c is None else (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 255) for c in sprite.px])
    return image.crop(image.getbbox() or (0, 0, 1, 1))


@lru_cache(maxsize=64)
def small(rows: tuple[str, ...]) -> Any:
    """食物之類的小圖。"""
    from PIL import Image
    return _cut(sprites.render_rows(rows), Image)


def spread(count: int) -> list[int]:
    """幾隻小蟎時各站在哪裡（中間的 x）。"""
    return [round(ROOM_W * (.18 + .64 * (n + .5) / count)) for n in range(count)]


def picture(nest: dict, pets: Sequence[tuple[sprites.Look, bool]], scale: int, chosen: int = -1,
            light: str = furniture.DAY, clock: tuple[int, int] = (3, 0), frame: Any = None,
            guest: sprites.Look | None = None) -> tuple[Any, list[tuple[int, int]]]:
    """整間小窩和裡面的小蟎；回傳圖和每一隻的左右範圍（放大後的像素）。`clock` 是牆上時鐘的幾點幾分，`frame` 是放大好的相框（`album.framed`），
    `guest` 是今天來作客的，站在右邊。"""
    from PIL import Image, ImageDraw
    image = furniture.lit_room(nest["wall"], light).copy()
    for name, x, y in nest["items"]:
        if spot := furniture.glow_spot(name, light, x, y):
            image.paste(spot[0], spot[1:], spot[0])
    image = image.convert("RGBA")
    front, hung = image, None
    drawn = [(depth(row), furniture.lit_picture(row[0], light, furniture.beat_of(row[0], 0, *clock)), row[1], row[2] + 1, row[0]) for row in nest["items"]]
    spans = []
    for n, ((look, mirrored), middle) in enumerate(zip(pets, spread(len(pets)), strict=True)):
        body = furniture.grounded(cells(look, mirrored))
        drawn.append(((2, FEET), body, middle, FEET, ""))
        left = middle - body.width // 2
        spans.append((left * scale, (left + body.width) * scale))
        if len(pets) > 1 and n == chosen:
            ImageDraw.Draw(image).rectangle((middle - 7, FEET + 2, middle + 7, FEET + 2), fill="#6B4B3E")
    if guest is not None:
        drawn.append(((2, FEET - 4), furniture.grounded(cells(guest, True)), ROOM_W - 26, FEET - 4, ""))

    def bigger(cells_: Any) -> Any:
        return cells_.resize((cells_.width * scale, cells_.height * scale), Image.Resampling.NEAREST)

    for _depth, part, middle, bottom, name in sorted(drawn, key=lambda row: row[0]):
        left, top = middle - part.width // 2, bottom - part.height + 1
        if name == "album" and frame is not None:            # 照片比較細：後面的先放大、掛上相框，前面的另外疊上去
            hung = bigger(image)
            layer = Image.new("RGBA", hung.size)
            layer.paste(frame, (left * scale, top * scale))
            hung.alpha_composite(layer)
            front = Image.new("RGBA", image.size)
            continue
        layer = Image.new("RGBA", image.size)
        layer.paste(part, (left, top))
        front.alpha_composite(layer)
    if hung is None:
        return bigger(front).convert("RGB"), spans
    hung.alpha_composite(bigger(front))
    return hung.convert("RGB"), spans
