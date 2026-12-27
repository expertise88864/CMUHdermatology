"""牌友真的不一樣、不偷看、說話不吵人；看牌路、回顧、出牌的動作、不用乾等（使用者 2026-12-27）。"""
from __future__ import annotations

import copy
import random
import time

import pytest

from cmuh_common import game_fx, game_records
from cmuh_common.cards import bigtwo, players, turning
from cmuh_common.cards.deck import Card
from cmuh_common.cards.match import Match
from cmuh_common.cards.talk import LINES, QUIET, Talk
from cmuh_common.tablegames import bridge as br, mahjong as mj, mahjong_ai as ai, mahjong_read as read

NAMES = ("你", *(f.name for f in players.FRIENDS))


def C(text):
    return Card({"A": 1, "J": 11, "Q": 12, "K": 13}.get(text[1:]) or int(text[1:]), "♣♦♥♠".index(text[0]))


# ── 牌友的個性 ──
@pytest.mark.parametrize("level", ["normal", "hard"])
def test_the_three_friends_choose_differently_at_big_two(level):
    asked = differ = 0
    for seed in range(14):
        game, rng = bigtwo.Game(random.Random(seed)), random.Random(seed)
        while not game.over:
            p = game.turn
            if game.options(p):
                picks = {repr(players._pick(game, p, level, random.Random(1), friend)) for friend in players.FRIENDS}
                asked, differ = asked + 1, differ + (len(picks) > 1)
            players.move(game, p, level, rng)
    assert asked > 200 and differ / asked > .12                     # 量很多局大約是 23%、17%


def _step(game, level):
    """電腦走一步。"""
    if game.phase == "claim":
        game.resolve_claims({p: ai.claim(game, p, level) for p in range(4) if p != game.last_discard[0]})
        return
    kind, *tile = ai.turn(game, game.turn, level)
    {"win": game.declare_self_win, "kong": game.self_kong, "discard": game.discard}[kind](game.turn, *tile)


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_the_three_friends_choose_differently_at_mahjong(level, monkeypatch):
    real, asked, differ = ai.style, 0, 0
    for seed in range(7):
        game = mj.Game(random.Random(seed), seed % 4)
        while not game.over:
            who = [game.turn] if game.phase == "discard" else [p for p in range(4) if game.claim_options(p)]
            for p in who:
                picks = set()
                for friend in (1, 2, 3):
                    monkeypatch.setattr(ai, "style", lambda _p, lv, friend=friend: real(friend, lv))
                    picks.add(repr(ai.turn(game, p, level) if game.phase == "discard" else ai.claim(game, p, level)))
                monkeypatch.setattr(ai, "style", real)
                asked, differ = asked + 1, differ + (len(picks) > 1)
            _step(game, level)
    assert asked > 200 and differ / asked > .12                     # 量很多局大約是 30%、19%


def test_the_calculating_one_goes_for_one_suit():
    game = mj.Game(random.Random(1), dealer=0)
    game.hands[3] = [0, 1, 2, 4, 5, 6, 7, 7, 8, 8, 10, 14, 19, 27, 27, 31, 31]
    assert ai.discard(game, 3, "hard") in (10, 14, 19) and ai._flush(game, 3, 3) == 0
    game.last_discard, game.phase = (2, 15), "claim"
    game.hands[3] = [0, 1, 2, 4, 5, 6, 7, 7, 8, 8, 13, 14, 27, 27, 31, 31]
    assert ai.claim(game, 3, "hard") is None                        # 別門的不吃


def test_big_two_friends_never_look_at_hidden_cards():
    rng, looked = random.Random(5), 0
    for seed in range(8):
        game, match = bigtwo.Game(random.Random(seed)), Match()
        while not game.over:
            p, level = game.turn, rng.choice(("normal", "hard"))
            other = copy.deepcopy(game)
            pool = [c for q in range(4) if q != p for c in game.hands[q]]
            rng.shuffle(pool)
            for q in range(4):
                if q != p:
                    other.hands[q] = [pool.pop() for _ in game.hands[q]]
            for friend in (*players.FRIENDS, players._NOBODY):
                assert players._pick(game, p, level, random.Random(1), friend) == players._pick(other, p, level, random.Random(1), friend)
            assert players.stakes(match, game, p) == players.stakes(match, other, p)
            looked += 1
            players.move(game, p, level, rng)
    assert looked > 200


