"""同時替好幾個帳號做值班定時打卡：一個帳號一個 `DutyClock`，進度各存各的檔。

瀏覽器只有一個，所以一次只有一個帳號在用；同一分鐘要打的會一個接一個，後面的晚一兩分鐘，
相隔的時間仍照各自網頁上的紀錄算。
"""
from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from cmuh_common.atomic_io import safe_load_json_ex

from .duty_clock import DutyClock
from .duty_plan import Duty, Regular, tail
from .duty_portal import DutyPortal

MOST = 12                                   # 最多幾個帳號；再多，一輪會打不完

Shown = tuple[DutyClock, Duty, str]         # (誰在管, 做到哪裡, 為什麼結束；還在打就是空的)


class DutyClocks:
    def __init__(self, folder: Path, session: Callable[[], AbstractContextManager[DutyPortal]],
                 notify: Callable[[str, list[str]], None],
                 regular: Callable[[str, datetime], list[Regular]], changed: Callable[[], None]) -> None:
        self._folder, self._session, self._notify = folder, session, notify
        self._regular, self._changed = regular, changed
        self._turn = threading.Lock()       # 等瀏覽器的只能有一個，平常的自動打卡才不會被一長串擋住
        self._adding = threading.Lock()
        self._used = [n for n in range(1, MOST + 1)
                      if n == 1 or self._file("duty_clock", n).exists() or self._file("duty_last", n).exists()]
        self._clocks: list[DutyClock] = []
        self._clocks = [self._make(n) for n in self._used]

    def _file(self, name: str, n: int) -> Path:
        return self._folder / (f"{name}.json" if n == 1 else f"{name}-{n}.json")       # 第一個沿用以前的檔名

    def _make(self, n: int) -> DutyClock:
        def notify(title: str, lines: list[str]) -> None:
            duty = clock.duty or (clock.last[0] if clock.last else None)
            whose = tail(duty.username) if duty and len(self._clocks) > 1 else ""
            self._notify(title, [f"帳號 {whose}：", *lines] if whose else lines)

        clock = DutyClock(self._file("duty_clock", n), self._in_turn, notify, self._regular, self._changed,
                          last_file=self._file("duty_last", n))
        return clock

    @contextmanager
    def _in_turn(self) -> Iterator[DutyPortal]:
        with self._turn, self._session() as portal:
            yield portal

    def unfinished(self) -> bool:
        """上次的值班打卡還沒打完（程式重開後要接著做）。"""
        return any(self._file("duty_clock", n).exists() and safe_load_json_ex(str(self._file("duty_clock", n)), backup_on_corrupt=False) != ({}, "ok")
                   for n in self._used)

    # ── 開始 ─────────────────────────────────────────────────────────
    def resume(self) -> None:
        for clock in self._clocks:
            clock.resume()

    def check(self, username: str, password: str) -> timedelta | None:
        return self._clocks[0].check(username, password)

    def start(self, duty: Duty, password: str) -> None:
        with self._adding:
            if duty.username in self.busy:
                raise RuntimeError("這個帳號已經在打了")
            clock = next((one for one in self._clocks if one.free), None)
            if clock is None:
                free = next((n for n in range(1, MOST + 1) if n not in self._used), None)
                if free is None:
                    raise RuntimeError("帳號太多")
                clock = self._make(free)
                self._used.append(free)
                self._clocks = [*self._clocks, clock]
            clock.start(duty, password)

    # ── 給選單和視窗看 ───────────────────────────────────────────────
    @property
    def busy(self) -> set[str]:
        return {duty.username for _clock, duty, _why in self.running}

    @property
    def running(self) -> list[Shown]:
        return [(clock, duty, "") for clock in self._clocks if (duty := clock.duty) is not None]

    @property
    def lasts(self) -> list[Shown]:
        """最近一班的結果；同一班有好幾個帳號時都列出來。"""
        ended = [(clock, *clock.last) for clock in self._clocks if clock.last]
        newest = max((duty.end for _clock, duty, _why in ended), default=None)
        return [one for one in ended if one[1].end == newest]

    def text(self) -> str:
        """給系統列圖示用的一行狀態；沒有開著時是空的。"""
        running = self.running
        if len(running) < 2:
            return running[0][0].text() if running else ""
        waiting = [duty for _clock, duty, _why in running if not duty.clicked]
        soonest = min((duty.next()[1] for duty in waiting), default=None)
        return f"值班打卡 {len(running)} 個帳號，" + (f"下一張 {soonest:%H:%M}" if soonest else "已按，等網頁紀錄")
