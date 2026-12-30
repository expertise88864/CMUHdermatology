"""設定分頁：分類、會存到什麼、有沒有修改、捨棄與關閉視窗。"""
import json
import queue
import threading
import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme
from cmuh_common import doctor_directory, doctor_lists, settings_defaults as sd
from main_window import settings_page, settings_tab
from main_window.settings_page import ABOUT, ALERTS, CHECKS, DOCTORS, GENERAL, LOG, SettingsPageMixin
from main_window.settings_tab import SettingsTabMixin


class _Window(SettingsPageMixin, SettingsTabMixin):
    def __init__(self, root):
        self.root, self.calls, self.remembered = root, [], []
        self._remember_letters = lambda name, page, built: self.remembered.append((name, built))
        self.threshold_settings = sd.default_threshold_settings() | {"stop_alerts": {"林書宇": {"2晚上": 100}}}
        self._doctor_data_lock, self.all_doctors_data = threading.Lock(), {}
        self.r_doctor_map = {"R1": {"name": "趙安"}, "R4": {"name": "李和"}}
        self.doctors_list = [{"name": "林書宇", "doc_no": "D20", "notifications": True},
                             {"name": "陳怡安", "doc_no": "D3", "notifications": False}]
        self.shown_department = doctor_lists.load().department
        self.alert_email_recipients = ["duty@example.com"]
        self.out_of_hospital_var = tk.BooleanVar(root, False)
        self.quick_text_f8_var = tk.StringVar(root, "abc")
        self.ui_font_scale_var = tk.DoubleVar(root, 1.0)
        self.status_text = tk.StringVar(root)
        self.ui_queue = queue.Queue()
        self.val_out_of_hospital = False
        self.f_md = self.f_sm = 9
        self.marks = []
        self.sidebar = SimpleNamespace(nav=SimpleNamespace(mark=lambda title, on: self.marks.append((title, on))))
        self._settings_promo_loaded = self._settings_promo_loading = True

    def _create_log_tab(self, parent):
        ttk.Label(parent, text="一行紀錄").pack()

    def __getattr__(self, name):        # 其餘向主視窗借用的方法只記下有沒有被呼叫
        if name in ("setup_hotkeys", "update_clock_status_from_web", "_sync_alert_enabled_snapshot", "refresh_all_calendars",
                    "_trigger_refresh", "_publish_doctor_list", "_show_notice", "shutdown_app", "_blackout_now",
                    "_submit_update_check", "_department_changed", "_show_kept_diagnoses"):
            return lambda *_a, **_k: self.calls.append(name)
        raise AttributeError(name)


@pytest.fixture
def window(tk_root, monkeypatch, tmp_path):
    monkeypatch.setattr(doctor_lists, "get_conf_path", lambda name: str(tmp_path / name))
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
    return bool(window._saving.changed)


def test_only_the_open_category_is_drawn(window):
    assert _words(window._settings_frames[GENERAL]) and not _words(window._settings_frames[CHECKS])
    for title in (DOCTORS, ALERTS, LOG, CHECKS, ABOUT, LOG, GENERAL):
        window._open_settings_category(title)
        window.root.update()
        assert [t for t, f in window._settings_frames.items() if f.winfo_ismapped()] == [title]


def test_saving_without_opening_any_category_keeps_everything(window):
    """最重要的一條：沒點過的分類，存檔時不可以變成空白。"""
    window.save_all_settings()
    assert [(d["doc_no"], d["name"], d["notifications"]) for d in window.written["doctors.json"]] == [
        ("D3", "陳怡安", False), ("D20", "林書宇", True)]
    saved = window.written["threshold_settings.json"]
    assert saved["alert_email_recipients"] == ["duty@example.com"]
    assert saved["stop_alerts"] == {"林書宇": {"2晚上": 100}}
    assert window.written["r_doctor_settings.json"]["R1"] == {"name": "趙安"}


def _labels(widget):
    return [w.strip() for w in _words(widget)]


def test_the_log_fills_the_page_and_has_nothing_to_save(window):
    window._open_settings_category(LOG)
    window.root.update()
    assert "一行紀錄" in _words(window._settings_frames[LOG])
    assert not any(part.winfo_ismapped() for part in window._settings_footer)
    window._open_settings_category(GENERAL)
    window.root.update()
    assert all(part.winfo_ismapped() for part in window._settings_footer)


