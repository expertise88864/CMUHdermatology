# -*- coding: utf-8 -*-
"""會診程式的首頁：一眼看到有沒有在跑、上次查詢、今天幾筆新會診、信寄出去沒有。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import ui_theme as theme
from .consult_glance import Glance, Said
from .ui_layout import card, px, section, wrap_to

_INK = {"good": theme.GOOD, "wait": theme.NEAR.ink, "bad": theme.STOPPED.ink, "quiet": theme.MUTED}
_NOTHING = Said("quiet", " ")


class ConsultHome(ttk.Frame):
    """`show` 給新的內容；沒變時不重畫。"""

    LETTERS = 5

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        fonts = self._fonts = theme.Fonts(self)
        self._shown: Glance | None = None
        head = ttk.Frame(self)
        head.pack(fill="x")
        self._dot = tk.Canvas(head, width=px(self, 14), height=px(self, 14), highlightthickness=0, background=theme.SURFACE)
        self._dot.pack(side="left", padx=(0, px(self, 8)))
        self._spot = self._dot.create_oval(px(self, 1), px(self, 1), px(self, 12), px(self, 12), outline="", fill=theme.LINE)
        self.head = ttk.Label(head, text="正在讀取…", font=fonts.get(18, bold=True), padding=0)
        self.head.pack(side="left")
        self.note = ttk.Label(self, text=" ", style="Note.TLabel", padding=0, justify="left")
        self.note.pack(fill="x", pady=(px(self, 4), px(self, 18)))

        cells = card(self)
        cells.configure(padding=(px(self, 4), px(self, 14)))
        self.cells: dict[str, tuple[ttk.Label, ttk.Label]] = {}
        for column, (key, title) in enumerate((("query", "上次查詢"), ("fresh", "今天新會診"), ("mail", "最近一封信"))):
            if column:
                tk.Frame(cells, background=theme.HAIRLINE, width=1).grid(row=0, column=2 * column - 1, sticky="ns")
            cell = ttk.Frame(cells, padding=(px(self, 14), 0))
            cell.grid(row=0, column=2 * column, sticky="nsew")
            cells.columnconfigure(2 * column, weight=1, uniform="cell")
            ttk.Label(cell, text=title, style="Note.TLabel", padding=0).pack(anchor="w")
            big = ttk.Label(cell, text="—", font=fonts.get(24, bold=True), padding=0)
            big.pack(anchor="w", pady=(px(self, 2), px(self, 2)))
            small = ttk.Label(cell, text=" ", padding=0, justify="left")
            small.pack(anchor="w", fill="x")
            cell.bind("<Configure>", lambda e, label=small: wrap_to(label, max(1, e.width - px(self, 28))))
            self.cells[key] = big, small
        self.bind("<Configure>", lambda e: wrap_to(self.note, max(1, e.width)))

        section(self, "最近寄的信")
        self._list = ttk.Frame(self)
        self._list.pack(fill="x")
        self._list.columnconfigure(2, weight=1)
        self.rows = [tuple(ttk.Label(self._list, padding=0) for _ in range(3)) for _ in range(self.LETTERS)]
        self._none = ttk.Label(self._list, text="還沒有寄過信。", style="Note.TLabel", padding=0)

    def show(self, now: Glance) -> None:
        if now == self._shown:
            return
        self._shown = now
        self._dot.itemconfigure(self._spot, fill=_INK[now.head.tone])
        self.head.configure(text=now.head.text)
        self.note.configure(text=now.head.note)
        for (big, small), said in zip(self.cells.values(), (now.query, now.fresh, now.mail), strict=True):
            big.configure(text=said.text, foreground=theme.INK if said.text != "—" else theme.FADED)
            small.configure(text=said.note, foreground=_INK[said.tone] if said.tone in ("bad", "wait") else theme.MUTED)
        for number, labels in enumerate(self.rows):
            when, said = now.letters[number] if number < len(now.letters) else ("", _NOTHING)
            for column, (label, text) in enumerate(zip(labels, (when, said.text, said.note), strict=True)):
                if when:
                    label.configure(text=text, foreground=_INK[said.tone] if column == 1 else theme.INK if column == 0 else theme.MUTED)
                    label.grid(row=number, column=column, sticky="w", padx=(0, px(self, 22)), pady=px(self, 4))
                else:
                    label.grid_remove()
        if now.letters:
            self._none.grid_remove()
        else:
            self._none.grid(row=0, column=0, columnspan=3, sticky="w")
