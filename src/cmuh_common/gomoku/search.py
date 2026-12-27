# -*- coding: utf-8 -*-
"""五子棋困難級：往後推演（純函式，不碰 Tk；由 ai.choose_move 呼叫）。

- `Board` 記著每個空點「我下、對手下」各是什麼棋型。落一子只重算經過那一點的四條線、左右各 5 格，
  同樣的一條線只算一次（快取），所以一秒可以看幾千個局面。
- `Board.vcf`：只靠連續衝四能不能必勝。
- `best_move`：先看必勝，去掉「下了以後對手有連續衝四」的點，再逐層加深（alpha-beta）。
  被迫的應手（擋四）不算深度，所以衝四、活三的攻防會看得比名目上的深度更遠。
時間到就用上一層的答案，不會超過給的秒數。
"""
from __future__ import annotations

import random
import time
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from .ai import K_FIVE, K_FOUR, K_OPEN3, K_OPEN4, R, SCORE, candidates, classify
from .engine import DIRS, EMPTY, other

FIVE, OPEN4, FOUR = SCORE[K_FIVE], SCORE[K_OPEN4], SCORE[K_FOUR]
TWO_FOURS = 900_000                    # 雙四：和活四一樣擋不完
FOUR_THREE = 500_000                   # 四三：幾乎必勝，但對手擋的那一子可能自己成四，要算過才知道
K_NONE = 8
EVAL = (0, 3000, 520, 400, 80, 60, 10, 1, 0)       # 局面評分：每個空點、每個方向，能下出那種棋型的價值
WIN = 1_000_000
ENOUGH = .55                           # 時間用掉這麼多，下一層多半看不完：不看了，早點下
WIDTH = (14, 12, 10, 8)                # 第 0、1、2…手各看幾個點


class _TimeUp(Exception):
    pass


@lru_cache(maxsize=8)
def _geometry(size: int) -> Tuple[List[Tuple[int, ...]], List[Tuple[Tuple[int, int], ...]]]:
    """(每條線上的格子, 每一格在四個方向上的 (第幾條線, 線上第幾格))。"""
    lines: List[Tuple[int, ...]] = []
    where: List[List[Tuple[int, int]]] = [[] for _ in range(size * size)]
    for dx, dy in DIRS:
        for i in range(size * size):
            x, y = i % size, i // size
            if 0 <= x - dx < size and 0 <= y - dy < size:
                continue                # 不是這條線的起點
            row = []
            while 0 <= x < size and 0 <= y < size:
                row.append(y * size + x)
                x, y = x + dx, y + dy
            for k, c in enumerate(row):
                where[c].append((len(lines), k))
            lines.append(tuple(row))
    return lines, [tuple(w) for w in where]


@lru_cache(maxsize=40_000)
def _kinds(line: str, exact: bool) -> Tuple[int, ...]:
    """line：'x' 自己、'o' 對手、'.' 空。每個空點下自己的子之後的棋型；有子的格子是 K_NONE。"""
    wide = "o" * R + line + "o" * R
    return tuple(classify(wide[k:k + R] + "x" + wide[k + R + 1:k + 2 * R + 1], exact) if ch == "." else K_NONE
                 for k, ch in enumerate(line))


@lru_cache(maxsize=None)
def _worth(ks: Tuple[int, ...]) -> Tuple[int, int]:
    """四個方向的棋型 → (這一點的分數, 局面評分)。"""
    if K_NONE in ks:
        return 0, 0
    s = sum(SCORE[k] for k in ks)
    if K_FIVE not in ks and K_OPEN4 not in ks:
        fours, threes = ks.count(K_FOUR), ks.count(K_OPEN3)
        if fours >= 2:
            s += TWO_FOURS
        elif fours and threes:
            s += FOUR_THREE
        elif threes >= 2:
            s += 100_000
    return s, sum(EVAL[k] for k in ks)


