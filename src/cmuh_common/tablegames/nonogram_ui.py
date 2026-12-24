# -*- coding: utf-8 -*-
"""數織視窗(使用者 2026-12-08)。左鍵塗黑、右鍵打叉;完成的那一排提示會變灰。

模式:每日一題 10×10、每日一題 15×15(每台電腦同一天同一題),或隨機 10×10、15×15。
用了提示的那一盤不列入最佳時間。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Callable, Optional

from ..game_window import FONT
from . import nonogram
from .puzzle_store import PuzzleStore
from .puzzle_window import PuzzleWindow

MODES = (("d10", "每日 10×10"), ("d15", "每日 15×15"), ("r10", "隨機 10×10"), ("r15", "隨機 15×15"))
AREA = 520                       # 盤面(含提示)可用的邊長


class NonogramWindow(PuzzleWindow):
    SAVE_TYPES = (nonogram.Game,)
    DAILY = "d10"
    FX_TITLES = {"win": "完成！"}
    FX_AGAIN = "再來一題"

    def fx_again(self) -> None:
        """每日一題做完,「再來一題」換成隨機的同大小題目。"""
        self.start({"d10": "r10", "d15": "r15"}.get(self.mode, self.mode))
    BG = "#f4f1ea"

    def __init__(self, root, *, records_path: str, store_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="數織", game_id="nonogram", records_path=records_path)
        self.rng = rng or random.Random()
        self._today = today
        self.store = PuzzleStore(store_path)
        self.button("規則", lambda: self.show_text("數織規則", nonogram.RULES))
        self.button("提示", self.hint)
        self.cv.bind("<Button-3>", self._right)
        self.start("d10")

    def resumed(self) -> None:
        self.recorded = False

    def started(self) -> bool:
        return any(self.game.marks)

    def progress_note(self) -> str:
        g = self.game
        return f"{dict(MODES)[self.mode]}，已塗 {g.marks.count(1)}/{sum(map(bool, g.solution))} 格"

    def start(self, mode: str) -> None:
        if self.change_mode(mode):
            return
        self.mode = mode
        size = 15 if mode.endswith("15") else 10
        self.day = self._today().isoformat() if mode.startswith("d") else ""
        if self.day:
            rows, cols, sol = nonogram.daily(self.day, size)
        else:
            rows, cols, sol = nonogram.generate(size, random.Random(self.rng.randrange(1 << 30)))
        self.game = nonogram.Game(rows, cols, sol)
        self.start_clock()
        self.recorded = False
        self._tick()

    def _geom(self) -> tuple:
        g = self.game
        clue_w = 26 * max(len(r) for r in g.rows) + 10
        clue_h = 24 * max(len(c) for c in g.cols) + 10
        cell = min((AREA - clue_w) / g.w, (AREA - clue_h) / g.h)
        return 40 + clue_w, 30 + clue_h, cell, clue_w, clue_h

    def _tick(self) -> None:
        self.render()
        if self.done_secs is None:
            txt = f"用時 {self.clock_text()}　塗錯 {self.game.mistakes} 次"
            if self.day and self.store.daily_time("nonogram", f"{self.mode}|{self.day}"):
                txt += "　（今天這題已經完成過）"
            self.say(txt)
            self.later(1000, self._tick)

    def mark(self, i: int, mark: int) -> None:
        g = self.game
        if self.done_secs is not None:
            return
        self.touch()
        g.set(i, 0 if g.marks[i] == mark else mark)    # 再點一次同樣的就取消
        self._check()

    def _right(self, e) -> None:
        x, y = (e.x - self.ox) / self.s, (e.y - self.oy) / self.s
        gx, gy, cell, _cw, _ch = self._geom()
        c, r = int((x - gx) // cell), int((y - gy) // cell)
        if 0 <= c < self.game.w and 0 <= r < self.game.h and x >= gx and y >= gy:
            self.mark(r * self.game.w + c, 2)

    def hint(self) -> None:
        if self.done_secs is None and self.game.hint() is not None:
            self.touch()
            self._check()

    def _check(self) -> None:
        g = self.game
        if g.solved and self.done_secs is None:
            self.done_secs = self.secs()
            self.cancel()
            self.record("win")
            text = f"完成！用時 {self.clock_text()}"
            if g.hinted:
                text += "（用了提示，不列入最佳時間）"
            elif self.store.finish("nonogram", self.mode, self.done_secs,
                                   day=f"{self.mode}|{self.day}" if self.day else ""):
                text += "　新紀錄！"
            self.render()
            self.say(text)
            return
        self.render()

    def render_scene(self) -> None:
        cv, g = self.cv, self.game
        gx, gy, cell, clue_w, clue_h = self._geom()
        for r in range(g.h):
            done = g.line_done(row=r)
            txt = " ".join(str(n) for n in g.rows[r])
            cv.create_text(gx - 8, gy + r * cell + cell / 2, text=txt, anchor="e",
                           fill="#b0a99a" if done else "#3e3a33", font=(FONT, self.fs(11), "bold"))
        for c in range(g.w):
            done = g.line_done(col=c)
            for k, n in enumerate(reversed(g.cols[c])):
                cv.create_text(gx + c * cell + cell / 2, gy - 14 - k * 22, text=str(n),
                               fill="#b0a99a" if done else "#3e3a33", font=(FONT, self.fs(11), "bold"))
        for i, m in enumerate(g.marks):
            r, c = divmod(i, g.w)
            x, y = gx + c * cell, gy + r * cell
            wrong = m == 1 and not g.solution[i]
            fill = ("#d32f2f" if wrong else "#2f2b26") if m == 1 else "#fffdf7"
            cv.create_rectangle(x, y, x + cell, y + cell, fill=fill, outline="#c9c1b1")
            if m == 2:
                d = cell * .28
                cv.create_line(x + d, y + d, x + cell - d, y + cell - d, fill="#9e9583", width=2)
                cv.create_line(x + d, y + cell - d, x + cell - d, y + d, fill="#9e9583", width=2)
            self.hit(x, y, x + cell, y + cell, lambda i=i: self.mark(i, 1))
        for k in range(0, g.w + 1, 5):
            cv.create_line(gx + k * cell, gy, gx + k * cell, gy + g.h * cell, fill="#5d554a", width=2)
        for k in range(0, g.h + 1, 5):
            cv.create_line(gx, gy + k * cell, gx + g.w * cell, gy + k * cell, fill="#5d554a", width=2)
        px = 640
        cv.create_text(px + 130, 30, text="模式", fill="#3e3a33", font=(FONT, self.fs(11), "bold"))
        for k, (mid, name) in enumerate(MODES):
            x, y = px + (k % 2) * 140, 50 + (k // 2) * 50
            on = mid == self.mode
            cv.create_rectangle(x, y, x + 130, y + 40, fill="#5d4037" if on else "#ffffff", outline="#5d4037")
            cv.create_text(x + 65, y + 20, text=name, fill="#ffffff" if on else "#5d4037", font=(FONT, self.fs(11)))
            self.hit(x, y, x + 130, y + 40, lambda mid=mid: self.start(mid))
        best = self.store.best("nonogram", self.mode)
        cv.create_text(px + 130, 190, text="左鍵：塗黑　右鍵：打叉\n再點一次同樣的就取消", fill="#6d6457",
                       font=(FONT, self.fs(10)), justify="center")
        if best:
            cv.create_text(px + 130, 250, text=f"這個模式最佳 {int(best) // 60}:{int(best) % 60:02d}", fill="#6d6457",
                           font=(FONT, self.fs(10)))
