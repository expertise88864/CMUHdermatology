# -*- coding: utf-8 -*-
"""換色接龍、骰子撲克、拉霸(使用者 2026-12-08)回歸測試。"""
import json
import os
import random
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.tablegames import colorcard as cc  # noqa: E402
from cmuh_common.tablegames import dicepoker as dp  # noqa: E402
from cmuh_common.tablegames import slots  # noqa: E402


# ── 換色接龍 ──────────────────────────────────────────────────────────

def test_colorcard_deck_and_rules():
    d = cc.new_deck()
    assert len(d) == 108 and sum(1 for c in d if c.wild) == 8
    g = cc.Game(random.Random(1))
    assert not g.top.wild and all(len(h) == 7 for h in g.hands)
    g.hands[0] = [cc.Card(g.color, "+2", 900), cc.Card((g.color + 1) % 4, "9", 901), cc.Card(cc.WILD, cc.CHANGE4, 902)]
    g.turn = 0
    if g.top.face == "9":
        g.pile.append(cc.Card(g.color, "5", 903))
    assert cc.Card((g.color + 1) % 4, "9", 901) not in g.options(0)
    before = len(g.hands[1])
    assert g.play(0, g.hands[0][0])                              # +2:下一家抽 2 並跳過
    assert len(g.hands[1]) == before + 2 and g.turn == 2
    g.turn = 0
    assert not g.play(0, cc.Card(cc.WILD, cc.CHANGE4, 902))      # 換色要指定顏色
    assert g.play(0, cc.Card(cc.WILD, cc.CHANGE4, 902), 2) and g.color == 2


def test_colorcard_reverse_skip_and_draw():
    g = cc.Game(random.Random(2))
    g.turn, g.color = 0, 0
    g.pile.append(cc.Card(0, "3", 990))
    g.hands[0] += [cc.Card(0, cc.REVERSE, 991), cc.Card(0, cc.SKIP, 992)]
    assert g.play(0, cc.Card(0, cc.REVERSE, 991)) and g.dir == -1 and g.turn == 3
    g.turn = 0
    assert g.play(0, cc.Card(0, cc.SKIP, 992)) and g.turn == 2      # 反方向跳過一家
    g.turn = 0
    g.hands[0] = [cc.Card(1, "8", 993)]
    g.color = 0
    g.pile.append(cc.Card(0, "4", 994))
    g.stock.insert(0, cc.Card(2, "1", 995))
    assert g.draw(0) == cc.Card(2, "1", 995) and g.turn != 0       # 抽到不能出:換下一家


def test_colorcard_ai_games_finish_and_conserve():
    for seed in range(80):
        g = cc.Game(random.Random(seed))
        n = 0
        while not g.over:
            g.ai_move(g.turn)
            n += 1
            assert n < 3000
            assert sum(len(h) for h in g.hands) + len(g.stock) + len(g.pile) == 108


# ── 骰子撲克 ──────────────────────────────────────────────────────────

def test_dicepoker_scores():
    assert dp.score("full", [2, 2, 3, 3, 3]) == 25 and dp.score("full", [3, 3, 3, 3, 3]) == 0
    assert dp.score("small", [1, 2, 3, 4, 6]) == 30 and dp.score("small", [1, 2, 3, 5, 6]) == 0
    assert dp.score("large", [2, 3, 4, 5, 6]) == 40 and dp.score("five", [6] * 5) == 50
    assert dp.score("three", [4, 4, 4, 1, 2]) == 15 and dp.score("four", [4, 4, 4, 1, 2]) == 0
    assert dp.score("sixes", [6, 6, 1, 6, 2]) == 18 and dp.score("chance", [1, 2, 3, 4, 5]) == 15
    sh = dp.Sheet()
    sh.filled = {"ones": 3, "twos": 6, "threes": 9, "fours": 12, "fives": 15, "sixes": 18}
    assert sh.upper() == 63 and sh.bonus() == 35 and sh.total() == 98


def test_dicepoker_turn_rules_and_full_game():
    p = dp.Player(random.Random(3))
    assert not p.toggle(0) and not p.fill("ones")              # 還沒擲
    assert p.roll() and p.toggle(0) and p.held[0]
    kept = p.dice[0]
    assert p.roll() and p.dice[0] == kept and p.roll() and not p.roll()   # 最多 3 次
    assert p.fill("chance") and not p.fill("chance")
    g = dp.Game(random.Random(4))
    while not g.me.sheet.done:
        g.me.roll()
        g.me.fill(g.me.sheet.open()[0])
        g.after_my_fill()
    assert g.over and g.result() in ("win", "loss", "draw")


def test_dicepoker_ai_is_reasonable():
    totals = []
    for s in range(60):
        p = dp.Player(random.Random(s))
        while not p.sheet.done:
            dp.ai_turn(p)
        totals.append(p.sheet.total())
    assert 150 < sum(totals) / len(totals) < 260


# ── 拉霸 ──────────────────────────────────────────────────────────────

def test_slots_payout_and_rtp():
    assert slots.payout(["7", "7", "7"], 10) == 500
    assert slots.payout(["櫻桃", "櫻桃", "星星"], 10) == 30 and slots.payout(["櫻桃", "7", "星星"], 10) == 0
    assert .9 < slots.rtp() < 1.0                               # 跟真的拉霸一樣長期會變少
    m = slots.Machine(15, rng=random.Random(1))
    assert m.spin(50) is None and m.spin(7) is None             # 代幣不夠、押注不對
    assert m.spin(10) is not None and m.coins >= 5


