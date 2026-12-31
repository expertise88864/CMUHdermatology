"""接駁車：從時刻表算下一班、整天時刻、換方向、顏色，和左側欄的那一行。"""
from __future__ import annotations

import inspect
import itertools
import tkinter as tk
from datetime import date, datetime, time, timedelta
from tkinter import ttk

import pytest

from cmuh_common import shuttle, ui_theme as theme
from main_window import shuttle_map, shuttle_page
from main_window.shuttle_page import ShuttlePage
from main_window.hotkey_status import HotkeyStatus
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


def test_a_public_holiday_runs_like_any_other_day_of_the_week():
    """國定假日照常開診（使用者 2026-12-25）：12/25 週五行憲紀念日、2027/1/1 週五元旦都照平日。"""
    for _key, way in WAYS:
        assert way.times(date(2026, 12, 25)) == way.times(date(2027, 1, 1)) == way.times(THURSDAY) == way.weekday.split()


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
@pytest.fixture(autouse=True)
def _in_sight(monkeypatch):
    """同時在跑的別的測試會開視窗；真的蓋住時會怎樣在 `test_lighter_screen_2026_12_31.py`。"""
    monkeypatch.setattr("main_window.shuttle_map.covered", lambda _widget: False)
    monkeypatch.setattr("main_window.shuttle_page.covered", lambda _widget: False)


@pytest.fixture
def page(tk_root):
    window = tk.Toplevel(tk_root)
    window.geometry("1300x900")
    page = ShuttlePage(window, theme.Fonts(tk_root), lambda: _at(WEDNESDAY, "16:36"))
    page.pack(fill="both", expand=True)
    page.update_idletasks()
    page.show()
    page.show()                                         # 第一次只先畫左邊，右邊稍後才畫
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
    assert "接著  17:00   17:15   17:25" in words


def test_turning_round_turns_every_line(page):
    page.back.set(True)
    page.choose(page._line)
    assert "急重症中心 → 總院" in _words(page.next) and _words(page.board)[0] == "從"
    assert "臺中監獄大門口" in _words(page.board)


def _row(page, key):
    n, tall = [line.key for line in shuttle.LINES].index(key), page._fonts.px(page._row())
    return int(page.board.cget("height")) - tall * (len(shuttle.LINES) - n) + 5


def test_a_click_on_a_line_shows_that_line(page):
    page._clicked(type("E", (), {"y": _row(page, "city")}))
    assert page._line is LINE["city"] and "17:55" in _words(page.stops)
    page._clicked(type("E", (), {"y": 3}))                      # 標題列不能點
    assert page._line is LINE["city"]


def _sign(page, key):
    x0, y0, x1, y1 = page.map._boxes[key]
    return (x0 + x1) / 2, (y0 + y1) / 2


@pytest.mark.parametrize("back", [False, True])
def test_a_click_on_the_map_shows_that_line(page, back):
    page.back.set(back)
    page.choose(page._line)
    for line in shuttle.LINES:
        x, y = _sign(page, line.key)
        page.map._clicked(type("E", (), {"x": x, "y": y}))
        assert page._line is line and page.map._chosen == line.key
    page.map._clicked(type("E", (), {"x": 1, "y": 1}))          # 空白處不會換路線
    assert page._line is shuttle.LINES[-1]


def test_the_map_and_the_list_light_up_together(page):
    paper = lambda key: page.board.itemcget(page._rows[key][0], "fill")
    page._point("asia")
    assert page.map._over == "asia" and paper("asia") == theme.HOVER and paper("main") == theme.KEY
    page._point("")
    assert not page.map._over and paper("asia") == theme.SURFACE


def test_the_arrow_keys_go_through_the_lines(page):
    page._step(1)
    assert page._line is shuttle.LINES[1]
    page._step(-1)
    page._step(-1)
    assert page._line is shuttle.LINES[-1]


def test_the_countdown_is_top_left_and_the_map_on_the_right(page):
    page.update()
    assert page.next.winfo_rootx() < page.map.winfo_rootx() and page.next.winfo_rooty() <= page.map.winfo_rooty() + 2
    page.winfo_toplevel().geometry("820x900")                   # 窄的時候倒數在上面
    page.update()
    assert page.next.winfo_rooty() < page.map.winfo_rooty()


