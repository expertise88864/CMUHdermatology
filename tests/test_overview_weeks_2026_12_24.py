"""總覽的週次按鈕：放得下、會自己回本週，看未來週次時本週的止掛提醒照常（使用者 2026-12-24）。"""
import tkinter as tk
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.doctor_directory import HOME
from main_window import calendar_grid
from main_window.calendar_grid import BACK_AFTER_MIN, CalendarGridMixin
from main_window.shell import ShellMixin
from main_window.sidebar import PAGES
from main_window.week_choice import STARTS, WeekChoice, titles

MONDAY = date(2026, 12, 21)


# ── 按鈕 ─────────────────────────────────────────────────────────────
@pytest.fixture
def choice(tk_root):
    ui_widgets.install(tk_root)
    chosen = []
    made = WeekChoice(tk_root, theme.Fonts(tk_root), chosen.append)
    made.chosen = chosen
    yield made
    made.destroy()


def _texts(choice):
    return [str(b.cget("text")) for b in choice._buttons]


def test_a_wide_window_shows_the_dates_of_every_choice(choice):
    choice.fit(5000, MONDAY)
    assert _texts(choice) == ["本週・下週　12/21–1/2", "2–3 週後　1/4–1/16", "4–5 週後　1/18–1/30",
                              "6–7 週後　2/1–2/13", "8–9 週後　2/15–2/27"]


def test_the_choices_get_shorter_until_they_fit(choice):
    choice.choose(4)
    seen = []
    for room in range(1600, 200, -20):
        choice.fit(room, MONDAY)
        width = sum(b.winfo_reqwidth() for b in choice._buttons) + 40
        texts = _texts(choice)
        assert width <= room or texts == ["本週・下週", "2–3 週", "4–5 週", "6–7 週", "8–9 週"]
        if texts not in seen:
            seen.append(texts)
    assert len(seen) == 4                                   # 全部日期 → 只有選到的 → 縮短 → 沒有日期
    assert seen[1][2] == "4–5 週後　1/18–1/30" and seen[1][1] == "2–3 週後"


def test_a_new_week_changes_the_dates(choice):
    choice.fit(5000, MONDAY)
    choice.fit(5000, MONDAY + timedelta(weeks=1))
    assert _texts(choice)[0] == "本週・下週　12/28–1/9"


def test_clicking_a_choice_reports_its_first_week(choice):
    for button in choice._buttons:
        button.invoke()
    assert tuple(choice.chosen) == STARTS
    assert choice.start == 8 and titles(0) == ("本週", "下週") and titles(8) == ("8 週後", "9 週後")


# ── 換週、回本週 ─────────────────────────────────────────────────────
class _Calendar:
    def __init__(self, shown=False):
        self.shown = shown

    def pack(self, **_kw):
        self.shown = True

    def pack_forget(self):
        self.shown = False


class _Weeks(CalendarGridMixin):
    def __init__(self, clock):
        self.week_choice = SimpleNamespace(start=0)
        self.week_choice.choose = lambda start: setattr(self.week_choice, "start", start)
        self.summary_calendar, self.future_calendar = _Calendar(True), _Calendar()
        self.jobs, self.filled = [], []
        self.root = SimpleNamespace(after=lambda ms, call: self.jobs.append((clock[0] + ms / 1000, call)) or len(self.jobs))
        self._weeks_job, self._weeks_touched, self._clock = None, 0.0, clock

    def _update_grid_data(self, monday, view, names, is_future=False):
        self.filled.append((monday, view, names, is_future))

    def run_until(self, moment):
        while self.jobs and self.jobs[0][0] <= moment:
            self._clock[0], call = self.jobs.pop(0)
            call()
        self._clock[0] = moment


@pytest.fixture
def weeks(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(calendar_grid, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    return _Weeks(clock)


def _later(weeks):
    return weeks.week_choice.start, weeks.summary_calendar.shown, weeks.future_calendar.shown


def test_a_later_week_replaces_the_calendar_and_never_alerts(weeks):
    weeks._show_weeks(4)
    assert _later(weeks) == (4, False, True)
    (monday, view, names, is_future), = weeks.filled
    today = date.today()
    assert monday == today - timedelta(days=today.weekday()) + timedelta(weeks=4)
    assert view is weeks.future_calendar and names == ("4 週後", "5 週後") and is_future
    weeks._show_weeks(0)
    assert _later(weeks) == (0, True, False) and len(weeks.filled) == 1


def test_it_returns_to_this_week_when_left_alone(weeks):
    weeks._show_weeks(2)
    weeks.run_until(1000 + BACK_AFTER_MIN * 60 - 1)
    assert weeks.week_choice.start == 2
    weeks.run_until(1000 + BACK_AFTER_MIN * 60 + 1)
    assert _later(weeks) == (0, True, False) and not weeks.jobs


def test_using_the_calendar_starts_the_wait_again(weeks):
    weeks._show_weeks(2)
    weeks.run_until(1000 + 600)
    weeks._touch_weeks()
    weeks.run_until(1000 + BACK_AFTER_MIN * 60 + 5)
    assert weeks.week_choice.start == 2 and len(weeks.jobs) == 1
    weeks.run_until(1000 + 600 + BACK_AFTER_MIN * 60 + 5)
    assert weeks.week_choice.start == 0


def test_going_back_and_forth_keeps_a_single_timer(weeks):
    for start in (2, 0, 4, 6):
        weeks._show_weeks(start)
    assert len(weeks.jobs) == 1


# ── 換頁 ─────────────────────────────────────────────────────────────
class _Frame(ShellMixin):
    def __init__(self, root):
        self.root, self.ui_font_scale, self.lazy_tabs, self.doctors_list = root, 1.0, {}, []
        self.app_version_text, self.last_refresh_text = tk.StringVar(root), tk.StringVar(root)
        self.shown_department, self._picked_doctor = HOME, ""

    def _show_weeks(self, start):
        self.week_choice.choose(start)

    def _refresh_duty_summary_text(self): ...
    def open_clock_account_dialog(self, _event=None): ...
    def _schedule_refresh(self): ...
    def _trigger_refresh(self, is_manual=False, specific_doctors=None): ...


def test_another_page_or_a_second_click_returns_to_this_week(tk_root):
    window = tk.Toplevel(tk_root)
    window.geometry("1100x700+0+0")
    app = _Frame(window)
    app._create_window_frame()
    for page in PAGES:
        app._register_lazy_tab(page.title, lambda frame: None)
    window.update()
    app._on_tab_changed(None)
    assert app.week_choice.winfo_manager()
    app._show_weeks(4)
    app._open_page("總覽")
    assert app.week_choice.start == 0
    app._show_weeks(4)
    app._open_page("設定")
    app._on_tab_changed(None)
    assert app.week_choice.start == 0 and not app.week_choice.winfo_manager()
    window.destroy()
