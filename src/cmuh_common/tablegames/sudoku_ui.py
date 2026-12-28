# -*- coding: utf-8 -*-
"""數獨視窗(使用者 2026-12-08)。每日一題(每台電腦同一天同一題)、6×6 或自選難度;月曆可以補以前的題目。

提示分兩下:第一下指出哪一格、用哪一種想法、為什麼,第二下才填上去。
點格子選取,再點右邊數字或直接按鍵盤 1–9(0/Delete 清除、方向鍵移動、Shift+數字寫筆記、空白鍵切換筆記、Ctrl+Z 復原)。
填錯的數字標紅;用了提示的那一盤不列入最佳時間。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any, Callable, Optional

from .. import daily_plan, game_art, game_records, game_table
from ..game_window import FONT
from . import puzzle_month, sudoku
from .puzzle_store import PuzzleStore
from .puzzle_window import PuzzleWindow

CELL = 60
X0, Y0 = 42, 50
SIDE = 9 * CELL
MODES = (("daily", "每日一題"), ("mini", "6×6"), ("easy", "簡單"), ("normal", "普通"), ("hard", "困難"))
PAST = "past"                                               # 月曆上補做的那一天
SLANT = "slant"                                             # 週末每日一題那一種；做完可以再來一題
NAMES = dict(MODES) | {PAST: "補做", SLANT: sudoku.SLANT[0]}
_WHITE, _PEER, _SAME, _SEL = "#ffffff", "#eaf2f8", "#cfe3d2", "#b9d3ea"
_ASK, _AROUND, _GLOW = "#f6dc9a", "#fbf3dd", "#bfe0c4"
_STRIPE, _STRIPE_PEER = "#f7ecd6", "#eddcb6"                 # 對角線的兩條斜線；和選到的格子同一排的


LEVEL_NAMES = {level: name for level, (name, _clues) in sudoku.LEVELS.items()} | {"mini": "6×6", SLANT: sudoku.SLANT[0]}


class SudokuWindow(PuzzleWindow):
    SAVE_TYPES, SAVE_NEW = (sudoku.Game,), ("slant",)
    CATCH_UP, LATE, NAMES = (PAST,), {"daily": PAST}, NAMES
    FX_TITLES = {"win": "完成！"}
    FX_AGAIN = "再來一題"
    game: sudoku.Game

    def fx_again(self) -> None:
        """每日一題做完,「再來一題」換成隨機的同大小題目。"""
        self.start(self.level)
    BG = "#eef2f5"

    def __init__(self, root, *, records_path: str, store_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="數獨", game_id="sudoku", records_path=records_path)
        self.rng = rng or random.Random()
        self._today = today
        self.store = PuzzleStore(store_path)
        self.learning = not game_records.played(records_path, "sudoku")       # 第一題還沒解開：右邊寫怎麼玩
        self.button("規則", lambda: self.show_text("數獨規則", sudoku.RULES))
        self.button("填筆記", self.fill_notes)
        self.button("提示", self.hint)
        for k in "123456789":
            self.win.bind(k, lambda _e, k=k: self.put(int(k)))
        self.win.bind("<Shift-KeyPress>", self._shifted)
        for k in ("0", "<Delete>", "<BackSpace>"):
            self.win.bind(k, lambda _e: self.put(0))
        for key, across, down in (("<Left>", -1, 0), ("<Right>", 1, 0), ("<Up>", 0, -1), ("<Down>", 0, 1)):
            self.win.bind(key, lambda _e, across=across, down=down: self.move(across, down))
        for k in ("n", "N", "<space>"):
            self.win.bind(k, lambda _e: self.toggle_notes())
        self.sel = 40
        self.notes_mode = False
        self.start("daily")

    # ── 盤面 ──
    def start(self, mode: str) -> None:
        self.close_month()
        if self.on_today(mode):
            self.render()
            return
        if self.change_mode(mode):
            return
        self._open(mode, self._today().isoformat() if mode == "daily" else "")

    def _open(self, mode: str, day: str) -> None:
        self.opening(mode, day)
        self.mode, self.day = mode, day
        puzzle, solution = sudoku.daily(day) if day else sudoku.generate(mode, random.Random(self.rng.randrange(1 << 30)))
        self.game = sudoku.Game(puzzle, solution, self.level == SLANT)
        self._fresh()
        self.start_clock()
        self.recorded = False
        self.render()
        self._tick()

    @property
    def level(self) -> str:
        """這一題是哪一級；每日一題看那一天排的是什麼。"""
        return sudoku.daily_level(self.day) if self.day else self.mode

    def _fresh(self) -> None:
        self.clue: Optional[sudoku.Step] = None              # 正在說明的提示
        self._past.clear()
        self.glow.stop()
        self.sel = next((i for i, v in enumerate(self.game.grid) if not v), 0)

    def open_day(self, day: date) -> None:
        """月曆上點了一天:今天的就是每日一題,以前的另外開一格,不會蓋掉今天的。"""
        if day == self._today():
            self.start("daily")
            return
        self.save_progress()
        self.close_month()
        key = day.isoformat()
        if (self.mode, self.day) == (PAST, key) or self.resume_day(PAST, key):
            self.render()
            return
        self._open(PAST, key)

    def fits(self, game: Any, mode: str) -> bool:
        return mode in NAMES and game.intact(36 if mode == "mini" else 81) and (not game.slant or mode in ("daily", PAST, SLANT))

    def values_of(self, state: dict) -> dict:
        values = super().values_of(state)
        if "slant" not in state["game"]["fields"]:              # 還沒有對角線的時候存的
            values["game"].slant = False
        return values

    def resumed(self) -> None:
        self.recorded = False
        self._fresh()

    def started(self) -> bool:
        return self.game.grid != self.game.puzzle or any(self.game.notes) or self.game.hinted

    def progress_note(self) -> str:
        left = self.game.grid.count(0)
        return f"{self.title()}，還有 {left} 格"

    def _tick(self) -> None:
        g = self.game
        txt = f"用時 {self.clock_text()}　填錯 {g.mistakes} 次"
        if self.day and self.store.day_done("sudoku", self.day) is not None:
            txt += "　（這一題已經完成過）"
        if self.done_secs is None:
            self.say(txt + self.extra_words())
            self.later(1000, self._tick)

    # ── 動作 ──
    def busy(self) -> bool:
        """做完了,或正在看月曆:不能動盤面。"""
        return self.done_secs is not None or self.looking_away()

    def select(self, i: int) -> None:
        """只換底色和亮起來的筆記，不必整張重畫。"""
        self.sel = i
        g, cv = self.game, self.cv
        for j in range(g.shape.cells):
            cv.itemconfigure(f"cell{j}", fill=self.cell_colour(j))
        same = self.clue.value if self.clue else g.grid[i]
        for v in g.shape.numbers:
            cv.itemconfigure(f"note{v}", **self._note_look(v == same))

    def move(self, across: int, down: int) -> None:
        n = self.game.shape.n
        row, col = self.sel // n + down, self.sel % n + across
        if 0 <= row < n and 0 <= col < n and not self.looking_away():
            self.select(row * n + col)

    def toggle_notes(self) -> None:
        self.notes_mode = not self.notes_mode
        self.render()

    def board(self) -> tuple:
        return list(self.game.grid), [set(notes) for notes in self.game.notes], self.sel

    def put_back(self, board: tuple) -> None:
        self.game.grid, self.game.notes, self.sel = board
        self.clue = None

    def _shifted(self, event: Any) -> None:
        """Shift+數字:不必切換,直接寫筆記。按著 Shift 時字會變成符號,所以看是哪一顆鍵。"""
        if ord("1") <= event.keycode <= ord("9"):
            self.note(event.keycode - ord("0"))

    def note(self, v: int) -> None:
        if self.busy() or self.game.fixed(self.sel) or self.game.grid[self.sel] or v > self.game.shape.n:
            return
        self.touch()
        self.remember()
        self.game.toggle_note(self.sel, v)
        self.render()

    def put(self, v: int) -> None:
        g = self.game
        if self.notes_mode and v:
            self.note(v)
            return
        if self.busy() or g.fixed(self.sel) or not 0 <= v <= g.shape.n:
            return
        if v == g.grid[self.sel] and (v or not g.notes[self.sel]):              # 沒有東西會變
            return
        self.touch()
        self.clue = None
        self.remember()
        g.put(self.sel, v)
        self._check()
        self._shine(self.sel)

    def fill_notes(self) -> None:
        """幫你把每一格還能放的數字抄上去;不算提示,Ctrl+Z 可以拿掉。"""
        if self.busy():
            return
        self.touch()
        self.remember()
        self.game.fill_notes()
        self.render()

    def hint(self) -> None:
        """第一下說明，第二下填上去。"""
        g = self.game
        if self.busy():
            return
        self.touch()
        if self.clue is not None:
            self.sel, self.clue = self.clue.cell, None
            self.remember()
            g.hint()
            self._check()
            self._shine(self.sel)
            return
        if (step := sudoku.next_step(g.grid, g.solution, g.slant)) is not None:
            g.hinted, self.clue, self.sel = True, step, step.cell
        self._check()

    def _shine(self, i: int) -> None:
        """填完一列、一行或一框:從剛填的那一格往外輕輕亮一下。"""
        done = {j for cells in self.game.finished_units(i) for j in cells}
        n = self.game.shape.n
        self.glow.run(sorted(done, key=lambda j: (abs(j // n - i // n) + abs(j % n - i % n), j)), lambda _j: _GLOW)

    def _check(self) -> None:
        g = self.game
        if g.solved and self.done_secs is None:
            self.done_secs = self.secs()
            self.cancel()
            self.record("win")
            self.learning = False
            text = f"完成！用時 {self.clock_text()}"
            if self.day:
                self.store.mark_day("sudoku", self.day)
            if g.hinted:
                text += "（用了提示，不列入最佳時間）"
            elif self.store.finish("sudoku", self._best_key(), self.done_secs, day=self.day):
                text += "　新紀錄！"
            self.render()
            self.say(text)
            return
        self.render()

    def _best_key(self) -> str:
        """最快時間跟同樣難度的比；還沒分難度以前的每日一題另外算。"""
        return "daily" if self.day and not daily_plan.step(date.fromisoformat(self.day)) else self.level

    # ── 月曆 ──
    def _month(self) -> None:
        month, today, store = self.month or self._today(), self._today(), self.store

        half = self.half_done(PAST)

        def cell(day: date) -> puzzle_month.Cell:
            key = day.isoformat()
            secs = store.daily_time("sudoku", key)
            done = f"{int(secs) // 60}:{int(secs) % 60:02d}" if secs else "完成" if store.day_done("sudoku", key) is not None else ""
            return puzzle_month.Cell(puzzle_month.HALF if key in half and not done else "", done)
        puzzle_month.draw(self, puzzle_month.Sheet(24, 18, 604, 600, 20, ("#ffffff", "#f6f9fb", "#c3d0da"), game_table.BLUE), month, today, cell,
                          lambda done: f"做完 {done} 題，沒做的隨時可以補", self.turn_page, self.open_day)
        px, tone = 652, game_table.BLUE
        game_table.heading(self, px, 48, "每日一題", tone)
        self.cv.create_text(px, 72, anchor="nw", fill="#546e7a", font=(FONT, self.fs(11.5)), text=game_table.wrap(
            self, "每天一題，每台電腦都一樣。" + ("週一最輕鬆，到週五最難，週末是對角線。" if daily_plan.step(today) else "") + "格子裡是花了多久；寫「完成」的那天用了提示。以前沒做的點一下就能補。", 11.5, 264))
        best = store.best("sudoku", self._best_key())
        if best:
            self.cv.create_text(px, 216, anchor="w", text=f"{LEVEL_NAMES[self.level]}最快 {int(best) // 60}:{int(best) % 60:02d}", fill="#546e7a", font=(FONT, self.fs(11.5)))
        game_table.button(self, px, 548, 264, 44, "回到題目", self._back, tone=tone, on=True)

    def _back(self) -> None:
        self.close_month()
        self.render()

    # ── 畫面 ──
    def cell_colour(self, i: int) -> str:
        """底色:選的那格、同一個數字、同列同行同框;有提示時改成提示說到的格子。"""
        g, sel, clue = self.game, self.sel, self.clue
        if i == (clue.cell if clue else sel):
            return _ASK if clue else _SEL
        if i == sel:
            return _SEL
        same = clue.value if clue else g.grid[sel]
        if same and g.grid[i] == same:
            return _SAME
        if clue:
            return _AROUND if i in clue.around else _WHITE                       # 說明的時候只看說到的格子
        striped = any(i in cells for cells in g.shape.slants)
        if i in g.shape.peers[sel]:
            return _STRIPE_PEER if striped else _PEER
        return _STRIPE if striped else _WHITE

    def _note_look(self, lit: bool) -> dict[str, Any]:
        return {"fill": "#1f6b3c" if lit else "#607d8b", "font": (FONT, self.fs(8.5 if self.game.shape.n == 9 else 12), "bold" if lit else "normal")}

    def render_scene(self) -> None:
        if self.month is not None:
            self._month()
            return
        cv, g = self.cv, self.game
        shape, n = g.shape, g.shape.n
        size = SIDE / n
        same = self.clue.value if self.clue else g.grid[self.sel]
        game_art.draw_panel(self, X0 - 16, Y0 - 16, SIDE + 32, SIDE + 32, "#ffffff", "#f6f9fb", "#c3d0da")
        for i in range(shape.cells):
            r, c = divmod(i, n)
            x, y = X0 + c * size, Y0 + r * size
            cv.create_rectangle(x, y, x + size, y + size, fill=self.cell_colour(i), outline="#d3dce3", tags=f"cell{i}")
            v = g.grid[i]
            if v:
                color = "#263238" if g.fixed(i) else ("#c62828" if g.wrong(i) else "#235a8c")
                cv.create_text(x + size / 2, y + size / 2, text=str(v), fill=color,
                               font=(FONT, self.fs(21 if n == 9 else 28), "bold" if g.fixed(i) else "normal"))
            elif marks := sorted(v for j, v in (self.clue.marks if self.clue else ()) if j == i):       # 提示說到的那幾格還能放什麼
                cv.create_text(x + size / 2, y + size / 2, text=" ".join(map(str, marks)), fill="#b3761a", font=(FONT, self.fs(14 if len(marks) < 3 else 11), "bold"))
            elif g.notes[i]:
                step = size / (3.16 if n == 9 else 3.4)
                for note in g.notes[i]:
                    nr, nc = divmod(note - 1, 3)
                    cv.create_text(x + size * .5 + (nc - 1) * step, y + size * (.5 if n == 9 else .66) + (nr - 1) * step, text=str(note),
                                   tags=f"note{note}", **self._note_look(note == same))
            self.hit(x, y, x + size, y + size, lambda i=i: self.select(i))
        for k in range(n + 1):
            if k % shape.down == 0:
                cv.create_line(X0, Y0 + k * size, X0 + SIDE, Y0 + k * size, fill="#33424d", width=2)
            if k % shape.across == 0:
                cv.create_line(X0 + k * size, Y0, X0 + k * size, Y0 + SIDE, fill="#33424d", width=2)
        for i in self.clue.because if self.clue else ():              # 圈起來的是「為什麼別格不行」
            r, c = divmod(i, n)
            cv.create_oval(X0 + c * size + 8, Y0 + r * size + 8, X0 + (c + 1) * size - 8, Y0 + (r + 1) * size - 8, outline="#c98a1b", width=3)
        self._side(652)

    def _side(self, px: float) -> None:
        """右邊:題目、數字鍵、復原和筆記;下面是提示的說明,或這一題要用到哪些想法。"""
        cv, g, tone, n = self.cv, self.game, game_table.BLUE, self.game.shape.n
        game_table.heading(self, px, 48, "題目", tone)
        for k, (mid, name) in enumerate((*MODES, ("month", "月曆"))):
            on = mid == self.mode or (mid == "month" and self.mode == PAST)
            game_table.button(self, px + k % 3 * 91, 66 + k // 3 * 46, 82, 38, name, self.show_month if mid == "month" else lambda mid=mid: self.start(mid), tone=tone, on=on)
        game_table.heading(self, px, 176, "填數字", tone)
        tall = 64 if n == 9 else 99
        for v in g.shape.numbers:
            r, c = divmod(v - 1, 3)
            left = n - g.grid.count(v)
            game_table.button(self, px + c * 91, 194 + r * tall, 82, tall - 8, str(v), lambda v=v: self.put(v), tone=tone, size=19,
                              small=f"剩 {left}" if left > 0 else "填完了", ink="#235a8c" if left > 0 else "#a9b7c3")
        game_table.button(self, px, 392, 82, 40, "復原", self.undo if self._past or self._aside else None, tone=tone)
        game_table.button(self, px + 91, 392, 82, 40, "清除", lambda: self.put(0), tone=tone)
        game_table.button(self, px + 182, 392, 82, 40, "筆記：開" if self.notes_mode else "筆記：關", self.toggle_notes, tone=tone, on=self.notes_mode)
        if self.clue:
            game_art.draw_panel(self, px, 446, 264, 172, "#fffaf0", "#fbf1d9", "#e3c88a")
            name = sudoku.WAYS[self.clue.way][0] if self.clue.way else "先改這一格"
            cv.create_text(px + 14, 464, anchor="w", text=name, fill="#4a3a1c", font=(FONT, self.fs(12), "bold"))
            cv.create_text(px + 14, 480, anchor="nw", text=self.clue.why, width=242 * self.s, fill="#4a3a1c",
                           font=(FONT, self.fs(11 if len(self.clue.why) < 75 else 9.5)))
            cv.create_text(px + 14, 604, anchor="w", text="再按一次「提示」就填上去", fill="#8a7040", font=(FONT, self.fs(9.5)))
            return
        self._about(px)

    def _about(self, px: float) -> None:
        """這一題要用到哪些想法,最快多久。"""
        cv, y = self.cv, 462
        if self.day and (self.mode == PAST or daily_plan.step(date.fromisoformat(self.day))):
            which = f"補做 {int(self.day[5:7])} 月 {int(self.day[8:])} 日" if self.mode == PAST else f"今天（週{'一二三四五六日'[date.fromisoformat(self.day).weekday()]}）"
            cv.create_text(px, y, anchor="w", text=f"{which}：{LEVEL_NAMES[self.level]}", fill="#22303c", font=(FONT, self.fs(11), "bold"))
            y += 26
        if self.game.slant:
            cv.create_text(px, y - 6, anchor="nw", text=game_table.wrap(self, "有顏色的兩條斜線，1 到 9 也各一次。", 10.5, 264), fill="#8a6a2c", font=(FONT, self.fs(10.5)))
            y += 28
        if self.learning:
            n = self.game.shape.n
            game_table.heading(self, px, y, "怎麼玩", game_table.BLUE)
            cv.create_text(px, y + 16, anchor="nw", fill="#546e7a", font=(FONT, self.fs(11)), text=game_table.wrap(
                self, f"每一列、每一行、每個粗框，1 到 {n} 都剛好各一次。點一個空格，再按上面的數字；鍵盤也可以。" + ("第一次玩可以先試 6×6，兩分鐘一題。" if n == 9 else ""), 11, 264))
            return
        needed = self._needed()
        game_table.heading(self, px, y, "這一題會用到", game_table.BLUE)
        for way in [w for w in sudoku.WAYS if w in needed][-2:]:                # 最難的兩種
            name, how = sudoku.WAYS[way]
            y += 23
            cv.create_text(px, y, anchor="w", text=name, fill="#235a8c", font=(FONT, self.fs(10.5)))
            lines = game_table.wrap(self, how, 9.5, 264)
            cv.create_text(px, y + 10, anchor="nw", text=lines, fill="#607d8b", font=(FONT, self.fs(9.5)))
            y += 15 * (lines.count("\n") + 1)
        best = self.store.best("sudoku", self._best_key())
        if best:
            cv.create_text(px, y + 28, anchor="w", text=f"{'每日一題' if self.day else NAMES[self.mode]}最快 {int(best) // 60}:{int(best) % 60:02d}", fill="#546e7a", font=(FONT, self.fs(10)))

    def _needed(self) -> dict[str, int]:
        """每一題只算一次。"""
        if getattr(self, "_needed_for", None) is not self.game:
            self._needed_for, self._ways = self.game, sudoku.ways(self.game.puzzle, slant=self.game.slant) or {}
        return self._ways
