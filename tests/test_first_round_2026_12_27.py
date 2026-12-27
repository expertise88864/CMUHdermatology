"""第一次打開牌桌的人看得懂、收起來不會輸、連點不會出錯（2026-12-27）。"""
from __future__ import annotations

import os
import random
import re

import pytest

from cmuh_common import game_records
from cmuh_common.cards import bigtwo, coach as coaching
from cmuh_common.cards.deck import Card
from cmuh_common.tablegames import bridge as br, dicepoker as dp, mahjong as mj


@pytest.fixture
def root(tk_root):
    return tk_root


def table(root, tmp_path, game_id, seed=1):
    from cmuh_common.cards.ui import CardTableWindow
    w = CardTableWindow(root, game_id=game_id, records_path=str(tmp_path / "r.json"), rng=random.Random(seed))
    w._cancel()
    return w


def window(root, tmp_path, name, seed=1):
    from cmuh_common.tablegames import bridge_ui, dicepoker_ui, mahjong_ui
    kind = {"bridge": bridge_ui.BridgeWindow, "mahjong": mahjong_ui.MahjongWindow, "dicepoker": dicepoker_ui.DicePokerWindow}[name]
    w = kind(root, records_path=str(tmp_path / "r.json"), rng=random.Random(seed))
    w.cancel()
    return w


def said(w) -> str:
    return str(w.msg.cget("text"))


def on_table(w) -> str:
    return "\n".join(w.cv.itemcget(item, "text") for item in w.cv.find_all() if w.cv.type(item) == "text")


# ── 不能出的時候，說是哪裡不行 ──
def cards(text: str) -> list[Card]:
    return [Card({"A": 1, "J": 11, "Q": 12, "K": 13}.get(one[1:]) or int(one[1:]), "♣♦♥♠".index(one[0])) for one in text.split()]


@pytest.mark.parametrize("picked, there, words", [
    ("", "", "先點牌"),
    ("♠4", "", "梅花 3"),
    ("♣3 ♣4", "", "不是對子"),
    ("♣3 ♦3 ♥3", "", "一張、一對，或五張"),
    ("♣3 ♣4 ♣5 ♣6 ♥9", "", "湊不成"),
    ("♠4", "♣5 ♦5", "桌上是對子，你也要出 2 張"),
    ("♠4", "♣9", "沒有比桌上的 ♣9 大"),
    ("♣4 ♦4", "♣5 ♦5", "沒有比桌上的 ♦5 大"),
    ("♣3 ♣4 ♦5 ♥6 ♥7", "♣4 ♣5 ♦6 ♥7 ♥8", "桌上的順子比較大"),
    ("♣3 ♣4 ♦5 ♥6 ♥7", "♣9 ♦9 ♥9 ♥4 ♠4", "順子比不過桌上的葫蘆"),
])
def test_a_refused_hand_says_what_is_wrong(picked, there, words):
    game = bigtwo.Game(random.Random(1))
    mine = cards(picked)
    game.hands[0], game.turn = [*mine, Card(10, 0)], 0
    if there:
        old = cards(there)
        game.first, game.last = False, (old, 1, bigtwo.classify(old))
    assert not game.legal(0, mine)
    assert words in bigtwo.why_not(game, mine)


def test_the_reason_agrees_with_the_rules():
    """隨手選幾張：說得出理由的就是不能出，沒有理由的就是能出。"""
    rng, seen = random.Random(5), set()
    for seed in range(60):
        game = bigtwo.Game(random.Random(seed))
        for _ in range(12):
            if game.over:
                break
            hand = game.hands[game.turn]
            options = bigtwo.combos(hand)
            for pick in [rng.sample(hand, min(len(hand), rng.choice((1, 2, 3, 5)))) for _ in range(4)] + [rng.choice(options)]:
                legal = game.legal(game.turn, pick)
                seen.add(legal)
                assert legal == (bigtwo.why_not(game, pick) == "")
            game.ai_move(game.turn)
    assert seen == {True, False}


