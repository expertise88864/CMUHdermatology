"""棋盤和謎題的第一次、三分鐘就要走、隔天回來：做到一半的不會不見，走不了會說為什麼，頭幾局多說一點。"""
from __future__ import annotations

import json
import random
import time
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import ANY

import pytest

from cmuh_common import game_options, game_records, game_saves
from cmuh_common.gomoku import ai, engine as gomoku, search
from cmuh_common.tablegames import puzzle_month, puzzle_window, xiangqi as xq, xiangqi_think

TODAY = date(2026, 12, 27)
SAVES = "saves.json"


@pytest.fixture
def build(tk_root, tmp_path):
    from cmuh_common.gomoku.ui import GomokuWindow
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    from cmuh_common.tablegames.checkers_ui import CheckersWindow
    from cmuh_common.tablegames.nonogram_ui import NonogramWindow
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    made = []

    def make(name, today=lambda: TODAY):
        records = str(tmp_path / "game_records.json")
        puzzles = {"records_path": records, "store_path": str(tmp_path / "puzzles.json"), "rng": random.Random(3), "today": today}
        w = {"sudoku": lambda: SudokuWindow(tk_root, **puzzles), "nonogram": lambda: NonogramWindow(tk_root, **puzzles),
             "xiangqi": lambda: XiangqiWindow(tk_root, records_path=records, rng=random.Random(3), today=today),
             "checkers": lambda: CheckersWindow(tk_root, records_path=records, rng=random.Random(3)),
             "gomoku": lambda: GomokuWindow(tk_root, stats_path=str(tmp_path / "gomoku.json"), rng=random.Random(3)),
             "minesweeper": lambda: MinesweeperWindow(tk_root, stats_path=str(tmp_path / "mines.json"), today=today)}[name]()
        w.keep_progress(str(tmp_path / SAVES))
        made.append(w)
        return w
    yield make
    for w in made:
        if w.exists():
            w.close()


def slots(tmp_path):
    path = tmp_path / SAVES
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def words(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]


def said(w):
    return str(w.msg.cget("text"))


def step(w):
    """在題目上做一點點。"""
    if w.game_id == "sudoku":
        w.put(w.game.solution[w.sel])
    else:
        w.mark(w.game.solution.index(1), 1)


def board(w):
    return list(w.game.grid if w.game_id == "sudoku" else w.game.marks)


# ── 做到一半的題目 ──
@pytest.mark.parametrize("name, daily, late", [("sudoku", "daily", "past"), ("nonogram", "d10", "p10"), ("nonogram", "d15", "p15")])
def test_yesterdays_half_done_puzzle_waits_in_the_calendar(build, tmp_path, name, daily, late):
    w = build(name)
    w.start(daily)
    step(w)
    half = board(w)
    w.win.destroy()
    w = build(name, lambda: TODAY + timedelta(days=1))
    assert w.day == "2026-12-28" and board(w) != half and "12 月 27 日做到一半" in said(w)          # 打開是今天的，也說昨天的在哪裡
    (slot, row), = slots(tmp_path).items()
    assert slot == f"{name}:{late}:2026-12-27" and row["note"].startswith("12 月 27 日的題目，") and slot.startswith(game_saves.CATCH_UP)
    if name == "sudoku":
        w.show_month()
    else:
        w.book.show("month")
        w.book._resize(int(late[1:]))
    assert words(w).count(puzzle_month.HALF) == 1
    w.open_day(TODAY)
    assert (w.mode, w.day) == (late, "2026-12-27") and board(w) == half


def test_every_missed_day_keeps_its_own_half(build):
    w = build("sudoku")
    halves = {}
    for day in (3, 9, 14):
        w.open_day(date(2026, 12, day))
        step(w)
        halves[day] = board(w)
    for day, half in halves.items():
        w.open_day(date(2026, 12, day))
        assert w.day == f"2026-12-{day:02d}" and board(w) == half


def test_the_old_single_place_for_a_missed_day_still_opens(build, tmp_path):
    w = build("sudoku")
    w.open_day(date(2026, 12, 9))
    step(w)
    half = board(w)
    w.win.destroy()
    row = slots(tmp_path)["sudoku:past:2026-12-09"]
    (tmp_path / SAVES).write_text(json.dumps({"sudoku:past": row}), encoding="utf-8")                # 改版以前存的樣子
    w = build("sudoku")
    assert w.day == "2026-12-09" and board(w) == half and set(slots(tmp_path)) == {"sudoku:past:2026-12-09"}


