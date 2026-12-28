# -*- coding: utf-8 -*-
"""數織(使用者 2026-12-08)。照每一列、每一行旁邊的數字,把格子塗黑。

題目用「一行一行推理就能解完」的線推理器驗證過:保證只有一個解,而且不用猜。
大小 10×10、15×15;有圖案的題目在 nonogram_pictures,這裡是規則和沒有圖案的隨機題。
"""
from __future__ import annotations

import random
from functools import lru_cache
from typing import Optional

SIZES = {"10": 10, "15": 15}
RULES = ("每一列左邊、每一行上面的數字，是那一排連續塗黑格子的長度（照順序，中間至少隔一格空白）。"
         "左鍵塗黑、右鍵打叉（標示一定是空白），按住拖過去可以一次塗一整段，Ctrl+Z 復原；全部塗對就會變成一張彩色的圖，收進畫冊。"
         "題目保證一行一行推理就解得完，不用猜。")


def clues(line) -> tuple:
    out, run = [], 0
    for v in line:
        if v:
            run += 1
        elif run:
            out.append(run)
            run = 0
    if run:
        out.append(run)
    return tuple(out) or (0,)


@lru_cache(maxsize=200_000)
def _placements(n: int, clue: tuple) -> tuple:
    """長度 n、提示 clue 的所有排法(每種是 0/1 的 tuple)。"""
    if clue == (0,):
        return ((0,) * n,)
    out = []

    def rec(pos: int, k: int, acc: list) -> None:
        if k == len(clue):
            out.append(tuple(acc + [0] * (n - len(acc))))
            return
        rest = sum(clue[k + 1:]) + len(clue) - k - 1
        for start in range(pos, n - rest - clue[k] + 1):
            line = acc + [0] * (start - len(acc)) + [1] * clue[k]
            if k + 1 < len(clue):
                line.append(0)
            rec(len(line), k + 1, line)

    rec(0, 0, [])
    return tuple(out)


def _solve_line(cells: list, clue: tuple) -> Optional[list]:
    """一行的推理:cells 是 -1(未知)/0/1;回推得更多的那一行,矛盾回 None。"""
    n = len(cells)
    ok = [p for p in _placements(n, clue) if all(c < 0 or c == v for c, v in zip(cells, p, strict=True))]
    if not ok:
        return None
    out = list(cells)
    for i in range(n):
        if out[i] < 0:
            vals = {p[i] for p in ok}
            if len(vals) == 1:
                out[i] = vals.pop()
    return out


def line_solve(rows: list, cols: list) -> Optional[list]:
    """只用線推理解整盤;解得完回答案(0/1 的 list),解不完或矛盾回 None。"""
    h, w = len(rows), len(cols)
    g = [-1] * (h * w)
    changed = True
    while changed:
        changed = False
        for r in range(h):
            line = g[r * w:(r + 1) * w]
            new = _solve_line(line, rows[r])
            if new is None:
                return None
            if new != line:
                g[r * w:(r + 1) * w] = new
                changed = True
        for c in range(w):
            line = g[c::w]
            new = _solve_line(line, cols[c])
            if new is None:
                return None
            if new != line:
                for r in range(h):
                    g[r * w + c] = new[r]
                changed = True
    return g if -1 not in g else None


def effort(rows: list, cols: list) -> int:
    """每一輪把每一列、每一行各看一次：要看幾輪才解得完。"""
    h, w = len(rows), len(cols)
    g, rounds = [-1] * (h * w), 0
    while -1 in g and rounds < h * w:
        rounds, new = rounds + 1, list(g)
        for r, clue in enumerate(rows):
            for c, v in enumerate(_solve_line(g[r * w:(r + 1) * w], clue) or ()):
                new[r * w + c] = max(new[r * w + c], v)
        for c, clue in enumerate(cols):
            for r, v in enumerate(_solve_line(g[c::w], clue) or ()):
                new[r * w + c] = max(new[r * w + c], v)
        g = new
    return rounds


def generate(size: int, rng: random.Random) -> tuple:
    """(列提示, 行提示, 答案)。隨機塗、直到線推理解得完(保證唯一解、不用猜)。"""
    for _ in range(500):
        density = .5 + rng.random() * .15
        sol = [1 if rng.random() < density else 0 for _ in range(size * size)]
        rows = [clues(sol[r * size:(r + 1) * size]) for r in range(size)]
        cols = [clues(sol[c::size]) for c in range(size)]
        got = line_solve(rows, cols)
        if got is not None and got == sol:
            return rows, cols, sol
    raise RuntimeError("數織產生失敗")


