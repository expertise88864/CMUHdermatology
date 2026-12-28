"""骰子撲克裡「認真」的小算怎麼想（使用者 2026-12-27）。純計算，不碰 Tk。

五顆骰子不管順序只有 252 種樣子。先給每一種樣子一個分數：填哪一格最好、那一格現在用掉可不可惜、
離上半部的 35 分獎勵還有多遠。再倒著算：手上留這幾顆，剩下的重擲，平均會拿到多少；
每一種留法都算過，挑平均最高的。這一回合是算到底的，後面的回合只用平均行情估計，所以不是每次都對。
牠用的骰子跟玩家一樣，看不到還沒擲的。
"""
from __future__ import annotations

import itertools
from collections.abc import Sequence
from functools import lru_cache
from math import erf, sqrt

from . import dicepoker as dp

Dice = tuple[int, ...]                                       # 由小到大
_FULL: tuple[Dice, ...] = tuple(itertools.combinations_with_replacement(range(1, 7), 5))
_PART: tuple[tuple[Dice, ...], ...] = tuple(tuple(itertools.combinations_with_replacement(range(1, 7), n)) for n in range(6))
#: 每一格平均拿得到幾分：只剩這一格時，和十三格都還空著時
_ALONE: dict[str, float] = dict(zip(dp.CATS, (2.1, 4.2, 6.3, 8.4, 10.5, 12.6, 15.2, 5.6, 9.2, 18.5, 10.6, 2.3, 23.3), strict=True))
_OPEN: dict[str, float] = dict(zip(dp.CATS, (2.1, 5.3, 8.6, 12.2, 15.7, 19.2, 21.7, 13.1, 22.6, 29.5, 32.7, 16.9, 22.0), strict=True))
_USUAL: dict[str, float] = dict(zip(dp.UPPER, (2.1, 2.6, 2.9, 3.0, 3.1, 3.2), strict=True))      # 上半部平均擲得到幾顆


def par(cat: str, left: int) -> float:
    """還有 `left` 格沒填時，這一格留著平均值幾分。"""
    return _ALONE[cat] + (_OPEN[cat] - _ALONE[cat]) * sqrt((left - 1) / 12)


def bonus(upper: int, faces: Sequence[str]) -> float:
    """上半部已經有 `upper` 分、還剩這幾格時，35 分獎勵平均值多少。"""
    need = dp.BONUS_AT - upper
    if need <= 0 or not faces:
        return dp.BONUS if need <= 0 else 0.0
    points = {f: dp.UPPER.index(f) + 1 for f in faces}
    mean, spread = sum(_USUAL[f] * n for f, n in points.items()), sqrt(sum(n * n for n in points.values())) * .95
    return dp.BONUS * (1 + erf((mean - need + .5) / spread / sqrt(2))) / 2


def worth(sheet: dp.Sheet) -> dict[Dice, tuple[float, str]]:
    """最後擲成每一種樣子時：值多少、該填哪一格。"""
    left = sheet.open()
    faces, upper = [c for c in left if c in dp.UPPER], sheet.upper()
    cost = {c: par(c, len(left)) for c in left}
    later = {(c, s): bonus(upper + s, [f for f in faces if f != c]) for c in faces for s in range(0, 31, dp.UPPER.index(c) + 1)}
    now = bonus(upper, faces)
    out = {}
    for dice in _FULL:
        best = (-1e9, "")
        for c in left:
            s = _score(c, dice)
            best = max(best, (s - cost[c] + (later[c, s] if c in dp.UPPER else now), c))
        out[dice] = best
    return out


@lru_cache(maxsize=None)
def _score(cat: str, dice: Dice) -> int:
    return dp.score(cat, dice)


@lru_cache(maxsize=None)
def _keeps(dice: Dice) -> tuple[Dice, ...]:
    return tuple({some: None for n in range(5, -1, -1) for some in itertools.combinations(dice, n)})


def after_rolling(values: dict[Dice, float]) -> dict[Dice, float]:
    """留下這幾顆、其他的重擲一次，平均會是多少。一顆一顆加回去算。"""
    out = dict(values)
    for n in range(4, -1, -1):
        for kept in _PART[n]:
            out[kept] = sum(out[tuple(sorted((*kept, face)))] for face in range(1, 7)) / 6
    return out


def best_keep(means: dict[Dice, float], dice: Sequence[int]) -> Dice:
    """平均最高的留法；一樣好就留多一點。"""
    return max(_keeps(tuple(sorted(dice))), key=lambda kept: (round(means[kept], 9), len(kept)))


def plan(sheet: dp.Sheet) -> tuple[dict[Dice, float], dict[Dice, float], dict[Dice, tuple[float, str]]]:
    """（還能擲兩次時每一種留法的平均, 還能擲一次時的, 擲完該填哪一格）。"""
    end = worth(sheet)
    last = after_rolling({d: v for d, (v, _c) in end.items()})
    first = after_rolling({d: max(last[k] for k in _keeps(d)) for d in _FULL})
    return first, last, end


def held(dice: Sequence[int], kept: Dice) -> list[bool]:
    left, out = list(kept), []
    for d in dice:
        out.append(d in left)
        if d in left:
            left.remove(d)
    return out


def advice(player: dp.Player) -> tuple[Dice, str]:
    """（留哪幾顆, 要填哪一格）；全部留著就是現在該填了。"""
    first, last, end = plan(player.sheet)
    dice = tuple(sorted(player.dice))
    kept = dice if player.rolls >= 3 else best_keep(first if player.rolls == 1 else last, dice)
    return kept, end[dice][1]


def turn(p: dp.Player, seen: list[dp.Throw] | None = None) -> str:
    """認真走一回合，回填了哪一格；`seen` 記下每一次擲的。"""
    seen = [] if seen is None else seen
    first, last, end = plan(p.sheet)
    p.roll()
    for means in (first, last):
        kept = best_keep(means, p.dice)
        if len(kept) == 5:
            break
        p.held = held(p.dice, kept)
        seen.append((list(p.dice), list(p.held)))
        p.roll()
    seen.append((list(p.dice), [True] * 5))
    cat = end[tuple(sorted(p.dice))][1]
    p.fill(cat)
    return cat
