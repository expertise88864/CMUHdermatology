"""踩地雷：輸了之後說得出哪裡看得出來、提示附上理由、可能要猜時先講、一大片散開（使用者 2026-12-27）。"""
from __future__ import annotations

import random
import time
from types import SimpleNamespace

import pytest

from cmuh_common import game_fx
from cmuh_common.minesweeper import engine, solver
from cmuh_common.minesweeper.ui import MinesweeperWindow


def every_layout(b, opened, numbers):
    """小盤面：滿足這幾個數字的每一種排法。"""
    from itertools import product
    hidden = [i for i in range(b.n) if not opened[i]]
    for put in product(range(b.cap + 1), repeat=len(hidden)):
        mines = dict(zip(hidden, put, strict=True))
        if all(sum(mines.get(j, 0) for j in b.nb[k]) == b.number(k) for k in numbers):
            yield mines


def test_a_proof_is_right_and_every_number_in_it_is_needed():
    rng, seen = random.Random(4), {True: 0, False: 0}
    for _ in range(300):
        b = engine.Board(rng.choice([m.id for m in engine.MODES]), 4, 4, rng.randint(3, 5))
        first = rng.randrange(b.n)
        b.set_layout(b.random_layout(first, rng))
        b.reveal(first)
        for i in rng.sample(range(b.n), 3):
            if not b.opened[i] and not b.mine[i] and not b.over:
                b.reveal(i)
        hidden = [i for i in range(b.n) if not b.opened[i]]
        if b.over or len(hidden) > (6 if b.cap == 2 else 10):
            continue
        shown = [i for i in range(b.n) if b.opened[i]]
        everything = list(every_layout(b, b.opened, shown))
        for cell in hidden:
            for mine in (False, True):
                true = all(bool(m[cell]) is mine for m in everything)
                numbers = solver.proof(b, list(b.opened), cell, mine)
                assert (numbers is not None) is true, (b.mode.id, cell, mine)
                seen[true] += 1
                if numbers:
                    assert all(bool(m[cell]) is mine for m in every_layout(b, b.opened, numbers))
                    for k in numbers:
                        fewer = [n for n in numbers if n != k]
                        assert any(bool(m[cell]) is not mine for m in every_layout(b, b.opened, fewer))
    assert seen[True] > 40 and seen[False] > 100


def board_of(rows):
    """`*` 是地雷。"""
    b = engine.Board("classic", len(rows[0]), len(rows), 0)
    b.set_layout([int(c == "*") for c in "".join(rows)])
    return b


def test_after_a_loss_it_says_what_could_be_seen():
    b = board_of(["*....", ".....", ".....", ".....", "....."])
    opened = [i not in (0,) for i in range(25)]
    b.exploded = 0
    assert solver.look_back(b, opened) == ("mine", 0, solver.proof(b, opened, 0, mine=True))
    b = board_of(["....*", ".....", ".....", ".....", "*...."])
    b.reveal(12)
    opened = list(b.opened)
    opened[24] = opened[0] = False
    b.exploded = 4
    kind, cell, _numbers = solver.look_back(b, opened)
    assert kind == "mine" and cell == 4
    b = board_of(["*.", ".."])                                      # 只開了一個數字：三格選一格
    b.exploded = 0
    assert solver.look_back(b, [False, False, False, True]) == ("guess", None, [])


def test_the_hardest_double_board_can_be_made_without_guessing():
    """以前整盤重排，5 秒內幾乎排不出來；時間給多一點，慢的電腦也不會誤判。"""
    _id, _name, w, h, mines = engine.DIFF_BY_ID["expert"]
    b = engine.Board("double", w, h, mines, seed=1)
    layout, sure = solver.no_guess_layout(b, 200, budget_s=60, rng=random.Random(1))
    assert sure and sum(layout) == mines and max(layout) <= 2 and not any(layout[i] for i in b.safe_zone(200))
    probe = engine.Board("double", w, h, mines)
    probe.set_layout(layout)
    assert solver.solvable(probe, 200)[0]


