"""麻將一輪四局：台數、連莊、付分、牌友的打法、聽牌提示、胡牌收藏。"""
from __future__ import annotations

import json
import random
from datetime import date

import pytest

from cmuh_common.tablegames import mahjong as mj, mahjong_ai as ai, mahjong_book as book, mahjong_read, mahjong_tai as tai
from cmuh_common.tablegames.mahjong_round import Round

E, S, W, N, RED, GREEN, WHITE = range(27, 34)
A, B, C = 0, 9, 18                                              # 一萬、一筒、一條


def _won(hand, win, *, melds=(), flowers=(), drawn=False, p=2, dealer=1, loser=3, wind=0, again=0, live=30, **more):
    """`p` 胡了 `win`；`hand` 不含這一張。回傳那一局。"""
    game = mj.Game(random.Random(1), dealer, wind, again)
    game.hands[p] = sorted([*hand, win])
    game.melds[p] = [mj.Meld(kind, list(tiles), open_=kind != "hidden") for kind, tiles in melds]
    for meld in game.melds[p]:
        meld.kind = "kong" if meld.kind == "hidden" else meld.kind
    game.flowers[p] = list(flowers)
    game.wall = game.wall[:mj.DEAD_WALL + live]
    game.win_tile = game.last_drawn = win
    for name, value in more.items():
        setattr(game, name, value)
    game._finish(p, None if drawn else loser)
    return game


def _names(game):
    return dict(game.result_tai)


CHOWS = [A, A + 1, A + 2, A + 3, A + 4, A + 5, B, B + 1, B + 2, C, C + 1, C + 2]


def test_a_plain_hand_and_a_single_wait():
    assert _names(_won([*CHOWS, C + 3, C + 4, 24, 24], C + 5)) == {"門清": 1, "平胡": 2}        # 等三、六條
    assert _names(_won([*CHOWS, C + 3, C + 5, 24, 24], C + 4)) == {"門清": 1, "獨聽": 1}        # 中洞：不算平胡
    assert _names(_won([*CHOWS, C + 3, C + 4, 24, 24], C + 5, drawn=True)) == {"門清自摸": 3}
    assert _names(_won([*CHOWS, C + 3, C + 4, 24, 24], C + 5, flowers=[36])) == {"門清": 1}     # 有花（不是自己的位置）也不是平胡


@pytest.mark.parametrize(("hand", "win", "want"), [
    ([E] * 3 + [S] * 3 + [W] * 3 + [N, N] + [A, A + 1, A + 2] + [B, B], N, "大四喜"),
    ([E] * 3 + [S] * 3 + [W] * 3 + [N] + [A, A + 1, A + 2] + [B] * 3, N, "小四喜"),
    ([RED] * 3 + [GREEN] * 3 + [WHITE, WHITE] + [A, A + 1, A + 2] + [B, B + 1, B + 2] + [C, C], WHITE, "大三元"),
    ([RED] * 3 + [GREEN] * 3 + [WHITE] + [A, A + 1, A + 2] + [B, B + 1, B + 2] + [C] * 3, WHITE, "小三元"),
])
def test_big_honour_hands_do_not_count_their_parts_again(hand, win, want):
    got = _names(_won(hand, win))
    assert got[want] == tai.TAI[want] and not {"圈風", "門風", "中", "發", "白"} & got.keys()


def test_the_wind_of_the_round_and_of_the_seat():
    hand = [*CHOWS[:9], E, E, 24, 24, C, C + 1, C + 2]
    assert _names(_won(hand, E)).get("圈風") == 1 and "門風" not in _names(_won(hand, E))
    assert _names(_won(hand, E, wind=1, dealer=2, loser=3)).get("門風") == 1


def test_own_triplets_and_one_finished_by_someone_else():
    three = [A] * 3 + [B] * 3 + [C + 4] * 3
    rest = [C, C + 1, C + 2, 24, 24]
    assert _names(_won([*three, *rest, E, E], E))["三暗刻"] == 2                              # 第四組是別人打的：只有三組
    assert _names(_won([*three, *rest, E, E], E, drawn=True))["四暗刻"] == 5
    five = _names(_won([*three, E, E, E, S, S, S, 24], 24, drawn=True))
    assert five["五暗刻"] == 8 and five["碰碰胡"] == 4 and "門清自摸" in five
    assert _names(_won([*three[3:], *rest, E, E], E, drawn=True, melds=[("hidden", [A] * 4)]))["四暗刻"] == 5      # 暗槓也算
    assert "三暗刻" not in _names(_won([*three[3:], *rest, E, E], E, drawn=False, melds=[("pung", [A] * 3)]))


