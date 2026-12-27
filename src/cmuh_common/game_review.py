"""輸棋之後找出關鍵的一步：當時走了哪裡、改走哪裡會好很多（使用者 2026-12-24）。

從最後一手往前看，只看你自己的棋。在背景算，有時間上限；算不完就用已經看過的部分。
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any, NamedTuple

BUDGET_S = 5.0


class Turn(NamedTuple):
    ply: int                                        # 下這一手之前，棋盤上已經走了幾手
    played: Any
    better: Any


# ── 象棋 ──────────────────────────────────────────────────────────────

_LOST = 3000.0                                      # 分數夾在這個範圍：被將死和掉光大子一樣糟
_WORTH = 150.0                                      # 差到這麼多才算失誤（大約一個過河兵）
_LOOK = 3                                           # 你下、對手回、你再下，然後把吃子算完


def xiangqi(moves: list[tuple[int, int]], human: int, budget: float = BUDGET_S) -> Turn | None:
    """你的每一手都跟當時最好的一手比（往下看 `_LOOK` 步）；差最多的那一手就是。"""
    from .tablegames import xiangqi as xq, xiangqi_think as think
    boards = [xq.initial()]
    for move in moves:
        boards.append(xq.apply(boards[-1], move))
    end = time.monotonic() + budget
    found: tuple[float, Turn] | None = None
    for ply in range(len(moves) - 1, -1, -1):
        if ply % 2 != (0 if human == xq.RED else 1):
            continue
        if time.monotonic() > end:
            break
        board, played = boards[ply], tuple(moves[ply])
        legal = xq.legal_moves(board, human)
        actual = think.Search(board, human).rank([played], _LOOK, 0)[0][0]
        best, better = think.Search(board, human).rank(legal, _LOOK, 0)[0]
        lost = max(-_LOST, min(_LOST, best)) - max(-_LOST, min(_LOST, actual))
        if better != played and lost >= _WORTH and (found is None or lost > found[0] * 1.2):
            found = lost, Turn(ply, played, better)
    return found[1] if found else None


# ── 五子棋 ────────────────────────────────────────────────────────────

_DOUBLE = 100_000                                   # `ai.cell_score`：下一手就有雙活三、四三以上


def gomoku(moves: list[int], size: int, rule: str, human: int, budget: float = BUDGET_S) -> Turn | None:
    from .gomoku import ai, engine
    exact, rival = rule == "exact", engine.other(human)
    cells = [engine.EMPTY] * (size * size)
    for n, i in enumerate(moves):
        cells[i] = engine.WHITE if n % 2 else engine.BLACK
    end = time.monotonic() + budget

    def holds(i: int) -> bool:
        """你下在 i 之後，對手沒有馬上能贏的連續攻擊。"""
        cells[i] = human
        try:
            if engine.winning_line(cells, size, i, rule):
                return True
            if ai.five_points(cells, size, rival, exact):
                return False
            if ai.five_points(cells, size, human, exact):              # 你有四，對手只能先擋
                return True
            if ai.find_vcf(cells, size, rival, exact, max_depth=6, deadline=time.monotonic() + .15) is not None:
                return False
            return all(ai.cell_score(cells, size, j, rival, exact) < _DOUBLE for j in ai.candidates(cells, size))
        finally:
            cells[i] = engine.EMPTY

    for ply in range(len(moves) - 1, 0, -1):
        cells[moves[ply]] = engine.EMPTY
        if (engine.WHITE if ply % 2 else engine.BLACK) != human:
            continue
        if time.monotonic() > end:
            return None
        if holds(moves[ply]):                       # 這一手沒有錯，再往前也不是這裡輸的
            return None
        for _total, _attack, _defence, i in ai.scored(cells, size, human, exact)[:10]:
            if i != moves[ply] and holds(i):
                return Turn(ply, moves[ply], i)
    return None


# ── 視窗共用 ──────────────────────────────────────────────────────────

class Review:
    """輸了就開始在背景算（`find`）；`show` 是把結果畫到棋盤上的函式（算不出來給 None）。"""

    def __init__(self, win: Any, find: Callable[[], Any]) -> None:
        self._win = win
        self._result: list[Any] = []
        self._cancelled = False

        def work() -> None:
            try:
                self._result.append(find())
            except Exception:  # noqa: BLE001 — 找不出來就當作沒有
                logging.warning("[小遊戲] 找關鍵一步失敗", exc_info=True)
                self._result.append(None)
        threading.Thread(target=work, name="game-review", daemon=True).start()

    def when_ready(self, show: Callable[[Any], None]) -> None:
        if self._cancelled:
            return
        if self._result:
            show(self._result[0])
        elif self._win.winfo_exists():
            self._win.after(80, lambda: self.when_ready(show))

    def cancel(self) -> None:
        self._cancelled = True