class Board:
    def __init__(self, cells: List[int], size: int, exact: bool) -> None:
        self.size, self.exact = size, exact
        self.cells = [EMPTY] * (size * size)
        self.lines, self.where = _geometry(size)
        rnd = random.Random(20261227)
        self._keys = [(0, rnd.getrandbits(62), rnd.getrandbits(62)) for _ in self.cells]
        self.key = 0
        self.text = {c: [["."] * len(ln) for ln in self.lines] for c in (1, 2)}
        self.kinds = {c: [[7] * 4 for _ in self.cells] for c in (1, 2)}
        self.score = {c: [0] * len(self.cells) for c in (1, 2)}      # 下在那一點的分數
        self.value = {c: [0] * len(self.cells) for c in (1, 2)}      # 局面評分
        for i, c in enumerate(cells):
            if c != EMPTY:
                self.cells[i] = c
                self.key ^= self._keys[i][c]
                for ln, k in self.where[i]:
                    self.text[c][ln][k], self.text[other(c)][ln][k] = "x", "o"
        for c in (1, 2):
            for d in range(4):
                for i in range(len(self.cells)):
                    ln, k = self.where[i][d]
                    if k == 0:
                        for cell, kind in zip(self.lines[ln], _kinds("".join(self.text[c][ln]), exact), strict=True):
                            self.kinds[c][cell][d] = kind
            for i in range(len(self.cells)):
                self.score[c][i], self.value[c][i] = _worth(tuple(self.kinds[c][i]))

    def put(self, i: int, color: int) -> None:
        self.cells[i] = color
        self.key ^= self._keys[i][color]
        self._changed(i, color, "x", "o")

    def take(self, i: int) -> None:
        color = self.cells[i]
        self.cells[i] = EMPTY
        self.key ^= self._keys[i][color]
        self._changed(i, color, ".", ".")

    def _changed(self, i: int, color: int, mine: str, theirs: str) -> None:
        for c, ch in ((color, mine), (other(color), theirs)):
            kinds, score, value = self.kinds[c], self.score[c], self.value[c]
            for d, (ln, k) in enumerate(self.where[i]):
                text = self.text[c][ln]
                text[k] = ch
                new, cells = _kinds("".join(text), self.exact), self.lines[ln]
                for j in range(max(0, k - R), min(len(cells), k + R + 1)):
                    cell = cells[j]
                    ks = kinds[cell]
                    if ks[d] != new[j]:
                        ks[d] = new[j]
                        score[cell], value[cell] = _worth(tuple(ks))

    def fives(self, color: int) -> List[int]:
        s = self.score[color]
        return [i for i, v in enumerate(s) if v >= FIVE] if max(s) >= FIVE else []

    # ── 連續衝四 ──
    def vcf(self, color: int, deadline: float, depth: int = 10, seen: Optional[set] = None) -> Optional[int]:
        """color 先下、只用衝四逼對手擋，能必勝就回傳第一手。棋盤會還原。"""
        opp, s = other(color), self.score[color]
        top = max(s)
        if top >= FIVE:
            return s.index(top)
        if max(self.score[opp]) >= FIVE:
            return None                # 對手已經有四，先擋才是正事
        if top >= TWO_FOURS:
            return s.index(top)
        if depth <= 0 or top < FOUR:
            return None
        seen = set() if seen is None else seen
        if self.key in seen:
            return None
        seen.add(self.key)
        for _v, i in sorted(((v, i) for i, v in enumerate(s) if v >= FOUR), reverse=True):
            if K_FOUR not in self.kinds[color][i]:
                continue
            if time.monotonic() > deadline:
                return None
            self.put(i, color)
            try:
                reply = self.fives(color)
                if len(reply) != 1:
                    if reply:
                        return i
                    continue
                self.put(reply[0], opp)
                try:
                    if self.vcf(color, deadline, depth - 1, seen) is not None:
                        return i
                finally:
                    self.take(reply[0])
            finally:
                self.take(i)
        return None


def find_vcf(cells: List[int], size: int, color: int, exact: bool, *, max_depth: int = 10,
             budget_s: float = .5) -> Optional[int]:
    """color 先下、只靠連續衝四能必勝的第一手；沒有就是 None。cells 不會被改動。"""
    return Board(cells, size, exact).vcf(color, time.monotonic() + budget_s, max_depth)


