# -*- coding: utf-8 -*-
"""數織的圖案、上色和畫冊。"""
import json
import random
from datetime import date, timedelta

import pytest

from cmuh_common import daily_plan
from cmuh_common.tablegames import nonogram, nonogram_pictures
from cmuh_common.tablegames.nonogram_ui import NonogramWindow
from cmuh_common.tablegames.puzzle_store import PuzzleStore

EVERY = nonogram_pictures.every()
TODAY = date(2026, 12, 27)


def test_every_picture_can_be_worked_out_without_guessing():
    assert len(EVERY) == len({p.key for p in EVERY}) == len({p.name for p in EVERY}) >= 50
    for picture in EVERY:
        assert len(picture.cells) == picture.size ** 2 and picture.size in (10, 15)
        assert all(c == "." or c.upper() in nonogram_pictures.COLOURS for c in picture.cells), picture.key
        for look in (picture, picture.turned()):
            rows, cols, solution = look.puzzle()
            assert nonogram.line_solve(rows, cols) == solution, picture.key
            found = nonogram_pictures.find(solution)                                # 塗的格子左右對稱時，分不出方向
            assert found.key == picture.key and found.solution == solution
            assert all(look.colour(i) for i, on in enumerate(solution) if on)       # 塗的格子一定有顏色
    assert nonogram_pictures.find([1] * 100) is None


@pytest.mark.parametrize("size", [10, 15])
def test_the_daily_puzzle_goes_through_all_pictures_before_repeating(size, monkeypatch):
    monkeypatch.setattr(daily_plan, "START", date.max)               # 10×10 分難易以前；分了以後的在 test_daily_week
    many = sum(p.size == size for p in EVERY)
    start = date.fromordinal(TODAY.toordinal() // many * many)
    seen = [nonogram_pictures.daily((start + timedelta(days=k)).isoformat(), size) for k in range(2 * many)]
    assert {p.size for p in seen} == {size}
    assert len({p.key for p in seen[:many]}) == len({p.key for p in seen[many:]}) == many
    assert [p.key for p in seen[:many]] != [p.key for p in seen[many:]]
    first = {p.key: p for p in seen[:many]}
    assert all(p == first[p.key].turned() for p in seen[many:])


def test_a_random_puzzle_prefers_pictures_not_collected_yet():
    tens = [p.key for p in EVERY if p.size == 10]
    for seed in range(20):
        got = nonogram_pictures.another(10, random.Random(seed), set(tens[2:]), {tens[0]})
        assert got.key == tens[1]
    later = [nonogram_pictures.another(10, random.Random(seed), set(tens), set()) for seed in range(20)]
    assert None in later and any(later)


@pytest.fixture
def play(tk_root, tmp_path):
    w = NonogramWindow(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "p.json"), rng=random.Random(3), today=lambda: TODAY)
    yield w
    w.close()


def _finish(w, tk_root):
    for i, on in enumerate(w.game.solution):
        w.game.marks[i] = 1 if on else 2
    w._check()
    while w.shown <= 2 * w.game.w:
        tk_root.update()


def _words(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]


def test_finishing_colours_the_picture_and_keeps_it(play, tk_root, tmp_path):
    picture = nonogram_pictures.daily(TODAY.isoformat(), 10)
    assert picture.name not in _words(play)                                         # 解完以前不說是什麼
    play.game.hinted = True
    _finish(play, tk_root)
    cell = next(i for i, c in enumerate(picture.cells) if c.isupper())
    assert play.cv.itemcget(f"cell{cell}", "fill") == picture.colour(cell)
    assert picture.name in _words(play) and "第一次畫出來，收進畫冊了" in _words(play)
    assert not play.fx.active                                                       # 不蓋住圖
    assert json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["nonogram"]["pics"] == {picture.key: "2026-12-27"}
    play.render()                                                                   # 改變大小後重畫：還是彩色
    assert picture.colour(cell) in {play.cv.itemcget(i, "fill") for i in play.cv.find_all() if play.cv.type(i) == "rectangle"}
    play.fx_again()
    assert play.mode == "r10" and play.picture is None and not any(play.game.marks)
    assert nonogram_pictures.find(play.game.solution).key != picture.key
    play.start("d10")
    _finish(play, tk_root)
    assert "畫冊裡已經有這一張" in _words(play)


