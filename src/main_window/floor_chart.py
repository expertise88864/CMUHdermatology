"""各棟樓層圖：一棟一直條、一層一格。查到的那一格亮起來，點一格就查那一層。

只排棟別的順序，不是平面圖，看不出哪一棟在哪一棟旁邊。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence

from cmuh_common import floor_guide, ui_theme as theme
from cmuh_common.floor_guide import Place

_EMPTY, _FLOOR, _OVER, _ALSO = theme.HAIRLINE, "#DAD6D1", "#B9B4AE", "#9DBBD8"


class FloorChart(tk.Canvas):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, ask: Callable[[str], None]) -> None:
        self._buildings = floor_guide.buildings()
        self._rows = floor_guide.levels()                   # 由上到下
        self._fonts, self._ask = fonts, ask
        self._places: Sequence[Place] = ()
        self._first: Place | None = None
        self._cells: dict[tuple[str, int], int] = {}
        self._over: tuple[str, int] | None = None
        self._step = fonts.px(9)
        self._top, self._axis = fonts.px(4), fonts.px(46)
        height = self._top + self._step * len(self._rows) + fonts.px(6) + fonts.px(24)
        super().__init__(parent, height=height, width=fonts.px(300), background=theme.SURFACE, highlightthickness=0, borderwidth=0)
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Motion>", self._moved)
        self.bind("<Leave>", lambda _e: self._hover(None))
        self.bind("<ButtonRelease-1>", self._clicked)

    def show(self, places: Sequence[Place], first: Place | None = None) -> None:
        """`places` 全部標出來，`first` 用最深的顏色。"""
        self._places, self._first = places, first or (places[0] if places else None)
        self._draw()

    def _y(self, row: int) -> int:
        """地上和地下之間多空一點。"""
        return self._top + self._step * row + (self._fonts.px(6) if self._rows[row] < 0 else 0)

    def _draw(self) -> None:
        self.delete("all")
        self._cells.clear()
        width = self.winfo_width()
        if width < 50:
            return
        fonts, space = self._fonts, (width - self._axis) / len(self._buildings)
        wide = min(space * 0.72, fonts.px(44))
        main = (self._first.key, self._first.levels) if self._first else ("", ())
        also = {(place.key, level) for place in self._places for level in place.levels}
        ground = self._y(self._rows.index(-1)) - fonts.px(4)
        self.create_line(self._axis, ground, width, ground, fill=theme.LINE)
        for row, level in enumerate(self._rows):
            y = self._y(row) + self._step / 2
            if self._first and level == max(main[1]):
                self.create_text(self._axis - fonts.px(8), y, text=f"B{-level}" if level < 0 else f"{level}F", anchor="e",
                                 font=fonts.get(15, bold=True), fill=theme.LINK)
            elif not self._first and level in (20, 15, 10, 5, 1, -1):
                self.create_text(self._axis - fonts.px(8), y, text=f"B{-level}" if level < 0 else f"{level}F", anchor="e",
                                 font=fonts.get(11), fill=theme.MUTED)
        for column, (key, label, known) in enumerate(self._buildings):
            left = self._axis + space * column + (space - wide) / 2
            for row, level in enumerate(self._rows):
                if not min(known) <= level <= max(known):
                    continue
                hit = key == main[0] and level in main[1]
                fill = theme.LINK if hit else _ALSO if (key, level) in also else _FLOOR if level in known else _EMPTY
                y, grow = self._y(row), fonts.px(1) if hit else 0
                cell = self.create_rectangle(left - 2 * grow, y - grow, left + wide + 2 * grow, y + self._step - max(1, fonts.px(2)) + grow, fill=fill, width=0)
                if level in known:
                    self._cells[key, level] = cell
            chosen = key == main[0]
            self.create_text(left + wide / 2, self._y(len(self._rows) - 1) + self._step + fonts.px(4), text=label, anchor="n",
                             font=fonts.get(14, bold=chosen), fill=theme.LINK if chosen else theme.INK if any(key == place.key for place in self._places) else theme.MUTED)

    def _at(self, x: int, y: int) -> tuple[str, int] | None:
        gap = self._fonts.px(2)
        for spot, cell in self._cells.items():
            left, top, right, bottom = self.coords(cell)
            if left - gap <= x <= right + gap and top - gap / 2 <= y <= bottom + gap / 2:
                return spot
        return None

    def _moved(self, event: tk.Event) -> None:
        self._hover(self._at(event.x, event.y))

    def _hover(self, spot: tuple[str, int] | None) -> None:
        if spot == self._over:
            return
        self._over = spot
        self._draw()
        if spot and self.itemcget(self._cells[spot], "fill") == _FLOOR:
            self.itemconfigure(self._cells[spot], fill=_OVER)
        self.configure(cursor="hand2" if spot else "")

    def _clicked(self, event: tk.Event) -> None:
        spot = self._at(event.x, event.y)
        if spot:
            self._ask(floor_guide.spot(*spot))
