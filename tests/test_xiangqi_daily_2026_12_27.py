"""象棋：規則（長將、和棋）、四種難度、每日殘局的題目和視窗（使用者 2026-12-27）。"""
from __future__ import annotations

import json
import random
import time
from datetime import date, timedelta

import pytest

from cmuh_common import fun_events, game_feats, game_records, game_saves
from cmuh_common.tablegames import xiangqi as xq, xiangqi_mate, xiangqi_puzzle_ui as daily_ui, xiangqi_puzzles as puzzles, xiangqi_think as think
from cmuh_common.tablegames.xiangqi_puzzles_data import WEEK

TODAY = date(2026, 12, 27)                                      # 星期日：三步
at = xq.idx


def empty(**places) -> list:
    """`R41=at(4, 1)` 這種寫法：大寫紅、小寫黑。"""
    board = [0] * 90
    for name, i in places.items():
        kind = puzzles._LETTERS.index(name[0].lower())
        board[i] = kind if name[0].isupper() else -kind
    return board


def game(board, turn=xq.RED) -> xq.Game:
    g = xq.Game(rng=random.Random(1))
    g.board, g.turn = list(board), turn
    return g


# ── 規則 ──
def test_every_move_from_the_start_is_counted():
    def count(board, side, depth):
        moves = xq.legal_moves(board, side)
        return len(moves) if depth == 1 else sum(count(xq.apply(board, mv), -side, depth - 1) for mv in moves)
    assert [count(xq.initial(), xq.RED, n) for n in (1, 2)] == [44, 1920]              # 公開的標準答案


def test_attackers_agree_with_the_moves():
    rng = random.Random(5)
    g = xq.Game(rng=rng)
    for _ in range(120):
        if g.over:
            break
        for side in (xq.RED, xq.BLACK):
            king = xq.king_pos(g.board, -side)
            by_moves = sorted(f for f, t in xq.pseudo_moves(g.board, side) if t == king)
            assert sorted(i for i in xq.attackers(g.board, king, side) if abs(g.board[i]) != xq.KING) == by_moves
        g.play(rng.choice(g.moves()))


def test_checking_forever_is_not_allowed():
    g = game(empty(k=at(4, 0), K=at(3, 9), R=at(8, 5), P=at(0, 5), p=at(0, 4)))
    g.play((at(8, 5), at(4, 5)))                                # 將軍，黑將左右躲，俥一路跟
    there = {4: 5, 5: 4}
    for _ in range(12):
        x = xq.king_pos(g.board, xq.BLACK) % 9
        assert g.play((at(x, 0), at(there[x], 0)))
        chase = at(x, 5), at(there[x], 5)
        if chase not in g.moves():
            break
        assert g.play(chase) and not g.over
    else:
        raise AssertionError("一直將軍都沒有被擋下來")
    assert g.forbidden(chase) and not g.play(chase) and not g.over
    assert not g.forbidden((at(x, 5), at(8, 5))) and g.play((at(x, 5), at(8, 5)))


def test_both_sides_walking_back_and_forth_is_a_draw():
    g = game(empty(k=at(4, 0), K=at(3, 9), R=at(8, 5), r=at(0, 3)))
    walk = [(at(8, 5), at(8, 6)), (at(0, 3), at(0, 2)), (at(8, 6), at(8, 5)), (at(0, 2), at(0, 3))]
    for n in range(8):
        assert not g.over and g.play(walk[n % 4])
    assert g.drawn and g.why_drawn() == "同樣的盤面出現三次"
    g.undo()
    assert not g.over


def test_no_pieces_that_can_cross_is_a_draw():
    g = game(empty(k=at(4, 0), K=at(3, 9), A=at(4, 8), a=at(3, 0), r=at(3, 8)))
    assert g.play((at(4, 8), at(3, 7))) or g.play((at(3, 9), at(3, 8)))
    g = game(empty(k=at(4, 0), K=at(3, 9), a=at(3, 0), r=at(3, 8)))
    assert g.play((at(3, 9), at(3, 8))) and g.drawn and g.why_drawn() == "雙方都沒有能過河的棋子"


def test_sixty_quiet_rounds_is_a_draw():
    g = game(empty(k=at(4, 0), K=at(3, 9), R=at(8, 9), r=at(0, 0)))
    rng = random.Random(3)
    while not g.over:
        quiet = [mv for mv in g.moves() if not g.board[mv[1]]]
        after = {mv: xq.apply(g.board, mv) for mv in quiet}
        seen = [board for board, _turn in g._past()]
        fresh = [mv for mv in quiet if tuple(after[mv]) not in seen and not xq.in_check(after[mv], -g.turn)]
        g.play(rng.choice(fresh))
    assert g.why_drawn() == "60 回合沒有吃子" and len(g.history) == xq.QUIET_PLIES


