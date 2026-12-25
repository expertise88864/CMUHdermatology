# -*- coding: utf-8 -*-
"""象棋(使用者 2026-12-08)。9×10 棋盤,你執紅先下或執黑,跟電腦(簡單/普通/困難)下。

規則(畫面上的「規則」按鈕顯示同一份):
  - 帥(將)、仕(士)只能在九宮裡走;帥一次一格,仕斜走一格。兩個王不能在同一條直線上直接照面。
  - 相(象)走田字、不能過河,田字中間有子(塞象眼)就不能走。
  - 馬走日字,緊靠的那一格有子(蹩馬腿)就不能往那邊走。
  - 車直走不限格數;炮走法跟車一樣,但吃子時中間要剛好隔一顆子(炮架)。
  - 兵(卒)過河前只能往前一格,過河後可以往前或左右一格,不能後退。
  - 把對方將死(不管怎麼走王都會被吃)就贏;輪到的一方沒有任何合法步也算輸。
"""
from __future__ import annotations

import random
from typing import Optional

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
W, H = 9, 10
RED, BLACK = 1, -1
# 棋子:正數紅、負數黑。1 帥 2 仕 3 相 4 馬 5 車 6 炮 7 兵
KING, ADVISOR, ELEPHANT, HORSE, ROOK, CANNON, PAWN = range(1, 8)
NAMES = {RED: {1: "帥", 2: "仕", 3: "相", 4: "傌", 5: "俥", 6: "炮", 7: "兵"},
         BLACK: {1: "將", 2: "士", 3: "象", 4: "馬", 5: "車", 6: "砲", 7: "卒"}}
VALUE = {KING: 10000, ADVISOR: 20, ELEPHANT: 20, HORSE: 45, ROOK: 90, CANNON: 45, PAWN: 10}
LEVELS = {"easy": "簡單", "normal": "普通", "hard": "困難"}
MAX_PLIES = 300                           # 超過這麼多手算和棋
START = ("5 4 3 2 1 2 3 4 5", "0 0 0 0 0 0 0 0 0", "0 6 0 0 0 0 0 6 0", "7 0 7 0 7 0 7 0 7",
         "0 0 0 0 0 0 0 0 0")


def idx(x: int, y: int) -> int:
    return y * W + x


def initial() -> list:
    b = [0] * (W * H)
    for y, row in enumerate(START):          # 黑方在上(y=0..4)
        for x, v in enumerate(row.split()):
            if int(v):
                b[idx(x, y)] = -int(v)
                b[idx(x, H - 1 - y)] = int(v)
    return b


def side(p: int) -> int:
    return RED if p > 0 else BLACK if p < 0 else 0


def in_palace(x: int, y: int, s: int) -> bool:
    return 3 <= x <= 5 and ((7 <= y <= 9) if s == RED else (0 <= y <= 2))


def own_half(y: int, s: int) -> bool:
    return y >= 5 if s == RED else y <= 4


