# -*- coding: utf-8 -*-
"""五子棋電腦對手(純函式,不碰 Tk;ui 在背景執行緒呼叫)。

做法:每個空點、每個方向取「以該點為中心、左右各 5 格」的一條線,判斷落子後的棋型
(成五、活四、衝四、活三、眠三、活二……),棋型用查表快取(同一條線樣式只算一次)。
- 簡單:進攻為主、防守打折,前幾名裡隨機挑。
- 普通:進攻+防守分數最高的點。
- 困難:先找必勝的連續衝四(VCF),再往下看兩手(我下 → 對手最強回應)。
"""
from __future__ import annotations

import random
import time
from functools import lru_cache
from typing import Iterable, List, Optional, Tuple

from .engine import DIRS, EMPTY, other

R = 5                                  # 線的半徑(長連判斷要看到第 6 子)
K_FIVE, K_OPEN4, K_FOUR, K_OPEN3, K_THREE, K_OPEN2, K_TWO, K_ONE = range(8)
SCORE = (10_000_000, 1_000_000, 12_000, 10_000, 1_500, 1_000, 150, 20)
LEVELS = {"easy": "簡單", "normal": "普通", "hard": "困難"}


# ── 棋型 ──
def _run(line: str) -> int:
    lo = hi = R
    while lo > 0 and line[lo - 1] == "x":
        lo -= 1
    while hi < len(line) - 1 and line[hi + 1] == "x":
        hi += 1
    return hi - lo + 1


def _is_five(line: str, exact: bool) -> bool:
    n = _run(line)
    return n == 5 if exact else n >= 5


def _fill(line: str, k: int) -> str:
    return line[:k] + "x" + line[k + 1:]


def _fives(line: str, exact: bool) -> int:
    """再下一子就成五(且經過中心)的空點數。"""
    return sum(1 for k, ch in enumerate(line) if ch == "." and _is_five(_fill(line, k), exact))


@lru_cache(maxsize=None)
def classify(line: str, exact: bool) -> int:
    """line 長 2R+1、中心是剛下的子('x');'o' = 對手或棋盤外,'.' = 空。"""
    if _is_five(line, exact):
        return K_FIVE
    f = _fives(line, exact)
    if f >= 2:
        return K_OPEN4
    if f == 1:
        return K_FOUR
    best = K_ONE
    for k, ch in enumerate(line):
        if ch != ".":
            continue
        sub = classify(_fill(line, k), exact)
        if sub == K_OPEN4:
            return K_OPEN3
        if sub == K_FOUR:
            best = min(best, K_THREE)
        elif sub == K_OPEN3:
            best = min(best, K_OPEN2)
        elif sub == K_THREE:
            best = min(best, K_TWO)
    return best


def line_at(cells: List[int], size: int, i: int, color: int, d) -> str:
    dx, dy = d
    x0, y0 = i % size, i // size
    out = []
    for k in range(-R, R + 1):
        if k == 0:
            out.append("x")
            continue
        x, y = x0 + k * dx, y0 + k * dy
        if not (0 <= x < size and 0 <= y < size):
            out.append("o")
            continue
        c = cells[y * size + x]
        out.append("x" if c == color else "." if c == EMPTY else "o")
    return "".join(out)


def kinds_at(cells, size, i, color, exact) -> Tuple[int, ...]:
    return tuple(classify(line_at(cells, size, i, color, d), exact) for d in DIRS)


def cell_score(cells, size, i, color, exact) -> int:
    ks = kinds_at(cells, size, i, color, exact)
    s = sum(SCORE[k] for k in ks)
    fours = sum(1 for k in ks if k in (K_FOUR, K_OPEN4))
    threes = ks.count(K_OPEN3)
    if K_FIVE not in ks and K_OPEN4 not in ks:
        if fours >= 2 or (fours and threes):
            s += 500_000                # 雙四/四三:等同下一手必勝
        elif threes >= 2:
            s += 100_000                # 雙活三
    return s


