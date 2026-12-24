"""門診動態的表格。

最重要的一條：號碼只在資料是這一輪查到的時候才用深色。候診人數可能是幾小時前、甚至上一節
留下的，醫師會據此決定要不要現在過去診間（2026-07-26 曾把舊資料寫成「更新於 <現在>」）。
"""
import re
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
from _main_sources import main_text

from cmuh_common import ui_theme as theme
from main_window.clinic_table import COLUMNS, NONE, VALUES, ClinicTable, error_view, room_view
from main_window.clinic_tab import ClinicTabMixin

NOW = datetime(2026, 12, 22, 19, 30)
LIVE = {"reg64_time_code": "3", "status": "更新成功", "doc_name": "甲", "light": "47",
        "waiting": 12, "total": 58, "completed": 46}


def _view(tracker=None, **changes):
    return room_view(LIVE | changes, tracker or {}, NOW, est="~42分", hist="43", prev="16:52")


def test_a_live_clinic():
    view = _view({"phototherapy_count": 3})
    assert (view.kind, view.state, view.light, view.waiting) == ("live", "看診中", "47", "12")
    assert view.values == ("58", "46", "3", "約 42 分", "43", "16:52")
    assert (view.doctor, view.slot, view.foot) == ("甲", "晚上", "19:30 更新")


def test_saved_data_is_never_shown_as_live_even_when_its_status_says_success():
    view = _view(from_cache=True, saved_at="2026-12-22T18:32:05")
    assert view.kind == "stale" and view.state == "不是即時資料"
    assert "18:32" in view.foot and "19:30" not in view.foot


def test_both_ways_of_reusing_saved_data_are_marked():
    source = main_text()
    assert source.count('["from_cache"] = True') == 2
    assert len(re.findall(r'\["saved_at"\] = ', source)) == 2


@pytest.mark.parametrize("changes, tracker, kind, state", [
    ({}, {"actual_closing_dt": datetime(2026, 12, 22, 20, 41)}, "closed", "已關診"),
    ({"is_closed": True}, {}, "closed", "已關診"),
    ({"status": "休診", "light": "休"}, {}, "off", "休診"),
    ({"status": "本日停診"}, {}, "off", "本日停診"),
    ({"is_stopped": True, "true_schedule_dayoff": True}, {}, "off", "本日停診"),
    ({"status": "尚未開診"}, {}, "not_open", "尚未開診"),
])
def test_every_other_state_says_why(changes, tracker, kind, state):
    view = _view(tracker, **changes)
    assert (view.kind, view.state) == (kind, state)


def test_the_closing_time_is_shown():
    assert _view({"actual_closing_dt": datetime(2026, 12, 22, 20, 41)}).foot == "20:41 關診"


def test_a_closed_room_says_so_even_when_the_time_is_unknown():
    assert _view(is_closed=True).foot == "已關診"                 # 燈號那一格寫著號碼
    assert _view(is_closed=True, light="").foot == ""            # 燈號那一格已經寫了


def test_a_day_off_shows_no_numbers():
    view = _view(status="休診", light="休")
    assert view.values == (NONE,) * len(VALUES) and not view.light and not view.waiting


@pytest.mark.parametrize("light", ["0", "--", "", None])
def test_an_unreadable_number_is_not_shown_as_patient_zero(light):
    assert _view(light=light).light == NONE


def test_nobody_waiting_is_a_real_answer_but_missing_is_not():
    assert _view(waiting=0).waiting == "0"
    assert _view(waiting="-").waiting == NONE


def test_people_who_checked_in_early_are_visible_before_the_clinic_opens():
    assert _view(status="尚未開診", waiting=4).waiting == "4"
    assert _view(status="尚未開診", waiting=0).waiting == ""


def test_a_failed_query_clears_the_old_numbers():
    view = error_view({"status": "連線逾時", "light": "休", "reg64_time_code": "2"})
    assert (view.kind, view.state, view.slot, view.foot) == ("error", "連線逾時", "下午", "自動重試中")
    assert view.values == (NONE,) * len(VALUES)


# ── 主視窗怎麼用這張表 ───────────────────────────────────────────────
class _Window(ClinicTabMixin):
    def __init__(self, cards):
        self.captured, self.clinic_rows = [], cards
        self.clinic_room_vars = []

    def _capture_floating_status(self, index, result, tracker):
        self.captured.append(index)


def test_the_floating_window_gets_data_even_if_the_tab_was_never_opened():
    window = _Window([])
    window.update_single_clinic_ui(0, LIVE, {})
    window.update_single_clinic_ui_error(0, {"status": "連線逾時"})
    assert window.captured == [0]


def test_a_broken_floating_window_does_not_stop_the_table():
    shown = []
    window = _Window([SimpleNamespace(show=shown.append)])
    window._capture_floating_status = lambda *_a: 1 / 0
    window.update_single_clinic_ui(0, LIVE, {})
    assert shown[0].kind == "live"


