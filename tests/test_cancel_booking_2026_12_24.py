"""查詢或取消掛號：只幫忙填院方網頁的四格，驗證和送出都留給使用者。測試不開瀏覽器、不連線。"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk

import pytest
import win32security

from cmuh_common import booking, browser_form
from cmuh_common import ui_theme as theme
from main_window.records_dialog import RecordsDialog

TODAY = date(2026, 12, 24)


@pytest.mark.parametrize("typed, sent", [(("65", "1", "5"), ("65", "01", "05")), (("1976", "10", "9"), ("65", "10", "09")),
                                         (("077", "2", "29"), ("77", "02", "29")), (("115", "12", "24"), ("115", "12", "24"))])
def test_the_whole_birthday_is_sent_in_the_hospital_calendar(typed, sent):
    assert booking.clean_birth_date(*typed, TODAY) == sent


@pytest.mark.parametrize("typed", [("", "1", "5"), ("65", "2", "30"), ("78", "2", "29"), ("115", "12", "25"), ("0", "1", "1"), ("一", "1", "1")])
def test_an_impossible_birthday_is_refused(typed):
    with pytest.raises(booking.NotBooked):
        booking.clean_birth_date(*typed, TODAY)


def test_a_very_long_number_is_refused_like_any_other_mistake():
    with pytest.raises(booking.NotBooked):
        booking.clean_birth_date("65", "9" * 30, "1", date(2026, 12, 24))
    with pytest.raises(booking.NotBooked):
        booking.clean_birth_date("9" * 30, "1", "1", date(2026, 12, 24))


def test_the_deadline_is_the_start_of_the_session():
    day = date(2026, 12, 28)
    assert "12/28 08:30 以前" in booking.cancel_note(day, "上午", datetime(2026, 12, 28, 8, 29))
    assert "已經過了" in booking.cancel_note(day, "上午", datetime(2026, 12, 28, 8, 30))
    assert "13:30" in booking.cancel_note(day, "下午", datetime(2026, 12, 28, 8, 30))
    assert booking.cancel_note(day, "", datetime(2026, 12, 28)) == ""


# ── 填表 ─────────────────────────────────────────────────────────────
class _Box:
    def __init__(self, name, keeps=True):
        self.label, self.keeps, self.words = name, keeps, ""

    def name(self):
        return self.label

    def text(self):
        return self.words

    def write(self, words):
        self.words = words if self.keeps else ""
        return True


LABELS = ("請輸入病歷號或身份證字號", "請輸入「年」", "年 月 日", "請輸入「日」")
WORDS = (("病歷號", "TEST"), ("年", "65"), ("月", "01"), ("日", "05"))


def _fill(monkeypatch, boxes, folder="own"):
    window = browser_form.FormWindow()
    window._folder = folder
    monkeypatch.setattr(window, "_boxes", lambda _address: boxes)
    with ThreadPoolExecutor(1) as own:           # 和程式裡一樣在自己的執行緒：主執行緒的 COM 可能已被別的測試設成另一種模式
        return own.submit(window.fill, "https://example.test/", WORDS, 0.4).result()


def test_every_box_is_filled_and_read_back(monkeypatch):
    boxes = [_Box(name) for name in LABELS]
    assert _fill(monkeypatch, boxes) and [box.words for box in boxes] == ["TEST", "65", "01", "05"]


@pytest.mark.parametrize("labels", [LABELS[:3], (*LABELS, "搜尋"), (LABELS[1], LABELS[0], *LABELS[2:]), ()])
def test_a_changed_page_is_left_empty(monkeypatch, labels):
    boxes = [_Box(name) for name in labels]
    assert not _fill(monkeypatch, boxes) and not any(box.words for box in boxes)


def test_a_window_of_the_everyday_browser_is_never_filled(monkeypatch):
    """它可能是使用者自己開的另一張掛號表。"""
    boxes = [_Box(name) for name in LABELS]
    assert not _fill(monkeypatch, boxes, folder="") and not any(box.words for box in boxes)


def test_a_box_that_does_not_keep_the_words_is_not_called_filled(monkeypatch):
    assert not _fill(monkeypatch, [_Box(LABELS[0]), _Box(LABELS[1], keeps=False), _Box(LABELS[2]), _Box(LABELS[3])])


def test_filling_stops_when_the_dialog_is_closed(monkeypatch):
    window = browser_form.FormWindow()
    window._folder, window.unwanted = "own", True
    monkeypatch.setattr(window, "_boxes", lambda _address: [_Box(name) for name in LABELS])
    with ThreadPoolExecutor(1) as own:
        assert not own.submit(window.fill, "https://example.test/", WORDS, 5).result()


@pytest.mark.parametrize("admin", [0, 1])
def test_an_administrator_only_uses_browsers_registered_for_the_whole_computer(monkeypatch, admin):
    asked = []
    monkeypatch.setattr(browser_form.ctypes.windll.shell32, "IsUserAnAdmin", lambda: admin)
    monkeypatch.setattr(browser_form.winreg, "QueryValue", lambda root, _path: asked.append(root) or "")
    assert not browser_form._browsers()
    assert (browser_form.winreg.HKEY_CURRENT_USER in asked) is not bool(admin)


def test_left_over_folders_are_removed_but_not_those_in_use(monkeypatch, tmp_path):
    for name in ("cmuh_form_old", "cmuh_form_open", "other"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(browser_form.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(browser_form, "_using", lambda folder: ["still open"] if folder.endswith("_open") else [])
    browser_form.sweep()
    assert [one.name for one in tmp_path.glob("cmuh_form_*")] == ["cmuh_form_open"] and (tmp_path / "other").exists()


class _Started:
    def poll(self):
        return 21


def _browsers(monkeypatch, tmp_path, shows):
    """不真的開瀏覽器；`shows(命令列)` 決定視窗有沒有出現。回傳每一次的命令列。"""
    started = []
    monkeypatch.setattr(browser_form, "_browsers", lambda: [("edge.exe", "--inprivate"), ("chrome.exe", "--incognito")])
    monkeypatch.setattr(browser_form, "_using", lambda _folder: [])
    monkeypatch.setattr(browser_form, "_browser_windows", lambda: [])
    monkeypatch.setattr(browser_form.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(browser_form.subprocess, "Popen", lambda args, **_k: started.append(args) or _Started())
    monkeypatch.setattr(browser_form.FormWindow, "_appeared", lambda _self: shows(started[-1]))
    return started


def test_the_folder_can_be_used_by_a_browser_without_administrator_rights(monkeypatch, tmp_path):
    """mkdtemp 的資料夾只准管理員進去；瀏覽器改回一般身分後一開就結束，什麼視窗都沒有（2026-12-24 診間實機）。"""
    monkeypatch.setattr(browser_form.tempfile, "mkdtemp", lambda **_k: pytest.fail("不可以用 mkdtemp"))
    _browsers(monkeypatch, tmp_path, lambda _args: True)
    window = browser_form.FormWindow()
    assert window.open(booking.RECORDS_PAGE, (720, 640), (10, 20))
    (tmp_path / "plain").mkdir()
    dacl = win32security.DACL_SECURITY_INFORMATION
    rights = {win32security.ConvertSecurityDescriptorToStringSecurityDescriptor(win32security.GetFileSecurity(str(one), dacl), 1, dacl)
              for one in (Path(window._folder), tmp_path / "plain")}
    assert len(rights) == 1
    window.clean()


def test_a_browser_that_shows_no_window_is_not_called_open(monkeypatch, tmp_path, caplog):
    started = _browsers(monkeypatch, tmp_path, lambda _args: False)
    assert not browser_form.FormWindow().open(booking.RECORDS_PAGE, (720, 640), (10, 20))
    assert [(args[0], any("user-data-dir" in one for one in args)) for args in started] == [
        ("edge.exe", True), ("chrome.exe", True), ("edge.exe", False), ("chrome.exe", False)]
    assert all("--inprivate" in args or "--incognito" in args for args in started)
    assert "edge.exe（臨時資料夾）沒有出現視窗，結束碼 21" in caplog.text and not list(tmp_path.glob("cmuh_form_*"))


def test_the_next_browser_is_used_when_the_first_shows_nothing(monkeypatch, tmp_path):
    started = _browsers(monkeypatch, tmp_path, lambda args: args[0] == "chrome.exe")
    window = browser_form.FormWindow()
    assert window.open(booking.RECORDS_PAGE, (720, 640), (10, 20)) and len(started) == 2
    window.clean()


def test_waiting_ends_early_when_the_browser_is_gone(monkeypatch):
    window = browser_form.FormWindow()
    window._folder = "nothing-uses-this"
    monkeypatch.setattr(browser_form, "_browser_windows", lambda: [])
    begin = time.monotonic()
    assert not window._appeared(seconds=30, gone=0.3) and time.monotonic() - begin < 20


def test_a_slow_everyday_browser_is_waited_for(monkeypatch):
    window, begin = browser_form.FormWindow(), time.monotonic()
    monkeypatch.setattr(browser_form, "_browser_windows", lambda: [7] if time.monotonic() - begin > 0.8 else [])
    monkeypatch.setattr(browser_form.win32gui, "SetForegroundWindow", lambda _window: None)
    assert window._appeared(seconds=10, gone=0.2)


def test_the_browser_is_private_and_nothing_personal_is_on_its_command_line(monkeypatch, tmp_path):
    started = _browsers(monkeypatch, tmp_path, lambda _args: True)
    window = browser_form.FormWindow()
    assert window.open(booking.RECORDS_PAGE, (720, 640), (10, 20))
    assert "--inprivate" in started[0] and started[0][-1] == f"--app={booking.RECORDS_PAGE}" and "CrtIdno" not in str(started)
    window.clean()
    assert not list(tmp_path.glob("cmuh_form_*"))


# ── 視窗 ─────────────────────────────────────────────────────────────
class _Window:
    opens, fills, unwanted = True, True, False
    made: list[_Window] = []

    def __init__(self):
        self.calls = []
        _Window.made.append(self)

    def open(self, address, size, place):
        self.calls.append(("open", address))
        return self.opens

    def fill(self, address, words):
        self.calls.append(("fill", words))
        return self.fills

    def wait_and_clean(self):
        self.calls.append(("clean",))


def _walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


def _text(window):
    return "\n".join(str(w.cget("text")) for w in _walk(window) if isinstance(w, (ttk.Label, ttk.Button)))


def _run(root, window, year, kind, until):
    _Window.made.clear()
    dialog = RecordsDialog(root, theme.Fonts(root, 1.0), ("A123456789", "1", "5"), "這一節的說明", window)
    assert "這一節的說明" in _text(dialog) and booking.PHONE in _text(dialog)
    dialog._year.set(year)
    next(w for w in _walk(dialog) if isinstance(w, ttk.Button) and w.cget("text") == kind).invoke()
    end = time.monotonic() + 30
    while not until(dialog):
        assert time.monotonic() < end, _text(dialog)
        root.update()
        time.sleep(0.01)
    return dialog


def test_the_page_is_filled_and_the_rest_is_left_to_the_user(tk_root, caplog):
    caplog.set_level(logging.DEBUG)
    dialog = _run(tk_root, _Window, "65", "開啟院方網頁並填好",
                  lambda d: "已經填好" in _text(d) and ("clean",) in _Window.made[0].calls)
    calls = _Window.made[0].calls
    assert calls[0] == ("open", booking.RECORDS_PAGE + "#form02")
    assert calls[1] == ("fill", (("病歷號", "A123456789"), ("年", "65"), ("月", "01"), ("日", "05")))
    assert "我不是機器人" in _text(dialog) and "送出查詢" in _text(dialog)
    assert "A123456789" not in caplog.text
    dialog.destroy()


def test_closing_the_dialog_first_leaves_nothing_filled_or_behind(tk_root):
    class Slow(_Window):
        def fill(self, address, words):
            end = time.monotonic() + 20
            while not self.unwanted and time.monotonic() < end:
                time.sleep(0.02)
            return False

        def close(self):
            self.calls.append(("close",))
    dialog = _run(tk_root, Slow, "65", "開啟院方網頁並填好", lambda _d: ("open", booking.RECORDS_PAGE + "#form02") in _Window.made[0].calls)
    dialog.destroy()
    end = time.monotonic() + 10
    while ("clean",) not in _Window.made[0].calls and time.monotonic() < end:
        time.sleep(0.02)
    assert _Window.made[0].calls[1:] == [("close",), ("clean",)]


def test_when_it_cannot_fill_it_says_so(tk_root):
    class Changed(_Window):
        fills = False
    dialog = _run(tk_root, Changed, "65", "開啟院方網頁並填好", lambda d: "沒有自動填好" in _text(d))
    assert "已經填好" not in _text(dialog)
    dialog.destroy()


def test_without_a_known_browser_the_official_page_still_opens(tk_root, monkeypatch):
    class Missing(_Window):
        opens = False
    opened = []
    monkeypatch.setattr("main_window.records_dialog.webbrowser.open", opened.append)
    dialog = _run(tk_root, Missing, "65", "開啟院方網頁並填好", lambda d: "沒有自動填好" in _text(d))
    assert opened == [booking.RECORDS_PAGE]
    assert "網頁已經打開" not in _text(dialog) and "清除瀏覽紀錄" in _text(dialog)
    next(w for w in _walk(dialog) if isinstance(w, ttk.Button) and w.cget("text") == "再開一次網頁").invoke()
    assert len(opened) == 2
    dialog.destroy()


def test_a_missing_year_stays_on_the_first_page(tk_root):
    dialog = _run(tk_root, _Window, "", "開啟院方網頁並填好", lambda d: "完整的生日" in d._status.get())
    assert not _Window.made and isinstance(dialog, tk.Toplevel)
    dialog.destroy()


def test_closing_while_the_boxes_are_being_filled_stops_there(monkeypatch):
    window = browser_form.FormWindow()
    window._folder = "own"
    boxes = [_Box(name) for name in LABELS]

    def write(words):
        window.unwanted = True
        boxes[0].words = words
        return True

    boxes[0].write = write
    monkeypatch.setattr(window, "_boxes", lambda _address: boxes)
    with ThreadPoolExecutor(1) as own:
        assert not own.submit(window.fill, "https://example.test/", WORDS, 5).result()
    assert not any(box.words for box in boxes[1:])


def test_closing_while_the_browser_starts_opens_no_other_one(monkeypatch, tmp_path):
    window = browser_form.FormWindow()

    def shows(_args):
        window.unwanted = True
        return False

    started = _browsers(monkeypatch, tmp_path, shows)
    assert not window.open(booking.RECORDS_PAGE, (720, 640), (10, 20)) and len(started) == 1


def test_a_cancelled_window_is_not_brought_to_the_front(monkeypatch):
    window = browser_form.FormWindow()
    window.unwanted = True
    monkeypatch.setattr(browser_form, "_browser_windows", lambda: [7])
    monkeypatch.setattr(browser_form.win32gui, "SetForegroundWindow", lambda _window: pytest.fail("不該跳出來"))
    assert not window._appeared(seconds=5)
