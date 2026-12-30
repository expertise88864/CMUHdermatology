"""毛孔挖寶演出來的樣子（使用者 2026-12-30）。規則在 `digging`，挖得到什麼在 `dig_book`，台詞在 `play_lines`。

牠旁邊立一面牆，牠先聞一聞、指出哪一排有味道。點牆壁就挖；左上角兩個工具點了換，按右鍵也會換。
牆頂那排小石頭是牆還撐得住多少，掉光就垮了。放著不管牠自己收好。
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from ..ui_theme import plain_points
from . import dig_book as book
from . import digging, play_art, talk
from . import play_lines as words
from .play_games import SIT, SNIFF, UP, Board, Game, Rows, ease
from .toys import FONT

CELL = book.CELL
EDGE = 22                                                   # 牆的左邊離牠幾格
WIDE, TALL = digging.WIDE * CELL, digging.TALL * CELL
_TOP = TALL + 3
_STONES = 7                                                 # 牆頂幾顆小石頭
_INK = {3: ("y", "T"), 2: ("T", "B"), 1: ("B", "n")}         # 越裡面顏色越深


@lru_cache(maxsize=64)
def tile(layers: int, look: int) -> Rows:
    """一格還蓋著幾層：每一層一種顏色，邊緣有一點影子，四種花紋輪著用。"""
    if layers <= 0:
        return ("." * CELL,) * CELL
    main, dot = _INK[layers]
    out = [[main] * CELL for _ in range(CELL)]
    x, y = ((1, 1), (3, 2), (0, 3), (2, 0))[look]
    out[y][x] = out[y][x + 1] = dot                         # 一格一小條紋路，連起來像皮膚
    return tuple("".join(r) for r in out)


@lru_cache(maxsize=1)
def hollow() -> Rows:
    """牆後面：深色的洞，外面一圈框。"""
    inside = ["c" * WIDE if y % 5 else "cccccccccC" * (WIDE // 10) for y in range(TALL)]
    return ("." + "o" * WIDE + ".", *("o" + r + "o" for r in inside), "." + "o" * WIDE + ".")


class Digging(Game):
    id = "dig"
    WAIT = 30.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.log: dict[str, Any] = self.play["dig"]
        self.board = board = Board(ctl, v.x, v.y, self.side, EDGE + WIDE + 4, 26, TALL + 38)
        board.empty = ""
        for o in ctl.views.values():                        # 附近的來幫忙聞，一隻聞一行
            if o is not v and o.pet.stage and o.state in ("idle", "walk") and o.sink == 0 and abs(o.y - v.y) < 3 and abs(o.x - v.x) < 700 and len(self.cast) < 3:
                self.cast.append(o)
                self.show(o, SNIFF, "normal")
        cv = board.cv
        board.add(hollow(), EDGE + WIDE / 2, 0)
        self.under: dict[digging.Hidden, int] = {}
        self.cells = [[board.add(tile(0, 0), EDGE + (x + .5) * CELL, self._up(y)) for x in range(digging.WIDE)] for y in range(digging.TALL)]
        self.stones = [board.add(play_art.PEBBLE, EDGE + WIDE - 2 - 4.2 * n, TALL + 2) for n in range(_STONES)]
        self.tools = {digging.BRUSH: board.add(play_art.SMALL_BRUSH, EDGE + 5, _TOP), digging.SPOON: board.add(play_art.SPOON, EDGE + 16, _TOP)}
        self.frame = cv.create_rectangle(0, 0, 1, 1, outline="#234E75", width=2)
        self.aim = cv.create_line(0, 0, 1, 1, fill="#fffdf9", width=2)
        self.marks: list[int] = []
        self.note: list[int] = []
        self.chips: list[list[float]] = []
        self.told, self.tool, self.at = 0.0, digging.SPOON, (-1, -1)
        cv.bind("<ButtonPress-1>", lambda e: self._down(e.x, e.y))
        cv.bind("<ButtonPress-3>", lambda _e: self.swap())
        cv.bind("<Motion>", lambda e: self._over(e.x, e.y))
        cv.bind("<Leave>", lambda _e: self._over(-99, -99))
        self.hello()
        self._ready()

    @staticmethod
    def _up(y: int) -> float:
        """第 y 排的底離地幾格。"""
        return 1 + (digging.TALL - 1 - y) * CELL

    @property
    def lively(self) -> bool:
        return self.phase != "rest" or self.t < 1.0

    # ── 一面牆 ──
    def _ready(self) -> None:
        board = self.board
        assert board is not None
        board.drop(*self.under.values())
        self.wall = digging.wall(self.rng, self.log, self.nature)
        self.under = {}
        for thing in self.wall.things:
            item = board.add(thing.rows, EDGE + (thing.x + thing.wide / 2) * CELL, self._up(thing.y + thing.tall - 1))
            board.cv.tag_lower(item, self.cells[0][0])
            self.under[thing] = item
        for y in range(digging.TALL):
            for x in range(digging.WIDE):
                self._paint(x, y)
        self.scents: list[digging.Scent] = []
        self.again, self.idle, self.new = False, 0.0, list[tuple[digging.Hidden, bool, frozenset[int]]]()
        self.shown = 0
        self._stones()
        self._tell("")
        self._pick(self.tool)
        self.go("sniff")

    def _paint(self, x: int, y: int) -> None:
        assert self.board is not None
        self.board.dress(self.cells[y][x], tile(self.wall.layers[y][x], (x * 3 + y * 5) % 4))

    def _stones(self) -> None:
        """牆頂的小石頭：撐得住的留著，從裡面往外掉。"""
        left = math.ceil((self.wall.stands - self.wall.shaken) / self.wall.stands * _STONES)
        assert self.board is not None
        for n, item in enumerate(self.stones):
            self.board.put(item, EDGE + WIDE - 2 - 4.2 * n, TALL + 2 if n < left else -99)

    def _pick(self, tool: str) -> None:
        self.tool = tool
        board = self.board
        assert board is not None
        x = EDGE + (5 if tool == digging.BRUSH else 16)
        board.cv.coords(self.frame, *board.xy(x - 5, _TOP - 1), *board.xy(x + 5, _TOP + 10))
        self._outline()

    def swap(self) -> None:
        """換另一個工具。"""
        self.idle = 0.0
        self._pick(digging.BRUSH if self.tool == digging.SPOON else digging.SPOON)

    # ── 你的手 ──
    def _where(self, x: float, y: float) -> tuple[int, int]:
        assert self.board is not None
        ahead, up = self.board.cell(x, y)
        cx, cy = math.floor((ahead - EDGE) / CELL), digging.TALL - 1 - math.floor((up - 1) / CELL)
        return (cx, cy) if 0 <= cx < digging.WIDE and 0 <= cy < digging.TALL else (-1, -1)

    def _over(self, x: float, y: float) -> None:
        self.at = self._where(x, y)
        self._outline()

    def _outline(self) -> None:
        """滑鼠底下會挖到哪幾格。"""
        board = self.board
        assert board is not None
        x, y = self.at
        if x < 0 or self.phase != "dig":
            board.cv.coords(self.aim, -9, -9, -9, -9)
            return
        left, low = EDGE + x * CELL, self._up(y)
        a, b, c, d = left - CELL, left, left + CELL, left + 2 * CELL
        e, f, g, h = low - CELL, low, low + CELL, low + 2 * CELL
        points = [(b, f), (c, f), (c, g), (b, g), (b, f)] if self.tool == digging.BRUSH else [
            (b, e), (c, e), (c, f), (d, f), (d, g), (c, g), (c, h), (b, h), (b, g), (a, g), (a, f), (b, f), (b, e)]
        inside = [(max(EDGE, min(EDGE + WIDE, px)), max(1, min(TALL + 1, py))) for px, py in points]
        board.cv.coords(self.aim, *[v for p in inside for v in board.xy(*p)])

    def _down(self, x: float, y: float) -> None:
        assert self.board is not None
        self.idle = 0.0
        self.ctl.wake_fast()
        if self.phase == "rest":
            self.press()
            return
        ahead, up = self.board.cell(x, y)
        if up > TALL + 1:
            if EDGE - 1 <= ahead <= EDGE + 21:
                self._pick(digging.BRUSH if ahead < EDGE + 10.5 else digging.SPOON)
            return
        self.at = self._where(x, y)
        if self.at[0] >= 0:
            self.hit(*self.at)

    def press(self) -> bool:
        if self.phase == "rest" and self.t > .6:
            self._ready()
            self.ctl.wake_fast()
        return True

    def hit(self, x: int, y: int) -> None:
        if self.phase != "dig":
            return
        cells, out = self.wall.dig(self.tool, x, y)
        if not cells:
            return
        for cx, cy in cells:
            self._paint(cx, cy)
            self._chip(cx, cy)
        self._stones()
        self.v.spring.kick(.05 if self.tool == digging.BRUSH else .12)
        self._outline()
        for thing in out:
            relic = book.RELIC.get(thing.what)
            whole = relic is not None and digging.keep(self.log, relic, thing.n, self.ctl.today())
            have = () if relic is None else range(book.pieces(relic)) if whole else self.log["have"][relic.id]
            self.new.append((thing, whole, frozenset(have)))     # 記下當時有哪幾片：一鏟可能同時挖到同一件的兩片
        if out:
            self.ctl.mark()
            self.go("found")
        elif self.wall.over:
            self.go("fall")
        elif not self.again and self.wall.shaken * 2 > self.wall.stands and talk.bond_level(self.v.pet.bond) >= digging.SECOND:
            self.again = True
            self.go("sniff")

    def _chip(self, x: int, y: int) -> None:
        assert self.board is not None
        for _ in range(2):
            self.chips.append([EDGE + (x + .5) * CELL, self._up(y) + 2, self.rng.uniform(-16, 16), self.rng.uniform(4, 26), self.board.add((self.rng.choice("TyB"),) * 1)])

    # ── 每一格 ──
    def step(self, dt: float) -> bool:
        self.t += dt
        if self.note and self.told > 0:
            self.told -= dt
            if self.told <= 0:
                self._tell("")
        going = bool(getattr(self, "on_" + self.phase)(dt))
        if going and self.board is not None:
            alive = []
            for c in self.chips:
                c[3] -= 130 * dt
                c[0] += c[2] * dt
                c[1] += c[3] * dt
                if c[1] < 1:
                    self.board.drop(int(c[4]))
                else:
                    self.board.put(int(c[4]), c[0], c[1])
                    alive.append(c)
            self.chips = alive
        return going

    def on_sniff(self, _dt: float) -> bool:
        """聞一聞，在牆邊放記號：哪一排（幫忙的指哪一行）。"""
        self.show(self.v, SNIFF, "normal", int(self.t / .25) % 2)
        if self.t < 1.0:
            return True
        helpers = 0 if self.scents else len(self.cast) - 1
        for n in range(1 + helpers):
            found = digging.sniff(self.wall, self.rng, self.nature if n == 0 else "", tuple(self.scents), column=n > 0)
            if found is not None:
                self.scents.append(found)
        self._signs()
        if self.scents and self.scents[0].row >= 0:
            self.pick(words.SMELL if not self.again else words.SMELL_AGAIN, 1.8)
        self.go("dig")
        return True

    def _signs(self) -> None:
        board = self.board
        assert board is not None
        board.drop(*self.marks)
        self.marks = []
        for s in self.scents:
            if s.row >= 0:
                self.marks.append(board.add(play_art.POINT if self.side > 0 else tuple(r[::-1] for r in play_art.POINT), EDGE - 4, self._up(s.row)))
            if s.column >= 0:
                self.marks.append(board.add(play_art.POINT_DOWN, EDGE + (s.column + .5) * CELL, TALL + 3))

    def on_dig(self, dt: float) -> bool:
        self.show(self.v, SIT, "wow" if self.wall.stands - self.wall.shaken <= 8 else "normal", 1)
        return not self.bored(dt)

    def on_found(self, _dt: float) -> bool:
        """整樣露出來：從牆上浮起來，飛到牠頭上，寫是什麼。"""
        board, t = self.board, self.t
        assert board is not None
        thing, whole, have = self.new[0]
        item = self.under[thing]
        way = ease((t - .25) / .5)
        x, up = EDGE + (thing.x + thing.wide / 2) * CELL, self._up(thing.y + thing.tall - 1)
        if t < .1:
            board.cv.tag_raise(item)
        board.put(item, x * (1 - way), up + (31 - up) * way + 6 * math.sin(math.pi * way))
        self.show(self.v, UP, "happy", int(t / .3) % 2)
        if t > .7 and self.shown == 0:
            self.shown = 1
            relic = book.RELIC.get(thing.what)
            if relic is None:
                self._tell(book.BIT[thing.what].name + ("，牠吃掉了" if thing.what == "snack" else ""), 1.8)
            elif whole:
                self._tell(f"拼好了！{relic.name}，可以擺進小窩", 3.6)
                self.v.emit("heart", 3)
                self.fans()
            else:
                self._tell(f"{relic.name}的碎片　{len(have)}/{book.pieces(relic)}", 2.4)
                self.v.emit("spark", 2)
        if self.shown and relic_of(thing) is not None:
            relic = book.RELIC[thing.what]
            board.dress(item, book.so_far(relic, have))      # 和以前挖到的拼在一起看
        if t > (3.0 if whole else 1.9 if thing.n >= 0 else 1.3):
            board.drop(self.under.pop(thing))
            self.new.pop(0)
            self.shown = 0
            self.go("found" if self.new else "fall" if self.wall.over else "dig")
            self._outline()
        return True

    def on_fall(self, _dt: float) -> bool:
        """牆垮了：蓋著的都掉下來，看得到剩下什麼；或是整面挖乾淨了。"""
        board = self.board
        assert board is not None
        clear = not self.wall.things
        if self.t < .4:
            self.show(self.v, SIT, "happy" if clear else "wow", 1)
            return True
        if not clear:
            for y in range(digging.TALL):
                for x in range(digging.WIDE):
                    if self.wall.layers[y][x]:
                        self.wall.layers[y][x] = 0
                        self._paint(x, y)
                        if (x + y) % 2:
                            self._chip(x, y)
        else:
            self.log["clean"] = min(9999, self.log["clean"] + 1)
        board.drop(*self.marks)
        self.marks = []
        self.counted()
        many = len(self.wall.found)
        if clear:
            self.cheer(False)
            self.fans()
        else:
            self.show(self.v, SIT, "happy", 1)
        self.say(words.CLEAR if clear else words.FELL.format(n=many) if many else words.EMPTY, 4.0)
        left = [t.what for t in self.wall.things if t.n >= 0]
        self._tell(f"還埋著：{book.RELIC[left[0]].name}的碎片，下次還會有" if left else "", 60.0)
        self.go("rest")
        self._outline()
        return True

    def on_rest(self, dt: float) -> bool:
        return not self.bored(dt)

    def _tell(self, text: str, secs: float = 2.0) -> None:
        """牆上面的一張小字條。"""
        board = self.board
        assert board is not None
        board.drop(*self.note)
        self.note, self.told = [], secs
        if not text:
            return
        cv = board.cv
        x, y = board.xy(EDGE + WIDE / 2 + 2, TALL + 20)
        label = cv.create_text(x, y, text=text, font=(FONT, plain_points(cv, 10)), fill="#3a2820", anchor="center")
        x1, y1, x2, y2 = cv.bbox(label)
        shift = max(0, 8 - x1) - max(0, x2 + 8 - board.w)
        cv.move(label, shift, 0)
        self.note = [cv.create_rectangle(x1 + shift - 7, y1 - 4, x2 + shift + 7, y2 + 4, fill="#fffdf9", outline="#4a2f24", width=2), label]
        cv.tag_raise(label)


def relic_of(thing: digging.Hidden) -> book.Relic | None:
    return book.RELIC.get(thing.what)
