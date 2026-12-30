"""打開程式、第一次打開視窗、背景存檔（使用者 2026-12-28「速度」）。"""
import json
import sys
import threading
import tkinter as tk
from concurrent.futures import Future
from datetime import datetime
from types import SimpleNamespace

import pytest

import main
from _main_sources import SRC
from cmuh_common import clock_status, platform_win, sqlite_cache
from cmuh_common.bounded_executor import RejectedExecutionError
from main_window import clinic_tab, clinic_widget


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
    start = text[text.rindex('if __name__ == "__main__":'):]
    assert start.index('sys.argv.append("--by-task")') < start.index("    run_as_admin()")
    opened = start.index("main_root.after(1, _open_now)")
    assert 'if not _start_background and "--by-task" not in sys.argv:' in start[opened - 400:opened]
    assert start.count("main_root.deiconify") == 1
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


class _Counts:
    """一個設定資料夾：開啟、查到、存、關閉。"""

    def __init__(self, folder, patch):
        self.folder, self.patch, self.shown, self.now = folder, patch, {}, 1000.0
        patch.setattr(sqlite_cache, "get_settings_dir", lambda: str(folder))
        patch.setattr(sqlite_cache.time, "time", self._tick)
        for name, value in (("_initialized", False), ("_conn_cached", None), ("_saving", False), ("_waiting", []), ("_when", {}), ("_taken", []), ("_recovered", {})):
            patch.setattr(sqlite_cache, name, value)

    def _tick(self):
        self.now += 1
        return self.now

    def kept(self):
        return sorted(self.folder.glob("*.late-*.json"))

    def start(self, *, unreadable=()):
        real = sqlite_cache.safe_load_json_ex
        with self.patch.context() as one:
            one.setattr(sqlite_cache, "safe_load_json_ex", lambda path, **k: (None, "error") if any(str(each) == path for each in unreadable) else real(path, **k))
            self.shown = sqlite_cache.load_clinic_counts()
        return {doc: days[DAY] for doc, days in self.shown.items()}

    def fetch(self, day="", **numbers):
        for doc, number in numbers.items():
            self.shown[doc] = {day or DAY: number}
            sqlite_cache.fetched(doc, self.shown[doc])

    def save(self, submit=lambda job: (job(), Future())[1]):
        sqlite_cache.save_soon(sqlite_cache.Counts(json.loads(json.dumps(self.shown))), submit)

    def close(self, *, locked):
        with self.patch.context() as one:
            if locked:
                one.setattr(sqlite_cache, "save_clinic_counts", lambda _data: False)
            self.save()
            sqlite_cache.finish_saving(0.1)
        sqlite_cache._waiting.clear()


DAY = "2026-12-29"


@pytest.fixture
def counts(monkeypatch, tmp_path):
    yield _Counts(tmp_path, monkeypatch)
    sqlite_cache._close_cached_conn()


def test_numbers_come_back_when_the_database_was_locked_at_closing(counts):
    counts.start()
    counts.fetch(D1=1, D2=2)
    counts.close(locked=False)
    assert counts.start() == {"D1": 1, "D2": 2} and not counts.kept()
    counts.fetch(D1=10)
    counts.shown["D3"] = {"error": "查不到"}
    counts.close(locked=True)
    assert len(counts.kept()) == 1 and "error" not in counts.kept()[0].read_text(encoding="utf-8")
    assert sqlite_cache.load_clinic_counts(since_date="2026-12-30") == {} and counts.kept()
    assert counts.start() == {"D1": 10, "D2": 2} and counts.kept()
    counts.save()
    assert not counts.kept() and counts.start() == {"D1": 10, "D2": 2}


