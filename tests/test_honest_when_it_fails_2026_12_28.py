# -*- coding: utf-8 -*-
"""連不上、還沒做完、設定壞了的時候：照實說，也不弄丟使用者正在做的事。"""
from __future__ import annotations

import gc
import threading
import time
import tkinter as tk
import weakref
from datetime import date, datetime, timedelta
from queue import Queue
from types import SimpleNamespace

import pytest
import requests

import autoclock
import main
from clock.bad_config import PATIENCE, ConfigWatch
from cmuh_common import clock_glance, ui_theme as theme
from cmuh_common.ui_messages import UiClinicDataMessage
from cmuh_common.roster.export_common import title_text
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import duty as duty_ui
from dxcodes.book import Book
from dxcodes.finer import Finer
from dxcodes.search import Search
from main_window import clinic_tab, diagnosis_fill as fill
from main_window.diagnosis_finer import Link
from main_window.page_dialog import PageDialog
from main_window.unfinished import unfinished

# ══ 門診燈號 ═══════════════════════════════════════════════════════════════
PAGE = "<html><body><table><tr><td>1</td></tr></table></body></html>"


@pytest.fixture
def lights(monkeypatch):
    """`lights.down = True` 之後醫院就連不上；每間診間的頁面各自存著。"""
    kept: dict = {}
    state = SimpleNamespace(down=False, slow=0.0)

    class Reply:
        text, encoding = PAGE, ""

        def raise_for_status(self) -> None: ...

    def get(_url, **_more):
        time.sleep(state.slow)
        if state.down:
            raise requests.exceptions.ConnectionError
        return Reply()

    monkeypatch.setattr(clinic_tab, "_get_thread_local_reg64_session", lambda: SimpleNamespace(get=get))
    monkeypatch.setattr(clinic_tab, "_cache_set", lambda key, value: kept.__setitem__(key, (time.monotonic(), value)))
    monkeypatch.setattr(clinic_tab, "_cache_get", lambda key, ttl, **_more: kept[key][1] if key in kept and time.monotonic() - kept[key][0] < ttl else None)
    monkeypatch.setattr(clinic_tab, "_cache_age", lambda key: time.monotonic() - kept[key][0])
    monkeypatch.setattr(clinic_tab, "_source_backoff_allow", lambda _key: (True, 0.0))
    monkeypatch.setattr(clinic_tab, "_source_backoff_fail", lambda *_a: (1.0, 1))
    monkeypatch.setattr(clinic_tab, "_source_backoff_success", lambda _key: None)
    state.age = lambda seconds: kept.update({key: (at - seconds, page) for key, (at, page) in kept.items()})
    state.app = main.AutomationApp.__new__(main.AutomationApp)
    return state


def test_old_lights_carry_the_time_they_were_read(lights):
    assert "from_cache" not in lights.app.fetch_clinic_light_status("101", "1")
    lights.age(240)
    lights.down = True
    found = lights.app.fetch_clinic_light_status("101", "1")
    assert found["from_cache"] is True
    assert abs((datetime.now() - datetime.fromisoformat(found["saved_at"])) - timedelta(seconds=240)) < timedelta(seconds=5)
    lights.down = False
    assert "from_cache" not in lights.app.fetch_clinic_light_status("101", "1")


def test_one_rooms_old_page_is_never_blamed_on_another(lights):
    """幾間診間同時查：101 拿舊的頂著，102 是剛查到的。"""
    lights.app.fetch_clinic_light_status("101", "1")
    lights.age(240)
    found, start = {}, threading.Barrier(2)

    def html(url):
        start.wait(5)
        if "=101" in url:
            lights.app._use_old_lights(("reg64_html", url))
        start.wait(5)
        return PAGE

    lights.app._reg64_get_html = html
    both = [threading.Thread(target=lambda room=room: found.__setitem__(room, lights.app.fetch_clinic_light_status(room, "1"))) for room in ("101", "102")]
    for one in both:
        one.start()
    for one in both:
        one.join(10)
    assert "from_cache" in found["101"] and "from_cache" not in found["102"]