def test_a_new_computer_reminds_about_nobody(window):
    window.threshold_settings.pop("stop_alerts")
    window._fill_alerts()
    window._open_settings_category(ALERTS)
    assert window.alert_table.value() == {} and any("還沒有醫師" in w for w in _words(window.alert_table))


def test_adding_a_doctor_looks_up_the_clinics_and_lists_them(window):
    """使用者 2026-12-23：從醫師名單選，選了馬上查他每週的診次，各自填人數。"""
    window._open_settings_category(ALERTS)
    table = window.alert_table
    table._offer()
    assert list(table.chooser.cget("values")) == ["陳怡安"]         # 已經在表裡的不再列
    table.chooser.set("陳怡安")
    table._chosen()
    assert table.chooser.get() == "加入醫師…" and window.calls == ["_trigger_refresh"]
    assert any("正在查他的診次" in w for w in _words(table))
    monday = date.today() + timedelta(days=7 - date.today().weekday())
    window.all_doctors_data["D3"] = {
        monday: [{"session": "下午", "count": 41}, {"session": "晚上", "count": "休診"}],
        monday + timedelta(days=7): [{"session": "下午", "count": 9}],
        monday + timedelta(days=3): [{"session": "上午", "count": 20}],
        monday - timedelta(days=30): [{"session": "上午", "count": 77}]}
    window.root.update()
    window._clinics_updated()
    words = _labels(table)
    assert [w for w in words if w.startswith("週")] == [f"週{day}" for day in "一二三四五六"]      # 沒有人週日看診就不列週日
    assert set(table._counts) == {("林書宇", (2, "晚上")), ("陳怡安", (0, "下午")), ("陳怡安", (3, "上午"))}
    red = str(theme.STOPPED.ink)
    assert str(table._counts["陳怡安", (0, "下午")].cget("foreground")) != red
    table._limits["陳怡安"][0, "下午"].set("41")
    assert str(table._counts["陳怡安", (0, "下午")].cget("foreground")) == red          # 到了就變紅
    assert "41 人" in words and "9 人" not in words          # 最近的一診
    assert _changed(window)
    table._limits["陳怡安"][0, "下午"].set("60")
    window.save_all_settings()
    assert window.written["threshold_settings.json"]["stop_alerts"] == {"林書宇": {"2晚上": 100}, "陳怡安": {"0下午": 60}}


def test_new_numbers_do_not_disturb_typing(window, monkeypatch):
    window._open_settings_category(ALERTS)
    window.root.update()
    table, monday = window.alert_table, date.today() + timedelta(days=7 - date.today().weekday())
    entry = next(w for w in _all(table) if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox))
    focus, real = [str(entry)], table.tk

    class Tk:                                            # 只回答「游標在哪」；其他照舊
        def call(self, *args):
            return focus[0] if args[0] == "focus" else real.call(*args)

        def __getattr__(self, name):
            return getattr(real, name)

    monkeypatch.setattr(table, "tk", Tk())
    window.all_doctors_data["D20"] = {monday: [{"session": "上午", "count": 20}]}
    table.refresh()
    assert entry.winfo_exists() and "週一上午" not in _labels(table)
    window.all_doctors_data["D20"] = {monday + timedelta(days=2): [{"session": "晚上", "count": 88}]}
    table.refresh()
    assert entry.winfo_exists() and "88 人" in _labels(table)


def test_removing_a_doctor_stops_the_reminder_after_saving(window):
    window._open_settings_category(ALERTS)
    assert _press(window.alert_table, "移除") and _changed(window)
    window.save_all_settings()
    assert window.written["threshold_settings.json"]["stop_alerts"] == {}


def test_every_recipient_is_on_the_page(window):
    mails = [f"person{n}@example.com" for n in range(9)]
    window.alert_mails.set(mails)
    window._open_settings_category(ALERTS)
    window.root.update()
    shown = [w for w in _all(window.alert_mails) if isinstance(w, ttk.Label) and str(w.cget("text")) in mails]
    assert [str(w.cget("text")) for w in shown] == mails and all(w.winfo_ismapped() for w in shown)


@pytest.mark.parametrize("typed, says", [("nobody", "格式不對"), ("DUTY@example.com", "已經在上面"), ("a@b.tw", "")])
def test_a_wrong_or_repeated_address_is_explained(window, typed, says):
    window.alert_mails.entry.insert(0, typed)
    window.alert_mails.add()
    note = window.alert_mails.note.cget("text")
    assert (says in note if says else not note) and (typed in window.alert_mails.value()) is not bool(says)


