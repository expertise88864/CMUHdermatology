"""「小工具」頁的院內地點查詢：打字就列出在哪一棟、幾樓，旁邊的樓層圖同時亮起來。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from cmuh_common import floor_guide, ui_theme as theme
from cmuh_common.floor_guide import Place
from cmuh_common.ui_layout import wrap_to
from main_window.floor_chart import FloorChart

_ROWS = 3
_OFTEN = ("急診", "抽血", "藥局", "手術室", "加護病房", "血液透析")


class _Result(tk.Frame):
    """一個地點：棟別、樓層用大字，名稱在下面。滑鼠指到時樓層圖跟著亮。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts) -> None:
        super().__init__(parent, background=theme.SURFACE)
        self.place: Place | None = None
        self.where = tk.Label(self, background=theme.SURFACE, foreground=theme.INK, font=fonts.get(24, bold=True), anchor="w", padx=0, pady=0, borderwidth=0)
        self.name = tk.Label(self, background=theme.SURFACE, foreground=theme.MUTED, font=fonts.get(14), anchor="w", justify="left", padx=0, pady=0, borderwidth=0)
        self.where.pack(anchor="w")
        self.name.pack(anchor="w")
        self.bind("<Configure>", lambda e: wrap_to(self.name, max(80, e.width)))

    def show(self, where: str = "", name: str = "", place: Place | None = None, strong: bool = False) -> None:
        self.place = place
        self.where.configure(text=where or " ", foreground=theme.LINK if strong else theme.INK)
        self.name.configure(text=name or " ")


class PlaceFinder(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts) -> None:
        super().__init__(parent, style="Card.TFrame", padding=(fonts.px(24), fonts.px(20)))
        for column, weight in enumerate((5, 5, 7)):
            self.columnconfigure(column, weight=weight, uniform="part")
        self._found: list[Place] = []

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="new")
        ttk.Label(left, text="找護理站、診間", font=fonts.get(19, bold=True), padding=0).pack(anchor="w")
        self.asked = tk.StringVar(self)
        self.entry = ttk.Entry(left, textvariable=self.asked, font=fonts.get(18))
        self.entry.pack(fill="x", pady=(fonts.px(12), fonts.px(10)))
        self.entry.bind("<Escape>", lambda _e: self.asked.set(""))
        ttk.Label(left, text="輸入縮寫、診號或名稱，例如 RCC1、272", font=fonts.get(13), foreground=theme.MUTED, padding=0).pack(anchor="w")
        often = tk.Frame(left, background=theme.SURFACE)
        often.pack(anchor="w", pady=(fonts.px(12), 0))
        for n, word in enumerate(_OFTEN):
            ttk.Button(often, text=word, command=lambda word=word: self.ask(word)).grid(
                row=n // 3, column=n % 3, sticky="ew", padx=(0, fonts.px(6)), pady=(0, fonts.px(6)))

        middle = tk.Frame(self, background=theme.SURFACE)
        middle.grid(row=0, column=1, sticky="nsew", padx=(fonts.px(32), fonts.px(16)))
        self.rows = [_Result(middle, fonts) for _n in range(_ROWS)]          # 位置固定，打字時不會跳動
        for row in self.rows:
            row.pack(fill="x", pady=(0, fonts.px(10)))
            row.bind("<Enter>", lambda _e, row=row: row.place and self.chart.show(self._found, row.place))
            row.bind("<Leave>", lambda _e: self.chart.show(self._found))
        self.more = tk.Label(middle, background=theme.SURFACE, foreground=theme.MUTED, font=fonts.get(13), anchor="w", padx=0, pady=0, borderwidth=0)
        self.more.pack(anchor="w")

        self.chart = FloorChart(self, fonts, self.ask)
        self.chart.grid(row=0, column=2, sticky="nsew")
        self.asked.trace_add("write", lambda *_: self.show())
        self.show()

    def ask(self, words: str) -> None:
        self.asked.set(words)
        self.entry.icursor("end")
        self.entry.focus_set()

    def show(self) -> None:
        asked = self.asked.get().strip()
        self._found = floor_guide.find(asked)
        for n, row in enumerate(self.rows):
            if n < len(self._found):
                place = self._found[n]
                row.show(place.short, f"{place.name}\n{place.building}", place, strong=n == 0)
            else:
                row.show()
        waiting = floor_guide.awaiting(asked)
        if waiting and not self._found:
            self.rows[0].show(waiting, "是院內的護理站，但還沒有位置資料。")
        elif asked and not self._found:
            self.rows[0].show("找不到", "換個縮寫、診號或中文名稱試試。")
        elif not asked:
            self.rows[0].show("在哪一棟、幾樓", "打字就會顯示；也可以直接點右邊的樓層。")
        left = len(self._found) - _ROWS
        self.more.configure(text=f"還有 {left} 個地點，多打幾個字會更準。" if left > 0 else " ")
        self.chart.show(self._found)