def candidates(cells: List[int], size: int, dist: int = 2) -> List[int]:
    """已有棋子周圍 dist 格內的空點;空棋盤回傳天元。"""
    found = set()
    any_stone = False
    for i, c in enumerate(cells):
        if c == EMPTY:
            continue
        any_stone = True
        x0, y0 = i % size, i // size
        for y in range(max(0, y0 - dist), min(size, y0 + dist + 1)):
            for x in range(max(0, x0 - dist), min(size, x0 + dist + 1)):
                j = y * size + x
                if cells[j] == EMPTY:
                    found.add(j)
    if not any_stone:
        return [(size // 2) * size + size // 2]
    return sorted(found)


def five_points(cells, size, color, exact, among: Optional[Iterable[int]] = None) -> List[int]:
    pts = among if among is not None else candidates(cells, size, 1)
    return [i for i in pts if cells[i] == EMPTY and K_FIVE in kinds_at(cells, size, i, color, exact)]


def _line_cells(size: int, i: int) -> List[int]:
    """i 四個方向上 ±4 格內的格子(找「這一子造成的成五點」用)。"""
    x0, y0 = i % size, i // size
    out = []
    for dx, dy in DIRS:
        for k in range(-4, 5):
            x, y = x0 + k * dx, y0 + k * dy
            if k and 0 <= x < size and 0 <= y < size:
                out.append(y * size + x)
    return out


def scored(cells, size, color, exact, defense: float = 0.9) -> List[Tuple[int, int, int, int]]:
    """[(總分, 進攻分, 防守分, 點)],由高到低。"""
    opp = other(color)
    rows = []
    for i in candidates(cells, size):
        a = cell_score(cells, size, i, color, exact)
        d = cell_score(cells, size, i, opp, exact)
        rows.append((int(a + d * defense), a, d, i))
    rows.sort(reverse=True)
    return rows


# ── 連續衝四(VCF)──
def find_vcf(cells: List[int], size: int, color: int, exact: bool, *, max_depth: int = 8,
             deadline: Optional[float] = None) -> Optional[int]:
    """color 先下、只用衝四逼對手擋,能否必勝;能的話回傳第一手。cells 用完會還原。"""
    opp = other(color)
    if five_points(cells, size, opp, exact):
        return None                    # 對手已經有四,先擋才是正事

    def timed_out() -> bool:
        return deadline is not None and time.monotonic() > deadline

    def attempt(i: int, depth: int) -> bool:
        """在 i 衝四(或成五)之後,是否必勝。"""
        ks = kinds_at(cells, size, i, color, exact)
        if K_FIVE in ks:
            return True
        if K_OPEN4 not in ks and K_FOUR not in ks:
            return False
        cells[i] = color
        try:
            blocks = five_points(cells, size, color, exact, _line_cells(size, i))
            if len(blocks) >= 2:
                return True            # 活四/雙四:擋不完
            if len(blocks) != 1 or depth <= 1:
                return False
            b = blocks[0]
            cells[b] = opp
            try:
                # 對手擋的那一子若形成他的四,就不再是「只靠衝四」的必勝
                if five_points(cells, size, opp, exact, _line_cells(size, b)):
                    return False
                return any_win(depth - 1)
            finally:
                cells[b] = EMPTY
        finally:
            cells[i] = EMPTY

    def any_win(depth: int) -> bool:
        # 衝四的落點可能離現有棋子 2 格(xxx._),候選要看 2 格
        for i in candidates(cells, size, 2):
            if timed_out():
                return False
            if attempt(i, depth):
                return True
        return False

    for i in candidates(cells, size, 2):
        if timed_out():
            break
        if attempt(i, max_depth):
            return i
    return None


# ── 選點 ──
def _potential(cells, size, color, exact, pts) -> int:
    top = sorted((cell_score(cells, size, i, color, exact) for i in pts if cells[i] == EMPTY), reverse=True)
    return sum(top[:3])


def choose_move(cells: List[int], size: int, color: int, rule: str = "free", level: str = "normal",
                *, rng: Optional[random.Random] = None, budget_s: float = 1.5) -> int:
    """回傳要下的格子編號。cells 不會被改動(內部用複本)。"""
    cells = list(cells)
    rng = rng or random.Random()
    exact = rule == "exact"
    opp = other(color)
    rows = scored(cells, size, color, exact, defense=0.4 if level == "easy" else 0.9)
    if not rows:
        return -1
    if len(rows) == 1:
        return rows[0][3]
    # 能贏就贏;對手下一手會贏就擋(簡單級偶爾會漏看)
    wins = [r for r in rows if r[1] >= SCORE[K_FIVE]]
    if wins:
        return wins[0][3]
    blocks = [r for r in rows if r[2] >= SCORE[K_FIVE]]
    if blocks and not (level == "easy" and rng.random() < .25):
        return max(blocks)[3]
    if level == "easy":
        top = rows[:4]
        weights = [4, 3, 2, 1][:len(top)]
        return rng.choices([r[3] for r in top], weights=weights)[0]
    if level == "normal":
        best = rows[0][0]
        near = [r[3] for r in rows if r[0] >= best * .97]
        return rng.choice(near)
    # 困難
    deadline = time.monotonic() + budget_s
    vcf = find_vcf(cells, size, color, exact, deadline=time.monotonic() + budget_s * .4)
    if vcf is not None:
        return vcf
    if rows[0][1] >= SCORE[K_OPEN4]:
        return rows[0][3]
    # 依分數由高到低,挑第一個「下了之後對手沒有連續衝四必勝」的點
    for _total, _a, _d, i in rows[:12]:
        if time.monotonic() > deadline:
            break
        cells[i] = color
        try:
            safe = find_vcf(cells, size, opp, exact, max_depth=6,
                            deadline=min(deadline, time.monotonic() + .08)) is None
        finally:
            cells[i] = EMPTY
        if safe:
            return i
    return rows[0][3]
