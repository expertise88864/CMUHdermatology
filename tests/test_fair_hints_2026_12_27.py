"""提示說得出理由、難度名副其實、先出的人輪流、橋牌看同伴叫的牌、麻將搶槓。"""
import datetime
import itertools
import random
from types import SimpleNamespace

import pytest

from cmuh_common.cards import bigtwo, pickred, players
from cmuh_common.cards.deck import Card
from cmuh_common.minesweeper import engine, solver
from cmuh_common.tablegames import bridge as br, checkers, deduction as dd, mahjong as mj, mahjong_ai as ai, nonogram, sudoku

C = "♣♦♥♠"


def card(text):
    return Card({"A": 1, "J": 11, "Q": 12, "K": 13}.get(text[1:]) or int(text[1:]), C.index(text[0]))


# ── 踩地雷 ──
def _all_layouts(b):
    hidden = [i for i in range(b.n) if not b.opened[i]]
    for put in itertools.product(range(b.cap + 1), repeat=len(hidden)):
        mines = dict(zip(hidden, put, strict=True))
        if sum(put) == b.mines and all(sum(mines.get(j, 0) for j in b.nb[i]) == b.number(i) for i in range(b.n) if b.opened[i]):
            yield mines


def test_the_minesweeper_hint_is_never_wrong_about_guessing():
    """小盤面把每一種可能都列出來對答案：有一定安全的格子就要找到，沒有才能說要猜。"""
    rng, seen = random.Random(3), {True: 0, False: 0}
    for _ in range(260):
        b = engine.Board(rng.choice([m.id for m in engine.MODES]), 4, 4, rng.randint(3, 5))
        first = rng.randrange(b.n)
        b.set_layout(b.random_layout(first, rng))
        b.reveal(first)
        for i in rng.sample(range(b.n), 3):
            if not b.opened[i] and not b.mine[i] and not b.over:
                b.reveal(i)
        hidden = {i for i in range(b.n) if not b.opened[i]}
        if b.over or len(hidden) > (7 if b.cap == 2 else 12):
            continue
        safe = hidden - {i for mines in _all_layouts(b) for i, n in mines.items() if n}
        hint = solver.safe_hint(b)
        assert (hint in safe) if safe else hint is None
        assert solver.must_guess(b) is (not safe)
        seen[bool(safe)] += 1
    assert seen[True] > 60 and seen[False] > 5


def test_every_day_has_its_own_board():
    days = [(datetime.date(2027, 1, 1) + datetime.timedelta(days=n)).isoformat() for n in range(1500)]
    assert len({engine.daily_seed(day) for day in days}) == 1500


# ── 數獨、數織、跳棋 ──
@pytest.mark.parametrize("level", list(sudoku.LEVELS))
def test_sudoku_levels_mean_what_they_say(level):
    for seed in range(4):
        puzzle, solution = sudoku.generate(level, random.Random(seed))
        assert sudoku.count_solutions(puzzle) == 1
        assert sudoku.solvable(puzzle, pairs=False) is (level != "hard") and sudoku.solvable(puzzle, pairs=True)
        grid, said = list(puzzle), []
        while (step := sudoku.next_step(grid, solution)) is not None:
            assert step.value == solution[step.cell]
            grid[step.cell] = step.value
            said.append(step.why)
        assert grid == solution and not any("多想幾步" in why for why in said)
        assert any("所以" in why for why in said) is (level == "hard")


def test_the_nonogram_hint_points_at_a_line_that_proves_it():
    rows, cols, solution = nonogram.generate(10, random.Random(4))
    game = nonogram.Game(rows, cols, solution)
    wrong = solution.index(0)
    game.marks[wrong] = 1
    assert game.why()[:2] == (wrong, 2) and "先改過來" in game.why()[2]
    while (step := game.hint()) is not None:
        assert (step[1] == 1) == bool(solution[step[0]])
        assert step[2].startswith(("看第", f"第 {wrong // 10 + 1} 列"))
    assert game.solved


