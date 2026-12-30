"""教牠一招、小表演（使用者 2026-12-30）：用一小塊餅乾屑帶牠做動作。規則在 `tricks`，框架在 `play_games`。

教的時候旁邊有一張卡片，寫這一招餅乾屑要怎麼拿；點卡片換下一招。會三招以後可以上台：觀眾舉著卡片，照順序帶牠做，
後面兩輪卡片會蓋起來。沒有時間限制，做錯也不會失敗，只是少一顆星。
"""
from __future__ import annotations

import dataclasses
import math
from typing import Any

from ..ui_theme import plain_points
from . import acts, feel, play_art, quirks, talk, tricks
from . import play_lines as words
from .desk import cursor_pos
from .play_games import BELLY, CURL, LOAF, ROLL, SHY, SIT, SNIFF, STAND, UP, Board, Game, spring_in
from .toys import FONT, KEY, _ToyWindow

PAPER, LINE, INK, QUIET, PATH = "#fffdf9", "#8a6b55", "#3a2820", "#6d5443", "#c2703d"
#: 卡片上的樣子：姿勢、表情、第幾格、離地幾格
SHAPE = {"stand": (STAND, "happy", 0, 0), "jump": (UP, "happy", 1, 7), "down": (LOAF, "happy", 0, 0), "spin": ("", "happy", 0, 0), "wave": (STAND, "happy", 1, 0),
         "up": (UP, "happy", 0, 0), "roll": (ROLL, "normal", 1, 0), "nod": (SIT, "sleep", 0, 0), "belly": (BELLY, "happy", 0, 0), "curl": (CURL, "sleep", 0, 0),
         "walk": (STAND, "normal", 1, 0), "shy": (SHY, "happy", 0, 0)}
#: 卡片上餅乾屑走的路（往前幾格、離地幾格），最後一點是停下來的地方；第二欄是兩頭都有箭頭
ROUTE: dict[str, tuple[tuple[tuple[float, float], ...], bool]] = {
    "stand": (((3, 37),), False), "jump": (((3, 43),), False), "down": (((25, 3),), False),
    "spin": (((-4, 34), (14, 33), (24, 18), (12, 1), (-14, 1), (-24, 16), (-15, 31)), False), "wave": (((13, 24), (31, 24)), True), "up": (((-11, 38), (11, 38)), True),
    "roll": (((-15, 2), (17, 2)), True), "nod": (((25, 5), (25, 27)), True), "belly": (((25, 3), (23, 24), (5, 35)), False), "curl": (((25, 3),), False),
    "walk": (((-6, 36), (20, 36)), False), "shy": (((16, 18), (27, 38)), False)}
#: 自己的絕招做完，加一個自己的收尾
ENDING = {"cuddly": (acts.FRONT, "happy", 0), "glutton": (BELLY, "happy", 0), "lively": (UP, "happy", 1), "sleepy": (CURL, "sleep", 0),
          "shy": (SHY, "happy", 1), "curious": (SIT, "happy", 1)}


class Treat(_ToyWindow):
    """游標旁邊的一小塊餅乾屑。在游標的右下方，不擋你點東西。"""

    def __init__(self, ctl: Any, at: tuple[float, float]) -> None:
        size = 6 * ctl.scale
        cv = self._make(ctl, size, size, cursor="arrow")
        self.x, self.y = at
        try:
            cv.create_image(0, 0, image=ctl.images.rows(play_art.CRUMB, ctl.scale), anchor="nw")
            self._show(*at)
        except Exception:
            self.destroy()
            raise

    def follow(self, cur: tuple[int, int], dt: float) -> float:
        """跟過去，回傳動得多快（px/s）。"""
        x, y = cur[0] + 12 + self.w / 2, cur[1] + 6 + self.h / 2
        fast = math.hypot(x - self.x, y - self.y) / max(dt, .01)
        self.x, self.y = x, y
        self.place(x, y)
        return fast


