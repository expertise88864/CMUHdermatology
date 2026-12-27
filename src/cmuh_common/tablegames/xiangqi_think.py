"""象棋的電腦：四種難度怎麼選步（2026-12-27：難的不能白送子，簡單的不能一面倒，普通是中間那一級）。

`Search` 在同一個盤面上走一步、退一步，不複製盤面；由淺到深一層一層看，時間到了就用上一層的結果。看到最後一層時把吃子算完，
不會把「吃得到、但馬上被吃回去」當成賺到。子力和位置的分數是自己訂的。
"""
from __future__ import annotations

import random
import time
from typing import Any, NamedTuple

from . import xiangqi as xq
from .xiangqi import ADVISOR, BLACK, CANNON, ELEPHANT, HORSE, KING, PAWN, RED, ROOK

MATE = 100_000
_SURE = MATE - 1000                                     # 分數超過這個就是一定將得死
_WORTH = {KING: 0, ADVISOR: 200, ELEPHANT: 200, HORSE: 420, ROOK: 950, CANNON: 470, PAWN: 100}
_DEEPEST = 40
#: 高手每一步最多想幾秒、最多看幾步
BEST_S, BEST_DEPTH = 1.2, 12
AGAIN = 100                                             # 普通不愛走回下過的盤面，免得兩邊來來去去變成和局
PLACE = .3                                              # 普通多半這樣看：站得好不好只算三成（站得太好會連連將軍，新手擋不住）
ENOUGH = .55                                            # 時間用掉這麼多還沒看完的那一層，多半看不完：不看了，早點走


class _Late(Exception):
    """時間到。"""


def _place(kind: int, x: int, up: int) -> int:
    """這種子站在這裡加幾分；`up` 是離自己底線幾格。"""
    middle = 4 - abs(x - 4)
    if kind == PAWN:
        if up < 5:
            return 12 if x == 4 else 0
        return 90 + 14 * middle + 12 * min(up - 5, 3) - (90 if up == 9 else 0)      # 過河的兵；走到底就沒什麼用
    if kind == HORSE:
        return 8 * middle + 10 * min(up, 6) - (30 if up == 0 else 0) - (15 if x in (0, 8) else 0)
    if kind == CANNON:
        return 10 * middle if up == 2 else 5 * middle
    if kind == ROOK:
        return 6 * middle + (12 if up >= 5 else 0) - (25 if up == 0 and x in (0, 8) else 0)
    if kind == KING:
        return (12 if x == 4 else 0) - 30 * up
    return 6 if x == 4 else 0


