# -*- coding: utf-8 -*-
"""跳棋(使用者 2026-12-10:小遊戲新增跳棋,要精緻細緻度高,勝負要有動態畫面)。"""
import json
import os
import random
import threading
import time
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.tablegames import checkers as ck  # noqa: E402


def _empty(n=2):
    g = ck.Game(n, rng=random.Random(1))
    g.board = [-1] * len(ck.CELLS)
    return g


def _at(*cube):
    return ck.INDEX[cube]


def test_star_board_has_121_holes_and_six_corners_of_ten():
    assert len(ck.CELLS) == 121
    assert all(len(c) == 10 for c in ck.CORNERS.values())
    assert len(set().union(*ck.CORNERS.values())) == 60          # 六個角不重疊,中間六角形 61 洞
    for i, ns in enumerate(ck.NEIGHBORS):                          # 相鄰是雙向的
        for d, n in enumerate(ns):
            if n >= 0:
                assert ck.NEIGHBORS[n][(d + 3) % 6] == i


def test_setup_two_and_three_players():
    g = ck.Game(2)
    assert [g.board.count(s) for s in (0, 1)] == [10, 10]
    assert g.players[0].target == ck.CORNERS[g.players[1].home]   # 兩人:對面
    g = ck.Game(3)
    assert [g.board.count(s) for s in (0, 1, 2)] == [10, 10, 10]
    for p in g.players:                                            # 三人:終點都是空的角
        assert all(g.board[i] < 0 for i in p.target)
    assert g.turn == 0 and g.players[0].human


def test_steps_and_chain_jumps_over_any_marble():
    g = _empty()
    a = _at(0, 0, 0)
    g.board[a] = 0
    g.board[_at(0, 1, -1)] = 1                                     # 別人的彈珠也能跳
    g.board[_at(0, 3, -3)] = 0                                     # 再跳一次
    mv = ck.moves_from(g.board, a)
    assert _at(1, -1, 0) in mv and mv[_at(1, -1, 0)] == [a, _at(1, -1, 0)]     # 走一格
    two = _at(0, 2, -2)
    four = _at(0, 4, -4)
    assert mv[two] == [a, two] and mv[four] == [a, two, four]                 # 連跳的路線
    assert _at(0, 1, -1) not in mv                                             # 不能走到有子的洞
    g.board[_at(0, 4, -4)] = 1                                                 # 後面被擋就停
    assert four not in ck.moves_from(g.board, a)
    g.board = [-1] * len(ck.CELLS)
    g.board[a] = 0
    assert all(len(p) == 2 for p in ck.moves_from(g.board, a).values())       # 旁邊沒子:只能走一格


def test_play_undo_and_illegal_moves():
    g = ck.Game(2, rng=random.Random(3))
    frm, to, _p = g.moves()[0]
    assert g.play(frm, frm) is None and g.play(next(i for i, v in enumerate(g.board) if v == 1), to) is None
    assert g.play(frm, to) is not None and g.turn == 1
    assert g.undo() and g.turn == 0 and g.board[frm] == 0 and g.board[to] == -1


def test_arriving_home_wins_and_blocking_does_not_stop_it():
    g = _empty()
    p = g.players[0]
    tgt = sorted(p.target, key=lambda i: -p.progress(i))
    for i in tgt[:9]:
        g.board[i] = 0
    g.board[tgt[9]] = 1                                            # 對手留一顆在你的終點(故意堵)
    assert g.finished(0)                                           # 防堵規則:滿了而且有你的 → 到家
    g.board[tgt[0]] = 1
    for i in tgt:
        if g.board[i] == 0:
            g.board[i] = 1
    assert not g.finished(0)                                       # 一顆都沒有你的:不算
    g = _empty()
    for i in tgt[:9]:
        g.board[i] = 0
    last = tgt[9]
    frm = next(n for n in ck.NEIGHBORS[last] if n >= 0 and n not in p.target)
    g.board[frm] = 0
    g.board[next(i for i in range(len(ck.CELLS)) if g.board[i] < 0 and i not in p.target and i != frm)] = 1
    assert g.play(frm, last) and g.over and g.winner == 0


def test_turn_limit_is_a_draw():
    g = ck.Game(2, rng=random.Random(2))
    g.history = [(0, 0, 0, [])] * (ck.MAX_TURNS * 2 - 1)
    g.play(*g.moves()[0][:2])
    assert g.over and g.drawn and g.winner is None


@pytest.mark.parametrize("n", [2, 3])
@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_computer_games_always_finish_with_a_winner(n, level):
    for seed in range(3):
        g = ck.Game(n, level, random.Random(seed))
        while not g.over:
            mv = g.suggest()
            assert mv is not None and g.play(*mv) is not None
        assert g.winner is not None, (n, level, seed)


