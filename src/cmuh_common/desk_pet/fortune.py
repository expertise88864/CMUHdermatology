# -*- coding: utf-8 -*-
"""今日運勢(2026-12-04 使用者定案):小蟎幫你抽一支籤。

- 早診、午診、夜診各自動跳一次(早上上班和下午上班的人不一樣,下午的人也抽得到)。
- 右鍵「再抽一支」隨時可以再抽,每次都是新的一支。
只有正面打氣與輕鬆的小建議,沒有「凶」,也不含任何醫療內容。
自動跳的那支:同一台電腦、同一天、同一節固定(日期 + 這台電腦自己的亂數種子 + 節次)。
節日當天自動跳的一定是大吉。純函式,可單元測試。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date

# (籤, 權重)── 全部是好籤
RANKS = (("大吉", 2), ("中吉", 3), ("小吉", 3), ("吉", 3), ("末吉", 1))

MESSAGES = (
    "今天的病歷會寫得特別順。",
    "遇到的病人都很好溝通。",
    "會有人對你說謝謝。",
    "午餐會吃到想吃的東西。",
    "今天的電腦特別聽話。",
    "看診節奏剛剛好，不急不趕。",
    "會發現一個小小的好消息。",
    "同事會幫你一個忙。",
    "今天適合把一件拖很久的小事做完。",
    "你的耐心會被看見。",
    "今天的咖啡特別好喝。",
    "會有一個讓你笑出來的瞬間。",
    "做的決定都很穩。",
    "下診的時候心情會很好。",
    "今天說的話都很溫暖。",
    "遇到難題時，答案會自己冒出來。",
    "今天的你比昨天更從容。",
    "會收到一個好吃的點心。",
    "電梯會剛好在你要搭的時候來。",
    "今天的努力，明天會看到回報。",
    "適合學一個新東西，會記得很牢。",
    "有人正在偷偷佩服你。",
    "今天的小失誤都能輕鬆補救。",
    "你的笑容會讓診間變亮。",
    "今天適合對自己好一點。",
    "會和一個好久不見的人聊上天。",
    "下班路上會看到漂亮的天空。",
    "今天的你，效率滿分。",
    "會有一段剛好安靜的空檔可以喘口氣。",
    "身邊的人都在替你加油。",
)

LUCKY_ITEMS = ("藍色原子筆", "保溫杯", "便利貼", "護唇膏", "小餅乾", "手機充電線", "皮膚鏡",
               "酒精棉片", "印章", "暖暖包", "髮夾", "筆燈", "巧克力", "書籤", "耳機", "零錢包")
LUCKY_COLORS = ("珊瑚粉", "薄荷綠", "天空藍", "奶茶色", "檸檬黃", "薰衣草紫", "蜜桃橘", "抹茶綠",
                "雲朵白", "可可棕")
TIPS = ("多喝一杯水", "午餐吃熱的", "看診空檔伸個懶腰", "跟同事說聲謝謝", "下診後看看窗外",
        "今天早點睡", "給自己五分鐘發呆", "走一層樓梯", "對鏡子笑一下", "把桌面整理一下",
        "肩膀放鬆、深呼吸三次", "聽一首喜歡的歌", "傳個訊息給家人", "吃一份水果")


@dataclass(frozen=True)
class Fortune:
    rank: str
    message: str
    item: str
    color: str
    tip: str


def draw(day: date, salt: int, holiday: str = "", key: str = "") -> Fortune:
    """抽籤:同一台電腦(salt)、同一天、同一個 key(例如哪一節)結果固定。

    holiday = 今天是哪個節日(名稱),當天一定大吉。「再抽一支」用不同的 key 就是新的一支。"""
    rng = random.Random(f"{day.isoformat()}|{int(salt)}|{key}")
    names = [r for r, _w in RANKS]
    weights = [w for _r, w in RANKS]
    rank = rng.choices(names, weights=weights)[0]
    msg = rng.choice(MESSAGES)
    item, color, tip = rng.choice(LUCKY_ITEMS), rng.choice(LUCKY_COLORS), rng.choice(TIPS)
    if holiday:
        rank, msg = "大吉", f"{holiday}快樂！今天一切都順順的。"
    return Fortune(rank, msg, item, color, tip)


def new_salt(rng: random.Random) -> int:
    return rng.randrange(1, 1 << 30)
