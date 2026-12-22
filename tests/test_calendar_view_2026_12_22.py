"""門診月曆：資料怎麼整理成每一天，以及畫面不會悄悄少掉醫師。"""
import threading
from collections import defaultdict
from datetime import date, datetime, timedelta

import pytest

from main_window import calendar_grid
from main_window.calendar_grid import CalendarGridMixin
from main_window.calendar_view import CalendarView, Day, Row

MONDAY = date(2026, 12, 21)
WEDNESDAY = MONDAY + timedelta(days=2)


class _Var:
    def get(self):
        return True


class _View:
    def show(self, weeks):
        self.weeks = weeks

    def rows(self, week, day, session):
        return self.weeks[week][1][day].sessions[session]


class _App(CalendarGridMixin):
    """只有月曆需要的狀態；門檻用一位醫師示範。"""

    def __init__(self, data, thresholds=None):
        self.doctors_list = [{"name": n, "doc_no": n} for n in data]
        self.all_doctors_data = data
        self.show_external_clinics = _Var()
        self._master_schedule_self_paid = {}
        self._master_schedule_by_weekday = {}
        self._live_count_samples = defaultdict(list)
        self._reg64_cache_lock = threading.Lock()
        self._reg64_public_snapshot = {}
        self._reg64_last_good_total = {}
        self._thresholds = thresholds or {}
        self._alert_state_lock = threading.Lock()
        self._alert_popup_active = defaultdict(bool)
        self.alert_frequency = defaultdict(int)

    def _enabled_doctor_threshold_maps(self):
        return self._thresholds


@pytest.fixture(autouse=True)
def _wednesday_afternoon(monkeypatch):
    """固定在週三 14:00；而且不寄信、不跳通知。"""
    class _Date(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 23)

    class _DateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 23, 14, 0)

    monkeypatch.setattr(calendar_grid, "date", _Date)
    monkeypatch.setattr(calendar_grid, "datetime", _DateTime)
    monkeypatch.setattr(calendar_grid, "_stop_alerts_suspended_reason", lambda: "測試中不寄信")


def _clinic(session, count, room="A101診", stopped=False, **extra):
    return {"session": session, "count": count, "room": room, "is_stopped": stopped, **extra}


def _show(data, thresholds=None, **kwargs):
    view = _View()
    _App(data, thresholds)._update_grid_data(MONDAY, view, ("本週", "下週"), **kwargs)
    return view


def test_every_state_is_named_in_words_not_only_in_colour():
    friday = WEDNESDAY + timedelta(days=2)
    view = _show(
        {"甲": {friday: [_clinic("上午", 58), _clinic("下午", 52), _clinic("晚上", 40)]},
         "乙": {friday: [_clinic("上午", 12, "A102診", stopped=True), _clinic("下午", "休診", "218診")]}},
        {"甲": {(4, "上午"): 58, (4, "下午"): 60, (4, "晚上"): 60}})
    morning, afternoon, evening = (view.rows(0, 4, s) for s in range(3))
    assert [(r.name, r.place, *r.parts(), r.tag) for r in morning] == [
        ("甲", "101", "58", "達門檻", "full"), ("乙", "102", "12", "止掛", "full")]
    assert [(r.name, *r.parts(), r.tag) for r in afternoon] == [
        ("甲", "52", "將滿", "alert"), ("乙", "", "休診", "dayoff")]
    assert [(r.name, *r.parts(), r.tag) for r in evening] == [("甲", "40", "", "normal")]


def test_past_days_today_and_finished_sessions():
    view = _show({"甲": {WEDNESDAY: [_clinic("上午", 30), _clinic("下午", 31)],
                        MONDAY: [_clinic("上午", 30)]}})
    title, days = view.weeks[0]
    assert title == "本週" and [d.past for d in days] == [True, True, False, False, False, False]
    assert [d.today for d in days] == [False, False, True, False, False, False]
    assert days[2].date_text == "12/23" and days[2].weekday == "週三"
    (finished,), (running,) = days[2].sessions[0], days[2].sessions[1]
    assert finished.parts() == ("", "已結束") and running.parts() == ("31", "")


