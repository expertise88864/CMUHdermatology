"""門診月曆：資料怎麼整理成每一天，以及畫面不會悄悄少掉醫師。"""
import threading
import tkinter as tk
from collections import defaultdict
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from main_window import calendar_grid
from main_window.calendar_grid import CalendarGridMixin
from main_window.calendar_view import CalendarView, Day, Row, share
from main_window.doctor_panel import summary
from main_window.today_sessions import TodaySessions

MONDAY = date(2026, 12, 21)
WEDNESDAY = MONDAY + timedelta(days=2)
THURSDAY = MONDAY + timedelta(days=3)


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
        self._today_sessions = TodaySessions()
        self._thresholds = thresholds or {}
        self._alert_state_lock = threading.Lock()
        self._alert_popup_active = defaultdict(bool)
        self.alert_frequency = defaultdict(int)
        self.stale = set()

    def _stale_doctors(self):
        return self.stale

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
        ("甲", "52", "差 8 人", "alert"), ("乙", "", "休診", "dayoff")]
    assert [(r.name, *r.parts(), r.tag) for r in evening] == [("甲", "40", "", "normal")]


def test_numbers_left_from_last_time_send_nothing(monkeypatch):
    """剛開程式時畫面上是上次留下的人數：不能拿來寄止掛提醒，寄了還會記成「已寄過」，真的達到時反而不寄。"""
    friday, mails = WEDNESDAY + timedelta(days=2), []
    app = _App({"甲": {friday: [_clinic("上午", 58)]}}, {"甲": {(4, "上午"): 55}})
    app.alert_email_recipients, app.status_text, app._dnd_suppressed_count = ["a@example.invalid"], SimpleNamespace(set=lambda _t: None), 0
    app._is_notification_suppressed_now = app._claim_alert_email = lambda *_a: True
    app._has_alert_email_been_sent = lambda _k: False
    app._mark_alert_email_sent = app._release_alert_email_claim = lambda _k: None
    monkeypatch.setattr(calendar_grid, "_stop_alerts_suspended_reason", lambda: None)
    monkeypatch.setattr(calendar_grid, "_send_alert_email_via_smtp", lambda *_a, **_k: mails.append(1) or True)
    monkeypatch.setattr(calendar_grid.threading, "Thread", lambda target, **_k: SimpleNamespace(start=target))
    app.stale = {"甲"}
    app._update_grid_data(MONDAY, _View(), ("本週", "下週"))
    assert mails == [] and not app.alert_frequency
    app.stale = set()
    app._update_grid_data(MONDAY, _View(), ("本週", "下週"))
    assert mails == [1]


def test_past_days_today_and_finished_sessions():
    view = _show({"甲": {WEDNESDAY: [_clinic("上午", 30), _clinic("下午", 31)],
                        MONDAY: [_clinic("上午", 30)]}})
    title, days = view.weeks[0]
    assert title == "本週" and [d.past for d in days] == [True, True, False, False, False, False]
    assert [d.today for d in days] == [False, False, True, False, False, False]
    assert days[2].date_text == "12/23" and days[2].weekday == "週三"
    (finished,), (running,) = days[2].sessions[0], days[2].sessions[1]
    assert finished.parts() == ("", "已結束") and running.parts() == ("31", "")


@pytest.fixture
def today_app(monkeypatch):
    """週三 14:00；甲的早診與午診、乙的分院早診。"""
    monkeypatch.setattr("main_window.today_sessions.date", calendar_grid.date)
    app = _App({"甲": {WEDNESDAY: [_clinic("上午", 30), _clinic("下午", 31)]},
                "乙": {WEDNESDAY: [_clinic("上午", 9, ext_branch="east", is_east_branch=True)]}})
    app._reg64_last_good_total = {("甲", "上午"): (WEDNESDAY, 58), ("甲", "下午"): (WEDNESDAY, 33)}
    return app


def _today_rows(app, session):
    view = _View()
    app._update_grid_data(MONDAY, view, ("本週", "下週"))
    return {row.name: (*row.parts(), row.tag) for row in view.rows(0, 2, session)}


