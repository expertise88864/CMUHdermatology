"""毛孔挖寶怎麼算：一面牆大約一分鐘（使用者 2026-12-30 同意「挖寶」）。純規則，不碰 Tk；畫面在 `play_digging`。

牆是 10×7 格，每一格蓋著一到三層，裡面藏三四樣東西。刷子一次掃一格、只震一下；湯匙一次挖五格、震三下。
震到四十下牆就垮了，整樣露出來的才拿得走；沒拿到的碎片下次還會在別面牆出現，不會不見。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date
from typing import Any, NamedTuple

from . import dig_book as book

WIDE, TALL = 10, 7
BRUSH, SPOON = "brush", "spoon"
SHAKE = {BRUSH: 1, SPOON: 3}                                # 用一次，牆震幾下
STANDS = 40                                                 # 震幾下會垮
SLEEPY = 6                                                  # 愛睏的動作輕：多撐幾下
SECOND = 3                                                  # 親密度幾級以上，挖到一半會再聞一次
Cell = tuple[int, int]


# ── 記得的事（`life["play"]["dig"]`） ─────────────────────────────────

def fresh() -> dict[str, Any]:
    """have：每一件挖到哪幾片；done：哪一天拼好的；clean：整面挖乾淨過幾次。"""
    return {"have": {}, "done": {}, "clean": 0}


def clean(data: Any) -> dict[str, Any]:
    out = fresh()
    if not isinstance(data, dict):
        return out
    have, done = data.get("have"), data.get("done")
    for relic in book.RELICS:
        if isinstance(done, dict) and relic.id in done:
            try:
                out["done"][relic.id] = date.fromisoformat(str(done[relic.id])).isoformat()
                continue
            except ValueError:
                pass
        parts = have.get(relic.id) if isinstance(have, dict) else None
        if isinstance(parts, list) and (good := sorted({n for n in parts if type(n) is int and 0 <= n < book.pieces(relic)})):
            out["have"][relic.id] = good[:book.pieces(relic) - 1]      # 全都有卻沒記到拼好了：留一片再挖，才拼得完
    if type(data.get("clean")) is int:
        out["clean"] = max(0, min(9999, data["clean"]))
    return out


def missing(log: dict[str, Any]) -> list[tuple[str, int]]:
    """還沒挖到的碎片；挖到一半的那幾件排前面。"""
    rows = [(r.id, n) for r in book.RELICS if r.id not in log["done"] for n in range(book.pieces(r)) if n not in log["have"].get(r.id, ())]
    return sorted(rows, key=lambda row: not log["have"].get(row[0]))


def keep(log: dict[str, Any], relic: book.Relic, n: int, today: date) -> bool:
    """收好一片；剛好拼完是 True。"""
    have = sorted({*log["have"].get(relic.id, []), n})
    if len(have) < book.pieces(relic):
        log["have"][relic.id] = have
        return False
    log["have"].pop(relic.id, None)
    log["done"][relic.id] = today.isoformat()
    return True


# ── 一面牆 ────────────────────────────────────────────────────────────

class Hidden(NamedTuple):
    what: str                                               # 老東西或小零碎的代號
    n: int                                                  # 第幾片；小零碎是 -1
    x: int
    y: int
    wide: int
    tall: int

    @property
    def cells(self) -> list[Cell]:
        return [(self.x + dx, self.y + dy) for dy in range(self.tall) for dx in range(self.wide)]

    @property
    def rows(self) -> book.Rows:
        return book.BIT[self.what].rows if self.n < 0 else book.piece(book.RELIC[self.what], self.n)


def _place(rng: random.Random, taken: set[Cell], what: str, n: int, wide: int, tall: int) -> Hidden | None:
    for _ in range(80):
        one = Hidden(what, n, rng.randint(0, WIDE - wide), rng.randint(0, TALL - tall), wide, tall)
        if not taken & set(one.cells):
            taken |= set(one.cells)
            return one
    return None


@dataclass
class Wall:
    layers: list[list[int]]                                 # [y][x]：還蓋著幾層
    things: list[Hidden]
    stands: int = STANDS
    shaken: int = 0
    found: list[Hidden] = field(default_factory=list)

    @property
    def fallen(self) -> bool:
        return self.shaken >= self.stands

    @property
    def over(self) -> bool:
        return self.fallen or not self.things

    def reach(self, tool: str, x: int, y: int) -> list[Cell]:
        """這樣工具碰得到哪幾格：湯匙是十字。"""
        spots = [(0, 0)] if tool == BRUSH else [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
        return [(x + dx, y + dy) for dx, dy in spots if 0 <= x + dx < WIDE and 0 <= y + dy < TALL]

    def dig(self, tool: str, x: int, y: int) -> tuple[list[Cell], list[Hidden]]:
        """挖一下：少了一層的是哪幾格、整樣露出來的是什麼。沒有東西可以挖就不算。"""
        hit = [(cx, cy) for cx, cy in self.reach(tool, x, y) if self.layers[cy][cx] > 0]
        if not hit or self.over:
            return [], []
        for cx, cy in hit:
            self.layers[cy][cx] -= 1
        self.shaken = min(self.stands, self.shaken + SHAKE[tool])
        out = [t for t in self.things if all(self.layers[cy][cx] == 0 for cx, cy in t.cells)]
        self.things = [t for t in self.things if t not in out]
        self.found += out
        return hit, out

    def seen(self, thing: Hidden) -> bool:
        """已經看得到一角了。"""
        return any(self.layers[y][x] == 0 for x, y in thing.cells)


def wall(rng: random.Random, log: dict[str, Any], nature: str = "") -> Wall:
    """一面新的牆：兩片還沒有的碎片，加一兩樣小零碎；都拼好了就四樣小零碎。"""
    taken: set[Cell] = set()
    things: list[Hidden | None] = []
    left = missing(log)
    first = left[0] if left and rng.random() < .7 else None  # 挖到一半的那一件，比較常碰得到下一片
    parts = [first] if first else []
    while len(parts) < min(2, len(left)):
        one = rng.choice(left)
        if one not in parts:
            parts.append(one)
    for name, n in parts:
        things.append(_place(rng, taken, name, n, *book.RELIC[name].cut))
    bits = [b.id for b in book.BITS]
    for name in [*(["snack"] if nature == "glutton" else []), *rng.sample(bits, 4)][:4 - len(parts) - (len(parts) == 2 and nature != "glutton")]:
        things.append(_place(rng, taken, name, -1, len(book.BIT[name].rows[0]) // book.CELL, 1))
    # 一塊一塊厚薄不同，不是每格亂跳
    thick = [(rng.uniform(0, WIDE), rng.uniform(0, TALL)) for _ in range(3)]
    thin = [(rng.uniform(0, WIDE), rng.uniform(0, TALL)) for _ in range(3)]

    def depth(x: int, y: int) -> int:
        near = min((x - a) ** 2 + (y - b) ** 2 for a, b in thick) - min((x - a) ** 2 + (y - b) ** 2 for a, b in thin)
        return 3 if near < -3 else 1 if near > 5 else 2
    return Wall([[depth(x, y) for x in range(WIDE)] for y in range(TALL)], [t for t in things if t is not None], STANDS + (SLEEPY if nature == "sleepy" else 0))


# ── 牠聞得到什麼 ──────────────────────────────────────────────────────

class Scent(NamedTuple):
    row: int = -1                                           # 哪一排；-1 是不知道
    column: int = -1


def sniff(one: Wall, rng: random.Random, nature: str = "", known: tuple[Scent, ...] = (), column: bool = False) -> Scent | None:
    """聞一下：說出某一樣東西在哪一排（`column` 是哪一行）。好奇的兩個都說得出來；貪吃的先聞到點心。"""
    rows = {s.row for s in known}
    left = [t for t in one.things if not one.seen(t)]
    fresh_ones = [t for t in left if not column and not rows & {y for _x, y in t.cells}] or left
    if not fresh_ones:
        return None
    if nature == "glutton" and (snacks := [t for t in fresh_ones if t.what == "snack"]):
        fresh_ones = snacks
    x, y = rng.choice(rng.choice(fresh_ones).cells)
    return Scent(-1, x) if column else Scent(y, x) if nature == "curious" else Scent(y)