#: _TABLE[棋子 + 7][格子]：紅方看是多少分
_TABLE = tuple(tuple(0 if not p else (1 if p > 0 else -1) * (_WORTH[abs(p)] + _place(abs(p), i % xq.W, xq.H - 1 - i // xq.W if p > 0 else i // xq.W))
                     for i in range(xq.W * xq.H)) for p in range(-7, 8))
_dice = random.Random(20261227)
_KEYS = tuple(tuple(_dice.getrandbits(62) for _ in range(xq.W * xq.H)) for _ in range(15))
_TURN = _dice.getrandbits(62)


def score(board: list, side: int) -> int:
    """不往下看，這個盤面對 `side` 值幾分（一個車約 950）。"""
    return side * sum(_TABLE[p + 7][i] for i, p in enumerate(board) if p)


class Search:
    """一次思考。`past`：這一局出現過的盤面，再走回去就當作和棋。"""

    def __init__(self, board: Any, side: int, *, seconds: float = 0.0, nodes: int = 0, past: Any = ()) -> None:
        self.b, self.side = list(board), side
        self.value = score(self.b, RED)
        self.key = self._hash(self.b, side)
        self.seen = {self._hash(old, turn) for old, turn in past}
        self.seen.add(self.key)                                 # 走回現在這個盤面也是和棋
        self.seconds = seconds
        self.end = time.monotonic() + seconds if seconds else 0.0
        self.most, self.nodes = nodes, 0
        self.table: dict[int, tuple] = {}                       # 盤面 → (看了幾層, 種類, 分數, 最好的一步)
        self.killers: list[list] = [[] for _ in range(_DEEPEST + 40)]
        self.history: dict[tuple, int] = {}

    @staticmethod
    def _hash(board: Any, side: int) -> int:
        out = _TURN if side == BLACK else 0
        for i, p in enumerate(board):
            if p:
                out ^= _KEYS[p + 7][i]
        return out

    # ── 走一步、退一步 ──
    def _go(self, mv: tuple) -> int:
        f, t = mv
        b = self.b
        p, taken = b[f], b[t]
        keys, table = _KEYS[p + 7], _TABLE[p + 7]
        self.key ^= keys[f] ^ keys[t] ^ _TURN
        self.value += table[t] - table[f]
        if taken:
            self.key ^= _KEYS[taken + 7][t]
            self.value -= _TABLE[taken + 7][t]
        b[t], b[f] = p, 0
        return taken

    def _back(self, mv: tuple, taken: int, key: int, value: int) -> None:
        f, t = mv
        self.b[f], self.b[t] = self.b[t], taken
        self.key, self.value = key, value

    def _count(self) -> None:
        self.nodes += 1
        if (self.most and self.nodes > self.most) or (self.end and not self.nodes & 127 and time.monotonic() > self.end):
            raise _Late

    # ── 往下看 ──
    def settle(self, s: int, alpha: int, beta: int, left: int = 8) -> int:
        """只看吃子，吃到平靜為止。"""
        self._count()
        best = self.value * s
        if best >= beta or not left:
            return best
        if best > alpha:
            alpha = best
        b = self.b
        takes = [(_WORTH[abs(b[t])] * 8 - _WORTH[abs(b[f])] if b[t] != -KING * s else MATE, f, t) for f, t in xq.pseudo_moves(b, s) if b[t]]
        takes.sort(reverse=True)
        for _gain, f, t in takes:
            if b[t] == -KING * s:
                return MATE
            if best + _WORTH[abs(b[t])] + 150 < alpha:                      # 吃了也補不回來
                continue
            key, value = self.key, self.value
            taken = self._go((f, t))
            got = -self.settle(-s, -beta, -alpha, left - 1)
            self._back((f, t), taken, key, value)
            if got > best:
                best = got
                if got > alpha:
                    alpha = got
                    if got >= beta:
                        break
        return best

    def look(self, s: int, depth: int, alpha: int, beta: int, ply: int, rest: bool = True) -> int:
        """輪到 `s`，往下看 `depth` 步，回傳對 `s` 值幾分。"""
        if self.key in self.seen:
            return 0
        checked = xq.in_check(self.b, s)
        if checked and ply < _DEEPEST:
            depth += 1                                                       # 被將的時候不能停在這裡
        if depth <= 0:
            return self.settle(s, alpha, beta)
        self._count()
        known = self.table.get(self.key)
        first = None
        if known is not None:
            deep, kind, value, first = known
            if deep >= depth and abs(value) < _SURE and (kind == 0 or (kind > 0 and value >= beta) or (kind < 0 and value <= alpha)):
                return value
        b, key, value_now = self.b, self.key, self.value
        if rest and not checked and depth >= 3 and value_now * s >= beta and any(abs(p) in (ROOK, HORSE, CANNON) and p * s > 0 for p in b):
            self.key ^= _TURN                                                # 讓對方多走一步還是很好：不用細看
            got = -self.look(-s, depth - 3, -beta, -beta + 1, ply + 1, False)
            self.key = key
            if got >= beta and got < _SURE:
                return got
        self.seen.add(key)
        killers, history = self.killers[ply], self.history
        moves = xq.pseudo_moves(b, s)
        rank = {}
        for mv in moves:
            taken = b[mv[1]]
            rank[mv] = (1 << 40 if mv == first else (1 << 30) + _WORTH[abs(taken)] * 8 - _WORTH[abs(b[mv[0]])] if taken
                        else 1 << 29 if mv in killers else history.get(mv, 0))
        moves.sort(key=rank.__getitem__, reverse=True)
        best, best_mv, start, tried = -MATE + ply, None, alpha, 0
        try:
            for mv in moves:
                taken = self._go(mv)
                try:
                    if xq.in_check(b, s):
                        continue
                    tried += 1
                    if tried == 1:
                        got = -self.look(-s, depth - 1, -beta, -alpha, ply + 1)
                    else:
                        less = 1 if depth >= 3 and tried > 4 and not taken and not checked else 0
                        got = -self.look(-s, depth - 1 - less, -alpha - 1, -alpha, ply + 1)
                        if got > alpha and (less or got < beta):
                            got = -self.look(-s, depth - 1, -beta, -alpha, ply + 1)
                finally:
                    self._back(mv, taken, key, value_now)
                if got > best:
                    best, best_mv = got, mv
                    if got > alpha:
                        alpha = got
                        if got >= beta:
                            if not taken:
                                killers[:] = [mv, *killers[:1]]
                                history[mv] = history.get(mv, 0) + depth * depth
                            break
        finally:
            self.seen.discard(key)
        self.table[key] = depth, 1 if best >= beta else 0 if best > start else -1, best, best_mv
        return best

    # ── 最上面一層 ──
    def rank(self, moves: list, depth: int, near: int) -> list[tuple[int, tuple]]:
        """最好的一步，和跟它差不到 `near` 分的，由高到低。差更多的只知道比較差，不列。"""
        out: list[tuple[int, tuple]] = []
        top, key, value = -MATE, self.key, self.value
        for mv in sorted(moves, key=lambda mv: -abs(self.b[mv[1]])):
            taken = self._go(mv)
            got = -self.look(-self.side, depth - 1, -MATE, -max(-MATE, top - near - 1), 1)
            self._back(mv, taken, key, value)
            top = max(top, got)
            out.append((got, mv))
        return sorted((row for row in out if row[0] >= top - near), key=lambda row: -row[0])

    def glance(self, mv: tuple) -> int:
        """只看這一步本身：吃到什麼、站得好不好；不看對方會怎麼回。"""
        key, value = self.key, self.value
        taken = self._go(mv)
        got = self.value * self.side
        self._back(mv, taken, key, value)
        return got

    def next_only(self, mv: tuple) -> float:
        """只看這一步和對方下一步最多能吃掉什麼，不算換子換到最後；會覺得有保護的子也有危險。"""
        key, value, s = self.key, self.value, self.side
        taken = self._go(mv)
        won = _WORTH[abs(taken)] if taken else 0
        got = won + ((self.value - value) * s - won) * PLACE - .9 * max((_WORTH[abs(self.b[to])] for _f, to in xq.legal_moves(self.b, -s) if self.b[to]), default=0)
        got -= AGAIN if self.key in self.seen else 0
        self._back(mv, taken, key, value)
        return got

    def best(self, moves: list, deepest: int) -> tuple[int, tuple]:
        """由淺到深，回傳 (分數, 最好的一步)；時間到就用上一層的。"""
        order, answer = list(moves), (0, moves[0])
        s, key, value = self.side, self.key, self.value
        board, seen = list(self.b), set(self.seen)
        try:
            for depth in range(1, deepest + 1):
                alpha, now = -MATE, None
                for mv in order:
                    taken = self._go(mv)
                    if now is None:
                        got = -self.look(-s, depth - 1, -MATE, -alpha, 1)
                    else:
                        got = -self.look(-s, depth - 1, -alpha - 1, -alpha, 1)
                        if got > alpha:
                            got = -self.look(-s, depth - 1, -MATE, -alpha, 1)
                    self._back(mv, taken, key, value)
                    if now is None or got > alpha:
                        alpha, now = got, mv
                        answer = got, mv
                order.remove(now)
                order.insert(0, now)
                if abs(alpha) > _SURE or (self.end and time.monotonic() > self.end - self.seconds * (1 - ENOUGH)):
                    break
        except _Late:
            self.b[:], self.key, self.value, self.seen = board, key, value, seen
        return answer


# ── 四種難度 ──────────────────────────────────────────────────────────

class Style(NamedTuple):
    looks: tuple[float, ...]                            # 這一步往下看 0、1、2……步的機會：看 0 步就是沒注意到對方會吃回來
    near: int                                           # 差這麼多分以內的都可能走（一個兵約 100）
    plain: float = 0                                    # 只看「吃到什麼、下一步會被吃什麼」的機會（`Search.next_only`）：不會白送子，但不會算換子


STYLES = {"easy": Style((.3, .5, .2), 70), "normal": Style((0, .6, .4), 40, .9), "hard": Style((0, 0, 0, .5, .5), 12)}


def choose(game: xq.Game, level: str) -> tuple | None:
    """`level` 這一級的電腦在這一局會走哪一步；`game.rng` 決定差不多好的幾步選哪個。"""
    moves = game.moves()
    if len(moves) < 2:
        return moves[0] if moves else None
    rng, style = game.rng, STYLES.get(level)
    rng.shuffle(moves)
    search = Search(game.board, game.turn, seconds=0 if style else BEST_S, past=game._past()[:-1])
    if style is None:
        return search.best(moves, BEST_DEPTH)[1]
    depth = rng.choices(range(len(style.looks)), style.looks)[0]
    if not depth:
        return max(moves, key=search.glance)
    if style.plain:
        moves = [mv for mv in moves if not _mated_next(game.board, mv, game.turn)] or moves
        if rng.random() < style.plain and not any(_mates(game.board, mv, game.turn) for mv in moves):
            worth = {mv: search.next_only(mv) for mv in moves}
            top = max(worth.values())
            return rng.choice([mv for mv in moves if worth[mv] >= top - style.near])
    ranked = search.rank(moves, depth, style.near)
    top = ranked[0][0]
    return rng.choice([mv for value, mv in ranked if value == top or top < _SURE])


def _mates(board: list, mv: tuple, side: int) -> bool:
    """`side` 走 `mv` 是不是就將死對方。"""
    after = xq.apply(board, mv)
    return xq.in_check(after, -side) and not xq.legal_moves(after, -side)


def _mated_next(board: list, mv: tuple, side: int) -> bool:
    """`side` 走了 `mv` 之後，對方有沒有一步就將死。"""
    after = xq.apply(board, mv)
    return any(_mates(after, reply, -side) for reply in xq.legal_moves(after, -side))
