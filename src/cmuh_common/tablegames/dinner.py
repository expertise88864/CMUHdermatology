"""小蟎晚宴：16 位小蟎裡誰偷吃了？每天一件小案子（使用者 2026-12-27：下診後坐一下）。純規則，不碰 Tk。

規則（畫面上的「規則」顯示同一份）：
  - 16 位小蟎坐成四排四行，有的偷吃了，有的沒有。大家說的都是真話，偷吃的也一樣。
  - 一開始先知道幾位。每認出一位，那一位就會多說一句話。
  - 點一位，再按「偷吃了」或「沒偷吃」。線索還不夠時會說「還看不出來」，不用猜。
  - 「旁邊」包含斜的，最多 8 位。橫的是排（一到四），直的是行（甲到丁）。
  - 「至少一位」是一位或更多，兩位都是也算。
  - 認出全部 16 位就破案。沒有失敗，也不計時。

作法：16 位的有或沒有一共 65536 種，一句話是「哪幾種說得通」的集合，存成一個 65536 位元的整數。
幾句話合起來是交集；交集裡每一種都說某一位偷吃了，那一位就推得出來。出題時每一步都這樣驗證過，所以一定不用猜。
`dinner_story.FIRST` 起的案子有更多種句子（`_fresh`），開場和結局照 `dinner_story` 一天接一天；在那之前的日期題目永遠不變。
玩法的靈感來自這一類「大家都說真話」的推理題；人物、句子和題目都是自己的。
"""
from __future__ import annotations

import itertools
import random
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date
from functools import lru_cache
from typing import NamedTuple

from . import dinner_story

RULES = (__doc__ or "").split("規則（畫面上的「規則」顯示同一份）：")[1].split("作法：")[0].strip()
SIDE = 4
SEATS = SIDE * SIDE
_WORLDS = 1 << SEATS
_ALL = (1 << _WORLDS) - 1
LEVELS = {"easy": "輕鬆", "normal": "普通", "hard": "傷腦筋"}
_KNOWN = {"easy": 1, "normal": 2, "hard": 3}                 # 開場先知道幾位
_MOST = {"easy": 2, "normal": 3, "hard": 3}                  # 一步最多要合起來看幾句
_ALONE = {"easy": 0.0, "normal": 3.0, "hard": 3.5}                  # 避開看一句就懂的話，愈大愈避開
_WEEK = ("easy", "easy", "normal", "normal", "hard", "normal", "easy")      # 每日的難度：週一到週日
ROWS, COLUMNS = ("第一排", "第二排", "第三排", "第四排"), ("甲行", "乙行", "丙行", "丁行")


class Guest(NamedTuple):
    name: str
    variety: str                                             # 小蟎的品種（`desk_pet.catalog`）


GUESTS = tuple(Guest(*row.split(":")) for row in (
    "鬆餅:cream 桃子:brevis 抹茶:matcha 薄荷:mint 葡萄:grape 芝麻:sesame 可可:cocoa 草莓:strawberry "
    "焦糖:tiger 布丁:sunny 藍莓:night 蜂蜜:gold 牛奶:cow 湯圓:cloud 番茄:redpacket 麻糬:ghost").split())
WEARS = {"hat": ("戴帽子", 5), "glasses": ("戴眼鏡", 4), "scarf": ("圍圍巾", 3)}       # 怎麼說、有幾位；每位最多一樣
FOODS = ("生日蛋糕", "紅豆餅", "最後一盒泡芙", "草莓大福", "焦糖布丁", "蔥油餅", "整鍋滷味", "芋頭酥", "鳳梨酥", "雞蛋糕", "起司蛋糕", "桂圓糕")
CHATTER = (
    "我只顧著跳舞，什麼都沒看到。", "我在找我的襪子。", "那時候我在洗手，洗了很久。", "我睡著了，醒來就剩盤子。",
    "我在跟盆栽聊天。它也沒看到。", "我只看到盤子，很乾淨。", "燈暗了一下。我也暗了一下。", "我在排隊拿飲料，還在排。",
    "我在廚房幫忙，幫忙試吃別的。", "我什麼都沒聽到，除了嚼東西的聲音。", "可以先吃飯嗎？", "我站在這裡是因為有冷氣。",
    "不要看我，我會緊張。", "我在練習鞠躬。", "我以為那是擺飾。", "你問完了的話，我想回去坐。",
)
ENDINGS = (
    "{a}說只吃了一口。後來發現，每一位都說只吃了一口。", "最後一塊藏在{a}的椅子底下，還蓋了餐巾。", "{b}早就知道了，只是沒有人問。",
    "{a}的嘴邊有屑屑，從頭到尾都沒有擦。", "主人說沒關係，本來就是要給大家吃的。", "{b}拿出另外一份，原來一直有兩份。",
    "{a}和{c}約好不要說。兩個都說了。", "大家決定明天再做一次，這次{a}負責顧。", "{b}說下次可以直接問，不用寫這麼多筆記。",
    "{a}把盤子洗乾淨了，所以大家決定原諒他一半。", "其實{a}以為那是自己的生日。大家就幫他唱了歌。", "{b}一口都沒吃到，大家把裝飾的櫻桃給了他。",
    "{c}說味道普通，可是吃了兩份。", "主人在門口貼了一張紙：偷吃請排隊。",
)


