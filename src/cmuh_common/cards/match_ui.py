"""大老二「三局一場」的畫面：比分、加碼、收手、現在出完能拿幾分、一局結束的比分表；還有牌友說的話和一句回顧（單局也有）。

`win` 是牌桌視窗（`cards.ui.CardTableWindow`）；規則和計分在 `match.py`，話在 `talk.py`，回顧在 `turning.py`。
"""
from __future__ import annotations

from typing import Any, Optional

from .. import game_feats, game_records, game_table
from . import players, turning
from .match import HANDS, Match, points
from .talk import Talk

NAMES = ("你", *(friend.name for friend in players.FRIENDS))
_BUBBLES = {1: (858, 156, True, False), 2: (330, 86, False, False), 3: (102, 156, False, False)}         # 紙條靠在誰的名牌下面
_GOLD = "#e9bc62"
_CLOSE = 7                                  # 有人剩這麼多張以下，才寫「先出完可以拿幾分」


class Rounds:
    def __init__(self, win: Any) -> None:
        self._win = win
        self.talk = Talk(win)
        self._told: tuple[Any, int] = (None, 0)     # 這一局的結果說過了
        self._story: tuple[Any, str] = (None, "")   # 這一局的回顧

    @property
    def match(self) -> Match:
        """三局一場的比分；單局時是 None，呼叫的人先看過。"""
        return self._win.match                                              # type: ignore[no-any-return]

    def deal(self) -> None:
        self.talk.clear()
        match: Optional[Match] = self._win.match
        if match is not None and match.number == HANDS:                     # 最後一局：領先或墊底的牌友說一句
            places = match.places()
            for p, what in ((places[0], "ahead"), (places[-1], "behind")):
                if p and match.score[p] != match.score[places[1 if what == "ahead" else -2]]:
                    self._say(p, what)
                    break

    def _say(self, p: int, what: str, chance: float = 1.0) -> bool:
        return self.talk.say(p, NAMES[p], what, chance)

    @property
    def learning(self) -> bool:
        """第一次玩的第一局：先不提加碼，第二局再說。"""
        return self._win.coach.on and self.match.number == 1                # type: ignore[no-any-return]

    # ── 電腦 ──
    def think(self, p: int) -> bool:
        """出牌之前：加碼或收手。做了就回 True，下一步才出牌。"""
        win, game = self._win, self._win.game
        what = players.stakes(self.match, game, p)
        if what == "raise":
            self.match.raise_stakes(game, p)
        elif what == "fold":
            self.match.fold(game, p)
        else:
            return False
        self._say(p, what)
        win._pace = 2.6
        return True

    def moved(self, p: int) -> None:
        """`p` 出完一手（或過）了。"""
        game = self._win.game
        if self._win.match is not None:
            self.match.acted(p)
        self.talk.passed()
        cards = game.log[-1][1]
        if not cards or game.over:
            return
        before, tried = self._topped(game)
        big = len(cards) == 5 or cards[-1].rank == 2
        if p == 0:
            if before and tried and (len(tried) == 5 or tried[-1].rank <= 2):               # 你壓過他的大牌
                self._say(before, "beaten", .5)
        elif len(game.hands[p]) == 1:
            self._say(p, "last")
        elif before == 0 and tried and 0 not in game.out and len(game.hands[0]) <= 2:       # 擋下快出完的你
            self._say(p, "block", .8)
        elif big:
            self._say(p, "big", .3)

    @staticmethod
    def _topped(game: Any) -> tuple[Optional[int], Optional[list]]:
        """剛出的這一手壓過誰的哪一手；自由出牌時是 (None, None)。"""
        who = game.log[-1][0]
        for p, cards in reversed(game.log[:-1]):
            if p == who and cards:
                break
            if cards:
                return p, cards
        return None, None

    def careful(self) -> str:
        """輪到你、有人只剩一張：說明列提醒一句。"""
        game = self._win.game
        near = [p for p in (1, 2, 3) if len(game.hands[p]) == 1 and p not in game.out]
        if not near or game.over or game.last is not None and len(game.last[0]) > 1:
            return ""
        name = "、".join(NAMES[p] for p in near)
        if game.last is None:
            return f"{name}剩一張：你自由出牌，出對子或五張就接不了。"
        return f"{name}剩一張：出大一點才擋得住，或按「過」。"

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
        what = players.stakes(self.match, self._win.game, 0)
        return "" if what == "raise" and self.learning else what

    # ── 一局、一場結束 ──
    def settle(self) -> None:
        """畫之前先記分。"""
        game = self._win.game
        if not game.over or self._story[0] is game:
            return
        self._story = game, turning.look_back(game, NAMES)
        if self._win.match is not None:
            self.match.settle(game)
        if game.winner:
            self._say(game.winner, "win")
        else:                                                               # 你贏了：剩最少的那一位認輸
            left = [p for p in (1, 2, 3) if p not in game.out]
            if left:
                self._say(min(left, key=lambda p: len(game.hands[p])), "lost")

    def story(self) -> str:
        """這一局的一句回顧。"""
        return self._story[1] if self._story[0] is self._win.game else ""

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
        if p in self.match.paid:
            return f"收手，付 {self.match.paid[p]} 分", "#9fb3a5"
        if self._win.game.over and not left:
            return "出完了", ""
        return f"剩 {left} 張", game_table.LOW if left <= 3 else ""

    def draw(self, wide: float, tall: float, font: str) -> None:
        if self._win.match is not None:
            self._draw_match(wide, tall, font)
        self.talk.draw(_BUBBLES, stay=self._win.game.over)

    def worth(self) -> tuple[int, str]:
        """現在先出完可以拿幾分，最後一局再加一句夠不夠：給你看的，隨著大家出牌變少。"""
        match, game = self.match, self._win.game
        lost = [match.paid.get(p, points(len(game.hands[p])) * match.times) for p in range(1, 4)]
        gain, best = sum(lost), max(match.score[1:])
        if match.number < HANDS:
            return gain, ""
        after = match.score[0] + gain - max(match.score[p] - lost[p - 1] for p in range(1, 4))
        return gain, ("守住第一" if match.score[0] > best else "就反超第一") if after > 0 else f"還差第一名 {-after} 分" if after < 0 else "就追平第一"

    def _draw_match(self, wide: float, tall: float, font: str) -> None:
        win, match, game = self._win, self.match, self._win.game
        cv = win.cv
        cv.create_text(30, 38, text=f"第 {match.number} 局", anchor="w", fill="#fbf5e6", font=(font, win.fs(12), "bold"))
        cv.create_text(30, 60, text=self._standing(), anchor="w", fill="#c6d6c9", font=(font, win.fs(9)))
        if game.over:
            self._table(wide / 2)
            return
        if match.times > 1:
            cv.create_text(wide / 2 + 232, 218, text=f"×{match.times}", fill=_GOLD, font=(font, win.fs(24), "bold"))
        if 0 not in game.out and min(map(len, game.hands)) <= _CLOSE and not self.learning:
            gain, enough = self.worth()
            cv.create_text(wide / 2 + 232, 252, text=f"你先出完：+{gain} 分", fill="#fbf5e6", font=(font, win.fs(11), "bold"))
            if enough:
                cv.create_text(wide / 2 + 232, 274, text=enough, fill="#c6d6c9", font=(font, win.fs(9)))
        y = tall - 212
        if match.can_fold(game, 0):
            game_table.button(win, wide - 172, y, 144, 44, f"收手，付 {match.price(game, 0)} 分", self.fold, tone=game_table.WOOD, size=11)
        elif match.can_raise(game, 0) and not self.learning:
            game_table.button(win, wide - 172, y, 144, 44, "加碼 ×2", self.raise_stakes, tone=game_table.GOLD, on=True, size=11.5)

    def _standing(self) -> str:
        """左上角第二行：第一局寫一場幾局，之後寫你領先或落後多少。"""
        match = self.match
        if match.number == 1 or self._win.game.over:
            return f"一場 {HANDS} 局"
        first, second = match.places()[:2]
        gap = match.score[first] - match.score[second if first == 0 else 0]
        told = "目前平手" if not gap else f"領先{NAMES[second]} {gap} 分" if first == 0 else f"落後{NAMES[first]} {gap} 分"
        return ("最後一局，加倍　" if match.number == HANDS else "") + told

    def _table(self, middle: float) -> None:
        """一局結束的比分表：誰剩幾張、這局幾分、現在總分。"""
        win, match, game = self._win, self.match, self._win.game
        met = game_records.met(win.records_path) if match.over else {}
        rows = []
        for p in match.places():
            left = len(game.hands[p])
            note = "出完" if p == game.winner and not left else "收手" if p in match.paid else f"剩 {left} 張"
            if p in range(1, 4) and NAMES[p] in met:
                wins, losses = met[NAMES[p]]
                note = f"對你 {losses} 勝 {wins} 負"
            rows.append(game_table.Standing(p, NAMES[p], note, match.changes[p], match.score[p]))
        story = game_table.wrap(win, self.story(), 9.5, 410) if match.over and self.story() else ""                          # 打完三局：回顧寫在表裡，才不會被勝負卡蓋住
        more = 15 * story.count("\n")
        bottom = game_table.standings(win, middle, 136, "三局打完" if match.over else f"第 {match.number} 局", rows,          # 打完三局：按鈕在勝負卡上
                                      side=f"分數 ×{match.times}" if match.times > 1 else "", foot=more if match.over else 54)
        if story:
            win.cv.create_text(middle, bottom - 17 - more / 2, text=story, justify="center", fill="#8a7460", font=(game_table.FONT, win.fs(9.5)))
        if not match.over:
            game_table.button(win, middle - 82, bottom - 58, 164, 40, f"第 {match.number + 1} 局", self.next, tone=game_table.GOLD, on=True, size=12.5)
        if self.story() and not match.over:
            win.cv.create_text(middle, bottom + 18, text=game_table.wrap(win, self.story(), 10.5, 600), anchor="n", justify="center", fill="#dfeae2",
                               font=(game_table.FONT, win.fs(10.5)))
