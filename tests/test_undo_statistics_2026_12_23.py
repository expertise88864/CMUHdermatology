"""清除門診統計之後可以復原。"""
import copy
import json
import os
import threading
import tkinter as tk

import pytest

from cmuh_common.clinic_history import remove_doctor_history, restore_doctor_history, upsert_session_stat
from cmuh_common.clinic_state import clear_statistics, new_clinic_tracker, restore_statistics
from cmuh_common import merged_json
from main_window import clinic_tab
from main_window.clinic_tab import ClinicTabMixin


def _row(day, doctor="王", completed=10, **more):
    return {"date": day, "doctor": doctor, "room": "101", "session": "上午", "completed_count": completed,
            "phototherapy": 1, "closing_time": "", "total_reg": 30} | more


def _tracker(**more):
    return new_clinic_tracker("上午", 100.0) | {
        "date": "2026/12/23", "doc_name": "王", "durations": [60.0, 90.0], "waiting_durations": [300.0],
        "last_completed_set": {1, 2}, "last_waiting_set": {3, 4}, "patient_checkin_times": {3: 10.0, 4: 20.0},
        "phototherapy_count": 2, "is_first_run": False, "first_valid_skipped": True, "had_any_activity": True,
        "last_activity_ts": 90.0} | more


def test_clearing_and_undoing_at_once_changes_nothing():
    before = _tracker()
    tracker = copy.deepcopy(before)
    kept = clear_statistics(tracker, 200.0)
    assert not tracker["durations"] and not tracker["phototherapy_count"] and tracker["is_first_run"]
    assert restore_statistics(tracker, kept) and tracker == before


def test_every_measured_value_starts_over_as_in_a_new_clinic():
    tracker = _tracker(actual_closing_dt="x", stable_since_ts=5.0, last_monitor_pair=(1, 2))
    clear_statistics(tracker, 200.0)
    fresh = new_clinic_tracker("上午", 200.0) | {"date": "2026/12/23", "doc_name": "王"}
    assert tracker == fresh


def test_what_was_measured_after_clearing_is_kept_too():
    tracker = _tracker()
    kept = clear_statistics(tracker, 200.0)
    tracker.update(is_first_run=False, durations=[30.0], phototherapy_count=1, last_completed_set={1, 2, 3},
                   last_waiting_set={4, 5}, patient_checkin_times={4: 210.0, 5: 220.0}, last_activity_ts=215.0)
    assert restore_statistics(tracker, kept)
    assert tracker["durations"] == [60.0, 90.0, 30.0] and tracker["phototherapy_count"] == 3
    assert tracker["last_completed_set"] == {1, 2, 3}
    assert tracker["patient_checkin_times"] == {4: 20.0, 5: 220.0}         # 4 號其實早就報到；3 號已經看完
    assert tracker["last_activity_ts"] == 215.0


@pytest.mark.parametrize("changed", [{"doc_name": "陳"}, {"session_period": "下午"}, {"date": "2026/12/24"}])
def test_another_doctor_or_session_never_gets_the_old_numbers(changed):
    tracker = _tracker()
    kept = clear_statistics(tracker, 200.0)
    tracker.update(changed)
    before = copy.deepcopy(tracker)
    assert not restore_statistics(tracker, kept) and tracker == before


def test_history_comes_back_without_duplicates():
    history = [_row("2026/12/01"), _row("2026/12/02", "陳"), _row("2026/12/23", completed=12)]
    removed = [r for r in history if r["doctor"] == "王"]
    left = remove_doctor_history(history, "王")
    assert restore_doctor_history(left, removed) == history
    saved_again, _ = upsert_session_stat(
        left, today_str="2026/12/23", week_str="", room_code="101", doc_name="王", completed_count=15,
        durations=[600.0], session="上午", closing_time="12:10")
    back = restore_doctor_history(saved_again, removed)
    assert [(r["date"], r["doctor"], r["completed_count"]) for r in back] == [
        ("2026/12/01", "王", 10), ("2026/12/02", "陳", 10), ("2026/12/23", "王", 15)]
    assert back[-1]["closing_time"] == "12:10" and back[-1]["total_reg"] == 30


# ── 從畫面操作 ───────────────────────────────────────────────────────
class _Page(ClinicTabMixin):
    def __init__(self, root, history):
        self.root = root
        self.clinic_room_vars = [tk.StringVar(root, "101")]
        self.clinic_display_mode_vars = [tk.StringVar(root, "1")]
        self.clinic_trackers = {"101/1": _tracker()}
        self._tracker_lock, self._history_lock, self._clinic_dynamic_state_lock = (threading.Lock() for _ in range(3))
        self._clinic_dynamic_state_cache = {}
        self.history_cache, self._avg_history_cache = history, {"x": 1}
        self.notices, self.updates = [], 0

    def _show_notice(self, title, message="", **more):
        self.notices.append((title, more.get("action")))

    def force_refresh_clinic_lights(self, event=None):
        self.updates += 1