def test_a_random_puzzle_does_not_give_away_todays_daily(play):
    today = {nonogram_pictures.daily(TODAY.isoformat(), n).key for n in (10, 15)}
    before = None
    for _k in range(40):
        play.start("r15")
        now = nonogram_pictures.find(play.game.solution).key
        assert now not in today and now != before
        before = now


def test_the_book_opens_over_the_puzzle_and_gives_it_back(play, tk_root):
    play.store.collect("nonogram", "heart", "2026-12-01")
    play.mark(play.game.solution.index(1), 1)
    marks = list(play.game.marks)
    play.book.show()
    words = _words(play)
    assert "愛心" in words and f"畫冊　1 / {len(EVERY)}" in words and "蝸牛" not in words
    assert play._paused_at is not None                                              # 看畫冊不算時間
    x, y = 32 + 35, 32 + 30
    play.click_at(x, y)
    assert play.book.seen == "heart" and play.game.marks == marks
    play._moved(type("E", (), {"x": 300, "y": 300})())
    play.click_at(652 + 100, 570)
    assert not play.book.open and play._paused_at is None and play.game.marks == marks and play.cv.find_withtag("cell0")


def test_the_book_survives_times_and_old_files(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"nonogram": {"best": {"d10": 50}, "pics": "壞掉"}}), encoding="utf-8")
    a, b = PuzzleStore(str(path)), PuzzleStore(str(path))
    assert a.collect("nonogram", "cat", "2026-12-27") and not a.collect("nonogram", "cat", "2027-01-01")
    b.finish("sudoku", "daily", 30, day="2026-12-27")
    again = PuzzleStore(str(path))
    assert again.pictures("nonogram") == {"cat": "2026-12-27"} and again.best("nonogram", "d10") == 50


def test_a_file_that_cannot_be_read_is_not_overwritten(tmp_path, monkeypatch):
    path = tmp_path / "p.json"
    store = PuzzleStore(str(path))
    store.collect("nonogram", "cat", "2026-12-27")
    kept = path.read_bytes()
    monkeypatch.setattr(store, "_load", lambda: ({}, False))
    assert not store.collect("nonogram", "dog", "2026-12-27") and path.read_bytes() == kept


def test_an_old_random_puzzle_without_a_picture_still_ends(play, tk_root):
    play.game = nonogram.Game(*nonogram.generate(10, random.Random(9)))
    play.render()
    for i, on in enumerate(play.game.solution):
        play.game.marks[i] = 1 if on else 0
    play._check()
    assert play.picture is None and play.done_secs is not None and play.fx.pending


# ── 做完一題之後，接回另一個大小做到一半的題目 ───────────────────────

def _solve(w):
    for i, on in enumerate(w.game.solution):
        if on and w.game.marks[i] != 1:
            w.mark(i, 1)
    w.shown = 99
    w.render()


@pytest.mark.parametrize("other", ["r15", "r10"])
def test_a_half_done_puzzle_comes_back_clean_after_a_solved_one(tk_root, tmp_path, other):
    w = NonogramWindow(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "p.json"), rng=random.Random(2))
    w.keep_progress(str(tmp_path / "saves.json"))
    try:
        w.start(other)
        w.mark(0, 2)
        half = list(w.game.solution)
        w.start("d10")
        _solve(w)
        assert w.done_secs is not None and w.picture is not None
        w.book.show()
        w.switch_to(f"nonogram:{other}")
        assert w.mode == other and list(w.game.solution) == half and w.game.marks[0] == 2
        assert w.picture is None and not w.book.open and w.done_secs is None
        x, y, cell, _cw, _ch = w._geom()
        w.click_at(x + cell * 1.5, y + cell * .5)                       # 格子點得到
        assert w.game.marks[1] == 1
    finally:
        w.close()


def test_a_hint_does_nothing_behind_the_open_book(tk_root, tmp_path):
    w = NonogramWindow(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "p.json"), rng=random.Random(2))
    try:
        w.book.show()
        w.hint()
        assert not w.game.hinted and not any(w.game.marks)
        w.book._back()
        w.hint()
        assert w.game.hinted
    finally:
        w.close()
