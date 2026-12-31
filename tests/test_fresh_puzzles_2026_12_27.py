"""數獨的想法和輸入、數織拖著塗、每日一題的月曆、晚宴的新句子和故事、會算的小算。"""
from __future__ import annotations

import hashlib
import json
import random
import re
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import game_fx, game_records, game_saves
from cmuh_common.desk_pet import furniture
from cmuh_common.tablegames import dicepoker, dicepoker_brain, dinner, dinner_story, nonogram, nonogram_pictures, puzzle_month, sudoku
from cmuh_common.tablegames.puzzle_store import PuzzleStore

TODAY = date(2027, 1, 20)


@pytest.fixture
def build(tk_root, tmp_path):
    from cmuh_common.tablegames.dicepoker_ui import DicePokerWindow
    from cmuh_common.tablegames.dinner_ui import DinnerWindow
    from cmuh_common.tablegames.nonogram_ui import NonogramWindow
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    made = []

    def make(name, today=TODAY):
        records, puzzles = str(tmp_path / "game_records.json"), str(tmp_path / "puzzles.json")
        w = {"sudoku": lambda: SudokuWindow(tk_root, records_path=records, store_path=puzzles, rng=random.Random(3), today=lambda: today),
             "nonogram": lambda: NonogramWindow(tk_root, records_path=records, store_path=puzzles, rng=random.Random(3), today=lambda: today),
             "dice": lambda: DicePokerWindow(tk_root, records_path=records, rng=random.Random(3)),
             "dinner": lambda: DinnerWindow(tk_root, records_path=records, today=lambda: today)}[name]()
        w.keep_progress(str(tmp_path / "saves.json"))
        made.append(w)
        return w
    yield make
    for w in made:
        if w.exists():
            w.close()