def test_the_prompt_names_the_card_to_beat(root, tmp_path):
    w = table(root, tmp_path, "bigtwo")
    try:
        g = w.game
        g.first, g.turn = False, 0
        g.hands[0] = cards("♣4 ♦4 ♠2 ♥2")
        for there, words in (("♦6", "出一張比 ♦6 大的"), ("♣5 ♦5", "出比 ♦5 大的對子")):
            g.last = cards(there), 1, bigtwo.classify(cards(there))
            w.render()
            assert words in said(w)
        w.selected = set(cards("♣4"))
        w.play_selected()
        assert "你也要出 2 張" in said(w) and len(g.hands[0]) == 4
    finally:
        w.close()


# ── 第一次玩的小紙條 ──
def test_a_first_note_goes_away_after_two_moves(root, tmp_path):
    w = table(root, tmp_path, "sevens")
    try:
        g = w.game
        shown = 0
        for _ in range(12):
            while g.turn != 0 and not g.over:
                g.ai_move(g.turn)
            w.render()
            if w.coach.now == "play":
                shown += 1
                assert coaching.LINES["sevens"]["play"] in on_table(w)
            card, cover = g.suggest(0)
            w.click_item("hand", card)
            w._cancel()
            assert not cover or w.coach.now != "play"
        assert shown == coaching.TIMES
    finally:
        w.close()


@pytest.mark.parametrize("game_id", ["bigtwo", "pickred", "sevens", "mahjong", "bridge", "dicepoker"])
def test_somebody_who_has_played_before_sees_no_note(root, tmp_path, game_id):
    game_records.record(str(tmp_path / "r.json"), game_id, "loss")
    w = table(root, tmp_path, game_id) if game_id in ("bigtwo", "pickred", "sevens") else window(root, tmp_path, game_id)
    try:
        w.game.turn = 0
        w.render()
        assert not w.coach.on and not w.coach.now
        for text in coaching.LINES[game_id].values():
            assert text not in on_table(w)
    finally:
        w.close()


def test_an_unreadable_record_file_is_not_a_beginner(tmp_path, monkeypatch):
    monkeypatch.setattr(game_records, "_load", lambda _path: None)
    assert game_records.played(str(tmp_path / "r.json"), "mahjong")


def test_every_note_fits_the_table_and_is_short():
    for lines in coaching.LINES.values():
        for text in lines.values():
            rows = text.split("\n")
            assert len(rows) <= 3 and max(map(len, rows)) <= 40


def test_raising_the_stakes_waits_until_the_second_hand(root, tmp_path):
    w = table(root, tmp_path, "bigtwo")
    try:
        g = w.game
        while g.turn != 0:
            g.ai_move(g.turn)
        w.render()
        assert w.match.can_raise(g, 0) and "加碼 ×2" not in on_table(w)
        w.match.number = 2
        w.render()
        assert "加碼 ×2" in on_table(w)
    finally:
        w.close()


def test_the_first_mahjong_message_says_what_to_click(root, tmp_path):
    for seed in range(12):
        w = window(root, tmp_path, "mahjong", seed)
        try:
            g = w.game
            if g.turn == 0 and g.phase == "discard":
                w._next()
                assert "點一張" in said(w) or "自摸" in said(w)
                return
        finally:
            w.close()
    pytest.fail("沒有一局是你先打")


# ── 收起來：牌友也停手 ──
@pytest.mark.parametrize("game_id", ["bigtwo", "pickred", "sevens", "mahjong", "bridge"])
def test_nobody_plays_on_while_the_window_is_hidden(root, tmp_path, game_id):
    cards_game = game_id in ("bigtwo", "pickred", "sevens")
    w = table(root, tmp_path, game_id) if cards_game else window(root, tmp_path, game_id)
    try:
        if cards_game:
            while w.game.turn == 0:
                w.game.ai_move(0)
            w._schedule_ai()
        elif game_id == "bridge":
            w.game.turn = 1
            w._next()
        else:
            w.game.turn, w.game.phase = 1, "discard"
            w._next()
        assert w._after is not None
        w.hide()
        assert w._after is None                                     # 沒有在等的下一步
        w.present()
        assert w._after is not None                                 # 接著打
        w.present()                                                 # 本來就開著、又按一次：一樣只有一個在等
        assert w._after is not None
    finally:
        w.close()


