"""院區接駁車時刻表，和「下一班還有幾分鐘」。

班次照院方公告抄錄，只依時刻表推算，不是車子的實際位置。改時刻時改這裡，並更新 `CHECKED`。
來源：中國附醫官網「院區分區接駁」、市立醫院「總院線班次」圖、培德醫院「交通資訊」。
"""
from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import NamedTuple

#: 最後一次和院方公告核對的日期
CHECKED = date(2026, 12, 23)
OFFICIAL_PAGE = "https://www.cmuh.cmu.edu.tw/Contact/HospitalShuttle"
#: 週一到週六遇到的國定假日與補假（人事行政總處辦公日曆表）。院方公告沒寫這些日子開不開車，所以不列班次、請使用者確認。
_HOLIDAYS = {2026: "12/25", 2027: "1/1 2/4 2/5 2/6 2/7 2/8 2/9 2/10 2/28 3/1 4/4 4/5 4/6 4/30 5/1 6/9 9/15 9/28 10/10 10/11 10/25 12/24 12/25 12/31"}


def is_holiday(day: date) -> bool:
    return f"{day.month}/{day.day}" in _HOLIDAYS.get(day.year, "").split()


@dataclass(frozen=True)
class Way:
    """一個方向。`stops` 是沿途各站；`later` 是每一班到第二站以後的時間，院方沒公布時是空的。"""
    start: str
    end: str
    stops: tuple[str, ...]
    weekday: str
    saturday: str = ""
    sunday: str = ""
    staff: str = ""                 # 醫護專車的發車時間
    later: dict[str, str] = field(default_factory=dict)
    ride: int = 0                   # 從第一站到最後一站大約幾分鐘；院方沒有公布，是推估的（使用者 2026-12-24：不用很精確）

    def table(self, weekday: int) -> list[str]:
        """一般的星期幾有哪些班次；星期一是 0。"""
        return (self.saturday if weekday == 5 else self.sunday if weekday == 6 else self.weekday).split()

    def times(self, day: date) -> list[str]:
        return [] if is_holiday(day) else self.table(day.weekday())


@dataclass(frozen=True)
class Line:
    key: str
    name: str                       # 清單上的短名稱
    there: Way                      # 從總院出發
    back: Way                       # 回總院
    note: str = ""


class Departure(NamedTuple):
    at: datetime
    staff: bool
    last: bool                      # 當天最後一班


def _table(text: str) -> dict[str, str]:
    return {line.split()[0]: " ".join(line.split()[1:]) for line in text.strip().splitlines()}


_CITY_OUT = _table("""
07:30 07:35 07:48 08:05 08:10
08:30 08:35 08:44 09:00 09:05
09:20 09:25 09:37 09:45 09:50
10:10 10:15 10:27 10:35 10:45
10:50 10:55 11:09 11:20 11:25
12:20 12:25 12:37 12:55 13:00
12:45 12:50 13:02 13:15 13:20
13:35 13:40 13:50 14:00 14:05
14:20 14:25 14:38 14:45 14:50
15:15 15:20 15:33 15:45 15:50
16:10 16:15 16:29 16:50 16:55
17:10 17:15 17:30 17:50 17:55
18:10 18:15 18:30 18:50 19:00
""")
_CITY_BACK = _table("""
07:30 07:35 07:47 08:05 08:10
08:30 08:35 08:43 09:00 09:05
09:20 09:25 09:35 09:45 09:50
10:10 10:15 10:24 10:35 10:40
10:50 10:55 11:05 11:20 11:25
12:20 12:25 12:33 12:55 13:00
12:45 12:50 12:58 13:15 13:25
13:35 13:40 13:50 14:00 14:05
14:20 14:25 14:33 14:45 14:50
15:15 15:20 15:32 15:45 15:50
16:10 16:15 16:24 16:50 16:55
17:10 17:15 17:29 17:50 17:55
18:10 18:15 18:26 18:50 19:00
""")
_CITY_DAY = "07:30 08:30 09:20 10:10 10:50 12:45 13:35 14:20 15:15 16:10 17:10 18:10"
_CITY_SAT = "07:30 08:30 09:20 10:10 10:50 12:20"
_HALF = "07:30 08:00 08:30 09:00 09:30 10:00 10:30 11:00 "
_AFTER = "13:30 14:00 14:30 15:00 15:30 16:00 16:30 17:00 17:30 18:00"

