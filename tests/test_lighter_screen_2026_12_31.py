# -*- coding: utf-8 -*-
"""輕量化第二批：看不到時才停下動畫（使用者 2026-12-31：看得到就一定要會動）。用真的視窗疊起來看。"""
from __future__ import annotations

import ctypes
import os
import random
import sys
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import shuttle, ui_theme as theme, window_cover  # noqa: E402
from cmuh_common.desk_pet import window as pets  # noqa: E402
from main_window import shell, shuttle_map  # noqa: E402
from main_window.shuttle_page import ShuttlePage  # noqa: E402

only_windows = pytest.mark.skipif(sys.platform != "win32", reason="問 Windows 視窗怎麼疊")


@pytest.fixture
def two(tk_root):
    """下面一個、上面一個剛好整個蓋住的視窗。"""
    below, above = tk.Toplevel(tk_root), tk.Toplevel(tk_root, background="#345")
    for window, at in ((below, "300x200+120+120"), (above, "420x320+60+60")):
        window.overrideredirect(True)
        window.attributes("-topmost", True)             # 同時在跑的別的測試也會開視窗，不能讓它們蓋上來
        window.geometry(at)
    inside = tk.Frame(below, width=200, height=100)
    inside.place(x=20, y=20)
    below.update()
    above.update()
    above.lift(below)
    above.update()
    yield inside, below, above
    above.destroy()
    below.destroy()


@only_windows
def test_only_a_solid_window_over_all_of_it_counts(two):
    inside, below, above = two
    assert window_cover.covered(inside), "整塊都蓋住了"
    above.geometry("420x320+141+60")                    # 左邊露出一條
    above.update()
    assert not window_cover.covered(inside)
    above.geometry("420x320+60+60")
    above.update()
    assert window_cover.covered(inside)
    below.lift(above)
    below.update()
    assert not window_cover.covered(inside), "自己在最上面"


@only_windows
@pytest.mark.parametrize("how", ["see through", "hidden", "cut", "gone"])
def test_a_window_one_can_see_through_does_not_count(two, how):
    inside, _below, above = two
    assert window_cover.covered(inside)
    if how == "see through":
        above.attributes("-alpha", 0.9)
    elif how == "hidden":
        above.withdraw()
    elif how == "cut":
        region = ctypes.windll.gdi32.CreateRectRgn(0, 0, 50, 50)
        ctypes.windll.user32.SetWindowRgn(ctypes.windll.user32.GetAncestor(above.winfo_id(), 2), region, True)
    else:
        above.destroy()
    inside.update()
    assert not window_cover.covered(inside)


@only_windows
def test_places_are_true_pixels_on_every_screen(two, monkeypatch):
    """自己的位置和別的視窗的外框要用同一種點；程式原本的設定問完要還原，換不成就當作看得到。"""
    inside, _below, above = two
    user32 = ctypes.WinDLL("user32")
    user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    before = user32.GetThreadDpiAwarenessContext()
    top = ctypes.windll.user32.GetAncestor(inside.winfo_id(), 2)
    with window_cover._true_pixels():
        frame = window_cover._place(ctypes.windll.user32.GetAncestor(above.winfo_id(), 2))
        assert frame in list(window_cover._solid_above(top)), "兩種問法答案一樣"
    assert user32.GetThreadDpiAwarenessContext() == before
    assert window_cover.covered(inside)
    monkeypatch.setattr(window_cover, "_PER_MONITOR", 12345)
    assert not window_cover.covered(inside)
    assert user32.GetThreadDpiAwarenessContext() == before


def test_when_windows_does_not_answer_it_counts_as_seen(tk_root, monkeypatch):
    def broken():
        raise OSError("問不到")
    monkeypatch.setattr(window_cover, "_user32", broken)
    assert not window_cover.covered(tk_root)


