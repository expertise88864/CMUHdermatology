# -*- coding: utf-8 -*-
"""值班查詢（`cmuh_common.duty_query`）：用假的網頁與假的連線實際執行，不連院內網站。"""
import queue
import subprocess
import sys
import threading
from datetime import date, datetime
from pathlib import Path

import pytest

requests = pytest.importorskip("requests")
pytest.importorskip("bs4")

from cmuh_common import duty_query as dq  # noqa: E402
from cmuh_common.ui_messages import (  # noqa: E402
    UiDutyDoctorMessage, UiSaturdayDutyDoctorMessage, UiSaturdayVsMessage, UiTodayVsMessage,
)

TODAY, SATURDAY = date(2026, 12, 22), date(2026, 12, 26)
ROC_TODAY, ROC_SATURDAY = "1151222", "1151226"
MAP = {"R1": {"name": "甲醫師"}, "R2": {"name": "乙醫師"}}


def _row(day, name, *, dept="1850 -皮膚科", place="On call(1700-0800)", kind="住院醫師",
         start="1700"):
    cells = [day, dept, place, "1", kind, "0000", f"<span>{name}</span>", start, "0800", "123"]
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


FORM = """<form><input type="hidden" name="__VIEWSTATE" value="abc"><input type="submit" name="Go" value="x">
<select name="dept"><option value="A">A</option><option value="B" selected>B</option></select>
<select name="first"><option value="F">F</option></select><select name="empty"></select></form>"""


class _Response:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class _Session:
    def __init__(self, *rows, failures=0):
        self.html = FORM + "<table>" + "".join(rows) + "</table>"
        self.failures, self.posts, self.gets = failures, [], 0

    def get(self, url, **_kw):
        self.gets += 1
        if self.gets <= self.failures:
            raise requests.exceptions.ConnectTimeout("slow")
        return _Response(FORM)

    def post(self, url, data, **_kw):
        self.posts.append(data)
        return _Response(self.html)


class _Date(date):
    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


class _DateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(TODAY.year, TODAY.month, TODAY.day, 9)


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    cache = {}
    monkeypatch.setattr(dq, "_cache_get", lambda key, ttl: cache.get(key))
    monkeypatch.setattr(dq, "_cache_set", cache.__setitem__)
    monkeypatch.setattr(dq.time, "sleep", lambda _s: None)
    monkeypatch.setattr(dq, "date", _Date)
    monkeypatch.setattr(dq, "datetime", _DateTime)


def _ask(fetch, session, third):
    box = queue.Queue()
    ok = fetch(box, session, third)
    return ok, box.get_nowait()


# ── 查詢表單 ────────────────────────────────────────────────────────────────

def test_the_form_is_sent_back_with_the_dates_and_then_cached():
    session = _Session(_row(ROC_TODAY, "甲醫師"))
    dq._perform_duty_query(session, ROC_TODAY)
    dq._perform_duty_query(session, ROC_TODAY)
    assert session.posts == [{"__VIEWSTATE": "abc", "dept": "B", "first": "F", "empty": "",
                              "Tb_sdate": ROC_TODAY, "Tb_edate": ROC_TODAY, "Bt_query": "查詢"}]


def test_a_slow_site_is_tried_three_times():
    session = _Session(_row(ROC_TODAY, "甲醫師"), failures=2)
    assert dq._perform_duty_query(session, ROC_TODAY).find("tr") is not None
    with pytest.raises(requests.exceptions.ConnectTimeout):
        dq._perform_duty_query(_Session(failures=3), ROC_SATURDAY)


# ── 四筆查詢 ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("rows,name", [
    ([_row(ROC_TODAY, "甲醫師")], "R1 甲醫師"),
    ([_row(ROC_TODAY, "外院醫師", start="1800")], "外院醫師"),
    ([_row(ROC_TODAY, "甲醫師", start="0800"), _row(ROC_TODAY, "乙醫師", start="1730")], "R2 乙醫師"),
    ([_row(ROC_TODAY, "甲醫師", dept="內科"), _row(ROC_SATURDAY, "甲醫師")], "未找到"),
    ([], "未找到"),
])
def test_todays_resident(rows, name):
    assert _ask(dq.fetch_duty_doctor, _Session(*rows), MAP) == (True, UiDutyDoctorMessage(name))


@pytest.mark.parametrize("rows,name", [
    ([_row(ROC_SATURDAY, "乙醫師")], "R2 乙醫師"),
    ([_row(ROC_SATURDAY, "外院醫師")], "外院醫師"),
    ([_row(ROC_SATURDAY, "乙醫師", place="Day(0800-1700)")], "未找到"),
])
def test_saturdays_resident(rows, name):
    assert _ask(dq.fetch_saturday_duty_doctor, _Session(*rows), MAP) == (
        True, UiSaturdayDutyDoctorMessage(SATURDAY, name))


@pytest.mark.parametrize("which,day,message", [
    ("today_vs", ROC_TODAY, UiTodayVsMessage), ("saturday_vs", ROC_SATURDAY, UiSaturdayVsMessage)])
@pytest.mark.parametrize("found,name", [(True, "主治甲"), (False, "未找到")])
def test_the_attending_physician(which, day, message, found, name):
    rows = [_row(day, "甲醫師")] + ([_row(day, "主治甲", kind="主治醫師")] if found else [])
    assert _ask(dq.fetch_duty_vs, _Session(*rows), which) == (True, message(name))


