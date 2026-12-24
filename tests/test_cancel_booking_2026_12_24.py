"""查詢或取消掛號：只幫忙填院方網頁的四格，驗證和送出都留給使用者。測試不開瀏覽器、不連線。"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from datetime import date, datetime
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk

import pytest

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


def _fill(monkeypatch, boxes):
    window = browser_form.FormWindow()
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


def test_a_box_that_does_not_keep_the_words_is_not_called_filled(monkeypatch):
    assert not _fill(monkeypatch, [_Box(LABELS[0]), _Box(LABELS[1], keeps=False), _Box(LABELS[2]), _Box(LABELS[3])])


def test_left_over_folders_are_removed_but_not_those_in_use(monkeypatch, tmp_path):
    for name in ("cmuh_form_old", "cmuh_form_open", "other"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(browser_form.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(browser_form, "_using", lambda folder: ["still open"] if folder.endswith("_open") else [])
    browser_form.sweep()
    assert [one.name for one in tmp_path.glob("cmuh_form_*")] == ["cmuh_form_open"] and (tmp_path / "other").exists()


def test_the_browser_is_private_and_nothing_personal_is_on_its_command_line(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(browser_form, "_browser", lambda: ("browser.exe", "--inprivate"))
    monkeypatch.setattr(browser_form.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(browser_form.subprocess, "Popen", lambda args, **_k: started.append(args))
    window = browser_form.FormWindow()
    assert window.open(booking.RECORDS_PAGE, (720, 640), (10, 20))
    assert "--inprivate" in started[0] and started[0][-1] == f"--app={booking.RECORDS_PAGE}" and "CrtIdno" not in str(started)
    window.clean()
    assert not list(tmp_path.glob("cmuh_form_*"))


# ── 視窗 ─────────────────────────────────────────────────────────────
class _Window:
    opens, fills = True, True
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
    dialog.destroy()


def test_a_missing_year_stays_on_the_first_page(tk_root):
    dialog = _run(tk_root, _Window, "", "開啟院方網頁並填好", lambda d: "完整的生日" in d._status.get())
    assert not _Window.made and isinstance(dialog, tk.Toplevel)
    dialog.destroy()
