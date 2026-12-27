"""牌友來小窩作客：阿急、老穩、小算輪流來玩。不碰 Tk。

看日期決定，每三天有一天有客人，每台電腦同一天是同一位。沒遇到不會少什麼，第一次遇到會留一張照片。
客人不是你的小蟎：不會餓、不算進圖鑑，也不會留在存檔裡（只有照片會）。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any, NamedTuple

from . import catalog, sprites


class Guest(NamedTuple):
    id: str
    name: str
    variety: str
    wear: dict[str, str]
    nature: str
    games: tuple[str, ...]          # 你贏過牠會提起的遊戲
    lines: tuple[str, ...]


GUESTS = (
    Guest("hasty", "阿急", "strawberry", {"hat": "headband"}, "lively", ("gomoku", "checkers", "bigtwo"),
          ("快快快，換誰了？", "我只坐一下下！", "這裡的地毯好適合跑步", "下次我一定搶先出完")),
    Guest("steady", "老穩", "cocoa", {"acc": "scarf"}, "sleepy", ("xiangqi", "checkers", "sevens"),
          ("慢慢來，不急", "這裡好暖，借我躺一下", "好牌要留到最後", "（喝了一口茶）")),
    Guest("clever", "小算", "mint", {"hat": "grad"}, "curious", ("dicepoker", "bridge", "mahjong"),
          ("我算過了，今天很適合休息", "你家有幾根毛？我數數看", "下一把的機率對你有利喔", "這件家具放得很剛好")),
)
BY_ID = {g.id: g for g in GUESTS}
_EVERY = 3


def visiting(state: Any, today: date) -> Guest | None:
    """今天來的是誰；家裡只有蛋的時候不來。"""
    if not any(p.stage for p in state.pets):
        return None
    block, day = divmod(today.toordinal(), _EVERY)
    return GUESTS[block % len(GUESTS)] if day == random.Random(block).randrange(_EVERY) else None


def said(guest: Guest, wins: dict, rng: Any = random) -> str:
    """客人說的一句話；你贏過的遊戲，牠記得。"""
    from ..game_launcher import GAMES
    beaten = [name for name in guest.games if wins.get(name, 0) > 0]
    if beaten and rng.random() < .4:
        name = rng.choice(beaten)
        return f"{GAMES[name].name}你贏過 {wins[name]} 次，下次換我！"
    return rng.choice(guest.lines)


def look(guest: Guest) -> sprites.Look:
    """在休閒頁的小窩裡的樣子。"""
    return sprites.Look(catalog.ADULT, guest.variety, "happy", hat=guest.wear.get("hat", ""), acc=guest.wear.get("acc", ""))


def pose(guest: Guest) -> list:
    """照片裡的樣子（`album` 的格式）。"""
    return [catalog.ADULT, guest.variety, dict(guest.wear)]
