"""打開程式、第一次打開視窗、背景存檔（使用者 2026-12-28「速度」）。"""
import json
import sys
import threading
import tkinter as tk
from concurrent.futures import Future
from datetime import date
from types import SimpleNamespace

import pytest

from _main_sources import SRC
from cmuh_common import clock_status, platform_win, sqlite_cache
from cmuh_common.bounded_executor import RejectedExecutionError
from main_window import clinic_widget


# ── 是誰打開的 ───────────────────────────────────────────────────────
@pytest.mark.parametrize("parent, by_task", [("svchost.exe", True), ("taskeng.exe", True), ("explorer.exe", False), ("python.exe", False), (None, False)])
def test_automatic_start_is_told_apart_from_a_double_click(monkeypatch, parent, by_task):
    import psutil
    who = None if parent is None else SimpleNamespace(name=lambda: parent)
    monkeypatch.setattr(psutil, "Process", lambda: SimpleNamespace(parent=lambda: who))
    assert platform_win.started_by_task() is by_task


def test_not_knowing_who_opened_it_is_not_an_error(monkeypatch):
    import psutil

    def denied():
        raise psutil.AccessDenied()
    monkeypatch.setattr(psutil, "Process", denied)
    assert platform_win.started_by_task() is False and platform_win.process_age() == 0.0


def test_only_a_double_click_opens_the_window():
    """開機自動啟動、背景重啟都照舊縮在工作列；換成系統管理員的那個程序也要記得。"""
    text = (SRC / "main.py").read_text(encoding="utf-8")
    start = text[text.index('if __name__ == "__main__":'):]
    assert start.index('sys.argv.append("--by-task")') < start.index("    run_as_admin()")
    opened = start.index("main_root.after(260, main_root.deiconify)")
    assert 'if not _start_background and "--by-task" not in sys.argv:' in start[opened - 120:opened]
    assert start.index("main_root.iconify()") < opened              # 先縮著排好，再打開


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 的視窗")
def test_a_second_double_click_brings_the_window_up(tk_root):
    name = "測試用的視窗 v1"
    assert not platform_win.bring_up_window("沒有這個視窗 v")
    window = tk.Toplevel(tk_root)
    window.title(name)
    window.iconify()
    window.update()
    assert platform_win.bring_up_window("測試用的視窗 v")
    for _ in range(50):
        window.update()
        if window.state() == "normal":
            break
        window.after(10)
    assert window.state() == "normal"


# ── 人數在背景存 ─────────────────────────────────────────────────────
@pytest.fixture
def saved(monkeypatch, tmp_path):
    done = []
    monkeypatch.setattr(sqlite_cache, "get_settings_dir", lambda: str(tmp_path))
    monkeypatch.setattr(sqlite_cache, "_saving", False)
    monkeypatch.setattr(sqlite_cache, "_waiting", [])
    monkeypatch.setattr(sqlite_cache, "save_clinic_counts", done.append)
    return done


def test_only_the_newest_numbers_are_saved(saved):
    jobs = []

    def submit(job):
        jobs.append(job)
        return Future()
    for number in range(5):
        sqlite_cache.save_soon({"第": number}, submit)
    assert len(jobs) == 1 and not saved                             # 畫面不等硬碟
    jobs.pop()()
    assert saved == [{"第": 4}]
    sqlite_cache.save_soon({"第": 9}, submit)
    jobs.pop()()
    assert saved[-1] == {"第": 9}


@pytest.mark.parametrize("how", ["full", "cancelled", "closed"])
def test_a_job_that_never_ran_does_not_stop_later_saves(saved, how):
    def refuse(_job):
        future: Future = Future()
        if how == "closed":
            raise RuntimeError("cannot schedule new futures after shutdown")
        if how == "full":
            future.set_exception(RejectedExecutionError("滿了"))
        else:
            future.cancel()
        return future
    if how == "closed":
        with pytest.raises(RuntimeError):
            sqlite_cache.save_soon({"第": 1}, refuse)
    else:
        sqlite_cache.save_soon({"第": 1}, refuse)

    def run(job):
        job()
        future: Future = Future()
        future.set_result(None)
        return future
    sqlite_cache.save_soon({"第": 2}, run)
    assert saved == [{"第": 2}]


def test_one_failed_save_does_not_stop_the_next(saved, monkeypatch):
    def broken(_data):
        raise OSError("壞了")
    monkeypatch.setattr(sqlite_cache, "save_clinic_counts", broken)

    def run(job):
        job()
        return Future()
    sqlite_cache.save_soon({}, run)
    assert not sqlite_cache._saving


