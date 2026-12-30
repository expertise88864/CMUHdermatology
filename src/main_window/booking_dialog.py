# -*- coding: utf-8 -*-
"""點醫師的一節門診之後，輸入病人資料、核對、由程式向院方掛號。

核對頁一定要自己按「確定掛號」：按 Enter 不會送出，也不會送第二次。
視窗關掉後病人資料就不在了，任何一步都不寫進紀錄檔。
"""
from __future__ import annotations

import logging
import tkinter as tk
import webbrowser
from dataclasses import dataclass
from datetime import date, datetime
from tkinter import ttk
from typing import Any, Callable

from cmuh_common import booking
from cmuh_common import ui_theme as theme
from main_window.page_dialog import PageDialog
from main_window.records_dialog import RecordsDialog
from main_window.week_choice import week_name


@dataclass(frozen=True)
class Clinic:
    doctor: str
    doc_no: str
    day: date
    session: str
    place: str          # 診間或分院
    weeks: int

    @property
    def title(self) -> str:
        return (f"{self.doctor}　{self.day.month}/{self.day.day} 週{'一二三四五六日'[self.day.weekday()]}"
                f"{self.session}　{self.place}{' 診' if self.place.isdecimal() else ''}（{week_name(self.weeks)}）")

    @property
    def east(self) -> bool:
        return self.place.startswith("東區")