def test_harder_levels_are_stronger():
    def duel(a, b, games=8):
        w = 0
        for s in range(games):
            g = ck.Game(2, "normal", random.Random(s))
            first = s % 2
            while not g.over:
                g.level = a if g.turn == first else b
                g.play(*g.suggest())
            w += g.winner == first
        return w
    assert duel("normal", "easy") >= 7


def test_records_list_and_leisure_button_include_checkers():
    from cmuh_common import game_records
    assert game_records.GENERIC_GAMES["checkers"] == "跳棋"


# ── 畫面 ──
def test_art_draws_a_star_board_and_glass_marbles():
    pytest.importorskip("PIL")
    from cmuh_common.tablegames import checkers_art as art
    g = ck.Game(3)
    img = art.board(30, tuple((p.home, p.color) for p in g.players))
    assert img is not None and img.size == art.board_size(30) and img.mode == "RGBA"
    cx, cy = img.width // 2, img.height // 2
    assert img.getpixel((cx, cy))[3] == 255 and img.getpixel((2, 2))[3] == 0      # 星形之外透明
    for mode in ("plain", "glow", "ghost"):
        m = art.marble("ruby", 40, mode)
        assert m is not None and m.width > 40
    plain, ghost = art.marble("sapphire", 40), art.marble("sapphire", 40, "ghost")
    c = plain.width // 2
    assert ghost.getpixel((ghost.width // 2, ghost.width // 2))[3] < plain.getpixel((c, c))[3]


def _window(tk_root, tmp_path, seed=3):
    from cmuh_common.tablegames.checkers_ui import CheckersWindow
    return CheckersWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(seed))


def test_window_select_shows_targets_and_moves_with_animation(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        g = w.game
        frm = next(i for i, v in enumerate(g.board) if v == 0 and ck.moves_from(g.board, i))
        w.click_hole(frm)
        assert w.sel == frm
        to = next(iter(ck.moves_from(g.board, frm)))
        w.click_hole(to)
        assert w.anim is not None and w.anim["to"] == to and g.board[to] == 0   # 規則上已經走了,畫面在跳
        assert w.cv.find_withtag("mover")
        w.click_hole(frm)                                         # 動畫中點擊不理
        w.finish_animations()
        assert w.anim is None and g.turn == 0 and len(g.history) == 2           # 電腦也走了一步
    finally:
        w.close()


def test_window_undo_hint_and_options(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        g = w.game
        w._move(*g.suggest("normal"))
        w.finish_animations()
        assert len(g.history) == 2
        w.undo()
        assert not g.history and g.turn == 0
        w.hint()
        assert w.hinted and w.hint_mv and w.sel == w.hint_mv[0]
        w.set_option(players=3, level="easy")
        assert len(w.game.players) == 3 and w.game.level == "easy" and not w.hinted
    finally:
        w.close()


def test_window_full_game_waves_then_records_and_shows_result(tk_root, tmp_path):
    w = _window(tk_root, tmp_path, seed=5)
    try:
        g = w.game
        for _ in range(800):
            w.finish_animations()
            if g.over:
                break
            if g.turn == 0:
                w._move(*g.suggest("normal"))
        w.finish_animations()
        assert g.over and w.recorded and w.wave is None
        row = json.load(open(tmp_path / "r.json", encoding="utf-8"))["checkers"]
        res = "win" if g.winner == 0 else "loss"
        assert row[res] == 1
        assert w.fx.state is not None or w.fx.pending                         # 勝負演出
        w.new_game()
        assert not w.recorded and not w.game.history
    finally:
        w.close()


def test_hinted_game_is_not_recorded(tk_root, tmp_path):
    w = _window(tk_root, tmp_path, seed=6)
    try:
        g = w.game
        w.hint()
        for _ in range(800):
            w.finish_animations()
            if g.over:
                break
            if g.turn == 0:
                w._move(*g.suggest("normal"))
        w.finish_animations()
        assert g.over and not os.path.exists(tmp_path / "r.json")
    finally:
        w.close()


# ── 外審第 1 輪 ──
def test_opponent_filling_your_last_target_hole_makes_you_win():
    g = _empty()
    p = g.players[0]
    tgt = sorted(p.target, key=lambda i: -p.progress(i))
    for i in tgt[:9]:
        g.board[i] = 0
    last = tgt[9]
    frm = next(n for n in ck.NEIGHBORS[last] if n >= 0 and n not in p.target)
    g.board[frm] = 1
    g.board[next(i for i in range(len(ck.CELLS)) if g.board[i] < 0 and i not in p.target)] = 0
    g.turn = 1
    assert g.play(frm, last) and g.over and g.winner == 0         # 藍把紅的終點塞滿:紅到家


def _near_win(w):
    """讓你的終點差一步:回傳 (起點, 終點)。"""
    g = w.game
    g.board = [-1] * len(ck.CELLS)
    p = g.players[0]
    tgt = sorted(p.target, key=lambda i: -p.progress(i))
    for i in tgt[:9]:
        g.board[i] = 0
    frm = next(n for n in ck.NEIGHBORS[tgt[9]] if n >= 0 and n not in p.target)
    g.board[frm] = 0
    for i in sorted(ck.CORNERS[g.players[0].home])[:10]:       # 電腦的彈珠放在你出發的角(它的終點),不碰你的終點
        g.board[i] = 1
    g.turn = 0
    return frm, tgt[9]


@pytest.mark.parametrize("how", ["new_game", "close"])
def test_winning_move_is_recorded_even_if_you_leave_during_the_celebration(tk_root, tmp_path, how):
    w = _window(tk_root, tmp_path)
    frm, to = _near_win(w)
    w.click_hole(frm)
    w.click_hole(to)
    assert w.anim is not None                                     # 還在跳
    getattr(w, how)()
    row = json.load(open(tmp_path / "r.json", encoding="utf-8"))["checkers"]
    assert row["win"] == 1
    if how == "new_game":
        w.close()


def test_big_fullscreen_board_caps_the_working_image(monkeypatch):
    pytest.importorskip("PIL")
    from cmuh_common.tablegames import checkers_art as art
    seen = {}
    real = art.cardart._wood

    def spy(w, h, *a, **k):
        seen["px"] = max(seen.get("px", 0), w * h)
        return real(w, h, *a, **k)
    monkeypatch.setattr(art.cardart, "_wood", spy)
    for gap in (30, 100, 150):                                    # 150:5K 全螢幕,棋盤本身就超過上限(外審第 2 輪)
        seen.clear()
        img = art.board(gap, ((ck.SEATS[2][0], "ruby"), (ck.SEATS[2][1], "sapphire")))
        assert img is not None and img.size == art.board_size(gap)
        assert seen["px"] <= art.MAX_WORK, gap                    # 每一層工作圖都在上限內


def test_celebration_also_moves_the_tk_fallback_marbles(tk_root, tmp_path, monkeypatch):
    from cmuh_common.tablegames import checkers_ui
    monkeypatch.setattr(checkers_ui.art, "marble", lambda *a, **k: None)
    monkeypatch.setattr(checkers_ui.CheckersWindow, "_draw_board", lambda self, *a: False)
    w = _window(tk_root, tmp_path)
    try:
        frm, to = _near_win(w)
        w._move(frm, to)
        w.anim["k"] = len(w.anim["segs"]) - 1
        w.anim["t0"] = -1e12
        w._tick()                                                  # 落地,開始慶祝
        assert w.wave is not None
        first = w.wave["order"][0]
        y0 = w.cv.coords(w.cv.find_withtag(f"wave{first}")[0])[1]
        w.wave["t0"] -= 200                                        # 跳到第一顆彈起的時間
        w._wave_tick()
        y1 = w.cv.coords(w.cv.find_withtag(f"wave{first}")[0])[1]
        assert y1 < y0
    finally:
        w.close()


def test_the_hard_level_thinks_in_the_background_and_undo_drops_it(tk_root, tmp_path, monkeypatch):
    from cmuh_common.tablegames.checkers_ui import CheckersWindow
    looked, suggest = threading.Event(), ck.Game.suggest
    monkeypatch.setattr(ck.Game, "suggest", lambda self, *a: (looked.wait(20), suggest(self, *a))[1])     # 開局想得很快：等看過再讓它想好
    w = CheckersWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    try:
        w.set_option(level="hard")
        before = list(w.game.board)
        w.hint()
        assert w._thought is not None and w.hint_mv is None and w.hinted
        w.game.play(*w.game.moves()[0][:2])
        w.undo()
        assert w._thought is None and w.game.board == before
        looked.set()
        w.hint()
        end = time.monotonic() + 20
        while w.hint_mv is None and time.monotonic() < end:
            w.win.update()
        assert w.hint_mv in [m[:2] for m in w.game.moves()] and w.game.board == before
    finally:
        looked.set()
        w.close()


def test_a_long_jump_turns_and_can_pass_over_the_starting_hole():
    """連跳可以轉彎；自己離開的那個洞是空的，經過它旁邊時不能拿它當跳板。"""
    g = _empty()
    start = ck.INDEX[(0, 0, 0)]
    g.board[start] = 0
    for cell in ((1, -1, 0), (3, -2, -1)):
        g.board[ck.INDEX[cell]] = 1
    reach = ck.moves_from(g.board, start)
    first, second = ck.INDEX[(2, -2, 0)], ck.INDEX[(4, -2, -2)]
    assert reach[first] == [start, first] and reach[second] == [start, first, second]
    g.board[ck.INDEX[(2, -2, 0)]] = 1                              # 落點有子：整條路都不通
    assert first not in ck.moves_from(g.board, start) and second not in ck.moves_from(g.board, start)
