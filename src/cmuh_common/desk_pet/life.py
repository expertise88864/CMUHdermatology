"""小蟎記得的事：你怎麼抱牠、把牠放在哪裡、常玩什麼，還有牠慢慢學會的事。純規則，不碰 Tk。

只記次數和日期，留在這台電腦。「可以聊到我的事」關掉時，跟你有關的就不說（`trips.set_recall`）。
每一句都有真的紀錄才會說；說過的不再說，等數字又多一截才會換一句。
"""
from __future__ import annotations

import random
import zlib
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from typing import Any, NamedTuple

from . import album, catalog, festivals, friends, furniture, guests, jokes, kin, lines, play_rules, quirks, tales, talk, tricks, trip_book

_SAID = 420                                                 # 最近說過的幾句不再說（存檔，重開也記得）
_TOLD = 240
SIDES = ("左", "中間", "右")
TOYS = {"ball": "丟球", "frisbee": "飛盤", "bubble": "吹泡泡", "wand": "逗貓棒", "hide": "捉迷藏", **play_rules.GAMES}
_COUNTS = ("lifts", "soft", "hard", "strokes", "hand_fed", "returns")


def fresh() -> dict[str, Any]:
    return {**dict.fromkeys(_COUNTS, 0), "sides": [0, 0, 0], "spots": {}, "toys": {}, "days": {}, "said": [], "told": [], "moments": {}, "learned": [], "tale": tales.fresh(), "joke": jokes.fresh(), "play": play_rules.fresh(), "egg": "", "pals": {}}         # pals：誰和誰熟（`friends`）；egg：哪一天以後才再問要不要換新的蛋出來


# ── 記下來 ────────────────────────────────────────────────────────────

def add(state: Any, what: str, today: date) -> None:
    """`_COUNTS` 的一種多一次，也記下最近是哪一天。"""
    state.life[what] += 1
    state.life["days"][what] = today.isoformat()


def played(state: Any, toy: str, today: date) -> None:
    state.life["toys"][toy] = state.life["toys"].get(toy, 0) + 1
    state.life["days"][toy] = today.isoformat()


def when(state: Any, what: str) -> str:
    """最近一次是哪一天；沒有過是空的。"""
    return str(state.life["days"].get(what, ""))


def put_down(state: Any, pet_id: int, at: float) -> None:
    """你把牠放在螢幕的哪裡（0 最左、1 最右）：下次開機就從那裡出來。"""
    at = max(0.0, min(1.0, at))
    state.life["spots"][str(pet_id)] = round(at, 3)
    ids = {str(p.id) for p in (*state.pets, *state.family)}
    state.life["spots"] = {k: v for k, v in state.life["spots"].items() if k in ids}
    state.life["sides"][min(2, int(at * 3))] += 1


def spot(state: Any, pet_id: int) -> float | None:
    return state.life["spots"].get(str(pet_id))


def forget(state: Any) -> None:
    """不要牠聊到你的事：哪一天、哪一邊、常玩什麼都清掉。學會的事和牠自己的回憶留著。"""
    state.life.update(sides=[0, 0, 0], toys={}, days={})
    state.life["play"]["hands"] = play_rules.fresh()["hands"]


# ── 慢慢學會的事 ──────────────────────────────────────────────────────

class Skill(NamedTuple):
    id: str
    name: str                                               # 選單上
    line: str                                               # 學會那一刻說的
    need: int
    have: Callable[[Any], int]


SKILLS = (
    Skill("beg", "食物靠近就先張開嘴", "我學會先張嘴了，這樣比較快", 6, lambda s: s.life["hand_fed"]),
    Skill("lean", "手靠近頭，先把頭靠過去", "你的手要來的時候，我知道了", 12, lambda s: s.life["strokes"]),
    Skill("limp", "被抱起來會放鬆", "被你抱，我不緊張了", 10, lambda s: s.life["lifts"]),
    Skill("wave", "你回來的時候會揮手", "我練好了，你回來我就揮手", 8, lambda s: s.life["returns"]),
    Skill("fetch", "接到球會丟回來", "我學會丟回去了！看好", 15, lambda s: s.stats.get("plays_total", 0)),
    Skill("home", "記得你把牠放在哪一邊", "這邊是我的位子，我記住了", 6, lambda s: max(s.life["sides"])),
    Skill("roll", "摸久了會翻肚子", "肚子也可以給你摸", 30, lambda s: s.life["strokes"]),
    Skill("bring", "有空的時候會挑玩具來找你", "下次我自己挑玩具來找你", 5, lambda s: s.stats.get("plays_total", 0)),
)