class Led(Game):
    """用餅乾屑帶著做動作：教的時候和上台的時候共用。"""

    crumb: Treat | None = None

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.pet = v.pet
        self.lure = tricks.Lure()
        self.did, self.since, self.sure, self.turned, self.stage = "", 9.0, False, 0, v.x

    @property
    def hwnd(self) -> int:
        return int(getattr(self.crumb, "hwnd", 0))

    def take_crumb(self) -> None:
        cur = self.ctl.cursor or cursor_pos() or (int(self.v.x), int(self.v.y - 200))
        self.crumb = Treat(self.ctl, (cur[0] + 20, cur[1] + 14))
        self.lure.forget()

    def close(self) -> None:
        if self.crumb is not None:
            self.crumb.destroy()
            self.crumb = None
        super().close()

    def look(self, trick: str) -> Any:
        """卡片上的小圖：就是牠自己做那一招的樣子。"""
        from .rooms import _look
        pose, mood, frame, _lift = SHAPE[trick]
        return dataclasses.replace(_look(self.ctl, self.pet, mood), pose=pose, frame=frame)

    def where(self) -> tuple[float, float]:
        """餅乾屑在牠前面幾格、離地幾格。"""
        assert self.crumb is not None
        sc = self.ctl.scale
        return (self.crumb.x - self.v.x) / sc * self.v.dir, (self.v.y - self.crumb.y) / sc

    def eyes(self) -> str:
        v, crumb = self.v, self.crumb
        if crumb is None:
            return ""
        half, tall = v.extent()
        return feel.look_toward(crumb.x - v.x, crumb.y - v.y, half, tall, v.dir)

    def step(self, dt: float) -> bool:
        self.t += dt
        self.since += dt
        self.idle += dt                                     # 游標停著不動：做幾次給你看就收起來
        if self.crumb is not None:
            cur = self.ctl.cursor or cursor_pos()
            if cur is not None and self.crumb.follow(cur, dt) > 30:
                self.idle = 0.0
        return bool(getattr(self, "on_" + self.phase)(dt))

    def read(self, dt: float, wish: str) -> str:
        """看餅乾屑，看懂了就回傳要做哪一招。"""
        ahead, up = self.where()
        return self.lure.step(dt, ahead, up, self.v.dir, lambda t: tricks.knows(self.pet, t), self.did if self.since < 2.6 else "", wish)

    def face(self, ahead: float) -> None:
        """跑到後面去了：轉過來；正在晃的時候不跟著轉來轉去。"""
        if ahead < -6 and not self.lure.shaking:
            self.v.dir = -self.v.dir
            self.v.spring.kick(.08)

    def wait_pose(self, dt: float) -> None:
        """眼睛跟著餅乾屑；拿好了牠會有反應。剛做完的那一招先維持一下。"""
        _ahead, up = self.where()
        if self.did in ("stand", "down", "curl") and self.since < 1.8:
            pose, mood, _frame, _lift = SHAPE[self.did]
            self.show(self.v, pose, mood)
            return
        eager = self.lure.held > .2 and self.lure.where in ("high", "sky", "low")
        pose = SNIFF if eager and self.lure.where == "low" else SIT
        self.show(self.v, pose, "wow" if eager and up > 45 else "normal", int(self.t / .2) % 2 if eager else 0, self.eyes())

    # ── 做那一招 ──
    def begin(self, trick: str) -> None:
        """還沒學會的搖搖晃晃。"""
        self.did, self.sure = trick, tricks.knows(self.pet, trick)
        self.v.spring.kick(-.2 if trick not in ("down", "curl", "belly") else -.1)
        self.turned, self.stage = 0, self.v.x
        self.go("act")

    def on_act(self, _dt: float) -> bool:
        if self._perform(self.t):
            v = self.v
            v.lift = 0.0
            if self.did in ("jump", "spin", "roll", "walk"):
                v.spring.kick(-.16)
            if self.sure and quirks.of(self.pet, "trick") == self.did:
                v.emit("spark", 3)
                v.spring.kick(.2)
                self.go("ending")
            else:
                if self.sure:
                    v.emit("spark", 1)
                self._acted()
        return True

    def on_ending(self, _dt: float) -> bool:
        """自己的絕招：做完再來一個自己的收尾。"""
        self.show(self.v, *ENDING[self.nature])
        self.v.lift = abs(math.sin(math.pi * self.t / .3)) * 6 if self.nature == "lively" and self.t < .6 else 0.0
        if self.t > .95:
            self.v.lift = 0.0
            self.ctl.discover(self.v, "trick")
            self._acted()
        return True

    def _acted(self) -> None:
        self.since = 0.0
        self.lure.forget()
        self.acted()

    def acted(self) -> None:
        raise NotImplementedError

    def _perform(self, t: float) -> bool:  # noqa: C901 — 一招一段，拆開反而難對照
        """演那一招；演完是 True。"""
        v, sure, did = self.v, self.sure, self.did
        v.lift = 0.0
        beat = int(t / .2) % 2
        if did == "stand":
            self.show(v, STAND, "happy" if sure else "wow", 0 if sure else int(t / .1) % 2)
            return t >= 1.0
        if did == "jump":
            hops = 2 if sure else 1
            secs = .42 * hops
            v.lift = abs(math.sin(math.pi * hops * min(1.0, t / secs))) * (17 if sure else 8)
            self.show(v, UP if v.lift > 3 else SIT, "happy", 1)
            return t >= secs
        if did == "down":
            self.show(v, LOAF, "happy" if sure or t > .5 else "normal")
            return t >= .9
        if did == "spin":
            secs = .8 if sure else 1.1
            turns = int(t / (secs / 4))
            if turns != self.turned and turns <= 4:
                self.turned = turns
                v.dir = -v.dir
            self.show(v, STAND if sure else "", "happy", turns % 2)
            return t >= secs
        if did == "wave":
            self.show(v, STAND, "happy" if sure else "wow", beat)
            return t >= 1.3
        if did == "up":
            self.show(v, UP, "happy", beat if sure else int(t / .1) % 2)
            return t >= 1.2
        if did == "roll":
            self.show(v, ROLL, "normal", int(t / (.12 if sure else .17)))
            return t >= (.96 if sure else 1.36)
        if did == "nod":
            low = int(t / .3) % 2
            if low != self.turned:
                self.turned = low
                v.spring.kick(-.2 if low else .1)
            self.show(v, SIT, "sleep" if low else "happy" if sure else "wow")
            return t >= 1.2
        if did == "belly":
            self.show(v, LOAF if t < .25 else BELLY, "happy", int(t / .35) % 2)
            return t >= 1.6
        if did == "curl":
            peek = not sure and .9 < t < 1.3                # 還沒學會：會偷看
            self.show(v, CURL, "wow" if peek else "sleep")
            return t >= 1.7
        if did == "shy":
            self.show(v, SHY, "happy", 0 if t < 1.0 else 1)
            return t >= 1.5
        secs = 1.7 if sure else 2.1                         # walk：走出去再走回來
        out = 1 - abs(1 - 2 * min(1.0, t / secs))
        if t > secs / 2 and not self.turned:
            self.turned, v.dir = 1, -v.dir
        way = v.dir if not self.turned else -v.dir
        lo, hi = self.ctl.bounds(v)
        v.x = min(max(self.stage + way * 15 * self.ctl.scale * out, lo), hi)
        self.show(v, STAND, "happy" if sure else "wow", int(t / .16) % 2)
        if t < secs:
            return False
        v.x, v.dir = self.stage, way
        return True


