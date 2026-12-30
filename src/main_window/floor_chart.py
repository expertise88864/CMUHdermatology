"""各棟樓層圖：一棟一直條、一層一格。查到的那一格亮起來，點一格就查那一層。

滑鼠指到哪一格就先列出那一層，移開就回到原本查的；按一下才留著。
只排棟別的順序，不是平面圖，看不出哪一棟在哪一棟旁邊。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence

from cmuh_common import floor_guide, ui_theme as theme
from cmuh_common.floor_guide import Place

_EMPTY, _FLOOR, _ALSO = theme.HAIRLINE, "#DAD6D1", "#9DBBD8"
LEAVE_MS = 120          # 離開格子這麼久才收回


def _floor(level: int) -> str:
    return f"B{-level}" if level < 0 else f"{level}F"


class FloorChart(tk.Canvas):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, ask: Callable[[str], None],
                 peek: Callable[[tuple[str, int] | None], None]) -> None:
        self._buildings = floor_guide.buildings()
        self._rows = floor_guide.levels()                   # 由上到下
        self._fonts, self._ask, self._peek = fonts, ask, peek
        self._places: Sequence[Place] = ()
        self._first: Place | None = None
        self._cells: dict[tuple[str, int], int] = {}
        self._plain: dict[tuple[str, int], str] = {}        # 沒有指到時的顏色
        self._hits: list[tuple[str, int]] = []              # 查到的那一層
        self._labels: dict[str, int] = {}
        self._over: tuple[str, int] | None = None
        self._leaving: str | None = None
        self._step = fonts.px(15)
        self._top, self._axis = fonts.px(4), fonts.px(46)
        height = self._top + self._step * len(self._rows) + fonts.px(6) + fonts.px(28)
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
        for kept in (self._cells, self._plain, self._hits, self._labels):
            kept.clear()
        width = self.winfo_width()
        if width < 50:
            return
        fonts, space = self._fonts, (width - self._axis) / len(self._buildings)
        wide = min(space * 0.72, fonts.px(52))
        main = (self._first.key, self._first.levels) if self._first else ("", ())
        also = {(place.key, level) for place in self._places for level in place.levels}
        ground = self._y(self._rows.index(-1)) - fonts.px(4)
        self.create_line(self._axis, ground, width, ground, fill=theme.LINE)
        for row, level in enumerate(self._rows):
            y = self._y(row) + self._step / 2
            if level in (20, 15, 10, 5, 1, -1):
                self.create_text(self._axis - fonts.px(8), y, text=_floor(level), anchor="e", font=fonts.get(12), fill=theme.MUTED, tags="tick")
        self.create_text(0, 0, anchor="e", font=fonts.get(15, bold=True), fill=theme.LINK, tags="level")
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
                    self._cells[key, level], self._plain[key, level] = cell, fill
                    if hit:
                        self._hits.append((key, level))
            self._labels[key] = self.create_text(left + wide / 2, self._y(len(self._rows) - 1) + self._step + fonts.px(4), text=label, anchor="n")
        self._light(self._over if self._over in self._cells else None)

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
        """指到就亮、旁邊就列出那一層；移到格子之間的縫時先不收，不然一路掃過去會一直閃。"""
        if self._leaving is not None:
            self.after_cancel(self._leaving)
            self._leaving = None
        if spot is None and self._over is not None:
            self._leaving = self.after(LEAVE_MS, self._left)
        elif spot != self._over:
            self._light(spot)
            theme.hand(self, True)
            self._peek(spot)

    def _left(self) -> None:
        self._leaving = None
        self._light(None)
        theme.hand(self, False)
        self._peek(None)

    def _light(self, spot: tuple[str, int] | None) -> None:
        """只改有變的那幾樣，不整張重畫。"""
        before, self._over = self._over, spot
        if before in self._cells:
            self.itemconfigure(self._cells[before], fill=self._plain[before])
        for hit in self._hits:                              # 原本查到的那一層先退成淺色，看得出還在
            self.itemconfigure(self._cells[hit], fill=_ALSO if spot else self._plain[hit])
        if spot:
            self.itemconfigure(self._cells[spot], fill=theme.LINK)
        level = spot[1] if spot else max(self._first.levels) if self._first else None
        if level is not None:
            self.coords("level", self._axis - self._fonts.px(8), self._y(self._rows.index(level)) + self._step / 2)
        self.itemconfigure("level", text="" if level is None else _floor(level))
        self.itemconfigure("tick", state="hidden" if level is not None else "normal")
        chosen = spot[0] if spot else self._first.key if self._first else ""
        for key, label in self._labels.items():
            found = any(key == place.key for place in self._places)
            self.itemconfigure(label, font=self._fonts.get(15, bold=key == chosen),
                               fill=theme.LINK if key == chosen else theme.INK if found else theme.MUTED)

    def _clicked(self, event: tk.Event) -> None:
        spot = self._at(event.x, event.y)
        if spot:
            self._ask(floor_guide.spot(*spot))