def knows(state: Any, skill_id: str) -> bool:
    return skill_id in state.life["learned"]


def learn(state: Any) -> Skill | None:
    """剛剛學會了什麼；一次只學一樣。"""
    for skill in SKILLS:
        if not knows(state, skill.id) and skill.have(state) >= skill.need:
            state.life["learned"].append(skill.id)
            return skill
    return None


# ── 說得出口的事 ──────────────────────────────────────────────────────

class Fact(NamedTuple):
    key: str                                                # 說過就不再說；數字多一截會換新的 key
    line: str
    yours: bool = False                                     # 跟你有關：一天最多一句，關掉就不說


def _days_since(value: str, today: date) -> int:
    try:
        return (today - date.fromisoformat(value)).days
    except ValueError:
        return -1


def _company(state: Any, pet: Any) -> list[Fact]:
    """和別隻一起做過的、是誰顧大的：都照記下來的說。"""
    out: list[Fact] = []

    def often(key: str, n: int, first: int, step: int, *texts: str, **words: object) -> None:
        if n >= first:
            turn = (n - first) // step
            out.append(Fact(f"{key}:{turn}", texts[turn % len(texts)].format(n=n, **words)))

    for other, row in friends.pals(state, pet)[:6]:
        pair, did, name = f"{pet.id}-{other.id}", row["did"], other.name
        often(f"chase{pair}", did.get("chase", 0), 3, 8, "我跟{o}追過 {n} 次，地板都認得我們了", "第 {n} 次追{o}，牠還是往同一邊跑", o=name)
        often(f"nap{pair}", did.get("nap", 0) + did.get("cuddle", 0), 4, 9, "我跟{o}靠著休息過 {n} 次，左邊比較暖", "{o}睡著會動一隻腳，我數過", o=name)
        often(f"gift{pair}", did.get("gift", 0), 2, 5, "我跟{o}送東西送了 {n} 次，好像是同一樣", "{o}那邊有我的東西，我這邊有牠的", o=name)
        often(f"stare{pair}", did.get("stare", 0), 2, 5, "我跟{o}比眨眼比了 {n} 次，眼睛很酸", "跟{o}比眨眼第 {n} 次了，都說自己沒眨", o=name)
        mine, theirs = row["won"].get(str(pet.id), 0), row["won"].get(str(other.id), 0)
        if mine + theirs >= 2:
            out.append(Fact(f"race{pair}:{(mine + theirs) // 4}", f"跟{name}賽跑，我贏 {mine} 次，牠贏 {theirs} 次"))
        for what, teacher in row["taught"].items():
            who, _, trick = what.partition(":")
            if teacher == other.id and who == str(pet.id):
                out.append(Fact(f"taught{pet.id}:{trick}", f"「{tricks.TRICKS[trick]}」是{name}教我的"))
        if row["kind"] and row["n"] >= friends.OLD:
            out.append(Fact(f"old{pair}", f"我跟{name}認識很久了，牠說什麼我都先點頭"))
    near = kin.keepers(state, pet)
    if near:
        out.append(Fact(f"kin{pet.id}", f"我還是蛋的時候，是{'和'.join(p.name for p in near)}顧的"))
        for text, who in kin.likeness(state, pet):
            if who:
                out.append(Fact(f"like{pet.id}:{text}", f"我的{text}跟{who}一樣"))
    for child in kin.children(state, pet)[:4]:
        if child.stage:
            out.append(Fact(f"kid{pet.id}-{child.id}", f"{child.name}還是蛋的時候，我有顧過"))
    return out