def test_only_the_latest_halves_are_kept(build, tmp_path):
    w = build("sudoku")
    w.open_day(date(2026, 12, 9))
    step(w)
    w.win.destroy()
    row = slots(tmp_path)["sudoku:past:2026-12-09"]
    days = [f"2025-{n // 28 + 1:02d}-{n % 28 + 1:02d}" for n in range(40)]
    many = {f"sudoku:past:{day}": row | {"at": n, "state": row["state"] | {"day": day}} for n, day in enumerate(days)}
    (tmp_path / SAVES).write_text(json.dumps(many | {"xiangqi": row | {"at": 0}}), encoding="utf-8")
    build("sudoku")
    left = slots(tmp_path)
    assert len(left) == 32 and "xiangqi" in left and "sudoku:past:2025-01-01" not in left


def test_midnight_does_not_take_the_puzzle_away(build, tmp_path):
    now = [TODAY]
    w = build("sudoku", lambda: now[0])
    step(w)
    w.save_progress()
    half, puzzle = board(w), w.game.puzzle
    now[0] = TODAY + timedelta(days=1)
    w.save_progress()
    assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27"} and board(w) == half                  # 盤面不動，只是換了一格存
    w.start("daily")
    assert w.day == "2026-12-28" and w.game.puzzle != puzzle
    w.open_day(TODAY)
    assert board(w) == half


@pytest.mark.parametrize("today_first", [True, False])
def test_a_full_disk_at_midnight_keeps_the_saved_puzzle(build, tmp_path, monkeypatch, today_first):
    from cmuh_common import atomic_io
    now, full, write = [TODAY], [False], atomic_io.atomic_write_json

    def writes(*args, **more):
        if full[0]:
            raise OSError(28, "disk full")
        return write(*args, **more)
    monkeypatch.setattr(atomic_io, "atomic_write_json", writes)
    w = build("sudoku", lambda: now[0])
    step(w)
    w.save_progress()
    before, half = slots(tmp_path), board(w)
    now[0], full[0] = TODAY + timedelta(days=1), True
    w.save_progress()
    assert slots(tmp_path) == before
    w.start("daily")                                                 # 今天的先做了，也不能蓋掉昨天的
    if today_first:
        step(w)
        w.save_progress()
        assert slots(tmp_path) == before
        full[0] = False
        w.save_progress()
        assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27", "sudoku:daily"}
    w.open_day(TODAY)                                                # 還沒搬成就從月曆打開，也是原來那一題
    assert board(w) == half and w.mode == "past"
    full[0] = False
    w.sel = w.game.grid.index(0)
    step(w)
    w.save_progress()
    assert board(w) != half and slots(tmp_path)["sudoku:past:2026-12-27"]["state"] == w.progress() | {"secs": ANY}


def test_a_file_that_cannot_be_read_for_a_moment_loses_nothing(build, tmp_path, monkeypatch):
    w = build("sudoku")
    step(w)
    half = board(w)
    w.win.destroy()
    load, fail = game_saves._load, [2]

    def reads(path):
        fail[0] -= 1
        return None if fail[0] >= 0 else load(path)
    monkeypatch.setattr(game_saves, "_load", reads)
    monkeypatch.setattr(puzzle_window, "_load", reads)
    w = build("sudoku", lambda: TODAY + timedelta(days=1))           # 開窗和搬家都讀不到，後來又讀得到了
    step(w)
    w.save_progress()
    assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27", "sudoku:daily"}
    w.open_day(TODAY)
    assert board(w) == half


@pytest.mark.parametrize("broken", ["daily", "past"])
def test_a_damaged_copy_never_replaces_a_good_one(build, tmp_path, broken):
    w = build("sudoku")
    step(w)
    half = board(w)
    w.win.destroy()
    row = slots(tmp_path)["sudoku:daily"]
    rows = {"sudoku:daily": row, "sudoku:past:2026-12-27": row | {"state": row["state"] | {"mode": "past"}}}
    bad = rows[f"sudoku:{broken}" + (":2026-12-27" if broken == "past" else "")]
    bad["at"], bad["state"] = row["at"] + 9, {k: v for k, v in bad["state"].items() if k != "game"}
    (tmp_path / SAVES).write_text(json.dumps(rows), encoding="utf-8")
    w = build("sudoku", lambda: TODAY + timedelta(days=1))
    assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27"}
    w.open_day(TODAY)
    assert board(w) == half


def test_yesterdays_puzzle_is_found_even_if_another_was_played_later(build, tmp_path):
    w = build("sudoku")
    step(w)
    half = board(w)
    w.start("easy")
    step(w)
    easy = board(w)
    w.win.destroy()
    data = slots(tmp_path)
    data["sudoku:easy"]["at"] += 60
    (tmp_path / SAVES).write_text(json.dumps(data), encoding="utf-8")
    w = build("sudoku", lambda: TODAY + timedelta(days=1))
    assert w.mode == "easy" and board(w) == easy and "12 月 27 日做到一半" in said(w)
    assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27", "sudoku:easy"}
    w.open_day(TODAY)
    assert board(w) == half


