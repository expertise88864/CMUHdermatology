"""「帶入診斷碼」視窗裡的搜尋：打字馬上列出診斷碼，選一個加進清單。

找法和診斷碼快查相同（`dxcodes/search.py`）。清單蓋在原本的診斷上面，選完就收起來。
"""
from __future__ import annotations

import ctypes
import threading
import tkinter as tk
from collections.abc import Callable, Sequence
from ctypes import wintypes
from tkinter import ttk
from typing import TYPE_CHECKING

from cmuh_common import ui_theme as theme

if TYPE_CHECKING:
    from dxcodes.search import Search

LINES = 7                   # 一次列幾個
_PAUSE = 20                 # 停手這麼多毫秒才找，連續打字時不必每個字都找一次
_HINT = "搜尋其他診斷：直接打英文；要打中文，先點這裡"


def typing_method(window: tk.Misc, on: bool) -> None:
    """關掉或還原這個視窗的輸入法。注音開著時數字鍵會變成注音，勾選就沒反應，所以平常先關著。"""
    try:
        imm = ctypes.WinDLL("imm32")
        imm.ImmAssociateContextEx.argtypes = (wintypes.HWND, wintypes.HANDLE, wintypes.DWORD)
        imm.ImmAssociateContext.argtypes = (wintypes.HWND, wintypes.HANDLE)
        imm.ImmAssociateContext.restype = wintypes.HANDLE
        if on:
            imm.ImmAssociateContextEx(window.winfo_id(), None, 0x0010)      # IACE_DEFAULT
        else:
            imm.ImmAssociateContext(window.winfo_id(), None)
    except (OSError, AttributeError):
        pass