# ── 連點 ──
def test_a_double_click_rolls_the_dice_once(root, tmp_path):
    w = window(root, tmp_path, "dicepoker")
    try:
        w.click_at(251, 265)
        assert w.game.me.rolls == 1 and w.rolling
        w.click_at(251, 265)
        w.roll_once()                                               # 按住空白鍵
        assert w.game.me.rolls == 1
        w.rolling = 0
        w.click_at(251, 265)
        assert w.game.me.rolls == 2
    finally:
        w.close()


def test_a_double_click_plays_one_bridge_card(root, tmp_path, monkeypatch):
    from cmuh_common.tablegames import bridge_ui
    now = [100.0]
    monkeypatch.setattr(bridge_ui.time, "monotonic", lambda: now[0])
    w = window(root, tmp_path, "bridge")
    try:
        g = w.game
        g.contract, g.declarer, g.phase, g.turn, g.leader = (1, br.NT), 3, "play", 1, 1
        g.hands = [cards("♠A ♥K ♥A"), cards("♠2 ♣2 ♣3"), cards("♠3 ♦2 ♦3"), cards("♠4 ♣4 ♣5")]
        for p in (1, 2, 3):
            assert g.play(p, g.hands[p][0])
        w.render()
        w._pick(0, Card(1, 3))                                      # 最後一家，贏了這一墩：馬上又輪到自己
        assert g.turn == 0 and len(g.hands[0]) == 2
        now[0] += .1
        w._pick(0, g.hands[0][0])
        assert len(g.hands[0]) == 2
        now[0] += .3
        w._pick(0, g.hands[0][0])
        assert len(g.hands[0]) == 1
    finally:
        w.close()


def test_enter_pressed_twice_does_not_skip_the_score_table(root, tmp_path, monkeypatch):
    from cmuh_common.cards import ui
    now = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: now[0])
    w = table(root, tmp_path, "bigtwo")
    try:
        g = w.game
        g.first, g.turn, g.hands[0] = False, 0, cards("♠2")
        w.render()
        w.selected = set(cards("♠2"))
        w._enter()
        assert g.over and w.game is g
        now[0] += .2
        w._enter()
        assert w.game is g                                          # 還在看比分
        now[0] += .5
        w._enter()
        assert w.game is not g and w.match.number == 2
    finally:
        w.close()


# ── 誰贏、為什麼 ──
def test_the_sevens_result_starts_with_the_winner_and_turns_the_covered_cards(root, tmp_path):
    w = table(root, tmp_path, "sevens")
    try:
        g = w.game
        g.hands = [[], [], [], []]
        g.covered = [cards("♣K ♦2"), cards("♣A"), cards("♥5"), cards("♥Q")]
        w.render()
        assert w._scores().split("\n") == ["蓋的點數最少的贏", "阿急 1　老穩 5　小算 12　你 15"]
        assert "15 點" in on_table(w) and "阿急" in said(w)
    finally:
        w.close()


def test_the_red_points_table_tells_both_cards(root, tmp_path):
    w = table(root, tmp_path, "pickred")
    try:
        w.game.log = ["阿急用 ♥4 撿走 ♠6", "阿急翻到 ♦2，把 ♦2 放到桌上"]
        assert w._told() == "阿急用 ♥4 撿走 ♠6；翻到 ♦2，把 ♦2 放到桌上"
        w.game.log = ["阿急把 ♥4 放到桌上"]
        assert w._told() == "阿急把 ♥4 放到桌上"
    finally:
        w.close()


