# -*- coding: utf-8 -*-
"""總覽標題右邊的週次按鈕：本週・下週、2–3 週後 … 8–9 週後（使用者 2026-12-24：不另外開一頁）。

只管按鈕，月曆由 `calendar_grid.py` 換。看的不是本週時按鈕是深藍色，才不會把一個月後的人數看成今天的。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import date, timedelta
from tkinter import ttk

from cmuh_common import ui_theme as theme

#: 每顆按鈕從第幾週開始，一次看兩週
STARTS = (0, 2, 4, 6, 8)


def titles(start: int) -> tuple[str, str]:
    """兩週各自的標題，和醫師面板說法相同。"""
    return ("本週", "下週") if start == 0 else (f"{start} 週後", f"{start + 1} 週後")


def label(start: int, monday: date, dates: bool, short: bool) -> str:
    first = monday + timedelta(weeks=start)
    last = first + timedelta(days=12)
    name = "本週・下週" if start == 0 else f"{start}–{start + 1} 週" + "後" * (not short)
    return name + f"　{first.month}/{first.day}–{last.month}/{last.day}" * dates


class WeekChoice(tk.Frame):
    """`start` 是現在看的第幾週。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_choose: Callable[[int], None]) -> None:
        super().__init__(parent, background=theme.SURFACE)
        self._chosen, self._room, self._monday = tk.IntVar(self, 0), 0, date.today()
        self._buttons = []
        for start in STARTS:
            button = ttk.Radiobutton(self, value=start, variable=self._chosen, cursor="hand2",
                                     style="Later.TRadiobutton" if start else "Choice.TRadiobutton",
                                     command=lambda: self._clicked(on_choose))
            button.pack(side="left", padx=(0, fonts.px(6)))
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

    def fit(self, room: int, monday: date) -> None:
        """`room`：這一列還剩多寬。"""
        if (room, monday) != (self._room, self._monday):
            self._room, self._monday = room, monday
            self._write()

    def _write(self) -> None:
        """寬的時候每一顆都寫日期；放不下就只有選到的寫，再不行都不寫（月曆上本來就有日期）。"""
        for dates, short in ((STARTS, False), ((self.start,), False), ((self.start,), True), ((), True)):
            for start, button in zip(STARTS, self._buttons, strict=True):
                button.configure(text=label(start, self._monday, start in dates, short))
            if self.winfo_children() and sum(b.winfo_reqwidth() for b in self._buttons) + 40 <= self._room:
                break
