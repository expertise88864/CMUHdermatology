"""毛孔釣魚演出來的樣子（使用者 2026-12-30）。規則在 `fishing`，釣得到什麼在 `fish_book`，台詞在 `play_lines`。

牠坐在一個裝滿水的大毛孔旁邊，拿著釣竿。水裡看得到影子，影子就是那條魚的形狀。
你的動作只有點和按住：點水面放線，浮標沉下去再點一下；大的按住拉、掙扎時放手。放著不管牠自己收好。
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from ..ui_theme import plain_points
from . import fish_book as book
from . import fishing, play_art, poses, sprites, talk
from . import play_lines as words
from .play_games import HOLD, SHY, SIT, UP, Board, Game, Rows, ease
from .toys import FONT

EDGE = 19                                                   # 水池左邊離牠幾格
WIDE, TALL, SURFACE = 72, 24, 19                            # 水池多寬、多高、水面離地幾格
_SKY = 34.0                                                 # 釣竿頂端離地幾格


HAIR = (".....on", "....on.", "...on..", "...on..", "..on...", "..on...", ".onn...", ".onn...", ".onn...")


@lru_cache(maxsize=1)
def pond() -> Rows:
    """一個大毛孔的切面：外面一層角質、裡面粉紅的表皮，中間是水，底下比較深。"""
    rows = []
    for up in range(TALL, 0, -1):
        inset = round(6 * (1 - math.sin(min(1.0, up / 9) * math.pi / 2)))
        lip = up > SURFACE + 2                              # 開口的邊微微翹起來
        row = ""
        for x in range(WIDE):
            near = min(x, WIDE - 1 - x) - inset
            if near < 0 or near > 4 and up > SURFACE or lip and near > 4 or up == TALL and not 0 < near < 4:
                row += "."
            elif near == 0 or up == 1 or up == TALL or near == 4 and up > SURFACE:
                row += "o"
            elif near == 1 or up == 2:
                row += "T"
            elif near <= 3 or up <= 4:
                row += "P"
            else:
                row += "M" if up == SURFACE else "s" if up <= 9 else "N"
        rows.append(row)
    return tuple(rows)


@lru_cache(maxsize=128)
def facing(rows: Rows, way: int, dark: bool = False) -> Rows:
    """頭朝哪邊；`dark` 是水裡的影子。"""
    wide = max(len(r) for r in rows)
    out = [r.ljust(wide, ".") for r in rows]
    if way < 0:
        out = [r[::-1] for r in out]
    return tuple("".join("." if c == "." else "S" for c in r) for r in out) if dark else tuple(out)


class Fishing(Game):
    id = "fish"
    WAIT = 24.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.log: dict[str, Any] = self.play["fish"]
        self.board = board = Board(ctl, v.x, v.y, self.side, EDGE + WIDE + 4, 26, 74)
        board.empty = ""
        cv, sc = board.cv, board.sc
        board.add(pond(), EDGE + WIDE / 2, 0)
        board.add(facing(HAIR, self.side), EDGE + WIDE - 1, TALL - 1)
        self.glints = [board.add(("WWWW",)) for _ in range(3)]
        self.rod = [cv.create_line(0, 0, 1, 1, width=w * sc, fill=c, capstyle="round", smooth=True) for w, c in ((1.8, "#4a2f24"), (.8, "#c88a4a"))]
        self.thread = cv.create_line(0, 0, 1, 1, width=max(1, sc // 2), fill="#fffdf9")
        self.float = board.add(play_art.BOBBER)
        self.crumbs: list[int] = []
        self.note: list[int] = []
        self.told, self.held = 0.0, False
        cv.bind("<ButtonPress-1>", lambda e: self._down(e.x, e.y))
        cv.bind("<ButtonRelease-1>", lambda _e: self._up())
        self.pond: list[fishing.Shadow] = []
        self.items: dict[int, int] = {}                     # 哪一個影子是哪一張圖
        self.hello()
        self._ready()

    # ── 一輪 ──
    def _ready(self) -> None:
        self.baits = fishing.BAITS + (self.nature == "glutton")
        self.sorry = self.nature == "sleepy"                # 愛睏的：一輪有一次太早點不算
        self.haul: list[tuple[book.Fish, int]] = []
        self.line: fishing.Line | None = None
        self.reel: fishing.Reel | None = None
        self.idle, self.sink = 0.0, 0.0
        board = self.board
        assert board is not None
        self._tell("")
        board.drop(*self.crumbs)
        self.crumbs = [board.add(play_art.BAIT, EDGE + WIDE - 9 - 5 * n, SURFACE + 7) for n in range(self.baits)]
        while len(self.pond) < 3:
            self._join()
            self.pond[-1].x = self.rng.uniform(fishing.LEFT + 6, fishing.RIGHT - 6)       # 一開始就看得到，之後的從旁邊游進來
        if self.nature == "glutton" and self.times >= 2:
            self.say(words.EXTRA, 2.2)
        self.go("ready")

    def _join(self) -> None:
        one = fishing.shadow(self.rng, self.ctl.today(), self.log, tuple(s.fish.id for s in self.pond))
        self.pond.append(one)
        assert self.board is not None
        self.items[id(one)] = self.board.add(facing(one.fish.rows, one.way * self.side, True))

    def _leave(self, one: fishing.Shadow) -> None:
        self.pond.remove(one)
        assert self.board is not None
        self.board.drop(self.items.pop(id(one)))

    def _spend(self) -> None:
        """少一份餌。"""
        self.baits -= 1
        assert self.board is not None
        self.board.drop(self.crumbs.pop())
        self.line = None

    @property
    def lively(self) -> bool:
        return self.phase != "rest" or self.t < 2.0

    # ── 你的手 ──
    def _down(self, x: float, y: float) -> None:
        self.held = True
        assert self.board is not None
        self.tap(*self.board.cell(x, y))

    def _up(self) -> None:
        self.held = False

    def press(self) -> bool:
        """點牠：等咬的時候和點浮標一樣；一輪結束就再來一次。"""
        self.tap(-1.0, 0.0)
        return True

    def tap(self, ahead: float, up: float) -> None:
        self.idle = 0.0
        self.ctl.wake_fast()
        if self.phase == "rest":
            if self.t > .6:
                self._ready()
            return
        at = ahead - EDGE
        if self.phase == "ready" and self.t > .25:
            if fishing.LEFT - 2 <= at <= fishing.RIGHT + 2 and up > 3:
                self.line = fishing.Line(max(fishing.LEFT, min(fishing.RIGHT, at)), self.rng, self.nature)
                self._tell("")
                self.go("wait")
        elif self.phase == "wait" and self.line is not None and self.t > .4:
            self._strike(self.line, at)

    def _strike(self, line: fishing.Line, at: float) -> None:
        """往上提：咬著就釣到，還在試探就嚇跑了，還沒有影子過來就換個地方放。"""
        if line.biting > 0 and line.who is not None:
            self._hook(line.who)
        elif line.who is None:
            self.line = None
            self.go("ready")
            if fishing.LEFT <= at <= fishing.RIGHT:
                self.line = fishing.Line(at, self.rng, self.nature)
                self.go("wait")
        elif self.sorry:
            self.sorry = False
            self.pick((words.SPARED,), 1.8)
            line.t = min(line.t, line.bite_at - .6) if line.bite_at else line.t
        else:
            one = line.who
            one.shy, one.way = 2.6, -one.way
            self._spend()
            self.pick(words.SCARED)
            self.show(self.v, SIT, "wow", 1)
            self.go("miss")

    def _hook(self, one: fishing.Shadow) -> None:
        self.caught = one
        self.v.spring.kick(.2)
        if one.fish.size == book.BIG:
            self.reel, self.from_x = fishing.Reel(self.rng, self.nature), one.x
            self._tell(words.PULL, 2.8)
            self.go("reel")
        else:
            self._land()

    def _land(self) -> None:
        """離開水面，飛到牠頭上。"""
        one = self.caught
        self.start = (EDGE + one.x, float(SURFACE))
        first, bigger = fishing.keep(self.log, one.fish, one.long)
        self.news = words.NEW_FISH if first else words.BIG_FISH if bigger else ""
        self.haul.append((one.fish, one.long))
        nest = self.ctl.state.nest
        nest["fish"] = book.housed([*nest.get("fish", []), one.fish.id])
        self._leave(one)
        self._spend()
        self.reel, self.shown_name = None, False
        assert self.board is not None
        self.prize = self.board.add(facing(one.fish.rows, -self.side))
        self._splash(one.x)
        self.ctl.mark()
        self.go("land")

    def _splash(self, x: float) -> None:
        self.drops = [[EDGE + x + self.rng.uniform(-3, 3), float(SURFACE), self.rng.uniform(-14, 14), self.rng.uniform(24, 46), self.board.add(("M",)) if self.board else 0] for _ in range(7)]

    drops: list[list[float]] = []
    prize = 0

    # ── 每一格 ──
    def step(self, dt: float) -> bool:
        self.t += dt
        if self.note:
            self.told -= dt
            if self.told <= 0:
                self._tell("")
        busy = self.line.who if self.line is not None else None
        for one in self.pond:
            if one is not busy:
                fishing.swim(one, dt, self.rng)
        going = bool(getattr(self, "on_" + self.phase)(dt))
        if going and not self.over:
            self._draw(dt)
        return going

    def on_ready(self, dt: float) -> bool:
        self.show(self.v, HOLD, "normal", int(self.t / 1.6) % 2 if self.t > 1 else 0)
        if self.t > .5 and len(self.pond) < 3:
            self._join()
        return not self.bored(dt)

    def on_wait(self, dt: float) -> bool:
        line = self.line
        assert line is not None
        if line.who is None and self.t > .5 and len(self.pond) < 3:
            self._join()                                    # 釣得快的時候，水裡可能一條都不剩
        what = line.step(dt, self.pond)
        deep = 0.0
        if what == "touch":
            self.sink = 1.4
        elif what == "bite":
            self.sink = 4.0
            self.v.spring.kick(-.18)
            if self.times < 6:
                self.pick(words.BITE, .9)
        elif what == "gone":
            one = line.who
            if one is not None:
                one.shy, one.way = 2.0, -one.way
            self._spend()
            self.pick(words.GONE)
            self.show(self.v, SIT, "wow", 1)
            self.go("miss")
            return True
        if line.biting > 0:
            deep = 4.0 + math.sin(self.t * 30) * .6
        self.sink = max(deep, self.sink - 5 * dt)
        knows = line.feels(talk.bond_level(self.v.pet.bond))
        self.show(self.v, HOLD, "wow" if knows else "normal", 1 if knows else 0)
        return True

    def on_reel(self, dt: float) -> bool:
        reel, one = self.reel, self.caught
        assert reel is not None
        was = reel.fighting
        what = reel.step(dt, self.held)
        if reel.fighting and not was:
            self.pick(words.EASE, .9)
            self.v.spring.kick(-.12)
        away = fishing.RIGHT - 4
        one.x = 9 + (away - 9) * max(0.0, min(1.0, reel.far)) + (math.sin(self.t * 26) * 1.6 if reel.fighting else 0.0)
        one.deep = 7 + 6 * min(1.0, reel.far)
        one.way = 1
        self.show(self.v, HOLD, "wow" if reel.fighting else "normal", int(self.t / .16) % 2 if self.held else 0)
        if what == "caught":
            self._land()
        elif what:
            one.shy = 3.0
            self._spend()
            self.reel = None
            self.pick(words.SNAPPED if what == "snap" else words.SLIPPED, 1.8)
            self.show(self.v, SHY if what == "snap" else SIT, "wow", 0)
            self.go("miss")
        return True

    def on_miss(self, _dt: float) -> bool:
        if self.t > 1.3:
            self._next()
        return True

    def on_land(self, _dt: float) -> bool:
        board, t = self.board, self.t
        assert board is not None
        crown = self._crown()
        way = ease(t / .55)
        x = self.start[0] * (1 - way)
        up = self.start[1] + (crown - self.start[1]) * way + 16 * math.sin(math.pi * way)
        fish, long = self.haul[-1]
        if t > .55:
            up += abs(math.sin((t - .55) * 7)) * 1.6
        board.put(self.prize, x, up)
        if t > .5 and not self.shown_name:
            self.shown_name = True
            self._tell(f"{fish.name}　{long} 微米" + (f"　{self.news}" if self.news else ""), 2.4 if not self.news else 3.0)
            if self.news:
                self.v.emit("spark", 3)
                self.fans()
        self.show(self.v, UP, "happy", int(t / .3) % 2)
        if t > (2.1 if self.news else 1.6):
            board.drop(self.prize)
            self.prize, self.shown_name = 0, False
            self.v.emit("heart", 1)
            self._next()
        return True

    shown_name = False

    def _next(self) -> None:
        if self.baits > 0:
            self.go("ready")
            return
        if self.haul:
            self.cheer(False)
            self.say(words.HAUL.format(n=len(self.haul)), 4.0)
        else:
            self.show(self.v, SIT, "happy", 1)
            self.say(words.NO_HAUL, 4.0)
        best = max(self.haul, key=lambda row: row[1], default=None)
        self._tell(f"最大的是{best[0].name}，{best[1]} 微米" if best else "", 60.0)
        self.counted()
        self.go("rest")

    def on_rest(self, dt: float) -> bool:
        return not self.bored(dt)

    # ── 畫 ──
    def _crown(self) -> float:
        """頭頂離地幾格。"""
        sprite = sprites.render(self.v.look())
        top = min((y for y in range(sprite.h) for x in range(sprite.w // 2 - 3, sprite.w // 2 + 4) if sprite.at(x, y)), default=8)
        return float(sprites.BASELINE_ROW - top) + 1

    def _draw(self, _dt: float) -> None:
        board = self.board
        assert board is not None
        for n, item in enumerate(self.glints):
            board.put(item, EDGE + 12 + (n * 23 + self.t * 2.2 * (1 + n % 2)) % (WIDE - 24), SURFACE - 3 - 4 * (n % 2))
        for one in self.pond:
            item = self.items[id(one)]
            rows = one.fish.rows
            half = 4 + len(rows[0]) / 2
            board.dress(item, facing(rows, one.way * self.side, True))
            board.put(item, EDGE + max(half, min(WIDE - half, one.x)), max(3.5, SURFACE - one.deep - len(rows) / 2 + math.sin(self.t * 1.7 + one.deep) * .5))
        self._draw_rod()
        alive = []
        for drop in self.drops:
            drop[3] -= 120 * _dt
            drop[0] += drop[2] * _dt
            drop[1] += drop[3] * _dt
            if drop[1] < SURFACE - 1:
                board.drop(int(drop[4]))
            else:
                board.put(int(drop[4]), drop[0], drop[1])
                alive.append(drop)
        self.drops = alive

    def _draw_rod(self) -> None:
        """釣竿從手上斜出去，線垂到浮標；魚在拉的時候竿子彎下去，線越緊越紅。"""
        board = self.board
        assert board is not None
        cv = board.cv
        hx, hy = poses.hand(self.v.look())
        hand = (hx - sprites.GW / 2, float(sprites.BASELINE_ROW - hy))
        out = self.phase in ("wait", "reel")
        bend = 0.0
        if self.phase == "reel" and self.reel is not None:
            bend = 3 + 7 * self.reel.tight
        elif self.line is not None and self.line.biting > 0:
            bend = 3.0
        tip = (EDGE + 6.0 + bend * .3, _SKY - bend)
        middle = ((hand[0] + tip[0]) / 2 - 1, (hand[1] + tip[1]) / 2 + 2 + bend * .5)
        points = [c for p in (hand, middle, tip) for c in board.xy(*p)]
        hide = "normal" if self.phase not in ("land", "rest") else "hidden"
        for line in self.rod:
            cv.coords(line, *points)
            cv.itemconfigure(line, state=hide)
        colour, end = "#fffdf9", (tip[0] + 1, tip[1] - 8)
        if self.phase == "wait" and self.line is not None:
            drop = min(1.0, self.t / .35)
            end = (tip[0] + (EDGE + self.line.x - tip[0]) * ease(drop), tip[1] + (SURFACE + 2 - self.sink - tip[1]) * drop ** 2)
        elif self.phase == "reel" and self.reel is not None:
            end = (EDGE + self.caught.x - 4, SURFACE - self.caught.deep)
            colour = "#fffdf9" if self.reel.tight < .5 else "#f6c445" if self.reel.tight < .75 else "#e2473f"
        cv.coords(self.thread, *board.xy(*tip), *board.xy(*end))
        cv.itemconfigure(self.thread, fill=colour, state=hide, width=max(1, board.sc // 2) + (1 if self.phase == "reel" else 0))
        board.put(self.float, end[0], end[1] - 3 if out and self.phase == "wait" else -99)

    def _tell(self, text: str, secs: float = 2.0) -> None:
        """水池上面的一張小字條：釣到什麼。"""
        board = self.board
        assert board is not None
        board.drop(*self.note)
        self.note, self.told = [], secs
        if not text:
            return
        cv = board.cv
        x, y = board.xy(EDGE + WIDE / 2, SURFACE + 16)
        label = cv.create_text(x, y, text=text, font=(FONT, plain_points(cv, 10)), fill="#3a2820", anchor="center")
        x1, y1, x2, y2 = cv.bbox(label)
        shift = max(0, 8 - x1) - max(0, x2 + 8 - board.w)
        cv.move(label, shift, 0)
        self.note = [cv.create_rectangle(x1 + shift - 7, y1 - 4, x2 + shift + 7, y2 + 4, fill="#fffdf9", outline="#4a2f24", width=2), label]
        cv.tag_raise(label)
