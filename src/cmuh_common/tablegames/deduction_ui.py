# -*- coding: utf-8 -*-
"""推理晚宴視窗(使用者 2026-12-08)。左邊組推測、中間紀錄、右邊推理筆記。

推理筆記:✓ = 確定在那個人手上、✕ = 確定不在;這兩種由你知道的事自動填。
其他格子點一下可以自己做記號(? → 自己打的 ✕ → 清掉)。
"""
from __future__ import annotations

import random
from typing import Any, Optional

from .. import cardart, game_art
from ..game_window import FONT, ScaledGameWindow
from . import deduction as dd
from . import deduction_art

AI_DELAY_MS = 900
_INK, _QUIET = "#3e2f22", "#8a7a63"
MARK_CYCLE = {"": "?", "?": "✕", "✕": ""}


class DeductionWindow(ScaledGameWindow):
    FX_TITLES = {"win": "真相大白！", "loss": "被搶先猜中", "draw": "懸案未解"}
    BG = "#4a2f1c"
    FELT = "wood"
    SAVE_FIELDS = ("game", "pick", "asked", "asking")
    SAVE_TYPES = (dd.Game, dd.Knowledge)
    SAVE_NEW = ("asking",)

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="推理晚宴：誰偷吃了生日蛋糕？", game_id="deduction", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("推理晚宴規則", dd.RULES))
        self.button("提示", self.hint)
        self.button("新局", self.new_game)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.new_game()

    def new_game(self) -> None:
        self.cancel()
        self.game = dd.Game(random.Random(self.rng.randrange(1 << 30)))
        self.pick = [dd.SUSPECTS[0], dd.TOOLS[0], dd.ROOMS[0]]
        self.asked = False                     # 這一回合已經推測過(之後只能指認或結束)
        self.asking: tuple = ()                # 牌友問了、等你選一張給他看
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
        if self.asking:
            self.say(f"{dd.NAMES[g.turn]}問：{'、'.join(self.asking)}。你有不只一張，選一張只給他看。")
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
        g.know[g.turn].propagate()
        if g.know[g.turn].solved() is None:
            trio = g.ai_asks(g.turn)
            if g.yours_to_show(g.turn, trio):             # 輪到你給牌、有得選：等你決定
                self.asking = trio
                self.render()
                self._next()
                return
            g.ai_move(g.turn, trio)
        else:
            g.ai_move(g.turn)
        self.render()
        self._next()

    def show_card(self, card: str) -> None:
        g, trio, self.asking = self.game, self.asking, ()
        if trio and not g.over and g.turn != 0:
            self.touch()
            g.ai_move(g.turn, trio, card)
        self.render()
        self._next()

    def choose(self, k: int, card: str) -> None:
        self.pick[k] = card
        self.render()

    def hint(self) -> None:
        """幫你選好三張，說明為什麼；要不要問還是你決定。"""
        g = self.game
        if g.over or g.turn != 0:
            return
        trio, why, sure = g.advise()
        if self.asked and not sure:
            self.say("這一回合問過了，線索還不夠指認：按「換下一家」。")
            return
        self.pick = list(trio)
        self.render()
        self.say(why)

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
    def _text(self, x: float, y: float, text: str, size: float, colour: str = _INK, *, bold: bool = False, anchor: Any = "w", width: float = 0) -> None:
        self.cv.create_text(x, y, text=text, fill=colour, anchor=anchor, width=width * self.s, font=(FONT, self.fs(size), "bold" if bold else "normal"))

    def _icon(self, x: float, y: float, size: float, card: str, faded: bool = False) -> None:
        px = cardart.px(self, size)
        cardart.draw_image(self, x, y, deduction_art.icon(card, px, faded), px)

    def render_scene(self) -> None:
        self.game.know[0].propagate()                       # 左邊的「還有幾種」和右邊的筆記用同一份
        self._choices()
        self._log()
        self._notebook()

    def _choices(self) -> None:
        cv, g = self.cv, self.game
        game_art.draw_panel(self, 14, 12, 488, 406)
        if self.asking:
            self._pick_card()
            return
        yours = not g.over and g.turn == 0
        for k, (cat, title) in enumerate(zip(dd.CATEGORIES, ("誰", "用什麼", "在哪裡"), strict=True)):
            x = 28 + k * 156
            self._text(x + 4, 34, title, 13, bold=True)
            done = g.know[0].settled(cat)
            self._text(x + 146, 35, "知道了" if done else f"還有 {len(g.know[0].possible(cat))} 種可能", 9.5, "#2f7d4f" if done else _QUIET, anchor="e")
            for j, card in enumerate(cat):
                y, on, mine = 54 + j * 31, self.pick[k] == card, card in g.hands[0]
                cv.create_rectangle(x, y, x + 148, y + 27, fill="#8c3f35" if on else "#fffaf0", outline="#8c3f35" if on else "#d8c7a1")
                self._icon(x + 5, y + 2, 23, card, mine and not on)
                self._text(x + 33, y + 14, card, 12 if len(card) < 5 else 10.5, "#ffffff" if on else _QUIET if mine else _INK, bold=on)
                if mine:
                    self._text(x + 143, y + 14, "手牌", 9, "#f0cfc6" if on else _QUIET, anchor="e")
                self.hit(x, y, x + 148, y + 27, lambda k=k, card=card: self.choose(k, card))
        who, tool, room = self.pick
        game_art.draw_panel(self, 28, 248, 304, 82, "#fffaf0", "#f6ead0", "#d8c7a1")          # 現在猜的這一幕
        for k, card in enumerate((who, tool, room)):
            self._icon(56 + k * 96, 257, 60, card)
        self._text(32, 352, f"{who}在{room}用{tool}", 14.5, bold=True, width=270)
        can_ask = yours and not self.asked
        self._text(32, 390, "選好就問別人有沒有這三張牌" if can_ask else "看完線索了，換下一家或指認" if yours else "等別人推理", 11, _QUIET)
        game_art.button(self, 300, 350, 92, 48, "推測" if not self.asked else "換下一家", 12.5, yours)
        game_art.button(self, 402, 350, 86, 48, "指認", 12.5, yours)
        if yours:
            self.hit(300, 350, 392, 398, self.suggest)
            self.hit(402, 350, 488, 398, self.accuse)

    def _pick_card(self) -> None:
        """牌友問的三張裡，你選哪一張給他看。給過他的先標出來：再給同一張，他就沒有學到新的。"""
        g, who = self.game, self.game.turn
        self._text(32, 40, f"{dd.NAMES[who]}問你", 15, bold=True)
        self._text(32, 72, f"{self.asking[0]}用{self.asking[1]}在{self.asking[2]}？", 13)
        self._text(32, 100, "選一張只給他看，其他人只知道你給了牌。", 11, _QUIET)
        have = g.yours_to_show(who, self.asking)
        for k, card in enumerate(have):
            x, seen = 32 + k * 152, bool(g.know[who].has[card][0])
            game_art.draw_panel(self, x, 128, 140, 190, "#fffaf0", "#f6ead0", "#d8c7a1")
            self._icon(x + 30, 146, 80, card)
            self._text(x + 70, 246, card, 13, bold=True, anchor="center")
            self._text(x + 70, 270, "給他看過了" if seen else "他還沒看過", 10.5, "#2f7d4f" if seen else _QUIET, anchor="center")
            game_art.button(self, x + 16, 284, 108, 28, "給這張", 11.5, True)
            self.hit(x, 128, x + 140, 318, lambda card=card: self.show_card(card))

    def _log(self) -> None:
        game_art.draw_panel(self, 14, 436, 488, 192)
        self._text(32, 456, "紀錄", 13, bold=True)
        lines = self.game.log[-5:]
        if not lines:
            self._text(32, 486, "還沒有人推測。", 12, _QUIET)
        for k, line in enumerate(lines):
            self._text(32, 484 + k * 29, line, 11, _INK if k == len(lines) - 1 else _QUIET, bold=k == len(lines) - 1, width=458)

    def _notebook(self) -> None:
        cv, g = self.cv, self.game
        x0, x1, y0, rh, cell = 520, 946, 12, 26.3, 62
        game_art.draw_panel(self, x0, y0, x1 - x0, 616)
        self._text(x0 + 18, y0 + 24, "推理筆記", 13, bold=True)
        first = x1 - 14 - cell * dd.PLAYERS
        for p in range(dd.PLAYERS):
            self._text(first + (p + .5) * cell, y0 + 24, "出局" if g.out[p] else dd.NAMES[p], 11.5, _QUIET if g.out[p] else _INK, bold=True, anchor="center")
        known = g.know[0]
        possible = {c for cat in dd.CATEGORIES for c in known.possible(cat)}
        y = y0 + 40.0
        for card in dd.ALL_CARDS:
            if card in (dd.TOOLS[0], dd.ROOMS[0]):
                y += 7
            left = card in possible
            self._icon(x0 + 16, y + 1.5, 23, card, not left)
            self._text(x0 + 46, y + rh / 2, card, 12, _INK if left else "#b3a488", bold=left)
            for p in range(dd.PLAYERS):
                x, has = first + p * cell, known.has[card][p]
                mark = "✓" if has else "✕" if has is False else g.notes.get((card, p), "")
                fill = "#d9ecd6" if has else "#f3e9d2" if has is False else "#fffaf0"
                cv.create_rectangle(x + 2, y + 1.5, x + cell - 2, y + rh - 1.5, fill=fill, outline="#dccdaa")
                self._text(x + cell / 2, y + rh / 2, mark, 12, "#2f7d4f" if has else "#b8a98c" if has is False else "#b3541e", bold=True, anchor="center")
                self.hit(x, y, x + cell, y + rh, lambda card=card, p=p: self.note(card, p))
            y += rh
