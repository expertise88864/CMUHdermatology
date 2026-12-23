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
        self._listed = ""
        self._fonts = fonts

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
        self.more = tk.Label(middle, background=theme.SURFACE, foreground=theme.MUTED, font=fonts.get(13), anchor="w", padx=0, pady=0, borderwidth=0)
        self.more.pack(side="bottom", anchor="w")        # 先放，上面再長也不會被切掉
        self.rows = [_Result(middle, fonts) for _n in range(_ROWS)]          # 位置固定，打字時不會跳動
        for row in self.rows:
            row.pack(fill="x", pady=(0, fonts.px(10)))
            row.bind("<Enter>", lambda _e, row=row: row.place and self.chart.show(self._found, row.place))
            row.bind("<Leave>", lambda _e: self.chart.show(self._found))

        self.chart = FloorChart(self, fonts, self.ask, self._peek)
        self.chart.grid(row=0, column=2, sticky="nsew")
        self.asked.trace_add("write", lambda *_: self.show())
        middle.pack_propagate(False)            # 高度由樓層圖決定；名稱長短不同時，下面的東西不可以跟著上下跳
        middle.bind("<Configure>", lambda _e: self._list(self._listed), add="+")
        self.show()

    def ask(self, words: str) -> None:
        self.asked.set(words)
        self.entry.icursor("end")
        self.entry.focus_set()

    def show(self) -> None:
        self._found = self._list(self.asked.get().strip())
        self.chart.show(self._found)

    def _peek(self, spot: tuple[str, int] | None) -> None:
        """滑鼠指到樓層圖的一格：先列出那一層，不動已經打的字；移開就回到原本查的。"""
        self._list(floor_guide.spot(*spot) if spot else self.asked.get().strip())

    def _fits(self, places: list[Place]) -> int:
        """放得下幾個；名稱長的會折成兩三行。至少一個。"""
        width, room = self.rows[0].winfo_width(), self.rows[0].master.winfo_height()
        if width < 80:
            return min(len(places), _ROWS)
        px, big, small = self._fonts.px, self._fonts.get(24, bold=True), self._fonts.get(14)
        used = self._fonts.get(13).metrics("linespace") + px(4)             # 最下面「還有幾個」那一行
        for n, place in enumerate(places[:_ROWS]):
            lines = sum(-(-(small.measure(text) + px(14)) // width) for text in (place.name, place.building))
            used += big.metrics("linespace") + lines * small.metrics("linespace") + px(12)
            if used > room and n:
                return n
        return min(len(places), _ROWS)

    def _list(self, asked: str) -> list[Place]:
        self._listed = asked
        places = floor_guide.find(asked)
        fits = self._fits(places)
        for n, row in enumerate(self.rows):
            if n < fits:
                place = places[n]
                row.show(place.short, f"{place.name}\n{place.building}", place, strong=n == 0)
            else:
                row.show()
        waiting = floor_guide.awaiting(asked)
        if waiting and not places:
            self.rows[0].show(waiting, "是院內的護理站，但還沒有位置資料。")
        elif asked and not places:
            self.rows[0].show("找不到", "換個縮寫、診號或中文名稱試試。")
        elif not asked:
            self.rows[0].show("在哪一棟、幾樓", "打字，或用滑鼠指右邊的樓層。\n按一下樓層會留著。")
        left = len(places) - fits
        self.more.configure(text=f"還有 {left} 個地點，多打幾個字會更準。" if left > 0 else " ")
        return places
