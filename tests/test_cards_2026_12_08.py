# -*- coding: utf-8 -*-
"""撲克牌遊戲(大老二、撿紅點、牌七;使用者 2026-12-08)回歸測試。"""
import json
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.cards import bigtwo, pickred, sevens  # noqa: E402
from cmuh_common.cards.deck import Card, deal, new_deck  # noqa: E402


def C(text: str) -> Card:
    """'♠A'、'♥10' → Card。"""
    suit = "♣♦♥♠".index(text[0])
    r = text[1:]
    rank = {"A": 1, "J": 11, "Q": 12, "K": 13}.get(r) or int(r)
    return Card(rank, suit)


def test_deck_and_deal():
    d = new_deck()
    assert len(d) == 52 and len(set(d)) == 52
    hands, rest = deal(random.Random(1), 4, 13)
    assert [len(h) for h in hands] == [13] * 4 and not rest
    assert C("♥A").red and not C("♠A").red and C("♦10").text == "♦10"


# ── 大老二 ────────────────────────────────────────────────────────────

def test_bigtwo_order_and_combos():
    assert bigtwo.value(C("♠2")) > bigtwo.value(C("♣2")) > bigtwo.value(C("♠A")) > bigtwo.value(C("♠K"))
    assert bigtwo.value(C("♣4")) > bigtwo.value(C("♠3"))
    assert bigtwo.classify([C("♣5"), C("♥5")])[0] == "pair"
    assert bigtwo.classify([C("♣5"), C("♥6")]) is None
    st = bigtwo.classify([C("♣3"), C("♦4"), C("♥5"), C("♠6"), C("♣7")])
    assert st[0] == "straight"
    assert bigtwo.classify([C("♣J"), C("♦Q"), C("♥K"), C("♠A"), C("♣2")]) is None      # 不能繞
    assert bigtwo.classify([C("♣10"), C("♦J"), C("♥Q"), C("♠K"), C("♣A")])[0] == "straight"
    a2345 = bigtwo.classify([C("♣A"), C("♦2"), C("♥3"), C("♠4"), C("♣5")])
    assert a2345[0] == "straight" and bigtwo.beats(a2345, st)                          # 有 2 的最大
    fh = bigtwo.classify([C("♣9"), C("♦9"), C("♥9"), C("♠4"), C("♣4")])
    four = bigtwo.classify([C("♣8"), C("♦8"), C("♥8"), C("♠8"), C("♣4")])
    sf = bigtwo.classify([C("♥3"), C("♥4"), C("♥5"), C("♥6"), C("♥7")])
    assert (fh[0], four[0], sf[0]) == ("fullhouse", "four", "sflush")
    assert bigtwo.beats(fh, st) and bigtwo.beats(four, fh) and bigtwo.beats(sf, four)
    assert bigtwo.classify([C("♥3"), C("♥9"), C("♥5"), C("♥6"), C("♥7")]) is None       # 不算同花
    assert not bigtwo.beats(bigtwo.classify([C("♠2")]), bigtwo.classify([C("♣3"), C("♦3")]))


def _rigged():
    full = new_deck()
    h0 = [C(x) for x in ("♣3", "♦3", "♣4", "♦5", "♥6", "♠7", "♣8", "♣9", "♦9", "♥9", "♠K", "♠2", "♥2")]
    rest = [c for c in full if c not in h0]
    return [h0, rest[:13], rest[13:26], rest[26:39]]


def test_bigtwo_turn_rules():
    g = bigtwo.Game(hands=_rigged())
    assert g.turn == 0 and g.first
    assert not g.play(0, [C("♣4")])                                  # 第一手要有梅花 3
    assert not g.pass_turn(0)                                        # 自由出牌不能 pass
    assert g.play(0, [C("♣3"), C("♦3")]) and g.turn == 1 and not g.first
    assert not g.play(1, [g.hands[1][0]])                            # 張數要一樣
    for p in (1, 2, 3):
        assert g.pass_turn(p)
    assert g.turn == 0 and g.last is None                            # 三家都 pass:重新自由出
    assert g.play(0, [C("♣4")])