def test_mahjong_friends_and_the_warnings_never_look_at_hidden_tiles():
    rng, looked = random.Random(5), 0
    for seed in range(6):
        game = mj.Game(random.Random(seed), seed % 4)
        while not game.over:
            who = [game.turn] if game.phase == "discard" else [p for p in range(4) if p != game.last_discard[0]]
            for p in who:
                other = copy.deepcopy(game)
                pool = [t for q in range(4) if q != p for t in game.hands[q]] + game.wall
                rng.shuffle(pool)
                for q in range(4):
                    if q != p:
                        other.hands[q] = [pool.pop() for _ in game.hands[q]]
                other.wall = pool
                for level in ai.LEVELS:
                    think = ai.turn if game.phase == "discard" else ai.claim
                    assert think(game, p, level) == think(other, p, level)
                assert read.warning(game, p) == read.warning(other, p) and read.judge(game, p, 4, 2) == read.judge(other, p, 4, 2)
                looked += 1
            _step(game, "normal")
    assert looked > 200


def test_hints_are_always_legal():
    for seed in range(10):
        game, rng = bigtwo.Game(random.Random(seed)), random.Random(seed)
        while not game.over:
            if game.turn == 0:
                for level in ("normal", "hard"):
                    cards = players.advice(game, level)
                    assert game.can_pass(0) if cards is None else game.legal(0, cards)
            players.move(game, game.turn, "normal", rng)
    for seed in range(5):
        tiles = mj.Game(random.Random(seed), 0)
        while not tiles.over:
            if tiles.phase == "discard" and tiles.turn == 0:
                tile, why = ai.advice(tiles)
                assert why and (tile in tiles.hands[0] if tile is not None else tiles.can_self_win(0) or tiles.self_kongs(0))
            _step(tiles, "normal")
    deal = br.Game(random.Random(3))
    while deal.phase == "bidding":
        call = deal.think_bid(deal.turn)[0]
        assert deal.legal_bid(call) and deal.bid(deal.turn, call)
    for _ in range(20):
        card = deal.clever_card(deal.turn, random.Random(1), 3)[0]
        assert card in deal.legal_cards(deal.turn) and deal.play(deal.turn, card)


def test_the_calculating_one_plays_the_sure_cards_first():
    """小算記得 2 都出過了：♠A 沒有人壓得過，先出它，最後才出小的。"""
    game = bigtwo.Game(random.Random(1))
    game.hands = [[C("♣5")] * 1, [C("♣6"), C("♣7")], [C("♣8"), C("♣9")], [C("♦4"), C("♠A")]]
    game.log = [(0, [C(f"{suit}2")]) for suit in "♣♦♥♠"]
    game.first, game.last, game.turn = False, None, 3
    calculating, hasty = players.FRIENDS[2], players.FRIENDS[0]
    assert players._pick(game, 3, "normal", random.Random(1), calculating) == [C("♠A")]
    game.log = game.log[:3]                                         # ♠2 還在外面
    game.hands[0] = [C("♣5"), C("♣K")]
    assert not players._top(game, 3, [C("♠A")]) and players._pick(game, 3, "normal", random.Random(1), hasty) == [C("♦4")]


# ── 看牌路 ──
def _busy(laid, thrown, hand=(4, 13, 27, 0)):
    """阿急吃碰了 `laid`、打過 `thrown`。"""
    game = mj.Game(random.Random(1), 0)
    game.melds[1], game.discards[1], game.hands[0] = [mj.Meld("pung", [t] * 3) for t in laid], list(thrown), list(hand)
    return game


def test_nobody_is_suspected_at_the_start():
    game = mj.Game(random.Random(1), 0)
    assert read.near(game, 0) == [] and read.warning(game, 0) == "" and read.judge(game, 0, 4, 3) == (read.FAIR, "")


