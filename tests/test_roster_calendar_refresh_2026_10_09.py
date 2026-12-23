"""Real Tk calendar reuse must preserve fresh data, controls and recovery."""
import time
import tkinter as tk
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import day_tab


def _settle(root, tab):
    """等視窗真的打開、大小定下來（連續五次都沒變）。機器忙的時候視窗會晚開，月曆就多畫一次。"""
    root.deiconify()
    before, same, deadline = None, 0, time.monotonic() + 20
    while same < 5 and time.monotonic() < deadline:
        root.update()
        canvas = tab._board.canvas
        now = (canvas.winfo_width(), canvas.winfo_height(), canvas.find_all())
        before, same = now, same + 1 if now == before and canvas.winfo_ismapped() and canvas.winfo_width() > 1 else 0
        time.sleep(0.02)
    assert same == 5


def _pin(tab, width):
    """月曆看到的大小固定。機器忙的時候，視窗大小的通知會晚到，月曆照規矩重畫一次，
    就分不出是資料變了還是大小變了；這裡要測的是資料。"""
    canvas = tab._board.canvas
    height = tk.Misc.winfo_height(canvas)
    canvas.winfo_width, canvas.winfo_height = lambda: width, lambda: height


@pytest.fixture
def panel(tk_root, tmp_path):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"pgy_members": [{"id": "A"}, {"id": "B"}]})
    storage.save_clinic_template({"template": {
        str(w): {"上午": [{"room": "101"}], "下午": []} for w in range(5)}})
    storage.save_month("2026-10", {"day_slots": {
        "2026-10-05": {"上午": {"照光": ["A"], "治療室": ["B"]}}}})
    tab = day_tab.DayScheduleTab(
        tk_root, RosterService(storage), SimpleNamespace(ym="2026-10"))
    tab.pack()
    _settle(tk_root, tab)
    _pin(tab, tab._board.canvas.winfo_width())
    yield tab
    tab.destroy()


def _texts(panel):
    return panel._board.texts()


def _drawn(panel):
    """畫布上的項目編號；重畫過就會不同。"""
    return panel._board.canvas.find_all()


def _clickable(panel):
    """點 5 日的格子會不會開選單。"""
    opened = []
    panel._board._on_press = lambda _event, day, _hit: opened.append(day)
    x0, y0, x1, y1, *_ = next(p for p in panel._board._places if p[4].day == date(2026, 10, 5))
    canvas = panel._board.canvas
    canvas.yview_moveto(0)
    panel._board._press(SimpleNamespace(x=(x0 + x1) / 2, y=(y0 + y1) / 2))
    return opened == [date(2026, 10, 5)]


def test_lock_refresh_reuses_calendar_but_refreshes_validation_and_list(panel, monkeypatch):
    drawn = _drawn(panel)
    calls = []
    original = panel.service.quick_validate_day

    def validate(ym):
        calls.append(ym)
        return [*original(ym), f"anonymous current warning {len(calls)}"]

    monkeypatch.setattr(panel.service, "quick_validate_day", validate)
    panel._set_lock_session(date(2026, 10, 5), "上午", True)
    assert panel.service.is_day_locked("2026-10", date(2026, 10, 5), "上午")
    assert panel._tree.item("2026-10-05|上午", "values")[2] == "🔒"
    assert calls == ["2026-10"]
    assert "⚠ anonymous current warning 1" in panel._warns.get(0, "end")
    assert _drawn(panel) == drawn
    panel.refresh()
    assert calls == ["2026-10", "2026-10"]
    assert "⚠ anonymous current warning 2" in panel._warns.get(0, "end")
    assert "⚠ anonymous current warning 1" not in panel._warns.get(0, "end")
    assert _drawn(panel) == drawn


def test_a_late_resize_notice_repaints_only_when_the_size_changed(panel):
    drawn = _drawn(panel)
    panel._board.canvas.event_generate("<Configure>", width=33, height=44)
    assert _drawn(panel) == drawn
    _pin(panel, panel._board.canvas.winfo_width() + 40)
    panel._board.canvas.event_generate("<Configure>", width=33, height=44)
    assert _drawn(panel) != drawn


def test_same_dictionary_mutation_updates_calendar(panel):
    slots = {"2026-10-05": {"上午": {"照光": ["Before"]}}}
    panel._render_calendar(slots)
    drawn = _drawn(panel)
    slots["2026-10-05"]["上午"]["照光"][0] = "After"
    panel._render_calendar(slots)
    assert _drawn(panel) != drawn
    assert "After" in _texts(panel) and "Before" not in _texts(panel)


def test_changed_saved_month_updates_list_and_calendar(panel):
    panel.service.set_day_slot("2026-10", date(2026, 10, 5), "上午", "照光", ["B"])
    panel.refresh()
    assert panel._tree.item("2026-10-05|上午", "values")[3] == "B"
    assert "B" in _texts(panel)
    assert "A" not in _texts(panel)


def test_holiday_source_is_reread_for_unchanged_slots(panel):
    panel.service.storage.save_holiday_duty({"r": {date(2026, 10, 5): "R"}, "vs": {}})
    panel.refresh()
    assert "5（一）假" in _texts(panel)
    panel.service.storage.save_holiday_duty({"r": {}, "vs": {}})
    panel.refresh()
    assert "5（一）假" not in _texts(panel)


def test_today_rollover_repaints_without_touching_system_clock(panel, monkeypatch):
    class LocalDate(date):
        current = date(2026, 10, 5)

        @classmethod
        def today(cls):
            return cls.current

    monkeypatch.setattr(day_tab, "date", LocalDate)
    panel.refresh()
    assert "5（一）  ⬅今天" in _texts(panel)
    LocalDate.current = date(2026, 10, 6)
    panel.refresh()
    assert "6（二）  ⬅今天" in _texts(panel)
    assert "5（一）  ⬅今天" not in _texts(panel)


def test_finalized_and_unfinalized_calendar_binding_states(panel):
    storage = panel.service.storage
    month = storage.load_month("2026-10")
    for finalized in (True, False):
        if finalized:
            month["finalized"] = True
            storage.save_month("2026-10", month)
        else:
            panel.service.finalize("2026-10", False)
        panel.refresh()
        assert _clickable(panel) is not finalized
        assert str(panel._auto_btn.cget("state")) == ("disabled" if finalized else "normal")


def test_month_switch_does_not_reuse_previous_calendar(panel):
    panel.app.ym = "2026-11"
    panel.refresh()
    assert "1（日）" in _texts(panel) and "1（四）" not in _texts(panel)      # 11/1 是週日、10/1 是週四
    assert not any(i.startswith("2026-10") for i in panel._tree.get_children())


def test_tk_scaling_change_rebuilds_calendar(panel):
    original_scale = float(panel.tk.call("tk", "scaling"))
    drawn = _drawn(panel)
    try:
        panel.tk.call("tk", "scaling", original_scale * 1.25)
        panel.refresh()
        assert _drawn(panel) != drawn
    finally:
        panel.tk.call("tk", "scaling", original_scale)


def test_failed_rebuild_then_return_to_previous_data_recovers(panel, monkeypatch):
    original_slots = panel.service.storage.load_month("2026-10")["day_slots"]
    expected_texts = _texts(panel)
    original = panel._board._cell

    def fail(*args, **kwargs):
        raise RuntimeError("anonymous rendering failure")

    monkeypatch.setattr(panel._board, "_cell", fail)
    with pytest.raises(RuntimeError, match="anonymous"):
        panel._render_calendar({})
    monkeypatch.setattr(panel._board, "_cell", original)
    panel._render_calendar(original_slots)
    assert _texts(panel) == expected_texts
