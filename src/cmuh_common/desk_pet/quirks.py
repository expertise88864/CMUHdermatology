"""每一隻自己的小秘密：最愛的點心、玩具、位子、睡相、老毛病、怕什麼、最想再去哪裡、自己的絕招（使用者 2026-12-30）。

一開始不說，牠做出來你看到了才寫進牠的小檔案。答案由編號和生日決定，一輩子不變，所以下面每一排的內容和順序
都不能再改（改了，養了很久的那一隻會突然換口味）；存檔只記哪一天知道的。不影響長大、親密度和收集。純函式。
"""
from __future__ import annotations

import zlib
from datetime import date, datetime
from typing import Any, NamedTuple


class Kind(NamedTuple):
    id: str
    name: str                                               # 小檔案上那一行
    hint: str                                               # 還不知道的時候寫怎麼看得出來
    said: str                                               # 發現的那一刻牠說的
    later: str                                              # 知道以後偶爾提起
    options: dict[str, str]


KINDS = (
    Kind("snack", "最愛的點心", "沒開診的時候給牠點心，口味每次不一樣", "{thing}！這個我最愛", "{thing}是我心裡的第一名",
         {"snack": "原味餅乾", "snack:choco": "巧克力餅乾", "snack:matcha": "抹茶餅乾", "snack:berry": "草莓餅乾", "snack:cheese": "起司餅乾", "snack:pumpkin": "南瓜餅乾"}),
    Kind("toy", "最愛的玩具", "多陪牠玩幾種不同的", "就是這個！我最愛{thing}", "如果只能玩一種，我選{thing}",
         {"ball": "丟球", "frisbee": "飛盤", "bubble": "吹泡泡", "wand": "逗貓棒", "hands": "猜拳", "tug": "拔河", "stack": "頭頂疊疊樂", "cups": "猜杯子"}),
    Kind("spot", "小窩裡最愛的位子", "打開小窩，看牠自己走去哪裡", "這裡是我的老位子", "小窩裡我最愛{thing}那邊",
         {"rug": "圓地毯", "cushion": "坐墊", "bed": "小床", "plant": "盆栽", "window": "圓窗", "tank": "魚缸", "balls": "球池", "player": "唱片機"}),
    Kind("sleep", "睡相", "牠睡著的時候看一眼，或按右鍵叫牠睡覺", "被你看到我怎麼睡了", "我都是{thing}，這樣最好睡",
         {"curl": "捲成一圈睡", "loaf": "趴著睡", "belly": "肚子朝天睡", "sit": "坐著睡"}),
    Kind("habit", "老毛病", "沒看診的時候，看牠一個人在做什麼", "又來了，我就是愛{thing}", "聽說我很愛{thing}，是真的",
         {"look": "東張西望", "tilt": "歪頭", "yawn": "打呵欠", "stretch": "伸懶腰", "wash": "洗臉", "hop": "原地跳", "tail": "追自己的尾巴", "tumble": "翻跟斗",
          "belly": "翻肚子", "sniff": "到處聞", "reach": "伸長脖子往上看", "hum": "哼歌"}),
    Kind("fear", "有點怕", "偶爾會遇到，看牠躲什麼", "我有點怕{thing}…", "{thing}我還是有點怕，不要跟別人說",
         {"dust": "會動的灰塵", "butterfly": "蝴蝶", "balloon": "氣球", "bell": "鈴鐺", "mirror": "鏡子", "umbrella": "打開的雨傘", "yarn": "毛線球", "leaf": "掉下來的葉子"}),
    Kind("place", "最想再去的地方", "等牠旅行回來，聽牠說", "我又去了{thing}，那裡我最喜歡", "{thing}去幾次都不會膩",
         {"scalp": "頭皮森林", "tzone": "T 字平原", "lash": "睫毛海岸", "ear": "耳後小路"}),
    Kind("trick", "自己的絕招", "多教牠幾招，有一招牠會自己加個收尾", "這一招是我自己的絕招！", "我的絕招是{thing}，要不要看",
         {"stand": "站起來", "jump": "跳起來", "down": "趴下", "spin": "轉圈圈", "wave": "揮揮手", "up": "萬歲", "roll": "打滾", "nod": "點點頭",
          "belly": "翻肚子", "curl": "裝睡", "walk": "兩腳走路", "shy": "躲貓貓"}),
)
KIND = {k.id: k for k in KINDS}
FLAVOURS = tuple(KIND["snack"].options)
FEAR_ODDS = .03                                             # 每個小動作有多少機會是被嚇一跳
HABIT_ODDS = .3                                             # 每個小動作有多少機會是牠的老毛病


def of(pet: Any, kind: str) -> str:
    """牠的答案（代號）。"""
    options = tuple(KIND[kind].options)
    return options[zlib.crc32(f"{kind}|{pet.laid_on}|{pet.id}".encode()) % len(options)]


def text(pet: Any, kind: str) -> str:
    return KIND[kind].options[of(pet, kind)]


def find(pet: Any, kind: str, today: date) -> str:
    """第一次看到：記下是哪一天，回傳牠說的話；早就知道的是空的。"""
    if kind in pet.found:
        return ""
    pet.found[kind] = today.isoformat()
    return KIND[kind].said.format(thing=text(pet, kind))


def later(pet: Any, kind: str) -> str:
    return KIND[kind].later.format(thing=text(pet, kind))


def clean(data: Any) -> dict[str, str]:
    """讀檔：看不懂的丟掉。"""
    out = {}
    for kind, day in data.items() if isinstance(data, dict) else ():
        try:
            if kind in KIND:
                out[kind] = date.fromisoformat(str(day)).isoformat()
        except ValueError:
            continue
    return out


def served(now: datetime, slot: int) -> str:
    """這一節的點心是哪一種口味：每一節換一種，兩天輪完一圈。"""
    return FLAVOURS[(now.toordinal() * 3 + slot) % len(FLAVOURS)]
