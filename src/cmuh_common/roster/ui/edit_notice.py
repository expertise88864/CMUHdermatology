# -*- coding: utf-8 -*-
"""手動改班多出問題時，在那一天旁邊出現的小卡片：照改、復原、看可以跟誰換。

不擋畫面：不理它、繼續改別天也可以，下一次改班時就換成新的內容。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from cmuh_common import ui_theme as theme

WIDE = 300
MOST_SWAPS = 6


class EditNotice(tk.Frame):
    """`actions`：按鈕上的字和要做的事。`swaps`：按「看可以跟誰換」時才算。`owner`：原本值那天的人。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, problems: Sequence[str], actions: Sequence[tuple[str, Callable[[], object]]],
                 swaps: Callable[[], Sequence[tuple[str, Callable[[], object]]]] | None,
                 owner: str = "") -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=1, highlightbackground=theme.NEAR.ink)
        self._fonts, self._swaps, self._owner = fonts, swaps, owner
        px = fonts.px
        box = self._box = tk.Frame(self, background=theme.SURFACE)
        box.pack(fill="both", expand=True, padx=px(14), pady=px(11))
        self._text(title, 14, bold=True).pack(fill="x", pady=(0, px(4)))
        for one in problems:
            self._text(one, 13, theme.NEAR.ink).pack(fill="x", pady=px(1))
        row = tk.Frame(box, background=theme.SURFACE)
        row.pack(fill="x", pady=(px(9), 0))
        for text, act in actions:
            theme.button(row, text, act).pack(side="left", padx=(0, px(6)))
        self._more: ttk.Button | None = None
        if swaps is not None:
            self._more = theme.button(box, "看可以跟誰換", self.show_swaps)
            self._more.pack(anchor="w", pady=(px(6), 0))

    def _text(self, text: str, size: float, ink: str = theme.INK, bold: bool = False) -> tk.Label:
        return tk.Label(self._box, text=text.replace(" ", "\u00a0"), font=self._fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w", justify="left",
                        padx=0, pady=0, wraplength=self._fonts.px(WIDE - 30))

    def show_swaps(self) -> None:
        """列出換完不會多出問題的對象；點一個就換。"""
        if self._more is None or self._swaps is None:
            return
        self._more.destroy()
        self._more = None
        px, found = self._fonts.px, self._swaps()
        self._text(f"改成{self._owner}和別人換，不會多出問題：" if found else "找不到換完沒有問題的人。", 13, theme.MUTED).pack(fill="x", pady=(px(10), px(3)))
        for text, act in found[:MOST_SWAPS]:
            line = tk.Label(self._box, text=text, font=self._fonts.get(13), background=theme.SURFACE, foreground=theme.LINK, anchor="w", cursor="hand2",
                            padx=px(6), pady=px(4), takefocus=True)
            line.pack(fill="x")
            line.bind("<Button-1>", lambda _e, act=act: act())
            line.bind("<Return>", lambda _e, act=act: act())
            line.bind("<Enter>", lambda _e, line=line: line.configure(background=theme.HOVER))
            line.bind("<Leave>", lambda _e, line=line: line.configure(background=theme.SURFACE))
        self.event_generate("<<Grown>>")

    def beside(self, cell: tuple[int, int, int, int], room: tuple[int, int]) -> None:
        """放在那一天的右邊；右邊放不下就放左邊。整張都要看得到。"""
        self.update_idletasks()
        wide, tall, gap = self._fonts.px(WIDE), self.winfo_reqheight(), self._fonts.px(6)
        x = cell[2] + gap if cell[2] + gap + wide <= room[0] else max(0, cell[0] - gap - wide)
        self.place(x=x, y=max(0, min(cell[1], room[1] - tall)), width=wide)
        self.lift()
