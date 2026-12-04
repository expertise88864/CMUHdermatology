# -*- coding: utf-8 -*-
"""五子棋棋盤與勝負判斷。

棋盤 15×15(標準大小);也可選 19×19(圍棋盤)。黑棋先下。
規則:
- free  自由:連成五子或以上都算贏。
- exact 標準:剛好五子才算贏,六子以上(長連)不算。
"""
from __future__ import annotations

from typing import List

EMPTY, BLACK, WHITE = 0, 1, 2
DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))
SIZES = (15, 19)
RULES = {
    "free": "自由（五子以上都算）",
    "exact": "標準（剛好五子，六子以上不算）",
}


def other(color: int) -> int:
    return WHITE if color == BLACK else BLACK


def run_through(cells: List[int], size: int, i: int, color: int, d) -> List[int]:
    """經過 i、方向 d 上連續 color 棋子的格子(含 i,由一端到另一端)。"""
    dx, dy = d
    x0, y0 = i % size, i // size
    line = [i]
    for sgn in (1, -1):
        x, y = x0 + sgn * dx, y0 + sgn * dy
        while 0 <= x < size and 0 <= y < size and cells[y * size + x] == color:
            if sgn > 0:
                line.append(y * size + x)
            else:
                line.insert(0, y * size + x)
            x, y = x + sgn * dx, y + sgn * dy
    return line


def winning_line(cells: List[int], size: int, i: int, rule: str = "free") -> List[int]:
    """在 i 剛下的子是否成五;是的話回傳那條線,否則 []。"""
    color = cells[i]
    if color == EMPTY:
        return []
    for d in DIRS:
        line = run_through(cells, size, i, color, d)
        if len(line) == 5 or (len(line) > 5 and rule == "free"):
            return line
    return []


class Game:
    def __init__(self, size: int = 15, rule: str = "free") -> None:
        self.size = size if size in SIZES else 15
        self.rule = rule if rule in RULES else "free"
        self.cells: List[int] = [EMPTY] * (self.size * self.size)
        self.moves: List[int] = []
        self.winner = EMPTY          # BLACK / WHITE;平手另看 draw
        self.win_line: List[int] = []

    @property
    def turn(self) -> int:
        return BLACK if len(self.moves) % 2 == 0 else WHITE

    @property
    def over(self) -> bool:
        return bool(self.winner) or self.draw

    @property
    def draw(self) -> bool:
        return not self.winner and len(self.moves) == len(self.cells)

    def legal(self, i: int) -> bool:
        return not self.over and 0 <= i < len(self.cells) and self.cells[i] == EMPTY

    def play(self, i: int) -> bool:
        if not self.legal(i):
            return False
        self.cells[i] = self.turn
        self.moves.append(i)
        line = winning_line(self.cells, self.size, i, self.rule)
        if line:
            self.winner = self.cells[i]
            self.win_line = line
        return True

    def undo(self, n: int = 1) -> int:
        """悔 n 手,回傳實際悔了幾手。"""
        done = 0
        while done < n and self.moves:
            self.cells[self.moves.pop()] = EMPTY
            done += 1
        if done:
            self.winner = EMPTY
            self.win_line = []
        return done

    def xy(self, i: int) -> tuple:
        return i % self.size, i // self.size

    def idx(self, x: int, y: int) -> int:
        return y * self.size + x