@pytest.mark.parametrize("slot, state, note", [
    ("sudoku:daily", {"day": "0"}, "x"), ("sudoku:daily", {"day": 5}, "x"), ("sudoku:daily", {"day": "2026-12-20"}, None),
    ("sudoku:past", {"mode": "past", "day": "20261220"}, "x"), ("sudoku:past:2026-12-09", {"mode": "past", "day": "2026-12-10"}, "x"),
    ("sudoku:past:2026-12-09", {"mode": "easy", "day": ""}, "x"), ("sudoku:easy", {"mode": "hard", "day": ""}, "x")])
def test_a_damaged_row_neither_stops_saving_nor_replaces_another_puzzle(build, tmp_path, slot, state, note):
    w = build("sudoku")
    step(w)
    w.win.destroy()
    row = slots(tmp_path)["sudoku:daily"]
    good = row | {"at": 1, "state": row["state"] | {"mode": "past", "day": "2026-12-10"}}
    bad = row | {"at": 9, "state": row["state"] | state, "note": note}
    if note is None:
        del bad["note"]
    (tmp_path / SAVES).write_text(json.dumps({"sudoku:past:2026-12-10": good, slot: bad}), encoding="utf-8")
    w = build("sudoku")
    assert (w.mode, w.day) == ("daily", "2026-12-27")
    step(w)
    w.save_progress()
    left = slots(tmp_path)
    assert left["sudoku:past:2026-12-10"] == good and left["sudoku:daily"]["state"]["day"] == "2026-12-27"
    assert set(left) == {"sudoku:past:2026-12-10", "sudoku:daily"} | ({"sudoku:past:2026-12-20"} if note is None else set())


@pytest.mark.parametrize("name, daily, past", [("sudoku", "daily", "past"), ("nonogram", "d15", "p15")])
def test_no_kind_of_damage_replaces_a_good_copy(build, tmp_path, name, daily, past):
    """新的那一份任何一個地方壞掉，都不能取代那一天好的那一份。"""
    w = build(name)
    w.start(daily)
    step(w)
    half = board(w)
    w.win.destroy()
    row = slots(tmp_path)[f"{name}:{daily}"]
    home = f"{name}:{past}:2026-12-27"
    good = row | {"at": 1, "note": "12 月 27 日的題目，x", "state": row["state"] | {"mode": past}}
    w = build(name)
    fields = row["state"]["game"]["fields"]
    swapped = list(fields["solution"])
    blank = fields["marks" if name == "nonogram" else "puzzle"].index(0)
    swapped[blank] = swapped[blank] % 9 + 1 if name == "sudoku" else 1 - swapped[blank]                # 看起來像樣，其實不是一個答案
    odd = [("solution", swapped), *([("w", 15.0), ("h", 15.0)] if name == "nonogram" else [("mistakes", 0.0)])]
    for field, junk in odd:
        assert not w.can_open(f"{name}:{daily}", row | {"state": row["state"] | {"game": {"object": "Game", "fields": fields | {field: junk}}}}), field
    for field, value in fields.items():
        for junk in (None, "x", [], 99, {"object": "Game", "fields": {}}, *([value[:-1], [None] * len(value), [99] * len(value)] if isinstance(value, list) else [])):
            if junk == 99 and field == "mistakes":
                continue
            bad = row | {"state": row["state"] | {"game": {"object": "Game", "fields": fields | {field: junk}}}}
            assert not w.can_open(f"{name}:{daily}", bad), (field, junk)
    for state in ({"secs": None}, {"secs": float("nan")}, {"secs": -1}, {"mode": past}, {"mode": "r10"}, {"day": ""}, {"game": None}, {"game": 5}):
        bad = row | {"at": 99, "state": row["state"] | state}
        (tmp_path / SAVES).write_text(json.dumps({home: good, f"{name}:{daily}": bad}), encoding="utf-8")
        w = build(name, lambda: TODAY + timedelta(days=1))
        assert slots(tmp_path).get(home) == good, state
        w.show_month()
        if name == "nonogram":
            w.book.show("month")
            w.book._resize(15)
        w.open_day(TODAY)
        assert board(w) == half, state
        w.win.destroy()