def test_every_doctor_is_shown_without_an_inner_scroll_bar(window):
    window.doctors_list = [{"name": f"醫師{n}", "doc_no": f"D{n}"} for n in range(23)]
    window.refresh_doctors_treeview()
    assert int(window.doctors_tree.cget("height")) == 23


def _all(widget):
    return [widget] + [found for child in widget.winfo_children() for found in _all(child)]


@pytest.mark.parametrize("edit", [
    lambda w: w.alert_table._limits["林書宇"][2, "晚上"].set("90"),
    lambda w: w.r_doctor_entries["R2"]["name_var"].set("錢平"),
    lambda w: w.alert_table.add("陳怡安"),
    lambda w: w.alert_table.remove("林書宇"),
    lambda w: w.quick_text_f8_var.set("xyz"),
    lambda w: w.root.globalsetvar(str(w.ui_font_scale_var), "1.2."),
    lambda w: (w.new_doctor_code_var.set("D7"), w.new_doctor_name_var.set("張以恩"), w._add_doctor()),
    lambda w: (w.alert_mails.entry.insert(0, "b@example.com"), w.alert_mails.add()),
    lambda w: w.alert_mails.remove("duty@example.com"),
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
    window.alert_table._limits["林書宇"][2, "晚上"].set("90")
    assert _changed(window)
    window.save_all_settings()
    assert not _changed(window)
    assert window.written["threshold_settings.json"]["stop_alerts"] == {"林書宇": {"2晚上": 90}}


def test_the_f4_menu_can_be_changed(window):
    orders = window.order_list
    codes = [row.code for row in orders.value()]
    orders.move(2, 1)
    orders.remove(0)
    orders.add()
    assert _changed(window)
    name, code = orders._rows[-1]
    name.set(" 新的醫令 ")
    code.set("51005")
    window.save_all_settings()
    saved = window.written["threshold_settings.json"]["order_menu"]
    assert [one["code"] for one in saved] == [codes[2], codes[1], *codes[3:], "51005"] and saved[-1]["name"] == "新的醫令"
    assert not _changed(window)


def test_a_wrong_code_in_the_f4_menu_is_not_saved(window, monkeypatch):
    said = []
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda _t, text, **_k: said.append(text))
    window.order_list._rows[1][1].set("5102l")
    window.save_all_settings()
    assert "第 2 項" in said[0] and not window.written and window._settings_category.get() == "F4 醫令"
    window._discard_settings_changes()
    assert window.order_list.value()[1].code == "51021" and not _changed(window)


def test_a_wrong_number_is_shown_where_it_can_be_fixed(window, monkeypatch):
    said = []
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda _t, text, **_k: said.append(text))
    window.alert_table._limits["林書宇"][2, "晚上"].set("abc")
    window.save_all_settings()
    assert "[林書宇] 週三晚上" in said[0] and not window.written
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


def test_adding_a_doctor_does_not_take_effect_before_saving(window):
    """還沒儲存，背景就照新的名單寄信是錯的（2026-08-08 外審）。"""
    window._open_settings_category(ALERTS)
    window.alert_table.add("陳怡安")
    window.root.update()
    assert "_sync_alert_enabled_snapshot" not in window.calls and "陳怡安" not in window.threshold_settings["stop_alerts"]
    window.save_all_settings()
    assert "_sync_alert_enabled_snapshot" in window.calls and "陳怡安" in window.threshold_settings["stop_alerts"]


def test_outside_mode_takes_effect_and_is_saved_at_once(window, tmp_path):
    window.quick_text_f8_var.set("還沒存的字")
    assert _press(window._settings_frames[GENERAL], window.out_of_hospital_var)
    assert window.val_out_of_hospital is True and window.calls == ["setup_hotkeys"]
    assert window.ui_queue.qsize() == 1             # 打卡燈號變灰
    saved = json.loads((tmp_path / "threshold_settings.json").read_text(encoding="utf-8"))
    assert saved["out_of_hospital_mode"] is True and saved["quick_text_f8"] != "還沒存的字"
    assert _changed(window)                         # 另外那一項仍然算還沒儲存
    window._discard_settings_changes()
    assert window.val_out_of_hospital is True and not _changed(window)
    assert _press(window._settings_frames[GENERAL], window.out_of_hospital_var)
    assert window.calls == ["setup_hotkeys", "setup_hotkeys", "update_clock_status_from_web"]


