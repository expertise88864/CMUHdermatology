"""牌友的難度與打法、輸了看關鍵一步、遊戲成就（使用者 2026-12-24）。"""
import json
import random
import time
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common import fun_events, game_feats, game_options, game_records, game_review, game_trophies
from cmuh_common.cards import bigtwo, pickred, players, sevens
from cmuh_common.cards.deck import Card
from cmuh_common.desk_pet import catalog, furniture, model
from cmuh_common.game_launcher import GAMES
from cmuh_common.gomoku import engine
from cmuh_common.tablegames import colorcard
from cmuh_common.tablegames import xiangqi as xq

ENGINES = {"bigtwo": bigtwo, "pickred": pickred, "sevens": sevens, "colorcard": colorcard}


def wins(game_id, mine, others, rounds, seed=1):
    """座位 0～3 輪流由 `mine` 打，回傳贏的比例。"""
    rng, won = random.Random(seed), 0.0
    for n in range(rounds):
        game, seat = ENGINES[game_id].Game(rng=random.Random(rng.random())), n % 4
        if game_id in ("pickred", "colorcard"):
            game.turn = rng.randrange(4)
        for _ in range(600):
            if game.over:
                break
            players.move(game, game.turn, mine if game.turn == seat else others, rng)
        assert game.over                                                # 每一種難度都打得完，不會卡住
        first = game.winners() if hasattr(game, "winners") else [game.winner]
        won += (seat in first) / len(first)
    return won / rounds


# ── 牌友 ──

@pytest.mark.parametrize("game_id", ENGINES)
def test_easy_friends_lose_to_normal_ones(game_id):
    assert wins(game_id, "easy", "normal", 1200) < .23
    assert .20 < wins(game_id, "normal", "normal", 1200) < .30


def test_only_big_two_has_a_hard_level_and_it_is_harder():
    assert wins("bigtwo", "hard", "normal", 800) > .33
    assert [g for g in ENGINES if "hard" in players.levels(g)] == ["bigtwo"]
    assert "困難" in players.about("bigtwo") and "困難" not in players.about("sevens")


def test_friends_play_differently():
    others = [[Card(5, 0)] * 9] * 2

    def after(p):
        hands = [[Card(6, 0)] * 9, *others, [Card(6, 1)] * 9]
        hands[p] = [Card(1, 0), Card(4, 0), Card(8, 1), Card(9, 2), Card(10, 1), Card(11, 3), Card(12, 0), Card(13, 2)]
        game = bigtwo.Game(hands=[[Card(3, 0)], [], [], []])
        game.hands, game.first, game.turn, game.last = hands, False, p, ([Card(13, 3)], 0, bigtwo.classify([Card(13, 3)]))
        players.move(game, p, "normal", random.Random(1))
        return game.log[-1][1]
    assert after(1) == [Card(1, 0)] and after(2) is None                 # 阿急出 A，老穩先留著
    assert len({f.name for f in players.FRIENDS}) == 3


def test_level_is_remembered(tk_root, tmp_path):
    from cmuh_common.cards import ui
    path = str(tmp_path / game_records.GENERIC_FILE)
    game_options.set_level(path, "bigtwo", "hard")
    game_options.set_level(path, "sevens", "hard")                       # 牌七沒有困難：照普通
    levels = {}
    for game_id in ("bigtwo", "sevens"):
        w = ui.CardTableWindow(tk_root, game_id=game_id, records_path=path, rng=random.Random(1))
        levels[game_id] = w.level
        w.close()
    assert levels == {"bigtwo": "hard", "sevens": "normal"}
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=path)
    w.set_option(level="easy")
    w.close()
    w = XiangqiWindow(tk_root, records_path=path)
    assert w.level == "easy" == w.game.level
    w.close()
    (tmp_path / game_options.FILE).write_text("[]", encoding="utf-8")
    assert game_options.level(path, "bigtwo", players.LEVELS) == "normal"


# ── 關鍵一步 ──

def lost_gomoku():
    """你執黑：白棋已經有活三，你卻下到角落，白棋接著活四、連五。"""
    size, at = 15, lambda x, y: y * 15 + x
    black = [at(0, 0), at(14, 0), at(0, 14), at(14, 14), at(7, 0)]
    white = [at(6, 7), at(7, 7), at(8, 7), at(9, 7), at(10, 7)]
    return size, [i for pair in zip(black, white, strict=True) for i in pair]


