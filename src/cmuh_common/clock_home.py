# -*- coding: utf-8 -*-
"""打卡程式的首頁：今天打了沒、下一次幾點。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import ui_theme as theme
from .clock_glance import SLOTS, Today
from .ui_layout import card, px, section, wrap_to

_INK = {"good": theme.GOOD, "wait": theme.NEAR.ink, "bad": theme.STOPPED.ink, "quiet": theme.MUTED}


class ClockHome(ttk.Frame):
    """`show` 給新的內容；沒變時不重畫。"""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        fonts = self._fonts = theme.Fonts(self)
        self._shown: Today | None = None
        head = ttk.Frame(self)
        head.pack(fill="x")
        self._dot = tk.Canvas(head, width=px(self, 14), height=px(self, 14), highlightthickness=0, background=theme.SURFACE)
        self._dot.pack(side="left", padx=(0, px(self, 8)))
        self._spot = self._dot.create_oval(px(self, 1), px(self, 1), px(self, 12), px(self, 12), outline="", fill=theme.LINE)
        self.head = ttk.Label(head, text="正在讀取…", font=fonts.get(18, bold=True), padding=0)
        self.head.pack(side="left")
        self.note = ttk.Label(self, text=" ", style="Note.TLabel", padding=0, justify="left")
        self.note.pack(fill="x", pady=(px(self, 4), px(self, 8)))
        self.bind("<Configure>", lambda e: wrap_to(self.note, max(1, e.width)))
        section(self, "今天")
        self._table = card(self)
        self._table.configure(padding=(px(self, 14), px(self, 10)))
        self._cells: list[ttk.Label] = []

    def show(self, now: Today) -> None:
        if now == self._shown:
            return
        self._shown = now
        self._dot.itemconfigure(self._spot, fill=_INK[now.head.tone])
        self.head.configure(text=now.head.text)
        self.note.configure(text=now.head.note)
        for label in self._cells:
            label.destroy()
        self._cells = []
        px_, small, bold = lambda n: px(self, n), self._fonts.get(13), self._fonts.get(14, bold=True)

        def put(line: int, column: int, text: str, font: object, ink: str) -> None:
            label = ttk.Label(self._table, text=text, font=font, foreground=ink, padding=0)      # type: ignore[arg-type]
            label.grid(row=line, column=column, sticky="w", padx=(0, px_(18)), pady=px_(6))
            self._cells.append(label)

        put(0, 0, "帳號" if now.rows else "還沒有帳號", small, theme.MUTED)
        for column, (_slot, name, _start) in enumerate(SLOTS if now.rows else (), 1):
            put(0, column, name, small, theme.MUTED)
            self._table.columnconfigure(column, weight=1, uniform="slot")
        for line, row in enumerate(now.rows, 1):
            put(line, 0, row.username, bold, theme.INK)
            for column, said in enumerate(row.cells, 1):
                put(line, column, said.text if said else "—", bold if said and said.tone != "quiet" else small,
                    _INK[said.tone] if said else theme.FADED)
