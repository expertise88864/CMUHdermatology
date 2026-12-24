# -*- coding: utf-8 -*-
"""小蟎會說的話(2026-12-04 使用者定案:親密度越高、說的話越多,會叫你的稱呼)。

只有閒聊、打招呼、提醒喝水伸展這類輕鬆的話,不含任何醫療內容。純函式,可單元測試。
"""
from __future__ import annotations

from datetime import datetime, time
from typing import Optional

# 親密度門檻:Lv1..Lv5
BOND_LEVELS = (0, 15, 40, 80, 140)

_LINES = {
    1: ("嗨～", "我在這裡喔", "（伸懶腰）", "今天也要加油", "（東張西望）"),
    2: ("{name}今天也很努力喔", "喝口水吧～", "動一動肩膀～", "眼睛休息一下", "嘿嘿"),
    3: ("{owner}辛苦了！", "最喜歡{owner}了", "等等一起跳舞？", "{owner}要記得吃飯喔", "（蹭蹭）"),
    4: ("{owner}今天也很棒！", "我會乖乖等你", "有{owner}在就安心", "要不要摸摸我？"),
    5: ("能遇到{owner}真好", "{owner}是我最重要的人", "（開心地轉圈）", "一直在一起喔"),
}


def bond_level(points: int) -> int:
    lv = 1
    for i, need in enumerate(BOND_LEVELS):
        if points >= need:
            lv = i + 1
    return lv


def hearts(points: int) -> str:
    lv = bond_level(points)
    return "♥" * lv + "♡" * (len(BOND_LEVELS) - lv)


def _time_line(now: datetime) -> Optional[str]:
    t = now.time()
    if t < time(10, 30):
        return "早安！"
    if time(11, 45) <= t < time(13, 15):
        return "午餐吃了嗎？"
    if t >= time(21, 0):
        return "{owner}早點休息喔"
    return None


def pick_line(points: int, now: datetime, owner: str, name: str, rng, extra: tuple = ()) -> str:
    """隨口說一句話:親密度等級以下的句子都可能出現,偶爾說跟時間有關的話。"""
    lv = bond_level(points)
    pool = [line for level in range(1, lv + 1) for line in _LINES[level]] + list(extra)       # extra 是性格的口頭禪
    tl = _time_line(now)
    if tl and rng.random() < .3:
        pool = [tl]
    line = rng.choice(pool)
    return line.format(owner=owner or "醫師", name=name)


def session_start_line(label: str) -> str:
    return f"{label}開始了，加油！"


def session_end_line(label: str, owner: str) -> str:
    return f"{label}結束了，{owner or '醫師'}辛苦了！"
