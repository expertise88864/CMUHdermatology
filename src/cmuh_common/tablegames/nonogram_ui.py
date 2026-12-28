# -*- coding: utf-8 -*-
"""數織視窗(使用者 2026-12-08)。左鍵塗黑、右鍵打叉;做完的數字會變淡,整排做對時輕輕亮一下。
按住拖過去只會沿著同一排(手歪了也不會塗到隔壁排),旁邊的小數字是這一次拖了幾格。

模式:每日一題 10×10、每日一題 15×15(每台電腦同一天同一題),或隨機 10×10、15×15。
塗完會一格一格變成彩色的圖,收進畫冊(用了提示也收)。用了提示的那一盤不列入最佳時間。
"""
from __future__ import annotations

import random
from datetime import date
from types import SimpleNamespace
from typing import Any, Callable, Optional

from .. import daily_plan, game_art, game_table
from ..game_saves import saved
from ..game_window import FONT
from . import nonogram, nonogram_book, nonogram_mural, nonogram_pictures
from .puzzle_store import PuzzleStore
from .puzzle_window import PuzzleWindow

MODES = (("d10", "每日 10×10"), ("d15", "每日 15×15"), ("r10", "隨機 10×10"), ("r15", "隨機 15×15"))
PAST = {"p10": "補做 10×10", "p15": "補做 15×15"}            # 月曆上點以前的某一天
BLANK, _INK, _WRONG, _REST = "#fffefb", "#3a3530", "#c0392b", "#f3ecdd"      # 最後一個：整排都做對了，剩下的空格
_GLOW, _GLOW_INK = "#f2dca6", "#a8875c"
_AWAY = SimpleNamespace(x=-1, y=-1)
AREA = 540                       # 盤面(含提示)可用的邊長


