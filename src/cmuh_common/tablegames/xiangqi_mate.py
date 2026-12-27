"""象棋：幾步之內一定將得死嗎（每日殘局出題、判斷對錯用）。

每一種走法和每一種應法都看完，不估分、不省略，所以說「將得死」就一定將得死。只看三步以內，很快。
"""
from __future__ import annotations

from typing import Any

from . import xiangqi as xq


class Hunt:
    """在一個盤面上追殺；走一步、退一步，結束後盤面和原來一樣。"""

    def __init__(self, board: Any) -> None:
        self.b = list(board)
        self._known: dict[tuple, bool] = {}
        self._good: dict[tuple, tuple] = {}                  # (哪一方, 還剩幾步) → 剛才有用的那一步，先試

    def _moves(self, s: int, n: int, checks: bool) -> list:
        """`s` 的走法，最可能有用的排前面。"""
        b, good = self.b, self._good.get((s, n))
        moves = xq.pseudo_moves(b, s)
        moves.sort(key=lambda mv: (mv != good, not (checks and self._checks(s, mv)), -abs(b[mv[1]])))
        return moves

    def _checks(self, s: int, mv: tuple) -> bool:
        taken = self._go(mv)
        out = xq.in_check(self.b, -s)
        self._back(mv, taken)
        return out

    def _go(self, mv: tuple) -> int:
        b, (f, t) = self.b, mv
        taken = b[t]
        b[t], b[f] = b[f], 0
        return taken

    def _back(self, mv: tuple, taken: int) -> None:
        b, (f, t) = self.b, mv
        b[f], b[t] = b[t], taken

    def stuck(self, s: int) -> bool:
        """`s` 沒有任何一步可以走（被將死或困斃）。"""
        b = self.b
        for mv in xq.pseudo_moves(b, s):
            taken = self._go(mv)
            alive = not xq.in_check(b, s)
            self._back(mv, taken)
            if alive:
                return False
        return True

    def wins(self, s: int, n: int) -> bool:
        """輪到 `s`，`n` 步之內一定將得死對方。"""
        if n < 1:
            return False
        key = *self.b, s, n
        if key not in self._known:
            self._known[key] = any(True for _ in self._winners(s, n))
        return self._known[key]

    def winners(self, s: int, n: int) -> list:
        """輪到 `s`，哪幾步走下去 `n` 步之內一定將得死。"""
        return list(self._winners(s, n))

    def _winners(self, s: int, n: int) -> Any:
        for mv in self._moves(s, n, n > 1):
            taken = self._go(mv)
            try:
                good = not xq.in_check(self.b, s) and (self.stuck(-s) if n == 1 else self.lost(-s, n - 1))
            finally:
                self._back(mv, taken)
            if good:
                self._good[s, n] = mv
                yield mv

    def lost(self, s: int, n: int) -> bool:
        """輪到 `s`，不管怎麼應，對方再 `n` 步之內都將得死。"""
        for mv in self._moves(s, n, False):
            taken = self._go(mv)
            try:
                alive = not xq.in_check(self.b, s) and not self.wins(-s, n)
            finally:
                self._back(mv, taken)
            if alive:
                self._good[s, n] = mv
                return False
        return True

    def escapes(self, s: int, n: int) -> list:
        """輪到 `s`，哪幾步應了之後，對方 `n` 步之內將不死。"""
        out = []
        for mv in xq.legal_moves(self.b, s):
            taken = self._go(mv)
            if not self.wins(-s, n):
                out.append(mv)
            self._back(mv, taken)
        return out