def test_every_tile_gets_one_plain_reason():
    game = _busy((5, 14, 23), (13, 28, 28, 29, 30, 31, 32))
    assert read.near(game, 0) == [1] and read.warning(game, 0) == "阿急已經吃碰 3 組，可能快胡了。"
    assert read.judge(game, 0, 13, 2) == (read.SAFE, "阿急自己打過這張，比較安全。")
    assert read.judge(game, 0, 4, 3)[0] == read.RISKY
    assert read.judge(game, 0, 0, 3)[0] == read.judge(game, 0, 27, 2)[0] == read.FAIR and read.judge(game, 0, 27, 0)[0] == read.SAFE
    risks = [read.risk(game, 0, t, 3) for t in (13, 27, 0, 1, 4)]
    assert risks == sorted(risks) and risks[0] < risks[-1] / 10


def test_a_player_who_only_collects_one_suit_is_noticed():
    game = _busy((9, 12, 15), (0, 3, 20, 22, 5, 28))
    assert read.one_suit(game, 1) == 1 and "吃碰的都是筒子" in read.warning(game, 0)
    assert read.judge(game, 0, 13, 3)[0] == read.RISKY and read.judge(game, 0, 4, 3)[0] == read.FAIR
    assert read.risk(game, 0, 13, 3) > 3 * read.risk(game, 0, 4, 3)
    game.discards[1].append(10)                                     # 自己也打筒子：不算
    assert read.one_suit(game, 1) is None


# ── 回顧 ──
def _log(winner, log, left, out=()):
    game = bigtwo.Game(random.Random(1))
    game.winner, game.log, game.hands, game.out = winner, log, [list(h) for h in left], set(out)
    return game


def test_the_story_says_when_you_could_have_stopped_it():
    log = [(0, [C("♣3")]), (1, [C("♠A")]), (2, None), (3, None), (0, None), (1, [C("♣5"), C("♦5")]), (2, None), (3, None), (0, None), (1, [C("♣9")])]
    game = _log(1, log, [[C("♠2"), C("♥4")], [], [C("♣7")], [C("♣8")]])
    assert turning.look_back(game, NAMES) == "阿急用 ♠A 拿到出牌權，之後連出 2 手，沒有人接。你那時有♠2 可以壓。"
    game.hands[0] = [C("♥4")]
    assert turning.look_back(game, NAMES).endswith("沒有人接。")
    game.hands[0], game.out = [C("♠2")], {0}                        # 收手了：不怪你
    assert "可以壓" not in turning.look_back(game, NAMES)


def test_the_story_of_a_last_card_you_let_through():
    log = [(1, [C("♣A")]), (2, None), (3, None), (0, [C("♣2")]), (1, None), (2, None), (3, None), (0, [C("♣5")]), (1, [C("♣9")])]
    game = _log(1, log, [[C("♣6"), C("♦6"), C("♥8")], [], [C("♣7")], [C("♣8")]])
    assert turning.look_back(game, NAMES) == "你出♣5，阿急剛好接著出完。那時改出一對 6，阿急就接不了。"
    game.hands[0] = [C("♥8")]
    assert turning.look_back(game, NAMES) == "你出♣5，阿急剛好接著出完。"
    assert turning.look_back(_log(1, log, [[], [C("♣9")], [], []], (0, 2, 3)), NAMES) == ""          # 大家都收手


def test_the_story_never_breaks_on_whole_games():
    said = 0
    for seed in range(60):
        game, rng = bigtwo.Game(random.Random(seed)), random.Random(seed)
        while not game.over:
            players.move(game, game.turn, "normal", rng)
        told = turning.look_back(game, NAMES)
        said += bool(told)
        assert len(told) < 60
    assert said > 45


# ── 說話 ──
class _Canvas:
    def bind(self, *_a, **_k):
        pass


class _Host:
    cv = _Canvas()


