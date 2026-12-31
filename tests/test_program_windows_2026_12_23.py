# -*- coding: utf-8 -*-
"""打卡、會診設定視窗與排班程式的版面：按鈕一直看得到、改過的內容不會不見、存不了會說。"""
import time
import tkinter as tk
from datetime import date
from types import SimpleNamespace

import pytest

import autoclock
import consult_query
from cmuh_common import clock_settings_view
from cmuh_common.roster.rules import Precheck
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui.common import WARN_SEVERITY_FG, days_in, plain_dates
from cmuh_common.roster.ui.warning_list import Warn, WarningList
from cmuh_common.roster.ui.day_tab import DayScheduleTab
from cmuh_common.roster.ui.duty import CalendarDutyTab
from cmuh_common.roster.ui.settings import SettingsTab
from cmuh_common.ui_layout import SidePages


@pytest.fixture
def said(monkeypatch):
    """記下每個對話視窗的標題；`answer` 是「是／否／取消」的回答。"""
    log = SimpleNamespace(titles=[], answer=True)

    def dialog(result):
        def show(title, *_a, **_k):
            log.titles.append(title)
            return result()
        return show

    for module in (autoclock, clock_settings_view, consult_query):
        for name in ("showwarning", "showerror", "showinfo"):
            monkeypatch.setattr(module.messagebox, name, dialog(lambda: "ok"))
        for name in ("askyesno", "askyesnocancel"):
            monkeypatch.setattr(module.messagebox, name, dialog(lambda: log.answer))
    return log


@pytest.fixture
def clock(monkeypatch, said, tk_root):      # tk_root：沒有螢幕的環境會略過
    saved = []
    monkeypatch.setattr(autoclock, "save_config", lambda: saved.append(
        [dict(a) for a in autoclock.accounts_data]) or True)
    monkeypatch.setattr(autoclock, "accounts_data", [])
    monkeypatch.setattr(autoclock, "restart_program", lambda *_a: None)
    window = _open(lambda: autoclock.ClockApp(
        [{"username": u, "password": "x", "schedule": {"mon_am_in": True}} for u in ("A1", "B2")]))
    window.withdraw()
    window.saved = saved
    yield window
    try:
        window.destroy()
    except autoclock.tk.TclError:
        pass


def _open(make):
    """這兩個視窗自己就是 Tk 的主視窗。偶爾會一時讀不到 Tk 的檔案，所以多試幾次。"""
    for attempt in range(5):
        try:
            return make()
        except autoclock.tk.TclError:
            if attempt == 4:
                raise
            time.sleep(0.3)
    return None


def _alive(window) -> bool:
    try:
        return bool(window.winfo_exists())
    except autoclock.tk.TclError:
        return False


def test_closing_the_clock_window_asks_only_when_something_was_changed(clock, said):
    clock.on_closing()
    assert said.titles == [] and not _alive(clock)


def test_a_failed_save_keeps_the_clock_window_open(clock, said, monkeypatch):
    monkeypatch.setattr(autoclock, "save_config", lambda: False)
    clock.schedule_vars["tue_am_in"].set(True)
    clock.on_closing()
    assert _alive(clock) and said.titles == ["還沒儲存", "沒有儲存"]
    said.answer = False                          # 決定不存：才關閉
    clock.on_closing()
    assert not _alive(clock)


def test_changes_that_were_not_saved_are_not_saved_later(clock, said, monkeypatch):
    works = autoclock.save_config
    monkeypatch.setattr(autoclock, "save_config", lambda: False)
    clock.schedule_vars["tue_am_in"].set(True)
    clock.save_account()
    assert clock.schedule_vars["tue_am_in"].get() and clock._edited()        # 填的還在畫面上
    monkeypatch.setattr(autoclock, "save_config", works)
    said.answer = False
    clock._select_account("B2")
    clock.schedule_vars["wed_am_in"].set(True)
    clock.save_account()
    first, second = clock.saved[-1]
    assert not first["schedule"].get("tue_am_in") and second["schedule"]["wed_am_in"]


