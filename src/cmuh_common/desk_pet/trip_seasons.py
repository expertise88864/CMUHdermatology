"""同一個地方，換個季節再去（使用者 2026-12-28 原則同意）：十個地方各挑兩張看得到天空的明信片，春夏秋冬各有一種樣子和一句話。

只看今天幾月，不連網路。哪一季去就帶回哪一季的，錯過明年還有。圖鑑的總數不變：原本那一張照樣算有，
季節的樣子另外記在 `trips["seasons"]`，帶回來才看得到，沒帶回來的不會留空格。畫在 `trip_season_art`。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any, NamedTuple

SEASONS = {"spring": "春天", "summer": "夏天", "autumn": "秋天", "winter": "冬天"}
_MONTH = {3: "spring", 4: "spring", 5: "spring", 6: "summer", 7: "summer", 8: "summer", 9: "summer", 10: "autumn", 11: "autumn"}
FIRST = .5                                                  # 第一次去就遇到季節樣子的機會；再去一次、還沒有這一季的，一定是


class View(NamedTuple):
    card: str
    air: str                                                # 天氣：`trip_season_art.AIRS`
    line: str


VIEWS: dict[str, tuple[View, View, View, View]] = {        # 春、夏、秋、冬
    "scalp": (View("gate", "petals", "花瓣是從別的地方飄來的。我收了三片，要帶回家。"), View("top", "storm", "下午準時下大雨。我在最高的地方，有點後悔。"),
              View("gate", "leaves", "入口多了一堆葉子。我每一片都踩了。"), View("top", "snow", "樹頂積了一點白。遠遠的耳朵也戴了一頂白帽子。")),
    "tzone": (View("spring", "drizzle", "下著毛毛雨泡溫泉。頭涼涼的，肚子熱熱的。"), View("mine", "sun", "太陽好大。今天礦坑不開工，大家都在洞裡乘涼。"),
              View("mine", "moon", "月亮很圓。洞口剛好可以坐著看。"), View("spring", "snow", "外面好冷，溫泉好熱。我不想起來。")),
    "lash": (View("palm", "petals", "在樹下睡了一覺，醒來身上蓋了一層花瓣。"), View("fishing", "sun", "雲堆得好高。魚沒有來，我曬黑了一點。"),
             View("fishing", "leaves", "釣到一片葉子。比棉絮再高級一點。"), View("palm", "stars", "海風很冷，星星很多。我數到三就睡著了。")),
    "ear": (View("path", "drizzle", "小路濕濕的。走慢一點，聽得到雨打在山上。"), View("shell", "storm", "打雷了。貝殼裡面的海比較安靜，借我躲一下。"),
            View("path", "leaves", "路上鋪滿葉子，走起來沙沙的。"), View("shell", "snow", "山頂白白的，看起來很冷。我想把圍巾借它一半。")),
    "alar": (View("cave", "petals", "花瓣飄到洞口，又被吹出來。來回七次。"), View("fall", "sun", "好熱。大家排隊來沖水。"),
             View("cave", "leaves", "山洞打了一個噴嚏，葉子全部重新排過。"), View("fall", "stars", "晚上好冷，瀑布還沒有下班。辛苦了。")),
    "armpit": (View("roll", "drizzle", "外面下毛毛雨。這裡本來就是濕的，沒有差。"), View("steam", "storm", "天上轟隆隆，水裡咕嚕嚕。分不出是誰的聲音。"),
               View("steam", "moon", "泡在水裡看月亮。誰也沒有說話。"), View("roll", "snow", "外面在下雪，這裡還是溫溫的。大家都搬來過冬。")),
    "hand": (View("desert", "petals", "沙漠開花了。走近一看，是風帶來的。"), View("callus", "sun", "中午的小鎮沒有人。大家都在等太陽下山。"),
             View("desert", "moon", "沙漠的晚上，月亮特別大。點心已經吃完了。"), View("callus", "snow", "小鎮的早上白白的。每一家都還沒起床。")),
    "nail": (View("cliff", "drizzle", "懸崖濕濕的，更透明了。我用趴的過去。"), View("ruler", "storm", "旗子被風吹得啪啪響。線還在，我檢查過了。"),
             View("ruler", "leaves", "一片葉子停在我刻的線上。就當作是記號。"), View("cliff", "stars", "在懸崖邊看星星。好冷，想把手插口袋。我沒有口袋。")),
    "navel": (View("lake", "petals", "湖上漂著花瓣，繞了一圈又回來。"), View("island", "storm", "雨好大。棉絮會吸水，島變胖了一點。"),
              View("lake", "moon", "湖裡一個月亮，天上一個月亮。我喜歡近的那個。"), View("island", "snow", "雪掉進湖裡就不見了。我等了好久，才接到一片。")),
    "sole": (View("south", "petals", "這裡是最南邊，春天第一個到。"), View("beach", "sun", "海灘好熱鬧。我佔到一把傘，很小，剛剛好。"),
             View("south", "leaves", "葉子飛到這裡就不走了。再過去也沒有路了。"), View("beach", "stars", "冬天的海灘沒有人，五座山擠在一起。墨鏡忘了拿下來。")),
}
VIEW: dict[str, View] = {f"{v.card}:{season}": v for rows in VIEWS.values() for season, v in zip(SEASONS, rows, strict=True)}


def season(today: date) -> str:
    return _MONTH.get(today.month, "winter")


def view(card: str, which: str) -> View | None:
    return VIEW.get(f"{card}:{which}")


def missing(trips: dict[str, Any], card: str, today: date) -> bool:
    """這張明信片有今天這一季的樣子，而且還沒帶回來過。"""
    key = f"{card}:{season(today)}"
    return key in VIEW and key not in trips["seasons"]


def bring(trips: dict[str, Any], card: str, again: bool, today: date, rng: random.Random) -> str:
    """這一次帶回來的是哪一季的樣子；空的是平常那一張。會記下來。"""
    now = season(today)
    if view(card, now) is None or not (again and missing(trips, card, today)) and rng.random() >= FIRST:
        return ""
    trips["seasons"][f"{card}:{now}"] = today.isoformat()
    return now


def had(trips: dict[str, Any], card: str) -> list[tuple[str, str]]:
    """這張帶回來過哪幾季：（季節, 哪一天），照春夏秋冬排。"""
    return [(s, trips["seasons"][f"{card}:{s}"]) for s in SEASONS if f"{card}:{s}" in trips["seasons"]]


def title(name: str, which: str) -> str:
    return f"{name}・{SEASONS[which]}" if which else name
