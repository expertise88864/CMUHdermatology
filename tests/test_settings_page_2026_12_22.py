"""設定分頁：分類、會存到什麼、有沒有修改、捨棄與關閉視窗。"""
import queue
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from cmuh_common import settings_defaults as sd
from main_window import settings_page, settings_tab
from main_window.settings_page import ABOUT, ALERTS, CHECKS, DOCTORS, GENERAL, SettingsPageMixin
from main_window.settings_tab import SettingsTabMixin


class _Window(SettingsPageMixin, SettingsTabMixin):
    def __init__(self, root):
        self.root, self.calls = root, []
        self.threshold_settings = sd.default_threshold_settings()
        self.r_doctor_map = {"R1": {"name": "趙安"}, "R4": {"name": "李和"}}
        self.doctors_list = [{"name": "林書宇", "doc_no": "D20", "notifications": True},
                             {"name": "陳怡安", "doc_no": "D3", "notifications": False}]
        self.alert_email_recipients = ["duty@example.com"]
        for name in ("alert_shen_enabled", "alert_chen_enabled", "alert_huang_enabled", "alert_hsieh_enabled",
                     "out_of_hospital_var"):
            setattr(self, name, tk.BooleanVar(root, False))
        self.quick_text_f8_var = tk.StringVar(root, "abc")
        self.ui_font_scale_var = tk.DoubleVar(root, 1.0)
        self.status_text = tk.StringVar(root)
        self.ui_queue = queue.Queue()
        self.val_out_of_hospital = False
        self.f_md = self.f_sm = 9
        self.marks = []
        self.sidebar = SimpleNamespace(nav=SimpleNamespace(mark=lambda title, on: self.marks.append((title, on))))
        self._settings_promo_loaded = self._settings_promo_loading = True

    def __getattr__(self, name):        # 其餘向主視窗借用的方法只記下有沒有被呼叫
        if name in ("setup_hotkeys", "update_clock_status_from_web", "_sync_alert_enabled_snapshot", "refresh_all_calendars",
                    "_trigger_refresh", "_publish_doctor_list", "_show_notice", "shutdown_app", "_blackout_now",
                    "_submit_update_check"):
            return lambda *_a, **_k: self.calls.append(name)
        raise AttributeError(name)


