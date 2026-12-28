# -*- coding: utf-8 -*-
"""骰子撲克視窗(使用者 2026-12-08)。左邊擲骰,右邊計分表(你 vs 小算,電腦玩)。"""
from __future__ import annotations

import random
from typing import Any, Optional

from .. import cardart, game_art, game_fx, game_options, game_table
from ..cards.coach import LINES, Coach
from ..game_window import FONT, ScaledGameWindow
from . import dicepoker as dp
from . import dicepoker_brain as brain

_INK, _QUIET = "#3e2f22", "#8a7a63"
_ROLL_FRAMES, _ROLL_MS = 7, 45
_CPU_FRAMES, _CPU_LOOK_MS = 4, 380                 # 小算擲一次：滾幾格、停下來給你看多久（三次加起來約 1.7 秒，點一下就跳過）
FRIEND, _FACE = "小算", 3                           # 對手和牠的臉（跟牌桌上是同一位）
ABOUT = {**{cat: f"所有 {k} 加起來" for k, cat in enumerate(dp.UPPER, 1)}, "three": "3 顆一樣，五顆加總", "four": "4 顆一樣，五顆加總", "full": "3 顆＋2 顆，25 分",
         "small": "4 顆連號，30 分", "large": "5 顆連號，40 分", "five": "5 顆一樣，50 分", "chance": "不限，五顆加總"}         # 計分表上每一格要什麼
LEVELS = {"easy": ("輕鬆", "哪個點數多就留哪個"), "hard": ("認真", "每種留法都算過平均")}