# ── 電腦 ──
@pytest.mark.parametrize("level", ["hard", "best"])
def test_strong_levels_take_what_is_free_and_do_not_give_a_rook_away(level, monkeypatch):
    monkeypatch.setattr(think, "BEST_S", 20.0)
    monkeypatch.setattr(think, "BEST_DEPTH", 3)
    free = empty(k=at(4, 0), K=at(3, 9), R=at(0, 5), r=at(0, 2), a=at(3, 0), p=at(8, 3), P=at(8, 6))
    assert think.choose(game(free), level) == (at(0, 5), at(0, 2))
    guarded = empty(k=at(4, 0), K=at(3, 9), R=at(0, 5), p=at(0, 3), r=at(8, 3), a=at(3, 0), P=at(8, 6), C=at(1, 7))
    for seed in range(4):                                       # 兵有車保護：吃了就丟一個車
        g = game(guarded)
        g.rng = random.Random(seed)
        assert think.choose(g, level) != (at(0, 5), at(0, 3))


def test_the_strongest_level_keeps_its_time(monkeypatch):
    monkeypatch.setattr(think, "BEST_S", .3)
    g = xq.Game(level="best", rng=random.Random(2))
    before, began = list(g.board), time.monotonic()
    assert g.suggest() in g.moves() and time.monotonic() - began < 3 and g.board == before


def test_it_sees_a_mate_and_leaves_the_board_as_it_was():
    puzzle = puzzles.read(WEEK[1][0], 2)
    search = think.Search(puzzle.board, xq.RED)
    value, move = search.best(xq.legal_moves(list(puzzle.board), xq.RED), 4)
    assert move == puzzle.key and value > think._SURE and tuple(search.b) == puzzle.board


# ── 題目 ──
def test_the_puzzle_text_can_be_read_back():
    assert puzzles.unpack("rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR") == tuple(xq.initial())
    assert len({line.split()[0] for week in WEEK for line in week}) == sum(map(len, WEEK)) == 7 * 52


@pytest.mark.parametrize("weekday", range(7))
def test_every_puzzle_has_one_first_move_and_a_forced_mate(weekday):
    steps, lines = puzzles.STEPS[weekday], WEEK[weekday]
    for line in lines if steps < 3 else lines[::3]:
        puzzle = puzzles.read(line, steps)
        hunt = xiangqi_mate.Hunt(puzzle.board)
        assert not xq.in_check(list(puzzle.board), xq.BLACK) and not xq.in_check(list(puzzle.board), xq.RED), line
        assert hunt.winners(xq.RED, steps) == [puzzle.key] and not hunt.wins(xq.RED, steps - 1), line
        hunt._go(puzzle.key)
        assert puzzle.reply is None if steps == 1 else puzzle.reply in xq.legal_moves(hunt.b, xq.BLACK), line


def test_the_solver_agrees_with_looking_at_everything():
    def mate(board, side, left):                                 # 最笨的寫法：不排序、不記
        for mv in xq.legal_moves(board, side):
            after = xq.apply(board, mv)
            replies = xq.legal_moves(after, -side)
            if not replies or (left > 1 and all(mate(xq.apply(after, r), side, left - 1) for r in replies)):
                return True
        return False
    rng = random.Random(8)
    seen = set()
    for week in (WEEK[0][:8], WEEK[1][:8], WEEK[3][:8]):
        for line in week:
            board = list(puzzles.unpack(line.split()[0]))
            for _ in range(2):
                hunt = xiangqi_mate.Hunt(board)
                got = [hunt.wins(xq.RED, n) for n in (1, 2)]
                assert got == [mate(board, xq.RED, n) for n in (1, 2)] and hunt.b == board
                seen.add(tuple(got))
                extra = rng.choice([i for i, p in enumerate(board) if not p])
                board = [*board[:extra], rng.choice((-xq.ROOK, -xq.CANNON, xq.CANNON)), *board[extra + 1:]]
                if xq.in_check(board, xq.BLACK):
                    break
    assert len(seen) == 3


