# -*- coding: utf-8 -*-
"""節日判斷。國曆節日固定日期;農曆節日（春節、元宵、端午、中秋）用內建對照表。

對照表涵蓋 2026–2036（2026/2027/2028/2036 已與公開節日表核對）。超出範圍的年份
農曆節日就不出現（國曆節日照常），不會猜錯日期;到時把表往後補即可。
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

# 年 → （農曆正月初一， 五月初五， 八月十五）
_LUNAR = {
    2026: (date(2026, 2, 17), date(2026, 6, 19), date(2026, 9, 25)),
    2027: (date(2027, 2, 6), date(2027, 6, 9), date(2027, 9, 15)),
    2028: (date(2028, 1, 26), date(2028, 5, 28), date(2028, 10, 3)),
    2029: (date(2029, 2, 13), date(2029, 6, 16), date(2029, 9, 22)),
    2030: (date(2030, 2, 3), date(2030, 6, 5), date(2030, 9, 12)),
    2031: (date(2031, 1, 23), date(2031, 6, 24), date(2031, 10, 1)),
    2032: (date(2032, 2, 11), date(2032, 6, 12), date(2032, 9, 19)),
    2033: (date(2033, 1, 31), date(2033, 6, 1), date(2033, 9, 8)),
    2034: (date(2034, 2, 19), date(2034, 6, 20), date(2034, 9, 27)),
    2035: (date(2035, 2, 8), date(2035, 6, 10), date(2035, 9, 16)),
    2036: (date(2036, 1, 28), date(2036, 5, 30), date(2036, 10, 4)),
}


LEAD_DAYS = 7                  # 節日前一週就開始(使用者定案 2026-12-04)
EGG_CHANCE = 0.5               # 節日期間生的蛋,有一半機率是節日蛋
# 節日 → 節日蛋品種
FESTIVAL_EGG = {"cny": "redpacket", "lantern": "lanternmite", "val": "heartmite",
                "dragon": "zongmite", "moon": "moonmite", "hallo": "ghost", "xmas": "snow"}


def _days(year: int) -> list:
    """這一年各節日的 (id, 節日開始那天, 節日最後一天)。"""
    out = []
    info = _LUNAR.get(year)
    if info is not None:
        ny, dragon, moon = info
        out += [("cny", ny - timedelta(days=1), ny + timedelta(days=5)),   # 除夕到初五
                ("lantern", ny + timedelta(days=14), ny + timedelta(days=14)),
                ("dragon", dragon, dragon), ("moon", moon, moon)]
    out += [("val", date(year, 2, 14), date(year, 2, 14)),
            ("hallo", date(year, 10, 31), date(year, 10, 31)),
            ("xmas", date(year, 12, 24), date(year, 12, 25))]
    return out


def holiday_info(d: date) -> tuple:
    """(節日 id, 是不是節日當天) —— 節日前一週到節日最後一天都算節日期間;不是回 (None, False)。

    期間重疊時(例如春節、元宵、情人節很近)取比較快到的那一個。"""
    best = None
    for year in (d.year, d.year + 1):
        for hid, first, last in _days(year):
            if first - timedelta(days=LEAD_DAYS) <= d <= last:
                if best is None or last < best[2]:
                    best = (hid, first, last)
    if best is None:
        return None, False
    return best[0], best[1] <= d <= best[2]


def active_holiday(d: date) -> Optional[str]:
    """這一天在哪個節日期間(含前一週);不是回 None。服裝、食物、解鎖都看這個。"""
    return holiday_info(d)[0]


def egg_festival(d: date, rng=None) -> Optional[str]:
    """節日期間(含前一週)生下的蛋,有 EGG_CHANCE 機率是節日蛋 → 品種 id;否則 None。"""
    hid = active_holiday(d)
    if hid is None:
        return None
    if rng is not None and rng.random() >= EGG_CHANCE:
        return None
    return FESTIVAL_EGG.get(hid)


def is_winter(d: date) -> bool:
    return d.month in (12, 1, 2)


def is_anniversary(hatched_on: str, d: date) -> bool:
    """孵化滿 N 年（N≥1）的那一天。2/29 孵化的，平年在 2/28 過。"""
    try:
        y, m, dd = (int(p) for p in str(hatched_on).split("-"))
    except (TypeError, ValueError):
        return False
    if d.year <= y:
        return False
    if (m, dd) == (2, 29):
        try:
            date(d.year, 2, 29)
        except ValueError:
            return (d.month, d.day) == (2, 28)
    return (d.month, d.day) == (m, dd)
