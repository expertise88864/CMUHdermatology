"""小蟎的十二招：怎麼用餅乾屑教、誰學得快、小表演的節目單（使用者 2026-12-30）。純函式。

每一隻自己學：`Pet.tricks` 記牠每一招練了幾次。以前全家共用一份，讀舊檔時每一隻都照抄，會的不會忘。
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Any

from . import quirks

TRICKS = {"stand": "站起來", "jump": "跳起來", "down": "趴下", "spin": "轉圈圈", "wave": "揮揮手", "up": "萬歲", "roll": "打滾", "nod": "點點頭",
          "belly": "翻肚子", "curl": "裝睡", "walk": "兩腳走路", "shy": "躲貓貓"}
#: 餅乾屑要怎麼拿
WAY = {"stand": "拿在牠頭上，停一下", "jump": "拿得更高，停一下", "down": "放在牠前面的地上", "spin": "繞著牠轉一圈", "wave": "在牠面前左右晃",
       "up": "在牠頭上左右晃", "roll": "貼著地上左右晃", "nod": "在牠面前上下晃", "belly": "先趴下，再拿到頭上", "curl": "先趴下，再放著不動",
       "walk": "先站起來，再往旁邊帶", "shy": "靠近牠，再一下拿走"}
FIRST = {"belly": "down", "curl": "down", "walk": "stand"}  # 這一招要先做哪一招
LEARNT, QUICK = 4, 2                                        # 做對又吃到幾次就學會；拿手的比較快
GIFTS = {"cuddly": ("wave", "belly"), "glutton": ("down", "roll"), "lively": ("jump", "spin"), "sleepy": ("curl", "down"),
         "shy": ("shy", "nod"), "curious": ("walk", "stand")}


def need(pet: Any, trick: str) -> int:
    return QUICK if trick in GIFTS[pet.nature] or quirks.of(pet, "trick") == trick else LEARNT


def knows(pet: Any, trick: str) -> bool:
    return pet.tricks.get(trick, 0) >= need(pet, trick)


def known(pet: Any) -> list[str]:
    return [t for t in TRICKS if knows(pet, t)]


def practised(pet: Any, trick: str) -> bool:
    """做了那一招而且吃到了：多練一次；剛好學會是 True。"""
    before = knows(pet, trick)
    pet.tricks[trick] = min(9999, pet.tricks.get(trick, 0) + 1)
    return not before and knows(pet, trick)


def clean(data: Any) -> dict[str, int]:
    """讀檔：看不懂的丟掉。"""
    out = {}
    for trick, times in data.items() if isinstance(data, dict) else ():
        try:
            if trick in TRICKS:
                out[trick] = max(0, min(9999, int(times)))
        except (TypeError, ValueError, OverflowError):
            continue
    return out


def next_to_learn(pet: Any, after: str = "") -> str:
    """下一張要教的卡片：先練到一半的、拿手的，再照順序；`after` 是跳過這一張。"""
    names = list(TRICKS)
    rows = [t for t in names if not knows(pet, t)] or names
    if after in names:
        at = names.index(after)
        return next((t for t in names[at + 1:] + names[:at] if t in rows), after)
    return min(rows, key=lambda t: (not pet.tricks.get(t), need(pet, t) == LEARNT, t in FIRST and not knows(pet, FIRST[t]), names.index(t)))


# ── 看懂餅乾屑 ────────────────────────────────────────────────────────

def zone(ahead: float, up: float) -> str:
    """餅乾屑拿在哪裡（往前幾格、離地幾格）：mouth 嘴邊、high 頭上、sky 更高、low 前面的地上。"""
    if 1 < ahead < 19 and 7 < up < 25:
        return "mouth"
    if abs(ahead) <= 17 and 25 <= up < 46:
        return "high"
    if abs(ahead) <= 24 and 46 <= up < 100:
        return "sky"
    return "low" if 8 <= ahead < 38 and up <= 7 else ""


class _Shake:
    """一個方向來回晃了幾次。"""

    def __init__(self) -> None:
        self.end: float | None = None
        self.way = 0
        self.turns: list[float] = []

    def step(self, value: float, now: float) -> int:
        if self.end is None:
            self.end = value
        gone = value - self.end
        if self.way == 0:
            if abs(gone) >= 5:
                self.way, self.end = (1 if gone > 0 else -1), value
        elif gone * self.way > 0:
            self.end = value
        elif abs(gone) >= 5:
            self.way, self.end = -self.way, value
            self.turns.append(now)
        self.turns = [t for t in self.turns if now - t < 1.7]
        return len(self.turns)


class Lure:
    """看著餅乾屑的動作，決定牠要做哪一招。`did` 是剛做完的那一招，`wish` 是卡片上的那一招：兩種都說得通時照卡片。"""

    CALM = 16.0                                             # 每秒動不到幾格算是停著

    def __init__(self) -> None:
        self.now, self.fast = 0.0, 0.0
        self._last: tuple[float, float] | None = None
        self._near = -9.0
        self._moved = False                                 # 拿到一個地方停下來才算；一直停在那裡不會一做再做
        self.forget()

    def forget(self) -> None:
        self.where, self.held, self._side, self._mid = "", 0.0, 0, -1.0
        self._crossed: list[tuple[float, float]] = []
        self._across, self._along = _Shake(), _Shake()
        self._from: float | None = None

    @property
    def shaking(self) -> bool:
        return bool(self._across.turns or self._along.turns)

    @property
    def calm(self) -> bool:
        return self.fast < self.CALM

    def step(self, dt: float, ahead: float, up: float, facing: int, sure: Callable[[str], bool], did: str = "", wish: str = "") -> str:
        """要做的那一招；還沒看懂是空的。學會的一下就懂，還在學的要多拿一會兒。"""
        self.now += dt
        x = ahead * facing
        last = self._last or (x, up)
        self._last = (x, up)
        self.fast += (math.hypot(x - last[0], up - last[1]) / max(dt, .001) - self.fast) * min(1.0, dt * 10)
        trick = self._gone(x, up) or self._round(x, up) or self._shaken(dt, x, up) or self._then(dt, ahead, x, up, did, wish) or self._held(dt, ahead, up, sure, did)
        self._moved = self._moved and not trick or not self.calm
        if trick:
            self.forget()
        return trick

    def _gone(self, x: float, up: float) -> str:
        far = math.hypot(x, up - 14)
        if far < 36:
            self._near = self.now
        elif far > 66 and self.now - self._near < .45:
            self._near = -9.0
            return "shy"
        return ""

    def _round(self, x: float, up: float) -> str:
        side = 1 if x > 4 else -1 if x < -4 else 0
        if side and side != self._side:
            if self._side:
                self._crossed = [c for c in self._crossed if self.now - c[0] < 2.4] + [(self.now, up)]
            self._side = side
            if len(self._crossed) >= 2 and abs(self._crossed[-1][1] - self._crossed[-2][1]) > 12 and up < 80:
                return "spin"
        return ""

    def _shaken(self, dt: float, x: float, up: float) -> str:
        self._mid = up if self._mid < 0 else self._mid + (up - self._mid) * min(1.0, dt * 4)
        across, along = self._across.step(x, self.now), self._along.step(up, self.now)
        if abs(x) > 60 or max(across, along) < 3:
            return ""
        if across < along:
            return "nod"
        return "roll" if self._mid <= 9 else "wave" if self._mid < 27 else "up" if self._mid < 90 else ""

    def _then(self, dt: float, ahead: float, x: float, up: float, did: str, wish: str) -> str:
        """接在上一招後面的。"""
        if self._from is None:
            self._from = x
        if did == "down" and wish not in ("stand", "jump") and up >= 25 and abs(ahead) <= 24:
            return "belly"
        if did == "down" and wish != "down" and zone(ahead, up) == "low" and self.calm and self.held >= .9:
            return "curl"
        if did == "stand" and 20 <= up < 50 and abs(x - self._from) >= 12:
            return "walk"
        return ""

    def _held(self, dt: float, ahead: float, up: float, sure: Callable[[str], bool], did: str) -> str:
        at = zone(ahead, up)
        self.held = self.held + dt if at == self.where and self.calm else 0.0
        self.where = at
        want = {"high": "stand", "sky": "jump", "low": "down"}.get(at, "")
        return want if want and want != did and self._moved and self.held >= (.25 if sure(want) else .75) else ""


# ── 小表演 ────────────────────────────────────────────────────────────

ROUNDS = (3, 4, 5)                                          # 每一輪幾張卡片
ENOUGH = 3                                                  # 會幾招才能上台
FULL = 2 * sum(ROUNDS)                                      # 每張最多兩顆星


def program(pet: Any, rng: random.Random) -> list[list[str]]:
    """三輪的節目單：同一招不會連著出現，會的都輪得到。"""
    skills, last = known(pet), ""
    bag: list[str] = []
    out: list[list[str]] = []
    for many in ROUNDS:
        row: list[str] = []
        for _ in range(many):
            if not [t for t in bag if t != last]:
                bag = bag + rng.sample(skills, len(skills))
            last = next(t for t in bag if t != last)
            bag.remove(last)
            row.append(last)
        out.append(row)
    return out
