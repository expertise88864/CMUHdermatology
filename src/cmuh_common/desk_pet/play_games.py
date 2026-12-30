"""陪小蟎玩的六種遊戲演出來的樣子（使用者 2026-12-28）。規則在 `play_rules`，台詞在 `play_lines`，圖在 `play_art`。

一次只玩一種。每種都有自己的一塊透明小視窗（`Board`），座標用像素圖的格子：往前是正的、離地幾格是高度，
小蟎面向哪邊都一樣算。你的動作只有點和拖；放著不管牠會自己收好，不算輸。
"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from ..ui_theme import plain_points
from . import album, feel, life, play_art, poses, poses_game, poses_play, sprites
from . import play_lines as words
from . import play_rules as rules
from .desk import button_down, cursor_pos
from .toys import FONT, _ToyWindow

SIT, UP, PULL, SNIFF, ROLL, BELLY = poses_play.SIT, poses_game.UP, poses_game.PULL, poses_game.SNIFF, poses_play.ROLL, poses_play.BELLY
STAND, HOLD, LOAF, CURL, SHY = poses.STAND, poses.HOLD, poses.LOAF, poses.CURL, poses_play.SHY
Rows = tuple[str, ...]


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def spring_in(t: float) -> float:
    """衝過頭一點再回來。"""
    t = max(0.0, min(1.0, t)) - 1
    return 1 + 2.2 * t * t * t + 1.2 * t * t


class Board(_ToyWindow):
    """一塊透明的小視窗，東西都畫在上面。空的地方點得過去，不擋後面的程式。"""

    def __init__(self, ctl: Any, x: float, ground: float, side: int, before: int, behind: int, high: int, low: int = 0) -> None:
        self.sc: int = ctl.scale
        self.side, self.behind, self.before, self.low = side, behind, before, low
        self.cv: Any = self._make(ctl, (before + behind) * self.sc, (high + low) * self.sc)
        self.left = x - (behind if side > 0 else before) * self.sc
        self.ground = ground
        self._rows: dict[int, Rows] = {}
        self._keep: dict[str, Any] = {}
        try:
            self._show(self.left + self.w / 2, ground + low * self.sc - self.h / 2)
        except Exception:
            self.destroy()
            raise

    def xy(self, ahead: float, up: float) -> tuple[float, float]:
        return ((self.behind if self.side > 0 else self.before) + self.side * ahead) * self.sc, self.h - (self.low + up) * self.sc

    def cell(self, x: float, y: float) -> tuple[float, float]:
        """畫布上的一點是哪一格。"""
        return (x / self.sc - (self.behind if self.side > 0 else self.before)) * self.side, (self.h - y) / self.sc - self.low

    def add(self, rows: Rows, ahead: float = 0, up: float = -99) -> int:
        item = int(self.cv.create_image(*self.xy(ahead, up), anchor="s"))
        self.dress(item, rows)
        return item

    def dress(self, item: int, rows: Rows) -> None:
        if self._rows.get(item) != rows:
            self._rows[item] = rows
            self.cv.itemconfigure(item, image=self.ctl.images.rows(rows, self.sc))

    def put(self, item: int, ahead: float, up: float) -> None:
        self.cv.coords(item, *self.xy(ahead, up))

    def drop(self, *items: int) -> None:
        for item in items:
            self._rows.pop(item, None)
            self.cv.delete(item)


class Game:
    """一種遊戲。`step` 每一格叫一次；`press` 是點到牠，`touch` 是點到板子上的東西。"""

    id = ""
    WAIT = 14.0                                             # 你沒有動，過多久牠自己收起來

    def __init__(self, ctl: Any, v: Any) -> None:
        self.ctl, self.v, self.rng = ctl, v, ctl.rng
        self.play: dict[str, Any] = ctl.state.life["play"]
        self.times = int(ctl.state.life["toys"].get(self.id, 0))        # 以前玩過幾次
        left, _top, right, _bottom = ctl._wa
        self.side = 1 if v.x < (left + right) / 2 else -1
        self.y, self.x0 = v.y, v.x
        self.phase, self.t, self.idle = "", 0.0, 0.0
        self.cast: list[Any] = [v]
        self.board: Board | None = None
        self.over = False
        ctl.game = self
        v.dir = self.side
        self.show(v, SIT)

    # ── 共用 ──
    @property
    def nature(self) -> str:
        return str(self.v.pet.nature)

    @property
    def lively(self) -> bool:
        """有東西在動，要快節奏。"""
        return True

    def go(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def show(self, v: Any, pose: str, mood: str = "normal", frame: int = 0, gaze: str = "", walk: bool = False) -> None:
        v.state, v.shown, v.stepping = "play", (pose, mood, frame, gaze), walk

    def say(self, text: str, secs: float = 1.6) -> None:
        """蓋掉上一句：遊戲裡的話要跟得上。"""
        v = self.v
        v.bubbles.clear()
        v.bubble_t = 0.0
        v._draw_bubble(None)
        v.say(text, secs)

    def pick(self, options: tuple[str, ...], secs: float = 1.6, **fill: Any) -> None:
        self.say(life.pick(self.ctl.state, options, self.rng).format(**fill), secs)

    def hello(self) -> None:
        self.say(words.HOW[self.id], 3.0) if self.times < 2 else self.pick(words.OPEN[self.id], 2.0)

    def counted(self) -> None:
        """好好玩了一輪：和丟球一樣算一次，親密度每天的上限不變。"""
        self.ctl.game_played(self.v)

    def cheer(self, say: bool = True) -> None:
        """牠很高興：每種性格不一樣。"""
        pose, mood, frame = {"cuddly": (SIT, "happy", 1), "glutton": (BELLY, "happy", 0), "lively": (UP, "happy", 1), "sleepy": (SIT, "yawn", 0),
                             "shy": (SHY, "happy", 0)}.get(self.nature, (SIT, "happy", 1))
        self.show(self.v, pose, mood, frame)
        self.v.spring.kick(.16)
        self.v.emit("heart", 2)
        if say:
            self.pick(words.GLEE[self.nature])

    def droop(self, say: bool = True) -> None:
        """差一點：不難過，反應看性格。"""
        pose, mood, frame = {"cuddly": (SIT, "sad", 0), "glutton": (LOAF, "sad", 0), "lively": (SIT, "wow", 1), "sleepy": (CURL, "sleep", 0),
                             "shy": (SHY, "happy", 1)}.get(self.nature, (SNIFF, "wow", 1))
        self.show(self.v, pose, mood, frame)
        self.v.spring.kick(-.16)
        if say:
            self.pick(words.OOPS[self.nature])

    def fans(self, mood: str = "happy") -> None:
        """旁邊的也看著：一起笑或一起嚇一跳。"""
        for o in self.ctl.views.values():
            if o not in self.cast and o.pet.stage and o.state == "idle" and o.sink == 0 and o.bubble_t <= 0:
                o.dir = 1 if self.v.x > o.x else -1
                o.flash(SIT, mood, 1.6)
                o.spring.kick(.12)

    def bored(self, dt: float) -> bool:
        """放著沒有人動。"""
        self.idle += dt
        if self.idle >= self.WAIT and not self.over:
            self.over = True
            self.pick(words.DONE, 2.0)
        return self.over

    def step(self, dt: float) -> bool:
        """還要繼續就是 True。"""
        raise NotImplementedError

    def press(self) -> bool:
        """點到牠：遊戲要用這一下就是 True；不用就照常拖得動。"""
        return False

    def close(self) -> None:
        if self.board is not None:
            self.board.destroy()
            self.board = None
        for v in self.cast:
            v.lift, v.holding, v.stepping = 0.0, None, False
            if v.state == "play":
                v.state, v.t = "idle", 1.5


# ── 猜拳 ──────────────────────────────────────────────────────────────

class Hands(Game):
    """點一張牌，一起喊剪刀、石頭、布。先贏兩次的拿走星星。牠會記得你的習慣，眼睛也會洩漏自己的。"""

    id = "hands"
    _AT = (32.0, 45.0, 58.0)
    _ME, _YOU, _HIGH, _BEAT = 28.0, 46.0, 11.0, .36

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.board = Board(ctl, v.x, v.y, self.side, 66, 4, 40)
        self.cards = [self.board.add(face, x) for face, x in zip(play_art.CARDS, self._AT, strict=True)]
        self.mine = self.board.add(play_art.BACK)
        self.stars: list[int] = []
        self.won: list[int] = []                            # 這一局每一拳是誰贏（1 是你）
        self.score, self.last, self.hand, self.yours = [0, 0], rules.FIRST, 0, 0
        self.read, self.row, self.hint, self.over_card, self.beat = False, 0, 0, -1, -1
        self.board.cv.bind("<ButtonPress-1>", lambda e: self._touch(e.x, e.y))
        self.hello()
        self._deal()

    @property
    def lively(self) -> bool:
        return self.phase != "wait" or self.over_card >= 0

    def _deal(self) -> None:
        self.hand, self.read = rules.choose(self.play["hands"], self.last, self.nature, self.rng)
        self.v.holding = (play_art.BACK, None)
        assert self.board is not None
        self.board.put(self.mine, 0, -99)
        for card, face in zip(self.cards, play_art.CARDS, strict=True):
            self.board.dress(card, face)
        self.idle = 0.0
        self.go("deal")

    def _touch(self, x: float, y: float) -> None:
        if self.phase not in ("wait", "deal") or self.board is None:
            return
        ahead, up = self.board.cell(x, y)
        n = min(range(3), key=lambda n: abs(self._AT[n] - ahead))
        if up < 18 and abs(self._AT[n] - ahead) < 8:
            self.choose(n)

    def choose(self, n: int) -> None:
        self.yours, self.idle = n, 0.0
        if self.last != rules.FIRST or self.score == [0, 0]:
            rules.saw(self.play["hands"], self.last, n)
        self.beat = -1
        self.go("count")
        self.ctl.wake_fast()

    def _hovered(self) -> int:
        """游標停在哪一張牌上：那一張會抬起來一點。"""
        cur, board = self.ctl.cursor, self.board
        if cur is None or board is None:
            return -1
        ahead, up = board.cell(cur[0] - board.left, cur[1] - (board.ground - board.h))
        return next((n for n in range(3) if abs(self._AT[n] - ahead) < 6.5 and -1 < up < 16), -1)

    def step(self, dt: float) -> bool:
        self.t += dt
        return bool(getattr(self, "on_" + self.phase)(dt))

    def on_deal(self, _dt: float) -> bool:
        assert self.board is not None
        for n, card in enumerate(self.cards):
            self.board.put(card, self._AT[n], 1 - 16 * (1 - spring_in((self.t - .09 * n) / .34)))
        self.show(self.v, HOLD, "happy" if self.t < .5 else "normal")
        if self.t > .6:
            self.go("wait")
        return True

    def on_wait(self, dt: float) -> bool:
        assert self.board is not None
        self.over_card = self._hovered()
        for n, card in enumerate(self.cards):
            self.board.put(card, self._AT[n], 4 if n == self.over_card else 1)
        turn = self.t % 3.0                                 # 想一想：眼睛飄過去一下，又假裝沒事
        gaze = rules.glance(self.v.pet.id, self.play["shift"], self.hand) if 1.0 < turn < 2.0 else ""
        self.show(self.v, HOLD, "normal", 1 if 1.0 < turn < 1.2 else 0, gaze)
        if self.hint == 1 and self.t > .4:
            self.hint = 2
            self.say(words.TELL, 3.0)
        return not self.bored(dt)

    def on_count(self, _dt: float) -> bool:
        """剪刀、石頭、布：三下一起跳，最後一下翻開。"""
        board = self.board
        assert board is not None
        beat = int(self.t / self._BEAT)
        if beat != self.beat and beat < 3:
            self.beat = beat
            self.say(("剪刀", "石頭", "布！")[beat], self._BEAT + (.5 if beat == 2 else 0))
            self.v.spring.kick(-.15 if beat < 2 else .24)
            if beat == 0:
                self.v.holding = None
        way = ease(self.t / .3)
        hop = abs(math.sin(math.pi * self.t / self._BEAT)) * 4 * (beat < 3)
        for n, card in enumerate(self.cards):
            if n == self.yours:
                board.put(card, self._AT[n] + (self._YOU - self._AT[n]) * way, 1 + (self._HIGH - 1) * way + hop)
                board.dress(card, play_art.BACK if self.t > .12 else play_art.EDGE if self.t > .06 else play_art.CARDS[n])
            else:
                board.put(card, self._AT[n], 1 - 18 * way)
        board.put(self.mine, 9 + (self._ME - 9) * way, 12 + (self._HIGH - 12) * way + hop)
        self.show(self.v, STAND, "happy", beat % 2)
        flip = self.t - 2.2 * self._BEAT
        if flip > 0:
            for card, face in ((self.mine, self.hand), (self.cards[self.yours], self.yours)):
                board.dress(card, play_art.EDGE if flip < .07 else play_art.CARDS[face])
        if self.t > 3 * self._BEAT + .28:                   # 停一下，看清楚
            self._settle()
        return True

    def _settle(self) -> None:
        result = rules.winner(self.yours, self.hand)
        self.result = result
        self.last = self.yours
        if result == 0:
            self.pick(words.SAME)
            self.show(self.v, SIT, "happy", 1)
            self.v.spring.kick(.14)
        else:
            self.score[result < 0] += 1
            assert self.board is not None
            self.stars.append(self.board.add(play_art.PIP))
            self.won.append(result)
            if result > 0:
                self.row += 1
                self.droop(max(self.score) < 2)
            else:
                self.row = 0
                self.cheer(max(self.score) < 2 and not self.read)
                if self.read and self.ctl.state.trips["recall"] and max(self.score) < 2:
                    lines = (words.OFTEN, *words.READ) if rules.often(self.play["hands"], self.yours) else words.READ
                    self.pick(lines, hand=rules.HANDS[self.yours])
        self.go("clash")

    def on_clash(self, _dt: float) -> bool:
        """贏的那張撲過去，輸的那張倒下去。"""
        board = self.board
        assert board is not None
        yours, t = self.cards[self.yours], self.t
        lunge = math.sin(math.pi * min(1.0, t / .3)) if self.result else 0.0
        fall = ease((t - .16) / .3) * 26 if self.result else 0.0
        win, lose = (yours, self.mine) if self.result > 0 else (self.mine, yours)
        home = {yours: self._YOU, self.mine: self._ME}
        way = 1 if home[lose] > home[win] else -1
        board.cv.tag_raise(win)
        board.put(win, home[win] + way * 11 * lunge, self._HIGH + 3 * lunge)
        board.put(lose, home[lose] + way * min(4.0, fall * .3), self._HIGH - fall)
        for n, star in enumerate(self.stars):
            grow = spring_in((t - .3) / .3) if n == len(self.stars) - 1 else 1
            board.put(star, *self._star(n, grow))
        if t > 1.5:
            if max(self.score) >= 2:
                self._finish()
            else:
                self._deal()
        return True

    def _star(self, n: int, grow: float) -> tuple[float, float]:
        """星星放在贏的那一邊的上面。"""
        mine = [k for k, r in enumerate(self.won) if r == self.won[n]]
        base = self._YOU if self.won[n] > 0 else self._ME
        return base + (mine.index(n) - .5) * 5, 27 + 5 * grow

    def _finish(self) -> None:
        you = self.score[0] >= 2
        if you:
            self.droop(False)
            self.pick(words.MATCH_YOU, 2.2)
        else:
            self.cheer(False)
            self.pick(words.MATCH_ME, 2.2)
        self.fans()
        if self.row >= 4:                                   # 連著被看穿：換一個方向飄
            self.play["shift"] += 1
            self.row, self.hint = 0, 0
            self.say(words.SHIFT, 2.6)
        elif not you and not self.hint:                     # 牠贏了一局：下一局偷偷告訴你怎麼看
            self.hint = 1
        self.counted()
        self.go("bow")

    def on_bow(self, _dt: float) -> bool:
        board = self.board
        assert board is not None
        for n, star in enumerate(self.stars):
            x, up = self._star(n, 1)
            board.put(star, x, up + abs(math.sin(self.t * 7 + n)) * 3)
        if self.t > 2.4:
            board.drop(*self.stars)
            self.stars, self.won, self.score, self.last = [], [], [0, 0], rules.FIRST
            self._deal()
        return True


# ── 三個杯子 ──────────────────────────────────────────────────────────

class Cups(Game):
    """東西蓋在一個杯子下面，換來換去，你猜在哪裡。猜對了下一次快一點，猜錯了慢一點。"""

    id = "cups"
    _AT = (22.0, 37.0, 52.0)
    _THINGS = ("pebble", "star", "yarn", "flower", "bell", "leaf")
    _LIFT = 11.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        from .acts import PROPS
        self.props = PROPS
        self.board = Board(ctl, v.x, v.y, self.side, 62, 4, 30)
        self.thing = self.board.add(PROPS["pebble"])
        self.cups = [self.board.add(play_art.CUP) for _ in range(3)]    # 第幾個杯子
        self.level, self.rounds, self.spot, self.pickd, self.over_cup = max(1, min(4, self.play["cups"] - 2)), 0, 0, 0, -1
        self.board.cv.bind("<ButtonPress-1>", lambda e: self._touch(e.x, e.y))
        self.hello()
        self._again()

    @property
    def lively(self) -> bool:
        return self.phase != "ask" or self.over_cup >= 0

    def _again(self) -> None:
        self.spot, self.rounds, self.idle = self.rng.randrange(3), self.rounds + 1, 0.0
        self.what = self.rng.choice(self._THINGS)
        self.order = list(self.cups)                        # 每個位子上是哪個杯子
        self.swaps = rules.shuffle(self.level, self.rng)
        self.trick = self.rounds >= 4 and self.rng.random() < (.3 if self.v.pet.variety == "ghost" else .14)
        assert self.board is not None
        self.board.dress(self.thing, self.props[self.what])
        self.board.put(self.thing, 0, -99)
        self.v.holding = (self.props[self.what], None)
        self.go("show")

    def _touch(self, x: float, y: float) -> None:
        if self.phase == "ask" and self.board is not None:
            ahead, _up = self.board.cell(x, y)
            self.choose(min(range(3), key=lambda n: abs(self._AT[n] - ahead)))

    def choose(self, n: int) -> None:
        self.pickd, self.idle = n, 0.0
        self.go("lift")
        self.ctl.wake_fast()

    def step(self, dt: float) -> bool:
        self.t += dt
        return bool(getattr(self, "on_" + self.phase)(dt))

    def on_show(self, _dt: float) -> bool:
        """杯子掀著，把東西放進去，再蓋起來。"""
        board, t = self.board, self.t
        assert board is not None
        for n, cup in enumerate(self.order):
            up = self._LIFT * spring_in((t - .07 * n) / .35) if t < 1.7 else self._LIFT * (1 - ease((t - 1.7 - .06 * n) / .2))
            board.put(cup, self._AT[n], max(0.0, up) if t < 1.7 or t > 2.0 else up)
        if t < .75:
            self.show(self.v, HOLD, "happy")
        else:
            k = ease((t - .75) / .45)
            if self.v.holding is not None:
                self.v.holding = None
                self.pick(words.LOOK, 1.2)
            board.put(self.thing, 13 + (self._AT[self.spot] - 13) * k, 10 * (1 - k) + math.sin(math.pi * k) * 9)
            self.show(self.v, STAND if t < 1.4 else SIT, "happy", 1 if t < 1.1 else 0)
        if t > 2.15:
            board.put(self.thing, 0, -99)
            self.v.spring.kick(-.12)
            self.at = 0
            self.go("mix")
        return True

    def on_mix(self, _dt: float) -> bool:
        """兩個杯子一前一後繞過去。"""
        board = self.board
        assert board is not None
        s = self.swaps[self.at]
        k = ease(self.t / s.secs)
        first, second = self.order[s.a], self.order[s.b]
        if s.a == s.b:                                      # 假動作：抬一下又放回去
            board.put(first, self._AT[s.a] + math.sin(k * math.pi) * 5, math.sin(k * math.pi) * 2)
        else:
            arc = math.sin(k * math.pi) * 4
            board.cv.tag_raise(first)
            board.put(first, self._AT[s.a] + (self._AT[s.b] - self._AT[s.a]) * k, 0)
            board.put(second, self._AT[s.b] + (self._AT[s.a] - self._AT[s.b]) * k, arc)
        self.show(self.v, STAND, "happy" if self.level < 6 else "chomp", self.at % 2)
        if self.t >= s.secs:
            self.order[s.a], self.order[s.b] = second, first
            self.spot = rules.after_swaps(self.spot, [s])
            self.at += 1
            self.t = 0.0
            if self.at >= len(self.swaps):
                for n, cup in enumerate(self.order):
                    board.put(cup, self._AT[n], 0)
                self.pick(words.WHICH, 2.0)
                self.go("ask")
        return True

    def on_ask(self, dt: float) -> bool:
        board, cur = self.board, self.ctl.cursor
        assert board is not None
        self.over_cup = -1
        if cur is not None:
            ahead, up = board.cell(cur[0] - board.left, cur[1] - (board.ground - board.h))
            self.over_cup = next((n for n in range(3) if abs(self._AT[n] - ahead) < 7 and -1 < up < 13), -1)
        for n, cup in enumerate(self.order):
            board.put(cup, self._AT[n], 1.5 if n == self.over_cup else 0)
        look = {"shy": "back", "curious": "front"}.get(self.nature, "up" if self.t % 4 > 2.5 else "front")
        self.show(self.v, SIT, "happy" if self.t < .8 else "normal", 1 if self.over_cup >= 0 else 0, look)
        return not self.bored(dt)

    def on_lift(self, _dt: float) -> bool:
        """先晃一下，再掀開。"""
        board, t = self.board, self.t
        assert board is not None
        right, cup = self.pickd == self.spot and not self.trick, self.order[self.pickd]
        if t < .32:
            board.put(cup, self._AT[self.pickd] + math.sin(t * 40) * .8, 0)
            self.show(self.v, SIT, "wow", 0, "front")
            self.said = False
            return True
        up = self._LIFT * spring_in((t - .32) / .25)
        board.put(cup, self._AT[self.pickd], up)
        if not self.trick:
            hop = abs(math.sin((t - .45) * 7)) * 5 * max(0.0, 1.4 - t) if right else 0.0
            if right or t > 1.0:
                board.cv.tag_lower(self.thing)
                board.put(self.thing, self._AT[self.spot], hop)
        if not right:                                       # 牠自己掀開對的那一個
            for n, other in enumerate(self.order):
                if n != self.pickd and (n == self.spot or self.trick):
                    board.put(other, self._AT[n], self._LIFT * spring_in((t - 1.0) / .25))
        if not self.said and t > (.5 if right else 1.05):
            self.said = True
            self._answer(right)
        if t > 2.7:
            self._again()
        return True

    def _answer(self, right: bool) -> None:
        if self.trick:
            self.v.holding = (self.props[self.what], (22.0, 7.5))
            self.show(self.v, UP, "happy", 1)
            self.v.spring.kick(.2)
            self.pick(words.TRICKED)
            return
        if right:
            self.play["cups"] = max(self.play["cups"], self.level)
            self.level = min(rules.TOP_LEVEL, self.level + 1)
            self.show(self.v, UP if self.level % 2 else SIT, "wow", 1)
            self.v.spring.kick(.2)
            self.v.emit("spark", 2)
            self.pick(words.FOUND)
            self.fans()
            self.counted()
        else:
            self.level = max(1, self.level - 1)
            self.show(self.v, SHY if self.nature == "shy" else SIT, "happy", 1)
            self.pick(words.MISSED)


# ── 拔河 ──────────────────────────────────────────────────────────────

class TugOfWar(Game):
    """抓住繩子的木柄往外拉。牠撐一陣子要換氣，那時候拉得動；忽然放手牠會往後滾。旁邊的會來幫牠。"""

    id = "tug"
    _REACH, _GRIP, _REST = 96, 11.0, 44.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.board = Board(ctl, v.x, v.y, self.side, self._REACH + 6, 24, 40)
        cv = self.board.cv
        self.lines = [cv.create_line(0, 0, 1, 1, width=w * self.board.sc, fill=c, smooth=True, capstyle="round") for w, c in ((2.4, "#4a2f24"), (1.3, "#e6cf9c"))]
        self.ribbon = self.board.add(play_art.RIBBON)
        self.handle = self.board.add(play_art.TOGGLE)
        cv.bind("<ButtonPress-1>", lambda e: self._grab(e.x, e.y))
        cv.bind("<B1-Motion>", lambda e: self._pull(e.x, e.y))
        cv.bind("<ButtonRelease-1>", lambda _e: self._release())
        self.held, self.loose, self.hx, self.hy, self.fly = False, 0.0, self._REST, 1.0, 0.0
        for o in ctl.views.values():                        # 站在附近的來幫忙
            if o is not v and o.pet.stage and o.state in ("idle", "walk") and o.sink == 0 and abs(o.y - v.y) < 3 and abs(o.x - v.x) < 700 and len(self.cast) < 3:
                self.cast.append(o)
                self.show(o, SIT, "happy")
        self.starts = {o: o.x for o in self.cast}
        self.hello()
        self._ready()

    @property
    def lively(self) -> bool:
        return self.phase != "rest" or self.t < 1.4

    def _ready(self) -> None:
        self.rule = rules.Tug(self.nature, self.rng, len(self.cast) - 1)
        self.easing, self.idle, self.hx, self.hy = False, 0.0, self._REST, 1.0
        self.prank = self.times >= 3 and self.nature in ("lively", "curious", "cuddly") and self.rng.random() < .15
        self.from_x = {o: o.x for o in self.cast}
        self.go("rest")

    def _spot(self, n: int, at: float) -> float:
        """第 n 隻站在哪裡（螢幕座標）。"""
        lo, hi = self.ctl.bounds(self.cast[n])
        return float(min(max(self.x0 + self.side * (at - 27 * n) * self.board_sc, lo), hi))

    @property
    def board_sc(self) -> int:
        return int(self.ctl.scale)

    # ── 你的手 ──
    def _grab(self, x: float, y: float) -> None:
        if self.phase != "rest" or self.board is None:
            return
        if self.t < .7:                                     # 還在走回來：站好了再開始
            self.early = (x, y)
            return
        ahead, _up = self.board.cell(x, y)
        if ahead > self._REST - 14:                         # 抓木柄附近的繩子也可以
            self.held, self.loose, self.idle = True, 0.0, 0.0
            self.go("tug")
            self._pull(x, y)
            self.pick(words.HEAVE, 1.0)
            self.ctl.wake_fast()

    def _pull(self, x: float, y: float) -> None:
        if self.held and self.board is not None:
            ahead, up = self.board.cell(x, y)
            self.hx, self.hy = max(24.0, min(float(self._REACH), ahead)), max(1.0, min(26.0, up - 4))

    def _release(self) -> None:
        if not self.held:
            return
        self.held = False
        if self.phase == "tug":
            self._send_back(self.rule.force)

    def _send_back(self, force: float) -> None:
        """你忽然放手：牠用多大力就往後滾多遠。"""
        if force < .3:
            self._ready()
            return
        self._tumble(-1, 8 + 22 * force, words.LET_GO)

    def _tumble(self, way: int, far: float, lines: tuple[str, ...]) -> None:
        self.way, self.far, self.from_at = way, far, self.rule.at
        self.pick(lines, 1.6)
        self.v.emit("puff", 3)
        self.go("tumble")

    # ── 每一格 ──
    def step(self, dt: float) -> bool:
        self.t += dt
        going = bool(getattr(self, "on_" + self.phase)(dt))
        if going:
            self._rope()
        return going

    def on_rest(self, dt: float) -> bool:
        """站好等你拿；每兩秒多輕輕扯一下。"""
        k = ease(self.t / .7)
        for n, o in enumerate(self.cast):
            o.dir = self.side
            goal = self._spot(n, 0)
            o.x = self.from_x[o] + (goal - self.from_x[o]) * k
            o.lift = abs(math.sin(k * math.pi * 3)) * 3 * (abs(goal - self.from_x[o]) > 6)
            self.show(o, PULL, "normal", 1, "front" if k >= 1 else "")
        self.hx = max(self._REST, (self.v.x - self.x0) * self.side / self.ctl.scale + self._GRIP + 20)
        if k >= 1 and self.early is not None:
            at, self.early = self.early, None
            if button_down():
                self._grab(*at)
                return True
        if k >= 1 and self.t % 2.4 < dt:
            self.v.spring.kick(-.1)
        self.twitch = max(0.0, 1 - (self.t % 2.4) / .3)
        return not self.bored(dt)

    def on_tug(self, dt: float) -> bool:
        self.loose = 0.0 if button_down() else self.loose + dt
        if self.held and self.loose > .6:                   # 視窗被藏過：放手的消息沒收到
            self._release()
            return True
        rule = self.rule
        was = rule.easing
        result = rule.step(dt, self.hx)
        if rule.easing != was:
            if rule.easing:
                self.pick(words.PANT, .9)
                self.v.emit("drop", 2)
            else:
                if self.prank and rule.rounds >= 1 and rule.force > .5:
                    self.prank = False
                    self._joke()
                    return True
                self.v.emit("puff", 2)
                if self.rng.random() < .5:
                    self.pick(words.HEAVE, .9)
            for o in self.cast:
                o.spring.kick(.14 if rule.easing else -.18)
        for n, o in enumerate(self.cast):
            o.x = self._spot(n, rule.at)
            strain = int(self.t / .16) % 2 if rule.force > .3 else 0
            o.lift = 0.0
            if rule.easing:
                self.show(o, PULL, "yawn" if o.pet.nature == "sleepy" else "chomp", 1)
            else:
                self.show(o, PULL, "sleep" if strain or rule.force > .8 else "normal", 0, "front")
        if rule.tired > .5 and not self.told and self.times < 6:
            self.told = True
            self.pick(words.TIRED, 2.0)
        if result:
            self._won(result)
        return True

    def _won(self, result: int) -> None:
        self.held = False
        if result > 0:
            self.play["tug"] = min(9999, self.play["tug"] + 1)
            self._tumble(1, 26, words.PULLED)
        else:
            self._tumble(-1, 7, words.IT_WON)
        self.fans("wow")
        self.counted()
        self.result = result

    result = 0
    told = False                                            # 這一次講過「不要一直拉」了
    early: tuple[float, float] | None = None

    def _joke(self) -> None:
        """牠先放手，笑著看你。"""
        self.held = False
        self.pick(words.PRANK, 1.8)
        for o in self.cast:
            self.show(o, SHY if o.pet.nature == "shy" else SIT, "happy", 1)
            o.spring.kick(.2)
        self.fly = self.hx
        self.go("joke")

    def on_joke(self, _dt: float) -> bool:
        if self.t > 2.4:
            self._ready()
        return True

    def on_tumble(self, _dt: float) -> bool:
        """滾出去、躺平、坐起來。"""
        t, fly = self.t, .62
        k = min(1.0, t / fly)
        at = self.from_at + self.way * self.far * (1 - (1 - k) ** 2)
        for n, o in enumerate(self.cast):
            o.x = self._spot(n, at)
            if k < 1:
                o.lift = math.sin(k * math.pi) * (10 if self.way > 0 else 6)
                self.show(o, ROLL, "wow", (int(t / .07) * self.way * 1) % 4)
            elif t < 1.7:
                if o.lift:
                    o.lift = 0.0
                    o.spring.kick(-.26)
                    o.emit("puff", 2)
                self.show(o, SIT if self.result < 0 else BELLY, "wow" if t < .95 else "happy", int(t / .3) % 2)
            else:
                self.show(o, UP if self.result < 0 else SIT, "happy", 1)
        if t > 1.72 and self.far:
            self.far, self.from_at = 0.0, at
            if self.result > 0:
                self.v.emit("heart", 3)
                self.pick(words.OOPS[self.nature])
            elif self.result < 0:
                self.cheer()
        if t > 3.2:
            self.result = 0
            self._ready()
        return True

    # ── 繩子 ──
    def _hand(self) -> tuple[float, float]:
        """牠抓著繩子的地方：往前幾格、離地幾格。小的抓得比較低。"""
        x, y = poses_game.grip(sprites.Look(self.v.pet.stage, self.v.pet.variety, pose=PULL, frame=self.v.shown[2] if self.v.shown[0] == PULL else 0))
        return x - sprites.GW / 2, float(sprites.BASELINE_ROW - y)

    def _rope(self) -> None:
        board = self.board
        if board is None:
            return
        at_x, at_up = self._hand()
        gx = (self.v.x - self.x0) * self.side / board.sc + at_x
        if self.phase == "tumble":                          # 沒有人抓的那一頭跟著飛
            if self.way < 0:
                self.hx += (gx + 30 - self.hx) * .25
            self.hy += (1 - self.hy) * .2
        elif self.phase == "joke":
            self.hx = min(self._REACH + 0.0, self.fly + self.t * 60) if self.t < .3 else self.hx
            self.hy += (1 - self.hy) * .2
        free = self.phase in ("tumble", "joke") and (self.phase == "joke" or self.t < 1.7)
        y0 = 1.5 if free else at_up
        far = max(1.0, self.hx - gx)
        slack = max(0.0, self._REST - self._GRIP + 6 - far) * .5 if self.phase != "tug" else max(0.0, 22 - far) * .6
        shake = math.sin(self.t * 70) * self.rule.shake * (.5 + self.rule.tired) if self.phase == "tug" else self.twitch * math.sin(self.t * 40) if self.phase == "rest" else 0.0
        points: list[float] = []
        for n in range(9):
            k = n / 8
            up = y0 + (self.hy + 4.5 - y0) * k - math.sin(k * math.pi) * slack + math.sin(k * math.pi * 3) * shake
            points += board.xy(gx + far * k, max(1.0, up))
        for line in self.lines:
            board.cv.coords(line, *points)
        middle = board.cell(points[8], points[9])
        board.put(self.ribbon, middle[0], max(0.0, middle[1] - 3.4))
        board.put(self.handle, self.hx, self.hy - .5)

    twitch = 0.0


# ── 頭頂疊疊樂 ────────────────────────────────────────────────────────

class Stack(Game):
    """氣球吊著東西在頭上飄，點牠一下就放下來。疊歪了會搖，太歪就全部垮掉。"""

    id = "stack"
    WAIT = 22.0
    _GAP = 13.0                                             # 氣球吊得比最上面那一樣高幾格

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.board = Board(ctl, v.x, v.y, self.side, 78, 42, 112)
        self.board.cv.bind("<ButtonPress-1>", lambda _e: self.press())
        self.note: list[int] = []
        self.crown = self._crown()
        self.pile = rules.Pile(self.nature)
        self.items: list[tuple[int, int]] = []              # 哪一張圖、幾格高
        self.bits: list[dict[str, float]] = []              # 掉下來的
        self.fall: dict[str, float] | None = None
        self.told = 0.0
        self._tell(words.HOW["stack"] if self.times < 2 else life.pick(ctl.state, words.OPEN["stack"], self.rng), 3.0)
        self._ready()
        self._float()

    def _crown(self) -> float:
        """頭頂（或帽子頂）離地幾格。"""
        self.show(self.v, UP, "normal", 0, "up")
        look = self.v.look()
        sprite = sprites.render(look)
        middle = round(poses._Body(look).x(21))
        top = min((y for y in range(sprite.h) for x in range(middle - 2, middle + 3) if sprite.at(x, y)), default=8)
        self.middle = middle - sprites.GW / 2
        return float(sprites.BASELINE_ROW - top) - 1

    def _ready(self) -> None:
        board = self.board
        assert board is not None
        board.drop(*(i for i, _h in self.items), *(int(b["it"]) for b in self.bits))
        self.items, self.bits, self.fall, self.idle = [], [], None, 0.0
        self.pile = rules.Pile(self.nature)
        self.bag: list[int] = []

    def _tall(self, n: int | None = None) -> float:
        """第 n 樣的底部離地幾格。"""
        return self.crown + sum(h - 1 for _i, h in self.items[:n])

    def _float(self) -> None:
        """下一顆氣球飄過來。"""
        board = self.board
        assert board is not None
        if not self.bag:
            self.bag = list(range(len(play_art.PILE)))
            self.rng.shuffle(self.bag)
        rows = play_art.PILE[self.bag.pop()]
        self.load, self.load_h = board.add(rows), len(rows)
        self.balloon = board.add(self.rng.choice(play_art.BALLOONS))
        self.phase_at, self.from_side = self.rng.uniform(0, 6.28), self.rng.choice((-1, 1))
        self.go("float")

    def _slide(self) -> float:
        """氣球現在在哪裡：越疊越快一點。"""
        w = 1.6 + .14 * len(self.items)
        return self.middle + math.sin(self.phase_at + self.t * w) * 17 + self.from_side * 34 * (1 - ease(self.t / .6))

    @property
    def lively(self) -> bool:
        return self.phase != "rest" or self.t < 2.0

    def press(self) -> bool:
        self.idle = 0.0
        if self.phase == "float" and self.t > .35 and self.board is not None:
            self.fall = {"x": self._slide(), "up": self._tall() + self._GAP, "v": 0.0}
            self.gone = self._slide()
            self.go("drop")
        elif self.phase == "rest" and self.t > .5:
            self._tell("")
            self._ready()
            self._float()
        self.ctl.wake_fast()
        return True

    def _tell(self, text: str, secs: float = 1.4) -> None:
        """話寫在旁邊：頭上有東西，泡泡會蓋住。"""
        board = self.board
        assert board is not None
        board.drop(*self.note)
        self.note, self.told = [], secs
        if not text:
            return
        x, y = board.xy(24, 25)
        label = board.cv.create_text(x, y, text=text, font=(FONT, plain_points(board.cv, 10)), fill="#3a2820", anchor="center")
        x1, y1, x2, y2 = board.cv.bbox(label)
        shift = board.xy(19, 0)[0] - (x1 if self.side > 0 else x2)
        board.cv.move(label, shift, 0)
        x1, x2 = x1 + shift, x2 + shift
        box = board.cv.create_rectangle(x1 - 6, y1 - 3, x2 + 6, y2 + 3, fill="#fffdf9", outline="#4a2f24", width=2)
        near = x1 - 5 if self.side > 0 else x2 + 5
        tail = board.cv.create_polygon(near, y1 + 3, near - self.side * 9, (y1 + y2) / 2, near, y2 - 3, fill="#fffdf9", outline="#4a2f24", width=2)
        cover = board.cv.create_line(near, y1 + 5, near, y2 - 5, fill="#fffdf9", width=3)
        board.cv.tag_raise(label)
        self.note = [box, tail, cover, label]

    def _spoken(self, options: tuple[str, ...], secs: float = 1.2, **fill: Any) -> None:
        self._tell(life.pick(self.ctl.state, options, self.rng).format(**fill), secs)

    def step(self, dt: float) -> bool:
        self.t += dt
        if self.note:
            self.told -= dt
            if self.told <= 0:
                self._tell("")
        if self.items and self.phase != "rest" and self.pile.step(dt):
            self._crash()
        self._draw()
        self._scatter(dt)
        return bool(getattr(self, "on_" + self.phase)(dt))

    def _draw(self) -> None:
        board = self.board
        assert board is not None
        for n, (item, _h) in enumerate(self.items):
            board.put(item, self.middle + self.pile.x(n), self._tall(n))
        worried = abs(self.pile.sway) + abs(self.pile.lean) * .4 > 2.0
        if self.phase in ("float", "drop", "land"):
            mood = "wow" if worried else "normal"
            self.show(self.v, UP, mood, int(self.t / .12) % 2 if worried else 0, "up")
            if worried and self.rng.random() < .01 and not self.note:
                self._spoken(words.SHAKY)

    def on_float(self, dt: float) -> bool:
        board = self.board
        assert board is not None
        x, up = self._slide(), self._tall() + self._GAP + math.sin(self.t * 2.2) * 1.2
        board.put(self.load, x, up)
        board.put(self.balloon, x, up + self.load_h - 1)
        return not self.bored(dt)

    def on_drop(self, dt: float) -> bool:
        board, f = self.board, self.fall
        assert board is not None and f is not None
        t = float(self.t)
        up = self._tall() + self._GAP + self.load_h + (90 * t + 14) * t                             # 氣球輕了，往上飛走
        board.put(self.balloon, self.gone + math.sin(self.t * 9), up)
        f["v"] += 260 * dt
        f["up"] -= f["v"] * dt
        if f["up"] <= self._tall() and "miss" not in f:
            result = self.pile.add(f["x"] - self.middle)
            if result == "miss":
                f["miss"] = 1.0
                self._spoken(words.SIDE)
                self.v.spring.kick(.1)
                self.bits.append({"it": self.load, "x": f["x"], "up": f["up"], "vx": 9.0 if f["x"] > self.middle else -9.0, "v": f["v"] * .5, "age": 0.0, "floor": 0.0})
            else:
                self.items.append((self.load, self.load_h))
                self.v.spring.kick(-.12)
                if result == "perfect":
                    self.v.emit("spark", 2)
                    if self.rng.random() < .5:
                        self._spoken(words.MIDDLE)
            self.fall = None
            self.go("land")
        else:
            board.put(self.load, f["x"], f["up"])
        return True

    def on_land(self, _dt: float) -> bool:
        board = self.board
        assert board is not None
        board.put(self.balloon, self.gone, self._tall() + self._GAP + 40 + self.t * 160)
        if self.t > .45:
            board.drop(self.balloon)
            if len(self.items) >= rules.FULL:
                self._result(True)
            else:
                self._float()
        return True

    def _crash(self) -> None:
        """全部掉下來：從上面往兩邊散。"""
        board = self.board
        assert board is not None
        if self.phase in ("float", "drop", "land"):
            board.drop(self.balloon)
            if self.phase != "land":
                board.drop(self.load)
        self._result(False)

    def _result(self, full: bool) -> None:
        n, best = len(self.items), self.play["stack"]
        self.play["stack"] = max(best, n)
        way = 1.0 if self.pile.sway + self.pile.lean >= 0 else -1.0
        for k, (item, _h) in enumerate(self.items):
            side, rank = way if k % 2 else -way, k // 2     # 往兩邊掉成兩小堆，不要蓋住牠的臉
            spread = 1.4 * (side * (20 + 14 * (rank % 2)) - self.pile.x(k))
            self.bits.append({"it": item, "x": self.middle + self.pile.x(k), "up": self._tall(k), "vx": spread * self.rng.uniform(.95, 1.15), "v": -self.rng.uniform(6, 26), "age": -.03 * k, "floor": rank // 2 * 4.0})
        self.items = []
        self.score, self.full, self.record = n, full, n > best >= 3
        self.v.emit("puff", 4)
        self._spoken(words.CRASH, 1.0)
        self.go("crash")

    def on_crash(self, _dt: float) -> bool:
        if self.t < 1.0:
            self.show(self.v, SHY if self.t > .5 else UP, "wow", 0)
        else:
            if self.full or self.record:
                self.cheer(False)
            else:
                self.show(self.v, SIT, "happy", 1)
                self.v.spring.kick(.14)
            self.fans()
            self._tell("")
            self.counted()
            self.say((words.TOP if self.full else words.BEST if self.record else words.COUNT).format(n=self.score), 3.2)        # 頭上空了：用平常的泡泡
            self.go("rest")
        return True

    def on_rest(self, dt: float) -> bool:
        return not self.bored(dt)

    def _scatter(self, dt: float) -> None:
        """掉下來的東西彈兩下，過一會兒沉到地板下。"""
        board, alive = self.board, []
        assert board is not None
        for b in self.bits:
            b["age"] += dt
            if b["age"] < 0:
                alive.append(b)
                continue
            b["v"] += 190 * dt
            b["up"] -= b["v"] * dt
            b["x"] += b["vx"] * dt
            if b["age"] > 2.6 and self.phase not in ("rest", "crash"):
                b["up"] = -(b["age"] - 2.6) * 14
            elif b["up"] <= b["floor"]:
                b["up"], b["v"], b["vx"] = b["floor"], (-b["v"] * .4 if b["v"] > 22 else 0.0), b["vx"] * .75
            b["x"] = max(-36.0, min(66.0, b["x"]))
            board.put(int(b["it"]), b["x"], b["up"])
            if b["up"] < -9:
                board.drop(int(b["it"]))
            else:
                alive.append(b)
        self.bits = alive


# ── 教牠一招 ──────────────────────────────────────────────────────────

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


class Teach(Game):
    """餅乾屑跟著游標：拿高牠站起來，拿低牠趴下，繞一圈牠轉圈。做對了把餅乾屑拿到嘴邊給牠，幾次就學會。"""

    id = "trick"
    WAIT = 20.0
    _BITES = 5
    crumb: Treat | None = None

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        self.left, self.did, self.since, self.near, self.quick = self._BITES, "", 0.0, 0.0, 0.0
        self.lure, self.pose = rules.Lure(), (SIT, "normal", 0)
        self.hello()
        self._next()

    @property
    def hwnd(self) -> int:
        return int(getattr(self.crumb, "hwnd", 0))

    def _next(self) -> None:
        cur = self.ctl.cursor or cursor_pos() or (int(self.v.x), int(self.v.y - 200))
        self.crumb = Treat(self.ctl, (cur[0] + 20, cur[1] + 14))
        self.lure.forget()
        self.near = 0.0
        self.go("watch")

    def close(self) -> None:
        if self.crumb is not None:
            self.crumb.destroy()
            self.crumb = None
        super().close()

    def _where(self) -> tuple[float, float]:
        assert self.crumb is not None
        sc = self.ctl.scale
        return (self.crumb.x - self.v.x) / sc * self.v.dir, (self.v.y - self.crumb.y) / sc

    def step(self, dt: float) -> bool:
        self.t += dt
        self.since += dt
        self.idle += dt                                     # 游標停著不動：做幾次給你看就收起來
        if self.crumb is not None:
            cur = self.ctl.cursor or cursor_pos()
            if cur is not None:
                self.quick = self.crumb.follow(cur, dt)
                self.idle = 0.0 if self.quick > 30 else self.idle
        return bool(getattr(self, "on_" + self.phase)(dt))

    def _eyes(self) -> str:
        v, crumb = self.v, self.crumb
        if crumb is None:
            return ""
        half, tall = v.extent()
        return feel.look_toward(crumb.x - v.x, crumb.y - v.y, half, tall, v.dir)

    def on_watch(self, dt: float) -> bool:
        """眼睛跟著餅乾屑；太遠就走過去，到嘴邊先聞一聞再咬。"""
        v = self.v
        ahead, up = self._where()
        if self._sniffing(dt, ahead, up):
            return True
        trick = self.lure.step(dt, ahead, up, v.dir, self.play) if abs(ahead) < 60 else ""
        if trick:
            self._try(trick)
            return True
        if ahead < -6:                                      # 跑到後面去了：轉過來
            v.dir = -v.dir
            v.spring.kick(.08)
        if abs(ahead) > 30 and up < 70:
            lo, hi = self.ctl.bounds(v)
            v.x = min(max(v.x + v.dir * 26 * self.ctl.scale * dt, lo), hi)
            self.show(v, "", "happy", int(self.t / .13) % 2, walk=True)
        else:
            eager = self.lure.held > .2 and self.lure.where in ("high", "sky", "low")
            pose = {"high": SIT, "sky": SIT, "low": SNIFF}.get(self.lure.where, SIT) if eager else SIT
            self.show(v, pose, "wow" if self.lure.where == "sky" else "normal", int(self.t / .2) % 2 if eager else 0, self._eyes())
            if self.t > 6.0 and rules.known(self.play):     # 你沒有動：牠自己做最近學會的，看你給不給
                self._try(self.rng.choice(rules.known(self.play)))
        return not self.bored(0)

    def _sniffing(self, dt: float, ahead: float, up: float) -> bool:
        if rules.zone(ahead, up) != "mouth" or self.quick > 900:
            self.near = 0.0
            return False
        self.near += dt
        self.idle = 0.0
        wait = {"glutton": .3, "shy": 1.0, "curious": .9}.get(self.nature, .55)
        self.show(self.v, SNIFF if ahead > 14 and up < 18 else SIT, "normal" if self.near < wait * .7 else "chomp", int(self.near / .14) % 2)
        if self.near >= wait:
            self._eat()
        return True

    def _try(self, trick: str) -> None:
        """做那一招：還沒學會的搖搖晃晃。"""
        self.did, self.since, self.sure = trick, 0.0, rules.knows(self.play, trick)
        self.v.spring.kick(-.2 if trick != "down" else -.1)
        if self.sure:
            if self.rng.random() < .4:
                self.pick(words.SHOW, 1.2)
        elif trick != "stand" and self.rng.random() < .7:   # 站起來的時候餅乾屑就在頭上，不要擋住
            self.pick(words.TRYING, 1.2)
        self.turned = 0
        self.go("act")

    def on_act(self, dt: float) -> bool:
        v, t, sure = self.v, self.t, self.sure
        v.lift = 0.0
        secs = 1.0
        if self.did == "stand":
            wobble = 0 if sure else int(t / .1) % 2
            self.show(v, STAND, "happy" if sure else "wow", wobble)
        elif self.did == "jump":
            hops = 2 if sure else 1
            secs = .42 * hops
            v.lift = abs(math.sin(math.pi * hops * min(1.0, t / secs))) * (17 if sure else 8)
            self.show(v, UP if v.lift > 3 else SIT, "happy", 1)
        elif self.did == "down":
            self.show(v, LOAF, "happy" if sure or t > .5 else "normal")
        else:
            secs = .8 if sure else 1.1
            turns = int(t / (secs / 4))
            if turns != self.turned and turns <= 4:
                self.turned = turns
                v.dir = -v.dir
            self.show(v, STAND if sure else "", "happy", turns % 2)
        if t >= secs:
            v.lift = 0.0
            if self.did in ("jump", "spin"):
                v.spring.kick(-.16)
            if sure:
                v.emit("spark", 1)
            self.go("beg")
        return True

    def on_beg(self, dt: float) -> bool:
        """做完了，看著你：餅乾屑拿過來就是做對了。"""
        ahead, up = self._where()
        if self.did == "stand" and self.t < 1.6 and rules.zone(ahead, up) != "mouth":
            self.show(self.v, STAND, "happy", 0)
        elif self.did == "down" and self.t < 2.0 and rules.zone(ahead, up) != "mouth":
            self.show(self.v, LOAF, "happy")
        elif not self._sniffing(dt, ahead, up):
            self.show(self.v, SIT, "normal", 1, self._eyes())
        if self.phase == "beg" and self.t > 4.0:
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
            self.learned = rules.practised(self.play, self.did)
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
                self.say(words.LEARNED.format(trick=rules.TRICKS[self.did]), 2.2)
                self.fans()
            else:
                self.show(v, SIT, "happy", 1)
                v.emit("heart", 1)
                if self.did:
                    self.pick(words.YES, 1.3) if not self.sure else None
                else:
                    self.pick(words.FREE, 1.3)
        if self.t < (2.4 if self.learned else 1.4):
            return True
        self.did = ""
        if self.left > 0:
            self._next()
            return True
        self.counted()
        self.pick(words.ENOUGH, 2.0)
        return False


# ── 拍照 ──────────────────────────────────────────────────────────────

class Snap(Game):
    """牠一直換姿勢，你挑時間按相機。好看的可以留在相簿。"""

    id = "snap"
    WAIT = 30.0
    _CAM, _PHOTO = 36.0, 63.0

    def __init__(self, ctl: Any, v: Any) -> None:
        super().__init__(ctl, v)
        for o in ctl.views.values():                        # 旁邊的也一起入鏡
            if o is not v and o.pet.stage and o.state in ("idle", "walk") and o.sink == 0 and abs(o.y - v.y) < 3 and abs(o.x - v.x) < 90 * ctl.scale and len(self.cast) < 3:
                self.cast.append(o)
        self.board = Board(ctl, v.x, v.y, self.side, 86, 30, 62)
        self.camera = self.board.add(play_art.CAMERA, self._CAM, 0)
        self.board.cv.bind("<ButtonPress-1>", lambda e: self._touch(e.x, e.y))
        self.corners = self._frame()
        self.poof = self.board.add(play_art.POOF)
        self.now: dict[Any, rules.Shot] = {}
        self.till: dict[Any, float] = {}
        self.print: list[int] = []
        self.buttons: list[tuple[float, float, float, float, str]] = []
        self.photo: dict[str, Any] | None = None
        self.hello()
        self.go("pose")
        for o in self.cast:
            self._change(o)

    @property
    def lively(self) -> bool:
        return self.phase in ("flash", "develop") or self.t < .3

    def _frame(self) -> list[int]:
        """取景框的四個角。"""
        board, out = self.board, []
        assert board is not None
        for x, dx in ((-27, 6), (27, -6)):
            for up, dy in ((1, 6), (52, -6)):
                out.append(board.cv.create_line(*board.xy(x + dx, up), *board.xy(x, up), *board.xy(x, up + dy), fill="#8a6b55", width=max(2, board.sc - 1)))
        return out

    def _change(self, o: Any) -> None:
        shot = rules.next_shot(o.pet.nature, self.now[o].text if o in self.now else "", self.rng)
        self.now[o], self.till[o] = shot, shot.secs * self.rng.uniform(.8, 1.3)
        o.spring.kick(-.12)
        self.show(o, shot.pose, shot.mood, shot.frame, shot.gaze)

    def step(self, dt: float) -> bool:
        self.t += dt
        return bool(getattr(self, "on_" + self.phase)(dt))

    def on_pose(self, dt: float) -> bool:
        for o in self.cast:
            self.till[o] -= dt
            if self.till[o] <= 0:
                self._change(o)
        return not self.bored(dt)

    def press(self) -> bool:
        if self.phase == "pose":
            self.shoot()
            return True
        return self.phase in ("flash", "develop")

    def _touch(self, x: float, y: float) -> None:
        for left, top, right, bottom, what in self.buttons:
            if left <= x <= right and top <= y <= bottom:
                self.answer(what)
                return
        if self.phase == "pose":
            self.shoot()
        elif self.phase == "look":
            self.answer("again")

    def shoot(self) -> None:
        """按下去的那一刻是什麼樣子，照片就是什麼樣子。"""
        self.idle = 0.0
        state, ctl = self.ctl.state, self.ctl
        self.photo = album.snap(state, ctl.today(), [(o.pet, ctl.outfit_cache(o.pet), self.now[o].pose, self.now[o].mood, self.now[o].frame) for o in self.cast], self.now[self.v].text)
        assert self.board is not None
        self.board.put(self.poof, self._CAM - 3, 9)
        for line in self.corners:
            self.board.cv.itemconfigure(line, fill="#ffffff", width=self.board.sc * 2)
        self.go("flash")
        ctl.wake_fast()

    def on_flash(self, _dt: float) -> bool:
        board = self.board
        assert board is not None
        squash = 1 if self.t < .08 else 0
        board.put(self.camera, self._CAM, -squash)
        if self.t > .16:
            board.put(self.poof, 0, -99)
            for line in self.corners:
                board.cv.itemconfigure(line, fill="#8a6b55", width=max(2, board.sc - 1))
            self.shade = -1
            self.go("develop")
        return True

    def on_develop(self, _dt: float) -> bool:
        """照片從相機上面升起來，顏色慢慢跑出來。"""
        board = self.board
        assert board is not None
        shade = min(5, int(self.t / .16))
        if shade != self.shade:
            self.shade = shade
            self._draw_print(shade / 5)
        up = 9 + 5 * spring_in(self.t / .5)
        for item, dx, dy in zip(self.print, (0.0, 0.0), (0.0, 3.0), strict=True):
            board.put(item, self._PHOTO + dx, up + dy)
        for o in self.cast:
            if self.t > .45:
                o.dir = self.side
                self.show(o, SNIFF if o is self.v else SIT, "normal", int(self.t / .3) % 2, "front")
        if self.t > 1.15:
            self._ask()
        return True

    def _draw_print(self, clear: float) -> None:
        from PIL import Image, ImageTk
        board, photo = self.board, self.photo
        assert board is not None and photo is not None
        image = album.picture(photo).convert("RGB")
        image = Image.blend(Image.new("RGB", image.size, "#efe6d6"), image, clear)
        image = image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST)
        paper = Image.new("RGB", (image.width + 12, image.height + 26), "#fffdf9")
        paper.paste((205, 189, 160), (0, 0, paper.width, 1))
        for box in ((0, 0, 1, paper.height), (paper.width - 1, 0, paper.width, paper.height), (0, paper.height - 1, paper.width, paper.height)):
            paper.paste((205, 189, 160), box)
        paper.paste(image, (6, 6))
        first = not self.print
        self._sheet = ImageTk.PhotoImage(paper, master=board.cv)
        self._blank = ImageTk.PhotoImage(Image.new("RGB", (1, 1), "#fffdf9"), master=board.cv)
        if first:
            self.print = [int(board.cv.create_image(0, -500, image=self._sheet, anchor="s")), int(board.cv.create_image(0, -500, image=self._blank, anchor="s"))]
        else:
            board.cv.itemconfigure(self.print[0], image=self._sheet)

    def _ask(self) -> None:
        board, photo = self.board, self.photo
        assert board is not None and photo is not None
        shot = self.now[self.v]
        self.pick(words.CAUGHT.get(shot.text, words.NICE), 2.4)
        self.v.spring.kick(.1)
        self.show(self.v, SIT, "happy", 1)
        x, y = board.xy(self._PHOTO, 1)
        half = 48 + 6
        self.text = [board.cv.create_text(x, y - 13 * board.sc - 13, text=shot.text, font=(FONT, plain_points(board.cv, 8)), fill="#6d5443", anchor="center")]
        wide = half - 3
        for n, (word, what) in enumerate((("留著", "keep"), ("再拍", "again"))):
            left, top = x - half + n * (wide + 6), y - 26
            self.text.append(board.cv.create_rectangle(left, top, left + wide, top + 22, fill="#f7dfb0" if what == "keep" else "#f3ece1", outline="#8a6b55"))
            self.text.append(board.cv.create_text(left + wide / 2, top + 11, text=word, font=(FONT, plain_points(board.cv, 10)), fill="#3a2820"))
            self.buttons.append((left, top, left + wide, top + 22, what))
        self.counted()
        self.go("look")

    text: list[int]

    def on_look(self, dt: float) -> bool:
        return not self.bored(dt)

    def answer(self, what: str) -> None:
        """留著就貼進相簿；再拍就把這張收掉。"""
        board, photo = self.board, self.photo
        assert board is not None and photo is not None
        board.drop(*self.text, *self.print)
        self.text, self.print, self.buttons, self.photo, self.idle = [], [], [], None, 0.0
        if what == "keep":
            full = album.keep_snap(self.ctl.state, photo)
            self.ctl.mark()
            if full is not None:
                self.v.emit("heart", 2)
            if full is None:
                self.say(words.NO_ROOM, 2.4)
            elif full:
                self.say(words.SWAPPED, 2.4)
            else:
                self.pick(words.KEPT, 1.8)
        for o in self.cast:
            self._change(o)
        self.go("pose")
        self.ctl.wake_fast()


KINDS: dict[str, Callable[[Any, Any], Game]] = {g.id: g for g in (Hands, Cups, TugOfWar, Stack, Teach, Snap)}