def _words(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text" and w.cv.itemcget(i, "state") != "hidden"]


def _press(w, words):
    """按寫著這幾個字的地方。"""
    item = next(i for i in w.cv.find_all() if w.cv.type(i) == "text" and w.cv.itemcget(i, "text") == words)
    left, top, right, bottom = w.cv.bbox(item)
    w.click_at(((left + right) / 2 - w.ox) / w.s, ((top + bottom) / 2 - w.oy) / w.s)


# ── 數獨：題目 ──
def test_each_level_needs_its_own_ideas():
    for seed in range(4):
        for level, clues in (("mini", 36), ("easy", 81), ("normal", 81), ("hard", 81)):
            puzzle, solution = sudoku.generate(level, random.Random(seed))
            assert len(puzzle) == clues and sudoku.count_solutions(puzzle) == 1
            used = sudoku.ways(puzzle)
            assert used is not None and set(used) <= set(sudoku.WAYS)
            if level == "easy":
                assert set(used) == {"box"}
            if level == "normal":
                assert used.get("line", 0) + used.get("only", 0) >= 2 and not {"squeeze", "pair"} & set(used)
            if level == "hard":
                assert {"squeeze", "pair"} & set(used)
            shape = sudoku.board(clues)
            assert all(sorted(solution[i] for i in cells) == list(shape.numbers) for _name, cells in shape.units)


def test_hints_lead_all_the_way_and_say_which_idea():
    for level in ("mini", "hard"):
        puzzle, solution = sudoku.generate(level, random.Random(5))
        grid, seen = list(puzzle), set()
        while 0 in grid:
            step = sudoku.next_step(grid, solution)
            assert step.value == solution[step.cell] and step.way in sudoku.WAYS and "要多想幾步" not in step.why
            assert all(grid[i] == step.value for i in step.because)                          # 圈起來的都是同一個數字
            assert all(not grid[i] and v in sudoku.candidates(grid, i) for i, v in step.marks)
            seen.add(step.way)
            grid[step.cell] = step.value
        assert level != "hard" or seen & {"squeeze", "pair"}


def test_the_same_reason_twice_is_said_once():
    row = "有一排的 6 都擠在同一個粗框裡，所以那一框的其他格不能放 6"
    assert sudoku._together([row, row]) == "有兩排的 6 各擠在一個粗框裡，所以那兩框的其他格不能放 6。"
    assert sudoku._together([row, "別的"]) == f"{row}。別的。" and sudoku._together([]) == ""


# ── 數獨：輸入 ──
def test_notes_clear_themselves_and_come_back_with_undo(build):
    w = build("sudoku")
    w.fill_notes()
    g = w.game
    assert not g.hinted and all(g.notes[i] == sudoku.candidates(g.grid, i) for i in range(81) if not g.grid[i])
    cell = next(i for i in range(81) if not g.grid[i] and any(g.solution[i] in g.notes[j] for j in sudoku.PEERS[i]))
    before = [set(n) for n in g.notes]
    w.select(cell)
    w.put(g.solution[cell])
    assert not any(g.solution[cell] in g.notes[j] for j in sudoku.PEERS[cell])
    w.undo()
    assert not g.grid[cell] and g.notes == before
    w.undo()
    assert not any(g.notes)
    w.undo()                                                                                 # 沒有可以復原的：不會怎樣


def test_shift_and_a_number_writes_a_note(build):
    w = build("sudoku")
    cell = w.sel
    w._shifted(SimpleNamespace(keycode=ord("4")))
    w._shifted(SimpleNamespace(keycode=ord("7")))
    w._shifted(SimpleNamespace(keycode=0x10))                                                # Shift 自己
    assert w.game.notes[cell] == {4, 7} and not w.game.grid[cell] and not w.notes_mode
    w.put(0)
    assert not w.game.notes[cell]


def test_the_small_grid_takes_only_its_own_numbers(build):
    w = build("sudoku")
    w.start("mini")
    cell = w.sel
    w.put(8)
    assert w.game.shape.n == 6 and not w.game.grid[cell] and not w.game.mistakes
    for _ in range(40):
        w.move(1, 1)
    assert w.sel == 35
    for i in range(36):
        if not w.game.grid[i]:
            w.sel = i
            w.put(w.game.solution[i])
    assert w.done_secs is not None and w.store.best("sudoku", "mini") is not None
    w.fx_again()
    assert w.mode == "mini" and w.done_secs is None


def test_a_finished_row_glows_and_goes_back(build, monkeypatch):
    w = build("sudoku")
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    lit = []
    monkeypatch.setattr(w.glow, "run", lambda cells, colour: lit.append(list(cells)))
    row = [i for i in range(9)]
    for i in row:
        if not w.game.grid[i]:
            w.sel = i
            w.put(w.game.solution[i])
    assert set(row) <= set(lit[-1])
    monkeypatch.undo()
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    w.glow.run([0, 1], lambda _i: "#00ff00")
    assert w.cv.itemcget("cell0", "fill") != w.cell_colour(0)
    while w.glow._job:
        w.win.after_cancel(w.glow._job)
        w.glow._step()
    assert w.cv.itemcget("cell0", "fill") == w.cell_colour(0)
    monkeypatch.setattr(game_fx, "_calm", lambda: True)
    w.glow.run([0], lambda _i: "#00ff00")
    assert not w.glow._job and w.cv.itemcget("cell0", "fill") == w.cell_colour(0)            # 關掉動畫：不亮


# ── 月曆 ──
def _solve_sudoku(w):
    for i, v in enumerate(w.game.solution):
        if w.game.grid[i] != v:
            w.sel = i
            w.put(v)


def test_a_missed_day_can_be_done_later_without_touching_today(build, tmp_path):
    w = build("sudoku")
    today = list(w.game.puzzle)
    w.put(w.game.solution[w.sel])
    grid = list(w.game.grid)
    w.show_month()
    assert "2027 年 1 月" in _words(w) and w._paused_at is not None
    w.put(5)
    w.hint()
    assert w.game.grid == grid and not w.game.hinted                                         # 看月曆時動不到盤面
    w.turn_page(-1)
    assert "2026 年 12 月" in _words(w)
    w.open_day(date(2026, 12, 9))
    assert (w.mode, w.day) == ("past", "2026-12-09") and w.game.puzzle == sudoku.daily("2026-12-09")[0] != today
    w.put(w.game.solution[w.sel])
    half = list(w.game.grid)
    w.start("daily")
    assert w.game.grid == grid                                                               # 今天的還在
    w.close()
    w = build("sudoku", TODAY + timedelta(days=1))                                           # 隔天：補到一半的也還在
    w.open_day(date(2026, 12, 9))
    assert w.day == "2026-12-09" and w.game.grid == half
    _solve_sudoku(w)
    store = PuzzleStore(str(tmp_path / "puzzles.json"))
    assert store.day_done("sudoku", "2026-12-09") is not None and store.day_done("sudoku", TODAY.isoformat()) is None


@pytest.mark.parametrize("name", ("sudoku", "nonogram"))
def test_choosing_today_again_goes_on_with_it(build, name):
    """做到一半，在月曆上又點了今天、或再按一次「每日一題」：接著做，不是重來。"""
    w = build(name)
    w.put(w.game.solution[w.sel]) if name == "sudoku" else w.mark(3, 1)
    game, before = w.game, w.progress()
    for again in (lambda: w.open_day(TODAY), lambda: w.start(w.mode)):
        w.show_month() if name == "sudoku" else w.book.show("month")
        again()
        w.save_progress()
        assert w.game is game and not w.looking_away() and w._paused_at is None
        now = w.progress()                                                                   # 只讀一次：時鐘一直在走
        assert w.started() and now == before | {"secs": now["secs"]} and now["secs"] >= before["secs"]
    kept = w.mode
    w.start("easy" if name == "sudoku" else "r10")
    w.start(kept)
    assert (w.game.grid if name == "sudoku" else w.game.marks) == (game.grid if name == "sudoku" else game.marks)


def test_a_day_solved_with_a_hint_is_done_but_has_no_time(build, tmp_path):
    w = build("sudoku")
    w.hint()
    w.hint()
    _solve_sudoku(w)
    day = TODAY.isoformat()
    assert w.store.day_done("sudoku", day) == "" and not w.store.daily_time("sudoku", day) and not w.store.best("sudoku", "daily")
    assert game_records.daily_seconds(lambda name: str(tmp_path / name), "sudoku", day) < 0
    w.fx.dismiss()
    w.show_month()
    assert "完成" in _words(w) and "做完 1 題，沒做的隨時可以補" in _words(w)


def test_the_nonogram_calendar_keeps_the_picture_of_the_day(build):
    w = build("nonogram")
    w.book.show("month")
    assert "2027 年 1 月" in _words(w)
    w.open_day(date(2027, 1, 5))
    picture = nonogram_pictures.daily("2027-01-05", 10)
    assert w.mode == "p10" and w.game.solution == picture.puzzle()[2]
    for i, on in enumerate(w.game.solution):
        if on:
            w.mark(i, 1)
    assert w.store.day_done("nonogram", "d10|2027-01-05") == picture.key and w.store.day_done("nonogram", f"d10|{TODAY.isoformat()}") is None
    w.fx.dismiss()
    w.book.show("month")
    assert "畫了 1 張，沒畫的隨時可以補" in _words(w)
    w.book._resize(15)
    assert "畫了 0 張，沒畫的隨時可以補" in _words(w)
    w.fx_again()
    assert w.mode == "r10"


def test_months_stop_at_the_first_one():
    assert puzzle_month.turned(date(2027, 1, 20), -1) == date(2026, 12, 1) and puzzle_month.turned(date(2026, 12, 1), 1) == date(2027, 1, 1)


def test_days_survive_a_broken_file(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"sudoku": {"days": {"2027-01-01": "", "2027-01-02": 5}, "daily": {"2027-01-03": 60}}, "nonogram": {"days": "?"}}), encoding="utf-8")
    store = PuzzleStore(str(path))
    assert store.day_done("sudoku", "2027-01-01") == "" and store.day_done("sudoku", "2027-01-02") is None
    assert store.day_done("sudoku", "2027-01-03") is not None                                # 以前只記時間的也算做完
    store.mark_day("nonogram", "d10|2027-01-04", "cat")
    assert PuzzleStore(str(path)).day_done("nonogram", "d10|2027-01-04") == "cat"


