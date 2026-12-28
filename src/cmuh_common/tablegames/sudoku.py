# -*- coding: utf-8 -*-
"""數獨(使用者 2026-12-08)。9×9,每一列、每一行、每個 3×3 宮都要剛好有 1–9;另有兩分鐘的 6×6。

題目保證只有一個解,而且一定推得出來。難度看「要用到哪些想法」,不是看給了幾個數字:
  簡單:每一步都看得出「這個框裡,這個數字只剩一格能放」。
  普通:還要看整列整行,或算一格只剩哪個數字。6×6 大多和簡單一樣好想。
  困難:一定要用到「數字擠在一排」或「兩格兩個數字」,但不會更難。
  對角線:想法和普通一樣,多了兩條斜線可以看。
每日一題用日期當種子,每台電腦同一天是同一題;哪一天是哪一級看 `daily_plan`。
"""
from __future__ import annotations

import random
from datetime import date
from functools import lru_cache
from typing import NamedTuple, Optional

from .. import daily_plan

LEVELS = {"easy": ("簡單", 40), "normal": ("普通", 32), "hard": ("困難", 26)}
MINI = ("6×6", 14)
SLANT = ("對角線", 26)                                       # 週末的：左上到右下、右上到左下也要 1–9 各一次
RULES = ("每一列、每一行、每個粗線框起來的 3×3 宮，都要剛好填入 1–9 各一次。題目保證只有一個解，不用猜。\n"
         "6×6 的只用 1–6，粗框是兩列三行。對角線的那種，有顏色的兩條斜線也要 1–9 各一次。\n\n"
         "鍵盤：數字鍵填數字，Shift 加數字寫筆記，空白鍵切換筆記，方向鍵移動，Ctrl+Z 復原。")

#: 會用到的想法,由簡單到難:代號 → (名稱, 一句話怎麼看)
WAYS = {
    "box": ("框裡找位置", "挑一個數字，看它在這個框裡還能放哪裡"),
    "line": ("整排找位置", "挑一個數字，看它在這一排還能放哪裡"),
    "only": ("只剩一個數", "同列、同行、同框有的都去掉，看這格還剩什麼"),
    "squeeze": ("擠在一排", "一個數字在框裡只剩同一排能放，那一排別的地方就不能放"),
    "pair": ("兩格兩個數", "兩格剛好只放那兩個數字，別的格就不能放它們"),
}
_EASY, _NARROW = frozenset({"box"}), frozenset({"squeeze", "pair"})


