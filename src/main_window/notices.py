# -*- coding: utf-8 -*-
"""主視窗的提示訊息：右下角的小視窗，過幾秒自己關掉。

- 不搶輸入焦點：正在 HIS 打字時跳出來，字還是打在 HIS。
- 主視窗縮在工作列時也看得到。
- 熱鍵執行中先不顯示，跑完才出現：熱鍵會確認 HIS 的欄位沒有被別的視窗蓋住，也會擷取
  表格畫面，提示蓋在上面會讓那一步做錯或中止。
- 大小跟著文字；滑鼠停在上面時不會關掉。

訊息的寫法：標題說發生什麼事，內文說有沒有存、接下來怎麼做。
"""
from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from cmuh_common import ui_theme as theme
from cmuh_common.platform_win import set_no_activate, work_area
from cmuh_common.ui_layout import broken_up

#: 寬度與離螢幕邊緣的距離（96 dpi 的像素）
WIDTH, EDGE, GAP = 360, 14, 8
_INKS = {"info": theme.INK, "warn": theme.NEAR.ink, "error": theme.STOPPED.ink}
_DOTS = {"info": theme.GOOD, "warn": theme.NEAR.ink, "error": theme.STOPPED.ink}

Action = tuple[str, Callable[[], Any]]


def reading_ms(text: str, at_least: int) -> int:
    """這段文字至少要顯示多久才讀得完。"""
    return min(max(at_least, 2500 + 90 * len(text)), 20_000)


class Notice:
    """一則提示。視窗先藏著，由 `NoticeStack` 排好位置才顯示。"""

    def __init__(self, stack: NoticeStack, title: str, message: str, level: str,
                 close_ms: int | None, action: Action | None) -> None:
        self.title, self._stack, self._close_ms = title, stack, close_ms
        self._timer: str | None = None
        fonts = stack.fonts
        self.window = window = tk.Toplevel(stack.root)
        window.withdraw()
        window.title(title)
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.configure(background=theme.SURFACE, highlightthickness=1, highlightbackground=theme.LINE,
                         highlightcolor=theme.LINE)
        box = tk.Frame(window, background=theme.SURFACE)
        box.pack(fill="both", expand=True, padx=fonts.px(14), pady=fonts.px(12))
        box.columnconfigure(1, weight=1)

        size = fonts.px(8)
        dot = tk.Canvas(box, width=size, height=size, background=theme.SURFACE, highlightthickness=0)
        dot.create_oval(0, 0, size - 1, size - 1, fill=_DOTS[level], outline=_DOTS[level])
        dot.grid(row=0, column=0, padx=(0, fonts.px(8)))
        self._label(box, title, fonts.get(14, True), _INKS[level], WIDTH - 80).grid(row=0, column=1, sticky="w")
        close = tk.Label(box, text="✕", font=fonts.get(13), background=theme.SURFACE, foreground=theme.MUTED,
                         cursor="hand2", padx=fonts.px(4), pady=0)
        close.grid(row=0, column=2, sticky="ne")
        close.bind("<Button-1>", lambda _e: self.close())
        if message:
            self._label(box, message, fonts.get(13), theme.INK, WIDTH - 50).grid(
                row=1, column=1, columnspan=2, sticky="w", pady=(fonts.px(4), 0))
        if action is not None:
            text, command = action
            self.button = theme.button(box, text, lambda: (self.close(), command()))
            self.button.grid(row=2, column=1, columnspan=2, sticky="w", pady=(fonts.px(10), 0))
        tk.Frame(box, background=theme.SURFACE, width=fonts.px(WIDTH - 30), height=0).grid(row=3, column=0, columnspan=3)
        window.bind("<Enter>", lambda _e: self._wait())
        window.bind("<Leave>", lambda _e: self._count_down())
        window.update_idletasks()
        self.width, self.height = window.winfo_reqwidth(), window.winfo_reqheight()

    def _label(self, parent: tk.Misc, text: str, font: Any, ink: str, wrap: int) -> tk.Label:
        return tk.Label(parent, text=broken_up(text, font, self._stack.fonts.px(wrap)), font=font, background=theme.SURFACE,
                        foreground=ink, justify="left", anchor="w", padx=0, pady=0)

    def place(self, x: int, y: int) -> None:
        self.window.geometry(f"+{x}+{y}")
        if self.window.state() == "withdrawn":
            set_no_activate(self.window)
            self.window.deiconify()
            self._count_down()

    def hide(self) -> None:
        self._wait()
        self.window.withdraw()

    def _wait(self) -> None:
        if self._timer is not None:
            self.window.after_cancel(self._timer)
            self._timer = None

    def _count_down(self) -> None:
        self._wait()
        if self._close_ms is not None:
            self._timer = self.window.after(self._close_ms, self.close)

    @property
    def stays(self) -> bool:
        return self._close_ms is None

    def close(self) -> None:
        self._stack.remove(self)