class Game:
    def __init__(self, rows: list, cols: list, solution: list) -> None:
        self.rows, self.cols, self.solution = rows, cols, solution
        self.h, self.w = len(rows), len(cols)
        self.marks = [0] * (self.h * self.w)       # 0 空白、1 塗黑、2 打叉
        self.mistakes = 0
        self.hinted = False

    def intact(self, size: int) -> bool:
        """讀回來的這一局每一格都說得通，大小也對（存檔壞掉時用來認）。"""
        lines, marks = self.solution, self.marks
        return (type(self.h) is type(self.w) is int and self.h == self.w == size and all(isinstance(c, list) and len(c) == size * size for c in (lines, marks))
                and all(type(v) is int and v in (0, 1) for v in lines) and all(type(v) is int and v in (0, 1, 2) for v in marks)
                and all(type(v) is int for line in (*self.rows, *self.cols) for v in line)
                and self.rows == [clues(lines[r * size:(r + 1) * size]) for r in range(size)]
                and self.cols == [clues(lines[c::size]) for c in range(size)]
                and type(self.mistakes) is int and isinstance(self.hinted, bool))

    def set(self, i: int, mark: int) -> bool:
        if not 0 <= i < len(self.marks) or mark not in (0, 1, 2):
            return False
        self.marks[i] = mark
        if mark == 1 and not self.solution[i]:
            self.mistakes += 1
        return True

    @property
    def solved(self) -> bool:
        return all((m == 1) == bool(s) for m, s in zip(self.marks, self.solution, strict=True))

    def line_done(self, row: Optional[int] = None, col: Optional[int] = None) -> bool:
        if row is not None:
            return clues([1 if m == 1 else 0 for m in self.marks[row * self.w:(row + 1) * self.w]]) == self.rows[row]
        c = col or 0
        return clues([1 if m == 1 else 0 for m in self.marks[c::self.w]]) == self.cols[c]

    def right(self, cells) -> bool:
        """這幾格該塗的都塗了、沒有塗錯。"""
        return all((self.marks[i] == 1) == bool(self.solution[i]) for i in cells)

    def numbers_done(self, clue: tuple, cells) -> list[bool]:
        """這一排的每個數字是不是已經確定做完了:從兩頭數過來,中間沒有空著的格子才算。"""
        marks = [self.marks[i] for i in cells]
        if clues([m == 1 for m in marks]) == clue:
            return [True] * len(clue)
        done = [False] * len(clue)
        for side in (1, -1):
            run, k = 0, 0
            for m in [*marks[::side], 2]:
                if m == 1:
                    run += 1
                    continue
                if run:
                    if k >= len(clue) or clue[::side][k] != run:
                        break
                    done[k if side == 1 else -1 - k] = True
                    run, k = 0, k + 1
                if not m:
                    break
        return done

    def _lines(self) -> list:
        """(哪一排, 那一排的數字, 那一排的格子)。"""
        return ([(f"第 {r + 1} 列", self.rows[r], range(r * self.w, (r + 1) * self.w)) for r in range(self.h)]
                + [(f"第 {c + 1} 行", self.cols[c], range(c, self.h * self.w, self.w)) for c in range(self.w)])

    def why(self) -> Optional[tuple]:
        """現在最好想的一格:(格子, 塗黑 1 或打叉 2, 為什麼)。先改做錯的,再找只看一排就確定的。"""
        for i, (m, s) in enumerate(zip(self.marks, self.solution, strict=True)):
            if (m == 1 and not s) or (m == 2 and s):
                return i, 1 if s else 2, f"第 {i // self.w + 1} 列第 {i % self.w + 1} 格{'應該塗黑，不是打叉' if s else '不該塗黑'}，先改過來。"
        known = [{0: -1, 1: 1, 2: 0}[m] for m in self.marks]
        best: Optional[tuple] = None
        for name, clue, cells in self._lines():
            line = [known[i] for i in cells]
            found = _solve_line(line, clue) or line
            new = [(i, v) for i, was, v in zip(cells, line, found, strict=True) if was < 0 <= v]
            black = [i for i, v in new if v]
            if new and (best is None or (bool(black), len(new)) > best[0]):       # 能塗黑的、一次確定最多格的那一排最好看懂
                best = (bool(black), len(new)), name, clue, black[0] if black else new[0][0], bool(black), len(new)
        if best is None:
            return None
        _rank, name, clue, i, paint, count = best
        spot = f"第 {i % self.w + 1} 格" if name.endswith("列") else f"第 {i // self.w + 1} 格"
        more = f"（這一排還有 {count - 1} 格也能確定）" if count > 1 else ""
        return i, 1 if paint else 2, f"看{name}「{' '.join(map(str, clue))}」：不管怎麼排，{spot}一定{'是黑的' if paint else '是空的'}。{more}"

    def hint(self) -> Optional[tuple]:
        """照 `why` 做一格,回傳同樣的內容。用了提示這局不列入最佳時間。"""
        step = self.why()
        if step is not None:
            self.marks[step[0]] = step[1]
            self.hinted = True
        return step