def test_friends_do_not_chatter():
    talk = Talk(_Host())
    talk.rng = random.Random(1)
    assert talk.say(1, "阿急", "big", .999999) and not talk.say(2, "老穩", "big", .999999)
    for _ in range(QUIET):
        talk.passed()
    assert talk.say(2, "老穩", "big", .999999) and talk.said.keys() == {2}
    assert talk.say(3, "小算", "raise")                              # 要緊的話不用等
    lines = []
    for _ in range(12):
        talk.say(1, "阿急", "big")
        lines.append(talk.said[1])
    assert all(a != b for a, b in zip(lines, lines[1:], strict=False)) and not talk.say(1, "阿急", "沒有這種")


def test_every_line_is_short():
    assert set(LINES) == set(NAMES[1:])
    assert all(0 < len(text) <= 14 for lines in LINES.values() for group in lines.values() for text in group)


# ── 視窗 ──
@pytest.fixture
def bigtwo_window(tk_root, tmp_path):
    from cmuh_common.cards import ui
    w = ui.CardTableWindow(tk_root, game_id="bigtwo", records_path=str(tmp_path / game_records.GENERIC_FILE), rng=random.Random(5))
    w._cancel()
    yield w
    w.close()


@pytest.fixture
def mahjong_window(tk_root, tmp_path):
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    w = MahjongWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(7))
    w.cancel()
    yield w
    w.close()


def _texts(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text" and w.cv.itemcget(i, "state") != "hidden"]


def _moving(w, monkeypatch):
    monkeypatch.setattr(w.cv, "winfo_viewable", lambda: True)
    monkeypatch.setattr(game_fx, "_calm", lambda: False)


def _your_lead(w):
    g = w.game
    g.hands, g.turn, g.first, g.last, g.log = [[C("♣4"), C("♦9"), C("♠K")], [C("♣5")], [C("♣6"), C("♣7")], [C("♣8"), C("♣10")]], 0, False, None, []


def test_your_card_flies_from_your_hand_and_ends_in_its_place(bigtwo_window, monkeypatch):
    w = bigtwo_window
    _your_lead(w)
    w.render()
    w.flight._motion.stop()
    _moving(w, monkeypatch)
    w.render()
    assert not w.flight.moving                                      # 沒有東西換位置就不動
    was = w.flight._was[C("♦9")]
    w.selected = {C("♦9")}
    w.play_selected()
    w._cancel()
    move = next(move for move in w.flight.moves if move.key == C("♦9"))
    assert move.spot.flies and move.shade is not None
    assert (move.spot.x + move.dx / w.s, move.spot.y + move.dy / w.s) == pytest.approx(was, abs=.5)
    assert {move.key for move in w.flight.moves} >= {C("♣4"), C("♠K")}                      # 剩下的牌靠攏
    end = time.monotonic() + 5
    while w.flight.moving and time.monotonic() < end:
        w.win.update()
        time.sleep(.01)
        w._cancel()
    assert not w.flight.moving and not w.cv.find_withtag(move.shade)
    spot = w.cv.coords("table9-1")
    assert spot == pytest.approx([w.ox + move.spot.x * w.s, w.oy + move.spot.y * w.s], abs=1)


def test_a_group_of_cards_lands_in_time_and_still_computers_do_not_animate(bigtwo_window, monkeypatch):
    from cmuh_common.cards import flight
    w = bigtwo_window
    _moving(w, monkeypatch)
    fly = w.flight
    fly.begin("一局")
    for k in range(13):
        fly.put(k, f"x{k}", 100 + k, 100, 50, 70, start=(400, 400), flies=True)
    fly.land()
    assert len(fly.moves) == 13 and max(move.spot.wait for move in fly.moves) <= flight.STAGGER_MOST_MS
    monkeypatch.setattr(game_fx, "_calm", lambda: True)
    fly.begin("一局")
    fly.put(0, "x0", 300, 300, 50, 70, flies=True)
    fly.land()
    assert not fly.moving and not fly.moves


def test_closing_the_window_stops_the_flight(tk_root, tmp_path, monkeypatch):
    from cmuh_common.cards import ui
    w = ui.CardTableWindow(tk_root, game_id="sevens", records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    _moving(w, monkeypatch)
    w.deal()
    job = w.flight._motion._job
    assert job and job in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))
    w.close()
    assert not w.flight.moving and job not in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))