def test_gomoku_finds_the_move_that_lost():
    size, moves = lost_gomoku()
    turn = game_review.gomoku(moves, size, "free", engine.BLACK)
    assert turn.ply == 6 and turn.played == moves[6]                     # 活三的時候沒擋
    assert turn.better // size == 7 and turn.better % size in (4, 5, 9, 10)
    assert game_review.gomoku(moves[:3], size, "free", engine.BLACK) is None


def test_xiangqi_finds_the_piece_given_away():
    game, at = xq.Game(), xq.idx
    for move in ((at(0, 9), at(0, 8)), (at(8, 3), at(8, 4)), (at(0, 8), at(3, 8)), (at(8, 4), at(8, 5)),
                 (at(3, 8), at(3, 0)), (at(4, 0), at(3, 0))):            # 車吃士，被將吃回去
        assert game.play(move)
    turn = game_review.xiangqi([m for m, _taken in game.history], xq.RED)
    assert turn.ply == 4 and turn.played == (at(3, 8), at(3, 0)) and turn.better != turn.played
    calm = [(at(1, 7), at(4, 7)), (at(7, 0), at(6, 2)), (at(1, 9), at(2, 7)), (at(1, 0), at(2, 2))]      # 中炮、跳馬：沒有失誤
    assert game_review.xiangqi(calm, xq.RED) is None


def wait_for(root, test, seconds=8.0):
    end = time.monotonic() + seconds
    while not test() and time.monotonic() < end:
        root.update()
        time.sleep(.01)
    assert test()


def test_gomoku_window_shows_it_and_replays_from_there(tk_root, tmp_path):
    from cmuh_common.gomoku.ui import GomokuWindow
    w = GomokuWindow(tk_root, stats_path=str(tmp_path / "gomoku_stats.json"), rng=random.Random(1))
    try:
        w.set_option(level="normal")
        size, moves = lost_gomoku()
        for i in moves:
            assert w.game.play(i)
        w.render()
        w._after_move()
        assert w.fx._look[0] == "看關鍵一手"
        w.show_turning()
        wait_for(tk_root, lambda: w.turning is not None)
        assert "第 7 手是關鍵" in w.msg.cget("text") and w._again.winfo_manager()
        losses = w.stats["vs"]["normal|free"]["loss"]
        w.replay()
        assert len(w.game.moves) == 6 and w.hinted and w.turning is None and not w._again.winfo_manager()
        for i in moves[6:]:
            w.game.play(i)
        w._after_move()
        assert w.stats["vs"]["normal|free"]["loss"] == losses            # 重下的不列入戰績
        w.new_game()
        assert w._review is None
    finally:
        w.close()


def test_xiangqi_window_shows_it_and_replays_from_there(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(1))
    try:
        g = w.game
        assert g.play((xq.idx(1, 7), xq.idx(1, 0))) and g.play((xq.idx(0, 0), xq.idx(1, 0)))
        g.winner = xq.BLACK                                              # 當作這樣就輸了
        w._next()
        assert w.look_back()[0] == "看關鍵一步" and w._review is not None
        w._show_turn(game_review.Turn(0, (xq.idx(1, 7), xq.idx(1, 0)), (xq.idx(1, 9), xq.idx(2, 7))))
        arrows = [i for i in w.cv.find_all() if w.cv.type(i) == "line" and w.cv.itemcget(i, "arrow") == "last"]
        assert len(arrows) == 2 and "第 1 回合是關鍵" in w.msg.cget("text")
        w.replay()
        assert not g.history and not g.over and w.hinted and g.board == xq.initial()
        w._show_turn(None)
        assert "沒有明顯的失誤" in w.msg.cget("text")
    finally:
        w.close()


# ── 成就 ──

def big_two(tmp_path, level="normal", left=3):
    return SimpleNamespace(game_id="bigtwo", level=level, records_path=str(tmp_path / game_records.GENERIC_FILE),
                           game=SimpleNamespace(hands=[[], [1] * left, [1], [1]]))


