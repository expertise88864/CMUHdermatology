# -*- coding: utf-8 -*-
"""數獨、數織、推理晚宴(使用者 2026-12-08)回歸測試。"""
import json
import os
import random
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.tablegames import deduction as dd  # noqa: E402
from cmuh_common.tablegames import nonogram as ng  # noqa: E402
from cmuh_common.tablegames import sudoku as sd  # noqa: E402


# ── 數獨 ──────────────────────────────────────────────────────────────

def test_sudoku_generated_puzzles_are_unique_and_daily_is_stable():
    for level, (_name, clues) in sd.LEVELS.items():
        p, sol = sd.generate(level, random.Random(1))
        assert sd.count_solutions(p) == 1
        assert 81 - p.count(0) <= clues + 2 and all(p[i] in (0, sol[i]) for i in range(81))
        for i in range(81):                                     # 答案合法
            assert sol[i] not in {sol[j] for j in sd.PEERS[i]}
    assert sd.daily("2026-12-08") == sd.daily("2026-12-08") != sd.daily("2026-12-09")


def test_sudoku_game_rules():
    p, sol = sd.generate("easy", random.Random(2))
    g = sd.Game(p, sol)
    fixed = next(i for i in range(81) if p[i])
    empty = next(i for i in range(81) if not p[i])
    assert not g.put(fixed, 1)
    wrong = sol[empty] % 9 + 1
    assert g.put(empty, wrong) and g.wrong(empty) and g.mistakes == 1
    assert g.put(empty, 0) and g.toggle_note(empty, 3) and 3 in g.notes[empty]
    for i in range(81):
        if not p[i]:
            g.put(i, sol[i])
    assert g.solved and not g.hinted
    g2 = sd.Game(p, sol)
    assert g2.hint() is not None and g2.hinted


# ── 數織 ──────────────────────────────────────────────────────────────

def test_nonogram_clues_and_line_solvable():
    assert ng.clues([1, 1, 0, 1, 0, 0, 1, 1, 1, 0]) == (2, 1, 3) and ng.clues([0] * 5) == (0,)
    for size in (10, 15):
        rows, cols, sol = ng.generate(size, random.Random(size))
        assert ng.line_solve(rows, cols) == sol                 # 不用猜就解得完 → 唯一解
    assert ng.daily("2026-12-08") == ng.daily("2026-12-08")


def test_nonogram_game():
    rows, cols, sol = ng.generate(10, random.Random(3))
    g = ng.Game(rows, cols, sol)
    bad = sol.index(0)
    assert g.set(bad, 1) and g.mistakes == 1
    assert g.hint() == bad and g.marks[bad] == 2                # 提示先改錯
    for i, s in enumerate(sol):
        g.set(i, 1 if s else 2)
    assert g.solved and g.line_done(row=0) and g.line_done(col=9)


# ── 推理晚宴 ──────────────────────────────────────────────────────────

def test_deduction_deal_and_disprove():
    g = dd.Game(random.Random(4))
    assert sum(len(h) for h in g.hands) == len(dd.ALL_CARDS) - 3
    assert not any(c in h for h in g.hands for c in g.answer)
    g.turn = 0
    shower, card = g.suggest(0, g.answer)                       # 問答案:沒有人能給
    assert shower is None and card is None
    other = next(c for c in dd.SUSPECTS if c in g.hands[2])
    g.turn = 0
    shower, card = g.suggest(0, (other, g.answer[1], g.answer[2]))
    if shower == 2:
        assert card == other and g.know[0].has[other][2] is True and (2, other) in g.shown_to_me


def test_deduction_ai_knowledge_is_always_true_and_games_end():
    wins = [0] * 4
    for s in range(60):
        g = dd.Game(random.Random(s))
        n = 0
        while not g.over:
            g.ai_move(g.turn)
            n += 1
            assert n < 400
        assert g.winner is not None
        wins[g.winner] += 1
        for kn in g.know:
            for c, row in kn.has.items():
                for q, v in enumerate(row):
                    assert v is not True or c in g.hands[q]
                    assert v is not False or c not in g.hands[q]
    assert all(w > 0 for w in wins)


def test_deduction_wrong_accusation_knocks_you_out():
    g = dd.Game(random.Random(5))
    wrong = (dd.SUSPECTS[0] if g.answer[0] != dd.SUSPECTS[0] else dd.SUSPECTS[1], g.answer[1], g.answer[2])
    assert not g.accuse(0, wrong) and g.out[0] and g.result() == "loss"
    assert not g.accuse(0, g.answer)                            # 出局後不能再指認


# ── 視窗 ──────────────────────────────────────────────────────────────

