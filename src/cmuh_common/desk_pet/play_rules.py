"""陪小蟎玩的六種遊戲怎麼算：猜拳、三個杯子、拔河、頭頂疊疊樂、教牠一招、拍照（使用者 2026-12-28）。

只有規則和記得的事，不碰 Tk；畫面在 `play_games`。都可以不玩、玩到一半走開，不會少什麼。
"""
from __future__ import annotations

import itertools
import math
import random
import zlib
from typing import Any, NamedTuple

GAMES = {"hands": "猜拳", "cups": "猜杯子", "tug": "拔河", "stack": "頭頂疊疊樂", "trick": "教牠一招", "snap": "拍一張照"}

# ── 記得的事（`life["play"]`） ────────────────────────────────────────

def fresh() -> dict[str, Any]:
    """hands 你出拳的習慣、shift 牠換過幾次習慣、stack 疊過最多幾樣、cups 猜到第幾級、tug 拔河贏過幾次、tricks 每一招練了幾次、
    offer 牠會不會自己拿玩具來、offered 上次是哪個診次來的。"""
    return {"hands": [0] * 12, "shift": 0, "stack": 0, "cups": 0, "tug": 0, "tricks": {}, "offer": True, "offered": ""}


def clean(data: Any) -> dict[str, Any]:
    out = fresh()
    if not isinstance(data, dict):
        return out

    def number(value: Any) -> int:
        return max(0, min(9999, int(value)))
    out["offer"], out["offered"] = data.get("offer") is not False, str(data.get("offered") or "")[:20]
    for name in ("shift", "stack", "cups", "tug"):
        try:
            out[name] = number(data[name])
        except (KeyError, TypeError, ValueError, OverflowError):
            pass
    try:
        out["hands"] = [number(data["hands"][n]) for n in range(12)]
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        pass
    try:
        out["tricks"] = {k: number(n) for k, n in data["tricks"].items() if k in TRICKS}
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
        pass
    return out


def menu_name(play: dict[str, Any], kind: str) -> str:
    """選單上的名字，後面寫最好的一次；還沒有就只寫名字。"""
    best = {"cups": (play["cups"], "猜到第 {} 級"), "stack": (play["stack"], "最高 {} 樣"), "tug": (play["tug"], "贏過 {} 次"),
            "trick": (len(known(play)), f"會 {{}}/{len(TRICKS)} 招")}.get(kind, (0, ""))
    return GAMES[kind] + (f"（{best[1].format(best[0])}）" if best[0] else "")


# ── 猜拳 ──────────────────────────────────────────────────────────────

HANDS = ("剪刀", "石頭", "布")                              # 後一個贏前一個
FIRST = 3                                                   # 這一局的第一拳：上一拳算「沒有」
_KNOWN = 4                                                  # 同樣的情形看過幾次，才敢猜
_LEAN = {"cuddly": (2, 2, 3), "glutton": (2, 4, 2), "lively": (4, 2, 2), "sleepy": (1, 3, 3), "shy": (3, 1, 3), "curious": (1, 1, 1)}
GLANCES = ("up", "back", "front")


def beats(hand: int) -> int:
    """哪一拳贏得了它。"""
    return (hand + 1) % 3


def winner(yours: int, its: int) -> int:
    """1 是你贏、-1 是牠贏、0 平手。"""
    return 0 if yours == its else 1 if yours == beats(its) else -1


def saw(table: list[int], last: int, hand: int) -> None:
    """記下你上一拳出 `last` 之後出了什麼；太久以前的慢慢淡掉。"""
    row = last * 3
    table[row + hand] += 1
    if sum(table[row:row + 3]) > 24:
        for n in range(row, row + 3):
            table[n] //= 2


def guess(table: list[int], last: int) -> int | None:
    """猜你下一拳會出什麼；看不出習慣就是 None。"""
    row = table[last * 3:last * 3 + 3]
    top = max(row)
    return row.index(top) if sum(row) >= _KNOWN and top * 2 > sum(row) else None


