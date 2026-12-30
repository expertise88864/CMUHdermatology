"""一個小視窗、一次一頁：查院方網頁等慢的事在背景做，做完換下一頁。預約掛號、取消掛號共用。"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import broken_up
from cmuh_common.window_icon import apply_tk_window_icon


class PageDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, title: str, subject: str = "") -> None:
        super().__init__(parent, background=theme.SURFACE)
        self.withdraw()
        self.title(title)
        apply_tk_window_icon(self)
        self.transient(parent.winfo_toplevel())  # type: ignore[call-overload]
        self.resizable(False, False)
        self._fonts, self._subject = fonts, subject
        self._answers: queue.SimpleQueue[tuple[Callable[[Any], None], Any]] = queue.SimpleQueue()
        self.bind("<Escape>", lambda _e: self._leave())
        self.protocol("WM_DELETE_WINDOW", self._leave)

    def _appear(self, parent: tk.Misc) -> None:
        """第一頁排好之後才出現，不會先閃一個空視窗。"""
        self._listen()
        self.update_idletasks()
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_reqwidth()) // 2
        self.geometry(f"+{max(0, x)}+{top.winfo_rooty() + self._fonts.px(140)}")
        self.deiconify()

    @property
    def in_use(self) -> bool:
        """有打到一半或正在送出的東西：不可以自動關掉。"""
        return False

    def _leave(self) -> None:
        """使用者按 Esc 或右上角的關閉。"""
        self.destroy()

    # ── 背景工作 ─────────────────────────────────────────────────────
    def _in_background(self, work: Callable[[], Any], then: Callable[[Any], None]) -> None:
        def run() -> None:
            try:
                answer: Any = work()
            except Exception as error:
                answer = error
            self._answers.put((then, answer))
        threading.Thread(target=run, name="page-dialog", daemon=True).start()

    def _listen(self) -> None:
        try:
            while True:
                then, answer = self._answers.get_nowait()
                then(answer)
        except queue.Empty:
            pass
        self.after(80, self._listen)

    # ── 畫面 ─────────────────────────────────────────────────────────
    def _page(self, title: str, note: str = "") -> tuple[ttk.Frame, ttk.Frame]:
        for old in self.winfo_children():
            old.destroy()
        px = self._fonts.px
        page = ttk.Frame(self, padding=(px(22), px(18)))
        page.pack(fill="both", expand=True)
        ttk.Label(page, text=title, style="Heading.TLabel", padding=0).pack(anchor="w")
        if self._subject:
            ttk.Label(page, text=self._subject, padding=0, font=self._fonts.get(15)).pack(anchor="w", pady=(px(8), 0))
        if note:
            ttk.Label(page, text=broken_up(note, self._fonts.get(13), px(440)), style="Note.TLabel", padding=0, justify="left",
                      wraplength=px(480)).pack(anchor="w", pady=(px(6), 0))
        body, buttons = ttk.Frame(page), ttk.Frame(page)
        body.pack(fill="both", expand=True)
        buttons.pack(anchor="e", pady=(px(18), 0))
        return body, buttons

    def _buttons(self, frame: ttk.Frame, *wanted: tuple[str, Callable[[], object], str]) -> list[ttk.Button]:
        made = []
        for n, (text, command, style) in enumerate(wanted):
            button = ttk.Button(frame, text=text, command=command, style=style or "TButton")
            button.pack(side="left", padx=(self._fonts.px(8) if n else 0, 0))
            made.append(button)
        return made

    def _form(self, body: ttk.Frame, patient: tk.StringVar, birthday: tuple[tuple[tk.StringVar, str], ...],
              status: tk.StringVar, enter: Callable[[], None]) -> ttk.Entry:
        """證號和生日的空格；`birthday` 是（內容, 單位）。"""
        px = self._fonts.px
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text="身分證字號或病歷號碼", padding=0).grid(row=0, column=0, sticky="w", pady=(px(14), 0))
        entry = ttk.Entry(body, textvariable=patient, width=18)
        entry.grid(row=0, column=1, sticky="w", padx=(px(14), 0), pady=(px(14), 0))
        entry.bind("<Return>", lambda _e: enter())
        ttk.Label(body, text="生日", padding=0).grid(row=1, column=0, sticky="w", pady=(px(10), 0))
        line = ttk.Frame(body)
        line.grid(row=1, column=1, sticky="w", padx=(px(14), 0), pady=(px(10), 0))
        for var, unit in birthday:
            box = ttk.Entry(line, textvariable=var, width=4)
            box.pack(side="left")
            box.bind("<Return>", lambda _e: enter())
            ttk.Label(line, text=unit, padding=0).pack(side="left", padx=(px(6), px(12)))
        ttk.Label(body, textvariable=status, style="Note.TLabel", padding=0, justify="left",
                  wraplength=px(440)).grid(row=2, column=0, columnspan=2, sticky="w", pady=(px(12), 0))
        return entry
