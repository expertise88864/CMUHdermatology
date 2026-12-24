"""接駁車：從時刻表算下一班、整天時刻、換方向、顏色，和左側欄的那一行。"""
from __future__ import annotations

import itertools
import tkinter as tk
from datetime import date, datetime, time

import pytest

from cmuh_common import shuttle, ui_theme as theme
from main_window import shuttle_page
from main_window.shuttle_page import ShuttlePage
from main_window.sidebar import PAGES, ShuttleLine, Sidebar

LINE = {line.key: line for line in shuttle.LINES}
WAYS = [(line.key, way) for line in shuttle.LINES for way in (line.there, line.back)]
WEDNESDAY, THURSDAY = date(2026, 12, 23), date(2026, 12, 24)


def _at(day, text):
    return datetime.combine(day, time.fromisoformat(text))


def _next(way, now, count=1):
    return [f"{one.at:%m/%d %H:%M}" for one in itertools.islice(shuttle.departures(way, now), count)]


@pytest.mark.parametrize(("key", "way"), WAYS)
def test_every_timetable_is_in_order_and_complete(key, way):
    for text in (way.weekday, way.saturday, way.sunday):
        times = text.split()
        assert times == sorted(set(times)) and all(time.fromisoformat(one) and len(one) == 5 for one in times)
    everything = {*way.weekday.split(), *way.saturday.split(), *way.sunday.split()}
    assert set(way.staff.split()) <= everything
    if way.later:                                   # 有公布各站時間的：每一班、每一站都有，而且愈來愈晚
        assert everything == set(way.later)
        for start in everything:
            stops = shuttle.arrivals(way, _at(WEDNESDAY, start))
            assert len(stops) == len(way.stops) and stops == sorted(set(stops))


@pytest.mark.parametrize(("way", "last"), [(LINE["main"].there, "21:45"), (LINE["main"].back, "22:00")])
def test_the_main_line_matches_the_posted_timetable(way, last):
    """兩端站牌（2026 年 6、8 月的照片）：平日各 58 班、週六各 24 班。"""
    times, saturday = way.weekday.split(), way.saturday.split()
    assert (len(times), times[0], times[-1]) == (58, "07:30", last)
    assert (len(saturday), saturday[0], saturday[-1]) == (24, "07:30", "12:15")
    assert not {"12:30", "13:20"} & set(LINE["main"].there.weekday.split())
    minutes = [int(one[:2]) * 60 + int(one[3:]) for one in times]
    assert max(after - before for before, after in zip(minutes, minutes[1:], strict=False)) <= 30


def test_the_main_line_leaves_from_the_main_hospital_first():
    assert (LINE["main"].there.start, LINE["main"].there.end) == ("總院", "急重症中心")
    assert shuttle.LINES[0] is LINE["main"]


def test_the_next_departures_go_on_to_the_next_day():
    way = LINE["main"].there
    assert _next(way, _at(WEDNESDAY, "21:30"), 2) == ["12/23 21:45", "12/24 07:30"]
    assert _next(way, _at(WEDNESDAY, "21:45").replace(second=50)) == ["12/23 21:45"]          # 開車的那一分鐘還算
    assert _next(way, _at(WEDNESDAY, "21:46")) == ["12/24 07:30"]


def test_public_holidays_have_no_departures_because_nothing_is_announced():
    for key in ("main", "peide"):
        assert _next(LINE[key].there, _at(THURSDAY, "23:00"))[0].startswith("12/26")            # 12/25 行憲紀念日
    assert shuttle.is_holiday(date(2027, 2, 9)) and not shuttle.is_holiday(date(2027, 2, 11))


def test_only_one_line_runs_on_sundays():
    assert [key for key, way in WAYS if way.sunday] == ["peide", "peide"]
    assert _next(LINE["main"].there, _at(date(2026, 12, 27), "09:00")) == ["12/28 07:30"]