class Clue(NamedTuple):
    kind: str
    text: str
    worlds: int                                              # 說得通的那些情況
    about: tuple[int, ...]                                   # 說到哪幾個座位（滑過去亮框）


class Case(NamedTuple):
    level: str
    names: tuple[str, ...]
    varieties: tuple[str, ...]
    wears: tuple[str, ...]                                   # 沒有就是空字串
    ate: tuple[bool, ...]
    start: tuple[int, ...]
    clues: tuple[Clue | None, ...]                           # 每個座位說的話；None 是跟案子無關的話
    chatter: tuple[str, ...]
    food: str
    ending: str
    effort: tuple[int, ...]                                  # 每一步最少要合起來看幾句
    week: str = ""                                           # 這一週的故事叫什麼；多玩的和早期的案子沒有
    opening: str = ""

    def says(self, seat: int) -> str:
        clue = self.clues[seat]
        return clue.text if clue else self.chatter[seat]


# ── 65536 種情況的集合 ────────────────────────────────────────────────

def _bit(seat: int) -> int:
    """這個座位偷吃了的那些情況。"""
    run = 1 << seat                                          # 連續 run 個 0、run 個 1，一直重複
    block = ((1 << run) - 1) << run
    size = run * 2
    while size < _WORLDS:
        block |= block << size
        size *= 2
    return block


_ATE = tuple(_bit(n) for n in range(SEATS))
_NOT = tuple(_ALL ^ m for m in _ATE)


@lru_cache(maxsize=1024)
def _counts(seats: tuple[int, ...]) -> tuple[int, ...]:
    """這幾個座位裡剛好 0、1、2… 位偷吃的情況。"""
    out = [_ALL]
    for seat in seats:
        grown = [0] * (len(out) + 1)
        for k, worlds in enumerate(out):
            grown[k] |= worlds & _NOT[seat]
            grown[k + 1] |= worlds & _ATE[seat]
        out = grown
    return tuple(out)