def test_a_kept_file_in_use_is_looked_at_again_the_next_time(counts):
    """讀不到的那一次開啟：沒重新查的不能看起來像剛查到的，重新查到的（數字剛好一樣也算）不能被舊的蓋掉。"""
    counts.start()
    counts.fetch(D1=1, D2=2, D3=3)
    counts.save()
    counts.fetch(D1=10, D2=20, D3=30)
    counts.close(locked=True)
    first = counts.kept()
    assert counts.start(unreadable=first) == {"D1": 1, "D2": 2, "D3": 3}
    counts.fetch(D1=1)                                              # 查到的剛好和資料庫裡的一樣
    counts.save()
    assert counts.kept() == first
    counts.fetch(D3=33)
    counts.close(locked=True)                                       # 又鎖住：不能蓋掉還沒讀到的那一份
    assert len(counts.kept()) == 2 and first[0] in counts.kept()
    assert counts.start() == {"D1": 1, "D2": 20, "D3": 33}
    counts.close(locked=False)
    assert not counts.kept() and counts.start() == {"D1": 1, "D2": 20, "D3": 33}


def test_an_older_snapshot_does_not_look_newer_because_of_a_later_fetch(counts):
    """背景還沒存完又查到新的：存進去的是舊快照，時間也要是舊的，關閉時另外存的那一份才贏。"""
    counts.start()
    counts.fetch(D1=1)
    later = []
    counts.save(lambda job: (later.append(job), Future())[1])
    counts.fetch(D1=2)
    later[0]()
    counts.close(locked=True)
    assert counts.start() == {"D1": 2}


def test_days_are_compared_one_by_one(counts):
    counts.start()
    counts.fetch(D1=1)
    counts.save()
    counts.fetch(D1=2)
    counts.close(locked=True)
    counts.start(unreadable=counts.kept())
    counts.fetch(day="2026-12-30", D1=7)                            # 只查到另一天
    counts.save()
    counts.start()
    assert counts.shown == {"D1": {DAY: 2, "2026-12-30": 7}}


@pytest.mark.parametrize("locked", [False, True])
@pytest.mark.parametrize("then", ["another day", "error"])
def test_a_recovered_day_is_saved_although_it_left_the_screen(counts, locked, then):
    counts.start()
    counts.fetch(D1=1)
    counts.save()
    counts.fetch(D1=2)
    counts.close(locked=True)
    assert counts.start() == {"D1": 2}
    if then == "error":
        counts.shown["D1"] = {"error": "查不到"}
    else:
        counts.fetch(day="2026-12-30", D1=7)
    counts.close(locked=locked)
    assert len(counts.kept()) == locked
    counts.start()
    assert counts.shown["D1"][DAY] == 2


def test_a_recovered_day_that_is_fetched_again_keeps_the_new_number(counts):
    counts.start()
    counts.fetch(D1=1)
    counts.close(locked=True)
    assert counts.start() == {"D1": 1}
    counts.fetch(D1=2)
    counts.fetch(day="2026-12-30", D1=7)                            # 還沒存，又只查到另一天
    counts.save()
    counts.start()
    assert counts.shown == {"D1": {DAY: 2, "2026-12-30": 7}}


@pytest.mark.parametrize("text", ["[]", '{"D1": 3, "D2": {"2026-12-29": 5}, "D3": {"2026-12-29": ["x", 1]}}', "壞掉"])
def test_a_strange_kept_file_does_not_stop_the_start(counts, text):
    counts.start()
    counts.fetch(D1=1)
    counts.save()
    (counts.folder / "clinic_counts.sqlite.late-1.json").write_text(text, encoding="utf-8")
    assert counts.start() == {"D1": 1}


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


# ── 少問、錯開、紀錄檔不會一直長大（使用者 2026-12-29）──────────────────
def _at(hour, minute):
    return datetime(2026, 12, 29, hour, minute)


@pytest.mark.parametrize("page, now, quiet", [
    ("診間目前燈號：99 (已關診)", _at(13, 30), True), ("診間目前燈號：99 （已關診）", _at(10, 0), True),
    ("查無此診間的資料", _at(10, 0), True), ("查無此診間的資料", _at(8, 0), False), ("查無此診間的資料", _at(14, 15), False),
    ("查無此診間的資料", _at(14, 16), True), ("診間目前燈號：0 (未開診)", _at(17, 15), False), ("診間目前燈號：0 (未開診)", _at(16, 0), True),
    ("診間目前燈號：12", _at(10, 0), False), ("", _at(10, 0), False)])
