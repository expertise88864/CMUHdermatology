"""數獨、數織共用：計時、每個模式各留一份進度（每日一題做到一半去玩別的，回來還在）、復原、月曆、做完一排時輕輕亮一下。"""
from __future__ import annotations

import time
from datetime import date
from typing import Any, Callable, Optional

from .. import cardart
from ..game_window import ScaledGameWindow
from . import puzzle_month

_GLOW_MS, _GLOW_STEPS, _GLOW_WAVE = 32, 9, .55               # 每一格亮 9 × 32 毫秒，後一格晚一點亮


class Glow:
    """做完一排、一框時，那幾格一格接一格亮一下再退回原來的顏色。只改顏色，不重畫，不擋操作。"""

    def __init__(self, win: Any) -> None:
        self.win, self._job, self._cells = win, "", {}
        self._n = 0

    def run(self, cells: list[int], colour: Callable[[int], str]) -> None:
        from ..game_fx import _calm
        if not cells or _calm():
            return
        self.stop()
        self._n, self._cells = 0, {i: (k * _GLOW_WAVE, colour(i)) for k, i in enumerate(cells)}
        self._step()

    def stop(self) -> None:
        if self._job:
            self.win.win.after_cancel(self._job)
            self._job = ""

    def _step(self) -> None:
        """重畫以後格子是新的，所以每次都從它現在的底色算起。"""
        self._job = ""
        cv, base, going = self.win.cv, self.win.cell_colour, False
        for i, (late, colour) in self._cells.items():
            at = (self._n - late) / _GLOW_STEPS
            going = going or at < 1
            if at >= 0:
                cv.itemconfigure(f"cell{i}", fill=cardart._mix(colour, base(i), min(1.0, at)))
        self._n += 1
        if going:
            self._job = self.win.win.after(_GLOW_MS, self._step)


class PuzzleWindow(ScaledGameWindow):
    SAVE_FIELDS = ("game", "mode", "day")
    DAILY = "daily"
    CATCH_UP: tuple[str, ...] = ()                  # 補做以前某一天的模式：`day` 是那一天，隔天還接得回來
    mode = ""
    day = ""                                        # 每日一題的日期；其他模式是空的
    done_secs: Optional[float] = None
    _today: Callable[[], date]
    _t0 = 0.0
    _paused_at: Optional[float] = None
    month: Optional[date] = None                    # 正在看哪個月的月曆；None 是在做題目
    UNDO = 200

    def __init__(self, root: Any, **options: Any) -> None:
        super().__init__(root, **options)
        self.glow = Glow(self)
        self._past: list[Any] = []                  # 每一步之前的盤面，給「復原」用；不存檔
        self.win.bind("<Control-z>", lambda _e: self.undo())
        self.win.bind("<Destroy>", lambda e: self.glow.stop() if e.widget is self.win else None, add="+")

    def cell_colour(self, i: int) -> str:
        """這一格平常的底色（亮完要退回去的）。"""
        raise NotImplementedError

    # ── 復原 ──
    def board(self) -> Any:
        """現在的盤面，另外抄一份。"""
        raise NotImplementedError

    def put_back(self, board: Any) -> None:
        raise NotImplementedError

    def remember(self) -> None:
        """要改盤面之前叫一次；一次拖一整排也只算一步。"""
        self._past.append(self.board())
        del self._past[:-self.UNDO]

    def undo(self) -> None:
        if self._past and self.done_secs is None and not self.looking_away():
            self.touch()
            self.put_back(self._past.pop())
            self.render()

    # ── 月曆 ──
    def show_month(self) -> None:
        self.month = self._today().replace(day=1)
        self.pause_clock(True)
        self.render()

    def close_month(self) -> None:
        if self.month is not None:
            self.month = None
            self.pause_clock(False)

    def turn_page(self, step: int) -> None:
        self.month = puzzle_month.turned(self.month or self._today(), step)
        self.render()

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
        elif not paused and self._paused_at is not None and not self.looking_away():
            self._t0 += time.monotonic() - self._paused_at
            self._paused_at = None

    def looking_away(self) -> bool:
        """在看月曆或畫冊，不是在做題目：這時計時停著，也不能動到盤面。"""
        return self.month is not None

    # ── 進度 ──
    def change_mode(self, mode: str) -> bool:
        """換到別的模式前先把這一題存好；那個模式有做到一半的就接回來。點同一個模式是要換新題。"""
        self.save_progress()
        return mode != self.mode and self.load_slot(f"{self.game_id}:{mode}")

    def on_today(self, mode: str) -> bool:
        """今天的這一題已經在盤面上：接著做就好。重開同一題只會清掉進度。"""
        return mode == self.mode and self.day == self.today_text()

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
        day, today = state["day"], self.today_text()
        if not date.fromisoformat(day) < self._today() if state["mode"] in self.CATCH_UP else day and day != today:
            raise ValueError("不是今天的每日一題")
        super().restore(state)
        self._past.clear()
        self.month = None
        self.start_clock(float(state["secs"]))
        self.render()
        self._tick()

    def today_text(self) -> str:
        return self._today().isoformat()

    def _tick(self) -> None:
        """每秒更新用時；盤面沒有變，不重畫。"""
        raise NotImplementedError
