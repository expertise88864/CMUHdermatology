"""兩隻碰面：挑一件事一起做、記下交情（使用者 2026-12-30）。`PairMixin` 混進 `DeskPetController`。

自己走過去只在沒有人用電腦的時候；你把兩隻放在一起，就在原地演，不走路。看診中都不演。
"""
from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

from . import duets, friends, kin, life, lines, model
from . import tricks as tricks_mod

SOCIAL_SECS = (240.0, 540.0)                                # 兩隻碰面以後，隔多久才再一起做一件事
_REACH = 40                                                 # 兩隻的身體離多近算碰面
_SEEK = 1 / 90                                              # 都有空又離很遠：平均一分半，一隻會走去找另一隻
_TRACK = 300.0                                              # 賽跑跑多遠


class PairMixin:
    root: Any
    state: model.PetState
    views: dict[int, Any]
    rng: random.Random
    quiet: bool
    bounds: Callable[[Any], tuple[float, float]]
    today: Callable[[], Any]
    mark: Callable[[], None]
    wake_fast: Callable[[], None]
    _show_events: Callable[[Any], None]

    _last_scene = ""

    def _close(self, a: Any, b: Any, more: float = _REACH) -> bool:
        return a.surface == b.surface and abs(a.y - b.y) <= 6 and abs(a.x - b.x) <= a.extent()[0] + b.extent()[0] + more

    def _social(self) -> None:
        vs = [v for v in self.views.values() if v.sink == 0 and not v.busy and v.social_cd <= 0]
        for i, a in enumerate(vs):
            for b in vs[i + 1:]:
                if self._close(a, b) and (a.pet.stage or b.pet.stage):
                    a.social_cd = b.social_cd = self.rng.uniform(*SOCIAL_SECS)
                    self._interact(a, b)
                    return
        if len(grown := [v for v in vs if v.pet.stage]) > 1 and self.rng.random() < _SEEK:
            self._seek(*self.rng.sample(grown, 2))

    def _seek(self, a: Any, b: Any) -> None:
        """離很遠、好一陣子沒碰面：`b` 走去找 `a`。"""
        if a.surface != b.surface or abs(a.y - b.y) > 6:
            return
        a.social_cd = b.social_cd = self.rng.uniform(*SOCIAL_SECS)
        side = 1 if b.x >= a.x else -1
        b.walk_to(a.x, follow=a, offset=side * (a.extent()[0] + b.extent()[0]) * duets.BESIDE, speed=2.0, timeout=60.0,
                  then=lambda: None if a.busy or a.sink else self._interact(a, b))

    # ── 你把牠放在另一隻旁邊 ──
    def put_beside(self, v: Any) -> None:
        """落地一下下以後，旁邊有閒著的就一起做一件不用走路的事。"""
        self.root.after(900, lambda: self._beside(v))

    def _beside(self, v: Any) -> None:
        if self.quiet or self.views.get(v.pet.id) is not v or v.state != "idle" or v.sink or v.bubbles:
            return
        near = [o for o in self.views.values() if o is not v and o.state == "idle" and not o.sink and not o.bubbles and self._close(v, o)]
        if not near:
            return
        other = min(near, key=lambda o: abs(o.x - v.x))
        v.social_cd = other.social_cd = self.rng.uniform(*SOCIAL_SECS)
        self._interact(v, other, still=True)
        self.wake_fast()

    # ── 做哪一件 ──
    def _interact(self, a: Any, b: Any, still: bool = False) -> None:
        """`still`：在原地演，不走過去。"""
        if b.pet.stage == 0 or a.pet.stage == 0:
            self._mind_egg(*((a, b) if b.pet.stage == 0 else (b, a)), still)
            return
        scene = friends.choose(self.state, a.pet, b.pet, self._last_scene, self.rng)
        while still and scene in ("chase", "race"):
            scene = friends.choose(self.state, a.pet, b.pet, self._last_scene, self.rng)
        self._perform(a, b, scene, still)

    def _mind_egg(self, big: Any, egg: Any, still: bool) -> None:
        """顧蛋的窩在旁邊；其他的摸一摸。"""
        def _here() -> None:
            big.dir = 1 if egg.x > big.x else -1
            egg.wob = .6
            egg.emit("heart", 2)
            if big.pet.id in egg.pet.kin:
                big.play(duets.warm(life.pick(self.state, duets.WARM, self.rng)))
            else:
                big.say(self.rng.choice(("要快點長大喔", "乖乖～", "我會保護你")), 1.8)
        side = 1 if big.x > egg.x else -1
        if still:
            _here()
        else:
            big.walk_to(egg.x + side * (egg.extent()[0] + 10), then=_here)

    def _perform(self, a: Any, b: Any, scene: str, still: bool = False) -> None:
        self._last_scene = scene
        if scene == "chase":
            self._chase(a, b)
        elif scene == "race":
            self._race(a, b)
        else:
            self._duet(a, b, scene, still)

    # ── 一起演 ──
    def _pick(self, rows: Any) -> tuple[str, str]:
        pairs = dict(rows)
        first = life.pick(self.state, pairs, self.rng)
        return first, pairs[first]

    def _duet(self, a: Any, b: Any, scene: str, still: bool) -> None:
        trick, words, after = "", ("", ""), ("", "")
        if scene == "teach":
            trick = friends.lesson(a.pet, b.pet)
            if not trick:                                   # 會的那一隻當老師
                a, b = b, a
                trick = friends.lesson(a.pet, b.pet)
            if not trick:
                scene = "greet"
        if scene == "teach":
            told = self.rng.choice(duets.TEACH).format(trick=tricks_mod.TRICKS[trick])
            words, after = (told, self.rng.choice(duets.TRIED)), (self.rng.choice(duets.GOOD), "")
        elif scene == "greet":
            words = self._pick(lines.MEET)
        elif scene == "cuddle":
            words = (life.pick(self.state, lines.CUDDLE, self.rng) if self.rng.random() < .6 else "", "")      # 靠在一起，不一定要說話
        else:
            words = self._pick(duets.WORDS[scene])
            if scene == "stare":
                after = self._pick(duets.STARE_END)
        duet = duets.build(scene, words, after, trick, self.rng)
        side = 1 if b.x >= a.x else -1

        def _start() -> None:
            if self.quiet or a.busy and a.state != "goto" or b.busy or self.views.get(a.pet.id) is not a:
                return
            a.goal = None
            toward = 1 if b.x >= a.x else -1
            a.dir = -toward if duet.facing == duets.OUT else toward
            b.dir = toward if duet.facing == duets.OUT else -toward
            b.play(duet.second)
            a.play(duet.first, then=lambda: self._met(a, b, scene, trick))

        if still or scene == "greet":
            _start()
            return
        a.state, a.t = "idle", 8.0                          # 等牠走過來
        b.walk_to(a.x + side * (a.extent()[0] + b.extent()[0]) * duet.apart, then=_start)

    def _met(self, a: Any, b: Any, scene: str, trick: str = "") -> None:
        """做完了：記下來。剛好變成搭檔會說一句，相簿也留一張。"""
        self.mark()
        if trick and friends.taught(self.state, a.pet, b.pet, trick):
            b.say(self.rng.choice(duets.DONE), 2.4)
            b.emit("spark", 3)
        grown = friends.met(self.state, a.pet, b.pet, scene, self.today())
        if not grown:
            return
        kind = friends.KIND[friends.between(self.state, a.pet, b.pet)["kind"]]
        words = kind.line.format(other=b.pet.name) if grown == "new" else f"我跟{b.pet.name}是老{kind.name}了" if kind.id != "teach" else f"我跟{b.pet.name}教來教去好久了"
        for v in (a, b):
            v.emit("heart", 3)
        self._show_events([model.Event("pals", a.pet.id, words, f"{b.pet.id}:{grown}")])

    # ── 要跑的 ──
    def _chase(self, a: Any, b: Any) -> None:
        lo, hi = self.bounds(b)
        away = 1 if b.x >= a.x else -1
        b.walk_to(min(max(b.x + away * 220, lo), hi), speed=2.0, timeout=3.0)

        def _caught() -> None:
            a.say(life.pick(self.state, lines.CAUGHT, self.rng), 1.6)
            b.emit("heart")
            self._met(a, b, "chase")
        a.walk_to(b.x, follow=b, offset=-away * b.extent()[0], speed=2.4, timeout=7.0, then=_caught)

    def _race(self, a: Any, b: Any) -> None:
        """同一邊跑到底；誰快一點看運氣，活潑的常常快一點。"""
        lo, hi = max(self.bounds(a)[0], self.bounds(b)[0]), min(self.bounds(a)[1], self.bounds(b)[1])
        way = 1 if hi - max(a.x, b.x) >= min(a.x, b.x) - lo else -1
        goal = min(max((max(a.x, b.x) if way > 0 else min(a.x, b.x)) + way * _TRACK, lo), hi)
        done: list[Any] = []
        a.say(self.rng.choice(duets.RACE), 1.4)

        def _in(v: Any) -> None:
            done.append(v)
            if len(done) == 1:
                v.say(self.rng.choice(duets.WON), 2.2)
                v.spring.kick(.3)
                v.emit("spark", 3)
                return
            v.say(self.rng.choice(duets.LOST), 2.0)
            v.emit("sweat")
            friends.won(self.state, done[0].pet, v.pet)
            self._met(done[0], v, "race")
        gap = (a.extent()[0] + b.extent()[0]) * .8
        ahead = max((a, b), key=lambda v: v.x * way)        # 前面的那一隻終點也遠一點，不會疊在一起
        for v in (a, b):
            quick = 2.0 + self.rng.random() * .5 + (.2 if v.pet.nature == "lively" else -.15 if v.pet.nature == "sleepy" else 0)
            v.walk_to(goal - (0 if v is ahead else way * gap), speed=quick, timeout=9.0, then=lambda v=v: _in(v))

    # ── 一起睡 ──
    def tuck_in(self, v: Any) -> bool:
        """你離開很久，要睡了：午睡搭檔在別的地方，就先走到牠旁邊。正在走是 True。"""
        if v.state == "goto" or v.tucked or v.surface is not None or not v.pet.stage:
            return bool(v.state == "goto")
        v.tucked = True
        others = {o.pet.id: o for o in self.views.values() if o.surface is None and o.pet.stage and not o.sink}
        mate = friends.partner(self.state, v.pet, "nap", [o.pet for o in others.values()])
        if mate is None or mate.id > v.pet.id:              # 後來的那一隻走過去
            return False
        o = others[mate.id]
        side = 1 if v.x >= o.x else -1
        gap = (v.extent()[0] + o.extent()[0]) * duets.NEAR
        if abs(v.x - o.x) <= gap + 6:
            return False

        def _there() -> None:
            v.dir = -side
        v.walk_to(o.x + side * gap, speed=2.0, timeout=90.0, then=_there)
        return True

    def ask_keepers(self, egg_id: int) -> None:
        from .kin_view import KeeperWindow
        KeeperWindow(self, egg_id)

    def open_tree(self, pet_id: int) -> None:
        from .kin_view import TreeWindow
        TreeWindow(self, pet_id)

    def keepers_can_be_asked(self, pet: Any) -> bool:
        return pet.stage == 0 and bool(kin.able(self.state))
