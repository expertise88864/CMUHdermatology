"""點一節門診預約掛號。全部用假網頁和假病人，不連線、不送出。"""
import logging
import socket
import time
import tkinter as tk
import urllib.error
from datetime import date
from tkinter import ttk

import pytest

from cmuh_common import booking
from cmuh_common import ui_theme as theme
from cmuh_common.booking import NotBooked, Slot, Unsure
from main_window.booking_dialog import BookingDialog, Clinic
from main_window.calendar_view import Row
from main_window.doctor_panel import DoctorPanel, Visit

MONDAY = date(2026, 12, 28)


def _radio(value, does="NoTelemedicine(this);", location="台中", extra=""):
    onclick = f'onClick="{does}"' if does else ""
    return f'<input type="radio" name="sResult" value="{value}"  location={location}  {onclick}{extra}>'


PAGE = "\n".join([
    _radio("1151228#1#D00001"), _radio("1151228#2#D00001", "confirmAesthetic(this);"),
    _radio("1151228#3#D00001", "", extra="disabled "), _radio("1151229#1#D00001", location="東區"),
    _radio("1151229#1#D00001"), _radio("1151230#1#D00001", "OnlyTelemedicine(this);"),
    '<input type="text" name="CrtIdno" maxlength="10">'])


# ── 輸入 ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("typed, sent", [
    ("a123456789", ("A123456789", "身分證字號")), (" 00-123 45", ("0012345", "病歷號碼")),
    ("１２３", ("123", "病歷號碼")), ("AC01234567", ("AC01234567", "居留證號碼"))])
def test_what_can_be_typed(typed, sent):
    assert booking.clean_patient(typed) == sent


@pytest.mark.parametrize("typed", ["", "A123456788", "12345678901", "A12345", "王小明", "123&sDay=1"])
def test_wrong_numbers_are_refused(typed):
    with pytest.raises(NotBooked):
        booking.clean_patient(typed)


def test_birthdays():
    assert booking.clean_birthday("2", "29") == ("02", "29")
    for month, day in (("13", "1"), ("2", "30"), ("", "1"), ("一", "1")):
        with pytest.raises(NotBooked):
            booking.clean_birthday(month, day)


# ── 院方網頁 ─────────────────────────────────────────────────────────
def test_the_slot_is_the_one_that_was_clicked():
    assert booking.find_slot(PAGE, MONDAY, "上午") == Slot("1151228#1#D00001", "台中", False)
    assert booking.find_slot(PAGE, MONDAY, "下午").paid
    assert booking.find_slot(PAGE, date(2026, 12, 29), "上午", east=True).location == "東區"


@pytest.mark.parametrize("day, session, why", [
    (MONDAY, "晚上", "停止網路掛號"), (date(2027, 1, 4), "上午", "沒有這一節"), (date(2026, 12, 30), "上午", "多填資料")])
def test_slots_that_cannot_be_booked_here(day, session, why):
    with pytest.raises(NotBooked, match=why):
        booking.find_slot(PAGE, day, session)


def test_a_page_that_is_not_the_booking_page():
    with pytest.raises(NotBooked, match="打不開"):
        booking.find_slot("<html>系統維護中</html>", MONDAY, "上午")


def test_the_same_fields_as_the_hospital_form_are_sent_once():
    asked = []
    reply = booking.book(Slot("1151228#1#D00001", "東區", False), "A123456789", "01", "05",
                         lambda url: asked.append(url) or "<p>掛號完成<br>看診號 12</p>")
    assert asked == ["https://appointment.cmuh.org.tw/cgi-bin/fh1/reg02.cgi?sResult=1151228%231%23D00001"
                     "&CrtIdno=A123456789&sMonth=01&sDay=05&Surebtn=%BD%54%20%20%20%A9w&Telemedicine=&Ttelno="
                     .replace("%54", "T")]
    assert reply == booking.Reply("掛號完成\n看診號 12", False)


def test_a_page_that_asks_for_more_is_not_a_booking():
    page = '<script>alert("請輸入驗證碼");</script><form><input type="text"><input type=submit></form>'
    reply = booking.read_reply(page)
    assert reply.more and "請輸入驗證碼" in reply.text


@pytest.mark.parametrize("error, result", [
    (urllib.error.URLError(socket.gaierror(11001, "x")), NotBooked), (urllib.error.URLError(ConnectionRefusedError()), NotBooked),
    (TimeoutError(), Unsure), (urllib.error.URLError(TimeoutError()), Unsure), (ConnectionResetError(), Unsure)])
def test_only_a_connection_that_never_opened_counts_as_not_sent(error, result):
    def get(_url):
        raise error
    with pytest.raises(result) as told:
        booking.book(Slot("1151228#1#D00001", "台中", False), "A123456789", "01", "05", get)
    assert "A123456789" not in str(told.value) and told.value.__cause__ is None


