# -*- coding: utf-8 -*-
"""休閒模式五子棋回歸測試:勝負規則、電腦對手、戰績、視窗、休閒模式分頁。"""
import json
import os
import random
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.gomoku import ai, engine, records, search  # noqa: E402
from cmuh_common.gomoku.engine import BLACK, EMPTY, WHITE  # noqa: E402

N = 15


def _cells(stones: dict, size: int = N) -> list:
    """stones: {(x, y): color}"""
    cells = [EMPTY] * (size * size)
    for (x, y), c in stones.items():
        cells[y * size + x] = c
    return cells


def _game(seq, rule="free", size=N):
    g = engine.Game(size, rule)
    for x, y in seq:
        assert g.play(g.idx(x, y))
    return g


# ── 規則 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("d", engine.DIRS)
def test_five_in_every_direction_wins(d):
    dx, dy = d
    x0, y0 = 5, 7
    seq = []
    for k in range(5):
        seq.append((x0 + k * dx, y0 + k * dy))          # 黑
        if k < 4:
            seq.append((k, 0) if dy >= 0 else (k, 14))  # 白隨便下
    g = _game(seq)
    assert g.winner == BLACK and len(g.win_line) == 5 and g.over
    assert not g.play(g.idx(14, 14))                    # 結束後不能再下


def test_overline_wins_only_under_free_rule():
    # 黑:0..3 與 5 先下好,最後補 4 → 六連
    black = [(0, 7), (1, 7), (2, 7), (3, 7), (5, 7), (4, 7)]
    white = [(0, 0), (2, 0), (4, 0), (6, 0), (8, 0)]
    seq = [m for pair in zip(black, white + [None], strict=True) for m in pair if m is not None]
    assert _game(seq, "free").winner == BLACK
    g = _game(seq, "exact")
    assert g.winner == EMPTY and not g.over              # 標準規則:長連不算贏


def test_turns_undo_and_illegal_moves():
    g = engine.Game()
    assert g.turn == BLACK
    assert g.play(0) and g.turn == WHITE
    assert not g.play(0)                                 # 已經有子
    assert not g.play(-1) and not g.play(N * N)
    assert g.play(1) and g.undo(5) == 2 and g.moves == [] and g.cells[0] == EMPTY
    assert engine.Game(17).size == 15 and engine.Game(rule="?").rule == "free"


def test_draw_when_board_full():
    g = engine.Game()
    g.moves = list(range(N * N))
    assert g.draw and g.over


# ── 棋型 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("line,kind", [
    ("oo.xxxxx.oo", ai.K_FIVE),
    ("...xxxx....", ai.K_OPEN4),
    ("..ox.xxx...", ai.K_FOUR),
    ("....xxx....", ai.K_OPEN3),
    ("...oxxx....", ai.K_THREE),
    ("....xx.....", ai.K_OPEN2),
    ("..o.x.o....", ai.K_ONE),
])
def test_classify_patterns(line, kind):
    assert ai.classify(line, False) == kind


def test_classify_overline_depends_on_rule():
    assert ai.classify("..xxxxxx...", False) == ai.K_FIVE
    assert ai.classify("..xxxxxx...", True) != ai.K_FIVE


# ── 電腦對手 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("level", list(ai.LEVELS))
def test_ai_takes_the_win(level):
    cells = _cells({(3, 7): WHITE, (4, 7): WHITE, (5, 7): WHITE, (6, 7): WHITE,
                    (3, 3): BLACK, (5, 3): BLACK, (9, 9): BLACK, (11, 3): BLACK})
    mv = ai.choose_move(cells, N, WHITE, level=level, rng=random.Random(1))
    assert mv in (7 * N + 2, 7 * N + 7)


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_ai_blocks_a_four(level):
    cells = _cells({(3, 7): BLACK, (4, 7): BLACK, (5, 7): BLACK, (6, 7): BLACK, (2, 7): WHITE,
                    (9, 9): WHITE, (11, 11): WHITE})
    assert ai.choose_move(cells, N, WHITE, level=level, rng=random.Random(1)) == 7 * N + 7


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_ai_blocks_an_open_three(level):
    cells = _cells({(5, 7): BLACK, (6, 7): BLACK, (7, 7): BLACK, (7, 3): WHITE, (12, 12): WHITE})
    mv = ai.choose_move(cells, N, WHITE, level=level, rng=random.Random(1))
    assert mv in (7 * N + 4, 7 * N + 8, 7 * N + 3, 7 * N + 9)