# ── 數織：拖著塗 ──
def _at(w, row, col):
    x, y, cell, _cw, _ch = w._geom()
    return SimpleNamespace(x=w.ox + (x + (col + .5) * cell) * w.s, y=w.oy + (y + (row + .5) * cell) * w.s)


def test_a_drag_stays_on_its_line_and_fills_what_it_skipped(build):
    w = build("nonogram")
    marks = w.game.marks
    w.mark(3 * 10 + 1, 2)
    w._drag(_at(w, 3, 4), 2)
    w._drag(_at(w, 5, 7), 2)                                                                 # 手歪到下面兩排，又跳了兩格
    assert [i for i, m in enumerate(marks) if m == 2] == list(range(31, 38))
    assert "7" in [w.cv.itemcget(i, "text") for i in w.cv.find_withtag("run") if w.cv.type(i) == "text"]
    w._drag(_at(w, 3, 5), 2)                                                                 # 拖回來：塗過的留著
    w._let_go(None)
    assert marks[37] == 2 and not w.cv.find_withtag("run")
    w.mark(9, 2)
    w._drag(_at(w, 2, 9), 2)
    w._let_go(None)
    assert [marks[i] for i in (9, 19, 29)] == [2, 2, 2]
    w.undo()
    assert not any(w.game.marks[i] for i in (9, 19, 29)) and w.game.marks[37] == 2           # 一次拖的算一步
    w.undo()
    assert not any(w.game.marks)