def test_the_answer_may_not_lead_to_another_host():
    with pytest.raises(urllib.error.HTTPError):
        booking._StayHere().redirect_request(None, None, 302, "", {}, "https://example.com/?CrtIdno=1")


# ── 視窗 ─────────────────────────────────────────────────────────────
CLINIC = Clinic("甲", "D00001", MONDAY, "上午", "101", 1)


def _walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


class _Desk:
    def __init__(self, root, answer):
        self.sent, self.refreshed, self.root = [], [], root

        def send(*args):
            self.sent.append(args)
            if isinstance(answer, Exception):
                raise answer
            return answer
        self.window = BookingDialog(root, theme.Fonts(root, 1.0), CLINIC, lambda: self.refreshed.append(1),
                                    lambda *_a: Slot("1151228#1#D00001", "台中", False), send)
        self.until(lambda: "可以掛" in self.window._status.get())

    def until(self, done):
        end = time.monotonic() + 5
        while not done():
            assert time.monotonic() < end, self.text()
            self.root.update()
            time.sleep(0.01)

    def text(self):
        return "\n".join(w.get("1.0", "end") if isinstance(w, tk.Text) else str(w.cget("text"))
                         for w in _walk(self.window) if isinstance(w, (tk.Text, ttk.Label, ttk.Button)))

    def press(self, name):
        next(w for w in _walk(self.window) if isinstance(w, ttk.Button) and w.cget("text") == name).invoke()

    def type(self, patient="A123456789", month="1", day="5"):
        for var, value in zip((self.window._patient, self.window._month, self.window._day), (patient, month, day), strict=True):
            var.set(value)


@pytest.fixture
def desk(tk_root):
    made = []

    def make(answer):
        made.append(_Desk(tk_root, answer))
        return made[-1]
    yield make
    for one in made:
        if one.window.winfo_exists():
            one.window.destroy()


def test_check_then_send_once_and_show_what_the_hospital_said(desk, caplog):
    caplog.set_level(logging.DEBUG)
    one = desk(booking.Reply("掛號完成\n看診號 12", False))
    one.type()
    one.press("下一步")
    assert "A123456789" in one.text() and "1 月 5 日" in one.text() and "12/28 週一上午" in one.text() and not one.sent
    one.window.event_generate("<Return>")
    one.root.update()
    assert not one.sent                                             # 連按 Enter 不會送出
    send = next(w for w in _walk(one.window) if isinstance(w, ttk.Button) and w.cget("text") == "確定掛號")
    command = send.cget("command")
    one.root.tk.call(command)
    assert one.window.in_use
    one.until(lambda: "看診號 12" in one.text())
    assert one.sent == [(Slot("1151228#1#D00001", "台中", False), "A123456789", "01", "05")] and one.refreshed == [1]
    assert "A123456789" not in caplog.text and "0105" not in caplog.text


def test_a_wrong_number_stays_on_the_first_page(desk):
    one = desk(None)
    one.type("A123456788")
    one.press("下一步")
    assert "檢查碼不對" in one.window._status.get() and not one.sent


@pytest.mark.parametrize("answer, said", [
    (Unsure(), "不確定有沒有掛到"), (NotBooked("連不上院方，沒有送出。"), "沒有掛號"), (ValueError("A123456789"), "不確定有沒有掛到"),
    (booking.Reply("請再確認", True), "還沒掛好")])
def test_it_never_claims_more_than_it_knows_and_offers_no_second_send(desk, answer, said, caplog):
    one = desk(answer)
    one.type()
    one.press("下一步")
    one.press("確定掛號")
    one.until(lambda: said in one.text())
    assert "確定掛號" not in one.text() and len(one.sent) == 1 and "A123456789" not in caplog.text


# ── 醫師面板 ─────────────────────────────────────────────────────────
def test_only_clinics_that_can_be_booked_react(tk_root):
    row = Row("甲", "101", "20人", "normal")
    visits = [Visit("12/28 週一", "上午", row, 1, MONDAY, True), Visit("12/28 週一", "下午", row, 1, MONDAY, False)]
    booked = []
    panel = DoctorPanel(tk_root, theme.Fonts(tk_root, 1.0), lambda: None, booked.append)
    panel.show("甲", visits, "10:00")
    week, first, second = panel._table.get_children()
    for line in (week, second, "", first):
        panel._pressed(line, booked.append)
    assert booked == visits[:1] and "點一節可以預約掛號" in panel._summary.cget("text")
    panel._point_at(first)
    assert "under" in panel._table.item(first, "tags")
    panel._point_at(second)
    assert panel._table.item(first, "tags") == ("normal",) and panel._under == ""
    panel.show("乙", visits, "10:00")
    assert len(panel._rows) == 1
    panel.destroy()
