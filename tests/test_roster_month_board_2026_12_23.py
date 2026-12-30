# -*- coding: utf-8 -*-
"""排班月曆畫在一張畫布上：版面整齊、人名不會被切掉、點到哪裡就改哪裡。"""
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import common, month_board
from cmuh_common.roster.ui.duty import CalendarDutyTab
from cmuh_common.roster.ui.month_board import Line, MonthBoard, Tag, day_card

_TAG = Tag("一線", "#A8231C", "#FFFFFF")


def _weeks(lines=(), holiday=None):
    return [[d and day_card(d, d == holiday, False, lines=tuple(lines)) for d in week]
            for week in common.calendar_matrix(2026, 10)]


@pytest.fixture
def board(tk_root):
    scaling = tk_root.tk.call("tk", "scaling")
    tk_root.tk.call("tk", "scaling", 96 / 72)           # 其他測試可能改過螢幕縮放
    tk_root.geometry("1000x700+0+0")
    pressed = []
    view = MonthBoard(tk_root, lambda event, day, hit: pressed.append((day, hit, event.num)))
    view.pressed = pressed
    view.pack(fill="both", expand=True)
    tk_root.update()
    yield view
    view.destroy()
    tk_root.tk.call("tk", "scaling", scaling)


def _place(board, day):
    return next(p for p in board._places if p[4].day == day)


def _press(board, x, y, num=1):
    board._press(SimpleNamespace(x=x, y=y, num=num))


def test_seven_equal_columns_fill_the_window(board):
    board.show(_weeks([Line(_TAG, "R1 王小明")]))
    widths = {round(x1 - x0) for x0, _y0, x1, *_ in board._places}
    assert len(widths) == 1 and len(board._places) == 31
    heights = {round(y1 - y0) for _x0, y0, _x1, y1, *_ in board._places}
    assert len(heights) == 1
    right, bottom = max(p[2] for p in board._places), max(p[3] for p in board._places)
    assert board.canvas.winfo_width() - 12 < right <= board.canvas.winfo_width()
    assert board.canvas.winfo_height() - 12 < bottom <= board.canvas.winfo_height()


def test_a_narrow_window_scrolls_sideways_instead_of_squeezing(board, tk_root):
    tk_root.geometry("500x700+0+0")
    board.show(_weeks([Line(_TAG, "R1 王小明")]))
    tk_root.update()
    x0, _y0, x1, *_ = board._places[0]
    assert x1 - x0 >= board.NARROWEST
    assert board.canvas.xview()[1] < 1.0


@pytest.mark.parametrize("name", ["D0001 名字非常非常非常非常非常長的醫師", *(f"D0001 {'醫' * n}" for n in range(3, 9))])
@pytest.mark.parametrize("width", [1000, 700])
def test_a_long_name_wraps_and_stays_inside_its_cell(board, tk_root, name, width):
    tk_root.geometry(f"{width}x700+0+0")
    tk_root.update()
    board.show(_weeks([Line(_TAG, name, who=("vs", "D0001"))]))
    if not name.endswith("醫師"):
        x0, _y0, x1, *_ = _place(board, date(2026, 10, 14))
        inside = [board.canvas.bbox(i) for i in board.canvas.find_all() if board.canvas.type(i) == "text"]
        assert all(box[2] <= x1 for box in inside if x0 < box[0] < x1)
        return
    assert name in [text.replace("\n", "") for text in board.texts()]
    canvas = board.canvas
    x0, y0, x1, y1, *_ = _place(board, date(2026, 10, 14))
    for item in canvas.find_enclosed(x0 - 1, y0 - 1, x1 + 200, y1 + 1):
        if canvas.type(item) == "text" and "\n" in canvas.itemcget(item, "text") and canvas.bbox(item)[0] < x1:
            assert canvas.bbox(item)[2] <= x1 and canvas.bbox(item)[3] <= y1
            break
    else:
        pytest.fail("找不到換行的名字")


