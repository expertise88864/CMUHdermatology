# -*- coding: utf-8 -*-
"""小蟎會說的話(2026-12-04 使用者定案:親密度越高、說的話越多,會叫你的稱呼)。

文字在 `lines`，挑哪一句在 `life.chat_line`。只有閒聊、打招呼這類輕鬆的話,不含任何醫療內容。
"""
from __future__ import annotations

from datetime import datetime, time

from . import lines

# 親密度門檻:Lv1..Lv5
BOND_LEVELS = (0, 15, 40, 80, 140)


def bond_level(points: int) -> int:
    lv = 1
    for i, need in enumerate(BOND_LEVELS):
        if points >= need:
            lv = i + 1
    return lv


def hearts(points: int) -> str:
    lv = bond_level(points)
    return "♥" * lv + "♡" * (len(BOND_LEVELS) - lv)


def time_lines(now: datetime) -> tuple[str, ...]:
    """跟現在有關的話：幾點、星期幾、幾月。都是看時鐘就知道的事。"""
    t = now.time()
    part: tuple[str, ...] = ()
    if t < time(10, 30):
        part = lines.MORNING
    elif time(11, 45) <= t < time(13, 15):
        part = lines.NOON
    elif time(15, 0) <= t < time(16, 30):
        part = lines.TEATIME
    elif time(17, 30) <= t < time(19, 30):
        part = lines.EVENING
    elif t >= time(21, 0):
        part = lines.LATE
    return part + lines.WEEKDAY[now.weekday()] + lines.MONTH[now.month]


def session_end_line(label: str, owner: str) -> str:
    return f"{label}結束了，{owner or '醫師'}辛苦了！"
