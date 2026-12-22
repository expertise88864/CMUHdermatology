# -*- coding: utf-8 -*-
"""打卡程式設定視窗的畫面。存檔、重啟與診斷由 `autoclock.ClockApp` 處理。"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from . import ui_theme as theme, ui_widgets
from .ui_layout import SidePages, card, px, row, section

ADD_NEW_ACCOUNT_TEXT = "＋ 新增帳號"
_DAYS = (("mon", "一"), ("tue", "二"), ("wed", "三"), ("thu", "四"), ("fri", "五"), ("sat", "六"))
_TIMES = (("am_in", "早班", "07:31 起"), ("midday_in", "午上", "12:30 起"), ("midday_out", "午下", "12:00 起"),
          ("pm_out", "午退", "17:00 起"), ("eve_out", "晚退", "21:00 起"))


class ClockSettingsView:
    """由 `autoclock.ClockApp` 繼承。"""

    if TYPE_CHECKING:        # 向視窗借用的東西
        accounts: list[dict[str, Any]]
        debug_dir: str

        def _make_diag_bundle(self) -> None: ...
        def _on_toggle_page_source(self) -> None: ...
        def _purge_debug_dumps(self) -> None: ...
        def delete_account(self) -> None: ...
        def save_account(self) -> None: ...
        def save_and_bg(self) -> None: ...

    def _build_view(self, window: tk.Tk, store_page_source: bool) -> None:
        ui_widgets.install(window)
        window.configure(background=theme.SURFACE)
        window.geometry(f"{px(window, 860)}x{px(window, 640)}")
        window.minsize(px(window, 760), px(window, 560))
        pages = self.pages = SidePages(window)
        pages.pack(fill="both", expand=True, padx=px(window, 20), pady=px(window, 16))
        self.user_var, self.pass_var = tk.StringVar(window), tk.StringVar(window)
        self.show_pass_var = tk.BooleanVar(window)
        self.schedule_vars = {f"{day}_{time}": tk.BooleanVar(window) for day, _n in _DAYS for time, _t, _s in _TIMES}
        self.store_page_source_var = tk.BooleanVar(window, store_page_source)
        self.runtime_summary_var = tk.StringVar(window, "正在讀取這台電腦的紀錄…")
        accounts, status, debug = pages.add("帳號與時間", scroll=False), pages.add("執行狀況", scroll=False), pages.add("排查問題")
        self._build_accounts(accounts)
        ttk.Button(pages.footer, text="儲存並開始自動打卡", style="Primary.TButton", command=self.save_and_bg).pack(side="left")
        self.note = ttk.Label(pages.footer, text="會關閉這個視窗，在背景執行。", style="Note.TLabel")
        self.note.pack(side="left", padx=px(window, 10))
        pages.open("帳號與時間")
        self.populate_listbox()
        self._choose(1 if self.accounts else 0)
        window.update_idletasks()          # 先讓人看到第一頁，再做還沒打開的幾頁
        self._build_status(status)
        self._build_debug(debug)

    # ── 帳號與時間 ───────────────────────────────────────────────────
    def _build_accounts(self, page: ttk.Frame) -> None:
        gap = px(page, 20)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)
        left = ttk.Frame(page)
        left.grid(row=0, column=0, sticky="ns", padx=(0, gap))
        section(left, "帳號", first=True)
        self.listbox = tk.Listbox(left, width=16, selectmode=tk.SINGLE, exportselection=False)
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        right = ttk.Frame(page)
        right.grid(row=0, column=1, sticky="new")
        section(right, "登入資料", first=True)
        form = ttk.Frame(right)
        form.pack(anchor="w")
        ttk.Label(form, text="員工編號").grid(row=0, column=0, sticky="w", padx=(0, px(page, 12)))
        ttk.Entry(form, textvariable=self.user_var, width=24).grid(row=0, column=1, pady=px(page, 3))
        ttk.Label(form, text="密碼").grid(row=1, column=0, sticky="w")
        self.pass_entry = ttk.Entry(form, textvariable=self.pass_var, show="●", width=24)
        self.pass_entry.grid(row=1, column=1, pady=px(page, 3))
        ttk.Checkbutton(form, text="顯示", variable=self.show_pass_var, command=self._show_password).grid(
            row=1, column=2, padx=px(page, 8))

        section(right, "自動打卡時間", "勾選的時段會自動打卡。")
        table = ttk.Frame(right)
        table.pack(anchor="w")
        for column, (_key, name, start) in enumerate(_TIMES, 1):
            head = ttk.Frame(table)
            head.grid(row=0, column=column, padx=px(page, 10), pady=(0, px(page, 4)))
            ttk.Label(head, text=name, padding=0).pack()
            ttk.Label(head, text=start, style="Note.TLabel", padding=0).pack()
        for line, (day, name) in enumerate(_DAYS, 1):
            ttk.Label(table, text=f"週{name}").grid(row=line, column=0, sticky="w", padx=(0, px(page, 6)))
            for column, (time, _name, _start) in enumerate(_TIMES, 1):
                ttk.Checkbutton(table, variable=self.schedule_vars[f"{day}_{time}"]).grid(row=line, column=column, pady=1)

        buttons = ttk.Frame(right)
        buttons.pack(anchor="w", pady=(px(page, 14), 0))
        ttk.Button(buttons, text="儲存這個帳號", command=self.save_account).pack(side="left")
        ttk.Button(buttons, text="刪除這個帳號", command=self.delete_account).pack(side="left", padx=px(page, 8))
        self.saved_note = ttk.Label(buttons, style="Note.TLabel")
        self.saved_note.pack(side="left")

    def _show_password(self) -> None:
        self.pass_entry.configure(show="" if self.show_pass_var.get() else "●")

    def populate_listbox(self) -> None:
        self.listbox.delete(0, tk.END)
        self.listbox.insert(0, ADD_NEW_ACCOUNT_TEXT)
        for account in self.accounts:
            self.listbox.insert(tk.END, str(account.get("username", "")))

    def _choose(self, index: int) -> None:
        """選一個帳號（0 是新增），把資料填進右邊。"""
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(index)
        account = self.accounts[index - 1] if index else {}
        self._chosen = index
        self.user_var.set(account.get("username", ""))
        self.pass_var.set(account.get("password", ""))
        self.show_pass_var.set(False)
        self._show_password()
        for key, var in self.schedule_vars.items():
            var.set(account.get("schedule", {}).get(key, False))
        self.saved_note.configure(text="")
        self._as_loaded = self._form()

    def _form(self) -> dict[str, Any]:
        return {"username": self.user_var.get().strip(), "password": self.pass_var.get(),
                "schedule": {key: bool(var.get()) for key, var in self.schedule_vars.items()}}

    def _edited(self) -> bool:
        """右邊有還沒儲存的修改；沒有填員工編號的不算。"""
        form = self._form()
        return bool(form["username"]) and form != self._as_loaded

    def _keep_edits(self) -> bool:
        """有修改還沒儲存時先問；回 False 表示使用者要留在原地，或沒有存成功。"""
        if not self._edited():
            return True
        answer = messagebox.askyesnocancel("還沒儲存", f"帳號 {self._form()['username']} 的修改還沒儲存。要先儲存嗎？")
        if answer:
            self.save_account()
            return not self._edited()
        return answer is not None

    def on_select(self, _event: Any = None) -> None:
        chosen = self.listbox.curselection()
        if not chosen or chosen[0] == self._chosen:
            return
        name = self.listbox.get(chosen[0])
        if self._keep_edits():
            # 剛才存了新帳號的話清單會重新排過，用名稱找回使用者點的那一個
            self._choose(self.listbox.get(0, tk.END).index(name))
        else:
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(self._chosen)

    # ── 其他分類 ─────────────────────────────────────────────────────
    def _build_status(self, page: ttk.Frame) -> None:
        section(page, "最近一次打卡", first=True)
        ttk.Label(page, textvariable=self.runtime_summary_var, justify="left", padding=0,
                  wraplength=px(page, 620)).pack(anchor="w")
        section(page, "執行紀錄")
        self.log_text = ui_widgets.scrolled_text(page, height=8, state="disabled", font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True)

    def _build_debug(self, page: ttk.Frame) -> None:
        section(page, "把問題回報給維護人員", first=True)
        box = card(page)
        ttk.Button(row(box, "安全診斷包", "只有執行紀錄和錯誤摘要，帳號會遮蔽，不含截圖。"), text="產生…",
                   command=self._make_diag_bundle).pack()
        section(page, "除錯檔", "打卡失敗時留下的檔案，過期會自動清除。")
        box = card(page)
        ttk.Checkbutton(row(box, "儲存整頁原始碼", "內容有帳號和打卡紀錄，只在排查問題時暫時打開。"),
                        style="Switch.TCheckbutton", variable=self.store_page_source_var,
                        command=self._on_toggle_page_source).pack()
        ttk.Button(row(box, "刪除所有除錯檔", "刪除後無法復原。"), text="刪除…", command=self._purge_debug_dumps).pack()
        ttk.Label(page, text=f"位置：{self.debug_dir}", style="Note.TLabel", padding=0,
                  wraplength=px(page, 600)).pack(anchor="w", pady=(px(page, 8), 0))
