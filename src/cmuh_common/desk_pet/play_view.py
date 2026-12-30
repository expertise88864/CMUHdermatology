"""把 `play_games` 的遊戲接到小蟎的視窗和控制器（使用者 2026-12-28）。

`PlayView` 混進一隻寵物的視窗，`PlayMixin` 混進控制器。同時只有一種遊戲；看診中不玩，開診就安靜地收起來。
"""
from __future__ import annotations

import logging
import random
from collections.abc import Callable
from typing import Any

from . import acts, life, model, play_digging, play_fishing, play_games, play_rules, play_tricks, poses, quirks, sprites, tricks
from .overlay import GUARD

KINDS: dict[str, Callable[[Any, Any], play_games.Game]] = {
    g.id: g for g in (play_games.Hands, play_games.Cups, play_games.TugOfWar, play_games.Stack, play_tricks.Teach, play_tricks.Show, play_fishing.Fishing, play_digging.Digging, play_games.Snap)}


class PlayView:
    """玩遊戲時牠的姿勢由遊戲決定（`state` 是 "play"）。"""

    ctl: Any
    state: str
    dir: int
    cv: Any
    held_item: int

    shown: tuple[str, str, int, str] = ("", "normal", 0, "")            # 姿勢、表情、第幾格、看哪裡
    lift = 0.0                                              # 離地幾格
    holding: tuple[tuple[str, ...], tuple[float, float] | None] | None = None        # 手上的東西；沒寫位置就拿在手上
    stepping = False                                        # 正在走

    def _bearing(self, st: str, mood: str, frame: int) -> tuple[str, str, int, str]:
        return self.shown if st == "play" else super()._bearing(st, mood, frame)      # type: ignore[misc]

    def _hop(self) -> float:
        return self.lift if self.state == "play" else super()._hop()                  # type: ignore[misc]

    def _hurry(self) -> bool:
        return self.state == "play" and self.lift > 0 or super()._hurry()             # type: ignore[misc]

    def _place_prop(self, look: sprites.Look, left: float, top: float) -> bool:
        if self.state != "play" or self.holding is None:
            return super()._place_prop(look, left, top)                               # type: ignore[misc]
        (rows, at), sc = self.holding, self.ctl.scale
        if at is None:
            hx, hy = poses.hand(look)
            at = hx + 3.0, float(hy - look.frame)
        x, y = at
        self.cv.itemconfigure(self.held_item, image=self.ctl.images.rows(rows, sc), state="normal", anchor="s")
        self.cv.coords(self.held_item, left + (x if self.dir > 0 else sprites.GW - x) * sc, top + (y - self.lift) * sc)
        return True


