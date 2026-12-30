# -*- coding: utf-8 -*-
"""排班程式少用顏色、按鈕收進「更多」、警告點了跳到那一天。"""
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui.common import date_words, days_in
from cmuh_common.roster.ui.warning_list import Warn, WarningList, alarms
from cmuh_common.roster.ui.day_tab import DayScheduleTab
from cmuh_common.roster.ui.duty import CalendarDutyTab

YM = "2026-10"


@pytest.fixture
def service(tmp_path):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"r_members": [{"id": "A", "name": "甲"}, {"id": "B", "name": "乙"}],
                         "vs_members": [{"id": "D", "name": "丁"}], "pgy_members": [{"id": "P1"}]})
    return RosterService(storage)


@pytest.fixture
def duty(tk_root, service):
    tk_root.geometry("1200x800+0+0")
    service.storage.save_month(YM, {"r_duty": {"2026-10-05": {"person": "A"}, "2026-10-06": {"person": "B"}}})
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    tab.pack(fill="both", expand=True)
    tk_root.update()
    yield tab
    tab.destroy()


def _warn(text, severity="warn"):
    return Warn(text, severity=severity, days=days_in(text, YM))


def test_only_days_with_a_real_problem_get_a_mark():
    marked = alarms([_warn("10/5 還沒排"), _warn("10/5 請假又值班", "error"), _warn("10/9 說明", "info"), _warn("P1 2026-W42 跟診 8 次"), _warn("沒有日期")])
    assert list(marked) == [date(2026, 10, 5)]                      # 說明、整週的、沒有日期的都不標
    assert marked == alarms([_warn("10/5 請假又值班", "error")])         # 同一天用最嚴重的


@pytest.mark.parametrize(("text", "words"), [("10/5 還沒排", "10/5"), ("P1 2026-W42 跟診", "10/12 那週"), ("2026-10-05 上午", "10/5"), ("成員名單為空", "")])
def test_the_date_in_a_warning_is_shown_as_a_link(tk_root, text, words):
    assert date_words(text) == words
    panel = WarningList(tk_root, lambda _days: None)
    panel.place(x=0, y=0, width=360)
    tk_root.update()
    panel.fill([_warn(text)], "沒有警告")
    tk_root.update()
    links = [panel.itemcget(i, "text") for i in panel.find_all() if panel.type(i) == "text" and panel.itemcget(i, "fill") == theme.LINK]
    assert "".join(links).strip() == words
    panel.destroy()


def test_the_frame_stays_until_the_calendar_is_clicked(duty, tk_root):
    board = duty._board
    board.point((date(2026, 10, 5),))
    tk_root.after(50, lambda: None)
    tk_root.update()
    assert len(board.canvas.find_withtag("pointed")) == 1
    board._press(SimpleNamespace(x=2, y=2, num=1))
    assert not board.canvas.find_withtag("pointed")


def test_pointing_at_a_name_shows_where_that_person_is(duty):
    board = duty._board

    def shown():
        return [board.canvas.itemcget(i, "fill") for i in board.canvas.find_all() if board.canvas.type(i) == "polygon"]

    plain = shown()
    board.light(("r", "A"))
    assert shown() != plain
    board.light(None)
    assert shown() == plain


def test_a_picked_person_can_be_put_back(duty):
    duty._on_brush_pick("r", "B")
    assert duty._brush["r"] == "B" and duty._brush_vars["r"].get() == "B"
    duty._on_brush_pick("r", "B")
    assert duty._brush["r"] is None and not duty._brush_vars["r"].get()


def test_the_less_used_actions_are_in_the_menu_and_follow_the_state(duty, service):
    names = [btns["r"] for btns in (duty._report_btns, duty._clear_btns, duty._resettle_btns)]
    menu = names[0]._menu
    assert [menu.entrycget(n._index, "label") for n in names] == ["報告", "清除未鎖定", "重算累計差"]
    names[1].config(state="disabled")
    assert names[1]["state"] == "disabled" and names[0]["state"] == "normal"


def test_the_day_page_only_shows_buttons_that_work_now(tk_root, service):
    tab = DayScheduleTab(tk_root, service, SimpleNamespace(ym=YM))
    try:
        tab.place(x=0, y=0, width=1200, height=700)
        tk_root.update()
        assert tab._auto_btn.winfo_ismapped() and not tab._cancel_btn.winfo_ismapped() and not tab._lock_btn.winfo_ismapped()
        tab._day_solving = True
        tab._show_buttons()
        tk_root.update()
        assert tab._cancel_btn.winfo_ismapped() and not tab._auto_btn.winfo_ismapped()
        tab._day_solving = False
        tab._show_view("list")
        tab._show_buttons()
        tk_root.update()
        assert tab._lock_btn.winfo_ismapped() and tab._auto_btn.winfo_ismapped()
    finally:
        tab.destroy()
