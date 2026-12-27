"""大老二「三局一場」的畫面：比分、加碼、收手、牌友說的話、一局結束的比分表。

`win` 是牌桌視窗（`cards.ui.CardTableWindow`）；規則和計分在 `match.py`。
"""
from __future__ import annotations

from typing import Any

from .. import game_art, game_feats, game_records, game_table
from . import players
from .match import HANDS, Match

NAMES = ("你", *(friend.name for friend in players.FRIENDS))
_TALK = .4                                  # 出大牌時有幾成會說話
_GOLD, _INK, _SOFT = "#e9bc62", "#3b2f25", "#8a7460"
_UP, _DOWN = "#2f6b4f", "#a13a2c"


class Rounds:
    def __init__(self, win: Any) -> None:
        self._win = win
        self.said: dict[int, str] = {}              # 牌友剛說的話，下次輪到牠就收掉
        self._told: tuple[Any, int] = (None, 0)     # 這一局的結果說過了

    @property
    def match(self) -> Match:
        return self._win.match

    def deal(self) -> None:
        self.said = {}

    # ── 電腦 ──
    def think(self, p: int) -> bool:
        """出牌之前：加碼或收手。做了就回 True，下一步才出牌。"""
        win, game = self._win, self._win.game
        self.said.pop(p, None)
        what = players.stakes(self.match, game, p)
        if what == "raise":
            self.match.raise_stakes(game, p)
        elif what == "fold":
            self.match.fold(game, p)
        else:
            return False
        self.said[p] = players.line(p, what)
        win._pace = 2.6
        return True

    def moved(self, p: int) -> None:
        """`p` 出完一手（或過）了。"""
        game = self._win.game
        self.match.acted(p)
        cards = game.log[-1][1]
        if p == 0 or not cards:
            return
        if len(game.hands[p]) == 1:
            self.said[p] = players.line(p, "last")
        elif (len(cards) == 5 or cards[-1].rank == 2) and self._win.rng.random() < _TALK:
            self.said[p] = players.line(p, "big")

    # ── 你 ──
    def raise_stakes(self) -> None:
        if self.match.raise_stakes(self._win.game, 0):
            self._win.touch()
            self._win.prompt = f"這一局變成 ×{self.match.times}。接著出牌。"
            self._win.render()

    def fold(self) -> None:
        if self.match.fold(self._win.game, 0):
            self._win.touch()
            self._win.selected = set()
            self._win._done()

    def asking(self) -> str:
        """輪到你、而且還可以收手時的說明。"""
        game, match = self._win.game, self.match
        if not match.can_fold(game, 0):
            return ""
        return f"{NAMES[match.by[-1]]}加碼了，這一局 ×{match.times}。想繼續就照常出牌，不想就按「收手」。"

    def advice(self) -> str:
        """提示：先看要不要收手；要加碼的話，附在出牌的建議後面。"""
        return players.stakes(self.match, self._win.game, 0)

    # ── 一局、一場結束 ──
    def settle(self) -> None:
        """畫之前先記分。"""
        game = self._win.game
        if game.over and not self.match.changes:
            self.match.settle(game)
            if game.winner:
                self.said = {game.winner: players.line(game.winner, "win")}

    def finish(self) -> None:
        win, match = self._win, self.match
        mine = match.changes[0]
        win._say(f"第 {match.number} 局，{'你先出完' if mine > 0 else NAMES[win.game.winner] + '先出完'}，你 {mine:+d} 分。"
                 + ("按 Enter 再來一場。" if match.over else f"　按「第 {match.number + 1} 局」或 Enter 接著打。"))
        if self._told == (win.game, match.number):
            return
        self._told = win.game, match.number
        feats = game_feats.settle(win, "win" if win.game.winner == 0 else "loss")
        if not match.over:
            if feats:
                win._say("　".join(feats))
            return
        result, streak = match.result(), 0
        if game_records.record(win.records_path, win.game_id, result):
            streak = game_records.streak(win.records_path, win.game_id)
        game_records.meet(win.records_path, {NAMES[p]: (match.score[0], match.score[p]) for p in (1, 2, 3)})
        win.render()                                                       # 比分表換成記完這一場的對戰紀錄
        first, second = match.places()[:2]
        best, gap = NAMES[first], match.score[first] - match.score[second if first == 0 else 0]
        win.fx.show(result, title={"win": "這一場是你的！", "loss": f"{best}拿下這一場", "draw": "這一場平手"}[result],
                    detail=f"領先{NAMES[second]} {gap} 分" if result == "win" else f"只差 {gap} 分" if result == "loss" and gap <= 10 else "",
                    badges=([f"連勝 ×{streak}"] if result == "win" and streak >= 2 else []) + feats, delay_ms=1300)

    def next(self) -> None:
        """打下一局；打完三局就開新的一場。"""
        win = self._win
        if self.match.over:
            win.new_game()
            return
        self.match.next_hand()
        win.deal()
        win.touch()

    # ── 畫 ──
    def count(self, p: int) -> str:
        return f"{self.match.score[p]:+d}" if self.match.score[p] else "0"

    def note(self, p: int, left: int) -> tuple[str, str]:
        """名牌的第二行和字的顏色。"""
        if p in self.said:
            return self.said[p], "#ffe2a4"
        if p in self.match.paid:
            return f"收手，付 {self.match.paid[p]} 分", "#9fb3a5"
        if self._win.game.over and not left:
            return "出完了", ""
        return f"剩 {left} 張", game_table.LOW if left <= 3 else ""

    def draw(self, wide: float, tall: float, font: str) -> None:
        win, match, game = self._win, self.match, self._win.game
        cv = win.cv
        cv.create_text(30, 38, text=f"第 {match.number} 局", anchor="w", fill="#fbf5e6", font=(font, win.fs(12), "bold"))
        cv.create_text(30, 60, text=f"一場 {HANDS} 局", anchor="w", fill="#c6d6c9", font=(font, win.fs(9)))
        if game.over:
            self._table(wide, tall, font)
            return
        if match.times > 1:
            cv.create_text(wide / 2 + 212, 240, text=f"×{match.times}", fill=_GOLD, font=(font, win.fs(24), "bold"))
            cv.create_text(wide / 2 + 212, 270, text="這一局的分數", fill="#c6d6c9", font=(font, win.fs(9)))
        y = tall - 212
        if match.can_fold(game, 0):
            game_table.button(win, wide - 172, y, 144, 44, f"收手，付 {match.price(game, 0)} 分", self.fold, tone=game_table.WOOD, size=11)
        elif match.can_raise(game, 0):
            game_table.button(win, wide - 172, y, 144, 44, "加碼 ×2", self.raise_stakes, tone=game_table.GOLD, on=True, size=11.5)

    def _table(self, wide: float, tall: float, font: str) -> None:
        """一局結束的比分表：誰剩幾張、這局幾分、現在總分。"""
        win, match, game = self._win, self.match, self._win.game
        cv, w, h = win.cv, 460, 246 if match.over else 300                 # 打完三局：按鈕在勝負卡上
        x, y = wide / 2 - w / 2, 136
        game_art.draw_panel(win, x, y, w, h)
        title = "三局打完" if match.over else f"第 {match.number} 局"
        cv.create_text(x + 26, y + 30, text=title, anchor="w", fill=_INK, font=(font, win.fs(13), "bold"))
        if match.times > 1:
            cv.create_text(x + 26 + 118, y + 31, text=f"分數 ×{match.times}", anchor="w", fill=_SOFT, font=(font, win.fs(9.5)))
        for text, at in (("這局", 336), ("總分", 432)):
            cv.create_text(x + at, y + 31, text=text, anchor="e", fill=_SOFT, font=(font, win.fs(9.5)))
        met = game_records.met(win.records_path) if match.over else {}
        for row, p in enumerate(match.places()):
            middle = y + 72 + row * 42
            if row:
                cv.create_line(x + 24, middle - 21, x + w - 24, middle - 21, fill="#e2d3b0")
            game_table.portrait(win, x + 24, middle - 16, p, 32)
            cv.create_text(x + 68, middle, text=NAMES[p], anchor="w", fill=_INK, font=(font, win.fs(11.5), "bold" if p == 0 else "normal"))
            left = len(game.hands[p])
            note = "出完" if p == game.winner and not left else "收手" if p in match.paid else f"剩 {left} 張"
            if p in range(1, 4) and NAMES[p] in met:
                wins, losses = met[NAMES[p]]
                note = f"對你 {losses} 勝 {wins} 負"
            cv.create_text(x + 134, middle, text=note, anchor="w", fill=_SOFT, font=(font, win.fs(9.5)))
            change = match.changes[p]
            cv.create_text(x + 336, middle, text=f"{change:+d}" if change else "0", anchor="e",
                           fill=_UP if change > 0 else _DOWN if change else _SOFT, font=(font, win.fs(11.5)))
            cv.create_text(x + 432, middle, text=self.count(p), anchor="e", fill=_INK, font=(font, win.fs(13), "bold"))
        if not match.over:
            game_table.button(win, x + w / 2 - 82, y + h - 58, 164, 40, f"第 {match.number + 1} 局", self.next, tone=game_table.GOLD, on=True, size=12.5)
