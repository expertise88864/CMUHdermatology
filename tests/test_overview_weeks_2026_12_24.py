"""總覽的週次按鈕：放得下、會自己回本週，看未來週次時本週的止掛提醒照常（使用者 2026-12-24）。"""
import tkinter as tk
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.doctor_directory import HOME
from cmuh_common.platform_win import MonitorRect
from main_window import calendar_grid
from main_window.calendar_grid import BACK_AFTER_MIN, CalendarGridMixin
from main_window.shell import ShellMixin
from main_window.sidebar import PAGES
from main_window.calendar_view import CalendarView, Day, Row
from main_window.window_memory import smallest_size
from main_window.week_choice import STARTS, WeekChoice, first_week, titles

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
    choice.fit([5000], MONDAY)
    assert _texts(choice) == ["本週・下週　12/21–1/2", "2–3 週後　1/4–1/16", "4–5 週後　1/18–1/30",
                              "6–7 週後　2/1–2/13", "8–9 週後　2/15–2/27"]


def test_the_choices_get_shorter_until_they_fit(choice):
    choice.choose(4)
    seen = []
    for room in range(1600, 200, -20):
        choice.fit([room], MONDAY)
        width = sum(b.winfo_reqwidth() for b in choice._buttons)
        texts = _texts(choice)
        assert width <= room or texts == ["本週", "2–3", "4–5", "6–7", "8–9"]
        if texts not in seen:
            seen.append(texts)
    assert len(seen) == 5                                   # 全部日期 → 只有選到的 → 縮短 → 沒有日期 → 沒有「週」
    assert seen[1][2] == "4–5 週後　1/18–1/30" and seen[1][1] == "2–3 週後"


def test_a_new_week_changes_the_dates(choice):
    choice.fit([5000], MONDAY)
    choice.fit([5000], MONDAY + timedelta(weeks=1))
    assert _texts(choice)[0] == "本週・下週　12/28–1/9"


def test_clicking_a_choice_reports_its_first_week(choice):
    for button in choice._buttons:
        button.invoke()
    assert tuple(choice.chosen) == STARTS
    assert choice.start == 8 and titles(0) == ("本週", "下週") and titles(8) == ("8 週後", "9 週後")


# ── 日期列 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("scale", [1.0, 2.0])
@pytest.mark.parametrize("width, height, today", [(520, 560, False), (600, 560, False), (690, 560, False),
                                                  (920, 560, True), (1680, 860, True)])
def test_dates_never_run_into_each_other(tk_root, width, height, today, scale):
    width, height = int(width * scale), int(height * scale)
    window = tk.Toplevel(tk_root)
    window.maxsize(4000, 3000)                      # 測試機的螢幕只有 1024×768，不放開就會被縮小
    window.geometry(f"{width}x{height}+0+0")
    view = CalendarView(window, scale=scale)
    view.pack(fill="both", expand=True)
    window.update()
    days = [Day(f"12/{23 + i}", f"週{n}", today=i == 3) for i, n in enumerate("一二三四五六")]
    view.show([("本週", days), ("下週", days)])
    window.update()
    texts = [i for i in view.find_all() if view.type(i) == "text"]
    dates = [i for i in texts if view.itemcget(i, "text").startswith("12/")]
    assert len(dates) == 12 and any(view.itemcget(i, "text") == "今天" for i in texts) is today
    for item in texts:
        x0, y0, x1, y1 = view.bbox(item)
        assert x1 <= width and not [o for o in texts if o != item and view.bbox(o)[0] < x1 - 1 and x0 < view.bbox(o)[2] - 1
                                    and view.bbox(o)[1] < y1 - 1 and y0 < view.bbox(o)[3] - 1], view.itemcget(item, "text")
    window.destroy()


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


def _today(monkeypatch, day):
    monkeypatch.setattr(calendar_grid, "date", type("Day", (date,), {"today": classmethod(lambda cls: day)}))


