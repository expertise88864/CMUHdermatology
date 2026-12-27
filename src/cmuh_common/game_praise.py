"""輸的時候，結果卡上說一件你這局真的做得好的事（使用者 2026-12-27：輸要溫和，桌子留著）。

每個遊戲一個函式，直接看視窗和這一局的引擎；沒有值得說的就回空字串，不硬誇、也不說沒發生的事。
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any


def _best_play(game: Any) -> str:
    """大老二這一局出過最大的牌型：葫蘆以上才說。"""
    from .cards import bigtwo
    shapes = [bigtwo.classify(cards) for who, cards in game.log if who == 0 and cards and len(cards) >= 5]
    kinds = [shape[0] for shape in shapes if shape]
    good = [kind for kind in ("sflush", "four", "fullhouse") if kind in kinds]
    return f"你打出了{bigtwo.KIND_NAME[good[0]]}。" if good else ""


def _bigtwo(w: Any) -> str:
    match, left = getattr(w, "match", None), len(w.game.hands[0])
    if match is not None:                                          # 三局打完：先看整場
        if match.saved > 0:
            return f"見好就收，少扣了 {match.saved} 分。"
        if match.score[0] == sorted(match.score)[-2]:
            return "總分第二，就差一家。"
        return _best_play(w.game)
    if left <= 3:
        return f"只剩 {left} 張，再一手就走完了。"
    return _best_play(w.game) or ("剩的牌比另外兩家都少。" if left == sorted(map(len, w.game.hands))[1] else "")


def _second(scores: list[int], high: bool = True) -> bool:
    """只輸給一個人。"""
    return sum((other > scores[0]) if high else (other < scores[0]) for other in scores[1:]) == 1


def _pickred(w: Any) -> str:
    scores = [w.game.score(p) for p in range(4)]
    return f"你是第二名，離第一名 {max(scores) - scores[0]} 分。" if _second(scores) else f"吃到 {len(w.game.captured[0])} 張牌，{scores[0]} 分。" if scores[0] else ""


def _sevens(w: Any) -> str:
    covered = len(w.game.covered[0])
    if covered and covered <= 2:
        return f"整局只蓋了 {covered} 張。"
    return "你是第二名。" if _second([w.game.score(p) for p in range(4)], high=False) else ""


def _colorcard(w: Any) -> str:
    left = len(w.game.hands[0])
    return f"只剩 {left} 張就出完了。" if left <= 2 else ""


def _mahjong(w: Any) -> str:
    place = w.round.places().index(0)
    return "總分第二，四家裡算前面的。" if place == 1 else "最後一局你守住了，沒有放槍。" if w.game.winner not in (None, 0) and w.game.loser != 0 else ""


def _bridge(w: Any) -> str:
    g = w.game
    if g.contract is None or g.declarer is None:
        return ""
    mine = g.declarer % 2 == 0
    if mine:
        short = 6 + g.contract[0] - g.tricks_won[0]
        return "只差一墩就做成了。" if short == 1 else ""
    return f"對手做成了，你們還是守下 {g.tricks_won[1 - g.declarer % 2]} 墩。" if g.tricks_won[0] >= 3 else ""


def _minesweeper(w: Any) -> str:
    b = w.board
    found = sum(b.flags[i] and b.flags[i] == b.mine[i] for i in range(b.n))
    clear = sum(b.opened[i] and not b.mine[i] for i in range(b.n)) * 100 // max(1, sum(not m for m in b.mine))
    if clear >= 50:
        return f"安全的格子已經打開 {clear}%。"
    return f"插對了 {found} 支旗。" if found >= 3 else ""


def _gomoku(w: Any) -> str:
    g = w.game
    if getattr(w, "human", 0) not in (1, 2):
        return ""
    best = 0
    for i, cell in enumerate(g.cells):
        x, y = i % g.size, i // g.size
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            n = 0
            while cell == w.human and 0 <= x + dx * n < g.size and 0 <= y + dy * n < g.size and g.cells[(y + dy * n) * g.size + x + dx * n] == w.human:
                n += 1
            best = max(best, n)
    return "你也排出了四顆，只差一顆。" if best == 4 else f"你撐了 {len(g.moves) // 2} 手才被連成。" if len(g.moves) >= 60 else ""


def _xiangqi(w: Any) -> str:
    from .tablegames import xiangqi as xq
    taken = [-piece * w.human for _move, piece in w.game.history if piece * w.human < 0]
    big = [kind for kind in (xq.ROOK, xq.CANNON, xq.HORSE) for _ in range(taken.count(kind))][:3]
    if big:
        return f"你吃掉了對方的{'、'.join(xq.NAMES[-w.human][kind] for kind in big)}。"
    rounds = len(w.game.history) // 2
    return f"撐了 {rounds} 回合。" if rounds >= 30 else ""


def _checkers(w: Any) -> str:
    longest = max((len(path) - 1 for seat, _start, _end, path in w.game.history if seat == 0), default=0)
    return f"最漂亮的一步連跳了 {longest} 次。" if longest >= 3 else ""


def _deduction(w: Any) -> str:
    from .tablegames import deduction
    know = w.game.know[0]
    sure = sum(know.settled(cat) == answer for cat, answer in zip(deduction.CATEGORIES, w.game.answer, strict=True))
    return "三樣裡你已經推出兩樣了。" if sure == 2 else "三樣你都推出來了，只差一步。" if sure == 3 else ""


def _dicepoker(w: Any) -> str:
    from .tablegames import dicepoker
    sheet = w.game.me.sheet
    good = [cat for cat in ("five", "large", "small", "full", "four") if sheet.filled.get(cat, 0) > 0]
    if sheet.bonus():
        return "上面六格有拿到加分。"
    return f"你擲出了{dicepoker.CAT_NAME[good[0]]}。" if good else ""


_SAY: dict[str, Callable[[Any], str]] = {
    "bigtwo": _bigtwo, "pickred": _pickred, "sevens": _sevens, "colorcard": _colorcard, "mahjong": _mahjong, "bridge": _bridge,
    "minesweeper": _minesweeper, "gomoku": _gomoku, "xiangqi": _xiangqi, "checkers": _checkers, "deduction": _deduction, "dicepoker": _dicepoker,
}


def said(window: Any) -> str:
    """這一局（輸了）值得說的一件事；沒有就是空字串。"""
    say = _SAY.get(getattr(window, "game_id", ""))
    if say is None:
        return ""
    try:
        return say(window)
    except Exception:  # noqa: BLE001 — 說不出來不能影響結果卡
        logging.debug("[小遊戲] 這一局的好事算不出來", exc_info=True)
        return ""