@pytest.mark.parametrize("fetch,third", [
    (dq.fetch_duty_doctor, MAP), (dq.fetch_saturday_duty_doctor, MAP),
    (dq.fetch_duty_vs, "today_vs"), (dq.fetch_duty_vs, "saturday_vs")])
@pytest.mark.parametrize("error,text", [
    (requests.exceptions.ConnectionError("down"), "網路錯誤"), (ValueError("bad page"), "查詢錯誤")])
def test_failures_are_shown_and_reported_as_not_done(monkeypatch, fetch, third, error, text):
    def broken(*_a):
        raise error
    monkeypatch.setattr(dq, "_perform_duty_query", broken)
    ok, message = _ask(fetch, object(), third)
    assert ok is False and message.doctor_name == text


# ── 一輪四筆 ────────────────────────────────────────────────────────────────

class _App(dq.DutyQueryMixin):
    def __init__(self):
        self.ui_queue, self.r_doctor_map = queue.Queue(), MAP
        self.val_out_of_hospital = False
        self._duty_fetch_lock = threading.Lock()
        self._duty_fetch_worker_running = False
        self._duty_last_fetch_date = None


@pytest.fixture
def jobs(monkeypatch):
    calls, answers = [], {}

    def fake(name):
        def fetch(_queue, _session, third):
            calls.append((name, third if isinstance(third, str) else "map"))
            answer = answers.get(name, True)
            if isinstance(answer, Exception):
                raise answer
            return answer
        fetch.__name__ = name
        return fetch
    for name in ("fetch_duty_doctor", "fetch_saturday_duty_doctor", "fetch_duty_vs"):
        monkeypatch.setattr(dq, name, fake(name))
    return calls, answers


def test_a_complete_round_is_done_once_a_day(jobs):
    calls, _ = jobs
    app = _App()
    assert app._fetch_all_duty_info() is True
    assert sorted(calls) == [("fetch_duty_doctor", "map"), ("fetch_duty_vs", "saturday_vs"),
                             ("fetch_duty_vs", "today_vs"), ("fetch_saturday_duty_doctor", "map")]
    assert app._fetch_all_duty_info() is True and len(calls) == 4
    assert app._fetch_all_duty_info(force=True) is True and len(calls) == 8


@pytest.mark.parametrize("answer", [False, RuntimeError("boom")])
def test_a_partial_round_is_tried_again_next_time(jobs, answer):
    calls, answers = jobs
    answers["fetch_saturday_duty_doctor"] = answer
    app = _App()
    assert app._fetch_all_duty_info() is False
    assert app._duty_last_fetch_date is None and not app._duty_fetch_worker_running
    answers.clear()
    assert app._fetch_all_duty_info() is True and len(calls) == 8


def test_no_query_outside_the_hospital_or_while_one_is_running(jobs):
    calls, _ = jobs
    app = _App()
    app.val_out_of_hospital = True
    assert app._fetch_all_duty_info() is False
    app.val_out_of_hospital, app._duty_fetch_worker_running = False, True
    assert app._fetch_all_duty_info() is False
    assert not calls and app._duty_fetch_worker_running, "不能清掉別人那一輪的旗標"


# ── 顯示與快取 ──────────────────────────────────────────────────────────────

class _Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def test_the_summary_lines_are_filled_in():
    app = _App()
    app._refresh_duty_summary_text()                    # 畫面還沒建好：什麼都不做
    app.duty_doctor_var = _Var("今日 值班: R1 甲醫師")
    app.duty_vs_var = _Var("當日值班VS: 主治甲")
    app.saturday_duty_doctor_var = _Var("12/26 值班: R2 乙醫師")
    app.saturday_duty_vs_var = _Var("當週值班VS: 主治乙")
    names = [f"duty_row{r}_{part}_var" for r in (1, 2)
             for part in ("prefix", "name", "vs_lbl", "vs_name")]
    for name in names:
        setattr(app, name, _Var())
    app._refresh_duty_summary_text()
    assert [getattr(app, n).value for n in names] == [
        "今日 值班:", "R1 甲醫師", "當日值班VS:", "主治甲",
        "12/26 值班:", "R2 乙醫師", "當週值班VS:", "主治乙"]


def test_the_saved_answer_is_read_from_disk_only_once(monkeypatch):
    reads = []
    monkeypatch.setattr(dq, "load_json_dict", lambda *a, **k: reads.append(a) or {"today_vs": "x"})
    app = _App()
    assert app._duty_cache_mem_ensure() is app._duty_cache_mem_ensure()
    assert len(reads) == 1


def test_each_thread_keeps_its_own_connection():
    mine = dq._get_thread_local_duty_session()
    other = []
    worker = threading.Thread(target=lambda: other.append(dq._get_thread_local_duty_session()))
    worker.start()
    worker.join(10)
    assert dq._get_thread_local_duty_session() is mine and other[0] is not mine


def test_the_module_loads_without_third_party_packages():
    """缺套件的電腦要能先開到自動修復那一步。"""
    code = ("import sys; sys.path.insert(0, 'src'); import cmuh_common.duty_query; "
            "sys.exit(any(m in sys.modules for m in ('requests', 'bs4', 'urllib3')))")
    root = Path(__file__).resolve().parents[1]
    assert subprocess.run([sys.executable, "-c", code], cwd=root, timeout=60).returncode == 0
