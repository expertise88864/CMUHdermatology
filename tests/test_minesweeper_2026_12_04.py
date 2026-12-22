# -*- coding: utf-8 -*-
"""休閒模式踩地雷(2026-12-04 使用者定案)回歸測試:規則、推理器、紀錄、視窗、休閒模式分頁。"""
import os
import random
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.minesweeper import engine, records, solver  # noqa: E402


# ── 規則 ──────────────────────────────────────────────────────────────

def test_neighbors_per_topology():
    assert len(engine.neighbors("square", 9, 9, 4, 4)) == 8
    assert len(engine.neighbors("square", 9, 9, 0, 0)) == 3
    assert len(engine.neighbors("hex", 9, 9, 4, 4)) == 6
    assert len(engine.neighbors("hex", 9, 9, 4, 3)) == 6
    assert len(engine.neighbors("knight", 9, 9, 4, 4)) == 8
    assert len(engine.neighbors("knight", 9, 9, 0, 0)) == 2
    assert len(engine.neighbors("torus", 9, 9, 0, 0)) == 8                  # 角落也有 8 個
    assert 8 * 9 + 8 in engine.neighbors("torus", 9, 9, 0, 0)               # 左上角的鄰居含右下角
    # 六角形鄰居是對稱的
    for i in range(81):
        for j in engine.neighbors("hex", 9, 9, i % 9, i // 9):
            assert i in engine.neighbors("hex", 9, 9, j % 9, j // 9)


def test_classic_sizes_and_custom_limits():
    assert [d[2:] for d in engine.DIFFICULTIES] == [(9, 9, 10), (16, 16, 40), (30, 16, 99)]
    assert engine.clamp_custom(99, 1, 9999) == (40, 5, (40 * 5 - 9) * 85 // 100)
    assert engine.clamp_custom(10, 10, 0) == (10, 10, 1)
    assert engine.clamp_custom(10, 10, 300, cap=2)[2] == (100 - 9) * 2 * 85 // 100


@pytest.mark.parametrize("mode", [m.id for m in engine.MODES])
def test_first_click_is_safe_and_opens_an_area(mode):
    for seed in range(30):
        b = engine.Board(mode, 9, 9, 10, seed=seed)
        changed = b.reveal(40)
        assert not b.over or b.won
        assert b.mine[40] == 0 and all(b.mine[j] == 0 for j in b.nb[40])
        assert b.number(40) == 0 and len(changed) > 1
        assert sum(b.mine) == 10 and max(b.mine) <= b.cap


def test_flags_chord_and_win():
    b = engine.Board("classic", 5, 5, 1, seed=0)
    layout = [0] * 25
    layout[24] = 1
    b.set_layout(layout)
    b.reveal(12)                                   # 3×3 中間以外都會被打開
    assert b.won and b.over and b.flags[24] == 1   # 贏了自動插旗
    b = engine.Board("classic", 5, 5, 2, seed=0)
    layout = [0] * 25
    layout[0] = layout[2] = 1
    b.set_layout(layout)
    b.reveal(1)                                    # 數字 2
    assert b.number(1) == 2 and not b.over
    assert b.chord(1) == []                        # 旗數不對不能展開
    b.toggle_flag(0)
    b.toggle_flag(2)
    assert b.flags_left() == 0
    opened = b.chord(1)
    assert opened and not b.over
    b.toggle_flag(2)
    assert b.flags[2] == 0                         # 右鍵再按一次拔掉


def test_double_mode_flags_cycle_and_numbers_count_mines():
    b = engine.Board("double", 5, 5, 4, seed=0)
    layout = [0] * 25
    layout[0] = 2
    layout[4] = 2
    b.set_layout(layout)
    assert b.number(1) == 2 and b.number(5) == 2
    b.toggle_flag(0)
    assert b.flags[0] == 1
    b.toggle_flag(0)
    assert b.flags[0] == 2
    b.toggle_flag(0)
    assert b.flags[0] == 0
    b2 = engine.Board("double", 9, 9, 40, seed=3)
    b2.reveal(40)
    assert sum(b2.mine) == 40 and max(b2.mine) == 2


def test_stepping_on_a_mine_loses():
    b = engine.Board("classic", 5, 5, 1, seed=0)
    layout = [0] * 25
    layout[0] = 1
    b.set_layout(layout)
    assert b.reveal(0) == [0] and b.over and not b.won and b.exploded == 0
    assert b.reveal(3) == []                       # 輸了就不能再開


def test_daily_seed_is_stable_per_day():
    assert engine.daily_seed("2027-03-10") == engine.daily_seed("2027-03-10")
    assert engine.daily_seed("2027-03-10") != engine.daily_seed("2027-03-11")


# ── 推理器 ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("mode", [m.id for m in engine.MODES])
def test_solver_never_deduces_wrong(mode):
    for seed in range(40):
        b = engine.Board(mode, 12, 10, 22, seed=seed)
        first = 5 * 12 + 6
        b.set_layout(b.random_layout(first))
        opened = [False] * b.n
        b2 = engine.Board(mode, 12, 10, 22)
        b2.set_layout(b.mine)
        b2.reveal(first)
        known: dict = {}
        for _ in range(60):
            safe, full = solver._deduce(b2, b2.opened, known)
            assert all(b.mine[i] == 0 for i in safe), "推理器把地雷當安全"
            assert all(b.mine[i] == b.cap for i in full), "推理器推錯滿雷"
            if not safe and not full:
                break
            for i in full:
                known[i] = b.cap
            for i in safe:
                b2.reveal(i)
            if b2.over:
                break
        del opened


@pytest.mark.parametrize("mode,size", [("classic", (30, 16, 99)), ("hex", (16, 16, 40)),
                                       ("knight", (16, 16, 40)), ("torus", (16, 16, 40)),
                                       ("double", (16, 16, 40))])
def test_no_guess_layout_is_solvable(mode, size):
    w, h, m = size
    b = engine.Board(mode, w, h, m, seed=1)
    first = (h // 2) * w + w // 2
    t = time.monotonic()
    layout, ok = solver.no_guess_layout(b, first, budget_s=8.0, rng=random.Random(2))
    assert ok and time.monotonic() - t < 8.5
    probe = engine.Board(mode, w, h, m)
    probe.set_layout(layout)
    assert solver.solvable(probe, first)[0]
    assert sum(layout) == m and all(layout[j] == 0 for j in [first] + probe.nb[first])


def test_no_guess_gives_best_effort_when_out_of_time():
    b = engine.Board("double", 30, 16, 300, seed=1)
    layout, ok = solver.no_guess_layout(b, 250, budget_s=0.05, rng=random.Random(2))
    assert sum(layout) == 300 and isinstance(ok, bool)


def test_hint_is_always_safe():
    for seed in range(20):
        b = engine.Board("classic", 16, 16, 40, seed=seed)
        b.reveal(136)
        for _ in range(30):
            i = solver.safe_hint(b)
            if i is None or b.over:
                break
            assert b.mine[i] == 0 and not b.opened[i]
            b.reveal(i)


# ── 紀錄 ──────────────────────────────────────────────────────────────

def test_records_ranking_hint_and_daily():
    st = records.empty()
    k = records.record_key("classic", "beginner", True)
    assert records.add_result(st, k, 30, "2027-03-10", won=True, hinted=False) == 1
    assert records.add_result(st, k, 20, "2027-03-10", won=True, hinted=False) == 1
    assert records.add_result(st, k, 25, "2027-03-11", won=True, hinted=False) == 2
    assert records.add_result(st, k, 5, "2027-03-11", won=True, hinted=True) is None   # 用提示不列入
    assert records.add_result(st, k, 5, "2027-03-11", won=False, hinted=False) is None
    for s in range(10):
        records.add_result(st, k, 40 + s, "d", won=True, hinted=False)
    assert len(st["best"][k]) == records.KEEP and st["played"] == 15 and st["won"] == 14
    assert records.add_result(st, "x", 50, "2027-03-10", won=True, hinted=False, daily=True) == 1
    assert records.add_result(st, "x", 10, "2027-03-10", won=True, hinted=False, daily=True) is None
    assert st["daily"]["2027-03-10"] == 50
    n = records.normalize({"best": {k: [{"secs": "x"}, {"secs": 9}]}, "daily": {"d": "bad"},
                           "played": -3, "prefs": {"mode": "hex", "custom": [1, "a", 3], "evil": 1}})
    assert n["best"][k] == [{"secs": 9.0, "date": ""}] and n["daily"] == {} and n["played"] == 0
    assert n["prefs"] == {"mode": "hex"}
    assert records.normalize("junk") == records.empty()


# ── 視窗 ──────────────────────────────────────────────────────────────

class _E:
    def __init__(self, x, y):
        self.x, self.y = x, y


def _click(w, i, right=False):
    cx, cy = w._center(i)
    if right:
        w._right(_E(cx, cy))
    else:
        w._press(_E(cx, cy))
        w._release(_E(cx, cy))


def _wait_generated(w, tk_root):
    end = time.monotonic() + 10
    while w.generating and time.monotonic() < end:
        tk_root.update()
        time.sleep(.02)
    assert not w.generating


def test_window_plays_a_no_guess_game_to_the_end(tk_root, tmp_path):
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    path = str(tmp_path / "ms.json")
    w = MinesweeperWindow(tk_root, stats_path=path)
    try:
        assert w.mode_id == "classic" and w.diff_id == "beginner" and w.no_guess.get()
        _click(w, 40)
        assert w.generating
        _wait_generated(w, tk_root)
        b = w.board
        assert b.placed and b.opened[40] and w.started_at is not None
        # 靠提示一路開完(保證不用猜 → 一定推得完)
        for _ in range(200):
            if b.over:
                break
            i = solver.safe_hint(b)
            assert i is not None
            _click(w, i)
        assert b.won and w.ended_secs is not None
        import json
        saved = json.loads(open(path, encoding="utf-8").read())
        assert saved["won"] == 1 and saved["prefs"]["mode"] == "classic"
        assert saved["best"]["classic|beginner|ng"]
    finally:
        w.close()


def test_window_modes_sizes_theme_flags_and_hex_hit_test(tk_root, tmp_path):
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    w = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        w.no_guess.set(False)
        for k, mid in enumerate(w.mode_ids[:-1]):
            w.mode_box.current(k)
            for d in range(3):
                w.diff_box.current(d)
                w.new_game()
                assert w.board.mode.id == mid
                assert (w.board.w, w.board.h, w.board.mines) == engine.DIFFICULTIES[d][2:]
                for i in (0, w.board.n // 2, w.board.n - 1):
                    cx, cy = w._center(i)
                    assert w.cell_at(cx, cy) == i
        w.mode_box.current(1)                     # 六角形
        w.diff_box.current(0)
        w.new_game()
        _click(w, 40)
        assert w.board.placed and not w.generating
        hidden = next(i for i in range(w.board.n) if not w.board.opened[i])
        _click(w, hidden, right=True)
        assert w.board.flags[hidden] == 1 and w.count_lbl.cget("text") == "009"
        w.theme_box.current(1)                    # 小蟎外觀
        w._apply_theme()
        w.diff_box.current(3)                     # 自訂
        w.cw.set(99)
        w.ch.set(2)
        w.cm.set(5000)
        w.new_game()
        assert (w.board.w, w.board.h) == (40, 5) and w.cw.get() == 40
        w.show_records()
        w.hint()
    finally:
        w.close()


def test_daily_challenge_is_the_same_board_each_time(tk_root, tmp_path):
    from datetime import date
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    boards = []
    for _ in range(2):
        w = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"), today=lambda: date(2027, 3, 10))
        try:
            w.mode_box.current(len(w.mode_ids) - 1)
            w.new_game()
            _wait_generated(w, tk_root)
            assert w.board.placed and any(w.board.opened) and w.started_at is None
            assert (w.board.w, w.board.h, w.board.mines) == (16, 16, 40)
            boards.append(list(w.board.mine))
        finally:
            w.close()
    assert boards[0] == boards[1]


def test_new_game_while_generating_discards_old_result(tk_root, tmp_path):
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    w = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        _click(w, 40)
        old = w.board
        w.new_game()
        end = time.monotonic() + 3
        while time.monotonic() < end:
            tk_root.update()
            time.sleep(.02)
        assert w.board is not old and not w.board.placed and not w.generating
    finally:
        w.close()


def test_leisure_tab_builds(tk_root):
    import tkinter as tk
    from tkinter import ttk
    from cmuh_common.leisure_tab import build_leisure_tab
    calls = []
    frame = ttk.Frame(tk_root)
    var = tk.BooleanVar(master=tk_root, value=False)
    build_leisure_tab(frame, pet_var=var, on_pet_toggle=lambda: calls.append("pet"), pet_available=True,
                      open_minesweeper=lambda: calls.append("ms"))

    def walk(w):
        yield w
        for c in w.winfo_children():
            yield from walk(c)
    buttons = [w for w in walk(frame) if isinstance(w, ttk.Button)]
    checks = [w for w in walk(frame) if isinstance(w, ttk.Checkbutton)]
    assert [b.cget("text") for b in buttons] == [
        "我的戰績", "大老二", "撿紅點", "牌七", "換色接龍", "麻將", "橋牌", "踩地雷", "五子棋", "象棋", "跳棋", "數獨", "數織",
        "戀愛遊戲", "推理晚宴", "骰子撲克", "拉霸"] and len(checks) == 1
    next(b for b in buttons if b.cget("text") == "踩地雷").invoke()
    checks[0].invoke()
    assert calls == ["ms", "pet"] and var.get() is True


def test_daily_layout_depends_on_attempts_not_time():
    b = engine.Board("classic", 16, 16, 40)
    seed = engine.daily_seed("2027-03-10")
    a = solver.no_guess_layout(b, 136, max_attempts=solver.DAILY_ATTEMPTS, rng=random.Random(seed))
    c = solver.no_guess_layout(b, 136, budget_s=0.0, max_attempts=solver.DAILY_ATTEMPTS,
                               rng=random.Random(seed))
    assert a == c and a[1] is True
    # 次數用完也是固定的「最好」那一個
    hard = engine.Board("double", 30, 16, 300)
    x = solver.no_guess_layout(hard, 250, max_attempts=3, rng=random.Random(9))
    y = solver.no_guess_layout(hard, 250, max_attempts=3, rng=random.Random(9))
    assert x == y and x[1] is False


def test_restart_during_generation_does_not_freeze_next_game(tk_root, tmp_path, monkeypatch):
    import threading
    from cmuh_common.minesweeper import ui as UI
    release = threading.Event()
    real = solver.no_guess_layout
    calls = []

    def fake(b, first, **kw):
        calls.append(first)
        if len(calls) == 1:                    # 第一盤(A)故意卡住,等 B 開始後才放行
            release.wait(5)
        return real(b, first, budget_s=2.0, rng=random.Random(1))
    monkeypatch.setattr(UI.solver, "no_guess_layout", fake)
    w = UI.MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        _click(w, 40)                          # A 開始產生
        w.new_game()
        _click(w, 30)                          # B 開始產生
        release.set()                          # A 這時才完成
        _wait_generated(w, tk_root)
        end = time.monotonic() + 1
        while time.monotonic() < end:
            tk_root.update()
            time.sleep(.02)
        b = w.board
        assert b.placed and b.opened[30] and not w.generating
        assert sum(1 for i in range(b.n) if b.opened[i]) > 1
    finally:
        w.close()


def test_daily_finished_after_midnight_counts_for_its_own_day(tk_root, tmp_path):
    from datetime import date
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    days = [date(2027, 3, 10)]
    w = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"), today=lambda: days[0])
    try:
        w.mode_box.current(len(w.mode_ids) - 1)
        w.new_game()
        _wait_generated(w, tk_root)
        days[0] = date(2027, 3, 11)            # 過了午夜才完成
        b = w.board
        for _ in range(400):
            if b.over:
                break
            i = solver.safe_hint(b)
            if i is None:
                i = next(j for j in range(b.n) if not b.opened[j] and not b.mine[j])
            _click(w, i)
        assert b.won
        assert w.stats["daily"] == {"2027-03-10": pytest.approx(w.ended_secs, abs=.1)}
    finally:
        w.close()


def test_win_outside_top5_still_counts_for_desk_pet(tk_root, tmp_path, monkeypatch):
    """外審:沒進前 5 名(rank=None)但沒用提示的過關,也要算「過關一次」(勝利頭帶)。"""
    from cmuh_common import fun_events
    from cmuh_common.minesweeper import ui as UI
    got = []

    def _listener(kind, info):
        got.append((kind, info))
    monkeypatch.setattr(UI.records, "add_result", lambda *a, **k: None)   # 前 5 名都比較快
    fun_events.subscribe(_listener)
    w = UI.MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        b = engine.Board("classic", 5, 5, 1, seed=0)          # 直接用一盤已經過關的(不經背景產生)
        layout = [0] * 25
        layout[24] = 1
        b.set_layout(layout)
        b.reveal(12)
        assert b.won
        w.board, w.hinted, w.started_at = b, False, time.monotonic()
        w._finish()
        assert got == [("minesweeper", {"counted": True, "record": False})]
        got.clear()
        w.hinted = True
        w._finish()
        assert got == [("minesweeper", {"counted": False, "record": False})]
    finally:
        fun_events.unsubscribe(_listener)
        w.close()


def test_board_scales_with_window_and_fullscreen(tk_root, tmp_path):
    """使用者 2026-12-08:棋盤太小、要能全螢幕。格子跟著畫布大小縮放,點擊座標一起換算(方格、六角形)。"""
    from cmuh_common.minesweeper import ui as UI
    w = UI.MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        tk_root.update()
        assert w.z >= w.kd * UI.ZOOM_DEFAULT - .05
        small = w.cs
        w.cv.configure(width=1500, height=1200)
        w.win.geometry("")
        tk_root.update()
        w._fit()
        assert w.cs > small
        for i in (0, 40, w.board.n - 1):
            assert w.cell_at(*w._center(i)) == i
        hex_i = next(k for k, m in enumerate(w.mode_ids) if m == "hex")
        w.mode_box.current(hex_i)
        w.new_game()
        tk_root.update()
        w._fit()
        for i in (0, 13, w.board.n - 1):
            assert w.cell_at(*w._center(i)) == i
        w.toggle_fullscreen(True)
        tk_root.update()
        assert w.fullscreen
        w.toggle_fullscreen(False)
    finally:
        w.close()


def test_resize_keeps_hit_test_in_sync_shrinks_to_fit_and_keeps_manual_size(tk_root, tmp_path):
    """外審第 1 輪:慢慢拖不能讓點擊與畫面錯開;縮小視窗整盤都要放得下;手動拉大後開新局不縮回。"""
    from cmuh_common.minesweeper import ui as UI
    w = UI.MinesweeperWindow(tk_root, stats_path=str(tmp_path / "ms.json"))
    try:
        tk_root.update()
        size = {"w": 400, "h": 300}
        w.cv.winfo_width = lambda: size["w"]
        w.cv.winfo_height = lambda: size["h"]
        for _ in range(40):
            size["w"] += 1
            w._fit()
            i = w.board.n - 1
            cx, cy = w._center(i)
            x1, y1, x2, y2 = w.cv.coords(w.items[i]["shape"])  # 畫出來的格子就在算出來的位置
            assert x1 < cx < x2 and y1 < cy < y2 and w.cell_at(cx, cy) == i
        size["w"], size["h"] = 120, 120
        w._fit()
        bw, bh = w._board_size(w.z)
        assert bw <= 120.5 and bh <= 120.5
        size["w"], size["h"] = 300, 49                        # 外審第 2 輪:不到 50 px 也要整盤放得下
        w._fit()
        assert w._board_size(w.z)[1] <= 49.5
        size["w"], size["h"] = 300, 20                        # 外審第 3 輪:再小也照實際比例
        w._fit()
        assert w._board_size(w.z)[1] <= 20.5
        del w.cv.winfo_width, w.cv.winfo_height
        big = min(w.win.winfo_screenwidth(), w.win.winfo_screenheight()) - 80   # CI 螢幕可能只有 1024 寬
        w.win.geometry(f"{big}x{big - 40}")                   # 像使用者拖拉放大
        tk_root.update()
        assert not w._auto_sized()
        before = w.win.winfo_width()
        w.new_game()
        tk_root.update()
        assert abs(w.win.winfo_width() - before) <= 2         # 開新局不縮回
    finally:
        w.close()
