# -*- coding: utf-8 -*-
"""象棋（使用者 2026-12-08）。9×10 棋盤，你執紅先下或執黑，跟電腦（四種難度）下。

規則（畫面上的「規則」按鈕顯示同一份）：
  - 帥（將）、仕（士）只能在九宮裡走；帥一次一格，仕斜走一格。兩個王不能在同一條直線上直接照面。
  - 相（象）走田字、不能過河，田字中間有子（塞象眼）就不能走。
  - 馬走日字，緊靠的那一格有子（蹩馬腿）就不能往那邊走。
  - 車直走不限格數；炮走法跟車一樣，但吃子時中間要剛好隔一顆子（炮架）。
  - 兵（卒）過河前只能往前一格，過河後可以往前或左右一格，不能後退。
  - 把對方將死（不管怎麼走王都會被吃）就贏；輪到的一方沒有任何合法步也算輸。
  - 不能長將：一直將軍、讓同樣的盤面第三次出現的那一步不能走，要換一步。
  - 和棋：同樣的盤面出現三次、60 回合沒有吃子、雙方都沒有能過河的棋子，或走滿 300 手。
"""
from __future__ import annotations

import random
from typing import Optional

RULES = (__doc__ or "").split("規則（畫面上的「規則」按鈕顯示同一份）：")[1].strip()
W, H = 9, 10
RED, BLACK = 1, -1
# 棋子:正數紅、負數黑。1 帥 2 仕 3 相 4 馬 5 車 6 炮 7 兵
KING, ADVISOR, ELEPHANT, HORSE, ROOK, CANNON, PAWN = range(1, 8)
NAMES = {RED: {1: "帥", 2: "仕", 3: "相", 4: "傌", 5: "俥", 6: "炮", 7: "兵"},
         BLACK: {1: "將", 2: "士", 3: "象", 4: "馬", 5: "車", 6: "砲", 7: "卒"}}
VALUE = {KING: 10000, ADVISOR: 20, ELEPHANT: 20, HORSE: 45, ROOK: 90, CANNON: 45, PAWN: 10}
LEVELS = {"easy": "簡單", "normal": "普通", "hard": "困難", "best": "高手"}
MAX_PLIES = 300                           # 超過這麼多手算和棋
QUIET_PLIES = 120                         # 這麼多手都沒有吃子也算和棋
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


# ── 每一格走得到哪裡（開檔時算好；電腦想棋每秒要問好幾萬次）──

def _on(x: int, y: int) -> bool:
    return 0 <= x < W and 0 <= y < H


_STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))
_CROSS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
_XY = tuple((i % W, i // W) for i in range(W * H))
#: 從每一格往四個方向一路走到底
RAYS = tuple(tuple(tuple(idx(x + dx * n, y + dy * n) for n in range(1, H) if _on(x + dx * n, y + dy * n)) for dx, dy in _STRAIGHT) for x, y in _XY)
_KING = {s: tuple(tuple(idx(x + dx, y + dy) for dx, dy in _STRAIGHT if in_palace(x + dx, y + dy, s)) for x, y in _XY) for s in (RED, BLACK)}
_ADVISOR = {s: tuple(tuple(idx(x + dx, y + dy) for dx, dy in _CROSS if in_palace(x + dx, y + dy, s)) for x, y in _XY) for s in (RED, BLACK)}
_ELEPHANT = {s: tuple(tuple((idx(x + 2 * dx, y + 2 * dy), idx(x + dx, y + dy)) for dx, dy in _CROSS if _on(x + 2 * dx, y + 2 * dy) and own_half(y + 2 * dy, s))
                      for x, y in _XY) for s in (RED, BLACK)}                       # (去哪裡, 象眼)
_LEAPS = tuple((dx, dy, dx // 2 if abs(dx) == 2 else 0, dy // 2 if abs(dy) == 2 else 0)
               for dx in (-2, -1, 1, 2) for dy in (-2, -1, 1, 2) if abs(dx) != abs(dy))
_HORSE = tuple(tuple((idx(x + dx, y + dy), idx(x + lx, y + ly)) for dx, dy, lx, ly in _LEAPS if _on(x + dx, y + dy)) for x, y in _XY)     # (去哪裡, 馬腿)
#: 哪些格子上的馬踩得到這一格：(馬在哪裡, 牠的馬腿)
HORSE_FROM = tuple(tuple((i, leg) for i in range(W * H) for to, leg in _HORSE[i] if to == at) for at in range(W * H))
_PAWN = {s: tuple(tuple(idx(x + dx, y + dy) for dx, dy in ((0, -s), (1, 0), (-1, 0)) if _on(x + dx, y + dy) and (dy or not own_half(y, s)))
                  for x, y in _XY) for s in (RED, BLACK)}
#: 哪些格子上的兵吃得到這一格
PAWN_FROM = {s: tuple(tuple(i for i in range(W * H) if at in _PAWN[s][i]) for at in range(W * H)) for s in (RED, BLACK)}
PALACE = {s: tuple(i for i, (x, y) in enumerate(_XY) if in_palace(x, y, s)) for s in (RED, BLACK)}


def pseudo_moves(b: list, s: int) -> list:
    """不管會不會被將的走法 (from, to)。"""
    out: list = []
    for i, p in enumerate(b):
        if p * s <= 0:
            continue
        k = p * s
        if k == ROOK:
            for ray in RAYS[i]:
                for t in ray:
                    q = b[t]
                    if q:
                        if q * s < 0:
                            out.append((i, t))
                        break
                    out.append((i, t))
        elif k == CANNON:
            for ray in RAYS[i]:
                jumped = False
                for t in ray:
                    q = b[t]
                    if jumped:
                        if q:
                            if q * s < 0:
                                out.append((i, t))
                            break
                    elif q:
                        jumped = True
                    else:
                        out.append((i, t))
        elif k == HORSE or k == ELEPHANT:
            for t, block in (_HORSE if k == HORSE else _ELEPHANT[s])[i]:
                if not b[block] and b[t] * s <= 0:
                    out.append((i, t))
        else:
            for t in (_PAWN if k == PAWN else _KING if k == KING else _ADVISOR)[s][i]:
                if b[t] * s <= 0:
                    out.append((i, t))
    return out


def king_pos(b: list, s: int) -> int:
    k = KING * s
    for i in PALACE[s]:
        if b[i] == k:
            return i
    return -1


def kings_face(b: list) -> bool:
    r, k = king_pos(b, RED), king_pos(b, BLACK)
    if r < 0 or k < 0 or r % W != k % W:
        return False
    return all(b[i] == 0 for i in range(k + W, r, W))


def attackers(b: list, at: int, by: int) -> list:
    """`by` 這一方有哪些棋子吃得到 `at` 這一格（`at` 是王的時候，照面的帥也算）。"""
    out = []
    for ray in RAYS[at]:
        jumped = False
        for i in ray:
            p = b[i] * by
            if not p:
                continue
            if jumped:
                if p == CANNON:
                    out.append(i)
                break
            if p == ROOK or (p == KING and abs(b[at]) == KING):
                out.append(i)
            jumped = True
    out += [i for i, leg in HORSE_FROM[at] if b[i] == HORSE * by and not b[leg]]
    return out + [i for i in PAWN_FROM[by][at] if b[i] == PAWN * by]


def in_check(b: list, s: int) -> bool:
    kp = king_pos(b, s)
    if kp < 0:
        return True
    rook, cannon, king = -ROOK * s, -CANNON * s, -KING * s
    for ray in RAYS[kp]:
        jumped = False
        for i in ray:
            p = b[i]
            if p:
                if jumped:
                    if p == cannon:
                        return True
                    break
                if p == rook or p == king:
                    return True
                jumped = True
    horse, pawn = -HORSE * s, -PAWN * s
    for i, leg in HORSE_FROM[kp]:
        if b[i] == horse and not b[leg]:
            return True
    return any(b[i] == pawn for i in PAWN_FROM[-s][kp])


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
    out, b = [], list(b)
    for f, t in pseudo_moves(b, s):
        taken = b[t]
        b[t], b[f] = b[f], 0
        if not in_check(b, s):
            out.append((f, t))
        b[f], b[t] = b[t], taken
    return out


#: 每一種子怎麼走，一句話（紅黑同一種走法）
WALKS = {KING: "一次走一格，不能離開九宮", ADVISOR: "一次斜走一格，不能離開九宮", ELEPHANT: "走田字，不能過河", HORSE: "走日字",
         ROOK: "走直線，幾格都可以", CANNON: "走直線，吃子要剛好隔著一顆", PAWN: "一次往前一格，過了河也能往左右"}


def why_not(b: list, mv: tuple) -> str:
    """這一步為什麼不能走；走得了是空字串。"""
    frm, to = mv
    s, kind = side(b[frm]), abs(b[frm])
    name, king = NAMES[s][kind], NAMES[s][KING]
    if b[to] * s > 0:
        return ""                                           # 點到自己的另一顆：是要換一顆走
    if mv in pseudo_moves(b, s):
        after = apply(b, mv)
        if not in_check(after, s):
            return ""
        if kings_face(after):
            return "這樣走，帥和將就面對面了，不行。"
        return f"現在被將軍，這樣走救不了{king}。" if in_check(b, s) else f"這樣走，{king}會被吃掉。"
    across, down = to % W - frm % W, to // W - frm // W
    if kind == HORSE and abs(across * down) == 2:
        return f"{name}緊鄰的那一格有棋子擋著（蹩馬腿），過不去。"
    if kind == ELEPHANT and abs(across) == abs(down) == 2:
        return f"田字中間有棋子擋著（塞象眼），{name}過不去。" if own_half(to // W, s) else f"{name}不能過河。"
    if kind in (ROOK, CANNON) and not across * down:
        if kind == CANNON and b[to]:
            return f"{name}吃子，中間要剛好隔著一顆棋子。"
        return f"中間有棋子擋著，{name}過不去。"
    return f"{name}{WALKS[kind]}。"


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
        """現在能走的每一步；會變成長將的不能走。"""
        legal = legal_moves(self.board, self.turn)
        if len(self.history) < 8:
            return legal
        past = self._past()
        return [mv for mv in legal if not self._perpetual(past, mv)]

    def _past(self) -> list:
        """上次吃子之後的每個盤面，由舊到新，最後一個是現在：[(盤面, 輪到誰)]。"""
        board, turn = list(self.board), self.turn
        out = [(tuple(board), turn)]
        for (f, t), taken in reversed(self.history):
            if taken:
                break
            board[f], board[t] = board[t], 0
            turn = -turn
            out.append((tuple(board), turn))
        return out[::-1]

    def _perpetual(self, past: list, mv: tuple) -> bool:
        """這一步會讓同一個盤面第三次出現，而且從第一次出現到現在你每一步都在將、對方不是。"""
        after = tuple(apply(self.board, mv)), -self.turn
        if past.count(after) < 2:
            return False
        round_ = [*past[past.index(after) + 1:], after]
        return self._always_checks(round_, self.turn) and not self._always_checks(round_, -self.turn)

    @staticmethod
    def _always_checks(places: list, s: int) -> bool:
        """這些盤面裡，`s` 每一步走完都在將軍。"""
        return all(in_check(list(board), -s) for board, turn in places if turn == -s)

    def forbidden(self, mv: tuple) -> bool:
        """規則上走得到，但是長將，要換一步。"""
        return not self.over and mv in legal_moves(self.board, self.turn) and mv not in self.moves()

    def play(self, mv: tuple) -> bool:
        if self.over or mv not in self.moves():
            return False
        captured = self.board[mv[1]]
        self.board = apply(self.board, mv)
        self.history.append((mv, captured))
        self.turn = -self.turn
        if not self.moves():                    # 被將死或困斃:輪到的一方輸
            self.winner = -self.turn
        else:
            self.drawn = bool(self.why_drawn())
        return True

    def why_drawn(self) -> str:
        """現在該算和棋的話，是什麼原因；不是和棋回傳空字串。"""
        if len(self.history) >= MAX_PLIES:
            return f"走滿 {MAX_PLIES} 手"
        if not any(abs(p) in (HORSE, ROOK, CANNON, PAWN) for p in self.board):
            return "雙方都沒有能過河的棋子"
        past = self._past()
        if len(past) > QUIET_PLIES:
            return f"{QUIET_PLIES // 2} 回合沒有吃子"
        return "同樣的盤面出現三次" if past.count(past[-1]) >= 3 else ""

    def undo(self) -> bool:
        if not self.history:
            return False
        (f, t), cap = self.history.pop()
        self.board[f], self.board[t] = self.board[t], cap
        self.turn = -self.turn
        self.winner = 0
        self.drawn = False
        return True

    def suggest(self, level: Optional[str] = None) -> Optional[tuple]:
        """電腦這一步走哪裡（`xiangqi_think`）；沒有步可走是 None。"""
        from . import xiangqi_think
        return xiangqi_think.choose(self, level or self.level)