def test_starting_the_clock_saves_what_was_just_changed(clock, monkeypatch):
    clock.schedule_vars["tue_am_in"].set(True)
    clock.save_and_bg()
    assert clock.saved[0][0]["schedule"]["tue_am_in"] is True


def test_changing_to_another_account_never_drops_changes(clock, said):
    def pick(index):
        clock.listbox.selection_clear(0, "end")
        clock.listbox.selection_set(index)
        clock.on_select()

    clock.schedule_vars["tue_am_in"].set(True)
    said.answer = None                           # 取消：留在原來的帳號，修改還在
    pick(2)
    assert clock.user_var.get() == "A1" and clock.schedule_vars["tue_am_in"].get()
    said.answer = True
    pick(2)
    assert clock.user_var.get() == "B2" and clock.accounts[0]["schedule"]["tue_am_in"]


def test_a_deletion_that_was_not_written_leaves_the_account(clock, monkeypatch):
    monkeypatch.setattr(autoclock, "save_config", lambda: False)
    clock.delete_account()
    assert [a["username"] for a in clock.accounts] == ["A1", "B2"] == [a["username"] for a in autoclock.accounts_data]


@pytest.fixture
def consult(monkeypatch, said, tmp_path, tk_root):
    monkeypatch.setattr(consult_query, "load_config", lambda: consult_query.DEFAULT_CONFIG | {
        "username": "A1", "password": "x", "recipients": ["one@example.com"]})
    saved = []
    monkeypatch.setattr(consult_query, "save_config", lambda cfg: saved.append(cfg) or True)
    for name in ("RELOAD_FLAG", "RUNNOW_FLAG"):
        monkeypatch.setattr(consult_query, name, tmp_path / name)
    window = _open(consult_query.ConfigApp)
    window.withdraw()
    window.saved = saved
    yield window
    if _alive(window):
        window.destroy()


def test_a_wrong_number_is_explained_and_not_saved(consult, said, tmp_path):
    consult.interval_var.set("1")
    consult._save_settings()
    assert consult.saved == [] and said.titles == ["還沒有儲存"] and consult._edited()
    assert consult.pages.current.get() == "查詢時間"
    consult.interval_var.set("2")
    consult._save_settings()
    assert consult.saved[0]["poll_interval_minutes"] == 2 and not consult._edited()
    assert (tmp_path / "RELOAD_FLAG").exists()


def test_the_consult_window_offers_to_save_only_what_was_changed(consult, said):
    consult.update()
    for page in ("首頁", "執行狀況"):
        consult.pages.open(page)
        assert not consult.saving.winfo_manager()
    consult.interval_var.set("打錯")                         # 填錯的也算修改，不會不見
    consult.rcp_entry.insert(0, "two@example.com")
    consult._add_rcp()
    consult.update()
    assert consult.saving.changed and consult.saving.winfo_manager()
    consult._discard()
    consult.update()
    assert not consult.saving.changed and consult.rcp_list.get(0, "end") == ("one@example.com",) and consult.interval_var.get() == "3"
    consult._close()
    assert said.titles == [] and not _alive(consult)


def test_a_consult_save_that_failed_is_not_reported_as_saved(consult, said, monkeypatch, tmp_path):
    monkeypatch.setattr(consult_query, "save_config", lambda _cfg: False)
    consult._test_run()
    assert said.titles == ["沒有儲存"] and not (tmp_path / "RUNNOW_FLAG").exists()
    assert consult.note.cget("text") == ""


def test_save_config_says_whether_it_was_written(monkeypatch):
    monkeypatch.setattr(consult_query, "atomic_write_json", lambda *_a: None)
    assert consult_query.save_config({}) is True

    def locked(*_a):
        raise PermissionError("locked")
    monkeypatch.setattr(consult_query, "atomic_write_json", locked)
    assert consult_query.save_config({}) is False


