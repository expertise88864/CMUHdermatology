# -*- coding: utf-8 -*-
"""小蟎互動加強(使用者 2026-12-04 選 1 2 4 5 6 7 8)回歸測試:
點心、歡迎回來/打瞌睡、摸不同部位、丟球、小遊戲連動、螢幕邊緣探頭、門診心情。"""
import os
import random
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import fun_events  # noqa: E402
from cmuh_common.desk_pet import catalog, model  # noqa: E402
from cmuh_common.floating_clinic import RoomStatus  # noqa: E402

D = date(2027, 3, 10)                     # 平日、不是節日


def _at(h, m=0):
    return datetime(D.year, D.month, D.day, h, m)


def _rs(slot="早上", **kw):
    base = dict(room="101", slot=slot, doctor="王醫師", fetched=True, light="5")
    base.update(kw)
    return RoomStatus(**base)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _ctl(tk_root, tmp_path, statuses=(), now=None, idle=0.0, stage=4, monkeypatch=None):
    from cmuh_common.desk_pet import window as W
    if monkeypatch is not None:
        orig_say = W.PetView.say

        def _say(self, text, secs=2.4):
            self.__dict__.setdefault("said_log", []).append(text)
            orig_say(self, text, secs)
        monkeypatch.setattr(W.PetView, "say", _say)
        monkeypatch.setattr(W, "free_edges", lambda wa: (False, False))
        monkeypatch.setattr(W, "window_top_below", lambda *a, **k: None)
    clock = _Clock(now or _at(9))
    box = {"idle": idle, "statuses": list(statuses)}
    ctl = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"),
                              status_provider=lambda: list(box["statuses"]), now=clock, rng=random.Random(5))
    ctl.idle_seconds = lambda: box["idle"]
    ctl.state.pets[0].stage = stage
    ctl.set_enabled(True)
    return ctl, clock, box


def _said(v):
    """說過的每一句(含已經顯示、或泡泡排滿沒排進去的)。"""
    return list(v.__dict__.get("said_log", []))


def _one(ctl):
    return next(iter(ctl.views.values()))


# ── 1. 點心 ───────────────────────────────────────────────────────────

def _state():
    return model.new_state(D, random.Random(1))


def test_snack_only_without_clinic_once_per_slot_and_no_growth():
    st = _state()
    st.pets[0].stage = 2
    ok, label = model.snack_status(st, _at(9))
    assert ok and "點心" in label and "不會長大" in label
    growth, bond = st.pets[0].growth, st.pets[0].bond
    given, ev = model.give_snack(st, _at(9))
    assert given and st.pets[0].growth == growth and st.pets[0].bond == bond + 1
    assert st.stats["snacks_total"] == 1 and not st.pets[0].hungry
    ok, label = model.snack_status(st, _at(10))
    assert not ok and "吃過了" in label
    assert model.give_snack(st, _at(10))[0] is False
    assert model.snack_status(st, _at(14))[0]                 # 下一節又有一份
    model.tick_meals(st, _at(14), {2})                        # 午診真的有開 → 吃正餐,不顯示點心
    assert model.snack_status(st, _at(14)) == (False, "")
    assert model.feed_status(st, _at(14))[0]
    again = model.state_from_dict(st.to_dict(), D, random.Random(2))
    assert again.meals["snack"] == [1] and again.stats["snacks_total"] == 1


def test_snack_is_not_a_meal_or_dex_food():
    st = _state()
    model.tick_meals(st, _at(9), {1})
    food, _ev = model.feed(st, _at(9), random.Random(0), food=catalog.SNACK.id)
    assert food != catalog.SNACK.id                            # 正餐不會被當成點心
    assert catalog.SNACK not in catalog.FOODS
    d = st.to_dict()
    d["unlocked"]["foods"].append(catalog.SNACK.id)
    assert catalog.SNACK.id not in model.state_from_dict(d, D, random.Random(0)).unlocked["foods"]


