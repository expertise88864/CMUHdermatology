"""「啟動值班定時打卡」的視窗：哪些帳號、哪一天、分幾段、每段幾組，右邊列出預計的每一張卡。

在自己的執行緒裡開（系統列選單的執行緒不能被視窗佔住），登入確認再用另一個執行緒。
"""
from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.atomic_io import atomic_write_json, safe_load_json
from cmuh_common.ui_layout import ScrollArea, open_window, px, section

from .duty_clock import web_clock_text
from .duty_group import MOST, DutyClocks
from .duty_plan import REST, Duty, Part, day_text, in_parts, part_at, planned, shift_start, start_on
from .duty_portal import DutyRefused

AFTER, AT = "上一段打完後", "指定時間"
_MOST_PARTS = 8


def _number(text: str, what: str) -> int:
    text = text.strip()
    if not text.isascii() or not text.isdigit():
        raise ValueError(f"{what}請填數字。")
    return int(text)


class _Row:
    """畫面上的一段。第一段只有開始時間和組數。"""

    def __init__(self, owner: tk.Misc, first: bool, saved: dict[str, Any]) -> None:
        self.how = tk.StringVar(owner, AT if first or saved.get("how") == AT else AFTER)
        self.hours = tk.StringVar(owner, str(saved.get("hours", "2")))
        self.minutes = tk.StringVar(owner, str(saved.get("minutes", "0")))
        self.at = tk.StringVar(owner, str(saved.get("at", "")))
        self.count = tk.StringVar(owner, str(saved.get("count", "3" if first else "2")))

    def variables(self) -> tuple[tk.StringVar, ...]:
        return self.how, self.hours, self.minutes, self.at, self.count

    def saved(self) -> dict[str, str]:
        return {"how": self.how.get(), "hours": self.hours.get(), "minutes": self.minutes.get(), "at": self.at.get(),
                "count": self.count.get()}

    def part(self, number: int, start: datetime) -> Part:
        count = _number(self.count.get(), f"第 {number} 段的組數")
        if number == 1:
            return Part(count)
        if self.how.get() == AT:
            return Part(count, at=part_at(start, self.at.get()))
        after = timedelta(hours=_number(self.hours.get(), f"第 {number} 段的小時"), minutes=_number(self.minutes.get(), f"第 {number} 段的分鐘"))
        if after < REST:
            raise ValueError(f"第 {number} 段離上一段打完至少要 {REST.seconds // 60} 分鐘。")
        return Part(count, after=after)