def test_recipients_are_checked_before_they_are_added(consult):
    for text, kept in (("one@example.com", False), ("ONE@example.com", False), ("nobody", False),
                       ("three@example.com;four@example.com", False), ("three@example.com,", False), ("two@example.com", True)):
        consult.rcp_entry.delete(0, "end")
        consult.rcp_entry.insert(0, text)
        consult._add_rcp()
        assert (text in consult.rcp_list.get(0, "end")) is (kept or text == "one@example.com")
        assert bool(consult.rcp_note.cget("text")) is not kept


def test_the_footer_stays_visible_whatever_the_page_holds(tk_root):
    tk_root.geometry("500x300+0+0")
    pages = SidePages(tk_root)
    pages.pack(fill="both", expand=True)
    try:
        from tkinter import ttk
        for title in ("長的", "短的"):
            body = pages.add(title)
            for _ in range(60 if title == "長的" else 1):
                ttk.Label(body, text=title).pack()
        button = ttk.Button(pages.footer, text="儲存")
        button.pack()
        for title in ("長的", "短的"):
            pages.open(title)
            tk_root.update()
            assert button.winfo_rooty() + button.winfo_height() <= tk_root.winfo_rooty() + tk_root.winfo_height()
    finally:
        pages.destroy()


@pytest.fixture
def service(tmp_path):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"r_members": [{"id": "A", "name": "甲"}, {"id": "B", "name": "乙"}],
                         "vs_members": [{"id": "D", "name": "丁"}], "pgy_members": [{"id": "P1"}]})
    return RosterService(storage)


@pytest.mark.parametrize("kind", [CalendarDutyTab, DayScheduleTab])
def test_the_status_line_is_never_pushed_out_of_the_window(tk_root, service, kind):
    tk_root.geometry("1100x600+0+0")
    tab = kind(tk_root, service, SimpleNamespace(ym="2026-10"))
    tab.pack(fill="both", expand=True)
    try:
        tk_root.update()
        status = tab._status
        assert status.winfo_height() > 10
        assert status.winfo_rooty() + status.winfo_height() <= tk_root.winfo_rooty() + tk_root.winfo_height()
    finally:
        tab.destroy()


def test_every_monthly_action_is_still_reachable(tk_root, service):
    tab = DayScheduleTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    try:
        found = []
        for button in tab._edit_btns:
            name = str(button.cget("text"))
            if button.winfo_class() == "TMenubutton":
                menu = button.nametowidget(button.cget("menu"))
                found += [f"{name} {menu.entrycget(i, 'label')}" for i in range(menu.index("end") + 1)]
            else:
                found.append(name)
        assert sorted(found) == sorted([
            "PGY 當月人員…", "PGY 請假…", "PGY 時段工作…", "PGY 照光調整…", "PGY apply 本科…", "Clerk 請假…",
            "外訓 當月人員…", "外訓 請假…", "家醫科 當月人員…", "家醫科 請假…", "家醫科 可跟診時段…",
            "門診停診…", "指定多跟醫師…"])
    finally:
        tab.destroy()


@pytest.fixture
def warnings(tk_root):
    pointed = []
    panel = WarningList(tk_root, pointed.append)
    panel.pointed = pointed
    panel.place(x=0, y=0, width=300)
    tk_root.update()
    yield panel
    panel.destroy()


def _said(panel):
    return [panel.itemcget(item, "text") for item in panel.find_all() if panel.type(item) == "text"]


def test_a_long_warning_can_be_read_in_full(warnings, tk_root):
    text = "這是一句很長、一行放不下的警告。" * 5
    warnings.fill([Warn(text, "error")], "沒有警告")
    tk_root.update()
    _head, item = [i for i in warnings.find_all() if warnings.type(i) == "text"]
    rows = warnings.itemcget(item, "text").split("\n")
    assert "".join(rows) == text and len(rows) > 2
    assert not any(row[0] in "，。、；）" for row in rows)          # 標點不放在一行的開頭
    left, _top, right, bottom = warnings.bbox(item)
    assert left >= 0 and right <= 300 and bottom <= int(warnings.cget("height"))
    warnings.fill([], "沒有警告")
    assert _said(warnings) == ["沒有警告"]


