"""2027-01-02 程式碼審查：更新、看門狗、排班、麻將。資料全部是編的。"""
from __future__ import annotations

import inspect
import os
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import updater, watchdog_core
from cmuh_common.roster import course_balance, manual_check
from cmuh_common.roster.model import Member, SolveContext, week_key
from cmuh_common.roster.rules import run_prechecks
from cmuh_common.roster.solve_rvs import apply_boundary_from_prev
from cmuh_common.tablegames.mahjong import DEAD_WALL, Game
from main_window import settings_tab


# ── 更新 ─────────────────────────────────────────────────────────────
def test_an_update_without_files_to_replace_leaves_no_journal(tmp_path, monkeypatch):
    wrote = []
    monkeypatch.setattr(updater, "get_app_dir", lambda: str(tmp_path))
    monkeypatch.setattr(updater, "_write_commit_journal", lambda *a: wrote.append(a) or True)
    monkeypatch.setattr(updater, "_clear_commit_journal", lambda *_a: wrote.append("clear") or False)
    result = updater.UpdateResult()
    args = {name: [] for name in list(inspect.signature(updater._commit_pending_writes).parameters)[:1]}
    updater._commit_pending_writes(*args.values(), result)
    assert not wrote and not result.errors


def test_the_standing_watchdog_marks_its_own_version():
    import watchdog_runner
    source = inspect.getsource(watchdog_runner.main)
    assert source.index("updater._hold_running_version()") < source.index("while True:")


@pytest.mark.parametrize("every", [121, 150])
def test_a_program_that_keeps_crashing_is_paused(monkeypatch, tmp_path, every):
    """每次重開之間至少隔 90 秒，一輪檢查又略多於 60 秒：實際約兩分鐘一次。"""
    now = [1_800_000_000.0]
    monkeypatch.setattr(watchdog_core.time, "time", lambda: now[0])
    monkeypatch.setattr(watchdog_core, "RESTART_HISTORY_PATH", tmp_path / "history.json")
    monkeypatch.setattr(watchdog_core, "_RESTART_HISTORY", {})
    monkeypatch.setattr(watchdog_core, "_SUSPENDED_UNTIL", {})
    starts = 0
    while starts < 30 and watchdog_core._authorize_restart("x") == watchdog_core.RESTART_AUTH_OK:
        starts += 1
        now[0] += every
        for lock in tmp_path.glob("*.lock"):
            os.utime(lock, (0, 0))
    assert starts <= 8


def test_the_watchdog_switch_does_not_write_back_defaults(monkeypatch):
    wrote, told = [], []
    monkeypatch.setattr(watchdog_core, "load_config", lambda: {"master_enabled": False})
    monkeypatch.setattr(watchdog_core, "config_load_failed", lambda: True)
    monkeypatch.setattr(settings_tab, "_atomic_write_json", lambda *a, **k: wrote.append(a))
    monkeypatch.setattr(settings_tab.messagebox, "showerror", lambda *a, **k: told.append(a))
    owner = next(one for one in vars(settings_tab).values() if isinstance(one, type) and "_on_watchdog_toggle" in vars(one))
    owner._on_watchdog_toggle(SimpleNamespace(watchdog_enabled_var=SimpleNamespace(get=lambda: True), status_text=SimpleNamespace(set=lambda _t: None)))
    assert not wrote and len(told) == 1


# ── 排班：上個月最後一天是週五假日，1 日是週六 ─────────────────────────
FRIDAY, SATURDAY = date(2027, 4, 30), date(2027, 5, 1)
PEOPLE = [Member("a", "甲", "R1"), Member("b", "乙", "R2"), Member("c", "丙", "R3")]


def may(*, before="b", holidays=(FRIDAY,), **more) -> SolveContext:
    weekends = [SATURDAY + timedelta(days=7 * n) for n in range(-2, 5)]
    ctx = SolveContext(scope="vs", year=2027, month=5, members=PEOPLE, holidays=set(holidays), prev_tail={FRIDAY: before} if before else {},
                       week_colors={week_key(d): ("pink" if n % 2 else "green") for n, d in enumerate(weekends)}, **more).prepare()
    apply_boundary_from_prev(ctx)
    return ctx


def reminders(ctx):
    return [one.msg for one in run_prechecks(ctx, "vs") if "上個月底的假日" in one.msg]


@pytest.mark.parametrize("who", ["a", "b", "c"])
def test_the_weekend_stays_with_the_person_of_the_friday_holiday(who):
    """使用者定案 2027-01-02。"""
    ctx = may(before=who)
    assert ctx.boundary_fix == {SATURDAY: who, SATURDAY + timedelta(days=1): who} and not reminders(ctx)
    other = "a" if who != "a" else "b"
    duty = {d: other if d in (SATURDAY, SATURDAY + timedelta(days=1)) else None for d in ctx.days}
    assert any("同一段連休" in one.text for one in manual_check.problems(ctx, duty))


@pytest.mark.parametrize(("more", "why"), [({"leaves": {"b": {SATURDAY + timedelta(days=1)}}}, "請假"), ({"before": "z"}, "不在名單")])
def test_someone_else_and_a_reminder_when_that_person_cannot(more, why):
    ctx = may(**more)
    assert not ctx.boundary_fix
    assert len(reminders(ctx)) == 1 and why in reminders(ctx)[0]


def test_what_was_already_given_to_someone_stays():
    assert not may(locks={SATURDAY: "c"}).boundary_fix
    assert may(locks={SATURDAY: "b"}).boundary_fix


@pytest.mark.parametrize("more", [{"holidays": ()}, {"before": ""}])
def test_nothing_changes_without_such_a_holiday(more):
    assert not may(**more).boundary_fix and not reminders(may(**more))


def test_a_week_of_holidays_belongs_to_the_weekend_before():
    """週一到週五都放假：那一段已經算前一個週末的。"""
    assert not may(holidays=[FRIDAY - timedelta(days=n) for n in range(5)]).boundary_fix


def test_the_solver_keeps_it_too():
    pytest.importorskip("ortools")
    from cmuh_common.roster.solve_rvs import solve_duty
    got = solve_duty(may(before="c"))
    assert got.status == "ok" and got.assignments[SATURDAY] == got.assignments[SATURDAY + timedelta(days=1)] == "c"


def test_half_day_leave_marks_are_the_same_for_everyone():
    from cmuh_common.roster.ui import day_tab
    assert 'for scope in ("clerk", "external", "family"):\n            for c, slots in inp.session_leaves' in inspect.getsource(day_tab)
    assert '"clerk"' in inspect.getsource(course_balance.add_external)


def test_the_biopsy_menu_counts_like_the_table():
    from cmuh_common.roster.ui import duty
    assert inspect.getsource(duty).count("biopsy_in_cycle(") == 2


# ── 麻將 ─────────────────────────────────────────────────────────────
def test_no_kong_when_there_is_no_tile_left_to_draw():
    game = Game()
    game.hands[game.turn] = [0, 0, 0, 0, 5]
    assert game.self_kongs(game.turn) == [0]
    del game.wall[DEAD_WALL:]
    assert game.self_kongs(game.turn) == [] and not game.self_kong(game.turn, 0)
