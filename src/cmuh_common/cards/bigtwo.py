# -*- coding: utf-8 -*-
"""大老二(台灣常見玩法,使用者 2026-12-08)。4 人各 13 張,先出完的人贏。

規則(畫面上的「規則」按鈕顯示同一份):
  - 大小:3 < 4 < … < K < A < 2;同點數比花色 梅花 < 方塊 < 紅心 < 黑桃。
  - 拿到梅花 3 的人先出,第一手要包含梅花 3。
  - 牌型:單張、對子、五張(順子 < 葫蘆 < 鐵支 < 同花順)。只能用同樣張數的牌型去壓。
  - 順子是 5 張連號(A2345、23456 … 10JQKA,不能 JQKA2 這種繞過去的),比最大的那一張(2 最大)。
  - 葫蘆比三張那組、鐵支比四張那組;同花順比最大的那一張。不算同花、沒有鐵支壓單張的炸彈規則。
  - 其他三家都 pass,最後出牌的人重新自由出牌。
"""
from __future__ import annotations

import itertools
import random
from collections import Counter
from typing import Optional

from .deck import Card, deal

PLAYERS = 4
START = Card(3, 0)                       # 梅花 3
FIVE_KIND = {"straight": 1, "fullhouse": 2, "four": 3, "sflush": 4}
KIND_NAME = {"single": "單張", "pair": "對子", "straight": "順子", "fullhouse": "葫蘆", "four": "鐵支",
             "sflush": "同花順"}
RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()


def order(rank: int) -> int:
    """點數大小:3→0 … K→10,A→11,2→12。"""
    return (rank - 3) % 13


def value(c: Card) -> int:
    return order(c.rank) * 4 + c.suit


def _straight_top(cards) -> Optional[Card]:
    """5 張是不是順子:回最大(大老二大小)的那張,不是就 None。"""
    ranks = sorted(c.rank for c in cards)
    if len(set(ranks)) != 5:
        return None
    windows = [list(range(s, s + 5)) for s in range(1, 10)] + [[1, 10, 11, 12, 13]]   # A2345…9-K、10JQKA
    if ranks not in windows:
        return None
    return max(cards, key=value)


def classify(cards) -> Optional[tuple]:
    """牌型 → (種類, 比較用的鍵);不合法回 None。"""
    cards = list(cards)
    n = len(cards)
    if n == 1:
        return "single", value(cards[0])
    if n == 2:
        a, b = cards
        return ("pair", max(value(a), value(b))) if a.rank == b.rank else None
    if n != 5:
        return None
    cnt = Counter(c.rank for c in cards)
    shape = sorted(cnt.values())
    top = _straight_top(cards)
    if top is not None:
        if len({c.suit for c in cards}) == 1:
            return "sflush", value(top)
        return "straight", value(top)
    if shape == [2, 3]:
        trip = next(r for r, k in cnt.items() if k == 3)
        return "fullhouse", order(trip)
    if shape == [1, 4]:
        quad = next(r for r, k in cnt.items() if k == 4)
        return "four", order(quad)
    return None


def rank_key(cards) -> tuple:
    """同張數的牌型由小到大的排序鍵(電腦挑牌用)。"""
    kind, key = classify(cards) or ("single", 0)
    return FIVE_KIND.get(kind, 0), key


def beats(new, old) -> bool:
    """new 能不能壓 old(都是 classify 的結果,張數要一樣)。"""
    (nk, nv), (ok, ov) = new, old
    if nk in FIVE_KIND and ok in FIVE_KIND:
        return (FIVE_KIND[nk], nv) > (FIVE_KIND[ok], ov)
    return nk == ok and nv > ov


def why_not(game: "Game", cards) -> str:
    """選起來的這幾張為什麼不能出，一句話；能出是空的。"""
    cards = list(cards)
    if not cards:
        return "先點牌選起來，再按「出牌」。"
    kind = classify(cards)
    if kind is None:
        return ("這兩張點數不一樣，不是對子。" if len(cards) == 2 else "這五張湊不成順子、葫蘆、鐵支或同花順。" if len(cards) == 5
                else "只能出一張、一對，或五張。")
    if game.first and START not in cards:
        return "第一手要包含梅花 3。"
    if game.last is not None:
        there, _who, old = game.last
        if len(cards) != len(there):
            return f"桌上是{KIND_NAME[old[0]]}，你也要出 {len(there)} 張。"
        if not beats(kind, old):
            if len(cards) == 5:
                return f"{KIND_NAME[kind[0]]}比不過桌上的{KIND_NAME[old[0]]}。" if kind[0] != old[0] else f"桌上的{KIND_NAME[old[0]]}比較大。"
            return f"沒有比桌上的 {max(there, key=value)} 大。"
    return "" if game.legal(game.turn, cards) else "現在不能出這幾張。"


