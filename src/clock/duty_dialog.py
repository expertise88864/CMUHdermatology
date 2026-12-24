"""「啟動值班定時打卡」的小視窗：帳號、密碼、開始日期與時間、組數。

在自己的執行緒裡開（系統列選單的執行緒不能被視窗佔住），登入確認再用另一個執行緒。
"""
from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from datetime import datetime, timedelta
from tkinter import ttk

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.ui_layout import open_window, px, section

from .duty_clock import DutyClock, web_clock_text
from .duty_plan import Duty, day_text, new_duty, planned, shift_start, start_on
from .duty_portal import DutyRefused


class DutyDialog:
    def __init__(self, window: tk.Tk, clock: DutyClock, accounts: dict[str, str],
                 started: Callable[[Duty, str], None], now: Callable[[], datetime] = datetime.now) -> None:
        """`accounts`：這台電腦已經設定的帳號與密碼，選了就不用再輸入；別的帳號也可以自己輸入。"""
        self.window, self._clock, self._accounts, self._started, self._now = window, clock, accounts, started, now
        self._answers: queue.Queue[tuple[Duty, str, str] | str] = queue.Queue()
        ui_widgets.install(window)
        window.title("值班定時打卡")
        window.configure(background=theme.SURFACE)
        open_window(window, 480, 700, least=(440, 600))
        page = ttk.Frame(window, padding=px(window, 20))
        page.pack(fill="both", expand=True)
        self.user, self.password = tk.StringVar(window), tk.StringVar(window)
        self._filled = False                    # 密碼欄是自動帶入的，不是使用者打的
        self._days = {day_text(day): day for day in (now().date() + timedelta(days=n) for n in range(14))}
        self.day, self.count = tk.StringVar(window, next(iter(self._days))), tk.StringVar(window, "3")
        self.start = tk.StringVar(window, self._first_time())

        section(page, "登入打卡網頁", first=True)
        form = ttk.Frame(page)
        form.pack(anchor="w")
        self._field(form, 0, "員工編號", ttk.Entry(form, textvariable=self.user, width=24))
        self._field(form, 1, "密碼", ttk.Entry(form, textvariable=self.password, show="●", width=24))
        if accounts:
            self.known = ttk.Menubutton(form, text="已設定的帳號")
            menu = tk.Menu(self.known, tearoff=False)
            for name in accounts:
                menu.add_command(label=name, command=lambda name=name: self.user.set(name))
            self.known.configure(menu=menu)
            self.known.grid(row=0, column=2, padx=(px(window, 8), 0))
        ttk.Label(page, style="Note.TLabel", padding=0, text="可以自己輸入，不必是已設定的帳號；只留到這一班打完。").pack(
            anchor="w", pady=(px(window, 4), 0))
        section(page, "打卡時間")
        form = ttk.Frame(page)
        form.pack(anchor="w")
        self._field(form, 0, "開始日期", ttk.Combobox(form, textvariable=self.day, values=list(self._days),
                                                state="readonly", width=12))
        self._field(form, 1, "開始時間", ttk.Entry(form, textvariable=self.start, width=8))
        self._field(form, 2, "組數", ttk.Spinbox(form, textvariable=self.count, from_=1, to=39, width=6))

        self.note = ttk.Label(page, style="Note.TLabel", padding=0, justify="left", wraplength=px(window, 430))
        self.note.pack(anchor="w", pady=(px(window, 12), px(window, 6)))
        buttons = ttk.Frame(page)
        buttons.pack(side="bottom", fill="x", pady=(px(window, 12), 0))
        self.go = ttk.Button(buttons, text="登入確認並啟動", style="Primary.TButton", command=self._check)
        self.go.pack(side="left")
        ttk.Button(buttons, text="取消", command=window.destroy).pack(side="left", padx=px(window, 8))
        ttk.Label(page, style="Note.TLabel", padding=0, justify="left", wraplength=px(window, 430), text=(
            "平日 18:00、週六週日 08:00 起，到隔天 07:00；打完這一班自動關閉。\n"
            "時間以打卡紀錄為準，電腦會晚 1 分半按。\n"
            "這是正式的出勤紀錄，請只在真的值班時啟動。")).pack(side="bottom", anchor="w", pady=(px(window, 8), 0))
        self.table = ttk.Treeview(page, columns=("n", "in", "out"), show="headings", height=5, selectmode="none")
        for column, title, width in (("n", "組", 40), ("in", "上班", 170), ("out", "下班", 90)):
            self.table.heading(column, text=title, anchor="w")
            self.table.column(column, width=px(window, width), anchor="w", stretch=column == "in")
        bar = ttk.Scrollbar(page, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

        self.user.trace_add("write", lambda *_: self._fill_password())
        self.day.trace_add("write", lambda *_: self.start.set(self._first_time()))
        for var in (self.start, self.count):
            var.trace_add("write", lambda *_: self.preview())
        if len(accounts) == 1:
            self.user.set(next(iter(accounts)))
        self.preview()

    def _field(self, form: ttk.Frame, line: int, title: str, widget: tk.Widget) -> None:
        ttk.Label(form, text=title, padding=0).grid(row=line, column=0, sticky="w", padx=(0, px(form, 14)))
        widget.grid(row=line, column=1, sticky="w", pady=px(form, 3))

    def _first_time(self) -> str:
        """選了日期之後先填的時間：那天的班開始的時間；已經開始了就填 5 分鐘後。"""
        start, soon = shift_start(self._days[self.day.get()]), self._now() + timedelta(minutes=5)
        return f"{max(start, soon):%H:%M}"

    def _fill_password(self) -> None:
        """已設定的帳號帶入密碼；改成別的帳號時把帶入的清掉，不能拿前一個人的密碼去登入。"""
        known = self._accounts.get(self.user.get().strip())
        if known is not None or self._filled:
            self.password.set(known or "")
        self._filled = known is not None

    def _wanted(self) -> Duty:
        """照現在填的內容；不能用時 ValueError 的內容給使用者看。"""
        count = self.count.get().strip()
        if not count.isascii() or not count.isdigit():
            raise ValueError("組數請填數字。")
        start = start_on(self._days[self.day.get()], self.start.get(), self._now())
        return new_duty(self.user.get().strip(), start, int(count))

    def preview(self) -> None:
        self.table.delete(*self.table.get_children())
        try:
            duty = self._wanted()
        except ValueError as problem:
            self._say(str(problem), wrong=True)
            return
        self._say("預計時間；實際照網頁上的紀錄往後算，固定打卡優先。")
        for n, (at, off) in enumerate(planned(duty.start, duty.count), 1):
            self.table.insert("", "end", values=(n, f"{day_text(at)}  {at:%H:%M}", f"{off:%H:%M}"))

    def _say(self, text: str, wrong: bool = False) -> None:
        self.note.configure(text=text, foreground=theme.STOPPED.ink if wrong else theme.FADED)

    def _filled_in(self) -> list[str]:
        return [var.get() for var in (self.user, self.password, self.day, self.start, self.count)]

    def _check(self) -> None:
        try:
            duty, password = self._wanted(), self.password.get()
        except ValueError as problem:
            self._say(str(problem), wrong=True)
            return
        if not duty.username or not password:
            self._say("請填員工編號和密碼。", wrong=True)
            return
        self._checked = self._filled_in()
        self.go.state(["disabled"])
        self._say("正在登入確認，並比對網頁時間…（不會打卡）")
        threading.Thread(target=self._log_in, args=(duty, password), name="DutyCheck", daemon=True).start()
        self.window.after(200, self._answered)

    def _log_in(self, duty: Duty, password: str) -> None:
        try:
            self._answers.put((duty, password, web_clock_text(self._clock.check(duty.username, password))))
        except DutyRefused:
            self._answers.put("帳號或密碼不對，請重新輸入。")
        except Exception:
            logging.warning("[值班打卡] 登入確認失敗", exc_info=True)
            self._answers.put("連不上打卡網頁，沒有啟動。請確認在院內網路，再試一次。")

    def _answered(self) -> None:
        try:
            answer = self._answers.get_nowait()
        except queue.Empty:
            self.window.after(200, self._answered)
            return
        self.go.state(["!disabled"])
        if isinstance(answer, str):
            self._say(answer, wrong=True)
            return
        if self._filled_in() != self._checked:
            self._say("登入確認時改了內容，還沒有啟動。請再按一次「登入確認並啟動」。", wrong=True)
            return
        duty, password, clock_text = answer
        try:
            self._clock.start(duty, password)
        except Exception:
            logging.exception("[值班打卡] 無法啟動")
            self._say("進度存不起來，沒有啟動。請看打卡程式的執行紀錄。", wrong=True)
            return
        self.window.destroy()
        self._started(duty, clock_text)