class _Search:
    def __init__(self, board: Board, deadline: float) -> None:
        self.b, self.deadline = board, deadline
        self.table: Dict[Tuple[int, int], Tuple[int, int, int, int]] = {}
        self.nodes = 0

    def moves(self, me: int, ply: int, first: int = -1) -> List[int]:
        mine, theirs = self.b.score[me], self.b.score[other(me)]
        if max(theirs) >= TWO_FOURS:   # 對手下一手就能做出活四：只有擋，或自己衝四
            rows = [(a + d * .9, i) for i, (a, d) in enumerate(zip(mine, theirs, strict=True)) if a >= FOUR or d >= FOUR]
        else:
            rows = [(a + d * .9, i) for i, (a, d) in enumerate(zip(mine, theirs, strict=True)) if a + d > 260]
        rows.sort(reverse=True)
        out = [i for _v, i in rows[:WIDTH[min(ply, len(WIDTH) - 1)]]]
        if first in out:
            out.remove(first)
        return [first, *out] if first >= 0 else out

    def run(self, me: int, depth: int, alpha: int, beta: int, ply: int) -> int:
        """me 要下；分數從 me 的角度看。"""
        self.nodes += 1
        if self.nodes % 32 == 0 and time.monotonic() > self.deadline:
            raise _TimeUp
        b, opp = self.b, other(me)
        mine = max(b.score[me])
        if mine >= FIVE:
            return WIN - ply - 1
        blocks = b.fives(opp)
        if len(blocks) > 1:
            return -(WIN - ply - 2)
        if blocks and ply < 24:        # 只有一個地方可以擋：不算深度
            b.put(blocks[0], me)
            try:
                return -self.run(opp, depth, -beta, -alpha, ply + 1)
            finally:
                b.take(blocks[0])
        if mine >= TWO_FOURS and not blocks:
            return WIN - ply - 3
        if depth <= 0 or ply >= 24:
            return self.static(me)
        known = self.table.get((b.key, me))
        first = -1
        if known:
            k_depth, flag, value, first = known
            if k_depth >= depth and (flag == 0 or (flag > 0 and value >= beta) or (flag < 0 and value <= alpha)):
                return value
        best, best_move, low = -WIN, -1, alpha
        for i in self.moves(me, ply, first):
            b.put(i, me)
            try:
                v = -self.run(opp, depth - 1, -beta, -max(alpha, best), ply + 1)
            finally:
                b.take(i)
            if v > best:
                best, best_move = v, i
                if best >= beta:
                    break
        if best_move < 0:
            return self.static(me)
        if abs(best) < WIN // 2:       # 必勝的分數和第幾手有關，不能放進表裡共用
            self.table[(b.key, me)] = (depth, 1 if best >= beta else -1 if best <= low else 0, best, best_move)
        return best

    def static(self, me: int) -> int:
        b, opp = self.b, other(me)
        v = int(sum(b.value[me]) * 1.25) - sum(b.value[opp])
        if max(b.score[me]) >= FOUR_THREE:
            v += 20_000
        if max(b.score[opp]) >= OPEN4:
            v -= 1_500
        return v


def best_move(cells: List[int], size: int, color: int, exact: bool, *, rng: random.Random,
              budget_s: float = 1.5, max_depth: int = 8) -> int:
    """棋盤上至少已經有一子。cells 不會被改動。"""
    start = time.monotonic()
    b, opp = Board(cells, size, exact), other(color)
    for c in (color, opp):             # 能贏就贏，不能就先擋
        five = b.fives(c)
        if five:
            return max(five, key=lambda i: b.score[color][i])
    win = b.vcf(color, start + budget_s * .3, 14)
    if win is not None:
        return win
    s = _Search(b, start + budget_s)
    moves = s.moves(color, 0)
    if not moves:                      # 剛開局，子太少：現有棋子旁邊
        near = [i for i in candidates(cells, size, 1)]
        return rng.choice(near or candidates(cells, size, 2))
    safe = []
    for i in moves:                    # 下了以後對手有連續衝四的點先去掉
        b.put(i, color)
        try:
            if b.vcf(opp, min(start + budget_s * .5, time.monotonic() + budget_s * .05)) is None:
                safe.append(i)
        finally:
            b.take(i)
    moves = safe or moves
    stones = sum(1 for c in cells if c != EMPTY)
    best = moves[0]
    rows: List[Tuple[int, int]] = []
    try:
        for depth in range(1, max_depth + 1):
            rows, alpha = [], -WIN
            margin = 40 if stones < 6 else 0       # 前幾手差不多好的隨機挑，不會每一局都一樣
            for i in moves:
                b.put(i, color)
                try:
                    v = -s.run(opp, depth - 1, -WIN, -(alpha - margin - 1) if alpha > -WIN else WIN, 1)
                finally:
                    b.take(i)
                rows.append((v, i))
                alpha = max(alpha, v)
            rows.sort(key=lambda r: -r[0])
            moves = [i for _v, i in rows]
            best = rng.choice([i for v, i in rows if v >= rows[0][0] - margin])
            if abs(rows[0][0]) > WIN // 2 or len(moves) == 1 or time.monotonic() > start + budget_s * ENOUGH:
                break                  # 已經算到底，或下一層來不及
    except _TimeUp:
        if rows:                       # 這一層看到一半：第一個看的就是上一層最好的，所以看過的裡面最好的一定可以用
            best = max(rows, key=lambda r: r[0])[1]
    return best
