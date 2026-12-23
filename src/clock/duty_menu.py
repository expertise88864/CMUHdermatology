"""系統列選單的「啟動值班定時打卡」「值班打卡進度」「上次值班打卡的結果」。"""
from __future__ import annotations

import ctypes
import gc
import logging
import threading
import tkinter as tk
from collections.abc import Callable
from typing import Any

from .duty_clock import DutyClock
from .duty_plan import LEAD, Duty, day_text


class DutyMenu:
    def __init__(self, clock: DutyClock, accounts: Callable[[], list[dict[str, Any]]],
                 notify: Callable[[str, list[str]], None], open_log: Callable[[], None] = lambda: None) -> None:
        self._clock, self._accounts, self._notify, self._open_log = clock, accounts, notify, open_log
        self._open = threading.Lock()       # 一次只開一個視窗
        self._again = threading.Event()     # 視窗開著時又點了一次選單

    def label(self, _item: Any = None) -> str:
        state = self._clock.text()
        return f"值班打卡進度與停止（{state.removeprefix('值班打卡 ')}）" if state else "啟動值班定時打卡…"

    def clicked(self, _icon: Any = None, _item: Any = None) -> None:
        self._start(self._ask_and_start if self._clock.duty is None else self._show_progress)

    def last_clicked(self, _icon: Any = None, _item: Any = None) -> None:
        self._start(self._show_last)

    def _start(self, work: Callable[[], None]) -> None:
        threading.Thread(target=self._once, args=(work,), name="DutyMenu", daemon=True).start()

    def _once(self, work: Callable[[], None]) -> None:
        if not self._open.acquire(blocking=False):
            self._again.set()
            return
        try:
            self._again.clear()
            work()
        except Exception:
            logging.exception("[值班打卡] 視窗發生錯誤")
        finally:
            gc.collect()                    # Tk 的東西要在建立它的執行緒裡回收
            self._open.release()

    def _ask_and_start(self) -> None:
        from .duty_dialog import DutyDialog
        known = {str(a["username"]): str(a["password"]) for a in self._accounts()
                 if a.get("username") and a.get("password")}
        window = tk.Tk()
        DutyDialog(window, self._clock, known, self._started)
        self._run(window)

    def _show_progress(self) -> None:
        if duty := self._clock.duty:
            self._show(duty, "")

    def _show_last(self) -> None:
        if self._clock.last:
            self._show(*self._clock.last)

    def _show(self, duty: Duty, why: str) -> None:
        from .duty_status import DutyStatus
        window = tk.Tk()
        DutyStatus(window, self._clock, duty, why, self._ask_and_stop, self._open_log, self._asked_again)
        self._run(window)

    def _run(self, window: tk.Tk) -> None:
        window.lift()
        window.focus_force()
        window.mainloop()

    def _asked_again(self) -> bool:
        asked = self._again.is_set()
        self._again.clear()
        return asked

    def _started(self, duty: Duty, clock_text: str) -> None:
        self._notify("值班打卡已預約", [
            f"第一次上班：{day_text(duty.start)} {duty.start:%H:%M}（電腦 {duty.start + LEAD:%H:%M} 按），共 {duty.count} 組",
            f"{clock_text}。"])

    def _ask_and_stop(self) -> None:
        duty = self._clock.duty
        if duty is None:
            return
        if duty.waiting_out or duty.clicked:
            when = f"{duty.last_in:%H:%M} 的上班" if duty.waiting_out and duty.last_in else "剛才的上班"
            answer = ctypes.windll.user32.MessageBoxW(
                0, f"{when}還沒有打下班。\n現在停止的話，要自己到打卡網頁打下班卡。\n\n要停止嗎？",
                "值班定時打卡", 0x4 | 0x30 | 0x100 | 0x40000)       # 是否、警告、預設否、最上層
            if answer != 6 or self._clock.duty is not duty:
                return
        self._clock.stop()
