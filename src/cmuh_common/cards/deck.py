# -*- coding: utf-8 -*-
"""撲克牌:一副 52 張、洗牌、發牌、顯示文字。純資料,不碰 Tk。"""
from __future__ import annotations

import random
from dataclasses import dataclass

SUITS = "♣♦♥♠"                       # 花色順序(台灣大老二:梅花 < 方塊 < 紅心 < 黑桃)
SUIT_NAMES = ("梅花", "方塊", "紅心", "黑桃")
RANK_TEXT = {1: "A", 11: "J", 12: "Q", 13: "K"}


@dataclass(frozen=True, order=True)
class Card:
    rank: int        # 1(A)..13(K)
    suit: int        # 0 ♣ 1 ♦ 2 ♥ 3 ♠

    @property
    def red(self) -> bool:
        return self.suit in (1, 2)

    @property
    def rank_text(self) -> str:
        return RANK_TEXT.get(self.rank, str(self.rank))

    @property
    def text(self) -> str:
        return f"{SUITS[self.suit]}{self.rank_text}"

    def __str__(self) -> str:
        return self.text


def new_deck() -> list:
    return [Card(r, s) for s in range(4) for r in range(1, 14)]


def deal(rng: random.Random, players: int, per: int) -> tuple:
    """洗牌後每人發 per 張,回 (各家手牌, 剩下的牌堆)。"""
    deck = new_deck()
    rng.shuffle(deck)
    hands = [sorted(deck[i * per:(i + 1) * per]) for i in range(players)]
    return hands, deck[players * per:]
