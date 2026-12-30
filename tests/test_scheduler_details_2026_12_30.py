# -*- coding: utf-8 -*-
"""排班程式的細節：缺人和請假用字寫出來、警告照日期排、梯次用開始的日期稱呼、儲存在取消的左邊。"""
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme
from cmuh_common.roster import notes
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui.day_tab import DayScheduleTab, _DayEditDialog
from cmuh_common.roster.ui.duty import CalendarDutyTab, LeaveEditor
from cmuh_common.roster.ui.warning_list import Warn, WarningList, merged

YM = "2026-10"
MONDAY = date(2026, 10, 5)


@pytest.fixture
def service(tmp_path):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"r_members": [{"id": "R1", "name": "甲"}, {"id": "R2", "name": "乙"}],
                         "vs_members": [{"id": "D1", "name": "丁"}], "pgy_members": [{"id": "P1"}, {"id": "P2"}]})
    storage.save_clinic_template({"template": {str(n): {"上午": [{"room": "101"}], "下午": []} for n in range(5)}})
    return RosterService(storage)


def _under(widget):
    return [widget] + [one for child in widget.winfo_children() for one in _under(child)]


def _lines(tab):
    return {day.day.day: day.lines for week in tab._board.weeks for day in week if day}


def test_an_empty_day_is_red_once_the_month_was_started(tk_root, service):
    service.set_cell("r", YM, MONDAY, "R2")
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    try:
        seen = _lines(tab)
        assert (seen[7][0].text, seen[7][0].ink) == ("沒有人", theme.STOPPED.ink)
        assert seen[7][1].text == "—"                    # 三線這個月還沒開始排，不用紅字催
    finally:
        tab.destroy()


def test_leave_and_locks_are_words(tk_root, service):
    from roster_edit_helpers import edit_leaves
    service.set_cell("r", YM, MONDAY, "R2")
    edit_leaves(service, "r", YM, "R2", {MONDAY})
    service.set_lock("r", YM, MONDAY, True)
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    try:
        line = _lines(tab)[5][0]
        assert line.text == "R2 乙　請假　鎖定" and line.ink == theme.NEAR.ink
    finally:
        tab.destroy()


def test_dated_warnings_come_in_order_and_a_long_list_is_cut(tk_root):
    rows = merged([Warn("10/6 丙", days=(date(2026, 10, 6),)), Warn("沒有日期"), Warn("10/5 甲", days=(MONDAY,))])
    assert [row.text for row in rows] == ["10/5 甲", "10/6 丙", "沒有日期"]
    panel = WarningList(tk_root, lambda _days: None)
    panel.place(x=0, y=0, width=420)
    tk_root.update()

    def shown(text):
        return any(panel.itemcget(i, "text") == text for i in panel.find_all() if panel.type(i) == "text")

    panel.fill([Warn(f"第 {n} 件", severity="stop") for n in range(20)], "沒有")
    assert shown("還有 10 則，全部顯示") and not shown("第 19 件")
    panel._turn("stop")
    assert shown("第 19 件")
    panel.destroy()


def test_structure_problems_of_one_kind_become_one_row(service):
    service.storage.save_month(YM, {"day_slots": {f"2026-10-0{n}": {"上午": {"照光": ["P1", "P2"]}} for n in (5, 6, 7)}})
    blocked = notes.blocking(service.validate_day_structure(YM))
    rows = merged([Warn(one, severity=one.level, kind=one.kind, who=one.who, when=one.when) for one in blocked])
    assert len(blocked) == 3 and len(rows) == 1 and rows[0].severity == "stop"
    assert "照光一個時段只能排 1 個人" in rows[0].text and "10/5 上午" in rows[0].more


def test_a_batch_is_called_by_its_first_day(tk_root, service):
    service.storage.save_clerk_batches([{"id": "B1", "start_monday": "2026-10-05", "members": ["C1"]}])
    tab = DayScheduleTab(tk_root, service, SimpleNamespace(ym=YM))
    try:
        tab._refresh_warnings(["切片室輪不到（梯次 B1，未達每人最低 1 次）：C1", "梯次 B12，是別的"])
        assert tab._warnings.texts() == ["切片室輪不到（10/5 起這一梯，未達每人最低 1 次）：C1", "梯次 B12，是別的"]
    finally:
        tab.destroy()


@pytest.mark.parametrize("kind", ["leave", "edit"])
def test_save_is_blue_and_left_of_cancel(tk_root, service, kind):
    tk_root.deiconify()
    window = (LeaveEditor(tk_root, service, "r", YM, "leave") if kind == "leave"
              else _DayEditDialog(tk_root, service, YM, MONDAY, "上午", lambda: None))
    window.update()
    buttons = {one.cget("text"): one for one in _under(window) if one.winfo_class() == "TButton"}
    assert buttons["儲存"].cget("style") == "Primary.TButton"
    assert buttons["儲存"].winfo_rootx() < buttons["取消"].winfo_rootx()
    window.destroy()