# ── 接駁車 ──
@pytest.fixture
def chart(tk_root, monkeypatch):
    now, hidden, asked = [100.0], [False], []
    monkeypatch.setattr(shuttle_map.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(shuttle_map, "covered", lambda _w: asked.append(now[0]) or hidden[0])
    window = tk.Toplevel(tk_root)
    window.geometry("640x420")
    chart = shuttle_map.RouteMap(window, theme.Fonts(tk_root, 1.0), lambda _line: None, lambda _key: None)
    chart.pack(fill="both", expand=True)
    window.update()
    waits = []
    chart.after = lambda ms, call: waits.append(ms) or "timer"
    chart.after_cancel = lambda _timer: None
    line = shuttle.LINES[0]
    chart.show([shuttle_map.Sign(line, line.there, "4 分", theme.NORMAL, True)], line.key)
    waits.clear()
    asked.clear()
    yield SimpleNamespace(chart=chart, now=now, hidden=hidden, asked=asked, waits=waits)
    window.destroy()


def test_the_dot_rests_while_covered_and_goes_on_where_it_should_be(chart):
    for _ in range(50):                                 # 兩秒：一直在動，只問四次
        chart.now[0] += .04
        chart.chart._tick()
    assert set(chart.waits) == {40} and len(chart.asked) <= 5
    chart.hidden[0] = True
    chart.now[0] += .5
    chart.chart._tick()
    assert chart.waits[-1] == 500
    chart.hidden[0] = False
    chart.now[0] += .5
    chart.chart._tick()                                 # 露出來：半秒內就接著動
    assert chart.waits[-1] == 40
    x, y = chart.chart._trip.at(chart.now[0] - chart.chart._since)
    assert chart.chart.coords("bus") == pytest.approx([x, y], abs=1)


def test_the_clock_is_not_drawn_while_covered_but_the_minute_still_goes_on(tk_root, monkeypatch):
    from main_window import shuttle_page
    hidden, at = [False], [datetime(2026, 12, 30, 16, 36, 1)]
    monkeypatch.setattr(shuttle_page, "covered", lambda _w: hidden[0])
    window = tk.Toplevel(tk_root)
    window.geometry("1300x900")
    page = ShuttlePage(window, theme.Fonts(tk_root), lambda: at[0])
    page.pack(fill="both", expand=True)
    window.update()
    page.show()
    page.show()
    drawn = []
    monkeypatch.setattr(page, "_show_second", lambda now: drawn.append(now.second))
    try:
        for second, covered in ((2, False), (3, True), (4, True), (5, False)):
            hidden[0], at[0] = covered, at[0].replace(second=second)
            page._tick()
            assert page._timer
        assert drawn == [2, 5]
        hidden[0], at[0] = True, datetime(2026, 12, 30, 16, 37, 0)
        page._tick()
        assert page._minute == "16:37", "整分的倒數和班次照樣更新"
    finally:
        window.destroy()


# ── 縮寫速寫先準備 ──
def test_the_abbreviations_are_only_prepared_when_their_list_was_read(monkeypatch):
    built, waits = [], []
    monkeypatch.setattr(shell, "get_idle_duration", lambda: 60.0)
    app = SimpleNamespace(lazy_tabs={"縮寫速寫": {"built": False}}, _window_opened=True, _abbrev_config_cache=None,
                          root=SimpleNamespace(after=lambda ms, call: waits.append(ms)), _prepare_pages=None,
                          _ensure_lazy_tab_initialized=built.append)
    shell.ShellMixin._prepare_pages(app)
    assert not built and not waits
    app._abbrev_config_cache = object()
    shell.ShellMixin._prepare_pages(app)
    assert built == ["縮寫速寫"]


# ── 小蟎 ──
@pytest.fixture
def pet(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(pets, "free_edges", lambda _wa: (False, False))
    monkeypatch.setattr(pets, "window_top_below", lambda *_a, **_k: None)
    ctl = pets.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: [],
                                 now=lambda: datetime(2026, 12, 30, 22, 0), rng=random.Random(5))
    idle, waits = [0.0], []
    ctl.idle_seconds = lambda: idle[0]
    ctl.state.pets[0].stage = 4
    ctl.set_enabled(True)
    ctl.root.after_cancel(ctl._after)
    monkeypatch.setattr(ctl, "root", SimpleNamespace(after=lambda ms, call: waits.append(ms)))
    yield ctl, idle, waits
    monkeypatch.undo()
    ctl.shutdown()


def test_a_sleeping_pet_looks_twice_a_second_until_somebody_is_back(pet):
    ctl, idle, waits = pet
    idle[0] = pets.NAP_SECS + 60
    for _ in range(20):
        ctl._tick()
    assert waits[-15:] == [pets.TICK_NAP_MS] * 15
    idle[0] = 0.0
    ctl._tick()
    assert waits[-1] < pets.TICK_NAP_MS and not any(view.napping for view in ctl.views.values()), "回來的那一次就醒"


def test_a_pet_put_to_bed_by_hand_or_playing_keeps_its_pace(pet):
    ctl, idle, waits = pet
    view = next(iter(ctl.views.values()))
    ctl.toggle_sleep(view)
    ctl._tick()
    assert waits[-1] < pets.TICK_NAP_MS                 # 有人在用電腦
    idle[0] = pets.NAP_SECS + 60
    view.state = "walk"
    view.napping = False
    monkey = ctl._track_away
    ctl._track_away = lambda _idle: None
    ctl._tick()
    ctl._track_away = monkey
    assert waits[-1] < pets.TICK_NAP_MS                 # 還沒睡
