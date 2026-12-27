# -*- coding: utf-8 -*-
"""象棋、麻將(使用者 2026-12-08)回歸測試。"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.tablegames import mahjong as mj, mahjong_ai as ai  # noqa: E402
import pytest  # noqa: E402

from cmuh_common.tablegames import xiangqi as xq  # noqa: E402


# ── 象棋 ──────────────────────────────────────────────────────────────

def _empty():
    return [0] * (xq.W * xq.H)


def test_xiangqi_opening_and_piece_rules():
    b = xq.initial()
    assert len(xq.legal_moves(b, xq.RED)) == 44 and len(xq.legal_moves(b, xq.BLACK)) == 44
    b = _empty()
    b[xq.idx(4, 9)], b[xq.idx(3, 0)] = xq.KING, -xq.KING
    b[xq.idx(4, 5)] = xq.HORSE
    b[xq.idx(4, 4)] = -xq.PAWN                                   # 蹩馬腿:往上那兩步不能走
    tos = {t for f, t in xq.legal_moves(b, xq.RED) if f == xq.idx(4, 5)}
    assert xq.idx(3, 3) not in tos and xq.idx(5, 3) not in tos and xq.idx(2, 4) in tos
    b = _empty()
    b[xq.idx(4, 9)], b[xq.idx(3, 0)] = xq.KING, -xq.KING
    b[xq.idx(0, 9)] = xq.CANNON
    b[xq.idx(0, 5)] = -xq.PAWN
    b[xq.idx(0, 2)] = -xq.ROOK
    tos = {t for f, t in xq.legal_moves(b, xq.RED) if f == xq.idx(0, 9)}
    assert xq.idx(0, 2) in tos and xq.idx(0, 5) not in tos       # 炮要隔一子吃
    b = _empty()
    b[xq.idx(4, 9)], b[xq.idx(4, 0)] = xq.KING, -xq.KING
    b[xq.idx(4, 5)] = xq.ROOK                                    # 擋在兩王之間的車不能離開那條線
    tos = {t for f, t in xq.legal_moves(b, xq.RED) if f == xq.idx(4, 5)}
    assert tos and all(t % xq.W == 4 for t in tos)
    b = _empty()
    b[xq.idx(4, 9)], b[xq.idx(3, 0)] = xq.KING, -xq.KING
    b[xq.idx(2, 6)] = xq.PAWN                                    # 沒過河:只能往前
    b[xq.idx(6, 3)] = xq.PAWN                                    # 過河:可以左右
    assert {t for f, t in xq.legal_moves(b, xq.RED) if f == xq.idx(2, 6)} == {xq.idx(2, 5)}
    assert {t for f, t in xq.legal_moves(b, xq.RED) if f == xq.idx(6, 3)} == {xq.idx(6, 2), xq.idx(5, 3),
                                                                               xq.idx(7, 3)}


def test_xiangqi_checkmate_and_undo():
    g = xq.Game(rng=random.Random(1))
    b = _empty()
    b[xq.idx(4, 9)], b[xq.idx(3, 0)] = xq.KING, -xq.KING        # 黑將不能往 (4,0):會跟帥照面
    b[xq.idx(0, 1)] = xq.ROOK
    b[xq.idx(8, 2)] = xq.ROOK
    g.board, g.turn = b, xq.RED
    assert g.play((xq.idx(8, 2), xq.idx(8, 0)))                  # 雙車:將死
    assert g.over and g.winner == xq.RED
    assert g.undo() and not g.over and g.turn == xq.RED


def test_xiangqi_ai_levels():
    """普通 2026-12-27 放軟成中間一級：不是每局都贏簡單，但要明顯贏；困難明顯贏普通。"""
    def match(red, black, seed):
        g = xq.Game(rng=random.Random(seed))
        lv = {xq.RED: red, xq.BLACK: black}
        while not g.over:
            g.play(g.suggest(lv[g.turn]))
        return g.winner

    def ladder(strong, weak, games):
        out = [match(strong, weak, n) if n % 2 else -match(weak, strong, n) for n in range(games)]
        return out.count(xq.RED), out.count(xq.BLACK)
    won, lost = ladder("normal", "easy", 10)
    assert won >= 7 and lost <= 2
    assert ladder("hard", "normal", 3)[0] == 3


# ── 麻將 ──────────────────────────────────────────────────────────────

def test_mahjong_win_and_shanten():
    win = [0, 1, 2, 9, 10, 11, 18, 19, 20, 27, 27, 27, 31, 31, 31, 33, 33]
    assert mj.is_win(win) and mj.shanten(win, 0) == -1
    assert mj.shanten(win[:-1], 0) == 0 and mj.waits(win[:-1]) == [33]
    assert not mj.is_win([0, 1, 3] + win[3:])
    assert mj.tile_name(0) == "一萬" and mj.tile_name(31) == "中" and mj.tile_name(34) == "春"


def _rig(hands, wall_tail=None):
    g = mj.Game(random.Random(1), dealer=0)
    g.hands = [sorted(h) for h in hands]
    g.melds = [[] for _ in range(4)]
    g.flowers = [[] for _ in range(4)]
    g.discards = [[] for _ in range(4)]
    g.wall = [5] * 40 + (wall_tail or [])
    g.turn, g.phase = 0, "discard"
    return g


def test_mahjong_claim_priority_and_chow_only_from_left():
    filler = [26] * 2 + [25] * 2
    hands = [[3, 3, 7, 8, 9] + list(range(18, 27)) + [33, 33, 33],      # 你:打 9 萬
             [2, 2, 12, 13, 14] + filler + [27, 27, 28, 28, 29, 29, 30],  # 右家:碰 2? 不,碰要有兩張同樣的
             [8, 8, 10, 11, 12] + filler + [28, 29, 30, 30, 31, 31, 32],
             [7, 9, 10, 11, 13] + filler + [27, 28, 29, 30, 31, 32, 33]]
    g = _rig(hands)
    assert g.discard(0, 9 - 1)                                  # 打「九萬」(編號 8)
    assert "pung" in g.claim_options(2)
    assert not any(isinstance(o, tuple) for o in g.claim_options(3))   # 左家不是下家,不能吃
    got = g.resolve_claims({1: None, 2: "pung", 3: None})
    assert got == 2 and g.turn == 2 and g.phase == "discard" and g.melds[2][0].kind == "pung"


def test_mahjong_win_on_discard_beats_pung_and_scores_balance():
    hand0 = [0, 1, 2, 9, 10, 11, 18, 19, 20, 27, 27, 27, 31, 31, 31, 33]   # 聽白
    g = _rig([hand0 + [5], [33, 33] + list(range(3, 17)), list(range(1, 17)), list(range(2, 18))])
    g.turn = 0
    g.hands[1] = [33, 33] + [12] * 2 + list(range(18, 30))
    assert g.discard(0, 5)
    g.turn = 1
    g.phase = "discard"
    g.hands[1].append(4)
    assert g.discard(1, 33)
    g.resolve_claims({0: "win", 2: None, 3: None})
    assert g.winner == 0 and g.loser == 1 and sum(g.scores) == 0 and g.scores[0] > 0
    names = [n for n, _t in g.result_tai]
    assert "莊家" in names and "門清" in names and "中" in names


def test_mahjong_ai_games_finish_and_conserve_tiles():
    for seed in range(25):
        g = mj.Game(random.Random(seed), dealer=seed % 4)
        n = 0
        while not g.over:
            n += 1
            assert n < 2000
            if g.phase == "discard":
                act = ai.turn(g, g.turn)
                if act[0] == "win":
                    g.declare_self_win(g.turn)
                elif act[0] == "kong":
                    g.self_kong(g.turn, act[1])
                else:
                    g.discard(g.turn, act[1])
            else:
                g.resolve_claims({p: ai.claim(g, p) for p in range(4) if p != g.last_discard[0]})
        tiles = (sum(len(h) for h in g.hands) + sum(len(m.tiles) for ms in g.melds for m in ms)
                 + sum(len(f) for f in g.flowers) + sum(len(d) for d in g.discards) + len(g.wall))
        assert tiles == 144 and sum(g.scores) == 0


# ── 視窗 ──────────────────────────────────────────────────────────────

def _board(**pieces):
    """`r7_3=5`：第 7 欄、第 3 列放紅俥；b 開頭是黑方。"""
    b = [0] * 90
    for where, kind in pieces.items():
        x, y = (int(n) for n in where[1:].split("_"))
        b[xq.idx(x, y)] = kind if where[0] == "r" else -kind
    return b


@pytest.mark.parametrize("move, text", [
    (((7, 7), (4, 7)), "炮二平五"), (((1, 9), (2, 7)), "傌八進七"), (((8, 9), (8, 8)), "俥一進一"),
    (((7, 0), (6, 2)), "馬8進7"), (((7, 2), (4, 2)), "砲8平5"), (((4, 6), (4, 5)), "兵五進一"), (((2, 3), (2, 4)), "卒3進1"),
])
def test_xiangqi_moves_are_written_the_usual_way(move, text):
    assert xq.notation(xq.initial(), tuple(xq.idx(*p) for p in move)) == text


def test_xiangqi_notation_when_two_pieces_share_a_line():
    b = _board(r4_9=1, b4_0=1, r1_3=5, r1_7=5, b6_2=6, b6_6=6)
    assert xq.notation(b, (xq.idx(1, 3), xq.idx(1, 5))) == "前俥退二"
    assert xq.notation(b, (xq.idx(1, 7), xq.idx(5, 7))) == "後俥平四"
    assert xq.notation(b, (xq.idx(6, 6), xq.idx(6, 8))) == "前砲進2"          # 黑方往下走是前進
    assert xq.notation(b, (xq.idx(6, 2), xq.idx(6, 1))) == "後砲退1"
    pawns = _board(r4_1=7, r4_2=7, r4_3=7)
    assert [xq.notation(pawns, (xq.idx(4, y), xq.idx(5, y))) for y in (1, 2, 3)] == ["前兵平四", "中兵平四", "後兵平四"]
    pairs = _board(r4_1=7, r4_2=7, r2_1=7, r2_3=7)
    assert xq.notation(pairs, (xq.idx(4, 1), xq.idx(5, 1))) == "前五平四" and xq.notation(pairs, (xq.idx(2, 3), xq.idx(2, 2))) == "後七進一"


def test_xiangqi_notation_tells_every_opening_move_apart():
    rng = random.Random(8)
    for _ in range(12):
        b, s = xq.initial(), xq.RED
        for _ply in range(60):
            moves = xq.legal_moves(b, s)
            if not moves:
                break
            plain = [m for m in moves if abs(b[m[0]]) not in (xq.ADVISOR, xq.ELEPHANT)]
            assert len({xq.notation(b, m) for m in plain}) == len(plain)
            b, s = xq.apply(b, rng.choice(moves)), -s


def test_xiangqi_looking_back_does_not_touch_the_game(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(3))
    try:
        g = w.game
        w.step(-1)
        assert w.peek is None                                         # 還沒走，沒有可以回頭看的
        rng = random.Random(5)
        for _ in range(40):
            g.play(rng.choice(g.moves()))
        now = list(g.board)
        w.render()
        texts = [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]
        assert xq.notation(w._board_after(39), g.history[39][0]) in texts and "20" in texts
        w.step(-1)
        assert w.peek == 39
        w.look_at(0)
        assert w.peek == 0 and w._board_after(0) == xq.initial()
        w.step(-1)
        assert w.peek == 0 and g.board == now and len(g.history) == 40
        w.click_point(xq.idx(4, 9))                                   # 點棋盤只是回到現在，不會選到棋子
        assert w.peek is None and w.sel is None and g.board == now
        w.look_at(3)
        w.undo()
        assert w.peek is None
        w.look_at(3)
        w.new_game()
        assert w.peek is None
    finally:
        w.close()


def test_xiangqi_window_click_move_and_ai_reply(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(3))
    try:
        g = w.game
        f, t = next(m for m in g.moves() if g.board[m[0]] == xq.PAWN)
        w.click_point(f)
        assert w.sel == f
        w.click_point(t)
        assert g.board[t] == xq.PAWN and w.thinking
        for _ in range(200):
            tk_root.update()
            if not w.thinking:
                break
            tk_root.after(20)
        assert g.turn == xq.RED and len(g.history) == 2              # 電腦也回了一步
        w.undo()
        assert not g.history
    finally:
        w.close()


def test_mahjong_window_plays_a_hand_and_records(tk_root, tmp_path):
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    path = tmp_path / "r.json"
    w = MahjongWindow(tk_root, records_path=str(path), rng=random.Random(4))
    try:
        for _ in range(3000):
            g = w.game
            if g.over:
                break
            w.cancel()
            if g.phase == "discard":
                if g.turn == 0:
                    if g.can_self_win(0):
                        w.self_win()
                    else:
                        w.discard(ai.discard(g, 0))
                else:
                    w._ai_turn()
            else:
                mine = ai.claim(g, 0) if g.last_discard[0] != 0 else None
                w.resolve(mine)
        assert w.game.over
        data = json.loads(path.read_text(encoding="utf-8"))
        assert sum(data["mahjong"][k] for k in ("win", "loss", "draw")) == 1
        total = list(w.round.score)
        w._light_all()
        w.go_on()
        assert not w.game.over and w.round.score == total and w.round.number == 2       # 下一局:累計分數保留
    finally:
        w.close()


# ── 橋牌 ──────────────────────────────────────────────────────────────

def test_bridge_bidding_contract_and_follow_suit():
    from cmuh_common.cards.deck import Card
    from cmuh_common.tablegames import bridge as br
    g = br.Game(random.Random(1), dealer=0)
    assert g.bid(0, (1, 2)) and not g.bid(1, (1, 1))           # 要比前面大
    assert g.bid(1, None) and g.bid(2, (2, 2)) and g.bid(3, None)
    assert g.bid(0, None) and g.phase == "bidding"
    assert g.bid(1, None)                                        # 有叫品後連三家 pass:開始打
    assert g.phase == "play" and g.contract == (2, 2) and g.declarer == 0 and g.dummy == 2
    assert g.turn == 1 and g.controller(2) == 0                  # 西家首攻;夢家由你出
    lead = g.ai_card(1)
    assert g.play(1, lead)
    same = [c for c in g.hands[2] if c.suit == lead.suit]
    if same:
        other = next((c for c in g.hands[2] if c.suit != lead.suit), None)
        if other is not None:
            assert not g.play(2, other)                          # 有同花色要跟
    assert br.hcp([Card(1, 0), Card(13, 1), Card(12, 2), Card(11, 3)]) == 10


def test_bridge_scoring():
    from cmuh_common.tablegames import bridge as br
    g = br.Game(random.Random(2))
    g.contract, g.declarer = (4, 3), 0                           # 4♠ 做成剛好:120 + 300
    g.tricks_won = [10, 3]
    assert g.score() == (420, 0, True) and g.result() == "win"
    g.contract = (3, 4)                                          # 3NT 多一墩:100 + 30 + 300
    g.tricks_won = [10, 3]
    assert g.score()[0] == 430
    g.contract = (4, 2)
    g.tricks_won = [8, 5]                                        # 差兩墩:對方 100
    assert g.score() == (0, 100, False) and g.result() == "loss"


def test_bridge_ai_deals_finish():
    from cmuh_common.tablegames import bridge as br
    for seed in range(40):
        g = br.Game(random.Random(seed), dealer=seed % 4)
        n = 0
        while g.phase != "over":
            n += 1
            assert n < 300
            if g.phase == "bidding":
                g.bid(g.turn, g.ai_bid(g.turn))
            else:
                g.play(g.turn, g.ai_card(g.turn))
        assert sum(g.tricks_won) == 13


def test_bridge_window_plays_a_deal_and_records(tk_root, tmp_path):
    from cmuh_common.tablegames import bridge as br
    from cmuh_common.tablegames.bridge_ui import BridgeWindow
    path = tmp_path / "r.json"
    w = BridgeWindow(tk_root, records_path=str(path), rng=random.Random(5))
    try:
        for _ in range(400):
            g = w.game
            if g.phase == "over":
                break
            w.cancel()
            if g.phase == "bidding":
                if g.turn == 0:
                    w.bid(g.ai_bid(0))
                else:
                    w._ai_bid()
            elif w._human_controls(g.turn):
                w.play(g.turn, g.ai_card(g.turn))
            else:
                w._ai_play()
        assert w.game.phase == "over"
        assert sum(json.loads(path.read_text(encoding="utf-8"))["bridge"][k] for k in ("win", "loss", "draw")) == 1
        assert br.team(0) == 0
    finally:
        w.close()


# ── 外審第 1 輪 ───────────────────────────────────────────────────────

def test_mahjong_no_self_draw_after_chow_or_pung():
    hand0 = [0, 1, 9, 10, 11, 18, 19, 20, 27, 27, 27, 31, 31, 31, 33, 33]     # 吃 2 萬就胡
    g = _rig([hand0, list(range(3, 19)), list(range(2, 18)), [2] + list(range(4, 19))])
    g.turn, g.phase = 3, "discard"
    g.hands[3].append(5)
    assert g.discard(3, 2)                                       # 左家(上家)打二萬
    assert "win" in g.claim_options(0) and ("chow", 0, 1) in g.claim_options(0)
    g.resolve_claims({0: ("chow", 0, 1), 1: None, 2: None})
    assert g.turn == 0 and g.phase == "discard"
    assert not g.can_self_win(0) and not g.declare_self_win(0)    # 吃來的牌不能自摸


def test_mahjong_ai_claims_exposed_kong():
    g = _rig([[7, 7, 7] + list(range(9, 22)), list(range(0, 7)) + list(range(22, 31)), list(range(2, 18)),
              list(range(3, 19))])
    g.turn, g.phase = 1, "discard"
    g.hands[1].append(7)
    assert g.discard(1, 7)
    assert "kong" in g.claim_options(0)
    assert ai.claim(g, 0) == "kong"


def test_xiangqi_move_limit_draw_is_terminal():
    g = xq.Game(rng=random.Random(1))
    g.history = [((0, 0), 0)] * (xq.MAX_PLIES - 1)               # 下一手就是第 300 手
    mv = g.moves()[0]
    assert g.play(mv) and g.over and g.drawn and g.winner == 0
    assert not g.play(g.moves()[0] if g.moves() else (0, 0))     # 和棋之後不能再下
    assert g.undo() and not g.over


def test_bridge_dealer_rotates_from_real_dealer_after_pass_out(tk_root, tmp_path):
    from cmuh_common.tablegames.bridge_ui import BridgeWindow
    w = BridgeWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    try:
        w.cancel()
        w.game.dealer = 1                                        # 四家 pass 重發:引擎已經換成西家發牌
        w.game.phase = "over"
        w.recorded = True
        w.new_deal()
        assert w.dealer == 2 and w.game.dealer == 2
    finally:
        w.close()


def test_bridge_click_on_covered_card_does_not_play_neighbor(tk_root, tmp_path):
    from cmuh_common.tablegames import bridge_ui
    w = bridge_ui.BridgeWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    try:
        w.cancel()
        g = w.game
        g.phase, g.turn, g.contract, g.declarer = "play", 0, (1, 4), 0
        g.legal_cards = lambda p: list(g.hands[p])               # 整手都能出:每一張都登記可點區塊
        w.render()
        south = sorted((h[0], h[2]) for h in w.hits)
        assert len(south) == 13
        for (_a1, a2), (b1, _b2) in zip(south, south[1:], strict=False):
            assert a2 <= b1 + .01                                # 被蓋住的牌只點得到露出來那段,不會點到隔壁
        target = g.hands[0][5]
        x1, x2 = south[5]
        w.click_at((x1 + x2) / 2, w.H - bridge_ui.CH)            # 點第 6 張露出來的地方
        assert target not in g.hands[0]
    finally:
        w.close()



def test_bridge_click_on_ineligible_card_edge_is_consumed(tk_root, tmp_path):
    """外審第 2 輪:點在不能出的牌的左邊界,不能打出底下那張能出的牌。"""
    from cmuh_common.tablegames import bridge_ui
    w = bridge_ui.BridgeWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(5))
    try:
        w.cancel()
        g = w.game
        g.phase, g.turn, g.contract, g.declarer = "play", 0, (1, 4), 0
        first = g.hands[0][0]
        g.legal_cards = lambda p: [first]                        # 只有第一張能出
        w.render()
        before = list(g.hands[0])
        x_second = sorted(h[0] for h in w.hits)[1]               # 第二張(不能出)的左邊界
        w.click_at(x_second, w.H - bridge_ui.CH)
        assert g.hands[0] == before and not g.trick              # 沒有出牌
        assert "不能出" in w.msg.cget("text")
    finally:
        w.close()