def test_a_click_reports_the_day_and_the_line(board):
    board.show(_weeks([Line(_TAG, "甲", hit="r"), Line(_TAG, "乙", hit="vs")]))
    x0, y0, x1, _y1, _day, rows = _place(board, date(2026, 10, 14))
    for top, bottom, hit in rows:
        for num in (1, 3):
            _press(board, (x0 + x1) / 2, (top + bottom) / 2, num)
            assert board.pressed[-1] == (date(2026, 10, 14), hit, num)
    assert [row[2] for row in rows] == ["r", "vs"]
    _press(board, (x0 + x1) / 2, y0 + 3)                  # 標題
    assert board.pressed[-1][1] == ""
    count = len(board.pressed)
    _press(board, 2, 2)                                   # 星期那一列
    assert len(board.pressed) == count


def test_a_click_is_right_after_scrolling(board, tk_root):
    board.show(_weeks([Line(_TAG, str(i), hit=str(i)) for i in range(12)]))
    tk_root.update()
    board.canvas.yview_moveto(1.0)
    x0, _y0, _x1, _y1, _day, rows = _place(board, date(2026, 10, 28))
    top, bottom, hit = rows[-1]
    offset = board.canvas.canvasy(0)
    assert offset > 0
    _press(board, x0 + 5, (top + bottom) / 2 - offset)
    assert board.pressed == [(date(2026, 10, 28), hit, 1)]


def test_a_closed_month_can_only_be_read(board):
    board.show(_weeks([Line(_TAG, "甲", hit="r")]), active=False)
    x0, y0, x1, y1, *_ = _place(board, date(2026, 10, 14))
    _press(board, (x0 + x1) / 2, (y0 + y1) / 2)
    board._hover(SimpleNamespace(x=(x0 + x1) / 2, y=(y0 + y1) / 2))
    assert board.pressed == [] and str(board.canvas.master.cget("cursor")) == ""


def test_pointing_at_a_day_shows_what_can_be_clicked(board):
    board.show(_weeks([Line(_TAG, "甲", hit="r")]))
    x0, y0, x1, _y1, _day, rows = _place(board, date(2026, 10, 14))

    def point(y):
        board._hover(SimpleNamespace(x=(x0 + x1) / 2, y=y))
        return board.canvas.itemcget("edge14", "outline"), str(board.canvas.master.cget("cursor"))
    assert point((rows[0][0] + rows[0][1]) / 2) == (common.CARD_HOVER_BORDER, "hand2")
    assert point(y0 + 3) == (common.CARD_HOVER_BORDER, "")
    point((rows[0][0] + rows[0][1]) / 2)
    board.canvas.event_generate("<Leave>")
    assert board.canvas.itemcget("edge14", "outline") == common.CARD_BORDER
    assert str(board.canvas.master.cget("cursor")) == ""


def test_weekday_holiday_and_weekend_colours():
    plain, holiday = day_card(date(2026, 10, 9), False, False), day_card(date(2026, 10, 9), True, False)
    sunday = day_card(date(2026, 10, 11), True, False)
    assert (holiday.title_fill, holiday.title_ink) == common.CARD_HDR_HOLIDAY and holiday.title == "9（五）假"
    assert holiday.body == common.CARD_BODY_HOLIDAY != plain.body
    assert sunday.body == common.CARD_BODY_WEEKEND and sunday.title == "11（日）"      # 週末本來就是假日，不另外寫
    today = day_card(date(2026, 10, 9), False, True)
    assert today.border == common.CARD_TODAY_BORDER and today.border_width == 2


def test_the_same_month_is_not_drawn_again(board, monkeypatch):
    board.show(_weeks())
    drawn = board.canvas.find_all()
    board.show(_weeks())
    assert board.canvas.find_all() == drawn
    board.show(_weeks(holiday=date(2026, 10, 9)))
    assert board.canvas.find_all() != drawn


