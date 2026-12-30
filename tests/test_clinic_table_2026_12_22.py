"""門診動態的表格。

最重要的一條：號碼只在資料是這一輪查到的時候才用深色。候診人數可能是幾小時前、甚至上一節
留下的，醫師會據此決定要不要現在過去診間（2026-07-26 曾把舊資料寫成「更新於 <現在>」）。
"""
import re
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from _main_sources import main_text

from cmuh_common import ui_theme as theme
from main_window.clinic_table import COLUMNS, NONE, VALUES, ClinicTable, aged, error_view, finish_time, room_view
from main_window.clinic_tab import ClinicTabMixin

NOW = datetime(2026, 12, 22, 19, 30)
LIVE = {"reg64_time_code": "3", "status": "更新成功", "doc_name": "甲", "light": "47",
        "waiting": 12, "total": 58, "completed": 46}


def _view(tracker=None, **changes):
    return room_view(LIVE | changes, tracker or {}, NOW, est="~42分", hist="43", prev="16:52")


def test_a_live_clinic():
    view = _view({"phototherapy_count": 3})
    assert (view.kind, view.state, view.light, view.waiting) == ("live", "看診中", "47", "12")
    assert view.values == ("58", "46", "3", "43", "16:52")
    assert (view.doctor, view.slot, view.foot) == ("甲", "晚上", "19:30 查到")
    assert view.finish == ("約 20:12", "還要 42 分")


def test_saved_data_is_never_shown_as_live_even_when_its_status_says_success():
    view = _view(from_cache=True, saved_at="2026-12-22T18:32:05")
    assert view.kind == "stale" and view.state == "不是最新"
    assert "18:32" in view.foot and "19:30" not in view.foot


def test_both_ways_of_reusing_saved_data_are_marked():
    source = main_text()
    assert source.count('["from_cache"] = True') == 2
    assert len(re.findall(r'\["saved_at"\] = ', source)) == 2


@pytest.mark.parametrize("changes, tracker, kind, state", [
    ({}, {"actual_closing_dt": datetime(2026, 12, 22, 20, 41)}, "closed", "20:41 關診"),
    ({"is_closed": True}, {}, "closed", "已關診"),
    ({"status": "休診", "light": "休"}, {}, "off", "休診"),
    ({"status": "本日停診"}, {}, "off", "本日停診"),
    ({"is_stopped": True, "true_schedule_dayoff": True}, {}, "off", "本日停診"),
    ({"status": "尚未開診"}, {}, "not_open", "尚未開診"),
])
def test_every_other_state_says_why(changes, tracker, kind, state):
    view = _view(tracker, **changes)
    assert (view.kind, view.state) == (kind, state)


def test_a_closed_room_leaves_no_big_number_behind():
    """關診和舊資料以前都是淡淡的大字，分不出來（2026-12-30）。"""
    for view in (_view(is_closed=True), _view({"actual_closing_dt": datetime(2026, 12, 22, 20, 41)})):
        assert (view.light, view.waiting, view.finish) == ("", "", ("", "")) and view.values[:2] == ("58", "46")


@pytest.mark.parametrize("est, said", [
    ("42分", ("約 20:12", "還要 42 分")), ("~1.1時", ("約 20:36", "還要 1.1 小時")), ("0分", ("", "")), ("-", ("", "")), ("", ("", ""))])
def test_when_the_clinic_will_be_over(est, said):
    assert finish_time(est, NOW) == said


def test_the_finishing_time_counts_from_when_the_numbers_were_read():
    old = room_view(LIVE | {"from_cache": True, "saved_at": "2026-12-22T18:30:00"}, {}, NOW, est="~42分")
    assert old.finish[0] == "約 19:12"
    assert room_view(LIVE | {"from_cache": True, "saved_at": ""}, {}, NOW, est="~42分").finish == ("", "")


def test_numbers_grow_old_when_nothing_new_comes():
    """查詢整個停下來（例如電腦剛從睡眠醒來）時，「看診中」不能一直留著。"""
    view = _view()
    assert aged(view, NOW + timedelta(minutes=2)) is view
    old = aged(view, NOW + timedelta(minutes=30))
    assert old.kind == "stale" and old.old and old.light == "47" and "19:30 的號碼" in old.foot
    assert aged(old, NOW + timedelta(minutes=60)) is old


