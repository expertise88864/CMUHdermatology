"""小蟎的旅行：看診時出門，看完診帶一樣東西回來（使用者 2026-12-27）。純規則，不碰 Tk；時間和亂數由外面給。

沒有期限、沒有連續天數、不看會少什麼：帶回來的東西一直放著（最多三件，再多就直接收進圖鑑）。
牠提到的「你」都是這台電腦上真的發生過的事，只記次數和時間，不碰病人資料，也不上傳。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any, NamedTuple

from . import album, keepsakes, trip_book, trip_seasons
from .meals import SLOT_LABEL

WAITING = 3                                                 # 還沒看的最多放幾件
ALONE_AWAY = 90 * 60.0                                      # 沒填診間的電腦：開著這麼久算出門一次
ALONE_MOST = 2                                              # 那樣一天最多幾次
_ODDS = (("card", .46), ("thing", .24), ("story", .27), ("rare", .03))
_NEW = 4.0                                                  # 沒拿過的機會是拿過的幾倍
_FRESH = .85                                                # 這一種都看過了：多半改帶沒看過的
_ENDS = 40                                                  # 記得最近幾節是幾點看完的
_LISTENS = .6                                               # 建議去哪裡時，牠聽話的機會

_FAVOURITE = {                                              # 各性格愛去的地方；開放了的都算
    "cuddly": ("ear", "hand"), "glutton": ("tzone", "alar"), "lively": ("scalp", "sole"), "sleepy": ("lash", "navel"), "shy": ("ear", "armpit"), "curious": ("lash", "nail")}
BACK = {                                                    # 回來的第一句，看性格
    "cuddly": ("我帶了一個給你", "這個我抱著回來的", "回來了，先抱一下再看", "我選了最好的那一個給你", "路上我一直抱緊緊"),
    "glutton": ("本來有三個，路上變一個了", "有點像吃的，我先忍住了", "我舔過了，不能吃，送你", "回來了，有沒有剩一口", "便當吃完了，東西有留著"),
    "lively": ("我跑了兩圈！第二圈是因為迷路", "我用跑的回來的！", "我回來了！差點跑過頭", "一路都沒有停，除了綁鞋帶", "還有力氣，要不要再去一次"),
    "sleepy": ("到了以後就睡著了…風景應該不錯", "帶了這個。先讓我坐一下", "我有走到，也有走回來，真的", "路上睡了三次，都很好睡", "放這裡了…我瞇一下"),
    "shy": ("…放這裡了，你等一下再看", "…沒有去哪裡啦", "…我回來了，小聲一點", "…這個，給你，不用謝", "路上沒有跟誰說話，很好"),
    "curious": ("我研究過了，還是不知道這是什麼", "你看這個，你看這個", "我記了三頁筆記，字很小", "它背面跟正面不一樣，我比過", "我有一個新問題，跟這個有關"),
}
NOTE = "去去就回。不要告訴別人。"


class Find(NamedTuple):
    """帶回來的一樣東西。"""
    kind: str                                               # card / thing / story
    id: str                                                 # 見聞是「地方:第幾則」
    day: str
    again: str = ""                                         # 上次去是哪一天；第一次是空的
    season: str = ""                                        # 哪一季的樣子（`trip_seasons`）；空的是平常那一張

    @property
    def place(self) -> str:
        return self.id.partition(":")[0] if self.kind == "story" else (trip_book.CARD if self.kind == "card" else trip_book.THING)[self.id].place

    @property
    def title(self) -> str:
        return "聽來的事" if self.kind == "story" else (trip_seasons.title(trip_book.CARD[self.id].title, self.season) if self.kind == "card" else trip_book.THING[self.id].name)

    @property
    def text(self) -> str:
        if self.kind == "story":
            place, _, n = self.id.partition(":")
            return trip_book.STORIES[place][int(n)]
        if view := trip_seasons.view(self.id, self.season):
            return view.line
        return trip_book.CARD[self.id].text if self.kind == "card" else trip_book.THING[self.id].text


def fresh() -> dict[str, Any]:
    return {"count": 0, "away": "", "alone": ["", 0], "cards": {}, "things": {}, "heard": [], "waiting": [], "wish": "", "ends": [], "said": [], "rubs": [0, 0], "recall": True,
            "gifts": {}, "door": "", "seasons": {}}                         # 朋友送的小東西；哪一天看過門口（見 `guests.bring`）


# ── 出門、回來 ────────────────────────────────────────────────────────

def open_places(count: int) -> list[trip_book.Place]:
    return [p for p in trip_book.PLACES if count >= p.opens]


def leave(state: Any, now: datetime) -> bool:
    if state.trips["away"]:
        return False
    state.trips["away"] = now.isoformat(timespec="minutes")
    return True


def alone_left(state: Any, today: date) -> int:
    """沒填診間的電腦今天還能出門幾次。"""
    day, times = state.trips["alone"]
    return ALONE_MOST - (times if day == today.isoformat() else 0)


def went_alone(state: Any, today: date) -> None:
    state.trips["alone"] = [today.isoformat(), ALONE_MOST - alone_left(state, today) + 1]


def _pick(rng: random.Random, options: list[Any], weigh: Callable[[Any], float]) -> Any:
    return rng.choices(options, [weigh(o) for o in options])[0]


def _unseen(trips: dict[str, Any], place: str, kind: str) -> bool:
    """那個地方還有沒有沒帶回來過的這一種。"""
    if kind == "story":
        return any(f"{place}:{n}" not in trips["heard"] for n in range(len(trip_book.STORIES[place])))
    if kind == "thing":
        return any(t.place == place and t.id not in trips["things"] for t in trip_book.THINGS)
    return any(c.place == place and c.rare == (kind == "rare") and c.id not in trips["cards"] for c in trip_book.CARDS)


def _weight(trips: dict[str, Any], card: str, today: date) -> float:
    """沒拿過的先；都拿過了，還沒有這一季樣子的先。"""
    if card not in trips["cards"]:
        return _NEW
    if not trip_seasons.missing(trips, card, today):
        return 1.0
    return 2.0 if len(trips["cards"]) < len(trip_book.CARDS) else _NEW * 2      # 圖鑑收齊以後，出門多半是去看季節


def total(place: str) -> int:
    """那個地方一共有幾樣。"""
    return sum(c.place == place for c in trip_book.CARDS) + sum(t.place == place for t in trip_book.THINGS) + len(trip_book.STORIES[place])


def left_there(trips: dict[str, Any], place: str) -> int:
    """那個地方還有幾樣沒帶回來過（明信片、小東西、見聞一起算）。"""
    cards = sum(c.place == place and c.id not in trips["cards"] for c in trip_book.CARDS)
    things = sum(t.place == place and t.id not in trips["things"] for t in trip_book.THINGS)
    return cards + things + sum(f"{place}:{n}" not in trips["heard"] for n in range(len(trip_book.STORIES[place])))


def come_back(state: Any, nature_id: str, today: date, rng: random.Random, fond: str = "") -> Find | None:
    """回來了，帶著什麼；`fond` 是牠最想再去的地方。沒有出門是 None。"""
    trips = state.trips
    if not trips["away"]:
        return None
    trips["away"] = ""
    trips["count"] += 1
    places = open_places(trips["count"])
    wish, trips["wish"] = trips["wish"], ""
    if any(p.id == wish for p in places) and rng.random() < _LISTENS:
        place = wish
    elif places[-1].opens == trips["count"]:                # 剛開放的地方，第一次就去看
        place = places[-1].id
    else:
        place = _pick(rng, places, lambda p: (1.6 if p.id in _FAVOURITE.get(nature_id, ()) or p.id == fond else 1.0) * (.3 + left_there(trips, p.id) / 32)).id
    kind = _pick(rng, [k for k, _w in _ODDS], dict(_ODDS).__getitem__)
    if not _unseen(trips, place, kind) and rng.random() < _FRESH:
        kind = next((k for k in ("story", "card", "thing", "rare") if _unseen(trips, place, k)), kind)      # 稀有的留到最後，但一定會等到
    if trips["count"] == 1:
        kind = "card"                                       # 第一次一定是明信片
    day = today.isoformat()
    if kind == "story":
        heard = trips["heard"]
        options = [f"{place}:{n}" for n in range(len(trip_book.STORIES[place])) if f"{place}:{n}" not in heard]
        found = Find("story", rng.choice(options or [f"{place}:{n}" for n in range(len(trip_book.STORIES[place]))]), day)
        trips["heard"] = [*heard, *([] if found.id in heard else [found.id])]
    elif kind == "thing":
        have = trips["things"]
        thing = _pick(rng, [t for t in trip_book.THINGS if t.place == place], lambda t: 1.0 if t.id in have else _NEW)
        found = Find("thing", thing.id, day, have.get(thing.id, ""))
        have[thing.id] = day
    else:
        have = trips["cards"]
        card = _pick(rng, [c for c in trip_book.CARDS if c.place == place and c.rare == (kind == "rare")], lambda c: _weight(trips, c.id, today))
        found = Find("card", card.id, day, have.get(card.id, ""), trip_seasons.bring(trips, card.id, card.id in have, today, rng))
        have[card.id] = day
    trips["waiting"] = [*trips["waiting"], list(found)][-WAITING:]
    return found


def waiting(state: Any) -> list[Find]:
    return [Find(*row) for row in state.trips["waiting"]]


def look_at(state: Any) -> Find | None:
    """看一件帶回來的，先看最新的。"""
    rows = state.trips["waiting"]
    return Find(*rows.pop()) if rows else None


def again_line(found: Find) -> str:
    """又去了同一個地方時加一句。"""
    if not found.again:
        return ""
    last = date.fromisoformat(found.again)
    return f"又去了一次。上次是 {last.month} 月 {last.day} 日。"


# ── 記得你 ────────────────────────────────────────────────────────────

def session_ended(state: Any, slot: int, now: datetime) -> None:
    """記下這一節幾點看完。"""
    if not state.trips["recall"]:
        return
    day = now.date().isoformat()
    rows = [r for r in state.trips["ends"] if not (r[0] == day and r[1] == slot)]
    state.trips["ends"] = [*rows, [day, slot, now.strftime("%H:%M")]][-_ENDS:]


def rubbed(state: Any, head: bool) -> None:
    if not state.trips["recall"]:
        return
    state.trips["rubs"][0 if head else 1] += 1


def set_recall(state: Any, on: bool) -> None:
    """不要牠聊到你的事：記過的也一起清掉。"""
    state.trips["recall"] = on
    if not on:
        state.trips.update(ends=[], rubs=[0, 0], said=[])


def _minutes(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:5])


def _facts(state: Any, now: datetime, slot: int) -> list[tuple[str, str]]:
    """現在說得出口的事：（代號，那句話）。每一句都有真的紀錄。"""
    today, trips = now.date(), state.trips
    out: list[tuple[str, str]] = []
    mine = [r for r in trips["ends"] if r[1] == slot and r[0] != today.isoformat()]
    this = next((r for r in trips["ends"] if r[1] == slot and r[0] == today.isoformat()), None)
    if this and len(mine) >= 4:
        usual = sorted(_minutes(r[2]) for r in mine)[len(mine) // 2]
        early = usual - _minutes(this[2])
        if early >= 20:
            out.append((f"early:{today}", f"今天{SLOT_LABEL[slot]}比平常早 {early // 5 * 5} 分鐘。賺到了。"))
        week = next((r for r in mine if r[0] == (today - timedelta(days=7)).isoformat()), None)
        if week and _minutes(week[2]) - usual >= 25 and early >= 0:
            out.append((f"week:{today}", f"上禮拜這一節很晚。今天 {this[2][:2].lstrip('0')} 點 {this[2][3:]} 分就好了。"))
    lived = album.together(state, today)
    if lived in (30, 100, 200) or lived % 365 == 0:
        out.append((f"days:{lived}", f"我們一起 {lived} 天了。第一天你還不知道我會溜出去。"))
    try:
        met = date.fromisoformat(state.met_on)
        if met.year < today.year and (met.month, met.day) == (today.month, today.day):
            out.append((f"egg:{today.year}", "去年今天我還是一顆蛋。沒什麼事，就是說一下。"))
    except ValueError:
        pass
    head, body = trips["rubs"]
    if head >= 30 and head >= body * 3:
        out.append(("head", "你每次都先摸頭。我都有先把頭靠過來，你有發現嗎？"))
    if body >= 30 and body >= head * 3:
        out.append(("tickle", "你每次都戳肚子。我有在練，現在只癢一半。"))
    for name, need, line in (("bigtwo", 10, "你打大老二贏了 {n} 次。阿急說他沒有在數，他有。"), ("gomoku", 10, "你下五子棋贏了 {n} 盤。阿急說是讓你的，我不信。"),
                             ("minesweeper", 10, "你掃完 {n} 次地雷了。我每次都躲在旁邊。"), ("mahjong", 5, "你胡過 {n} 次牌。小算有寫下來。")):
        n = int(state.wins.get(name, 0) or 0)
        if n >= need:
            out.append((f"{name}:{n // need}", line.format(n=n)))
    if trips["count"] in (10, 50, 100):
        out.append((f"trip:{trips['count']}", f"這是我第 {trips['count']} 次出門。前面幾次你好像都沒發現。"))
    if len(trips["cards"]) >= len(trip_book.CARDS):
        out.append(("all", "每個地方我都走遍了。最喜歡的還是這裡。"))
    return out


def memory_line(state: Any, now: datetime, slot: int, rng: random.Random) -> str:
    """跟今天有關的一句話，一天最多一句，說過的不再說；沒有就是空的。"""
    if not state.trips["recall"]:
        return ""
    said = state.trips["said"]
    today = f"day:{now.date()}"
    if today in said:
        return ""
    facts = [(key, line) for key, line in _facts(state, now, slot) if key not in said]
    if not facts:
        return ""
    timely = [f for f in facts if f[0].partition(":")[0] in ("early", "week", "days", "egg", "trip")]
    key, line = rng.choice(timely or facts)
    state.trips["said"] = [*(s for s in said if not s.startswith("day:")), key, today][-80:]
    return line


# ── 存讀檔 ────────────────────────────────────────────────────────────

def _story(key: str) -> bool:
    place, _, n = key.partition(":")
    return place in trip_book.STORIES and n.isdecimal() and int(n) < len(trip_book.STORIES[place])

def _day(value: Any) -> str:
    return date.fromisoformat(str(value)).isoformat()


def clean(data: Any) -> dict[str, Any]:
    """讀檔：看不懂的丟掉，其他的留著。"""
    out = fresh()
    if not isinstance(data, dict):
        return out

    def keep(name: str, make: Callable[[Any], Any]) -> None:
        try:
            out[name] = make(data[name])
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            pass

    def rows(items: Any, make: Callable[[Any], Any]) -> list[Any]:
        good = []
        for item in items if isinstance(items, list) else []:
            try:
                good.append(make(item))
            except (KeyError, TypeError, ValueError, IndexError):
                continue
        return good

    def found(row: Any) -> list[str]:
        one = Find(str(row[0]), str(row[1]), _day(row[2]), _day(row[3]) if row[3] else "")
        if one.kind not in ("card", "thing", "story") or not one.text or one.place not in trip_book.PLACE:
            raise ValueError(one)
        season = str(row[4]) if len(row) > 4 else ""
        return list(one._replace(season=season if one.kind == "card" and trip_seasons.view(one.id, season) else ""))

    def ended(row: Any) -> list[Any]:
        if row[1] not in SLOT_LABEL or not 0 <= _minutes(str(row[2])) < 1440:
            raise ValueError(row)
        return [_day(row[0]), int(row[1]), str(row[2])[:5]]

    keep("count", lambda v: max(0, int(v)))
    keep("away", lambda v: datetime.fromisoformat(v).isoformat(timespec="minutes") if v else "")
    keep("alone", lambda v: [_day(v[0]) if v[0] else "", max(0, int(v[1]))])
    keep("cards", lambda v: {k: _day(d) for k, d in v.items() if k in trip_book.CARD})
    keep("seasons", lambda v: {k: _day(d) for k, d in v.items() if k in trip_seasons.VIEW and k.partition(":")[0] in out["cards"]})
    keep("things", lambda v: {k: _day(d) for k, d in v.items() if k in trip_book.THING})
    keep("heard", lambda v: list(dict.fromkeys(s for s in v if isinstance(s, str) and _story(s))))
    keep("gifts", lambda v: {k: _day(d) for k, d in v.items() if k in keepsakes.GIFT})
    keep("door", lambda v: _day(v) if v else "")
    keep("wish", lambda v: v if v in trip_book.PLACE else "")
    keep("recall", bool)
    keep("said", lambda v: [str(s) for s in v][-80:])
    keep("rubs", lambda v: [max(0, int(v[0])), max(0, int(v[1]))])
    out["waiting"] = rows(data.get("waiting"), found)[-WAITING:]
    out["ends"] = rows(data.get("ends"), ended)[-_ENDS:]
    return out
