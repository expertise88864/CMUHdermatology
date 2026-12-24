# -*- coding: utf-8 -*-
"""骰子撲克視窗(使用者 2026-12-08)。左邊擲骰,右邊計分表(你 vs 電腦)。"""
from __future__ import annotations

import random
from typing import Optional

from ..game_window import FONT, ScaledGameWindow
from . import dicepoker as dp

PIPS = {1: [(.5, .5)], 2: [(.25, .25), (.75, .75)], 3: [(.25, .25), (.5, .5), (.75, .75)],
        4: [(.25, .25), (.75, .25), (.25, .75), (.75, .75)],
        5: [(.25, .25), (.75, .25), (.5, .5), (.25, .75), (.75, .75)],
        6: [(.25, .22), (.75, .22), (.25, .5), (.75, .5), (.25, .78), (.75, .78)]}


class DicePokerWindow(ScaledGameWindow):
    BG = "#2f3e46"
    SAVE_TYPES = (dp.Game, dp.Player, dp.Sheet)

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="骰子撲克", game_id="dicepoker", records_path=records_path)
        self.rng = rng or random.Random()
        self.button("規則", lambda: self.show_text("骰子撲克規則", dp.RULES))
        self.button("新局", self.new_game)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<space>", lambda _e: self.roll())
        self.game = dp.Game(random.Random(self.rng.randrange(1 << 30)))
        self.render()
        self._status()

    def new_game(self) -> None:
        self.game = dp.Game(random.Random(self.rng.randrange(1 << 30)))
        self.recorded = False
        self.render()
        self._status()

    def resumed(self) -> None:
        self.recorded = False
        self.render()
        self._status()

    def progress_note(self) -> str:
        me, cpu = self.game.me.sheet, self.game.cpu.sheet
        return f"第 {min(13, len(me.filled) + 1)} 回合，{me.total()}：{cpu.total()}"

    def _status(self) -> None:
        g = self.game
        me = g.me
        if g.over:
            res = g.result()
            self.record(res)
            a, b = me.sheet.total(), g.cpu.sheet.total()
            self.say({"win": "你贏了！", "loss": "電腦贏了，", "draw": "平手！"}[res] + f"　{a} : {b}（F2 新局）")
        elif me.rolls == 0:
            self.say(f"第 {len(me.sheet.filled) + 1} 回合：按「擲骰」（空白鍵）。")
        elif me.rolls < 3:
            self.say(f"擲了 {me.rolls} 次：點骰子留著，再擲；或在右邊選一格填分。")
        else:
            self.say("擲完 3 次了：在右邊選一格填分。")

    def roll(self) -> None:
        if self.game.over or not self.game.me.roll():
            return
        self.touch()
        self.render()
        self._status()

    def toggle(self, i: int) -> None:
        if self.game.me.toggle(i):
            self.render()

    def fill(self, cat: str) -> None:
        g = self.game
        if g.over or not g.me.fill(cat):
            return
        g.after_my_fill()
        self.render()
        self._status()

    # ── 畫面 ──
    def _die(self, x: float, y: float, face: int, held: bool, cb=None) -> None:
        cv, size = self.cv, 78
        cv.create_rectangle(x, y, x + size, y + size, fill="#fffdf6", outline="#ffd54f" if held else "#90a4ae",
                            width=6 if held else 2)
        for px, py in PIPS[face]:
            r = 7
            cv.create_oval(x + px * size - r, y + py * size - r, x + px * size + r, y + py * size + r,
                           fill="#c62828" if face == 1 else "#263238", outline="")
        if held:
            cv.create_text(x + size / 2, y + size + 16, text="留著", fill="#ffd54f", font=(FONT, self.fs(10), "bold"))
        if cb is not None:
            self.hit(x, y, x + size, y + size, cb)

    def render_scene(self) -> None:
        g, cv = self.game, self.cv
        me = g.me
        cv.create_text(250, 40, text="你的骰子", fill="#ffffff", font=(FONT, self.fs(14), "bold"))
        for i in range(5):
            self._die(30 + i * 92, 90, me.dice[i], me.held[i] and me.rolls > 0,
                      cb=(lambda i=i: self.toggle(i)) if me.rolls else None)
        bx, by = 160, 230
        ok = me.rolls < 3 and not g.over
        cv.create_rectangle(bx, by, bx + 180, by + 54, fill="#43a047" if ok else "#607d8b", outline="#ffffff", width=2)
        cv.create_text(bx + 90, by + 27, text=f"擲骰（剩 {3 - me.rolls} 次）", fill="#ffffff",
                       font=(FONT, self.fs(13), "bold"))
        if ok:
            self.hit(bx, by, bx + 180, by + 54, self.roll)
        if g.cpu_log:
            cat, dice, pts = g.cpu_log[-1]
            cv.create_text(250, 340, text="電腦上一回合", fill="#cfd8dc", font=(FONT, self.fs(11)))
            for i, d in enumerate(dice):
                x, y, s = 95 + i * 64, 370, 50
                cv.create_rectangle(x, y, x + s, y + s, fill="#eceff1", outline="#90a4ae")
                cv.create_text(x + s / 2, y + s / 2, text=str(d), fill="#263238", font=(FONT, self.fs(14), "bold"))
            cv.create_text(250, 450, text=f"填了 {dp.CAT_NAME[cat]}：{pts} 分", fill="#ffe082",
                           font=(FONT, self.fs(11), "bold"))
        # 計分表
        x0, y0, rh = 520, 24, 34
        cv.create_text(x0 + 70, y0, text="項目", fill="#ffffff", font=(FONT, self.fs(11), "bold"))
        cv.create_text(x0 + 220, y0, text="你", fill="#ffffff", font=(FONT, self.fs(11), "bold"))
        cv.create_text(x0 + 330, y0, text="電腦", fill="#ffffff", font=(FONT, self.fs(11), "bold"))
        rows = list(dp.UPPER) + ["bonus"] + list(dp.LOWER) + ["total"]
        for k, cat in enumerate(rows):
            y = y0 + 22 + k * rh
            cv.create_rectangle(x0, y, x0 + 400, y + rh - 4, fill="#37474f" if k % 2 else "#3e5059", outline="")
            name = {"bonus": "上半部獎勵（≥63）", "total": "總分"}.get(cat, dp.CAT_NAME.get(cat, cat))
            cv.create_text(x0 + 12, y + rh / 2 - 2, text=name, anchor="w", fill="#ffffff", font=(FONT, self.fs(11)))
            for col, pl in ((220, me), (330, g.cpu)):
                sh = pl.sheet
                if cat == "bonus":
                    txt, fg = f"{sh.bonus()}（{sh.upper()}）", "#cfd8dc"
                elif cat == "total":
                    txt, fg = str(sh.total()), "#ffe082"
                elif cat in sh.filled:
                    txt, fg = str(sh.filled[cat]), "#ffffff"
                elif pl is me and me.rolls:
                    txt, fg = f"[{dp.score(cat, me.dice)}]", "#a5d6a7"
                else:
                    txt, fg = "", "#ffffff"
                cv.create_text(x0 + col, y + rh / 2 - 2, text=txt, fill=fg, font=(FONT, self.fs(11), "bold"))
            if cat in dp.CATS and cat not in me.sheet.filled and me.rolls and not g.over:
                self.hit(x0, y, x0 + 270, y + rh - 4, lambda cat=cat: self.fill(cat))
        cv.create_text(x0 + 200, y0 + 22 + len(rows) * rh + 6, text="綠色 [數字] = 現在填這格會得幾分，點一下填入",
                       fill="#a5d6a7", font=(FONT, self.fs(9)))