@pytest.fixture
def weeks(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(calendar_grid, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    _today(monkeypatch, date(2026, 12, 23))
    return _Weeks(clock)


def _later(weeks):
    return weeks.week_choice.start, weeks.summary_calendar.shown, weeks.future_calendar.shown


def test_a_later_week_replaces_the_calendar_and_never_alerts(weeks):
    weeks._show_weeks(4)
    assert _later(weeks) == (4, False, True)
    (monday, view, names, is_future), = weeks.filled
    assert monday == date(2027, 1, 18)
    assert view is weeks.future_calendar and names == ("4 週後", "5 週後") and is_future
    weeks._show_weeks(0)
    assert _later(weeks) == (0, True, False) and len(weeks.filled) == 1


def test_a_sunday_starts_with_the_coming_week(weeks, monkeypatch, choice):
    """週日這一週的診都看完了，上半頁不留一整週的空白（使用者 2026-12-27）。"""
    _today(monkeypatch, date(2026, 12, 27))
    weeks._clinics_updated = weeks._fit_weeks = weeks._scan_future_stop_signup_alerts = lambda: None
    weeks.refresh_all_calendars()
    weeks._show_weeks(8)
    assert [(m, n) for m, _v, n, _f in weeks.filled] == [(date(2026, 12, 28), ("下週", "2 週後")),
                                                        (date(2027, 2, 22), ("9 週後", "10 週後"))]
    choice.fit([5000], *first_week(date(2026, 12, 27)))
    assert _texts(choice)[:2] == ["下週・2 週後　12/28–1/9", "3–4 週後　1/11–1/23"]
    choice.fit([1], *first_week(date(2026, 12, 27)))
    assert _texts(choice)[:2] == ["下週", "3–4"]
    choice.fit([5000], *first_week(date(2026, 12, 28)))            # 過了半夜，同一個週一變回本週
    assert _texts(choice)[0] == "本週・下週　12/28–1/9"
    assert first_week(date(2026, 12, 26)) == (MONDAY, 0) and first_week(date(2026, 12, 21)) == (MONDAY, 0)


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


@pytest.mark.parametrize("width", [640, 700, 800, 1024, 1366])
def test_every_choice_is_visible_beside_a_long_status(tk_root, width):
    """視窗縮到最小、右邊又有好幾家分院沒回應時，按鈕也不能被擠掉（window_memory.SMALLEST）。"""
    window = tk.Toplevel(tk_root)
    ui_widgets.install(window)
    window.geometry(f"{width}x700+0+0")
    app = _Frame(window)
    app._create_window_frame()
    app._show_header_for("總覽")
    app._write_data_time("22:39 更新　8 位醫師還是舊資料　惠盛醫院、惠和醫院這次查不到", theme.NEAR.ink)
    for start in STARTS:
        app._show_weeks(start)
        window.update()
        last = app.week_choice._buttons[-1]
        assert last.winfo_width() >= last.winfo_reqwidth(), (start, _texts(app.week_choice))
        assert last.winfo_rootx() + last.winfo_width() <= app._data_time.winfo_rootx()
        assert app._data_time.winfo_width() >= app._data_time.winfo_reqwidth()
        assert str(app._data_time.cget("text")).startswith("22:39")
    window.destroy()


@pytest.mark.parametrize("scale, screen, smallest", [
    (1.0, (1920, 1080), (640, 400)), (2.0, (3840, 2160), (1280, 800)), (1.96, (1366, 768), (1229, 645)),
    (1.45, (1024, 768), (921, 580))])
def test_the_calendar_is_readable_in_the_smallest_window(tk_root, scale, screen, smallest):
    """放大 200% 的螢幕上，640 像素只有一半的字放得下；小螢幕上也要留位置給視窗的框和工作列。"""
    window = tk.Toplevel(tk_root)
    app = _Frame(window)
    app.ui_font_scale = scale
    app._create_window_frame()
    assert smallest_size(scale, [MonitorRect(0, 0, *screen)]) == smallest
    window.maxsize(3000, 3000)
    page = tk.Frame(app.notebook)
    app.notebook.add(page, text="總覽")
    view = CalendarView(page, scale=scale)
    view.pack(fill="both", expand=True)
    app._show_header_for("總覽")
    window.geometry(f"{smallest[0]}x{smallest[1]}+0+0")
    window.update()
    rows = tuple(Row(name, "101", "52", "normal") for name in ("林書宇", "陳怡安", "張以恩", "吳承翰"))
    days = [Day(f"12/{23 + i}", f"週{n}", today=i == 3, sessions=(rows,) * 3) for i, n in enumerate("一二三四五六")]
    view.show([("本週", days), ("下週", days)])
    window.update()
    texts = [view.bbox(i) for i in view.find_all() if view.type(i) == "text"]
    assert len(texts) >= 68 and max(box[3] for box in texts) <= view.winfo_height() + 2
    for n, a in enumerate(texts):
        assert not [b for b in texts[n + 1:] if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 3 and b[1] < a[3] - 3]
    window.destroy()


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
