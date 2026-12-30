"""毛孔釣魚怎麼算：六份餌一輪，一兩分鐘（使用者 2026-12-30 同意「釣魚」）。純規則，不碰 Tk；畫面在 `play_fishing`。

點水面放線，附近的影子會游過來。先輕輕碰一兩下，真的咬住時浮標沉下去，這時候點才釣得起來；太早點會嚇跑牠。
大的要按住拉，牠掙扎的時候放手。沒釣到只是少一份餌，不會少別的。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import fish_book as book

BAITS = 6
LEFT, RIGHT = 6.0, 66.0                                     # 水池裡游得到的地方（格）
SEES = 19.0                                                 # 多近的影子會注意到
SLOW = 3.0                                                  # 附近沒有影子：過幾秒一定有一隻過來看
LONGEST = 12.0                                              # 從放線到咬住最多幾秒
BITE = (1.0, .9, .8)                                        # 咬住多久才放掉：小、中、大
EARLY = .22                                                 # 咬住之前多久牠先豎起耳朵；感情越好越早
_PACE = (7.5, 6.0, 4.5)                                     # 每秒游幾格
_LUCK = (6, 4, 1)                                           # 小、中、大各多常出現
_FRESH = 2.2                                                # 還沒釣過的常出現一點


# ── 記得的事（`life["play"]["fish"]`） ────────────────────────────────

def fresh() -> dict[str, Any]:
    """caught：每一種釣過幾次、最大幾微米。"""
    return {"caught": {}}


def clean(data: Any) -> dict[str, Any]:
    out = fresh()
    if not isinstance(data, dict):
        return out
    caught = data.get("caught")
    for name, row in caught.items() if isinstance(caught, dict) else ():
        fish = book.FISH_BY_ID.get(name)
        try:
            times, best = int(row[0]), int(row[1])
        except (TypeError, ValueError, OverflowError, IndexError, KeyError):
            continue
        if fish is not None and times > 0:
            out["caught"][name] = [min(9999, times), max(fish.least, min(fish.most, best))]
    return out


def keep(log: dict[str, Any], fish: book.Fish, long: int) -> tuple[bool, bool]:
    """記下這一條：是不是第一次、是不是比以前都大。"""
    row = log["caught"].get(fish.id)
    first, bigger = row is None, row is not None and long > row[1]
    log["caught"][fish.id] = [1, long] if row is None else [min(9999, row[0] + 1), max(row[1], long)]
    return first, bigger


# ── 水裡的影子 ────────────────────────────────────────────────────────

@dataclass
class Shadow:
    fish: book.Fish
    long: int                                               # 幾微米
    x: float
    deep: float                                             # 離水面幾格
    way: int = 1
    turn: float = 0.0                                       # 再過幾秒換方向
    shy: float = 0.0                                        # 剛被嚇到：幾秒內不理餌


def shadow(rng: random.Random, today: date, log: dict[str, Any], others: tuple[str, ...] = ()) -> Shadow:
    """游進來一隻：這一季有的，沒釣過的多一點；水裡已經有的不重複。"""
    pool = [f for f in book.around(today) if f.id not in others]
    fish = rng.choices(pool, [_LUCK[f.size] * (1.0 if f.id in log["caught"] else _FRESH) for f in pool])[0]
    long = round(rng.triangular(fish.least, fish.most, fish.least + (fish.most - fish.least) * .4))
    way = rng.choice((-1, 1))
    return Shadow(fish, long, LEFT - 8 if way > 0 else RIGHT + 8, rng.uniform(7, 14) if fish.size < book.BIG else 13.0, way, rng.uniform(4, 9))


def swim(one: Shadow, dt: float, rng: random.Random) -> None:
    """平常慢慢游來游去；被嚇到的游得快。"""
    one.shy = max(0.0, one.shy - dt)
    one.turn -= dt
    one.x += one.way * _PACE[one.fish.size] * (3.2 if one.shy > 1.5 else 1.0) * dt
    if one.x < LEFT and one.way < 0 or one.x > RIGHT and one.way > 0:
        one.way, one.turn = -one.way, rng.uniform(4, 9)
    elif one.turn <= 0:
        one.way, one.turn = -one.way if rng.random() < .4 else one.way, rng.uniform(3, 7)


# ── 等牠咬 ────────────────────────────────────────────────────────────

@dataclass
class Line:
    """放下去的線。`step` 回傳剛發生的事：come 有影子過來、touch 輕輕碰一下、bite 咬住了、gone 放掉走了。"""

    x: float
    rng: random.Random
    nature: str = ""
    t: float = 0.0
    who: Shadow | None = None
    touches: list[float] = field(default_factory=list)      # 幾秒後碰一下
    bite_at: float = 0.0
    biting: float = 0.0                                     # 還咬著幾秒

    def step(self, dt: float, pond: list[Shadow]) -> str:
        self.t += dt
        if self.biting > 0:
            self.biting -= dt
            return "gone" if self.biting <= 0 else ""
        if self.who is None:
            near = [s for s in pond if s.shy <= 0 and abs(s.x - self.x) < (SEES if self.t < SLOW else 99.0)]
            if self.t < .7 or not near:
                return ""
            self.who = min(near, key=lambda s: abs(s.x - self.x))
            return "come"
        one = self.who
        if self.bite_at == 0.0:                             # 還在游過來
            far = self.x - one.x
            one.way = 1 if far > 0 else -1
            step = max(_PACE[one.fish.size] * 1.5, abs(far) / 2.2) * dt * (1.3 if self.nature == "lively" else 1.0)
            if abs(far) > max(1.0, step):
                one.x += one.way * step
                return ""
            one.x = self.x
            many = self.rng.choice((0, 1, 2, 2, 3) if self.nature != "shy" else (0, 1, 1))         # 害羞的很安靜，牠們比較不會試探
            at, self.touches = self.t + self.rng.uniform(.8, 1.7), []
            for _ in range(many):
                self.touches.append(at)
                at += self.rng.uniform(.8, 1.7)
            self.bite_at = max(self.t + .5, min(at, LONGEST))
            self.touches = [n for n in self.touches if n < self.bite_at - .45]
            return ""
        if self.t >= self.bite_at:
            self.biting = BITE[one.fish.size]
            return "bite"
        if self.touches and self.t >= self.touches[0]:
            self.touches.pop(0)
            return "touch"
        return ""

    def feels(self, bond: int) -> bool:
        """牠先知道快咬了：耳朵豎起來。"""
        return self.biting > 0 or self.bite_at > 0 and self.t >= self.bite_at - EARLY - .05 * bond


# ── 大的：按住拉、掙扎時放手 ──────────────────────────────────────────

@dataclass
class Reel:
    rng: random.Random
    nature: str = ""
    far: float = 1.0                                        # 還有多遠；0 就上來了
    tight: float = .25                                      # 線多緊；1 會斷
    t: float = 0.0
    fighting: bool = False
    turn: float = 1.1
    GIVE = 10.0                                             # 最多拉幾秒，牠也累了

    def step(self, dt: float, held: bool) -> str:
        """caught 拉上來了、snap 線斷了、slip 游走了。"""
        self.t += dt
        self.turn -= dt
        if self.turn <= 0:
            self.fighting = not self.fighting
            self.turn = self.rng.uniform(.6, 1.0) if self.fighting else self.rng.uniform(1.1, 1.8)
        soft = .8 if self.nature == "cuddly" else 1.0
        if held:
            self.tight += (1.1 if self.fighting else .27) * soft * dt
            self.far -= (.03 if self.fighting else .27) * dt
        else:
            self.tight -= .75 * dt
            self.far += (.13 if self.fighting else .04) * dt
        self.tight, self.far = max(0.0, self.tight), min(1.15, self.far)
        if self.far <= 0:
            return "caught"
        if self.tight >= 1:
            return "snap"
        if self.t >= self.GIVE:
            return "caught" if self.far < .2 else "slip"
        return ""