def test_vcf_finds_forced_win_and_restores_cells():
    # 黑:橫 (4..6,7) 與直 (8,4..6) 兩條被擋一頭的三;靠連續衝四逼出勝利
    stones = {(4, 7): BLACK, (5, 7): BLACK, (6, 7): BLACK, (3, 7): WHITE,
              (8, 4): BLACK, (8, 5): BLACK, (8, 6): BLACK, (8, 3): WHITE,
              (12, 12): WHITE, (12, 13): WHITE}
    cells = _cells(stones)
    before = list(cells)
    mv = search.find_vcf(cells, N, BLACK, False)
    assert cells == before                               # 搜尋完棋盤要還原
    assert mv is not None
    # 照著走:黑衝四 → 白只能擋 → 黑最後一定成五
    g = engine.Game()
    g.cells = list(cells)
    g.moves = [0] * sum(1 for c in cells if c)           # 只為了讓 turn 正確(黑白數相同 → 黑)
    color = BLACK
    for _ in range(10):
        if color == BLACK:
            m = search.find_vcf(g.cells, N, BLACK, False)
            assert m is not None
        else:
            pts = ai.five_points(g.cells, N, BLACK, False)
            assert pts, "黑每一手都要是衝四(或活四)"
            m = pts[0]                                       # 白擋其中一點(活四擋不完)
        g.cells[m] = color
        if engine.winning_line(g.cells, N, m):
            break
        color = engine.other(color)
    assert engine.winning_line(g.cells, N, m) and g.cells[m] == BLACK


def test_vcf_none_when_opponent_already_has_four():
    cells = _cells({(4, 7): BLACK, (5, 7): BLACK, (6, 7): BLACK, (7, 7): BLACK,
                    (0, 0): WHITE, (1, 0): WHITE, (2, 0): WHITE})
    assert search.find_vcf(cells, N, WHITE, False) is None


def test_ai_first_move_is_center_and_moves_are_legal_and_fast():
    assert ai.choose_move([EMPTY] * (N * N), N, BLACK, level="hard") == 7 * N + 7
    rng = random.Random(3)
    for levels in (("hard", "normal"), ("easy", "hard")):
        g = engine.Game()
        worst = 0.0
        while not g.over and len(g.moves) < 60:
            t0 = time.monotonic()
            mv = ai.choose_move(g.cells, g.size, g.turn, "free", levels[len(g.moves) % 2], rng=rng, budget_s=.1)
            worst = max(worst, time.monotonic() - t0)
            assert g.play(mv)
        assert worst < 3.0


def test_hard_beats_easy():
    wins = 0
    for seed in range(4):
        g = engine.Game()
        rng = random.Random(seed)
        while not g.over:
            lv = "hard" if g.turn == WHITE else "easy"
            g.play(ai.choose_move(g.cells, g.size, g.turn, "free", lv, rng=rng, budget_s=.05))
        wins += g.winner == WHITE
    assert wins >= 3


def test_hard_beats_normal_from_both_sides():
    """算得夠深的那一邊要明顯比較強：不看時間，固定往後看四手。"""
    wins = 0
    for seed in range(4):
        rng, mine = random.Random(seed), WHITE if seed % 2 else BLACK
        g = _game([(7, 7), (8, 6 + seed % 2)])
        while not g.over:
            g.play(search.best_move(g.cells, N, g.turn, False, rng=rng, budget_s=60, max_depth=4) if g.turn == mine
                   else ai.choose_move(g.cells, N, g.turn, "free", "normal", rng=rng))
        wins += g.winner == mine
    assert wins >= 3


