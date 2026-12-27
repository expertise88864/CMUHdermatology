# -*- coding: utf-8 -*-
"""五子棋電腦對手(純函式,不碰 Tk;ui 在背景執行緒呼叫)。

做法:每個空點、每個方向取「以該點為中心、左右各 5 格」的一條線,判斷落子後的棋型
(成五、活四、衝四、活三、眠三、活二……),棋型用查表快取(同一條線樣式只算一次)。
- 簡單:進攻為主、防守打折,前幾名裡隨機挑。
- 普通:多半一條線一條線看,看不出雙活三、四三這種合起來的威脅,從分數高的幾點裡挑;偶爾看得出來。成五、擋四、擋活三一定做。
- 困難:往後推演(search.py):連續衝四、去掉危險的點,再逐層加深。
"""
from __future__ import annotations

import random
from functools import lru_cache
from typing import Iterable, List, Optional, Tuple

from .engine import DIRS, EMPTY, other

R = 5                                  # 線的半徑(長連判斷要看到第 6 子)
K_FIVE, K_OPEN4, K_FOUR, K_OPEN3, K_THREE, K_OPEN2, K_TWO, K_ONE = range(8)
SCORE = (10_000_000, 1_000_000, 12_000, 10_000, 1_500, 1_000, 150, 20)
#: 普通:多常只看單條線;這時候最高分的幾成以上都可能下、防守算幾成(活三、四的分數大很多,一定先擋)
SLIP, SLIP_NEAR, SLIP_DEFENSE = .9, .2, .4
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


def cell_score(cells, size, i, color, exact, pairs: bool = True) -> int:
    """`pairs`:看不看得出雙活三、四三、雙四。"""
    ks = kinds_at(cells, size, i, color, exact)
    s = sum(SCORE[k] for k in ks)
    fours = sum(1 for k in ks if k in (K_FOUR, K_OPEN4))
    threes = ks.count(K_OPEN3)
    if pairs and K_FIVE not in ks and K_OPEN4 not in ks:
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


def scored(cells, size, color, exact, defense: float = 0.9, pairs: bool = True) -> List[Tuple[int, int, int, int]]:
    """[(總分, 進攻分, 防守分, 點)],由高到低。"""
    opp = other(color)
    rows = []
    for i in candidates(cells, size):
        a = cell_score(cells, size, i, color, exact, pairs)
        d = cell_score(cells, size, i, opp, exact, pairs)
        rows.append((int(a + d * defense), a, d, i))
    rows.sort(reverse=True)
    return rows


# ── 選點 ──
def choose_move(cells: List[int], size: int, color: int, rule: str = "free", level: str = "normal",
                *, rng: Optional[random.Random] = None, budget_s: float = 1.2) -> int:
    """回傳要下的格子編號。cells 不會被改動(內部用複本)。"""
    cells = list(cells)
    rng = rng or random.Random()
    exact = rule == "exact"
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
        near_by = .97
        if rng.random() < SLIP:
            rows, near_by = scored(cells, size, color, exact, SLIP_DEFENSE, pairs=False), SLIP_NEAR
        best = rows[0][0]
        near = [r[3] for r in rows if r[0] >= best * near_by]
        return rng.choice(near)
    from . import search               # 困難；search 用到這裡的棋型表，放在開頭會互相等對方載入
    return search.best_move(cells, size, color, exact, rng=rng, budget_s=budget_s)
