"""「小工具」頁的程式清單：一列一個，整列都可以點；右邊寫「開啟」或「執行中」。

按下後右邊先變成「開啟中…」，程式要幾秒才出現時才不會以為沒按到、又按一次。
已經開著、再按一次也沒有用的程式（排班、打卡、會診），改成告訴使用者去哪裡找它。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import wrap_to

_LOOK_EVERY_MS = 1500
_OPENING_MS = 4000


def heading(parent: tk.Misc, fonts: theme.Fonts, text: str) -> None:
    """一區的標題，下面一條線。"""
    tk.Label(parent, text=text, font=fonts.get(15, True), background=theme.SURFACE, foreground=theme.INK, anchor="w", padx=0, pady=0).pack(fill="x", pady=(0, fonts.px(8)))
    tk.Frame(parent, background=theme.INK, height=1).pack(fill="x")


class ToolRow(tk.Frame):
    """一個可以開啟的程式。

    `running` 回答它是不是開著；`where` 有寫時，開著就不能再開一個，改顯示這句話。
    """

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, note: str, command: Callable[[], Any],
                 running: Callable[[], bool], where: str = "") -> None:
        super().__init__(parent, background=theme.SURFACE, cursor="hand2", takefocus=True, highlightthickness=1, highlightbackground=theme.SURFACE, highlightcolor=theme.LINK)
        self.title, px = title, fonts.px
        self._note_text, self._command, self._running, self._where = note, command, running, where
        self._timers: dict[str, str] = {}
        self._down = self._opening = self._already = self._on = False
        self.columnconfigure(1, weight=1)

        def words(text: str, size: float, ink: str, bold: bool = False) -> tk.Label:
            return tk.Label(self, text=text, font=fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w", justify="left", padx=0, pady=0)

        name = words(title, 18, theme.INK, True)
        name.grid(row=0, column=0, sticky="w", padx=(px(8), 0), pady=px(15))
        self.columnconfigure(0, minsize=px(136))
        self._note = words(note, 14, theme.MUTED)
        self._note.grid(row=0, column=1, sticky="ew", padx=(0, px(12)))
        self.state_text = words("開啟", 14, theme.LINK, True)
        self.state_text.grid(row=0, column=2, sticky="e", padx=(0, px(8)))
        tk.Frame(self, background=theme.LINE, height=1).grid(row=1, column=0, columnspan=3, sticky="ew")
        self._parts = (self, name, self._note, self.state_text)
        self._note.bind("<Configure>", lambda e: wrap_to(self._note, max(px(100), e.width)))
        self.bind("<Enter>", self._entered)
        self.bind("<Leave>", lambda _e: self._light(False))
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _e: self.open())
        for part in self._parts:
            part.bind("<Button-1>", self._pressed)
            part.bind("<ButtonRelease-1>", self._released)
        self.bind("<Map>", lambda _e: self._look())
        self.bind("<Destroy>", lambda e: self._stop() if e.widget is self else None)

    def open(self) -> None:
        if self._opening or self._already:
            return
        self._opening = True
        self._show()
        self._later("opening", _OPENING_MS, self._opened)
        self.update_idletasks()
        self._command()

    def _opened(self) -> None:
        self._opening = False
        self._look()

    def _look(self) -> None:
        """每隔一下看程式有沒有開著；看不到這一頁時不查，但計時不停。

        使用者 2026-12-25：從右下角關掉打卡程式後一直寫執行中，換頁再回來才能按開啟。
        當時的原因沒有重現出來，所以不只靠重新出現時才接著查，滑鼠移到卡片上也會馬上查。
        """
        self._later("look", _LOOK_EVERY_MS, self._look)
        if not self.winfo_viewable():
            return
        running = self._running()
        self._already = running and bool(self._where)
        if self._already:
            self._opening = False
        self._on = running
        self._show()

    def _show(self) -> None:
        self._note.configure(text=self._where if self._already else self._note_text)
        text, ink = ("開啟中…", theme.MUTED) if self._opening else ("執行中", theme.GOOD) if self._on else ("開啟", theme.LINK)
        self.state_text.configure(text=text, foreground=ink)
        self.configure(cursor="arrow" if self._opening or self._already else "hand2")
        if self._already:
            self._light(False)

    def _entered(self, _event: Any) -> None:
        self._look()
        self._light(True)

    def _light(self, on: bool) -> None:
        on = on and not self._already
        for part in self._parts:
            part.configure(background=theme.HOVER if on else theme.SURFACE)

    def _pressed(self, _event: Any) -> None:
        self._down = True

    def _released(self, event: Any) -> None:
        pressed, self._down = self._down, False
        x, y = event.x_root - self.winfo_rootx(), event.y_root - self.winfo_rooty()
        if pressed and 0 <= x < self.winfo_width() and 0 <= y < self.winfo_height():       # 按住後移開再放：不開
            self.open()

    def _later(self, name: str, wait: int, call: Callable[[], None]) -> None:
        if name in self._timers:
            self.after_cancel(self._timers[name])
        self._timers[name] = self.after(wait, call)

    def _stop(self) -> None:
        for timer in self._timers.values():
            self.after_cancel(timer)
        self._timers.clear()