@pytest.fixture
def window(tk_root, monkeypatch, tmp_path):
    window = _Window(tk_root)
    window.written = {}
    monkeypatch.setattr(settings_tab, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(settings_tab, "_settings_load_failed", lambda: set())
    monkeypatch.setattr(settings_tab, "_settings_recovery_incomplete", lambda: None)
    monkeypatch.setattr(settings_tab, "_doctors_overwrite_done_write", lambda: (str(tmp_path / "done.json"), {}))
    monkeypatch.setattr(settings_tab, "_atomic_write_json_multi", lambda writes: window.written.update(
        {path.replace("\\", "/").rsplit("/", 1)[1]: value for path, value in writes}))
    tk_root.geometry("1000x700+0+0")
    frame = ttk.Frame(tk_root)
    frame.place(x=0, y=0, width=940, height=640)
    window._create_settings_tab(frame)
    tk_root.update()
    yield window
    tk_root.update()
    frame.destroy()


def _words(widget):
    out = []
    for child in widget.winfo_children():
        if isinstance(child, (ttk.Label, ttk.Button, ttk.Checkbutton)):
            out.append(str(child.cget("text")))
        out += _words(child)
    return out


def _press(widget, what):
    """按下按鈕（給文字），或撥動開關（給變數）。"""
    for child in widget.winfo_children():
        if (isinstance(child, ttk.Button) and str(child.cget("text")) == what
                or isinstance(child, ttk.Checkbutton) and str(child.cget("variable")) == str(what)):
            child.invoke()
            return True
        if _press(child, what):
            return True
    return False


def _changed(window):
    window.root.update()
    return window._settings_note.cget("text") == "有修改還沒儲存"


def test_only_the_open_category_is_drawn(window):
    assert _words(window._settings_frames[GENERAL]) and not _words(window._settings_frames[CHECKS])
    for title in (DOCTORS, ALERTS, CHECKS, ABOUT, GENERAL):
        window._open_settings_category(title)
        window.root.update()
        assert [t for t, f in window._settings_frames.items() if f.winfo_ismapped()] == [title]


def test_saving_without_opening_any_category_keeps_everything(window):
    """最重要的一條：沒點過的分類，存檔時不可以變成空白。"""
    window.save_all_settings()
    assert [(d["doc_no"], d["name"], d["notifications"]) for d in window.written["doctors.json"]] == [
        ("D3", "陳怡安", False), ("D20", "林書宇", True)]
    saved, defaults = window.written["threshold_settings.json"], sd.default_threshold_settings()
    assert saved["alert_email_recipients"] == ["duty@example.com"]
    keys = [key for _switch, _name, sessions in settings_page._ALERT_DOCTORS for key in sessions]
    assert {k: str(saved[k]) for k in keys} == {k: str(defaults.get(k, "")) for k in keys}
    assert window.written["r_doctor_settings.json"]["R1"] == {"name": "趙安"}


def test_the_page_offers_every_threshold_the_program_uses():
    from cmuh_common.threshold_policy import DEFAULT_THRESHOLDS
    shown = {key for _switch, _name, sessions in settings_page._ALERT_DOCTORS for key in sessions}
    assert set(DEFAULT_THRESHOLDS) <= shown


def test_the_four_sessions_of_shen_are_on_the_page(window):
    window._open_settings_category(ALERTS)
    words = [w.strip() for w in _words(window._settings_frames[ALERTS])]
    start = words.index("沈冠宇")
    assert [w for w in words[start + 1:start + 5] if w] == ["週一上午", "週一下午", "週三下午", "週三晚上"]
    assert "張廖年峰" not in words          # 使用者 2026-08-05：不再提醒


@pytest.mark.parametrize("edit", [
    lambda w: w.threshold_entries["shen_wed_night"].set("90"),
    lambda w: w.r_doctor_entries["R2"]["name_var"].set("錢平"),
    lambda w: w.alert_chen_enabled.set(True),
    lambda w: w.quick_text_f8_var.set("xyz"),
    lambda w: w.root.globalsetvar(str(w.ui_font_scale_var), "1.2."),
    lambda w: (w.new_doctor_code_var.set("D7"), w.new_doctor_name_var.set("張以恩"), w._add_doctor()),
    lambda w: (w._open_settings_category(ALERTS), w.alert_mail_entry.insert(0, "b@example.com"), w._add_alert_mail()),
    lambda w: (w.alert_mail_listbox.selection_set(0), w._del_alert_mail()),
])
def test_every_kind_of_edit_is_noticed_and_can_be_discarded(window, edit):
    assert not _changed(window)
    before = window._settings_values()
    edit(window)
    assert _changed(window) and window.marks[-1] == ("設定", True)
    window._discard_settings_changes()
    assert not _changed(window) and window.marks[-1] == ("設定", False)
    assert window._settings_values() == before
    assert not window.written


def test_putting_the_old_value_back_is_not_a_change(window):
    window.quick_text_f8_var.set("xyz")
    assert _changed(window)
    window.quick_text_f8_var.set("abc")
    assert not _changed(window)


def test_saving_clears_the_mark(window):
    window.threshold_entries["shen_wed_night"].set("90")
    assert _changed(window)
    window.save_all_settings()
    assert not _changed(window)
    assert str(window.written["threshold_settings.json"]["shen_wed_night"]) == "90"


def test_a_wrong_number_is_shown_where_it_can_be_fixed(window, monkeypatch):
    said = []
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda _t, text, **_k: said.append(text))
    window.threshold_entries["shen_wed_night"].set("abc")
    window.save_all_settings()
    assert "[沈冠宇] 週三晚上" in said[0] and not window.written
    assert window._settings_category.get() == ALERTS and _changed(window)