def test_numbers_fade_one_by_one_from_both_ends():
    game = nonogram.Game(*nonogram_pictures.every()[0].puzzle())
    line = range(10)

    def done(clue, marks):
        game.marks[:10] = [".#x".index(c) for c in marks]
        return game.numbers_done(clue, line)
    assert done((2, 1, 3), "##x.......") == [True, False, False]
    assert done((2, 1, 3), "x##x..x###") == [True, False, True]
    assert done((2, 1, 3), ".##x......") == [False, False, False]                            # 前面還空著，不知道是第幾個
    assert done((2, 1, 3), "#x........") == [False, False, False]                            # 長度不對
    assert done((2, 1, 3), "##.#.###..") == [True, True, True]


# ── 數織：圖 ──
#: 還有空白排的舊圖：骰子要留白邊才像骰子；大圖的四塊是天空、海面和海底，補滿反而看不出來
BLANK_LINES = {"dice", "snow4", "sea1", "deep4", "window1"}


def test_pictures_have_no_empty_lines_except_the_ones_we_chose():
    pictures = [*nonogram_pictures.every(), *nonogram_pictures.pieces().values()]
    blank = {p.key for p in pictures if any(line == (0,) for lines in p.puzzle()[:2] for line in lines)}
    assert blank <= BLANK_LINES
    assert sum(p.size == 10 for p in nonogram_pictures.every()) >= 80 and sum(p.size == 15 for p in nonogram_pictures.every()) >= 32


def test_every_mural_hangs_in_the_nest():
    keys = [m.key for m in nonogram_pictures.murals()]
    assert len(keys) == 8 and tuple(keys) == game_records.MURALS
    assert all(furniture.picture(f"mural_{key}").size == (34, 24) for key in keys)


def test_the_book_turns_pages(build):
    w = build("nonogram")
    for picture in nonogram_pictures.every():
        w.store.collect("nonogram", picture.key, "2027-01-01")
    w.book.show()                                                                            # 翻到最近畫的那一頁
    assert w.book.leaf == 1
    seen = set(_words(w))
    _press(w, "上一頁")
    assert w.book.leaf == 0 and seen | set(_words(w)) >= {p.name for p in nonogram_pictures.every()}
    _press(w, "下一頁")
    assert w.book.leaf == 1 and set(_words(w)) == seen


# ── 小蟎晚宴：舊的題目不能變，新的句子和故事 ──
def _print(cases):
    out = hashlib.sha256()
    for c in cases:
        said = (c.says(s) + (hex(c.clues[s].worlds)[-40:] + str(c.clues[s].about) if c.clues[s] else "-") for s in range(16))
        out.update("|".join([c.level, *c.names, *c.wears, str(c.ate), str(c.start), *said, c.food, c.ending, str(c.effort)]).encode())
    return out.hexdigest()


def test_cases_before_february_never_change():
    """這兩個值是 2026-12-27 原來的程式算出來的：題目變了，存到一半的進度和案件簿就對不上。"""
    assert _print(dinner.daily(date(2026, 12, 1) + timedelta(days=n)) for n in range(62)) == "9df6c0419d854a82ae10d525b39d97517f8a52fe2666ed519ee4d00fac73f141"
    assert _print(dinner.make(f"more-{k}", level) for k in (1, 22, 333) for level in dinner.LEVELS) == "92707d119aa92645328fdbc3633cbd74c5db35e7fc1fb464bee0c2b42c2b9961"


