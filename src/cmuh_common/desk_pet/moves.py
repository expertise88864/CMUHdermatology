"""動作之間怎麼接起來：轉身和起床的中間格、耳朵尾巴跟著身體、吃東西一口一口變小、各性格的小習慣（使用者 2026-12-28）。

`MotionView` 混進一隻寵物的視窗（`window.PetView`），只決定「這一格畫什麼樣子」，不改狀態機；內容在 `habits`、`limbs`、`faces`。
閒著的時候沒有多跑任何計時：都在原本那一格裡算，樣子沒變就不換圖。
"""
from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import lru_cache
from typing import Any

from . import acts, faces, habits, limbs, model, poses, poses_play, seasons, sprites
from .poses_turn import TURN

BITES = 4                                                   # 一份食物幾口
_BITE, _OPEN = .4, .16                                      # 一口幾秒；張嘴的時間，剩下的在嚼
_WAG = (limbs.REST, limbs.IN, limbs.FAR, limbs.IN)
_STILL = frozenset({"", acts.FRONT, acts.SIT, acts.LOAF, acts.SHY, acts.BELLY})      # 做小習慣的姿勢
_FACED = frozenset({"", acts.LOAF, acts.SIT, acts.STAND, acts.HOLD, acts.WASH, acts.SHY})     # 轉身時臉會經過正面


@lru_cache(maxsize=256)
def bitten(rows: tuple[str, ...], eaten: int, left: bool = True) -> tuple[str, ...]:
    """咬過 `eaten` 口的食物：從嘴巴那一邊缺進去，缺口留一圈邊（最後一小塊不留，免得整塊變黑）。大小不變，才不會跳來跳去。"""
    wide = max(len(r) for r in rows)
    grid = [list(r.ljust(wide, ".")) for r in rows]
    if not left:
        grid = [r[::-1] for r in grid]
    edge, middle = wide * (0, .28, .5, .66, 1)[eaten], (len(rows) - 1) / 2

    def gone(x: int, y: int) -> bool:                       # 缺口像牙印，一凹一凸
        return x + .5 < edge + (1 if (y - int(middle)) % 3 == 0 else 0) - (1 if abs(y - middle) > middle - 1 else 0)
    out = [["." if eaten and gone(x, y) else c for x, c in enumerate(r)] for y, r in enumerate(grid)]
    for row in out:
        for x, c in enumerate(row):
            if 0 < eaten < 3 and c not in ".o" and x and row[x - 1] == ".":
                row[x] = "o"
    if eaten:                                               # 零零落落的碎點不留，免得像雜訊
        full = {(x, y) for y, r in enumerate(out) for x, c in enumerate(r) if c != "."}
        for x, y in full:
            if len(full & {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}) < 2:
                out[y][x] = "."
    if not left:
        out = [r[::-1] for r in out]
    return tuple("".join(r) for r in out)


def between(was: sprites.Look, now: sprites.Look, flipped: bool, quick: bool = False) -> tuple[str, str, float] | None:
    """兩個樣子中間要不要夾一格：（姿勢, 表情, 幾秒）。空的表情是照原來的。"""
    if not now.stage or was.stage != now.stage:
        return None
    if flipped and was.pose in _FACED and now.pose in _FACED:
        return TURN, "", .05 if quick else .1
    if poses.CURL in (was.pose, now.pose) and was.pose != now.pose and {was.pose, now.pose} <= _FACED | {poses.CURL, acts.STRETCH}:
        return acts.LOAF, faces.LID, .3 if was.pose == poses.CURL else .22
    if {was.pose, now.pose} & {acts.STAND, acts.HOLD} and "" in (was.pose, now.pose):
        return acts.SIT, "", .1                             # 站起來、趴回去，中間先坐一下
    return None


