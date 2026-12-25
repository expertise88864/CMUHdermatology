"""「小工具」頁的卡片：名稱、做什麼用、一顆明顯的按鈕；整塊都可以點。

按下後按鈕先變成「開啟中…」，程式要幾秒才出現時才不會以為沒按到、又按一次。
已經開著、再按一次也沒有用的程式（排班、打卡、會診），改成告訴使用者去哪裡找它。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import wrap_to

_LOOK_EVERY_MS = 1500
_OPENING_MS = 4000


class ToolCard(ttk.Frame):
    """一個可以開啟的程式。

    `running` 回答它是不是開著；`where` 有寫時，開著就不能再開一個，改顯示這句話。
    """

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, note: str, command: Callable[[], Any],
                 running: Callable[[], bool], where: str = "") -> None:
        super().__init__(parent, style="Tool.TFrame", padding=(fonts.px(22), fonts.px(20)), cursor="hand2")
        self.title = title
        self._note_text, self._command, self._running, self._where = note, command, running, where
        self._apart = (fonts.px(12), 0)
        self._timers: dict[str, str] = {}
        self._down = self._opening = self._already = False
        self.columnconfigure(1, weight=1)
        ttk.Label(self, text=title, font=fonts.get(19, bold=True), padding=0).grid(row=0, column=0, columnspan=2, sticky="w")
        self._note = ttk.Label(self, text=note, font=fonts.get(14), foreground=theme.MUTED, justify="left", padding=0)
        self._note.grid(row=1, column=0, columnspan=2, sticky="nw", pady=(fonts.px(6), 0))
        self.rowconfigure(1, weight=1)
        self.button = ttk.Button(self, text="開啟", style="Primary.TButton", width=8, padding=(fonts.px(12), fonts.px(8)), command=self.open)
        self.button.grid(row=2, column=0, sticky="w", pady=(fonts.px(16), 0))
        self.rowconfigure(2, minsize=self.button.winfo_reqheight() + fonts.px(16))            # 按鈕收起來時卡片一樣高
        self._state = ttk.Label(self, text="", font=fonts.get(13), foreground=theme.GOOD, padding=0)
        self._state.grid(row=2, column=1, sticky="w", padx=(fonts.px(12), 0), pady=(fonts.px(16), 0))
        self.bind("<Configure>", lambda e: wrap_to(self._note, max(fonts.px(100), e.width - 2 * fonts.px(22))))
        self.bind("<Enter>", self._entered)
        self.bind("<Leave>", lambda _e: self._light(False))
        for part in (self, *(one for one in self.winfo_children() if one is not self.button)):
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
        self._state.configure(text="● 執行中" if running else "")
        self._show()

    def _show(self) -> None:
        self._note.configure(text=self._where if self._already else self._note_text)
        self.button.configure(text="開啟中…" if self._opening else "開啟")
        self.button.state(["disabled" if self._opening else "!disabled"])
        if self._already:
            self.button.grid_remove()
            self._state.grid(column=0, columnspan=2, padx=0)
            self._light(False)
        else:
            self.button.grid()
            self._state.grid(column=1, columnspan=1, padx=self._apart)
        self.configure(cursor="arrow" if self._opening or self._already else "hand2")

    def _entered(self, _event: Any) -> None:
        self._look()
        self._light(True)

    def _light(self, on: bool) -> None:
        on = on and not self._already
        self.state(["active" if on else "!active"])
        self.button.state(["active" if on else "!active"])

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