def test_future_weeks_have_neither_past_nor_today():
    view = _show({"甲": {MONDAY: [_clinic("上午", 30)]}}, is_future=True)
    assert not any(d.past or d.today for _title, days in view.weeks for d in days)
    assert view.rows(0, 0, 0)[0].parts() == ("30", "")


def test_a_branch_clinic_shows_the_branch_instead_of_the_room():
    view = _show({"甲": {WEDNESDAY + timedelta(days=1): [_clinic("上午", 9, "1診", ext_branch="tcmc")]}})
    assert view.rows(0, 3, 0)[0].place == "老人醫院"


# ── 畫面 ─────────────────────────────────────────────────────────────
def _texts(view):
    return [view.itemcget(i, "text") for i in view.find_all() if view.type(i) == "text"]


def _draw(tk_root, rows, width=1000, height=640, scale=1.0):
    tk_root.geometry(f"{width}x{height}")
    view = CalendarView(tk_root, scale=scale)
    view.place(x=0, y=0, width=width, height=height)
    tk_root.update_idletasks()
    days = tuple(Day(f"12/{21 + i}", "週一", sessions=(rows, (), ())) for i in range(6))
    view.show([("本週", days), ("下週", days)])
    return view


def _doctors(count):
    return tuple(Row(f"醫師{i}", "101", f"{i}人", "normal") for i in range(count))


@pytest.mark.parametrize("count", [0, 1, 4, 5, 9])
@pytest.mark.parametrize("width, height, scale", [(1000, 590, 1.0), (1900, 870, 1.0), (1000, 590, 1.45)])
def test_no_doctor_disappears_without_a_word(tk_root, count, width, height, scale):
    """舊月曆只畫前四位，第五位起直接不見。"""
    texts = _texts(_draw(tk_root, _doctors(count), width, height, scale))
    shown = sum(t.startswith("醫師") for t in texts) // 12
    more = [int(t.split()[1]) for t in texts if t.startswith("還有")]
    assert shown + (more[0] if more else 0) == count
    assert len(more) in (0, 12)


def test_four_doctors_always_fit_on_a_1024x768_screen(tk_root):
    factor = tk_root.winfo_fpixels("1i") / 96
    texts = _texts(_draw(tk_root, _doctors(4), round(1000 * factor), round(500 * factor)))
    assert not any(t.startswith("還有") for t in texts)


def test_a_hidden_full_clinic_still_warns(tk_root):
    rows = (*_doctors(8), Row("最後", "105", "60人(止掛)", "full"))
    view = _draw(tk_root, rows, 1000, 400)
    from cmuh_common import ui_theme
    more = [i for i in view.find_all() if view.type(i) == "text" and view.itemcget(i, "text").startswith("還有")]
    assert more and all(view.itemcget(i, "fill") == ui_theme.STOPPED.ink for i in more)


def test_rows_stay_inside_their_own_cell(tk_root):
    """最擠的情況：窄螢幕、分院、止掛三個字都要塞進一格。"""
    factor = tk_root.winfo_fpixels("1i") / 96
    rows = (Row("張廖年峰", "老人醫院", "58人(止掛)", "full"), Row("王小明*", "東區分院", "58人", "full"))
    view = _draw(tk_root, rows, round(1000 * factor), round(500 * factor))
    for tag in ("day0_0", "day0_1"):
        items = [i for i in view.find_withtag(tag) if view.type(i) == "text"]
        boxes = [view.bbox(i) for i in items]
        for a in range(len(boxes)):
            for b in range(a + 1, len(boxes)):
                (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = boxes[a], boxes[b]
                overlap = min(ax1, bx1) - max(ax0, bx0)
                same_line = min(ay1, by1) - max(ay0, by0) > 6 * factor
                assert not (same_line and overlap > 3), (view.itemcget(items[a], "text"), view.itemcget(items[b], "text"))


def test_only_the_changed_day_is_redrawn(tk_root):
    view = _draw(tk_root, _doctors(2))
    before = {d: view.find_withtag(f"day0_{d}") for d in range(6)}
    title, days = view._weeks[0]
    changed = (*days[:3], Day("12/24", "週一", sessions=(_doctors(3), (), ())), *days[4:])
    view.show([(title, changed), view._weeks[1]])
    assert [d for d in range(6) if view.find_withtag(f"day0_{d}") != before[d]] == [3]