def test_a_clinic_that_runs_late_stays_until_it_really_closes(today_app):
    assert _today_rows(today_app, 0)["甲"] == ("58", "", "session_past")         # 不知道關了沒，只能看時間
    today_app._today_sessions.note("甲", "早上", ended=False)
    assert _today_rows(today_app, 0)["甲"] == ("58", "看診中", "session_running")
    assert [v.session for v in today_app._doctor_visits("甲")] == ["上午", "下午"]
    today_app._today_sessions.note("甲", "早上", ended=True)
    assert _today_rows(today_app, 0)["甲"] == ("58", "結束看診", "session_past")
    assert [v.session for v in today_app._doctor_visits("甲")] == ["下午"]


def test_a_clinic_that_closes_early_is_shown_as_finished(today_app):
    assert _today_rows(today_app, 1)["甲"] == ("31", "", "normal")
    today_app._today_sessions.note("甲", "下午", ended=True)
    assert _today_rows(today_app, 1)["甲"] == ("33", "結束看診", "session_past")


@pytest.mark.parametrize("item, threshold, shown", [
    ({"count": 31}, 0, ("31", "看診中")),
    ({"count": 31, "is_stopped": True}, 0, ("31", "看診中・止掛")),
    ({"count": 55}, 60, ("55", "看診中・將滿")), ({"count": 60}, 60, ("60", "看診中・達門檻")),
    ({"count": "已額滿"}, 0, ("33", "看診中・已額滿")),
    ({"count": "休診"}, 0, ("", "看診中")),
])
def test_a_clinic_that_is_being_seen_says_so_at_once(today_app, item, threshold, shown):
    """使用者 2026-12-24：晚診正在看，總覽卻只寫人數。監看的診間叫過號就寫「看診中」，不必等到時段結束。"""
    today_app.all_doctors_data["甲"][WEDNESDAY][1].update(item)
    today_app._thresholds = {"甲": {(2, "下午"): threshold}} if threshold else {}
    before = _today_rows(today_app, 1)["甲"]
    assert "看診中" not in before[1]
    today_app._today_sessions.note("甲", "下午", ended=False)
    assert _today_rows(today_app, 1)["甲"] == (*shown, "session_running")
    today_app._today_sessions.note("甲", "下午", ended=True)
    assert _today_rows(today_app, 1)["甲"][1] == "結束看診"


def test_only_today_can_be_running(today_app):
    today_app.all_doctors_data["甲"][WEDNESDAY + timedelta(days=1)] = [_clinic("下午", 20)]
    today_app._today_sessions.note("甲", "下午", ended=False)
    view = _View()
    today_app._update_grid_data(MONDAY, view, ("本週", "下週"))
    assert [row.tag for row in view.rows(0, 3, 1)] == ["normal"]


def test_closing_is_remembered_after_a_restart_but_not_until_tomorrow(monkeypatch):
    from main_window import today_sessions
    clock = [1_000_000.0]
    monkeypatch.setattr(today_sessions.time, "time", lambda: clock[0])
    seen = TodaySessions({"101/1": {"doctor": "甲", "session": "早上", "is_ended": True},
                          "103/1": {"doctor": "丙", "session": "早上", "is_ended": True, "last_result": {"status": "本日停診"}},
                          "102/1": {"doctor": "乙", "session": "早上", "is_ended": False}, "壞掉": None})
    assert seen.ended("丙", "上午") is None                  # 停診不是看完了
    assert seen.ended("甲", "上午") is True and seen.ended("乙", "上午") is None
    seen.note("乙", "下午", ended=False)
    assert seen.ended("乙", "下午") is False
    clock[0] += 31 * 60
    assert seen.ended("乙", "下午") is None and seen.ended("甲", "上午") is True   # 還在看的要一直確認，關診了不會再開

    class _Tomorrow(date):
        @classmethod
        def today(cls):
            return date.today() + timedelta(days=1)
    monkeypatch.setattr(today_sessions, "date", _Tomorrow)
    assert seen.ended("甲", "上午") is None


