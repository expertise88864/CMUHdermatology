"""小蟎在桌面上活著的樣子：小動作、小事、被摸被抱的反應、眼睛看哪裡、什麼時候開口。

`LifeView` 混進一隻寵物的視窗（`window.PetView`），`LifeMixin` 混進控制器。內容在 `acts`、`lines`，記得什麼在 `life`，手感在 `feel`。
看診中（`quiet`）全部不動：不演、不看游標、不說話。
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from . import acts, catalog, feel, jokes, life, model, offwork, poses, poses_play, quirks, riddles, sprites, tales, trips
from .meals import clock_slot

if TYPE_CHECKING:
    from .toys import Ball, FoodToken

CHAT_SECS = (12 * 60.0, 24 * 60.0)                          # 多久隨口說一句（人在的時候才說）
FIRST_CHAT = (2 * 60.0, 5 * 60.0)                           # 剛看完診
JOKE_SECS = (15 * 60.0, 50 * 60.0)                          # 一個診次開始後，人在電腦前多久才問
JOKE_ASK, JOKE_SIGN = 25.0, "聽笑話"                        # 問的泡泡留幾秒；沒回答就換成床邊的小牌子
RIDDLE_ODDS, RIDDLE_SECS, RIDDLE_SIGN, RIDDLE_LEFT = .4, 60.0, "猜謎題", "看答案"      # 五次裡兩次是出題；題目留一分鐘給你想
GESTURE_SECS = (90.0, 240.0)                                # 有人在用電腦：幾分鐘一個小動作
ALONE_SECS = (18.0, 50.0)                                   # 沒人碰滑鼠時多一點
HERE = 120.0                                                # 這麼久沒動鍵盤滑鼠就當作不在，不說話
OFFER_AFTER, OFFER_SECS, OFFER_CALM = 8.0, 75.0, 240.0      # 有空之後幾秒來找你玩、等多久；沒看診多久才算有空
EGG_AFTER, EGG_ASK = (40.0, 90.0), 40.0                     # 看完診後幾秒問要不要換新的蛋出來養、等多久
EGG_LATER, EGG_MISSED, EGG_NEXT = 21, 3, 7                  # 說了先放著、沒看到、剛換過一隻：幾天後才再問
EGG_WORDS = "毛囊裡有顆新的蛋，想換誰回去休息？"
RUB_COUNTS = 2.5                                            # 摸這麼久算摸一次
_ROLL_AT = 5.0                                              # 摸這麼久會翻肚子（學會以後）
_DUSTY = 600.0                                              # 落地多快會揚起灰塵（px/s）
_NAPS = 9.0                                                 # 愛睏的摸這麼久會睡著
_TALL = frozenset({poses.HOLD, poses.STAND, acts.SIT, acts.WASH, acts.SHY, poses_play.DANGLE, poses_play.LIMP})


class LifeView:
    """一隻小蟎的身體語言。"""

    ctl: Any
    pet: model.Pet
    x: float
    y: float
    w: int
    dir: int
    state: str
    t: float
    frame: int
    mood: str
    mood_t: float
    drag: dict[str, Any] | None
    cv: Any
    extent: Callable[[], tuple[float, float]]
    _idle_face: Callable[[str, str, str], tuple[str, str, bool]]
    _aloft: Callable[[], tuple[str, int] | None]
    tween: Any
    look: Callable[[], sprites.Look]
    _draw_bubble: Callable[[str | None], None]
    bubble_text = ""
    say: Callable[..., None]
    emit: Callable[..., None]
    act_then: Callable[[], None] | None = None

    def _live(self) -> None:
        """建立視窗時叫一次。"""
        self.spring, self.swing, self.rub = feel.Spring(), feel.Swing(), feel.Stroke()
        self.act: acts.Act | None = None
        self.act_words: dict[str, str] = {}
        self.act_at, self.act_t = 0, 0.0
        self.show_pose, self.show_t = "", 0.0               # 暫時換一下的姿勢
        self.gaze, self.gaze_t = "", 0.0
        self.rub_t = self.rub_count = 0.0
        self.last_act = ""
        self.rub_said = False
        self.held_at: float | None = None                   # 被拎著：上一格的 x
        self.turned = 0.0
        self._pose = ""
        self.tossed = self.flung = self.reminded = False    # 正從你手上掉下來；是不是用甩的；今天提醒過輕一點
        self.impact = 0.0                                   # 這一次落地最快多快
        self.fed_at = 0.0

    @property
    def squash(self) -> float:
        return 0.0

    @squash.setter
    def squash(self, secs: float) -> None:
        """壓一下再彈回來。"""
        self.spring.kick(-min(.3, max(0.0, secs)))

    # ── 演 ──
    def play(self, act: acts.Act, words: dict[str, str] | None = None, then: Callable[[], None] | None = None) -> None:
        """`then`：從頭到尾演完了才會叫；中途被打斷就算了。"""
        legs = str(catalog.STAGES[self.pet.stage].legs * 2)
        self.act_words = {"name": self.pet.name, "owner": self.ctl.state.owner, "legs": legs, **(words or {})}
        self.act, self.act_at, self.last_act, self.act_then = act, -1, act.id, then
        self.state, self.show_pose = "act", ""
        self._next_step()

    def _next_step(self) -> None:
        act = self.act
        self.act_at += 1
        if act is None or self.act_at >= len(act.steps):
            self.act = None
            self.state, self.t = "idle", 1.0
            done, self.act_then = self.act_then, None
            if done is not None:
                done()
            return
        step = act.steps[self.act_at]
        self.act_t, self.frame = 0.0, step.frame
        if step.turn:
            self.dir *= -1
        if step.kick:
            self.spring.kick(step.kick)
        if step.say:
            self.say(step.say.format(**self.act_words), max(1.2, step.secs))
        if step.mark:
            self.emit(step.mark, step.n)

    def _step_act(self, dt: float) -> None:
        act = self.act
        if act is None or self.ctl.quiet:
            self.act = None
            self.state, self.t = "idle", .3
            return
        step = act.steps[self.act_at]
        self.act_t += dt
        if step.beat:
            self.frame = step.frame + int(self.act_t / step.beat) % (4 if step.pose == acts.ROLL else 2)
        if self.act_t >= step.secs:
            self._next_step()

    def _hop(self) -> float:
        """原地跳的高度（幾格）。"""
        if self.state != "act" or self.act is None:
            return 0.0
        step = self.act.steps[self.act_at]
        return abs(math.sin(math.pi * step.hop * self.act_t / step.secs)) * 4 if step.hop else 0.0

    def _hurry(self) -> bool:
        """需要快節奏：彈性還在動、正在被摸、東西在飛。"""
        if self.spring.moving or self.state == "stroke" or self.tween is not None:
            return True
        if self.state == "act" and self.act is not None:
            step = self.act.steps[self.act_at]
            return step.hop > 0 or step.to is not None or 0 < step.beat < .2
        return False

    # ── 每一格 ──
    def _step_life(self, dt: float) -> None:
        self.spring.step(dt)
        if self.show_t > 0:
            self.show_t -= dt
            if self.show_t <= 0:
                self.show_pose = ""
        if self.state == "act":
            self._step_act(dt)
        elif self.state == "stroke":
            self._step_stroke(dt)
        elif self.state == "offer":
            self.t -= dt
            if self.ctl.quiet:
                self.state, self.t = "idle", 1.0
            elif self.t <= 0:
                self.state, self.t = "idle", 1.0
                self.play(acts.alone(self.offered))
        elif self.state == "drag":
            at = self.drag["samples"][-1][1] if self.drag else self.x
            speed = (at - (at if self.held_at is None else self.held_at)) / max(dt, 1e-3)
            self.held_at = at
            self.swing.step(dt, speed)
            self._hang(dt)
        self._watch(dt)

    def _hang(self, dt: float) -> None:
        """抓著後頸：不管從哪裡抓起來，一下子就會掛到手的下面。"""
        d = self.drag
        if d is None or not d["moved"] or self.pet.stage == 0:
            return
        x, y = poses_play.nape(self.look())
        sc, k = self.ctl.scale, min(1.0, dt * 9)
        d["ox"] += ((x - sprites.GW / 2) * self.dir * sc - d["ox"]) * k
        d["oy"] += ((y - sprites.BASELINE_ROW) * sc - d["oy"]) * k
        _t, px, py = d["samples"][-1]
        self.x, self.y = px - d["ox"], py - d["oy"]

    def _thud(self, speed: float) -> None:
        """碰到地面：越快壓得越扁；很快的話腳邊揚起灰塵。"""
        self.spring.kick(-min(.3, .06 + speed / 3600))
        if speed > _DUSTY:
            self.emit("puff", 2 if speed < feel.HARD else 4)

    def _watch(self, dt: float) -> None:
        """眼睛看著游標、食物或球；愛撒嬌和好奇的會轉過來。"""
        self.gaze_t -= dt
        if self.gaze_t > 0 or self.pet.stage == 0:
            return
        self.gaze_t = .2
        at = None if self.ctl.quiet or self.state not in ("idle", "offer", "back", "stroke") else self.ctl.looking_at(self)
        if at is None:
            self.gaze, self.turned = "", 0.0
            return
        half, tall = self.extent()
        self.gaze = feel.look_toward(at[0] - self.x, at[1] - self.y, half, tall, self.dir)
        self.turned = self.turned + .2 if self.gaze == "back" and self.pet.nature in ("cuddly", "curious", "lively") else 0.0
        if self.turned >= 1.0 and self.state == "idle":
            self.turned, self.dir = 0.0, -self.dir
            self.spring.kick(.06)

    # ── 被摸 ──
    def _stroked(self, now: float, x_root: float) -> None:
        """游標在身上動（沒有按著）。"""
        if self.ctl.quiet or self.pet.stage == 0 or self.drag or self.state not in ("idle", "walk", "chase", "goto", "act", "stroke", "flop", "sleep"):
            return
        self.rub_x = x_root
        if not self.rub.move(now, x_root) or self.state == "stroke":
            return
        self.act = None
        self.state, self.rub_t, self.rub_count, self.rub_said = "stroke", 0.0, 0.0, False
        self.spring.kick(-.12)
        self.ctl.wake_fast()

    def _step_stroke(self, dt: float) -> None:
        ctl = self.ctl
        if ctl.quiet or self.rub.still(ctl.mono()):
            long = self.rub_t
            self.rub.stop()
            self.state, self.t = "idle", 1.5
            if long >= RUB_COUNTS:
                self.flash(acts.SHY if self.pet.nature == "shy" else acts.SIT, "happy", 2.4)
                self.emit("heart", 2)
            return
        before = self.rub_t
        self.rub_t += dt
        self.rub_count += dt
        self.frame = int(self.rub_t / .32) % 2
        if int(self.rub_t / .9) != int(before / .9):
            self.emit("z" if self._dozing() else "heart")
            self.spring.kick(-.05)
        if self.rub_count >= RUB_COUNTS:
            self.rub_count = 0.0
            if not self.rub_said:
                self.rub_said = True
                ctl.stroked(self)
            ctl.rubbed(self)

    def _dozing(self) -> bool:
        return self.pet.nature == "sleepy" and self.rub_t >= _NAPS

    def _rub_pose(self) -> tuple[str, str]:
        """被摸的樣子：先趴下來瞇眼睛，熟了、摸久了才翻肚子。"""
        if self._dozing():
            return poses.CURL, "sleep"
        if self.pet.nature == "shy" and self.rub_t < 2:
            return acts.SHY, "happy"
        if self.rub_t >= _ROLL_AT and life.knows(self.ctl.state, "roll") and self.pet.nature != "shy":
            return acts.BELLY, "happy"
        return (acts.SIT if self.pet.nature in ("curious", "lively") else poses.LOAF), "sleep" if self.pet.nature == "sleepy" else "happy"

    def flash(self, pose: str, mood: str, secs: float) -> None:
        """站在原地換一下姿勢和表情。"""
        self.show_pose, self.show_t = pose, secs
        self.mood, self.mood_t = mood, secs

    # ── 樣子 ──
    def _bearing(self, st: str, mood: str, frame: int) -> tuple[str, str, int, str]:
        """現在的姿勢、表情、第幾格、看哪裡（長出腳以後才用）。"""
        gaze = self.gaze
        if st == "act" and self.act is not None:
            step = self.act.steps[self.act_at]
            return step.pose, step.mood, self.frame, step.gaze
        if st == "stroke":
            pose, mood = self._rub_pose()
            return pose, mood, self.frame if pose == acts.BELLY else 0, ""
        if st == "drag":
            limp = life.knows(self.ctl.state, "limp")
            swing = max(0, min(poses_play.SWINGS - 1, round((self.swing.at + 1) * 2)))
            return poses_play.LIMP if limp else poses_play.DANGLE, "sleep" if limp and self.pet.nature == "sleepy" else "happy" if limp else "wow", swing if self.dir > 0 else 4 - swing, ""
        if st == "fall" and (aloft := self._aloft()) is not None:
            return aloft[0], mood if aloft[0] == acts.ROLL else "wow", aloft[1], ""
        if st == "sleep":
            pose = acts.ASLEEP[quirks.of(self.pet, "sleep")]
            return pose, "sleep", int(self.breath / 2) % 2 if pose == poses.CURL else 0, ""
        if st == "slide":
            return acts.ROLL, mood, int(self.x * self.dir / 14) % 4, ""
        if st == "offer":
            pose, mood, frame, at = acts.asking(OFFER_SECS - self.t)
            return pose, mood, frame, gaze if at == "you" else at
        if st == "idle":
            pose = self.show_pose or self.rest
            mood, gaze, tilt = self._idle_face(pose, mood, gaze)
            if life.knows(self.ctl.state, "lean") and self.ctl.reaching(self) and not self.show_pose:
                return pose, "happy", 1 if pose == acts.SIT else frame, ""       # 手快要到了，先把頭靠過去
            if self.ctl.food_near(self):
                return pose, "chomp", frame, gaze
            if pose in (acts.SIT, acts.SHY, acts.BELLY):
                frame = 1 if pose == acts.SIT and tilt else 0
            return pose, mood, int(self.breath / 2) % 2 if pose == poses.CURL else frame, gaze if pose != acts.BELLY else ""
        return {"curl": poses.CURL, "pillow": poses.PILLOW, "back": poses.HOLD}.get(st, ""), mood, frame, gaze if st == "back" else ""

    breath: float
    rest: str

    def _settle(self, look: sprites.Look) -> None:
        """換姿勢的時候身體頓一下，不是整張跳過去。"""
        if look.pose != self._pose:
            self._pose = look.pose
            if self.bubble_text:
                self._draw_bubble(self.bubble_text)         # 站起來就把話往上移，不要蓋住臉
            if not self.spring.moving and look.stage:
                self.spring.kick(-.1)

    def top(self) -> float:
        """現在這個樣子有多高（px），頭上停著東西也算；說的話放在這上面。"""
        look = self.look()
        high = self.extent()[1]
        if look.pose in _TALL:
            size = sprites.body_extent(self.pet.stage, self.pet.variety)[1] / sprites.body_extent(catalog.ADULT, self.pet.variety)[1]
            high = max(high, (sprites.BASELINE_ROW - 4) * size * self.ctl.scale)
        if self.state == "act" and self.act is not None:
            step = self.act.steps[self.act_at]
            ends = [y for x, y in (step.at, step.to or step.at) if step.prop and (x, y) != (0, 0) and 0 < y < 16]
            if ends:
                high = max(high, (sprites.BASELINE_ROW - min(ends) + 5) * self.ctl.scale)
        return high

    def _place_prop(self, look: sprites.Look, left: float, top: float) -> bool:
        """演的時候手上、旁邊、飛過去的小東西。有畫就是 True。"""
        name, at, step = "", (0.0, 0.0), None
        if self.state == "act" and self.act is not None:
            step = self.act.steps[self.act_at]
            name, at = step.prop, step.at
        elif self.state == "offer" and OFFER_SECS - self.t >= acts.WAVER:
            name = acts.OFFERS[self.offered]
        if not name:
            return False
        sc = self.ctl.scale
        self.cv.itemconfigure(self.held_item, image=self.ctl.images.rows(acts.prop_rows(name, self.act_words), sc), state="normal", anchor="s")
        if at == (0, 0):
            x, y = poses.hand(look)
            x, y = x + 3.0, float(y - look.frame)
        else:
            x, y = at
            if step is not None and step.to is not None:
                k = min(1.0, self.act_t / step.secs)
                k = k * k * (3 - 2 * k)
                x, y = x + (step.to[0] - x) * k, y + (step.to[1] - y) * k - math.sin(k * math.pi) * 2
        self.cv.coords(self.held_item, left + (x if self.dir > 0 else sprites.GW - x) * sc, top + y * sc)
        return True

    held_item: int
    offered = "ball"
    rub_x = 0.0                                             # 正在摸哪裡（螢幕座標）


class LifeMixin:
    """混進 `DeskPetController`：什麼時候做小動作、說話、來找你玩。"""

    root: Any
    state: model.PetState
    views: dict[int, Any]
    rng: random.Random
    quiet: bool
    ball: Ball | None
    token: FoodToken | None
    cursor: tuple[int, int] | None
    user_away: bool
    _timers: dict[str, float]
    _now: Callable[[], datetime]
    today: Callable[[], Any]
    mono: Callable[[], float]
    mark: Callable[[], None]
    wake_fast: Callable[[], None]
    _show_events: Callable[[Any], None]
    throw_ball: Callable[..., None]
    blow_bubbles: Callable[..., None]
    toggle_wand: Callable[[], None]
    _traveller: Callable[[], Any]
    _progress: list[Any]
    _sync_views: Callable[[], None]
    save: Callable[[], None]
    put_beside: Callable[[Any], None]

    _here = True                                            # 人在電腦前面
    _calm = 0.0                                             # 今天有多久是「人在、沒看診」
    _moment_at = -1.0                                       # 過了多久演今天的小事；負的是今天沒有
    _moment_day = ""
    _offer_at = 0.0
    _waiting_words: list[Any] = []                          # 看診中發生的事，看完再說
    _won_quiet = 0                                          # 看診中贏了幾局，看完再說
    _egg_at = 0.0                                           # 什麼時候問要不要換新的蛋出來；0 是不問

    # ── 節奏 ──
    def _life_start(self, mono: float) -> None:
        self._calm, self._moment_day, self._offer_at, self._waiting_words = 0.0, "", 0.0, []
        self._joke_slot, self._joke_wait, self._joke_mono = "", 0.0, mono
        self._joke_riddle = False                              # 這一次問的是要不要猜謎
        self._won_quiet, self._egg_at = 0, mono + self.rng.uniform(*EGG_AFTER)
        self._timers["chat"] = mono + self.rng.uniform(*FIRST_CHAT)
        self._timers["gesture"] = mono + self.rng.uniform(20, 60)

    def _life_tick(self, mono: float, dt: float, idle: float | None) -> None:
        self._here = idle is None or idle < HERE
        self._joke_tick(mono)
        if self.quiet or self.state.hidden:
            self._offer_at = 0.0
            return
        if self._here:
            self._calm += dt
        if mono >= self._timers.get("gesture", 0.0):
            pace = 1.0
            v = self._free(mono)
            if v is not None:
                self._gesture(v)
                pace = {"lively": .6, "sleepy": 1.5}.get(v.pet.nature, 1.0)
            self._timers["gesture"] = mono + self.rng.uniform(*(ALONE_SECS if self.user_away else GESTURE_SECS)) * pace
        if self._here and mono >= self._timers.get("chat", 0.0):
            self._timers["chat"] = mono + self.rng.uniform(*CHAT_SECS)
            self._chat()
        if self._moment_day != self.today().isoformat():
            self._plan_moment()
        if self._here and 0 <= self._moment_at <= self._calm:
            self._moment(mono)
        if self._here and not self._offer_at and self._calm >= OFFER_CALM and self._slot() != self.state.life["play"]["offered"]:
            self._offer_soon()                              # 沒看診的時候，一個時段最多來一次
        if self._offer_at and mono >= self._offer_at:
            self._offer(mono)
        if self._here and self._egg_at and mono >= self._egg_at:
            self._egg_ask()

    def _free(self, _mono: float) -> Any:
        """現在閒著、可以演的一隻。"""
        rows = [v for v in self.views.values() if v.pet.stage and v.state == "idle" and v.sink == 0 and not v.bubbles and v.bubble_t <= 0 and v.show_t <= 0]
        return self.rng.choice(rows) if rows and self.token is None and self.ball is None else None

    def _gesture(self, v: Any) -> None:
        luck = self.rng.random()
        if luck < quirks.FEAR_ODDS:                         # 遇到牠怕的東西
            line = quirks.find(v.pet, "fear", self.today()) if self._here else ""
            v.play(acts.startled(quirks.of(v.pet, "fear"), line or "…！"))
            self.mark()
            return
        habit = acts.GESTURE[quirks.of(v.pet, "habit")]
        act = habit if luck < quirks.FEAR_ODDS + quirks.HABIT_ODDS and v.last_act != habit.id else acts.gesture(v.pet.nature, v.last_act, self.rng)
        v.play(act)
        if act is habit and self._here:
            self.discover(v, "habit")
        if act.id == "yawn":                                # 呵欠會傳染
            for n, o in enumerate(o for o in self.views.values() if o is not v and o.pet.stage and o.state == "idle"):
                self.root.after(1500 + 900 * n, lambda o=o: o.play(act) if o.state == "idle" and not self.quiet and self.views.get(o.pet.id) is o else None)

    def discover(self, v: Any, kind: str) -> None:
        """看到牠的一個小秘密；第一次才說。"""
        if v.pet.stage and (line := quirks.find(v.pet, kind, self.today())):
            v.say(line, 3.0)
            self.mark()

    def _plan_moment(self) -> None:
        """今天有沒有小事、什麼時候：同一台電腦同一天固定，重開不會多一件。"""
        day = self.today().isoformat()
        rng = random.Random(f"{day}|{self.state.fortune_salt}|moment")
        self._moment_day, self._calm = day, 0.0
        done = day in self.state.life["moments"].values()
        self._moment_at = rng.uniform(60, 600) if not done and rng.random() < acts.CHANCE else -1.0

    def _moment(self, mono: float) -> None:
        v = self._free(mono)
        if v is None:
            return
        others = [o.pet for o in self.views.values() if o is not v]
        found = acts.moment(acts.Scene(self.state, v.pet, self._now(), sum(p.stage > 0 for p in others), sum(p.stage == 0 for p in others)), self.rng)
        self._moment_at = -1.0
        if found is None:
            return
        act, words = found
        self.state.life["moments"][act.id] = self.today().isoformat()
        self.mark()
        v.play(act, words)

    # ── 說話 ──
    def _chat(self) -> None:
        if self.quiet or not self._here:                    # 看診中不閒聊；沒有人在也不自言自語
            return
        rows = [v for v in self.views.values() if v.pet.stage > 0 and v.state in ("idle", "walk") and v.sink == 0 and not v.bubbles and v.bubble_t <= 0]
        if rows:
            v, today = self.rng.choice(rows), self.today()
            teller = next((v for v in rows if v.pet is tales.teller(self.state)), None)
            if teller is not None and tales.due(self.state, today) and self.rng.random() < .6:
                teller.say(tales.tell(self.state, teller.pet, today), 6.0)      # 連載的下一段，留久一點
            else:
                v.say(life.chat_line(self.state, v.pet, self._now(), self.rng), 3.4)
            self.mark()

    def _hold_words(self, events: list[Any]) -> list[Any]:
        """看診中發生的事先記著，看完一起說（最多兩件）。"""
        if self.quiet:
            self._waiting_words = [*self._waiting_words, *(e for e in events if e.kind != "hungry")]
            return []
        out, self._waiting_words = [*self._waiting_words[-2:], *events], []
        return out

    def touch(self, v: Any, kind: str, secs: float = 1.8, chance: float = 1.0) -> None:
        """你碰牠的時候說一句；沒有每次都說。"""
        if v.pet.stage and self.rng.random() < chance:
            v.say(life.touch_line(self.state, v.pet, kind, self.rng), secs)

    def _learned(self, v: Any) -> None:
        skill = life.learn(self.state)
        if skill is not None:
            v.say(skill.line, 3.0)
            v.emit("spark", 4)
            self.mark()

    # ── 眼睛 ──
    def looking_at(self, v: Any) -> tuple[float, float] | None:
        if self.token is not None:
            return self.token.x, self.token.y
        if self.ball is not None and self.ball.held_by is not v:
            return self.ball.x, self.ball.y
        cur = self.cursor
        return cur if cur is not None and self.state.tease and self._near(v, cur, 230) else None

    def reaching(self, v: Any) -> bool:
        """游標正慢慢靠近牠的頭。"""
        cur = self.cursor
        if cur is None or self.quiet or not self._near(v, cur, 75):
            return False
        return (cur[0] - v.x) * v.dir > 0 and not self.cursor_still_for(2.5)

    def food_near(self, v: Any) -> bool:
        """食物快拿到嘴邊了（學會以後）。"""
        tok = self.token
        return tok is not None and tok.drag is not None and life.knows(self.state, "beg") and self.view_near(tok.x, tok.y) is v

    _near: Callable[[Any, tuple[int, int], float], bool]
    cursor_still_for: Callable[[float], bool]
    view_near: Callable[[float, float], Any]

    # ── 被摸、被抱 ──
    def stroked(self, v: Any) -> None:
        """好好摸了一次。"""
        life.add(self.state, "strokes", self.today())
        self.touch(v, "stroke", 2.4)
        self._learned(v)

    def rubbed(self, v: Any) -> None:
        trips.rubbed(self.state, v.zone_at(v.rub_x - v.x + v.w / 2) == "head")
        self._show_events(model.record_pat(self.state, v.pet, self.today()))
        self.mark()

    def lifted(self, v: Any) -> None:
        """剛被拎起來。今天摔過的會先提醒你。"""
        first = life.when(self.state, "hard") == self.today().isoformat() and not v.reminded
        life.add(self.state, "lifts", self.today())
        self.mark()
        v.spring.kick(.2)
        if first:
            v.reminded = True
            v.say("這次放輕一點喔", 1.8)
        elif v.fed_at and self.mono() - v.fed_at < 600:
            v.fed_at = 0.0
            v.say("剛吃飽，慢一點", 1.8)
        else:
            self.touch(v, "limp" if life.knows(self.state, "limp") else "lift", 1.6, .5)

    def put_down(self, v: Any, speed: float) -> None:
        """你放手，落地停下來了。"""
        today = self.today()
        if speed >= feel.HARD and not v.flung:
            life.add(self.state, "hard", today)
            v.mood, v.mood_t = "wow", 1.2
        elif speed < feel.SOFT and not v.flung:
            life.add(self.state, "soft", today)
            self.touch(v, "land", 1.6, .4)
        if v.surface is None:
            left, _top, right, _bottom = self._wa
            life.put_down(self.state, v.pet.id, (v.x - left) / max(1, right - left))
        self.mark()
        self._learned(v)
        if not v.flung:
            self.put_beside(v)

    _wa: tuple[int, int, int, int]

    def homeward(self, v: Any) -> int:
        """散步時往自己的位子走：-1、1，已經在附近或還沒學會是 0。"""
        at = life.spot(self.state, v.pet.id) if life.knows(self.state, "home") else None
        if at is None or v.surface is not None:
            return 0
        gap = self._wa[0] + at * (self._wa[2] - self._wa[0]) - v.x
        return 0 if abs(gap) < 160 else 1 if gap > 0 else -1

    def _fetch(self) -> None:
        """接到以後丟回來給你（學會以後）；你沒撿起來就不再追，不會一直丟。"""
        b = self.ball
        if self.quiet or b is None or b.held_by is None or b.returned or b.hold_t < 1.3 or b.air_catch or not life.knows(self.state, "fetch"):
            return
        v, b.held_by, b.returned = b.held_by, None, True
        at = self.cursor[0] if self.cursor is not None else (self._wa[0] + self._wa[2]) / 2
        v.dir = 1 if at > v.x else -1
        b.vx, b.vy = v.dir * min(520.0, 160 + abs(at - v.x) * .6), -430.0
        v.spring.kick(.15)
        self.touch(v, "fetch", 1.6, .7)
        self.wake_fast()

    # ── 每個診次一個笑話 ──
    def _joke_tick(self, mono: float) -> None:
        """看診中也會問，只問一次；不講話的規則不變，按了「聽」才講。"""
        gone, self._joke_mono = min(5.0, max(0.0, mono - self._joke_mono)), mono
        joke, now = self.state.life["joke"], self._now()
        slot = jokes.key(now.date(), clock_slot(now))
        if slot != self._joke_slot:
            self._joke_slot, self._joke_wait = slot, self.rng.uniform(*JOKE_SECS)
            self._joke_sign_off()
        if not joke["on"] or joke["asked"] == slot or self.state.hidden or not self._here:
            return
        if not offwork.running_slots(self._progress) and not (now.weekday() < 5 and model.WORK_FROM <= now.time() < model.WORK_TO):
            return
        self._joke_wait -= gone
        v = self._joker() if self._joke_wait <= 0 else None
        if v is None:
            return
        joke["asked"] = slot
        self.mark()
        self._joke_riddle = self.rng.random() < RIDDLE_ODDS
        book: Any = riddles if self._joke_riddle else jokes
        v.riddle = None
        self._joke_ask(v, self.rng.choice(book.NOTES if self._note_from(v) else book.ASK), JOKE_ASK, ("猜猜看" if self._joke_riddle else "聽", "yes"), ("不用", "no"))

    def _joke_ask(self, v: Any, text: str, secs: float, *choices: tuple[str, str]) -> None:
        """問一句，下面放兩個按鈕。"""
        v.bubbles.clear()
        v.bubble_t, v.telling = 0.0, False
        v._draw_bubble(None)
        v.asked, v.choices = text, choices
        if v.state == "walk":
            v.state = "idle"
        v.t = max(v.t, secs)                                # 站著等你按，不要走開
        v.say(text, secs)
        self.wake_fast()

    def _joker(self) -> Any:
        """誰來講：沒有出門的那一隻先；旁邊立著「看答案」的不問，不要把那一題蓋掉。"""
        rows = [v for v in self.views.values() if v.pet.stage and v.state in ("idle", "walk", "curl") and v.sink == 0 and v.drag is None and not v.bubbles and v.bubble_t <= 0 and not v._joke_items]
        return min(rows, key=lambda v: (self._note_from(v), bool(v._sign)), default=None)

    def _note_from(self, v: Any) -> bool:
        """牠溜出去旅行了，床上只有枕頭：笑話寫在紙條上。"""
        return bool(self.state.trips["away"]) and v is self._traveller()

    def _joke_sign_off(self, v: Any = None) -> None:
        """收掉牌子；`v` 是正要說話的那一隻：別隻還沒看答案的那一題留著。"""
        for w in self.views.values():
            if w._joke_items and (v is None or w is v or w.riddle is None):
                w.joke_sign("")
                w.riddle = None

    def joke_answer(self, v: Any, what: str) -> None:
        """按了泡泡下面的按鈕（`PetView.choices`）或床邊的牌子。"""
        if what.startswith("egg:"):
            self._egg_answer(v, int(what[4:]))
            return
        r = v.riddle
        if what in ("ask", "hint", "answer") or what == "sign" and r is not None:
            if r is not None:
                self._riddle_step(v, r, what)
            return
        if what != "no":
            (self.ask_riddle if self._joke_riddle else self.tell_joke)(v)
            return
        self._joke_sign_off(v)
        if v.answers:
            v.bubble_t = 0.0
            v._draw_bubble(None)

    def joke_missed(self, v: Any) -> None:
        """那時候在忙：看診中留一個小牌子，想聽再點，看完或換節就收掉。題目沒看答案也一樣，不會自己說破。"""
        if v.asked == EGG_WORDS:
            self._egg_wait(EGG_MISSED)
            return
        if v.riddle is not None:
            if self.quiet:
                v.joke_sign(RIDDLE_LEFT)
            else:
                self._riddle_step(v, v.riddle, "answer")
            return
        joke = self.state.life["joke"]
        if self.quiet and joke["on"] and joke["asked"] == self._joke_slot:
            v.joke_sign(RIDDLE_SIGN if self._joke_riddle else JOKE_SIGN)

    def joke_clicked(self, v: Any, hit: str, riddle: riddles.Riddle | None = None) -> bool:
        """滑鼠點在牠的視窗上：按到按鈕或床邊的牌子就照做；笑話講到一半，點牠是下一句。其他的不算在笑話上。"""
        if hit:
            if hit == "sign" and riddle is not None:
                v.riddle = riddle                           # 按著牌子的時候剛好收工、換節，牌子收掉了：還是那一題
            self.joke_answer(v, hit)
            return True
        if v.telling and v.bubbles:
            v.bubble_t = 0.0
            self.wake_fast()
            return True
        return False

    def tell_joke(self, v: Any) -> None:
        self._joke_sign_off(v)
        self._tell(v, jokes.pick(self.state, self.rng), jokes.AFTER)

    def ask_riddle(self, v: Any) -> None:
        self._joke_sign_off(v)
        v.riddle = riddles.pick(self.state, self.rng)
        self._riddle_step(v, v.riddle, "ask")
        self.mark()

    def _riddle_step(self, v: Any, r: riddles.Riddle, what: str) -> None:
        """題目 → 提示 → 答案；點「看答案」的牌子先把題目再給你看一次。"""
        self._joke_sign_off(v)
        v.riddle = None if what == "answer" else r
        if what == "answer":
            self._tell(v, r.answer, riddles.AFTER)
        elif what == "hint":
            self._joke_ask(v, r.hint, RIDDLE_SECS, ("看題目", "ask"), ("看答案", "answer"))
        else:
            self._joke_ask(v, r.ask, RIDDLE_SECS, ("提示", "hint"), ("看答案", "answer"))

    def _tell(self, v: Any, rows: tuple[str, ...], after: tuple[str, ...]) -> None:
        v.bubbles.clear()
        v.bubble_t, v.telling = 0.0, True
        v._draw_bubble(None)
        for n, line in enumerate(rows):
            v.bubbles.append((line, jokes.secs(line, n == len(rows) - 1)))      # 不用 say：它最多排四句，笑點會不見
        if not self._note_from(v) and self.rng.random() < .4:
            v.say(self.rng.choice(after), 2.4)
        self.mark()
        self.wake_fast()

    def set_jokes(self, on: bool) -> None:
        self.state.life["joke"]["on"] = bool(on)
        if not on:
            self._joke_sign_off()
            for v in self.views.values():
                if v.answers and v.asked != EGG_WORDS:
                    self.joke_answer(v, "no")
        self.mark()

    # ── 新的蛋：換誰回去休息 ──
    def egg_ready(self) -> bool:
        """畫面滿了、家族裡有還沒孵的蛋：可以換一隻長大的回去。"""
        return len(self.state.pets) >= catalog.MAX_ON_SCREEN and model.waiting_egg(self.state) is not None

    def _egg_ask(self) -> None:
        """看完診問一次；沒空就等一下再問，不放在心上的一陣子不再提。"""
        if not self.egg_ready() or self.state.life["egg"] > self.today().isoformat():
            self._egg_at = 0.0
            return
        grown = [p for p in self.state.pets if p.stage == catalog.ADULT]
        if not grown or any(w.answers for w in self.views.values()):
            return
        v = self._free(self.mono())
        if v is None:
            return
        self._egg_at = 0.0
        self._joke_ask(v, EGG_WORDS, EGG_ASK, *((p.name if len(p.name) <= 5 else f"{p.name[:4]}…", f"egg:{p.id}") for p in grown), ("先放著", "egg:0"))

    def _egg_wait(self, days: int) -> None:
        self.state.life["egg"] = (self.today() + timedelta(days=days)).isoformat()
        self.mark()

    def _egg_answer(self, v: Any, pet_id: int) -> None:
        v.bubble_t = 0.0
        v._draw_bubble(None)
        if pet_id:
            self.swap_egg(pet_id)
        else:
            self._egg_wait(EGG_LATER)
            v.say("好，牠在毛囊裡等，圖鑑裡找得到", 3.0)

    def swap_egg(self, pet_id: int) -> None:
        """那一隻回毛囊休息，蛋放在牠原本站的地方。"""
        old, at = self.state.pet(pet_id), self.views.get(pet_id)
        x = at.x if at is not None else None
        egg = model.swap_egg(self.state, pet_id)
        if egg is None or old is None:
            return
        for w in self.views.values():                       # 從選單換的：還掛著的那一句收掉
            if w.answers and w.asked == EGG_WORDS:
                w.bubble_t = 0.0
                w._draw_bubble(None)
        self._egg_wait(EGG_NEXT)
        self._sync_views()
        new = self.views.get(egg.id)
        if new is not None:
            if x is not None:
                new.x = x
            new.wob = .8
            new.emit("spark", 3)
            new.say(f"{old.name}去睡了，換我請多指教", 3.0)
        self.mark()
        self.save()
        self.wake_fast()

    # ── 挑玩具來找你 ──
    def _offer_soon(self) -> None:
        play = self.state.life["play"]
        if play["offer"] and life.knows(self.state, "bring") and play["offered"] != self._slot():
            self._offer_at = self.mono() + OFFER_AFTER

    def _slot(self) -> str:
        now = self._now()
        return jokes.key(now.date(), clock_slot(now))

    def set_offers(self, on: bool) -> None:
        self.state.life["play"]["offer"] = bool(on)
        if not on:
            self._offer_at = 0.0
            for v in self.views.values():
                if v.state == "offer":
                    v.state, v.t = "idle", 1.0
        self.mark()

    def _offer(self, mono: float) -> None:
        self._offer_at = 0.0
        v = next((v for v in self.views.values() if v.pet.stage and v.state == "idle" and v.sink == 0), None)
        if v is None or not self._here or self.token is not None or self.ball is not None or trips.waiting(self.state):
            return
        self.state.life["play"]["offered"] = self._slot()
        self.mark()
        v.offered = acts.offer(self.state, v.pet.nature, self.rng, quirks.of(v.pet, "toy"))
        v.state, v.t = "offer", OFFER_SECS

    def _take_offer(self, v: Any) -> bool:
        """點了拿著玩具的牠：直接開始玩。"""
        if v.state != "offer":
            return False
        v.state, v.t = "idle", 1.0
        {"ball": self.throw_ball, "frisbee": lambda v: self.throw_ball(v, "frisbee"), "bubble": self.blow_bubbles, "wand": lambda _v: self.toggle_wand()}[v.offered](v)
        return True

    # ── 右鍵選單 ──
    def _life_menu(self, menu: Any) -> None:
        import tkinter as tk
        known = [s for s in life.SKILLS if life.knows(self.state, s.id)]
        sub = tk.Menu(menu, tearoff=0)
        for skill in known:
            sub.add_command(label=skill.name, state="disabled")
        if len(known) < len(life.SKILLS):
            sub.add_command(label="還在學別的…" if known else "多摸摸牠、抱抱牠、陪牠玩，牠會慢慢學會一些事", state="disabled")
        menu.add_cascade(label=f"牠學會的事（{len(known)}/{len(life.SKILLS)}）", menu=sub)