def test_the_colour_tells_how_serious_a_warning_is(warnings):
    assert warnings.fill([Warn(kind, kind) for kind in ("info", "warn", "stop")], "沒有警告") == 2
    heads = {warnings.itemcget(i, "text"): warnings.itemcget(i, "fill") for i in warnings.find_all() if warnings.type(i) == "text"}
    assert heads["一定要改，不改不能定案　1"] == WARN_SEVERITY_FG["stop"]
    assert heads["請看一下　1"] == WARN_SEVERITY_FG["warn"] and heads["只是告訴你　1　展開"] == WARN_SEVERITY_FG["info"]
    assert list(heads) == ["一定要改，不改不能定案　1", "stop", "請看一下　1", "warn", "只是告訴你　1　展開"]
    warnings._press(2)
    assert _said(warnings)[-2:] == ["只是告訴你　1　收合", "info"]


def test_warnings_that_block_come_first(tk_root, service, monkeypatch):
    found = [Precheck("info", "x", "參考"), Precheck("warn", "x", "注意"), Precheck("error", "x", "擋下")]
    monkeypatch.setattr(service, "quick_validate", lambda scope, _ym: found if scope == "r" else [])
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    try:
        assert tab._warnings.texts() == ["擋下", "注意", "參考"]
    finally:
        tab.destroy()


def test_many_warnings_open_with_one_click(warnings):
    warnings.fill([Warn(f"第 {n} 則") for n in range(16)], "沒有警告")
    assert _said(warnings) == ["請看一下　16", *(f"第 {n} 則" for n in range(10)), "還有 6 則，全部顯示"]
    warnings._press(10)
    assert _said(warnings) == ["請看一下　16", *(f"第 {n} 則" for n in range(16)), "收合"]
    warnings._press(16)
    assert len(_said(warnings)) == 12 and warnings.pointed == []
    warnings.fill([Warn(f"第 {n} 則", "stop") for n in range(16)], "沒有警告")
    assert len(_said(warnings)) == 12 and _said(warnings)[0].endswith("16")     # 不改不能定案的也先列十則，標題寫共幾則


def test_a_warning_with_a_date_points_at_the_calendar(warnings):
    days = days_in("週末連休段 1/2-3 排給不同人", "2027-01")
    warnings.fill([Warn("沒有日期"), Warn("有日期", line="r", days=days)], "沒有警告")
    warnings._press(0)
    warnings._press(1)
    assert warnings.pointed == [(date(2027, 1, 2), date(2027, 1, 3))]
    assert "一線" in _said(warnings)


@pytest.mark.parametrize(("text", "days"), [
    ("1/9 排的 K 不在名單", [9]), ("週末連休段 1/30-31 有日期未排班", [30, 31]), ("2027-01-05 上午：切片室今天沒有開放", [5]),
    ("P1 2027-W01 跟診 8 次", [4, 5, 6, 7, 8, 9, 10]), ("P1 2026-W53 跟診 1 次", [1, 2, 3]), ("2/3 是下個月", []),
    ("每人平均 1/2027/01 班", []), ("成員名單為空", [])])
def test_dates_in_a_warning(text, days):
    assert [day.day for day in days_in(text, "2027-01")] == days


def test_dates_are_written_the_way_people_say_them():
    assert plain_dates("P1 2027-W01 跟診、2027-01-05 上午") == "P1 1/4 那週 跟診、1/5 上午"
    assert plain_dates("壞掉的 2027-W99") == "壞掉的 2027-W99"