def facts(state: Any, pet: Any, now: datetime) -> list[Fact]:  # noqa: C901 — 一件事一段，拆開反而難查
    today, stats, life = now.date(), state.stats, state.life
    out: list[Fact] = []
    say = out.append

    def often(key: str, n: int, first: int, step: int, *texts: str, yours: bool = False) -> None:
        """次數每多一截說一次，換著句子說。"""
        if n >= first:
            turn = (n - first) // step
            say(Fact(f"{key}:{turn}", texts[turn % len(texts)].format(n=n), yours))

    # 牠自己的事
    often("meals", stats.get("meals_total", 0), 12, 25, "我數過了，到今天吃了 {n} 餐", "第 {n} 餐了，每一餐都有吃完", "吃了 {n} 餐，嘴巴還是一張")
    grown = _days_since(pet.hatched_on, today)
    often(f"age{pet.id}", grown, 20, 45, "我孵出來 {n} 天了", "出生第 {n} 天，腳沒有多", "我 {n} 天大了，算是有經驗")
    if grown > 0 and now.day == int(pet.hatched_on[8:10]) and grown < 360:
        say(Fact(f"month{pet.id}:{today.year}", "我是上個月的今天孵出來的，滿月了" if grown < 32 else f"今天是我的 {pet.hatched_on[8:10].lstrip('0')} 號，每個月我都偷偷過一次生日"))
    if 0 < pet.stage < catalog.ADULT:
        left = catalog.STAGES[pet.stage].need - pet.growth
        say(Fact(f"grow{pet.id}:{pet.stage}:{left}", f"再吃 {left} 餐，我就長大了"))
    egg = next((p for p in state.pets if p.stage == 0), None)
    if egg is not None and egg is not pet:
        say(Fact(f"egg{egg.id}:{egg.growth}", f"那顆蛋再 {catalog.STAGES[0].need - egg.growth} 餐就出來了，我有跟牠說話"))
    other = next((p for p in state.pets if p.stage and p is not pet), None)
    if other is not None:
        for n, line in enumerate(("我跟{other}說好了，輪流看家", "{other}睡覺會說夢話，我不會", "{other}說牠比較高。我們量過，差一粒灰塵", "我把一半的位子分給{other}了")):
            say(Fact(f"with{pet.id}-{other.id}:{n}", line.format(other=other.name)))
    out += _company(state, pet)
    often("family", len(state.family), 1, 3, "毛囊家族有 {n} 隻在休息，擠一點比較暖", "家族那邊有 {n} 隻了，過年要排隊")
    often("eggs", stats.get("eggs_laid", 0), 2, 3, "家裡一共有過 {n} 顆蛋了，每一顆我都記得", "第 {n} 顆蛋的時候，我就不緊張了")
    if pet.stage >= catalog.ADULT:
        say(Fact(f"kind{pet.id}", f"我是{catalog.VARIETY_BY_ID[pet.variety].name}。照鏡子的時候才想起來"))
    if pet.name not in catalog.NAMES and not pet.name[-1:].isdigit():
        say(Fact(f"name{pet.id}:{pet.name}", f"「{pet.name}」是你取的名字，我很喜歡", True))
    for kind in pet.found:
        say(Fact(f"quirk{pet.id}:{kind}", quirks.later(pet, kind)))
    for slot, line in (("hat", "這頂{thing}，我覺得很適合我"), ("cloth", "{thing}有一點點大，剛好可以長大"), ("feet", "穿了{thing}，走路有一點聲音了"), ("acc", "{thing}我很喜歡，睡覺也想戴著"), ("back", "帶著{thing}，走到哪裡都認得出是我")):
        item = catalog.ITEM_BY_ID.get(pet.outfit.get(slot, ""))
        if item is not None and pet.stage:
            say(Fact(f"wear:{item.id}", line.format(thing=item.name)))
    for row in state.nest["items"]:
        thing = furniture.BY_ID.get(row[0])
        if thing is not None:
            say(Fact(f"nest:{thing.id}", f"小窩裡的{thing.name}，是我的地盤"))
    things, cards = state.trips["things"], state.trips["cards"]
    for thing_id, day in things.items():
        if thing_id in trip_book.THING:
            say(Fact(f"thing:{thing_id}", f"{int(day[5:7])} 月 {int(day[8:10])} 日撿到的「{trip_book.THING[thing_id].name}」，我還留著"))
    for card_id in cards:
        if card_id in trip_book.CARD:
            say(Fact(f"card:{card_id}", f"「{trip_book.CARD[card_id].title}」那一趟，我可以講三遍"))
    hol, is_day = festivals.holiday_info(today)
    if hol and not is_day:
        say(Fact(f"soon:{hol}:{today.year}", f"{catalog.HOLIDAY_BY_ID[hol].name}快到了，我先把衣服拿出來"))
    guest = guests.visiting(state, today)
    if guest is not None:
        say(Fact(f"guest:{guest.name}:{today.year}-{today.month // 6}", f"今天{guest.name}會來小窩坐坐"))
    if (today + timedelta(days=1)).month != today.month:
        say(Fact(f"last:{today.year}-{today.month // 3}", "這個月的最後一天，我把它摺起來收好"))

    # 你的事
    side = max(range(3), key=life["sides"].__getitem__)
    often(f"side{side}", life["sides"][side], 4, 12, f"你常常把我放在{SIDES[side]}{'' if side == 1 else '邊'}，我記得這裡的地板", f"又是{SIDES[side]}{'' if side == 1 else '邊'}。這裡就是我的位子了吧", yours=True)
    often("lifts", life["lifts"], 15, 30, "你抱過我 {n} 次了，我有在數", "第 {n} 次抱抱，我已經會自己收腳了", yours=True)
    often("strokes", life["strokes"], 20, 40, "你好好摸過我 {n} 次了，我整隻都很順", "摸摸第 {n} 次，跟第一次一樣好", yours=True)
    if life["soft"] >= 15 and life["hard"] == 0:
        say(Fact("soft", "你放我下來的時候都很輕，我知道", True))
    often("plays", stats.get("plays_total", 0), 20, 40, "我們一起玩過 {n} 次了", "玩了 {n} 次，我還沒有膩", yours=True)
    often("dances", stats.get("dances_total", 0), 10, 25, "我們跳過 {n} 次舞，我的腳記得每一次", "第 {n} 次跳舞的時候，我終於沒有踩到自己", yours=True)
    often("snacks", stats.get("snacks_total", 0), 10, 25, "你給過我 {n} 塊小餅乾，碎屑我也有吃", yours=True)
    often("feats", int(state.wins.get("feats", 0) or 0), 5, 10, "你的成就加段位到 {n} 了，我每一個都擦過", "成就加段位 {n}。我跟鄰居說，那是我家的", yours=True)
    toys = sorted(life["toys"].items(), key=lambda kv: -kv[1])
    if toys and toys[0][1] >= 5 and (len(toys) < 2 or toys[0][1] * 2 >= toys[1][1] * 3):
        say(Fact(f"toy:{toys[0][0]}", f"你最常找我玩{TOYS[toys[0][0]]}，我猜到了", True))
    yesterday = (today - timedelta(days=1)).isoformat()
    for toy, name in TOYS.items():
        if life["days"].get(toy) == yesterday:
            say(Fact(f"again:{toy}:{today:%Y}-{today.month // 3}", f"昨天的{name}，我晚上又想了一遍", True))
            break
    if life["days"].get("strokes") == yesterday:
        say(Fact(f"stroke:{today:%Y}-{today.month // 3}", "昨天那樣摸摸，很好睡", True))
    lived = album.together(state, today)
    if lived in (7, 50, 77, 150, 250, 300, 500, 777):
        say(Fact(f"days:{lived}", f"今天是我們的第 {lived} 天", True))
    return out