def often(table: list[int], hand: int) -> bool:
    """你是不是真的最常出這個：看過十拳以上，而且占一半。"""
    return sum(table) >= 10 and sum(table[hand::3]) * 2 >= sum(table)


def choose(table: list[int], last: int, nature: str, rng: random.Random) -> tuple[int, bool]:
    """牠出什麼、是不是照你的習慣猜的。六成的時候會用猜的，不會每次都料中。"""
    expected = guess(table, last)
    if expected is not None and rng.random() < .6:
        return beats(expected), True
    return rng.choices(range(3), _LEAN[nature])[0], False


def glance(pet_id: int, shift: int, hand: int) -> str:
    """想好要出什麼的時候，眼睛會飄去哪裡：每一隻不一樣，看得出來就贏得了牠。"""
    ways = tuple(itertools.permutations(GLANCES))
    return ways[(zlib.crc32(f"glance{pet_id}".encode()) + shift) % len(ways)][hand]


# ── 三個杯子 ──────────────────────────────────────────────────────────

TOP_LEVEL = 9


class Swap(NamedTuple):
    a: int                                                  # 哪兩個位子對調；一樣的是假動作
    b: int
    secs: float


def shuffle(level: int, rng: random.Random) -> list[Swap]:
    """越後面換越多次、越快；不會馬上換回來。"""
    secs = max(.2, .56 - .045 * level)
    out: list[Swap] = []
    pairs = [(0, 1), (1, 2), (0, 2)]
    for n in range(2 + level):
        if level >= 4 and n and rng.random() < .15:
            at = rng.randrange(3)
            out.append(Swap(at, at, secs * .8))
            continue
        last = next((s for s in reversed(out) if s.a != s.b), None)
        a, b = rng.choice([p for p in pairs if last is None or p != (min(last.a, last.b), max(last.a, last.b))])
        out.append(Swap(a, b, secs) if rng.random() < .5 else Swap(b, a, secs))
    return out


def after_swaps(at: int, swaps: list[Swap]) -> int:
    """東西最後在哪個位子。"""
    for s in swaps:
        at = s.b if at == s.a else s.a if at == s.b else at
    return at


# ── 拔河 ──────────────────────────────────────────────────────────────

WIN_AT = 20.0                                               # 往你這邊拖幾格就贏；往回一樣多是牠贏
_SLACK, _FULL = 16.0, 42.0                                   # 手離多遠繩子才拉緊、多遠是最用力
_LIGHT, _TIRING = .45, .5                                    # 多輕不會累；用全力拉幾秒手就沒力了
#: 一口氣撐多久、換氣多久、力氣多大
RHYTHM = {"cuddly": (1.7, .9, .9), "glutton": (2.4, 1.0, 1.0), "lively": (1.0, .55, .95), "sleepy": (1.8, 1.4, .92), "shy": (1.5, .9, .82), "curious": (1.6, .8, .9)}


class Tug:
    """繩子的兩端：`at` 是牠被拖過來幾格，負的是你被拖過去。牠撐一陣子就要換氣，那時候最好拉。

    牠撐著的時候硬拉，你的手會沒力（`tired`）：先輕輕拉住，等牠換氣再用力。"""

    def __init__(self, nature: str, rng: random.Random, friends: int = 0) -> None:
        self.hold, self.breath, power = RHYTHM[nature]
        self.power = power + .06 * friends
        self._rng = rng
        self.at = self.force = self.shake = self._rate = self.tired = 0.0
        self.easing, self._left, self.rounds = False, self.hold, 0

    def step(self, dt: float, hand: float) -> int:
        """`hand` 是你的手離牠原來的位子幾格。1 是你贏、-1 是牠贏。"""
        self._left -= dt
        if self._left <= 0:
            self.easing = not self.easing
            self.rounds += self.easing
            self._left = (self.breath if self.easing else self.hold) * self._rng.uniform(.75, 1.3)
        pull = max(0.0, min(1.0, (hand - self.at - _SLACK) / _FULL))
        change = -.1 if self.easing else (pull - .3) * _TIRING if pull > _LIGHT else -.75
        self.tired = max(0.0, min(1.0, self.tired + change * dt))
        was, self.force = self.force, pull * (1 - .7 * self.tired)
        self._rate += (max(0.0, self.force - was) / max(dt, .001) - self._rate) * min(1.0, dt * 9)
        most = self.power - min(.42, .05 * self.rounds)     # 越久越沒力，不會沒完沒了
        its = .25 if self.easing else max(min(most, self.force * .97), most * (.62 if .12 < pull <= _LIGHT else 1))       # 撐住的時候怎麼拉都拉不動
        yank = 3.5 * self._rate if self.easing else 0.0     # 換氣的那一下用力一扯，最有用
        self.at += max(-8.0, min(26.0, 11 * (self.force - its) + yank)) * dt
        self.shake = min(self.force, its) if self.force > .35 else 0.0
        return 1 if self.at >= WIN_AT else -1 if self.at <= -WIN_AT else 0