def test_checkers_offers_no_level_that_is_not_stronger():
    """困難要真的贏得過普通，不然就不要放。"""
    assert list(checkers.LEVELS) == ["easy", "normal", "hard"]
    won = 0
    for n in range(6):
        game = checkers.Game(2, rng=random.Random(n // 2))
        for _ in range(4):
            game.play(*game.rng.choice(game.moves())[:2])
        while not game.over:
            game.play(*game.suggest("hard" if game.turn == n % 2 else "normal"))
        won += game.winner == n % 2
    assert won >= 5


# ── 推理晚宴 ──
def test_you_choose_which_card_to_show():
    game = dd.Game(random.Random(2))
    game.hands[0] = [dd.SUSPECTS[0], dd.TOOLS[0], *game.hands[0][2:]]
    for q in (1, 2, 3):
        game.hands[q] = [c for c in game.hands[q] if c not in (dd.SUSPECTS[0], dd.TOOLS[0])]
    asker, trio = dd.PLAYERS - 1, (dd.SUSPECTS[0], dd.TOOLS[0], dd.ROOMS[0])
    assert game.yours_to_show(asker, trio)[:2] == [dd.SUSPECTS[0], dd.TOOLS[0]]
    game.turn = asker
    assert game.suggest(asker, trio, dd.TOOLS[0]) == (0, dd.TOOLS[0])
    assert game.know[asker].has[dd.TOOLS[0]][0] is True and game.know[asker].has[dd.SUSPECTS[0]][0] is None


# ── 撲克牌 ──
def test_the_next_player_with_one_card_does_not_get_a_small_one():
    hands = [[card(t) for t in ("♣3", "♦5", "♥9", "♠K")], [card("♦8")], [card(t) for t in ("♣4", "♦4")], [card(t) for t in ("♣6", "♦6")]]
    game = bigtwo.Game(hands=hands)
    game.first, game.turn = False, 0
    assert game.suggest(0) == [card("♠K")]
    for level in ("normal", "hard"):
        assert players.advice(game, level) == [card("♠K")]


def test_hints_follow_the_level(monkeypatch):
    asked = []
    monkeypatch.setattr(players, "_pick", lambda _g, _p, level, _rng, friend: asked.append((level, friend.name)))
    for level in ("easy", "normal", "hard"):
        players.advice(None, level)
    assert asked == [("normal", "你"), ("normal", "你"), ("hard", "你")]


def test_going_first_in_pickred_moves_round_the_table(tk_root, tmp_path):
    from cmuh_common.cards import ui
    window = ui.CardTableWindow(tk_root, game_id="pickred", records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        first = []
        for _ in range(8):
            window.new_game()
            first.append(window.game.turn)
            assert isinstance(window.game, pickred.Game)
        assert sorted(first) == [0, 0, 1, 1, 2, 2, 3, 3] and first[:4] == first[4:]
    finally:
        window.close()


# ── 橋牌 ──
def _deal(*hands):
    game = br.Game(random.Random(0), dealer=0)
    game.hands = [[card(t) for t in hand.split()] for hand in hands]
    return game


WEAK = "♣2 ♣3 ♣4 ♦2 ♦3 ♦4 ♦5 ♥2 ♥3 ♥4 ♠2 ♠3 ♠4"


def test_a_weak_raise_is_not_taken_for_an_opening_hand():
    """1♥ — 2♥ 只表示同伴有 6 到 10 點，13 點的人不能自己叫到四線。"""
    game = _deal("♥A ♥K ♥9 ♥8 ♥7 ♠A ♠4 ♦Q ♦5 ♦2 ♣7 ♣6 ♣5", WEAK, WEAK, WEAK)
    game.bids, game.turn = [(0, (1, 2)), (1, None), (2, (2, 2)), (3, None)], 0
    assert game._shown(2)[0] == 8 and game.think_bid(0)[0] is None
    strong = _deal("♥A ♥K ♥Q ♥8 ♥7 ♠A ♠K ♦Q ♦J ♦2 ♣7 ♣6 ♣5", WEAK, WEAK, WEAK)
    strong.bids, strong.turn = list(game.bids), 0
    assert strong.think_bid(0)[0] == (4, 2)


def test_partner_answering_a_new_suit_is_not_left_there():
    game = _deal("♦A ♦K ♦9 ♦8 ♦7 ♥A ♥4 ♥2 ♠Q ♠5 ♣K ♣6 ♣5", WEAK, WEAK, WEAK)
    game.bids, game.turn = [(0, (1, 1)), (1, None), (2, (1, 3)), (3, None)], 0
    assert game.think_bid(0)[0] is not None


def test_computer_contracts_are_mostly_made():
    made = {True: 0, False: 0}
    for seed in range(36):
        game, rng = br.Game(random.Random(seed), dealer=seed % 4), random.Random(seed)
        while game.phase != "over":
            if game.phase == "bidding":
                assert game.bid(game.turn, game.ai_bid(game.turn))
            else:
                assert game.play(game.turn, game.clever_card(game.turn, rng, 6)[0])
        made[game.score()[2]] += 1
    assert made[True] >= 18, made


def test_thinking_deeper_does_not_look_at_hidden_cards():
    """把看不到的兩手牌對調，選擇不變。"""
    for seed in range(12):
        game = br.Game(random.Random(seed), dealer=seed % 4)
        while game.phase == "bidding":
            game.bid(game.turn, game.ai_bid(game.turn))
        for _ in range(5):
            game.play(game.turn, game.ai_card(game.turn))
        p = game.turn
        hidden = [q for q in range(4) if q not in {p, game.dummy, game.declarer if p == game.dummy else p}]
        a, b = hidden
        if len(game.hands[a]) != len(game.hands[b]):
            continue
        other = game._copy()
        other.hands[a], other.hands[b] = list(game.hands[b]), list(game.hands[a])
        one, two = game._guess(p, random.Random(1)), other._guess(p, random.Random(1))
        assert sorted(c for h in one.values() for c in h) == sorted(c for h in two.values() for c in h) == sorted(game.hands[a] + game.hands[b])
        assert not any((q, c.suit) in game.voids for q, h in one.items() for c in h)


# ── 麻將 ──
def _robbing():
    """右家碰過五萬、又摸到第四張；對家聽五萬。"""
    game = mj.Game(random.Random(1))
    game.flowers = [[] for _ in range(4)]
    game.hands[1] = [4, 9, 9, 10, 11, 12, 20, 21, 22, 27, 27, 28, 30, 31]
    game.melds[1] = [mj.Meld("pung", [4] * 3, src=0)]
    game.hands[2] = [3, 5, 9, 10, 11, 12, 13, 14, 18, 19, 20, 21, 22, 23, 24, 24]
    game.turn, game.phase = 1, "discard"
    return game


def test_a_kong_can_be_robbed():
    game = _robbing()
    assert game.self_kong(1, 4) and game.robbing and game.phase == "claim"
    assert game.claim_options(2) == ["win"] and game.claim_options(0) == []
    assert game.resolve_claims({2: "win"}) == 2
    assert game.winner == 2 and game.loser == 1 and ("搶槓", 1) in game.result_tai
    assert game.melds[1][0].kind == "pung" and len(game.melds[1][0].tiles) == 3 and sum(game.scores) == 0


def test_a_kong_nobody_robs_goes_on():
    game = _robbing()
    tiles = len(game.wall)
    game.self_kong(1, 4)
    assert game.resolve_claims({}) is None and not game.robbing
    assert game.turn == 1 and game.phase == "discard" and game.after_kong and len(game.wall) < tiles
    assert game.melds[1][0].kind == "kong" and len(game.hands[1]) == 14 and not game.can_self_win(2)


def test_the_computer_takes_the_tile_that_makes_it_ready():
    game = mj.Game(random.Random(1))
    game.hands[1] = [0, 1, 2, 3, 4, 5, 9, 10, 11, 18, 19, 27, 27, 23, 24, 31]
    game.last_discard, game.phase = (0, 20), "claim"
    assert mj.shanten(game.hands[1], 0) == 1 and ai.claim(game, 1) == ("chow", 18, 19)


def test_the_computer_does_not_break_its_hand_for_a_kong():
    game = mj.Game(random.Random(1))
    game.hands[1] = [0, 0, 0, 0, 1, 2, 3, 4, 5, 9, 10, 11, 18, 19, 20, 31, 32]          # 拆掉一二三萬就不聽牌了
    game.turn, game.phase, game.drew = 1, "discard", False
    assert game.self_kongs(1) == [0] and ai.turn(game, 1)[0] != "kong"


# ── 繼續上次 ──
def test_the_novel_is_listed_under_carry_on(tk_root, tmp_path):
    from cmuh_common import game_saves
    from cmuh_common.romance import engine as story_engine, slots
    from cmuh_common.romance.ui import RomanceWindow
    saves, save_path = str(tmp_path / "game_saves.json"), str(tmp_path / "romance_save.json")
    story = story_engine.Story(story_engine.Profile(name="小芸", me="f", route=story_engine.SEASON2))
    assert slots.write(slots.slot_path(save_path, 2), story, 0)[0] == "ok"
    window = RomanceWindow(tk_root, save_path=save_path)
    try:
        window.bookmarks = saves
        window.switch_to("romance:2")
        assert window.slot == 2 and window.story is not None
        window.hide()
        (slot, row), = game_saves.saved(saves)
        assert slot == "romance:2" and "小芸" in row["note"] and "第 1 章" in row["note"]
        window.story.ending = next(iter(story_engine.ALL_ENDINGS))
        window._bookmark(2, window.story)
        assert game_saves.saved(saves) == []
    finally:
        window.close()


def test_a_mahjong_hand_from_the_version_before_is_kept(tk_root, tmp_path):
    from cmuh_common import game_saves
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    window = MahjongWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    window.cancel()
    window.game = mj.Game(random.Random(2), dealer=2, round_wind=1)
    hand = list(window.game.hands[0])
    state = {"game": game_saves.pack(window.game), "total": [25, -25, 0, 0], "hands_played": 5, "dealer": 2}
    for name in ("robbing", "again", "win_tile"):
        del state["game"]["fields"][name]
    try:
        window.restore(state)
        assert window.game.hands[0] == hand and window.game.robbing is False and window.game.win_tile is None
        assert (window.round.number, window.round.dealer, window.round.wind) == (1, 2, 1)       # 手上這一局是新一輪的第一局
        state["game"]["fields"]["exhausted"] = True                                             # 舊版停在一局結束
        window.restore(state)
        assert not window.game.over and window.round.number == 1 and not (tmp_path / "r.json").exists()
    finally:
        window.close()


def test_every_level_a_feat_asks_for_can_be_chosen():
    """成就要的難度一定選得到：拿掉一個難度時，成就要跟著改。"""
    from cmuh_common import game_feats
    from cmuh_common.cards import players
    from cmuh_common.gomoku import ai
    from cmuh_common.tablegames import checkers, xiangqi
    levels = {"bigtwo": players.LEVELS, "gomoku": ai.LEVELS, "xiangqi": xiangqi.LEVELS, "checkers": checkers.LEVELS}
    for feat in game_feats.FEATS:
        if feat.game in levels and ("困難" in feat.how or "普通" in feat.how):
            window = SimpleNamespace(level="", hinted=False, n_players=2, vs_ai=True, human=2)
            assert any(feat.test(window, "win") for window.level in levels[feat.game]), feat.id


def test_whose_turn_it_is_shows_without_pillow(tk_root, tmp_path, monkeypatch):
    from cmuh_common import cardart
    from cmuh_common.gomoku.ui import GomokuWindow
    window = GomokuWindow(tk_root, stats_path=str(tmp_path / "g.json"))
    try:
        monkeypatch.setattr(cardart, "draw_centred", lambda *_a, **_k: False)
        window.cv.delete("all")
        window._player(640, 100, 280, window.game.turn)
        lit = [i for i in window.cv.find_all() if window.cv.type(i) == "rectangle" and window.cv.itemcget(i, "outline") == "#e9bc62"]
        assert len(lit) == 1
    finally:
        window.close()


def test_a_save_from_before_a_new_field_is_still_opened(tk_root, tmp_path):
    from cmuh_common import game_saves
    from cmuh_common.tablegames.bridge_ui import BridgeWindow
    path = str(tmp_path / "game_saves.json")
    window = BridgeWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    window.cancel()
    state = {name: game_saves.pack(getattr(window, name)) for name in window.SAVE_FIELDS}
    del state["game"]["fields"]["voids"]
    state["total"] = [120, 40]
    try:
        window.restore(state)
        assert window.total == [120, 40] and window.game.voids == set() and path
    finally:
        window.close()
