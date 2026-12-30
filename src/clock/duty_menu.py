"""系統列選單的「啟動值班定時打卡」「值班打卡進度」「上次值班打卡的結果」。可以同時替好幾個帳號打。"""
from __future__ import annotations

import ctypes
import gc
import logging
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .duty_clock import DutyClock
from .duty_group import DutyClocks, Shown
from .duty_plan import LEAD, Duty, day_text


class DutyMenu:
    def __init__(self, clocks: DutyClocks, accounts: Callable[[], list[dict[str, Any]]],
                 notify: Callable[[str, list[str]], None], open_log: Callable[[], None] = lambda: None,
                 remember: Path | None = None) -> None:
        self._clocks, self._accounts, self._notify, self._open_log = clocks, accounts, notify, open_log
        self._remember = remember
        self._showing: Callable[[], None] | None = None
        self._open = threading.Lock()       # 一次只開一個視窗
        self._asked: Callable[[], None] | None = None       # 視窗開著時又點了選單的哪一項

    def label(self, _item: Any = None) -> str:
        return f"值班打卡進度與停止（{self._clocks.text().removeprefix('值班打卡 ')}）"

    def on(self, _item: Any = None) -> bool:
        return bool(self._clocks.running)

    def ended(self, _item: Any = None) -> bool:
        return bool(self._clocks.lasts)

    def clicked(self, _icon: Any = None, _item: Any = None) -> None:
        self._start(self._ask_and_start)

    def progress_clicked(self, _icon: Any = None, _item: Any = None) -> None:
        self._start(self._show_progress)

    def last_clicked(self, _icon: Any = None, _item: Any = None) -> None:
        self._start(self._show_last)

    def _start(self, work: Callable[[], None]) -> None:
        threading.Thread(target=self._once, args=(work,), name="DutyMenu", daemon=True).start()

    def _once(self, work: Callable[[], None]) -> None:
        self._asked = work
        if not self._open.acquire(blocking=False):
            return                          # 開著的視窗自己會看（`_asked_again`）
        try:
            while next_one := self._asked:
                self._asked, self._showing = None, next_one
                next_one()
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
        DutyDialog(window, self._clocks, known, self._started, remember=self._remember)
        self._run(window)

    def _show_progress(self) -> None:
        self._show(self._clocks.running)

    def _show_last(self) -> None:
        self._show(self._clocks.lasts)

    def _show(self, shown: list[Shown]) -> None:
        if not shown:
            return
        from .duty_status import DutyStatus
        window = tk.Tk()
        DutyStatus(window, shown, self._ask_and_stop, self._open_log)
        self._run(window)

    def _run(self, window: tk.Tk) -> None:
        window.after(300, self._look_at_menu, window)
        window.lift()
        window.focus_force()
        window.mainloop()

    def _look_at_menu(self, window: tk.Tk) -> None:
        """又點了選單：同一項就把視窗拿到最前面；另一項就關掉，換成那一項。正在填預約時只拿到最前面。"""
        asked = self._asked
        if asked is not None and self._showing not in (asked, self._ask_and_start):
            window.destroy()
            return
        if asked is not None:
            self._asked = None
            window.deiconify()
            window.lift()
            window.focus_force()
        window.after(300, self._look_at_menu, window)

    def _started(self, duties: list[Duty], clock_text: str) -> None:
        duty = duties[0]
        self._notify("值班打卡已預約", [
            f"第一次上班：{day_text(duty.start)} {duty.start:%H:%M}（電腦 {duty.start + LEAD:%H:%M} 按），共 {duty.count} 組"
            + (f"，分 {len(duty.parts)} 段" if duty.parts else "") + (f"；{len(duties)} 個帳號" if len(duties) > 1 else ""),
            f"{clock_text}。"])

    def _ask_and_stop(self, clock: DutyClock) -> None:
        duty = clock.duty
        if duty is None:
            return
        if duty.waiting_out or duty.clicked:
            when = f"{duty.last_in:%H:%M} 的上班" if duty.waiting_out and duty.last_in else "剛才的上班"
            answer = ctypes.windll.user32.MessageBoxW(
                0, f"{when}還沒有打下班。\n現在停止的話，要自己到打卡網頁打下班卡。\n\n要停止嗎？",
                "值班定時打卡", 0x4 | 0x30 | 0x100 | 0x40000)       # 是否、警告、預設否、最上層
            if answer != 6 or clock.duty is not duty:
                return
        clock.stop()
