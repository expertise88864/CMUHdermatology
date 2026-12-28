"""每日一題一週由易到難、週末換玩法；跳棋短局；牌友記得上次誰贏（使用者 2026-12-28）。"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta

import pytest

from cmuh_common import daily_plan, game_launcher, game_records, game_saves, leisure_tab, paths
from cmuh_common.desk_pet import guests
from cmuh_common.minesweeper import engine, solver
from cmuh_common.minesweeper import ui as minesweeper_ui
from cmuh_common.tablegames import checkers, nonogram, nonogram_pictures, sudoku

MONDAY = daily_plan.START
WEEK = [MONDAY + timedelta(days=n) for n in range(7)]
BEFORE = MONDAY - timedelta(days=1)


def test_the_plan_starts_on_a_monday_and_leaves_earlier_days_alone():
    assert MONDAY.weekday() == 0
    assert [daily_plan.step(day) for day in WEEK] == ["easy", "easy", "normal", "normal", "hard", "special", "special"]
    assert daily_plan.step(BEFORE) == "" and daily_plan.mines(BEFORE)[:4] == ("classic", 16, 16, 40)
    assert daily_plan.cards(BEFORE)["nonogram"] == ("10×10", "nonogram:d10") and daily_plan.cards(WEEK[5])["nonogram"][1] == "nonogram:d15"
    assert all(set(daily_plan.cards(day)) == set(game_launcher.DAILY) for day in WEEK)
    assert sudoku.daily("2026-12-20") == tuple(map(list, sudoku.generate("normal", random.Random("sudoku|2026-12-20|normal"))))


# ── 數獨 ──────────────────────────────────────────────────────────────

def test_sudoku_gets_harder_to_friday():
    narrow = {"squeeze", "pair"}
    for day in (WEEK[0], WEEK[4]):
        used = sudoku.ways(sudoku.daily(day.isoformat())[0]) or {}
        assert bool(narrow & used.keys()) == (day == WEEK[4]) and used


@pytest.mark.parametrize("seed", range(6))
def test_slanted_sudoku_has_one_answer_and_needs_no_guessing(seed):
    puzzle, solution = sudoku.generate("slant", random.Random(seed))
    shape = sudoku.board(81, True)
    assert all({solution[i] for i in cells} == set(range(1, 10)) for _name, cells in shape.units) and len(shape.units) == 29
    assert sudoku.count_solutions(puzzle, slant=True) == 1 and sudoku.ways(puzzle, slant=True) is not None
    game = sudoku.Game(puzzle, solution, True)
    assert game.intact(81)
    while not game.solved:                                      # 提示一路說得出理由，沒有「要多想幾步」
        step = sudoku.next_step(game.grid, game.solution, True)
        assert step is not None and step.way and step.value == solution[step.cell]
        game.hint()


def test_the_two_slants_really_matter():
    assert any(sudoku.count_solutions(sudoku.generate("slant", random.Random(n))[0]) > 1 for n in range(4))
    assert len(sudoku.board(81).units) == 27 and not sudoku.board(81).slants


# ── 數織 ──────────────────────────────────────────────────────────────

def test_pictures_are_sorted_by_how_much_thinking_they_take():
    tiers = nonogram_pictures.tiers()
    hard = {name: [nonogram.effort(*p.puzzle()[:2]) for p in rows] for name, rows in tiers.items()}
    assert max(hard["easy"]) <= min(hard["normal"]) and max(hard["normal"]) <= min(hard["hard"])
    assert sum(map(len, tiers.values())) == len({p.key for rows in tiers.values() for p in rows}) == sum(p.size == 10 for p in nonogram_pictures.every())
    for n in range(28):
        day = MONDAY + timedelta(days=n)
        want = {"special": "normal"}.get(daily_plan.step(day), daily_plan.step(day))
        assert nonogram_pictures.daily(day.isoformat(), 10).key in {p.key for p in tiers[want]}


def test_no_picture_comes_back_before_its_pile_is_through():
    easy = [nonogram_pictures.daily((MONDAY + timedelta(days=7 * week + n)).isoformat(), 10).key for week in range(13) for n in (0, 1)]
    assert len(set(easy)) == len(easy)


# ── 踩地雷 ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("n", range(14))
def test_every_daily_minefield_can_be_opened_without_guessing(n):
    day = MONDAY + timedelta(days=n)
    mode, w, h, mines, _words = daily_plan.mines(day)
    board = engine.Board(mode, w, h, mines, seed=1)
    first = h // 2 * w + w // 2
    layout, sure = solver.no_guess_layout(board, first, max_attempts=solver.DAILY_ATTEMPTS, rng=random.Random(engine.daily_seed(day.isoformat())))
    assert sure and sum(layout) == mines and not layout[first]
    assert not any(layout[j] for j in board.nb[first])                        # 一開始就開出一片


@pytest.fixture
def conf(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    return lambda name, data: (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("n", [0, 5, 6])
def test_a_daily_minefield_is_kept_and_comes_back_the_same(tk_root, conf, monkeypatch, n):
    from cmuh_common.minesweeper import ui
    monkeypatch.setattr(ui.MinesweeperWindow, "_generate", lambda self, first, daily_seed=None: None)
    plan, saves = daily_plan.mines(WEEK[n]), paths.get_conf_path("game_saves.json")

    def window(day):
        w = ui.MinesweeperWindow(tk_root, stats_path=paths.get_conf_path("minesweeper_stats.json"))
        w._today = lambda: day
        w.keep_progress(saves)
        return w
    w = window(WEEK[n])
    w.play_daily()
    assert (w.board.mode.id, w.board.w, w.board.h, w.board.mines) == plan[:4]
    first = plan.h // 2 * plan.w + plan.w // 2
    w.board.set_layout(w.board.random_layout(first, random.Random(5)))
    w.board.reveal(first)
    w.started_at = 0.0
    opened = list(w.board.opened)
    w.close()
    again = window(WEEK[n])
    again.play_daily()
    assert again.daily_day and again.board.mode.id == plan.mode and again.board.opened == opened
    again.close()
    late = window(WEEK[n] + timedelta(days=1))                               # 隔天：變成平常的一局，玩法和大小照舊
    late.load_slot("minesweeper:daily")
    late.load_slot("minesweeper")
    assert not late.daily_day and (late.board.mode.id, late.board.w, late.board.h) == plan[:3] and late.board.opened == opened
    late.close()


# ── 今日挑戰那一頁 ────────────────────────────────────────────────────

def test_your_usual_time_only_counts_days_of_the_same_kind():
    days = {(MONDAY + timedelta(days=7 * k)).isoformat(): 60.0 for k in range(3)} | {(MONDAY + timedelta(days=7 * k + 4)).isoformat(): 600.0 for k in range(3)}
    monday, friday = MONDAY + timedelta(days=21), MONDAY + timedelta(days=25)
    words = [leisure_tab.daily_words("sudoku", "x", day, days) for day in (monday, friday)]
    assert words[0] != words[1] and "平常" in words[0] and "平常" in words[1]
    assert "平常" not in leisure_tab.daily_words("sudoku", "x", MONDAY + timedelta(days=23), days)


def test_the_weekend_picture_is_the_big_one(conf):
    sat, mon = WEEK[5].isoformat(), WEEK[0].isoformat()
    conf("puzzles.json", {"nonogram": {"days": {f"d10|{sat}": "a", f"d15|{mon}": "b", f"d10|{mon}": "c", "d10|junk": "d"}, "daily": {f"d15|{WEEK[6].isoformat()}": 300}}})
    assert game_records.daily_history(paths.get_conf_path)["nonogram"] == {mon: -1.0, WEEK[6].isoformat(): 300.0}


@pytest.mark.parametrize("n", [0, 4, 5])
def test_the_windows_open_the_puzzle_of_the_day(tk_root, conf, n):
    from cmuh_common.tablegames.nonogram_ui import NonogramWindow
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    options = {"records_path": paths.get_conf_path("game_records.json"), "store_path": paths.get_conf_path("puzzles.json"), "today": lambda: WEEK[n]}
    w = SudokuWindow(tk_root, **options)
    assert w.level == {0: "easy", 4: "hard", 5: "slant"}[n] and w.game.slant == (n == 5)
    w.sel = next(i for i, v in enumerate(w.game.grid) if not v)
    w.note(1)
    assert w.can_open("sudoku:daily", {"state": w.progress()})
    w.start_clock(60)
    w.game.grid = list(w.game.solution)
    w._check()
    assert w.store.best("sudoku", w.level) and not w.store.best("sudoku", "daily")
    w.fx_again()
    assert w.mode == w.level == {0: "easy", 4: "hard", 5: "slant"}[n] and w.game.slant == (n == 5)
    w.close()
    p = NonogramWindow(tk_root, **options)
    assert p.mode == ("d15" if n == 5 else "d10") and p.day == WEEK[n].isoformat()
    p.close()


def test_a_sudoku_saved_before_the_slants_still_opens(tk_root, conf):
    """舊版存到一半的，就算眼前是週末的對角線，也接得回來，而且還是平常的數獨。"""
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    w = SudokuWindow(tk_root, records_path=paths.get_conf_path("game_records.json"), store_path=paths.get_conf_path("puzzles.json"), today=lambda: WEEK[5])
    w.start("normal")
    w.sel = next(i for i, v in enumerate(w.game.grid) if not v)
    w.put(w.game.solution[w.sel])
    state = w.progress()
    del state["game"]["fields"]["slant"]
    grid = list(w.game.grid)
    w.start("daily")
    assert w.game.slant
    w.restore(state)
    assert w.game.grid == grid and w.game.slant is False and w.mode == "normal"
    w.close()


# ── 跳棋短局 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("players", [2, 3])
def test_a_short_game_has_six_marbles_and_ends_when_they_are_home(players):
    g = checkers.Game(players, "normal", random.Random(3), checkers.SHORT)
    assert all(g.board.count(p.seat) == 6 for p in g.players)
    while not g.over:
        g.play(*g.suggest())
    assert g.winner is not None and g.arrived(g.winner) == 6 and len(g.history) / players < 80


def test_an_easy_short_game_does_not_end_in_a_draw():
    for seed in range(3):
        g = checkers.Game(2, "easy", random.Random(seed), checkers.SHORT)
        while not g.over:
            g.play(*g.suggest())
        assert not g.drawn


def test_the_short_game_is_kept_and_the_friend_remembers(tk_root, conf):
    from cmuh_common.tablegames.checkers_ui import CheckersWindow
    w = CheckersWindow(tk_root, records_path=paths.get_conf_path("game_records.json"))
    w.keep_progress(paths.get_conf_path("game_saves.json"))
    w.set_option(each=checkers.SHORT, players=2)
    w.touch()
    w._move(*w.game.suggest())
    w.finish_animations()
    w.close()
    w = CheckersWindow(tk_root, records_path=paths.get_conf_path("game_records.json"))
    w.keep_progress(paths.get_conf_path("game_saves.json"))
    assert w.each == w.game.each == 6 and w.game.history and w.progress_note().endswith("/6 顆")
    w.game.winner = 1
    w._persist("loss")
    assert game_records.lasts(paths.get_conf_path, "老穩") == {"checkers": "loss"} and not game_records.lasts(paths.get_conf_path, "阿急")
    w.recorded = False
    w.game.winner = 0
    w._persist("win")
    assert game_records.lasts(paths.get_conf_path, "老穩") == {"checkers": "win"}
    w.recorded = False
    w.game.winner = None                                     # 平手：不能還說上次誰贏
    w._persist("draw")
    assert not game_records.lasts(paths.get_conf_path, "老穩")
    w.close()


def test_given_numbers_that_clash_have_no_solution():
    _puzzle, full = sudoku.generate("easy", random.Random(3))
    assert sudoku.count_solutions(full) == 1 and sudoku.count_solutions(full, slant=True) == 0
    _puzzle, full = sudoku.generate("slant", random.Random(3))
    assert sudoku.count_solutions(full, slant=True) == 1


@pytest.mark.parametrize("day", ["2027-99-01", 7])
def test_a_daily_minefield_with_a_broken_date_is_dropped(tk_root, conf, day):
    path = paths.get_conf_path("game_saves.json")
    w = minesweeper_ui.MinesweeperWindow(tk_root, stats_path=paths.get_conf_path("ms.json"), today=lambda: date(2027, 1, 6))
    w.keep_progress(path)
    slot = f"{w.game_id}:{minesweeper_ui.DAILY}"
    game_saves._store(path, slot, {"rev": 1, "at": 1.0, "note": "", "state": {"day": day}})
    assert not w.load_slot(slot) and slot not in dict(game_saves.saved(path))
    w.close()


# ── 牌友記得 ──────────────────────────────────────────────────────────

def test_friends_talk_about_the_last_game(conf):
    conf("game_records.json", {"xiangqi": {"win": 1, "last": "win"}, "dicepoker": {"loss": 2, "last": "loss"}, "friends": {"阿急": {"loss": 1, "last": [3, 9]}, "老穩": "?"}, "mahjong_friends": []})
    conf("gomoku_stats.json", {"vs": {}, "last": "loss"})
    assert game_records.lasts(paths.get_conf_path, "阿急") == {"xiangqi": "win", "dicepoker": "loss", "gomoku": "loss", "bigtwo": "loss"}
    steady = guests.BY_ID["steady"]
    heard = {guests.said(steady, {}, random.Random(n), {"xiangqi": "win"}) for n in range(60)}
    assert {line.format(game="象棋") for line in guests._WON} <= heard and set(steady.lines) <= heard
    assert not any("我贏" in line for line in heard)
    assert guests.said(steady, {}, random.Random(1), {}) in steady.lines


def test_an_old_record_without_a_last_game_still_reads(conf):
    conf("game_records.json", {"xiangqi": {"win": 3, "loss": 1}})
    path = paths.get_conf_path("game_records.json")
    assert game_records.lasts(paths.get_conf_path, "老穩") == {}
    game_records.record(path, "xiangqi", "loss")
    assert game_records.lasts(paths.get_conf_path, "老穩") == {"xiangqi": "loss"} and json.loads(open(path, encoding="utf-8").read())["xiangqi"]["loss"] == 2


def test_the_plan_covers_every_weekday_with_different_minefields():
    assert len({daily_plan.mines(day)[:4] for day in WEEK}) == 7 and date(2027, 1, 4) == MONDAY