# ── 表格 ─────────────────────────────────────────────────────────────
@pytest.fixture
def table(tk_root):
    calls = []
    factor = tk_root.winfo_fpixels("1i") / 96
    table = ClinicTable(tk_root, theme.Fonts(tk_root))
    rooms = [tk.StringVar(tk_root, str(101 + i)) for i in range(2)]
    modes = [tk.StringVar(tk_root, "auto") for _ in range(2)]
    for room, mode in zip(rooms, modes, strict=True):
        table.add(room, mode, on_change=lambda r=room: calls.append(r.get()), on_reset=lambda: calls.append("reset"))
    tk_root.geometry(f"{round(940 * factor)}x{round(400 * factor)}")       # 1024 螢幕上的寬度
    table.place(x=0, y=0, width=round(940 * factor))
    tk_root.update_idletasks()
    table.draw()
    return SimpleNamespace(table=table, row=table.rows[0], calls=calls, room=rooms[0], mode=modes[0])


def _inks(table, row=0):
    return {table.itemcget(i, "text"): table.itemcget(i, "fill") for i in table.find_withtag(f"row{row}")}


def test_only_live_numbers_are_dark(table):
    for view, dark in ((_view(), True), (_view(from_cache=True), False), (_view(is_closed=True), False)):
        table.row.show(view)
        assert (_inks(table.table)["47"] == theme.INK) is dark, view.kind
    table.row.show(_view(is_closed=True))
    assert "已關診" in _inks(table.table)
    table.row.show(error_view({"status": "連線逾時"}))
    assert _inks(table.table)["連線逾時"] == theme.STOPPED.ink and "47" not in _inks(table.table)


def test_one_row_changing_leaves_the_others_alone(table):
    before = table.table.find_withtag("row1")
    table.row.show(_view())
    assert table.table.find_withtag("row1") == before


@pytest.mark.parametrize("scale", [1.0, 1.45])
def test_columns_do_not_run_into_each_other_on_a_small_screen(tk_root, scale):
    factor = tk_root.winfo_fpixels("1i") / 96 * scale
    table = ClinicTable(tk_root, theme.Fonts(tk_root, scale))
    table.add(tk.StringVar(tk_root, "101"), tk.StringVar(tk_root, "auto"), on_change=print, on_reset=print)
    tk_root.geometry(f"{round(940 * factor)}x{round(400 * factor)}")
    table.place(x=0, y=0, width=round(940 * factor))
    tk_root.update_idletasks()
    table.draw()
    table.rows[0].show(room_view(LIVE | {"doc_name": "張廖年峰", "light": "128", "waiting": 45, "total": 128,
                                         "completed": 100, "from_cache": True, "saved_at": "2026-12-22T18:32:05"},
                                 {}, NOW, est="~1.1時", hist="43", prev="16:52", retrying=True))
    for tag in ("head", "row0"):
        boxes = sorted(table.bbox(i) for i in table.find_withtag(tag))
        assert all(a[2] <= b[0] + 1 for a, b in zip(boxes, boxes[1:], strict=False)), (tag, boxes)
        assert boxes[-1][2] <= table.winfo_width()
    assert len(table.find_withtag("head")) == len(COLUMNS)


def test_leaving_the_room_box_only_asks_again_when_the_number_changed(table):
    table.row._editing()
    table.row._left()
    assert table.calls == []
    table.row._editing()
    table.room.set("218")
    table.row._left()
    assert table.calls == ["218"]


def test_escape_puts_the_old_room_back(table):
    table.row._editing()
    table.room.set("99")
    assert table.row._cancelled() == "break"      # 不要再往外傳去取消點選的醫師
    assert table.room.get() == "101" and table.calls == []


def test_a_fixed_session_is_visible_in_the_table(table):
    table.row.show(_view())
    assert table.row.slot.cget("text") == "晚上 ▾"
    table.mode.set("1")
    table.row._mode_chosen()
    assert table.row.slot.cget("text") == "固定上午 ▾" and table.calls == ["101"]


def test_a_row_still_showing_the_session_before_says_so(table):
    """固定看晚上，但下午那一節還沒看完：這一列是下午的資料，不能寫晚上。"""
    table.mode.set("3")
    table.row._mode_chosen()
    table.row.show(_view(reg64_time_code="2"))
    assert table.row.slot.cget("text") == "下午 ▾"
    table.row.show(_view())
    assert table.row.slot.cget("text") == "固定晚上 ▾"


def test_numbers_saved_before_the_clinic_opened_do_not_look_new():
    view = _view(status="尚未開診", waiting=4, from_cache=True, saved_at="2026-12-22 17:05:00")
    assert view.kind == "not_open" and view.old and view.waiting == "4" and "17:05 的資料" in view.foot
    assert not _view(status="尚未開診", waiting=4).old


def test_the_number_and_the_people_waiting_stand_out(table):
    """使用者定案 2026-12-23：目前診號和待診人數最重要，其他只是輔助。"""
    assert [title for title, _weight, _side in COLUMNS[:5]] == ["診間", "醫師", "時段", "目前診號", "待診人數"]
    table.row.show(_view())
    canvas = table.table
    height = {canvas.itemcget(i, "text"): canvas.bbox(i)[3] - canvas.bbox(i)[1] for i in canvas.find_withtag("row0")}
    ink = _inks(canvas)
    others = [text for text in table.row.view.values if text != NONE]
    assert height["47"] == height[table.row.view.waiting] >= 2 * max(height[text] for text in others)
    assert {ink[text] for text in others} == {theme.MUTED} and ink["47"] == ink[table.row.view.waiting] == theme.INK
