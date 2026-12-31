"""門診動態「大約幾點看完」：開診到現在除以看完的人，不是這台電腦看到的每一位間隔。"""
from datetime import datetime

import pytest

import main_window.clinic_tab as tab
from cmuh_common.clinic_state import minutes_to_finish

NOW = datetime(2026, 12, 31, 10, 0)


def _page(**more):
    return {"light": "12", "waiting": 6, "completed": 12, "open_time": "0830", "is_closed": False, **more}


def test_the_pace_is_the_time_since_opening_over_everybody_seen():
    assert minutes_to_finish("0830", NOW, 12, 6) == pytest.approx(.85 * (42 + 90) / 18 * 6)


@pytest.mark.parametrize(("opened", "now"), [
    ("", NOW), ("9999", NOW), ("830", NOW), ("0958", NOW), ("1330", NOW)])
def test_nothing_is_said_without_an_opening_time_or_in_the_first_minutes(opened, now):
    assert minutes_to_finish(opened, now, 3, 6) is None


def test_a_night_clinic_that_runs_past_midnight():
    late = minutes_to_finish("1730", datetime(2027, 1, 1, 0, 30), 60, 2)
    assert late == pytest.approx(.85 * (42 + 420) / 66 * 2)


@pytest.mark.parametrize("opened", ["0830", "1330"])
def test_after_midnight_a_day_clinic_has_not_opened_yet(opened):
    assert minutes_to_finish(opened, datetime(2027, 1, 1, 1, 0), 12, 6) is None


def test_one_patient_never_counts_as_less_than_a_minute_or_more_than_fifteen():
    assert minutes_to_finish("0830", NOW, 500, 10) == pytest.approx(8.5)
    assert minutes_to_finish("0830", NOW, 0, 10) == pytest.approx(127.5)


def test_what_the_clinic_page_shows():
    assert tab._time_left(_page(), NOW, "9.0") == "37分"
    assert tab._time_left(_page(waiting=30), NOW, "9.0") == "3.1時"
    assert tab._time_left(_page(waiting=0), NOW, "9.0") == "0分"


@pytest.mark.parametrize("more", [{"light": "0"}, {"light": "--"}, {"open_time": ""}, {"open_time": "0957"}])
def test_before_it_can_be_measured_the_doctors_usual_pace_is_used(more):
    assert tab._time_left(_page(**more), NOW, "5.0") == "30分"
    for unknown in ("-", "", "0"):
        assert tab._time_left(_page(**more), NOW, unknown) == "-"


def test_an_old_page_is_read_at_its_own_time():
    old = _page(saved_at="2026-12-31T09:30:00", from_cache=True)
    assert tab._time_left(old, NOW, "9.0") == f"{.85 * (42 + 60) / 18 * 6:.0f}分"


def test_the_opening_time_is_read_from_the_page(monkeypatch):
    html = ("<html>醫師：王小明 應診時間：0830~1200 診間目前燈號：3<table bgcolor='#fffff0'>"
            "<tr><td>1</td><td bgcolor='#FFBBBB'>完成</td></tr><tr><td>5</td><td>已報到</td></tr></table></html>")

    class Page(tab.ClinicTabMixin):
        def _reg64_get_html(self, _url):
            return html
    found = Page()._read_clinic_lights("101", "1")
    assert (found["open_time"], found["waiting"], found["completed"]) == ("0830", 1, 1)
