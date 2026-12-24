# -*- coding: utf-8 -*-
"""推理晚宴視窗(使用者 2026-12-08)。左邊組推測、中間紀錄、右邊推理筆記。

推理筆記:✓ = 確定在那個人手上、✕ = 確定不在;這兩種由你知道的事自動填。
其他格子點一下可以自己做記號(? → 自己打的 ✕ → 清掉)。
"""
from __future__ import annotations

import random
from typing import Optional

from ..game_window import FONT, ScaledGameWindow
from . import deduction as dd

AI_DELAY_MS = 900
MARK_CYCLE = {"": "?", "?": "✕", "✕": ""}


class DeductionWindow(ScaledGameWindow):
    FX_TITLES = {"win": "真相大白！", "loss": "被搶先猜中", "draw": "懸案未解"}
    BG = "#2b2233"
    SAVE_FIELDS = ("game", "pick", "asked")
    SAVE_TYPES = (dd.Game, dd.Knowledge)

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="推理晚宴：誰偷吃了生日蛋糕？", game_id="deduction", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("推理晚宴規則", dd.RULES))
        self.button("新局", self.new_game)
        self.button("指認", self.accuse)
        self.button("推測", self.suggest)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.new_game()

    def new_game(self) -> None:
        self.cancel()
        self.game = dd.Game(random.Random(self.rng.randrange(1 << 30)))
        self.pick = [dd.SUSPECTS[0], dd.TOOLS[0], dd.ROOMS[0]]
        self.asked = False                     # 這一回合已經推測過(之後只能指認或結束)
        self.recorded = False
        self.render()
        self._next()

    def resumed(self) -> None:
        self.recorded = False
        self.render()
        self._next()

    def progress_note(self) -> str:
        return f"已經有 {len(self.game.log)} 條紀錄"

    # ── 流程 ──
    def _next(self) -> None:
        g = self.game
        if g.over:
            res = g.result()
            self.record(res)
            ans = "、".join(g.answer)
            self.say(("你答對了！" if res == "win" else f"{dd.NAMES[g.winner]}先猜中了。" if g.winner is not None
                      else "大家都猜錯了。") + f"　答案：{ans}（F2 新局）")
            self.render()
            return
        if g.turn != 0:
            self.say(f"{dd.NAMES[g.turn]}正在推理…")
            self.later(AI_DELAY_MS, self._ai)
            return
        self.say("輪到你：選好誰、用什麼、在哪裡，按「推測」；確定了就按「指認」。" if not self.asked
                 else "看完線索了：確定的話按「指認」，不然按「推測」換下一家。")

    def _ai(self) -> None:
        g = self.game
        if g.over or g.turn == 0:
            return
        g.ai_move(g.turn)
        self.render()
        self._next()

    def choose(self, k: int, card: str) -> None:
        self.pick[k] = card
        self.render()

    def suggest(self) -> None:
        g = self.game
        if g.over or g.turn != 0:
            return
        self.touch()
        if self.asked:                          # 已經問過了:按推測 = 結束這一回合
            self.asked = False
            g.end_turn()
            self.render()
            self._next()
            return
        g.suggest(0, tuple(self.pick))
        self.asked = True
        self.render()
        self._next()

    def accuse(self) -> None:
        g = self.game
        if g.over or g.turn != 0:
            return
        from tkinter import messagebox
        trio = "、".join(self.pick)
        if not messagebox.askyesno("指認", f"確定是「{trio}」嗎？猜錯就出局。", parent=self.win):
            return
        g.accuse(0, tuple(self.pick))
        if not g.over:
            self.asked = False
            g.end_turn()
        self.render()
        self._next()

    def note(self, card: str, p: int) -> None:
        g = self.game
        if g.know[0].has[card][p] is not None:  # 已經確定的格子不能改
            return
        g.notes[(card, p)] = MARK_CYCLE.get(g.notes.get((card, p), ""), "")
        self.render()

    # ── 畫面 ──
    def render_scene(self) -> None:
        cv, g = self.cv, self.game
        cv.create_text(20, 18, text="你的推測", anchor="w", fill="#ffe082", font=(FONT, self.fs(12), "bold"))
        for k, (cat, title) in enumerate(zip(dd.CATEGORIES, ("誰", "用什麼", "在哪裡"), strict=True)):
            x0 = 20 + k * 120
            cv.create_text(x0 + 50, 44, text=title, fill="#ffffff", font=(FONT, self.fs(10), "bold"))
            for j, card in enumerate(cat):
                y = 60 + j * 34
                on = self.pick[k] == card
                mine = card in g.hands[0]
                cv.create_rectangle(x0, y, x0 + 110, y + 28, fill="#ffb300" if on else ("#4a3f55" if mine else "#3a3045"),
                                    outline="#7e6c8c")
                cv.create_text(x0 + 55, y + 14, text=card + ("（我）" if mine else ""), fill="#2b2233" if on else "#ffffff",
                               font=(FONT, self.fs(9)))
                self.hit(x0, y, x0 + 110, y + 28, lambda k=k, card=card: self.choose(k, card))
        cv.create_text(20, 384, text="你的手牌：" + "、".join(g.hands[0]), anchor="nw", fill="#d1c4e9",
                       font=(FONT, self.fs(9)), width=360 * self.s)
        cv.create_text(20, 440, text="紀錄", anchor="w", fill="#ffe082", font=(FONT, self.fs(11), "bold"))
        for k, line in enumerate(g.log[-6:]):
            cv.create_text(20, 462 + k * 28, text=line, anchor="w", fill="#ffffff", font=(FONT, self.fs(9)),
                           width=560 * self.s)
        # 推理筆記
        x0, y0, rh = 600, 14, 26.5
        cv.create_text(x0 + 60, y0, text="推理筆記", fill="#ffe082", font=(FONT, self.fs(11), "bold"))
        for p in range(dd.PLAYERS):
            cv.create_text(x0 + 150 + p * 52, y0, text=dd.NAMES[p] + ("（出局）" if g.out[p] else ""),
                           fill="#ffffff", font=(FONT, self.fs(8)))
        kn = g.know[0]
        kn.propagate()
        possible = {c for cat in dd.CATEGORIES for c in kn.possible(cat)}
        for j, card in enumerate(dd.ALL_CARDS):
            y = y0 + 16 + j * rh
            sep = card in (dd.TOOLS[0], dd.ROOMS[0])
            if sep:
                cv.create_line(x0, y - 2, x0 + 350, y - 2, fill="#7e6c8c", width=2)
            cv.create_text(x0 + 4, y + rh / 2, text=card, anchor="w",
                           fill="#ffffff" if card in possible else "#7e6c8c", font=(FONT, self.fs(9)))
            for p in range(dd.PLAYERS):
                x = x0 + 128 + p * 52
                v = kn.has[card][p]
                txt = "✓" if v else ("✕" if v is False else g.notes.get((card, p), ""))
                col = "#a5d6a7" if v else ("#ef9a9a" if v is False else "#ffe082")
                cv.create_rectangle(x, y, x + 46, y + rh - 3, fill="#3a3045", outline="#4a3f55")
                cv.create_text(x + 23, y + rh / 2 - 1, text=txt, fill=col, font=(FONT, self.fs(10), "bold"))
                self.hit(x, y, x + 46, y + rh - 3, lambda card=card, p=p: self.note(card, p))