def test_feats_are_given_once_with_the_day(tmp_path):
    assert game_feats.settle(big_two(tmp_path), "loss") == []
    assert game_feats.settle(big_two(tmp_path), "win") == ["成就：先走一步"]
    assert game_feats.settle(big_two(tmp_path, "hard", 10), "win") == ["成就：關門", "成就：牌桌老手"]
    assert game_feats.settle(big_two(tmp_path, "hard", 10), "win") == []
    assert set(game_feats.earned(str(tmp_path)).values()) == {date.today().isoformat()}
    broken = SimpleNamespace(game_id="bigtwo", records_path=str(tmp_path / "r.json"))
    assert game_feats.settle(broken, "win") == []                        # 算不出來不能影響遊戲


def test_every_feat_belongs_to_a_game_and_names_are_unique():
    assert {feat.game for feat in game_feats.FEATS} == set(GAMES) - {"romance"}
    assert len({f.id for f in game_feats.FEATS}) == len({f.name for f in game_feats.FEATS}) == len(game_feats.FEATS)
    assert max(need for need, _name in game_feats.GIFTS.values()) <= len(game_feats.FEATS)


@pytest.mark.parametrize("game_id", [g for g in GAMES if g != "romance"])
def test_conditions_read_the_real_windows(tk_root, tmp_path, monkeypatch, game_id):
    """條件用到的欄位真的在視窗和引擎上（引擎改名時這裡會先壞）。"""
    from importlib import import_module
    game = GAMES[game_id]
    module, name = game.window.split(":")
    window = getattr(import_module(f"cmuh_common.{module}"), name)(tk_root, **game.options, **{k: str(tmp_path / f) for k, f in game.files.items()})
    try:
        for feat in game_feats.FEATS:
            if feat.game == game_id:
                assert feat.test(window, "win") in (True, False)
    finally:
        window.close()


def test_gifts_reach_the_pet(tmp_path):
    names = {**{t.id: t.name for t in furniture.THINGS}, **{i.id: i.name for i in catalog.ALL_ITEMS}}
    assert all(names[key] == name for key, (_need, name) in game_feats.GIFTS.items())
    (tmp_path / game_feats.FILE).write_text(json.dumps({f.id: "2026-12-24" for f in game_feats.FEATS[:10]} | {"unknown": "2026-12-24"}), encoding="utf-8")
    st = model.PetState(pets=[model.Pet(id=1, name="小抹", stage=4)], met_on="2026-12-01")
    st.wins = game_records.wins(lambda name: str(tmp_path / name))
    assert st.wins["feats"] == 10
    events = {e.value for e in model.check_unlocks(st, date(2026, 12, 2))}
    assert {"medals", "laurel"} <= events and not {"arcade", "champion"} & events
    assert furniture.BY_ID["trophy"].count(st, date(2026, 12, 2)) == 0   # 成就不算贏的局數


def test_trophy_window_lists_every_game(tk_root, tmp_path):
    (tmp_path / game_feats.FILE).write_text(json.dumps({"bigtwo_win": "2026-12-24"}), encoding="utf-8")
    (tmp_path / game_records.GENERIC_FILE).write_text(json.dumps({"bigtwo": {"win": 3, "loss": 1, "best_streak": 2}}), encoding="utf-8")
    window = game_trophies.TrophyWindow(tk_root, lambda name: str(tmp_path / name)).win
    try:
        seen, stack = [], [window]
        while stack:
            widget = stack.pop()
            stack += widget.winfo_children()
            if widget.winfo_class() == "TLabel":
                seen.append(str(widget.cget("text")))
        assert "3 勝 1 負　勝率 75%　最多 2 連勝" in seen and "12/24" in seen
        assert f"成就 1 / {len(game_feats.FEATS)}" in seen and "再 2 個，小蟎會得到「獎牌牆」。" in seen          # 1 個成就，加上大老二二段
        assert all(game.name in seen for game in GAMES.values()) and all(feat.how in seen for feat in game_feats.FEATS)
    finally:
        window.destroy()


