# -*- coding: utf-8 -*-
"""數獨(使用者 2026-12-08)。9×9,每一列、每一行、每個 3×3 宮都要剛好有 1–9。

題目保證只有一個解。難度用提示數區分(簡單約 40、普通約 32、困難約 26 個);
每日一題用日期當種子,每台電腦同一天是同一題。
"""
from __future__ import annotations

import random
from typing import NamedTuple, Optional

LEVELS = {"easy": ("簡單", 40), "normal": ("普通", 32), "hard": ("困難", 26)}
RULES = "每一列、每一行、每個粗線框起來的 3×3 宮,都要剛好填入 1–9 各一次。題目保證只有一個解。"


def _peers(i: int) -> set:
    r, c = divmod(i, 9)
    out = {r * 9 + k for k in range(9)} | {k * 9 + c for k in range(9)}
    br, bc = r // 3 * 3, c // 3 * 3
    out |= {(br + a) * 9 + bc + b for a in range(3) for b in range(3)}
    out.discard(i)
    return out


PEERS = [_peers(i) for i in range(81)]


def candidates(grid: list, i: int) -> set:
    return set(range(1, 10)) - {grid[j] for j in PEERS[i]}


def count_solutions(grid: list, limit: int = 2) -> int:
    """解的數量(數到 limit 就停)。"""
    g = list(grid)
    n = 0

    def solve() -> bool:
        nonlocal n
        best, best_c = -1, set()
        for i in range(81):
            if g[i] == 0:
                c = candidates(g, i)
                if not c:
                    return False
                if best < 0 or len(c) < len(best_c):
                    best, best_c = i, c
                    if len(c) == 1:
                        break
        if best < 0:
            n += 1
            return n >= limit
        for v in best_c:
            g[best] = v
            if solve():
                return True
        g[best] = 0
        return False

    solve()
    return n


def _full(rng: random.Random) -> list:
    g = [0] * 81

    def fill(i: int) -> bool:
        if i == 81:
            return True
        vals = list(candidates(g, i))
        rng.shuffle(vals)
        for v in vals:
            g[i] = v
            if fill(i + 1):
                return True
        g[i] = 0
        return False

    fill(0)
    return g


def generate(level: str, rng: random.Random) -> tuple:
    """(題目, 答案)。題目空格是 0。"""
    target = LEVELS.get(level, LEVELS["normal"])[1]
    solution = _full(rng)
    puzzle = list(solution)
    order = list(range(81))
    rng.shuffle(order)
    clues = 81
    for i in order:
        if clues <= target:
            break
        keep = puzzle[i]
        puzzle[i] = 0
        if count_solutions(puzzle) != 1:
            puzzle[i] = keep
        else:
            clues -= 1
    return puzzle, solution


def daily(day: str, level: str = "normal") -> tuple:
    return generate(level, random.Random(f"sudoku|{day}|{level}"))


_UNITS = ([("這一列", [r * 9 + c for c in range(9)]) for r in range(9)]
          + [("這一行", [r * 9 + c for r in range(9)]) for c in range(9)]
          + [("這個粗框", [(b // 3 * 3 + k // 3) * 9 + b % 3 * 3 + k % 3 for k in range(9)]) for b in range(9)])


class Step(NamedTuple):
    """提示的下一步：哪一格、是幾、為什麼、跟哪些格子有關。"""
    cell: int
    value: int
    why: str
    around: frozenset


def next_step(grid: list, solution: list) -> Optional[Step]:
    """現在最好想的一格；填錯的先講。已經填完是 None。"""
    for i in range(81):
        if grid[i] and grid[i] != solution[i]:
            clash = next((name for name, cells in _UNITS if i in cells and sum(grid[j] == grid[i] for j in cells) > 1), "")
            return Step(i, solution[i], f"這格的 {grid[i]} 不對，{clash}已經有 {grid[i]} 了。" if clash
                        else f"這格的 {grid[i]} 不對，再填下去會接不起來。", frozenset())
    empty = [i for i in range(81) if not grid[i]]
    if not empty:
        return None
    options = {i: candidates(grid, i) for i in empty}
    for name, cells in reversed(_UNITS):                        # 粗框最容易看，先找
        for v in range(1, 10):
            fits = [i for i in cells if v in options.get(i, ())]
            if len(fits) == 1 and all(grid[j] != v for j in cells):
                return Step(fits[0], v, f"{name}裡，{v} 只剩這一格能放。", frozenset(cells))
    for i in empty:
        if len(options[i]) == 1:
            return Step(i, solution[i], f"同列、同行、同一框的數字都去掉，只剩 {solution[i]}。", frozenset(PEERS[i]))
    i = min(empty, key=lambda k: (len(options[k]), k))
    left = "、".join(str(v) for v in sorted(options[i]))
    return Step(i, solution[i], f"這裡要多想幾步。這格可能是 {left}，答案是 {solution[i]}。", frozenset())


class Game:
    def __init__(self, puzzle: list, solution: list) -> None:
        self.puzzle = list(puzzle)
        self.solution = list(solution)
        self.grid = list(puzzle)
        self.notes: list = [set() for _ in range(81)]
        self.mistakes = 0
        self.hinted = False

    def fixed(self, i: int) -> bool:
        return self.puzzle[i] != 0

    def put(self, i: int, v: int) -> bool:
        """填數字(0 = 清掉)。填錯會記一次錯誤,但還是讓你填(畫面上標紅)。填對時同列、同行、同框的筆記跟著劃掉。"""
        if self.fixed(i) or not 0 <= v <= 9:
            return False
        self.grid[i] = v
        self.notes[i].clear()
        if v and v != self.solution[i]:
            self.mistakes += 1
        elif v:
            for j in PEERS[i]:
                self.notes[j].discard(v)
        return True

    def toggle_note(self, i: int, v: int) -> bool:
        if self.fixed(i) or self.grid[i] or not 1 <= v <= 9:
            return False
        self.notes[i] ^= {v}
        return True

    def wrong(self, i: int) -> bool:
        return self.grid[i] != 0 and self.grid[i] != self.solution[i]

    @property
    def solved(self) -> bool:
        return self.grid == self.solution

    def hint(self) -> Optional[int]:
        """填一格正確答案(最好想的那一格)。用了提示這局不列入最佳時間。"""
        step = next_step(self.grid, self.solution)
        if step is None:
            return None
        self.put(step.cell, step.value)
        self.hinted = True
        return step.cell
