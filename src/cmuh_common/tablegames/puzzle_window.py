"""數獨、數織共用：計時、每個模式各留一份進度（每日一題做到一半去玩別的，回來還在）。"""
from __future__ import annotations

import time
from datetime import date
from typing import Callable, Optional

from ..game_window import ScaledGameWindow


class PuzzleWindow(ScaledGameWindow):
    SAVE_FIELDS = ("game", "mode", "day")
    DAILY = "daily"
    mode = ""
    day = ""                                        # 每日一題的日期；其他模式是空的
    done_secs: Optional[float] = None
    _today: Callable[[], date]
    _t0 = 0.0
    _paused_at: Optional[float] = None

    # ── 計時 ──
    def start_clock(self, secs: float = 0.0) -> None:
        self._t0, self._paused_at, self.done_secs = time.monotonic() - secs, None, None

    def secs(self) -> float:
        if self.done_secs is not None:
            return self.done_secs
        return (time.monotonic() if self._paused_at is None else self._paused_at) - self._t0

    def clock_text(self) -> str:
        secs = int(self.secs())
        return f"{secs // 60}:{secs % 60:02d}"

    def pause_clock(self, paused: bool) -> None:
        if paused and self._paused_at is None:
            self._paused_at = time.monotonic()
        elif not paused and self._paused_at is not None:
            self._t0 += time.monotonic() - self._paused_at
            self._paused_at = None

    # ── 進度 ──
    def change_mode(self, mode: str) -> bool:
        """換到別的模式前先把這一題存好；那個模式有做到一半的就接回來。點同一個模式是要換新題。"""
        self.save_progress()
        return mode != self.mode and self.load_slot(f"{self.game_id}:{mode}")

    def play_daily(self) -> None:
        if self.mode != self.DAILY or self.day != self.today_text():
            self.start(self.DAILY)

    def start(self, mode: str) -> None:
        raise NotImplementedError

    def save_slot(self) -> str:
        return f"{self.game_id}:{self.mode}"

    def finished(self) -> bool:
        return self.done_secs is not None

    def progress(self) -> Optional[dict]:
        state = super().progress()
        return state and state | {"secs": round(self.secs(), 1)}

    def restore(self, state: dict) -> None:
        if state["day"] and state["day"] != self.today_text():
            raise ValueError("不是今天的每日一題")
        super().restore(state)
        self.start_clock(float(state["secs"]))
        self.render()
        self._tick()

    def today_text(self) -> str:
        return self._today().isoformat()

    def _tick(self) -> None:
        """每秒更新用時；盤面沒有變，不重畫。"""
        raise NotImplementedError