class BookingDialog(PageDialog):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, clinic: Clinic, on_sent: Callable[[], None],
                 find: Callable[..., booking.Slot] = booking.open_slot,
                 send: Callable[..., booking.Reply] = booking.book) -> None:
        super().__init__(parent, fonts, "預約掛號", clinic.title)
        self._clinic, self._on_sent, self._send = clinic, on_sent, send
        self._patient, self._month, self._day = (tk.StringVar(self) for _ in range(3))
        self._status = tk.StringVar(self, value="正在確認這一節還能不能掛…")
        self._slot: booking.Slot | None = None
        self._sent = False
        self._typed = ("", "", "")      # 剛送出的那位，馬上要取消時不用再打；視窗關掉就沒了
        self._find = find
        self._ask()
        self._look()
        self._appear(parent)

    @property
    def in_use(self) -> bool:
        """已經打了字或正在送出：不可以被另一節門診換掉。"""
        return self._sent or any(var.get().strip() for var in (self._patient, self._month, self._day))

    def _leave(self) -> None:
        if self._sent:                  # 正在送出：關掉就看不到有沒有掛到
            self.bell()
            return
        self.destroy()

    def destroy(self) -> None:
        self._forget()
        self._typed = ("", "", "")
        super().destroy()

    def _open_page(self) -> None:
        webbrowser.open(booking.page_address(self._clinic.doc_no))

    def _open_records(self) -> None:
        now = (self._patient.get(), self._month.get(), self._day.get())
        RecordsDialog(self.master, self._fonts, now if now[0].strip() else self._typed,
                      booking.cancel_note(self._clinic.day, self._clinic.session, datetime.now()))
        self.destroy()

    def _look(self) -> None:
        """問院方這一節能不能掛。"""
        clinic, find = self._clinic, self._find
        self._looking = True
        self._status.set("正在確認這一節還能不能掛…")
        self._next.configure(text="下一步")
        self._in_background(lambda: find(clinic.doc_no, clinic.day, clinic.session, clinic.east), self._found)

    def _ask(self) -> None:
        body, buttons = self._page("預約掛號", "院方網路掛號只給來看過診的病人用；第一次來的請走初診掛號。")
        patient = self._form(body, self._patient, ((self._month, "月"), (self._day, "日")), self._status, self._check)
        self._next = self._buttons(buttons, ("下一步", self._check, "Primary.TButton"), ("開啟院方網頁", self._open_page, ""),
                                   ("查詢或取消掛號", self._open_records, ""), ("關閉", self.destroy, ""))[0]
        patient.focus_set()

    def _found(self, answer: Any) -> None:
        self._looking = False
        if isinstance(answer, booking.Slot):
            self._slot = answer
            self._status.set("這一節可以掛。" + ("這是美容醫學全自費門診，不能用健保卡。" if answer.paid else ""))
        elif isinstance(answer, booking.NotBooked) and not isinstance(answer, booking.Unreachable):       # 不能掛就不要讓人把資料打完才知道
            self._forget()
            _body, buttons = self._page("這一節不能在這裡掛", str(answer))
            self._buttons(buttons, ("關閉", self.destroy, "Primary.TButton"), ("開啟院方網頁", self._open_page, ""),
                          ("查詢或取消掛號", self._open_records, ""))
        else:
            logging.warning("[掛號] 查這一節時出錯：%s", type(answer).__name__)
            self._status.set("連不上院方網站，還不知道這一節能不能掛。打好的資料還在。")
            self._next.configure(text="再確認一次")

    def _check(self) -> None:
        if self._slot is None:
            if self._looking:
                self.bell()
            else:
                self._look()
            return
        try:
            patient, kind = booking.clean_patient(self._patient.get())
            month, day = booking.clean_birthday(self._month.get(), self._day.get())
        except booking.NotBooked as wrong:
            self._status.set(str(wrong))
            self.bell()
            return
        self._confirm(patient, kind, month, day)

    def _confirm(self, patient: str, kind: str, month: str, day: str) -> None:
        px, slot = self._fonts.px, self._slot
        assert slot is not None
        body, buttons = self._page("請核對，沒錯才按確定掛號",
                                   "這是美容醫學全自費門診，不能用健保卡。" if slot.paid else "")
        for row, (label, value) in enumerate(((kind, patient), ("生日", f"{int(month)} 月 {int(day)} 日"))):
            ttk.Label(body, text=label, style="Note.TLabel", padding=0).grid(
                row=row, column=0, sticky="w", pady=(px(12), 0))
            ttk.Label(body, text=value, padding=0, font=self._fonts.get(20, True)).grid(
                row=row, column=1, sticky="w", padx=(px(16), 0), pady=(px(12), 0))

        def send() -> None:
            if self._sent:
                return
            self._sent, self._typed = True, (patient, month, day)
            self._page("正在送出…", "請等院方回覆，最久約半分鐘。先不要關閉這個視窗。")
            self._in_background(lambda: self._send(slot, patient, month, day), self._replied)

        self._buttons(buttons, ("確定掛號", send, "Primary.TButton"), ("回去修改", self._back, ""))
        self.focus_set()                # 不把焦點放在按鈕上：連按 Enter 不會送出

    def _back(self) -> None:
        """回到第一頁；打過的都還在。"""
        self._status.set("")
        self._ask()

    def _replied(self, answer: Any) -> None:
        self._sent = False
        close = ("關閉", self.destroy, "")
        page = ("開啟院方網頁", self._open_page, "Primary.TButton")
        if isinstance(answer, booking.NotBooked):
            logging.info("[掛號] 沒有送出")
            _body, buttons = self._page("沒有掛號", str(answer))
            self._buttons(buttons, ("回去修改", self._back, "Primary.TButton"), ("開啟院方網頁", self._open_page, ""), close)
            return
        if not isinstance(answer, booking.Reply):
            logging.warning("[掛號] 送出後沒有收到看得懂的回覆：%s", type(answer).__name__)
            _body, buttons = self._page(
                "不確定有沒有掛到", "已經送出，但沒有收到院方的回覆。請先查詢這位病人的掛號紀錄，確定沒有再重掛，以免重複。")
            self._buttons(buttons, ("查詢或取消掛號", self._open_records, "Primary.TButton"), close)
            return
        assert self._slot is not None
        ticket = booking.ticket(answer, self._slot)
        refused = "" if ticket or answer.more else booking.refusal(answer)
        logging.info("[掛號] 已送出，收到院方回覆（%s）",
                     "掛到了" if ticket else "沒掛到" if refused else "還要再一步" if answer.more else "完成一頁")
        if ticket:
            self._forget()                          # 這位掛好了，可以直接點下一節
            self._result("掛號成功", theme.DONE, f"{ticket.number} 號", 34,
                         ("　".join(filter(None, (ticket.room, ticket.place))), ticket.patient), answer.text)
        elif refused:
            again = "重複掛號" in refused
            self._result("沒有掛到", theme.NEAR if again else theme.STOPPED, refused, 24,
                         ("院方說這位病人已經有掛號了。要確認或取消，請按「查詢或取消掛號」。" if again else "",), answer.text,
                         fix=not again)
        if ticket or refused:
            self._on_sent()
            return
        body, buttons = self._page(
            "還沒掛好" if answer.more else "院方的回覆",
            "院方網頁還要再填或再按一步，這裡沒辦法接著做。請到院方網頁完成。" if answer.more
            else "有沒有掛到，以下面院方的文字為準。")
        self._original(body, answer.text)
        self._buttons(buttons, *((page, close) if answer.more else (close,)))
        self._on_sent()

    def _original(self, body: ttk.Frame, text: str) -> None:
        px = self._fonts.px
        said = tk.Text(body, width=46, height=min(14, text.count("\n") + 3), wrap="word", relief="flat",
                       font=self._fonts.get(14), background=theme.KEY, foreground=theme.INK, padx=px(12), pady=px(10))
        said.insert("1.0", text)
        said.configure(state="disabled")
        said.pack(fill="both", expand=True, pady=(px(12), 0))

    def _forget(self) -> None:
        for typed in (self._patient, self._month, self._day):
            typed.set("")

    def _result(self, title: str, tone: theme.Tone, big: str, size: int, lines: tuple[str, ...], text: str,
                fix: bool = False) -> None:
        """院方說得很清楚的結果：先看大字，院方的原文要看再展開。`fix`：沒掛到，可以回去改資料再掛。"""
        px = self._fonts.px
        body, buttons = self._page(title)
        box = tk.Frame(body, background=tone.fill, padx=px(16), pady=px(12))
        box.pack(fill="x", pady=(px(14), 0))
        tk.Label(box, text=big, font=self._fonts.get(size, True), background=tone.fill, foreground=tone.ink, justify="left",
                 wraplength=px(420)).pack(anchor="w")
        for line in filter(None, lines):
            tk.Label(box, text=line, font=self._fonts.get(15), background=tone.fill, foreground=theme.INK, justify="left",
                     wraplength=px(420)).pack(anchor="w", pady=(px(4), 0))

        def unfold() -> None:
            more.pack_forget()
            self._original(body, text)

        *_others, more = self._buttons(buttons, *((("回去修改", self._back, "Primary.TButton"),) if fix else ()),
                                       ("關閉", self.destroy, "" if fix else "Primary.TButton"),
                                       ("查詢或取消掛號", self._open_records, ""), ("看院方原文", unfold, ""))
