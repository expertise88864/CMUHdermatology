"""大老二三局一場：剩牌扣分、加碼、收手、對戰紀錄（使用者 2026-12-27）。"""
from __future__ import annotations

import json
import random

import pytest

from cmuh_common import game_feats, game_records, game_saves
from cmuh_common.cards import bigtwo, players, talk
from cmuh_common.cards.deck import Card
from cmuh_common.cards.match import Match, points


def _game(sizes, turn=0, last=None):
    """四家各拿幾張；內容不重要的時候用。"""
    pack = [Card(r, s) for r in range(1, 14) for s in range(4)]
    hands = [[pack.pop() for _ in range(n)] for n in sizes]
    game = bigtwo.Game(random.Random(1))
    game.hands, game.turn, game.first, game.last = hands, turn, False, last
    return game


# ── 計分 ──
def test_leftover_cards_cost_more_when_there_are_many():
    assert [points(n) for n in (0, 1, 7, 8, 9, 10, 13)] == [0, 1, 7, 16, 18, 30, 39]


def test_the_winner_gets_what_the_others_lose():
    game, match = _game((0, 3, 8, 10)), Match()
    game.winner = 0
    match.settle(game)
    match.settle(game)                                              # 重畫時再叫一次也只記一次
    assert match.changes == [49, -3, -16, -30] == match.score and not match.over


def test_the_last_hand_counts_double_and_never_more_than_four_times():
    match = Match()
    game = _game((9, 9, 9, 9))
    assert match.raise_stakes(game, 0) and match.times == 2
    assert not match.raise_stakes(game, 0)                          # 一場一次
    game.turn = 1
    assert match.raise_stakes(game, 1) and match.times == 4
    game.turn = 2
    assert not match.can_raise(game, 2)                             # 到頂了
    match.changes = [0] * 4
    match.next_hand()
    match.changes = [0] * 4
    match.next_hand()
    assert match.number == 3 and match.times == 2 and match.can_raise(game, 2) and not match.can_raise(_game((9, 9, 4, 9), 2), 2)
    assert match.raise_stakes(game, 2) and match.times == 4


# ── 收手 ──
def test_folding_pays_the_old_price_and_skips_the_player():
    game, match = _game((9, 5, 9, 9), turn=1), Match()
    assert match.raise_stakes(game, 1)
    game.last, game.turn = ([Card(3, 1)], 1, ("single", 1)), 2
    assert match.can_fold(game, 2) and match.price(game, 2) == 18
    assert match.fold(game, 2) and game.turn == 3 and match.paid == {2: 18}
    match.acted(3)
    game.turn = 3
    assert not match.can_fold(game, 3)                              # 已經跟了，不能反悔
    assert game.pass_turn(3) and game.turn == 0
    assert game.pass_turn(0) and game.turn == 1 and game.last is None          # 收手的人不算在內，輪回出牌的人
    game.hands[1], game.winner = [], 1
    match.settle(game)
    assert match.changes == [-36, 90, -18, -36] and sum(match.score) == 0


def test_the_hand_ends_when_everyone_else_folds():
    game = _game((9, 5, 9, 9), turn=2, last=([Card(3, 1)], 1, ("single", 1)))
    game.fold(2)
    game.fold(3)
    assert not game.over and game.turn == 0
    game.fold(0)
    assert game.winner == 1


def test_a_fold_that_closes_the_trick_gives_the_lead_back():
    game = _game((9, 5, 9, 9), turn=0, last=([Card(3, 1)], 1, ("single", 1)))
    game.fold(0)
    assert game.turn == 1 and game.last is None


# ── 牌友 ──
def test_whole_matches_finish_and_the_scores_cancel_out():
    raises, folds = set(), 0
    for seed in range(12):
        match, rng = Match(), random.Random(seed)
        while True:
            game = bigtwo.Game(random.Random(seed * 7 + match.number))
            for _ in range(600):
                if game.over:
                    break
                p = game.turn
                assert p not in game.out
                what = players.stakes(match, game, p) if p else ""
                if what == "raise":
                    assert match.raise_stakes(game, p)
                    raises.add(p)
                elif what == "fold":
                    assert match.fold(game, p)
                    folds += 1
                    continue
                players.move(game, p, "normal", rng)
                match.acted(p)
            assert game.over
            match.settle(game)
            assert sum(match.score) == 0
            if match.over:
                break
            match.next_hand()
        assert match.number == 3 and len(match.raised) <= 4
    assert len(raises) >= 2 and folds                               # 真的有人加碼、有人收手


def test_the_hasty_one_waits_until_few_cards_are_left():
    match = Match()
    assert players.FRIENDS[0].name == "阿急"
    assert players.stakes(match, _game((9, 9, 9, 9), turn=1), 1) == ""


