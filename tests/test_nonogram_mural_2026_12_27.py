# -*- coding: utf-8 -*-
"""數織拼大圖：六塊各是一題，拼好的留著，全部拼好小窩多一張壁畫。"""
import json
import random
from datetime import date

import pytest

from cmuh_common import game_records
from cmuh_common.desk_pet import furniture, model
from cmuh_common.tablegames import nonogram, nonogram_pictures
from cmuh_common.tablegames.nonogram_ui import NonogramWindow

MURALS = nonogram_pictures.murals()
TODAY = date(2026, 12, 27)


@pytest.fixture
def play(tk_root, tmp_path):
    w = NonogramWindow(tk_root, records_path=str(tmp_path / "game_records.json"), store_path=str(tmp_path / "puzzles.json"), rng=random.Random(3), today=lambda: TODAY)
    w.keep_progress(str(tmp_path / "saves.json"))
    yield w
    w.close()


def _solve(w):
    for i, on in enumerate(w.game.solution):
        if on and w.game.marks[i] != 1:
            w.mark(i, 1)
    w.shown = 99
    w.render()


def _words(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]


def test_every_piece_can_be_worked_out_without_guessing():
    small = {p.key for p in nonogram_pictures.every()}
    for mural in MURALS:
        assert len(mural.cells) == 600
        again = [""] * 20
        for k in range(6):
            piece = mural.piece(k)
            rows, cols, solution = piece.puzzle()
            assert nonogram.line_solve(rows, cols) == solution and all(rows) and all(cols), piece.key
            assert all(c.upper() in nonogram_pictures.COLOURS for c in piece.cells)
            assert piece.key not in small and nonogram_pictures.pieces()[piece.key] == piece
            for r in range(10):
                again[k // 3 * 10 + r] += piece.cells[r * 10:r * 10 + 10]
                assert {mural.piece_at((k // 3 * 10 + r) * 30 + k % 3 * 10 + c) for c in range(10)} == {k}
        assert "".join(again) == mural.cells


def test_the_nest_knows_every_mural(tmp_path):
    assert game_records.MURALS == tuple(m.key for m in MURALS)
    first, second = MURALS[:2]
    (tmp_path / "puzzles.json").write_text(json.dumps({"nonogram": {"pics": {f"{first.key}{k}": "2026-12-27" for k in range(6)} | {f"{second.key}0": "2026-12-27"}}}), encoding="utf-8")
    state = model.PetState()
    before = furniture.BY_ID["trophy"].count(state, TODAY)
    state.wins = game_records.wins(lambda name: str(tmp_path / name))
    for mural in MURALS:
        thing = furniture.BY_ID[f"mural_{mural.key}"]
        assert thing.name == mural.name and thing.wall
        assert thing.count(state, TODAY) == int(mural is first)
        assert furniture.picture(thing.id).size == (34, 24)
    assert furniture.BY_ID["trophy"].count(state, TODAY) == before == 0                 # 壁畫不算贏了一局


def test_pieces_light_up_one_by_one_until_the_whole_picture_is_done(play):
    mural = MURALS[0]
    play.book.show("big")
    assert "第 1 塊" in _words(play) and "拼好 0 塊，共 6 塊" in _words(play)
    play.book.play(f"{mural.key}0")
    assert not play.book.open and mural.name not in _words(play)[:3] and play.day == ""
    for k in range(6):
        assert play.mode == f"{mural.key}{k}"
        _solve(play)
        assert ("六塊都拼好了，小窩可以掛這張" if k == 5 else f"第 {k + 1} 塊好了，還有 {5 - k} 塊") in _words(play)
        play.fx_again()
    assert play.book.open and play.book.page == "big" and "六塊都拼好了" in _words(play)
    assert not mural.missing(play.store.pictures("nonogram"))
    assert play.store.best("nonogram", "r10") > 0 or play.done_secs == 0
    assert set(play.store.data["nonogram"]["best"]) <= {"r10"}
    play.book.show()
    assert f"畫冊　0 / {len(nonogram_pictures.every())}" in _words(play)                # 大圖的塊不算進小圖


def test_a_half_done_piece_waits_while_another_is_done(play):
    a, b = f"{MURALS[1].key}2", f"{MURALS[1].key}4"
    play.start(a)
    play.mark(play.game.solution.index(1), 1)
    marks = list(play.game.marks)
    play.book.show("big")
    assert _words(play).count("接著拼") == 2                                            # 那一塊上面和右邊
    play.book.play(a)
    assert not play.book.open and play.game.marks == marks
    play.start(b)
    play.mark(play.game.solution.index(1), 1)
    play.book.show("big")
    play.book.play(a)
    assert play.mode == a and play.game.marks == marks and play.book.mural == MURALS[1].key


def test_looking_at_another_picture_does_not_change_the_one_being_done(play):
    here, there = MURALS[0], MURALS[1]
    play.start(f"{here.key}0")
    play.book.show("big")
    play.book.look_at(there.key)
    assert f"{there.name}" in _words(play)
    play.book._back()
    assert f"{here.name}　0 / 6" in _words(play) and f"{there.name}　0 / 6" not in _words(play)


def test_a_solved_piece_can_be_done_again(play):
    key = f"{MURALS[2].key}1"
    play.start(key)
    _solve(play)
    play.book.show("big")
    play.book.play(key)
    assert play.mode == key and not any(play.game.marks) and play.done_secs is None and play.picture is None