@pytest.mark.parametrize(("size", "scale"), [("1700x800", 1.125), ("1150x570", 1.0), ("1070x820", 1.0), ("1700x1100", 1.0), ("2200x1100", 1.5)])
def test_the_last_line_is_not_cut_off(tk_root, size, scale):
    """2026-12-24 使用者回報：1920×1080 的螢幕，清單最後一列只看得到一點點。"""
    window = tk.Toplevel(tk_root)
    window.overrideredirect(True)                   # 有外框的視窗不能比螢幕大；自動檢查的螢幕只有 1024×768
    window.geometry(size)
    page = ShuttlePage(window, theme.Fonts(tk_root, scale), lambda: _at(WEDNESDAY, "16:36"))
    page.pack(fill="both", expand=True)
    window.update()
    window.update()
    assert f"{window.winfo_width()}x{window.winfo_height()}" == size
    area = page.winfo_children()[0]
    assert area.body.winfo_height() <= area._canvas.winfo_height()
    bottom = max(page.board.bbox("all")[3], page.day.bbox("all")[3] - page.day.winfo_height() + page.board.winfo_height())
    assert bottom <= page.board.winfo_height() + 1
    window.destroy()


@pytest.mark.parametrize(("day", "text"), [(date(2026, 12, 25), "10:00"), (date(2026, 12, 24), "18:11"), (date(2026, 12, 24), "10:20")])
@pytest.mark.parametrize("size", ["972x820", "1070x820", "1500x900"])
def test_words_never_lie_on_top_of_each_other(tk_root, size, day, text):
    window = tk.Toplevel(tk_root)
    window.geometry(size)
    page = ShuttlePage(window, theme.Fonts(tk_root), lambda: _at(day, text))
    page.pack(fill="both", expand=True)
    window.update()
    window.update()
    for line, back in itertools.product(shuttle.LINES, (False, True)):
        page.back.set(back)
        page.choose(line)
        for canvas in (page.next, page.stops, page.board):
            boxes = [(canvas.bbox(item), canvas.itemcget(item, "text")) for item in canvas.find_all() if canvas.type(item) == "text"]
            for (one, said), (other, also) in itertools.combinations([box for box in boxes if box[1]], 2):
                across = min(one[2], other[2]) - max(one[0], other[0])
                down = min(one[3], other[3]) - max(one[1], other[1])
                assert across <= 2 or down <= 6, (line.key, back, said, also)      # 字框上下本來就留白
    window.destroy()


@pytest.mark.parametrize(("stop", "words"), [
    ("國際醫療教研服務中心", "國際醫療教研\n服務中心"), ("急重症大樓門口", "急重症大樓\n門口"), ("復健長照／產後護理", "復健長照／\n產後護理"), ("太原火車站", "太原\n火車站")])
def test_long_stops_break_between_words(stop, words):
    assert shuttle_page.two_lines(stop) == words


# ── 路線圖 ──────────────────────────────────────────────────────────
def _crosses(a, b, box):
    """線段 a–b 有沒有經過這個方框。"""
    steps = [(a[0] + (b[0] - a[0]) * n / 60, a[1] + (b[1] - a[1]) * n / 60) for n in range(61)]
    return any(box[0] < x < box[2] and box[1] < y < box[3] for x, y in steps)


@pytest.mark.parametrize(("key", "way"), WAYS)
def test_each_route_passes_its_buildings_in_order_without_covering_a_name(key, way):
    path = shuttle_map.route(LINE[key], way)
    stops = shuttle_map.buildings(way)
    wanted = stops if way is LINE[key].there else stops[::-1]
    at = [path.index(shuttle_map._CAMPUS[name][0]) for name in wanted]
    assert stops and at == sorted(at)
    assert key == "main" or path[-1] == shuttle_map._PLACES[key][1]
    for before, after in itertools.pairwise(path):
        across, down = abs(before[0] - after[0]), abs(before[1] - after[1])
        assert not across or not down or across == down          # 只有直線、橫線和斜 45 度
        for (x, y), name in shuttle_map._CAMPUS.values():
            assert not name or not _crosses(before, after, (x + 14, y - 26, x + 13 + 14 * len(name), y - 10)), name


def test_the_dot_goes_along_the_line_and_starts_again():
    trip = shuttle_map._Trip([0, 0, 30, 0, 30, 10], 4)
    assert trip.at(0) == (0, 0) and trip.at(2) == pytest.approx((20, 0)) and trip.at(4) == trip.at(4.5) == (30, 10)
    assert trip.at(4 + shuttle_map._REST) == pytest.approx((0, 0))
    far = [trip.at(n / 10) for n in range(41)]
    assert far == sorted(far)