LINES = (
    # 官網只寫首末班和每 10–25 分一班；逐班時間照兩端站牌的時刻表（使用者 2026 年 6、8 月拍的照片）
    Line("main", "急重症中心", Way(
        "總院", "急重症中心", ("立夫醫療大樓", "急重症大樓星巴克"),
        "07:30 07:40 07:55 08:05 08:20 08:30 08:45 08:55 09:10 09:20 09:35 09:45 10:00 10:10 10:25 10:35 10:50 11:00 11:10 "
        "11:20 11:30 11:40 12:00 12:20 12:50 13:10 13:30 13:40 13:55 14:05 14:20 14:30 14:45 14:55 15:10 15:20 "
        "15:35 15:45 16:00 16:10 16:25 16:35 16:50 17:00 17:15 17:25 17:40 17:50 18:10 18:30 18:50 19:15 19:40 20:05 20:30 "
        "20:55 21:20 21:45",
        "07:30 07:40 07:55 08:05 08:20 08:30 08:45 08:55 09:10 09:20 09:35 09:45 10:00 10:10 10:25 10:35 10:50 11:00 11:15 "
        "11:25 11:40 11:50 12:00 12:15",
        ride=4,
    ), Way(
        "急重症中心", "總院", ("急重症大樓門口", "第一醫療大樓", "眼耳鼻喉科大樓", "立夫醫療大樓"),
        "07:30 07:45 07:55 08:10 08:20 08:35 08:45 09:00 09:10 09:25 09:35 09:50 10:00 10:15 10:25 10:40 10:50 11:00 11:10 "
        "11:20 11:30 11:50 12:10 12:40 13:00 13:20 13:30 13:45 13:55 14:10 14:20 14:35 14:45 15:00 15:10 15:25 15:35 15:50 "
        "16:00 16:15 16:25 16:40 16:50 17:05 17:15 17:30 17:40 18:00 18:20 18:40 19:05 19:30 19:55 20:20 20:45 21:10 21:35 22:00",
        "07:30 07:45 07:55 08:10 08:20 08:35 08:45 09:00 09:10 09:25 09:35 09:50 10:00 10:15 10:25 10:40 10:50 11:05 11:15 "
        "11:30 11:40 11:55 12:05 12:15",
        ride=8,
    ), note="站牌拍攝於 2026/6 和 2026/8，\n如有不同，以現場為準。"),
    Line("city", "市立醫院", Way(
        "急重症中心", "市立醫院", ("急重症大樓門口", "第一醫療大樓", "太原火車站", "復健長照／產後護理", "老人醫療中心"),
        _CITY_DAY, _CITY_SAT, later=_CITY_OUT,
    ), Way(
        "市立醫院", "急重症中心", ("老人醫療中心", "復健長照／產後護理", "太原火車站", "第一醫療大樓", "急重症大樓星巴克"),
        _CITY_DAY, _CITY_SAT, later=_CITY_BACK,
    )),
    Line("research", "國際醫療教研（水湳質子）", Way(
        "急重症中心", "國際醫療教研", ("急重症中心大樓", "眼耳鼻喉科", "兒童醫院", "國際醫療教研服務中心"),
        _HALF + "11:30 12:30 " + _AFTER, _HALF + "11:30 12:00 12:30",
        ride=20,
    ), Way(
        "國際醫療教研", "急重症中心", ("國際醫療教研服務中心", "眼耳鼻喉科", "兒童醫院", "急重症中心大樓"),
        _HALF + "12:00 13:00 " + _AFTER, _HALF + "11:30 12:00 12:30",
        ride=20,
    )),
    Line("east", "東區分院", Way(
        "總院", "東區分院", ("兒童醫院大門口", "東區分院門口"),
        "08:15 08:50 09:30 10:10 10:50 13:10 13:45 15:00 16:00 17:00 18:15 19:30 20:30", "08:15 09:00 10:00 11:00",
        staff="08:15 13:45 18:15",
        ride=10,
    ), Way(
        "東區分院", "總院", ("東區分院門口", "急重症大樓一樓", "第一醫療大樓"),
        "08:30 09:10 09:50 10:30 12:10 12:50 13:30 14:30 15:30 16:30 17:30 19:00 20:00 21:10", "08:30 09:45 10:30 12:00",
        staff="12:00 12:10 21:10",
        ride=12,
    )),
    Line("asia", "亞大醫院", Way(
        "急重症中心", "亞大醫院", ("急重症中心大樓", "第一醫療大樓", "亞大醫院門口"),
        "07:10 07:40 09:15 11:20 12:55 16:00", "07:40 09:15 11:20", staff="07:40 12:55",
        ride=35,
    ), Way(
        "亞大醫院", "總院", ("亞大醫院門口", "急重症中心大樓", "第一醫療大樓"),
        "08:30 10:30 12:10 15:00 17:15", "08:30 10:30 12:10", staff="12:10",
        ride=35,
    )),
    Line("huisheng", "惠盛醫院（豐原）", Way(
        "總院", "惠盛醫院", ("第一醫療大樓門口", "惠盛醫院門口"), "07:50 11:30 13:20 16:40", "07:50 11:30",
        ride=35,
    ), Way(
        "惠盛醫院", "總院", ("惠盛醫院門口", "第一醫療大樓門口"), "08:30 12:30 14:10 17:30", "08:30 12:30",
        ride=35,
    )),
    Line("huihe", "惠和醫院（草屯）", Way(
        "總院", "惠和醫院", ("第一醫療大樓門口", "惠和醫院門口"), "07:50 11:30 13:25", "07:50 11:30",
        ride=40,
    ), Way(
        "惠和醫院", "總院", ("惠和醫院門口", "第一醫療大樓門口"), "08:40 12:20 17:30", "08:40 12:20",
        ride=40,
    )),
    Line("peide", "培德醫院（臺中監獄）", Way(
        "總院", "培德醫院", ("第一醫療大樓門口", "臺中監獄大門口"),
        "08:00 11:30 13:30 15:00 18:15 19:50", "08:00 16:30 19:50", "08:00 19:50",
        ride=20,
    ), Way(
        "培德醫院", "總院", ("臺中監獄大門口", "第一醫療大樓門口"),
        "08:50 12:00 14:00 17:00 19:00 20:40", "08:50 17:00 20:40", "08:50 20:40",
        ride=20,
    )),
)