def test_future_weeks_have_neither_past_nor_today():
    view = _show({"甲": {MONDAY: [_clinic("上午", 30)]}}, is_future=True)
    assert not any(d.past or d.today for _title, days in view.weeks for d in days)
    assert view.rows(0, 0, 0)[0].parts() == ("30", "")


def test_a_branch_clinic_shows_the_branch_instead_of_the_room():
    view = _show({"甲": {WEDNESDAY + timedelta(days=1): [_clinic("上午", 9, "1診", ext_branch="tcmc")]}})
    assert view.rows(0, 3, 0)[0].place == "老人醫院"


def test_a_doctor_whose_numbers_are_old_is_marked():
    app, view = _App({"甲": {WEDNESDAY: [_clinic("下午", 31)]}, "乙": {WEDNESDAY: [_clinic("下午", 20)]}}), _View()
    app.stale = {"乙"}
    app._update_grid_data(MONDAY, view, ("本週",))
    assert {row.name: row.old for row in view.rows(0, 2, 1)} == {"甲": False, "乙": True}


def test_all_sessions_of_one_doctor_from_now_on(monkeypatch):
    monkeypatch.setattr(calendar_grid, "_stop_alerts_suspended_reason", lambda: pytest.fail("只是列清單，不可以發提醒"))
    app = _App({"甲": {MONDAY: [_clinic("上午", 30)],
                      WEDNESDAY: [_clinic("上午", 41), _clinic("下午", 60, stopped=True), _clinic("晚上", 12)],
                      MONDAY + timedelta(days=69): [_clinic("上午", 5)],     # 第十週的週日，月曆沒有這一天
                      MONDAY + timedelta(days=68): [_clinic("下午", 7)],
                      MONDAY + timedelta(days=70): [_clinic("上午", 9)]},     # 第十一週
                "乙": {WEDNESDAY: [_clinic("上午", 20)]}}, {"甲": {(2, "下午"): 50}})
    visits = app._doctor_visits("甲")
    assert [(v.date_text, v.session, *v.row.parts()) for v in visits] == [
        ("12/23 週三", "下午", "60", "止掛"), ("12/23 週三", "晚上", "12", ""), ("2/27 週六", "下午", "7", "")]
    assert [v.week for v in visits] == [0, 0, 9]
    assert summary(visits) == "今天起十週 3 節，1 節止掛"
    assert summary([]) == "今天起十週沒有門診"
    assert not app._live_count_samples and not app.alert_frequency


def test_full_and_stopped_clinics_still_show_the_last_number():
    """使用者 2026-12-23：止掛、額滿也要顯示人數；從來沒讀到過才只寫已額滿。"""
    app = _App({"甲": {THURSDAY: [_clinic("上午", "已額滿", last_count=61), _clinic("下午", 0, stopped=True, last_count=58),
                                 _clinic("晚上", "已額滿")],
                      WEDNESDAY: [_clinic("晚上", "已額滿", last_count=40)]}}, {"甲": {(3, "上午"): 50}})
    app._reg64_last_good_total[("甲", "晚上")] = WEDNESDAY, 44            # 今天的診，門診動態的人數比較新
    view = _View()
    app._update_grid_data(MONDAY, view, ("本週",))
    assert [view.rows(0, 3, s)[0].parts() for s in range(3)] == [("61", "已額滿"), ("58", "止掛"), ("", "已額滿")]
    assert view.rows(0, 2, 2)[0].parts() == ("44", "已額滿")
    assert not app.alert_frequency                             # 舊人數只供顯示，不會拿去發止掛提醒
    app._reg64_last_good_total[("甲", "晚上")] = WEDNESDAY - timedelta(days=1), 44      # 程式開著過夜：昨天的不算
    app._update_grid_data(MONDAY, view, ("本週",))
    assert view.rows(0, 2, 2)[0].parts() == ("40", "已額滿")


# ── 畫面 ─────────────────────────────────────────────────────────────
def _texts(view):
    return [view.itemcget(i, "text") for i in view.find_all() if view.type(i) == "text"]