# ── 卡片 ──────────────────────────────────────────────────────────────

def put_look(board: Board, look: Any, x: float, y: float, size: int, tag: str, bg: str = PAPER) -> None:
    board.cv.create_image(x, y, image=board.ctl.images.look(look, size, False, bg), anchor="s", tags=tag)


class Lesson:
    """教牠的時候旁邊那張卡片：這一招的樣子、餅乾屑怎麼拿、練了幾次。"""

    AT, WIDE, HIGH = 69.0, 46.0, 50.0

    def __init__(self, board: Board) -> None:
        self.board, self.trick = board, ""
        self.big, self.small = (FONT, plain_points(board.cv, 11), "bold"), (FONT, plain_points(board.cv, 9))

    def draw(self, trick: str, look: Any, done: int, need: int) -> None:
        board, cv = self.board, self.board.cv
        self.trick = trick
        cv.delete("card")
        x, floor = board.xy(self.AT, 1)
        wide, high = self.WIDE * board.sc, self.HIGH * board.sc
        cv.create_rectangle(x - wide / 2, floor - high, x + wide / 2, floor, fill=PAPER, outline=LINE, width=max(1, board.sc - 2), tags="card")
        size = max(1, round(board.sc * .5))
        lines = float(self._line(11) + self._line(9) + 16)
        ground = floor - lines - 2 * board.sc
        put_look(board, look, x, ground - SHAPE[trick][3] * size + 2 * size, size, "card")
        self._route(trick, x, ground, size)
        y = floor - lines
        cv.create_text(x, y, text=tricks.TRICKS[trick], font=self.big, fill=INK, anchor="n", tags="card")
        cv.create_text(x, y + self._line(11), text=tricks.WAY[trick], font=self.small, fill=QUIET, anchor="n", tags="card")
        y, gap = floor - 8, 11
        for n in range(need):
            cx = x + (n - (need - 1) / 2) * gap
            cv.create_oval(cx - 3, y - 3, cx + 3, y + 3, fill=PATH if n < done else PAPER, outline=PATH, tags="card")

    def _line(self, points: int) -> int:
        from tkinter import font
        return int(font.Font(root=self.board.cv, font=(FONT, plain_points(self.board.cv, points))).metrics("linespace"))

    def _route(self, trick: str, x: float, ground: float, size: int) -> None:
        cv, (route, both) = self.board.cv, ROUTE[trick]
        points = [(x + a * size, ground - u * size) for a, u in route]
        if len(points) > 1:
            cv.create_line(*[n for p in points for n in p], fill=PATH, width=2, smooth=True, arrow="both" if both else "last", tags="card")
        cx, cy = points[0]
        if both:
            cx, cy = (points[0][0] + points[-1][0]) / 2, (points[0][1] + points[-1][1]) / 2
        cv.create_image(cx, cy, image=self.board.ctl.images.rows(play_art.CRUMB, max(1, size), PAPER), tags="card")

    def hit(self, x: float, y: float) -> bool:
        cx, floor = self.board.xy(self.AT, 1)
        return abs(x - cx) <= self.WIDE * self.board.sc / 2 and floor - self.HIGH * self.board.sc <= y <= floor