class NoticeStack:
    """螢幕右下角的一疊提示；先來的在下面，關掉一則其他的往下移。"""

    def __init__(self, root: tk.Tk, fonts: theme.Fonts, busy: Callable[[], bool]) -> None:
        self.root, self.fonts, self._busy = root, fonts, busy
        self.notices: list[Notice] = []
        self._held = False

    def show(self, title: str, message: str, level: str = "info", close_ms: int | None = 4000,
             action: Action | None = None) -> None:
        for same in [n for n in self.notices if n.title == title]:      # 同一件事只留最新的一則
            self._destroy(same)
        if close_ms is not None:
            close_ms = reading_ms(title + message, close_ms)
        self.notices.append(Notice(self, title, message, level, close_ms, action))
        self._held = self._busy()
        self.arrange()

    def refresh(self) -> None:
        """由主視窗每輪呼叫：熱鍵開始時收起來，結束後再顯示。"""
        if self.notices and self._busy() != self._held:
            self._held = not self._held
            self.arrange()

    def remove(self, notice: Notice) -> None:
        if notice in self.notices:
            self._destroy(notice)
            self.arrange()

    def _destroy(self, notice: Notice) -> None:
        self.notices.remove(notice)
        try:
            notice.window.destroy()
        except tk.TclError:
            logging.debug("[提示] 視窗已經不在", exc_info=True)

    def arrange(self) -> None:
        if self._held:
            for notice in self.notices:
                notice.hide()
            return
        left, top, right, bottom = work_area(self.root)
        px = self.fonts.px
        room = bottom - top - 2 * px(EDGE)
        while len(self.notices) > 1 and sum(n.height + px(GAP) for n in self.notices) > room:
            self._destroy(next((n for n in self.notices if not n.stays), self.notices[0]))     # 放不下：先收會自己關的
        y = bottom - px(EDGE)
        for notice in self.notices:
            y -= notice.height
            notice.place(max(left, right - px(EDGE) - notice.width), max(top, y))
            y -= px(GAP)


class NoticesMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _shell_fonts: theme.Fonts
        _subsystem_running: bool
        root: tk.Tk

        def _run_on_ui_thread(self, callback: Callable[[], Any]) -> bool: ...

    _notice_stack: NoticeStack | None = None

    def _show_notice(self, title: str, message: str = "", level: str = "info",
                     auto_close_ms: int | None = 4000, action: Action | None = None) -> None:
        """顯示一則提示；任何執行緒都可以呼叫。`auto_close_ms` 是最短時間，None 表示要使用者自己關。"""
        def render() -> None:
            try:
                if self._notice_stack is None:
                    self._notice_stack = NoticeStack(self.root, self._shell_fonts, lambda: self._subsystem_running)
                self._notice_stack.show(title, message, level, auto_close_ms, action)
            except Exception:
                logging.exception("[提示] 沒有顯示出來：%s", title)

        self._run_on_ui_thread(render)

    def _refresh_notices(self) -> None:
        """由 `process_ui_queue` 每輪呼叫。"""
        if self._notice_stack is not None:
            self._notice_stack.refresh()
