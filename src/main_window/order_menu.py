"""F4 醫令選單：按 F4 → 勾選 → 按「帶入」→ 照順序打進 HIS。

輸入和保護在 `cmuh_common/his_orders.py`；這裡是選單視窗、設定頁裡的清單，和把它們接起來的部分。
"""
from __future__ import annotations

import ctypes
import logging
import threading
import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from cmuh_common import his_orders, ui_theme as theme
from cmuh_common.his_diagnosis import Stopped
from cmuh_common.his_orders import Order
from cmuh_common.his_window import bring_window_front
from cmuh_common.hotkey_state import SubsystemInterrupted
from cmuh_common.ui_layout import px
from cmuh_common.window_icon import apply_tk_window_icon
from main_window.ask_doctor import ask


class OrderChooser:
    """勾選要輸入哪些醫令。`answer` 是勾選的（照清單順序）；取消或關掉是空的。"""

    WIDE = 300                                  # 名稱那一欄多寬

    def __init__(self, root: tk.Misc, fonts: theme.Fonts, orders: Sequence[Order]) -> None:
        self.answer: list[Order] = []
        self.closed = threading.Event()
        self._orders = list(orders)
        px = fonts.px
        self.window = window = tk.Toplevel(root, background=theme.SURFACE)
        window.withdraw()
        window.title("選擇要輸入的醫令")
        apply_tk_window_icon(window)
        window.resizable(False, False)
        window.attributes("-topmost", True)
        box = tk.Frame(window, background=theme.SURFACE)
        box.pack(fill="both", expand=True, padx=px(18), pady=px(14))

        def label(parent: tk.Misc, text: str, size: float, ink: str = theme.INK, bold: bool = False) -> tk.Label:
            return tk.Label(parent, text=text, font=fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w",
                            justify="left", padx=0, pady=0, wraplength=px(self.WIDE))

        label(box, "勾選要輸入的醫令", 15, bold=True).pack(fill="x")
        label(box, "可以勾好幾個，會由上到下依序輸入。", 13, theme.MUTED).pack(fill="x", pady=(px(3), px(8)))
        table = tk.Frame(box, background=theme.SURFACE)
        table.pack(fill="x")
        table.columnconfigure(1, minsize=px(self.WIDE), weight=1)
        self._ticks = [tk.BooleanVar(window) for _order in orders]
        self._boxes: list[ttk.Checkbutton] = []
        for n, (order, ticked) in enumerate(zip(orders, self._ticks, strict=True)):
            if n:
                tk.Frame(table, height=1, background=theme.HAIRLINE).grid(row=2 * n - 1, column=0, columnspan=3, sticky="ew")
            check = ttk.Checkbutton(table, text=str(n + 1) if n < 9 else "", variable=ticked, command=self._count)
            check.grid(row=2 * n, column=0, sticky="w")
            self._boxes.append(check)
            for at, word in enumerate((label(table, order.name, 15), label(table, order.code, 13, theme.MUTED)), 1):
                word.grid(row=2 * n, column=at, sticky="nsew", ipady=px(7), padx=(px(4 if at == 1 else 16), 0))
                word.bind("<Button-1>", lambda _e, check=check: check.invoke())
        foot = tk.Frame(box, background=theme.SURFACE)
        foot.pack(fill="x", pady=(px(14), 0))
        self._total = label(foot, "", 13, theme.MUTED)
        self._total.pack(side="left")
        self._enter = theme.button(foot, "帶入", self._accept, main=True)
        self._cancel = theme.button(foot, "取消", self.close)
        self._cancel.pack(side="right")
        self._enter.pack(side="right", padx=(0, px(8)))
        window.bind("<Return>", lambda _e: self._entered())
        window.bind("<Escape>", lambda _e: self.close())
        window.bind("<Key>", self._typed)
        window.protocol("WM_DELETE_WINDOW", self.close)
        self._count()

    def _entered(self) -> None:
        """Enter：用 Tab 移到「取消」時就是取消，不能照樣帶入。"""
        if self.window.focus_get() is self._cancel:
            self.close()
        else:
            self._accept()

    def _typed(self, event: tk.Event) -> None:
        if event.char.isascii() and event.char.isdecimal() and 0 < int(event.char) <= len(self._boxes):
            self._boxes[int(event.char) - 1].invoke()

    def _count(self) -> None:
        total = sum(tick.get() for tick in self._ticks)
        self._total.configure(text=f"已勾 {total} 個　Enter 帶入" if total else "數字鍵 勾選　Esc 關閉")
        self._enter.state(["!disabled" if total else "disabled"])

    def _accept(self) -> None:
        chosen = [order for order, tick in zip(self._orders, self._ticks, strict=True) if tick.get()]
        if chosen:
            self.answer = chosen
            self.close()

    def show(self) -> None:
        window = self.window
        window.update_idletasks()
        wide, tall = window.winfo_reqwidth(), window.winfo_reqheight()
        window.geometry(f"+{max(0, (window.winfo_screenwidth() - wide) // 2)}+{max(0, (window.winfo_screenheight() - tall) // 3)}")
        window.deiconify()
        window.lift()
        window.focus_force()
        frame = int(window.wm_frame(), 16)
        if ctypes.windll.user32.GetForegroundWindow() != frame:         # 醫院系統在前面時，Windows 不一定讓我們拿到鍵盤
            bring_window_front(frame)
            window.focus_force()

    def close(self) -> None:
        if not self.closed.is_set():
            try:
                self.window.destroy()           # 先消失再通知，游標才回得到醫院系統
            finally:
                self.closed.set()