# ── 頭頂疊疊樂 ────────────────────────────────────────────────────────

FULL = 12                                                   # 疊到這麼多就碰到天花板了
_HALF = 6.0                                                 # 東西有幾格寬的一半


class Pile:
    """頭上那一疊：`xs` 是每一樣離頭中間幾格。搖得太斜就垮。"""

    def __init__(self, nature: str = "curious") -> None:
        self.xs: list[float] = []
        self.sway = self._v = self._age = 0.0
        self._fidget = {"lively": .5, "sleepy": .35, "glutton": .15}.get(nature, .2)
        self._pace = {"lively": 3.1, "sleepy": 1.1}.get(nature, 1.9)

    @property
    def lean(self) -> float:
        return sum(self.xs) / len(self.xs) if self.xs else 0.0

    def add(self, x: float) -> str:
        """放一樣上去：perfect 正中間、ok 放上去了、miss 沒放到。"""
        x -= self.sway * self._bend(len(self.xs))           # 你看到的是正在晃的那一疊
        under = self.xs[-1] if self.xs else 0.0
        if abs(x - under) > _HALF * (1.0 if self.xs else .85):
            return "miss"
        perfect = abs(x - under) <= 1.0
        self.xs.append(under if perfect else x)
        self._v += 0.0 if perfect else (x - under) * (.6 + .12 * len(self.xs))
        if perfect:
            self._v *= .3
        return "perfect" if perfect else "ok"

    def step(self, dt: float) -> bool:
        """搖一下。垮了就是 True。"""
        self._age += dt
        many = len(self.xs)
        while dt > 0:
            h = min(dt, 1 / 60)
            dt -= h
            pull = self.lean * .8 + math.sin(self._age * self._pace) * self._fidget * many / 6
            self._v += (-(26 - many * 1.2) * (self.sway - pull) - 2.6 * self._v) * h
            self.sway += self._v * h
        return many > 1 and abs(self.sway + self.lean * .4) > 3.0

    def x(self, n: int) -> float:
        """第 n 樣現在在哪裡：越上面晃得越多。"""
        return self.xs[n] + self.sway * self._bend(n)

    @staticmethod
    def _bend(n: int) -> float:
        return float(((n + 1) / 6) ** 1.4)


# ── 教牠一招 ──────────────────────────────────────────────────────────

TRICKS = {"stand": "站起來", "jump": "跳起來", "down": "趴下", "spin": "轉圈圈"}
LEARNT = 4                                                  # 做對又吃到幾次就學會


def knows(play: dict[str, Any], trick: str) -> bool:
    return play["tricks"].get(trick, 0) >= LEARNT


def known(play: dict[str, Any]) -> list[str]:
    return [t for t in TRICKS if knows(play, t)]


def practised(play: dict[str, Any], trick: str) -> bool:
    """做了那一招而且吃到了：多練一次；剛好學會是 True。"""
    before = knows(play, trick)
    play["tricks"][trick] = min(9999, play["tricks"].get(trick, 0) + 1)
    return not before and knows(play, trick)