def pseudo_moves(b: list, s: int) -> list:
    """不管會不會被將的走法 (from, to)。"""
    out = []

    def add(frm: int, nx: int, ny: int) -> None:
        if 0 <= nx < W and 0 <= ny < H and side(b[idx(nx, ny)]) != s:
            out.append((frm, idx(nx, ny)))

    for i, p in enumerate(b):
        if side(p) != s:
            continue
        x, y = i % W, i // W
        k = abs(p)
        if k == KING:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if in_palace(x + dx, y + dy, s):
                    add(i, x + dx, y + dy)
        elif k == ADVISOR:
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                if in_palace(x + dx, y + dy, s):
                    add(i, x + dx, y + dy)
        elif k == ELEPHANT:
            for dx, dy in ((2, 2), (2, -2), (-2, 2), (-2, -2)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H and own_half(ny, s) and b[idx(x + dx // 2, y + dy // 2)] == 0:
                    add(i, nx, ny)
        elif k == HORSE:
            for dx, dy, lx, ly in ((1, 2, 0, 1), (-1, 2, 0, 1), (1, -2, 0, -1), (-1, -2, 0, -1),
                                   (2, 1, 1, 0), (2, -1, 1, 0), (-2, 1, -1, 0), (-2, -1, -1, 0)):
                if 0 <= x + lx < W and 0 <= y + ly < H and b[idx(x + lx, y + ly)] == 0:
                    add(i, x + dx, y + dy)
        elif k in (ROOK, CANNON):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                jumped = False
                while 0 <= nx < W and 0 <= ny < H:
                    t = b[idx(nx, ny)]
                    if k == ROOK:
                        if t == 0:
                            out.append((i, idx(nx, ny)))
                        else:
                            if side(t) != s:
                                out.append((i, idx(nx, ny)))
                            break
                    else:
                        if not jumped:
                            if t == 0:
                                out.append((i, idx(nx, ny)))
                            else:
                                jumped = True
                        elif t != 0:
                            if side(t) != s:
                                out.append((i, idx(nx, ny)))
                            break
                    nx, ny = nx + dx, ny + dy
        else:                                   # 兵
            fwd = -1 if s == RED else 1
            add(i, x, y + fwd)
            if not own_half(y, s):
                add(i, x + 1, y)
                add(i, x - 1, y)
    return out


def king_pos(b: list, s: int) -> int:
    k = KING * s
    for i, p in enumerate(b):
        if p == k:
            return i
    return -1


def kings_face(b: list) -> bool:
    r, k = king_pos(b, RED), king_pos(b, BLACK)
    if r < 0 or k < 0 or r % W != k % W:
        return False
    return all(b[i] == 0 for i in range(k + W, r, W))


def in_check(b: list, s: int) -> bool:
    kp = king_pos(b, s)
    if kp < 0:
        return True
    if kings_face(b):
        return True
    return any(to == kp for _f, to in pseudo_moves(b, -s))


def apply(b: list, mv: tuple) -> list:
    nb = list(b)
    f, t = mv
    nb[t], nb[f] = nb[f], 0
    return nb


_DIGITS = {RED: "一二三四五六七八九", BLACK: "123456789"}


def notation(b: list, mv: tuple) -> str:
    """這一步的棋譜寫法：「炮二平五」「馬8進7」。直線由自己的右邊數起，紅方用國字、黑方用數字。

    同一條直線上有兩顆一樣的寫「前炮」「後炮」；兵三顆以上寫前、二、三…、後。不只一條直線有重疊的兵時，後面接直線的數字。
    """
    frm, to = mv
    s = side(b[frm])
    kind, digits = abs(b[frm]), _DIGITS[s]

    def file_of(i: int) -> int:
        return W - 1 - i % W if s == RED else i % W

    def ahead(i: int) -> int:                               # 離對方底線越近越小
        return i // W if s == RED else H - 1 - i // W

    name, start = NAMES[s][kind], digits[file_of(frm)]
    same = sorted((i for i, p in enumerate(b) if p == b[frm] and i % W == frm % W), key=ahead)
    head = name + start
    if len(same) > 1 and kind in (HORSE, ROOK, CANNON, PAWN):
        place = same.index(frm)
        which = "前" if place == 0 else "後" if place == len(same) - 1 else "中" if len(same) == 3 else "一二三四五"[place]
        files = [i % W for i, p in enumerate(b) if p == b[frm]]
        crowded = sum(files.count(x) > 1 for x in set(files)) > 1
        head = which + (start if crowded else name)
    if frm // W == to // W:
        return f"{head}平{digits[file_of(to)]}"
    way = "進" if ahead(to) < ahead(frm) else "退"
    steps = digits[abs(to // W - frm // W) - 1] if frm % W == to % W else digits[file_of(to)]
    return head + way + steps


def legal_moves(b: list, s: int) -> list:
    return [m for m in pseudo_moves(b, s) if not in_check(apply(b, m), s)]


# ── 評估 ──
def _pos_bonus(p: int, i: int) -> int:
    k, s = abs(p), side(p)
    x, y = i % W, i // W
    if k == PAWN:
        crossed = not own_half(y, s)
        adv = (9 - y) if s == RED else y
        return (8 + adv * 2 - abs(x - 4)) if crossed else 0
    if k in (HORSE, CANNON, ROOK):
        return 4 - abs(x - 4)
    return 0


def evaluate(b: list, s: int) -> int:
    score = 0
    for i, p in enumerate(b):
        if p:
            v = VALUE[abs(p)] * 10 + _pos_bonus(p, i)
            score += v if side(p) == s else -v
    return score


class Game:
    def __init__(self, human: int = RED, level: str = "normal", rng: Optional[random.Random] = None) -> None:
        self.board = initial()
        self.turn = RED
        self.human = human
        self.level = level if level in LEVELS else "normal"
        self.rng = rng or random.Random()
        self.history: list = []                 # (走法, 吃掉的子)
        self.winner = 0
        self.drawn = False                      # 超過 MAX_PLIES 手:和棋(也是結束,外審第 1 輪)

    @property
    def over(self) -> bool:
        return self.winner != 0 or self.drawn

    def moves(self) -> list:
        return legal_moves(self.board, self.turn)

    def play(self, mv: tuple) -> bool:
        if self.over or mv not in self.moves():
            return False
        captured = self.board[mv[1]]
        self.board = apply(self.board, mv)
        self.history.append((mv, captured))
        self.turn = -self.turn
        if not self.moves():                    # 被將死或困斃:輪到的一方輸
            self.winner = -self.turn
        elif len(self.history) >= MAX_PLIES:
            self.drawn = True
        return True

    def undo(self) -> bool:
        if not self.history:
            return False
        (f, t), cap = self.history.pop()
        self.board[f], self.board[t] = self.board[t], cap
        self.turn = -self.turn
        self.winner = 0
        self.drawn = False
        return True

    # ── 電腦(alpha-beta) ──
    def _search(self, b: list, s: int, depth: int, alpha: float, beta: float) -> float:
        if depth == 0:
            return evaluate(b, s)
        ms = legal_moves(b, s)
        if not ms:
            return -1_000_000 - depth           # 被將死:越早越糟
        ms.sort(key=lambda m: -VALUE.get(abs(b[m[1]]), 0))   # 先試吃子
        best = -10_000_000
        for m in ms:
            v = -self._search(apply(b, m), -s, depth - 1, -beta, -alpha)
            if v > best:
                best = v
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best

    def suggest(self, level: Optional[str] = None) -> Optional[tuple]:
        level = level or self.level
        ms = self.moves()
        if not ms:
            return None
        if level == "easy":
            caps = [m for m in ms if self.board[m[1]]]
            if caps and self.rng.random() < .6:
                return max(caps, key=lambda m: VALUE[abs(self.board[m[1]])])
            return self.rng.choice(ms)
        depth = 2 if level == "normal" else 3
        b, s = self.board, self.turn
        ms.sort(key=lambda m: -VALUE.get(abs(b[m[1]]), 0))
        best, best_v = ms[0], -10**12
        alpha = -10**12
        for m in ms:
            v = -self._search(apply(b, m), -s, depth - 1, -10**12, -alpha) + self.rng.random()
            if v > best_v:
                best, best_v = m, v
            alpha = max(alpha, best_v)
        return best
