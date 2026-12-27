"""大老二「三局一場」：剩牌扣分、加碼、收手（使用者 2026-12-27）。只算遊戲分數。

- 出完的人拿另外三家扣掉的分數；三局加起來最高的人贏。
- 每人每場可以加碼一次，這一局的分數加倍；手上還有 5 張以上才能加。第三局本來就加倍，任何一局最多 ×4。
- 有人加碼之後，輪到自己時可以收手：照加碼前的倍數，付現在手上的張數，這一局就不打了。
"""
from __future__ import annotations

from .bigtwo import PLAYERS, Game

HANDS, MOST, RAISE_FROM = 3, 4, 5
RULES = ("三局一場：\n"
         "- 剩 1～7 張，每張扣 1 分；8～9 張，每張扣 2 分；10 張以上，每張扣 3 分。出完的人拿三家扣掉的總和。\n"
         "- 加碼：每人每場一次，手上還有 5 張以上才能按，這一局的分數加倍。第三局本來就加倍，最多 ×4。\n"
         "- 收手：別人加碼後輪到你時可以選，照加碼前的倍數付現在的張數，這一局先休息。\n"
         "- 三局加起來最高的人贏。只算遊戲分數。")


def points(cards: int) -> int:
    """剩這麼多張要扣幾分（還沒乘倍數）。"""
    return cards * (1 if cards <= 7 else 2 if cards <= 9 else 3)


class Match:
    def __init__(self) -> None:
        self.number = 1
        self.score = [0] * PLAYERS
        self.raised: set[int] = set()                    # 這一場加碼過的人
        self.by: list[int] = []                          # 這一局依序是誰加的碼
        self.asked: set[int] = set()                     # 還可以選擇收手的人
        self.paid: dict[int, int] = {}                   # 收手的人付了多少
        self.changes: list[int] = []                     # 這一局每個人的增減；還沒結束是空的
        self.before = [0] * PLAYERS                      # 這一局開始前的分數
        self.saved = 0                                   # 你這一場靠收手少扣了多少

    @property
    def times(self) -> int:
        return (2 if self.number == HANDS else 1) * 2 ** len(self.by)

    @property
    def over(self) -> bool:
        return self.number == HANDS and bool(self.changes)

    # ── 加碼、收手 ──
    def can_raise(self, game: Game, p: int) -> bool:
        return (not game.over and game.turn == p and p not in self.raised and self.times < MOST
                and len(game.hands[p]) >= RAISE_FROM)

    def raise_stakes(self, game: Game, p: int) -> bool:
        if not self.can_raise(game, p):
            return False
        self.raised.add(p)
        self.by.append(p)
        self.asked = {q for q in range(PLAYERS) if q != p and q not in game.out}
        return True

    def can_fold(self, game: Game, p: int) -> bool:
        return not game.over and game.turn == p and p in self.asked

    def price(self, game: Game, p: int) -> int:
        """現在收手要付幾分。"""
        return points(len(game.hands[p])) * self.times // 2

    def fold(self, game: Game, p: int) -> bool:
        if not self.can_fold(game, p):
            return False
        self.paid[p] = self.price(game, p)
        self.asked.discard(p)
        game.fold(p)
        return True

    def acted(self, p: int) -> None:
        """出牌或過了：這次加碼就算跟了。"""
        self.asked.discard(p)

    # ── 計分 ──
    def settle(self, game: Game) -> None:
        """一局打完：記分。同一局只記一次。"""
        if not game.over or self.changes:
            return
        self.before = list(self.score)
        lost = [0 if p == game.winner else self.paid.get(p, points(len(game.hands[p])) * self.times) for p in range(PLAYERS)]
        self.changes = [-n for n in lost]
        self.changes[game.winner or 0] = sum(lost)
        self.score = [a + b for a, b in zip(self.score, self.changes, strict=True)]
        if 0 in self.paid:
            self.saved += points(len(game.hands[0])) * self.times - self.paid[0]

    def next_hand(self) -> None:
        self.number += 1
        self.by, self.asked, self.paid, self.changes = [], set(), {}, []

    def places(self) -> list[int]:
        """依總分由高到低的座位。"""
        return sorted(range(PLAYERS), key=lambda p: -self.score[p])

    def result(self) -> str:
        others = max(self.score[1:])
        return "win" if self.score[0] > others else "draw" if self.score[0] == others else "loss"