def test_the_wheel_moves_the_month(tk_root, monkeypatch):
    bound = []
    monkeypatch.setattr(month_board, "bind_canvas_mousewheel", lambda canvas, wrap: bound.append((canvas, wrap)))
    board = MonthBoard(tk_root, lambda *_a: None)
    assert bound == [(board.canvas, board)]
    board.destroy()


@pytest.fixture
def duty(tk_root, tmp_path, monkeypatch):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"r_members": [{"id": "A", "name": "甲"}], "vs_members": [{"id": "D", "name": "丁"}]})
    service = RosterService(storage)
    storage.save_month("2026-10", {"r_duty": {"2026-10-14": {"person": "A", "locked": True}}})
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    tab.pack(fill="both", expand=True)
    tk_root.update()
    tab.calls = []
    for name in ("_on_cell_left", "_on_cell_right", "_on_biopsy_right"):
        monkeypatch.setattr(tab, name, lambda *a, n=name: tab.calls.append((n, *[x for x in a if x is not event])))
    event = SimpleNamespace(num=1)
    tab.event = event
    yield tab
    tab.destroy()


def test_the_duty_calendar_opens_the_right_action(duty):
    saturday, day = date(2026, 10, 17), date(2026, 10, 14)
    for num, d, hit in ((1, day, "r"), (3, day, "vs"), (1, saturday, "biopsy"), (3, saturday, "biopsy"), (1, day, "")):
        duty.event.num = num
        duty._on_press(duty.event, d, hit)
    assert duty.calls == [("_on_cell_left", day, "r"), ("_on_cell_right", day, "vs"), ("_on_biopsy_right", saturday)]


def test_the_duty_calendar_shows_people_locks_and_the_biopsy_line(duty):
    cards = {day.day: day for week in duty._board.weeks for day in week if day}
    assert [line.hit for line in cards[date(2026, 10, 14)].lines] == ["r", "vs"]
    assert cards[date(2026, 10, 14)].lines[0].text == "A 甲　鎖定"
    assert cards[date(2026, 10, 14)].lines[1].text == "—"
    assert [line.hit for line in cards[date(2026, 10, 17)].lines] == ["r", "vs", "biopsy"]


def test_the_first_right_click_already_knows_what_is_locked(duty):
    """以前視窗剛打開時這份紀錄是空的，鎖住的格子會寫「鎖定」而不是「解鎖」。"""
    assert duty._shown_locked[("2026-10-14", "r")] is True
    assert duty._shown_locked[("2026-10-14", "vs")] is False


@pytest.mark.parametrize("width", [680, 760, 1000])
def test_a_small_screen_still_shows_all_seven_days(board, width):
    """1024×768 上週六、週日以前要左右捲動才看得到。"""
    bar = board.winfo_width() - board.canvas.winfo_width()      # 捲軸的寬度跟著測試電腦的 Windows 放大比例變
    board.master.geometry(f"{width - 17 + bar}x700")
    board.master.update()
    board.show(_weeks([Line(_TAG, "T 林書宇")]))
    board.master.update()
    assert max(x1 for _x0, _y0, x1, *_rest in board._places) <= board.canvas.winfo_width()
    assert "T 林書宇" in board.texts()                    # 名字仍在同一列


def test_the_side_column_makes_way_for_the_month_and_can_be_called_back(tk_root):
    from tkinter import ttk
    body = ttk.Frame(tk_root)
    body.place(x=0, y=0, width=1200, height=400)
    side = common.SideColumn(body, width=490, board_width=680)
    month = ttk.Frame(body)
    month.pack(side="left", fill="both", expand=True)
    button = side.make_switch(tk_root)

    def at(width):
        body.place_configure(width=width)
        tk_root.update()
        return side.winfo_manager() == "pack"

    assert at(1200) and button.cget("text") == "隱藏統計"
    assert not at(900)
    side.count(3)
    assert "3" in button.cget("text")                     # 收起來也看得到有幾則警告
    button.invoke()
    assert at(900) and month.winfo_width() == 900 - side.winfo_width()
    button.invoke()
    assert not at(1200)                                   # 按過就照使用者選的
    button.destroy()
    body.destroy()