@pytest.mark.parametrize("exact", (False, True))
def test_the_search_board_never_drifts_from_the_real_one(exact):
    rng = random.Random(5)
    b, done = search.Board([EMPTY] * (N * N), N, exact), []
    for _ in range(80):
        if done and rng.random() < .3:
            b.take(done.pop())
        else:
            i = rng.choice([k for k, c in enumerate(b.cells) if c == EMPTY])
            b.put(i, rng.choice((BLACK, WHITE)))
            done.append(i)
    again = search.Board(b.cells, N, exact)
    assert (b.score, b.value, b.key) == (again.score, again.value, again.key)
    for c in (BLACK, WHITE):
        assert all(tuple(b.kinds[c][i]) == ai.kinds_at(b.cells, N, i, c, exact) for i in range(N * N) if b.cells[i] == EMPTY)


def test_hard_sees_a_fork_coming():
    """對手下一手就能同時做出兩條活三（之後擋不完）：困難會先處理，不是只看現在的分數。"""
    cells = _cells({(6, 7): WHITE, (7, 6): WHITE, (8, 7): WHITE, (7, 8): WHITE, (3, 3): BLACK, (11, 3): BLACK, (3, 11): BLACK, (11, 11): BLACK})
    before = list(cells)
    mv = search.best_move(cells, N, BLACK, False, rng=random.Random(1), budget_s=60, max_depth=3)
    assert cells == before and 5 <= mv % N <= 9 and 5 <= mv // N <= 9


def test_19_board_and_exact_rule_play():
    g = engine.Game(19, "exact")
    rng = random.Random(5)
    for _ in range(30):
        if g.over:
            break
        assert g.play(ai.choose_move(g.cells, 19, g.turn, "exact", "hard", rng=rng, budget_s=.1))


# ── 戰績 ──────────────────────────────────────────────────────────────

def test_records_add_and_normalize():
    s = records.empty()
    assert records.add_result(s, "hard", "free", "win", hinted=False)
    assert records.add_result(s, "hard", "free", "win", hinted=False)
    assert not records.add_result(s, "hard", "free", "win", hinted=True)      # 用了提示不算
    assert records.add_result(s, "hard", "free", "loss", hinted=False)
    row = s["vs"]["hard|free"]
    assert (row["win"], row["loss"], row["streak"], row["best_streak"]) == (2, 1, 0, 2)
    assert not records.add_result(s, "nope", "free", "win", hinted=False)
    records.add_two_player(s)
    bad = {"vs": {"hard|free": {"win": "3", "loss": -2}, "x|y": {"win": 9}, "easy|exact": "?"},
           "two_player": "2", "prefs": {"side": 2, "evil": 1}}
    n = records.normalize(bad)
    assert n["vs"] == {"hard|free": {"win": 3, "loss": 0, "draw": 0, "streak": 0, "best_streak": 0}}
    assert n["two_player"] == 2 and n["prefs"] == {"side": 2}
    assert records.normalize("garbage") == records.empty()