class MotionView:
    """一隻小蟎這一格的樣子。"""

    ctl: Any
    pet: model.Pet
    state: str
    dir: int
    t: float
    vx: float
    vy: float
    ft: float
    frame: int
    mood: str
    breath: float
    blink: float
    rest: str
    rest_t: float
    gaze: str
    beat: int
    food: dict[str, Any] | None
    bubble_t: float
    spring: Any
    tossed: bool
    flung: bool
    look: Callable[[], sprites.Look]
    emit: Callable[..., None]

    def _motion_start(self) -> None:
        """建立視窗時叫一次。"""
        self.habit = habits.HABITS[self.pet.nature]
        self.way: tuple[habits.Beat, ...] = ()              # 正在做的小習慣
        self.way_at, self.way_t = 0, 0.0
        self.way_wait = habits.wait(random.Random(), True)
        self.near_t = 0.0                                   # 還要多久才再對靠過來的游標有反應
        self.dizzy = 0.0
        self.tween: tuple[str, str, float] | None = None
        self._state_was = self.state
        self.cover = seasons.cover(self.ctl.today())        # 捲著睡時蓋什麼
        self._was: sprites.Look | None = None
        self._was_dir = self.dir
        if self.pet.stage:
            self.rest = acts.RESTS[self.pet.nature][0][0]   # 一出現就用牠最愛的姿勢

    # ── 每一格 ──
    def _step_motion(self, dt: float) -> None:
        if self.tween is not None:
            pose, mood, left = self.tween
            self.tween = (pose, mood, left - dt) if left - dt > 0 else None
        self.dizzy -= dt
        self.near_t -= dt
        if self.blink < -.24:
            low, high = self.habit.blink
            self.blink = low + random.random() * (high - low)
        if self.state != self._state_was:
            if self.state == "idle":                        # 忙完了，過幾秒就回到牠自己的坐相
                self.rest_t = min(self.rest_t, 6.0)
            elif self.state in ("curl", "sleep"):
                self.cover = seasons.cover(self.ctl.today())
            self._state_was = self.state
        if self.state != "idle" or self.ctl.quiet or not self.pet.stage or self.pet.hungry:
            self.way = ()
            return
        if self.way:
            self.way_t += dt
            if self.way_t >= self.way[self.way_at].secs:
                self._next_beat(self.way_at + 1)
            return
        if self.gaze and self.near_t <= 0 and self.habit.near:
            self.near_t = habits.NEAR_AGAIN
            self._begin(self.habit.near)
            return
        self.way_wait -= dt
        if self.way_wait <= 0:
            self.way_wait = habits.wait(random)             # type: ignore[arg-type]  # 模組本身就有 uniform
            if self.bubble_t <= 0 and self.mood == "normal" and self.rest in _STILL:
                self._begin(random.choice(self.habit.ways))

    def _begin(self, way: Sequence[habits.Beat]) -> None:
        self.way = tuple(way)
        self._next_beat(0)

    def _next_beat(self, at: int) -> None:
        if at >= len(self.way):
            self.way = ()
            return
        self.way_at, self.way_t = at, 0.0
        if self.way[at].kick and (self.gaze or self.ctl.user_away):      # 你在忙別的時不蹦，不在眼角晃
            self.spring.kick(self.way[at].kick)

    def _breathing(self) -> bool:
        """現在是不是吸氣的那一半。"""
        return self.breath % self.habit.breath >= self.habit.breath / 2

    # ── 樣子 ──
    def _idle_face(self, pose: str, mood: str, gaze: str) -> tuple[str, str, bool]:
        """發呆時的（表情, 看哪裡, 歪不歪頭）：你逗牠的反應先，再來是小習慣，最後才是平常的臉。"""
        tilt = False
        if mood == "normal" and self.way:
            now = self.way[self.way_at]
            mood, gaze, tilt = now.mood, gaze or now.gaze, now.tilt
        elif mood == "normal":
            mood = self.habit.face
            gaze = gaze or ("" if pose == acts.BELLY else self.habit.gaze)
        if self.dizzy > 0:
            mood, gaze = "wow", ("front", "up", "back")[int(self.dizzy / .14) % 3]
        if self.blink < 0 and mood in ("normal", faces.LID, faces.CURIOUS):
            mood = faces.BLINK if -.16 < self.blink <= -.07 or mood == faces.LID else faces.HALF
        return mood, gaze, tilt

    def _carriage(self, mood: str, walk: bool) -> tuple[int, int]:
        """尾巴和耳朵現在擺哪裡：跟著身體慢半拍。"""
        st = self.state
        if st == "fall":                                    # 往上衝時往後貼，往下掉時被風吹起來
            return (limbs.LOW, limbs.BACK) if self.vy < -60 else (limbs.FAR, limbs.UP)
        if st in ("idle", "act") and self.spring.moving and self.spring.tall < .93:
            return limbs.LOW, limbs.BACK                    # 剛落地壓扁的時候
        if self.dizzy > 0:
            return limbs.LOW, limbs.BACK
        if mood == "sad" or self.pet.hungry:
            return limbs.LOW, limbs.DROOP
        if mood == faces.SULKY:
            return limbs.LOW, limbs.BACK
        if st in ("dance", "spin"):
            return (limbs.IN, limbs.FAR)[self.beat % 2], limbs.TWITCH if self.beat % 4 == 1 else limbs.UP
        if walk:                                            # 走路跟著腳步擺；追東西時耳朵往後
            return (limbs.REST, limbs.IN)[self.frame & 1], limbs.UP if st in ("walk", "peek_go", "peek_back") else limbs.BACK
        if st == "eat":
            return _WAG[int(self.t / .2) % 4], limbs.TWITCH if self._chewing() and int(self.t / .2) % 2 else limbs.UP
        if st == "idle" and self.way:
            now = self.way[self.way_at]
            return now.tail, now.ears
        if st == "stroke" and mood == "happy":
            return _WAG[int(self.breath / .3) % 4], limbs.BACK
        return limbs.REST, limbs.UP

    def _chewing(self) -> bool:
        return self.t % _BITE >= _OPEN

    def _eating(self) -> tuple[str, float]:
        """（表情, 高度）：低頭咬一口，抬起來嚼。"""
        f = self.food
        if f is not None and not f["landed"]:
            return faces.CURIOUS, 1.0
        return (faces.CHEW, 1.0) if self._chewing() else ("chomp", .92)

    def _ease(self, look: sprites.Look) -> sprites.Look:
        """要畫出來的樣子：剛換姿勢、剛轉身的時候先畫中間那一格。"""
        was, flipped = self._was, self.dir != self._was_dir
        self._was_dir = self.dir
        if was is not None and (flipped or look.pose != was.pose) and self.state not in ("drag", "fall", "evolve") and self.tween is None:
            self.tween = between(was, look, flipped, self.state == "spin")
        self._was = look
        if self.tween is None or not look.stage:
            return look
        if self.state in ("drag", "fall"):
            self.tween = None
            return look
        pose, mood, _left = self.tween
        return replace(look, pose=pose, mood=mood or look.mood, gaze="" if pose == TURN else look.gaze, frame=look.frame & 1)

    def _aloft(self) -> tuple[str, int] | None:
        """在空中的姿勢（姿勢, 第幾格）：剛放手還掛著一下，用甩的就縮成一團翻過去。"""
        if self.state != "fall" or not self.tossed:
            return None
        if self.flung:
            return acts.ROLL, int(abs(self.breath) / .07) % 4
        return (poses_play.LIMP if self.mood == "happy" else poses_play.DANGLE, 2) if self.vy < 170 else None
