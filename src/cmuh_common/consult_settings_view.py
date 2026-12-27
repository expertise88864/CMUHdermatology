# -*- coding: utf-8 -*-
"""會診查詢程式設定視窗的畫面。讀檔、存檔與通知背景由 `ConfigApp` 處理。"""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from . import ui_theme as theme, ui_widgets
from .consult_home import ConsultHome
from .ui_layout import SaveBar, SidePages, card, open_window, px, row, section

#: 幾分鐘查一次。下限和讀設定檔時相同（見 `load_config`）
INTERVAL = (2, 120)
HOURS = (0, 23)


class ConsultSettingsView:
    """由 `consult_query.ConfigApp` 繼承。"""

    if TYPE_CHECKING:        # 向視窗借用的東西
        cfg: dict[str, Any]

        def _close(self) -> None: ...
        def _export_runtime_summary(self) -> None: ...
        def _discard(self) -> None: ...
        def _save_settings(self) -> None: ...
        def _run_now(self) -> None: ...
        def _test_run(self) -> None: ...

    def _build_view(self, window: tk.Tk, primary_failures: int, most_recipients: int) -> None:
        ui_widgets.install(window)
        window.configure(background=theme.SURFACE)
        open_window(window, 820, 600, least=(720, 480))
        self._window, self._most_recipients = window, most_recipients
        pages = self.pages = SidePages(window)
        pages.pack(fill="both", expand=True, padx=px(window, 20), pady=px(window, 16))
        home = pages.add("首頁")
        accounts, recipients, schedule, trigger = map(pages.add, ("登入帳號", "收件人", "查詢時間", "寄信觸發"))
        status = pages.add("執行狀況", scroll=False)
        self.home = ConsultHome(home)
        self.home.pack(fill="x")
        self.saving = SaveBar(pages.footer, self._save_settings, self._discard, (("儲存並立刻查一次", self._test_run),))
        self._asking = ttk.Button(pages.footer, text="立刻查一次", style="Primary.TButton", command=self._run_now)
        self.note = ttk.Label(pages.footer, style="Note.TLabel")
        self.note.pack(side="right", padx=px(window, 4))
        self._loaded_fields: tuple | None = None
        self._checking: str | None = None
        pages.current.trace_add("write", lambda *_a: self._show_footer())
        self._build_accounts(accounts, primary_failures)
        pages.open("首頁" if self.cfg.get("username") else "登入帳號")       # 第一次用要先填帳號
        window.update_idletasks()          # 先讓人看到第一頁，再做還沒打開的幾頁
        self._build_recipients(recipients)
        self._build_schedule(schedule)
        self._build_trigger(trigger)
        self._build_status(status)
        for var in self._fields():
            var.trace_add("write", lambda *_a: self._changed())
        self._loaded_fields = self._filled()

    def _fields(self) -> tuple[tk.Variable, ...]:
        return (self.user_var, self.pass_var, self.bak_user_var, self.bak_pass_var, self.enabled_var, self.interval_var, self.quiet_start_var,
                self.quiet_end_var, self.email_trigger_var, self.email_trigger_kw_var)

    def _filled(self) -> tuple:
        """畫面上填的內容，照原樣；填錯的數字也算修改。"""
        return tuple(var.get() for var in self._fields()), tuple(self.rcp_list.get(0, tk.END))

    def _edited(self) -> bool:
        return self._loaded_fields is not None and self._filled() != self._loaded_fields

    def _put_back(self, filled: tuple) -> None:
        values, addresses = filled
        for var, value in zip(self._fields(), values, strict=True):
            var.set(value)
        self.rcp_list.delete(0, tk.END)
        self.rcp_list.insert(tk.END, *addresses)
        self.rcp_note.configure(text="")
        self._changed()

    def _changed(self) -> None:
        """欄位有變動；連續變動只比對一次。"""
        if self._checking is None:
            self._checking = self.pages.after_idle(self._show_footer)

    def _show_footer(self) -> None:
        """有修改時哪一頁都看得到儲存列；沒修改時首頁放「立刻查一次」，要填資料的頁說已經存好。"""
        self._checking = None
        page, changed = self.pages.current.get(), self._edited()
        self.saving.show(changed)
        self._asking.pack_forget()
        self.saving.pack_forget()
        if changed or page not in ("首頁", "執行狀況"):
            self.saving.pack(side="left", fill="x", expand=True)
        elif page == "首頁":
            self._asking.pack(side="left")

    def _text(self, key: str, default: Any = "") -> tk.StringVar:
        return tk.StringVar(self._window, str(self.cfg.get(key, default)))

    # ── 各分類 ───────────────────────────────────────────────────────
    def _build_accounts(self, page: ttk.Frame, primary_failures: int) -> None:
        self.user_var, self.pass_var = self._text("username"), self._text("password")
        self.bak_user_var, self.bak_pass_var = self._text("backup_username"), self._text("backup_password")
        section(page, "主帳號", "登入院內會診系統用。", first=True)
        self._account_fields(page, self.user_var, self.pass_var)
        section(page, "備用帳號（可以不填）",
                f"主帳號一天內連續 {primary_failures} 次登入沒完成，才會改用；隔天自動換回主帳號。")
        self._account_fields(page, self.bak_user_var, self.bak_pass_var)

    def _account_fields(self, page: ttk.Frame, user: tk.StringVar, password: tk.StringVar) -> None:
        form = ttk.Frame(page)
        form.pack(anchor="w")
        ttk.Label(form, text="使用者代碼").grid(row=0, column=0, sticky="w", padx=(0, px(page, 12)))
        ttk.Entry(form, textvariable=user, width=24).grid(row=0, column=1, pady=px(page, 3))
        ttk.Label(form, text="密碼").grid(row=1, column=0, sticky="w")
        entry = ttk.Entry(form, textvariable=password, show="●", width=24)
        entry.grid(row=1, column=1, pady=px(page, 3))
        shown = tk.BooleanVar(self._window)
        box = ttk.Checkbutton(form, text="顯示", variable=shown,
                              command=lambda: entry.configure(show="" if shown.get() else "●"))
        box.grid(row=1, column=2, padx=px(page, 8))
        box.variable = shown         # type: ignore[attr-defined]    # 留著，免得變數被回收

    def _build_recipients(self, page: ttk.Frame) -> None:
        section(page, "收件人", f"有新會診時寄給這些信箱，最多 {self._most_recipients} 位。", first=True)
        self.rcp_list = tk.Listbox(page, height=8, exportselection=False)
        self.rcp_list.pack(fill="x")
        for address in self.cfg["recipients"]:
            self.rcp_list.insert(tk.END, address)
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(px(page, 10), 0))
        self.rcp_entry = ttk.Entry(line, width=34)
        self.rcp_entry.pack(side="left")
        self.rcp_entry.bind("<Return>", lambda _e: self._add_rcp())
        ttk.Button(line, text="新增", command=self._add_rcp).pack(side="left", padx=px(page, 8))
        ttk.Button(line, text="刪除選取的收件人", command=self._del_rcp).pack(side="right")
        self.rcp_note = ttk.Label(page, foreground=theme.NEAR.ink, padding=0)
        self.rcp_note.pack(anchor="w", pady=(px(page, 6), 0))

    def _add_rcp(self) -> None:
        address = self.rcp_entry.get().strip()
        if not address:
            return
        known = [str(a).lower() for a in self.rcp_list.get(0, tk.END)]
        problem = ("已經在清單裡了。" if address.lower() in known
                   else f"最多 {self._most_recipients} 位，請先刪除一位。" if len(known) >= self._most_recipients
                   else "這不像是電子郵件信箱，請再確認。" if not re.fullmatch(r"[^\s@,;<>\"]+@[^\s@,;<>\"]+", address) else "")
        self.rcp_note.configure(text=problem)
        if not problem:
            self.rcp_list.insert(tk.END, address)
            self.rcp_entry.delete(0, tk.END)
            self._changed()

    def _del_rcp(self) -> None:
        chosen = self.rcp_list.curselection()
        if chosen:
            self.rcp_list.delete(chosen[0])
            self._changed()
        self.rcp_note.configure(text="" if chosen else "請先在清單裡選一位。")

    def _build_schedule(self, page: ttk.Frame) -> None:
        self.enabled_var = tk.BooleanVar(self._window, bool(self.cfg.get("enabled", True)))
        self.interval_var = self._text("poll_interval_minutes", 3)
        self.quiet_start_var, self.quiet_end_var = self._text("quiet_start_hour", 0), self._text("quiet_end_hour", 6)
        section(page, "查詢時間", first=True)
        box = card(page)
        ttk.Checkbutton(row(box, "自動查詢", "定時查詢會診，有新的才寄信。"), style="Switch.TCheckbutton",
                        variable=self.enabled_var).pack()
        side = row(box, "多久查一次", f"{INTERVAL[0]}–{INTERVAL[1]} 分鐘。")
        ttk.Spinbox(side, textvariable=self.interval_var, from_=INTERVAL[0], to=INTERVAL[1], width=5).pack(side="left")
        ttk.Label(side, text="分鐘").pack(side="left")
        side = row(box, "半夜休息", "這段時間不查詢也不寄信。")
        for var, word in ((self.quiet_start_var, "時到"), (self.quiet_end_var, "時")):
            ttk.Spinbox(side, textvariable=var, from_=HOURS[0], to=HOURS[1], width=4).pack(side="left")
            ttk.Label(side, text=word).pack(side="left")

    def _field_problem(self) -> str:
        """數字填錯時說明哪一格；都對時回空字串。"""
        for name, var, (low, high) in (("多久查一次", self.interval_var, INTERVAL),
                                       ("半夜休息的開始", self.quiet_start_var, HOURS),
                                       ("半夜休息的結束", self.quiet_end_var, HOURS)):
            text = var.get().strip()
            if not text.isdecimal() or not low <= int(text) <= high:
                self.pages.open("查詢時間")
                return f"「{name}」要填 {low} 到 {high} 的整數，現在是「{text}」。"
        return ""

    def _build_trigger(self, page: ttk.Frame) -> None:
        self.email_trigger_var = tk.BooleanVar(self._window, bool(self.cfg.get("email_trigger_enabled", False)))
        self.email_trigger_kw_var = self._text("email_trigger_subject_keyword", "[皮膚科會診觸發]")
        section(page, "寄信觸發", "從手機或任何信箱寄一封信到這台電腦的 Outlook 信箱，60 秒內會查一次。", first=True)
        box = card(page)
        ttk.Checkbutton(row(box, "接受寄信觸發"), style="Switch.TCheckbutton", variable=self.email_trigger_var).pack()
        ttk.Entry(row(box, "主旨要有的字", "信件主旨裡有這幾個字才算。"), textvariable=self.email_trigger_kw_var,
                  width=26).pack()

    def _build_status(self, page: ttk.Frame) -> None:
        self.runtime_summary_var = tk.StringVar(self._window, "正在讀取這台電腦的紀錄…")
        section(page, "最近一次查詢", first=True)
        ttk.Label(page, textvariable=self.runtime_summary_var, justify="left", padding=0,
                  wraplength=px(page, 600)).pack(anchor="w")
        ttk.Button(page, text="匯出安全診斷摘要…", command=self._export_runtime_summary).pack(
            anchor="w", pady=(px(page, 10), 0))
        section(page, "執行紀錄")
        self.log_text = ui_widgets.scrolled_text(page, height=8, state="disabled", font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True)