class NonogramWindow(PuzzleWindow):
    CATCH_UP, LATE, NAMES = tuple(PAST), {"d10": "p10", "d15": "p15"}, dict(MODES) | PAST
    SAVE_TYPES = (nonogram.Game,)
    FX_TITLES = {"win": "完成！"}
    FX_AGAIN = "再來一題"
    picture: Optional[nonogram_pictures.Picture] = None      # 解完才知道是哪一張
    earned = ""                                              # 這一題拿到的成就
    fresh = False                                            # 這張圖是第一次收集到
    shown = 0                                                # 上色到第幾條斜線
    clue: Optional[tuple] = None                             # 提示正在說的那一格

    def fx_again(self) -> None:
        """每日一題做完,「再來一題」換成隨機的同大小題目；大圖換成下一塊。"""
        if self.mural is not None:
            left = self.mural.missing(self.store.pictures("nonogram"))
            if left:
                self.start(left[0])
            else:
                self.book.show("big")
            return
        self.start("r15" if self.game.w == 15 else "r10")
    BG = "#f4f1ea"

    def __init__(self, root, *, records_path: str, store_path: str, rng: Optional[random.Random] = None,
                 today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="數織", game_id="nonogram", records_path=records_path)
        self.rng = rng or random.Random()
        self._today = today
        self._mouse = -1.0, -1.0
        self._brush: Optional[tuple[int, int]] = None        # 按住拖的時候：把哪一種格子改成什麼
        self._stroke: list[int] = []                         # 這一次拖過的格子；第一格決定從哪裡開始
        self._along = 0                                      # 沿著哪個方向拖：1 橫、-1 直、0 還不知道
        self.store = PuzzleStore(store_path)
        self.button("規則", lambda: self.show_text("數織規則", nonogram.RULES))
        self.button("復原", self.undo)
        self.button("提示", self.hint)
        self.book = nonogram_book.Book(self)
        self.cv.bind("<Button-3>", self._right)
        self.cv.bind("<Motion>", self._moved, add="+")
        self.cv.bind("<Leave>", lambda _e: self._moved(_AWAY), add="+")
        for button, mark in ((1, 1), (3, 2)):
            self.cv.bind(f"<B{button}-Motion>", lambda e, mark=mark: self._drag(e, mark))
            self.cv.bind(f"<ButtonRelease-{button}>", self._let_go, add="+")
        self.start(self.daily_mode())

    def daily_mode(self) -> str:
        return f"d{daily_plan.nonogram_size(self._today())}"

    @property
    def mural(self) -> Optional[nonogram_pictures.Mural]:
        """這一題是哪張大圖的一塊；不是大圖就是 None。"""
        return next((m for m in nonogram_pictures.murals() if m.key == self.mode[:-1]), None)

    def halfway(self) -> set[str]:
        """拼到一半的塊。"""
        self.save_progress()
        return {slot.split(":")[1] for slot, _row in saved(self._saves) if slot.startswith("nonogram:")} if self._saves else set()

    def _let_go(self, _event: Any) -> None:
        self._brush, self._stroke, self._along = None, [], 0
        self.cv.delete("run")

    def _clean(self) -> None:
        """換了一題：上一題的東西不能留在這一題上。"""
        self._let_go(None)
        self._past.clear()
        self.glow.stop()

    def looking_away(self) -> bool:
        return hasattr(self, "book") and self.book.open

    def fits(self, game: Any, mode: str) -> bool:
        return game.intact(int(mode[1:]) if mode in self.NAMES else nonogram_pictures.pieces()[mode].size)

    def resumed(self) -> None:
        self.book.close()
        self._clean()
        self.picture, self.earned, self.fresh, self.shown, self.clue = None, "", False, 0, None    # 上一題的不能留在這一題上
        self.recorded = False
        if self.mural is not None:
            self.book.mural = self.mural.key

    def started(self) -> bool:
        return any(self.game.marks) or self.game.hinted

    def progress_note(self) -> str:
        g = self.game
        name = f"{self.mural.name}第 {int(self.mode[-1]) + 1} 塊" if self.mural else self.title()
        return f"{name}，已塗 {g.marks.count(1)}/{sum(map(bool, g.solution))} 格"

    def start(self, mode: str) -> None:
        self.book.close()
        if self.on_today(mode):
            self.render()
            return
        if self.change_mode(mode):
            return
        self._open(mode, self._today().isoformat() if mode in ("d10", "d15") else "")

    def open_day(self, day: date) -> None:
        """月曆上點了一天：今天的就是每日一題，以前的另外開一格，不會蓋掉今天的。"""
        size = self.book.size
        if day == self._today():
            self.start(f"d{size}")
            return
        self.save_progress()
        self.book.close()
        mode, key = f"p{size}", day.isoformat()
        if (self.mode, self.day) == (mode, key) or self.resume_day(mode, key):
            self.render()
            return
        self._open(mode, key)

    def _open(self, mode: str, day: str) -> None:
        self.opening(mode, day)
        self.mode, self.day = mode, day
        if self.mural is not None:
            self.book.mural = self.mural.key
        size = 15 if mode.endswith("15") else 10
        self._clean()
        self.game = nonogram.Game(*self._puzzle(size))
        self.picture, self.earned, self.fresh, self.shown, self.clue = None, "", False, 0, None
        self.start_clock()
        self.recorded = False
        self.render()
        self._tick()

    def _puzzle(self, size: int) -> tuple:
        if self.mural is not None:
            return nonogram_pictures.pieces()[self.mode].puzzle()
        if self.day:
            return nonogram_pictures.daily(self.day, size).puzzle()
        today = {nonogram_pictures.daily(self.today_text(), n).key for n in (10, 15)}      # 今天的每日一題不先說出來
        now = nonogram_pictures.find(self.game.solution) if hasattr(self, "game") else None
        picture = nonogram_pictures.another(size, self.rng, self.store.pictures("nonogram"), today | ({now.key} if now else set()))
        return picture.puzzle() if picture else nonogram.generate(size, random.Random(self.rng.randrange(1 << 30)))

    def _geom(self) -> tuple:
        g = self.game
        clue_w = 26 * max(len(r) for r in g.rows) + 10
        clue_h = 24 * max(len(c) for c in g.cols) + 10
        cell = min((AREA - clue_w) / g.w, (AREA - clue_h) / g.h)
        left, top = 24 + (584 - clue_w - g.w * cell) / 2, 20 + (596 - clue_h - g.h * cell) / 2
        return left + clue_w, top + clue_h, cell, clue_w, clue_h

    def _tick(self) -> None:
        if self.done_secs is None:
            txt = f"用時 {self.clock_text()}　塗錯 {self.game.mistakes} 次"
            if self.day and self.store.day_done("nonogram", self._day_key()) is not None:
                txt += "　（這一題已經完成過）"
            self.say(txt + self.extra_words())
            self.later(1000, self._tick)

    def _day_key(self) -> str:
        """月曆和每日時間記在哪一天：補做的跟當天做的記在同一格。"""
        return f"d{self.game.w}|{self.day}"

    def board(self) -> list[int]:
        return list(self.game.marks)

    def put_back(self, board: list[int]) -> None:
        self.game.marks, self.clue = board, None
        self._tick()

    def mark(self, i: int, mark: int) -> None:
        g = self.game
        if self.done_secs is not None:
            return
        self.remember()
        self.touch()
        if self.clue is not None:
            self.clue = None
            self._tick()
        old, new = g.marks[i], 0 if g.marks[i] == mark else mark    # 再點一次同樣的就取消
        self._brush, self._stroke, self._along = (old if new == 0 else 0, new), [i], 0
        g.set(i, new)
        self._check()
        self._shine([i])

    def _right(self, e) -> None:
        at = self._cell_at(e.x, e.y)
        if at is not None and not self.fx.active and not self.book.open:
            self.mark(at[0] * self.game.w + at[1], 2)

    def hint(self) -> None:
        """第一下說明看哪一排、為什麼；第二下幫你做。"""
        if self.done_secs is not None or self.looking_away():
            return
        self.touch()
        done: list[int] = []
        if self.clue is not None:
            self.remember()
            done = [self.clue[0]]
            self.game.hint()
            self.clue = None
        else:
            self.clue = self.game.why()
            self.game.hinted = True
        self._check()
        if self.clue is not None:
            self.cancel()                                  # 計時的字先停，讓你看完說明
            self.say(f"{self.clue[2]}　再按一次提示幫你做。")
        elif self.done_secs is None:
            self._tick()
        self._shine(done)

    def _shine(self, changed: list[int]) -> None:
        """剛改的格子讓哪一排全做對了：從那一格往兩邊輕輕亮一下。"""
        g = self.game
        if self.done_secs is not None or not any(g.marks[i] == 1 for i in changed):
            return
        cells: dict[int, int] = {}
        for i in changed:
            r, c = divmod(i, g.w)
            for line in (range(r * g.w, (r + 1) * g.w), range(c, g.h * g.w, g.w)):
                if g.right(line):
                    for j in line:
                        cells[j] = min(cells.get(j, 99), abs(j // g.w - r) + abs(j % g.w - c))
        self.glow.run(sorted(cells, key=lambda j: (cells[j], j)), lambda j: _GLOW_INK if g.marks[j] == 1 else _GLOW)

    def _check(self) -> None:
        g = self.game
        if g.solved and self.done_secs is None:
            self.done_secs = self.secs()
            self.cancel()
            self.glow.stop()
            self.picture = nonogram_pictures.pieces().get(self.mode) or nonogram_pictures.find(g.solution)
            self.fresh = self.picture is not None and self.store.collect("nonogram", self.picture.key, self.today_text())
            self.record("win")
            text = f"完成！用時 {self.clock_text()}"
            if self.day:
                self.store.mark_day("nonogram", self._day_key(), self.picture.key if self.picture else "")
            if g.hinted:
                text += "（用了提示，不列入最佳時間）"
            elif self.store.finish("nonogram", self._size_key(), self.done_secs,
                                   day=self._day_key() if self.day else ""):
                text += "　新紀錄！"
            self.render()
            self.say(text)
            self._colour()
            return
        self.render()

    def _size_key(self) -> str:
        """最快時間記在哪裡：大圖的一塊和隨機 10×10 算在一起，補做的算每日。"""
        return "r10" if self.mural is not None else f"d{self.game.w}" if self.day else self.mode

    def _colour(self) -> None:
        """從左上往右下，一條斜線一條斜線上色。"""
        picture, n = self.picture, self.game.w
        if picture is None or self.shown > 2 * n:
            return
        for r in range(max(0, self.shown - n + 1), min(n, self.shown + 1)):
            i = r * n + self.shown - r
            colour = picture.colour(i) or BLANK
            self.cv.itemconfigure(f"cell{i}", fill=colour, outline=colour)
            self.cv.itemconfigure(f"mark{i}", state="hidden")
        self.shown += 1
        self.later(28, self._colour)

    def end_fx(self, result: str, *, streak: int = 0, badges: Optional[list] = None, compact: bool = False) -> None:
        """有圖案時只撒彩帶，不蓋住圖；成就寫在右邊。"""
        if self.picture is None:
            super().end_fx(result, streak=streak, badges=badges, compact=compact)
            return
        self.earned = "、".join(badges or [])
        self._fx_token = self.game
        self.fx.show(result, title=" ", compact=True)

    def cell_colour(self, i: int) -> str:
        if self.game.marks[i] == 1:
            return _INK if self.game.solution[i] else _WRONG
        return _REST if i in self._rest else BLANK

    def render_scene(self) -> None:
        if self.book.open:
            self.book.draw()
            return
        cv, g = self.cv, self.game
        gx, gy, cell, clue_w, clue_h = self._geom()
        game_art.draw_panel(self, 24, 18, 584, 600, "#fffdf8", "#f8f1e1", "#d5c8ab")
        # 滑鼠所在的那一排：跟著移動，數格子不會看錯排
        cv.create_rectangle(gx - clue_w, gy, gx, gy + cell, fill="#efe2c4", outline="", tags="line-row", state="hidden")
        cv.create_rectangle(gx, gy - clue_h, gx + cell, gy, fill="#efe2c4", outline="", tags="line-col", state="hidden")
        rows, cols = [range(r * g.w, (r + 1) * g.w) for r in range(g.h)], [range(c, g.h * g.w, g.w) for c in range(g.w)]
        self._rest = {i for line in (*rows, *cols) if g.right(line) for i in line}
        for lines, clues in ((rows, g.rows), (cols, g.cols)):
            for at, (line, clue) in enumerate(zip(lines, clues, strict=True)):
                done, middle = g.numbers_done(clue, line), at * cell + cell / 2
                for k, (n, faint) in enumerate(zip(reversed(clue), reversed(done), strict=True)):
                    x, y = (gx - 16 - k * 22, gy + middle) if lines is rows else (gx + middle, gy - 14 - k * 22)
                    cv.create_text(x, y, text=str(n), fill="#bdb5a4" if faint else "#3e3a33", font=(FONT, self.fs(12.5), "bold"))
        for i, m in enumerate(g.marks):
            r, c = divmod(i, g.w)
            x, y = gx + c * cell, gy + r * cell
            wrong = m == 1 and not g.solution[i]
            if self.picture is not None and r + c < self.shown:
                colour = self.picture.colour(i) or BLANK
                cv.create_rectangle(x, y, x + cell, y + cell, fill=colour, outline=colour, tags=f"cell{i}")
                continue
            cv.create_rectangle(x, y, x + cell, y + cell, fill=self.cell_colour(i), outline="#d6ccb8", tags=f"cell{i}")
            if m == 1:                                                                 # 左上一道光，看起來是一塊一塊的
                cv.create_line([x + 2, y + cell - 3, x + 2, y + 2, x + cell - 3, y + 2], fill="#e06a5c" if wrong else "#6b635a", width=1, tags=f"mark{i}")
            if m == 2:
                d = cell * .28
                cv.create_line(x + d, y + d, x + cell - d, y + cell - d, fill="#9e9583", width=2, tags=f"mark{i}")
                cv.create_line(x + d, y + cell - d, x + cell - d, y + d, fill="#9e9583", width=2, tags=f"mark{i}")
            self.hit(x, y, x + cell, y + cell, lambda i=i: self.mark(i, 1))
        for k in range(0, g.w + 1, 5 if self.picture is None else g.w):               # 圖完成了，只留外框
            cv.create_line(gx + k * cell, gy, gx + k * cell, gy + g.h * cell, fill="#5d554a", width=2)
        for k in range(0, g.h + 1, 5 if self.picture is None else g.h):
            cv.create_line(gx, gy + k * cell, gx + g.w * cell, gy + k * cell, fill="#5d554a", width=2)
        if self.clue is not None:
            r, c = divmod(self.clue[0], g.w)
            cv.create_rectangle(gx + c * cell + 2, gy + r * cell + 2, gx + (c + 1) * cell - 2, gy + (r + 1) * cell - 2, outline="#c98a1b", width=3)
        px = 652
        game_table.heading(self, px, 48, "題目")
        if self.mode in PAST:
            cv.create_text(px + 264, 48, text=f"補做 {int(self.day[5:7])} 月 {int(self.day[8:])} 日", anchor="e", fill="#8a5a14", font=(FONT, self.fs(11), "bold"))
        for k, (mid, name) in enumerate(MODES):
            game_table.button(self, px + (k % 2) * 136, 68 + (k // 2) * 48, 128, 40, name, lambda mid=mid: self.start(mid), on=mid == self.mode)
        if self.mural is not None:
            nonogram_mural.corner(self.book, px, 420)
        else:
            self.book.corner(px, 428)
        if self.picture is not None:
            self._result(px)
            return
        game_table.heading(self, px, 200, "進度")
        want, have = sum(map(bool, g.solution)), sum(1 for m, s in zip(g.marks, g.solution, strict=True) if m == 1 and s)
        cv.create_rectangle(px, 222, px + 264, 232, fill="#e6dac0", outline="")
        if have:
            cv.create_rectangle(px, 222, px + 264 * have / want, 232, fill="#7a5a48", outline="")
        cv.create_text(px, 252, text=f"塗了 {have} 格，共 {want} 格", anchor="w", fill="#6d6457", font=(FONT, self.fs(11.5)))
        first = not self.store.pictures("nonogram")                                    # 還沒畫出第一張：先說數字是什麼意思
        game_table.heading(self, px, 286 if first else 316, "怎麼看數字" if first else "玩法")
        cv.create_text(px, 304 if first else 336, text=self._first_words() if first else
                       "左鍵塗黑，右鍵打叉，再點一次取消。\n按住拖可以一次塗一整段，不會歪掉。\n做完的數字會變淡。", anchor="nw", fill="#6d6457",
                       font=(FONT, self.fs(11.5)))
        self._best(px, 274)

    def _first_words(self) -> str:
        """拿這一題自己的數字當例子。"""
        lines = [*self.game.rows, *self.game.cols]
        ones, twos = [line for line in lines if len(line) == 1], [line for line in lines if len(line) == 2]
        out = [f"「{max(ones)[0]}」是那一排有 {max(ones)[0]} 格連在一起。"] if ones else []
        out += [f"「{twos[0][0]} {twos[0][1]}」是先 {twos[0][0]} 格，隔開，再 {twos[0][1]} 格。"] if twos else []
        return "\n".join([*(out or ["數字是連在一起的有幾格，照順序。"]), "左鍵塗黑，右鍵打叉表示空的。", "從數字最大的那一排開始最好找。"])

    def _best(self, px: float, y: float) -> None:
        best = self.store.best("nonogram", self._size_key())
        if best:
            self.cv.create_text(px, y, anchor="w", text=f"這個大小最快 {int(best) // 60}:{int(best) % 60:02d}", fill="#6d6457", font=(FONT, self.fs(11.5)))

    def _result(self, px: float) -> None:
        """解完了：這是什麼、有沒有新的，和下一題。"""
        cv, picture, mural = self.cv, self.picture, self.mural
        left = mural.missing(self.store.pictures("nonogram")) if mural else []
        game_table.heading(self, px, 200, "原來是")
        cv.create_text(px, 236, text=picture.name if picture else "", anchor="w", fill="#3e3a33", font=(FONT, self.fs(21), "bold"))
        cv.create_text(px, 270, text=(f"第 {int(self.mode[-1]) + 1} 塊好了，還有 {len(left)} 塊" if left else "六塊都拼好了，小窩可以掛這張") if mural
                       else "第一次畫出來，收進畫冊了" if self.fresh else "畫冊裡已經有這一張", anchor="w", fill="#6d6457", font=(FONT, self.fs(11.5)))
        if self.earned:
            cv.create_text(px, 292, text=self.earned, anchor="w", width=264, fill="#8a5a14", font=(FONT, self.fs(11.5), "bold"))
        else:
            self._best(px, 292)
        game_table.button(self, px, 326, 264, 44, self.FX_AGAIN if mural is None else "拼下一塊" if left else "看整張圖", self.fx_again, on=True)

    def scene_ready(self) -> None:
        self._line_up(*self._mouse)

    # ── 滑鼠 ──
    def _cell_at(self, px: float, py: float) -> Optional[tuple[int, int]]:
        gx, gy, cell, _cw, _ch = self._geom()
        c, r = int(((px - self.ox) / self.s - gx) // cell), int(((py - self.oy) / self.s - gy) // cell)
        return (r, c) if 0 <= r < self.game.h and 0 <= c < self.game.w else None

    def _moved(self, event: Any) -> None:
        self._mouse = event.x, event.y
        self._line_up(event.x, event.y)

    def _line_up(self, px: float, py: float) -> None:
        """把滑鼠所在那一排的數字標出來。"""
        if self.book.open:
            return
        at = self._cell_at(px, py) if px >= 0 and self.done_secs is None else None
        gx, gy, cell, clue_w, clue_h = self._geom()
        for tag, box in (("line-row", at and (gx - clue_w, gy + at[0] * cell, gx, gy + (at[0] + 1) * cell)),
                         ("line-col", at and (gx + at[1] * cell, gy - clue_h, gx + (at[1] + 1) * cell, gy))):
            if box:
                self.cv.coords(tag, *(v * self.s + (self.oy if k % 2 else self.ox) for k, v in enumerate(box)))
            self.cv.itemconfigure(tag, state="normal" if box else "hidden")

    def _drag(self, event: Any, mark: int) -> None:
        """按住拖過去：跟第一格做一樣的事（塗、打叉或取消），不會改到已經做了別種記號的格子。

        第二格決定是橫的還是直的，之後只沿著那一排走；滑鼠動得快、跳過幾格時中間的一起補上。"""
        self._moved(event)
        if self._brush is None or not self._stroke or self.done_secs is not None or self.fx.active or self.looking_away():
            return
        g, start = self.game, self._stroke[0]
        row, col = divmod(start, g.w)
        r, c = self._near(event.x, event.y)
        if not self._along:
            if (r, c) == (row, col):
                return
            self._along = 1 if abs(c - col) >= abs(r - row) else -1
        last, end = self._stroke[-1], row * g.w + c if self._along == 1 else r * g.w + col
        step = 1 if self._along == 1 else g.w
        new = [i for i in range(last, end, step if end > last else -step)][1:] + [end] if end != last else []
        old, to = self._brush
        changed = [i for i in new if g.marks[i] == old]
        for i in changed:
            g.set(i, to)
        self._stroke += new
        if changed:
            self._check()
            if to == 1:
                self._shine(changed)
        if self.done_secs is None and new:
            self._count(end, abs(end - start) // step + 1)

    def _near(self, px: float, py: float) -> tuple[int, int]:
        """滑鼠在哪一格；拖到盤面外面就算最邊邊那一格。"""
        gx, gy, cell, _cw, _ch = self._geom()
        c, r = ((px - self.ox) / self.s - gx) // cell, ((py - self.oy) / self.s - gy) // cell
        return int(min(max(r, 0), self.game.h - 1)), int(min(max(c, 0), self.game.w - 1))

    def _count(self, i: int, many: int) -> None:
        """拖到的那一格旁邊寫這一次一共幾格，不用回頭數。"""
        self.cv.delete("run")
        if many < 2:
            return
        gx, gy, cell, _cw, _ch = self._geom()
        r, c = divmod(i, self.game.w)
        x, y = self.ox + (gx + (c + .5) * cell) * self.s, self.oy + (gy + (r + .5) * cell - max(cell, 30)) * self.s
        half = 13 * self.s
        self.cv.create_rectangle(x - half, y - half * .8, x + half, y + half * .8, fill="#fff6df", outline="#c9ab6b", tags="run")
        self.cv.create_text(x, y, text=str(many), fill="#6b4f1d", font=(FONT, self.fs(11.5), "bold"), tags="run")
