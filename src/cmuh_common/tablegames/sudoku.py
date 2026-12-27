# -*- coding: utf-8 -*-
"""數獨(使用者 2026-12-08)。9×9,每一列、每一行、每個 3×3 宮都要剛好有 1–9。

題目保證只有一個解,而且一定推得出來。簡單、普通(約 40、32 個數字)只要看「哪個數字只剩一格能放」;
困難一定要用到「數字被限制在一排」或「兩格兩個數字」這種想法,但不會更難(2026-12-27);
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
    """(題目, 答案)。題目空格是 0。每挖一格都確認還推得出來(推得出來就只有一個解)。"""
    target, hard = LEVELS.get(level, LEVELS["normal"])[1], level == "hard"
    while True:
        solution = _full(rng)
        puzzle = list(solution)
        order = list(range(81))
        rng.shuffle(order)
        clues = 81
        for i in order:
            if clues <= target:
                break
            keep, puzzle[i] = puzzle[i], 0
            if solvable(puzzle, pairs=hard):
                clues -= 1
            else:
                puzzle[i] = keep
        if not hard or not solvable(puzzle, pairs=False):
            return puzzle, solution


def daily(day: str, level: str = "normal") -> tuple:
    return generate(level, random.Random(f"sudoku|{day}|{level}"))


_UNITS = ([("這一列", [r * 9 + c for c in range(9)]) for r in range(9)]
          + [("這一行", [r * 9 + c for r in range(9)]) for c in range(9)]
          + [("這個粗框", [(b // 3 * 3 + k // 3) * 9 + b % 3 * 3 + k % 3 for k in range(9)]) for b in range(9)])


_LINES, _BOXES = [frozenset(cells) for _n, cells in _UNITS[:18]], [frozenset(cells) for _n, cells in _UNITS[18:]]
_ALL_UNITS = [(name, tuple(cells)) for name, cells in _UNITS]


def _single(options: dict) -> Optional[tuple]:
    """不用刪候選數就看得出來的一格:(格子, 數字, 哪一排)。"""
    for name, cells in reversed(_ALL_UNITS):                    # 粗框最容易看,先找
        seen: dict = {}
        for i in cells:
            for v in options.get(i, ()):
                seen[v] = -1 if v in seen else i
        for v in sorted(seen):
            if seen[v] >= 0:
                return seen[v], v, (name, cells)
    return next(((i, next(iter(c)), None) for i, c in options.items() if len(c) == 1), None)


def _narrow(options: dict) -> Optional[tuple]:
    """刪掉一些候選數:({(格子, 數字)}, 為什麼, 看哪幾格)。找不到是 None。"""
    for box in _BOXES:                                          # 數字被限制在一排
        for line in _LINES:
            both = box & line
            if not both:
                continue
            for v in range(1, 10):
                here = [i for i in both if v in options.get(i, ())]
                if not here:
                    continue
                in_box = [i for i in box - line if v in options.get(i, ())]
                in_line = [i for i in line - box if v in options.get(i, ())]
                if in_line and not in_box:
                    return {(i, v) for i in in_line}, f"有一個粗框裡的 {v} 都擠在同一排，所以那一排的其他格不能放 {v}", box
                if in_box and not in_line:
                    return {(i, v) for i in in_box}, f"有一排的 {v} 都擠在同一個粗框裡，所以那一框的其他格不能放 {v}", line
    for name, cells in _ALL_UNITS:                              # 兩格兩個數字
        free = [i for i in cells if i in options]
        for k, a in enumerate(free):
            for b in free[k + 1:]:
                pair = options[a] | options[b]
                if len(pair) == 2:
                    gone = {(i, v) for i in free if i not in (a, b) for v in options[i] & pair}
                    x, y = sorted(pair)
                    if gone:
                        return gone, f"{name}有兩格只能放 {x} 和 {y}，所以其他格不能放這兩個數字", frozenset((a, b))
        spots = {v: [i for i in free if v in options[i]] for v in range(1, 10)}
        for v in range(1, 10):
            for w in range(v + 1, 10):
                if len(spots[v]) == 2 and spots[v] == spots[w]:
                    gone = {(i, n) for i in spots[v] for n in options[i] - {v, w}}
                    if gone:
                        return gone, f"{name}的 {v} 和 {w} 都只剩同樣兩格能放，所以那兩格不能放別的", frozenset(spots[v])
    return None


def solvable(grid: list, pairs: bool) -> bool:
    """只靠推理解得完嗎;`pairs` = 可以用刪候選數的想法。"""
    options = {i: candidates(grid, i) for i in range(81) if not grid[i]}
    while options:
        found = _single(options)
        if found is not None:
            i, v, _unit = found
            del options[i]
            for j in PEERS[i]:
                if j in options:
                    options[j].discard(v)
                    if not options[j]:
                        return False
            continue
        cut = _narrow(options) if pairs else None
        if cut is None:
            return False
        for i, v in cut[0]:
            options[i].discard(v)
            if not options[i]:
                return False
    return True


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
    cuts: list = []
    while (found := _single(options)) is None and (cut := _narrow(options)) is not None:
        cuts.append(cut)
        for i, v in cut[0]:
            options[i].discard(v)
    if found is not None:
        i, v, unit = found
        area = {(j, v) for j in unit[1]} if unit else {(i, n) for n in range(1, 10)}
        used = [cut for cut in cuts if cut[0] & area]                        # 只說跟這一格有關的
        end = f"{unit[0]}裡，{v} 只剩這一格能放。" if unit else f"{'這格' if used else '同列、同行、同一框的數字都去掉，'}只剩 {v}。"
        around = frozenset().union(*(cut[2] for cut in used)) if used else frozenset(unit[1] if unit else PEERS[i])
        return Step(i, v, "；".join(cut[1] for cut in used[-2:]) + ("。所以" if used else "") + end, around)
    options = {i: candidates(grid, i) for i in empty}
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