# ── 教牠一招 ──────────────────────────────────────────────────────────

class Teach(Led):
    """照卡片帶著餅乾屑動，做對了把餅乾屑拿到嘴邊給牠，幾次就學會。做卡片以外的也算。"""

    id = "trick"
    WAIT = 25.0
    _BITES = 6

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.left, self.near, self.learned = self._BITES, 0.0, False
        self.board = Board(ctl, v.x, v.y, self.side, 94, 2, 54)
        self.card = Lesson(self.board)
        self.board.cv.bind("<ButtonPress-1>", lambda e: self._touch(e.x, e.y))
        self.turn_to(tricks.next_to_learn(self.pet))
        self.hello()
        self._next()

    def turn_to(self, trick: str) -> None:
        need = tricks.need(self.pet, trick)
        self.card.draw(trick, self.look(trick), min(need, self.pet.tricks.get(trick, 0)), need)

    def _touch(self, x: float, y: float) -> None:
        if self.card.hit(x, y):
            self.idle = 0.0
            self.turn_to(tricks.next_to_learn(self.pet, self.card.trick))

    def _next(self) -> None:
        self.take_crumb()
        self.near = 0.0
        self.go("watch")

    def on_watch(self, dt: float) -> bool:
        """眼睛跟著餅乾屑；太遠就走過去，到嘴邊先聞一聞再咬。"""
        v = self.v
        if self.idle >= self.WAIT:
            return not self.bored(0)
        ahead, up = self.where()
        if self._sniffing(dt, ahead, up):
            return True
        if trick := self.read(dt, self.card.trick):
            self._try(trick)
            return True
        self.face(ahead)
        if abs(ahead) > 44 and up < 60 and self.lure.calm:
            lo, hi = self.ctl.bounds(v)
            near, far = sorted((self.x0 - self.side * 120 * self.ctl.scale, self.x0 + self.side * 8 * self.ctl.scale))        # 不走到卡片後面
            v.x = min(max(v.x + v.dir * 26 * self.ctl.scale * dt, lo, near), hi, far)
            self.show(v, "", "happy", int(self.t / .13) % 2, walk=True)
        else:
            self.wait_pose(dt)
            if self.t > 7.0 and tricks.known(self.pet):     # 你沒有動：牠自己做會的，看你給不給
                self._try(self.rng.choice(tricks.known(self.pet)))
        return not self.bored(0)

    def _sniffing(self, dt: float, ahead: float, up: float) -> bool:
        if tricks.zone(ahead, up) != "mouth" or not self.lure.calm or self.lure.shaking:
            self.near = 0.0
            return False
        self.near += dt
        self.idle = 0.0
        wait = {"glutton": .3, "shy": 1.0, "curious": .9}.get(self.nature, .55)
        if not self.did:                                    # 還沒做什麼：多等一下，也許你正要開始晃
            wait = max(wait, 1.1)
        self.lure.step(dt, ahead, up, self.v.dir, lambda _t: False)
        self.show(self.v, SNIFF if ahead > 14 and up < 18 else SIT, "normal" if self.near < wait * .7 else "chomp", int(self.near / .14) % 2)
        if self.near >= wait:
            self._eat()
        return True

    def _try(self, trick: str) -> None:
        self.begin(trick)
        if self.sure:
            if self.rng.random() < .4:
                self.pick(words.SHOW, 1.2)
        elif trick not in ("stand", "up", "jump") and self.rng.random() < .7:        # 餅乾屑在頭上的時候不要擋住
            self.pick(words.TRYING, 1.2)

    def acted(self) -> None:
        self.go("beg")

    def on_beg(self, dt: float) -> bool:
        """做完了，看著你：餅乾屑拿過來就是做對了；接著帶也可以做下一招。"""
        ahead, up = self.where()
        if self._sniffing(dt, ahead, up):
            return True
        if trick := self.read(dt, self.card.trick):
            self._try(trick)
            return True
        self.wait_pose(dt)
        if self.t > 4.5:
            self.did = ""
            self.lure.forget()
            self.go("watch")
        return True

    def _eat(self) -> None:
        if self.crumb is not None:
            self.crumb.destroy()
            self.crumb = None
        self.left -= 1
        self.learned = False
        if self.did and self.since < 7:
            self.learned = tricks.practised(self.pet, self.did)
            self.ctl.mark()
            self.turn_to(self.did)
        self.go("chew")

    def on_chew(self, _dt: float) -> bool:
        v = self.v
        if self.t < .9:
            self.show(v, SIT, "chomp" if int(self.t / .15) % 2 else "happy")
            return True
        if self.near:
            self.near = 0.0
            if self.learned:
                self.show(v, UP, "happy", 1)
                v.spring.kick(.2)
                v.emit("spark", 4)
                many = len(tricks.known(self.pet))
                self.say((words.STAGE if many == tricks.ENOUGH else words.LEARNED).format(trick=tricks.TRICKS[self.did]), 2.6)
                self.fans()
            else:
                self.show(v, SIT, "happy", 1)
                v.emit("heart", 1)
                if not self.did:
                    self.pick(words.FREE, 1.3)
                elif not self.sure:
                    self.pick(words.YES, 1.3)
        if self.t < (2.8 if self.learned else 1.4):
            return True
        self.did = ""
        if self.left > 0:
            if tricks.knows(self.pet, self.card.trick):
                self.turn_to(tricks.next_to_learn(self.pet))
            self._next()
            return True
        self.counted()
        self.pick(words.ENOUGH, 2.0)
        return False