def _dot(chart):
    return pytest.approx(tuple(chart.coords("bus")), abs=3)


@pytest.mark.parametrize("back", [False, True])
def test_the_dot_leaves_from_where_people_get_on_and_rests_when_the_page_is_hidden(tk_root, monkeypatch, back):
    clock = [100.0]
    monkeypatch.setattr(shuttle_map.time, "monotonic", lambda: clock[0])
    window = tk.Toplevel(tk_root)
    window.geometry("640x420")
    chart = shuttle_map.RouteMap(window, theme.Fonts(tk_root, 1.0), lambda _line: None, lambda _key: None)
    chart.pack(fill="both", expand=True)
    window.update()
    line = LINE["city"]
    way = line.back if back else line.there
    signs = [shuttle_map.Sign(line, way, "4 分", theme.NORMAL, True)]
    chart.show(signs, "city")
    ends = [chart._at(point) for point in (shuttle_map.route(line, way)[0], shuttle_map._PLACES["city"][1])]
    start, end = reversed(ends) if back else ends
    assert start == _dot(chart) and chart._timer
    clock[0] += 7.4 if len(shuttle_map.route(line, way)) > 6 else 5.4
    chart.show(signs, "city")                                   # 每分鐘重畫：不會跳回起點
    assert end == _dot(chart)
    chart.pack_forget()
    window.update()
    assert not chart._timer
    chart.pack(fill="both", expand=True)
    window.update()
    assert chart._timer
    window.destroy()


def test_a_bus_on_the_way_is_placed_by_the_timetable():
    main, city = LINE["main"].there, LINE["city"].there
    start = _at(WEDNESDAY, "16:50")
    assert shuttle.on_the_way(main, start) == (start, 0.0, main.ride)
    half = shuttle.on_the_way(main, start + timedelta(minutes=main.ride / 2))
    assert half and half.part == pytest.approx(0.5) and half.left == main.ride // 2
    assert shuttle.on_the_way(main, start + timedelta(minutes=main.ride)) is None       # 到了
    assert shuttle.on_the_way(main, _at(WEDNESDAY, "06:00")) is None
    assert shuttle.on_the_way(main, _at(date(2026, 12, 25), "16:51")) is not None       # 國定假日也開車
    ride = shuttle.on_the_way(city, _at(WEDNESDAY, "07:35"))                            # 院方有公布每一站的時間
    assert ride and ride.part == pytest.approx(0.25) and ride.left == 35


def test_every_way_has_a_ride_time():
    for _key, way in WAYS:
        assert way.later or 0 < way.ride <= 60


def test_the_stops_line_only_moves_while_a_bus_is_on_the_way(page):
    """使用者 2026-12-24：告示牌下面不要一直動；車開走以後才照推估的車程慢慢走。"""
    page.choose(LINE["main"])
    _when(page, WEDNESDAY, "16:45")
    assert "開的車" not in " ".join(_words(page.stops)) and page.stops.itemcget("ride", "state") == "hidden"
    half = _at(WEDNESDAY, "16:50") + timedelta(minutes=LINE["main"].there.ride / 2)
    _when(page, WEDNESDAY, f"{half:%H:%M}")
    assert "16:50 開的車，約 2 分後到" in _words(page.stops)
    start, end, y = page._ride
    assert page.stops.itemcget("ride", "state") == "normal" and page.stops.coords("ride") == pytest.approx([(start + end) / 2, y], abs=2)


def test_the_dot_runs_also_when_windows_animations_are_off(tk_root):
    """2026-12-24 使用者回報：院內電腦關了動畫效果，圓點就不見了。"""
    source = inspect.getsource(shuttle_map)
    assert "SystemParametersInfo" not in source
    window = tk.Toplevel(tk_root, width=640, height=420)
    chart = shuttle_map.RouteMap(window, theme.Fonts(tk_root, 1.0), lambda _line: None, lambda _key: None)
    window.pack_propagate(False)
    chart.pack(fill="both", expand=True)
    window.update()
    chart.show([shuttle_map.Sign(LINE["city"], LINE["city"].there, "4 分", theme.NORMAL, True)], "city")
    assert chart.find_withtag("bus") and chart._timer
    window.destroy()