def test_the_last_one_and_the_staff_only_ones_are_marked():
    first = next(shuttle.departures(LINE["main"].there, _at(WEDNESDAY, "21:30")))
    assert first.last and not first.staff
    assert next(shuttle.departures(LINE["asia"].there, _at(WEDNESDAY, "07:20"))).staff


def test_a_part_of_a_minute_is_not_promised():
    assert shuttle.minutes_left(_at(WEDNESDAY, "16:50"), _at(WEDNESDAY, "16:45").replace(second=1)) == 4
    assert shuttle.minutes_left(_at(WEDNESDAY, "16:50"), _at(WEDNESDAY, "16:50").replace(second=30)) == 0


def test_colours_change_at_five_and_three_minutes():
    assert [shuttle_page.tone(n) for n in (6, 5, 4, 3, 0)] == [shuttle_page._CALM, shuttle_page._YELLOW, shuttle_page._YELLOW, shuttle_page._RED, shuttle_page._RED]


# ── 畫面 ────────────────────────────────────────────────────────────
@pytest.fixture
def page(tk_root):
    window = tk.Toplevel(tk_root)
    window.geometry("1300x900")
    page = ShuttlePage(window, theme.Fonts(tk_root), lambda: _at(WEDNESDAY, "16:36"))
    page.pack(fill="both", expand=True)
    page.update_idletasks()
    page.show()
    yield page
    window.destroy()


def _words(canvas):
    return [canvas.itemcget(item, "text") for item in canvas.find_all() if canvas.type(item) == "text"]


def _when(page, day, text):
    page._now = lambda: _at(day, text)
    page.choose(page._line)
    return " ".join(_words(page.next))


def test_it_opens_with_the_main_hospital_to_the_emergency_centre(page):
    words = _words(page.next)
    assert "總院 → 急重症中心" in words and "14" in words and "16:50 開" in words
    assert "接著  17:00（24 分後）   17:15   17:25" in words


def test_turning_round_turns_every_line(page):
    page.back.set(True)
    page.choose(page._line)
    assert "急重症中心 → 總院" in _words(page.next) and _words(page.board)[0] == "從"
    assert "臺中監獄大門口" in _words(page.board)


def test_a_click_on_a_line_shows_that_line(page):
    row = page._fonts.px(shuttle_page._ROW)
    page._clicked(type("E", (), {"y": 2 * row + 3}))
    assert page._line is LINE["city"] and "17:55" in _words(page.stops)
    page._clicked(type("E", (), {"y": 3}))                      # 標題列不能點
    assert page._line is LINE["city"]


def test_the_whole_day_can_be_shown_for_other_days(page):
    assert page.kind.get() == 0 and "21" in _words(page.day)
    page.kind.set(5)
    page.show()
    assert "21" not in _words(page.day) and "12" in _words(page.day)
    page.kind.set(6)
    page.show()
    assert _words(page.day) == ["沒有車"]


@pytest.mark.parametrize("day, text, kind", [
    (date(2026, 12, 21), "09:00", 0), (date(2026, 12, 25), "09:00", 0), (date(2026, 12, 18), "23:30", 0),        # 週五最後一班開走後還是平日
    (date(2026, 12, 26), "09:00", 5), (date(2026, 12, 26), "23:00", 5), (date(2026, 12, 27), "09:00", 6)])
def test_the_whole_day_starts_with_what_day_it_is(page, day, text, kind):
    _when(page, day, text)
    assert page.kind.get() == kind


def _faded(page):
    return [page.day.itemcget(i, "fill") for i in page.day.find_all() if page.day.type(i) == "text"].count(shuttle_page._GONE)


def test_a_day_that_is_over_is_faded_but_other_days_are_not(page):
    _when(page, date(2026, 12, 18), "23:30")
    assert _faded(page) == len(page.way(page._line).table(0))
    page.kind.set(5)
    page.show()
    assert _faded(page) == 0
    _when(page, WEDNESDAY, "23:30")                             # 明天也是平日：標出明天第一班，不變淡
    assert _faded(page) == 0


