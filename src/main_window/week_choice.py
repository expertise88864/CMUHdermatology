# -*- coding: utf-8 -*-
"""總覽標題右邊的週次按鈕：本週・下週、2–3 週後 … 8–9 週後（使用者 2026-12-24：不另外開一頁）。

只管按鈕，月曆由 `calendar_grid.py` 換。看的不是本週時按鈕是深藍色，才不會把一個月後的人數看成今天的。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from tkinter import ttk

from cmuh_common import ui_theme as theme

#: 每顆按鈕從第幾週開始，一次看兩週
STARTS = (0, 2, 4, 6, 8)


def first_week(today: date) -> tuple[date, int]:
    """總覽從哪個週一開始、那是第幾週。週日這一週的診都看完了，直接從下週開始（使用者 2026-12-27）。"""
    later = int(today.weekday() == 6)
    return today + timedelta(days=1 if later else -today.weekday()), later


def week_name(week: int) -> str:
    """第幾週怎麼說；總覽、醫師面板、預約掛號都用這一種說法。"""
    return ("本週", "下週")[week] if week < 2 else f"{week} 週後"


def titles(start: int, later: int = 0) -> tuple[str, str]:
    """兩週各自的標題，和醫師面板說法相同。`later`：總覽從第幾週開始（`first_week`）。"""
    return week_name(start + later), week_name(start + later + 1)


def label(start: int, monday: date, dates: bool, short: bool, later: int = 0) -> str:
    first = monday + timedelta(weeks=start)
    last = first + timedelta(days=12)
    name = ("・".join(titles(0, later)) if start == 0
            else f"{start + later}–{start + later + 1} 週" + "後" * (not short))
    return name + f"　{first.month}/{first.day}–{last.month}/{last.day}" * dates


class WeekChoice(tk.Frame):
    """`start` 是現在看的第幾週。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_choose: Callable[[int], None]) -> None:
        super().__init__(parent, background=theme.SURFACE)
        self._chosen, self._monday = tk.IntVar(self, 0), date.today()
        self._rooms: tuple[int, ...] = ()
        self._used = self._later = 0
        self._buttons, self._gap = [], fonts.px(6)
        for start in STARTS:
            button = ttk.Radiobutton(self, value=start, variable=self._chosen, cursor="hand2",
                                     style="Later.TRadiobutton" if start else "Choice.TRadiobutton",
                                     command=lambda: self._clicked(on_choose))
            button.pack(side="left", padx=(0, self._gap))
            self._buttons.append(button)

    @property
    def start(self) -> int:
        return self._chosen.get()

    def _clicked(self, on_choose: Callable[[int], None]) -> None:
        self._write()
        on_choose(self.start)

    def choose(self, start: int) -> None:
        self._chosen.set(start)
        self._write()

    def fit(self, rooms: Sequence[int], monday: date, later: int = 0) -> int:
        """`monday`、`later`：見 `first_week`。`rooms`：這一列還剩多寬；右邊的字可以寫短一點時有好幾種，從最窄的試起。回傳用了第幾種。"""
        if (tuple(rooms), monday, later) != (self._rooms, self._monday, self._later):
            self._rooms, self._monday, self._later = tuple(rooms), monday, later
            self._used = self._write()
        return self._used

    def _write(self) -> int:
        """寬的時候每一顆都寫日期；放不下就只有選到的寫，再不行都不寫（月曆上本來就有日期）。"""
        for used, room in enumerate(self._rooms):
            for dates, short in ((STARTS, False), ((self.start,), False), ((self.start,), True), ((), True)):
                if self._try([label(start, self._monday, start in dates, short, self._later) for start in STARTS], "") <= room:
                    return used
        self._try([f"{start + self._later}–{start + self._later + 1}" if start else titles(0, self._later)[0]
                   for start in STARTS], "Narrow.")
        return max(0, len(self._rooms) - 1)

    def _try(self, texts: Sequence[str], narrow: str) -> int:
        """寫上去，回傳一共多寬。"""
        for start, button, text in zip(STARTS, self._buttons, texts, strict=True):
            button.configure(text=text, style=f"{narrow}{'Later' if start else 'Choice'}.TRadiobutton")
        return sum(b.winfo_reqwidth() + self._gap for b in self._buttons)