@pytest.mark.parametrize("broken", ["read", "write"])
def test_outside_mode_that_could_not_be_saved_is_said(window, monkeypatch, broken):
    def locked(*_a, **_k):
        raise PermissionError("locked")
    if broken == "read":
        monkeypatch.setattr(settings_tab, "_settings_load_failed", lambda: {"threshold_settings.json"})
        monkeypatch.setattr(settings_tab, "_atomic_write_json", lambda *_a, **_k: pytest.fail("讀不到的設定檔不可以蓋掉"))
    else:
        monkeypatch.setattr(settings_tab, "_atomic_write_json", locked)
    assert _press(window._settings_frames[GENERAL], window.out_of_hospital_var)
    assert window.val_out_of_hospital is True and window.calls == ["setup_hotkeys", "_show_notice"]
    assert window.threshold_settings["out_of_hospital_mode"] is False


def test_the_save_button_is_there_only_when_something_was_changed(window):
    def save_button():
        window.root.update()
        return [w for w in _all(window._saving) if isinstance(w, ttk.Button) and w.winfo_ismapped() and w.cget("text") == "儲存"]
    assert not save_button() and window._saving.note.cget("text") == "設定都已儲存"
    window.quick_text_f8_var.set("xyz")
    window.root.update()
    assert save_button()
    for title in (LOG, CHECKS, ABOUT):                      # 只能看的分類也看得到，才不會忘記
        window._open_settings_category(title)
        assert save_button()
    window._discard_settings_changes()
    window.root.update()
    assert not save_button() and not any(part.winfo_ismapped() for part in window._settings_footer)


def test_the_black_screen_button_is_on_the_first_page(window):
    assert _press(window._settings_frames[GENERAL], "立即黑螢幕") and window.calls == ["_blackout_now"]


def test_the_check_page_shows_his_version_and_the_operation_log(window):
    window._open_settings_category(CHECKS)
    words = _words(window._settings_frames[CHECKS])
    assert {"重新整理", "新版沒問題", "檢查紀錄", "監看會診查詢和打卡程式"} <= set(words)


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
    window.alert_table._limits["林書宇"][2, "晚上"].set("abc")
    window._close_window()
    assert "shutdown_app" not in window.calls


def test_closing_without_changes_or_without_opening_settings_never_asks(window, monkeypatch, tk_root):
    monkeypatch.setattr(settings_page.messagebox, "askyesnocancel", lambda *_a, **_k: pytest.fail("不必問"))
    window._close_window()
    untouched = _Window(tk_root)
    untouched._close_window()
    assert window.calls == untouched.calls == ["shutdown_app"]


# ── 總覽顯示哪一科（2026-12-24 使用者）──────────────────────────────
def _choose(window, group, department):
    window._open_settings_category(DOCTORS)
    window._group_box.set(group)
    window._group_chosen()
    window._department_box.set(department)
    window._department_chosen()


def _codes(department):
    return {doctor.code for doctor in doctor_directory.of(department)}


def _listed(window):
    return {code for code, _name in window._doctor_rows()}


def test_choosing_a_department_brings_in_all_its_doctors_after_saving(window):
    _choose(window, "外科", "骨科部")
    assert _listed(window) == _codes("骨科部") and _changed(window) and window.doctors_list[0]["name"] == "林書宇"
    assert "林書宇不在這份名單裡，止掛提醒會暫停" in window._department_note.cget("text")
    window.save_all_settings()
    assert {row["doc_no"] for row in window.written["doctors.json"]} == _codes("骨科部") == {d["doc_no"] for d in window.doctors_list}
    assert window.written["doctor_lists.json"] == {"department": "骨科部", "others": {"皮膚科": [["D3", "陳怡安"], ["D20", "林書宇"]]}}
    assert window.written["threshold_settings.json"]["stop_alerts"] == {"林書宇": {"2晚上": 100}}        # 提醒的設定留著
    assert "_department_changed" in window.calls and window.shown_department == "骨科部" and not _changed(window)
    assert "儲存" not in window._department_note.cget("text")


def test_which_doctor_i_am_is_saved_with_the_list(window):
    box = window._my_name_box
    window._list_names()
    assert box.get() == "不標" and tuple(box.cget("values")) == ("不標", *(name for _code, name in window._doctor_rows()))
    box.set("陳怡安")
    window._my_name_chosen()
    window.root.update_idletasks()
    assert _changed(window) and window.my_name == ""                # 按「儲存」才會換
    window._discard_settings_changes()
    assert box.get() == "不標"
    box.set("陳怡安")
    window.save_all_settings()
    assert window.my_name == "陳怡安" and window.written["doctor_lists.json"]["mine"] == "陳怡安" and not _changed(window)
    _choose(window, "外科", "骨科部")
    window._list_names()
    assert box.get() == "陳怡安" == box.cget("values")[-1]            # 換到別科也記得