def test_sudoku_window_daily_record_and_best(tk_root, tmp_path):
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    rec, store = tmp_path / "r.json", tmp_path / "puzzles.json"
    w = SudokuWindow(tk_root, records_path=str(rec), store_path=str(store), today=lambda: date(2026, 12, 8))
    try:
        g = w.game
        assert w.mode == "daily" and g.puzzle == sd.daily("2026-12-08")[0]
        for i in range(81):
            if not g.puzzle[i]:
                w.select(i)
                w.put(g.solution[i])
        assert w.done_secs is not None
        assert json.loads(rec.read_text(encoding="utf-8"))["sudoku"]["win"] == 1
        data = json.loads(store.read_text(encoding="utf-8"))
        assert "2026-12-08" in data["sudoku"]["daily"] and data["sudoku"]["best"]["daily"] > 0
    finally:
        w.close()


def test_nonogram_window_left_and_right_click(tk_root, tmp_path):
    from cmuh_common.tablegames.nonogram_ui import NonogramWindow
    rec = tmp_path / "r.json"
    w = NonogramWindow(tk_root, records_path=str(rec), store_path=str(tmp_path / "p.json"),
                       today=lambda: date(2026, 12, 8))
    try:
        w.cancel()
        gx, gy, cell, _cw, _ch = w._geom()
        w.click_at(gx + cell / 2, gy + cell / 2)               # 左鍵:塗黑第一格
        assert w.game.marks[0] == 1

        class _E:
            pass
        e = _E()
        e.x, e.y = w.ox + (gx + cell * 1.5) * w.s, w.oy + (gy + cell / 2) * w.s
        w._right(e)                                            # 右鍵:打叉第二格
        assert w.game.marks[1] == 2
        g = w.game
        for i, s in enumerate(g.solution):
            g.marks[i] = 1 if s else 2
        w._check()
        assert json.loads(rec.read_text(encoding="utf-8"))["nonogram"]["win"] == 1
    finally:
        w.close()


def test_deduction_window_turn_flow(tk_root, tmp_path, monkeypatch):
    from tkinter import messagebox

    from cmuh_common.tablegames.deduction_ui import DeductionWindow
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    rec = tmp_path / "r.json"
    w = DeductionWindow(tk_root, records_path=str(rec), rng=random.Random(6))
    try:
        w.cancel()
        g = w.game
        g.turn = 0
        w.suggest()
        assert w.asked and g.log
        w.suggest()                                            # 再按一次:換下一家
        assert g.turn != 0 and not w.asked
        g.turn = 0
        w.pick = list(g.answer)
        w.accuse()
        assert g.over and g.winner == 0
        assert json.loads(rec.read_text(encoding="utf-8"))["deduction"]["win"] == 1
    finally:
        w.close()


# ── 外審第 1 輪 ───────────────────────────────────────────────────────

def test_two_puzzle_windows_do_not_overwrite_each_other(tmp_path):
    from cmuh_common.tablegames.puzzle_store import PuzzleStore
    p = str(tmp_path / "puzzles.json")
    a, b = PuzzleStore(p), PuzzleStore(p)                      # 兩個視窗同時開著
    a.finish("sudoku", "daily", 300, day="2026-12-08")
    b.finish("nonogram", "d10", 120, day="d10|2026-12-08")
    data = json.loads(open(p, encoding="utf-8").read())
    assert data["sudoku"]["daily"]["2026-12-08"] == 300 and data["nonogram"]["best"]["d10"] == 120


def test_daily_pruning_keeps_today_for_each_mode(tmp_path):
    from cmuh_common.tablegames import puzzle_store
    s = puzzle_store.PuzzleStore(str(tmp_path / "p.json"))
    for k in range(puzzle_store.KEEP_DAYS):
        s.finish("nonogram", "d15", 100, day=f"d15|2026-10-{k % 30 + 1:02d}" if k < 30 else f"d15|2026-11-{k - 29:02d}")
    s.finish("nonogram", "d10", 90, day="d10|2026-12-08")      # 今天的 10×10
    assert s.daily_time("nonogram", "d10|2026-12-08") == 90
    s.finish("nonogram", "d15", 100, day="d15|2026-12-08")
    days = [k for k in s.data["nonogram"]["daily"] if k.startswith("d15|")]
    assert len(days) == puzzle_store.KEEP_DAYS and "d15|2026-12-08" in days and "d15|2026-10-01" not in days


def test_failed_refresh_does_not_overwrite_other_window(tmp_path, monkeypatch):
    """外審第 2 輪:存檔前重讀失敗時不寫,不能用舊快照蓋掉另一個視窗剛存的結果。"""
    from cmuh_common.tablegames.puzzle_store import PuzzleStore
    p = str(tmp_path / "puzzles.json")
    a, b = PuzzleStore(p), PuzzleStore(p)
    a.finish("sudoku", "daily", 300, day="2026-12-08")
    monkeypatch.setattr(b, "_load", lambda: ({}, False))
    assert b.finish("nonogram", "d10", 120, day="d10|2026-12-08") is False
    monkeypatch.undo()
    assert b.finish("nonogram", "d15", 50, day="d15|2026-12-08")   # 之後正常完成:合併,不會蓋掉
    data = json.loads(open(p, encoding="utf-8").read())
    assert data["sudoku"]["daily"]["2026-12-08"] == 300 and data["nonogram"]["best"]["d15"] == 50