def test_the_bridge_board_counts_down_to_the_contract(root, tmp_path):
    w = window(root, tmp_path, "bridge")
    try:
        g = w.game
        g.phase, g.contract, g.declarer = "play", (4, 2), 1
        g.tricks_won = [2, 5]
        assert w._target() == ("合約 4♥，♥ 是王牌", "對方要 10 墩，拿到 5 墩", "你們拿到 2 墩，再 2 墩就擋下")
        g.tricks_won = [4, 5]
        assert w._target()[2].endswith("擋下來了")
        g.contract, g.declarer, g.tricks_won = (3, br.NT), 0, [9, 2]
        assert w._target() == ("合約 3NT，沒有王牌", "你們要 9 墩，拿到 9 墩，做成了", "對方拿到 2 墩")
    finally:
        w.close()


def test_the_bridge_countdown_agrees_with_the_result():
    """「再幾墩就擋下」數到 0，結果就一定是沒做成；反過來也是。"""
    for level in range(1, 8):
        for won in range(14):
            g = br.Game(random.Random(1))
            g.contract, g.declarer, g.tricks_won = (level, 0), 1, [13 - won, won]
            assert g.score()[2] == (13 - won < 14 - (level + 6))


def test_four_passes_say_that_the_cards_are_new(root, tmp_path):
    w = window(root, tmp_path, "bridge")
    try:
        g = w.game
        g.turn, g.bids = 3, [(0, None), (1, None), (2, None)]
        g.bid(3, None)
        assert g.passed_out and not g.bids
        w._next()
        assert "重新發牌" in said(w)
    finally:
        w.close()


def test_an_even_mahjong_hand_reads_naturally(root, tmp_path):
    w = window(root, tmp_path, "mahjong")
    try:
        w.game.winner, w.round.changes = None, [0, 0, 0, 0]
        assert "+0" not in w._told() and "不變" in w._told()
        w.round.changes = [-15, 15, 0, 0]
        assert "你 -15 分" in w._told()
        assert mj.NAMES[0] == "你"
    finally:
        w.close()


def test_the_dice_sheet_says_what_every_row_needs(root, tmp_path):
    from cmuh_common.tablegames import dicepoker_ui
    assert set(dicepoker_ui.ABOUT) == set(dp.CATS)
    for cat, dice in (("full", (2, 2, 3, 3, 3)), ("small", (1, 2, 3, 4, 6)), ("large", (2, 3, 4, 5, 6)), ("five", (4,) * 5)):
        assert re.findall(r"(\d+) 分", dicepoker_ui.ABOUT[cat]) == [str(dp.score(cat, dice))]
    w = window(root, tmp_path, "dicepoker")
    try:
        assert all(text in on_table(w) for text in dicepoker_ui.ABOUT.values())
    finally:
        w.close()


def test_the_note_about_what_to_beat_is_not_folded_into_four_lines(root, tmp_path):
    """視窗縮到最小，說明還有地方寫。"""
    from cmuh_common.cards import ui
    w = table(root, tmp_path, "bigtwo")
    try:
        w.win.deiconify()
        w.win.geometry("1x1")
        root.update()
        assert int(str(w.msg.cget("wraplength"))) >= ui.WORDS * w.kd * .9
        assert os.path.basename(w.records_path) == "r.json"
    finally:
        w.close()


def test_the_match_story_is_not_hidden_by_the_result_card(root, tmp_path):
    """三局打完：那一句回顧寫在比分表裡面，不在表和勝負卡中間。"""
    w = table(root, tmp_path, "bigtwo")
    try:
        g = w.game
        w.match.number = 3
        g.first, g.turn, g.hands[0] = False, 0, cards("♠2")
        w.rounds.story = lambda: "你用 ♠2 拿到出牌權，之後連出 2 手，沒有人接。"
        assert g.play(0, cards("♠2"))
        w.render()
        story, = [item for item in w.cv.find_all() if w.cv.type(item) == "text" and "出牌權" in w.cv.itemcget(item, "text")]
        last = max(w.cv.bbox(item)[3] for item in w.cv.find_all() if w.cv.type(item) == "text" and "對你" in w.cv.itemcget(item, "text"))
        x1, y1, x2, y2 = w.cv.bbox(story)
        assert y1 >= last and (y2 - w.oy) / w.s <= 136 + 246 + 16 and (x2 - x1) / w.s <= 440
    finally:
        w.close()