def test_the_list_the_user_changed_comes_back(window):
    mine = window._doctor_rows()
    _choose(window, "外科", "骨科部")
    window._take_doctor("D9999", "王小明")
    _choose(window, "內科", "心臟科")
    assert _listed(window) == _codes("心臟科")
    _choose(window, "外科", "骨科部")
    assert _listed(window) == _codes("骨科部") | {"D9999"}
    _choose(window, "皮膚、眼、耳鼻喉、牙科", "皮膚科")
    assert window._doctor_rows() == mine
    window._whole_department()
    assert _listed(window) == _codes("皮膚科") | {"D20", "D3"}


def test_discarding_goes_back_to_the_saved_department(window):
    before = window._settings_values()
    _choose(window, "外科", "骨科部")
    window._discard_settings_changes()
    assert window._settings_values() == before and window._department_box.get() == "皮膚科" and "皮膚科" not in window._other_lists


def test_a_failed_save_changes_nothing(window, monkeypatch):
    def broken(_writes):
        raise OSError("磁碟已滿")

    monkeypatch.setattr(settings_tab, "_atomic_write_json_multi", broken)
    monkeypatch.setattr(settings_tab.messagebox, "showerror", lambda *_a, **_k: None)
    _choose(window, "外科", "骨科部")
    window.save_all_settings()
    assert window.shown_department == "皮膚科" and window.doctors_list[0]["name"] == "林書宇" and "_department_changed" not in window.calls


def test_saving_something_else_does_not_reload_the_timetable(window):
    window.quick_text_f8_var.set("xyz")
    window.save_all_settings()
    assert "doctor_lists.json" not in window.written and "_department_changed" not in window.calls


def test_finding_a_doctor_and_adding_only_by_code(window):
    window._open_settings_category(DOCTORS)
    known = doctor_directory.of("心臟科")[0]
    window.doctor_finder.query.set(known.name)
    window.doctor_finder.take()
    assert known.code in _listed(window) and window.doctor_finder.query.get() == ""
    other = next(doctor for doctor in doctor_directory.of("眼科") if doctor.code.startswith("D"))
    window.new_doctor_code_var.set(other.code[1:])                    # 門診表上的寫法，沒有 D
    window._add_doctor()
    assert (other.code, other.name) in window._doctor_rows()
    count = len(window._doctor_rows())
    window.new_doctor_code_var.set(other.code)
    window._add_doctor()
    assert len(window._doctor_rows()) == count


def test_an_unreadable_department_file_is_never_overwritten(window):
    window._doctor_lists = window._doctor_lists._replace(readable=False)
    window._open_settings_category(DOCTORS)
    assert str(window._department_box.cget("state")) == "disabled"
    window.quick_text_f8_var.set("xyz")
    window.save_all_settings()
    assert "doctor_lists.json" not in window.written


def test_restoring_the_default_doctors_goes_back_to_dermatology(window):
    _choose(window, "外科", "骨科部")
    window.save_all_settings()
    window.written.clear()
    window.load_r_doctor_settings, window.load_threshold_settings = lambda: window.r_doctor_map, lambda: window.threshold_settings
    window.load_doctors_settings = lambda: [dict(one) for one in settings_tab.DEFAULT_DOCTOR_SETTINGS]
    window._reload_settings_into_ui()
    assert window.shown_department == window._department_box.get() == "皮膚科" and not _changed(window)
    assert window.written["doctor_lists.json"] == {"department": "皮膚科", "others": {}}