# ── 小表演 ────────────────────────────────────────────────────────────

class Placard:
    """觀眾舉著的一張卡片。"""

    WIDE, HIGH, UP = 24.0, 23.0, 12.0

    def __init__(self, board: Board, n: int, trick: str, look: Any, fan: Any) -> None:
        self.board, self.n, self.trick, self.look, self.fan = board, n, trick, look, fan
        self.at, self.tag = 58.0 + n * 26.0, f"p{n}"
        self.open, self.slips, self.stars, self.rise, self.hop = True, 0, 0, 0.0, 0.0
        self.now = False
        self.font = (FONT, plain_points(board.cv, 9))
        self.draw()

    def draw(self) -> None:
        board, cv, sc = self.board, self.board.cv, self.board.sc
        cv.delete(self.tag)
        drop = (1 - self.rise) * (self.UP + self.HIGH + 4)
        x, floor = board.xy(self.at, 0)
        bottom = floor - (self.UP + self.hop - drop) * sc
        wide, high = self.WIDE * sc / 2, self.HIGH * sc
        cv.create_rectangle(x - wide, bottom - high, x + wide, bottom, fill=PAPER if self.open else "#b9cdd6", outline=PATH if self.now else LINE,
                            width=sc if self.now else max(1, sc - 2), tags=self.tag)
        if self.open:
            line = 6.6 * sc
            put_look(board, self.look, x, bottom - line - SHAPE[self.trick][3] * .4 + 2, max(1, round(sc / 3)), self.tag)
            cv.create_text(x, bottom - 1.2 * sc, text=tricks.TRICKS[self.trick], font=self.font, fill=INK, anchor="s", tags=self.tag)
        else:
            cv.create_text(x, bottom - high / 2, text="？", font=(FONT, plain_points(cv, 14), "bold"), fill=PAPER, tags=self.tag)
        if self.fan is not None:
            size = max(1, round(sc / 3))
            put_look(board, self.fan, x, floor - self.hop * sc * .6 + 2 * size + drop * sc * .5, size, self.tag, KEY)
        cv.create_line(x + 6 * sc, bottom, x + 6 * sc, floor - sc, fill=LINE, width=max(2, sc - 1), tags=self.tag)        # 舉在前面的桿子
        for k in range(self.stars):
            cv.create_image(x + (k - (self.stars - 1) / 2) * 5 * sc, bottom - high - sc, image=board.ctl.images.rows(play_art.PIP, sc), anchor="s", tags=self.tag)

    def hit(self, x: float, y: float) -> bool:
        cx, bottom = self.board.xy(self.at, self.UP)
        return abs(x - cx) <= self.WIDE * self.board.sc / 2 and bottom - self.HIGH * self.board.sc <= y <= bottom