# ══ 自動重新開啟 ═══════════════════════════════════════════════════════════
@pytest.fixture
def gate(tk_root, monkeypatch):
    app = main.AutomationApp.__new__(main.AutomationApp)
    app.root, app.said, app.restarted = tk_root, [], []
    app._subsystem_running, app._subsystem_lock, app._restart_committing = False, threading.RLock(), False
    app._settings_baseline, app._settings_values = {"a": 1}, lambda: {"a": 1}
    app._show_notice = lambda *a, **_more: app.said.append(a)
    app._restart_app = lambda: app.restarted.append(1)
    monkeypatch.setattr(tk_root, "after", lambda *_a: "id")
    monkeypatch.setattr(main._runner_1280, "last_action_time", time.time() - 3600)
    return app


class _Booking(PageDialog):
    in_use = True

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, theme.Fonts(parent), "預約掛號", "週一 上午")


def test_it_restarts_only_after_the_booking_window_is_done(gate, tk_root):
    window = _Booking(tk_root)
    gate._restart_when_hotkey_idle()
    gate._restart_gate_active = False
    gate._restart_when_hotkey_idle()
    assert not gate.restarted and len(gate.said) == 1 and "預約掛號" in gate.said[0][1]          # 只說一次
    window.destroy()
    gate._restart_when_hotkey_idle(1)
    assert gate.restarted == [1]


def test_unsaved_settings_hold_the_restart_too(gate):
    gate._settings_values = lambda: {"a": 2}
    gate._restart_when_hotkey_idle()
    assert unfinished(gate) == "設定" and not gate.restarted and gate.said
    gate._settings_values = lambda: {"a": 1}
    gate._restart_when_hotkey_idle(1)
    assert gate.restarted == [1]


# ══ 排班：還有日子沒有人 ═══════════════════════════════════════════════════
YM = "2027-03"
DAYS = [date(2027, 3, 1) + timedelta(days=n) for n in range(31)]


@pytest.fixture
def roster(tmp_path) -> RosterService:
    storage = RosterStorage(str(tmp_path / "roster"))
    storage.save_config({"r_members": [{"id": f"R{n}", "name": name, "level": f"R{n}"} for n, name in enumerate(("甲", "乙", "丙"), 1)],
                         "vs_members": [], "points": {"weekday": 1, "weekend": 2, "national_holiday": 1}})
    service = RosterService(storage)
    for n, day in enumerate(DAYS):
        service.set_cell("r", YM, day, f"R{n % 3 + 1}")
    return service


def test_a_month_with_an_empty_day_cannot_be_finalised(roster):
    for day in (8, 9, 10, 20):
        roster.set_cell("r", YM, date(2027, 3, day), None)
    red = [one for one in roster.quick_validate("r", YM) if one.severity == "stop"]
    assert [one.msg.split(" ")[0] for one in red if "還沒有人值班" in one.msg] == ["3/8-10", "3/20"]
    with pytest.raises(Exception, match="3/8-10、3/20"):
        roster.finalize(YM, True)
    assert not roster.storage.load_month(YM).get("finalized")
    for day in (8, 9, 10, 20):
        roster.set_cell("r", YM, date(2027, 3, day), "R1")
    roster.finalize(YM, True)
    assert roster.storage.load_month(YM).get("finalized")


def test_a_printed_draft_says_it_is_not_final(roster):
    assert title_text(roster.build_export(YM)).endswith("（未定案）")
    roster.finalize(YM, True)
    assert "未定案" not in title_text(roster.build_export(YM))