def combos(hand) -> list:
    """手上所有合法牌型(單張、對子、五張)。"""
    hand = sorted(hand, key=value)
    out = [[c] for c in hand]
    by_rank: dict = {}
    for c in hand:
        by_rank.setdefault(c.rank, []).append(c)
    for cs in by_rank.values():
        out += [list(p) for p in itertools.combinations(cs, 2)]
    # 五張:順子/同花順(每個點數挑一張的所有組合)、葫蘆、鐵支
    for s in list(range(1, 10)) + [10]:
        ranks = [1, 10, 11, 12, 13] if s == 10 else list(range(s, s + 5))
        if all(r in by_rank for r in ranks):
            for pick in itertools.product(*(by_rank[r] for r in ranks)):
                out.append(list(pick))
    trips = [list(t) for cs in by_rank.values() for t in itertools.combinations(cs, 3)]
    pairs = [list(p) for cs in by_rank.values() for p in itertools.combinations(cs, 2)]
    for t in trips:
        for p in pairs:
            if p[0].rank != t[0].rank:
                out.append(t + p)
    for cs in by_rank.values():
        if len(cs) == 4:
            for k in hand:
                if k.rank != cs[0].rank:
                    out.append(cs + [k])
    return [c for c in out if classify(c) is not None]


class Game:
    def __init__(self, rng: Optional[random.Random] = None, hands: Optional[list] = None) -> None:
        self.rng = rng or random.Random()
        self.hands = [sorted(h, key=value) for h in hands] if hands else \
            [sorted(h, key=value) for h in deal(self.rng, PLAYERS, 13)[0]]
        self.turn = next(i for i, h in enumerate(self.hands) if START in h)
        self.first = True                      # 第一手要包含梅花 3
        self.last: Optional[tuple] = None      # (牌, 出牌的人, 牌型)
        self.passed: set = set()
        self.out: set[int] = set()             # 收手的人（三局一場才有）
        self.winner: Optional[int] = None
        self.log: list = []                    # (玩家, 牌 或 None=pass)

    @property
    def over(self) -> bool:
        return self.winner is not None

    def can_pass(self, p: int) -> bool:
        return not self.over and p == self.turn and self.last is not None

    def legal(self, p: int, cards) -> bool:
        cards = list(cards)
        if self.over or p != self.turn or not cards or len(set(cards)) != len(cards):
            return False
        if any(c not in self.hands[p] for c in cards):
            return False
        kind = classify(cards)
        if kind is None:
            return False
        if self.first and START not in cards:
            return False
        if self.last is not None:
            prev_cards, _who, prev_kind = self.last
            if len(cards) != len(prev_cards) or not beats(kind, prev_kind):
                return False
        return True

    def play(self, p: int, cards) -> bool:
        cards = sorted(cards, key=value)
        if not self.legal(p, cards):
            return False
        for c in cards:
            self.hands[p].remove(c)
        self.last = (cards, p, classify(cards))
        self.first = False
        self.passed = set()
        self.log.append((p, cards))
        if not self.hands[p]:
            self.winner = p
            return True
        self.turn = self._next(p)
        return True

    def _next(self, p: int) -> int:
        """下一個還在打的人。"""
        return next(q for q in ((p + k) % PLAYERS for k in range(1, PLAYERS + 1)) if q not in self.out)

    def rivals(self, p: int) -> list[int]:
        """另外幾家還在打的，手上各剩幾張。"""
        return [len(h) for q, h in enumerate(self.hands) if q != p and q not in self.out]

    def fold(self, p: int) -> None:
        """收手：這一局不打了。只剩一個人時，那個人就算贏。"""
        self.out.add(p)
        self.log.append((p, None))
        self.turn = self._next(p)
        if len(self.out) == PLAYERS - 1:
            self.winner = self.turn
        elif self.last is not None and self.turn == self.last[1]:
            self.last, self.passed = None, set()

    def pass_turn(self, p: int) -> bool:
        if not self.can_pass(p):
            return False
        self.passed.add(p)
        self.log.append((p, None))
        nxt = self._next(p)
        if self.last is not None and nxt == self.last[1]:   # 其他三家都 pass:出牌的人重新自由出
            self.last = None
            self.passed = set()
        self.turn = nxt
        return True

    # ── 電腦 ──
    def options(self, p: int) -> list:
        """想得到的合法出法。下家只剩一張時，單張只留最大的那張（不然等於送他出完）。"""
        out = [c for c in combos(self.hands[p]) if self.legal(p, c)]
        singles = [c for c in out if len(c) == 1]
        if len(self.hands[self._next(p)]) == 1 and len(singles) > 1:
            top = max(singles, key=rank_key)
            out = [c for c in out if len(c) > 1 or c == top]
        return out

    def suggest(self, p: int) -> Optional[list]:
        """建議出的牌;None = pass。也是電腦的出法。"""
        hand = self.hands[p]
        options = self.options(p)
        if not options:
            return None
        danger = min(self.rivals(p)) <= 2     # 有人快出完了
        if self.last is None:
            # 自由出:能一次丟掉越多越好(五張 > 對子 > 單張),同張數先丟小的
            return min(options, key=lambda c: (-len(c),) + rank_key(c))
        twos = [c for c in options if any(x.rank == 2 for x in c)]
        cheap = [c for c in options if c not in twos]
        pool = cheap or (twos if (danger or len(hand) <= 4) else [])
        if not pool:
            return None
        return min(pool, key=rank_key)

    def ai_move(self, p: int) -> None:
        cards = self.suggest(p)
        if cards is None:
            if not self.pass_turn(p):              # 自由出牌時不能 pass:出最小的一張
                self.play(p, [min(self.hands[p], key=value)])
        else:
            self.play(p, cards)
