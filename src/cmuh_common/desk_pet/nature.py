"""小蟎的性格：每一隻不一樣，決定牠愛說什麼、最喜歡你陪牠做什麼、動作快慢（使用者 2026-12-24）。

性格不影響長大與品種；做牠最喜歡的事，親密度多加 1（每天的上限不變）。
"""
from __future__ import annotations

import zlib
from datetime import date
from typing import NamedTuple

from .lines import GLAD, HABIT


class Nature(NamedTuple):
    id: str
    name: str
    likes: str              # `model.BOND_GAIN` 的其中一種
    likes_text: str
    glad: str               # 你做了牠最喜歡的事時說的話
    lines: tuple[str, ...]
    pace: float = 1.0       # 每個動作之間停多久

    def glad_on(self, day: date) -> str:
        """這一天說哪一句：一天換一句，連著幾天不會一樣。"""
        rows = GLAD[self.id]
        return rows[day.toordinal() % len(rows)]


NATURES = (
    Nature("cuddly", "愛撒嬌", "pat", "摸摸", "最喜歡被{owner}摸摸了", HABIT["cuddly"]),
    Nature("glutton", "貪吃", "snack", "吃點心", "點心時間最棒了！", HABIT["glutton"]),
    Nature("lively", "好動", "play", "丟球、玩玩具", "再丟一次！再丟一次！", HABIT["lively"], .6),
    Nature("sleepy", "愛睏", "meal", "吃飽", "吃飽了，好想睡…", HABIT["sleepy"], 1.7),
    Nature("shy", "害羞", "dance", "一起跳舞", "有{owner}一起跳就不害羞了", HABIT["shy"], 1.3),
    Nature("curious", "好奇", "game", "你玩遊戲贏了", "原來是這樣贏的！", HABIT["curious"]),
)
BY_ID = {n.id: n for n in NATURES}


def pick(pet_id: int, laid_on: str) -> str:
    """同一隻永遠是同一種；以前養的小蟎也照這個決定。"""
    return NATURES[zlib.crc32(f"{pet_id}|{laid_on}".encode()) % len(NATURES)].id
