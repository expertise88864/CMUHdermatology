# -*- coding: utf-8 -*-
"""數織的圖案：解完會上色，收進畫冊。每日一題照日期輪流，第二輪左右相反。10×10 照難易分三堆，各自輪流（`daily_plan`）。

題目本身沒有記是哪張圖，解完後用答案去找（以前存到一半的舊題目找不到，就沒有圖）。
"""
from __future__ import annotations

import random
from collections.abc import Container
from datetime import date
from functools import lru_cache
from typing import NamedTuple, Optional

from .. import daily_plan
from . import nonogram

COLOURS = {"R": "#e2473f", "E": "#a52a2f", "O": "#e88a2e", "Y": "#f6c445", "G": "#6cb65a", "D": "#3b7d45", "B": "#3f78d8", "C": "#8ecbee",
           "P": "#8b62c4", "M": "#f08fae", "K": "#3a3530", "N": "#8a5a3c", "T": "#d9a066", "L": "#fbd9b8", "W": "#d9dfe6", "S": "#9aa5b1", "-": "#ffffff",
           "F": "#ffffff", "I": "#2f3d6b", "A": "#cddaea", "U": "#23618f", "H": "#f4a67c", "J": "#7a5f9a"}           # 這一排只有大圖用


class Picture(NamedTuple):
    key: str
    name: str
    size: int
    cells: str                                      # 一格一個字，由左到右、由上到下

    @property
    def solution(self) -> list[int]:
        return [int(c.isupper()) for c in self.cells]

    def colour(self, i: int) -> str:
        """這一格解完的顏色；空白的格子是空字串。"""
        return COLOURS.get(self.cells[i].upper(), "")

    def turned(self) -> Picture:
        rows = (self.cells[k:k + self.size] for k in range(0, len(self.cells), self.size))
        return self._replace(cells="".join(row[::-1] for row in rows))

    def puzzle(self) -> tuple[list, list, list[int]]:
        solution, n = self.solution, self.size
        return ([nonogram.clues(solution[r * n:(r + 1) * n]) for r in range(n)], [nonogram.clues(solution[c::n]) for c in range(n)], solution)


@lru_cache(maxsize=1)
def every() -> tuple[Picture, ...]:
    from .nonogram_art import ART
    out = []
    for block in ART.split("\n\n"):
        head, *rows = block.split("\n")
        key, name = head.split(" ", 1)
        out.append(Picture(key, name, len(rows), "".join(rows)))
    return tuple(out)


class Mural(NamedTuple):
    """30×20 的大圖，切成六塊 10×10，每一塊是一題（`nonogram_mural`）。"""
    key: str
    name: str
    cells: str
    W = 30
    H = 20

    @staticmethod
    def piece_at(i: int) -> int:
        return i // 300 * 3 + i % 30 // 10

    def piece(self, k: int) -> Picture:
        rows = (self.cells[r * 30 + k % 3 * 10:][:10] for r in range(k // 3 * 10, k // 3 * 10 + 10))
        return Picture(f"{self.key}{k}", self.name, 10, "".join(rows))

    def missing(self, have: Container[str]) -> list[str]:
        """還沒拼好的塊。"""
        return [f"{self.key}{k}" for k in range(6) if f"{self.key}{k}" not in have]


@lru_cache(maxsize=1)
def murals() -> tuple[Mural, ...]:
    from .nonogram_art import MURALS
    out = []
    for block in MURALS.split("\n\n"):
        head, *rows = block.split("\n")
        key, name = head.split(" ", 1)
        out.append(Mural(key, name, "".join(rows)))
    return tuple(out)


@lru_cache(maxsize=1)
def pieces() -> dict[str, Picture]:
    return {(piece := mural.piece(k)).key: piece for mural in murals() for k in range(6)}


@lru_cache(maxsize=1)
def _by_solution() -> dict[tuple[int, ...], Picture]:
    return {tuple(look.solution): look for p in every() for look in (p.turned(), p)}


def find(solution: list) -> Optional[Picture]:
    return _by_solution().get(tuple(int(bool(v)) for v in solution))


@lru_cache(maxsize=1)
def tiers() -> dict[str, tuple[Picture, ...]]:
    """10×10 的圖照要推幾輪才解得完分三堆，一樣多。"""
    mine = sorted((p for p in every() if p.size == 10), key=lambda p: (nonogram.effort(*p.puzzle()[:2]), p.key))
    third = len(mine) / 3
    return {name: tuple(mine[round(third * k):round(third * (k + 1))]) for k, name in enumerate(("easy", "normal", "hard"))}


_TURNS = {"easy": (0, 1), "normal": (2, 3, 5, 6), "hard": (4,)}      # 每一堆一週用在哪幾天；週末的 10×10 是普通的


def daily(day: str, size: int) -> Picture:
    when = date.fromisoformat(day)
    mine, count, name = [p for p in every() if p.size == size], when.toordinal(), str(size)
    if size == 10 and daily_plan.step(when):
        name = next(tier for tier, days in _TURNS.items() if when.weekday() in days)
        mine = list(tiers()[name])
        count = (when - daily_plan.START).days // 7 * len(_TURNS[name]) + _TURNS[name].index(when.weekday())
    turn, at = divmod(count, len(mine))
    random.Random(f"nonogram|{name}|{turn}").shuffle(mine)
    return mine[at].turned() if turn % 2 else mine[at]


def another(size: int, rng: random.Random, have: Container[str], skip: Container[str]) -> Optional[Picture]:
    """隨機一張還沒收集到的；都有了就一半機會再出一張舊的。None＝出一題沒有圖案的。"""
    mine = [p for p in every() if p.size == size and p.key not in skip]
    fresh = [p for p in mine if p.key not in have]
    if fresh:
        return rng.choice(fresh)
    return rng.choice(mine).turned() if mine and rng.random() < .5 else None