class PlayMixin:
    """混進 `DeskPetController`：開始、每一格、收起來。"""

    state: model.PetState
    views: dict[int, Any]
    rng: random.Random
    quiet: bool
    ball: Any
    bubbles: list[Any]
    wand: Any
    hide: Any
    token: Any
    today: Callable[[], Any]
    mark: Callable[[], None]
    wake_fast: Callable[[], None]
    remove_ball: Callable[[], None]
    clear_toys: Callable[[], None]
    close_fortune: Callable[[], None]
    _show_events: Callable[[Any], None]
    discover: Callable[[Any, str], None]
    _learned: Callable[[Any], None]
    _joke_sign_off: Callable[..., None]

    game: play_games.Game | None = None

    def start_game(self, v: Any, kind: str) -> bool:
        """從選單或牠拿來的東西開始玩。蛋、看診中、收回毛囊、正在餵食時不開始。"""
        if kind == "show" and len(tricks.known(v.pet)) < tricks.ENOUGH:
            return False
        if self.state.hidden or self.quiet or v.pet.stage == 0 or self.token is not None or v.state in ("eat", "evolve", "drag", "fall"):
            return False
        self.end_game()
        self.close_fortune()                                # 籤會蓋住牠
        self.remove_ball()
        self.clear_toys()
        if v.peek is not None:
            v.x, v.peek = v.peek["x0"], None
        v.act, v.goal, v.napping, v.show_pose = None, None, False, ""
        v.bubbles.clear()
        v.riddle, v.telling, v.bubble_t = None, False, 0.0
        v._draw_bubble(None)
        v.joke_sign("")
        with GUARD.admit() as ok:                           # 熱鍵進行中不冒出新視窗
            if not ok:
                return False
            try:
                KINDS[kind](self, v)              # 一開始就放進 `self.game`，做到一半壞掉也收得掉
            except Exception:  # noqa: BLE001 — 開不起來不能拖累寵物
                logging.warning("[桌面寵物] 遊戲開不起來（%s）", kind, exc_info=True)
                self.end_game()
                v.state = "idle"
                return False
        life.played(self.state, kind, self.today())
        self._loved(v, kind)
        self.mark()
        self.wake_fast()
        return True

    def _loved(self, v: Any, toy: str) -> None:
        """玩到牠最愛的那一種。"""
        if quirks.of(v.pet, "toy") == toy:
            self.discover(v, "toy")

    def end_game(self) -> None:
        game, self.game = self.game, None
        if game is not None:
            game.close()

    def _step_game(self, dt: float) -> None:
        """牠被抱走、開始吃東西、換了別的玩具，或開診了：遊戲就收起來，不算輸。"""
        game = self.game
        if game is None:
            return
        v = game.v
        if (self.quiet or self.state.hidden or any(self.views.get(o.pet.id) is not o or o.state != "play" for o in game.cast) or abs(v.y - game.y) > 2
                or self.ball is not None or self.bubbles or self.wand is not None or self.hide is not None or self.token is not None):
            self.end_game()
            return
        try:
            going = game.step(dt)
        except Exception:
            self.end_game()                                 # 出錯就收掉這一個遊戲，寵物照常
            raise
        if not going:
            self.end_game()

    @property
    def game_moving(self) -> bool:
        return self.game is not None and self.game.lively

    def play_press(self, v: Any) -> bool:
        """點到正在玩的牠：遊戲用掉這一下就是 True。"""
        return self.game is not None and self.game.v is v and v.state == "play" and self.game.press()

    def game_played(self, v: Any) -> None:
        self._show_events(model.record_play(self.state, v.pet, self.today()))
        self._learned(v)
        self.mark()

    def _take_offer(self, v: Any) -> bool:
        if v.state == "offer" and v.offered in KINDS:
            v.state, v.t = "idle", 1.0
            return self.start_game(v, v.offered) or True
        return bool(super()._take_offer(v))                 # type: ignore[misc]

    def _gesture(self, v: Any) -> None:
        """學會的那幾招，偶爾自己做一次。"""
        known = tricks.known(v.pet)
        if known and self.rng.random() < .12:
            v.play(SHOWN[self.rng.choice(known)])
            return
        super()._gesture(v)                                 # type: ignore[misc]

    def _game_menu(self, menu: Any, v: Any) -> None:
        """接在「陪牠玩」裡面。"""
        menu.add_separator()
        ready = "normal" if v.pet.stage and not self.quiet and self.token is None else "disabled"
        for kind in play_rules.GAMES:
            can = ready if kind != "show" or len(tricks.known(v.pet)) >= tricks.ENOUGH else "disabled"
            menu.add_command(label=play_rules.menu_name(self.state.life["play"], kind, v.pet), command=lambda kind=kind: self.start_game(v, kind), state=can)
        if self.game is not None:
            menu.add_command(label="不玩了，收起來", command=self.end_game)


_Step, _HAPPY = acts.Step, "happy"
SHOWN = {
    "stand": acts.Act("t_stand", (_Step(.4, acts.SIT, kick=-.15), _Step(1.6, acts.STAND, _HAPPY, kick=.15), _Step(.6, acts.SIT, _HAPPY))),
    "jump": acts.Act("t_jump", (_Step(.4, acts.SIT, kick=-.2), _Step(.9, "", _HAPPY, hop=2), _Step(.6, acts.SIT, _HAPPY, kick=-.12))),
    "down": acts.Act("t_down", (_Step(.4, acts.SIT), _Step(1.8, acts.LOAF, _HAPPY, kick=-.12), _Step(.5, acts.SIT, _HAPPY))),
    "spin": acts.Act("t_spin", (*(_Step(.2, acts.STAND, _HAPPY, turn=True) for _ in range(4)), _Step(.9, acts.SIT, _HAPPY, kick=-.12))),
    "wave": acts.Act("t_wave", (_Step(1.5, acts.STAND, _HAPPY, beat=.22), _Step(.6, acts.SIT, _HAPPY))),
    "up": acts.Act("t_up", (_Step(1.4, play_games.UP, _HAPPY, beat=.25, kick=.15), _Step(.6, acts.SIT, _HAPPY))),
    "roll": acts.Act("t_roll", (_Step(.96, acts.ROLL, beat=.12), _Step(.8, acts.SIT, _HAPPY, kick=-.16))),
    "nod": acts.Act("t_nod", (*(s for _ in range(2) for s in (_Step(.3, acts.SIT, "sleep", kick=-.2), _Step(.3, acts.SIT, _HAPPY, kick=.1))), _Step(.5, acts.SIT, _HAPPY))),
    "belly": acts.Act("t_belly", (_Step(.3, acts.LOAF, _HAPPY), _Step(1.8, acts.BELLY, _HAPPY, beat=.4), _Step(.5, acts.LOAF, _HAPPY, kick=.1))),
    "curl": acts.Act("t_curl", (_Step(2.2, acts.CURL, "sleep"), _Step(.5, acts.CURL, "wow"), _Step(.6, acts.SIT, _HAPPY, kick=.15))),
    "walk": acts.Act("t_walk", (_Step(1.6, acts.STAND, _HAPPY, beat=.16), _Step(.6, acts.SIT, _HAPPY, kick=-.12))),
    "shy": acts.Act("t_shy", (_Step(1.2, acts.SHY, _HAPPY), _Step(.7, acts.SHY, "wow", frame=1), _Step(.5, acts.SIT, _HAPPY))),
}
