# -*- coding: utf-8 -*-
"""拉霸(使用者 2026-12-08)。只用虛擬代幣,不能買、不能換任何東西。

規則(畫面上的「規則」按鈕顯示同一份):
  - 一開始有 1000 枚代幣,每次押 10、50 或 100。三個轉輪停下來看中間那一排。
  - 三個一樣:7 ×50、小蟎 ×25、BAR ×15、鈴鐺 ×10、星星 ×6、櫻桃 ×4。
  - 不是三個一樣時:兩個櫻桃 ×3。長期平均約拿回押注的 94%(跟真的拉霸機一樣,玩久了代幣會變少)。
  - 代幣不夠押最小注時,隔天會補回 500 枚。這只是遊戲,代幣沒有任何價值。
"""
from __future__ import annotations

import itertools
import random
from typing import Optional

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
SYMBOLS = ("7", "小蟎", "BAR", "鈴鐺", "星星", "櫻桃")
WEIGHTS = (1, 2, 3, 4, 5, 7)                 # 每個轉輪上各符號的格數(共 22 格)
TRIPLE = {"7": 50, "小蟎": 25, "BAR": 15, "鈴鐺": 10, "星星": 6, "櫻桃": 4}
BETS = (10, 50, 100)
START_COINS = 1000
REFILL = 500


def payout(reels, bet: int) -> int:
    a, b, c = reels
    if a == b == c:
        return bet * TRIPLE[a]
    cherries = sum(1 for s in reels if s == "櫻桃")
    return bet * 3 if cherries == 2 else 0


def rtp() -> float:
    """回本率(長期平均拿回押注的比例)。"""
    total = sum(WEIGHTS)
    exp = 0.0
    for combo in itertools.product(range(len(SYMBOLS)), repeat=3):
        p = 1.0
        for k in combo:
            p *= WEIGHTS[k] / total
        exp += p * payout([SYMBOLS[k] for k in combo], 1)
    return exp


class Machine:
    def __init__(self, coins: int = START_COINS, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.coins = coins
        self.reels = ["7", "7", "7"]

    def spin(self, bet: int) -> Optional[int]:
        """押 bet 轉一次,回贏得的代幣(0 = 沒中);代幣不夠或押注不對回 None。"""
        if bet not in BETS or bet > self.coins:
            return None
        self.coins -= bet
        self.reels = [self.rng.choices(SYMBOLS, WEIGHTS)[0] for _ in range(3)]
        win = payout(self.reels, bet)
        self.coins += win
        return win
