"""遊戲畫布上的動作：牌飛過去、浮起來、不能走時晃一下、分數滾到新值（使用者 2026-12-27：碰得到的東西馬上有反應）。

用法（座標和時間都不用自己算，`win` 是有 `cv`、`s` 的遊戲視窗）：

    motion = game_motion.of(self)                    # 每個視窗一個，全部的動作共用一個計時器
    motion.fly("fresh", 0, 190)                      # 已經畫在定位的東西，從下面 190 的地方飛進來
    motion.lift("hand3", 24)                         # 浮到比定位高 24；再叫一次 lift(..., 0) 就放下
    motion.nudge("hand3")                            # 不能走：左右晃一下
    motion.roll(item, 12, 30, "{} 分")               # 文字從 12 滾到 30
    motion.flash(["win0", "win1"])                   # 藏著的圖依序亮一下
    motion.run(300, lambda t: ..., done=next_step)   # 其他的：每一格拿到 0～1

規則：先把東西畫在最後的位置，再叫動作；點得到的範圍從頭到尾都是定位，所以動作不擋操作。看時鐘，電腦忙的時候少畫幾格，
不會變慢。重畫前叫 `stop()`（共用底座會做）。Windows 關掉動畫、或視窗沒顯示時，直接到定位並馬上叫 `done`。
"""
from __future__ import annotations

import logging
import math
import time
import tkinter as tk
from collections.abc import Callable, Sequence
from typing import Any

from . import game_fx

FRAME_MS = 15
FLY_MS, FLY_LEAST_MS, LIFT_MS, NUDGE_MS, ROLL_MS, FLASH_MS = 240, 140, 90, 160, 400, 350
STAGGER_MS, STAGGER_MOST_MS = 35, 420           # 好幾張依序出發：每張晚一點，但整組不能拖太久
_SHADOW = "motion-shadow"

Ease = Callable[[float], float]


def out(t: float) -> float:
    """先快後慢：飛過去、浮起來。"""
    return 1 - (1 - t) ** 3


def both(t: float) -> float:
    """慢慢出發、慢慢停：在盤面上走一格。"""
    return t * t * (3 - 2 * t)


def back(t: float) -> float:
    """超過一點點再回來：放下、選起。"""
    return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2


def steady(t: float) -> float:
    return t


class _Move:
    def __init__(self, key: str, ms: float, step: Callable[[float], None], done: Callable[[], None] | None, starts: float, ease: Ease) -> None:
        self.key, self.ms, self.step, self.done, self.starts, self.ease = key, max(1.0, ms), step, done, starts, ease


def of(win: Any) -> Motion:
    """這個視窗的動作；第一次用的時候建立。"""
    motion = getattr(win, "motion", None)
    if not isinstance(motion, Motion):
        motion = win.motion = Motion(win)
    return motion