def test_emptying_a_day_says_so_and_can_be_undone(tk_root, roster, monkeypatch):
    monkeypatch.setattr(duty_ui, "guard_write", lambda work, **_more: work())
    view = duty_ui.CalendarDutyTab(tk_root, roster, SimpleNamespace(ym=YM))
    view.pack(fill="both", expand=True)
    tk_root.update()

    def buttons(widget) -> dict:
        found = {str(widget.cget("text")): widget} if widget.winfo_class() in ("TButton", "Label") else {}
        for child in widget.winfo_children():
            found.update(buttons(child))
        return found

    view._set_cell_and_refresh(date(2027, 3, 16), None, "r")
    shown = buttons(view._notice)
    assert any("3/16" in text.replace("\xa0", " ") and "沒有人值班" in text for text in shown)
    shown["復原"].invoke()
    assert roster.storage.load_month(YM)["r_duty"]["2027-03-16"]["person"] == "R1" and view._notice is None
    view.destroy()


# ══ F6 的鍵盤 ══════════════════════════════════════════════════════════════
@pytest.fixture(scope="module")
def book() -> Book:
    return Book()


ROWS = (fill.Option("L30.9", "皮膚炎", "eczema", None, True, "問題 1", "2026/12/20"), fill.Option("L70.0", "尋常性痤瘡", "acne", None, False, "問題 2", "2026/12/20"))


@pytest.fixture
def chooser(tk_root, book):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), ROWS, search=Search(book), finer=Finer(book))
    window._appeared = -9.0
    yield window
    if not window.closed.is_set():
        window.close()


def _press(window: fill.Chooser, keys: str) -> None:
    for letter in keys:
        window._typed(SimpleNamespace(char=letter, widget=window.window, state=0))


def test_a_finer_code_chosen_by_keyboard_stays(chooser, monkeypatch):
    focus: list = []
    monkeypatch.setattr(chooser.window, "focus_set", lambda: focus.append("window"))

    def links(widget):
        return ([widget] if isinstance(widget, Link) else []) + [one for child in widget.winfo_children() for one in links(child)]

    next(one for one in links(chooser.window) if one not in [cell.press for cell in chooser._six.cells]).invoke()
    chooser._entered(object())                              # 還沒選是哪一種：不帶入
    assert chooser.answer is None and not chooser.closed.is_set() and chooser._panel
    chooser._panel[1].choose(1)
    assert focus and chooser._rows[0].code == "L30.0"   # 游標離開了現在寫著「改回」的那段字


def test_enter_right_after_it_appears_is_not_for_this_window(chooser):
    chooser._appeared = time.monotonic()
    chooser._entered(object())
    assert chooser.answer is None and not chooser.closed.is_set()
    chooser._appeared -= 1
    chooser._entered(object())
    assert chooser.answer


def test_an_icd9_number_goes_to_the_search_box(chooser):
    before = [tick.get() for tick in chooser._ticks]
    _press(chooser, "212.")
    assert chooser._search.text.get() == "212." and [tick.get() for tick in chooser._ticks] == before


def test_numbers_alone_still_tick(chooser):
    _press(chooser, "2")
    assert [tick.get() for tick in chooser._ticks] == [True, True]
    _press(chooser, "2")
    assert [tick.get() for tick in chooser._ticks] == [True, False]


def test_a_closed_window_lets_go_of_the_codes(tk_root, book):
    search = Search(book)
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), ROWS, search=search)
    gone = weakref.ref(search)
    window.close()
    tk_root.update()
    del window, search
    gc.collect()
    assert gone() is None