def zone(ahead: float, up: float) -> str:
    """餅乾屑拿在哪裡（往前幾格、離地幾格）：mouth 嘴邊、high 頭上、sky 更高、low 前面的地上。"""
    if 1 < ahead < 19 and 7 < up < 25:
        return "mouth"
    if abs(ahead) <= 17 and 25 <= up < 46:
        return "high"
    if abs(ahead) <= 24 and 46 <= up < 100:
        return "sky"
    return "low" if 8 <= ahead < 38 and up <= 7 else ""


class Lure:
    """看著餅乾屑的動作，決定牠要做哪一招。"""

    def __init__(self) -> None:
        self.where, self.held, self._crossed, self._side, self._age = "", 0.0, [-9.0], 0, 0.0

    def step(self, dt: float, ahead: float, up: float, facing: int, play: dict[str, Any]) -> str:
        """要做的那一招；還沒看懂是空的。學會的一下就懂，還在學的要多拿一會兒。"""
        self._age += dt
        at = zone(ahead, up)
        self.held = self.held + dt if at == self.where else 0.0
        self.where = at
        side = facing * (1 if ahead > 4 else -1 if ahead < -4 else 0)
        if side and side != self._side:
            if self._side:
                self._crossed = [t for t in self._crossed if self._age - t < 2.2] + [self._age]
            self._side = side
            if len(self._crossed) >= 2 and up < 60:
                self.forget()
                return "spin"
        want = {"high": "stand", "sky": "jump", "low": "down"}.get(at, "")
        if want and self.held >= (.25 if knows(play, want) else .75):
            self.held = 0.0
            return want
        return ""

    def forget(self) -> None:
        self.held, self._crossed = 0.0, []


# ── 拍照：牠自己換姿勢，你挑時間按 ────────────────────────────────────

class Shot(NamedTuple):
    text: str                                               # 相簿裡寫的
    pose: str
    mood: str
    frame: int
    gaze: str
    secs: float
    odds: dict[str, float] = {}                             # 哪種性格比較常擺
    rare: bool = False                                      # 一下就過去的


SHOTS = (
    Shot("坐得好好的", "sit", "happy", 0, "", 1.3, {"cuddly": 2, "sleepy": 2}),
    Shot("歪著頭", "sit", "normal", 1, "front", 1.2, {"curious": 4}),
    Shot("揮揮手", "stand", "happy", 1, "", 1.2, {"lively": 2, "cuddly": 2}),
    Shot("萬歲", "up", "happy", 1, "", 1.0, {"lively": 4}),
    Shot("翻肚子", "belly", "happy", 1, "", 1.2, {"glutton": 4, "cuddly": 2}),
    Shot("捂著臉", "shy", "happy", 0, "", 1.3, {"shy": 5}),
    Shot("伸懶腰", "stretch", "sleep", 1, "", 1.1, {"sleepy": 3, "lively": 1.5}),
    Shot("湊過來看鏡頭", "sniff", "wow", 1, "", 1.0, {"curious": 4, "glutton": 2}),
    Shot("趴著", "loaf", "normal", 0, "front", 1.3, {"glutton": 2, "sleepy": 3, "shy": 2}),
    Shot("看旁邊", "sit", "normal", 0, "back", 1.0, {"shy": 3}),
    Shot("剛好閉眼睛", "sit", "sleep", 0, "", .45, rare=True),
    Shot("打呵欠", "sit", "yawn", 0, "", .6, {"sleepy": 5}, rare=True),
    Shot("滾到一半", "roll", "normal", 1, "", .5, {"lively": 3}, rare=True),
    Shot("被嚇到", "stand", "wow", 0, "", .5, {"shy": 3}, rare=True),
)
SHOT = {s.text: s for s in SHOTS}
SNAPS = 36                                                  # 隨手拍最多留幾張


def next_shot(nature: str, last: str, rng: random.Random) -> Shot:
    """下一個姿勢；一下就過去的大約五次一次。"""
    rare = rng.random() < .22
    rows = [s for s in SHOTS if s.text != last and s.rare == rare]
    return rng.choices(rows, [s.odds.get(nature, 1.0) for s in rows])[0]