def test_closing_saves_what_was_still_waiting(saved):
    def never(_job):
        future: Future = Future()
        future.cancel()                                             # 關程式時背景工作都取消
        return future
    sqlite_cache.save_soon({"第": 1}, never)
    assert not saved and sqlite_cache.finish_saving() and saved == [{"第": 1}]
    assert sqlite_cache.finish_saving() and len(saved) == 1         # 已經存過就不再存


def test_numbers_that_could_not_be_saved_are_kept(saved, monkeypatch):
    results = iter((False, False, True))
    monkeypatch.setattr(sqlite_cache, "save_clinic_counts", lambda data: (saved.append(data), next(results))[1])

    def run(job):
        job()
        future: Future = Future()
        future.set_result(None)
        return future
    sqlite_cache.save_soon({"第": 1}, run)
    assert len(saved) == 1 and sqlite_cache._waiting == [{"第": 1}]
    assert sqlite_cache.finish_saving() and saved == [{"第": 1}] * 3


def test_numbers_that_came_just_before_closing_are_saved(saved):
    from main import AutomationApp
    app = AutomationApp.__new__(AutomationApp)

    class Closed:
        def submit(self, _job):
            raise RuntimeError("cannot schedule new futures after shutdown")
    app.__dict__.update(_shutting_down=True, _save_cache_latest={"cache_clinic_counts.json": lambda: {"第": 1}}, _save_cache_pending={"cache_clinic_counts.json": True}, bg_executor=Closed())
    app._do_deferred_save_cache("cache_clinic_counts.json")         # 關閉中，計時器剛好到：留給關閉的流程存
    assert not saved and app._save_cache_latest
    app._write_everything_waiting()
    assert saved == [{"第": 1}] and not app._save_cache_latest


def test_numbers_come_back_when_the_database_was_locked_at_closing(monkeypatch, tmp_path):
    monkeypatch.setattr(sqlite_cache, "get_settings_dir", lambda: str(tmp_path))
    for name, value in (("_initialized", False), ("_conn_cached", None), ("_saving", False), ("_waiting", [])):
        monkeypatch.setattr(sqlite_cache, name, value)
    day = date(2026, 12, 29)
    assert sqlite_cache.save_clinic_counts({"D1": {day: [["早上", 10]]}, "D2": {day: [["下午", 5]]}})
    with monkeypatch.context() as one:
        one.setattr(sqlite_cache, "save_clinic_counts", lambda _data: False)
        one.setattr(sqlite_cache, "_waiting", [{"D1": {day: [["早上", 20]]}, "D3": {"error": "查不到"}}])
        assert not sqlite_cache.finish_saving(0.1)
    kept = tmp_path / "clinic_counts.sqlite.late.json"
    assert kept.exists()
    whole = {"D1": {"2026-12-29": [["早上", 20]]}, "D2": {"2026-12-29": [["下午", 5]]}}
    assert sqlite_cache.load_clinic_counts() == whole and sqlite_cache.load_clinic_counts(since_date="2026-12-30") == {} and kept.exists()
    sqlite_cache.save_soon({**whole, "D2": {"2026-12-29": [["下午", 6]]}}, lambda job: (job(), Future())[1])      # 之後存的都是整份，新查到的算數
    assert not kept.exists() and sqlite_cache.load_clinic_counts() == {**whole, "D2": {"2026-12-29": [["下午", 6]]}}
    sqlite_cache._close_cached_conn()


@pytest.mark.parametrize("bad, tries", [(2, 3), (9, 4)])
def test_a_kept_file_in_use_is_read_again_for_a_moment(monkeypatch, tmp_path, bad, tries):
    monkeypatch.setattr(sqlite_cache, "get_settings_dir", lambda: str(tmp_path))
    monkeypatch.setattr(sqlite_cache.time, "sleep", lambda _seconds: None)
    (tmp_path / "clinic_counts.sqlite.late.json").write_text('{"D1": {"2026-12-29": [1]}}', encoding="utf-8")
    seen, real = [], sqlite_cache.safe_load_json_ex
    monkeypatch.setattr(sqlite_cache, "safe_load_json_ex", lambda path, **k: (seen.append(path), (None, "error") if len(seen) <= bad else real(path, **k))[1])
    assert sqlite_cache._with_late({}, None) == ({"D1": {"2026-12-29": [1]}} if bad < 4 else {}) and len(seen) == tries