def test_the_same_picture_is_drawn_only_once(page, monkeypatch):
    """滑鼠指來指去和每分鐘更新時不能重畫底圖，不然會頓。"""
    page._point("asia")
    page._point("")
    page.map._since = shuttle_map.time.monotonic()
    monkeypatch.setattr(page, "_show_second", lambda _now: None)      # 時鐘的圓點每秒走一格，本來就要換圖
    drawn = []
    monkeypatch.setattr(shuttle_map.art, "Sheet", lambda *_a: drawn.append(1))
    page._point("asia")
    page._point("")
    page.show()
    assert not drawn


def test_every_stop_on_the_campus_is_on_the_map():
    known = {"立夫", "第一", "眼耳", "兒童", "急重"}
    for _key, way in WAYS:
        assert len(shuttle_map.buildings(way)) == sum(stop[:2] in known for stop in way.stops)


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5])
def test_no_two_signs_overlap(tk_root, scale):
    window = tk.Toplevel(tk_root)
    window.geometry(f"{int(640 * scale)}x{int(420 * scale)}")
    chart = shuttle_map.RouteMap(window, theme.Fonts(tk_root, scale), lambda _line: None, lambda _key: None)
    chart.pack(fill="both", expand=True)
    window.update()
    chart.show([shuttle_map.Sign(line, line.there, "1 小時 28 分", theme.NORMAL, False) for line in shuttle.LINES], "city")
    boxes = list(chart._boxes.values())
    for one, other in itertools.combinations(boxes, 2):
        assert one[2] <= other[0] or other[2] <= one[0] or one[3] <= other[1] or other[3] <= one[1]
    assert all(box[0] >= 0 and box[2] <= chart.winfo_width() for box in boxes)
    window.destroy()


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


def test_every_line_has_a_next_bus_on_any_evening():
    """2027 春節連放七天：前一晚只找八天會找不到下一班，側邊欄就建不起來（2026-12-24 審查）。"""
    for line, ahead in itertools.product(shuttle.LINES, range(400)):
        now = datetime.combine(date(2026, 12, 24) + timedelta(days=ahead), datetime.max.time())
        assert next(shuttle.departures(line.there, now)) and next(shuttle.departures(line.back, now))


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


def test_the_clock_shows_seconds_and_only_a_new_minute_draws_again(page, monkeypatch):
    drawn = []
    monkeypatch.setattr(page, "winfo_viewable", lambda: True)
    page._now = lambda: datetime(2026, 12, 23, 16, 36, 7)
    page.show()
    monkeypatch.setattr(page, "_draw_next", lambda *_a: drawn.append(_a[-1]))
    page._now = lambda: datetime(2026, 12, 23, 16, 36, 8)
    page._tick()
    assert page.next.itemcget("minute", "text") == "16:36" and page.next.itemcget("second", "text") == "08" and not drawn and page._timer
    page._now = lambda: datetime(2026, 12, 23, 16, 37, 0)
    page._tick()
    page._stop()
    assert drawn == [datetime(2026, 12, 23, 16, 37, 0)]


def test_a_day_chosen_after_a_night_on_another_page_stays(page, monkeypatch):
    page._today = date(2026, 12, 22)
    page._opened()
    page.kind.set(6)
    monkeypatch.setattr(page, "winfo_viewable", lambda: True)
    page._tick()
    page._stop()
    assert page.kind.get() == 6


def test_other_situations_are_explained(page):
    assert "明天第一班" in (late := _when(page, WEDNESDAY, "22:30")) and "今天已經開完" in late and "接著  07:40" in late
    holiday = _when(page, date(2026, 12, 25), "10:01")
    assert "10:10 開" in holiday and "假日" not in holiday
    assert "今天沒有車" in _when(page, date(2026, 12, 27), "10:00")
    assert "開車中" in _when(page, WEDNESDAY, "16:50")
    page._line = LINE["peide"]
    assert "還有 1 小時 39 分" in _when(page, WEDNESDAY, "16:36") and "接著  19:50（末班）" in _when(page, WEDNESDAY, "16:36")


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
    for day, text, words in ((WEDNESDAY, "22:00", "今天沒車了"), (date(2026, 12, 27), "09:00", "今天沒有車")):
        line._now = lambda day=day, text=text: _at(day, text)
        line.show()
        assert seen() == (["往急重症", words], [])
    line._point(True)
    assert seen()[1] == [theme.HOVER]
    line.destroy()


