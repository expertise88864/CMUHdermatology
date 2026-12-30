"""排班結果的視窗：一句話的結論和幾張表格，原本的整份文字按「看完整的計算過程」才出來（使用者 2026-12-28）。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.roster.result_tables import Table
from cmuh_common.ui_layout import ScrollArea, open_window

WIDE = 860


class ResultWindow(tk.Toplevel):
    """`accept` 有給時是預覽，下面有「套用」「取消」；沒有給就只有「關閉」。"""

    def __init__(self, parent: tk.Misc, title: str, said: str, tables: Sequence[Table], whole: str, accept: Callable[[ResultWindow], object] | None = None) -> None:
        super().__init__(parent, background=theme.SURFACE)
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.fonts = theme.Fonts(self)
        px = self.fonts.px
        foot = tk.Frame(self, background=theme.SURFACE)
        foot.pack(side="bottom", fill="x", padx=px(22), pady=(px(8), px(14)))
        if accept is None:
            ttk.Button(foot, text="關閉", command=self.destroy).pack(side="right")
        else:
            ttk.Button(foot, text="取消", command=self.destroy).pack(side="right")
            ttk.Button(foot, text="套用", style="Primary.TButton", command=lambda: accept(self)).pack(side="right", padx=(0, px(8)))
        self._switch = self._label(foot, "看完整的計算過程", 13, theme.LINK)
        self._switch.configure(cursor="hand2", takefocus=True)
        self._switch.pack(side="left")
        for key in ("<Button-1>", "<Return>", "<space>"):
            self._switch.bind(key, lambda _e: self.turn())
        head = tk.Frame(self, background=theme.SURFACE)
        head.pack(fill="x", padx=px(22), pady=(px(18), px(6)))
        self._label(head, title, 17, bold=True).pack(anchor="w")
        self._label(head, said, 14, theme.MUTED, wide=WIDE - 60).pack(anchor="w", pady=(px(4), 0))
        self.area = ScrollArea(self, widest=WIDE)
        self.area.pack(fill="both", expand=True, padx=(px(22), px(6)))
        self.whole = tk.Text(self, wrap="none", font=("Consolas", 10), borderwidth=0, highlightthickness=0, background=theme.SURFACE)
        self.whole.insert("1.0", whole)
        self.whole.configure(state="disabled")
        for table in tables:
            self._table(table)
        if not tables:
            self.turn()
            self._switch.pack_forget()
        self._wheel(self.area.body)
        open_window(self, WIDE + 40, 660, least=(640, 420))
        self.bind("<Escape>", lambda _e: self.destroy())
        self.focus_set()

    def _label(self, master: tk.Misc, text: str, size: float, ink: str = theme.INK, bold: bool = False, wide: int = 0) -> tk.Label:
        if wide:
            text = text.replace(" ", "\u00a0")         # Tk 遇到空白就換行，「42 個半天」會被拆成兩行
        return tk.Label(master, text=text, font=self.fonts.get(size, bold), foreground=ink, background=theme.SURFACE, padx=0, pady=0, borderwidth=0,
                        justify="left", anchor="w", wraplength=self.fonts.px(wide) if wide else 0)

    def _wheel(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self.area.wheel)
        for child in widget.winfo_children():
            self._wheel(child)

    def turn(self) -> None:
        """在表格和整份文字之間切換。"""
        whole = bool(self.area.winfo_manager())
        show, hide = (self.whole, self.area) if whole else (self.area, self.whole)
        hide.pack_forget()
        show.pack(fill="both", expand=True, padx=(self.fonts.px(22), self.fonts.px(6)))
        self._switch.configure(text="回到表格" if whole else "看完整的計算過程")

    def _table(self, table: Table) -> None:
        """只有橫線；文字靠左、數字靠右，表頭和資料對齊。"""
        px = self.fonts.px
        body = self.area.body
        self._label(body, table.title, 15, bold=True).pack(anchor="w", pady=(px(14), px(4)))
        grid = tk.Frame(body, background=theme.SURFACE)
        grid.pack(anchor="w", fill="x")
        last = len(table.heads) - 1
        grid.columnconfigure(last + 1, weight=1)                 # 剩下的寬度留在最右邊，數字才不會離名字太遠
        for column in table.right:
            grid.columnconfigure(column, minsize=px(88))
        wide = 0 if table.right else max(180, WIDE - 60 - 150 * last)

        def line(row: int, cells: Sequence[str], head: bool = False) -> list[tk.Label]:
            made = []
            for column, text in enumerate(cells):
                one = self._label(grid, text, 13 if head else 14, theme.MUTED if head or text == "—" else theme.INK, wide=wide if column == last else 0)
                one.grid(row=2 * row, column=column, sticky="ne" if column in table.right else "nw", padx=(0, px(22)), pady=px(4))
                made.append(one)
            tk.Frame(grid, background=theme.LINE if head else theme.HAIRLINE, height=1).grid(row=2 * row + 1, column=0, columnspan=last + 1, sticky="ew")
            return made

        if any(table.heads):
            line(0, table.heads, head=True)
        cut = len(table.rows) > table.most + 2
        for n, cells in enumerate(table.rows[:table.most] if cut else table.rows, 1):
            line(n, cells)
        if cut:
            more = self._label(body, f"還有 {len(table.rows) - table.most} 列，全部顯示", 13, theme.LINK)
            more.configure(cursor="hand2")
            more.pack(anchor="w", pady=(px(6), 0))

            def rest(_event: Any) -> None:
                more.destroy()
                for n, cells in enumerate(table.rows[table.most:], table.most + 1):
                    for one in line(n, cells):
                        self._wheel(one)
            more.bind("<Button-1>", rest)
