# -*- coding: utf-8 -*-
"""三個已知的小錯誤：維護中的值班網頁、上一次門診留下的人數、兩台電腦改同一份班表。"""
import queue
import subprocess
import threading
from datetime import datetime
from types import SimpleNamespace

import pytest

import main
import scheduler
from cmuh_common import duty_query as dq
from cmuh_common.roster.gitsync_storage import GitSyncStorage
from main_window import clinic_tab
from main_window.today_sessions import TodaySessions
from test_duty_query_2026_12_22 import FORM, ROC_TODAY, _isolated, _row, _Session  # noqa: F401
from test_roster_gitsync import _two_clones

SORRY = "<html><body><h1>系統維護中</h1><table><tr><td>請稍後再試</td></tr></table></body></html>"


# ══ 值班：維護公告不能當成「查過了，今天沒有人」 ══════════════════════════════
class _Site(_Session):
    def __init__(self, form, answer):
        super().__init__()
        self.form, self.html = form, answer

    def get(self, url, **_kw):
        self.gets += 1
        return SimpleNamespace(text=self.form, raise_for_status=lambda: None)


@pytest.mark.parametrize("form, answer", [(SORRY, SORRY), (FORM, SORRY), (FORM, ""), ("", "")])
def test_a_maintenance_page_is_a_failed_query(form, answer):
    site, box = _Site(form, answer), queue.Queue()
    assert dq.fetch_duty_doctor(box, site, {}) is False
    assert box.get_nowait().doctor_name == "網路錯誤"
    site.form, site.html = FORM, f"<table>{_row(ROC_TODAY, '甲醫師')}</table>"      # 修好了：馬上查得到，沒有被記住
    with_answer = dq._perform_duty_query(site, ROC_TODAY)
    assert "甲醫師" in with_answer.get_text()


def test_a_day_without_duty_is_still_an_answer():
    """查詢頁本身回來了、只是那天沒有資料：是「沒有人」，不是故障。"""
    site = _Site(FORM, FORM + "<p>查無資料</p>")
    assert dq.fetch_duty_doctor(queue.Queue(), site, {}) is True
    dq._perform_duty_query(site, ROC_TODAY)
    assert len(site.posts) == 1                     # 記住了，不重問


# ══ 門診動態：早上還沒開診時，看板上是上一次門診的人數 ════════════════════════
@pytest.fixture
def lights(monkeypatch):
    class _Clock(datetime):
        at = datetime(2026, 12, 30, 8, 0)

        @classmethod
        def now(cls, tz=None):
            return cls.at

    monkeypatch.setattr(clinic_tab, "datetime", _Clock)
    app = main.AutomationApp.__new__(main.AutomationApp)
    app.root = SimpleNamespace(after=lambda *_a: None)
    app.bg_executor = SimpleNamespace(submit=lambda work, rooms: (work(rooms), SimpleNamespace(add_done_callback=lambda _f: None))[1])
    app.clinic_room_vars = [SimpleNamespace(get=lambda value=value: value) for value in ("101", "", "", "", "")]
    clinic_tab._THIS_READ.cache_hit = False
    app.clinic_trackers, app._reg64_room_reachable = {}, {}
    app._tracker_lock, app._reg64_cache_lock = threading.Lock(), threading.Lock()
    app._reg64_public_snapshot, app._reg64_last_good_total = {}, {}
    app._get_clinic_dynamic_state = lambda *_a, **_k: None
    app._overrun_effective_tc = lambda _room, code: code
    app._refine_clinic_reg64_for_display = lambda data, *_a: data
    for name in ("_persist_clinic_dynamic_state", "_poll_overrun_current_sessions", "_save_clinic_light_sample",
                 "_save_clinic_history", "_redraw_calendar_after_lights"):
        monkeypatch.setattr(app, name, lambda *_a, **_k: None, raising=False)
    app._get_hist_avg_light = lambda *_a: "-"
    app._calculate_all_time_avg = lambda *_a: "-"
    app._today_sessions = TodaySessions()
    app._get_prev_session_closing_clock = lambda *_a: "-"

    def read(**board):
        app.fetch_clinic_light_status = lambda *_a, **_k: {
            "doc_name": "甲醫師", "reg64_time_code": "1", "status": "", "light": "40", "waiting": 0, "completed": 38,
            "total": 40, "waiting_set": set(), "completed_set": set(range(38)), "is_closed": False, "is_stopped": False, **board}
        app._update_clinic_lights_loop_body()
        return [total for _day, total in app._reg64_last_good_total.values()]

    return read


def test_the_number_left_from_last_time_is_not_todays(lights):
    assert lights(is_closed=True) == []
    assert lights(total=12, light="1", completed=1, completed_set={1}) == [12]        # 今天開診了：記今天的


def test_old_data_is_not_written_down_as_new(lights):
    assert lights(from_cache=True) == []


# ══ 排班：兩台電腦改同一份 ════════════════════════════════════════════════════
def test_the_other_pc_was_first_is_not_called_offline(tmp_path):
    """另一台先存了：連得上，只是還沒合併，不能說成連不上。"""
    _remote, a, b = _two_clones(tmp_path)
    first, second = (GitSyncStorage(str(place), pull_interval_sec=0) for place in (a, b))
    first.save_config({"r_members": [{"id": "AAA"}]})
    for _try in range(5):                           # 電腦很忙時 git 可能逾時：另一台真的送出去了才往下測
        first.flush()
        if first.sync_state == "ok":
            break
    assert first.sync_state == "ok"
    second._schedule_push = lambda: None
    second.save_ledger({"r": {"bal": {"X": 1.0}}})
    second._pull()
    assert second.sync_state == "behind"
    second.flush()                                  # 改的是不同檔案：自動合併
    assert second.sync_state == "ok"


def test_no_network_is_still_offline(tmp_path, monkeypatch):
    _remote, a, _b = _two_clones(tmp_path)
    storage = GitSyncStorage(str(a), pull_interval_sec=0)
    monkeypatch.setattr(storage, "_git", lambda *args, **_k: subprocess.CompletedProcess(args, 1, "", "fatal: unable to access: Could not resolve host"))
    storage._pull()
    assert storage.sync_state == "offline"


def test_the_words_on_screen_are_for_people_who_do_the_roster(monkeypatch):
    shown, said = [], []
    monkeypatch.setattr("tkinter.messagebox.showwarning", lambda title, text, **_k: said.append(title + text))
    app = scheduler.ScheduleApp.__new__(scheduler.ScheduleApp)
    app._diverged_warned = False
    app._sync_label = SimpleNamespace(config=lambda **kw: shown.append(kw["text"]))
    for state in ("offline", "behind", "diverged", "diverged"):
        app._apply_sync_state(state, "")
    assert shown == ["連不上，變更只存在這台電腦", "另一台也改過，下次存檔時合併", "兩台改了同一份班表，沒有合併", "兩台改了同一份班表，沒有合併"]
    assert len(said) == 1                           # 只說一次
    before_developer = said[0].split("（給開發者")[0]
    assert "git" not in before_developer and "先只用一台排班" in before_developer