def test_a_kept_file_that_can_be_read_later_is_joined_before_it_is_removed(monkeypatch, tmp_path):
    """開啟時讀不到，畫面用的是資料庫裡較舊的整份；後來只重新查到一位。沒重新查的要用另外存的。"""
    monkeypatch.setattr(sqlite_cache, "get_settings_dir", lambda: str(tmp_path))
    monkeypatch.setattr(sqlite_cache.time, "sleep", lambda _seconds: None)
    for name, value in (("_initialized", False), ("_conn_cached", None), ("_saving", False), ("_waiting", []), ("_old_rows", None), ("_kept_rows", None)):
        monkeypatch.setattr(sqlite_cache, name, value)
    day, kept = "2026-12-29", tmp_path / "clinic_counts.sqlite.late.json"
    old = {"D1": {day: [1]}, "D2": {day: [2]}}
    assert sqlite_cache.save_clinic_counts(old)
    kept.write_text(json.dumps({"D1": {day: [10]}, "D2": {day: [20]}, "D3": {day: [30]}}), encoding="utf-8")

    def save(data):
        sqlite_cache.save_soon(data, lambda job: (job(), Future())[1])
    with monkeypatch.context() as one:
        one.setattr(sqlite_cache, "safe_load_json_ex", lambda *_a, **_k: (None, "error"))
        assert sqlite_cache.load_clinic_counts() == old
        save({"D1": {date(2026, 12, 29): [11]}, "D2": {day: [2]}})
        assert kept.exists()                                            # 還沒讀到：不能刪
    for _again in range(2):                                             # 之後每一次存的都還是畫面上那一份
        save({"D1": {date(2026, 12, 29): [11]}, "D2": {day: [2]}})
        rows = dict(((doc, date_iso), json.loads(payload)) for doc, date_iso, payload in sqlite_cache._get_conn().execute("SELECT doc_no, date_iso, payload FROM clinic_counts"))
        assert rows == {("D1", day): [11], ("D2", day): [20], ("D3", day): [30]} and not kept.exists()
    sqlite_cache._close_cached_conn()


def test_closing_does_not_wait_forever(saved, monkeypatch, tmp_path):
    monkeypatch.setattr(sqlite_cache, "get_settings_dir", lambda: str(tmp_path))
    stuck = threading.Event()
    monkeypatch.setattr(sqlite_cache, "save_clinic_counts", lambda _data: stuck.wait(5))
    monkeypatch.setattr(sqlite_cache, "_one_at_a_time", threading.Lock())
    monkeypatch.setattr(sqlite_cache, "_waiting", [{"第": 1}])
    assert not sqlite_cache.finish_saving(0.05)
    stuck.set()


# ── 不用的 Chrome ────────────────────────────────────────────────────
@pytest.mark.parametrize("idle, closed", [(30, False), (clock_status._STATUS_DRIVER_IDLE_TIMEOUT + 5, True), (-50, False)])
def test_an_unused_browser_is_closed(monkeypatch, idle, closed):
    import time
    thrown = []
    pool = {"lock": threading.Lock(), "driver": "chrome", "last_used": time.time() - idle, "epoch": 3}
    monkeypatch.setattr(clock_status, "_status_driver_pool", pool)
    monkeypatch.setattr(clock_status, "_discard_status_driver", thrown.append)
    assert clock_status.close_idle_status_driver() is closed
    assert thrown == (["chrome"] if closed else []) and (pool["driver"] is None) is closed
    assert clock_status.close_idle_status_driver() is False


# ── 透明度 ───────────────────────────────────────────────────────────
def test_dragging_the_opacity_saves_once(tk_root, monkeypatch):
    monkeypatch.setattr(clinic_widget, "_SAVE_OPACITY_MS", 30)
    page, saves = clinic_widget.ClinicWidgetMixin(), []
    page.root, page.floating_clinic_opacity, page.floating_clinic_win = tk_root, tk.DoubleVar(tk_root, 0.8), None
    page._save_floating_clinic_settings = lambda: saves.append(1)
    for _ in range(20):
        page._set_floating_clinic_opacity()
    assert not saves
    done = tk.BooleanVar(tk_root, False)
    tk_root.after(80, lambda: done.set(True))
    tk_root.wait_variable(done)
    assert saves == [1]