def test_people_who_came_early_grow_old_too():
    """還沒開診就先報到的人數，電腦睡過開診時間後不能還像剛查到的。"""
    view = _view(status="尚未開診", waiting=4)
    assert aged(view, NOW + timedelta(minutes=2)) is view
    old = aged(view, NOW + timedelta(minutes=30))
    assert (old.kind, old.state, old.waiting, old.old, old.foot) == ("not_open", "尚未開診", "4", True, "19:30 的號碼，更新中")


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
    assert (view.kind, view.state, view.slot, view.foot) == ("error", "連線逾時", "下午", "會自動再試")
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
    return {table.itemcget(i, "text"): table.itemcget(i, "fill") for i in _texts(table, f"row{row}")}


def _texts(table, tag):
    return [i for i in table.find_withtag(tag) if table.type(i) == "text"]


def test_only_live_numbers_are_dark(table):
    for view, dark in ((_view(), True), (_view(from_cache=True), False)):
        table.row.show(view)
        assert (_inks(table.table)["47"] == theme.INK) is dark, view.kind
    table.row.show(_view(is_closed=True))
    assert "已關診" in _inks(table.table) and "47" not in _inks(table.table)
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
    tk_root.update_idletasks()
    entry = table.rows[0].entry
    doctor = next(i for i in _texts(table, "row0") if table.itemcget(i, "text") == "張廖年峰")
    assert entry.winfo_x() + entry.winfo_reqwidth() < table.bbox(doctor)[0]                 # 輸入框以前貼到姓名（2026-12-30）
    assert abs(table._edges[-1] - table.winfo_width()) < 1
    for tag in ("head", "row0"):
        boxes = [table.bbox(i) for i in _texts(table, tag)]
        for n, a in enumerate(boxes):
            assert not [b for b in boxes[n + 1:] if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 2 and b[1] < a[3] - 2], (tag, boxes)
        assert max(box[2] for box in boxes) <= table.winfo_width()
    head, row = ([table.bbox(i) for i in _texts(table, tag)] for tag in ("head", "row0"))
    for title, (left, right) in zip(head, zip(table._edges, table._edges[1:], strict=False), strict=True):
        assert left <= title[0] and title[2] <= right
    for box in row:                                 # 每一段字都在自己那一欄裡
        assert any(left - 1 <= box[0] and box[2] <= right + 1 for left, right in zip(table._edges, table._edges[1:], strict=False)), box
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
    assert view.kind == "not_open" and view.old and view.waiting == "4" and "17:05 的號碼" in view.foot
    assert not _view(status="尚未開診", waiting=4).old


def test_each_state_has_its_own_shape(table):
    """不靠顏色也分得出來：看診中是實心圓，舊的是空心圓，連不上是叉，其他只有字。"""
    canvas, shapes = table.table, []
    for view in (_view(), _view(from_cache=True), error_view({"status": "連線逾時"}), _view(is_closed=True)):
        table.row.show(view)
        shapes.append([(canvas.type(i), bool(canvas.itemcget(i, "fill"))) for i in canvas.find_withtag("row0") if canvas.type(i) != "text"])
    assert shapes == [[("oval", True)], [("oval", False)], [("line", True)] * 2, []]


def test_the_number_and_the_people_waiting_stand_out(table):
    """使用者定案 2026-12-23：目前診號和待診人數最重要，其他只是輔助。"""
    assert [title for title, _weight, _side in COLUMNS[:5]] == ["診間", "醫師", "時段", "目前診號", "待診人數"]
    table.row.show(_view())
    canvas = table.table
    height = {canvas.itemcget(i, "text"): canvas.bbox(i)[3] - canvas.bbox(i)[1] for i in _texts(canvas, "row0")}
    ink = _inks(canvas)
    others = [text for text in table.row.view.values if text != NONE]
    assert height["47"] == height[table.row.view.waiting] >= 2 * max(height[text] for text in others)
    assert {ink[text] for text in others} == {theme.MUTED} and ink["47"] == ink[table.row.view.waiting] == theme.INK