def _fresh_cases():
    return [dinner.daily(dinner_story.FIRST + timedelta(days=n)) for n in range(14)] + [dinner.make(f"new-{n}", level) for n in range(3) for level in dinner.LEVELS]


def test_the_new_sentences_are_true_and_enough():
    kinds = set()
    for case in _fresh_cases():
        world = sum(1 << s for s, ate in enumerate(case.ate) if ate)
        play = dinner.Play(case)
        for clue in filter(None, case.clues):
            kinds.add(clue.kind)
            assert clue.worlds >> (1 << world).bit_length() - 1 & 1, clue.text
        while not play.solved:
            hint = play.hint()
            assert hint is not None and hint.ate == case.ate[hint.seat]
            play.answer(hint.seat, hint.ate)
        assert "{" not in case.ending and len({case.says(s) for s in range(dinner.SEATS)}) == dinner.SEATS
    assert len(kinds & {"side", "apart", "same", "most", "every", "total", "dress", "shared", "either", "three"}) >= 7


def test_what_the_new_sentences_say_matches_how_they_count():
    """每一種說得通的情況，都照字面重新數一次。"""
    rng = random.Random(8)
    names = [g.name for g in dinner.GUESTS]
    wears = ["hat"] * 5 + ["glasses"] * 4 + ["scarf"] * 3 + [""] * 4
    for _ in range(6):
        ate = [rng.random() < .5 for _ in range(16)]
        for clue in dinner._new_sayings(rng, ate, rng.randrange(16), names, wears):
            for _k in range(6):
                world = rng.getrandbits(16)
                got = [s for s in clue.about if world >> s & 1]
                allowed = bool(clue.worlds >> world & 1)
                if clue.kind in ("side", "shared", "three", "total"):
                    number = re.search(r"(\d+) 位偷吃", clue.text)
                    many = int(number[1]) if number else 0 if "沒有人偷吃" in clue.text else len(clue.about)
                    assert allowed == (len(got) == many), clue.text
                if clue.kind == "either":
                    assert allowed == (len(got) < 2 if "沒偷吃" in clue.text else len(got) > 0), clue.text
                if clue.kind == "apart":
                    at = [clue.about.index(s) for s in got]
                    assert allowed == (len(at) == 2 and at[1] - at[0] > 1), clue.text
                if clue.kind == "same":
                    assert allowed == (sum(s in clue.about[:4] for s in got) == sum(s in clue.about[4:] for s in got)), clue.text
                if clue.kind == "dress":
                    first, second = (next(k for k, (w, _n) in dinner.WEARS.items() if w == words) for words in re.findall("|".join(w for w, _n in dinner.WEARS.values()), clue.text))
                    assert allowed == (sum(wears[s] == first for s in got) > sum(wears[s] == second for s in got)), clue.text
                if clue.kind in ("every", "most"):
                    lines = [dinner._LINES[n] for n in (dinner.COLUMNS if "行" in clue.text else dinner.ROWS)]
                    counts = [sum(world >> s & 1 for s in line) for line in lines]
                    if clue.kind == "every":
                        assert allowed == (max(counts) < 4 if "沒偷吃" in clue.text else min(counts) > 0), clue.text
                    else:
                        top = lines.index(clue.about)
                        assert allowed == all(counts[top] > c for k, c in enumerate(counts) if k != top), clue.text


def test_new_sentences_fit_their_cards(build):
    from cmuh_common import game_table
    w = build("dinner")
    for case in _fresh_cases():
        for seat in range(dinner.SEATS):
            lines = game_table.wrap(w, case.says(seat), 11, 166).split("\n")
            assert len(lines) <= 3 and not any(line[0] in "，。：？" for line in lines), lines


