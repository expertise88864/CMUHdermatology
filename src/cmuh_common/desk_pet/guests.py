"""朋友來小窩作客：牌友阿急、老穩、小算，和旅行時認識的本地蟎。不碰 Tk。

看日期決定，每三天有一天有客人。一個地方帶回來的東西夠多（`_KNOWN`），那裡的朋友就會開始來。第一次遇到會留一張照片；
每次來都帶一樣小東西（`keepsakes.GIFTS`，依序，送完為止）。那天沒開小窩也沒關係，東西會放在門口，下次打開就看得到。
客人不是你的小蟎：不會餓、不算進圖鑑，也不會留在存檔裡（只有照片和禮物會）。
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any, NamedTuple

from . import catalog, keepsakes, sprites


class Guest(NamedTuple):
    id: str
    name: str
    variety: str
    wear: dict[str, Any]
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
LOCALS = (                          # 旅行認識的：代號就是牠住的地方
    Guest("scalp", "阿捲", "cow", {"hat": "beanie"}, "lively", (), ("你家地板好平，都沒有樹根", "森林最近比較密，我走了三天", "（頭上還黏著一片雪）", "我爬上書架可以嗎")),
    Guest("tzone", "滑滑", "gold", {"acc": "shades"}, "glutton", (), ("我是滑進來的，門口有點油", "這裡不反光，好不習慣", "（在地毯上擦了擦腳）", "中午要不要一起去平原")),
    Guest("lash", "眨眨", "grape", {"hat": "bow"}, "cuddly", (), ("你家沒有浪耶", "我每四秒要抱一下東西，不好意思", "（眨眼）", "海邊的日出下次一起看")),
    Guest("ear", "小聲", "sesame", {"hat": "bunny"}, "shy", (), ("（很小聲）你好", "你們平常說的我都聽得到。都是好話", "這裡好安靜，我喜歡", "噓，地毯在唱歌")),
    Guest("alar", "哈啾", "mint", {"acc": "mask"}, "curious", (), ("哈…沒事", "一出門就遇到大風", "你家的灰塵很客氣", "（手上拿著一朵面紙）")),
    Guest("armpit", "阿蒸", "strawberry", {"cloth": "hoodie"}, "sleepy", (), ("外面好冷，你們怎麼受得了", "我帶了一點熱氣來", "先說，我洗過了", "（頭上還有一條毛巾）")),
    Guest("hand", "沙沙", "cream", {"hat": "straw"}, "curious", (), ("我住手腕。沙漠我只負責帶路", "你家好潤", "可以借我一點乳霜嗎", "（抖了抖腳上的沙）")),
    Guest("nail", "亮亮", "rainbow", {"acc": "bowtie"}, "shy", (), ("先不要碰我，還沒乾", "這個顏色是昨天擦的，好看嗎", "你家沒有邊邊，很安全", "（對著窗戶照了一下）")),
    Guest("navel", "圓圓", "brevis", {}, "sleepy", (), ("我家是圓的，你家有角耶", "有沒有聽到咕嚕", "坐下來就不想走了", "棉絮我洗過了，可以摸")),
    Guest("sole", "老腳", "cocoa", {"feet": "slipper"}, "glutton", (), ("走了好久，先讓我坐一下", "你家的地好軟。喔，是地毯", "鞋子放門口，我知道", "路是走出來的，我是被踩出來的")),
)
LOCAL = {g.id: g for g in LOCALS}
_EVERY = 3
_KNOWN = 8                          # 那個地方帶回來幾樣以後，那裡的朋友會來
_DOORSTEP = 3                       # 好幾天沒開，門口最多放幾樣；其他的下次來再帶


def person(who: str) -> Guest:
    return BY_ID.get(who) or LOCAL[who]


def friends(state: Any) -> list[Guest]:
    """會來作客的：三位牌友，加上已經熟的地方的朋友。"""
    return [*GUESTS, *(g for g in LOCALS if brought(state, g.id) >= _KNOWN)]


def brought(state: Any, place: str) -> int:
    """那個地方已經帶回來幾樣。"""
    from . import trips                                     # `trips` 經過 `album` 會用到這裡
    return trips.total(place) - trips.left_there(state.trips, place)


def visiting(state: Any, today: date) -> Guest | None:
    """今天來的是誰；家裡只有蛋的時候不來。"""
    if not any(p.stage for p in state.pets):
        return None
    block, day = divmod(today.toordinal(), _EVERY)
    known = friends(state)
    return known[block % len(known)] if day == random.Random(block).randrange(_EVERY) else None


class Arrival(NamedTuple):
    guest: Guest
    gift: keepsakes.Gift
    day: str


def bring(state: Any, today: date) -> list[Arrival]:
    """上次看過之後朋友帶來的東西，收進小窩；同一天只算一次。"""
    book = state.trips
    if book["door"] >= today.isoformat():
        return []
    first = date.fromisoformat(book["door"]) + timedelta(days=1) if book["door"] else today
    out: list[Arrival] = []
    for ahead in range(min(90, (today - first).days) + 1):
        day = today - timedelta(days=min(90, (today - first).days) - ahead)
        guest = visiting(state, day)
        gift = next((g for g in keepsakes.GIFTS[guest.id] if g.id not in book["gifts"]), None) if guest and len(out) < _DOORSTEP else None
        if guest and gift:
            book["gifts"][gift.id] = day.isoformat()
            out.append(Arrival(guest, gift, day.isoformat()))
    book["door"] = today.isoformat()
    return out


_WON = ("上次{game}你贏了，我回去想了好幾天", "上次{game}輸給你，那一步我記到現在", "{game}你上次贏得漂亮，再比一次？")
_LOST = ("上次{game}是我贏喔，要不要扳回來？", "{game}上次我運氣好，你差一點點", "上次{game}贏了你，我請你吃點心")


def said(guest: Guest, wins: dict, rng: Any = random, last: dict[str, str] | None = None) -> str:
    """客人說的一句話；你贏過的遊戲、上一次誰贏（`game_records.lasts`），牠都記得。"""
    from ..game_launcher import GAMES
    if last and rng.random() < .4:
        name = rng.choice(sorted(last))
        return rng.choice(_WON if last[name] == "win" else _LOST).format(game=GAMES[name].name)
    beaten = [name for name in guest.games if wins.get(name, 0) > 0]
    if beaten and rng.random() < .4:
        name = rng.choice(beaten)
        return f"{GAMES[name].name}你贏過 {wins[name]} 次，下次換我！"
    return rng.choice(guest.lines)


def look(guest: Guest) -> sprites.Look:
    """在休閒頁的小窩裡的樣子。"""
    return sprites.Look(catalog.ADULT, guest.variety, "happy", **guest.wear)


def pose(guest: Guest) -> list:
    """照片裡的樣子（`album` 的格式）。"""
    return [catalog.ADULT, guest.variety, dict(guest.wear)]