class DicePokerWindow(ScaledGameWindow):
    BG = "#4a2f1c"
    FELT = "wood"
    MORE = True
    SAVE_TYPES = (dp.Game, dp.Player, dp.Sheet)

    def __init__(self, root, *, records_path: str, rng: Optional[random.Random] = None) -> None:
        super().__init__(root, title="骰子撲克", game_id="dicepoker", records_path=records_path)
        self.rng, self._shake = rng or random.Random(), random.Random()          # 滾動的樣子另外抽，看不看都不影響之後的點數
        self.button("問小算", self.ask)
        self.win.bind("<F2>", lambda _e: self.new_game())
        self.win.bind("<space>", lambda _e: self.roll_once())
        self.coach = Coach(self)
        self.rolling = 0
        self.show: list[dp.Throw] = []                      # 小算這一回合還沒演完的；分數早就算好了
        self.show_at = self.show_roll = 0                   # 演到第幾次、還要滾幾格
        self.level = game_options.level(records_path, "dicepoker", LEVELS, "easy")
        self.tip = ""                                       # 小算建議填的那一格
        self.game = dp.Game(random.Random(self.rng.randrange(1 << 30)))
        self.render()
        self._status()

    def fill_more(self, menu: Any) -> None:
        menu.add_command(label="新局", accelerator="F2", command=self.new_game)
        menu.add_command(label="規則", command=lambda: self.show_text("骰子撲克規則", dp.RULES))

    def set_level(self, level: str) -> None:
        """換玩法不用重來，小算的下一回合就照新的。"""
        self.level = level
        game_options.set_level(self.records_path, "dicepoker", level)
        self.render()

    def ask(self) -> None:
        """聽聽看小算會怎麼做：先幫你把牠會留的骰子留好，要不要照做隨你。"""
        me = self.game.me
        self.skip()
        if self.game.over or self.rolling:
            return
        if not me.rolls:
            self.say(f"先擲一次，{FRIEND}才說得出來。")
            return
        kept, cat = brain.advice(me)
        if len(kept) == 5:
            self.tip = cat
            self.say(f"{FRIEND}會填「{dp.CAT_NAME[cat]}」，拿 {dp.score(cat, me.dice)} 分。")
        else:
            me.held = brain.held(me.dice, kept)
            self.say(f"{FRIEND}會留 {'、'.join(map(str, kept))}，先幫你留好了，想換就再點。" if kept else f"{FRIEND}會五顆全部重擲。")
        self.render()

    def new_game(self) -> None:
        self.skip()
        self.cancel()
        self.tip = ""
        self.rolling = 0
        self.coach.start()
        self.game = dp.Game(random.Random(self.rng.randrange(1 << 30)))
        self.recorded = False
        self.render()
        self._status()

    def resumed(self) -> None:
        self.rolling, self.show, self.tip = 0, [], ""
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
            self.say({"win": "你贏了！", "loss": f"{FRIEND}贏了。", "draw": "平手！"}[res] + f"　你 {a} 分　{FRIEND} {b} 分（F2 新局）")
        elif me.rolls == 0:
            self.say(f"第 {len(me.sheet.filled) + 1} 回合：按「擲骰」（空白鍵）。")
        elif me.rolls < 3:
            self.say(f"擲了{'一' if me.rolls == 1 else '兩'}次：點骰子留著，再擲；或在右邊選一格填分。")
        else:
            self.say("擲完三次了：在右邊選一格填分。")

    def roll_once(self) -> None:
        """按鈕、空白鍵：骰子還在滾時不算，連點或按住不會白白用掉一次。"""
        self.skip()
        if not self.rolling:
            self.roll()

    def roll(self) -> None:
        if self.game.over or not self.game.me.roll():
            return
        self.touch()
        self.tip = ""
        self._status()
        self._roll_frames(_ROLL_FRAMES)

    def toggle(self, i: int) -> None:
        if self.game.me.toggle(i):
            self.render()

    def fill(self, cat: str) -> None:
        g = self.game
        if g.over or not g.me.fill(cat):
            return
        self.cancel()
        self.rolling, self.tip = 0, ""
        seen: list[dp.Throw] = []
        g.after_my_fill(brain.turn if self.level == "hard" else dp.ai_turn, seen)
        if seen and not game_fx._calm():
            self.show, self.show_at = seen, 0
            self.say(f"{FRIEND}在擲骰…（點一下就跳過）")
            self._show_frames(_CPU_FRAMES)
            return
        self.render()
        self._status()

    # ── 小算擲給你看 ──
    def _show_frames(self, left: int) -> None:
        self.show_roll = left
        self.render()
        self.later(_ROLL_MS if left else _CPU_LOOK_MS, (lambda: self._show_frames(left - 1)) if left else self._show_next)

    def _show_next(self) -> None:
        if self.show_at + 1 < len(self.show):
            self.show_at += 1
            self._show_frames(_CPU_FRAMES)
        else:
            self._shown()

    def _shown(self) -> None:
        self.show, self.show_roll = [], 0
        self.render()
        self._status()

    def skip(self) -> bool:
        """小算還在擲：直接看結果。"""
        if not self.show:
            return False
        self.cancel()
        self._shown()
        return True

    def _click(self, e: Any) -> None:
        self.skip()
        super()._click(e)

    def close(self) -> None:
        self.skip()                                          # 最後一回合演到一半就關：這一局照樣要記
        super().close()

    # ── 畫面 ──
    def _roll_frames(self, left: int) -> None:
        """骰子滾一下才停；結果在按下去時就定了。"""
        self.rolling = left
        self.render()
        if left:
            self.later(_ROLL_MS, lambda: self._roll_frames(left - 1))

    def _die(self, x: float, y: float, size: float, face: int, held: bool = False) -> None:
        d = cardart.px(self, size)
        if not cardart.draw_image(self, x, y, game_art.die(face, d, held), d):
            self.cv.create_rectangle(x, y, x + size, y + size, fill="#fffdf6", outline="#ffd54f" if held else "#90a4ae", width=4 if held else 2)
            for px, py in game_art.PIPS[face]:
                r = size * .09
                self.cv.create_oval(x + px * size - r, y + py * size - r, x + px * size + r, y + py * size + r, fill="#263238", outline="")

    def _text(self, x: float, y: float, text: str, size: float, colour: str = _INK, *, bold: bool = False, anchor: Any = "center") -> None:
        self.cv.create_text(x, y, text=text, fill=colour, anchor=anchor, font=(FONT, self.fs(size), "bold" if bold else "normal"))

    def render_scene(self) -> None:
        g, me = self.game, self.game.me
        # 左邊：骰盤
        game_art.draw_panel(self, 26, 40, 450, 296, "#7d5030", "#5f3a20", "#d9b071")
        game_art.draw_panel(self, 42, 56, 418, 264, "#2f6b52", "#255541", "#1c4132")
        left = 3 - me.rolls
        self._text(251, 84, f"第 {min(13, len(me.sheet.filled) + 1)} 回合", 13, "#dcebe2", bold=True)
        for i in range(5):
            x, y = 58 + i * 79, 112
            held = me.held[i] and me.rolls > 0
            if not me.rolls:                                             # 還沒擲：只有放骰子的位置
                game_table.slot(self, x + 2, y + 2, 64, 64)
                continue
            face = me.dice[i] if held or not self.rolling else self._shake.randint(1, 6)
            shake = self._shake.uniform(-5, 5) if self.rolling and not held else 0
            self._die(x, y + shake, 68, face, held)
            if held:
                self._text(x + 34, y + 86, "留著", 11.5, "#ffd76a", bold=True)
            self.hit(x, y, x + 68, y + 96, lambda i=i: self.toggle(i))
        ready = left > 0 and not g.over
        game_art.button(self, 151, 236, 200, 58, f"擲骰（剩 {left} 次）" if ready else "打完了" if g.over else "選一格填分", 14, ready)
        if ready:
            self.hit(151, 236, 351, 294, self.roll_once)
        self._friend()
        self._score_sheet()

    def _friend(self) -> None:
        """左下：對手是誰、誰領先、上一回合擲了什麼。"""
        g, me = self.game, self.game.me
        game_art.draw_panel(self, 26, 372, 450, 230)
        left = 108 if game_table.portrait(self, 46, 388, _FACE, 52) else 46
        self._text(left, 404, FRIEND, 14, bold=True, anchor="w")
        self._text(left, 427, LEVELS[self.level][1], 10.5, _QUIET, anchor="w")
        ahead = me.sheet.total() - self._their_sheet().total()
        self._text(456, 393, f"你領先 {ahead} 分" if ahead > 0 else f"{FRIEND}領先 {-ahead} 分" if ahead else "目前平手", 12.5, "#8a5a14", bold=True, anchor="e")
        for k, (key, (name, _how)) in enumerate(LEVELS.items()):
            game_table.button(self, 316 + k * 72, 408, 68, 32, name, lambda key=key: self.set_level(key), on=key == self.level, size=10.5)
        self.cv.create_line(46, 450, 456, 450, fill="#dccdaa")
        if not g.cpu_log:
            self._text(251, 526, LINES[self.game_id]["first"] if self.coach.on else f"你先擲。填完一格，就換{FRIEND}。", 12.5 if self.coach.on else 13,
                       _INK if self.coach.on else _QUIET)
            return
        if self.show:
            self._friend_throw()
            return
        cat, dice, points = g.cpu_log[-1]
        for i, d in enumerate(dice):
            self._die(80 + i * 71, 464, 52, d)
        self._text(251, 541, f"剛才填了「{dp.CAT_NAME[cat]}」，{points} 分", 13.5, bold=True)
        if before := g.cpu_log[-4:-1][::-1]:
            self._text(251, 574, "再之前　" + "　".join(f"{dp.CAT_NAME[c]} {p}" for c, _dice, p in before), 11, _QUIET)

    def _friend_throw(self) -> None:
        """小算這一次擲的：先留下的不動，其他的滾；停下來再圈出接著要留的。"""
        k, last = self.show_at, self.show_at + 1 == len(self.show)
        dice, kept = self.show[k]
        stay = self.show[k - 1][1] if k else [False] * 5
        for i, d in enumerate(dice):
            rolls = bool(self.show_roll) and not stay[i]
            marked = stay[i] if self.show_roll else kept[i] and not last
            self._die(80 + i * 71, 464 + (self._shake.uniform(-4, 4) if rolls else 0), 52, self._shake.randint(1, 6) if rolls else d, marked)
        cat, _dice, points = self.game.cpu_log[-1]
        done = last and not self.show_roll
        words = f"填「{dp.CAT_NAME[cat]}」，{points} 分" if done else f"第 {k + 1} 次" if self.show_roll else "全部重擲" if not any(kept) else "留著圈起來的，再擲一次"
        self._text(251, 541, words, 13.5, bold=done)

    def _their_sheet(self) -> dp.Sheet:
        """小算的計分表；還在擲給你看的時候，這一格先不寫。"""
        sheet = self.game.cpu.sheet
        if self.show:
            sheet, now = dp.Sheet(), self.game.cpu_log[-1][0]
            sheet.filled = {cat: points for cat, points in self.game.cpu.sheet.filled.items() if cat != now}
        return sheet

    def _score_sheet(self) -> None:
        g, me, cv = self.game, self.game.me, self.cv
        x0, x1, y0, rh = 508, 936, 14, 36
        game_art.draw_panel(self, x0, y0, x1 - x0, 612)
        mine, theirs, friend = x0 + 262, x0 + 366, self._their_sheet()
        self._text(mine, y0 + 22, "你", 13, bold=True)
        self._text(theirs, y0 + 22, FRIEND, 13, bold=True)
        rows = [*dp.UPPER, "bonus", *dp.LOWER, "total"]
        for k, cat in enumerate(rows):
            y = y0 + 40 + k * rh + (6 if k > 6 else 0) + (6 if cat == "total" else 0)
            mid, total = y + rh / 2, cat == "total"
            if cat in ("bonus", "total"):
                cv.create_rectangle(x0 + 10, y + 1, x1 - 10, y + rh - 1, fill="#e6d6b2" if total else "#efe3c7", outline="")
            elif rows[k - 1] in dp.CATS and k:
                cv.create_line(x0 + 16, y, x1 - 16, y, fill="#dccdaa")
            name = {"bonus": "上半部滿 63 分，加 35 分", "total": "總分"}.get(cat, dp.CAT_NAME.get(cat, cat))
            self._text(x0 + 20, mid, name, 14 if total else 11 if cat == "bonus" else 13, bold=total, anchor="w")
            if cat in ABOUT:
                self._text(x0 + 74, mid + 1, ABOUT[cat], 9.5, _QUIET, anchor="w")
            for x, sheet in ((mine, me.sheet), (theirs, friend)):
                if cat == "bonus":
                    self._text(x, mid, "+35" if sheet.bonus() else f"{sheet.upper()}/63", 12, "#2f7d4f" if sheet.bonus() else _QUIET, bold=bool(sheet.bonus()))
                elif total:
                    self._text(x, mid, str(sheet.total()), 16, bold=True)
                elif cat in sheet.filled:
                    self._text(x, mid, str(sheet.filled[cat]), 13.5, bold=True)
            if cat in dp.CATS and cat not in me.sheet.filled and me.rolls and not g.over and not self.rolling:
                points = dp.score(cat, me.dice)
                cv.create_rectangle(mine - 40, y + 4, mine + 40, y + rh - 4, fill="#dcefdc" if points else "#f4ecd8", outline="#d99a1c" if cat == self.tip else "#7fb48c" if points else "#d3c6a6",
                                    width=3 if cat == self.tip else 1)
                self._text(mine, mid, f"填 {points}", 12.5, "#1f6b3c" if points else _QUIET, bold=bool(points))
                self.hit(x0 + 10, y, mine + 50, y + rh, lambda cat=cat: self.fill(cat))
