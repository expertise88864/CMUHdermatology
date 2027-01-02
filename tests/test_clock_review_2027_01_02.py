"""打卡程式 2027-01-02 程式碼審查找到的情況。用假的打卡網頁，不會真的打卡。"""
from __future__ import annotations

import builtins
import os
import time
from datetime import date, datetime, timedelta

import pytest

import autoclock
from clock import duty_group
from clock.duty_plan import IN, OUT, new_duty
from cmuh_common import retention
from test_duty_clock_2026_12_23 import WED, _run, _times, _Web, make  # noqa: F401


@pytest.fixture
def begun(make):  # noqa: F811
    """18:00 打了上班，還沒打下班，程式就重開。"""
    web = _Web(datetime(2026, 12, 23, 17, 0))
    clock, _notes = make(web)
    clock.start(new_duty("A", WED, 3), "pw")
    _run(clock, web, until=datetime(2026, 12, 23, 18, 3))
    again, notes = make(web)
    return clock._file, again, notes


def _locked(monkeypatch, path, times):
    left, real = [times], builtins.open

    def deny(name, *rest, **more):
        if str(name) == str(path) and left[0]:
            left[0] -= 1
            raise PermissionError(13, "in use")
        return real(name, *rest, **more)
    monkeypatch.setattr(builtins, "open", deny)


def test_a_damaged_progress_file_is_told(begun):
    path, again, notes = begun
    path.write_bytes(b"\x00" * 200)
    again.resume()
    assert again.duty is None and [title for title, _lines in notes] == ["值班打卡已停止"]


def test_a_progress_file_locked_for_a_moment_is_read_again(begun, monkeypatch):
    path, again, notes = begun
    _locked(monkeypatch, path, 3)
    again.resume()
    assert again.duty is not None and again.duty.last_in is not None and not notes


def test_a_progress_file_that_stays_locked_is_told_and_kept(begun, monkeypatch):
    path, again, notes = begun
    _locked(monkeypatch, path, 99)
    again.resume()
    assert again.duty is None and [title for title, _lines in notes] == ["值班打卡沒有接著做"]
    assert path.exists()


def test_no_progress_file_says_nothing(make):  # noqa: F811
    clock, notes = make(_Web(datetime(2026, 12, 23, 17, 0)))
    clock.resume()
    assert clock.duty is None and not notes


@pytest.mark.parametrize(("rows", "expected"), [
    ([("07:30", OUT)], ["18:00 上班", "07:30 下班"]),                                         # 自己打了：不再打一次
    ([("07:40", IN), ("08:30", OUT)], ["18:00 上班", "07:40 上班", "08:30 下班"]),             # 別的班的下班：也不能再打
])
def test_clocking_out_by_hand_after_the_duty_ended(make, rows, expected):  # noqa: F811
    web = _Web(datetime(2026, 12, 26, 17, 0))
    clock, notes = make(web)
    clock.start(new_duty("A", datetime(2026, 12, 26, 18, 0), 1), "pw")
    _run(clock, web, until=datetime(2026, 12, 26, 18, 3))
    for at, kind in rows:
        web.pc = datetime.fromisoformat(f"2026-12-27 {at}")
        web.rows.append((web.pc, kind))
    web.pc = datetime(2026, 12, 27, 9, 0)
    _run(clock, web)
    assert _times(web) == expected
    assert bool(notes) == (len(rows) > 1)                           # 別的班的：要請使用者自己補登


def test_a_punch_that_slept_into_the_next_day_is_dropped(monkeypatch):
    start, end = autoclock.VALIDATION_WINDOWS["am_in"]
    at = [datetime.combine(date(2026, 12, 25), start) + timedelta(minutes=3)]
    monkeypatch.setattr(autoclock, "_clock_now", lambda: at[0])
    monkeypatch.setattr(autoclock, "_clock_today", lambda: at[0].date())
    monkeypatch.setattr(autoclock.time_module, "sleep", lambda _s: None)
    monkeypatch.setattr(autoclock, "_mark_clock_click_pending", lambda *_a: True)
    pressed, logins = [], []

    class Portal:
        def login(self, *_a):
            logins.append(at[0])
            if len(logins) == 1:
                at[0] = datetime.combine(date(2026, 12, 26), start) + timedelta(minutes=5)
                raise autoclock.WebDriverException("timeout")

        def read_swipes(self, *_a):
            return at[0].date(), [], None, True

        def select_action(self, *_a): ...
        def handle_health(self, *_a): ...
        def execute_button(self, *_a): return object()
        def submit(self, *_a): pressed.append(at[0])
        def accept_alert(self, *_a): return ""
        def verify(self, *_a): return True
    autoclock._perform_clock_action_locked(object(), object(), {"username": "u", "password": "x"}, True, start, end,
                                           task_label="fri_am_in", portal=Portal())
    assert len(logins) == 2 and not pressed


def test_an_unfinished_duty_counts_as_something_to_do(tmp_path):
    def group():
        return duty_group.DutyClocks(tmp_path, lambda: None, lambda *_a: None, lambda *_a: [], lambda: None)
    assert not group().unfinished()
    (tmp_path / "duty_clock.json").write_text("{}", encoding="utf-8")
    assert not group().unfinished()
    (tmp_path / "duty_clock-2.json").write_text('{"duty": {}}', encoding="utf-8")
    assert group().unfinished()


def test_old_lock_files_are_swept(tmp_path):
    folder = tmp_path / "claims"
    folder.mkdir()
    old, new = folder / "a.json.lock", folder / "b.json.lock"
    for one in (old, new):
        one.write_bytes(b"")
    os.utime(old, (time.time() - 3 * 86400,) * 2)
    retention.sweep([retention.claim_lock_rule(str(tmp_path))])
    assert not old.exists() and new.exists()