@pytest.mark.parametrize("moved_again", [False, True])
def test_undoing_the_default_doctors_brings_back_the_department_and_the_other_lists(window, monkeypatch, tmp_path, moved_again):
    """審查 2026-12-30：看別科時還原名單再復原，另存的皮膚科名單會不見，科別也留在皮膚科。"""
    def write(writes):
        for path, value in writes:
            with open(path, "w", encoding="utf-8") as file:
                json.dump(value, file, ensure_ascii=False)

    offers = []
    monkeypatch.setattr(settings_tab, "_atomic_write_json_multi", write)
    monkeypatch.setattr(settings_tab, "_clear_settings_load_failed", lambda _name: None)
    window._show_notice = lambda *_a, action=None, **_k: offers.append(action)
    window.load_r_doctor_settings, window.load_threshold_settings = lambda: window.r_doctor_map, lambda: window.threshold_settings
    window.load_doctors_settings = lambda: json.loads((tmp_path / "doctors.json").read_text(encoding="utf-8"))
    _choose(window, "外科", "骨科部")
    window.save_all_settings()
    saved, rows = json.loads((tmp_path / "doctor_lists.json").read_text(encoding="utf-8")), window._doctor_rows()
    assert saved["department"] == "骨科部" and saved["others"]["皮膚科"]

    window._restore_settings_defaults(["doctors"])
    assert window.shown_department == "皮膚科" and offers[-1][0] == "復原"
    if moved_again:
        _choose(window, "內科", "心臟科")
        window.save_all_settings()
        rows, saved = window._doctor_rows(), json.loads((tmp_path / "doctor_lists.json").read_text(encoding="utf-8"))
    offers[-1][1]() if not moved_again else next(one for one in reversed(offers) if one)[1]()
    assert json.loads((tmp_path / "doctor_lists.json").read_text(encoding="utf-8")) == saved
    assert window.shown_department == window._department == saved["department"] == window._doctor_lists.department
    assert sorted(window._doctor_rows()) == sorted(rows) and window._other_lists.keys() == saved["others"].keys() and not _changed(window)


def test_added_doctors_go_where_their_code_belongs(window):
    window.new_doctor_code_var.set("D7")
    window.new_doctor_name_var.set("張以恩")
    window._add_doctor()
    window._take_doctor("D1", "吳承翰")
    assert [code for code, _name in window._doctor_rows()] == ["D1", "D3", "D7", "D20"]


def test_several_doctors_can_be_deleted_at_once_and_brought_back(window):
    _choose(window, "外科", "骨科部")
    tree, before = window.doctors_tree, window._doctor_rows()
    tree.selection_set(tree.get_children()[1:4])
    window._delete_doctor()
    assert window._doctor_rows() == before[:1] + before[4:] and _changed(window)
    window.save_all_settings()
    assert len(window.written["doctors.json"]) == len(before) - 3           # 存的是改過的名單，不是整科
    window._whole_department()
    assert window._doctor_rows() == before


def test_deleting_without_a_choice_only_says_so(window):
    before = window._doctor_rows()
    window._delete_doctor()
    assert window._doctor_rows() == before and "_show_notice" in window.calls and not _changed(window)


# ── 2026-12-24 補審 ──────────────────────────────────────────────────
def _drop(window, count):
    tree = window.doctors_tree
    tree.selection_set(tree.get_children()[:count])
    window._delete_doctor()


def test_edits_to_another_department_count_as_unsaved(window):
    _choose(window, "外科", "骨科部")
    _drop(window, 2)
    _choose(window, "內科", "皮膚科") if "皮膚科" in dict(doctor_directory.GROUPS).get("內科", ()) else _choose(window, doctor_directory.group_of("皮膚科"), "皮膚科")
    assert _changed(window) and "骨科部" in window._other_lists
    window._discard_settings_changes()
    assert not _changed(window)


def test_an_emptied_list_stays_empty_and_cannot_be_saved(window, monkeypatch):
    said = []
    monkeypatch.setattr(settings_tab.messagebox, "showwarning", lambda _title, text, **_k: said.append(text))
    _choose(window, "外科", "骨科部")
    _drop(window, 999)
    window.save_all_settings()
    assert "至少要有一位" in said[0] and "doctors.json" not in window.written
    _choose(window, doctor_directory.group_of("皮膚科"), "皮膚科")
    _choose(window, "外科", "骨科部")
    assert window._doctor_rows() == []


def test_restoring_the_defaults_keeps_the_list_of_the_other_department(window):
    _choose(window, "外科", "骨科部")
    _drop(window, 2)
    kept = window._doctor_rows()
    window.save_all_settings()
    window.load_r_doctor_settings, window.load_threshold_settings = lambda: window.r_doctor_map, lambda: window.threshold_settings
    window.load_doctors_settings = lambda: [dict(one) for one in settings_tab.DEFAULT_DOCTOR_SETTINGS]
    window._reload_settings_into_ui()
    assert sorted(map(tuple, window.written["doctor_lists.json"]["others"]["骨科部"])) == sorted(kept)
    _choose(window, "外科", "骨科部")
    assert window._doctor_rows() == kept


def test_a_saved_list_is_not_added_to_at_the_next_start(window):
    window.save_all_settings()
    assert window.written["doctors_added_2026_11_24.json"] == {"saved_by_user": True}
