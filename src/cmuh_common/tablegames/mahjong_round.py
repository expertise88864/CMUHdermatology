"""麻將「一輪四局」（使用者 2026-12-27）：四局加起來分數最高的人第一名。

莊家胡牌或流局就繼續當莊，最多連兩次；不然換下一家。連莊也算在四局裡，所以一輪的長度固定。
"""
from __future__ import annotations

from typing import Any

HANDS, MOST_AGAIN = 4, 2
PLAYERS = 4


class Round:
    def __init__(self, dealer: int = 0, wind: int = 0) -> None:
        self.dealer = dealer
        self.wind = wind                                 # 這一輪的圈風：0 東 1 南 2 西 3 北
        self.number = 1
        self.again = 0                                   # 莊家已經連了幾次
        self.score = [0] * PLAYERS
        self.changes: list[int] = []                     # 這一局每個人的增減；還沒結束是空的

    @property
    def over(self) -> bool:
        return self.number == HANDS and bool(self.changes)

    def settle(self, game: Any) -> bool:
        """一局結束：記分。同一局只記一次，第一次才回 True。"""
        if not game.over or self.changes:
            return False
        self.changes = list(game.scores)
        self.score = [a + b for a, b in zip(self.score, self.changes, strict=True)]
        return True

    def next_hand(self, game: Any) -> None:
        self.number += 1
        self.changes = []
        if game.winner in (None, self.dealer) and self.again < MOST_AGAIN:
            self.again += 1
        else:
            self.dealer, self.again = (self.dealer + 1) % PLAYERS, 0

    def places(self) -> list[int]:
        """依總分由高到低的座位。"""
        return sorted(range(PLAYERS), key=lambda p: -self.score[p])

    def result(self) -> str:
        others = max(self.score[1:])
        return "win" if self.score[0] > others else "draw" if self.score[0] == others else "loss"