@pytest.fixture
def page(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(clinic_tab, "get_conf_path", lambda name: str(tmp_path / name))
    history = [_row("2026/12/01"), _row("2026/12/02", "陳")]
    (tmp_path / "clinic_stats_history.json").write_text(json.dumps(history), encoding="utf-8")
    page = _Page(tk_root, history)
    page.file = tmp_path / "clinic_stats_history.json"
    page.asked, page.errors, page.saved = [], [], lambda: json.loads(
        (tmp_path / "clinic_stats_history.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(clinic_tab.messagebox, "askyesno", lambda _t, text, **_k: page.asked.append(text) or True)
    for name in ("showwarning", "showerror"):
        monkeypatch.setattr(clinic_tab.messagebox, name, lambda title, _text, **_k: page.errors.append(title))
    return page


def test_clear_then_undo_from_the_notice(page):
    before, tracker = page.saved(), copy.deepcopy(page.clinic_trackers["101/1"])
    page.reset_clinic_stats(0)
    assert "復原" in page.asked[0] and [r["doctor"] for r in page.saved()] == ["陳"]
    assert not page.clinic_trackers["101/1"]["durations"] and not page._avg_history_cache
    title, (label, undo) = page.notices[-1]
    assert "王" in title and label == "復原"
    undo()
    assert page.saved() == before == page.history_cache and page.clinic_trackers["101/1"] == tracker
    assert page.updates == 2 and not page.errors
    undo()                                       # 按兩次不會加兩次
    assert page.saved() == before


def test_a_file_that_cannot_be_written_leaves_everything_as_it_was(page, monkeypatch):
    before, tracker = page.saved(), copy.deepcopy(page.clinic_trackers["101/1"])

    def locked(*_a, **_k):
        raise PermissionError("被鎖住")
    monkeypatch.setattr(merged_json, "atomic_write_json", locked)
    page.reset_clinic_stats(0)
    assert page.errors == ["沒有清除"] and page.saved() == before
    assert page.clinic_trackers["101/1"] == tracker and not page._cleared_stats and not page.notices


def test_undo_can_be_tried_again_after_a_failed_write(page, monkeypatch):
    before = page.saved()
    page.reset_clinic_stats(0)
    with monkeypatch.context() as m:
        m.setattr(merged_json, "atomic_write_json", lambda *_a, **_k: (_ for _ in ()).throw(PermissionError("被鎖住")))
        page.restore_clinic_stats()
    assert page.errors == ["沒有復原"]
    page.restore_clinic_stats()
    assert page.saved() == before


def test_the_live_numbers_are_changed_only_while_holding_the_lock(page, monkeypatch):
    """背景更新整輪都握著這把鎖；不排隊的話它會把清掉的數字又寫回來。"""
    held = []
    for name in ("clear_statistics", "restore_statistics"):
        real = getattr(clinic_tab, name)
        monkeypatch.setattr(clinic_tab, name, lambda *a, _r=real: held.append(page._tracker_lock.locked()) or _r(*a))
    page.reset_clinic_stats(0)
    page.restore_clinic_stats()
    assert held == [True, True]


def test_an_unknown_doctor_cannot_be_cleared(page):
    page.clinic_trackers["101/1"]["doc_name"] = ""
    page.reset_clinic_stats(0)
    assert page.errors == ["還沒有統計可以清除"] and not page.asked


def test_the_menu_offers_undo_only_after_clearing(tk_root):
    from cmuh_common import ui_theme as theme
    from main_window.clinic_table import ClinicTable
    cleared, restored = {"doctor": ""}, []
    table = ClinicTable(tk_root, theme.Fonts(tk_root))
    row = table.add(tk.StringVar(tk_root, "101"), tk.StringVar(tk_root, "auto"), on_change=print, on_reset=print,
                    cleared=lambda: cleared["doctor"], on_restore=lambda: restored.append(1))
    menu = row.slot.nametowidget(row.slot.cget("menu"))

    def last():
        tk_root.tk.call(menu.cget("postcommand"))
        return menu.entrycget("end", "label")

    assert last() == last() == "清除這位醫師的統計…"
    cleared["doctor"] = "王"
    assert last() == last() == "復原 王 的統計"
    menu.invoke("end")
    cleared["doctor"] = ""
    assert restored == [1] and last() == "清除這位醫師的統計…"


# ── 2026-12-24 補審 ──────────────────────────────────────────────────
def test_undo_never_replaces_everything_when_the_file_cannot_be_read(page, monkeypatch):
    before = page.saved()
    page.reset_clinic_stats(0)
    after = page.saved()
    with monkeypatch.context() as m:
        m.setattr(merged_json, "safe_load_json_ex", lambda *_a, **_k: (None, "error"))
        os.utime(page.file, (1, 1))              # 檔案變過，要重新讀
        page.restore_clinic_stats()
        page.clinic_trackers["101/1"]["doc_name"] = "陳"
        page.reset_clinic_stats(0)
    assert page.errors == ["沒有復原", "沒有清除"] and page.saved() == after
    page.restore_clinic_stats()
    assert page.saved() == before


def test_each_notice_undoes_its_own_doctor(page):
    before = page.saved()
    page.reset_clinic_stats(0)
    page.clinic_trackers["101/1"] = {**_tracker(), "doc_name": "陳"}
    page.reset_clinic_stats(0)
    assert page.saved() == [] and page._cleared_stats[-1]["doctor"] == "陳"
    first, second = (action[1] for _title, action in page.notices)
    first()
    assert [r["doctor"] for r in page.saved()] == ["王"]
    second()
    assert sorted(r["doctor"] for r in page.saved()) == sorted(r["doctor"] for r in before) and not page._cleared_stats


def test_measurements_saved_after_clearing_are_combined():
    old = {**_row("2026/12/23", completed=12), "avg_time_min": 10.0, "valid_sample_count": 3, "raw_sample_count": 4,
           "phototherapy": 5}
    saved, _ = upsert_session_stat([], today_str="2026/12/23", week_str="", room_code="101", doc_name="王",
                                   completed_count=15, durations=[1200.0], session="上午", phototherapy=2)
    back, = restore_doctor_history(saved, [old])
    assert (back["avg_time_min"], back["valid_sample_count"], back["raw_sample_count"]) == (12.5, 4, 5)
    assert back["phototherapy"] == 7 and back["completed_count"] == 15