class DutyDialog:
    def __init__(self, window: tk.Tk | tk.Toplevel, clocks: DutyClocks, accounts: dict[str, str],
                 started: Callable[[list[Duty], str], None], now: Callable[[], datetime] = datetime.now, remember: Path | None = None) -> None:
        """`accounts`：這台電腦已經設定的帳號與密碼，勾了就不用再輸入；別的帳號也可以自己加。
        `remember`：上次分幾段存在哪裡（不含帳號密碼）。"""
        self.window, self._clocks, self._started, self._now = window, clocks, started, now
        self._remember = remember
        self._answers: queue.Queue[tuple[list[tuple[Duty, str]], str] | str] = queue.Queue()
        ui_widgets.install(window)
        window.title("值班定時打卡")
        window.configure(background=theme.SURFACE)
        open_window(window, 900, 660, least=(820, 520))
        page = ttk.Frame(window, padding=px(window, 20))
        page.pack(fill="both", expand=True)
        self._build_foot(page)
        right = ttk.Frame(page)
        right.pack(side="right", fill="both", padx=(px(window, 24), 0))
        self._build_plan(right)
        area = ScrollArea(page)
        area.pack(side="left", fill="both", expand=True)
        body = area.body

        self._passwords, self.ticks = dict(accounts), dict[str, tk.BooleanVar]()
        section(body, "帳號", "勾幾個就打幾個；要打不同時間的，啟動後再開一次。", first=True)
        self._names = ttk.Frame(body)
        self._names.pack(anchor="w")
        form = ttk.Frame(body)
        form.pack(anchor="w", pady=(px(window, 6), 0))
        self.user, self.password = tk.StringVar(window), tk.StringVar(window)
        for column, (title, var, show) in enumerate((("其他帳號", self.user, ""), ("密碼", self.password, "●"))):
            ttk.Label(form, text=title, padding=0).grid(row=0, column=column * 2, padx=(0 if not column else px(window, 12), px(window, 8)))
            entry = ttk.Entry(form, textvariable=var, show=show, width=12)
            entry.grid(row=0, column=column * 2 + 1)
            entry.bind("<Return>", lambda _e: self.add_account())
        ttk.Button(form, text="加入", command=self.add_account).grid(row=0, column=4, padx=(px(window, 8), 0))
        ttk.Label(body, style="Note.TLabel", padding=0, text="自己加入的帳號不會存進設定，只留到這一班打完。").pack(anchor="w", pady=(px(window, 4), 0))
        busy = clocks.busy
        for name in accounts:
            self._add_name(name, ticked=len(accounts) == 1 and name not in busy, busy=name in busy)

        section(body, "哪一天的班", "平日 18:00、週六週日 08:00 起，到隔天 07:00。")
        self._days = {day_text(day): day for day in (now().date() + timedelta(days=n) for n in range(14))}
        self.day = tk.StringVar(window, next(iter(self._days)))
        ttk.Combobox(body, textvariable=self.day, values=list(self._days), state="readonly", width=12).pack(anchor="w")

        section(body, "分幾段打", "一組是上班、下班各打一次。")
        self._parts = ttk.Frame(body)
        self._parts.pack(anchor="w")
        self.add = ttk.Button(body, text="加一段", command=self.add_part)
        self.add.pack(anchor="w", pady=(px(window, 8), 0))
        self.rows: list[_Row] = []
        for saved in self._read() or [{}]:
            self._new_row(saved)
        self.rows[0].at.set(self._first_time())
        self._draw_rows()
        self.day.trace_add("write", lambda *_: self.rows[0].at.set(self._first_time()))
        self.preview()

    # ── 帳號 ─────────────────────────────────────────────────────────
    def _add_name(self, name: str, ticked: bool, busy: bool = False) -> None:
        var = self.ticks[name] = tk.BooleanVar(self.window, ticked)
        var.trace_add("write", lambda *_: self.preview())
        box = ttk.Checkbutton(self._names, text=name + ("（已經在打）" if busy else ""), variable=var)
        box.state(["disabled" if busy else "!disabled"])
        n = len(self.ticks) - 1
        box.grid(row=n // 3, column=n % 3, sticky="w", padx=(0, px(self.window, 14)))

    def add_account(self) -> bool:
        """把「其他帳號」加進上面勾起來；沒填好就說明，不加。"""
        name, password = self.user.get().strip(), self.password.get()
        if not name or not password:
            self._say("請填員工編號和密碼，再按「加入」。", wrong=True)
            return False
        if name in self._clocks.busy:
            self._say(f"{name} 已經在打了，要先到「值班打卡進度」停止。", wrong=True)
            return False
        self._passwords[name] = password
        if name in self.ticks:
            self.ticks[name].set(True)
        else:
            self._add_name(name, ticked=True)
        self.user.set("")
        self.password.set("")
        self.preview()
        return True

    # ── 分段 ─────────────────────────────────────────────────────────
    def _new_row(self, saved: dict[str, Any]) -> None:
        row = _Row(self.window, not self.rows, saved)
        self.rows.append(row)
        row.how.trace_add("write", lambda *_: self.window.after_idle(self._draw_rows))       # 選單自己還沒收好，等一下再換
        for var in row.variables():
            var.trace_add("write", lambda *_: self.preview())

    def add_part(self) -> None:
        self._new_row({})
        self._draw_rows()
        self.preview()

    def remove_part(self, row: _Row) -> None:
        self.rows.remove(row)
        self._draw_rows()
        self.preview()

    def _draw_rows(self) -> None:
        if not self._parts.winfo_exists():              # 排好要重畫，視窗先關了
            return
        for old in self._parts.winfo_children():
            old.destroy()
        gap = px(self.window, 6)
        for n, row in enumerate(self.rows):
            line = ttk.Frame(self._parts)
            line.pack(anchor="w", pady=px(self.window, 3))

            def word(text: str, line: ttk.Frame = line) -> None:
                ttk.Label(line, text=text, padding=0).pack(side="left", padx=(0, gap))

            def number(var: tk.StringVar, low: int, high: int, step: int = 1, line: ttk.Frame = line) -> None:
                ttk.Spinbox(line, textvariable=var, from_=low, to=high, increment=step, width=3).pack(side="left", padx=(0, gap))

            word(f"第 {n + 1} 段")
            if n:
                ttk.Combobox(line, textvariable=row.how, values=[AFTER, AT], state="readonly", width=11).pack(side="left", padx=(0, gap))
            if row.how.get() == AT:
                ttk.Entry(line, textvariable=row.at, width=6).pack(side="left", padx=(0, gap))
                word("開始，打")
            else:
                number(row.hours, 0, 12)
                word("小時")
                number(row.minutes, 0, 50, 10)
                word("分，打")
            number(row.count, 1, 39)
            word("組")
            if n:
                ttk.Button(line, text="刪除", style="Link.TButton", command=lambda row=row: self.remove_part(row)).pack(side="left")
        self.add.state(["disabled" if len(self.rows) >= _MOST_PARTS else "!disabled"])

    def _read(self) -> list[dict[str, Any]]:
        """上次分幾段；讀不出來就當作沒有。"""
        saved = safe_load_json(str(self._remember), default=None) if self._remember else None
        rows = saved.get("parts") if isinstance(saved, dict) else None
        return [row for row in rows if isinstance(row, dict)][:_MOST_PARTS] if isinstance(rows, list) else []

    def _first_time(self) -> str:
        """選了日期之後先填的時間：那天的班開始的時間；已經開始了就填 5 分鐘後。"""
        start, soon = shift_start(self._days[self.day.get()]), self._now() + timedelta(minutes=5)
        return f"{max(start, soon):%H:%M}"

    # ── 右邊：預計的時間 ─────────────────────────────────────────────
    def _build_plan(self, page: ttk.Frame) -> None:
        section(page, "預計時間", first=True)
        self.note = ttk.Label(page, style="Note.TLabel", padding=0, justify="left", wraplength=px(page, 310))
        self.note.pack(anchor="w", pady=(0, px(page, 8)))
        self.table = ttk.Treeview(page, columns=("n", "in", "out"), show="headings", height=8, selectmode="none")
        for column, title, width in (("n", "組", 64), ("in", "上班", 150), ("out", "下班", 80)):
            self.table.heading(column, text=title, anchor="w")
            self.table.column(column, width=px(page, width), anchor="w", stretch=column == "in")
        self.table.tag_configure("part", background=theme.HOVER)
        bar = ttk.Scrollbar(page, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

    def _build_foot(self, page: ttk.Frame) -> None:
        buttons = ttk.Frame(page)
        buttons.pack(side="bottom", fill="x", pady=(px(page, 14), 0))
        self.go = ttk.Button(buttons, text="登入確認並啟動", style="Primary.TButton", command=self._check)
        self.go.pack(side="left")
        ttk.Button(buttons, text="取消", command=self.window.destroy).pack(side="left", padx=px(page, 8))
        ttk.Label(buttons, style="Note.TLabel", padding=0, text="這是正式的出勤紀錄，請只在真的值班時啟動。").pack(side="left", padx=px(page, 8))

    def _duty(self, username: str) -> Duty:
        """照現在填的內容；不能用時 ValueError 的內容給使用者看。"""
        start = start_on(self._days[self.day.get()], self.rows[0].at.get(), self._now())
        return in_parts(username, start, [row.part(n, start) for n, row in enumerate(self.rows, 1)])

    def _chosen(self) -> list[str]:
        return [name for name, var in self.ticks.items() if var.get()]

    def preview(self) -> None:
        self.table.delete(*self.table.get_children())
        try:
            duty = self._duty("")
        except ValueError as problem:
            self._say(str(problem), wrong=True)
            return
        many = len(self._chosen())
        self._say("照網頁上的紀錄往後算，電腦會晚 1 分半按。\n每週固定的自動打卡優先。"
                  + (f"\n{many} 個帳號都照這個時間，會差一兩分鐘。" if many > 1 else ""))
        for n, (at, off) in enumerate(planned(duty)):
            number, nth = duty.place(n)
            if nth == 1 and duty.parts:
                self.table.insert("", "end", values=(f"第 {number} 段", "", ""), tags=("part",))
            self.table.insert("", "end", values=(nth, f"{day_text(at)}  {at:%H:%M}", f"{off:%H:%M}"))

    def _say(self, text: str, wrong: bool = False) -> None:
        self.note.configure(text=text, foreground=theme.STOPPED.ink if wrong else theme.FADED)

    # ── 登入確認、啟動 ───────────────────────────────────────────────
    def _filled_in(self) -> list[Any]:
        return [self.day.get(), self._chosen(), *(row.saved() for row in self.rows)]

    def _check(self) -> None:
        if (self.user.get().strip() or self.password.get()) and not self.add_account():
            return                              # 填了還沒按「加入」的，也算要打
        try:
            wanted = [(self._duty(name), self._passwords[name]) for name in self._chosen()]
            if not wanted:
                self._duty("")
                raise ValueError("請勾要打卡的帳號。")
        except ValueError as problem:
            self._say(str(problem), wrong=True)
            return
        if len(wanted) + len(self._clocks.busy) > MOST:
            self._say(f"最多同時替 {MOST} 個帳號打卡。", wrong=True)
            return
        self._checked = self._filled_in()
        self.go.state(["disabled"])
        self._say("正在登入確認，並比對網頁時間…（不會打卡）")
        threading.Thread(target=self._log_in, args=(wanted,), name="DutyCheck", daemon=True).start()
        self.window.after(200, self._answered)

    def _log_in(self, wanted: list[tuple[Duty, str]]) -> None:
        """每個帳號都登得進去才啟動，不會只開了一半。"""
        clock_text = ""
        for duty, password in wanted:
            whose = f"{duty.username} 的" if len(wanted) > 1 else ""
            try:
                clock_text = web_clock_text(self._clocks.check(duty.username, password))
            except DutyRefused:
                self._answers.put(f"{whose}帳號或密碼不對，沒有啟動。" + ("" if whose else "請重新輸入。"))
                return
            except Exception:
                logging.warning("[值班打卡] 登入確認失敗", exc_info=True)
                self._answers.put("連不上打卡網頁，沒有啟動。請確認在院內網路，再試一次。")
                return
        self._answers.put((wanted, clock_text))

    def _answered(self) -> None:
        if not self.go.winfo_exists():
            return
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
        wanted, clock_text = answer
        done: list[Duty] = []
        try:
            for duty, password in wanted:
                self._clocks.start(duty, password)
                done.append(duty)
        except Exception:
            logging.exception("[值班打卡] 無法啟動")
            for duty in done:                   # 已經開始的不能再啟動一次
                self.ticks[duty.username].set(False)
            self._say((f"{'、'.join(duty.username for duty in done)} 已經啟動，其他的" if done else "") + "進度存不起來，沒有啟動。請看打卡程式的執行紀錄。", wrong=True)
            return
        if self._remember:
            try:
                atomic_write_json(str(self._remember), {"parts": [row.saved() for row in self.rows]})
            except OSError:                     # 只是下次少填幾格
                logging.warning("[值班打卡] 這次分幾段記不起來", exc_info=True)
        self.window.destroy()
        self._started(done, clock_text)