class SearchBox:
    def __init__(self, box: tk.Frame, fonts: theme.Fonts, search: Search, picked: Callable[[str, str], None], turned: Callable[[bool], None]) -> None:
        """`picked`：選了哪一個；`turned`：開始或結束搜尋。"""
        self._turned = turned
        self._engine, self._book, self._picked, self._fonts = search, search._book, picked, fonts
        self._warming: threading.Thread | None = None
        self._window = box.winfo_toplevel()
        self._names: list[str] = []
        self._only: dict[str, frozenset[int]] = {}          # 部位診斷只有一部分符合時，是哪幾列
        self._at = 0
        self._timer = ""
        px = fonts.px
        self.text = tk.StringVar(box)
        self.entry = ttk.Entry(box, textvariable=self.text, font=fonts.get(15))
        self.entry.pack(fill="x", ipady=px(2))
        self._hint = tk.Label(self.entry, text=_HINT, font=fonts.get(13), foreground=theme.MUTED, background=theme.SURFACE, cursor="xterm")
        self._hint.place(x=px(10), rely=0.5, anchor="w")
        self._hint.bind("<Button-1>", lambda _e: self._chinese())
        self.entry.bind("<Button-1>", lambda _e: self._chinese(), add=True)
        #: 平常列診斷的地方；搜尋時結果蓋在上面
        self.under = tk.Frame(box, background=theme.SURFACE)
        self.under.pack(fill="both", expand=True, pady=(px(8), 0))
        self._over = tk.Frame(self.under, background=theme.SURFACE)
        self._over.columnconfigure(0, weight=3, uniform="name")
        self._over.columnconfigure(1, weight=2, uniform="name")
        self._rows: list[tuple[tk.Label, ...]] = []
        for n in range(LINES):
            # 英文為主、中文為輔；名稱太長就切掉，不把代碼擠出去
            row = (tk.Label(self._over, font=fonts.get(14), anchor="w", width=1), tk.Label(self._over, font=fonts.get(12), anchor="w", width=1),
                   tk.Label(self._over, font=fonts.get(14), anchor="e"))
            for column, label in enumerate(row):
                label.configure(padx=px(8), pady=px(4), cursor="hand2")
                label.grid(row=n, column=column, sticky="nsew")
                label.bind("<Button-1>", lambda _e, n=n: self._take(n))
                label.bind("<Enter>", lambda _e, n=n: self._mark(n))
            self._rows.append(row)
        self._note = tk.Label(self._over, font=fonts.get(12), foreground=theme.MUTED, background=theme.SURFACE, anchor="w", padx=px(8))
        self._note.grid(row=LINES, column=0, columnspan=3, sticky="ew", pady=(px(4), 0))
        self._strut = tk.Frame(self.under, width=0, background=theme.SURFACE)
        tk.Frame(box, width=px(760), height=0, background=theme.SURFACE).pack()         # 只有一兩個診斷時，搜尋結果也要放得下
        watch = self.text.trace_add("write", lambda *_: self._changed())
        # 不拿掉的話，關掉的視窗連同整本代碼（一百多 MB）會一直留著
        self.entry.bind("<FocusIn>", self._ready, add=True)
        self.entry.bind("<Destroy>", lambda _e: self._closed(watch), add=True)
        self.entry.bind("<Up>", lambda _e: self._move(-1))
        self.entry.bind("<Down>", lambda _e: self._move(1))

    @property
    def busy(self) -> bool:
        """正在搜尋：Enter、Esc 先給搜尋用。"""
        return bool(self.text.get())

    def _chinese(self) -> None:
        typing_method(self._window, True)
        self.entry.focus_set()

    def _ready(self, _event: object = None) -> None:
        """游標進到搜尋欄就先在背景把搜尋要用的表讀好，打字時不必等。只打勾、不搜尋的時候不讀，不多占記憶體。"""
        if self._warming is None:
            self._warming = threading.Thread(target=self._engine.prepare, name="diagnosis-search", daemon=True)
            self._warming.start()

    def _closed(self, watch: str) -> None:
        """視窗關掉了：等著要做的搜尋也不做。"""
        self.text.trace_remove("write", watch)
        if self._timer:
            self.entry.after_cancel(self._timer)
            self._timer = ""

    def begin(self, letter: str) -> None:
        """在清單上直接打字：接著打進搜尋欄。"""
        self.entry.focus_set()
        self.entry.insert("end", letter)

    def clear(self) -> None:
        self.text.set("")
        typing_method(self._window, False)
        self._window.focus_set()

    # ── 結果 ─────────────────────────────────────────────────────────
    def _changed(self) -> None:
        if self._timer:
            self.entry.after_cancel(self._timer)
            self._timer = ""
        self._turned(self.busy)
        if self.busy:
            self._hint.place_forget()
            self._timer = self.entry.after(_PAUSE, self._look_when_ready)
        else:
            self._hint.place(x=self._fonts.px(10), rely=0.5, anchor="w")
            self._over.place_forget()

    def _look_when_ready(self) -> None:
        """背景還在讀搜尋用的表：過一下再來，畫面不停住（主執行緒不可以等那條執行緒）。"""
        if self._warming is not None and self._warming.is_alive():
            self._timer = self.entry.after(_PAUSE, self._look_when_ready)
        else:
            self._look()

    def _look(self) -> None:
        self._timer = ""
        query = self.text.get().strip()
        if len(query) < 2 and query.isascii():
            self._only = {}
            self._list([], "再打一個字")
            return
        found = self._engine.find(query, limit=LINES)
        self._only = found.only
        names = [name for name in found.items if name[0] != "~"]                # 只有 ICD-9 的舊碼不能帶入
        more = found.total - len(names)
        self._list(names, found.note or (f"還有 {more} 個，多打一個詞可以縮小範圍。" if more > 0 else "") if names else "找不到。可以試試英文，或只打前面幾個字。")

    def _list(self, names: Sequence[str], note: str) -> None:
        self._names = list(names)
        for n, row in enumerate(self._rows):
            for label, text in zip(row, self._words(names[n]) if n < len(names) else ("", "", ""), strict=True):
                label.configure(text=text)
        self._note.configure(text=note)
        self._mark(0)
        if not self._over.winfo_manager():
            self._strut.configure(height=self._over.winfo_reqheight())          # 診斷很少時視窗太矮，結果會被切掉
            self._strut.pack(side="right")
            self._over.place(x=0, y=0, relwidth=1, relheight=1)
            self._over.lift()

    def _words(self, name: str) -> tuple[str, str, str]:
        """英文、中文、代碼。"""
        if name[0] == "@":
            from dxcodes import catalog
            group = catalog.GROUP[name[1:]]
            return group.english, group.name, "選部位"
        return self._book.english[self._book.row[name]], self._book.chinese[self._book.row[name]], name

    def _mark(self, at: int) -> None:
        self._at = at
        for n, row in enumerate(self._rows):
            shade = theme.HOVER if n == at < len(self._names) else theme.SURFACE
            for label, ink in zip(row, (theme.INK, theme.MUTED, theme.MUTED), strict=True):
                label.configure(background=shade, foreground=ink)

    def _move(self, step: int) -> str:
        if self._names:
            self._mark((self._at + step) % len(self._names))
        return "break"

    # ── 選 ───────────────────────────────────────────────────────────
    def take(self) -> None:
        """Enter：選標起來的那一個。剛打完字、還沒列出來時先找。"""
        if self._timer:
            self.entry.after_cancel(self._timer)
            self._look()
        self._take(self._at)

    def _take(self, n: int) -> None:
        if n >= len(self._names):
            return
        name = self._names[n]
        if name[0] == "@":                  # 分部位的診斷：列出它的代碼，再打部位可以縮小
            from dxcodes.book import visit
            only = self._only.get(name)                     # 「第二度灼傷」只列第二度的
            rows = [row for row in self._book.members[name[1:]] if visit(self._book.codes[row]) in ("", "A") and (only is None or row in only)]
            rows.sort(key=lambda row: "nspecified" not in self._book.english[row])          # 沒寫部位的排第一
            title = self._words(name)[1] if only is None else self.text.get().strip()
            self.text.set(title + " ")
            self.entry.after_cancel(self._timer)
            self._timer = ""
            self.entry.icursor("end")
            self._list([self._book.codes[row] for row in rows[:LINES]], f"共 {len(rows)} 個。接著打部位可以縮小，例如「{title} 右腳」。")
            return
        self.clear()
        self._picked(name, self._book.chinese[self._book.row[name]])