class Show(Led):
    """三輪，三張、四張、五張。第一輪卡片一直看得到，後面兩輪看過就蓋起來；忘了可以點開看，少一顆星。"""

    id = "show"
    WAIT = 30.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.board = Board(ctl, v.x, v.y, self.side, 178, 2, 46)
        self.board.cv.bind("<ButtonPress-1>", lambda e: self._touch(e.x, e.y))
        self.rounds = tricks.program(self.pet, self.rng)
        self.round, self.at, self.total = -1, 0, 0
        self.cards: list[Placard] = []
        self.told = False
        self.take_crumb()
        self.hello()
        self._round()

    def _crowd(self) -> list[Any]:
        """台下是家裡在休息的；不夠就只有卡片。"""
        from .rooms import _look
        rows = [p for p in self.ctl.state.family if p.stage]
        self.rng.shuffle(rows)
        return [_look(self.ctl, p, "happy") for p in rows[:5]]

    def _round(self) -> None:
        self.round, self.at = self.round + 1, 0
        for card in self.cards:
            card.board.cv.delete(card.tag)
        crowd = self._crowd()
        assert self.board is not None
        self.cards = [Placard(self.board, n, t, self.look(t), crowd[n] if n < len(crowd) else None) for n, t in enumerate(self.rounds[self.round])]
        self.did, self.told = "", False
        self.lure.forget()
        self.go("enter")

    @property
    def card(self) -> Placard:
        return self.cards[self.at]

    def _touch(self, x: float, y: float) -> None:
        for card in self.cards:
            if card.hit(x, y) and not card.open and not card.stars:
                card.open, card.slips = True, max(1, card.slips)        # 偷看：少一顆星
                card.draw()
                self.idle = 0.0
                self.say(words.PEEKED, 1.4)

    def on_enter(self, _dt: float) -> bool:
        for card in self.cards:
            rise = max(0.0, spring_in((self.t - .1 * card.n) / .4)) if self.t > .1 * card.n else 0.0
            if rise != card.rise:
                card.rise = rise
                card.draw()
        self.show(self.v, SIT, "happy", 0, "front")
        if self.t > .5 + .1 * len(self.cards):
            if self.round:
                self.pick(words.REMEMBER, 2.0)
            self.go("lead" if self.round == 0 else "memo")
            self._mark()
        return True

    def on_memo(self, dt: float) -> bool:
        """卡片會蓋起來的那兩輪：先看幾秒。"""
        if self.t > 1.8 + .7 * len(self.cards):
            self._cover()
            self.go("lead")
            self._mark()
            return True
        return self._lead(dt)

    def _cover(self) -> None:
        for card in self.cards[self.at:]:
            if card.open and not card.stars:
                card.open = False
                card.draw()

    def _mark(self) -> None:
        """現在輪到哪一張。"""
        for card in self.cards:
            if card.now != (card is self.card):
                card.now = card is self.card
                card.draw()

    @property
    def alone(self) -> bool:
        """很熟的：最後一招牠自己來。"""
        return self.round == len(self.rounds) - 1 and self.at == len(self.cards) - 1 and talk.bond_level(self.pet.bond) >= 4

    def on_lead(self, dt: float) -> bool:
        if self.alone:
            if not self.told:
                self.told = True
                self.say(words.MYSELF, 1.6)
            self.show(self.v, SIT, "happy", 1, "front")
            if self.t > 1.2:
                self.begin(self.card.trick)
            return True
        if self.t > 7.0 and not self.told and self.card.open:           # 忘了怎麼帶：說一次
            self.told = True
            self.say(tricks.WAY[self.card.trick], 3.0)
        return self._lead(dt)

    def _lead(self, dt: float) -> bool:
        if trick := self.read(dt, self.card.trick):
            if self.phase == "memo":
                self._cover()
            self.begin(trick)
            return True
        self.face(self.where()[0])
        self.wait_pose(dt)
        return not self.bored(0)

    def acted(self) -> None:
        card = self.card
        if self.did == card.trick:
            card.open, card.stars = True, 1 if card.slips else 2
            self.total += card.stars
            card.draw()
            self.told = False
            if self.at + 1 >= len(self.cards):
                self.go("clap")
                return
            self.at += 1
            self._mark()
        elif self.did != tricks.FIRST.get(card.trick):      # 先趴下才翻得了肚子：那一下不算錯
            card.slips += 1
            if card.slips >= 2 and not card.open:
                card.open = True
                card.draw()
            self.pick(words.OTHER, 1.6)
        self.go("lead")

    def on_clap(self, _dt: float) -> bool:
        """台下一起跳。"""
        for card in self.cards:
            card.hop = abs(math.sin(math.pi * (self.t * 2.2 + card.n * .25))) * 4 if self.t < 1.5 else 0.0
            card.draw()
        last = self.round == len(self.rounds) - 1
        if not self.told:                                   # 只做一次；不看時間，慢的電腦一格就超過
            self.told = True
            self.fans()
            if last:
                best, self.ctl.state.life["play"]["show"] = self.play["show"], max(self.play["show"], self.total)
                self.say((words.BEST_SHOW if self.total > best else words.STARS).format(n=self.total), 3.0)
                self.counted()
            else:
                self.pick(words.CLAP, 1.5)
        self.show(self.v, SIT if int(self.t / .5) % 2 else STAND, "happy")
        if self.t < (3.2 if last else 1.7):
            return True
        if last:
            return False
        self._round()
        return True
