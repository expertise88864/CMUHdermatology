# -*- coding: utf-8 -*-
"""跳棋(使用者 2026-12-10)。六角星棋盤 121 個洞,每人 10 顆彈珠,跟一位或兩位電腦下。

規則(畫面上的「規則」按鈕顯示同一份):
  - 你的彈珠在下方的三角區,要全部走到正對面的三角區。輪到你時只動一顆。
  - 走法一:往相鄰的空洞走一格。
  - 走法二:旁邊緊貼著一顆彈珠(誰的都可以)、正後方是空洞,就可以跳過去;跳完還能接著跳,
    方向可以轉,想停在哪一跳都可以。走一格和跳不能混在同一步。
  - 最先把 10 顆全部送進對面三角區的人獲勝。
  - 防堵規則:對面三角區的 10 個洞都被佔滿,而且裡面至少有一顆是你的,也算你到家(對手故意留子堵你沒有用)。
  - 每人走滿 150 步還沒有人到家,算和局。
"""
from __future__ import annotations

import random
from typing import Optional

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
LEVELS = {"easy": "簡單", "normal": "普通", "hard": "困難"}
MAX_TURNS = 150                                   # 每人最多幾步
DIRS = ((1, -1, 0), (1, 0, -1), (0, 1, -1), (-1, 1, 0), (-1, 0, 1), (0, -1, 1))

# 立方座標 (x, y, z),x + y + z = 0。兩個大三角形(各 91 洞)疊成六角星:121 洞。
CELLS: tuple = tuple(sorted({(x, y, -x - y) for x in range(-8, 9) for y in range(-8, 9)
                             if (max(x, y, -x - y) <= 4 or min(x, y, -x - y) >= -4)
                             and max(abs(x), abs(y), abs(x + y)) <= 8}))
INDEX = {c: i for i, c in enumerate(CELLS)}
# 六個角:哪一個座標超過 4。axis 0/1/2 = x/y/z;sign +1 = 大於 4、-1 = 小於 -4。
CORNERS = {(a, s): frozenset(i for i, c in enumerate(CELLS) if s * c[a] > 4) for a in range(3) for s in (1, -1)}
NEIGHBORS: tuple = tuple(tuple(INDEX.get((c[0] + d[0], c[1] + d[1], c[2] + d[2]), -1) for d in DIRS) for c in CELLS)

# 座位:你永遠在下方(z > 4),往上走到 z < -4。兩人:對面;三人:隔一個角坐。
SEATS = {2: ((2, 1), (2, -1)), 3: ((2, 1), (0, 1), (1, 1))}
COLORS = ("ruby", "sapphire", "emerald")
NAMES = {"ruby": "紅", "sapphire": "藍", "emerald": "綠"}


class Player:
    def __init__(self, seat: int, home: tuple, color: str, human: bool) -> None:
        self.seat, self.color, self.human = seat, color, human
        self.home = home                         # (axis, sign)
        self.axis, self.sign = home
        self.target = CORNERS[(self.axis, -self.sign)]

    def progress(self, i: int) -> int:
        """離家多遠:沿著自己的軸往對面走,越大越接近終點(8 = 終點尖端)。"""
        return -self.sign * CELLS[i][self.axis]


def jumps_from(board: list, start: int) -> dict:
    """從 start 連續跳得到的每個洞 → 上一個落點(畫路徑用)。"""
    parent = {start: -1}
    todo = [start]
    while todo:
        cur = todo.pop()
        for d in range(6):
            mid = NEIGHBORS[cur][d]
            if mid < 0 or board[mid] < 0:
                continue
            land = NEIGHBORS[mid][d]
            if land < 0 or board[land] >= 0 or land in parent:
                continue
            parent[land] = cur
            todo.append(land)
    return parent


def moves_from(board: list, start: int) -> dict:
    """這顆彈珠能到的每個洞 → 路徑(含起點)。"""
    out: dict = {}
    for n in NEIGHBORS[start]:
        if n >= 0 and board[n] < 0:
            out[n] = [start, n]
    parent = jumps_from(board, start)
    for land in parent:
        if land == start or land in out:
            continue
        path = [land]
        while parent[path[-1]] != -1:
            path.append(parent[path[-1]])
        out[land] = path[::-1]
    return out


def all_moves(board: list, seat: int) -> list:
    """(起點, 終點, 路徑)。"""
    return [(i, t, p) for i, v in enumerate(board) if v == seat for t, p in moves_from(board, i).items()]