class Motion:
    def __init__(self, win: Any) -> None:
        self._win, self._job = win, ""
        self._moves: list[_Move] = []
        self._up: dict[str, float] = {}             # 浮著的東西現在離定位多高（像素）
        self._photos: dict[tuple[int, int], Any] = {}
        win.cv.bind("<Destroy>", lambda _event: self.stop(), add="+")          # 動到一半關掉視窗：計時器不會跟著消失

    # ── 對外 ──
    @property
    def busy(self) -> bool:
        return bool(self._moves)

    def still(self) -> bool:
        """不做動作，直接到定位：Windows 關掉動畫，或視窗沒顯示。"""
        return not self._win.cv.winfo_viewable() or game_fx._calm()

    def run(self, ms: float, step: Callable[[float], None], *, done: Callable[[], None] | None = None, key: str = "", delay: float = 0,
            ease: Ease = out) -> None:
        """`ms` 毫秒內一直叫 `step(0～1)`，最後一次一定是 1。`key` 相同的舊動作先到它的定位。

        `delay` 是晚多久才開始；負的是已經開始了多久，第一格馬上畫（滑鼠、按鍵的反應用）。
        """
        if key:
            self.stop(key)
        if self.still():
            step(1.0)
            if done is not None:
                done()
            return
        if delay < 0:
            step(ease(min(1.0, -delay / ms)))
        self._moves.append(_Move(key, ms, step, done, time.perf_counter() + delay / 1000, ease))
        if not self._job:
            self._job = self._win.cv.after(FRAME_MS, self._tick)

    def fly(self, tag: str, dx: float, dy: float, *, ms: float = 0, arc: float | None = None, shadow: bool = True, front: bool = False,
            delay: float = 0, key: str = "", done: Callable[[], None] | None = None, ease: Ease = out) -> None:
        """定位上的 `tag` 從旁邊 (dx, dy) 飛進來：中間高起來一點，影子留在桌上。沒給 `ms`、`arc` 就照距離決定。

        `front`：從其他東西的上面飛過去（結果卡還是在最上面）；不給就照畫的順序。
        """
        canvas, s = self._win.cv, self._win.s
        far = math.hypot(dx, dy)
        ms = ms or min(FLY_MS, FLY_LEAST_MS + far * .7)
        high = (min(30.0, far * .14) if arc is None else arc) * s
        dx, dy = dx * s, dy * s
        if self.still():
            if done is not None:
                done()
            return
        if front:
            canvas.tag_raise(tag)
            if canvas.find_withtag("fx"):
                canvas.tag_raise("fx")
        shade = self._shade(tag) if shadow and high >= 3 else 0
        canvas.move(tag, dx, dy)
        if shade:
            canvas.move(shade, dx, dy)
        at = [dx, dy, dx, dy]                        # 東西、影子現在離定位多遠

        def step(t: float) -> None:
            x, y = dx * (1 - t), dy * (1 - t)
            up = high * math.sin(math.pi * min(1.0, t))
            canvas.move(tag, x - at[0], y - up - at[1])
            at[0], at[1] = x, y - up
            if shade:
                canvas.move(shade, x + up * .25 - at[2], y + up * .35 - at[3])
                at[2], at[3] = x + up * .25, y + up * .35
                if t >= 1:
                    canvas.delete(shade)
        self.run(ms, step, done=done, key=key, delay=delay, ease=ease)

    def fly_all(self, tags: Sequence[str], dx: float, dy: float, *, done: Callable[[], None] | None = None, **how: Any) -> None:
        """好幾張依序飛進來（發牌）；全部到了才叫 `done`。"""
        gap = min(STAGGER_MS, STAGGER_MOST_MS / max(1, len(tags) - 1))
        for n, tag in enumerate(tags):
            self.fly(tag, dx, dy, delay=n * gap, done=done if n == len(tags) - 1 else None, **how)
        if not tags and done is not None:
            done()

    def lift(self, tag: str, up: float, *, ms: float = LIFT_MS, ease: Ease = out, now: bool = False) -> None:
        """`tag` 浮到比定位高 `up`（基準座標）；0 是放下。還在動的時候改變主意，會從現在的高度接著動。`now`：直接到，不動畫。"""
        goal, begin, key = up * self._win.s, self._up.get(tag, 0.0), f"lift {tag}"
        self._drop(key)

        def step(t: float) -> None:
            want = begin + (goal - begin) * t
            self._win.cv.move(tag, 0, self._up.get(tag, 0.0) - want)
            self._up[tag] = want
            if t >= 1 and not goal:
                self._up.pop(tag, None)
        if now:
            step(1.0)
        elif goal != begin:
            self.run(ms, step, key=key, ease=ease, delay=-FRAME_MS)

    def nudge(self, tag: str, wide: float = 3) -> None:
        """不能這樣走：左右晃一次。同時要用文字說原因。"""
        wide, at = wide * self._win.s, [0.0]
        if any(move.key == f"nudge {tag}" for move in self._moves):              # 連點：還在晃就不重來，免得停在歪的地方
            return

        def step(t: float) -> None:
            want = 0.0 if t >= 1 else wide * math.sin(math.tau * t)
            self._win.cv.move(tag, want - at[0], 0)
            at[0] = want
        self.run(NUDGE_MS, step, key=f"nudge {tag}", ease=steady)

    def roll(self, item: int | str, start: int, end: int, text: str = "{}", *, ms: float = ROLL_MS, delay: float = 0) -> None:
        """數字從 `start` 滾到 `end`；`text` 用 `{}` 放數字（要正負號就寫 `{:+d}`）。"""
        def step(t: float) -> None:
            self._win.cv.itemconfigure(item, text=text.format(end if t >= 1 else round(start + (end - start) * t)))
        if not self.still():
            step(0.0)
        self.run(ms, step, key=f"roll {item}", delay=delay)

    def flash(self, tags: Sequence[str], *, ms: float = FLASH_MS, done: Callable[[], None] | None = None) -> None:
        """藏著的圖（`state="hidden"`，例如金邊）一個接一個亮一下，再藏回去。"""
        canvas, count, seen = self._win.cv, len(tags), [False] * len(tags)

        def step(t: float) -> None:
            for n, tag in enumerate(tags):
                begin = n / count * .5
                on = begin <= t < min(1.0, begin + .5)
                if on != seen[n]:
                    seen[n] = on
                    canvas.itemconfigure(tag, state="normal" if on else "hidden")
        self.run(ms, step, done=done, key=f"flash {' '.join(tags)}", ease=steady)

    def stop(self, key: str = "") -> None:
        """全部停掉、不叫 `done`：整個重畫之前用。給 `key` 就只停那一個，並且直接放到它的定位。"""
        if key:
            for move in self._moves:
                if move.key == key:
                    move.step(1.0)
        else:
            self._up.clear()
        self._drop(key)

    def forget(self) -> None:
        """畫布清掉了：浮著的都不算。"""
        for tag in list(self._up):
            self._drop(f"lift {tag}")
        self._up.clear()

    def _drop(self, key: str) -> None:
        self._moves = [move for move in self._moves if key and move.key != key]
        if self._job and not self._moves:
            try:
                self._win.cv.after_cancel(self._job)
            except tk.TclError:                      # 視窗正在關
                pass
            self._job = ""

    def finish(self) -> None:
        """全部直接到定位並叫 `done`：玩家不想等，或測試時。"""
        for _ in range(100):                         # `done` 可以再排下一個
            if not self._moves:
                return
            moves, self._moves = self._moves, []
            for move in moves:
                self._end(move)
        self.stop()

    # ── 內部 ──
    def _end(self, move: _Move) -> None:
        move.step(1.0)
        if move.done is not None:
            move.done()

    def _tick(self) -> None:
        self._job = ""
        now = time.perf_counter()
        for move in list(self._moves):
            if move not in self._moves or now < move.starts:                      # 前一個動作的 `done` 可能已經停掉它
                continue
            t = (now - move.starts) * 1000 / move.ms
            try:
                if t < 1:
                    move.step(move.ease(t))
                else:
                    self._moves.remove(move)
                    self._end(move)
            except tk.TclError:                      # 視窗關了
                self._moves.clear()
                return
            except Exception:  # noqa: BLE001 — 一個動作壞掉不能卡住遊戲
                logging.warning("[小遊戲動作] 動到一半出錯", exc_info=True)
                self._moves = [other for other in self._moves if other is not move]
        if self._moves and not self._job:
            self._job = self._win.cv.after(FRAME_MS, self._tick)

    def _shade(self, tag: str) -> int:
        """放在 `tag` 下面的影子；畫不出來（沒有 Pillow）是 0。"""
        canvas = self._win.cv
        box = canvas.bbox(tag)
        if not box:
            return 0
        try:
            from PIL import ImageTk

            from . import game_art
            size = max(8, round((box[2] - box[0]) / 4) * 4), max(8, round((box[3] - box[1]) / 4) * 4)
            if size not in self._photos:
                self._photos = dict(list(self._photos.items())[-7:]) | {size: ImageTk.PhotoImage(game_art.shade(*size), master=canvas)}
        except Exception:  # noqa: BLE001
            return 0
        item = canvas.create_image((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, image=self._photos[size], tags=_SHADOW)
        canvas.tag_lower(item, tag)
        return int(item)
