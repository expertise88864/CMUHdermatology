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
    return _safe_cell(b, list(b.opened))


def _safe_cell(b: Board, opened: list) -> Optional[int]:
    known: dict = {}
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


_STEPS = 20_000           # 找證明時最多試幾步;再多就當作這幾個數字還證明不了


def _could(b: Board, opened: list, numbers: list, cell: int, mine: bool) -> bool:
    """只看這幾個數字的話,`cell` 有沒有可能有(`mine`)或沒有地雷。"""
    needs = [[b.number(k), [j for j in b.nb[k] if not opened[j]]] for k in numbers]
    cells = [cell] + [j for _need, around in needs for j in around]
    order = list(dict.fromkeys(cells))
    touch = {c: [n for n, (_need, around) in enumerate(needs) if c in around] for c in order}
    need, room = [n for n, _around in needs], [len(around) for _n, around in needs]
    steps = 0

    def fill(at: int) -> bool:
        nonlocal steps
        steps += 1
        if at == len(order) or steps > _STEPS:
            return True
        c = order[at]
        for put in range(b.cap + 1) if at else (range(1, b.cap + 1) if mine else (0,)):
            for n in touch[c]:
                need[n] -= put
                room[n] -= 1
            good = all(0 <= need[n] <= room[n] * b.cap for n in touch[c]) and fill(at + 1)
            for n in touch[c]:
                need[n] += put
                room[n] += 1
            if good:
                return True
        return False
    return fill(0)


def proof(b: Board, opened: list, cell: int, mine: bool = False) -> Optional[list]:
    """哪幾個數字合起來就能證明 `cell` 一定沒有(`mine`:一定有)地雷,越少越好;光看數字證明不了是 None。"""
    numbers: list = []
    edge = {cell}
    for _ in range(4):                                             # 從旁邊的數字開始,不夠再往外一圈
        more = sorted({k for k in range(b.n) if opened[k] and k not in numbers and edge & set(b.nb[k])})
        if not more:
            return None
        numbers += more
        if not _could(b, opened, numbers, cell, not mine):
            for k in list(reversed(numbers)):
                fewer = [n for n in numbers if n != k]
                if not _could(b, opened, fewer, cell, not mine):
                    numbers = fewer
            return numbers
        edge = {j for k in numbers for j in b.nb[k] if not opened[j]}
    return None


def easiest(b: Board, opened: list, near: Optional[int] = None) -> tuple[Optional[int], list]:
    """最好想的一個安全格,和證明它的數字。沒有安全格是 (None, []);要靠剩下的總顆數才知道的,數字是空的。"""
    safe = sorted(_deduce(b, opened, {})[0])
    if near is not None:
        safe.sort(key=lambda i: (i % b.w - near % b.w) ** 2 + (i // b.w - near // b.w) ** 2)
    best: tuple[Optional[int], list] = None, []
    for i in safe[:12]:
        numbers = proof(b, opened, i)
        if numbers and (not best[1] or len(numbers) < len(best[1])):
            best = i, numbers
            if len(numbers) == 1:
                break
    if best[0] is None:
        cell = _safe_cell(b, opened)
        best = cell, (proof(b, opened, cell) or []) if cell is not None else []
    return best


def look_back(b: Board, opened: list) -> tuple[str, Optional[int], list]:
    """輸了之後:踩下去之前(`opened`)看得出什麼。

    ("mine", 踩到的那格, 數字):看得出那格是地雷。("safe", 別的格, 數字):有一定安全的格子可以走。
    ("guess", None, []):真的只能猜。("deep", None, []):牽連太多,說不準。"""
    if b.exploded is not None:
        numbers = proof(b, opened, b.exploded, mine=True)
        if numbers:
            return "mine", b.exploded, numbers
    cell, numbers = easiest(b, opened, b.exploded)
    if cell is not None:
        return "safe", cell, numbers
    return ("guess" if _certain(b, opened, {})[1] else "deep"), None, []


def solvable(b: Board, first: int) -> tuple:
    """只靠推理,從 first 開始能不能開完所有安全格。回傳 (能不能, 開到的安全格數)。"""
    done, opened = _reason_through(b, first)
    return done, sum(opened)


def _reason_through(b: Board, first: int) -> tuple:
    """只靠推理,從 first 開始一路開。回傳 (有沒有開完, 哪些格開了)。"""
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
        return False, opened
    flood(first)
    target = sum(1 for m in b.mine if m == 0)
    while sum(opened) < target:
        safe, full = _deduce(b, opened, known)
        progressed = False
        for i in full:
            if i not in known:
                known[i] = b.cap
                progressed = True
        for i in safe:
            if not opened[i]:
                if b.mine[i]:          # 推理器不該推錯;保險起見當作失敗
                    return False, opened
                flood(i)
                progressed = True
        if not progressed:
            return False, opened
    return True, opened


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
        ok, opened = _reason_through(probe, first)
        if not ok and max_attempts is None and time.monotonic() > deadline - budget_s * .8:      # 先試整盤重排,地雷散得比較自然
            layout, ok, opened = _mend(probe, first, layout, opened, rng, deadline)
        if ok:
            return layout, True
        done = sum(opened)
        if done > best_done:
            best, best_done = layout, done
        if max_attempts is not None:
            if tries >= max_attempts:
                return best, False
        elif time.monotonic() >= deadline:
            return best, False


_MENDS = 60               # 連續搬這麼多次都沒有比較好,就整盤重排


def _mend(probe: Board, first: int, layout: list, opened: list, rng: random.Random, deadline: float) -> tuple:
    """卡住的盤面不整盤重排:把卡住那一圈的一顆地雷搬到還沒開到的別處,推得更遠就留下。回傳 (佈雷, 有沒有開完, 開了哪些)。

    雙雷格高級整盤重排幾乎排不出不用猜的(2026-12-27 量:5 秒內 0/5),這樣才排得出來。"""
    zone, failed = probe.safe_zone(first), 0
    while failed < _MENDS and time.monotonic() < deadline:
        rim = [i for i in range(probe.n) if not opened[i] and any(opened[j] for j in probe.nb[i])]
        stuck = [i for i in rim if layout[i]]
        room = [i for i in range(probe.n) if not opened[i] and i not in zone and layout[i] < probe.cap]
        if not stuck or not room:
            break
        trial = list(layout)
        for _ in range(rng.choice((1, 1, 2))):
            out = rng.choice(stuck)
            if trial[out]:
                into = rng.choice([i for i in room if i != out] or [out])
                if trial[into] < probe.cap:
                    trial[out] -= 1
                    trial[into] += 1
        probe.set_layout(trial)
        ok, reached = _reason_through(probe, first)
        if ok:
            return trial, True, reached
        if sum(reached) > sum(opened):
            layout, opened, failed = trial, reached, 0
        else:
            failed += 1
    return layout, False, opened
