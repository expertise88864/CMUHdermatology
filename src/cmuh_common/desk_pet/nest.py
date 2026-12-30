"""毛囊小窩的規則與畫面：擺哪些家具、放哪裡、下一個目標是什麼（使用者 2026-12-24）。不碰 Tk。

座標的單位是像素圖的一格；每件家具記中間的 x 和最下面的 y。
小東西（`keepsakes`）也擺在這裡：可以放地上，也可以放在 `furniture.TOPS` 寫的平面上，家具搬走時一起搬。
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from . import fish_book, furniture, keepsakes, sprites
from .furniture import FLOOR, ROOM_H, ROOM_W, Thing

if TYPE_CHECKING:
    from .model import PetState

FEET = 61                                        # 小蟎站在第幾列
_FLAT = {"rug"}                                  # 平鋪在地上，永遠在最下面


_REST = 7                                        # 放開小東西時，比平面低這麼多以內也算放上去


def thing(name: str) -> Thing | None:
    """小窩裡的代號 → 家具，或把小東西當成一件家具；不認得是 None。"""
    if name in furniture.BY_ID:
        return furniture.BY_ID[name]
    found = keepsakes.find(name)
    if found is None:
        return None
    image = small(found.rows)
    return Thing(name, found.name, "", 1, lambda _state, _today: 1, (image.width - 2, image.height - 2))


def is_small(name: str) -> bool:
    return name not in furniture.BY_ID


def owns(state: PetState, name: str) -> bool:
    return name in keepsakes.have(state) if is_small(name) else state.has("furniture", name)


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
                and (one := thing(row[0])) is not None and owns(state, row[0]) and not placed(out, row[0])):
            out["items"].append([row[0], *_inside(one, row[1], row[2])])
    for row in out["items"]:
        if is_small(row[0]):
            row[1:] = _landing(out, row[0], row[1], row[2])
    if isinstance(raw.get("photo"), str):                       # 相框裡選了哪張照片
        out["photo"] = raw["photo"][:40]
    if type(raw.get("solved")) is int and raw["solved"] > 0:    # 晚宴破了幾個案子：餐桌和案件板看得出來
        out["solved"] = raw["solved"]
    if fish := fish_book.housed(raw.get("fish")):               # 釣到的養在魚缸裡
        out["fish"] = fish
    return out


def placed(nest: dict, thing_id: str) -> bool:
    return any(row[0] == thing_id for row in nest["items"])


def _inside(one: Thing, x: int, y: int) -> tuple[int, int]:
    """留在房間裡；牆上的不會掉到地上，地上的不會浮起來。小東西先不管高度，放開時才落下（`settle`）。"""
    half = (one.size[0] + 1) // 2
    top, bottom = (one.size[1] + 1, FLOOR - 1) if one.wall else (one.size[1] + 1 if is_small(one.id) else FLOOR + 3, ROOM_H - 1)
    return max(half, min(ROOM_W - half, x)), max(top, min(bottom, y))


def _tops(nest: dict) -> list[tuple[str, int, int, int]]:
    """現在擺著的平面：（哪件家具, 左, 右, 放上去的東西的 y）。"""
    return [(name, x + left, x + right, y - up) for name, x, y in nest["items"] for left, right, up in furniture.TOPS.get(name, ())]


def under(nest: dict, row: list) -> str:
    """這件小東西放在哪件家具上；在地上是空的。"""
    return next((name for name, left, right, y in _tops(nest) if left <= row[1] <= right and row[2] == y), "") if is_small(row[0]) else ""


def _landing(nest: dict, name: str, x: int, y: int) -> tuple[int, int]:
    """小東西放開後停在哪裡：下面最近的平面，沒有就是地板。"""
    below = [top for _name, left, right, top in _tops(nest) if left <= x <= right and top >= y - _REST]
    floor = max(FLOOR + 3, y)
    return x, min([*below, floor], key=lambda top: abs(top - y)) if y > FLOOR + 3 else min([*below, floor])


def settle(state: PetState, name: str) -> tuple[int, int] | None:
    """拖完放手。"""
    for row in state.nest["items"]:
        if row[0] == name:
            if is_small(name):
                row[1:] = _landing(state.nest, name, row[1], row[2])
            return row[1], row[2]
    return None


def put(state: PetState, name: str) -> bool:
    """擺出來，放在最空的地方；小東西先找平面。"""
    one = thing(name)
    if one is None or not owns(state, name) or placed(state.nest, name):
        return False
    half = (one.size[0] + 1) // 2
    if is_small(name):
        for where, left, right, top in sorted(_tops(state.nest), key=lambda t: ("ledge", "cabinet", "shelf").index(t[0]) if t[0] in ("ledge", "cabinet", "shelf") else 9):
            if where == "cabinet" and one.size[1] > 9 and top > state.nest["items"][[r[0] for r in state.nest["items"]].index(where)][2] - 20:
                continue                                    # 櫃子裡面放不下這麼高的
            taken = [(r[1], (thing(r[0]) or one).size[0]) for r in state.nest["items"] if is_small(r[0]) and r[2] == top]
            for x in range(left + half, right - half + 1):
                if all(abs(x - at) > (one.size[0] + wide) // 2 + 1 for at, wide in taken):
                    state.nest["items"].append([name, x, top])
                    return True
    y = 28 if one.wall else 66 if is_small(name) else 53
    rivals = [row for row in state.nest["items"] if row[0] not in _FLAT and not under(state.nest, row) and (thing(row[0]) or one).wall == one.wall]

    def room(x: int) -> float:
        return min((abs(x - row[1]) - (one.size[0] + (thing(row[0]) or one).size[0]) / 2 for row in rivals), default=99)

    x = max(range(half, ROOM_W - half + 1, 2), key=lambda x: (min(room(x), 3), -abs(x - ROOM_W // 2)))
    state.nest["items"].append([name, *_inside(one, x, max(y, one.size[1] + 1) if one.wall else y)])
    return True


def take_away(state: PetState, name: str) -> bool:
    riders = [row for row in state.nest["items"] if under(state.nest, row) == name]
    before = len(state.nest["items"])
    state.nest["items"] = [row for row in state.nest["items"] if row[0] != name]
    for row in riders:                                          # 上面的小東西掉下來，不跟著收走
        settle(state, row[0])
    return len(state.nest["items"]) < before


def riders(state: PetState, name: str) -> list[str]:
    """放在這件家具上的小東西。"""
    return [row[0] for row in state.nest["items"] if under(state.nest, row) == name] if name in furniture.TOPS else []


def move(state: PetState, name: str, x: int, y: int) -> tuple[int, int] | None:
    """搬到哪裡；上面放的小東西一起走。"""
    for row in state.nest["items"]:
        if row[0] == name and (one := thing(name)) is not None:
            carried, was = riders(state, name), (row[1], row[2])
            row[1:] = _inside(one, x, y)
            for other in state.nest["items"]:
                if other[0] in carried:
                    other[1:] = other[1] + row[1] - was[0], other[2] + row[2] - was[1]
            return row[1], row[2]
    return None


def set_wall(state: PetState, wall_id: str) -> bool:
    if not state.has("walls", wall_id):
        return False
    state.nest["wall"] = wall_id
    return True


def depth(row: list, nest: dict | None = None) -> tuple[int, int, int]:
    """誰畫在前面：牆上 → 平鋪 → 地上，越下面越前面；放在家具上的緊跟著那件家具。"""
    if nest is not None and (base := under(nest, row)):
        where = next(other for other in nest["items"] if other[0] == base)
        return *depth(where)[:2], 1 + ROOM_H - row[2]
    one = thing(row[0])
    return (0 if one is not None and one.wall else 1 if row[0] in _FLAT else 2), row[2], 0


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
    """條件已經做到的家具與背景；順便記下晚宴破了幾個案子，畫面上看得出來。"""
    if (solved := int(state.wins.get("dinner", 0) or 0)) > state.nest.get("solved", 0):
        state.nest["solved"] = solved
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


def beat_of(nest: dict, name: str, step: int, hour: int, minute: int) -> int:
    """這件家具現在是第幾種樣子；餐桌和案件板看晚宴破了幾個案子，魚缸看釣到什麼。"""
    if name in ("feast", "cases"):
        return nest.get("solved", 0)
    beat = furniture.beat_of(name, step, hour, minute)
    return beat + furniture.BEATS["tank"] * fish_book.tank_code(nest.get("fish", [])) if name == "tank" else beat


@lru_cache(maxsize=256)
def _keepsake(name: str, light: str) -> Any:
    return furniture.grounded(furniture.tinted(small(keepsakes.find(name).rows), light))


def shown(row: Sequence[Any], light: str, beat: int = -1, items: Sequence[Any] = (), season: str = "") -> Any:
    """擺出來的一件在這個光線下的圖；`items` 是旁邊還有什麼，晚上放在燈旁邊會被照亮。"""
    name, x, y = row
    light = furniture.near_light([i for i in items if i[0] != name or name == "feast"], x, y, light)
    return _keepsake(name, light) if is_small(name) else furniture.lit_picture(name, light, beat, season)


def resting(state: Any, today: date) -> list[Any]:
    """在毛囊裡休息的，今天輪到哪幾隻待在小窩：最多三隻，一天換一批。"""
    rows = [p for p in state.family if p.stage > 0]
    if len(rows) <= 3:
        return rows
    first = today.toordinal() * 3 % len(rows)
    return [rows[(first + n) % len(rows)] for n in range(3)]


def spread(count: int) -> list[int]:
    """幾隻小蟎時各站在哪裡（中間的 x）。"""
    return [round(ROOM_W * (.18 + .64 * (n + .5) / count)) for n in range(count)]


def picture(nest: dict, pets: Sequence[tuple[sprites.Look, bool]], scale: int, chosen: int = -1,
            light: str = furniture.DAY, clock: tuple[int, int] = (3, 0), frame: Any = None,
            guest: sprites.Look | None = None, season: str = "") -> tuple[Any, list[tuple[int, int]]]:
    """整間小窩和裡面的小蟎；回傳圖和每一隻的左右範圍（放大後的像素）。`clock` 是牆上時鐘的幾點幾分，`frame` 是放大好的相框（`album.framed`），
    `guest` 是今天來作客的，站在右邊。"""
    from PIL import Image, ImageDraw
    image = furniture.lit_room(nest["wall"], light).copy()
    for name, x, y in nest["items"]:
        if spot := furniture.glow_spot(name, light, x, y, clock[0]):
            image.paste(spot[0], spot[1:], spot[0])
    image = image.convert("RGBA")
    front, hung = image, None
    drawn = [(depth(row, nest), shown(row, light, beat_of(nest, row[0], 0, *clock), nest["items"], season), row[1], row[2] + 1, row[0]) for row in nest["items"]]
    spans = []
    for n, ((look, mirrored), middle) in enumerate(zip(pets, spread(len(pets)), strict=True)):
        body = furniture.grounded(cells(look, mirrored))
        drawn.append(((2, FEET, 0), body, middle, FEET, ""))
        left = middle - body.width // 2
        spans.append((left * scale, (left + body.width) * scale))
        if len(pets) > 1 and n == chosen:
            ImageDraw.Draw(image).rectangle((middle - 7, FEET + 2, middle + 7, FEET + 2), fill="#6B4B3E")
    if guest is not None:
        drawn.append(((2, FEET - 4, 0), furniture.grounded(cells(guest, True)), ROOM_W - 26, FEET - 4, ""))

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