def test_bigtwo_ai_games_finish_and_cards_conserve():
    wins = [0] * 4
    for seed in range(60):
        g = bigtwo.Game(random.Random(seed))
        n = 0
        while not g.over:
            g.ai_move(g.turn)
            n += 1
            assert n < 500
        played = sum(len(c) for _p, c in g.log if c)
        assert sum(len(h) for h in g.hands) + played == 52
        wins[g.winner] += 1
    assert all(w > 0 for w in wins)


# ── 牌七 ──────────────────────────────────────────────────────────────

def test_sevens_rules():
    full = new_deck()
    h0 = [C(x) for x in ("♠7", "♠6", "♠8", "♥7", "♣A", "♣2", "♣3", "♣4", "♣5", "♣6", "♣8", "♣9", "♣10")]
    rest = [c for c in full if c not in h0]
    g = sevens.Game(hands=[h0, rest[:13], rest[13:26], rest[26:39]])
    assert g.turn == 0 and g.options(0) == [C("♠7")]                 # 先出黑桃 7
    assert not g.play(0, C("♥7"))
    assert g.play(0, C("♠7"))
    assert g.playable(C("♠6")) and g.playable(C("♠8")) and g.playable(C("♦7")) and not g.playable(C("♠5"))
    assert not g.cover(g.turn, g.hands[g.turn][0]) or not g.options(g.turn)   # 能出就不能蓋


def test_sevens_ai_games_and_scores():
    for seed in range(80):
        g = sevens.Game(random.Random(seed))
        n = 0
        while not g.over:
            g.ai_move(g.turn)
            n += 1
            assert n < 100
        played = sum(1 for _p, _c, cv in g.log if not cv)
        assert played + sum(len(c) for c in g.covered) == 52
        assert g.winners() and all(g.score(p) >= g.score(g.winners()[0]) for p in range(4))


# ── 撿紅點 ────────────────────────────────────────────────────────────

def test_pickred_match_and_points():
    assert pickred.match(C("♣3"), C("♥7")) and pickred.match(C("♣5"), C("♦5")) and pickred.match(C("♠A"), C("♥9"))
    assert not pickred.match(C("♣10"), C("♥J")) and pickred.match(C("♣Q"), C("♥Q"))
    assert not pickred.match(C("♣10"), C("♥A"))
    assert pickred.points(C("♥A")) == 20 and pickred.points(C("♦7")) == 7 and pickred.points(C("♥K")) == 10
    assert pickred.points(C("♠A")) == 0
    assert sum(pickred.points(c) for c in new_deck()) == 208


def test_pickred_turn_captures_and_flip():
    hands = [[C("♣3"), C("♦K")], [C("♣2")], [C("♣4")], [C("♣6")]]
    table = [C("♥7"), C("♦7"), C("♠Q")]
    stock = [C("♥Q"), C("♣9")]
    g = pickred.Game(hands=hands, table=table, stock=stock)
    assert not g.play(0, C("♣3"), C("♠Q"))                         # 配不到的目標
    assert g.play(0, C("♣3"), C("♦7"))                             # 自己挑撿哪一張
    assert set(g.captured[0]) == {C("♣3"), C("♦7"), C("♥Q"), C("♠Q")}   # 翻到 ♥Q 配 ♠Q
    assert g.score(0) == 7 + 10 and g.turn == 1


def test_pickred_ai_games_conserve_points():
    for seed in range(80):
        g = pickred.Game(random.Random(seed))
        n = 0
        while not g.over:
            g.ai_move(g.turn)
            n += 1
            assert n < 100
        assert not g.stock and sum(len(c) for c in g.captured) + len(g.table) == 52
        assert sum(g.score(p) for p in range(4)) + sum(pickred.points(c) for c in g.table) == 208