def test_only_a_room_without_patients_is_asked_less_often(page, now, quiet):
    assert clinic_tab._nobody_is_seen(page, now) is quiet


@pytest.fixture
def room(monkeypatch):
    """一間診間：`asked` 是問了醫院幾次，`page` 是醫院回的頁面，`pass_time` 讓時間過去。"""
    kept, clock = {}, [1000.0]
    state = SimpleNamespace(asked=0, page="診間目前燈號：99 (已關診)")

    def get(_url, **_more):
        state.asked += 1
        return SimpleNamespace(text=state.page, encoding="", raise_for_status=lambda: None)
    monkeypatch.setattr(clinic_tab, "_get_thread_local_reg64_session", lambda: SimpleNamespace(get=get))
    monkeypatch.setattr(clinic_tab, "_cache_set", lambda key, value: kept.__setitem__(key, (clock[0], value)))
    monkeypatch.setattr(clinic_tab, "_cache_get", lambda key, ttl, **_more: kept[key][1] if key in kept and clock[0] - kept[key][0] < ttl else None)
    monkeypatch.setattr(clinic_tab, "_cache_age", lambda key: clock[0] - kept[key][0])
    monkeypatch.setattr(clinic_tab, "_source_backoff_allow", lambda _key: (True, 0.0))
    monkeypatch.setattr(clinic_tab, "_source_backoff_success", lambda _key: None)
    monkeypatch.setattr(clinic_tab.time, "monotonic", lambda: clock[0])
    state.app = main.AutomationApp.__new__(main.AutomationApp)
    state.read = lambda: state.app._reg64_get_html("https://example.invalid/?CliRoom=1")
    state.pass_time = lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    return state


def test_a_closed_room_is_asked_about_every_five_minutes(room):
    for _ in range(10):                             # 十分鐘，每分鐘一輪
        room.read()
        room.pass_time(60)
    assert room.asked == 3
    room.page = "診間目前燈號：3"
    before = room.asked
    for _ in range(10):
        room.read()
        room.pass_time(60)
    assert room.asked >= before + 6                 # 又開始看診，最慢五分鐘發現，之後每輪都問


def test_changing_the_rooms_asks_again_at_once(room):
    room.read()
    room.pass_time(60)
    room.read()
    assert room.asked == 1
    room.app._lights_wanted_at = clinic_tab.time.monotonic()
    room.pass_time(1)
    room.read()
    assert room.asked == 2


def test_each_computer_asks_for_updates_at_its_own_minute():
    from cmuh_common import update_policy
    seen = {update_policy.check_times(f"PC-{n}") for n in range(300)}
    assert len(seen) == update_policy.SPREAD_MINUTES + 1
    assert update_policy.check_times("PC-1") == update_policy.check_times("PC-1")
    for times in seen:
        for at, first in zip(times, update_policy.AUTO_UPDATE_CHECK_TIMES, strict=True):
            assert first <= at <= f"{first[:3]}20" and datetime.strptime(at, "%H:%M")


def test_the_start_logs_do_not_grow_for_ever(tmp_path, monkeypatch):
    from cmuh_common import root_tidy
    monkeypatch.setattr(root_tidy, "LOG_LIMIT", 1000)
    logs = tmp_path / root_tidy.LOGS_DIRNAME
    logs.mkdir()
    lines = [f"第 {n} 行" for n in range(300)]
    (logs / "version_pointer.log").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (logs / "startup_crash.log").write_text("短\n", encoding="utf-8", newline="\n")
    assert root_tidy.cap_logs(str(tmp_path)) == ["version_pointer.log"]
    kept = (logs / "version_pointer.log").read_text(encoding="utf-8").splitlines()
    assert kept == lines[-len(kept):] and 20 < len(kept) < 60
    assert (logs / "startup_crash.log").read_text(encoding="utf-8") == "短\n"
    assert sorted(path.name for path in logs.iterdir()) == ["startup_crash.log", "version_pointer.log"]
