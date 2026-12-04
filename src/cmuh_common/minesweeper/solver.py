# -*- coding: utf-8 -*-
"""踩地雷的邏輯推理器(純邏輯)。

只用「人推得出來」的規則找安全格,所以拿它來:
  - 提示:現在盤面上哪一格一定安全
  - 保證不用猜:產生盤面時模擬一個只靠推理的玩家,從第一下一路開到全部安全格,
    開得完才採用這個盤面

規則(對每一個已開的數字,看它周圍還不確定的格子 U 與剩下的地雷數 r):
  1. r = 0                → U 全部安全
  2. r = 上限 × |U|        → U 全部滿雷
  3. 兩個限制 A ⊂ B         → B−A 的地雷數 = rB − rA,再套 1、2
  4. 全盤剩下的地雷數也是一個限制(收尾時常用到)
雙雷格(一格最多 2 顆)也適用,只是「滿雷」是 2 顆。
"""
from __future__ import annotations

import random
import time
from typing import Optional

from .engine import Board


def _deduce(b: Board, opened: list, known: dict) -> tuple:
    """回傳 (一定安全的格子, 一定滿雷的格子);known 是已推出滿雷的 {格: 顆數}。"""
    cap = b.cap
    cons: list = []
    for i in range(b.n):
        if not opened[i] or b.number(i) == 0:
            continue
        u = [j for j in b.nb[i] if not opened[j] and j not in known]
        if not u:
            continue
        r = b.number(i) - sum(known.get(j, 0) for j in b.nb[i])
        cons.append((frozenset(u), r))
    hidden = [j for j in range(b.n) if not opened[j] and j not in known]
    if hidden:
        cons.append((frozenset(hidden), b.mines - sum(known.values())))
    safe: set = set()
    full: set = set()

    def apply(u: frozenset, r: int) -> None:
        if r == 0:
            safe.update(u)
        elif r == cap * len(u):
            full.update(u)

    for u, r in cons:
        apply(u, r)
    if safe or full:
        return safe, full
    by_cell: dict = {}
    for k, (u, _r) in enumerate(cons):
        for c in u:
            by_cell.setdefault(c, []).append(k)
    seen: set = set()
    for k, (a, ra) in enumerate(cons):
        others: set = set()
        for c in a:
            others.update(by_cell[c])
        for m in others:
            if m == k or (k, m) in seen:
                continue
            seen.add((k, m))
            bset, rb = cons[m]
            if len(a) < len(bset) and a < bset:
                apply(bset - a, rb - ra)
    return safe, full


def safe_hint(b: Board) -> Optional[int]:
    """現在一定安全、還沒開的一格;推不出來回 None(要猜了)。"""
    if not b.placed or b.over:
        return None
    known: dict = {}
    opened = list(b.opened)
    for _ in range(4):
        safe, full = _deduce(b, opened, known)
        cand = [i for i in safe if not opened[i]]
        if cand:
            # 挑離已開區域最近的(鄰居裡有已開格的優先)
            cand.sort(key=lambda i: (not any(opened[j] for j in b.nb[i]), i))
            return cand[0]
        if not full:
            return None
        for i in full:
            known[i] = b.cap
    return None


def solvable(b: Board, first: int) -> tuple:
    """只靠推理,從 first 開始能不能開完所有安全格。回傳 (能不能, 開到的安全格數)。"""
    opened = [False] * b.n
    known: dict = {}

    def flood(s: int) -> None:
        stack = [s]
        while stack:
            i = stack.pop()
            if opened[i] or b.mine[i]:
                continue
            opened[i] = True
            if b.number(i) == 0:
                stack.extend(j for j in b.nb[i] if not opened[j])

    if b.mine[first]:
        return False, 0
    flood(first)
    target = sum(1 for m in b.mine if m == 0)
    while True:
        done = sum(opened)
        if done >= target:
            return True, done
        safe, full = _deduce(b, opened, known)
        progressed = False
        for i in full:
            if i not in known:
                known[i] = b.cap
                progressed = True
        for i in safe:
            if not opened[i]:
                if b.mine[i]:          # 推理器不該推錯;保險起見當作失敗
                    return False, done
                flood(i)
                progressed = True
        if not progressed:
            return False, done


DAILY_ATTEMPTS = 2000     # 每日挑戰:固定試這麼多次(不看時間)→ 每台電腦結果一樣


def no_guess_layout(b: Board, first: int, *, budget_s: float = 6.0,
                    rng: Optional[random.Random] = None, max_attempts: Optional[int] = None) -> tuple:
    """找一個「不用猜」的佈雷。回傳 (layout, 是否保證不用猜)。

    max_attempts=None:時間內找不到就回進度最好的那一個(一般遊戲)。
    max_attempts=N   :只看次數不看時間,同樣的種子在任何電腦都挑到同一盤(每日挑戰);
                       N 次都不行就回進度最好、最早出現的那一個(也是固定的)。"""
    rng = rng or b.rng
    deadline = time.monotonic() + budget_s
    best, best_done = None, -1
    probe = Board(b.mode.id, b.w, b.h, b.mines)
    tries = 0
    while True:
        layout = b.random_layout(first, rng)
        tries += 1
        probe.set_layout(layout)
        ok, done = solvable(probe, first)
        if ok:
            return layout, True
        if done > best_done:
            best, best_done = layout, done
        if max_attempts is not None:
            if tries >= max_attempts:
                return best, False
        elif time.monotonic() >= deadline:
            return best, False
