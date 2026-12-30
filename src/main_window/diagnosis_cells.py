"""F6 視窗右邊的六格：按下「帶入」之後，診斷欄會是什麼樣子（使用者 2026-12-29 選「六格在右」）。

只負責畫，勾選的規則在 `diagnosis_fill.Chooser`。哪一格打什麼由 `plan` 算好傳進來，和真正輸入的是同一份。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING, NamedTuple

from cmuh_common import ui_theme as theme
from main_window.diagnosis_finer import Link

if TYPE_CHECKING:
    from main_window.diagnosis_fill import Option

NAMELESS = "（沒有中文名稱）"


class Look(NamedTuple):
    """一格的字。`change`：和現在的差別；`press`：這一格可以按的字，空的就是不能按。"""
    name: str
    code: str
    change: str
    press: str
    new: bool


def look(row: Option | None, ticked: bool, new: tuple[str, str] | None, movable: bool) -> Look:
    """`row`：這一格原有的診斷。`new`：會打進這一格的（代碼, 名稱）。`movable`：有別的格子正要讓位，可以改成換這一格。

    選細過的又取消了：不會打字，醫院系統裡留著的是選細之前的那一個。"""
    old = ("", "") if row is None else (row.was, row.was_name) if row.was else (row.code, row.name)
    code, name = new or old
    shown = name or (NAMELESS if code else "空")
    if row is None:
        return Look(shown, code, "新增" if new else "", "", new is not None)
    if new and not ticked:
        return Look(shown, code, f"取代\u00a0{old[1] or NAMELESS} {old[0]}", "留原來的", True)
    if not ticked:
        return Look(shown, code, "勾新的就換這格", "取消", False)
    return Look(shown, code, "", "換這格" if movable else "", new is not None)


class Name(tk.Frame):
    """病名：英文在上面，中文小一號放下面（使用者 2026-12-30：「英文為主，中文為輔」）。沒有英文的只寫中文。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, wrap: int, paper: str = theme.SURFACE) -> None:
        super().__init__(parent, background=paper)
        self._fonts = fonts
        self.main, self.small = (tk.Label(self, font=fonts.get(size), background=paper, foreground=ink, anchor="w", justify="left",
                                          padx=0, pady=0, wraplength=fonts.px(wrap)) for size, ink in ((14, theme.INK), (12, theme.MUTED)))
        self.main.pack(anchor="w")

    def show(self, english: str, chinese: str, ink: str = theme.INK, bold: bool = False) -> None:
        self.main.configure(text=english or chinese, foreground=ink, font=self._fonts.get(14, bold))
        self.small.configure(text=chinese)
        if english and chinese:
            self.small.pack(anchor="w")
        else:
            self.small.pack_forget()

    def paper(self, colour: str) -> None:
        for part in (self, self.main, self.small):
            part.configure(background=colour)       # type: ignore[call-overload]

    def pressed(self, command: Callable[[tk.Event], object]) -> None:
        for part in (self, self.main, self.small):
            part.bind("<Button-1>", command)


class _Cell(NamedTuple):
    back: tk.Frame
    name: Name
    code: tk.Label
    change: tk.Label
    press: Link


class SixCells(tk.Frame):
    """`pressed(k)`：按了第 k 格。"""

    WIDE, CHANGE = 276, 154

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, count: int, pressed: Callable[[int], object]) -> None:
        super().__init__(parent, background=theme.WINDOW)
        px, self._fonts = fonts.px, fonts
        self.body = inner = tk.Frame(self, background=theme.WINDOW)
        inner.pack(fill="both", expand=True, padx=px(12), pady=px(9))

        def words(size: float, ink: str = theme.INK, wrap: int = self.WIDE) -> tk.Label:
            return tk.Label(inner, font=fonts.get(size), background=theme.WINDOW, foreground=ink, anchor="w", justify="left", padx=0, pady=0, wraplength=px(wrap))

        head = words(13, theme.MUTED)
        head.configure(text="帶入後的診斷欄", font=fonts.get(13, True))
        head.grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, px(3)))
        for column, least in ((2, 58), (3, self.CHANGE), (4, 64)):
            inner.columnconfigure(column, minsize=px(least), weight=int(column == 3))
        self.cells: list[_Cell] = []
        for k in range(count):
            top, gap = self.top(k), px(5)
            back = tk.Frame(inner, background=theme.WINDOW)              # 會變的那一格：底色是白的
            back.grid(row=top, column=0, columnspan=5, rowspan=2, sticky="nsew", pady=(gap - px(2), 0))
            number = words(12, theme.MUTED)
            number.configure(text=str(k + 1))
            number.grid(row=top, column=1, sticky="nw", padx=px(8), pady=(gap + px(1), 0))
            cell = _Cell(back, Name(inner, fonts, self.WIDE, theme.WINDOW), words(13, theme.MUTED), words(12, theme.MUTED, self.CHANGE), Link(inner, fonts, "", lambda k=k: pressed(k)))      # type: ignore[misc]
            cell.name.grid(row=top, column=2, columnspan=3, sticky="w", pady=(gap, 0))
            cell.code.grid(row=top + 1, column=2, sticky="nw", pady=(px(1), 0))
            cell.change.grid(row=top + 1, column=3, sticky="nw", pady=(px(1), 0))
            cell.press.grid(row=top + 1, column=4, sticky="ne", padx=(0, px(8)))
            for part in (back, number, cell.code, cell.change):
                part.bind("<Button-1>", lambda _e, k=k: pressed(k))           # type: ignore[misc]
            cell.name.pressed(lambda _e, k=k: pressed(k))                     # type: ignore[misc]
            self.cells.append(cell)

    @staticmethod
    def top(k: int) -> int:
        """第 k 格從第幾列開始；每一格三列（名稱、代碼、提醒）。"""
        return 1 + 3 * k

    def fill(self, looks: list[Look], existing: list[bool], english: Callable[[str], str]) -> None:
        for k, (cell, one, old) in enumerate(zip(self.cells, looks, existing, strict=True)):
            cell.name.show(english(one.code), one.name, theme.INK if one.code else theme.MUTED, one.new)
            cell.code.configure(text=one.code)
            cell.change.configure(text=one.change, foreground=theme.NEAR.ink if old else theme.MUTED)
            cell.press.configure(text=one.press, takefocus=bool(one.press))
            for line in (self.top(k), self.top(k) + 1):                 # 連「再選細一點」一起
                for part in self.body.grid_slaves(row=line):
                    paper = theme.SURFACE if one.new else theme.WINDOW
                    if isinstance(part, Name):
                        part.paper(paper)
                    else:
                        part.configure(background=paper, highlightbackground=paper)     # type: ignore[call-overload]