@pytest.mark.parametrize("p", (1, 2, 3))
def test_every_friend_has_something_to_say(p):
    name = players.FRIENDS[p - 1].name
    assert all(talk.LINES[name].get(what) for what in ("raise", "fold", "big", "win", "last", "lost", "beaten", "block", "ahead", "behind"))


# ── 視窗 ──
def _window(tk_root, tmp_path, seed=5):
    from cmuh_common.cards import ui
    return ui.CardTableWindow(tk_root, game_id="bigtwo", records_path=str(tmp_path / game_records.GENERIC_FILE), rng=random.Random(seed))


def _finish_hand(w, winner):
    """直接跳到這一局打完。"""
    w._cancel()
    w.game.hands[winner] = []
    w.game.winner = winner
    w.render()


def test_three_hands_then_one_result(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        path = tmp_path / game_records.GENERIC_FILE
        for number in (1, 2, 3):
            assert w.match.number == number
            _finish_hand(w, 0)
            if number < 3:
                assert not path.exists()                            # 一場才記一次
                w.play_selected()                                   # Enter 接著打
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["bigtwo"]["win"] == 1 and {n: r["win"] for n, r in data["friends"].items()} == {"阿急": 1, "老穩": 1, "小算": 1}
        assert game_records.met(str(path))["阿急"] == (1, 0)
        w.render()
        assert json.loads(path.read_text(encoding="utf-8")) == data
        first = w.match
        w.play_selected()
        assert w.match is not first and w.match.number == 1 and not w.game.over
    finally:
        w.close()


def test_putting_it_away_between_hands_keeps_the_score(tk_root, tmp_path):
    saves = str(tmp_path / "saves.json")
    w = _window(tk_root, tmp_path)
    try:
        w.keep_progress(saves)
        w.touch()
        _finish_hand(w, 0)
        score = list(w.match.score)
        w.hide()
        (_slot, row), = game_saves.saved(saves)
        assert row["note"] == f"第 1 局，你 {score[0]:+d} 分"
    finally:
        w.close()
    again = _window(tk_root, tmp_path, seed=9)
    try:
        again.keep_progress(saves)
        assert again.match.score == score and again.game.over and not again.match.over
        again.play_selected()
        assert again.match.number == 2 and again.match.score == score
    finally:
        again.close()


def test_a_single_game_saved_by_the_old_version_still_opens(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        state = {"game": game_saves.pack(w.game)}
        del state["game"]["fields"]["out"]
        w.restore(state)
        assert w.game.out == set() and w.match is not None
    finally:
        w.close()


def test_with_nothing_to_play_the_turn_passes_by_itself(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        def stuck():
            w._cancel()
            w.game = _game((2, 9, 9, 9), last=([Card(2, 3)], 3, bigtwo.classify([Card(2, 3)])))
            w.game.hands[0] = [Card(3, 0), Card(4, 0)]
            w.render()
        stuck()
        assert "幫你過" in w.msg.cget("text")
        w._pass_for_you()
        assert w.game.log[-1] == (0, None)
        w._set_pass("ask")
        stuck()
        assert not w._must_pass() and "幫你過" not in w.msg.cget("text")
    finally:
        w.close()


def test_you_are_asked_before_passing_when_you_may_fold(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        w._cancel()
        w.game = _game((11, 9, 9, 9), turn=3)
        assert w.match.raise_stakes(w.game, 3)
        w.game.last, w.game.turn = ([Card(2, 3)], 3, bigtwo.classify([Card(2, 3)])), 0
        w.render()
        assert "收手" in w.msg.cget("text") and not w._must_pass()
        w.rounds.fold()
        assert w.match.paid == {0: 33} and w.game.turn == 1 and 0 in w.game.out
    finally:
        w.close()


def test_the_menu_switches_to_single_games(tk_root, tmp_path):
    w = _window(tk_root, tmp_path)
    try:
        menu = w.more.refill()
        labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) != "separator"]
        assert labels == ["新的一場", "規則", "全螢幕", "牌友：普通", "打法：三局一場", "沒有牌能壓時：自動過"]
        w._set_mode("single")
        assert w.match is None and w.game.turn in range(4)
    finally:
        w.close()
    again = _window(tk_root, tmp_path)
    try:
        assert again.match is None                                  # 記得上次選的
    finally:
        again.close()


def test_the_two_new_feats(tmp_path):
    from types import SimpleNamespace
    match = Match()
    match.number, match.before, match.changes, match.score = 3, [-9, 3, 3, 3], [40, -10, -10, -20], [31, -7, -7, -17]
    tests = {f.id: f.test for f in game_feats.FEATS}
    window = SimpleNamespace(match=match)
    assert tests["bigtwo_turn"](window, "win") and not tests["bigtwo_fold"](window, "win")
    match.before, match.saved = [5, -5, 0, 0], 12
    assert not tests["bigtwo_turn"](window, "win") and tests["bigtwo_fold"](window, "win")
    assert not tests["bigtwo_turn"](SimpleNamespace(match=None), "win")
