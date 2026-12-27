"""象棋視窗裡的每日殘局：紅先，一到三步將死；右邊是進度和月曆，舊的隨時可以補（使用者 2026-12-27）。

題目和判斷在 `xiangqi_puzzles`、`xiangqi_mate`。棋盤由象棋視窗畫，這裡管走法、提示和右邊那一塊。
解開了哪幾天記在戰績檔的 `xiangqi_book`：{日期: {way: 殺法, hints: 用了幾次提示}}。
"""
from __future__ import annotations

import calendar
import logging
from datetime import date
from typing import Any

from .. import game_art, game_feats, game_records, game_table
from ..game_window import FONT
from . import xiangqi as xq, xiangqi_puzzles as puzzles
from .xiangqi_mate import Hunt

KEY = "xiangqi_book"
FIRST = date(2026, 12, 1)                                    # 月曆最早翻到這個月
REPLY_MS, SHOW_MS = 480, 900                                 # 黑方隔多久應、看解法時隔多久走一步
X, WIDE = 620, 272
_INK, _SOFT, _PALE, _GREEN, _RED = "#3b2f25", "#8a745a", "#c9bba4", "#3f6b4b", "#a3271f"
_DONE = ("#e6eee1", "#dbe7d5", "#9db797")
_DAY = ("#fffdf7", "#fbf3e2", "#d8c6a0")


def load(path: str) -> dict[str, dict]:
    rows = game_records._d((game_records._load(path) or {}).get(KEY))
    return {day: row for day, row in rows.items() if isinstance(row, dict)}


def add(path: str, day: str, way: str, hints: int) -> bool:
    """解開了這一天的；第一次才記，回傳是不是第一次。"""
    data = game_records._load(path)
    if data is None:                                         # 暫時讀不到：不能寫，以免蓋掉
        return False
    rows = game_records._d(data.get(KEY))
    if day in rows:
        return False
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, data | {KEY: rows | {day: {"way": way, "hints": hints}}})
    except Exception:  # noqa: BLE001 — 存不了不能影響遊戲
        logging.warning("[象棋殘局] 解開的紀錄寫入失敗", exc_info=True)
        return False
    return True


def next_day(done: dict, today: date) -> str:
    """接著解哪一天：最近一個還沒解的；都解完了就是昨天。"""
    days = [date.fromordinal(n).isoformat() for n in range(today.toordinal(), FIRST.toordinal() - 1, -1)]
    return next((day for day in days if day not in done), days[min(len(days) - 1, 1)])


class Play:
    """正在解的這一題。`line` 是走過的每一手：(走法, 吃掉的子)，紅黑輪流。"""

    def __init__(self, day: str) -> None:
        self.day, self.puzzle = day, puzzles.daily(date.fromisoformat(day))
        self.hunt = Hunt(self.puzzle.board)
        self.line: list[tuple] = []
        self.wrong = False                                   # 走錯了，黑方的應法擺在棋盤上，等你退回來
        self.solved = False

    @property
    def over(self) -> bool:
        return self.solved

    @property
    def board(self) -> list[int]:
        return self.hunt.b

    @property
    def left(self) -> int:
        """紅方還有幾步。"""
        return self.puzzle.steps - (len(self.line) + 1) // 2

    @property
    def my_turn(self) -> bool:
        return not self.solved and not self.wrong and len(self.line) % 2 == 0

    def push(self, mv: tuple) -> None:
        self.line.append((mv, self.hunt._go(mv)))

    def pop(self) -> None:
        self.hunt._back(*self.line.pop())

    def right(self, mv: tuple) -> bool:
        """紅方走這一步，剩下的步數裡還將得死嗎。"""
        if not self.line:
            return tuple(mv) == self.puzzle.key
        return mv in self.hunt.winners(xq.RED, self.left)

    def best(self) -> tuple:
        """這一步的答案。"""
        return self.hunt.winners(xq.RED, self.left)[0] if self.line else self.puzzle.key

    def reply(self) -> tuple | None:
        """紅方剛走完：黑方怎麼應。走對了是最頑強的一步，走錯了是能逃掉的一步。"""
        if len(self.line) == 1 and self.line[0][0] == self.puzzle.key:
            return self.puzzle.reply
        if self.left and self.hunt.lost(xq.BLACK, self.left):
            return puzzles.answer(self.hunt, self.left)
        if self.left:
            return self.hunt._good[xq.BLACK, self.left]
        moves = xq.legal_moves(self.board, xq.BLACK)
        return max(moves, key=lambda mv: abs(self.board[mv[1]])) if moves else None