class Game:
    def __init__(self, n_players: int = 2, level: str = "normal", rng: Optional[random.Random] = None) -> None:
        if n_players not in SEATS:
            raise ValueError(n_players)
        self.rng = rng or random.Random()
        self.level = level if level in LEVELS else "normal"
        self.players = [Player(k, home, COLORS[k], k == 0) for k, home in enumerate(SEATS[n_players])]
        self.board = [-1] * len(CELLS)
        for p in self.players:
            for i in CORNERS[p.home]:
                self.board[i] = p.seat
        self.turn = 0
        self.history: list = []                  # (座位, 起點, 終點, 路徑)
        self.winner: Optional[int] = None
        self.drawn = False

    @property
    def over(self) -> bool:
        return self.winner is not None or self.drawn

    def arrived(self, seat: int) -> int:
        p = self.players[seat]
        return sum(1 for i in p.target if self.board[i] == seat)

    def finished(self, seat: int) -> bool:
        p = self.players[seat]
        full = all(self.board[i] >= 0 for i in p.target)
        return full and any(self.board[i] == seat for i in p.target)

    def moves(self, seat: Optional[int] = None) -> list:
        return all_moves(self.board, self.turn if seat is None else seat)

    def play(self, frm: int, to: int) -> Optional[list]:
        """走一步;不合法回 None,合法回路徑。"""
        if self.over or self.board[frm] != self.turn:
            return None
        path = moves_from(self.board, frm).get(to)
        if path is None:
            return None
        seat = self.turn
        self.board[frm], self.board[to] = -1, seat
        self.history.append((seat, frm, to, path))
        done = [k for k in [seat] + [k for k in range(len(self.players)) if k != seat] if self.finished(k)]
        if done:                                 # 走的人先算;別人把你終點最後一洞塞滿也算你到家(防堵規則,外審第 1 輪)
            self.winner = done[0]
        elif len(self.history) >= MAX_TURNS * len(self.players):
            self.drawn = True
        else:
            self.turn = (seat + 1) % len(self.players)
        return path

    def undo(self) -> bool:
        if not self.history:
            return False
        seat, frm, to, _path = self.history.pop()
        self.board[to], self.board[frm] = -1, seat
        self.turn, self.winner, self.drawn = seat, None, False
        return True

    # ── 電腦 ──
    def _score(self, board: list, seat: int) -> float:
        """局面分數:前進越多越好;落後的彈珠扣分(不留尾巴),偏離中線扣一點,進了終點加分;
        還沒進終點的彈珠離最近的空終點洞越近越好(收尾時不會在洞外打轉)。"""
        p = self.players[seat]
        a1, a2 = [a for a in range(3) if a != p.axis]
        free = [CELLS[i] for i in p.target if board[i] < 0]
        prog, worst, side, gap = 0.0, 99, 0.0, 0.0
        for i, v in enumerate(board):
            if v != seat:
                continue
            g = p.progress(i)
            prog += g
            worst = min(worst, g)
            c = CELLS[i]
            side += abs(c[a1] - c[a2])
            if i in p.target:
                prog += 1.5
            elif free:
                gap += min(max(abs(c[0] - f[0]), abs(c[1] - f[1]), abs(c[2] - f[2])) for f in free)
        return prog * 10 + worst * 4 - side * 1.2 - gap * 3

    def suggest(self, level: Optional[str] = None) -> Optional[tuple]:
        """這一手建議走 (起點, 終點);沒有可走回 None。"""
        level = level or self.level
        seat = self.turn
        mv = self.moves(seat)
        if not mv:
            return None
        board = self.board
        base = self._score(board, seat)
        scored = []
        last = next(((h[1], h[2]) for h in reversed(self.history) if h[0] == seat), None)
        for frm, to, _path in mv:
            board[frm], board[to] = -1, seat
            s = self._score(board, seat) - base
            if last is not None and (to, frm) == last:  # 不走回上一步(避免來回晃)
                s -= 8
            board[frm], board[to] = seat, -1
            scored.append((s, frm, to))
        scored.sort(key=lambda t: -t[0])
        if level == "hard":
            # 想兩步,但只在「這一步就夠好」的走法裡比(外加下一步能再多走多少);不為了遠期計畫先退一步,
            # 否則收尾時會在終點旁邊繞圈
            near = [t for t in scored[:12] if t[0] >= scored[0][0] - 2]
            best2 = []
            for s0, frm, to in near:
                b1 = self._after(board, frm, to, seat)
                nxt = max((g for g, _f, _t, _p in self._top(b1, seat, 6)), default=0.0)
                best2.append((s0 + .5 * max(0.0, nxt), frm, to))
            best2.sort(key=lambda t: -t[0])
            scored = best2 + [t for t in scored if t not in near]
        if level == "easy" and self.arrived(seat) < 7:   # 簡單:在前段的好棋裡隨便挑;快到家時照普通收尾(不拖成和局)
            k = max(1, len(scored) // 3)
            return self.rng.choice(scored[:k])[1:]
        best = scored[0][0]
        top = [t for t in scored if t[0] >= best - 1e-9]
        return self.rng.choice(top)[1:]

    def _after(self, board: list, frm: int, to: int, seat: int) -> list:
        b = list(board)
        b[frm], b[to] = -1, seat
        return b

    def _top(self, board: list, seat: int, n: int) -> list:
        base = self._score(board, seat)
        out = []
        for frm, to, path in all_moves(board, seat):
            board[frm], board[to] = -1, seat
            out.append((self._score(board, seat) - base, frm, to, path))
            board[frm], board[to] = seat, -1
        out.sort(key=lambda t: -t[0])
        return out[:n]