@pytest.mark.parametrize("typed", ["", "1.2.", "9", "0"])
def test_a_wrong_font_size_is_explained_and_nothing_is_saved(window, monkeypatch, typed):
    """打到一半就按關閉再選「是」，以前會什麼都沒說，視窗也關不掉。"""
    said = []
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda _t, text, **_k: said.append(text))
    monkeypatch.setattr(settings_page.messagebox, "askyesnocancel", lambda *_a, **_k: True)
    window._open_settings_category(ALERTS)
    window.root.globalsetvar(str(window.ui_font_scale_var), typed)
    window._close_window()
    assert "字體大小" in said[0] and not window.written and "shutdown_app" not in window.calls
    assert window._settings_category.get() == GENERAL
    window.ui_font_scale_var.set(1.2)
    window._close_window()
    assert window.written["threshold_settings.json"]["ui_font_scale"] == 1.2 and "shutdown_app" in window.calls


def test_ticking_an_alert_does_not_take_effect_before_saving(window):
    """勾一下還沒儲存，背景就照新的開關寄信是錯的（2026-08-08 外審）。"""
    window._open_settings_category(ALERTS)
    assert _press(window._settings_frames[ALERTS], window.alert_chen_enabled) and window.alert_chen_enabled.get()
    window.root.update()
    assert window.calls == []
    window.save_all_settings()
    assert "_sync_alert_enabled_snapshot" in window.calls


def test_outside_mode_takes_effect_at_once_and_is_undone_by_discarding(window):
    assert _press(window._settings_frames[GENERAL], window.out_of_hospital_var)
    assert window.val_out_of_hospital is True and window.calls == ["setup_hotkeys"]
    assert window.ui_queue.qsize() == 1             # 打卡燈號變灰
    window._discard_settings_changes()
    assert window.val_out_of_hospital is False
    assert window.calls == ["setup_hotkeys", "setup_hotkeys", "update_clock_status_from_web"]


def test_the_black_screen_button_is_on_the_first_page(window):
    assert _press(window._settings_frames[GENERAL], "立即黑螢幕") and window.calls == ["_blackout_now"]


def test_the_check_page_shows_his_version_and_the_operation_log(window):
    window._open_settings_category(CHECKS)
    words = _words(window._settings_frames[CHECKS])
    assert {"重新整理", "重新校正", "檢查稽核帳本", "監看會診查詢和打卡程式"} <= set(words)


@pytest.mark.parametrize("answer, saved, closed", [(True, True, True), (False, False, True), (None, False, False)])
def test_closing_asks_first_when_something_is_not_saved(window, monkeypatch, answer, saved, closed):
    asked = []
    monkeypatch.setattr(settings_page.messagebox, "askyesnocancel", lambda *a, **_k: asked.append(a) or answer)
    window.quick_text_f8_var.set("xyz")
    window._close_window()
    assert len(asked) == 1 and bool(window.written) is saved and ("shutdown_app" in window.calls) is closed


def test_closing_stays_open_when_saving_was_refused(window, monkeypatch):
    monkeypatch.setattr(settings_page.messagebox, "askyesnocancel", lambda *_a, **_k: True)
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda *_a, **_k: None)
    window.threshold_entries["shen_wed_night"].set("abc")
    window._close_window()
    assert "shutdown_app" not in window.calls


def test_closing_without_changes_or_without_opening_settings_never_asks(window, monkeypatch, tk_root):
    monkeypatch.setattr(settings_page.messagebox, "askyesnocancel", lambda *_a, **_k: pytest.fail("不必問"))
    window._close_window()
    untouched = _Window(tk_root)
    untouched._close_window()
    assert window.calls == untouched.calls == ["shutdown_app"]