@pytest.mark.parametrize("scale", [1.0, 1.25])
def test_the_left_corner_lines_up(tk_root, scale):
    """值班、接駁車、燈號、鍵帽的左邊同一條線；三個燈號各對齊一欄鍵帽（使用者 2026-12-25 選的「丙」）。"""
    fonts = theme.Fonts(tk_root, scale)
    duty = [tuple(tk.StringVar(tk_root, text) for text in (head, "R3 甲乙丙", "丁戊己庚")) for head in ("今日(12/24 週四) 值班:", "當週(12/26 週六) 值班:")]
    bar = Sidebar(tk_root, fonts, lambda _page: None, duty, tk.StringVar(tk_root, "v1"))
    bar.show_keys("F1–F3 照光　F4 醫令　F6 診斷碼")
    bar.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))
    bar.place(x=0, y=0, height=900)
    tk_root.update()

    def left(canvas, item):
        return canvas.winfo_rootx() - bar.winfo_rootx() + canvas.coords(item)[0]

    def first(canvas):
        return min(left(canvas, i) for i in canvas.find_all() if canvas.type(i) == "text")

    assert first(bar.duty) == first(bar.shuttle) == left(bar.lights, bar.light_in) == fonts.px(18)
    lights = [left(bar.lights, bar.light_in), left(bar.lights, bar.light_out), left(bar._hotkey, bar._dot)]
    caps = sorted({round(bar._keys.winfo_rootx() - bar.winfo_rootx() + min(bar._keys.coords(i)[::2])) for i in bar._keys.find_all() if bar._keys.type(i) == "polygon"})
    assert lights == caps
    bar.destroy()


def test_the_order_of_the_pages():
    """使用者定案（2026-12-23）。"""
    assert [page.title for page in PAGES] == ["總覽", "診斷書", "門診動態", "接駁車資訊", "小工具", "縮寫速寫", "休閒模式", "設定"]


def _hold_the_late_drawing(page, monkeypatch):
    """0.2 秒的保底改成手動觸發；忙碌的電腦排版會超過 0.2 秒，測試不能看運氣。"""
    after, held = page.after, []

    def later(ms, call=None, *args):
        if call == page._draw_now:
            held.append((ms, call))
            return after(600_000, call)
        return after(ms, call, *args)
    monkeypatch.setattr(page, "after", later)
    return held


def test_opening_the_page_draws_it_once(tk_root, monkeypatch):
    """打開時版面由外到內一層一層變寬；排到一半就畫會多畫一次（2026-12-25 實測差 80–110 毫秒）。"""
    window = tk.Toplevel(tk_root)
    try:
        window.geometry("1200x700+0+0")
        book = ttk.Notebook(window)
        book.pack(fill="both", expand=True)
        home, tab = ttk.Frame(book), ttk.Frame(book)
        book.add(home)
        book.add(tab)
        window.update()
        book.select(tab)                                # 和主程式一樣：先換頁，才建這一頁
        opened = shuttle_page.ShuttlePage(tab, theme.Fonts(tab), lambda: datetime(2026, 12, 23, 17, 40))
        _hold_the_late_drawing(opened, monkeypatch)
        drawn, show = [], opened.show
        opened.show = lambda: (drawn.append(opened._body.winfo_width()), show())
        opened.pack(fill="both", expand=True)
        window.update()
        assert len(drawn) == 1 and drawn[0] > 1000
    finally:
        window.destroy()


def test_a_size_that_never_settles_still_shows_the_page(tk_root, monkeypatch):
    window = tk.Toplevel(tk_root)
    try:
        window.geometry("1200x700+0+0")
        opened = shuttle_page.ShuttlePage(window, theme.Fonts(window), lambda: datetime(2026, 12, 23, 17, 40))
        monkeypatch.setattr(opened._area, "settled", lambda: False)
        held = _hold_the_late_drawing(opened, monkeypatch)
        opened.pack(fill="both", expand=True)
        window.update()
        assert not opened.map.find_all() and [ms for ms, _call in held] == [200]
        opened._tick()                                  # 很慢的電腦：還沒排好，秒針就先走了
        assert not opened.map.find_all()
        held[0][1]()
        window.update()
        assert opened.next.find_all() and opened.map.find_all() and not opened._late
    finally:
        window.destroy()