@lru_cache(maxsize=256)
def _more(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    """a 裡偷吃的比 b 多的情況。"""
    left, right = _counts(a), _counts(b)
    return _union(x & y for n, x in enumerate(left) for k, y in enumerate(right) if n > k)


def _union(parts: Iterable[int]) -> int:
    out = 0
    for part in parts:
        out |= part
    return out


def _touching(line: tuple[int, ...]) -> int:
    """這一排偷吃的有兩位以上，而且坐在一起。"""
    runs = [range(a, b) for a in range(SIDE) for b in range(a + 2, SIDE + 1)]
    return _union(_exactly(line, {line[i] for i in run}) for run in runs)


def _exactly(seats: Sequence[int], eaten: set[int]) -> int:
    out = _ALL
    for seat in seats:
        out &= _ATE[seat] if seat in eaten else _NOT[seat]
    return out


@lru_cache(maxsize=SEATS)
def around(seat: int) -> tuple[int, ...]:
    """旁邊的座位，包含斜的。"""
    x, y = seat % SIDE, seat // SIDE
    return tuple(b * SIDE + a for b in range(max(0, y - 1), min(SIDE, y + 2)) for a in range(max(0, x - 1), min(SIDE, x + 2)) if (a, b) != (x, y))


_LINES = {name: tuple(range(n * SIDE, n * SIDE + SIDE)) for n, name in enumerate(ROWS)} | {name: tuple(range(n, SEATS, SIDE)) for n, name in enumerate(COLUMNS)}
_SHARED = [(a, b, both) for a, b in itertools.combinations(range(SEATS), 2) if 2 <= len(both := tuple(s for s in around(a) if s in around(b))) <= 4]
_CORNERS = (0, SIDE - 1, SEATS - SIDE, SEATS - 1)
_MIDDLE = tuple(y * SIDE + x for y in range(1, SIDE - 1) for x in range(1, SIDE - 1))


# ── 可以說的話 ────────────────────────────────────────────────────────

def _how_many(k: int, of: int) -> str:
    return "沒有人偷吃" if k == 0 else "全部都偷吃了" if k == of else f"剛好 {k} 位偷吃"


def _sayings(ate: Sequence[bool], me: int, names: Sequence[str], wears: Sequence[str]) -> list[Clue]:
    """`me` 說得出口的真話。"""
    def total(seats: Iterable[int]) -> int:
        return sum(ate[s] for s in seats)

    out: list[Clue] = []

    def count(kind: str, words: str, seats: tuple[int, ...]) -> None:
        k = total(seats)
        out.append(Clue(kind, f"{words}{_how_many(k, len(seats))}。", _counts(seats)[k], seats))

    for name, line in _LINES.items():
        count("line", name, line)
        k = total(line)
        if k % 2:
            out.append(Clue("odd", f"{name}偷吃的人數是單數。", _counts(line)[1] | _counts(line)[3], line))
        eaten = [i for i in range(SIDE) if ate[line[i]]]
        if k in (2, 3) and eaten[-1] - eaten[0] == k - 1:
            out.append(Clue("together", f"{name}偷吃的不只一位，而且坐在一起。", _touching(line), line))
    for group in (ROWS, COLUMNS):
        for a, b in itertools.permutations(group, 2):
            if total(_LINES[a]) > total(_LINES[b]):
                out.append(Clue("more", f"{a}偷吃的比{b}多。", _more(_LINES[a], _LINES[b]), _LINES[a] + _LINES[b]))
    for seat in range(SEATS):
        near, who = around(seat), "我" if seat == me else names[seat]
        count("near", f"{who}旁邊的 {len(near)} 位裡，", near)
        for name, line in _LINES.items():
            both = tuple(s for s in near if s in line)
            if 2 <= len(both) <= 3 and seat not in line:
                count("cross", f"{name}靠著{who}的 {len(both)} 位，", both)
    for key, (words, _n) in WEARS.items():
        group = tuple(s for s in range(SEATS) if wears[s] == key)
        count("wears", f"{words}的 {len(group)} 位裡，", group)
        for name, line in _LINES.items():
            both = tuple(s for s in group if s in line)
            if len(both) == 2:
                count("wears", f"{name}{words}的兩位，", both)
    count("place", "坐在四個角落的，", _CORNERS)
    count("place", "坐在正中間的 4 位裡，", _MIDDLE)
    for a, b in itertools.combinations(range(SEATS), 2):
        if me in (a, b):
            continue
        if ate[a] == ate[b]:
            out.append(Clue("pair", f"{names[a]}和{names[b]}一樣：都偷吃，或都沒有。", _counts((a, b))[0] | _counts((a, b))[2], (a, b)))
        else:
            out.append(Clue("pair", f"{names[a]}和{names[b]}，只有一位偷吃。", _counts((a, b))[1], (a, b)))
    return out


def _fresh(key: str) -> bool:
    """這個案子用新的句子：指定日期起的每日案件，和現在「換一件」開的。以前存下來的 `more-…` 還是原來那一題。"""
    return key.startswith("new-") or key[:1].isdigit() and key >= dinner_story.FIRST.isoformat()


def _apart(line: tuple[int, ...]) -> int:
    """這一排剛好兩位偷吃，而且沒有坐在一起。"""
    return _union(_exactly(line, {line[a], line[b]}) for a, b in itertools.combinations(range(SIDE), 2) if b - a > 1)


def _new_sayings(rng: random.Random, ate: Sequence[bool], me: int, names: Sequence[str], wears: Sequence[str]) -> list[Clue]:
    """後來加的句子，也都是真話。能說的很多的那幾種只抽一些，才不會一直講同一種。"""
    everyone = tuple(range(SEATS))

    def total(seats: Iterable[int]) -> int:
        return sum(ate[s] for s in seats)

    out: list[Clue] = []
    row, column = everyone[me // SIDE * SIDE:][:SIDE], everyone[me % SIDE::SIDE]
    for words, seats in (("跟我同一排、在我左邊的", row[:me % SIDE]), ("跟我同一排、在我右邊的", row[me % SIDE + 1:]),
                         ("跟我同一行、在我前面的", column[:me // SIDE]), ("跟我同一行、在我後面的", column[me // SIDE + 1:])):
        if len(seats) > 1:
            k = total(seats)
            out.append(Clue("side", f"{words} {len(seats)} 位，{_how_many(k, len(seats))}。", _counts(seats)[k], seats))
    for name, line in _LINES.items():
        eaten = [i for i in range(SIDE) if ate[line[i]]]
        if len(eaten) == 2 and eaten[1] - eaten[0] > 1:
            out.append(Clue("apart", f"{name}剛好 2 位偷吃，而且沒有坐在一起。", _apart(line), line))
    for word, group in (("排", ROWS), ("行", COLUMNS)):
        counts = [total(_LINES[name]) for name in group]
        for (a, x), (b, y) in itertools.combinations(zip(group, counts, strict=True), 2):
            if x == y:
                both = _union(m & n for m, n in zip(_counts(_LINES[a]), _counts(_LINES[b]), strict=True))
                out.append(Clue("same", f"{a}和{b}，偷吃的人數一樣多。", both, _LINES[a] + _LINES[b]))
        if counts.count(max(counts)) == 1:
            top = group[counts.index(max(counts))]
            worlds = _ALL
            for name in group:
                worlds &= _more(_LINES[top], _LINES[name]) if name != top else _ALL
            out.append(Clue("most", f"四{word}裡面，{top}偷吃的最多。", worlds, _LINES[top]))
        for words, side, fine in (("偷吃", _ATE, min(counts) > 0), ("沒偷吃", _NOT, max(counts) < SIDE)):
            if fine:
                worlds = _ALL
                for name in group:
                    worlds &= _union(side[s] for s in _LINES[name])
                out.append(Clue("every", f"每一{word}都至少有一位{words}。", worlds, everyone))
    out.append(Clue("total", f"算過了，一共 {total(everyone)} 位偷吃。", _counts(everyone)[total(everyone)], everyone))
    groups = {key: tuple(s for s in everyone if wears[s] == key) for key in WEARS}
    for a, b in itertools.permutations(WEARS, 2):
        if total(groups[a]) > total(groups[b]):
            out.append(Clue("dress", f"偷吃的裡面，{WEARS[a][0]}的比{WEARS[b][0]}的多。", _more(groups[a], groups[b]), groups[a] + groups[b]))
    others = [s for s in everyone if s != me]
    many: list[Clue] = []
    for a, b, shared in rng.sample(_SHARED, 16):
        first, second = ("我", names[b if a == me else a]) if me in (a, b) else (names[a], names[b])
        out.append(Clue("shared", f"同時在{first}和{second}旁邊的 {len(shared)} 位，{_how_many(total(shared), len(shared))}。", _counts(shared)[total(shared)], shared))
    many = []
    for a, b in itertools.combinations(others, 2):
        for words, side, fine in (("偷吃", _ATE, ate[a] or ate[b]), ("沒偷吃", _NOT, not (ate[a] and ate[b]))):
            if fine:
                many.append(Clue("either", f"{names[a]}和{names[b]}，至少一位{words}。", side[a] | side[b], (a, b)))
    out += rng.sample(many, 16)
    many = [Clue("three", f"{'、'.join(names[s] for s in some)}，三位裡剛好 {total(some)} 位偷吃。", _counts(some)[total(some)], some)
            for some in rng.sample(list(itertools.combinations(others, 3)), 40) if 0 < total(some) < 3]
    return out + many[:16]


# ── 推理 ──────────────────────────────────────────────────────────────

def forced(worlds: int) -> dict[int, bool]:
    """在這些情況裡，哪幾位已經確定；座位 → 有沒有偷吃。"""
    out = {}
    for seat in range(SEATS):
        ate = worlds & _ATE[seat]
        if not ate or ate == worlds:
            out[seat] = bool(ate) or not worlds
    return out


def _facts(case_ate: Sequence[bool], known: Iterable[int]) -> int:
    out = _ALL
    for seat in known:
        out &= _ATE[seat] if case_ate[seat] else _NOT[seat]
    return out


def reason(ate: Sequence[bool], clues: Sequence[Clue | None], known: Sequence[int], seat: int, most: int = SEATS) -> tuple[int, ...]:
    """最少要把哪幾位說的話合起來看，才知道 `seat`；超過 `most` 句還不行就是空的。"""
    base, against = _facts(ate, known), _NOT[seat] if ate[seat] else _ATE[seat]
    said: list[tuple[int, int]] = []
    for who in known:
        clue = clues[who]
        if clue is not None and base & clue.worlds != base:
            said.append((who, clue.worlds))
    for size in range(1, min(most, len(said)) + 1):
        for some in itertools.combinations(said, size):
            left = base & against
            for _who, worlds in some:
                left &= worlds
            if not left:
                return tuple(who for who, _worlds in some)
    return ()


# ── 出題 ──────────────────────────────────────────────────────────────

def _attempt(rng: random.Random, level: str, fresh: bool = False) -> Case | None:
    guests = rng.sample(GUESTS, SEATS)
    names = [g.name for g in guests]
    wears = [key for key, (_words, n) in WEARS.items() for _ in range(n)]
    wears += [""] * (SEATS - len(wears))
    rng.shuffle(wears)
    eaten = set(rng.sample(range(SEATS), rng.randint(6, 9)))
    ate = [s in eaten for s in range(SEATS)]
    known = rng.sample(range(SEATS), _KNOWN[level])
    start, todo = tuple(known), list(known)
    said: list[Clue | None] = [None] * SEATS
    kinds: Counter[str] = Counter()
    worlds, effort = _facts(ate, known), []
    while len(known) < SEATS:
        if not todo:
            return None
        who = todo.pop(0)
        sayings = _sayings(ate, who, names, wears)
        if fresh:
            sayings = [c for c in sayings if c.kind != "pair"] + rng.sample([c for c in sayings if c.kind == "pair"], 24) + _new_sayings(rng, ate, who, names, wears)
        clue = _choose(rng, level, worlds, ate, known, kinds, bool(todo), sayings, {c.text for c in said if c}, 2 if fresh else 0)
        if clue is not None:
            said[who], worlds = clue, worlds & clue.worlds
            kinds[clue.kind] += 1
        found = [s for s in forced(worlds) if s not in known]
        if not found and not todo:
            return None
        rng.shuffle(found)
        steps = sorted((len(reason(ate, said, known, s, _MOST[level])) or 9, s) for s in found[:4])       # 先走最容易的一步
        if steps:
            size, seat = steps[0]
            if size == 9 and not todo:
                return None
            if size < 9:
                effort.append(size)
                known.append(seat)
                todo.append(seat)
    if sum(c is not None for c in said) < 11:                                                         # 太多位沒有話說
        return None
    more = Counter(effort)
    if level == "easy" and more[2] > 1 or level == "normal" and (more[2] < 3 or more[3] > 1) or level == "hard" and more[2] + more[3] < 5:
        return None
    thieves, others = [names[s] for s in sorted(eaten)], [names[s] for s in range(SEATS) if s not in eaten]
    a, c = rng.sample(thieves, 2)
    return Case(level, tuple(names), tuple(g.variety for g in guests), tuple(wears), tuple(ate), start, tuple(said), tuple(rng.sample(CHATTER, SEATS)),
                rng.choice(FOODS), rng.choice(ENDINGS).format(a=a, b=rng.choice(others), c=c), tuple(effort))


def _choose(rng: random.Random, level: str, worlds: int, ate: Sequence[bool], known: Sequence[int], kinds: Counter[str], waiting: bool,
            sayings: list[Clue], used: set[str], cap: int = 0) -> Clue | None:
    """挑一句：會往前走一步，但不要一下子說完。沒有合適的就說些別的。"""
    sure = set(forced(worlds))
    ready = bool(sure - set(known))                                                                   # 不靠這一句也還有路走
    base, size = _facts(ate, known), worlds.bit_count()
    best: tuple[float, Clue] | None = None
    rng.shuffle(sayings)
    looked = 0
    for clue in sayings:
        if kinds[clue.kind] >= (cap or 3) + (clue.kind in ("cross", "near", "pair")) or clue.text in used or looked >= 48:
            continue
        looked += 1
        both = worlds & clue.worlds
        left = both.bit_count()
        if left == size:
            continue                                                                                  # 已經知道的事
        gain = len([s for s in forced(both) if s not in sure])
        if not gain and not ready and not waiting:
            continue
        score = abs(gain - 1) * 3 + rng.random() * 2 - 2.2 * left / size
        if level != "easy" and (best is None or score < best[0]):                                    # 只會再加分，已經輸了就不用算
            score += len([s for s in forced(base & clue.worlds) if s not in known]) * _ALONE[level]
        if best is None or score < best[0]:
            best = score, clue
    return best[1] if best else None


@lru_cache(maxsize=8)
def make(key: str, level: str) -> Case:
    """`key` 一樣，題目就一樣。"""
    for n in range(400):
        rng = random.Random(f"{key}/{level}/{n}")
        case = _attempt(rng, level, _fresh(key))
        if case is not None:
            return _told(case, key, rng) if _fresh(key) else case
    raise RuntimeError(f"出不了題：{key} {level}")                                                     # 量過：平均不到 5 次


def _told(case: Case, key: str, rng: random.Random) -> Case:
    """換上每一位自己的口頭禪；有日期的再接上那一週的故事。"""
    chatter = tuple(rng.choice(dinner_story.HABITS[name]) for name in case.names)
    if not key[:1].isdigit():
        return case._replace(chatter=chatter)
    night = dinner_story.night(date.fromisoformat(key))
    free = [s for s in range(SEATS) if case.names[s] not in night.opening + night.ending]             # 故事裡已經有名字的，不再輪到牠
    a, c = rng.sample([case.names[s] for s in free if case.ate[s]], 2)
    b = rng.choice([case.names[s] for s in free if not case.ate[s]])
    return case._replace(chatter=chatter, food=night.food, ending=night.ending.format(a=a, b=b, c=c), week=night.week, opening=night.opening)


def daily_level(day: date) -> str:
    return _WEEK[day.weekday()]


def daily(day: date) -> Case:
    return make(day.isoformat(), daily_level(day))


# ── 一件案子玩到哪裡 ──────────────────────────────────────────────────

class Hint(NamedTuple):
    seat: int
    ate: bool
    because: tuple[int, ...]                                 # 要合起來看誰說的話


class Play:
    """一件案子和認出了哪幾位。"""

    def __init__(self, case: Case, known: Sequence[int] = ()) -> None:
        self.case = case
        self.known = [*case.start, *(s for s in known if s not in case.start)]

    @property
    def solved(self) -> bool:
        return len(self.known) == SEATS

    def worlds(self) -> int:
        out = _facts(self.case.ate, self.known)
        for who in self.known:
            clue = self.case.clues[who]
            if clue is not None:
                out &= clue.worlds
        return out

    def ready(self) -> dict[int, bool]:
        """現在推得出來、還沒認出的。"""
        return {s: ate for s, ate in forced(self.worlds()).items() if s not in self.known}

    def because(self, seat: int) -> tuple[int, ...]:
        return reason(self.case.ate, self.case.clues, self.known, seat)

    def answer(self, seat: int, ate: bool) -> str:
        """right：認出來了；wrong：跟已經說的話對不起來；unsure：線索還不夠（猜對也不算）。"""
        ready = self.ready()
        if seat not in ready:
            return "unsure"
        if ready[seat] != ate:
            return "wrong"
        self.known.append(seat)
        return "right"

    def hint(self) -> Hint | None:
        """最容易的下一步。"""
        steps = [Hint(s, ate, self.because(s)) for s, ate in self.ready().items()]
        return min(steps, key=lambda h: (len(h.because), h.seat)) if steps else None

    def used_up(self, seat: int) -> bool:
        """這一句話能說的都已經知道了：畫面上變淡。"""
        clue = self.case.clues[seat]
        base = _facts(self.case.ate, self.known)
        return clue is None or base & clue.worlds == base