@pytest.fixture
def window(tk_root, tmp_path):
    w = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "minesweeper_stats.json"))
    yield w
    w.close()


def put(w, rows):
    w.board = board_of(rows)
    w._build_canvas()


def click(w, i, button="left"):
    x, y = w._center(i)
    at = SimpleNamespace(x=x, y=y)
    if button == "left":
        w._press(at)
        w._release(at)
    else:
        w._right(at)


def until(w, test, most=20.0):
    end = time.monotonic() + most
    while not test() and time.monotonic() < end:
        w.win.update()
        time.sleep(.005)
    assert test()


ROWS = ["...*.", ".....", ".....", ".....", "....."]                      # 點中間之後只剩地雷和右上角沒開


def test_looking_back_shows_the_board_before_the_step(window):
    w = window
    put(w, ROWS)
    click(w, 12)
    click(w, 3)
    assert w.board.over and not w.board.won
    until(w, lambda: w._fx().state == "full")
    w._fx()._look_back()
    until(w, lambda: w._marks[0] is not None)
    assert w._marks[0] == 3 and len(w._marks[1]) == 1 and w._before is not None and not w._before[3]
    assert "算得出來是地雷" in w.msg.cget("text") and w.cv.find_withtag("mark")
    w.set_theme("mite")                                                 # 換外觀：圈還在
    assert w.cv.find_withtag("mark")
    w._fx().dismiss()
    click(w, 12)
    assert w._before is None and not w.cv.find_withtag("mark") and w.board.over
    w.new_game()
    assert w._review is None and not w.board.over


def test_a_wrong_flag_is_what_it_says_when_a_number_was_opened_up(window):
    w = window
    put(w, ROWS)
    click(w, 12)
    b, number = w.board, 8
    click(w, 4, "right")                                                # 地雷在 3，旗插在 4
    click(w, number)
    assert b.over and not b.won
    w.look_back()
    until(w, lambda: w._marks[1])
    assert w._marks == (None, [number]) and "旗插錯了" in w.msg.cget("text") and w._before is None


def test_the_hint_shows_why_and_goes_away_with_the_next_step(window):
    w = window
    put(w, ["*....", "....*", ".....", ".....", "*...*"])
    click(w, 12)
    w.hint()
    cell, numbers = w._marks
    assert not w.board.mine[cell] and numbers and "看藍框的數字" in w.msg.cget("text") and w.hinted
    click(w, cell)
    assert not w.cv.find_withtag("mark")


def test_it_says_so_when_a_board_may_need_a_guess(window):
    w = window

    def words():
        return " ".join(w.panel.cv.itemcget(i, "text") for i in w.panel.cv.find_all() if w.panel.cv.type(i) == "text")
    w.set_no_guess(True)
    assert "可能要猜" not in words()
    w.set_no_guess(False)
    assert "可能要猜" in words()


def test_a_large_area_spreads_but_the_next_step_does_not_wait(window, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    w = window
    put(w, ["." * 12] * 11 + ["." * 10 + "*."])
    drawn = []
    draw = w._draw_cell
    monkeypatch.setattr(w, "_draw_cell", lambda i: (drawn.append(i), draw(i)))
    click(w, 0)
    assert len(drawn) < 30 and sum(w.board.opened) > 130 and w._wave
    click(w, 142, "right")                                              # 還在散開就插旗：不用等
    assert w.board.flags[142]
    until(w, lambda: not w._wave)
    assert set(drawn) >= {i for i in range(144) if w.board.opened[i]}


def test_pointing_at_a_number_lights_the_cells_it_counts(window):
    w = window
    w.set_no_guess(False)
    w.set_mode("knight")
    b = w.board
    layout = [0] * b.n
    layout[b.nb[0][0]] = 1
    b.set_layout(layout)
    b.opened[0] = True
    w._redraw()
    w._point(0)
    assert w._lit == b.nb[0]
    w._point(None)
    assert w._lit == []
