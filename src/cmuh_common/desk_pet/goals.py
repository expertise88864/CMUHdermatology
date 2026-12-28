"""圖鑑裡每一格怎麼得到、做到哪裡了（使用者 2026-12-28）。純規則，不碰 Tk；`model` 用它決定，圖鑑用它寫提示。

沒有期限：照顧方式每一隻重新算，旅行和朋友的一直累積，季節和節日每年都會再來。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, NamedTuple

from . import catalog, festivals, furniture, guests, tales, trip_book

if TYPE_CHECKING:
    from .model import Pet, PetState

Count = Callable[[Any, date], float]


# ── 照顧方式：長成成蟲那一刻看這一隻的紀錄 ────────────────────────────

class Care(NamedTuple):
    id: str
    count: Callable[[Any, date], float]
    first: float                    # 還沒收過：到這個數就會長成這一種
    again: float                    # 收過了：要再多陪一點才會又出現，不然長成蛋本來的顏色
    unit: str                       # 圖鑑寫做到哪裡：「{name}已經玩了 9／15 次」；空的是不用數的


def _eaten(p: Pet) -> int:
    return sum(p.care.get(k, 0) for k in ("am", "pm", "ev"))


def _early(p: Pet, _today: date) -> float:
    return p.care.get("am", 0) / _eaten(p) if _eaten(p) >= 10 else 0.0


def _perfect(p: Pet, _today: date) -> int:
    return int(not p.care.get("missed", 0) and all(p.care.get(k, 0) for k in ("am", "pm", "ev")))


def _since_hatched(p: Pet, today: date) -> int:
    try:
        return (today - date.fromisoformat(p.hatched_on)).days
    except ValueError:
        return 0


def _cared(key: str) -> Callable[[Any, date], int]:
    return lambda p, _today: p.care.get(key, 0)


#: 少見的先看。同時符合好幾種時，還沒收過的優先
CARE = (
    Care("tiger", _cared("dances"), 15, 30, "跳了 {n} 次舞"),
    Care("night", _cared("ev"), 4, 8, "在夜診吃了 {n} 餐"),
    Care("dino", _cared("plays"), 15, 60, "玩了 {n} 次"),
    Care("robot", _cared("games"), 8, 40, "看你贏了 {n} 局"),
    Care("squirrel", _cared("snacks"), 8, 24, "吃了 {n} 份點心"),
    Care("gold", _perfect, 1, 1, ""),
    Care("sunny", _early, .7, .95, ""),
    Care("strawberry", _cared("pats"), 30, 60, "被摸了 {n} 次"),
    Care("snail", _since_hatched, 28, 56, "孵出來 {n} 天了"),
)
CARE_BY_ID = {c.id: c for c in CARE}


def grown_into(p: Pet, have: Callable[[str], bool], today: date) -> str:
    """照顧方式讓牠長成哪一種；都沒有是空的。"""
    done = [c for c in CARE if c.count(p, today) >= c.first]
    return next((c.id for c in done if not have(c.id)), "") or next((c.id for c in done if c.count(p, today) >= c.again), "")


# ── 蛋：旅行、朋友、季節 ──────────────────────────────────────────────

SEASONS = {"butterfly": ("春天", (3, 4, 5)), "icecream": ("夏天", (6, 7, 8)), "deer": ("秋天", (9, 10, 11))}


def _brought(place: str) -> Count:
    return lambda state, _today: guests.brought(state, place)


def _gifts(state: PetState, _today: date) -> int:
    return len(state.trips["gifts"])


EARNED: dict[str, tuple[Count, int, str]] = {
    "whale": (_brought("lash"), 8, "已經從睫毛海岸帶回 {n} 樣"), "mushroom": (_gifts, 8, "朋友已經送過 {n} 樣"), "cactus": (_brought("hand"), 6, "已經從手掌沙漠帶回 {n} 樣")}
_AGAIN = 1 / 10                                              # 已經有過的那幾種，之後偶爾還會有


def _open(state: PetState, today: date) -> list[str]:
    """現在會生出來的旅行蛋、朋友蛋、季節蛋。"""
    return ([kind for kind, (count, need, _text) in EARNED.items() if count(state, today) >= need]
            + [kind for kind, (_name, months) in SEASONS.items() if today.month in months])


def seen(state: PetState) -> set[str]:
    """收集過的，加上家裡還沒長大的。"""
    return {p.variety for p in (*state.pets, *state.family)} | set(state.unlocked.get("varieties", []))


def special_egg(state: PetState, today: date, rng: random.Random) -> str:
    """條件到了，還沒有過的一定生一顆；有過的偶爾再來。第一顆蛋不算，讓牠從平常的顏色開始。"""
    if not state.pets:
        return ""
    here, had = _open(state, today), seen(state)
    fresh = [kind for kind in here if kind not in had]
    if fresh:
        return fresh[0]
    return rng.choice(here) if here and rng.random() < _AGAIN else ""


# ── 衣櫃 ──────────────────────────────────────────────────────────────

def _stat(name: str) -> Count:
    return lambda state, _today: int(state.stats.get(name, 0))


def _varieties(state: PetState, _today: date) -> int:
    return len(state.unlocked.get("varieties", []))


def _told(state: PetState, _today: date) -> int:
    return state.life["tale"]["n"]


def _been(state: PetState, today: date) -> int:
    """去過幾個地方：帶過東西回來的才算。"""
    return sum(guests.brought(state, place.id) > 0 for place in trip_book.PLACES)


#: 數得出來的：代號 → （現在多少, 要多少）
ITEMS: dict[str, tuple[Count, int]] = {
    "grad": (_stat("adults_raised"), 1), "bowtie": (_stat("adults_raised"), 1), "slipper": (_stat("adults_raised"), 3), "redshoe": (_stat("eggs_laid"), 1),
    "glasses": (_varieties, 6), "crown": (_varieties, 12), "cape": (_varieties, 9),
    "coat": (_stat("meals_total"), 30), "stripe": (_stat("meals_total"), 50), "raincoat": (_stat("fed_days"), 5), "boots": (_stat("fed_days"), 5), "umbrella": (_stat("fed_days"), 60),
    "hoodie": (_stat("pats_total"), 50), "shades": (_stat("dances_total"), 30), "tophat": (_stat("dances_total"), 60),
    "headband": (_stat("mine_wins"), 1), "gosock": (_stat("gomoku_wins"), 1),
    "chef": (lambda state, _today: len(state.unlocked.get("foods", [])), 6), "explorer": (_been, 8), "sailor": (_brought("lash"), 16),
    "backpack": (lambda state, _today: state.trips["count"], 15), "hiking": (lambda state, _today: state.trips["count"], 150),
    "nightcap": (_told, 3), "pajama": (_told, tales.PARTS), "fluffy": (_told, 3 * tales.PARTS), "balloon": (furniture.days, 120), "wings": (furniture._bond, 4),
}


def rainy(today: date) -> bool:
    """梅雨季。"""
    return today.month in (5, 6)


# ── 圖鑑寫的「做到哪裡」 ──────────────────────────────────────────────

_NEXT = "條件已經到了，接下來就會生這顆蛋。"


class Way(NamedTuple):
    text: str
    done: float = 0.0               # 做到幾成；0 是沒有數字可以說
    short: str = ""                 # 格子裡放得下的寫法：「9/15」「再 63 天」


def _until(today: date, fits: Callable[[date], bool]) -> int:
    return next((n for n in range(400) if fits(today + timedelta(days=n))), 0)


def _comes(days: int, name: str) -> Way:
    return Way(f"再 {days} 天就是{name}。", short=f"再 {days} 天") if days else Way(f"現在就是{name}。", short="就是現在")


def variety(state: PetState, kind: str, today: date) -> Way:
    """還沒收集到的品種，現在做到哪裡。"""
    waiting = [p for p in (*state.pets, *state.family) if p.stage < catalog.ADULT and p.variety == kind and kind in catalog.FIXED_LINEAGES]
    if waiting:
        p = waiting[0]
        return Way(f"{p.name}長大就是。" if p.stage else f"家裡已經有這顆蛋了（{p.name}）。", .95, "快要見面了")
    if kind in CARE_BY_ID:
        care, young = CARE_BY_ID[kind], [p for p in state.pets if 0 < p.stage < catalog.ADULT and p.variety not in catalog.FIXED_LINEAGES]
        if not young:
            return Way("孵出來以後開始算。")
        if not care.unit:
            return Way("")
        best = max(young, key=lambda p: care.count(p, today))
        n = int(care.count(best, today))
        done = f"{n}/{int(care.first)}"
        return Way(f"{best.name}{care.unit.format(n=done)}。", n / care.first, done) if n < care.first else Way(f"{best.name}長大應該就是了。", .95, "快要見面了")
    if kind in EARNED:
        count, need, text = EARNED[kind]
        n = int(count(state, today))
        return Way(f"{text.format(n=f'{n}/{need}')}。", n / need, f"{n}/{need}") if n < need else Way(_NEXT, .95, "下一顆蛋")
    if kind in SEASONS:
        name, months = SEASONS[kind]
        return _comes(_until(today, lambda d: d.month in months), name)
    feast = next((hid for hid, egg in festivals.FESTIVAL_EGG.items() if egg == kind), "")
    if feast:
        return _comes(_until(today, lambda d: festivals.active_holiday(d) == feast), f"過{catalog.HOLIDAY_BY_ID[feast].name}的時候")
    if kind == "rainbow":
        n = min(12, _varieties(state, today))
        return Way(f"已經收集 {n}/12 種。", n / 12, f"{n}/12") if n < 12 else Way(_NEXT, .95, "下一顆蛋")
    return Way("")


def item(state: PetState, name: str, today: date) -> Way:
    """還沒拿到的衣物，現在做到哪裡。"""
    if name in ITEMS:
        count, need = ITEMS[name]
        n = min(need, int(count(state, today)))
        return Way(f"現在 {n}/{need}。", n / need, f"{n}/{need}") if need > 1 else Way("")
    if name == "frog":
        return _comes(_until(today, rainy), "梅雨季")
    if name in ("beanie", "scarf"):
        return _comes(_until(today, festivals.is_winter), "冬天")
    feast = next((h for h in catalog.HOLIDAYS if name in (h.hat, h.cloth, h.feet)), None)
    if feast is not None:
        return _comes(_until(today, lambda d: festivals.active_holiday(d) == feast.id), f"過{feast.name}的時候")
    return Way("")


def nearest(state: PetState, today: date) -> tuple[str, str, Way] | None:
    """最接近的一格：（"varieties" 或 "items", 代號, 做到哪裡）。都還沒開始是 None。"""
    rows = [("varieties", v.id, variety(state, v.id, today)) for v in catalog.VARIETIES if not state.has("varieties", v.id)]
    rows += [("items", i.id, item(state, i.id, today)) for i in catalog.ALL_ITEMS if not state.has("items", i.id)]
    return max((row for row in rows if 0 < row[2].done < 1), key=lambda row: row[2].done, default=None)
