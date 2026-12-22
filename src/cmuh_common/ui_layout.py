"""各頁共用的排版：標題、圓角卡片、一行一項（左邊名稱與說明，右邊開關或欄位）、可捲動的內容區、
左邊選分類右邊看內容（`SidePages`）。

規則：內容從同一條左邊線開始；表單的欄寬有上限，大螢幕上不會拉滿整頁；說明寫一行，不超過 40 個字。
"""
from __future__ import annotations

import functools
import tkinter as tk
from tkinter import ttk
from typing import Any

from . import ui_theme as theme

#: 表單一欄的寬度（96 dpi 的像素）
FORM_WIDTH = 760


def px(widget: tk.Misc, size: float) -> int:
    return max(1, round(size * max(1.0, widget.winfo_fpixels("1i") / 96.0)))


def section(parent: tk.Misc, title: str, note: str = "", first: bool = False) -> None:
    """一段的標題，下面可以接一行說明。"""
    ttk.Label(parent, text=title, style="Heading.TLabel", padding=0).pack(
        anchor="w", pady=(0 if first else px(parent, 26), px(parent, 2 if note else 8)))
    if note:
        ttk.Label(parent, text=note, style="Note.TLabel", padding=0, justify="left").pack(anchor="w", pady=(0, px(parent, 8)))


def card(parent: tk.Misc) -> ttk.Frame:
    """圓角外框。裡面用 `row` 一行一行加。"""
    frame = ttk.Frame(parent, style="Card.TFrame", padding=(px(parent, 16), px(parent, 3)))
    frame.pack(fill="x")
    return frame


def row(parent: ttk.Frame, title: str, note: str | tk.StringVar = "") -> ttk.Frame:
    """卡片裡的一行；回傳右邊放開關、欄位或按鈕的地方。

    `note` 是變數時，內容會變長變短，所以自動換行；固定的說明不換行（量中文換行很慢）。
    """
    if parent.winfo_children():
        tk.Frame(parent, background=theme.HAIRLINE, height=1).pack(fill="x")
    line = ttk.Frame(parent)
    line.pack(fill="x", pady=px(parent, 9))
    line.columnconfigure(0, weight=1)
    words = ttk.Frame(line)
    words.grid(row=0, column=0, sticky="w")
    ttk.Label(words, text=title, padding=0).pack(anchor="w")
    if isinstance(note, tk.StringVar):
        ttk.Label(words, textvariable=note, style="Note.TLabel", padding=0, justify="left",
                  wraplength=px(parent, 500)).pack(anchor="w", pady=(px(parent, 2), 0))
    elif note:
        ttk.Label(words, text=note, style="Note.TLabel", padding=0, justify="left").pack(anchor="w", pady=(px(parent, 2), 0))
    side = ttk.Frame(line)
    side.grid(row=0, column=1, sticky="e", padx=(px(parent, 16), 0))
    return side


class ScrollArea(ttk.Frame):
    """放不下時可以捲動的內容區；內容放進 `body`，寬度不超過 `widest`。"""

    def __init__(self, parent: tk.Misc, widest: int = FORM_WIDTH) -> None:
        super().__init__(parent)
        self._canvas = tk.Canvas(self, highlightthickness=0, width=10, height=10)
        bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self._canvas)
        inside = self._canvas.create_window((0, 0), window=self.body, anchor="nw")
        limit = px(parent, widest)
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(inside, width=min(e.width, limit)))
        self.body.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<MouseWheel>", self.wheel)

    def wheel(self, event: Any) -> str:
        if self._canvas.yview() != (0.0, 1.0):
            self._canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def to_top(self) -> None:
        self._canvas.yview_moveto(0)

    def follow_wheel(self, widget: tk.Misc | None = None) -> None:
        """滑鼠停在內容上也能捲。自己會捲的元件（清單、多行文字）和下拉選單不動。"""
        for child in (widget or self.body).winfo_children():
            if child.winfo_class() not in ("Treeview", "Text", "Listbox", "TCombobox", "TSpinbox"):
                child.bind("<MouseWheel>", self.wheel)
                self.follow_wheel(child)


class SidePages(ttk.Frame):
    """左邊選分類，右邊顯示那一類。用到 `footer` 時，下面多一列固定看得到的地方，放儲存之類的按鈕。"""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._side = ttk.Frame(self)
        self._side.grid(row=0, column=0, sticky="ns", padx=(0, px(self, 22)))
        self.current = tk.StringVar(self)
        self._pages: dict[str, tuple[ttk.Frame, ScrollArea | None]] = {}

    @functools.cached_property
    def footer(self) -> ttk.Frame:
        ttk.Separator(self).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(self, 8), 0))
        frame = ttk.Frame(self)
        frame.grid(row=2, column=1, sticky="ew", pady=(px(self, 10), 0))
        return frame

    def add(self, title: str, scroll: bool = True) -> ttk.Frame:
        """新增一類，回傳放內容的地方。內容自己會捲動的（例如紀錄）用 `scroll=False`。"""
        outer = ttk.Frame(self)
        area = ScrollArea(outer) if scroll else None
        if area is not None:
            area.pack(fill="both", expand=True)
        self._pages[title] = (outer, area)
        ttk.Radiobutton(self._side, text=title, value=title, variable=self.current, style="Side.TRadiobutton",
                        width=9, command=lambda: self.open(title)).pack(fill="x", pady=1)
        return outer if area is None else area.body

    def open(self, title: str) -> None:
        self.current.set(title)
        for name, (outer, area) in self._pages.items():
            if name == title:
                outer.grid(row=0, column=1, sticky="nsew")
                if area is not None:
                    area.follow_wheel()
            else:
                outer.grid_remove()