def test_winning_shows_the_feat_and_tells_the_pet(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    heard = []
    fun_events.subscribe(listen := lambda kind, info: heard.append((kind, info.get("result"))))
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / game_records.GENERIC_FILE), rng=random.Random(1))
    try:
        w.set_option(level="normal")
        w.game.winner = xq.RED
        w._next()
        assert w.fx.badges == ["成就：將軍", "成就：運籌帷幄"] and heard == [("xiangqi", "win")]
    finally:
        fun_events.unsubscribe(listen)
        w.close()


# ── 畫面：骰子撲克、拉霸、推理晚宴、五子棋 ──

def test_the_pictures_are_drawn_and_have_their_size():
    from cmuh_common import game_art
    from cmuh_common.tablegames import slots
    for face in range(1, 7):
        assert game_art.die(face, 60).size == game_art.die(face, 60, held=True).size
    reds = {face: sum(r > 150 and g < 90 for r, g, _b, a in game_art.die(face, 60).get_flattened_data() if a) for face in (1, 3)}
    assert reds[1] > 50 and reds[3] == 0                                  # 一點是紅的
    for name in slots.SYMBOLS:
        assert game_art.symbol(name, 60).size == (60, 60) and game_art.symbol(name, 60).getbbox()
    cabinet = game_art.cabinet(300, 300, ((30, 60, 90, 160),))
    edge = (cabinet.width - 300) // 2
    assert cabinet.getpixel((edge + 60, edge + 110))[3] == 0               # 轉輪的窗是空的，看得到後面
    assert cabinet.getpixel((edge + 150, edge + 250))[3] == 255
    board, at = game_art.go_board(300, 20, 18.5, 15, (3, 7, 11), "#e6c48c", "#7a5630")
    assert board.width == 300 + 2 * at < board.height                                    # 有厚度，四周留影子
    assert sum(board.getpixel((at + 20 + 37, at + 150))) < sum(board.getpixel((at + 20 + 46, at + 150)))
    assert board.getpixel((0, 0))[3] == 0 and board.getpixel((board.width - 1, at + 150))[3] < 6        # 影子沒有被切齊


def test_dice_roll_shows_the_real_result_when_it_stops(tk_root, tmp_path):
    from cmuh_common.tablegames.dicepoker_ui import DicePokerWindow
    w = DicePokerWindow(tk_root, records_path=str(tmp_path / "r.json"), rng=random.Random(6))
    try:
        w.roll()
        dice = list(w.game.me.dice)
        assert w.rolling
        w.toggle(2)
        end = time.monotonic() + 10
        while w.rolling and time.monotonic() < end:
            tk_root.update()
            time.sleep(.01)
        assert not w.rolling and w.game.me.dice == dice and w.game.me.held[2]
        w.roll()
        total = sum(w.game.me.dice)
        w.fill("chance")                                                 # 還在滾就填分：馬上停
        assert not w.rolling and w.game.me.sheet.filled["chance"] == total
    finally:
        w.close()


def test_a_dragged_board_gets_its_picture_when_the_window_rests(tk_root, tmp_path):
    from cmuh_common.gomoku.ui import BOARD, GomokuWindow
    w = GomokuWindow(tk_root, stats_path=str(tmp_path / "r.json"))
    try:
        tk_root.update()
        first = w._board[0]
        width, height = w.win.winfo_width(), w.win.winfo_height()
        w.win.geometry(f"{width + 90}x{height + 90}")
        end = time.monotonic() + 10
        while w._board[0] == first and time.monotonic() < end:
            tk_root.update()
            time.sleep(.01)
        assert w._board[0][0] == round(BOARD * w.s) != first[0]
    finally:
        w.close()


def test_card_table_waits_for_the_drag_to_end(tk_root):
    import tkinter as tk

    from cmuh_common.game_window import redraw_on_resize
    top = tk.Toplevel(tk_root)
    canvas, sizes = tk.Canvas(top, width=200, height=150, highlightthickness=0), []
    canvas.pack(fill="both", expand=True)
    redraw_on_resize(canvas, lambda: sizes.append(canvas.winfo_width()))
    tk_root.update()
    for extra in range(1, 6):
        top.geometry(f"{200 + extra * 10}x160")
        top.update_idletasks()
    end = time.monotonic() + 10
    while (not sizes or sizes[-1] != 250) and time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)
    assert sizes[-1] == 250 and len(sizes) <= 3
    top.destroy()
