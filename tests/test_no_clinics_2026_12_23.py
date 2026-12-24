"""醫師目前一個診都沒有開：每個來源都有回答時就是查到了，不能一直標成舊資料、每輪重查三遍。"""
from datetime import date, timedelta
from queue import Queue
from types import SimpleNamespace

import bs4
import pytest
import requests

import main

TODAY = date.today()
EMPTY = "<html><body><table class='schedule'><tr><td class='timeSlot'>上午</td><td class='schBox'></td></tr></table></body></html>" + "。" * 600
CLINIC = {TODAY + timedelta(days=3): [{"session": "上午", "count": 9, "room": "A101診", "is_stopped": False}]}
PAST = {TODAY - timedelta(days=3): [{"session": "上午", "count": 9, "room": "A101診", "is_stopped": False}]}


@pytest.fixture
def ask(monkeypatch):
    def run(page=EMPTY, cached=None, east=None, dayoff=True):
        asked = []

        class Session:
            def get(self, url, **_k):
                asked.append(url)
                if not dayoff and url.endswith("DocNo=dayoff"):
                    raise requests.exceptions.ReadTimeout
                return SimpleNamespace(text=page, encoding="big5", raise_for_status=lambda: None)
        monkeypatch.setattr(main, "time", SimpleNamespace(**{**vars(main.time), "sleep": lambda _s: None}))
        monkeypatch.setattr(main, "requests", requests)
        monkeypatch.setattr(main, "BeautifulSoup", bs4.BeautifulSoup)
        monkeypatch.setattr(main, "_get_thread_local_reg52_session", Session)
        for name, value in {"_cache_get": None, "_cache_set": None, "_parse_cache_get": None, "_source_backoff_allow": (True, 0),
                            "_source_backoff_fail": (30, 1), "_should_fetch_east_district_reg52": east is not None,
                            "_should_fetch_huihe_reg52": False, "_should_fetch_huisheng_reg52": False,
                            "_should_fetch_tcmc_reg52": False}.items():
            monkeypatch.setattr(main, name, lambda *_a, value=value, **_k: value)
        monkeypatch.setattr(main, "_reg52_docno_for_dayoff_table", lambda _no: "dayoff")
        monkeypatch.setattr(main, "_fetch_east_district_reg52_html", lambda *_a: east)
        said: Queue = Queue()
        main.check_appointment_count(said, {"name": "甲乙丙", "doc_no": "D00001", "_cached_appointments": cached})
        data = [m for m in said.queue if isinstance(m, main.UiClinicDataMessage)]
        return data[-1], sum(u.endswith("DocNo=D00001") for u in asked)
    return run


@pytest.mark.parametrize("cached", [None, {}, PAST])
def test_no_clinics_is_an_answer(ask, cached):
    last, asked = ask(cached=cached)
    assert last.data == {} and last.is_live_final and asked == 1


def test_clinics_seen_before_are_kept(ask):
    last, _asked = ask(cached=CLINIC)
    assert last.data == CLINIC and not last.is_live_final


@pytest.mark.parametrize("how", [{"page": "維護中" * 400}, {"east": ""}, {"dayoff": False}])
def test_a_source_that_did_not_answer_is_not_no_clinics(ask, how):
    last, asked = ask(**how)
    assert "error" in last.data and not last.is_live_final and asked == 3