def test_the_other_size_is_never_opened_from_the_waiting_place(build, tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    w = build("nonogram")
    w.start("d15")
    step(w)
    w.win.destroy()
    row = slots(tmp_path)["nonogram:d15"]
    (tmp_path / SAVES).write_text(json.dumps({"nonogram:d10": row}), encoding="utf-8")

    def full(*_args, **_more):
        raise OSError(28, "disk full")
    monkeypatch.setattr(atomic_io, "atomic_write_json", full)
    w = build("nonogram", lambda: TODAY + timedelta(days=1))
    w.book.show("month")
    w.book._resize(10)
    w.open_day(TODAY)
    assert (w.mode, w.game.w) == ("p10", 10) and not w.started()


def test_an_unreadable_file_never_opens_an_empty_puzzle_over_a_half_done_one(build, tmp_path, monkeypatch):
    w = build("sudoku")
    w.open_day(date(2026, 12, 9))
    step(w)
    half = board(w)
    w.start("easy")
    load, fail = game_saves._load, [False]

    def reads(path):
        return None if fail[0] else load(path)
    monkeypatch.setattr(game_saves, "_load", reads)
    monkeypatch.setattr(puzzle_window, "_load", reads)
    fail[0] = True
    w.open_day(date(2026, 12, 9))
    w.start("hard")
    assert w.mode == "easy" and "請再點一次" in said(w)
    for miss in range(4):                                            # 前幾次讀得到，接著那一次讀不到
        reads_left, fail[0] = [miss], False
        monkeypatch.setattr(puzzle_window, "_load", lambda path, left=reads_left: (left.append(left.pop() - 1), load(path) if left[0] >= 0 else None)[1])
        w.open_day(date(2026, 12, 9))
        assert w.mode == "easy" or board(w) == half
        w.save_progress()
        w.start("easy")
    monkeypatch.setattr(puzzle_window, "_load", load)
    w.open_day(date(2026, 12, 9))
    assert board(w) == half and "請再點一次" not in said(w)


def unreadable(patch):
    patch.setattr(game_saves, "_load", lambda _path: None)
    patch.setattr(puzzle_window, "_load", lambda _path: None)


@pytest.mark.parametrize("name", ["sudoku", "nonogram", "xiangqi", "gomoku", "checkers", "minesweeper"])
def test_playing_before_the_file_can_be_read_never_covers_the_old_game(build, tmp_path, monkeypatch, name):
    def play(w):
        if name == "minesweeper":
            x, y = w._center(40)
            w._press(SimpleNamespace(x=x, y=y))
            w._release(SimpleNamespace(x=x, y=y))
            end = time.monotonic() + 20                       # 不用猜的盤面在背景排
            while not w.progress() and time.monotonic() < end:
                w.win.update()
        elif name in ("sudoku", "nonogram"):
            step(w)
        else:
            _play_one(w)
        w.stop_turn()
    w = build(name)
    play(w)
    w.save_progress()
    w.win.destroy()
    before = slots(tmp_path)
    assert before
    with monkeypatch.context() as patch:
        unreadable(patch)
        w = build(name)
        play(w)
        w.save_progress()
    w.save_progress()
    now = w.progress()
    w.hide()
    w.win.destroy()
    assert slots(tmp_path) == before and now
    w = build(name)
    assert w.progress()


def test_an_unseen_puzzle_stays_safe_past_midnight(build, tmp_path, monkeypatch):
    now = [TODAY]
    w = build("sudoku", lambda: now[0])
    step(w)
    step_two = w.game.grid.index(0)
    w.sel = step_two
    step(w)
    half = board(w)
    w.win.destroy()
    with monkeypatch.context() as patch:
        unreadable(patch)
        w = build("sudoku", lambda: now[0])
        step(w)
        w.save_progress()
    w.save_progress()
    old = slots(tmp_path)["sudoku:daily"]["state"]["game"]
    now[0] += timedelta(days=1)
    for _ in range(3):
        w.save_progress()
    assert {slot: row["state"]["game"] for slot, row in slots(tmp_path).items()} == {"sudoku:past:2026-12-27": old}
    w.start("daily")                                                 # 今天的照樣存得了
    step(w)
    w.save_progress()
    assert set(slots(tmp_path)) == {"sudoku:past:2026-12-27", "sudoku:daily"}
    w.open_day(TODAY)
    assert board(w) == half
    w.sel = w.game.grid.index(0)
    step(w)
    w.save_progress()                                                # 打開過了，接著存
    assert slots(tmp_path)["sudoku:past:2026-12-27"]["state"]["game"] != old


def test_a_protected_puzzle_opened_before_it_could_be_moved_is_saved_again(build, tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    w = build("sudoku")
    step(w)
    half = board(w)
    w.win.destroy()

    def full(*_args, **_more):
        raise OSError(28, "disk full")
    with monkeypatch.context() as disk:
        disk.setattr(atomic_io, "atomic_write_json", full)
        with monkeypatch.context() as patch:
            unreadable(patch)
            w = build("sudoku", lambda: TODAY + timedelta(days=1))
            w.start("easy")
            step(w)
        w.save_progress()                                            # 讀得到了，還寫不進去
        w.open_day(TODAY)
        assert board(w) == half
    w.sel = w.game.grid.index(0)
    step(w)
    more = board(w)
    w.save_progress()
    w.win.destroy()
    w = build("sudoku", lambda: TODAY + timedelta(days=1))
    w.open_day(TODAY)
    assert board(w) == more != half


def test_the_opponents_first_stone_does_not_keep_the_old_game_away(build, monkeypatch):
    w = build("gomoku")
    w.set_option(human=gomoku.WHITE)
    w.stop_turn()
    for i in (112, 113, 97):
        w.game.play(i)
    before = w.progress()
    w.win.destroy()
    with monkeypatch.context() as patch:
        unreadable(patch)
        w = build("gomoku")
        w.stop_turn()
        w.game.play(112)
        assert w.progress() and not w.taken_up()
        w.save_progress()
    w.save_progress()
    w.stop_turn()
    assert w.progress()["moves"][:3] == before["moves"]


def test_a_hidden_card_table_is_not_dealt_back_until_it_is_called(tk_root, tmp_path, monkeypatch):
    from cmuh_common.cards import ui as cards_ui
    path = str(tmp_path / SAVES)
    for kind in cards_ui.GAMES:
        def make(kind=kind):
            w = cards_ui.CardTableWindow(tk_root, game_id=kind, records_path=str(tmp_path / "cards.json"), rng=random.Random(3))
            w.keep_progress(path)
            return w
        w = make()
        w.touch()
        w.save_progress()
        w.win.destroy()
        with monkeypatch.context() as patch:
            unreadable(patch)
            w = make()
            w.hide()
        w.save_progress()
        assert w._unopened and w.progress() is None, kind                  # 收著的時候不接回來，牌友也不動
        w.present()
        assert not w._unopened and w.progress(), kind
        w.close()


def test_a_game_is_picked_up_once_the_file_can_be_read(build, monkeypatch):
    for name in ("sudoku", "xiangqi"):
        w = build(name)
        step(w) if name == "sudoku" else _play_one(w)
        w.stop_turn()
        before = w.progress()
        w.win.destroy()
        load = game_saves._load
        with monkeypatch.context() as patch:
            unreadable(patch)
            w = build(name)
            assert w.progress() is None
        assert game_saves._load is load
        w.save_progress()
        w.stop_turn()
        assert (w.progress() or {}).get("game") == before["game"]


def test_the_old_single_place_never_covers_a_newer_day(build, tmp_path, monkeypatch):
    w = build("sudoku")
    w.open_day(date(2026, 12, 9))
    step(w)
    w.win.destroy()
    row = slots(tmp_path)["sudoku:past:2026-12-09"]
    newer = row | {"at": row["at"] + 5}
    w = build("sudoku")
    w._unfiled = False
    (tmp_path / SAVES).write_text(json.dumps({"sudoku:past": row, "sudoku:past:2026-12-09": newer}), encoding="utf-8")
    monkeypatch.setattr(puzzle_window, "_load", lambda _path: None)                                 # 看不到那一天有沒有：先不搬
    assert not w.load_slot("sudoku:past", row)
    assert slots(tmp_path) == {"sudoku:past": row, "sudoku:past:2026-12-09": newer}
    monkeypatch.undo()
    assert w.load_slot("sudoku:past", row) and slots(tmp_path) == {"sudoku:past:2026-12-09": newer}


def test_taking_back_does_not_jump_to_another_level(build):
    w = build("sudoku")
    w.start("hard")
    step(w)
    hard = board(w)
    w.start("easy")
    step(w)
    w.start("easy")                                                  # 簡單換了新題，舊的先留著
    w.start("hard")
    assert board(w) == hard and "復原" not in said(w)
    w.undo()
    assert w.mode == "hard" and board(w) == hard


@pytest.mark.parametrize("name, mode", [("sudoku", "easy"), ("nonogram", "r10")])
def test_a_new_puzzle_by_mistake_can_be_taken_back(build, name, mode):
    w = build(name)
    w.start(mode)
    step(w)
    half = board(w)
    w.start(mode)
    assert board(w) != half and "復原" in said(w)
    w.start(mode)                                                    # 再按一次也一樣
    w.undo()
    assert board(w) == half and w.done_secs is None
    w.start(mode)
    step(w)
    w.undo()
    w.undo()                                                         # 新的一題動過了：復原只到它的開頭
    assert board(w) != half


# ── 按錯「新局」 ──
def _play_one(w):
    if w.game_id == "gomoku":
        assert w.play(w.game.size * 7 + 7)
    elif w.game_id == "xiangqi":
        frm, to = w.game.moves()[0]
        w.touch()
        w.click_point(frm)
        w.click_point(to)
    else:
        frm, to = w.game.moves(0)[0][:2]
        w.touch()
        w.click_hole(frm)
        w.click_hole(to)
        w.finish_animations()


@pytest.mark.parametrize("name", ["gomoku", "xiangqi", "checkers"])
def test_a_new_game_by_mistake_can_be_taken_back(build, name):
    w = build(name)
    _play_one(w)
    w.stop_turn()
    before = w.progress()
    w.new_game()
    w.new_game()
    assert w.progress() is None and "悔棋" in said(w)
    w.undo()
    w.stop_turn()
    assert w.progress() == before
    w.set_option(level="hard")                                       # 按到別的難度也一樣
    w.undo()
    w.stop_turn()
    assert w.progress() == before and w.level == "easy"
    w.new_game()
    _play_one(w)
    w.undo()
    w.undo()                                                         # 新的一局動過了：不會跳回去
    assert not w.worth_keeping()


def test_undo_before_your_first_move_does_not_reroll_the_opening(build, tk_root):
    w = build("xiangqi")
    w.set_option(human=xq.BLACK)
    end = time.monotonic() + 10
    while not w.game.history and time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)
    first = list(w.game.history)
    assert len(first) == 1
    w.undo()
    assert w.game.history == first and not w.thinking


# ── 踩地雷：每日挑戰和平常的一局 ──
def _dig(w):
    b = w.board
    if not b.placed:
        b.set_layout(b.random_layout(0, random.Random(1)))
    w._gen_id += 1
    w.generating = False
    w._act(b.reveal(next(i for i in range(b.n) if not b.mine[i] and not b.opened[i])))
    b.toggle_flag(b.mine.index(1))


def test_the_ordinary_minefield_and_the_daily_one_do_not_replace_each_other(build):
    w = build("minesweeper")
    _dig(w)
    usual = list(w.board.mine)
    w.set_mode("daily")
    _dig(w)
    daily = list(w.board.mine)
    w.set_mode("classic")
    assert list(w.board.mine) == usual and any(w.board.flags)
    w.set_mode("classic")                                            # 已經選著的：不重開
    w.set_size(w.diff_id)
    w.set_no_guess(w.no_guess)
    assert list(w.board.mine) == usual and any(w.board.flags)
    w.set_mode("daily")
    assert list(w.board.mine) == daily and any(w.board.flags) and w.daily_day


def test_yesterdays_minefield_becomes_an_ordinary_one(build, tmp_path):
    w = build("minesweeper")
    w.set_mode("daily")
    _dig(w)
    mines = list(w.board.mine)
    w.win.destroy()
    w = build("minesweeper", lambda: TODAY + timedelta(days=1))
    assert w.daily_day == "2026-12-28" and set(slots(tmp_path)) == {"minesweeper"}
    w.set_mode("classic")
    assert list(w.board.mine) == mines and not w.daily_day and any(w.board.flags)


# ── 走不了，說為什麼 ──
def _place(**pieces):
    out = [0] * 90
    for name, at in pieces.items():
        out[at] = {"k": xq.KING, "r": xq.ROOK, "h": xq.HORSE, "e": xq.ELEPHANT, "c": xq.CANNON, "p": xq.PAWN, "a": xq.ADVISOR}[name[0]] * (1 if name[1] == "R" else -1)
    return out


def test_why_a_move_is_refused():
    at = xq.idx
    b = _place(kR=at(4, 9), kB=at(3, 0), rR=at(4, 7), rB=at(4, 2), hR=at(1, 9), eR=at(6, 5), cR=at(0, 5), pB=at(0, 3), pR=at(1, 8))
    for frm, to, why in ((at(4, 7), at(5, 7), "會被吃掉"), (at(4, 9), at(3, 9), "面對面"), (at(1, 9), at(2, 7), "蹩馬腿"), (at(6, 5), at(8, 3), "不能過河"),
                         (at(0, 5), at(0, 3), "隔著一顆"), (at(4, 7), at(4, 1), "擋著"), (at(4, 7), at(5, 6), "走直線"), (at(1, 8), at(2, 8), "過了河")):
        assert why in xq.why_not(b, (frm, to)), (frm, to)
    assert not xq.why_not(b, (at(4, 7), at(4, 2))) and not xq.why_not(b, (at(4, 7), at(4, 9)))
    for frm in range(90):                                            # 走得了的沒有理由，走不了的一定有
        if b[frm] > 0:
            legal = {to for f, to in xq.legal_moves(b, xq.RED) if f == frm}
            for to in range(90):
                if to != frm and b[to] <= 0:
                    assert bool(xq.why_not(b, (frm, to))) is (to not in legal)


def test_a_refused_click_keeps_the_piece_and_says_why(build):
    w = build("xiangqi")
    horse = xq.idx(1, 9)
    w.click_point(horse)
    assert w.sel == horse and "走日字" in said(w)                     # 頭幾局：說牠怎麼走
    w.click_point(xq.idx(3, 8))
    assert w.sel == horse and "蹩馬腿" in said(w)
    w.click_point(xq.idx(7, 9))
    assert w.sel == xq.idx(7, 9)                                     # 點自己的另一顆：換一顆
    c = build("checkers")
    back = next(i for i, v in enumerate(c.game.board) if v == 0 and not __import__("cmuh_common.tablegames.checkers", fromlist=["x"]).moves_from(c.game.board, i))
    c.click_hole(back)
    assert "擋住" in said(c)
    front = c.game.moves(0)[0][0]
    c.click_hole(front)
    c.click_hole(next(i for i, v in enumerate(c.game.board) if v < 0 and i not in {to for f, to, _p in c.game.moves(0) if f == front}))
    assert c.sel == front and "到不了" in said(c)


# ── 第一次玩 ──
def test_a_first_game_starts_easy_and_later_ones_stay_as_they_were(build, tmp_path):
    assert build("xiangqi").level == build("checkers").level == build("gomoku").level == "easy"
    records = str(tmp_path / "game_records.json")
    game_records.record(records, "xiangqi", "loss")                  # 以前沒選過、一直下普通的人不會被改掉
    assert build("xiangqi").level == "normal" and game_records.played(records, "xiangqi") == 1
    game_options.set_level(records, "xiangqi", "hard")
    assert build("xiangqi").level == "hard"


def test_first_words_go_away(build, tk_root):
    n = build("nonogram")
    assert any("連在一起" in text for text in words(n))
    for i, on in enumerate(n.game.solution):
        if on:
            n.mark(i, 1)
    n.fx_again()
    assert "怎麼看數字" not in words(n) and "玩法" in words(n)
    s = build("sudoku")
    assert "怎麼玩" in words(s)
    s.learning = False
    s.render()
    assert "怎麼玩" not in words(s) and "這一題會用到" in words(s)


def test_gomoku_warns_a_beginner_and_only_a_beginner(build):
    w = build("gomoku")
    at = w.game.idx
    assert "先連成五顆" in said(w)
    w.game.moves = []
    for me, foe in ((at(0, 0), at(5, 7)), (at(14, 0), at(6, 7)), (at(0, 14), at(7, 7))):
        w.game.play(me)
        w.game.play(foe)
    w._after_move()
    assert "兩頭都空著" in said(w)
    w.stats["vs"]["easy|free"] = {"win": 1, "loss": 1, "draw": 0, "streak": 0, "best_streak": 1}
    w._after_move()
    assert "輪到你" in said(w)


# ── 電腦不讓人等 ──
def test_thinking_stops_when_the_next_look_would_not_finish(monkeypatch):
    """一層看完時已經用掉一大半時間，就不再開始下一層。"""
    clock = [0.0]
    monkeypatch.setattr(search.time, "monotonic", lambda: clock[0])
    looked = []
    real = search._Search.run

    def run(self, me, depth, alpha, beta, ply):
        if ply == 1:
            looked.append(depth)
            clock[0] += .05
        return real(self, me, depth, alpha, beta, ply)
    monkeypatch.setattr(search._Search, "run", run)
    g = gomoku.Game()
    for i in (112, 113, 97, 127):
        g.play(i)
    move = search.best_move(g.cells, 15, g.turn, False, rng=random.Random(1), budget_s=1.0)
    assert g.legal(move) and max(looked) == 0 and clock[0] < 1.0

    game = xq.Game(rng=random.Random(1))
    now = [0.0]
    monkeypatch.setattr(xiangqi_think.time, "monotonic", lambda: now[0])
    s = xiangqi_think.Search(game.board, xq.RED, seconds=1.0)
    depths = []
    look = s.look

    def seen(side, depth, *rest):
        if rest[2] == 1:
            depths.append(depth)
            now[0] += .02
        return look(side, depth, *rest)
    s.look = seen
    assert s.best(game.moves(), 9)[1] in game.moves()
    assert max(depths) == 0 and now[0] < 1.0


def test_a_half_finished_look_still_counts(monkeypatch):
    """時間到的時候，這一層已經看過的裡面有更好的就用它。"""
    g = gomoku.Game()
    for i in (112, 113, 97, 127, 98, 111):
        g.play(i)
    order = []

    def run(self, me, depth, alpha, beta, ply):
        if ply != 1:
            return 0
        order.append(depth)
        if depth == 0:
            return len(order)                                        # 第一層：愈前面的愈好
        if order.count(1) == 3:
            raise search._TimeUp
        return (100, -100)[order.count(1) - 1]                       # 第二層：原來最好的其實不行，第二個才好
    monkeypatch.setattr(search._Search, "run", run)
    picked = []
    real_put = search.Board.put

    def put(self, i, color):
        picked.append(i)
        real_put(self, i, color)
    monkeypatch.setattr(search.Board, "put", put)
    move = search.best_move(g.cells, 15, g.turn, False, rng=random.Random(1), budget_s=60)
    assert move == picked[-2]


# ── 普通：中間那一級（使用者 2026-12-27 要放軟），但不會做傻事 ──
def _some_positions(n):
    """隨便走幾十手之後的盤面。"""
    for seed in range(n):
        g = xq.Game(rng=random.Random(seed))
        for _ in range(12 + seed % 30):
            if g.over:
                break
            g.play(g.rng.choice(g.moves()))
        if not g.over:
            yield g


def test_normal_xiangqi_never_gives_a_piece_away_or_walks_into_mate():
    seen = 0
    for g in _some_positions(40):
        side, board = g.turn, list(g.board)

        def after(mv, side=side, board=board):
            """走這一步、對方把能吃的吃完之後，自己值幾分。"""
            return -xiangqi_think.Search(xq.apply(board, mv), -side).settle(-side, -xiangqi_think.MATE, xiangqi_think.MATE)
        best = max(map(after, g.moves()))
        for seed in range(3):
            g.rng = random.Random(seed)
            mv = g.suggest("normal")
            safe = [m for m in g.moves() if not xiangqi_think._mated_next(board, m, side)]
            assert mv in safe or not safe
            if len(safe) == len(g.moves()) and abs(best) < 5000:
                seen += 1
                there = [r for r in xq.legal_moves(xq.apply(board, mv), -side) if r[1] == mv[1]]
                assert after(mv) > best - 800, (seed, mv)           # 一個車 950
                assert not there or after(mv) > best - 300 or abs(board[mv[0]]) in (xq.PAWN, xq.ADVISOR, xq.ELEPHANT), (seed, mv)      # 剛走的馬、炮、車不會被白吃
    assert seen > 60


def test_normal_xiangqi_takes_a_mate_in_one():
    b = _place(kR=xq.idx(4, 9), kB=xq.idx(3, 0), rR=xq.idx(0, 1))
    b[xq.idx(8, 2)] = xq.ROOK
    for seed in range(12):
        g = xq.Game(rng=random.Random(seed))
        g.board, g.turn = list(b), xq.RED
        assert g.play(g.suggest("normal")) and g.winner == xq.RED


@pytest.mark.parametrize("color", [gomoku.BLACK, gomoku.WHITE])
def test_normal_gomoku_always_finishes_and_always_blocks_four(color):
    foe, row = gomoku.other(color), 7 * 15
    for seed in range(40):
        cells = [0] * 225
        for x in (4, 5, 6, 7):
            cells[row + x] = color
        cells[row + 3] = foe
        for x in (9, 10, 11, 12):
            cells[2 * 15 + x] = foe
        assert ai.choose_move(cells, 15, color, level="normal", rng=random.Random(seed)) == row + 8          # 自己能成五先成五
        assert ai.choose_move([gomoku.other(c) if c else 0 for c in cells], 15, color, level="normal", rng=random.Random(seed)) in (2 * 15 + 8, 2 * 15 + 13)
        cells[row + 7] = 0
        assert ai.choose_move(cells, 15, color, level="normal", rng=random.Random(seed)) in (2 * 15 + 8, 2 * 15 + 13)


def test_normal_gomoku_always_stops_an_open_three_but_can_miss_a_double(monkeypatch):
    foe, me = gomoku.BLACK, gomoku.WHITE
    at = lambda x, y: y * 15 + x
    cells = [0] * 225
    for i, c in ((at(5, 7), foe), (at(6, 7), foe), (at(7, 7), foe), (at(7, 3), me), (at(12, 12), me)):
        cells[i] = c
    assert {ai.choose_move(cells, 15, me, level="normal", rng=random.Random(s)) for s in range(60)} <= {at(3, 7), at(4, 7), at(8, 7), at(9, 7)}
    double = [0] * 225                                               # 黑下在 (7, 7) 就是兩條活三
    for i, c in ((at(5, 7), foe), (at(6, 7), foe), (at(7, 5), foe), (at(7, 6), foe), (at(1, 1), me), (at(13, 1), me), (at(1, 13), me)):
        double[i] = c
    picks = [ai.choose_move(double, 15, me, level="normal", rng=random.Random(s)) for s in range(60)]
    assert at(7, 7) in picks and len(set(picks)) > 3


def test_the_gomoku_hint_does_not_follow_the_softer_level(build, monkeypatch):
    w, asked = build("gomoku"), []
    monkeypatch.setattr(ai, "choose_move", lambda *a, **k: asked.append(a[4]) or 0)
    for level in ("easy", "normal"):
        w.set_option(level=level)
        w.hint()
    assert asked == ["hard", "hard"]