def test_the_same_day_is_the_same_puzzle_and_a_new_round_is_mirrored():
    monday = date(2026, 12, 28)
    assert puzzles.daily(monday) == puzzles.daily(monday) != puzzles.daily(monday + timedelta(7))
    assert [puzzles.daily(monday + timedelta(n)).steps for n in range(7)] == list(puzzles.STEPS)
    first, second = puzzles.daily(monday), puzzles.daily(monday + timedelta(7 * len(WEEK[0])))
    assert first.board != second.board and tuple(second.board[puzzles._mirror(i)] for i in range(90)) == first.board
    assert xiangqi_mate.Hunt(second.board).winners(xq.RED, 1) == [second.key]


def test_known_ways_are_called_by_their_names():
    around = {"K": at(4, 9), "k": at(4, 0)}
    ways = {"重炮": empty(**around, C1=at(4, 3), C2=at(4, 5), a1=at(3, 0), a2=at(5, 0)),
            "馬後炮": empty(k=at(4, 0), K=at(3, 9), N=at(4, 2), C=at(4, 4)),
            "臥槽馬": empty(k=at(4, 0), K=at(3, 9), N=at(2, 1), R=at(5, 5), a=at(3, 0)),
            "雙車錯": empty(k=at(4, 0), K=at(3, 9), R1=at(0, 0), R2=at(8, 1)),
            "悶宮": empty(k=at(4, 0), K=at(3, 9), a1=at(3, 0), a2=at(5, 0), C=at(0, 0)),
            "困斃": empty(k=at(3, 0), K=at(4, 9), R=at(8, 1))}
    for name, board in ways.items():
        assert puzzles.way(board) == name


