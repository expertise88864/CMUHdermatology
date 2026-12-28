"""數獨、數織共用：計時、每個模式各留一份進度（每日一題做到一半去玩別的，回來還在；過了那天也還在月曆裡）、復原、月曆、做完一排時輕輕亮一下。"""
from __future__ import annotations

import math
import time
from datetime import date
from typing import Any, Callable, Optional

from .. import cardart
from ..game_saves import _load, _store, rows_of, saved
from ..game_window import ScaledGameWindow
from . import puzzle_month

_GLOW_MS, _GLOW_STEPS, _GLOW_WAVE = 32, 9, .55               # 每一格亮 9 × 32 毫秒，後一格晚一點亮
KEEP_HALF = 31                                               # 以前的題目做到一半的最多留幾題


def day_name(day: str) -> str:
    """2026-12-09 → 12 月 9 日。"""
    return f"{int(day[5:7])} 月 {int(day[8:])} 日"


def _day_of(row: dict) -> str:
    """存著的題目是哪一天的；沒有，或日期壞了是空的。"""
    day = row["state"].get("day")
    try:
        return day if isinstance(day, str) and date.fromisoformat(day).isoformat() == day else ""
    except ValueError:
        return ""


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
    CATCH_UP: tuple[str, ...] = ()                  # 補做以前某一天的模式：`day` 是那一天，隔天還接得回來
    LATE: dict[str, str] = {}                       # 每日一題的模式 → 過了那一天算哪個補做的模式
    NAMES: dict[str, str] = {}
    left_over = ""                                  # 剛打開時發現前幾天有一題做到一半：哪一天
    _unread = False                                 # 剛才要換題，進度檔卻讀不到：留在原來那一題
    _unfiled = False                                # 前幾天的還沒搬成（讀不到或寫不進去）：先不存，免得蓋掉它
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
        self._aside, self._unread = None, False     # 新的一題動過了，就不再回到上一題
        self._past.append(self.board())
        del self._past[:-self.UNDO]

    def undo(self) -> None:
        if self._past and self.done_secs is None and not self.looking_away():
            self.touch()
            self.put_back(self._past.pop())
            self.render()
        elif not self._past and not self.looking_away():
            self.bring_back()                       # 剛才按錯換了新題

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
        if mode == self.mode:
            return False
        rows, slot = self._rows(), f"{self.game_id}:{mode}"
        return rows is None or slot in rows and self.load_slot(slot, rows[slot])

    def _rows(self) -> Optional[dict[str, dict]]:
        """要換題了：存著的每一格。一時讀不到是 None——那一題可能做到一半，不能開空白的（之後會蓋掉它），
        所以留在原來那一題，請使用者再點一次。只讀一次檔，讀到什麼就照什麼決定。"""
        data = _load(self._saves) if self._saves else {}
        self._unread = data is None
        if data is None:
            self.render()
            self._tick()
            return None
        return dict(rows_of(data))

    def on_today(self, mode: str) -> bool:
        """今天的這一題已經在盤面上：接著做就好。重開同一題只會清掉進度。"""
        return mode == self.mode and self.day == self.today_text()

    def opening(self, mode: str, day: str) -> None:
        """要換上新的一題了：同一格裡做到一半的那一題先留著，按「復原」拿得回來。別格的已經各自存好。"""
        if hasattr(self, "game") and self._slot(mode, day) == self.save_slot():
            self.set_aside()
        else:
            self._aside = None

    def resume_day(self, mode: str, day: str) -> bool:
        """以前那一天的題目做到一半：接回來（一時讀不到也是 True，留在原來那一題）。"""
        rows = self._rows()
        if rows is None:
            return True
        for slot in (self._slot(mode, day), f"{self.game_id}:{mode}"):         # 後面是舊版存的，只有一格
            if (row := rows.get(slot)) and _day_of(row) == day and self.load_slot(slot, row):
                return True
        for late, home in self.LATE.items():        # 那一天的還沒搬成（硬碟滿了）：先接回來做，搬好了才存
            row = rows.get(slot := f"{self.game_id}:{late}")
            if home == mode and row and _day_of(row) == day and self.can_open(slot, row):
                self._spared -= {slot}              # 打開了，之後照常存
                return super().load_slot(self._slot(mode, day), self._as_past(mode, day, row))
        return False

    def half_done(self, mode: str) -> set[str]:
        """哪幾天的題目做到一半（月曆用）。"""
        rows = saved(self._saves) if self._saves else []
        return {_day_of(row) for slot, row in rows if slot.startswith(f"{self.game_id}:{mode}")}

    def daily_mode(self) -> str:
        """今天的每日一題是哪個模式。"""
        return "daily"

    def play_daily(self) -> None:
        if self.mode != self.daily_mode() or self.day != self.today_text():
            self.start(self.daily_mode())

    def start(self, mode: str) -> None:
        raise NotImplementedError

    def _slot(self, mode: str, day: str) -> str:
        """每個模式一格；補做的一天一格。"""
        return f"{self.game_id}:{mode}" + (f":{day}" if mode in self.CATCH_UP else "")

    def save_slot(self) -> str:
        return self._slot(self.mode, self.day)

    def title(self) -> str:
        """正在做哪一題，寫在進度上。"""
        return f"{day_name(self.day)}的題目" if self.mode in self.CATCH_UP else self.NAMES[self.mode]

    def save_progress(self, final: bool = False) -> None:
        """過了午夜，還在做的就是昨天的題目：換到那一天自己的格子，今天的另外有一題。"""
        if self._unopened and not self._open_late(final):
            return
        if self._unfiled:
            self._file_away()
        if self._saves and (self._unfiled or self._late(self.mode, self.day) and not self._file_away()):
            return
        self.mode = self.LATE[self.mode] if self._late(self.mode, self.day) else self.mode
        super().save_progress(final)

    def keep_progress(self, path: str) -> None:
        super().keep_progress(path)
        self._file_away()                           # 最近玩的不是昨天那一題，昨天的也要搬
        late = [slot for slot, _row in saved(path) if slot.startswith(tuple(f"{self.game_id}:{mode}:" for mode in self.CATCH_UP))]
        for slot in late[KEEP_HALF:]:
            _store(path, slot, None)
        if self.left_over:
            self._tick()                            # 馬上說，不等下一秒

    def _late(self, mode: str, day: str) -> bool:
        """前幾天的每日一題。"""
        return mode in self.LATE and "" < day < self.today_text()

    def _file_away(self) -> bool:
        """每日一題的格子裡是前幾天的：都搬到那一天自己的格子。有搬不成的是 False，舊的還在原位。"""
        data = _load(self._saves)
        self._unfiled = data is None
        rows = dict(rows_of(data or {}))
        for mode in self.LATE:
            slot = f"{self.game_id}:{mode}"
            if (row := rows.get(slot)) and self._late(mode, _day_of(row)) and self.can_open(slot, row):
                self._unfiled = self._to_its_day(slot, row, rows) is None or self._unfiled
                if _day_of(row) != self.day:                                  # 過了午夜還在做的那一題就在眼前，不用說
                    self.left_over = self.left_over or day_name(_day_of(row))
        return not self._unfiled

    def fits(self, game: Any, mode: str) -> bool:
        """讀回來的盤面是好的，大小也是這個模式的。"""
        raise NotImplementedError

    def can_open(self, slot: str, row: dict) -> bool:
        """這一格真的接得回來，裡面也真的是這一格的題目（別天、別種的接下去會蓋掉別題的進度）。"""
        try:
            state, mode, day = row["state"], slot.split(":")[1], _day_of(row)
            return ((state["mode"], state["day"]) == (mode, day) and slot in (self._slot(mode, day), f"{self.game_id}:{mode}")
                    and bool(day) == (mode in self.LATE or mode in self.CATCH_UP)
                    and self.fits(self.values_of(state)["game"], mode) and 0 <= float(state["secs"]) < math.inf)
        except Exception:  # noqa: BLE001
            return False

    def _as_past(self, mode: str, day: str, row: dict) -> dict:
        """每日一題 → 那一天的補做。"""
        note = f"{day_name(day)}的題目，{str(row.get('note', '')).partition('，')[2]}"
        return row | {"note": note, "state": row["state"] | {"mode": mode}}

    def _to_its_day(self, slot: str, row: dict, there: dict[str, dict]) -> Optional[tuple[str, dict]]:
        """搬到那一天自己的格子（放進去和拿掉是同一次寫檔）；回那一格和裡面的，沒寫成是 None。"""
        mode, day = slot.split(":")[1], _day_of(row)
        mode = self.LATE.get(mode, mode)
        home = self._slot(mode, day)
        moved, kept = self._as_past(mode, day, row), there.get(home)
        if kept and kept["at"] >= row["at"] and self.can_open(home, kept):
            moved = kept                            # 那一天已經有比較新的
        if not _store(self._saves, home, moved, gone=slot):
            return None
        if slot in self._spared:
            self._spared = self._spared - {slot} | {home}                      # 還沒打開過，搬了家一樣不能蓋掉
        if self._saved_slot == slot:
            self._saved_slot = home
        return home, moved

    def load_slot(self, slot: str, row: Optional[dict] = None) -> bool:
        """前幾天的每日一題做到一半：搬到那一天自己的格子（月曆點那一天接著做），不當成今天的，也不丟掉。"""
        row = row or (dict(saved(self._saves)).get(slot) if self._saves else None)
        if row is None:
            return False
        if not self.can_open(slot, row):
            _store(self._saves, slot, None)
            return False
        mode, day = slot.split(":")[1], _day_of(row)
        if self._late(mode, day):
            self._file_away()
            return False
        if day and slot != self._slot(mode, day):                              # 舊版沒有日期的那一格
            data = _load(self._saves)
            moved = None if data is None else self._to_its_day(slot, row, dict(rows_of(data)))   # 讀不到就先不搬
            if moved is None:
                return False
            slot, row = moved
        return super().load_slot(slot, row)

    def extra_words(self) -> str:
        """還沒開始做的時候，用時後面多說一句。"""
        if self._unread:
            return "　進度檔一時讀不到，請再點一次"
        if self._aside:
            return "　按「復原」可以回到剛才那一題"
        return f"　{self.left_over}做到一半的那題，月曆點那天接著做" if self.left_over and not self._past else ""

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