# ══ 掛號人數 ═══════════════════════════════════════════════════════════════
@pytest.mark.parametrize("cached", [None, {date(2026, 12, 28): [{"session": "上午", "count": 5, "room": "A101診", "is_stopped": False}]}])
def test_a_doctor_who_could_not_be_asked_is_asked_again_for_as_long_as_it_takes(monkeypatch, cached):
    """有沒有舊的人數都一樣：要說是本院沒有回答，才會每半小時再查，不會停在第三次（審查 2026-12-28）。"""
    monkeypatch.setattr(main, "_cache_get", lambda *a, **k: None)
    monkeypatch.setattr(main, "_source_backoff_allow", lambda _key: (False, 30.0))
    monkeypatch.setattr(main, "_reg52_stale_fallback", lambda *a: None)
    said: Queue = Queue()
    main.check_appointment_count(said, {"name": "甲乙丙", "doc_no": "D99999", "_cached_appointments": cached})
    last = [m for m in said.queue if isinstance(m, UiClinicDataMessage)][-1]
    assert last.missing == ("main",) and ("error" in last.data) is (cached is None)


# ══ 搜尋的順序 ═════════════════════════════════════════════════════════════
@pytest.mark.parametrize("typed, code", [
    ("r/o scabies", "B86"), ("cellu left leg", "L03.116"), ("l leg cellulitis", "L03.116"), ("dia neu", "E11.40"), ("乾蘚", "L40.9"), ("疥蒼", "B86"),
    ("tineapedis", "B35.3"), ("L 40.0", "L40.0"), ("atopicdermatitis", "L20.9")])
def test_the_first_hit_is_what_was_meant(book, typed, code):
    assert Search(book).find(typed, limit=3).items[0] == code


def test_burns_are_asked_by_degree(book):
    assert Search(book).find("燙傷", limit=3).items == ["@A", "@B", "@C"]


# ══ 打卡 ═══════════════════════════════════════════════════════════════════
def test_an_open_window_never_says_all_is_well():
    accounts = [{"username": "A1", "schedule": {"mon_pm_out": True}}]
    ends = {name: end for name, (_start, end) in autoclock.VALIDATION_WINDOWS.items()}
    now = datetime(2026, 12, 28, 9, 0)
    assert clock_glance.today(accounts, None, now, ends).head.tone == "good"
    head = clock_glance.today(accounts, None, now, ends, paused=True).head
    assert head.tone == "wait" and head.text == "關閉視窗才會開始打卡" and "17:01" in head.note


@pytest.mark.parametrize("state", [
    {}, {"click_pending": [["mon_am_in", "A1"]]}, {"auth_failed": [["mon_am_in", "A1"]]}, {"clock_done": [["mon_am_in", "A1"]]}])
def test_an_earlier_problem_does_not_hide_that_nothing_is_punched(state):
    """早上那次沒有確認到、下午還有一次：兩件事都要說（審查 2026-12-28）。"""
    accounts = [{"username": "A1", "schedule": {"mon_am_in": True, "mon_pm_out": True}}]
    ends = {name: end for name, (_start, end) in autoclock.VALIDATION_WINDOWS.items()}
    now = datetime(2026, 12, 28, 13, 0)
    state = {"date": now.date().isoformat(), **state}
    head = clock_glance.today(accounts, state, now, ends, paused=True).head
    assert "視窗開著時不會打卡" in head.note
    assert "視窗開著" not in clock_glance.today(accounts, state, now, ends).head.note


def test_a_broken_settings_file_is_told_once_a_day():
    said, day = [], [date(2026, 12, 28)]
    watch = ConfigWatch(lambda title, lines: said.append((title, lines)), lambda: day[0])
    for _ in range(3):
        watch.read("corrupt")
    assert len(said) == 1 and said[0][0] == "現在不會自動打卡"
    day[0] += timedelta(days=1)
    watch.read("corrupt")
    assert len(said) == 2


def test_a_file_locked_for_a_moment_is_not_worth_a_notice():
    said: list = []
    watch = ConfigWatch(lambda *a: said.append(a))
    for status in ["error"] * (PATIENCE - 1) + ["ok"] + ["error"] * (PATIENCE - 1) + ["missing"]:
        watch.read(status)
    assert not said
    for _ in range(PATIENCE + 3):
        watch.read("error")
    assert len(said) == 1
