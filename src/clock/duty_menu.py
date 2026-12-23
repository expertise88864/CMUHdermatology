"""系統列選單的「啟動／關閉值班定時打卡」。"""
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
                 notify: Callable[[str, list[str]], None]) -> None:
        self._clock, self._accounts, self._notify = clock, accounts, notify
        self._open = threading.Lock()       # 一次只開一個視窗

    def label(self, _item: Any = None) -> str:
        state = self._clock.text()
        return f"關閉值班定時打卡（{state.removeprefix('值班打卡 ')}）" if state else "啟動值班定時打卡…"

    def clicked(self, _icon: Any = None, _item: Any = None) -> None:
        work = self._ask_and_start if self._clock.duty is None else self._ask_and_stop
        threading.Thread(target=self._once, args=(work,), name="DutyMenu", daemon=True).start()

    def _once(self, work: Callable[[], None]) -> None:
        if not self._open.acquire(blocking=False):
            return
        try:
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
        window.lift()
        window.focus_force()
        window.mainloop()

    def _started(self, duty: Duty, clock_text: str) -> None:
        self._notify("值班打卡已預約", [
            f"第一次上班：{day_text(duty.start)} {duty.start:%H:%M}（電腦 {duty.start + LEAD:%H:%M} 按），共 {duty.count} 次",
            f"{clock_text}。", "到打完之前，請不要關機或讓電腦睡眠。"])

    def _ask_and_stop(self) -> None:
        duty = self._clock.duty
        if duty is None:
            return
        if duty.waiting_out or duty.clicked:
            when = f"{duty.last_in:%H:%M} 的上班" if duty.waiting_out and duty.last_in else "剛才的上班"
            answer = ctypes.windll.user32.MessageBoxW(
                0, f"{when}還沒有打下班。\n現在關閉的話，要自己到打卡網頁打下班卡。\n\n要關閉嗎？",
                "值班定時打卡", 0x4 | 0x30 | 0x100 | 0x40000)       # 是否、警告、預設否、最上層
            if answer != 6 or self._clock.duty is not duty:
                return
        self._clock.stop()
        self._notify("值班打卡已關閉", [f"完成 {duty.done} 次上下班，後面不會再打。"])
