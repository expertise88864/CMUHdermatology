# -*- coding: utf-8 -*-
"""點月曆上的一天：旁邊列出可以換誰、換了會怎樣（使用者 2026-12-28）。

選了才會改；數字鍵 1–9 可以選，Esc 或點別的地方就收起來。規則都在 `manual_check.py`，這裡只負責畫。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple

from cmuh_common import ui_theme as theme

WIDE = 372
MOST_SWAPS = 3
MOST_WORSE = 4


class Choice(NamedTuple):
    """名單裡的一列。`bad`：換了會多出問題；`worse`：是哪些問題。"""
    name: str
    why: str
    count: str
    act: Callable[[], object]
    bad: bool = False
    worse: str = ""


class PickCard(tk.Frame):
    """`people`、`swaps`：可以選的人和可以對換的班。`actions`：最下面的按鈕。`always`：不管換誰都會多出的問題。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, now: str, people: Sequence[Choice], swaps: Sequence[Choice],
                 actions: Sequence[tuple[str, Callable[[], object]]], close: Callable[[], object], always: str = "") -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=1, highlightbackground=theme.LINE, highlightcolor=theme.LINE, takefocus=True)
        self._fonts = fonts
        self.of: Any = None                                             # 哪一天、哪一線的名單
        self.choices: list[Choice] = []                                 # 有數字鍵的那幾列
        self._place: tuple[tuple[int, int, int, int], tuple[int, int]] | None = None
        px = fonts.px
        self._box = tk.Frame(self, background=theme.SURFACE)
        self._box.pack(fill="both", expand=True, padx=px(14), pady=px(11))
        self._text(title, 14, bold=True).pack(fill="x")
        self._text(now, 13, theme.MUTED).pack(fill="x", pady=(0, px(4)))
        self._list("可以直接換", [one for one in people if not one.bad], 99)
        self._list("兩個人對換", swaps, MOST_SWAPS)
        self._list("換了會多出問題", [one for one in people if one.bad], MOST_WORSE, always)
        row = tk.Frame(self._box, background=theme.SURFACE)
        row.pack(fill="x", pady=(px(10), 0))
        for text, act in actions:
            theme.button(row, text, act).pack(side="left", padx=(0, px(6)))
        self.bind("<Key>", self._typed)
        self.bind("<Escape>", lambda _e: close())

    def _text(self, text: str, size: float, ink: str = theme.INK, bold: bool = False, master: tk.Misc | None = None, wide: int = WIDE - 30) -> tk.Label:
        return tk.Label(master or self._box, text=text, font=self._fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w",
                        justify="left", padx=0, pady=0, wraplength=self._fonts.px(wide))

    def _list(self, title: str, rows: Sequence[Choice], most: int, note: str = "") -> None:
        if not rows:
            return
        px = self._fonts.px
        tk.Frame(self._box, background=theme.HAIRLINE, height=1).pack(fill="x", pady=(px(6), px(4)))
        self._text(title, 12, theme.MUTED).pack(fill="x", pady=(0, px(2)))
        if note:
            self._text(note, 12, theme.NEAR.ink).pack(fill="x", pady=(0, px(2)))
        group = tk.Frame(self._box, background=theme.SURFACE)
        group.pack(fill="x")
        shown = rows if len(rows) <= most + 1 else rows[:most]
        for one in shown:
            self._row(group, one)
        if len(rows) > len(shown):
            more = self._text(f"還有 {len(rows) - len(shown)} 個", 12, theme.LINK, master=group)
            more.configure(cursor="hand2")
            more.pack(anchor="w", padx=px(22), pady=(px(2), 0))

            def rest(_event: Any) -> None:
                more.destroy()
                for one in rows[len(shown):]:
                    self._row(group, one)
                self._put()
            more.bind("<Button-1>", rest)

    def _row(self, group: tk.Misc, one: Choice) -> None:
        px = self._fonts.px
        row = tk.Frame(group, background=theme.SURFACE, cursor="hand2")
        row.pack(fill="x")
        key = ""
        if not one.bad and len(self.choices) < 9:
            self.choices.append(one)
            key = str(len(self.choices))
        parts = [tk.Label(row, text=key, width=2, font=self._fonts.get(12), background=theme.SURFACE, foreground=theme.MUTED, padx=0),
                 self._text(one.name, 13, theme.LINK, True, row), self._text(one.why, 12, theme.MUTED, master=row, wide=210),
                 self._text(one.count, 12, theme.MUTED, master=row)]
        parts[0].pack(side="left", pady=px(4))
        parts[1].pack(side="left", pady=px(4))
        parts[3].pack(side="right", padx=(0, px(4)))
        parts[2].pack(side="left", padx=(px(10), 0))
        if one.worse:
            below = self._text(one.worse, 12, theme.NEAR.ink, master=group, wide=WIDE - 60)
            below.configure(cursor="hand2")
            below.pack(fill="x", padx=(px(22), 0), pady=(0, px(4)))
            parts.append(below)

        def tint(colour: str) -> None:
            for part in (row, *parts):
                part.configure(background=colour)
        for part in (row, *parts):
            part.bind("<Button-1>", lambda _e: one.act())
            part.bind("<Enter>", lambda _e: tint(theme.HOVER))
            part.bind("<Leave>", lambda _e: tint(theme.SURFACE))

    def _typed(self, event: Any) -> str | None:
        """數字鍵選人。輸入法開著時收不到字，所以也看按的是哪一個鍵。"""
        number = event.char if event.char and event.char in "123456789" else chr(event.keycode) if 49 <= event.keycode <= 57 else ""
        if not number or int(event.state) & 0x20004 or int(number) > len(self.choices):      # 0x20004：按著 Ctrl 或 Alt
            return None
        self.choices[int(number) - 1].act()
        return "break"

    def beside(self, cell: tuple[int, int, int, int], room: tuple[int, int]) -> None:
        """放在那一天的右邊；右邊放不下就放左邊。整張都要看得到。"""
        self._place = (cell, room)
        self._put()
        self.focus_set()

    def _put(self) -> None:
        if self._place is None:
            return
        cell, room = self._place
        self.update_idletasks()
        wide, tall, gap = self._fonts.px(WIDE), self.winfo_reqheight(), self._fonts.px(6)
        x = cell[2] + gap if cell[2] + gap + wide <= room[0] else max(0, cell[0] - gap - wide)
        self.place(x=x, y=max(0, min(cell[1], room[1] - tall)), width=wide)
        self.lift()