def test_opening_the_page_again_and_midnight_both_go_back_to_today(page, monkeypatch):
    page.kind.set(6)
    page._opened()
    assert page.kind.get() == 0
    page.kind.set(6)
    monkeypatch.setattr(page, "winfo_viewable", lambda: True)
    page._now = lambda: _at(date(2026, 12, 26), "00:00")
    page._tick()
    page._stop()
    assert page.kind.get() == 5


def test_other_situations_are_explained(page):
    assert "明天第一班" in (late := _when(page, WEDNESDAY, "22:30")) and "今天已經開完" in late and "接著  07:40" in late
    holiday = _when(page, date(2026, 12, 25), "10:00")
    assert "國定假日" in holiday and "請先確認" in holiday and "明天  07:30" in holiday
    assert "今天沒有車" in _when(page, date(2026, 12, 27), "10:00")
    assert "開車中" in _when(page, WEDNESDAY, "16:50")
    page._line = LINE["peide"]
    assert "還有 1 小時 39 分" in _when(page, WEDNESDAY, "16:36") and "19:50（3 小時 14 分後，末班）" in _when(page, WEDNESDAY, "16:36")


def test_nothing_runs_in_the_background_while_the_page_is_hidden(page):
    page.pack_forget()
    page.update()
    page._tick()
    assert page._timer == ""


def test_the_line_in_the_side_bar(tk_root):
    line = ShuttleLine(tk_root, theme.Fonts(tk_root), lambda: None, lambda: _at(WEDNESDAY, "16:36"))
    line.arrange(188, False)

    def seen():
        items = [(line.type(i), line.itemcget(i, "text") if line.type(i) == "text" else line.itemcget(i, "fill")) for i in line.find_all()]
        return [v for kind, v in items if kind == "text"], [v for kind, v in items if kind == "polygon"]

    assert seen() == (["往急重症", "14 分"], [])
    for text, colour in (("16:45", shuttle_page._YELLOW), ("16:47", shuttle_page._RED)):
        line._now = lambda text=text: _at(WEDNESDAY, text)
        line.show()
        assert seen()[1] == [colour.fill]
    for day, text, words in ((WEDNESDAY, "22:00", "今天沒車了"), (date(2026, 12, 25), "09:00", "假日請確認"), (date(2026, 12, 27), "09:00", "今天沒有車")):
        line._now = lambda day=day, text=text: _at(day, text)
        line.show()
        assert seen() == (["往急重症", words], [])
    line._point(True)
    assert seen()[1] == [theme.HOVER]
    line.destroy()


@pytest.mark.parametrize("scale", [1.0, 1.25])
def test_the_left_corner_lines_up(tk_root, scale):
    """接駁車、值班、燈號共用同樣的兩條線（使用者 2026-12-24）。"""
    fonts = theme.Fonts(tk_root, scale)
    duty = [tuple(tk.StringVar(tk_root, text) for text in (head, "R3 甲乙丙", "丁戊己庚")) for head in ("今日(12/24 週四) 值班:", "當週(12/26 週六) 值班:")]
    bar = Sidebar(tk_root, fonts, lambda _page: None, duty, tk.StringVar(tk_root, "v1"))
    bar.place(x=0, y=0, height=700)
    tk_root.update()
    starts = {child.winfo_rootx() - bar.winfo_rootx() for child in bar._duty_box.winfo_children()}
    ends = {child.winfo_rootx() + child.winfo_width() - bar.winfo_rootx() for child in bar._duty_box.winfo_children()}
    texts = [i for i in bar.shuttle.find_all() if bar.shuttle.type(i) == "text"]
    assert starts == {bar.shuttle.coords(i)[0] for i in texts} == {bar.lights.coords(i)[0] for i in (bar.light_in, bar.light_out)}
    assert len(starts) == 2 and max(ends) <= bar.winfo_width()
    bar.destroy()


def test_the_order_of_the_pages():
    """使用者定案（2026-12-23）。"""
    assert [page.title for page in PAGES] == ["總覽", "未來週次查詢", "診斷書", "門診動態", "接駁車資訊", "小工具", "縮寫速寫", "休閒模式", "設定"]
