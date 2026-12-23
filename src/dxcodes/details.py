"""右邊那一欄：選到的診斷的完整資料。每一行都可以點來複製。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import ScrollArea

from .book import Book, only_old


class Details(ScrollArea):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, copy: Callable[[str, str], None],
                 look_up: Callable[[str], None], pin: Callable[[str], None]) -> None:
        """`copy(要複製的文字, 說明)`；`look_up(文字)`：拿去搜尋；`pin(代碼)`：釘選或取消。"""
        super().__init__(parent)
        self._fonts, self._copy, self._look_up, self._pin = fonts, copy, look_up, pin

    def clear(self, text: str = "") -> None:
        for child in self.body.winfo_children():
            child.destroy()
        if text:
            self._words(text, self._fonts.get(14), theme.MUTED)
        self.to_top()

    def show(self, book: Book, code: str, pinned: bool) -> None:
        self.clear()
        n, fonts = book.row[code], self._fonts
        shown = only_old(code) or code
        chinese, english = book.chinese[n], book.english[n]
        head = ttk.Frame(self.body)
        head.pack(fill="x")
        tk.Label(head, text=shown, font=fonts.get(22, True, True), foreground=theme.LINK, background=theme.SURFACE,
                 padx=fonts.px(4)).pack(side="left")
        ttk.Button(head, text="取消釘選" if pinned else "釘選", command=lambda: self._pin(code)).pack(side="right")
        ttk.Button(head, text="複製", style="Primary.TButton", command=lambda: self._copy(shown, shown)).pack(
            side="right", padx=fonts.px(6))
        self._title("正式中文名稱")
        self._line(chinese)
        self._title("英文全名")
        self._line(english)
        self._title("中文加英文（開診斷書用）")
        self._line(f"{chinese}（{english}）")
        if only_old(code):
            self._title("只有 ICD-9，官方沒有現行的 ICD-10")
            return self.follow_wheel()
        old = book.old(n)
        self._title("ICD-9（≈ 是相近，不是完全相同）" if old else "ICD-9：官方沒有對應的代碼")
        for one in old:
            self._line(f"{'' if one.same else '≈' + chr(0xa0)}{one.code}　{one.name}", one.code)
        if names := book.aliases.get(n):
            self._title("俗名、縮寫")
            self._words("、 ".join(dict.fromkeys(names)), fonts.get(14), theme.INK)
        family = code[:3]
        ttk.Button(self.body, text=f"看 {family} 開頭的全部代碼", command=lambda: self._look_up(family)).pack(
            anchor="w", padx=fonts.px(4), pady=fonts.px(14))
        self.follow_wheel()

    def _title(self, text: str) -> None:
        tk.Label(self.body, text=text, font=self._fonts.get(13), foreground=theme.MUTED, background=theme.SURFACE,
                 anchor="w", padx=self._fonts.px(4)).pack(fill="x", pady=(self._fonts.px(10), 0))

    def _words(self, text: str, font: object, colour: str) -> tk.Label:
        label = tk.Label(self.body, text=text, font=font, foreground=colour, background=theme.SURFACE, anchor="w",  # type: ignore[arg-type]
                         justify="left", wraplength=self._fonts.px(296), padx=self._fonts.px(4), pady=self._fonts.px(3))
        label.pack(fill="x")
        return label

    def _line(self, text: str, value: str = "") -> None:
        """點了就複製的一行；滑過去會變色。"""
        value = value or text
        label = self._words(text, self._fonts.get(15), theme.INK)
        label.configure(cursor="hand2", takefocus=True, highlightthickness=1, highlightbackground=theme.SURFACE,
                        highlightcolor=theme.LINK)
        label.bind("<Enter>", lambda _e: label.configure(background=theme.HOVER))
        label.bind("<Leave>", lambda _e: label.configure(background=theme.SURFACE))
        for event in ("<Button-1>", "<Return>", "<space>"):
            label.bind(event, lambda _e: self._copy(value, value))
