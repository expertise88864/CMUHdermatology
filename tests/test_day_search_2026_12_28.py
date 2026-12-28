"""日排班先給一份、再找更好的（使用者 2026-12-28「速度」）。"""
import random

import pytest

pytest.importorskip("ortools")
from ortools.sat.python import cp_model

from cmuh_common.roster import course_balance, day_search, solve_day
from cmuh_common.roster.day_search import BETTER, PROVEN, QUICK, STYLES, Search, run_phases


def _puzzle(seed=1):
    """把 14 件大小不同的工作分給 3 個人：先讓最忙的人少做，再讓第一個人少做。"""
    draw = random.Random(seed)
    model, sizes = cp_model.CpModel(), [draw.randint(3, 40) for _ in range(14)]
    choices = {(job, who): model.new_bool_var(f"{job}/{who}") for job in range(14) for who in range(3)}
    for job in range(14):
        model.add_exactly_one(choices[job, who] for who in range(3))
    most = model.new_int_var(0, sum(sizes), "most")
    for who in range(3):
        model.add(most >= sum(size * choices[job, who] for job, size in enumerate(sizes)))
    return model, ([most], [choices[job, 0] for job in range(14)], [choices[0, 2]]), choices


@pytest.mark.parametrize("style", STYLES)
def test_every_way_gives_the_same_roster_every_time(style):
    results = []
    for _ in range(2):
        model, phases, choices = _puzzle()
        search = Search(style, want_scores=True)
        saved, complete = run_phases(model, phases, choices, search, use_hints=False)
        assert complete and len(search.scores) == 3
        assert all(sum(saved[job, who] for who in range(3)) == 1 for job in range(14))
        results.append((saved, search.scores))
    assert results[0] == results[1]


def test_all_ways_agree_when_every_step_is_proven():
    scores = set()
    for style in STYLES:
        model, phases, choices = _puzzle(3)
        search = Search(style, want_scores=True)
        run_phases(model, phases, choices, search, use_hints=False)
        if search.proven:
            scores.add(search.scores)
    assert len(scores) == 1


def test_an_impossible_month_has_no_roster():
    model, phases, choices = _puzzle()
    model.add(sum(choices.values()) == 0)
    search = Search(QUICK, want_scores=True)
    assert run_phases(model, phases, choices, search, use_hints=False) == (None, False)
    assert not search.proven and not search.scores and search.ran


def test_a_way_that_runs_out_of_time_keeps_what_the_earlier_steps_found(monkeypatch):
    """第二關時間內一份都沒找到：第一關那一份有分數，可以和別種找法比。"""
    model, phases, choices = _puzzle()
    real, asked = cp_model.CpSolver.solve, []

    def solve(self, given, *more):
        if given is model:
            asked.append(1)
            if len(asked) > 2:                               # 第一關試兩次
                return cp_model.UNKNOWN
        return real(self, given, *more)
    monkeypatch.setattr(cp_model.CpSolver, "solve", solve)
    monkeypatch.setattr(day_search, "_tries", lambda style, last: [(1, 0.01, 1), (1, 0.5, 1)])
    search = Search(QUICK, want_scores=True)
    saved, complete = run_phases(model, phases, choices, search, use_hints=False)
    assert saved and len(search.scores) == 3 and not complete and not search.proven


@pytest.fixture
def ways(monkeypatch):
    """每一種找法的結果由測試決定：（班表, 分數, 是否證明最好）或例外。"""
    plan, used = {}, []
    monkeypatch.setattr(solve_day, "_month_solve_attendance", lambda inp, control=None: ({}, [], []))

    def finish(inp, *attendance, control=None, search=None):
        used.append(search.style)
        made = plan[search.style]
        if isinstance(made, Exception):
            raise made
        roster, search.scores, search.proven = made
        search.ran = roster != "沒有學員"
        return roster, [], []
    monkeypatch.setattr(course_balance, "finish_courses", finish)
    plan["used"] = used
    return plan


def _solve():
    given = []
    best = solve_day.month_solve_day(object(), found=lambda made: given.append(made[0]))
    return best[0], given


def test_only_a_better_roster_replaces_the_first_one(ways):
    ways.update({QUICK: ("甲", (1, 5), False), BETTER: ("乙", (1, 5), False), PROVEN: ("丙", (1, 4), False)})
    assert _solve() == ("丙", ["甲", "丙"])
    ways[PROVEN] = ("丙", (2, 0), True)                      # 前面的關卡比較重要
    assert _solve() == ("甲", ["甲"])


def test_nothing_more_is_tried_when_the_first_one_is_already_the_best(ways):
    ways[QUICK] = ("甲", (1, 5), True)
    assert _solve() == ("甲", ["甲"]) and ways["used"] == [QUICK]


def test_a_quick_try_without_a_score_does_not_stop_the_others(ways):
    ways.update({QUICK: ("基本", (), False), BETTER: ("乙", (1, 5), False), PROVEN: ("丙", (1, 4), False)})
    assert _solve() == ("丙", ["基本", "乙", "丙"])
    ways.update({BETTER: ("乙", (), False), PROVEN: ("丙", (), False)})
    assert _solve()[0] == "丙"                                 # 都沒有分數：用原本的找法
    ways[QUICK] = ("沒有學員", (), False)
    ways["used"].clear()
    assert _solve()[0] == "沒有學員" and ways["used"] == [QUICK]


def test_a_way_that_breaks_a_rule_is_skipped(ways):
    broken = ValueError("無法產生符合 PGY 每週跟診上限的班表")
    ways.update({QUICK: broken, BETTER: ("乙", (1, 5), False), PROVEN: broken})
    assert _solve() == ("乙", ["乙"])
    ways[BETTER] = broken
    with pytest.raises(ValueError, match="每週跟診上限"):
        _solve()