def test_the_way_with_the_most_tai_is_taken():
    hand = [A] * 3 + [A + 1] * 3 + [A + 2] * 3 + [B] * 3 + [C] * 3 + [E]                    # 一一一二二二三三三萬：刻子比順子多台
    got = _names(_won(hand, E, drawn=True))
    assert got["五暗刻"] == 8 and got["碰碰胡"] == 4


def test_suits_flowers_and_last_tiles():
    one = [A, A + 1, A + 2, A + 3, A + 4, A + 5, A + 6, A + 7, A + 8, A, A, A, A + 1, A + 2, A + 4, A + 4]
    assert _names(_won(one, A + 3))["清一色"] == 8
    assert _names(_won([*one[:9], E, E, E, A + 1, A + 2, S, S], A + 3))["混一色"] == 4
    honours = [E, E, S, S, W, W, W, N, N, N, RED, RED, RED, GREEN, GREEN, GREEN]
    assert _names(_won([*honours[:3], S, S, *honours[4:]][:16], E))["字一色"] == 16
    plain = [*CHOWS, C + 3, C + 4, 24, 24]
    assert _names(_won(plain, C + 5, flowers=[34, 35, 36, 37, 39])).items() >= {"花槓": 2, "花牌": 1}.items()
    assert _names(_won(plain, C + 5, live=0))["河底撈魚"] == 1 and _names(_won(plain, C + 5, live=0, drawn=True))["海底撈月"] == 1
    assert _names(_won(plain, C + 5, drawn=True, after_kong=True))["槓上開花"] == 1


def test_begging_for_the_last_tile():
    melds = [("chow", [A, A + 1, A + 2]), ("pung", [B] * 3), ("chow", [C, C + 1, C + 2]), ("pung", [C + 8] * 3), ("chow", [B + 3, B + 4, B + 5])]
    got = _names(_won([E], E, melds=melds))
    assert got["全求人"] == 2 and "獨聽" not in got and "門清" not in got
    chows = [("chow", [t, t + 1, t + 2]) for t in (A, A + 3, B, B + 3, C)]
    got = _names(_won([24], 24, melds=chows))                                    # 只等一張：全是順子也不算平胡
    assert got["全求人"] == 2 and "平胡" not in got


# ── 莊家和付分 ──
def test_the_dealer_pays_and_gets_more_and_repeats_add_up():
    hand, win = [*CHOWS, C + 3, C + 4, 24, 24], C + 5
    base = mj.BASE + 3 * mj.PER_TAI                                                          # 門清 1、平胡 2
    assert _won(hand, win, loser=3).scores == [0, 0, base, -base]
    off = _won(hand, win, loser=1, again=2)
    assert _names(off).items() >= {"莊家": 1, "連2拉2": 4}.items() and off.scores[1] == -(base + 5 * mj.PER_TAI)
    drawn = _won(hand, win, drawn=True, again=1)                                             # 門清自摸 3；莊家多付 1＋2 台
    assert "莊家" not in _names(drawn) and drawn.scores == [-base, -(base + 3 * mj.PER_TAI), 3 * base + 3 * mj.PER_TAI, -base]
    own = _won(hand, win, p=1, loser=2, again=1)
    assert _names(own).items() >= {"莊家": 1, "連1拉1": 2}.items()


def test_a_round_is_four_hands_and_the_dealer_stays_at_most_twice_more():
    r, seats = Round(2, 1), []
    game = mj.Game(random.Random(1), 2)
    for winner in (2, None, 2, 0):
        seats.append((r.number, r.dealer, r.again))
        game.winner, game.exhausted, game.scores = winner, winner is None, [10, -10, 0, 0]
        assert r.settle(game) and not r.settle(game)                                        # 同一局只記一次
        if not r.over:
            r.next_hand(game)
    assert seats == [(1, 2, 0), (2, 2, 1), (3, 2, 2), (4, 3, 0)]
    assert r.over and r.score == [40, -40, 0, 0] and r.places()[0] == 0 and r.result() == "win"


def test_rounds_of_computers_finish_and_the_scores_cancel_out():
    for seed in range(6):
        rng, r = random.Random(seed), Round(seed % 4)
        while True:
            game = mj.Game(random.Random(rng.random()), r.dealer, r.wind, r.again)
            while not game.over:
                if game.phase == "discard":
                    p = game.turn
                    kind, *tile = ai.turn(game, p, ("normal", "hard")[seed % 2])
                    assert {"win": game.declare_self_win, "kong": game.self_kong, "discard": game.discard}[kind](p, *tile)
                else:
                    game.resolve_claims({p: ai.claim(game, p) for p in range(4) if p != game.last_discard[0]})
            r.settle(game)
            if game.winner is not None:
                assert game.win_tile in game.hands[game.winner] or game.discards == [[]] * 4
            if r.over:
                break
            r.next_hand(game)
        assert sum(r.score) == 0


