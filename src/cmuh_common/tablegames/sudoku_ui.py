# -*- coding: utf-8 -*-
"""數獨視窗(使用者 2026-12-08)。每日一題(每台電腦同一天同一題)或自選難度。

提示分兩下:第一下指出哪一格、為什麼,第二下才填上去。
點格子選取,再點右邊數字或直接按鍵盤 1–9(0/Delete 清除、方向鍵移動、N 切換筆記)。
填錯的數字標紅;用了提示的那一盤不列入最佳時間。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Callable, Optional

from .. import game_art, game_table
from ..game_window import FONT
from . import sudoku
from .puzzle_store import PuzzleStore
from .puzzle_window import PuzzleWindow

CELL = 60
X0, Y0 = 42, 50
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
        self.clue: Optional[sudoku.Step] = None              # 正在說明的提示
        self.start_clock()
        self.recorded = False
        self.sel = next((i for i in range(81) if not puzzle[i]), 0)
        self.render()
        self._tick()

    def resumed(self) -> None:
        self.recorded, self.clue = False, None
        self.sel = next((i for i in range(81) if not self.game.grid[i]), 0)

    def started(self) -> bool:
        return self.game.grid != self.game.puzzle or any(self.game.notes) or self.game.hinted

    def progress_note(self) -> str:
        left = self.game.grid.count(0)
        return f"{dict(MODES)[self.mode]}，還有 {left} 格"

    def _tick(self) -> None:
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
        self.clue = None
        if self.notes_mode and v:
            g.toggle_note(self.sel, v)
        else:
            g.put(self.sel, v)
        self._check()

    def hint(self) -> None:
        """第一下說明，第二下填上去。"""
        g = self.game
        if self.done_secs is not None:
            return
        self.touch()
        if self.clue is not None:
            self.sel, self.clue = self.clue.cell, None
            g.hint()
        elif (step := sudoku.next_step(g.grid, g.solution)) is not None:
            g.hinted, self.clue, self.sel = True, step, step.cell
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
        game_art.draw_panel(self, X0 - 16, Y0 - 16, 9 * CELL + 32, 9 * CELL + 32, "#ffffff", "#f6f9fb", "#c3d0da")
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = X0 + c * CELL, Y0 + r * CELL
            peer = i in (self.clue.around if self.clue else sudoku.PEERS[sel])
            fill = "#b9d3ea" if i == sel else ("#eaf2f8" if peer else "#ffffff")
            if self.clue:
                same = self.clue.value
                fill = "#f6dc9a" if i == self.clue.cell else "#b9d3ea" if i == sel else "#fbf3dd" if peer else "#ffffff"
            if same and g.grid[i] == same and i != sel:
                fill = "#cfe3d2"
            cv.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="#d3dce3")
            v = g.grid[i]
            if v:
                color = "#263238" if g.fixed(i) else ("#c62828" if g.wrong(i) else "#235a8c")
                cv.create_text(x + CELL / 2, y + CELL / 2, text=str(v), fill=color,
                               font=(FONT, self.fs(21), "bold" if g.fixed(i) else "normal"))
            elif g.notes[i]:
                for n in g.notes[i]:
                    nr, nc = divmod(n - 1, 3)
                    cv.create_text(x + 11 + nc * 19, y + 11 + nr * 19, text=str(n), fill="#607d8b",
                                   font=(FONT, self.fs(8)))
            self.hit(x, y, x + CELL, y + CELL, lambda i=i: self.select(i))
        for k in range(4):
            cv.create_line(X0, Y0 + k * 3 * CELL, X0 + 9 * CELL, Y0 + k * 3 * CELL, fill="#33424d", width=2)
            cv.create_line(X0 + k * 3 * CELL, Y0, X0 + k * 3 * CELL, Y0 + 9 * CELL, fill="#33424d", width=2)
        # 右邊:模式、數字鍵、筆記
        px, tone = 652, game_table.BLUE
        game_table.heading(self, px, 48, "題目", tone)
        for k, (mid, name) in enumerate(MODES):
            game_table.button(self, px + (k % 2) * 136, 68 + (k // 2) * 48, 128, 40, name, lambda mid=mid: self.start(mid), tone=tone, on=mid == self.mode)
        game_table.heading(self, px, 200, "填數字", tone)
        for n in range(1, 10):
            r, c = divmod(n - 1, 3)
            left = 9 - g.grid.count(n)
            game_table.button(self, px + c * 91, 220 + r * 78, 82, 70, str(n), lambda n=n: self.put(n), tone=tone, size=21,
                              small=f"剩 {left}" if left > 0 else "填完了", ink="#235a8c" if left > 0 else "#a9b7c3")
        game_table.button(self, px, 462, 128, 44, "清除", lambda: self.put(0), tone=tone)
        game_table.button(self, px + 136, 462, 128, 44, "筆記：開" if self.notes_mode else "筆記：關", self.toggle_notes, tone=tone, on=self.notes_mode)
        if self.clue:
            game_art.draw_panel(self, px, 520, 264, 92, "#fffaf0", "#fbf1d9", "#e3c88a")
            cv.create_text(px + 14, 532, anchor="nw", text=self.clue.why, fill="#4a3a1c", width=236 * self.s, font=(FONT, self.fs(11)))
            cv.create_text(px + 14, 598, anchor="w", text="再按一次「提示」就填上去", fill="#8a7040", font=(FONT, self.fs(9.5)))
            return
        key = "daily" if self.mode == "daily" else self.mode
        best = self.store.best("sudoku", key)
        if best:
            cv.create_text(px, 548, anchor="w", text=f"這個難度最快 {int(best) // 60}:{int(best) % 60:02d}", fill="#546e7a",
                           font=(FONT, self.fs(10)))