def test_slots_window_saves_coins_and_refills_daily(tk_root, tmp_path):
    from cmuh_common.tablegames.slots_ui import SlotsWindow
    coins = tmp_path / "slots.json"
    coins.write_text(json.dumps({"coins": 3, "refilled": ""}), encoding="utf-8")
    day = {"d": date(2026, 12, 8)}
    w = SlotsWindow(tk_root, records_path=str(tmp_path / "r.json"), coins_path=str(coins),
                    rng=random.Random(1), today=lambda: day["d"])
    try:
        assert w.machine.coins == slots.REFILL                  # 不夠押:補到 500
        w.machine.coins = 0
        w._save()
        w.spin()
        assert w.machine.coins == 0                             # 同一天不再補
        day["d"] = date(2026, 12, 9)
        w.spin()
        w.cancel()
        data = json.loads(coins.read_text(encoding="utf-8"))
        assert data["refilled"] == "2026-12-09" and data["spins"] == 1
        rec = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
        assert sum(rec["slots"][k] for k in ("win", "loss", "draw")) == 1
    finally:
        w.close()


# ── 視窗 ──────────────────────────────────────────────────────────────

def test_colorcard_window_plays_to_end_and_records(tk_root, tmp_path):
    from cmuh_common.tablegames.colorcard_ui import ColorCardWindow
    path = tmp_path / "r.json"
    w = ColorCardWindow(tk_root, records_path=str(path), rng=random.Random(5))
    try:
        for _ in range(3000):
            g = w.game
            if g.over:
                break
            w.cancel()
            if g.turn == 0:
                mv = g.suggest(0)
                if mv is None:
                    if g.drawn is not None:
                        w.pass_drawn()
                    else:
                        w.draw()
                else:
                    w.play(mv[0])
                    if w.pending_wild is not None:
                        w.choose_color(mv[1])
            else:
                w._ai()
        assert w.game.over
        assert sum(json.loads(path.read_text(encoding="utf-8"))["colorcard"][k] for k in ("win", "loss", "draw")) == 1
    finally:
        w.close()


def test_dicepoker_window_click_flow(tk_root, tmp_path):
    from cmuh_common.tablegames.dicepoker_ui import DicePokerWindow
    path = tmp_path / "r.json"
    w = DicePokerWindow(tk_root, records_path=str(path), rng=random.Random(6))
    try:
        w.click_at(250, 257)                                    # 擲骰按鈕
        assert w.game.me.rolls == 1
        w.click_at(30 + 39, 90 + 39)                            # 點第一顆骰子:留著
        assert w.game.me.held[0]
        for _ in range(13):
            if w.game.me.rolls == 0:
                w.roll()
            w.fill(w.game.me.sheet.open()[0])
            w.skip()                                            # 小算擲給你看的那一段
        assert w.game.over
        assert sum(json.loads(path.read_text(encoding="utf-8"))["dicepoker"][k] for k in ("win", "loss", "draw")) == 1
    finally:
        w.close()


@pytest.mark.parametrize("scale", (1.0, 1.45))
@pytest.mark.parametrize("game", ("colorcard", "checkers", "xiangqi", "mahjong", "bigtwo", "sevens"))
def test_every_button_fits_the_smallest_window_in_the_main_program(tk_root, tmp_path, game, scale):
    """主程式的按鈕比較寬：以前「換色接龍」縮小後少了抽牌，象棋和跳棋少了新局。"""
    from tkinter import ttk

    from cmuh_common import ui_widgets
    from cmuh_common.cards.ui import CardTableWindow
    from cmuh_common.tablegames import checkers_ui, colorcard_ui, mahjong_ui, xiangqi_ui
    kinds = {"colorcard": colorcard_ui.ColorCardWindow, "checkers": checkers_ui.CheckersWindow,
             "xiangqi": xiangqi_ui.XiangqiWindow, "mahjong": mahjong_ui.MahjongWindow}
    style = ttk.Style(tk_root)
    before = style.theme_use()
    ui_widgets.install(tk_root)
    font = style.lookup("TButton", "font")
    style.configure("TButton", font=("Microsoft JhengHei UI", round(9 * scale)))
    path = str(tmp_path / "r.json")
    w = kinds[game](tk_root, records_path=path) if game in kinds else CardTableWindow(tk_root, game_id=game, records_path=path)
    try:
        w.win.geometry("1x1")
        tk_root.update()
        shown = [part for part in w.foot.winfo_children() if part.winfo_manager()]
        assert len(shown) >= {"sevens": 3, "mahjong": 3}.get(game, 5)
        assert all(part.winfo_ismapped() and part.winfo_width() >= part.winfo_reqwidth() for part in shown)
    finally:
        w.close()
        style.configure("TButton", font=font)
        style.theme_use(before)


def test_footer_stays_visible_at_minimum_size(tk_root, tmp_path):
    from cmuh_common.tablegames.colorcard_ui import ColorCardWindow
    w = ColorCardWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        w.cancel()
        w.win.geometry("1x1")                                   # 縮到最小(由 minsize 擋住)
        w.say("很長的訊息" * 30)
        tk_root.update()
        wx, wy = w.win.winfo_rootx(), w.win.winfo_rooty()
        for btn in w.foot.winfo_children():                     # 每個按鈕都在視窗裡、按得到
            assert btn.winfo_ismapped() and btn.winfo_width() > 5
            assert btn.winfo_rootx() >= wx and btn.winfo_rootx() + btn.winfo_width() <= wx + w.win.winfo_width() + 1
            assert btn.winfo_rooty() + btn.winfo_height() <= wy + w.win.winfo_height() + 1
    finally:
        w.close()