class OrderList(ttk.Frame):
    """設定頁：F4 選單的清單。可以改名稱、改代碼、換順序、新增、移除。"""

    def __init__(self, parent: tk.Misc, edited: Callable[[], None], drawn: Callable[[], None]) -> None:
        super().__init__(parent)
        self._edited, self._drawn = edited, drawn
        self._rows: list[tuple[tk.StringVar, tk.StringVar]] = []
        self._table = ttk.Frame(self, style="Card.TFrame", padding=(px(self, 16), px(self, 8)))
        self._table.pack(anchor="w")
        self._add = ttk.Button(self, text="新增一項", command=self.add)
        self._add.pack(anchor="w", pady=(px(self, 8), 0))

    def value(self) -> list[Order]:
        return [Order(name.get().strip(), code.get().strip()) for name, code in self._rows]

    def set(self, orders: Sequence[Order]) -> None:
        self._rows = [self._row(*order) for order in orders]
        self._draw()

    def _row(self, name: str, code: str) -> tuple[tk.StringVar, tk.StringVar]:
        row = tk.StringVar(self, name), tk.StringVar(self, code)
        for var in row:
            var.trace_add("write", lambda *_a: self._edited())
        return row

    def add(self) -> None:
        if len(self._rows) < his_orders.MOST:
            self._rows.append(self._row("", ""))
            self._draw()
            self._names[-1].focus_set()
            self._edited()

    def move(self, at: int, to: int) -> None:
        self._rows.insert(to, self._rows.pop(at))
        self._draw()
        self._edited()

    def remove(self, at: int) -> None:
        del self._rows[at]
        self._draw()
        self._edited()

    def _draw(self) -> None:
        for old in self._table.winfo_children():
            old.destroy()
        self._names: list[ttk.Entry] = []
        for column, title in enumerate(("", "名稱", "醫令代碼")):
            ttk.Label(self._table, text=title, style="Note.TLabel", padding=0).grid(row=0, column=column, sticky="w", pady=(0, px(self, 4)))
        last = len(self._rows) - 1
        for n, (name, code) in enumerate(self._rows):
            line, gap = n + 1, px(self, 4)
            ttk.Label(self._table, text=str(n + 1), style="Note.TLabel", padding=0, width=3).grid(row=line, column=0, sticky="w", pady=gap)
            entry = ttk.Entry(self._table, textvariable=name, width=34)
            entry.grid(row=line, column=1, padx=(0, px(self, 12)), pady=gap)
            self._names.append(entry)
            ttk.Entry(self._table, textvariable=code, width=11).grid(row=line, column=2, padx=(0, px(self, 12)), pady=gap)
            for column, title, usable, press in ((3, "上移", n > 0, lambda n=n: self.move(n, n - 1)),
                                                 (4, "下移", n < last, lambda n=n: self.move(n, n + 1)),
                                                 (5, "移除", True, lambda n=n: self.remove(n))):
                button = ttk.Button(self._table, text=title, style="Link.TButton", command=press)
                button.state(["!disabled" if usable else "disabled"])
                button.grid(row=line, column=column, pady=gap)
        self._add.state(["disabled" if len(self._rows) >= his_orders.MOST else "!disabled"])
        self._drawn()


def _listed(orders: Sequence[Order]) -> str:
    return "\n".join(f"{order.code}  {order.name}" for order in orders)


def _so_far(chosen: Sequence[Order], done: Sequence[Order]) -> str:
    """停下來時，哪幾個送出了、哪幾個還沒有。"""
    left = [order for order in chosen if order not in done]
    return "".join(f"{title}：\n{_listed(some)}\n" for title, some in (("已送出", done), ("還沒輸入", left)) if some)


class OrderMenuMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        root: tk.Tk
        _shell_fonts: theme.Fonts
        threshold_settings: dict

        def _run_on_ui_thread(self, callback: Callable[[], Any]) -> bool: ...
        def _show_notice(self, title: str, message: str = "", level: str = "info", auto_close_ms: int | None = 4000) -> None: ...

    def _order_menu_now(self) -> bool:
        """按下 F4（在熱鍵的執行緒裡）。"""
        done: list[Order] = []
        chosen: list[Order] = []
        try:
            page = his_orders.look()
            chosen = self._ask_orders(his_orders.load(self.threshold_settings))
            if chosen:
                logging.info("[F4] 要輸入 %s", "、".join(order.code for order in chosen))
                his_orders.enter(page, chosen, done)
                logging.info("[F4] 已送出 %d 個", len(done))        # 和 F6 一樣，全部送出就不跳提示（使用者 2026-12-24）
            return True
        except Stopped as reason:
            self._show_notice("醫令沒有全部輸入" if done else "沒有輸入醫令", _so_far(chosen, done) + str(reason), "warn", None)
            return False
        except SubsystemInterrupted:
            if chosen:
                self._show_notice("已中止輸入醫令", _so_far(chosen, done) + "請看一下輸入欄有沒有打到一半的代碼。", "warn", None)
            raise

    def _ask_orders(self, orders: Sequence[Order]) -> list[Order]:
        window = ask(self._run_on_ui_thread, lambda: OrderChooser(self.root, self._shell_fonts, orders))
        return window.answer if window else []