class Endgame:
    def __init__(self, window: Any, day: str, moves: list | None = None, hints: int = 0) -> None:
        self.w, self.play = window, Play(day)
        self.hints = hints
        self.told = 0                                        # 這一步的提示說到第幾段
        self.sel: int | None = None
        self.showing = False                                 # 正在看解法
        self.way = ""
        self.month = date.fromisoformat(day).replace(day=1)
        self.done = load(window.records_path)
        for mv in moves or ():
            if tuple(mv) not in xq.legal_moves(self.play.board, xq.BLACK if len(self.play.line) % 2 else xq.RED):
                raise ValueError("棋步對不上")
            self.play.push(tuple(mv))
        if self.play.left < 1 or not self.play.my_turn:
            raise ValueError("棋步對不上")

    # ── 進度 ──
    def progress(self) -> dict | None:
        play = self.play
        if play.solved or self.showing or not play.line:
            return None
        kept = play.line[:len(play.line) - (2 if play.wrong else len(play.line) % 2)]      # 走錯的、黑方還沒應的不留
        return {"day": play.day, "moves": [list(mv) for mv, _taken in kept], "hints": self.hints} if kept else None

    # ── 走棋 ──
    def start(self) -> None:
        self.w.say(f"紅先，{puzzles.COUNT[self.play.puzzle.steps - 1]}步將死。不限時間。")

    def click(self, i: int) -> None:
        play, w = self.play, self.w
        if self.showing or play.solved:
            return
        if play.wrong:
            self.take_back()
            return
        if not play.my_turn:
            return
        if self.sel is not None and (self.sel, i) in xq.legal_moves(play.board, xq.RED):
            self.move((self.sel, i))
            return
        if self.sel is not None and (why := xq.why_not(play.board, (self.sel, i))):
            w.say(why)
            return
        self.sel = i if play.board[i] > 0 else None
        w.render()

    def move(self, mv: tuple) -> None:
        play, w = self.play, self.w
        text, good = xq.notation(play.board, mv), play.right(mv)
        play.push(mv)
        self.sel, self.told = None, 0
        w.touch()
        if good and play.hunt.stuck(xq.BLACK):
            self._finish()
            return
        w.render()
        w.say(f"{text}，黑方想一下…")
        w.later(SHOW_MS if self.showing else REPLY_MS, lambda: self._reply(good))

    def _reply(self, good: bool) -> None:
        play, w = self.play, self.w
        mv = play.reply()
        if mv is None:
            return
        text, last = xq.notation(play.board, mv), not play.left
        play.push(mv)
        play.wrong = not good
        w.render()
        if self.showing:
            w.say(f"黑方{text}。")
            w.later(SHOW_MS, self._show_next)
        elif good:
            w.say(f"對。黑方{text}，還有{puzzles.COUNT[play.left - 1]}步。")
        else:
            w.say(f"黑方{text}，{'還沒將死' if last else f'{puzzles.COUNT[play.puzzle.steps - 1]}步之內就將不死了'}。點棋盤退回去再想。")

    def take_back(self) -> None:
        """退一步；走錯的時候是退回走錯之前。"""
        play, w = self.play, self.w
        if self.showing or play.solved or not play.line:
            return
        w.cancel()
        wrong = play.wrong
        play.pop()
        while len(play.line) % 2:
            play.pop()
        play.wrong, self.sel, self.told = False, None, 0
        w.render()
        w.say("再想想。看不出來可以按提示。" if wrong else "退一步了。")

    def again(self) -> None:
        """從頭來。"""
        self.w.cancel()
        self.w.fx.dismiss()
        self.play = self.w.game = Play(self.play.day)
        self.sel, self.told, self.showing, self.way = None, 0, False, ""
        self.w.render()
        self.start()

    def _finish(self) -> None:
        play, w = self.play, self.w
        self.way = puzzles.way(play.board)
        play.solved = True
        if self.showing:
            self.showing = False
            w.render()
            w.say("這就是解法。按「重來」自己走一次，就算解開。" if play.day not in self.done else "這就是解法。")
            return
        new = self.way in puzzles.WAYS and self.way not in self.ways()
        if add(w.records_path, play.day, self.way, self.hints):
            self.done = load(w.records_path)
            from .. import fun_events
            fun_events.emit("xiangqi", result="win", counted=not self.hints)
        w.render()
        w.say(f"將死了，{len(play.line) // 2 + 1} 步。" + (f"這一招叫「{self.way}」。" if self.way in puzzles.WAYS else ""))
        w.end_fx("win", badges=([f"新殺法：{self.way}"] if new else []) + game_feats.settle(w, "solved"))

    # ── 提示、解法 ──
    def hint(self) -> None:
        """第一下：動哪一顆。第二下：走到哪裡。"""
        play, w = self.play, self.w
        if self.showing or play.solved:
            return
        if play.wrong:
            self.take_back()
        if not play.my_turn or self.told == 2:
            return
        mv = play.best()
        if self.told == 0:
            self.hints += 1
            quiet = not play.hunt._checks(xq.RED, mv)
            w.say(f"看綠圈的{xq.NAMES[xq.RED][play.board[mv[0]]]}{'，這一步先不將軍' if quiet else ''}。再按一次提示會說走到哪裡。")
        else:
            w.say(f"走「{xq.notation(play.board, mv)}」。")
        self.told += 1
        self.sel = None
        w.render()

    def show(self) -> None:
        """從頭把解法走一遍。"""
        self.again()
        self.showing = True
        self.hints += 1
        self.w.render()
        self.w.say("看一遍解法。")
        self.w.later(SHOW_MS, self._show_next)

    def _show_next(self) -> None:
        self.move(self.play.best())

    # ── 換一天 ──
    def ways(self) -> list[str]:
        """用過哪些有名字的殺法。"""
        used = {row.get("way") for row in self.done.values()}
        return [name for name in puzzles.WAYS if name in used]

    def turn_month(self, step: int) -> None:
        months = self.month.year * 12 + self.month.month - 1 + step
        self.month = date(months // 12, months % 12 + 1, 1)
        self.w.render()

    # ── 畫面 ──
    def draw(self) -> None:
        play, w = self.play, self.w
        last = play.line[-1][0] if play.line else None
        targets = [t for f, t in xq.legal_moves(play.board, xq.RED) if f == self.sel] if self.sel is not None else []
        checked = xq.BLACK if play.line and not play.my_turn else xq.RED
        w.draw_board(play.board, last=last, sel=self.sel, targets=targets, check=checked)
        if self.told and play.my_turn:
            mv = play.best()
            if self.told == 1:
                w.ring(mv[0], "#2e7d32")
            else:
                w.arrow(mv, "#2e7d32")
        self._panel()

    def _panel(self) -> None:
        w, play = self.w, self.play
        cv, day = w.cv, date.fromisoformat(play.day)
        game_art.draw_panel(w, X - 20, 16, WIDE + 40, 604)
        when = f"{day.month} 月 {day.day} 日　星期{'一二三四五六日'[day.weekday()]}"
        cv.create_text(X, 46, text=when, anchor="w", fill=_SOFT, font=(FONT, w.fs(10.5)))
        cv.create_text(X, 76, text=f"紅先，{puzzles.COUNT[play.puzzle.steps - 1]}步將死", anchor="w", fill=_INK, font=(FONT, w.fs(17), "bold"))
        y = 112.0
        for n in range(play.puzzle.steps):
            self._step(X, y + n * 30, n)
        y += play.puzzle.steps * 30 + 6
        if play.solved:
            if self.way in puzzles.WAYS:
                cv.create_text(X, y, text=self.way, anchor="w", fill=_RED, font=(FONT, w.fs(14), "bold"))
                cv.create_text(X, y + 16, text=game_table.wrap(w, puzzles.WAYS[self.way], 10.5, WIDE), anchor="nw", fill=_INK, font=(FONT, w.fs(10.5)))
            else:
                cv.create_text(X, y, text=self.way, anchor="w", fill=_INK, font=(FONT, w.fs(12), "bold"))
        elif not self.showing:
            game_table.button(w, X, 222, 104, 34, "看解法", self.show, size=10)
        self._calendar(282)
        ways = self.ways()
        cv.create_line(X, 552, X + WIDE, 552, fill="#dccdaa")
        cv.create_text(X, 570, text=f"用過的殺法　{len(ways)}／{len(puzzles.WAYS)}", anchor="w", fill=_INK, font=(FONT, w.fs(10.5), "bold"))
        cv.create_text(X, 582, text=game_table.wrap(w, "、".join(ways) or "解開一題，那一招的名字會記在這裡。", 9.5, WIDE), anchor="nw", fill=_SOFT, font=(FONT, w.fs(9.5)))

    def _step(self, x: float, y: float, n: int) -> None:
        """第 n 回合：紅方怎麼走、黑方怎麼應。"""
        cv, w, play = self.w.cv, self.w, self.play
        moves = self._written()[n * 2:n * 2 + 2]
        now = n == len(play.line) // 2 and play.my_turn
        cv.create_oval(x, y - 9, x + 18, y + 9, fill="#96745f" if moves else "", outline="#96745f" if moves or now else _PALE, width=max(1, round(1.5 * w.s)))
        cv.create_text(x + 9, y, text=str(n + 1), fill="#ffffff" if moves else _INK if now else _PALE, font=(FONT, w.fs(9), "bold"))
        for text, at, ink in zip(moves, (x + 34, x + 146), (_RED, "#2b2420"), strict=False):
            cv.create_text(at, y, text=text, anchor="w", fill=ink, font=(FONT, w.fs(11.5), "bold" if ink == _RED else "normal"))
        if now:
            cv.create_text(x + 34, y, text="輪到你", anchor="w", fill=_SOFT, font=(FONT, w.fs(10.5)))

    def _written(self) -> list[str]:
        board, out = list(self.play.puzzle.board), []
        for mv, _taken in self.play.line:
            out.append(xq.notation(board, mv))
            board = xq.apply(board, mv)
        return out

    def _calendar(self, y: float) -> None:
        w, month, today = self.w, self.month, self.w.today()
        cv = w.cv
        cv.create_line(X, y - 14, X + WIDE, y - 14, fill="#dccdaa")
        solved = sum(day.startswith(f"{month:%Y-%m}") for day in self.done)
        cv.create_text(X, y + 8, text=f"{month.year} 年 {month.month} 月", anchor="w", fill=_INK, font=(FONT, w.fs(11), "bold"))
        cv.create_text(X + 104, y + 8, text=f"解開 {solved} 題", anchor="w", fill=_SOFT, font=(FONT, w.fs(9.5)))
        for x, name, step, on in ((X + WIDE - 62, "‹", -1, month > FIRST), (X + WIDE - 28, "›", 1, (month.year, month.month) < (today.year, today.month))):
            game_table.button(w, x, y - 5, 28, 26, name, (lambda step=step: self.turn_month(step)) if on else None, size=12)
        wide, tall = WIDE / 7, 32
        for n, name in enumerate("一二三四五六日"):
            cv.create_text(X + (n + .5) * wide, y + 36, text=name, fill=_SOFT, font=(FONT, w.fs(9)))
        first, days = calendar.monthrange(month.year, month.month)
        for number in range(1, days + 1):
            day = month.replace(day=number)
            row, place = divmod(first + number - 1, 7)
            self._day(X + place * wide + 1.5, y + 48 + row * tall, wide - 3, tall - 3, day, today)

    def _day(self, x: float, y: float, wide: float, tall: float, day: date, today: date) -> None:
        w, key = self.w, day.isoformat()
        done, here = key in self.done, key == self.play.day
        if day > today:
            w.cv.create_text(x + wide / 2, y + tall / 2, text=str(day.day), fill=_PALE, font=(FONT, w.fs(10)))
            return
        tone = _DONE if done else _DAY
        game_table.button(w, x, y, wide, tall, "", None if here else lambda: w.open_day(key), tone=game_table.Tone(tone, tone, _INK))
        w.cv.create_text(x + (wide * .34 if done else wide / 2), y + tall / 2, text=str(day.day), fill=_INK, font=(FONT, w.fs(10), "bold" if day == today else "normal"))
        if done:                                                 # 打勾：不只靠顏色分
            left, top = x + wide * .66, y + tall * .5
            w.cv.create_line(left, top, left + 3, top + 4, left + 9, top - 5, fill=_GREEN, width=max(2, round(2 * w.s)))
        if here:
            w.cv.create_rectangle(x - .5, y - .5, x + wide + .5, y + tall + .5, outline="#7a5a48", width=max(2, round(2 * w.s)))