def _draw(tk_root, rows, width=1000, height=640, scale=1.0, doctors=None):
    tk_root.geometry(f"{width}x{height}")
    view = CalendarView(tk_root, scale=scale, doctors=doctors and (lambda: doctors))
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


@pytest.mark.parametrize("width, height", [(1200, 740), (1650, 870)])
def test_every_session_has_the_same_height_and_at_most_four_lines(tk_root, width, height):
    """使用者 2026-12-23：四位就列四位；更多時第四列改成「還有 N 位」，整張表上下左右都要對齊。"""
    layouts = []
    for count, names, more in ((4, 4, []), (5, 3, ["還有 2 位"]), (7, 3, ["還有 4 位"])):
        view = _draw(tk_root, _doctors(count), width, height)
        texts = _texts(view)
        assert sum(t.startswith("醫師") for t in texts) == names * 12
        assert [t for t in texts if t.startswith("還有")] == more * 12
        layouts.append(view._layout)
        view.destroy()
    assert layouts[0] == layouts[1] == layouts[2]            # 人多人少，字級和列高都一樣
    for week in layouts[0].tops:
        sessions = [b - a for a, b in zip(week[1:], week[2:], strict=False)]
        assert sessions == pytest.approx([sessions[0]] * 3)


def test_a_small_screen_gives_the_busy_session_more_lines(tk_root):
    """1024×768：晚上只有兩位、上午五位時，不要晚上空一大塊、上午卻收成「還有 2 位」（使用者 2026-12-30）。"""
    tk_root.geometry("905x590")
    view = CalendarView(tk_root, doctors=lambda: FOURTEEN)
    view.place(x=0, y=0, width=905, height=590)
    tk_root.update_idletasks()
    days = [Day(f"12/{21 + i}", "週一", sessions=(_doctors(5 - i % 2), _doctors(3), _doctors(2))) for i in range(6)]
    past = Day("12/21", "週一", past=True, sessions=(_doctors(9), _doctors(9), _doctors(9)))       # 過去的不畫，也不佔位子
    view.show([("本週", (past, *days[1:])), ("下週", tuple(days))])
    layout = view._layout
    assert layout.rows == ((5, 3, 2), (5, 3, 2)) and not any(t.startswith("還有") for t in _texts(view))
    assert layout.names is not None and layout.names.per_line == len(FOURTEEN)
    for week in layout.tops:
        assert all(b - a >= many * layout.row_h for a, b, many in zip(week[1:], week[2:], layout.rows[0], strict=False))
    assert layout.tops[0][4] < layout.tops[1][0] and layout.tops[1][4] <= 590 + 1


def test_lines_are_shared_fairly_when_they_do_not_reach():
    assert share([5, 3, 2], 12) == (5, 3, 2) and share([0, 0, 0], 12) == (2, 2, 2) and share([20, 1, 1], 12) == (7, 2, 2)
    assert share([7, 6, 2], 12) == (5, 5, 2) and share([5, 5, 5], 3) == (1, 1, 1) and share([5, 5, 5], 0) == (1, 1, 1)


def test_more_lists_only_the_doctors_not_already_shown(tk_root, monkeypatch):
    monkeypatch.setattr("tkinter.Menu.tk_popup", lambda *_a: None)
    view = _draw(tk_root, _doctors(6), 1000, 740)
    view._commands["day0_0_0"](SimpleNamespace(x_root=0, y_root=0))
    menu = view._menu
    assert [menu.entrycget(i, "label").split("　")[0] for i in range(menu.index("end") + 1)] == ["醫師3", "醫師4", "醫師5"]


def test_my_own_clinics_have_a_line_and_are_never_folded_away(tk_root):
    me = ["醫師1"]
    tk_root.geometry("1000x500")
    view = CalendarView(tk_root, mine=lambda: me[0])
    view.place(x=0, y=0, width=1000, height=500)
    tk_root.update_idletasks()
    weeks = [("本週", tuple(Day(f"12/{21 + i}", "週一", sessions=(_doctors(6), (), ())) for i in range(6)))]

    def lined():
        view.show(weeks)
        rows = [i for i in view.find_withtag("day0_0") if view.type(i) == "line" and any(t in view._people for t in view.gettags(i))]
        return {view._people[t] for i in rows for t in view.gettags(i) if t in view._people}

    assert lined() == {"醫師1"}
    me[0] = "醫師5"                                                  # 換人馬上重畫；排在第六位的也要列出來
    assert lined() == {"醫師5"} and _texts(view).count("醫師5") == 6 == _texts(view).count("還有 3 位")
    me[0] = ""
    assert lined() == set() and "醫師5" not in _texts(view)