def test_the_last_hand_says_what_going_out_is_worth(bigtwo_window):
    w = bigtwo_window
    _your_lead(w)
    m = w.match
    m.number, m.score = 3, [-9, 9, 0, 0]
    w.render()
    assert w.rounds.worth() == (10, "還差第一名 6 分")               # (1+2+2)×2；阿急 9−2＝7，你 1
    assert "你先出完：+10 分" in _texts(w) and "最後一局，加倍　落後阿急 18 分" in _texts(w)
    m.score = [0, 5, -2, -3]
    assert w.rounds.worth()[1] == "就反超第一"
    m.score = [6, 1, -3, -4]
    assert w.rounds.worth()[1] == "守住第一"
    w.game.hands = [[C("♣4")] * 9 for _ in range(4)]
    w.render()
    assert not any("先出完" in text for text in _texts(w))           # 才剛開始：不用說


def test_one_card_left_is_pointed_out(bigtwo_window):
    w = bigtwo_window
    _your_lead(w)
    w.render()
    assert "阿急剩一張" in w.msg.cget("text")
    w.game.last = ([C("♣3"), C("♦3")], 3, bigtwo.classify([C("♣3"), C("♦3")]))
    w.game.hands[0] = [C("♣4"), C("♦4"), C("♠K")]
    w.render()
    assert "剩一張" not in w.msg.cget("text")                        # 桌上是對子，一張接不了


def test_a_click_on_the_table_does_not_wait_for_a_friend(bigtwo_window):
    w = bigtwo_window
    _your_lead(w)
    w.game.turn = 1
    w.render()
    w._schedule_ai()
    before = len(w.game.log)
    w._click(type("E", (), {"x": w.ox + 480 * w.s, "y": w.oy + 180 * w.s}))
    assert len(w.game.log) == before + 1
    w._cancel()
    w.game.turn = 0
    w.game.winner = None
    w._click(type("E", (), {"x": w.ox + 480 * w.s, "y": w.oy + 180 * w.s}))
    assert len(w.game.log) == before + 1                            # 輪到你就不會幫你出


