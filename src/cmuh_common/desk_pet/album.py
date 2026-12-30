"""小蟎相簿：第一次見面、孵化、長大、生蛋、一起過節……自動留一張照片（使用者 2026-12-24：以陪伴收集為主）。

存的不是圖，是「哪一天、什麼事、當時誰在、穿什麼、牆紙」，看的時候才畫。純資料與畫圖，不碰 Tk。
錯過了不會少什麼：沒有要湊滿的數字，也沒有期限。
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

from . import birthmarks, catalog, festivals, friends, furniture, guests, nest, play_rules, sprites

KEEP = 240                                                  # 最多留幾張；第一張「見面」一直都在
DAYS = (30, 100, 200)                                       # 一起生活幾天留一張；之後每滿一年
_MOST = 3
_LATE = 14                                                  # 那幾天沒開電腦也補一張；更早以前的就不補了
_READY = "準備"
_BOND = {2: "開始熟了", 3: "變成好朋友", 4: "很信任你", 5: "最喜歡你"}


FRAME = "album"                                             # 小窩牆上的相框
_HOLE = 3, 3, 24, 18                                        # 相框的圖裡，照片放在哪一格、幾格寬高


def _photo(key: str, day: str, text: str, who: list, wall: str = "skin") -> dict:
    return {"key": key, "day": day, "text": text, "who": who, "wall": wall}


def _pose(pet: Any, outfit: dict | None = None, stage: int | None = None) -> list:
    return [pet.stage if stage is None else stage, pet.variety, {k: v for k, v in (outfit or {}).items() if v}]


def _add(state: Any, photo: dict) -> bool:
    old = next((p for p in state.album if p["key"] == photo["key"]), None)
    if old is not None:
        if not old["text"].startswith(_READY) or photo["text"].startswith(_READY):
            return False
        state.album.remove(old)                             # 節日前拍的「準備過節」換成當天的
    state.album.append(photo)
    state.album.sort(key=lambda p: p["day"])                # 同一天的照先後
    if len(state.album) > KEEP:
        old = next((n for n, p in enumerate(state.album) if p["key"].startswith("snap:")), 1)
        del state.album[old]                                # 隨手拍的先讓位
    return True


def begin(state: Any) -> None:
    """相簿還是空的：放第一張；以前就養著的，把孵化的日子補回來。"""
    if state.album or not state.pets:
        return
    everyone = [*state.pets, *state.family]
    first = min(everyone, key=lambda p: p.id)
    _add(state, _photo("meet", state.met_on, "第一次見面", [_pose(first, stage=0)]))
    for pet in everyone:
        if pet.stage and pet.hatched_on >= state.met_on:
            _add(state, _photo(f"grow:{pet.id}:1", pet.hatched_on, f"{pet.name}孵出來了", [_pose(pet, stage=1)]))


def together(state: Any, today: date) -> int:
    """今天是一起生活的第幾天。"""
    try:
        return (today - date.fromisoformat(state.met_on)).days + 1
    except ValueError:
        return 1


def _milestones(upto: int) -> list[int]:
    return [n for n in DAYS if n <= upto] + list(range(365, upto + 1, 365))


def _days_text(n: int) -> str:
    return f"一起生活 {n // 365} 年" if n % 365 == 0 else f"一起生活 {n} 天"


def keep(state: Any, today: date, events: Iterable[Any], dress: Callable[[Any, Any, date], dict]) -> bool:
    """看看剛剛發生的事要不要留照片；有新的照片是 True。`dress` 是「牠現在穿什麼」。"""
    count = len(state.album)
    begin(state)
    day, wall = today.isoformat(), state.nest["wall"]
    everyone = {p.id: p for p in [*state.pets, *state.family]}

    def snap(key: str, text: str, who: Iterable[Any]) -> bool:
        return _add(state, _photo(key, day, text, [_pose(p, dress(state, p, today)) for p in who][:_MOST], wall))

    added, ate = False, False
    for event in events:
        ate = ate or event.kind in ("fed", "snack")
        pet = everyone.get(event.pet_id)
        if pet is None:
            continue
        if event.kind == "evolve":
            done = "孵出來了" if event.value == "1" else f"長成{catalog.STAGES[int(event.value)].name}了"
            near = [everyone[n] for n in pet.kin if n in everyone] if event.value == "1" else []      # 顧牠的也一起拍
            added |= snap(f"grow:{pet.id}:{event.value}", f"{pet.name}{done}", [pet, *near])
        elif event.kind == "adult":
            added |= snap(f"grow:{pet.id}:{catalog.ADULT}", f"{pet.name}長成{catalog.VARIETY_BY_ID[event.value].name}", [pet])
        elif event.kind == "egg":
            added |= _add(state, _photo(f"egg:{pet.id}", day, f"{pet.name}第一次生蛋", [_pose(pet, dress(state, pet, today)), [0, event.value, {}]], wall))
        elif event.kind == "pals":
            other, _, how = event.value.partition(":")
            if (mate := everyone.get(int(other))) is not None:
                kind = friends.KIND[friends.between(state, pet, mate)["kind"]].name
                added |= snap(f"pals:{friends.key(pet, mate)}:{how}", f"{pet.name}和{mate.name}變成{'老朋友' if how == 'old' else kind}", [pet, mate])
        elif event.kind == "bond":
            added |= snap(f"bond:{pet.id}:{event.value}", f"{pet.name}{_BOND.get(int(event.value), '更親近了')}", [pet])
    feast, now = festivals.holiday_info(today)
    if ate and feast:                                       # 節日前一週就有節日的衣服和食物；當天常常沒開診
        name = catalog.HOLIDAY_BY_ID[feast].name
        added |= snap(f"feast:{feast}:{today.year}", f"一起過{name}" if now else f"{_READY}過{name}", state.pets)
    for pet in state.pets if ate else ():
        for late in range(_LATE):
            then = today - timedelta(days=late)
            if festivals.is_anniversary(pet.hatched_on, then):
                added |= snap(f"birthday:{pet.id}:{then.year}", f"{pet.name}滿 {then.year - int(pet.hatched_on[:4])} 歲", [pet])
    lived = together(state, today)
    for n in _milestones(lived):
        if lived - n < _LATE:
            added |= snap(f"days:{n}", _days_text(n), state.pets)
    return added or len(state.album) != count


def visited(state: Any, guest: guests.Guest, today: date, dress: Callable[[Any, Any, date], dict]) -> bool:
    """客人第一次來：和你的小蟎合照一張。"""
    host = next((p for p in state.pets if p.stage), None)
    if host is None:
        return False
    count = len(state.album)
    begin(state)                                            # 第一張永遠是「第一次見面」
    added = _add(state, _photo(f"visit:{guest.id}", today.isoformat(), f"{guest.name}第一次來作客",
                               [_pose(host, dress(state, host, today)), guests.pose(guest)], state.nest["wall"]))
    return added or len(state.album) != count


# ── 隨手拍（`play_games.Snap`）：你自己按的，想留的才留 ────────────────

def snap(state: Any, today: date, cast: Iterable[tuple[Any, dict, str, str, int]], text: str) -> dict:
    """按下去那一刻的樣子。`how` 是每一隻的姿勢、表情、第幾格；舊版讀到會當成普通的照片。"""
    rows = list(cast)[:_MOST]
    used = [int(p["key"].rsplit(":", 1)[1]) for p in state.album if p["key"].startswith(f"snap:{today}:")]
    photo = _photo(f"snap:{today}:{max(used, default=0) + 1}", today.isoformat(), text, [_pose(pet, outfit) for pet, outfit, *_ in rows], state.nest["wall"])
    return {**photo, "how": [[pose, mood, frame] for _p, _o, pose, mood, frame in rows]}


def keep_snap(state: Any, photo: dict) -> bool | None:
    """貼進相簿。隨手拍滿了就換掉最舊的那一張隨手拍，其他的照片不動；有換掉就是 True。相簿全是別的照片、放不下時是 None。"""
    begin(state)
    old = [p for p in state.album if p["key"].startswith("snap:")]
    full = len(old) >= play_rules.SNAPS or bool(old) and len(state.album) >= KEEP
    if full:
        state.album.remove(old[0])
    if len(state.album) >= KEEP:
        return None
    _add(state, photo)
    return full


def hanging(state: Any) -> dict | None:
    """相框裡是哪一張：自己選的；沒選過就是最新的。"""
    chosen = state.nest.get("photo")
    return next((p for p in state.album if p["key"] == chosen), state.album[-1] if state.album else None)


def hang(state: Any, key: str) -> bool:
    """把這張放進牆上的相框；相框收著就順便擺出來。"""
    if not state.has("furniture", FRAME) or not any(p["key"] == key for p in state.album):
        return False
    state.nest["photo"] = key
    nest.put(state, FRAME)
    return True


def coming(state: Any, today: date) -> str:
    """下一張大概是什麼。"""
    now = together(state, today)
    target = next(n for n in (*DAYS, *range(365, now + 731, 365)) if n > now)
    best = target - now, _days_text(target)
    for ahead in range(1, best[0]):
        then = today + timedelta(days=ahead)
        feast, on = festivals.holiday_info(then)
        if feast and on and not any(p["key"] == f"feast:{feast}:{then.year}" and not p["text"].startswith(_READY) for p in state.album):
            best = ahead, f"一起過{catalog.HOLIDAY_BY_ID[feast].name}"
            break
    return f"再 {best[0]} 天：{best[1]}"


def clean(rows: Any) -> list[dict]:
    """讀檔：看不懂的丟掉。"""
    out: list[dict] = []
    for row in rows if isinstance(rows, list) else []:
        try:
            who = []
            for stage, variety, outfit in row["who"][:_MOST]:
                if variety not in catalog.VARIETY_BY_ID or not 0 <= int(stage) <= catalog.ADULT:
                    raise ValueError(variety)
                who.append([int(stage), variety, {k: v for k, v in outfit.items() if k in catalog.SLOT_NAMES and v in catalog.ITEM_BY_ID or k == "mark" and birthmarks.valid(v)}])
            wall = row["wall"] if row["wall"] in furniture.WALL_BY_ID else "skin"
            if who:
                out.append(_photo(str(row["key"])[:40], date.fromisoformat(row["day"]).isoformat(), str(row["text"])[:30], who, wall))
                if how := _how(row.get("how"), len(who)):
                    out[-1]["how"] = how
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out[:1] + out[1:][-(KEEP - 1):]


def _how(rows: Any, many: int) -> list:
    """隨手拍的姿勢；看不懂就當成平常站著的照片。"""
    try:
        out = [[str(pose), str(mood), int(frame) % 8] for pose, mood, frame in rows]
    except (TypeError, ValueError, OverflowError):
        return []
    known = {s.pose for s in play_rules.SHOTS}, {s.mood for s in play_rules.SHOTS}
    return out if len(out) == many and all(p in known[0] and m in known[1] for p, m, _f in out) else []


# ── 畫 ────────────────────────────────────────────────────────────────

_SHELL = ("o.o..o.o", "oWoooWWo", ".oWWWWo.", "..oooo..")


def picture(photo: dict) -> Any:
    """一張照片（`showcase.WIDE`×`TALL`，每格 1 點）。"""
    who = tuple((stage, variety, tuple(sorted(outfit.items()))) for stage, variety, outfit in photo["who"])
    kind, _, rest = photo["key"].partition(":")
    feast = rest.partition(":")[0]
    how = tuple(tuple(row) for row in photo.get("how", ()))
    return _draw(kind, feast if kind == "feast" and feast in catalog.HOLIDAY_BY_ID else "", who, photo["wall"], how)


def framed(photo: dict | None, scale: int, light: str) -> Any:
    """放好照片的相框，已經放大 `scale` 倍。照片的格子比家具細一半，人物才看得清楚。"""
    from PIL import Image
    frame = furniture.lit_picture(FRAME, light)
    frame = frame.resize((frame.width * scale, frame.height * scale), Image.Resampling.NEAREST)
    if photo is not None:
        x, y, wide, tall = _HOLE
        inside = furniture.tinted(picture(photo).convert("RGB").crop((0, 3, wide * 2, 3 + tall * 2)), light)
        inside = inside.resize((inside.width * 4, inside.height * 4), Image.Resampling.NEAREST)
        frame.paste(inside.resize((wide * scale, tall * scale), Image.Resampling.BOX), (x * scale, y * scale))
    return frame


def nest_frame(state: Any, scale: int, light: str) -> Any:
    """小窩裡擺著相框時，給 `nest.picture` 用的那張圖；沒擺是 None。"""
    return framed(hanging(state), scale, light) if nest.placed(state.nest, FRAME) else None


@lru_cache(maxsize=KEEP)
def _draw(kind: str, feast: str, who: tuple, wall: str, how: tuple = ()) -> Any:
    from PIL import ImageDraw

    from . import showcase
    image = showcase.floor(wall).copy()
    feet, wide = showcase.FEET, showcase.WIDE

    def put(body: Any, middle: float, up: int = 0) -> None:
        body = furniture.grounded(body)
        image.paste(body, (round(middle - body.width / 2), feet - body.height - up), body)

    def mite(n: int, mirrored: bool = False) -> Any:
        stage, variety, outfit = who[n]
        if how:
            pose, mood, frame = how[n]
            return nest.cells(sprites.Look(stage, variety, mood, frame, pose=pose, **dict(outfit)), mirrored)
        return nest.cells(sprites.Look(stage, variety, "happy" if stage else "normal", **dict(outfit)), mirrored)

    if feast:                                               # 牆上一串小燈
        draw = ImageDraw.Draw(image)
        for x in range(wide):
            draw.point((x, 3 + round(2.2 * (1 - ((x % 16) / 8 - 1) ** 2))), fill="#8a6b55")
        for n, x in enumerate(range(2, wide, 6)):
            y = 4 + round(2.2 * (1 - ((x % 16) / 8 - 1) ** 2))
            draw.rectangle((x, y, x + 1, y + 1), fill=("#e2473f", "#f6c445", "#5aa552", "#3f78d8")[n % 4])
    if kind == "egg" and len(who) == 2:
        put(mite(0), wide * .37, 2)
        put(mite(1), wide * .82, -2)
    elif len(who) == 1:
        put(mite(0), wide / 2, 1)
    elif kind == "grow":                                    # 剛孵出來的在前面，顧牠的在後面
        for n, at in enumerate((.76, .24)[:len(who) - 1], 1):
            put(mite(n, at > .5), wide * at, 7)
        put(mite(0), wide * (.36 if len(who) == 2 else .5), -2)
    elif how:                                               # 隨手拍：姿勢比較寬，拍的那一隻站前面
        for n, (at, up) in enumerate(((.8, 7), (.2, 8))[:len(who) - 1], 1):
            put(mite(n, at > .5), wide * at, up)
        put(mite(0), wide * (.38 if len(who) == 2 else .5), 0)
    else:                                                   # 兩隻背靠背；第三隻站後面中間
        if len(who) == 3:
            put(mite(2), wide * .5, 11)
        put(mite(0, True), wide * .32, 1)
        put(mite(1), wide * .69, -2)
    extra = {"grow": ("spark", 6, 9), "bond": ("heart", 7, 8), "visit": ("note", 6, 9), "pals": ("heart", 7, 8)}.get(kind)
    if kind == "grow" and who[0][0] == 1:
        put(nest.small(_SHELL), wide * (.2 if len(who) < 2 else .14), -2)
        put(nest.small(_SHELL), wide * .82, 0)
    elif extra:
        mark = nest.small(catalog.PARTICLES[extra[0]])
        for x, y in ((extra[1], extra[2]), (wide - extra[1] - mark.width, extra[2] - 4), (wide - 5 - mark.width, extra[2] + 7)):
            image.paste(mark, (x, y), mark)
    if feast:
        put(nest.small(catalog.FOOD_BY_ID[catalog.HOLIDAY_BY_ID[feast].food].rows), wide * .5, -3)
    elif kind in ("birthday", "days"):
        put(nest.small(catalog.FOOD_BY_ID["cake"].rows), wide * (.5 if len(who) > 1 else .86), -3)
    return image