# ── 牌友和提示 ──
def test_the_computer_only_uses_what_it_can_see():
    rng = random.Random(4)
    for seed in range(12):
        game = mj.Game(random.Random(seed))
        for _ in range(30):
            if game.over:
                break
            if game.phase == "claim":
                game.resolve_claims({p: ai.claim(game, p) for p in range(4) if p != game.last_discard[0]})
                continue
            p, level = game.turn, rng.choice(list(ai.LEVELS))
            before = ai.turn(game, p, level)
            hidden = [t for q in range(4) if q != p for t in game.hands[q]] + game.wall
            keep, size = ([list(h) for h in game.hands], list(game.wall)), [len(h) for h in game.hands]
            rng.shuffle(hidden)
            for q in range(4):
                if q != p:
                    game.hands[q] = [hidden.pop() for _ in range(size[q])]
            game.wall = hidden
            assert ai.turn(game, p, level) == before
            game.hands, game.wall = keep
            {"win": game.declare_self_win, "kong": game.self_kong, "discard": game.discard}[before[0]](p, *before[1:])


def test_the_friends_play_differently():
    game = mj.Game(random.Random(1), dealer=0)
    for p in (1, 2, 3):                                                                    # 離胡很遠，有一對八筒
        game.hands[p] = [0, 4, 8, 9, 13, 16, 16, 18, 22, 26, 28, 29, 31, 32, 2, 11]
    game.last_discard, game.phase = (0, 16), "claim"
    assert ai.claim(game, 1) == "pung" and ai.claim(game, 2) is None


def test_someone_close_to_winning_is_not_fed():
    game = mj.Game(random.Random(1), dealer=2)
    game.hands[2] = [0, 4, 8, 9, 13, 16, 16, 18, 22, 26, 28, 29, 31, 32, 2, 11, 20]
    game.melds[1] = [mj.Meld("pung", [t] * 3) for t in (5, 6, 7)]
    game.discards[1] = [13, 27, 30, 33, 3, 17]                    # 吃碰三組、打過六張：大約一半已經在等牌
    assert mahjong_read.near(game, 2) == [1] and ai.discard(game, 2) == 13


def test_waiting_for_a_fifth_copy_is_not_waiting():
    game = mj.Game(random.Random(1))
    game.discards = [[] for _ in range(4)]
    game.melds[0] = [mj.Meld("chow", [t, t + 1, t + 2], True) for t in (B, B + 3, C, C + 3)]
    game.hands[0], game.drew = [A, A, A, A, RED], False
    assert ai.useful([A] * 4, 4) == (1, []) and mj.waits([A] * 4) == []
    assert [(c.tile, c.wants) for c in ai.choices(game, 0) if c.shanten == 0] == [(A, [RED])]
    game.discards[1] = [RED] * 3
    assert "等，" not in ai.advice(game)[1]


def test_hints_say_why():
    game = mj.Game(random.Random(1))
    game.discards = [[] for _ in range(4)]
    game.hands[0] = sorted([*CHOWS, C + 3, C + 4, 24, 24, E])
    game.drew = False
    tile, why = ai.advice(game)
    assert tile == E and "聽牌" in why and "三條" in why and "六條" in why
    game.hands[0] = sorted([*CHOWS, C + 3, C + 4, 24, 24])
    game.last_discard, game.phase = (3, C + 5), "claim"
    assert ai.claim_advice(game) == "可以胡了。"
    game.hands[0] = [0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 27, 27, 28, 29, 31, 32]
    assert ai.goal(game) == "萬子和字牌有 14 張，可以試試混一色（4 台）。"
    game.hands[0] = [0, 3, 5, 9, 11, 14, 18, 20, 23, 27, 28, 29, 31, 6, 16, 25]
    assert ai.goal(game) == ""


# ── 視窗 ──
@pytest.fixture
def window(tk_root, tmp_path):
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    w = MahjongWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(7))
    w.cancel()
    yield w
    w.close()


def _texts(w, shown=True):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text" and (not shown or w.cv.itemcget(i, "state") != "hidden")]


def _you_win(w):
    game = w.game = mj.Game(random.Random(3), w.round.dealer, w.round.wind, w.round.again)
    game.hands[0], game.melds[0], game.flowers[0] = sorted([*CHOWS, C + 3, C + 4, 24, 24]), [], []
    game.last_discard, game.phase, game.turn = (3, C + 5), "claim", 3
    game.discards[3].append(C + 5)
    w.resolve("win")
    w.cancel()


