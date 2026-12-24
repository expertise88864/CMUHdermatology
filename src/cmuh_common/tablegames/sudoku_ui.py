# -*- coding: utf-8 -*-
"""數獨視窗(使用者 2026-12-08)。每日一題(每台電腦同一天同一題)或自選難度。

點格子選取,再點右邊數字或直接按鍵盤 1–9(0/Delete 清除、方向鍵移動、N 切換筆記)。
填錯的數字標紅;用了提示的那一盤不列入最佳時間。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Callable, Optional

from ..game_window import FONT
from . import sudoku
from .puzzle_store import PuzzleStore
from .puzzle_window import PuzzleWindow

CELL = 60
X0, Y0 = 40, 50
MODES = (("daily", "每日一題"), ("easy", "簡單"), ("normal", "普通"), ("hard", "困難"))


class SudokuWindow(PuzzleWindow):
    SAVE_TYPES = (sudoku.Game,)
    FX_TITLES = {"win": "完成！"}
    FX_AGAIN = "再來一題"

    def fx_again(self) -> None:
        """每日一題做完,「再來一題」換成隨機的同大小題目。"""
        self.start({"daily": "normal"}.get(self.mode, self.mode))
    BG = "#eef2f5"

    def __init__(self, root, *, records_path: str, store_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="數獨", game_id="sudoku", records_path=records_path)
        self.rng = rng or random.Random()
        self._today = today
        self.store = PuzzleStore(store_path)
        self.button("規則", lambda: self.show_text("數獨規則", sudoku.RULES))
        self.button("提示", self.hint)
        for k in "123456789":
            self.win.bind(k, lambda _e, k=k: self.put(int(k)))
        for k in ("0", "<Delete>", "<BackSpace>"):
            self.win.bind(k, lambda _e: self.put(0))
        for key, d in (("<Left>", -1), ("<Right>", 1), ("<Up>", -9), ("<Down>", 9)):
            self.win.bind(key, lambda _e, d=d: self.move(d))
        self.win.bind("n", lambda _e: self.toggle_notes())
        self.sel = 40
        self.notes_mode = False
        self.start("daily")

    # ── 盤面 ──
    def start(self, mode: str) -> None:
        if self.change_mode(mode):
            return
        self.mode = mode
        self.day = self._today().isoformat() if mode == "daily" else ""
        if mode == "daily":
            puzzle, sol = sudoku.daily(self.day)
        else:
            puzzle, sol = sudoku.generate(mode, random.Random(self.rng.randrange(1 << 30)))
        self.game = sudoku.Game(puzzle, sol)
        self.start_clock()
        self.recorded = False
        self.sel = next((i for i in range(81) if not puzzle[i]), 0)
        self._tick()

    def resumed(self) -> None:
        self.recorded = False
        self.sel = next((i for i in range(81) if not self.game.grid[i]), 0)

    def started(self) -> bool:
        return self.game.grid != self.game.puzzle or any(self.game.notes)

    def progress_note(self) -> str:
        left = self.game.grid.count(0)
        return f"{dict(MODES)[self.mode]}，還有 {left} 格"

    def _tick(self) -> None:
        self.render()
        g = self.game
        txt = f"用時 {self.clock_text()}　填錯 {g.mistakes} 次"
        if self.mode == "daily" and self.store.daily_time("sudoku", self.day):
            txt += "　（今天這題已經完成過）"
        if self.done_secs is None:
            self.say(txt)
            self.later(1000, self._tick)

    def select(self, i: int) -> None:
        self.sel = i
        self.render()

    def move(self, d: int) -> None:
        n = self.sel + d
        if 0 <= n < 81 and not (abs(d) == 1 and n // 9 != self.sel // 9):
            self.select(n)

    def toggle_notes(self) -> None:
        self.notes_mode = not self.notes_mode
        self.render()

    def put(self, v: int) -> None:
        g = self.game
        if self.done_secs is not None:
            return
        self.touch()
        if self.notes_mode and v:
            g.toggle_note(self.sel, v)
        else:
            g.put(self.sel, v)
        self._check()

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
            else:
                key = "daily" if self.mode == "daily" else self.mode
                if self.store.finish("sudoku", key, self.done_secs, day=self.day):
                    text += "　新紀錄！"
            self.render()
            self.say(text)
            return
        self.render()

    # ── 畫面 ──
    def render_scene(self) -> None:
        cv, g = self.cv, self.game
        sel = self.sel
        same = g.grid[sel]
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = X0 + c * CELL, Y0 + r * CELL
            peer = i in sudoku.PEERS[sel]
            fill = "#bbdefb" if i == sel else ("#e3f2fd" if peer else "#ffffff")
            if same and g.grid[i] == same and i != sel:
                fill = "#c8e6c9"
            cv.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="#b0bec5")
            v = g.grid[i]
            if v:
                color = "#263238" if g.fixed(i) else ("#d32f2f" if g.wrong(i) else "#1565c0")
                cv.create_text(x + CELL / 2, y + CELL / 2, text=str(v), fill=color,
                               font=(FONT, self.fs(20), "bold" if g.fixed(i) else "normal"))
            elif g.notes[i]:
                for n in g.notes[i]:
                    nr, nc = divmod(n - 1, 3)
                    cv.create_text(x + 11 + nc * 19, y + 11 + nr * 19, text=str(n), fill="#607d8b",
                                   font=(FONT, self.fs(8)))
            self.hit(x, y, x + CELL, y + CELL, lambda i=i: self.select(i))
        for k in range(4):
            cv.create_line(X0, Y0 + k * 3 * CELL, X0 + 9 * CELL, Y0 + k * 3 * CELL, fill="#37474f", width=3)
            cv.create_line(X0 + k * 3 * CELL, Y0, X0 + k * 3 * CELL, Y0 + 9 * CELL, fill="#37474f", width=3)
        # 右邊:模式、數字鍵、筆記
        px = 640
        cv.create_text(px + 130, 30, text="模式", fill="#37474f", font=(FONT, self.fs(11), "bold"))
        for k, (mid, name) in enumerate(MODES):
            x, y = px + (k % 2) * 140, 50 + (k // 2) * 50
            on = mid == self.mode
            cv.create_rectangle(x, y, x + 130, y + 40, fill="#1565c0" if on else "#ffffff", outline="#1565c0")
            cv.create_text(x + 65, y + 20, text=name, fill="#ffffff" if on else "#1565c0", font=(FONT, self.fs(11)))
            self.hit(x, y, x + 130, y + 40, lambda mid=mid: self.start(mid))
        for n in range(1, 10):
            r, c = divmod(n - 1, 3)
            x, y = px + 20 + c * 80, 180 + r * 80
            left = 9 - g.grid.count(n)
            cv.create_rectangle(x, y, x + 70, y + 70, fill="#ffffff" if left else "#eceff1", outline="#90a4ae")
            cv.create_text(x + 35, y + 32, text=str(n), fill="#1565c0" if left else "#b0bec5",
                           font=(FONT, self.fs(20), "bold"))
            cv.create_text(x + 35, y + 58, text=f"剩 {left}", fill="#90a4ae", font=(FONT, self.fs(8)))
            self.hit(x, y, x + 70, y + 70, lambda n=n: self.put(n))
        for k, (label, cmd, on) in enumerate((("清除", lambda: self.put(0), False),
                                             ("筆記：" + ("開" if self.notes_mode else "關"), self.toggle_notes,
                                              self.notes_mode))):
            x = px + 20 + k * 120
            cv.create_rectangle(x, 430, x + 110, 474, fill="#ffb300" if on else "#ffffff", outline="#90a4ae")
            cv.create_text(x + 55, 452, text=label, fill="#37474f", font=(FONT, self.fs(11)))
            self.hit(x, 430, x + 110, 474, cmd)
        key = "daily" if self.mode == "daily" else self.mode
        best = self.store.best("sudoku", key)
        if best:
            cv.create_text(px + 130, 510, text=f"這個模式最佳 {int(best) // 60}:{int(best) % 60:02d}", fill="#546e7a",
                           font=(FONT, self.fs(10)))