def _met_today(state: Any, today: date) -> bool:
    return f"day:{today}" in state.trips["said"]


def fact_line(state: Any, pet: Any, now: datetime, rng: random.Random) -> str:
    """一件真的事；沒有新的就是空的。跟你有關的一天最多一句，和旅行回來說的算在一起。"""
    life, today = state.life, now.date()
    mine_ok = state.trips["recall"] and not _met_today(state, today)
    left = [f for f in facts(state, pet, now) if f.key not in life["told"] and (mine_ok or not f.yours)]
    if not left:
        return ""
    dated = [f for f in left if f.key.startswith(("days:", "soon:", "month", "last:"))]      # 今天不說就過了
    fact = rng.choice(dated or left)
    life["told"] = [*life["told"], fact.key][-_TOLD:]
    if fact.yours:
        state.trips["said"] = [*(s for s in state.trips["said"] if not s.startswith("day:")), f"day:{today}"][-80:]
    return fact.line


# ── 隨口說的話 ────────────────────────────────────────────────────────

def _id(line: str) -> int:
    return zlib.crc32(line.encode())


def pick(state: Any, options: Iterable[str], rng: random.Random, *, again: bool = True) -> str:
    """挑一句最近沒說過的，記下來。都說過了：`again` 就從最久以前說的那幾句挑，不然是空的。"""
    said: list[int] = state.life["said"]
    rows = list(options)
    new = [line for line in rows if _id(line) not in said]
    if not new:
        if not again or not rows:
            return ""
        new = sorted(set(rows), key=lambda line: said.index(_id(line)))[:max(1, len(set(rows)) // 4)]
    line = rng.choice(new)
    state.life["said"] = [*(n for n in said if n != _id(line)), _id(line)][-_SAID:]
    return line


def chat_line(state: Any, pet: Any, now: datetime, rng: random.Random) -> str:
    """隨口說一句：真的發生過的事、跟今天有關的、性格的口頭禪、或是閒聊。說過的先不說。"""
    if rng.random() < .4:
        line = fact_line(state, pet, now, rng)
        if line:
            return line
    level = talk.bond_level(pet.bond)
    general = [line for n in range(1, level + 1) for line in lines.LEVELS[n]]
    groups = [talk.time_lines(now), lines.HABIT[pet.nature], tuple(general)]
    first = rng.choices(range(3), (3, 3, 4))[0]
    line = ""
    for group in (groups[first], *groups):
        line = pick(state, group, rng, again=False)
        if line:
            break
    line = line or pick(state, [text for group in groups for text in group], rng)
    return line.format(owner=state.owner or "醫師", name=pet.name, legs=catalog.STAGES[pet.stage].legs * 2)


def touch_line(state: Any, pet: Any, kind: str, rng: random.Random) -> str:
    """你碰牠的時候說的（`lines.TOUCH`）：同一句隔一陣子才會再說。"""
    return pick(state, lines.TOUCH[pet.nature][kind], rng)


# ── 存讀檔 ────────────────────────────────────────────────────────────

def clean(data: Any) -> dict[str, Any]:
    """讀檔：看不懂的丟掉，其他的留著。"""
    out = fresh()
    if not isinstance(data, dict):
        return out

    def number(value: Any) -> int:
        return max(0, int(value))

    def keep(name: str, make: Callable[[Any], Any]) -> None:
        try:
            out[name] = make(data[name])
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError, IndexError):
            pass

    def day(value: Any) -> str:
        return date.fromisoformat(str(value)).isoformat()

    for name in _COUNTS:
        keep(name, number)
    keep("sides", lambda v: [number(v[n]) for n in range(3)])
    keep("spots", lambda v: {str(int(k)): max(0.0, min(1.0, float(x))) for k, x in v.items()})
    keep("toys", lambda v: {k: number(n) for k, n in v.items() if k in TOYS})
    keep("days", lambda v: {k: day(d) for k, d in v.items() if k in TOYS or k in _COUNTS})
    keep("said", lambda v: [int(n) for n in v][-_SAID:])
    keep("told", lambda v: [str(k)[:60] for k in v][-_TOLD:])
    keep("moments", lambda v: {str(k)[:20]: day(d) for k, d in v.items()})
    keep("tale", tales.clean)
    keep("joke", jokes.clean)
    keep("pals", friends.clean)
    keep("play", play_rules.clean)
    keep("egg", lambda v: day(v) if v else "")
    keep("learned", lambda v: [s.id for s in SKILLS if s.id in v])
    return out
