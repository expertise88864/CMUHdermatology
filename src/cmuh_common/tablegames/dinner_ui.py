"""小蟎晚宴的視窗：左邊是 16 個座位，右邊是案子、進度和提示。規則在 `dinner`。

點一位還不知道的，座位上就出現「偷吃了／沒偷吃」；滑過說過的話，說到的座位會亮框。數字鍵 1、2 和方向鍵也可以。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from datetime import date
from functools import partial
from typing import Any

from .. import cardart, game_art, game_feats, game_records, game_table
from ..game_saves import _store, saved
from ..game_window import FONT, ScaledGameWindow
from . import dinner, dinner_book, puzzle_month

_INK, _SOFT, _QUIET, _GOLD = "#3b2f25", "#8a7460", "#b9a98f", "#d99a1c"
_UNKNOWN = ("#fffdf7", "#fbf3e2", "#cdb88f")
_ATE = ("#f7e2da", "#f1d3c9", "#b8604e")
_NOT = ("#e6eee1", "#dae7d4", "#7d9f79")
_CARD_W, _CARD_H, _GAP, _LEFT, _TOP = 190, 160, 9, 62, 50
_PANEL = _LEFT + 4 * (_CARD_W + _GAP) + 13
_HATS = ("beanie", "party", "grad", "straw", "crown")
_WEAR = {"hat": "帽子", "glasses": "眼鏡", "scarf": "圍巾"}


def _mite(variety: str, wear: str, seat: int, mood: str, k: int) -> Any:
    def make() -> Any:
        from PIL import Image

        from ..desk_pet import catalog, nest, sprites
        look = sprites.Look(catalog.ADULT, variety, mood, hat=_HATS[seat % len(_HATS)] if wear == "hat" else "", acc=wear if wear in ("glasses", "scarf") else "")
        image = nest.cells(look)
        return image.resize((image.width * k, image.height * k), Image.Resampling.NEAREST)
    return game_art._cached("dinner", make, variety, wear, seat, mood, k)


class DinnerWindow(ScaledGameWindow):
    FX_TITLES = {"win": "破案了！"}
    FX_AGAIN = "再來一件"
    FX_AGAIN_METHOD = "another"
    W, H = 1160, 750
    BG = "#5b4030"
    FELT = "wood"
    MORE = True
    game: dinner.Play

    def __init__(self, root: Any, *, records_path: str, today: Callable[[], date] = date.today) -> None:
        super().__init__(root, title="小蟎晚宴", game_id="dinner", records_path=records_path)
        self._today = today
        self.level, self.hints, self.pick, self.look, self.newest = "normal", 0, -1, -1, -1
        self.told: dinner.Hint | None = None                          # 現在的提示
        self.said_who = False                                         # 提示說到第二段了
        self.marked: tuple[int, ...] = ()
        self.reading = False
        self.month = today().replace(day=1)
        self.button("提示", self.hint)
        self.button("換一件", self.another)
        for key, step in (("<Left>", -1), ("<Right>", 1), ("<Up>", -dinner.SIDE), ("<Down>", dinner.SIDE)):
            self.win.bind(key, lambda _e, step=step: self.move(step))
        self.win.bind("1", lambda _e: self.answer(True))
        self.win.bind("2", lambda _e: self.answer(False))
        self.win.bind("<F2>", lambda _e: self.another())
        if today().isoformat() in dinner_book.load(records_path):      # 今天的破了：直接多玩一件
            self.another(dinner.daily_level(today()))
        else:
            self.open_day(today())

    def fill_more(self, menu: Any) -> None:
        menu.add_command(label="今天的案子", command=self.play_daily)
        for level, name in dinner.LEVELS.items():
            menu.add_command(label=f"換一件：{name}", command=partial(self.another, level))
        menu.add_separator()
        menu.add_command(label="回到案子" if self.reading else "案件簿", command=self.toggle_book)
        menu.add_command(label="規則", command=lambda: self.show_text("小蟎晚宴", dinner.RULES))

    # ── 開案 ──
    def _open(self, key: str, level: str, known: tuple[int, ...] = (), hints: int = 0) -> None:
        self.stop_turn()
        self.key, self.level, self.hints = key, level, hints
        self.game = dinner.Play(dinner.make(key, level), known)
        self.recorded, self.reading = False, False
        self.learning = len(dinner_book.load(self.records_path)) < 3          # 前幾件還會寫怎麼玩
        self.pick = self.look = self.newest = -1
        self._forget()
        self.say(f"大家說的都是真話。先看已經認出來的 {len(self.game.known)} 位說了什麼。")
        self.render()

    @property
    def dated(self) -> bool:
        """某一天的案子（不是多玩的）。"""
        return self.key[:1].isdigit()

    def open_day(self, day: date) -> None:
        self.save_progress()
        key = day.isoformat()
        if not self.load_slot(self._slot_of(key)):
            self._open(key, dinner.daily_level(day))

    def _slot_of(self, key: str) -> str:
        """今天的案子一格，以前的每一天各一格：翻舊案子不會動到今天的進度。"""
        return "dinner:daily" if key == self._today().isoformat() else f"dinner:{key}"

    def load_slot(self, slot: str, row: dict | None = None) -> bool:
        """「今天」那一格裡是前幾天的（隔天才打開）：搬到那一天自己的格子，不當成今天的。"""
        row = row or (dict(saved(self._saves)).get(slot) if self._saves else None)
        key = str(row["state"].get("key", "")) if row else ""
        if row and slot == "dinner:daily" and key != self._today().isoformat():
            if self._slot_of(key) in dict(saved(self._saves)) or _store(self._saves, self._slot_of(key), row | {"state": row["state"] | {"day": ""}}):
                _store(self._saves, slot, None)
            return False
        return super().load_slot(slot, row)

    def play_daily(self) -> None:
        if self.key != self._today().isoformat():
            self.open_day(self._today())
        elif self.reading:
            self.toggle_book()

    def another(self, level: str = "") -> None:
        """多玩一件，跟今天的案子分開；做到一半的那件，在新的一件動過之前都回得去。"""
        self.save_progress()
        self.set_aside()
        self._open(f"new-{random.randrange(10**9)}", level or self.level)

    def back(self) -> None:
        self.bring_back()

    # ── 進度 ──
    def save_slot(self) -> str:
        return self._slot_of(self.key) if self.dated else "dinner:more"

    def progress(self) -> dict | None:
        if self._touched is not self.game or self.game.solved or len(self.game.known) == len(self.game.case.start):
            return None
        return {"key": self.key, "level": self.level, "known": list(self.game.known), "hints": self.hints, "day": self.key if self.save_slot() == "dinner:daily" else ""}

    def progress_note(self) -> str:
        return f"{self.game.case.food}，認出 {len(self.game.known)} 位"

    def finished(self) -> bool:
        return self.game.solved

    def restore(self, state: dict) -> None:
        key, level, known = str(state["key"]), state["level"], state["known"]
        if level not in dinner.LEVELS or not all(isinstance(s, int) and 0 <= s < dinner.SEATS for s in known) or len(set(known)) != len(known):
            raise ValueError("看不懂的進度")
        self._open(key, level, tuple(known), int(state["hints"]))
        self._touched = self.game

    # ── 動作 ──
    def _forget(self) -> None:
        self.told, self.said_who, self.marked = None, False, ()

    def choose(self, seat: int) -> None:
        if seat in self.game.known:
            self.look, self.pick = -1 if self.look == seat else seat, -1
        else:
            self.pick, self.look = -1 if self.pick == seat else seat, -1
        self.render()

    def move(self, step: int) -> None:
        """方向鍵：移到那個方向的下一個座位。"""
        if self.reading or self.fx.active:
            return
        now = self.pick if self.pick >= 0 else self.look
        if now < 0:
            now = next((s for s in range(dinner.SEATS) if s not in self.game.known), 0)
        elif abs(step) == 1:
            now = now // dinner.SIDE * dinner.SIDE + (now + step) % dinner.SIDE
        else:
            now = (now + step) % dinner.SEATS
        self.pick, self.look = (-1, now) if now in self.game.known else (now, -1)
        self.render()

    def answer(self, ate: bool) -> None:
        seat, play = self.pick, self.game
        if seat < 0 or self.reading or self.fx.active:
            return
        self.touch()
        self._aside = None                                            # 新的這件動過了，就不再回到上一件
        name, because = play.case.names[seat], play.because(seat) if seat in play.ready() else ()
        result = play.answer(seat, ate)
        if result == "unsure":
            self.say(f"還看不出來：照現在的線索，{name}偷吃或沒偷吃都說得通。")
            self.render()
            return
        self._forget()
        if result == "wrong":
            self.marked = because
            self.say(f"這樣和{self._who(because)}說的話對不起來。再看一次亮框的那{'一句' if len(because) == 1 else '幾句'}。")
            self.render()
            return
        self.newest, self.pick, self.look = seat, -1, -1
        if play.solved:
            self._solved()
        else:
            self.say(f"對，{name}{'偷吃了' if ate else '沒偷吃'}。" + (f"聽聽看{name}怎麼說。" if play.case.clues[seat] else ""))
        self.render()

    def _who(self, seats: tuple[int, ...]) -> str:
        return "、".join(self.game.case.names[s] for s in seats)

    def _solved(self) -> None:
        case = self.game.case
        self.say(f"偷吃{case.food}的一共 {sum(case.ate)} 位。{case.ending}")
        if self.recorded:
            return
        self.recorded = True
        if not self.dated or dinner_book.add(self.records_path, self.key, case, self.hints):      # 同一天的案子重看不重複記
            game_records.record(self.records_path, self.game_id, "win")
        self.end_fx("win", badges=game_feats.settle(self, "win"))

    def _fx_detail(self) -> str:
        case = self.game.case
        return f"偷吃{case.food}的一共 {sum(case.ate)} 位"

    def hint(self) -> None:
        """第一下：要把哪幾句合起來看。第二下：說出是哪一位。"""
        play = self.game
        if play.solved or self.reading:
            return
        self.touch()
        self._aside = None
        if self.told is not None and not self.said_who:
            told, self.said_who = self.told, True
            self.pick, self.look = told.seat, -1
            self.say(f"所以{play.case.names[told.seat]}一定{'偷吃了' if told.ate else '沒偷吃'}。")
        else:
            if self.told is None:
                self.told = play.hint()
                self.hints += 1
            if self.told is None:
                return
            self.marked = self.told.because
            self.say(f"看{self._who(self.marked)}說的話" + ("，合起來想。" if len(self.marked) > 1 else "。") + "再按一次提示會說出是哪一位。")
        self.render()

    # ── 案件簿 ──
    def toggle_book(self) -> None:
        self.reading = not self.reading
        self.month = self._today().replace(day=1)
        self.fx.dismiss()
        self.render()

    def turn_page(self, step: int) -> None:
        self.month = puzzle_month.turned(self.month, step)
        self.render()

    # ── 畫面 ──
    def _at(self, seat: int) -> tuple[float, float]:
        return _LEFT + seat % dinner.SIDE * (_CARD_W + _GAP), _TOP + seat // dinner.SIDE * (_CARD_H + _GAP)

    def render_scene(self) -> None:
        if self.reading:
            dinner_book.draw(self, self.month, self._today())
            return
        for n in range(dinner.SIDE):
            for text, x, y in ((dinner.COLUMNS[n], self._at(n)[0] + _CARD_W / 2, _TOP - 18), (dinner.ROWS[n], _LEFT - 30, self._at(n * dinner.SIDE)[1] + _CARD_H / 2)):
                self.cv.create_text(x, y, text=text, fill="#ecdcc2", font=(FONT, self.fs(10.5)))
        for seat in range(dinner.SEATS):
            self._seat(seat)
        for seat in self.game.known:
            self._pointer(seat)
        self._panel()

    def _seat(self, seat: int) -> None:
        play, cv = self.game, self.cv
        case, (x, y) = play.case, self._at(seat)
        known, ate = seat in play.known, case.ate[seat]
        game_art.draw_panel(self, x, y, _CARD_W, _CARD_H, *(_UNKNOWN if not known else _ATE if ate else _NOT))
        mood = "normal" if not known else "wow" if ate and seat == self.newest else "happy" if ate else "normal"
        try:
            image = _mite(case.varieties[seat], case.wears[seat], seat, mood, max(1, round(2.8 * self.s)))
            cardart.draw_centred(self, x + 52, y + 73 - image.height / self.s / 2, image)
        except ImportError:                                           # 沒有 Pillow：只有字
            pass
        cv.create_text(x + 106, y + 23, text=case.names[seat], anchor="w", fill=_INK, font=(FONT, self.fs(12), "bold"))
        cv.create_text(x + 106, y + 43, text=_WEAR.get(case.wears[seat], ""), anchor="w", fill=_SOFT, font=(FONT, self.fs(9)))
        if known:
            cv.create_text(x + 106, y + 64, text="偷吃" if ate else "沒偷吃", anchor="w", fill="#97402f" if ate else "#48704a", font=(FONT, self.fs(10), "bold"))
            used = play.used_up(seat)
            cv.create_text(x + 13, y + 84, text=game_table.wrap(self, case.says(seat), 11, _CARD_W - 24), anchor="nw", fill=_QUIET if case.clues[seat] is None else "#a08e78" if used else _INK,
                           font=(FONT, self.fs(11)))
        if known or seat != self.pick:
            self.hit(x, y, x + _CARD_W, y + _CARD_H, lambda: self.choose(seat))
        if seat in self.marked or seat == self.pick:
            self._frame(seat, _GOLD if seat in self.marked else "#234e75")
        if seat == self.pick and not known:
            self.hit(x, y, x + _CARD_W, y + 82, lambda: self.choose(seat))
            half = (_CARD_W - 30) / 2
            game_table.button(self, x + 11, y + 96, half, 46, "偷吃了", lambda: self.answer(True), tone=game_table.RED, on=True, size=11.5)
            game_table.button(self, x + 19 + half, y + 96, half, 46, "沒偷吃", lambda: self.answer(False),
                              tone=game_table.Tone(("#6f9a6e", "#4f7b52", "#3d6341"), _UNKNOWN, _INK), on=True, size=11.5)

    def _frame(self, seat: int, colour: str, tag: str = "", hidden: bool = False) -> None:
        x, y = self._at(seat)
        self.cv.create_rectangle(x - 3, y - 3, x + _CARD_W + 3, y + _CARD_H + 3, outline=colour, width=max(2, round(3 * self.s)), tags=(tag,) if tag else (),
                                 state="hidden" if hidden else "normal")

    def _pointer(self, seat: int) -> None:
        """滑過這一位說的話，說到的座位亮框；點一下會留著。"""
        clue = self.game.case.clues[seat]
        if clue is None:
            return
        tag, (x, y) = f"about{seat}", self._at(seat)
        for other in clue.about:
            self._frame(other, _GOLD, tag, hidden=seat != self.look)
        if seat == self.look:
            self._frame(seat, "#234e75")                              # 說話的人
        else:
            self.hover.light((x, y, x + _CARD_W, y + _CARD_H), tag)

    def _panel(self) -> None:
        play, cv = self.game, self.cv
        case, x, wide = play.case, _PANEL + 22, self.W - _PANEL - 28 - 44
        game_art.draw_panel(self, _PANEL, _TOP, self.W - _PANEL - 28, 4 * _CARD_H + 3 * _GAP)
        day = f"{int(self.key[5:7])} 月 {int(self.key[8:10])} 日" if self.dated else "多玩一件"
        cv.create_text(x, _TOP + 26, text=f"{day}　{dinner.LEVELS[self.level]}", anchor="w", fill=_SOFT, font=(FONT, self.fs(10)))
        cv.create_text(x, _TOP + 46, text=f"誰偷吃了\n{case.food}？", anchor="nw", fill=_INK, width=wide * self.s, font=(FONT, self.fs(16), "bold"))
        y = _TOP + 136
        share = len(play.known) / dinner.SEATS
        cv.create_rectangle(x, y, x + wide, y + 8, fill="#e8dcc4", outline="")
        cv.create_rectangle(x, y, x + wide * share, y + 8, fill="#96745f", outline="")
        ate = sum(case.ate[s] for s in play.known)
        cv.create_text(x, y + 26, text=f"認出 {len(play.known)} 位，還有 {dinner.SEATS - len(play.known)} 位", anchor="w", fill=_INK, font=(FONT, self.fs(10.5)))
        cv.create_text(x, y + 48, text=f"偷吃 {ate}　沒偷吃 {len(play.known) - ate}", anchor="w", fill=_SOFT, font=(FONT, self.fs(10)))
        y += 82
        if play.solved:
            self._words(x, y, wide, case.week or "結局", [t for t in (case.opening, case.ending) if t])
        elif self.told is not None:
            lines = [f"{case.names[s]}：{case.says(s)}" for s in self.told.because]
            if self.said_who:
                lines.append(f"所以{case.names[self.told.seat]}{'偷吃了' if self.told.ate else '沒偷吃'}。")
            self._words(x, y, wide, "合起來看" if len(self.told.because) > 1 else "看這一句", lines)
        else:
            if case.opening:
                y = self._words(x, y, wide, case.week, [case.opening]) + 8
            if len(play.known) == len(case.start) and (self.learning or not case.opening):
                self._words(x, y, wide, "怎麼玩", ["滑過一句話，說到的座位會亮框。", "點一位還不知道的，再選偷吃了或沒偷吃。", "旁邊包含斜的。不用猜，線索一定夠。"])
        bottom = _TOP + 4 * _CARD_H + 3 * _GAP
        if self._aside:
            game_table.button(self, x, bottom - 108, wide, 40, "回到剛才那件", self.back, size=11)
        game_table.button(self, x, bottom - 60, wide, 40, "案件簿", self.toggle_book, size=11)

    def _words(self, x: float, y: float, wide: float, title: str, lines: list[str]) -> float:
        cv = self.cv
        cv.create_line(x, y, x + wide, y, fill="#e0d2b8", width=max(1, round(self.s)))
        cv.create_text(x, y + 22, text=title, anchor="w", fill=_SOFT, font=(FONT, self.fs(10), "bold"))
        y += 40
        for line in lines:
            item = cv.create_text(x, y, text=game_table.wrap(self, line, 11, wide), anchor="nw", fill=_INK, font=(FONT, self.fs(11)))
            _left, top, _right, bottom = cv.bbox(item)
            y += (bottom - top) / self.s + 9
        return y
