# -*- coding: utf-8 -*-
"""骰子撲克(使用者 2026-12-08)。你和電腦各自擲骰、填 13 格計分表,總分高的人贏。

規則(畫面上的「規則」按鈕顯示同一份):
  - 每一回合最多擲 3 次:第一次 5 顆全擲,之後可以點骰子「留著」,只重擲其他的。
  - 每回合結束要選一格還沒填的分數格填進去(不合條件就填 0)。13 回合填滿就結束。
  - 上半部:一點到六點,把那個點數的骰子加起來;上半部合計 63 分以上再加 35 分。
  - 下半部:三條(3 顆一樣,五顆總和)、四條(4 顆一樣,五顆總和)、葫蘆(3+2,25 分)、
    小順(4 顆連號,30 分)、大順(5 顆連號,40 分)、五同(50 分)、機會(五顆總和)。
  - 小算有兩種玩法。輕鬆:哪個點數最多就留哪個。認真:每一種留法都算過平均,挑最高的。
    兩種都跟你擲一樣的骰子,事先不知道會擲出什麼。輪到你時可以按「問小算」,聽牠會怎麼做。
"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from typing import Optional

RULES = (__doc__ or "").split("規則(畫面上的「規則」按鈕顯示同一份):")[1].strip()
UPPER = ("ones", "twos", "threes", "fours", "fives", "sixes")
LOWER = ("three", "four", "full", "small", "large", "five", "chance")
CATS = UPPER + LOWER
CAT_NAME = {"ones": "一點", "twos": "二點", "threes": "三點", "fours": "四點", "fives": "五點", "sixes": "六點",
            "three": "三條", "four": "四條", "full": "葫蘆", "small": "小順", "large": "大順", "five": "五同",
            "chance": "機會"}
BONUS_AT, BONUS = 63, 35


def score(cat: str, dice) -> int:
    dice = list(dice)
    cnt = Counter(dice)
    total = sum(dice)
    if cat in UPPER:
        face = UPPER.index(cat) + 1
        return face * cnt[face]
    top = max(cnt.values())
    faces = set(dice)
    if cat == "three":
        return total if top >= 3 else 0
    if cat == "four":
        return total if top >= 4 else 0
    if cat == "full":
        return 25 if sorted(cnt.values()) == [2, 3] else 0
    if cat == "small":
        return 30 if any(set(r) <= faces for r in ((1, 2, 3, 4), (2, 3, 4, 5), (3, 4, 5, 6))) else 0
    if cat == "large":
        return 40 if faces in ({1, 2, 3, 4, 5}, {2, 3, 4, 5, 6}) else 0
    if cat == "five":
        return 50 if top == 5 else 0
    return total


class Sheet:
    def __init__(self) -> None:
        self.filled: dict = {}

    @property
    def done(self) -> bool:
        return len(self.filled) == len(CATS)

    def upper(self) -> int:
        return sum(self.filled.get(c, 0) for c in UPPER)

    def bonus(self) -> int:
        return BONUS if self.upper() >= BONUS_AT else 0

    def total(self) -> int:
        return sum(self.filled.values()) + self.bonus()

    def open(self) -> list:
        return [c for c in CATS if c not in self.filled]


class Player:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.sheet = Sheet()
        self.dice = [1, 1, 1, 1, 1]
        self.held = [False] * 5
        self.rolls = 0                 # 這一回合擲了幾次(0 = 還沒擲)

    def roll(self) -> bool:
        if self.rolls >= 3 or self.sheet.done:
            return False
        for i in range(5):
            if self.rolls == 0 or not self.held[i]:
                self.dice[i] = self.rng.randint(1, 6)
        self.rolls += 1
        return True

    def toggle(self, i: int) -> bool:
        if self.rolls == 0 or self.rolls >= 3:
            return False
        self.held[i] = not self.held[i]
        return True

    def fill(self, cat: str) -> bool:
        if self.rolls == 0 or cat not in self.sheet.open():
            return False
        self.sheet.filled[cat] = score(cat, self.dice)
        self.rolls = 0
        self.held = [False] * 5
        return True


# ── 電腦 ──
def _value(cat: str, dice, sheet: Sheet) -> float:
    """填這一格的「值不值得」:分數本身,上半部加上追獎勵的權重,用掉好格子扣分。"""
    s = score(cat, dice)
    if cat in UPPER:
        face = UPPER.index(cat) + 1
        return s + (s - face * 3) * .6           # 有 3 顆以上才划算(追 63 分獎勵)
    if cat == "chance":
        return s - 18
    if cat in ("five", "large") and s == 0:
        return -12                                # 難得的格子別隨便填 0
    return s


def choose_cat(dice, sheet: Sheet) -> str:
    return max(sheet.open(), key=lambda c: (_value(c, dice, sheet), -CATS.index(c)))


def choose_hold(dice, sheet: Sheet) -> list:
    """留哪幾顆:有順子機會留連號,否則留最多的點數(同樣多留大的)。"""
    faces = set(dice)
    open_ = sheet.open()
    for run in ((2, 3, 4, 5), (3, 4, 5, 6), (1, 2, 3, 4)):
        if ("large" in open_ or "small" in open_) and len(faces & set(run)) >= 4 and \
                max(Counter(dice).values()) < 3:
            keep, used = [], set()
            for d in dice:
                ok = d in run and d not in used
                keep.append(ok)
                if ok:
                    used.add(d)
            return keep
    cnt = Counter(dice)
    face = max(cnt, key=lambda f: (cnt[f], f))
    return [d == face for d in dice]


Throw = tuple[list[int], list[bool]]                # 擲完的五顆, 接著留下哪幾顆（最後一次是全部）


def ai_turn(p: Player, seen: Optional[list[Throw]] = None) -> str:
    """輕鬆的小算完整走一回合,回填了哪一格；`seen` 記下每一次擲的。認真的在 `dicepoker_brain.turn`。"""
    seen = [] if seen is None else seen
    p.roll()
    for _ in range(2):
        if score("five", p.dice) or score("large", p.dice) and "large" in p.sheet.open():
            break
        p.held = choose_hold(p.dice, p.sheet)
        seen.append((list(p.dice), list(p.held)))
        p.roll()
    seen.append((list(p.dice), [True] * 5))
    cat = choose_cat(p.dice, p.sheet)
    p.fill(cat)
    return cat


class Game:
    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.me = Player(self.rng)
        self.cpu = Player(self.rng)
        self.cpu_log: list = []

    @property
    def over(self) -> bool:
        return self.me.sheet.done and self.cpu.sheet.done

    def after_my_fill(self, turn: Callable[[Player, Optional[list[Throw]]], str] = ai_turn, seen: Optional[list[Throw]] = None) -> Optional[str]:
        """你填完一格後,電腦也走一回合。"""
        if self.cpu.sheet.done:
            return None
        cat = turn(self.cpu, seen)
        self.cpu_log.append((cat, list(self.cpu.dice), self.cpu.sheet.filled[cat]))
        return cat

    def result(self) -> str:
        a, b = self.me.sheet.total(), self.cpu.sheet.total()
        return "win" if a > b else ("loss" if a < b else "draw")
