# -*- coding: utf-8 -*-
"""打卡程式的首頁、儲存列，和忘了關的設定視窗。"""
from __future__ import annotations

import time
from datetime import datetime

import pytest

import autoclock
from cmuh_common import clock_glance as glance

ENDS = {name: end for name, (_start, end) in autoclock.VALIDATION_WINDOWS.items()}
WEEK = {f"{day}_{slot}": True for day in ("mon", "tue", "wed", "thu", "fri") for slot in ("am_in", "pm_out")}
MONDAY = datetime(2026, 12, 28, 9, 0)


def _today(now=MONDAY, accounts=({"username": "A1", "schedule": WEEK},), **state):
    return glance.today(accounts, {"date": now.date().isoformat(), **state} if state else None, now, ENDS)


def _cells(shown) -> list[str]:
    return [one.text if one else "" for one in shown.rows[0].cells]


def test_a_confirmed_punch_shows_when_it_was_pressed():
    shown = _today(clock_done=[["mon_am_in", "A1"]], clicks=[["mon_am_in", "A1", "2026-12-28T07:33:10", 1]])
    assert _cells(shown) == ["已打 07:33", "", "", "17:01 起", ""]
    assert (shown.head.tone, shown.head.text) == ("good", "目前都正常") and "今天 17:01 傍晚下班" in shown.head.note
    assert _cells(_today(clock_done=[["mon_am_in", "A1"]]))[0] == "已打"                 # 自己先打好的，不知道幾點


@pytest.mark.parametrize("state, tone, cell", [
    ({}, "bad", "沒有確認到"), ({"clock_done": [["mon_am_in", "B2"]]}, "bad", "沒有確認到"), ({"click_pending": [["mon_am_in", "A1"]]}, "wait", "還沒看到紀錄"),
    ({"auth_failed": [["mon_am_in", "A1"]]}, "bad", "登入不了"), ({"clock_done": None, "clicks": "壞掉"}, "bad", "沒有確認到"), ({"clock_done": [["mon_am_in"], 3]}, "bad", "沒有確認到")])
def test_what_is_not_confirmed_is_never_called_done(state, tone, cell):
    shown = _today(**state)
    assert shown.head.tone == tone and _cells(shown)[0] == cell


def test_yesterdays_record_does_not_count():
    old = {"date": "2026-12-27", "clock_done": [["mon_am_in", "A1"]]}
    assert _cells(glance.today([{"username": "A1", "schedule": WEEK}], old, MONDAY, ENDS))[0] == "沒有確認到"


@pytest.mark.parametrize("now, state, text, note", [
    (datetime(2026, 12, 27, 9, 0), {}, "今天沒有排打卡", "明天 07:31 上午上班"), (datetime(2026, 12, 26, 9, 0), {}, "今天沒有排打卡", "週一 07:31 上午上班"),
    (datetime(2026, 12, 28, 7, 0), {}, "目前都正常", "今天 07:31 上午上班"),
    (datetime(2026, 12, 28, 18, 0), {"clock_done": [["mon_am_in", "A1"], ["mon_pm_out", "A1"]]}, "今天都打完了", "明天 07:31 上午上班")])
def test_the_next_punch(now, state, text, note):
    head = _today(now, **state).head
    assert head.text == text and note in head.note


def test_no_account_and_no_time():
    assert _today(accounts=()).head.text == "還沒有設定帳號"
    assert _today(accounts=[{"username": "A1", "schedule": {}}]).head.text == "沒有要打的卡"


def _open():
    """這個視窗自己就是 Tk 的主視窗。偶爾會一時讀不到 Tk 的檔案，所以多試幾次。"""
    for attempt in range(5):
        try:
            return autoclock.ClockApp([{"username": "A1", "password": "x", "schedule": {}}])
        except autoclock.tk.TclError:
            if attempt == 4:
                raise
            time.sleep(0.3)
    raise AssertionError("到不了這裡")


@pytest.fixture
def clock(monkeypatch, tk_root, tmp_path):
    monkeypatch.setattr(autoclock, "CLOCK_STATE_FILE", tmp_path / "clock_state.json")
    monkeypatch.setattr(autoclock, "save_config", lambda: True)
    monkeypatch.setattr(autoclock, "accounts_data", [])
    said = []
    monkeypatch.setattr(autoclock, "notify_clock_failure", lambda title, _lines, _paths=None: said.append(title))
    window = _open()
    window.said, window.closed = said, []
    monkeypatch.setattr(window, "on_closing", lambda: window.closed.append(True))
    yield window
    window.destroy()


def _idle(window, seconds: float, at: datetime) -> None:
    window.forgotten.check(at, seconds)


def test_a_forgotten_window_closes_so_that_punching_goes_on(clock):
    _idle(clock, 290, MONDAY)
    assert not clock.closed
    _idle(clock, 310, MONDAY)
    assert clock.closed


def test_touching_the_window_starts_the_time_again(clock):
    clock.forgotten.touched -= 1000
    clock.forgotten._touch()
    clock.forgotten._again()
    assert not clock.closed
    clock.forgotten.touched -= 1000
    clock.forgotten._again()
    assert clock.closed


def test_it_closes_sooner_when_a_punch_is_due(clock):
    due = datetime(2026, 12, 28, 7, 40)
    _idle(clock, 70, due)
    assert not clock.closed                                 # 這個時段沒有勾
    clock.accounts[0]["schedule"]["mon_am_in"] = True
    _idle(clock, 70, due)
    assert clock.closed


def test_unsaved_changes_are_kept_and_told_once(clock):
    clock.schedule_vars["tue_am_in"].set(True)
    for _ in range(3):
        _idle(clock, 900, MONDAY)
    assert not clock.closed and clock.said == ["設定視窗開著時不會打卡"]


def test_the_window_opens_at_home_and_saves_only_what_was_changed(clock):
    clock.update()
    assert clock.pages.current.get() == "首頁" and not clock.saving.changed and not clock.saving.winfo_manager()
    clock.schedule_vars["tue_am_in"].set(True)
    clock.update()
    assert clock.saving.changed and clock.saving.winfo_manager()
    clock._choose(clock._chosen)                            # 捨棄修改
    clock.update()
    assert not clock.saving.changed and not clock.schedule_vars["tue_am_in"].get()