# ── 視窗 ──
@pytest.fixture
def window(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    made = []

    def make(day=TODAY):
        w = XiangqiWindow(tk_root, records_path=str(tmp_path / "game_records.json"), rng=random.Random(4), today=lambda: day)
        w.keep_progress(str(tmp_path / game_saves.FILE))
        made.append(w)
        return w
    yield make
    for w in made:
        w.close()


def wait(w, until, most=20.0):
    end = time.monotonic() + most
    while not until() and time.monotonic() < end:
        w.win.update()
        time.sleep(.005)
    assert until()


def solve(w):
    play = w.endgame.play
    while not play.solved:
        mv = play.best()
        w.click_point(mv[0])
        w.click_point(mv[1])
        wait(w, lambda: play.solved or play.my_turn)


def test_solving_it_is_written_down_but_is_not_a_win_against_the_computer(window, tmp_path, monkeypatch):
    heard = []
    monkeypatch.setattr(fun_events, "_listeners", [lambda kind, info: heard.append((kind, info["result"], info["counted"]))])
    w = window()
    w.play_daily()
    assert w.save_slot() == "xiangqi:daily" and w.endgame.play.puzzle.steps == 3
    solve(w)
    data = json.loads((tmp_path / "game_records.json").read_text(encoding="utf-8"))
    assert list(data) == ["xiangqi_book"] and data["xiangqi_book"][TODAY.isoformat()]["hints"] == 0
    assert heard == [("xiangqi", "win", True)] and "成就：步步進逼" in w.fx.badges and "xiangqi_win" not in game_feats.earned(str(tmp_path))
    files = {"game_records.json": str(tmp_path / "game_records.json")}
    assert game_records.daily_seconds(lambda name: files.get(name, str(tmp_path / name)), "xiangqi", TODAY.isoformat()) == -1
    assert game_records.short(lambda name: str(tmp_path / name)) == {"xiangqi": "殘局解開 1 題"}
    w.fx_again()                                                    # 再解一題：最近一個還沒解的
    assert w.endgame.play.day == "2026-12-26" and not w.endgame.play.solved
    w.endgame.again()
    solve(w)
    assert len(heard) == 2 and len(daily_ui.load(w.records_path)) == 2


def test_a_wrong_move_is_answered_and_can_be_taken_back_for_free(window):
    w = window()
    w.play_daily()
    play = w.endgame.play
    start = list(play.board)
    wrong = next(mv for mv in xq.legal_moves(play.board, xq.RED) if mv != play.puzzle.key)
    w.click_point(wrong[0])
    w.click_point(wrong[1])
    wait(w, lambda: play.wrong)
    assert len(play.line) == 2 and w.progress() is None and "將不死" in w.msg.cget("text")
    w.click_point(0)                                                # 點哪裡都是退回去
    assert play.board == start and play.my_turn and not w.endgame.hints
    solve(w)
    assert play.solved


def test_the_hint_comes_in_two_steps_and_the_answer_can_be_watched(window):
    w = window()
    w.play_daily()
    e, key = w.endgame, w.endgame.play.puzzle.key
    w.hint()
    assert e.told == 1 and "綠圈" in w.msg.cget("text") and e.hints == 1
    w.hint()
    w.hint()
    assert e.told == 2 and w.msg.cget("text") == f"走「{xq.notation(e.play.board, key)}」。" and e.hints == 1
    w.endgame.show()
    wait(w, lambda: w.endgame.play.solved, 30)
    assert not daily_ui.load(w.records_path) and w.fx.state is None        # 看解法不算解開
    w.new_game()
    solve(w)
    assert daily_ui.load(w.records_path)[TODAY.isoformat()]["hints"] == 2


def test_the_game_against_the_computer_waits(window, tmp_path):
    def game_first():
        """存檔時間只到秒：明講對局比殘局早存。"""
        rows = json.loads((tmp_path / game_saves.FILE).read_text(encoding="utf-8"))
        rows["xiangqi"]["at"] -= 60
        (tmp_path / game_saves.FILE).write_text(json.dumps(rows), encoding="utf-8")
    w = window()
    first = w.game.moves()[0]
    w.click_point(first[0])
    w.click_point(first[1])
    w.touch()                                                       # 真的用滑鼠點的時候視窗會記
    wait(w, lambda: len(w.game.history) == 2 and not w.thinking)
    board = list(w.game.board)
    w.switch()
    assert w._new.cget("text") == "重來" and w._switch.cget("text") == "回到對局"
    key = w.endgame.play.puzzle.key
    w.click_point(key[0])
    w.click_point(key[1])
    wait(w, lambda: len(w.endgame.play.line) == 2)
    w.save_progress()
    saves = json.loads((tmp_path / game_saves.FILE).read_text(encoding="utf-8"))
    assert set(saves) == {"xiangqi", "xiangqi:daily"} and saves["xiangqi:daily"]["note"] == "每日殘局，還有 2 步"
    w.switch()
    assert w.endgame is None and w.game.board == board and w._new.cget("text") == "新局"
    w.play_daily()                                                  # 殘局也從剛才那裡接
    assert len(w.endgame.play.line) == 2
    w.win.destroy()
    game_first()

    again = window()                                                # 重開：先接最近的殘局，對局也還在
    assert again.endgame is not None and len(again.endgame.play.line) == 2
    again.switch()
    assert again.game.board == board
    again.play_daily()
    again.win.destroy()
    game_first()

    tomorrow = window(TODAY + timedelta(1))                         # 隔天：昨天的殘局不接，對局照樣接回來
    assert tomorrow.endgame is None and tomorrow.game.board == board
    assert "xiangqi:daily" not in json.loads((tmp_path / game_saves.FILE).read_text(encoding="utf-8"))


def test_an_older_day_can_be_caught_up_without_touching_today(window, tmp_path):
    w = window()
    w.play_daily()
    key = w.endgame.play.puzzle.key
    w.click_point(key[0])
    w.click_point(key[1])
    wait(w, lambda: len(w.endgame.play.line) == 2)
    w.open_day("2026-12-08")
    assert w.progress() is None
    solve(w)
    assert "2026-12-08" in daily_ui.load(w.records_path)
    w.save_progress()
    w.open_day(TODAY.isoformat())
    assert len(w.endgame.play.line) == 2


def test_a_broken_save_starts_over(window, tmp_path):
    state = {"day": TODAY.isoformat(), "moves": [[0, 1]], "hints": 0}
    (tmp_path / game_saves.FILE).write_text(json.dumps({"xiangqi:daily": {"rev": game_saves.REV, "at": 5, "note": "", "state": state}}), encoding="utf-8")
    w = window()
    assert w.endgame is None
    w.play_daily()
    assert not w.endgame.play.line


def test_the_hint_against_the_computer_does_not_block(window, monkeypatch):
    w = window()
    asked = []
    monkeypatch.setattr(xq.Game, "suggest", lambda self, level=None: asked.append(self.level) or self.moves()[0])
    for level, helper in (("easy", "hard"), ("normal", "hard"), ("best", "best")):
        w.set_option(level=level)
        w.hint()
        assert w.thinking and w.hint_mv is None
        wait(w, lambda: w.hint_mv is not None)
        assert asked[-1] == helper and w.hinted


def test_the_endgame_is_never_upside_down(window):
    """平常執黑的人打開殘局，紅方還是在下面；回到對局再轉回來。"""
    w = window()
    low = w._xy(at(4, 9))
    w.human = xq.BLACK
    turned = w._xy(at(4, 9))
    w.play_daily()
    assert w._xy(at(4, 9)) == low != turned
    w.endgame = None
    assert w._xy(at(4, 9)) == turned