# ── 牌桌視窗 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("gid", ["bigtwo", "pickred", "sevens"])
def test_table_plays_to_the_end_and_records(tk_root, tmp_path, gid):
    from cmuh_common import game_records
    from cmuh_common.cards import ui
    path = str(tmp_path / game_records.GENERIC_FILE)
    from cmuh_common import game_options
    game_options.set_level(path, "bigtwo_mode", "single")          # 三局一場在 test_bigtwo_match
    w = ui.CardTableWindow(tk_root, game_id=gid, records_path=path, rng=random.Random(7))
    try:
        for _ in range(400):                                  # 你這一家也讓提示/電腦代打,直到結束
            g = w.game
            if g.over:
                break
            if g.turn == 0:
                if gid == "bigtwo":
                    cards = g.suggest(0)
                    if cards is None:
                        w.pass_turn()
                    else:
                        w.selected = set(cards)
                        w.play_selected()
                elif gid == "sevens":
                    c, _cover = g.suggest(0)
                    w.click_item("hand", c)
                else:
                    c, t = g.suggest(0)
                    w.click_item("hand", c)
                    if g.turn == 0 and t is not None:
                        w.click_item("table", t)
            else:
                w._cancel()
                w._ai_step()
        assert w.game.over
        data = json.loads(open(path, encoding="utf-8").read())
        assert sum(data[gid][k] for k in ("win", "loss", "draw")) == 1                   # 記了一局
        w.render()                                             # 結束後重畫不會再記一次
        assert sum(json.loads(open(path, encoding="utf-8").read())[gid][k] for k in ("win", "loss", "draw")) == 1
        row = next(r for r in game_records.rows(lambda n: str(tmp_path / n)) if r["game"] == ui.GAMES[gid][1])
        assert row["played"] == 1
    finally:
        w.close()


def test_table_click_hit_test_uses_scaled_geometry(tk_root, tmp_path):
    from cmuh_common.cards import ui
    w = ui.CardTableWindow(tk_root, game_id="bigtwo", records_path=str(tmp_path / "r.json"),
                           rng=random.Random(3))
    try:
        w._cancel()
        g = w.game
        g.turn = 0
        w.render()
        x1, y1, x2, y2, kind, card = next(h for h in w.hits if h[0] != "x" and h[4] == "hand")

        class _E:
            pass
        e = _E()
        e.x, e.y = w.ox + (x1 + x2) / 2 * w.s, w.oy + (y1 + y2) / 2 * w.s
        w._click(e)
        assert card in w.selected
    finally:
        w.close()


# ── 外審第 1 輪 ───────────────────────────────────────────────────────

def test_footer_stays_visible_at_minimum_size(tk_root, tmp_path):
    from cmuh_common.cards import ui
    w = ui.CardTableWindow(tk_root, game_id="bigtwo", records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        w._cancel()
        w.win.geometry("1x1")                                   # 縮到最小(由 minsize 擋住)
        tk_root.update()
        w.game.turn = 0
        w.game.first = False
        w.game.last = ([bigtwo.START], 3, bigtwo.classify([bigtwo.START]))
        w.selected = set()
        w.play_selected()                                       # 外審第 2 輪:長錯誤訊息
        tk_root.update()
        btn = next(c for c in w.foot.winfo_children() if str(c.cget("text")) == "過")
        assert btn.winfo_ismapped() and btn.winfo_height() > 5 and btn.winfo_width() > 5
        wx, wy = w.win.winfo_rootx(), w.win.winfo_rooty()
        assert btn.winfo_rootx() >= wx and btn.winfo_rootx() + btn.winfo_width() <= wx + w.win.winfo_width() + 1
        assert btn.winfo_rooty() + btn.winfo_height() <= wy + w.win.winfo_height() + 1
    finally:
        w.close()


def test_status_text_follows_turn_and_keeps_prompts(tk_root, tmp_path):
    from cmuh_common.cards import ui
    w = ui.CardTableWindow(tk_root, game_id="bigtwo", records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        w._cancel()
        g = w.game
        g.turn = 2
        w.render()
        assert "老穩出牌中" in w.msg.cget("text")                # 電腦回合不叫你出牌
    finally:
        w.close()
    hands = [[C("♣3"), C("♦K")], [C("♣2")], [C("♣4")], [C("♣6")]]
    w = ui.CardTableWindow(tk_root, game_id="pickred", records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        w._cancel()
        w.game = pickred.Game(hands=hands, table=[C("♥7"), C("♦7")], stock=[C("♣9")])
        w.render()
        w.click_item("hand", C("♣3"))                           # 兩張都能配:要選桌牌
        assert "點要撿的那一張" in w.msg.cget("text")
        w.render()                                               # 重畫(拉大視窗)後提示還在
        assert "點要撿的那一張" in w.msg.cget("text")
        w.click_item("table", C("♦7"))
        assert "點要撿的那一張" not in w.msg.cget("text")
    finally:
        w.close()
