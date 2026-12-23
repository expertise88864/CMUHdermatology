"""診斷碼快查的左邊：可以收合的分類，以及最下面的「縮寫科別」。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import ScrollArea, px

from . import specialty
from .catalog import Section

_WIDTH = 172


class SideList(ttk.Frame):
    """一次展開一個大分類；再點一次就收起來。放不下時可以捲動。"""

    def __init__(self, parent: tk.Misc, chapters: Sequence[tuple[str, Sequence[Section]]], place: str,
                 picked: Callable[[str], None], shown: Callable[[], bool]) -> None:
        """`picked`：點了哪一類（「感染」或「感染/病毒」）；`shown`：清單現在列的是不是分類的內容（不是搜尋結果或部位圖）。"""
        super().__init__(parent)
        self._call, self._shown, self.opened = picked, shown, ""
        self.current = tk.StringVar(self, place)
        self._area = ScrollArea(self)
        self._area.ask_for(px(self, _WIDTH), 10, theme.SURFACE)
        self._area.pack(fill="both", expand=True)
        body = self._area.body
        self._row(body, place, place, "Side.TRadiobutton")
        self._chapters: dict[str, tuple[ttk.Radiobutton, ttk.Frame]] = {}
        for chapter, sections in chapters:
            head = self._row(body, chapter, chapter, "Shut.Side.TRadiobutton")
            inside = ttk.Frame(body)                    # 次分類縮進去，左邊一條線表示屬於上面那一類
            tk.Frame(inside, background=theme.LINE, width=px(self, 2)).pack(side="left", fill="y", padx=(0, px(self, 6)))
            names = ttk.Frame(inside)
            names.pack(side="left", fill="x", expand=True)
            for section in sections:
                self._row(names, section.name, f"{chapter}/{section.name}", "Inner.Side.TRadiobutton")
            self._chapters[chapter] = head, inside
        self._area.follow_wheel()

    def _row(self, parent: tk.Misc, text: str, value: str, style: str) -> ttk.Radiobutton:
        row = ttk.Radiobutton(parent, text=text, value=value, variable=self.current, style=style, cursor="hand2",
                              command=lambda: self.pick(value))
        row.pack(fill="x", pady=1)
        return row

    def pick(self, value: str) -> None:
        """點了一類。點的是展開中的大分類就收起來，清單照樣列這一整類。"""
        chapter = value.split("/")[0]
        shut = value == chapter == self.opened and self._shown()
        self.open("" if shut else chapter)
        self.current.set(value)
        self._call(value)

    def open(self, chapter: str) -> None:
        """只展開這一類；空字串是全部收起來。"""
        if chapter == self.opened:
            return
        if self.opened in self._chapters:
            head, inside = self._chapters[self.opened]
            head.configure(style="Shut.Side.TRadiobutton")
            inside.pack_forget()
        self.opened = chapter if chapter in self._chapters else ""
        if self.opened:
            head, inside = self._chapters[self.opened]
            head.configure(style="Open.Side.TRadiobutton")
            inside.pack(fill="x", padx=(px(self, 18), 0), pady=(0, px(self, 8)), after=head)
            self.update_idletasks()
            self._area.reveal(head, inside)


class SpecialtyPicker(ttk.Frame):
    """左下角：縮寫照哪幾科認。按了往上打開勾選的面板，勾了馬上生效。"""

    def __init__(self, parent: tk.Misc, over: tk.Misc, fonts: theme.Fonts, ticked: Sequence[str], changed: Callable[[tuple[str, ...]], None],
                 closed: Callable[[], None]) -> None:
        super().__init__(parent)
        self._over, self._changed, self._closed = over, changed, closed
        ttk.Label(self, text="縮寫科別", style="Note.TLabel", padding=(px(self, 12), 0, 0, px(self, 4))).pack(anchor="w")
        self.button = ttk.Button(self, style="Pick.TButton", command=self.toggle, cursor="hand2")
        self.button.pack(fill="x")

        self.panel = ttk.Frame(over, style="Card.TFrame", padding=px(self, 20))
        ttk.Label(self.panel, text="縮寫要照哪幾科的意思", font=fonts.get(17, bold=True), padding=0).pack(anchor="w")
        ttk.Label(self.panel, text="F7「帶入診斷碼」只認勾選的科別；在這裡查縮寫時，勾選的科別排前面。\n"
                  "完整的病名不受影響。「通用」是各科都會寫的，例如 DM、HTN、CKD。", style="Note.TLabel", padding=0,
                  justify="left").pack(anchor="w", pady=(px(self, 6), px(self, 14)))
        grid = ttk.Frame(self.panel)
        grid.pack(fill="x")
        self.ticks: dict[str, tk.BooleanVar] = {}
        rows = -(-len(specialty.NAMES) // 3)
        for n, name in enumerate(specialty.NAMES):          # 由上往下念，和左邊分類的順序一樣
            self.ticks[name] = tk.BooleanVar(self, name in ticked)
            ttk.Checkbutton(grid, text=name, variable=self.ticks[name], command=self._tell, width=14).grid(
                row=n % rows, column=n // rows, sticky="w", pady=px(self, 4), padx=(0, px(self, 8)))
        foot = ttk.Frame(self.panel)
        foot.pack(fill="x", pady=(px(self, 16), 0))
        ttk.Button(foot, text="完成", style="Primary.TButton", command=self.close).pack(side="right")
        ttk.Button(foot, text="只留通用和皮膚科", command=self._reset).pack(side="left")
        self._label()
        over.bind("<Button-1>", self._elsewhere, add="+")

    @property
    def ticked(self) -> tuple[str, ...]:
        return tuple(name for name, tick in self.ticks.items() if tick.get())

    @property
    def is_open(self) -> bool:
        return bool(self.panel.winfo_manager())

    def toggle(self) -> None:
        if self.is_open:
            self.close()
            return
        self.update_idletasks()
        self.panel.place(x=self.button.winfo_rootx() - self._over.winfo_rootx(), anchor="sw",
                         y=self.button.winfo_rooty() - self._over.winfo_rooty() - px(self, 6))
        self.panel.lift()

    def close(self) -> bool:
        """回傳原本是不是開著的。"""
        was = self.is_open
        self.panel.place_forget()
        if was:
            self._closed()
        return was

    def _elsewhere(self, event: Any) -> None:
        """點面板以外的地方就關掉。"""
        if self.is_open and not str(event.widget).startswith(str(self.panel)) and event.widget is not self.button:
            self.close()

    def _reset(self) -> None:
        for name, tick in self.ticks.items():
            tick.set(name in specialty.DEFAULT)
        self._tell()

    def _tell(self) -> None:
        self._label()
        self._changed(self.ticked)

    def _label(self) -> None:
        names = self.ticked
        self.button.configure(text="全部科別" if len(names) == len(specialty.NAMES) else "都不認" if not names else
                              "、".join(names) if len(names) < 3 and len("".join(names)) < 9 else f"{names[specialty.SKIN in names]}等 {len(names)} 科")