def test_a_picked_doctor_who_is_not_listed_still_marks_the_cell(tk_root):
    from cmuh_common import ui_theme
    view = _draw(tk_root, _doctors(6), 1000, 740)

    def marked():
        return any(view.itemcget(i, "fill") == ui_theme.PICKED.fill for i in view.find_withtag("day0_0_0"))

    assert not marked()
    view.pick("醫師5")
    assert marked()


def test_four_doctors_always_fit_on_a_1024x768_screen(tk_root):
    factor = tk_root.winfo_fpixels("1i") / 96
    texts = _texts(_draw(tk_root, _doctors(4), round(1000 * factor), round(500 * factor)))
    assert not any(t.startswith("還有") for t in texts)


@pytest.mark.parametrize("last, ink", [
    (Row("最後", "105", "60人", "full"), "STOPPED"), (Row("最後", "105", "55人", "alert", short_of=5), "NEAR"),
    (Row("最後", "105", "60人(止掛)", "full"), "")])
def test_a_hidden_clinic_that_needs_attention_still_warns(tk_root, last, ink):
    """達門檻、快滿的診收在「還有 N 位」裡也看得出來；已經止掛的不必再處理，不用警示色。"""
    view = _draw(tk_root, (*_doctors(8), last), 1000, 400)
    from cmuh_common import ui_theme
    more = [i for i in view.find_all() if view.type(i) == "text" and view.itemcget(i, "text").startswith("還有")]
    colour = getattr(ui_theme, ink).ink if ink else ui_theme.LINK
    assert more and all(view.itemcget(i, "fill") == colour for i in more)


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
    view = _draw(tk_root, _doctors(3))
    before = {d: view.find_withtag(f"day0_{d}") for d in range(6)}
    title, days = view._weeks[0]
    changed = (*days[:3], Day("12/24", "週一", sessions=(_doctors(2), (), ())), *days[4:])
    view.show([(title, changed), view._weeks[1]])
    assert [d for d in range(6) if view.find_withtag(f"day0_{d}") != before[d]] == [3]


def _fills(view, tag):
    return {view.itemcget(i, "fill") for i in view.find_withtag(tag)}