def test_snack_menu_and_token_flow(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        bond = v.pet.bond
        ctl.offer_snack(v)
        assert ctl.token is not None and ctl.token.kind == catalog.SNACK.id
        ctl.feed_from_token(v)
        assert ctl.token is None and v.pet.bond == bond + 1 and v.pet.growth == 0
        assert v.food is not None and v.food["kind"] == catalog.SNACK.id
        ctl.offer_snack(v)                                    # 這一節吃過了
        assert ctl.token is None
    finally:
        ctl.shutdown()


# ── 2. 打瞌睡 / 歡迎回來 ──────────────────────────────────────────────

def test_nap_when_away_and_welcome_back(tk_root, tmp_path, monkeypatch):
    ctl, _clock, box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        v.state = "idle"
        box["idle"] = 31 * 60.0
        ctl._tick()
        assert v.state == "sleep" and v.napping
        v.said_log = []
        box["idle"] = 0.3                                     # 回來了
        ctl._tick()
        assert v.state != "sleep" and not v.napping
        said = _said(v)
        assert "（伸懶腰）" in said and any("歡迎回來" in t and "31 分鐘" in t for t in said)
    finally:
        ctl.shutdown()


def test_short_break_no_welcome_and_manual_sleep_kept(tk_root, tmp_path, monkeypatch):
    ctl, _clock, box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        ctl.toggle_sleep(v)                                   # 使用者自己叫牠睡
        v.said_log = []
        box["idle"] = 5 * 60.0
        ctl._tick()
        box["idle"] = 0.0
        ctl._tick()
        assert v.state == "sleep"                             # 不是打瞌睡的,不會被叫醒
        assert not any("歡迎回來" in t for t in _said(v))      # 只離開 5 分鐘
    finally:
        ctl.shutdown()


# ── 4. 摸不同部位 / 戳太多 ────────────────────────────────────────────

def test_pat_head_vs_body_and_grumpy(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        v.state, v.dir = "idle", 1
        hw, _h = v.extent()
        assert v.zone_at(v.w / 2 + hw * .6) == "head" and v.zone_at(v.w / 2 - hw * .6) == "body"
        v.dir = -1
        assert v.zone_at(v.w / 2 - hw * .6) == "head"
        ctl.pat(v, zone="head")
        assert v.state == "idle" and v.mood == "happy"         # 摸頭:不跳,瞇眼享受
        ctl.pat(v, zone="body")
        assert v.state == "fall"                              # 摸身體:怕癢跳一下
        v.state = "idle"
        for _ in range(3):
            ctl.pat(v, zone="head")
        assert "不要一直戳啦！" in _said(v) and v.state == "fall"
        bond = v.pet.bond
        ctl.pat(v, zone="head")
        assert v.pet.bond == bond and "哼！" in _said(v)        # 鬧脾氣中:不加親密度
    finally:
        ctl.shutdown()


# ── 5. 丟球 ───────────────────────────────────────────────────────────

def test_throw_ball_pet_chases_catches_and_cleans_up(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        v.x, v.y, v.state, v.surface = (ctl._wa[0] + ctl._wa[2]) / 2, ctl.floor_y(), "idle", None
        ctl.throw_ball(v)
        b = ctl.ball
        assert b is not None and b.hwnd in ctl.own_hwnds()
        for _ in range(30 * 30):
            b.step(1 / 30)
            ctl._chase_ball()
            v.step(1 / 30, 0.0)
            if b.held_by is not None:
                break
        assert b.held_by is v and ctl.state.stats["plays_total"] == 1
        ctl.set_hidden(True)
        assert ctl.ball is None
    finally:
        ctl.shutdown()


def test_ball_expires_when_left_alone(tk_root, tmp_path, monkeypatch):
    from cmuh_common.desk_pet.window import Ball
    ctl, _clock, _box = _ctl(tk_root, tmp_path, stage=0, monkeypatch=monkeypatch)
    try:
        b = Ball(ctl, 300, ctl.floor_y() - 50, 0.0, 0.0)
        out = None
        for _ in range(int((Ball.REST_LIMIT + 5) * 10)):
            out = b.step(.1)
            if out:
                break
        assert out == "expire"
        b.destroy()
    finally:
        ctl.shutdown()


# ── 6. 小遊戲連動 ─────────────────────────────────────────────────────

def test_game_wins_celebrate_and_unlock(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        fun_events.emit("minesweeper", counted=False, record=False)       # 用了提示:慶祝但不解鎖
        assert ctl.state.stats["games_won"] == 1 and not ctl.state.has("items", "headband")
        fun_events.emit("minesweeper", counted=True, record=True)
        assert ctl.state.has("items", "headband") and "破紀錄了！太強了～" in _said(v)
        fun_events.emit("gomoku", counted=True, level="easy", streak=1)   # 簡單不算解鎖
        assert not ctl.state.has("items", "gosock")
        fun_events.emit("gomoku", counted=True, level="hard", streak=3)
        assert ctl.state.has("items", "gosock") and any("3 連勝" in t for t in _said(v))
        assert v.pet.daily["game"] == 3                                    # 每天最多 3 次
    finally:
        ctl.shutdown()
    before = ctl.state.stats["games_won"]
    fun_events.emit("minesweeper", counted=True, record=True)             # 寵物關掉:不收事件
    assert ctl.state.stats["games_won"] == before


# ── 7. 螢幕邊緣探頭 ───────────────────────────────────────────────────

def test_peek_at_free_edge_and_caught_when_user_returns(tk_root, tmp_path, monkeypatch):
    ctl, _clock, box = _ctl(tk_root, tmp_path, idle=20.0, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        ctl._tick()
        ctl._edges = (True, False)
        v.surface = None
        assert ctl.peek_side(v) == -1
        ctl._edges = (False, False)
        assert ctl.peek_side(v) == 0                          # 旁邊接著別的螢幕:不探
        ctl._edges = (True, False)
        lo, _hi = ctl.bounds(v)
        v.x = lo + 30
        v.state, v.dir = "peek_go", -1
        for _ in range(30 * 20):
            v.step(1 / 30, 0.0)
            if v.state == "peek" and v.peek and abs(v.x - v.peek["out"]) <= 1:
                break
        assert v.state == "peek" and v.x < lo and v.dir == 1   # 退到邊緣外、臉朝裡面
        box["idle"] = 0.5
        ctl._tick()
        assert v.state == "idle" and v.x == lo and "被發現了！" in _said(v)
    finally:
        ctl.shutdown()


# ── 8. 門診心情 ───────────────────────────────────────────────────────

def test_busy_clinic_sweats_and_session_done_flops(tk_root, tmp_path, monkeypatch):
    ctl, clock, box = _ctl(tk_root, tmp_path, [_rs(waiting=18)], now=_at(9), monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        assert ctl.clinic_busy                                # 剛開程式:只記下,不說
        assert not any("好多人" in t for t in _said(v))
        clock.t = _at(9, 1)
        ctl._poll_status()
        assert not any("好多人" in t for t in _said(v))        # 同一節只說一次(已記下)
        box["statuses"] = [_rs(waiting=4)]
        ctl._poll_status()
        assert not ctl.clinic_busy
        v.said_log = []
        box["statuses"] = [_rs(waiting=0, closed=True)]
        clock.t = _at(11, 50)
        ctl._poll_status()
        assert any("看完" in t for t in _said(v))
        v.state = "idle"
        ctl._flop()
        assert v.state == "flop" and v.look().sy < 1
        ctl.pat(v)
        assert v.state != "flop"
    finally:
        ctl.shutdown()


def test_busy_line_said_once_when_clinic_gets_busy(tk_root, tmp_path, monkeypatch):
    ctl, clock, box = _ctl(tk_root, tmp_path, [_rs(waiting=3)], now=_at(9), monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        box["statuses"] = [_rs(waiting=20)]
        ctl._poll_status()
        ctl._poll_status()
        assert sum("好多人在等" in t for t in _said(v)) == 1
    finally:
        ctl.shutdown()


# ── 外審第 1 輪 ───────────────────────────────────────────────────────

def test_win_celebration_does_not_strand_food(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        v.state = "idle"
        v.start_eating("sebum", at_mouth=True)
        fun_events.emit("gomoku", counted=True, level="hard", streak=1)
        assert v.state == "eat"
        for _ in range(100):
            v.step(1 / 30, 0.0)
        assert v.food is None and v.state != "eat"
    finally:
        ctl.shutdown()


def test_interrupted_peek_is_cleared(tk_root, tmp_path, monkeypatch):
    ctl, _clock, _box = _ctl(tk_root, tmp_path, idle=20.0, monkeypatch=monkeypatch)
    try:
        ctl.state.pets.append(model.Pet(id=20, name="b", stage=3, variety="mint"))
        ctl.rebuild()
        ctl._tick()
        a, b = list(ctl.views.values())
        ctl._edges = (True, False)
        lo, _hi = ctl.bounds(a)
        a.surface = b.surface = None
        a.state, a.peek, a.x = "peek", {"side": -1, "x0": lo, "out": lo - 20, "said": True}, lo - 20
        ctl._cheer(small=True)                                # 一節看完的跳舞打斷探頭
        a.step(1 / 30, 0.0)
        assert a.peek is None and a.x == lo
        assert ctl.peek_side(b) == -1                         # 別隻還能探頭
    finally:
        ctl.shutdown()


def test_pet_busy_at_nap_time_sleeps_after(tk_root, tmp_path, monkeypatch):
    ctl, _clock, box = _ctl(tk_root, tmp_path, monkeypatch=monkeypatch)
    try:
        v = _one(ctl)
        v.state, v.t = "dance", 0.0
        v.dance_t = .05
        box["idle"] = 31 * 60.0
        ctl._tick()
        assert v.state != "sleep"
        for _ in range(5):
            v.step(1 / 30, 0.0)
        assert v.state == "idle"
        ctl._tick()
        assert v.state == "sleep" and v.napping
    finally:
        ctl.shutdown()
