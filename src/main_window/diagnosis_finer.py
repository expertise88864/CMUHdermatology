"""「帶入診斷碼」視窗裡的「再選細一點」：在那一列下面展開，一層一層選到更細的代碼。

選項從哪裡來在 `dxcodes/finer.py`。選了才換，不會自己換；換了以後可以改回來。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING

from cmuh_common import ui_theme as theme

if TYPE_CHECKING:
    from dxcodes.finer import Choice, Finer


class Link(tk.Label):
    """可以按的一小段字；Tab 移得到，空白鍵也能按。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, text: str, command: Callable[[], object], size: float = 12) -> None:
        behind = str(parent.cget("background"))
        super().__init__(parent, text=text, font=fonts.get(size), background=behind, foreground=theme.LINK, cursor="hand2", padx=0, pady=0,
                         takefocus=True, highlightthickness=1, highlightbackground=behind, highlightcolor=theme.LINK)
        self.invoke = command
        self.bind("<Button-1>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())


class FinerPanel(tk.Frame):
    """`picked`：選到可以申報的代碼時叫它。`closed`：按「收起」。`resized`：高度變了，視窗要跟著調整。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, finer: Finer, code: str, wide: int, picked: Callable[[str, str], object],
                 closed: Callable[[], object], resized: Callable[[], object]) -> None:
        super().__init__(parent, background=theme.WINDOW)
        self._fonts, self._finer, self._code, self._wide = fonts, finer, code, wide
        self._picked, self._closed, self._resized = picked, closed, resized
        self._path: list[tuple[str, str]] = [(finer.start(code), "")]          # 走過的每一層：（分類代碼, 名稱）
        self._shown: list[Choice] = []
        self._draw()

    def _draw(self) -> None:
        from dxcodes.finer import shorter
        px, fonts = self._fonts.px, self._fonts
        for old in self.winfo_children():
            old.destroy()
        at, name = self._path[-1]
        self._shown = self._finer.choices(self._code, at)
        same, names = shorter([one.name for one in self._shown])
        tk.Frame(self, width=px(3), background=theme.TODAY).pack(side="left", fill="y")
        box = tk.Frame(self, background=theme.WINDOW)
        box.pack(side="left", fill="both", expand=True, padx=px(10), pady=px(7))
        top = tk.Frame(box, background=theme.WINDOW)
        top.pack(fill="x", pady=(0, px(3)))
        tk.Label(top, text=same or name or "是哪一種？", font=fonts.get(13, True), background=theme.WINDOW, foreground=theme.INK, anchor="w", justify="left",
                 padx=0, pady=0, wraplength=px(self._wide - 110)).pack(side="left")
        Link(top, fonts, "收起", self._closed).pack(side="right")
        if len(self._path) > 1:
            Link(top, fonts, "‹ 上一層", self.back).pack(side="right", padx=(0, px(12)))
        for n, (one, short) in enumerate(zip(self._shown, names, strict=True), 1):
            self._row(box, n, one, short)

    def _row(self, box: tk.Frame, n: int, one: Choice, short: str) -> None:
        px, fonts = self._fonts.px, self._fonts
        row = tk.Frame(box, background=theme.WINDOW, cursor="hand2")
        row.pack(fill="x")
        ink = theme.MUTED if one.vague else theme.INK
        words = [tk.Label(row, text=str(n) if n < 10 else "", width=2, font=fonts.get(12), background=theme.WINDOW, foreground=theme.MUTED, anchor="w", padx=0, pady=px(3)),
                 tk.Label(row, text=short, font=fonts.get(13), background=theme.WINDOW, foreground=ink, anchor="w", justify="left", padx=0, pady=px(3), wraplength=px(self._wide - 112)),
                 tk.Label(row, text=f"還有 {one.more} 種 ›" if one.more else one.code, font=fonts.get(12), background=theme.WINDOW, foreground=theme.MUTED, padx=0, pady=px(3))]
        words[0].pack(side="left")
        words[1].pack(side="left")
        words[2].pack(side="right", padx=(px(12), px(4)))

        def paint(shade: str) -> None:
            for part in (row, *words):
                part.configure(background=shade)

        for part in (row, *words):
            part.bind("<Button-1>", lambda _e: self.choose(n))
        row.bind("<Enter>", lambda _e: paint(theme.SELECTED))
        row.bind("<Leave>", lambda _e: paint(theme.WINDOW))

    def choose(self, n: int) -> None:
        """選第 n 個（從 1 開始）：還有更細的就往下一層，沒有了就換上那個代碼。"""
        if not 0 < n <= len(self._shown):
            return
        one = self._shown[n - 1]
        if one.more:
            self._path.append((one.code, one.name))
            self._draw()
            self._resized()
        else:
            self._picked(one.code, one.name)

    def back(self) -> None:
        self._path.pop()
        self._draw()
        self._resized()
