"""額滿、止掛後仍顯示最後一次讀到的人數（使用者 2026-12-23）。"""
import json
from datetime import date, timedelta

import pytest

from main_window.calendar_view import Row
from main_window.last_counts import LastCounts

DAY = date.today() + timedelta(days=3)


def _clinic(count, session="上午", **extra):
    return {"session": session, "count": count, "ext_branch": None, "is_stopped": False, **extra}


@pytest.mark.parametrize("later", [{"count": "已額滿"}, {"count": "截止"}, {"count": 0, "is_stopped": True}])
def test_the_last_number_is_kept_when_the_hospital_stops_giving_one(later):
    counts = LastCounts()
    counts.fill("1", {DAY: [_clinic(58)]})
    counts.fill("1", {DAY: [_clinic(61)]})
    data = {DAY: [{**_clinic(0), **later}]}
    counts.fill("1", data)
    assert data[DAY][0]["last_count"] == 61


def test_it_survives_a_restart_through_the_saved_counts():
    saved = {DAY: [_clinic("已額滿", last_count=61)]}
    counts = LastCounts()
    counts.fill("1", {day: json.loads(json.dumps(clinics)) for day, clinics in saved.items()})
    fresh = {DAY: [_clinic("已額滿")]}
    counts.fill("1", fresh)
    assert fresh[DAY][0]["last_count"] == 61


def test_a_number_never_moves_to_another_clinic():
    counts = LastCounts()
    counts.fill("1", {DAY: [_clinic(61)]})
    other = {DAY: [_clinic("已額滿", session="下午"), _clinic("已額滿", ext_branch="east")],
             DAY + timedelta(days=7): [_clinic("已額滿")]}
    counts.fill("1", other)
    counts.fill("2", second := {DAY: [_clinic("已額滿")]})
    assert not any("last_count" in c for clinics in (*other.values(), *second.values()) for c in clinics)


def test_no_number_is_made_up_for_a_clinic_without_one():
    counts = LastCounts()
    counts.fill("1", data := {DAY: [_clinic("休診"), _clinic(0, "下午"), _clinic("已額滿", "晚上")]})
    counts.fill("1", {"error": "連不上"})
    assert not any("last_count" in c for c in data[DAY])


def test_the_number_and_the_state_are_shown_side_by_side():
    assert Row("甲", "101", "61人已額滿", "full").parts() == ("61", "已額滿")
    assert Row("甲", "101", "已額滿", "full").parts() == ("", "已額滿")