def test_clicking_a_warning_frames_the_day(tk_root, service, monkeypatch):
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    try:
        tab.place(x=0, y=0, width=1200, height=300)              # 矮到要捲動才看得到月底
        tk_root.update()
        framed = lambda: [tab._board.canvas.coords(i) for i in tab._board.canvas.find_withtag("pointed")]
        tab._board.point((date(2026, 10, 30), date(2026, 10, 31)))
        assert len(framed()) == 2
        canvas = tab._board.canvas
        assert canvas.canvasy(0) <= framed()[0][1] and framed()[0][3] <= canvas.canvasy(canvas.winfo_height()) + 1
        tab._board.point((date(2026, 10, 1),))
        assert len(framed()) == 1 and framed()[0][1] >= canvas.canvasy(0)
        tab._board._unpoint()
        assert not framed()
    finally:
        tab.destroy()


def test_the_frame_stays_when_the_calendar_comes_back_at_another_size(tk_root, service):
    window = tk.Toplevel(tk_root)
    try:
        window.geometry("1200x700+0+0")
        tab = DayScheduleTab(window, service, SimpleNamespace(ym="2026-10"))
        tab.pack(fill="both", expand=True)
        window.update()
        tab._show_view("list")
        window.geometry("1000x600+0+0")
        window.update()
        tab._show_days((date(2026, 10, 30),))
        window.update()                                          # 大小變了會重畫，但在畫框線之前就畫好了
        canvas = tab._board.canvas
        (frame,) = canvas.find_withtag("pointed")
        assert canvas.canvasy(0) <= canvas.coords(frame)[1] and canvas.coords(frame)[2] <= canvas.winfo_width()
    finally:
        window.destroy()


def test_the_arrow_keys_do_nothing_without_warnings(warnings, tk_root):
    warnings.fill([], "沒有警告")
    for key in ("<Down>", "<Up>"):
        warnings.focus_force()
        tk_root.update()
        warnings.event_generate(key)
    warnings._hover(warnings._row_at(5))
    assert warnings._over == -1 and not str(tk_root.cget("cursor"))
    warnings.fill([Warn("一", days=(date(2026, 9, 30),)), Warn("二", days=(date(2026, 10, 1),))], "沒有警告")      # 有日期的照日期排
    for _ in range(3):
        warnings.focus_force()                  # 別的視窗可能剛好搶走焦點，按鍵就送不到
        tk_root.update()
        warnings.event_generate("<Down>")
    assert warnings._over == 1 and not str(tk_root.cget("cursor"))      # 手指游標只跟著滑鼠
    warnings._hover(1)
    assert str(tk_root.cget("cursor")) == "hand2"
    warnings._hover(-1)
    assert not str(tk_root.cget("cursor"))
    warnings._point(1)
    warnings.event_generate("<Return>")
    assert warnings.pointed == [(date(2026, 10, 1),)]


def test_the_member_chips_are_updated_not_rebuilt(tk_root, service):
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    try:
        before = dict(tab._legend_chips)
        assert before
        service.set_cell("r", "2026-10", date(2026, 10, 14), "A")
        tab.refresh()
        assert tab._legend_chips == before and tab._legend_chips["r", "A"].cget("text").endswith("1/0")
    finally:
        tab.destroy()


def test_every_setting_has_a_category(tk_root, service):
    tab = SettingsTab(tk_root, service)
    try:
        assert list(tab._pages._pages) == ["人員名單", "值班規則", "國定假日", "門診週模板", "教學排班", "點數累計差"]
        service.update_holiday_duty(lambda table: table["r"].update({date(2026, 10, 9): "A"}))
        tab.on_shown()
        assert len(tab._hol_tree.get_children()) == 1
    finally:
        tab.destroy()


def test_right_clicking_all_day_leaves_one_menu(tk_root, service, monkeypatch):
    monkeypatch.setattr(autoclock.tk.Menu, "tk_popup", lambda *_a: None)
    tab = CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2026-10"))
    try:
        event = SimpleNamespace(x_root=0, y_root=0, num=3)
        menus = []
        for _ in range(4):
            tab._on_press(event, date(2026, 10, 14), "r")
            tab._on_press(event, date(2026, 10, 17), "biopsy")
            menus.append(sum(child.winfo_class() == "Menu" for child in tab.winfo_children()))
        assert menus == [1] * 4
    finally:
        tab.destroy()
