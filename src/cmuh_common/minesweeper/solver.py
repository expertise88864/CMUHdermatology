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
  5. 提示才用:上面都推不出來時,把連在一起的限制全部排一遍(`_certain`)
雙雷格(一格最多 2 顆)也適用,只是「滿雷」是 2 顆。
產生盤面時不用第 5 條:保證不用猜的盤面,用前四條這些好想的規則就走得完。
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


_ROUTES = 60_000          # 一群限制最多記幾種排法;再多就說「看不出來」,不說「要猜」


def _certain(b: Board, opened: list, known: dict) -> tuple[Optional[int], bool]:
    """排遍每一群互相牽連的格子,找一格在每一種排法裡都沒有地雷。回傳 (那一格或 None, 是不是全部排完了)。

    一格一格往下排,只記「還沒滿足的限制各缺幾顆」相同的合成一種,所以長長的邊界也很快。
    """
    cap, rules = b.cap, []
    for i in range(b.n):
        if opened[i] and b.number(i):
            cells = [j for j in b.nb[i] if not opened[j] and j not in known]
            if cells:
                rules.append((frozenset(cells), b.number(i) - sum(known.get(j, 0) for j in b.nb[i])))
    rules = list(dict.fromkeys(rules))
    hidden = [j for j in range(b.n) if not opened[j] and j not in known]
    left = b.mines - sum(known.values())
    near = sorted(set().union(*(u for u, _r in rules)) if rules else set())
    free = len(hidden) - len(near)
    groups, rest = [], set(range(len(rules)))
    while rest:                                                    # 共用格子的限制是同一群
        mine, more = set(), {rest.pop()}
        while more:
            k = more.pop()
            mine.add(k)
            more |= {m for m in rest if rules[m][0] & rules[k][0]}
            rest -= more
        groups.append(sorted(mine, key=lambda m: min(rules[m][0])))
    tables = []                                                    # 每一群:{總共幾顆: 那些排法裡有地雷過的格子}
    for group in groups:
        order: list = []
        for k in group:                                            # 照限制的順序排格子:一個限制盡快排完
            order += [c for c in sorted(rules[k][0]) if c not in order]
        where = {c: [n for n, k in enumerate(group) if c in rules[k][0]] for c in order}
        last = [max(order.index(c) for c in rules[k][0]) for k in group]
        size = [sum(1 for c in order if c in rules[k][0]) for k in group]
        ways: dict = {(tuple(rules[k][1] for k in group), 0): 0}   # (各限制還缺幾顆, 用了幾顆) → 哪些格子可能有地雷
        for at, c in enumerate(order):
            size = [s - (n in where[c]) for n, s in enumerate(size)]
            after: dict = {}
            for (need, used), mined in ways.items():
                for put in range(cap + 1):
                    now = list(need)
                    for n in where[c]:
                        now[n] -= put
                    if any(now[n] < 0 or now[n] > size[n] * cap or (last[n] == at and now[n]) for n in where[c]):
                        continue
                    key = tuple(now), used + put
                    after[key] = after.get(key, 0) | mined | ((1 << at) if put else 0)
            ways = after
            if len(ways) > _ROUTES:
                return None, False
        table: dict = {}
        for (_need, used), mined in ways.items():
            table[used] = table.get(used, 0) | mined
        tables.append((order, table))
    totals = [{0}]                                                 # 其他群加起來可能是幾顆:先前綴、再後綴
    for _order, table in tables:
        totals.append({a + n for a in totals[-1] for n in table})
    tail = [{0}]
    for _order, table in reversed(tables):
        tail.append({a + n for a in tail[-1] for n in table})
    tail.reverse()
    for g, (order, table) in enumerate(tables):
        others = {a + z for a in totals[g] for z in tail[g + 1]}
        mined = 0
        for used, cells in table.items():                          # 加上其他群和外面的空格,總數要合得起來
            if any(0 <= left - used - more <= free * cap for more in others):
                mined |= cells
        for at, c in enumerate(order):
            if not mined >> at & 1:
                return c, True
    if free and all(left - total <= 0 for total in totals[-1] if left - total >= 0):
        return next(c for c in hidden if c not in set(near)), True
    return None, True


def must_guess(b: Board) -> bool:
    """真的沒有一定安全的格子了(排得完才敢說)。"""
    if not b.placed or b.over:
        return False
    cell, sure = _certain(b, list(b.opened), {})
    return cell is None and sure


def safe_hint(b: Board) -> Optional[int]:
    """現在一定安全、還沒開的一格;推不出來回 None(真的要猜,或太複雜看不出來,見 `must_guess`)。"""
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
            break
        for i in full:
            known[i] = b.cap
    return _certain(b, opened, {})[0]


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