def test_records_unreadable_file_is_not_overwritten(tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    p = tmp_path / "gomoku_stats.json"
    p.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(atomic_io, "safe_load_json_ex", lambda path, default: (None, "error"))
    stats, can_save = records.load(str(p))
    assert can_save is False and stats == records.empty()


# ── 視窗 ──────────────────────────────────────────────────────────────

def _pump(root, secs):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        root.update()
        time.sleep(.01)


def _wait_ai(root, w, secs=5.0):
    end = time.monotonic() + secs
    while w.thinking and time.monotonic() < end:
        root.update()
        time.sleep(.01)
    assert not w.thinking


def _window(tk_root, tmp_path, *, opponent="normal", side=BLACK):
    from cmuh_common.gomoku import ui
    path = tmp_path / "gomoku_stats.json"
    path.write_text(json.dumps({"prefs": {"opponent": opponent, "side": side}}), encoding="utf-8")
    return ui.GomokuWindow(tk_root, stats_path=str(path), rng=random.Random(2)), path


def test_window_play_against_ai_and_undo(tk_root, tmp_path):
    w, _p = _window(tk_root, tmp_path)
    try:
        assert w.game.turn == BLACK and not w.thinking
        assert w.play(7 * N + 7)
        assert w.thinking and not w.play(0)                   # 電腦思考中不能下
        _wait_ai(tk_root, w)
        assert len(w.game.moves) == 2 and w.game.turn == BLACK
        w.undo()                                              # 對電腦:退兩手回到你
        assert w.game.moves == [] and w.game.turn == BLACK
    finally:
        w.close()


def test_window_ai_moves_first_when_human_is_white(tk_root, tmp_path):
    w, _p = _window(tk_root, tmp_path, side=WHITE)
    try:
        _wait_ai(tk_root, w)
        assert w.game.moves == [7 * N + 7] and w.game.turn == WHITE
    finally:
        w.close()


def test_new_game_or_undo_while_thinking_discards_ai_move(tk_root, tmp_path):
    w, _p = _window(tk_root, tmp_path, opponent="hard")
    try:
        w.play(7 * N + 7)
        assert w.thinking
        w.undo()                                              # 思考中悔棋
        assert w.game.moves == [] and not w.thinking
        _pump(tk_root, .5)
        assert w.game.moves == []                             # 舊的電腦棋步沒有被下上去
        w.play(7 * N + 7)
        old = w.game
        w.new_game()                                          # 思考中開新局
        _pump(tk_root, .5)
        assert w.game is not old and w.game.moves == []
    finally:
        w.close()


def test_win_is_recorded_once_and_hint_excludes(tk_root, tmp_path):
    w, path = _window(tk_root, tmp_path, opponent="easy")
    try:
        g = w.game
        # 直接擺出黑四,輪到黑下第五子
        for x, y, c in [(3, 7, BLACK), (4, 7, BLACK), (5, 7, BLACK), (6, 7, BLACK),
                        (0, 0, WHITE), (2, 0, WHITE), (4, 0, WHITE), (6, 0, WHITE)]:
            g.cells[g.idx(x, y)] = c
            g.moves.append(g.idx(x, y))
        assert w.play(g.idx(7, 7))
        assert g.winner == BLACK and w.recorded
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["vs"]["easy|free"]["win"] == 1
        w._finish()                                           # 再呼叫也不會重複記
        assert json.loads(path.read_text(encoding="utf-8"))["vs"]["easy|free"]["win"] == 1
        w.undo()                                              # 已經記入戰績:不能悔
        assert g.winner == BLACK

        w.new_game()
        w.hint()
        assert w.hinted and w.hint_at is not None
        g = w.game
        for x, y, c in [(3, 7, BLACK), (4, 7, BLACK), (5, 7, BLACK), (6, 7, BLACK),
                        (0, 0, WHITE), (2, 0, WHITE), (4, 0, WHITE), (6, 0, WHITE)]:
            g.cells[g.idx(x, y)] = c
            g.moves.append(g.idx(x, y))
        w.play(g.idx(7, 7))
        assert json.loads(path.read_text(encoding="utf-8"))["vs"]["easy|free"]["win"] == 1   # 用了提示不算
        assert "提示" in str(w.msg.cget("text"))
    finally:
        w.close()


def test_two_player_mode_and_board_options(tk_root, tmp_path):
    from cmuh_common.gomoku import ui as UI
    w, path = _window(tk_root, tmp_path, opponent="two")
    try:
        assert not w.vs_ai
        def menu() -> list[str]:
            m = w.more.refill()
            return [m.entrycget(i, "label").split("：")[0] for i in range(m.index("end") + 1) if m.type(i) != "separator"]
        assert menu() == ["對手", "怎樣算贏", "棋盤", "棋子", "紀錄", "規則", "全螢幕"]      # 兩人對下時不能選執子
        w.set_option(level="easy")
        assert menu()[:2] == ["對手", "執子"] and not [box for box in w.hits if box[0] > UI.PANEL_X]     # 設定不在畫面上
        w.set_option(level="two")
        assert w.play(0) and w.play(1) and not w.thinking and len(w.game.moves) == 2
        w.undo()
        assert w.game.moves == [0]
        game = w.game
        w.set_theme("mite")
        assert w.game is game                                  # 換棋子的樣子不會丟掉這一局
        w.set_option(rule="exact")
        w.set_option(size=19)
        assert w.game.size == 19 and w.game.rule == "exact"
        assert w.play(w.game.idx(9, 9))
        w.render()
        assert w.cell_at(*w._xy(w.game.idx(3, 4))) == w.game.idx(3, 4)
        assert w.cell_at(-50, 5) is None
        prefs = json.loads(path.read_text(encoding="utf-8"))["prefs"]
        assert prefs["size"] == 19 and prefs["rule"] == "exact" and prefs["theme"] == "mite"
        w.show_records()
    finally:
        w.close()
    assert not w.exists()


def test_leisure_tab_opens_gomoku_once(tk_root, tmp_path, monkeypatch):
    from tkinter import ttk
    from cmuh_common import paths
    from cmuh_common.leisure_tab import build_leisure_tab
    import tkinter as tk
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    frame = ttk.Frame(tk_root)
    page = build_leisure_tab(frame)
    while "gomoku" not in page._tiles:                        # 遊戲在上半頁出來以後才放
        tk_root.update()

    before = set(tk_root.winfo_children())
    page._tiles["gomoku"]._command()
    page._tiles["gomoku"]._command()                          # 第二次只叫到前面,不開第二個
    tops = [c for c in tk_root.winfo_children() if c not in before and isinstance(c, tk.Toplevel)]
    assert len(tops) == 1 and tops[0].title() == "五子棋"
    tops[0].destroy()


def test_hinted_finished_game_can_still_be_undone(tk_root, tmp_path):
    w, path = _window(tk_root, tmp_path, opponent="easy")
    try:
        w.hint()
        g = w.game
        for x, y, c in [(3, 7, BLACK), (4, 7, BLACK), (5, 7, BLACK), (6, 7, BLACK),
                        (0, 0, WHITE), (2, 0, WHITE), (4, 0, WHITE), (6, 0, WHITE)]:
            g.cells[g.idx(x, y)] = c
            g.moves.append(g.idx(x, y))
        w.play(g.idx(7, 7))
        assert g.winner == BLACK and w.settled and not w.recorded
        w.undo()                                       # 沒記入戰績:可以悔棋
        assert g.winner == EMPTY and not g.over and not w.settled
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved.get("vs", {}).get("easy|free") is None   # 戰績沒有變
    finally:
        w.close()


def test_hinted_win_replayed_after_undo_rewards_pet_once(tk_root, tmp_path):
    """外審:用了提示贏 → 悔棋 → 再下同一步贏,桌面寵物只收到一次。"""
    from cmuh_common import fun_events
    got = []

    def _listener(kind, info):
        got.append(kind)
    fun_events.subscribe(_listener)
    w, _path = _window(tk_root, tmp_path, opponent="easy")
    try:
        w.hint()
        g = w.game
        for x, y, c in [(3, 7, BLACK), (4, 7, BLACK), (5, 7, BLACK), (6, 7, BLACK),
                        (0, 0, WHITE), (2, 0, WHITE), (4, 0, WHITE), (6, 0, WHITE)]:
            g.cells[g.idx(x, y)] = c
            g.moves.append(g.idx(x, y))
        w.play(g.idx(7, 7))
        assert g.winner == BLACK and got == ["gomoku"]
        w.undo()
        w.play(g.idx(7, 7))
        assert g.winner == BLACK and got == ["gomoku"]
        w.new_game()
        assert w.pet_rewarded is False
    finally:
        fun_events.unsubscribe(_listener)
        w.close()


def test_board_scales_with_window_and_fullscreen(tk_root, tmp_path):
    """使用者 2026-12-08:棋盤太小、要能全螢幕。棋盤跟著視窗放大，點哪裡就下在哪裡。"""
    from cmuh_common.gomoku import ui as UI
    w, _path = _window(tk_root, tmp_path, opponent="two")
    try:
        tk_root.update()
        small = w.s
        w.win.geometry(f"{w.win.winfo_width() + 120}x{w.win.winfo_height() + 90}")
        _pump(tk_root, .4)
        assert w.s > small and w._board[0][0] == round(UI.BOARD * w.s)
        for i in (0, w.game.idx(7, 7), w.game.idx(14, 14)):
            w.click_at(*w._xy(i))
        assert w.game.moves == [0, w.game.idx(7, 7), w.game.idx(14, 14)]
        w.click_at(*w._xy(0))                                  # 已經有子：不會動
        assert len(w.game.moves) == 3
        w.toggle_fullscreen(True)
        tk_root.update()
        assert w.fullscreen
        w.toggle_fullscreen(False)
        tk_root.update()
        assert not w.fullscreen
    finally:
        w.close()


def test_a_smaller_board_forgets_where_the_mouse_was(tk_root, tmp_path):
    w, _path = _window(tk_root, tmp_path, opponent="two")
    try:
        w.set_option(size=19)
        w._point_at(300)
        w.set_option(size=15)
        assert w._ghost is None and not w.cv.find_withtag("ghost")
    finally:
        w.close()


def test_pointing_shows_a_stone_only_where_one_can_go(tk_root, tmp_path):
    from types import SimpleNamespace
    w, _path = _window(tk_root, tmp_path, opponent="two")
    try:
        tk_root.update()

        def at(i):
            x, y = w._xy(i)
            w._motion(SimpleNamespace(x=w.ox + x * w.s, y=w.oy + y * w.s))
            return w.cv.find_withtag("ghost")
        assert len(at(40)) == 1
        w.play(40)
        assert not w.cv.find_withtag("ghost") and not at(40)
        assert len(at(41)) == 1
        w._motion(SimpleNamespace(x=w.ox + 700 * w.s, y=w.oy + 300 * w.s))       # 移到右邊的面板
        assert not w.cv.find_withtag("ghost")
    finally:
        w.close()


def test_bad_saved_choices_fall_back(tk_root, tmp_path):
    from cmuh_common.gomoku import ui
    path = tmp_path / "gomoku_stats.json"
    path.write_text(json.dumps({"prefs": {"opponent": "?", "side": "1", "rule": 3, "size": 17, "theme": None}}), encoding="utf-8")
    w = ui.GomokuWindow(tk_root, stats_path=str(path))
    try:
        assert (w.level, w.human, w.rule, w.size, w.theme_id) == ("easy", BLACK, "free", 15, "wood")
    finally:
        w.close()


def test_the_tally_counts_the_game_that_just_ended(tk_root, tmp_path):
    w, _path = _window(tk_root, tmp_path, opponent="easy")
    try:
        g = w.game
        for x, y, c in [(3, 7, BLACK), (4, 7, BLACK), (5, 7, BLACK), (6, 7, BLACK),
                        (0, 0, WHITE), (2, 0, WHITE), (4, 0, WHITE), (6, 0, WHITE)]:
            g.cells[g.idx(x, y)] = c
            g.moves.append(g.idx(x, y))
        w.play(g.idx(7, 7))
        texts = [w.cv.itemcget(item, "text") for item in w.cv.find_all() if w.cv.type(item) == "text"]
        assert any(text.startswith("贏 1　輸 0") for text in texts)
    finally:
        w.close()