_LOOK_AHEAD = 32             # 天。春節前一晚的末班車開走後，下一班在八天以後；只找八天的話主程式會打不開


def departures(way: Way, now: datetime) -> Iterator[Departure]:
    """從現在起的每一班，今天沒有了就接著明天、後天。開車的那一分鐘內還算這一班。"""
    this_minute, staff = now.replace(second=0, microsecond=0), way.staff.split()
    for ahead in range(_LOOK_AHEAD):
        day = (now + timedelta(days=ahead)).date()
        times = way.times(day)
        for text in times:
            at = datetime.combine(day, time.fromisoformat(text))
            if at >= this_minute:
                yield Departure(at, text in staff, text == times[-1])


class Ride(NamedTuple):
    at: datetime                    # 幾點開的車
    part: float                     # 開到整條線的幾成，各站平均分配
    left: int                       # 大約再幾分鐘到最後一站


def on_the_way(way: Way, now: datetime) -> Ride | None:
    """已經開走、還沒到最後一站的那一班（有兩班時是後開的）；依時刻表和推估的車程算，不是車子的實際位置。"""
    for text in reversed(way.times(now.date())):
        at = datetime.combine(now.date(), time.fromisoformat(text))
        gone = (now - at).total_seconds() / 60
        if gone < 0:
            continue
        later = [datetime.combine(now.date(), time.fromisoformat(one)) for one in way.later.get(text, "").split()]
        marks = [0.0, *((one - at).total_seconds() / 60 for one in later)] if later else [
            way.ride * n / (len(way.stops) - 1) for n in range(len(way.stops))]
        if gone >= marks[-1]:
            return None
        n = next(n for n, mark in enumerate(marks) if mark > gone)
        part = (n - 1 + (gone - marks[n - 1]) / (marks[n] - marks[n - 1])) / (len(marks) - 1)
        return Ride(at, part, math.ceil(marks[-1] - gone))
    return None


def minutes_left(at: datetime, now: datetime) -> int:
    """剩下幾分鐘，不足一分鐘的捨去：寧可少說，不要讓人以為還來得及。"""
    return max(0, int((at - now).total_seconds() // 60))


def arrivals(way: Way, at: datetime) -> list[str]:
    """這一班到各站的時間；院方沒公布的是空字串。"""
    start = f"{at:%H:%M}"
    later = way.later.get(start, "").split()
    return [start, *(later or [""] * (len(way.stops) - 1))]