def test_clicking_a_doctor_marks_every_session_and_clicking_again_clears_it(tk_root):
    from cmuh_common import ui_theme
    view = _draw(tk_root, (*_doctors(2), Row("醫師0*", "102", "9人", "normal")), 1600, 1400)
    picks = []
    view._on_pick = lambda doctor: (picks.append(doctor), view.pick(doctor))
    row = view.find_withtag("day0_3_0_0")[-1]
    x0, y0, x1, y1 = view.bbox(row)
    view.event_generate("<Motion>", x=(x0 + x1) // 2, y=(y0 + y1) // 2)
    view.event_generate("<Button-1>", x=(x0 + x1) // 2, y=(y0 + y1) // 2)
    assert picks == ["醫師0"]
    for day in ("day0_0", "day1_5"):
        marked = [ui_theme.PICKED.fill in _fills(view, f"{day}_0_{i}") for i in range(3)]
        assert marked == [True, False, True]        # 自費診（星號）也是同一位醫師
    view.event_generate("<Button-1>", x=(x0 + x1) // 2, y=(y0 + y1) // 2)
    assert picks == ["醫師0", ""]
    view.event_generate("<Leave>")
    _wait(view, 200)
    assert not any(ui_theme.PICKED.fill in _fills(view, f"day{w}_{d}") for w in range(2) for d in range(6))


def test_old_numbers_are_faded_but_a_stopped_clinic_still_stands_out(tk_root):
    from cmuh_common import ui_theme
    view = _draw(tk_root, (Row("甲", "101", "31人", "normal", old=True), Row("乙", "102", "60人(止掛)", "full", old=True),
                           Row("丙", "103", "22人", "normal")), 1600, 1400)
    ink = {view.itemcget(i, "text"): view.itemcget(i, "fill") for i in view.find_all() if view.type(i) == "text"}
    assert (ink["31"], ink["60"], ink["22"]) == (ui_theme.QUIET, ui_theme.STOPPED.ink, ui_theme.INK)


def test_staying_open_all_day_does_not_pile_up_commands(tk_root):
    """每次重畫、點醫師、看「還有幾位」都不可以留下舊的命令或選單。"""
    view = _draw(tk_root, _doctors(12))
    weeks = view._weeks
    view._menu = None

    def once():
        view._draw(everything=True)
        view.pick("醫師0")
        view.pick("")
        title, days = weeks[0]
        view.show([(title, (*days[:3], Day("12/24", "週四", sessions=(_doctors(3), (), ())), *days[4:])), weeks[1]])
        view.show(weeks)
        view._show_hidden(type("E", (), {"x_root": 0, "y_root": 0}), weeks[0][1][3].sessions[0])

    popup, tk.Menu.tk_popup = tk.Menu.tk_popup, lambda *_a: None
    try:
        once()
        counts = len(view._tclCommands or ()), len(view._menu._tclCommands or ()), len(view.children), len(view._commands)
        for _ in range(5):
            once()
    finally:
        tk.Menu.tk_popup = popup
    assert counts == (len(view._tclCommands or ()), len(view._menu._tclCommands or ()), len(view.children),
                      len(view._commands))


def test_only_a_doctor_can_be_clicked(tk_root):
    view = _draw(tk_root, _doctors(2))
    picks = []
    view._on_pick = picks.append
    x0, y0, x1, y1 = view.bbox("day0_3_0_1")
    for x, y, cursor in (((x0 + x1) // 2, (y0 + y1) // 2, "hand2"), (2, 2, "")):
        view.event_generate("<Motion>", x=x, y=y)
        view.event_generate("<Button-1>", x=x, y=y)
        _wait(view, 200)
        assert str(view.master.cget("cursor")) == cursor
    assert picks == ["醫師1"]


@pytest.mark.parametrize("shown, closing, redrawn", [(True, False, 1), (False, False, 0), (True, True, 0)])
def test_new_lights_redraw_the_calendar(shown, closing, redrawn):
    """燈號一更新，月曆上今天的人數與「已結束」就要跟著變。名稱要和月曆實際建立的一致。"""
    from _main_sources import SRC

    from main_window.clinic_tab import ClinicTabMixin
    calls = []

    class _Window(ClinicTabMixin):
        def _schedule_refresh(self):
            calls.append(1)

    window = _Window.__new__(_Window)
    window._shutting_down = closing
    if shown:
        window.summary_calendar = object()
    window._redraw_calendar_after_lights()
    assert len(calls) == redrawn
    assert "self.summary_calendar = " in (SRC / "main_window" / "calendar_grid.py").read_text(encoding="utf-8")


# ── 上方的姓名、小色條、滑鼠指到 ───────────────────────────────────────
FOURTEEN = [f"醫師{i}" for i in range(14)]


def _lit(view):
    from cmuh_common import ui_theme
    return {tag for i in view.find_all() if view.itemcget(i, "fill") == ui_theme.PICKED.fill for tag in view.gettags(i)}


@pytest.mark.parametrize("width, height", [(820, 560), (1000, 590), (1650, 870)])
def test_every_doctor_is_listed_above_the_calendar_inside_the_window(tk_root, width, height):
    factor = tk_root.winfo_fpixels("1i") / 96
    view = _draw(tk_root, _doctors(2), round(width * factor), round(height * factor), doctors=FOURTEEN)
    names = view._layout.names
    assert names is not None and sum(view._layout.rows[0]) >= 6
    for n, name in enumerate(FOURTEEN):
        x0, y0, x1, y1 = view.bbox(f"name{n}")
        assert name in {view.itemcget(i, "text") for i in view.find_withtag(f"name{n}") if view.type(i) == "text"}
        assert 0 <= x0 and x1 <= view.winfo_width() and y1 <= view._layout.tops[0][0] + 1


def test_the_names_give_way_when_the_calendar_would_lose_a_line(tk_root):
    factor = tk_root.winfo_fpixels("1i") / 96
    sizes = [(name, h) for h in range(420, 560, 10) for name in [
        _draw(tk_root, _doctors(4), round(1000 * factor), round(h * factor), doctors=FOURTEEN)._layout]]
    assert all(layout.row_h * 4 <= layout.tops[0][4] - layout.tops[0][1] or layout.names is None for layout, _h in sizes)
    assert sizes[-1][0].names is not None


def test_pointing_at_a_doctor_lights_only_that_doctor_and_redraws_nothing(tk_root):
    view = _draw(tk_root, _doctors(6), 1600, 1000, doctors=FOURTEEN[:6])
    items = view.find_all()
    view._hover("醫師1")
    view._paint(None)
    assert {"name1", "day0_0_0_1", "day1_5_0_1"} <= _lit(view) and "day0_0_0_2" not in _lit(view)
    view.pick("醫師2")
    assert "day0_0_0_2" not in _lit(view)                      # 滑鼠還指著別人
    view._hover("")
    view._paint(None)
    assert {"name2", "day0_0_0_2"} <= _lit(view) and "name1" not in _lit(view)
    view.pick("")
    assert not _lit(view) and view.find_all() == items
    view._hover("醫師5")
    view._paint(None)
    assert "day0_0_0" in _lit(view)                            # 收在「還有 N 位」裡的也看得出來


def _wait(view, ms):
    done = tk.BooleanVar(view)
    view.after(ms, lambda: done.set(True))
    view.wait_variable(done)
    while view._paint_job is not None:              # 忙碌的電腦：分小段的還沒畫完
        view.update()


def _middle(view, tag):
    x0, y0, x1, y1 = view.bbox(tag)
    return {"x": int(x0 + x1) // 2, "y": int(y0 + y1) // 2}


def test_the_row_under_the_pointer_lights_at_once_and_the_rest_follows(tk_root):
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    view.event_generate("<Motion>", **_middle(view, "name1"))
    assert "name1" in _lit(view) and "day0_0_0_1" not in _lit(view)      # 掃過去不會整張表閃
    _wait(view, 120)
    assert {"name1", "day0_0_0_1", "day1_5_0_1"} <= _lit(view)
    view.event_generate("<Leave>")
    _wait(view, 200)
    assert not _lit(view) and str(view.master.cget("cursor")) == ""


def test_a_fast_mouse_never_waits_for_the_whole_group(tk_root, monkeypatch):
    """使用者 2026-12-25：滑鼠移動很快就頓。整組分小段畫，換到別人時前一位的馬上開始熄。"""
    from main_window import calendar_view
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    monkeypatch.setattr(calendar_view, "PAINT_MS", 0)                    # 一次只畫一格
    view._hover("醫師1")
    view._paint(0)
    assert len(view._lit) == 1 < len(view._want) and view._paint_job is not None
    view._paint(None)
    view.event_generate("<Motion>", **_middle(view, "name2"))
    assert "name2" in _lit(view) and view._want == {view.find_withtag("name2")[0]}
    view._paint(None)
    assert view._lit == view._want and "name1" not in _lit(view)
    _wait(view, 200)
    assert {"name2", "day0_0_0_2"} <= _lit(view) and "day0_0_0_1" not in _lit(view)


def test_the_rest_follows_even_while_the_mouse_keeps_moving(tk_root):
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    spot = _middle(view, "name1")
    for step in range(20):                                               # 以前一直動就一直重新計時，永遠不亮
        view.event_generate("<Motion>", x=spot["x"] + step % 2, y=spot["y"])
        _wait(view, 10)
    assert "day0_0_0_1" in _lit(view)


def test_crossing_the_gap_between_two_rows_does_not_blink(tk_root):
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    view.event_generate("<Motion>", **_middle(view, "name1"))
    _wait(view, 120)
    before = _lit(view)
    view._point_at("")
    assert _lit(view) == before and str(view.master.cget("cursor")) == "hand2"
    view._point_at("name1")
    _wait(view, 200)
    assert _lit(view) == before


def test_moving_over_the_calendar_repaints_only_what_changes(tk_root, monkeypatch):
    """月曆本身設定任何東西（包括游標）都會整張重畫，滑鼠會頓；游標要設在外框。"""
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    _wait(view, 120)                                                     # 改大小之後還會再畫一次
    spot, sets, painted = _middle(view, "day0_0_0_1"), [], []
    paint = view.itemconfigure
    monkeypatch.setattr(view, "configure", lambda **kw: sets.append(kw))
    monkeypatch.setattr(view, "itemconfigure", lambda item, **kw: (painted.append(item), paint(item, **kw)))
    for step in range(12):
        view.event_generate("<Motion>", x=spot["x"] + step, y=spot["y"])
    assert str(view.master.cget("cursor")) == "hand2" and str(view.cget("cursor")) == "" and len(painted) == 1
    _wait(view, 120)
    his = [item for cells in view._cells.values() for item, _fill, doctors in cells if "醫師1" in doctors]
    view.event_generate("<Leave>")
    _wait(view, 200)
    assert sets == [] and str(view.master.cget("cursor")) == ""
    assert sorted(painted) == sorted(his * 2)                                 # 只動他的方塊，亮一次、熄一次


def test_a_redraw_under_a_resting_mouse_does_not_leave_the_light_on(tk_root):
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    view.event_generate("<Motion>", **_middle(view, "name1"))
    _wait(view, 120)
    view._draw(everything=True)
    assert "day0_0_0_1" in _lit(view)
    view.event_generate("<Leave>")
    _wait(view, 200)
    assert not _lit(view)


def test_leaving_just_before_a_redraw_gives_the_cursor_back(tk_root):
    view = _draw(tk_root, _doctors(3), 1200, 700, doctors=FOURTEEN[:3])
    view.event_generate("<Motion>", **_middle(view, "name1"))
    view.event_generate("<Leave>")
    view._draw(everything=True)
    _wait(view, 200)
    assert str(view.master.cget("cursor")) == ""


def test_the_names_at_the_top_follow_the_order_the_user_gave():
    from cmuh_common.app_settings import DEFAULT_DOCTOR_SETTINGS
    from main_window.calendar_grid import _DOCTOR_ORDER, in_order
    assert sorted(row["name"] for row in DEFAULT_DOCTOR_SETTINGS) == sorted(_DOCTOR_ORDER)      # 名字寫錯一個字就會跑到最後
    new = [{"name": name, "doc_no": code} for name, code in (
        ("沒有代號", ""), ("數字大", "105999"), ("D大", "D40000"), ("數字小", "100123"), ("D小", "d9000"))]
    assert in_order([*new, *DEFAULT_DOCTOR_SETTINGS]) == [*_DOCTOR_ORDER, "D小", "D大", "數字小", "數字大", "沒有代號"]


def test_a_branch_that_did_not_answer_shows_the_old_count_and_sends_nothing(monkeypatch):
    """分院這次查不到：留著上次的人數、標成舊的，達門檻也不提醒（2026-12-24）。"""
    monkeypatch.setattr(calendar_grid, "_stop_alerts_suspended_reason", lambda: "")
    friday, view = WEDNESDAY + timedelta(days=2), _View()
    app = _App({"甲": {friday: [_clinic("上午", 20), _clinic("下午", 90, ext_branch="huisheng", unconfirmed=True)]}},
               {"甲": {(4, "下午"): 60}})
    app._update_grid_data(MONDAY, view, ("本週",))
    (main,), (branch,) = view.rows(0, 4, 0), view.rows(0, 4, 1)
    assert not main.old and branch.old and branch.parts() == ("90", "達門檻") and branch.place == "惠盛醫院"
    assert not app.alert_frequency
