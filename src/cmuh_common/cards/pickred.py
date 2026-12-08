# -*- coding: utf-8 -*-
"""撿紅點(使用者 2026-12-08)。4 人各 6 張,桌上翻開 4 張,撿到的紅色牌點數最多的人贏。

規則(畫面上的「規則」按鈕顯示同一份):
  - 配對:A–9 兩張點數加起來是 10 就能配(A 算 1,5 配 5);10、J、Q、K 要同點數才能配。
  - 輪到你:出一張手牌,能跟桌上的牌配對就把兩張一起撿走;配不到就把它放到桌上。
    接著從牌堆翻一張,同樣能配就撿走、配不到就放到桌上。
  - 手牌出完(牌堆也剛好翻完)就結束。
  - 計分只算紅色牌(紅心、方塊):A 20 分、2–9 照點數、10/J/Q/K 各 10 分;黑色牌 0 分。總共 208 分。
"""
from __future__ import annotations

import random
from typing import Optional

from .deck import Card, deal

PLAYERS = 4
RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()


def points(c: Card) -> int:
    if not c.red:
        return 0
    if c.rank == 1:
        return 20
    return c.rank if c.rank <= 9 else 10


def match(a: Card, b: Card) -> bool:
    if a.rank <= 9 and b.rank <= 9:
        return a.rank + b.rank == 10
    return a.rank >= 10 and a.rank == b.rank


class Game:
    def __init__(self, rng: Optional[random.Random] = None, hands: Optional[list] = None,
                 table: Optional[list] = None, stock: Optional[list] = None) -> None:
        self.rng = rng or random.Random()
        if hands is None:
            dealt, rest = deal(self.rng, PLAYERS, 6)
            table, stock = rest[:4], rest[4:]
        else:
            dealt = hands
        self.hands = [sorted(h) for h in dealt]
        self.table: list = list(table or [])
        self.stock: list = list(stock or [])
        self.captured: list = [[] for _ in range(PLAYERS)]
        self.turn = 0
        self.log: list = []                    # 文字紀錄(給畫面顯示)
        self.last_flip: Optional[Card] = None

    @property
    def over(self) -> bool:
        return all(not h for h in self.hands)

    def score(self, p: int) -> int:
        return sum(points(c) for c in self.captured[p])

    def winners(self) -> list:
        if not self.over:
            return []
        best = max(self.score(p) for p in range(PLAYERS))
        return [p for p in range(PLAYERS) if self.score(p) == best]

    def targets(self, c: Card) -> list:
        return [t for t in self.table if match(c, t)]

    def _take(self, p: int, c: Card, target: Optional[Card], who: str) -> None:
        if target is not None and target in self.table and match(c, target):
            self.table.remove(target)
            self.captured[p] += [c, target]
            self.log.append(f"{who}用 {c} 撿走 {target}")
        else:
            self.table.append(c)
            self.log.append(f"{who}把 {c} 放到桌上")

    def _best_target(self, c: Card) -> Optional[Card]:
        ts = self.targets(c)
        return max(ts, key=lambda t: (points(t), t.rank)) if ts else None

    def play(self, p: int, c: Card, target: Optional[Card] = None, name: str = "") -> bool:
        """出一張手牌(有配對時要指定撿哪一張;沒指定就撿分數最高的),再自動翻牌堆。"""
        if self.over or p != self.turn or c not in self.hands[p]:
            return False
        ts = self.targets(c)
        if target is not None and target not in ts:
            return False
        if target is None and ts:
            target = self._best_target(c)
        self.hands[p].remove(c)
        who = name or f"玩家{p + 1}"
        self._take(p, c, target, who)
        self.last_flip = None
        if self.stock:
            flip = self.stock.pop(0)
            self.last_flip = flip
            self._take(p, flip, self._best_target(flip), f"{who}翻到 {flip}，")
        self.turn = (p + 1) % PLAYERS
        return True

    # ── 電腦 ──
    def suggest(self, p: int) -> tuple:
        """(手牌, 要撿的桌牌)。能撿就撿分數最多的;撿不到就丟最不值錢、最不好被配走的那張。"""
        best = None
        for c in self.hands[p]:
            for t in self.targets(c):
                gain = points(c) + points(t)
                if best is None or gain > best[0]:
                    best = (gain, c, t)
        if best is not None:
            return best[1], best[2]

        def risk(c: Card) -> tuple:
            return (points(c), sum(1 for t in self.table if match(c, t)), c.rank)
        return min(self.hands[p], key=risk), None

    def ai_move(self, p: int) -> None:
        c, t = self.suggest(p)
        self.play(p, c, t, name=f"電腦{p}")
