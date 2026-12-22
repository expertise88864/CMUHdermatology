"""門診動態的診間卡。

最重要的一條：看板只在資料是這一輪查到的時候才亮。候診人數可能是幾小時前、甚至上一節
留下的，醫師會據此決定要不要現在過去診間（2026-07-26 曾把舊資料寫成「更新於 <現在>」）。
"""
import re
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
from _main_sources import main_text

from cmuh_common import ui_theme as theme
from main_window.clinic_cards import NONE, ROWS, CardView, ClinicCard, card_view, error_view
from main_window.clinic_tab import ClinicTabMixin

NOW = datetime(2026, 12, 22, 19, 30)
LIVE = {"reg64_time_code": "3", "status": "更新成功", "doc_name": "甲", "light": "47",
        "waiting": 12, "total": 58, "completed": 46}


def _view(tracker=None, **changes):
    return card_view(LIVE | changes, tracker or {}, NOW, est="~42分", hist="43", prev="16:52")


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


def test_a_day_off_shows_no_numbers():
    view = _view(status="休診", light="休")
    assert view.values == (NONE,) * len(ROWS) and not view.light and not view.waiting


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
    assert (view.kind, view.state, view.slot, view.foot) == ("error", "連線逾時", "下午", "會自動重試")
    assert view.values == (NONE,) * len(ROWS)


# ── 主視窗怎麼用這些卡 ───────────────────────────────────────────────
class _Window(ClinicTabMixin):
    def __init__(self, cards):
        self.captured, self.clinic_cards = [], cards
        self.clinic_room_vars = []

    def _capture_floating_status(self, index, result, tracker):
        self.captured.append(index)


def test_the_floating_window_gets_data_even_if_the_tab_was_never_opened():
    window = _Window([])
    window.update_single_clinic_ui(0, LIVE, {})
    window.update_single_clinic_ui_error(0, {"status": "連線逾時"})
    assert window.captured == [0]


def test_a_broken_floating_window_does_not_stop_the_card():
    shown = []
    window = _Window([SimpleNamespace(show=shown.append)])
    window._capture_floating_status = lambda *_a: 1 / 0
    window.update_single_clinic_ui(0, LIVE, {})
    assert shown[0].kind == "live"


# ── 卡片 ─────────────────────────────────────────────────────────────
@pytest.fixture
def card(tk_root):
    calls = []
    room, mode = tk.StringVar(tk_root, "101"), tk.StringVar(tk_root, "auto")
    card = ClinicCard(tk_root, theme.Fonts(tk_root), room, mode, compact=True,
                      on_change=lambda: calls.append(room.get()), on_reset=lambda: calls.append("reset"))
    card.place(x=0, y=0, width=round(188 * tk_root.winfo_fpixels("1i") / 96))
    tk_root.geometry("900x700")
    tk_root.update_idletasks()
    return SimpleNamespace(card=card, calls=calls, room=room, mode=mode)


def _board(card):
    canvas = card._canvas
    card._draw()
    return canvas.itemcget(canvas.find_all()[0], "fill")


def test_only_live_data_lights_the_board(card):
    for view, lit in ((_view(), True), (_view(from_cache=True), False), (_view(is_closed=True), False),
                      (_view(status="休診"), False), (error_view({}), False), (CardView(), False)):
        card.card.show(view)
        assert (_board(card.card) == theme.BOARD) is lit, view.kind


@pytest.mark.parametrize("light, waiting", [("47", 12), ("128", 45), ("7", 0)])
def test_numbers_do_not_run_into_each_other_on_a_narrow_card(card, light, waiting):
    card.card.show(_view(light=light, waiting=waiting, from_cache=True, saved_at="2026-12-22T18:32:05"))
    card.card._draw()
    canvas = card.card._canvas
    boxes = {canvas.itemcget(i, "text"): canvas.bbox(i) for i in canvas.find_all() if canvas.type(i) == "text"}
    assert boxes[light][2] <= boxes[str(waiting)][0], (boxes[light], boxes[str(waiting)])
    assert all(box[0] >= 0 and box[2] <= canvas.winfo_width() for box in boxes.values()), boxes


def test_leaving_the_room_box_only_asks_again_when_the_number_changed(card):
    widget = card.card
    widget._editing(None)
    widget._left(None)
    assert card.calls == []
    widget._editing(None)
    card.room.set("218")
    widget._left(None)
    assert card.calls == ["218"]


def test_escape_puts_the_old_room_back(card):
    card.card._editing(None)
    card.room.set("99")
    card.card._cancelled(None)
    assert card.room.get() == "101" and card.calls == []


def test_a_fixed_session_is_visible_on_the_card(card):
    card.card.show(_view())
    assert card.card._slot_button.cget("text") == "晚上 ▾"
    card.mode.set("1")
    card.card._mode_chosen()
    assert card.card._slot_button.cget("text") == "固定上午 ▾" and card.calls == ["101"]
