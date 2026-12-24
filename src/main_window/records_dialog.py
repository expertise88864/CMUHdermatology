"""查詢或取消掛號：在這裡輸入病人資料，程式打開院方網頁並填好四格。

院方要使用者自己勾「我不是機器人」，之後的確認和取消也都由使用者在院方網頁按；程式只填空格，不送出。
病人資料不存檔、不寫紀錄。
"""
from __future__ import annotations

import logging
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import ttk
from typing import Any, Callable

from cmuh_common import booking
from cmuh_common import ui_theme as theme
from cmuh_common.browser_form import FormWindow
from main_window.page_dialog import PageDialog

_SIZE = (720, 640)          # 院方網頁視窗，剛好看得到整張表單（單位是瀏覽器的點，會跟著螢幕縮放放大）


class RecordsDialog(PageDialog):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, typed: tuple[str, str, str] = ("", "", ""), about: str = "",
                 window: Callable[[], FormWindow] = FormWindow) -> None:
        super().__init__(parent, fonts, "查詢或取消掛號")
        self._about, self._window = about, window
        self._patient, self._year, self._month, self._day, self._status = (tk.StringVar(self) for _ in range(5))
        for var, value in zip((self._patient, self._month, self._day), typed, strict=True):
            var.set(value)
        self._ask()
        self._appear(parent)

    def _ask(self) -> None:
        body, buttons = self._page("查詢或取消掛號", "填好後會打開院方網頁，幫你把這四格填進去。")
        self._status.set("年是民國年，例如 65。打西元年也可以。")
        entry = self._form(body, self._patient, ((self._year, "年"), (self._month, "月"), (self._day, "日")), self._status, self._check)
        ttk.Label(body, text="\n".join(filter(None, (self._about, booking.CANCEL_RULE, booking.PHONE))), style="Note.TLabel",
                  padding=0, justify="left", wraplength=self._fonts.px(440)).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(self._fonts.px(12), 0))
        self._buttons(buttons, ("開啟院方網頁並填好", self._check, "Primary.TButton"), ("關閉", self.destroy, ""))
        if self._patient.get():         # 剛才掛號時打過了，只差年
            entry = next(w for w in body.grid_slaves(row=1, column=1)[0].winfo_children() if isinstance(w, ttk.Entry))
        entry.focus_set()

    def _check(self) -> None:
        try:
            patient, _kind = booking.clean_patient(self._patient.get())
            year, month, day = booking.clean_birth_date(self._year.get(), self._month.get(), self._day.get(), datetime.now().date())
        except booking.NotBooked as wrong:
            self._status.set(str(wrong))
            self.bell()
            return
        self._page("正在打開院方網頁…", "大約要幾秒。填好之前先不要在那個視窗打字。")
        window = self._window()
        place = self._beside()
        words = (("病歷號", patient), ("年", year), ("月", month), ("日", day))

        def work() -> str:
            if not window.open(booking.RECORDS_PAGE + "#form02", _SIZE, place):
                return "none"
            return "filled" if window.fill(booking.RECORDS_PAGE, words) else "empty"

        def shown(answer: Any) -> None:
            self._in_background(window.wait_and_clean, lambda _answer: None)
            self._opened(answer)
        self._in_background(work, shown)

    def _beside(self) -> tuple[int, int]:
        """院方網頁放在這個視窗右邊；放不下就靠螢幕右緣。"""
        zoom = max(1.0, self.winfo_fpixels("1i") / 96)
        right = (self.winfo_rootx() + self.winfo_width()) / zoom + 12
        return max(0, int(min(right, self.winfo_screenwidth() / zoom - _SIZE[0]))), max(0, int(self.winfo_rooty() / zoom) - 40)

    def _opened(self, answer: Any) -> None:
        filled = answer == "filled"
        logging.info("[取消掛號] 院方網頁%s", "已填好" if filled else "沒有自動填好")
        if answer == "none":
            webbrowser.open(booking.RECORDS_PAGE)
        body, buttons = self._page("已經填好，接著在院方網頁完成" if filled else "這次沒有自動填好",
                                   "" if filled else "院方網頁已經打開，請在那裡自己填證號和生日，再照下面做。")
        for n, step in enumerate(("勾「我不是機器人」。院方有時會要你選圖片。", "按「送出查詢」。", "查到之後，選要取消的那一筆。"), 1):
            ttk.Label(body, text=f"{n}.  {step}", padding=0, font=self._fonts.get(15)).pack(anchor="w", pady=(self._fonts.px(10), 0))
        ttk.Label(body, text="看到院方說取消完成才算數。用完請把院方網頁關掉，病人資料就會清掉。", style="Note.TLabel", padding=0,
                  justify="left", wraplength=self._fonts.px(440)).pack(anchor="w", pady=(self._fonts.px(14), 0))
        self._buttons(buttons, ("關閉", self.destroy, "Primary.TButton"), ("重新填一次", self._ask, ""))