def test_the_rest_of_sevens_can_play_itself(tk_root, tmp_path):
    from cmuh_common.cards import sevens, ui
    w = ui.CardTableWindow(tk_root, game_id="sevens", records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    try:
        w._cancel()
        g = w.game = sevens.Game(random.Random(1))
        g.first, g.rows = False, {3: [7, 7]}
        g.hands = [[C("♣2"), C("♣3"), C("♦K")], [C("♣9")], [C("♣10")], [C("♥2")]]
        g.turn = 0
        w.render()
        assert w.nearly_done() and "剩下的自動打完" in _texts(w)
        w.finish_hand()
        end = time.monotonic() + 10
        while not g.over and time.monotonic() < end:
            w.win.update()
            time.sleep(.005)
        assert g.over and sorted(g.covered[0]) == sorted([C("♣2"), C("♣3"), C("♦K")])
        w.new_game()
        assert not w._rush
    finally:
        w.close()


def test_tiles_that_look_safe_are_marked_and_every_tile_explains_itself(mahjong_window):
    w = mahjong_window
    w.game = g = _busy((5, 14, 23), (13, 28, 28, 29, 30, 31, 32), (0, 1, 4, 9, 12, 13, 15, 18, 20, 22, 24, 26, 27, 28, 30, 31, 33))
    g.turn, g.phase, g.last_drawn = 0, "discard", None
    w.render()
    lines = [i for i in w.cv.find_all() if w.cv.type(i) == "line" and w.cv.itemcget(i, "fill") == "#e8efe9"]
    known = ai.seen(g, 0)
    assert len(lines) == sum(read.judge(g, 0, t, 4 - known[t])[0] == read.SAFE for t in g.hands[0]) >= 3
    assert "可能快胡了" in w._your_turn() and "白線" in w._your_turn() and any("可能快胡" in text for text in _texts(w))
    box = next(box for box, mark in w.hover._marks.items() if mark[2] == "wait4")
    w.hover._at = (box[0] + box[2]) / 2 * w.s + w.ox, (box[1] + box[3]) / 2 * w.s + w.oy
    w.hover.again()
    assert read.judge(g, 0, 4, 4 - known[4])[1] in _texts(w)
    w._set_warn("off")
    assert w._your_turn() == "輪到你：點一張手牌打出去。" and not any("可能快胡" in text for text in _texts(w))


def test_only_the_hasty_one_lets_slip_that_he_is_ready(mahjong_window):
    w = mahjong_window
    g, waiting = w.game, [0, 1, 2, 3, 4, 5, 9, 10, 11, 18, 19, 20, 21, 22, 24, 24]
    for p, says in ((1, True), (2, False), (3, False)):
        w.talk.clear()
        w._told_ready, w.talk.rng = False, random.Random(3)
        w.talk.rng.random = lambda: 0.0
        g.hands[p] = list(waiting)
        w._chat(p, 30)
        assert bool(w.talk.said) is says
        if says:
            assert w.talk.said[p] in LINES["阿急"]["ready"]
    w.talk.clear()
    w._told_ready = False
    g.hands[1] = [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 28, 29, 30, 31, 32, 33]                    # 還早：不會亂說
    w._chat(1, 30)
    assert not w.talk.said


def test_the_end_of_a_hand_shows_what_everyone_was_waiting_for(mahjong_window):
    w = mahjong_window
    g = w.game
    g.melds, g.discards = [[] for _ in range(4)], [[] for _ in range(4)]
    waiting = [0, 1, 2, 3, 4, 5, 9, 10, 11, 18, 19, 20, 21, 22, 24, 24]                          # 等三條、六條
    g.hands = [list(waiting), sorted(waiting), [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 28, 29, 30, 31, 32, 33], list(waiting)]
    g.wall = [20, 23, 23, *g.wall[:30]]
    g.wall = [20, 23, 23] + [t for t in g.wall[3:] if t not in (20, 23)]
    g.discards[0], g.last_discard, g.phase, g.turn = [23], (0, 23), "claim", 0
    assert g.resolve_claims({1: "win"}) == 1
    told = w._how_far()
    assert told[1] == ("", []) and told[0] == ("聽", [20, 23]) and told[2][0].startswith("差 ")
    assert w._look_back() == "阿急胡你打的「六條」。阿急吃碰不多，桌上看不太出來。"
    g.loser = 2
    assert w._look_back() == "你也聽牌了，等的牌還有 3 張在牌牆裡，差一點。"
    w._lit = len(g.result_tai)
    w.render()
    assert any("差一點" in text for text in _texts(w))


def test_reading_the_collection_does_not_make_the_tiles_fly(mahjong_window, monkeypatch):
    w = mahjong_window
    _moving(w, monkeypatch)
    w.render()
    w.flight._motion.stop()
    w.toggle_book()
    w.toggle_book()
    assert not w.flight.moving


def test_a_click_on_the_mahjong_table_goes_on_at_once(mahjong_window):
    w = mahjong_window
    g = w.game
    g.turn, g.phase = 1, "discard"
    if len(g.hands[1]) % 3 == 1:
        g.draw_for_turn()
    w._next()
    assert w._todo is not None
    before = sum(map(len, g.discards)) + sum(map(len, g.melds))
    w.click_at(300, 420)
    assert sum(map(len, g.discards)) + sum(map(len, g.melds)) > before or g.over


def test_the_dummy_can_finish_a_bridge_deal_at_once(tk_root, tmp_path):
    from cmuh_common.tablegames.bridge_ui import FAST_MS, BridgeWindow
    w = BridgeWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        w.cancel()
        g = w.game = br.Game(random.Random(1), dealer=2)
        for call in ((3, 4), None, None, None):
            assert g.bid(g.turn, call)
        assert g.declarer == 2
        w.render()
        w._next()
        assert "直接打完" in _texts(w)
        waits = []
        monkey = w.later
        w.later = lambda ms, fn: (waits.append(ms), monkey(ms, fn))
        w.finish_fast()
        w.cancel()
        assert waits == [FAST_MS] and "直接打完" not in _texts(w) and sum(g.tricks_won) * 4 + len(g.trick) == 1
        w.new_deal()
        assert not w._fast
    finally:
        w.close()