def test_the_tiles_that_leave_you_waiting_are_marked(window):
    w, game = window, window.game
    game.turn, game.phase, game.hands[0] = 0, "discard", sorted([*CHOWS, C + 3, C + 4, 24, 24, E])
    w.render()
    dots = [i for i in w.cv.find_all() if w.cv.type(i) == "oval" and w.cv.itemcget(i, "fill") == "#e9bc62"]
    assert dots and "聽" not in _texts(w) and "聽" in _texts(w, shown=False)
    box = next(box for box, mark in w.hover._marks.items() if mark[2] == f"wait{E}")
    w.hover._at = (box[0] + box[2]) / 2 * w.s + w.ox, (box[1] + box[3]) / 2 * w.s + w.oy
    w.hover.again()
    said = _texts(w)
    assert "聽" in said and sum("剩" in text and "台" in text for text in said) == 2
    w.discard(E)
    w.cancel()
    assert game.phase == "claim" or game.turn != 0
    w.render()
    assert "聽" in _texts(w)                                                               # 打出去之後一直看得到


def test_the_tai_light_up_one_by_one_and_a_click_shows_all(window):
    w = window
    _you_win(w)
    count = len(w.game.result_tai)
    assert count >= 2 and w._lit == 0 and "0 台" in _texts(w) and w._score(0) == "0"          # 還沒亮完，不先說出分數
    said = w.msg.cget("text")
    assert said.startswith("你胡") and "分" not in said
    w._light()
    assert w._lit == 1 and f"{w.game.result_tai[0][1]} 台" in _texts(w)
    w.click_at(500, 300)
    assert w._lit == count and f"{sum(n for _name, n in w.game.result_tai)} 台" in _texts(w) and w._score(0).startswith("+")
    assert "第 2 局" in _texts(w)
    said = w.msg.cget("text")
    assert "分。" in said and "按 Enter 打第 2 局" in said
    w.go_on()
    assert w.round.number == 2 and not w.game.over


def test_the_first_time_is_kept_in_the_collection(window, tmp_path):
    w = window
    _you_win(w)
    path = str(tmp_path / "r.json")
    kept = book.load(path)
    assert "平胡" in kept and kept["平胡"]["n"] == 1 and kept["平胡"]["day"] == date.today().isoformat() and "平胡" in w._new
    assert sum(map(len, kept["平胡"]["tiles"])) == 17 and "門清" not in kept
    first = kept["平胡"]["tiles"]
    assert "平胡" not in book.add(path, w.game, date(2030, 1, 1))
    again = book.load(path)["平胡"]
    assert again["n"] == 2 and again["tiles"] == first and again["day"] != "2030-01-01"
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["mahjong"]["win"] == 1      # 戰績還在
    w._light_all()
    w.toggle_book()
    said = _texts(w)
    assert "胡牌收藏" in said and all(kind.name in said for kind in tai.KINDS) and not any(hit[1] > 700 for hit in w.hits)
    w.toggle_book()
    assert "第 2 局" in _texts(w)


def test_a_broken_collection_does_not_stop_the_page(window, tmp_path):
    (tmp_path / "r.json").write_text(json.dumps({book.KEY: {"平胡": {"tiles": [["x", None, 99], 3], "n": "?"}, "沒有這種": {}, "獨聽": 5}}), encoding="utf-8")
    assert list(book.load(str(tmp_path / "r.json"))) == ["平胡"]
    window.toggle_book()
    assert "胡牌收藏" in _texts(window)


def test_the_result_stays_when_the_last_hand_was_a_draw(window):
    w = window
    w.stop_turn()
    w.round.number, w.game.exhausted = 4, True
    w._finish()
    assert w.round.over
    w.go_on()                                                                    # 馬上按，不等台數
    assert w._closed and not w._after and "四局打完" in w.msg.cget("text")
    w.render()
    assert w.fx.pending or w.fx.state is not None


def test_four_hands_then_the_table_and_the_record_against_each_friend(window, tmp_path):
    w = window
    for number in range(1, 5):
        assert w.round.number == number
        _you_win(w)
        w._light_all()
        assert ("這一輪的結果" if number == 4 else f"第 {number + 1} 局") in _texts(w)
        w.go_on()
        w.cancel()
    assert w._closed and "四局打完" in _texts(w) and w.finished()
    assert sum(text == "對你 0 勝 1 負" for text in _texts(w)) == 3
    data = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert data["mahjong"]["win"] == 4 and data["mahjong_friends"]["阿急"]["win"] == 1 and "friends" not in data
    assert w.fx.title == "這一輪第一名！"
    w.render()                                                                   # 改大小、開收藏都會重畫：結果不能不見
    assert w.fx.pending or w.fx.state is not None
    w.fx.again()
    assert w.round.number == 1 and w.round.score == [0] * 4 and not w._closed


def test_every_kind_in_the_collection_can_happen():
    """收藏裡的名稱和算台數的名稱一致，不會有永遠收不到的。"""
    from pathlib import Path
    source = Path(tai.__file__).read_text(encoding="utf-8").split("class Split")[1]
    assert len(tai.KINDS) == len(tai.TAI) == 20
    assert all(f'"{kind.name}"' in source for kind in tai.KINDS)
