# -*- coding: utf-8 -*-
"""小蟎新玩具(使用者 2026-12-08):飛盤、吹泡泡、逗貓棒、捉迷藏 回歸測試。"""
import json
import os
import random
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

D = date(2027, 3, 10)


def _ctl(tk_root, tmp_path, monkeypatch):
    from cmuh_common.desk_pet import window as W
    monkeypatch.setattr(W, "free_edges", lambda wa: (False, False))
    monkeypatch.setattr(W, "window_top_below", lambda *a, **k: None)
    monkeypatch.setattr(W, "cursor_pos", lambda: None)
    ctl = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: [],
                              now=lambda: datetime(D.year, D.month, D.day, 9), rng=random.Random(4))
    ctl.idle_seconds = lambda: 0.0
    ctl.state.pets[0].stage = 4
    ctl.set_enabled(True)
    v = next(iter(ctl.views.values()))
    v.x, v.y, v.state, v.surface = (ctl._wa[0] + ctl._wa[2]) / 2, ctl.floor_y(), "idle", None
    return ctl, v, W


def _run(ctl, steps, dt=1 / 30):
    for _ in range(steps):
        for v in list(ctl.views.values()):
            v.step(dt, 0.0)
        if ctl.ball is not None and ctl.ball.step(dt) != "expire":
            ctl._chase_ball()
        ctl._play_toys(dt)


def test_frisbee_glides_and_is_caught_in_the_air(tk_root, tmp_path, monkeypatch):
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    try:
        b = W.Ball(ctl, 100, ctl.floor_y() - 300, 0.0, 0.0, kind="frisbee")
        ball = W.Ball(ctl, 140, ctl.floor_y() - 300, 0.0, 0.0)
        for _ in range(15):
            b.step(1 / 30)
            ball.step(1 / 30)
        assert b.y < ball.y - 40                               # 飛盤掉得慢(滑翔)
        b.destroy()
        ball.destroy()
        _hw, h = v.extent()
        ctl.ball = W.Ball(ctl, v.x + 200, v.y - h - 60, -260.0, 0.0, kind="frisbee")
        jumped = False
        for _ in range(240):
            _run(ctl, 1)
            jumped = jumped or v.state == "fall"
            if ctl.ball.held_by is not None:
                break
        assert jumped and ctl.ball.held_by is v                # 跳起來接住
        _run(ctl, 60)
        assert ctl.ball.held_by is v                           # 落地前後都還頂著
    finally:
        ctl.shutdown()


def test_bubbles_rise_get_popped_by_pet_and_by_click(tk_root, tmp_path, monkeypatch):
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    try:
        plays = ctl.state.stats.get("plays_total", 0)
        ctl.blow_bubbles(v)
        assert len(ctl.bubbles) == 6 and all(b.hwnd in ctl.own_hwnds() for b in ctl.bubbles)
        far = ctl.bubbles[-1]
        y0 = far.y
        far.step(1 / 3)
        assert far.y < y0                                      # 往上飄
        for _ in range(600):
            _run(ctl, 1)
            if ctl.state.stats.get("plays_total", 0) > plays:
                break
        assert ctl.state.stats.get("plays_total", 0) > plays    # 小蟎戳破了泡泡
        ctl.blow_bubbles(v)
        bub = ctl.bubbles[0]
        ctl.pop_bubble(bub, None)                               # 你點破的
        assert bub not in ctl.bubbles
        ctl.set_hidden(True)
        assert not ctl.bubbles                                  # 收回毛囊時一起收
    finally:
        ctl.shutdown()


def test_wand_follows_cursor_and_pet_pounces(tk_root, tmp_path, monkeypatch):
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    try:
        ctl.toggle_wand()
        assert ctl.wand is not None
        _hw, h = v.extent()
        ctl.cursor = (v.x - 40, v.y - h - 20)                  # 逗貓棒尖端在牠頭上
        plays = ctl.state.stats.get("plays_total", 0)
        jumped = False
        for _ in range(300):
            _run(ctl, 1)
            jumped = jumped or v.state == "fall"
            if ctl.state.stats.get("plays_total", 0) > plays:
                break
        assert jumped and ctl.state.stats.get("plays_total", 0) > plays
        ctl.wand.age = W.TeaserWand.LIFE                        # 20 秒後自己收起來
        _run(ctl, 1)
        assert ctl.wand is None
    finally:
        ctl.shutdown()


def test_hide_and_seek_win_loss_and_records(tk_root, tmp_path, monkeypatch):
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    rec = tmp_path / "game_records.json"
    try:
        ctl.start_hide(v)
        assert v.state == "hiding" and v.hide_depth > .2 and ctl.hide is not None

        class _E:
            x_root = y_root = x = y = 0
        v._press(_E())                                         # 點到牠
        assert v.state != "hiding" and v.hide_depth == 0 and ctl.hide is None
        ctl.start_hide(v)
        ctl.hide["t"] = .01
        _run(ctl, 2)                                           # 時間到沒找到
        assert ctl.hide is None and v.hide_depth == 0
        data = json.loads(rec.read_text(encoding="utf-8"))
        assert {k: data["hideseek"][k] for k in ("win", "loss", "draw")} == {"win": 1, "loss": 1, "draw": 0}
        ctl.start_hide(v)
        ctl.set_hidden(True)                                   # 中途收掉:不記
        assert ctl.hide is None and v.hide_depth == 0
        assert json.loads(rec.read_text(encoding="utf-8"))["hideseek"]["win"] == 1
    finally:
        ctl.shutdown()


def test_menu_has_play_submenu(tk_root, tmp_path, monkeypatch):
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    labels = []

    class _M:
        def __init__(self, *a, **k):
            pass

        def add_command(self, label="", **k):
            labels.append(label)

        def add_cascade(self, label="", **k):
            labels.append(label)

        def __getattr__(self, _n):
            return lambda *a, **k: None
    import tkinter as tk
    orig = tk.Menu
    tk.Menu = _M
    try:
        try:
            ctl.open_menu(v, 10, 10)
        except Exception:  # noqa: BLE001 — 只看選單文字
            pass
    finally:
        tk.Menu = orig
        ctl.shutdown()
    for want in ("陪牠玩", "丟球", "丟飛盤", "吹泡泡", "逗貓棒（跟著滑鼠 20 秒）", "捉迷藏（30 秒內找到牠）"):
        assert want in labels


def test_hidden_pet_always_shows_some_head_at_every_stage(tk_root, tmp_path, monkeypatch):
    """外審第 1 輪:捉迷藏時每個階段都要露出看得到、點得到的頭頂。"""
    from cmuh_common.desk_pet import sprites
    ctl, v, W = _ctl(tk_root, tmp_path, monkeypatch)
    try:
        for stage in (1, 2, 3, 4):
            v.pet.stage = stage
            v.state, v.hide_depth = "idle", 0.0
            ctl.hide = None
            ctl.start_hide(v)
            sp = sprites.render(v.look())
            visible_rows = sprites.BASELINE_ROW * (1 - v.hide_depth)
            opaque = sum(1 for y in range(sp.h) if y < visible_rows for x in range(sp.w) if sp.at(x, y))
            assert opaque >= 12, (stage, v.hide_depth, opaque)
            ctl._end_hide(found=None)
    finally:
        ctl.shutdown()