class Board:
    """一種大小的格子怎麼分。"""

    def __init__(self, n: int, slant: bool = False) -> None:
        self.n = n
        self.across = 3                                         # 一個框有幾行
        self.down = down = n // 3                               # 一個框有幾列
        self.cells = n * n
        self.numbers = range(1, n + 1)
        self.units = ([("這一列", tuple(r * n + c for c in range(n))) for r in range(n)]
                      + [("這一行", tuple(r * n + c for r in range(n))) for c in range(n)]
                      + [("這個粗框", tuple((b // down * down + k // 3) * n + b % down * 3 + k % 3 for k in range(n))) for b in range(n)])
        self.lines = [frozenset(cells) for _name, cells in self.units[:2 * n]]
        self.boxes = [frozenset(cells) for _name, cells in self.units[2 * n:]]
        self.slants = (tuple(range(0, n * n, n + 1)), tuple(range(n - 1, n * n - 1, n - 1))) if slant else ()
        self.units = [("這條斜線", cells) for cells in self.slants] + self.units        # 放前面：找的時候從後面（粗框）找起
        self.crossings = [(tuple(box & line), tuple(box - line), tuple(line - box)) for box in self.boxes for line in self.lines if box & line]
        self.peers = [{j for _name, cells in self.units if i in cells for j in cells} - {i} for i in range(self.cells)]


@lru_cache(maxsize=3)
def board(cells: int, slant: bool = False) -> Board:
    """`cells` 是一共幾格(81 或 36)；`slant` 是兩條斜線也算一排。"""
    return Board({81: 9, 36: 6}[cells], slant)


PEERS = board(81).peers


def candidates(grid: list, i: int, slant: bool = False) -> set:
    return set(board(len(grid), slant).numbers) - candidates_taken(grid, i, slant)


def candidates_taken(grid: list, i: int, slant: bool = False) -> set:
    """這一格的同排、同框（和斜線）已經有的數字。"""
    return {grid[j] for j in board(len(grid), slant).peers[i]}


def count_solutions(grid: list, limit: int = 2, slant: bool = False) -> int:
    """解的數量(數到 limit 就停)；給的數字自己就衝突是 0。"""
    g = list(grid)
    if any(v and v in candidates_taken(g, i, slant) for i, v in enumerate(g)):
        return 0
    n = 0

    def solve() -> bool:
        nonlocal n
        best, best_c = -1, set()
        for i in range(len(g)):
            if g[i] == 0:
                c = candidates(g, i, slant)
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


def _full(rng: random.Random, cells: int = 81) -> list:
    g = [0] * cells

    def fill(i: int) -> bool:
        if i == cells:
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


def _full_slant(rng: random.Random) -> list:
    """填滿的對角線盤面：每次先填最沒得選的那一格，斜線才不會到最後填不下去。"""
    g, shape = [0] * 81, board(81, True)

    def fill() -> bool:
        options = [(len(c := candidates(g, i, True)), i, c) for i in range(81) if not g[i]]
        if not options:
            return True
        few = min(options)[0]
        _n, i, left = rng.choice([o for o in options if o[0] == few])
        for v in rng.sample(sorted(left), few):
            g[i] = v
            if all(g[j] or candidates(g, j, True) for j in shape.peers[i]) and fill():
                return True
        g[i] = 0
        return False

    fill()
    return g


def _plain(grid: list, i: int, v: int, allowed: frozenset, slant: bool = False) -> bool:
    """剛挖掉的這一格馬上就填得回來(挖之前推得完的話,現在也一定推得完),不必整題重推。"""
    shape = board(len(grid), slant)
    if v not in candidates(grid, i, slant):
        return False
    for k, (_name, cells) in enumerate(shape.units):
        if i in cells and ("box" if k >= len(shape.units) - shape.n else "line") in allowed and not any(
                not grid[j] and j != i and all(grid[p] != v for p in shape.peers[j]) for j in cells):
            return True
    return False


def _can(grid: list, narrow: bool, slant: bool = False) -> bool:
    """推得完嗎:和 `ways` 同樣的想法,但只答行不行(候選數是一個整數的各個位元),出題要問幾十次所以要快。"""
    shape = board(len(grid), slant)
    left = [0 if v else sum(1 << n for n in candidates(grid, i, slant)) for i, v in enumerate(grid)]
    todo = grid.count(0)

    def cut(cells: tuple, gone: int) -> bool:
        changed = False
        for i in cells:
            if left[i] & gone:
                left[i] &= ~gone
                changed = True
        return changed

    def fill(i: int, bit: int) -> None:
        nonlocal todo
        left[i] = 0
        todo -= 1
        for j in shape.peers[i]:
            left[j] &= ~bit

    while todo:
        moved = False
        for i, m in enumerate(left):
            if m and not m & (m - 1):
                fill(i, m)
                moved = True
        for _name, cells in shape.units:
            once = twice = 0
            for i in cells:
                twice |= once & left[i]
                once |= left[i]
            if alone := once & ~twice:
                for i in cells:
                    if bit := left[i] & alone:
                        if bit & (bit - 1):                      # 一格要放兩個數字:走不通
                            return False
                        fill(i, bit)
                        moved = True
        if moved or not todo:
            continue
        if not narrow:
            return False
        for both, box, line in shape.crossings:
            a, b, c = (_any(left, cells) for cells in (both, box, line))
            moved = cut(line, a & ~b & c) or moved
            moved = cut(box, a & ~c & b) or moved
        for _name, cells in shape.units:
            free = [i for i in cells if left[i]]
            for k, i in enumerate(free):
                if left[i].bit_count() == 2 and left[i] in (left[j] for j in free[k + 1:]):
                    moved = cut(tuple(j for j in free if left[j] != left[i]), left[i]) or moved
            where: dict[int, int] = {}
            for n in shape.numbers:
                spots = sum(1 << k for k, i in enumerate(free) if left[i] >> n & 1)
                if spots.bit_count() == 2 and spots in where:
                    pair = 1 << n | 1 << where[spots]
                    moved = cut(tuple(i for k, i in enumerate(free) if spots >> k & 1), ~pair) or moved
                where.setdefault(spots, n)
        if not moved:
            return False
    return True


def _any(left: list, cells: tuple) -> int:
    out = 0
    for i in cells:
        out |= left[i]
    return out


def _dig(rng: random.Random, cells: int, target: int, allowed: frozenset, slant: bool = False) -> tuple[list, list]:
    """從填滿的盤面一格一格挖空;每挖一格都確認只用 `allowed` 的想法還推得出來(推得出來就只有一個解)。"""
    solution = _full_slant(rng) if slant else _full(rng, cells)
    puzzle, order, clues = list(solution), list(range(cells)), cells
    rng.shuffle(order)
    for i in order:
        if clues <= target:
            break
        keep, puzzle[i] = puzzle[i], 0
        if _plain(puzzle, i, keep, allowed, slant) or (ways(puzzle, allowed) is not None if allowed == _EASY else _can(puzzle, bool(allowed & _NARROW), slant)):
            clues -= 1
        else:
            puzzle[i] = keep
    return puzzle, solution


def generate(level: str, rng: random.Random) -> tuple:
    """(題目, 答案)。題目空格是 0。做出來的題目一定要用到那一級的想法,不然重做。"""
    target = LEVELS.get(level, LEVELS["normal"])[1]
    while True:
        if level == "mini":
            return _dig(rng, 36, MINI[1], frozenset({"box", "line", "only"}))
        if level == "slant":
            return _dig(rng, 81, SLANT[1], frozenset({"box", "line", "only"}), True)
        if level == "easy":
            return _dig(rng, 81, target, _EASY)
        puzzle, solution = _dig(rng, 81, target, frozenset(WAYS) if level == "hard" else frozenset({"box", "line", "only"}))
        used = ways(puzzle, frozenset(WAYS)) or {}
        if used.keys() & _NARROW if level == "hard" else used.get("line", 0) + used.get("only", 0) >= 2:
            return puzzle, solution


@lru_cache(maxsize=4)
def _daily(day: str, level: str) -> tuple:
    return generate(level, random.Random(f"sudoku|{day}|{level}"))


def daily_level(day: str) -> str:
    """每日一題那一天是哪一級（`LEVELS` 或 "slant"）。"""
    level = daily_plan.step(date.fromisoformat(day)) or "normal"
    return "slant" if level == "special" else level


def daily(day: str, level: str = "") -> tuple:
    puzzle, solution = _daily(day, level or daily_level(day))
    return list(puzzle), list(solution)


# ── 推理 ──────────────────────────────────────────────────────────────

def _single(options: dict, shape: Board) -> Optional[tuple]:
    """不用刪候選數就看得出來的一格:(格子, 數字, 哪一排, 哪一種想法)。"""
    for name, cells in reversed(shape.units):                   # 粗框最容易看,先找
        seen: dict = {}
        for i in cells:
            for v in options.get(i, ()):
                seen[v] = -1 if v in seen else i
        for v in sorted(seen):
            if seen[v] >= 0:
                return seen[v], v, (name, cells), "box" if name == "這個粗框" else "line"
    return next(((i, next(iter(c)), None, "only") for i, c in options.items() if len(c) == 1), None)


def _narrow(options: dict, shape: Board) -> Optional[tuple]:
    """刪掉一些候選數:({(格子, 數字)}, 為什麼, 看哪幾格, 哪一種想法, 靠哪幾格的哪個數字)。找不到是 None。"""
    for box in shape.boxes:                                     # 數字被限制在一排
        for line in shape.lines:
            both = box & line
            if not both:
                continue
            for v in shape.numbers:
                here = [i for i in both if v in options.get(i, ())]
                if not here:
                    continue
                in_box = [i for i in box - line if v in options.get(i, ())]
                in_line = [i for i in line - box if v in options.get(i, ())]
                if in_line and not in_box:
                    return {(i, v) for i in in_line}, f"有一個粗框裡的 {v} 都擠在同一排，所以那一排的其他格不能放 {v}", box, "squeeze", {(i, v) for i in here}
                if in_box and not in_line:
                    return {(i, v) for i in in_box}, f"有一排的 {v} 都擠在同一個粗框裡，所以那一框的其他格不能放 {v}", line, "squeeze", {(i, v) for i in here}
    for name, cells in shape.units:                             # 兩格兩個數字
        free = [i for i in cells if i in options]
        for k, a in enumerate(free):
            for b in free[k + 1:]:
                pair = options[a] | options[b]
                if len(pair) == 2:
                    gone = {(i, v) for i in free if i not in (a, b) for v in options[i] & pair}
                    x, y = sorted(pair)
                    if gone:
                        return gone, f"{name}有兩格只能放 {x} 和 {y}，所以其他格不能放這兩個數字", frozenset((a, b)), "pair", {(i, v) for i in (a, b) for v in options[i]}
        spots = {v: [i for i in free if v in options[i]] for v in shape.numbers}
        for v in shape.numbers:
            for w in range(v + 1, shape.n + 1):
                if len(spots[v]) == 2 and spots[v] == spots[w]:
                    gone = {(i, n) for i in spots[v] for n in options[i] - {v, w}}
                    if gone:
                        return gone, f"{name}的 {v} 和 {w} 都只剩同樣兩格能放，所以那兩格不能放別的", frozenset(spots[v]), "pair", {(i, n) for i in spots[v] for n in (v, w)}
    return None


def ways(grid: list, allowed: frozenset = frozenset(WAYS), slant: bool = False) -> Optional[dict[str, int]]:
    """只用 `allowed` 的想法解到底，每一種用了幾次；解不完是 None。每一步都先用最簡單的。"""
    shape = board(len(grid), slant)
    options = {i: candidates(grid, i, slant) for i in range(len(grid)) if not grid[i]}
    used: dict[str, int] = {}
    while options:
        found = _single(options, shape)
        if found is not None:
            i, v, _unit, way = found
            if way not in allowed and len(options) > shape.n:   # 快填完時剩的那幾格一眼就看得出來，不算
                return None
            used[way] = used.get(way, 0) + 1
            del options[i]
            for j in shape.peers[i]:
                if j in options:
                    options[j].discard(v)
                    if not options[j]:
                        return None
            continue
        cut = _narrow(options, shape) if allowed & _NARROW else None
        if cut is None:
            return None
        used[cut[3]] = used.get(cut[3], 0) + 1
        for i, v in cut[0]:
            options[i].discard(v)
            if not options[i]:
                return None
    return used


def solvable(grid: list, pairs: bool) -> bool:
    """只靠推理解得完嗎;`pairs` = 可以用刪候選數的想法。"""
    return ways(grid, frozenset(WAYS) if pairs else frozenset(WAYS) - _NARROW) is not None


class Step(NamedTuple):
    """提示的下一步：哪一格、是幾、為什麼、跟哪些格子有關。"""
    cell: int
    value: int
    why: str
    around: frozenset
    way: str = ""                                               # 用的是哪一種想法（`WAYS`）；空的是改錯
    because: frozenset = frozenset()                            # 已經填好的哪幾格擋住了別的地方
    marks: frozenset = frozenset()                              # (空格, 數字)：說到的那幾格還能放什麼


def _blockers(grid: list, cells: tuple, target: int, v: int, shape: Board) -> frozenset:
    """這一排的其他空格被哪幾個 `v` 擋住；一個能擋好幾格的先算。"""
    left = {i for i in cells if not grid[i] and i != target}
    known = [i for i in range(len(grid)) if grid[i] == v]
    out = set()
    while left:
        best = max(known, key=lambda k: len(left & shape.peers[k]), default=-1)
        if best < 0 or not left & shape.peers[best]:
            break
        out.add(best)
        left -= shape.peers[best]
    return frozenset(out)


def _together(reasons: list[str]) -> str:
    """兩個理由說的是同一件事（兩排都這樣）時，合成一句。"""
    if len(reasons) == 2 and reasons[0] == reasons[1]:
        reasons = [reasons[0].replace("有一", "有兩").replace("都擠在同一", "各擠在一").replace("那一", "那兩")]
    return "".join(f"{reason}。" for reason in reasons)


def next_step(grid: list, solution: list, slant: bool = False) -> Optional[Step]:
    """現在最好想的一格；填錯的先講。已經填完是 None。"""
    shape = board(len(grid), slant)
    for i in range(len(grid)):
        if grid[i] and grid[i] != solution[i]:
            clash = next((name for name, cells in shape.units if i in cells and sum(grid[j] == grid[i] for j in cells) > 1), "")
            return Step(i, solution[i], f"這格的 {grid[i]} 不對，{clash}已經有 {grid[i]} 了。" if clash
                        else f"這格的 {grid[i]} 不對，再填下去會接不起來。", frozenset())
    empty = [i for i in range(len(grid)) if not grid[i]]
    if not empty:
        return None
    options = {i: candidates(grid, i, slant) for i in empty}
    cuts: list = []
    while (found := _single(options, shape)) is None and (cut := _narrow(options, shape)) is not None:
        cuts.append(cut)
        for i, v in cut[0]:
            options[i].discard(v)
    if found is not None:
        i, v, unit, way = found
        area = {(j, v) for j in unit[1]} if unit else {(i, n) for n in shape.numbers}
        used = [cut for cut in cuts if cut[0] & area]                        # 只說跟這一格有關的
        because = frozenset() if used or not unit else _blockers(grid, unit[1], i, v, shape)
        slanted = "、斜線" if any(i in cells for cells in shape.slants) else ""
        end = f"{unit[0]}裡，{v} 只剩這一格能放。" if unit else f"{'這格' if used else f'同列、同行、同一框{slanted}的數字都去掉，' + chr(10)}只剩 {v}。"
        if because:
            end += f"\n其他空格都被圈起來的 {v} 擋住了。"
        around = frozenset().union(*(cut[2] for cut in used)) if used else frozenset(unit[1] if unit else shape.peers[i])
        why = _together([cut[1] for cut in used[-2:]]).replace("，所以", "，\n所以").replace("。", "。\n") + ("所以" if used else "") + end
        return Step(i, v, why, around, used[-1][3] if used else way, because,
                    frozenset(mark for cut in used[-2:] for mark in cut[4]))
    options = {i: candidates(grid, i, slant) for i in empty}
    i = min(empty, key=lambda k: (len(options[k]), k))
    left = "、".join(str(v) for v in sorted(options[i]))
    return Step(i, solution[i], f"這裡要多想幾步。這格可能是 {left}，答案是 {solution[i]}。", frozenset())


class Game:
    def __init__(self, puzzle: list, solution: list, slant: bool = False) -> None:
        self.slant = slant                                      # 兩條斜線也算一排
        self.puzzle = list(puzzle)
        self.solution = list(solution)
        self.grid = list(puzzle)
        self.notes: list = [set() for _ in puzzle]
        self.mistakes = 0
        self.hinted = False

    def intact(self, cells: int) -> bool:
        """讀回來的這一局每一格都說得通，大小也對（存檔壞掉時用來認）。"""
        n, lists = board(cells).n, (self.puzzle, self.solution, self.grid)
        return (all(isinstance(c, list) and len(c) == cells for c in (*lists, self.notes))
                and all(type(v) is int and 0 <= v <= n for c in lists for v in c)
                and isinstance(self.slant, bool) and all(len({self.solution[i] for i in unit} - {0}) == n for _name, unit in board(cells, self.slant).units)
                and all(p in (0, s) and p in (0, g) for p, s, g in zip(self.puzzle, self.solution, self.grid, strict=True))
                and all(isinstance(note, set) and note <= set(range(1, n + 1)) for note in self.notes)
                and type(self.mistakes) is int and isinstance(self.hinted, bool))

    @property
    def shape(self) -> Board:
        return board(len(self.puzzle), self.slant)

    def fixed(self, i: int) -> bool:
        return self.puzzle[i] != 0

    def put(self, i: int, v: int) -> bool:
        """填數字(0 = 清掉)。填錯會記一次錯誤,但還是讓你填(畫面上標紅)。填對時同列、同行、同框的筆記跟著劃掉。"""
        if self.fixed(i) or not 0 <= v <= self.shape.n:
            return False
        self.grid[i] = v
        self.notes[i].clear()
        if v and v != self.solution[i]:
            self.mistakes += 1
        elif v:
            for j in self.shape.peers[i]:
                self.notes[j].discard(v)
        return True

    def toggle_note(self, i: int, v: int) -> bool:
        if self.fixed(i) or self.grid[i] or not 1 <= v <= self.shape.n:
            return False
        self.notes[i] ^= {v}
        return True

    def fill_notes(self) -> None:
        """每個空格都寫上還能放的數字(不會說答案,只是省掉抄寫)。"""
        for i, v in enumerate(self.grid):
            if not v:
                self.notes[i] = candidates(self.grid, i, self.slant)

    def finished_units(self, i: int) -> list[tuple]:
        """這一格所在的列、行、框裡，已經全部填對的。"""
        return [cells for _name, cells in self.shape.units if i in cells and all(self.grid[j] == self.solution[j] for j in cells)]

    def wrong(self, i: int) -> bool:
        return self.grid[i] != 0 and self.grid[i] != self.solution[i]

    @property
    def solved(self) -> bool:
        return self.grid == self.solution

    def hint(self) -> Optional[int]:
        """填一格正確答案(最好想的那一格)。用了提示這局不列入最佳時間。"""
        step = next_step(self.grid, self.solution, self.slant)
        if step is None:
            return None
        self.put(step.cell, step.value)
        self.hinted = True
        return step.cell
