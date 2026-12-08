# -*- coding: utf-8 -*-
"""牌七(排七,使用者 2026-12-08)。4 人各 13 張,蓋牌點數最少的人贏。

規則(畫面上的「規則」按鈕顯示同一份):
  - 拿到黑桃 7 的人先出黑桃 7。
  - 每種花色從 7 開始,往下接 6、5 … A,往上接 8、9 … K;任何花色的 7 隨時可以出。
  - 能出就一定要出;一張都不能出時,要選一張手牌蓋起來(之後不能再出)。
  - 全部出完或蓋完就結束。蓋起來的牌照點數計分(A=1、J=11、Q=12、K=13),分數最少的人贏。
"""
from __future__ import annotations

import random
from typing import Optional

from .deck import Card, deal

PLAYERS = 4
START = Card(7, 3)                        # 黑桃 7
RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()


class Game:
    def __init__(self, rng: Optional[random.Random] = None, hands: Optional[list] = None) -> None:
        self.rng = rng or random.Random()
        self.hands = [sorted(h) for h in hands] if hands else [sorted(h) for h in deal(self.rng, PLAYERS, 13)[0]]
        self.rows: dict = {}                   # 花色 → [最小, 最大](還沒出 7 就沒有)
        self.covered: list = [[] for _ in range(PLAYERS)]
        self.turn = next(i for i, h in enumerate(self.hands) if START in h)
        self.first = True
        self.log: list = []                    # (玩家, 牌, 是否蓋牌)

    @property
    def over(self) -> bool:
        return all(not h for h in self.hands)

    def score(self, p: int) -> int:
        return sum(c.rank for c in self.covered[p])

    def winners(self) -> list:
        if not self.over:
            return []
        best = min(self.score(p) for p in range(PLAYERS))
        return [p for p in range(PLAYERS) if self.score(p) == best]

    def playable(self, c: Card) -> bool:
        if self.first:
            return c == START
        if c.rank == 7:
            return True
        row = self.rows.get(c.suit)
        return row is not None and (c.rank == row[0] - 1 or c.rank == row[1] + 1)

    def options(self, p: int) -> list:
        return [c for c in self.hands[p] if self.playable(c)]

    def _next(self) -> None:
        for _ in range(PLAYERS):
            self.turn = (self.turn + 1) % PLAYERS
            if self.hands[self.turn]:
                return

    def play(self, p: int, c: Card) -> bool:
        if self.over or p != self.turn or c not in self.hands[p] or not self.playable(c):
            return False
        self.hands[p].remove(c)
        if c.rank == 7:
            self.rows[c.suit] = [7, 7]
        else:
            row = self.rows[c.suit]
            row[0], row[1] = min(row[0], c.rank), max(row[1], c.rank)
        self.first = False
        self.log.append((p, c, False))
        self._next()
        return True

    def cover(self, p: int, c: Card) -> bool:
        """一張都不能出時才可以蓋牌。"""
        if self.over or p != self.turn or c not in self.hands[p] or self.options(p):
            return False
        self.hands[p].remove(c)
        self.covered[p].append(c)
        self.log.append((p, c, True))
        self._next()
        return True

    # ── 電腦 ──
    def suggest(self, p: int) -> tuple:
        """(牌, 是否蓋牌)。出牌時挑「後面還有自己的牌可以接」的那張;蓋牌時蓋點數最小的。"""
        opts = self.options(p)
        hand = self.hands[p]
        if opts:
            def reach(c: Card) -> tuple:
                if c.rank == 7:
                    follow = sum(1 for x in hand if x.suit == c.suit and x != c)
                elif c.rank < 7:
                    follow = sum(1 for x in hand if x.suit == c.suit and x.rank < c.rank)
                else:
                    follow = sum(1 for x in hand if x.suit == c.suit and x.rank > c.rank)
                return (follow, abs(c.rank - 7))
            return max(opts, key=reach), False
        return min(hand, key=lambda c: (c.rank, c.suit)), True

    def ai_move(self, p: int) -> None:
        c, cover = self.suggest(p)
        (self.cover if cover else self.play)(p, c)