def test_a_week_is_one_story_and_never_says_who_did_it():
    assert dinner_story.FIRST.weekday() == 0 and len({w[0].week for w in dinner_story.WEEKS}) == len(dinner_story.WEEKS) == 12
    names = {g.name for g in dinner.GUESTS}
    assert set(dinner_story.HABITS) == names and all(len(set(said)) == 4 for said in dinner_story.HABITS.values())
    for week in dinner_story.WEEKS:
        assert len(week) == 7 and len({n.week for n in week}) == 1
        for night in week:
            assert set(re.findall(r"{(.)}", night.ending)) <= set("abc") and "{" not in night.opening
            assert len(night.food) <= 8 and len(night.opening) <= 24 and len(night.ending) <= 45
    first = dinner.daily(dinner_story.FIRST)
    assert first.week == dinner_story.WEEKS[0][0].week and first.food == dinner_story.WEEKS[0][0].food
    assert dinner_story.night(dinner_story.FIRST + timedelta(days=84)) == dinner_story.WEEKS[0][0]
    assert not dinner.daily(dinner_story.FIRST - timedelta(days=1)).week


def test_the_story_is_on_the_panel_and_old_extra_cases_still_open(build, tmp_path):
    (tmp_path / "saves.json").write_text(json.dumps({"dinner:more": {"rev": game_saves.REV, "at": 1, "note": "", "state": {
        "key": "more-22", "level": "easy", "known": [*dinner.make("more-22", "easy").start], "hints": 0, "day": ""}}}), encoding="utf-8")
    w = build("dinner", dinner_story.FIRST)
    assert w.game.case.week in _words(w) and "怎麼玩" in _words(w)
    assert w.load_slot("dinner:more") and w.key == "more-22" and w.game.case == dinner.make("more-22", "easy")
    w.another("easy")
    assert w.key.startswith("new-") and not w.game.case.week


# ── 骰子撲克：會算的小算 ──
def test_the_careful_player_knows_the_average_of_every_keep():
    values = {dice: float(sum(dice)) for dice in dicepoker_brain._FULL}
    means = dicepoker_brain.after_rolling(values)
    assert len(values) == 252 and means[()] == pytest.approx(17.5) and means[(6, 6)] == pytest.approx(22.5)
    five = dicepoker_brain.after_rolling({d: float(len(set(d)) == 1) for d in values})
    assert five[(4, 4, 4, 4)] == pytest.approx(1 / 6) and five[()] == pytest.approx(6 / 6 ** 5)
    assert dicepoker_brain.best_keep(means, [1, 6, 2, 5, 4]) == (4, 5, 6)
    assert dicepoker_brain.held([5, 2, 5, 1, 5], (5, 5)) == [True, False, True, False, False]


def test_the_last_box_counts_the_bonus():
    player = dicepoker.Player(random.Random(1))
    player.sheet.filled = {c: 0 for c in dicepoker.CATS if c not in ("sixes", "chance")} | {"fives": 25, "fours": 16, "ones": 4}
    player.rolls, player.dice = 3, [6, 6, 6, 5, 5]                                           # 填六點剛好 63
    assert dicepoker_brain.advice(player) == ((5, 5, 6, 6, 6), "sixes")


def _average(turn, games):
    totals = []
    for seed in range(games):
        player = dicepoker.Player(random.Random(seed))
        while not player.sheet.done:
            turn(player)
        totals.append(player.sheet.total())
    return sum(totals) / games


def test_the_careful_player_is_clearly_better():
    assert _average(dicepoker_brain.turn, 40) > _average(dicepoker.ai_turn, 40) + 20


def test_changing_how_he_plays_is_remembered(build):
    w = build("dice")
    assert w.level == "easy" and "哪個點數多就留哪個" in _words(w)
    _press(w, "認真")
    assert w.level == "hard" and "每種留法都算過平均" in _words(w) and build("dice").level == "hard"


def test_asking_what_he_would_do(build):
    w = build("dice")
    w.ask()
    assert "先擲一次" in w.msg.cget("text") and not w.game.me.rolls
    w.game.me.rolls, w.game.me.dice = 1, [6, 6, 6, 6, 2]
    w.ask()
    assert w.game.me.held == [True] * 4 + [False] and w.game.me.dice == [6, 6, 6, 6, 2]
    w.game.me.rolls = 3
    w.ask()
    assert w.tip in dicepoker.CATS and dicepoker.CAT_NAME[w.tip] in w.msg.cget("text")
    w.fill(w.tip)
    assert not w.tip and len(w.game.cpu.sheet.filled) == 1
