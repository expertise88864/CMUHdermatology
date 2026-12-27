# -*- coding: utf-8 -*-
"""小蟎會說的話(2026-12-04 使用者定案:親密度越高、說的話越多,會叫你的稱呼)。

只有閒聊、打招呼、提醒喝水伸展這類輕鬆的話,不含任何醫療內容。純函式,可單元測試。
"""
from __future__ import annotations

from datetime import datetime, time
from typing import Optional

# 親密度門檻:Lv1..Lv5
BOND_LEVELS = (0, 15, 40, 80, 140)
RECENT = 18                                  # 最近說過的幾句不重複（Lv1 也有二十幾句）

_LINES = {
    1: ("嗨～", "我在這裡喔", "（伸懶腰）", "今天也要加油", "（東張西望）", "這裡的地板很平", "剛剛那個聲音是什麼？", "（數自己的腳）",
        "八隻腳，都在", "我沒有在偷懶，我在想事情", "桌面好大", "（試著吹口哨）", "今天的游標走得很快", "這個角落是我的", "（假裝在忙）"),
    2: ("{name}今天也很努力喔", "喝口水吧～", "動一動肩膀～", "眼睛休息一下", "嘿嘿", "我學會倒著走了，不表演", "我把被子摺好了。算是摺好了",
        "我有一個計畫。還沒想好", "剛剛滑了一跤，沒有人看到吧", "（把灰塵推到旁邊）", "我會背注音了，到ㄆ", "那扇窗戶關掉了，視野變好了",
        "我想養一隻比我小的", "（跟自己的影子玩）", "今天的皮脂有一點堅果味"),
    3: ("{owner}辛苦了！", "最喜歡{owner}了", "等等一起跳舞？", "{owner}要記得吃飯喔", "（蹭蹭）", "我幫你看著這個角落", "{owner}打字的聲音很好聽",
        "你剛剛嘆氣了，我也嘆一個", "我把好的位置留給你了", "有什麼事可以跟我說，我不懂但是會點頭", "今天換我罩你", "（把一顆小石頭推給你）",
        "你的字我看不懂，但是很整齊", "我跟鄰居介紹過你了", "你忙，我看著"),
    4: ("{owner}今天也很棒！", "我會乖乖等你", "有{owner}在就安心", "要不要摸摸我？", "我偷偷練了一個動作，還不能看", "你笑了，我有看到",
        "我記得你喜歡哪一邊，我就站那一邊", "鄰居問你是不是很兇，我說沒有", "今天不管怎樣，都有我一隻", "你累的時候，我就走慢一點",
        "（把被子分你一半）", "我把今天記起來了"),
    5: ("能遇到{owner}真好", "{owner}是我最重要的人", "（開心地轉圈）", "一直在一起喔", "我有一個祕密。算了，你應該早就知道了",
        "我們兩個，不用說話也可以", "你去哪裡，我都認得你的游標", "以前我覺得世界是一個毛囊，現在多了一張桌子", "（靠過來，什麼都沒說）",
        "如果我寫自傳，你在第一頁"),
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


def _time_lines(now: datetime) -> tuple:
    t = now.time()
    lines: tuple = ()
    if t < time(10, 30):
        lines = "早安！", "早上的光從左邊來", "我比你早起五分鐘", "（還有一半在睡）"
    elif time(11, 45) <= t < time(13, 15):
        lines = "午餐吃了嗎？", "聞到便當的味道", "午睡十分鐘，我幫你數", "中午的走廊好熱鬧"
    elif time(15, 0) <= t < time(16, 30):
        lines = "下午茶時間，我只是說說", "下午的時間走得比較慢", "（打了一個很小的呵欠）"
    elif t >= time(21, 0):
        lines = "{owner}早點休息喔", "外面都暗了", "今天到這裡就很好了"
    if now.weekday() == 0 and t < time(12, 0):
        lines += ("星期一，慢慢來",)
    elif now.weekday() == 4 and t >= time(13, 0):
        lines += ("星期五了耶",)
    return lines


def pick_line(points: int, now: datetime, owner: str, name: str, rng, extra: tuple = (), recent: Optional[list] = None) -> str:
    """隨口說一句話:親密度等級以下的句子都可能出現,偶爾說跟時間有關的話。`recent` 是最近說過的，會避開並記下這一句。"""
    lv = bond_level(points)
    pool = [line for level in range(1, lv + 1) for line in _LINES[level]] + list(extra)       # extra 是性格的口頭禪
    said = recent if recent is not None else []
    timely = [line for line in _time_lines(now) if line not in said]
    if timely and rng.random() < .25:
        pool = timely
    line = rng.choice([line for line in pool if line not in said] or pool)
    if recent is not None:
        recent.append(line)
        del recent[:-RECENT]
    return line.format(owner=owner or "醫師", name=name)


def session_end_line(label: str, owner: str) -> str:
    return f"{label}結束了，{owner or '醫師'}辛苦了！"
