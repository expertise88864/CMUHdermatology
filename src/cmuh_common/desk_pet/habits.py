"""每種性格坐著不動的時候也看得出來：平常的臉、呼吸和眨眼的快慢、隔十幾秒的小習慣（使用者 2026-12-28）。

只動眼睛、嘴巴、耳朵、尾巴幾格，和眨眼差不多大，不會在眼角一直晃；大一點的動作在 `acts.GESTURES`。看診中都不做。純資料。
"""
from __future__ import annotations

import random
from typing import NamedTuple

from . import faces, limbs


class Beat(NamedTuple):
    secs: float
    mood: str = "normal"
    gaze: str = ""
    tail: int = 0
    ears: int = 0
    kick: float = 0.0
    tilt: bool = False                                      # 坐著的時候歪頭


class Habit(NamedTuple):
    face: str                                               # 發呆時的表情
    gaze: str                                               # 發呆時看哪裡
    breath: float                                           # 一吸一吐幾秒
    blink: tuple[float, float]                              # 隔幾秒眨一次
    ways: tuple[tuple[Beat, ...], ...]                      # 小習慣，輪著做
    near: tuple[Beat, ...]                                  # 你的游標剛靠過來時


def _wag(mood: str, times: int, secs: float, gaze: str = "") -> tuple[Beat, ...]:
    """尾巴來回擺幾下。"""
    return tuple(Beat(secs, mood, gaze, tail) for _ in range(times) for tail in (limbs.IN, limbs.FAR, limbs.IN, limbs.REST))


EVERY = (14.0, 26.0)                                        # 隔幾秒一個小習慣
FIRST = (4.0, 8.0)                                          # 剛出現時早一點，一下子就認得出是哪一種
NEAR_AGAIN = 25.0                                           # 靠過來的反應隔多久才再有一次

HABITS: dict[str, Habit] = {
    "cuddly": Habit("normal", "", 4.0, (3, 7), (
        (Beat(.6, faces.CURIOUS, "up", ears=limbs.TWITCH, tilt=True), *_wag("happy", 1, .3), Beat(.6, "happy", tilt=True)),
        (Beat(.5, faces.BLINK), Beat(.4), Beat(.5, faces.BLINK), Beat(.9, "happy"))),
        (Beat(.3, faces.CURIOUS), *_wag("happy", 2, .16))),
    "glutton": Habit("normal", "", 4.4, (3, 8), (
        (Beat(.3, "chomp"), Beat(.35, faces.CHEW), Beat(.2, "chomp"), Beat(.35, faces.CHEW), Beat(.2, "chomp"), Beat(.9, "happy")),
        (Beat(.8, gaze="back"), Beat(.8, gaze="front"), Beat(.6, faces.CURIOUS, "up", ears=limbs.TWITCH), Beat(.3, "chomp"), Beat(.8, faces.CHEW))),
        (Beat(.25, faces.CURIOUS, "up", kick=.05), Beat(.25, "chomp"), Beat(.35, faces.CHEW), Beat(.25, "chomp"), Beat(.6, "happy"))),
    "lively": Habit("normal", "front", 2.6, (2, 5), (
        _wag("happy", 2, .12),
        (Beat(.3, faces.CURIOUS, "front", kick=.14), Beat(.35, "happy", tail=limbs.FAR), Beat(.3, "happy", kick=.14), Beat(.35, "happy", tail=limbs.FAR), Beat(.4, "happy"))),
        (Beat(.2, faces.CURIOUS, kick=.16), *_wag("happy", 2, .1))),
    "sleepy": Habit(faces.LID, "", 6.4, (5, 9), (
        (Beat(1.6, "sleep", ears=limbs.BACK), Beat(.6, faces.LID)),
        (Beat(.5, faces.LID, ears=limbs.BACK, kick=-.08), Beat(.9, "sleep", ears=limbs.BACK, kick=-.1), Beat(.35, "normal", kick=.12), Beat(.5, faces.LID))),
        (Beat(.5, "normal", ears=limbs.TWITCH), Beat(.8, faces.LID))),
    "shy": Habit("normal", "back", 4.6, (3, 6), (
        (Beat(.5, gaze="front"), Beat(.15, faces.BLINK), Beat(1.2, "normal", "back", limbs.LOW, limbs.BACK)),
        (Beat(.5, "normal", "up", ears=limbs.TWITCH), Beat(.15, faces.BLINK), Beat(.7, "happy", tail=limbs.IN), Beat(.8, "normal", "back", ears=limbs.BACK))),
        ()),
    "curious": Habit("normal", "upfront", 3.6, (3, 6), (
        (Beat(.7, faces.CURIOUS, "back", ears=limbs.TWITCH, tilt=True), Beat(.6, faces.CURIOUS, "up"), Beat(.7, faces.CURIOUS, "front", ears=limbs.TWITCH, tilt=True), Beat(.4)),
        (Beat(.9, faces.CURIOUS, "upfront", tail=limbs.IN, tilt=True), Beat(.15, faces.BLINK), Beat(.9, faces.CURIOUS, "upfront", tilt=True))),
        (Beat(.4, faces.CURIOUS, ears=limbs.TWITCH, tilt=True), Beat(.9, faces.CURIOUS, tail=limbs.IN, tilt=True))),
}


def wait(rng: random.Random, first: bool = False) -> float:
    return rng.uniform(*(FIRST if first else EVERY))
