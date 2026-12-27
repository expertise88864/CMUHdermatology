"""象棋的每日殘局：紅先，一到三步將死（使用者 2026-12-27）。

題目由 `tools/xiangqi_puzzles/build.py` 隨機擺子、再用 `xiangqi_mate` 每一種變化都看完才收：一定將得死、第一步只有一種走法。
沒有用任何棋書或別的遊戲的題目。`xiangqi_puzzles_data.WEEK` 是星期一到星期日各一串，同一天每台電腦同一題。
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

from . import xiangqi as xq
from .xiangqi_mate import Hunt

#: 星期一到星期日各是幾步殺
STEPS = (1, 2, 2, 2, 3, 2, 3)
COUNT = "一兩三"
_LETTERS = " kabnrcp"                                     # 棋子的代號，位置等於 `xq` 的編號；大寫是紅方
#: 有名字的將死方法，收集用；其他的只說是哪一種棋子
WAYS = {"雙將": "兩個子同時將軍，擋不了也吃不完。",
        "重炮": "兩個炮排在同一條線上，前面那個當炮架。",
        "馬後炮": "馬和將隔一格，炮在馬後面將軍；馬又看住將的兩邊。",
        "悶宮": "炮隔著對方的士將軍，另一個士又把將塞住。",
        "臥槽馬": "馬跳到對方底象前面一格將軍。",
        "掛角馬": "馬跳到九宮的角上將軍。",
        "釣魚馬": "馬站在底象斜前方看住將的退路，由俥或兵將軍。",
        "雙車錯": "兩個俥輪流將軍，一個將、一個看住旁邊那條線。",
        "白臉將": "帥在遠遠的地方看住整條直線，將不敢走過去。"}


class Puzzle(NamedTuple):
    board: tuple[int, ...]
    steps: int
    key: tuple[int, int]                                  # 唯一的第一步
    reply: tuple[int, int] | None                         # 黑方最頑強的第一個應法；一步殺沒有


def pack(board: Sequence[int]) -> str:
    """盤面寫成一行：由上到下、由左到右，數字是連續幾個空格。"""
    rows = []
    for y in range(xq.H):
        row, gap = "", 0
        for p in board[y * xq.W:(y + 1) * xq.W]:
            if p:
                row += (str(gap) if gap else "") + (_LETTERS[p].upper() if p > 0 else _LETTERS[-p])
                gap = 0
            else:
                gap += 1
        rows.append(row + (str(gap) if gap else ""))
    return "/".join(rows)


def unpack(text: str) -> tuple[int, ...]:
    out: list[int] = []
    for letter in text.replace("/", ""):
        out += [0] * int(letter) if letter.isdigit() else [_LETTERS.index(letter.lower()) * (1 if letter.isupper() else -1)]
    return tuple(out)


def _mirror(at: int) -> int:
    return at + xq.W - 1 - 2 * (at % xq.W)


def read(line: str, steps: int, flipped: bool = False) -> Puzzle:
    """資料的一行：盤面、第一步、黑方的應法（各是起點和終點兩個編號）。"""
    text, *numbers = line.split()
    board, ends = unpack(text), [int(n) for n in numbers]
    if flipped:
        board, ends = tuple(board[_mirror(i)] for i in range(len(board))), [_mirror(n) for n in ends]
    return Puzzle(board, steps, (ends[0], ends[1]), (ends[2], ends[3]) if len(ends) > 2 else None)


def daily(day: date) -> Puzzle:
    """這一天的殘局。全部輪完一次，下一輪左右相反。"""
    from .xiangqi_puzzles_data import WEEK
    rows, week = WEEK[day.weekday()], (day.toordinal() - 1) // 7
    return read(rows[week % len(rows)], STEPS[day.weekday()], bool(week // len(rows) % 2))


def answer(hunt: Hunt, left: int) -> tuple[int, int] | None:
    """黑方最頑強的應法：撐最久的；一樣久就選讓紅方對的走法最少的。沒有步可走是 None。"""
    best, best_rank = None, (99, 99)
    for mv in sorted(xq.legal_moves(hunt.b, xq.BLACK), key=lambda mv: (-abs(hunt.b[mv[1]]), mv)):
        taken = hunt._go(mv)
        quick = left > 1 and hunt.wins(xq.RED, left - 1)
        rank = int(quick), len(hunt.winners(xq.RED, left - 1 if quick else left))
        hunt._back(mv, taken)
        if rank < best_rank:
            best, best_rank = mv, rank
    return best


def way(board: Sequence[int]) -> str:
    """黑方被將死了：是哪一種殺法。認不出名字的回傳是哪一種棋子將死的。"""
    b = list(board)
    king = xq.king_pos(b, xq.BLACK)
    x, y = king % xq.W, king // xq.W
    checking = xq.attackers(b, king, xq.RED)
    if len(checking) > 1:
        return "雙將"
    if not checking:
        return "困斃"
    at, kind = checking[0], b[checking[0]]
    beside = [t for f, t in xq.pseudo_moves(b, xq.BLACK) if f == king]                   # 將還有哪幾格想走（自己人占住的不算）
    if kind == xq.CANNON:
        ray = next(ray for ray in xq.RAYS[king] if at in ray)
        middle = next(i for i in ray if b[i])
        if b[middle] == xq.CANNON:
            return "重炮"
        if b[middle] == xq.HORSE and ray.index(middle) == 1:
            return "馬後炮"
        if b[middle] == -xq.ADVISOR and any(b[i] == -xq.ADVISOR and i != middle for i in xq._KING[xq.BLACK][king]):
            return "悶宮"
    if kind == xq.HORSE and (x, y) == (4, 0):
        if at in (xq.idx(2, 1), xq.idx(6, 1)):
            return "臥槽馬"
        if at in (xq.idx(3, 2), xq.idx(5, 2)):
            return "掛角馬"
    if kind in (xq.ROOK, xq.PAWN):
        guards = [(t, i) for t in beside for i in _guards(b, king, t)]                   # 每一格退路是誰看住的
        if any(b[i] == xq.HORSE and i in (xq.idx(2, 2), xq.idx(6, 2)) for _t, i in guards):
            return "釣魚馬"
        if kind == xq.ROOK and any(b[i] == xq.ROOK and i != at for _t, i in guards):
            return "雙車錯"
        if any(all(b[i] == xq.KING for i in _guards(b, king, t)) for t in beside):
            return "白臉將"
    return f"{xq.NAMES[xq.RED][kind]}將死"


def _guards(b: list, king: int, to: int) -> list[int]:
    """將走到 `to` 會被哪些紅子吃掉。"""
    return xq.attackers(xq.apply(b, (king, to)), to, xq.RED)
