# -*- coding: utf-8 -*-
"""在月曆點一位醫師之後，右邊列出他今天起十週的每一節門診，並標出是哪一週。"""
from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Callable, NamedTuple

from cmuh_common import ui_theme as theme
from main_window.calendar_view import Row
from main_window.week_choice import week_name


class Visit(NamedTuple):
    date_text: str      # 12/23 週三
    session: str
    row: Row
    week: int = 0       # 0 是本週，1 是下週
    day: date | None = None
    bookable: bool = False      # 可以在這裡預約掛號


def summary(visits: list[Visit]) -> str:
    """例：「今天起十週 24 節，3 節止掛」。休診的不算一節。"""
    held = [v for v in visits if v.row.tag not in ("dayoff", "no_clinic")]
    stopped = sum("止掛" in v.row.parts()[1] for v in held)
    if not held:
        return "今天起十週沒有門診"
    return f"今天起十週 {len(held)} 節" + (f"，{stopped} 節止掛" if stopped else "")


class DoctorPanel(tk.Frame):
    WIDTH = 304
    _COLUMNS = (("date", "日期", 82, "w"), ("session", "時段", 42, "w"), ("place", "診間", 62, "w"),
                ("count", "人數", 38, "e"), ("note", "", 52, "w"))

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_close: Callable[[], None],
                 on_book: Callable[[Visit], None] = lambda _visit: None) -> None:
        super().__init__(parent, background=theme.SURFACE, width=fonts.px(self.WIDTH), highlightthickness=1,
                         highlightbackground=theme.LINE)
        self.pack_propagate(False)
        head = tk.Frame(self, background=theme.SURFACE)
        head.pack(fill="x", padx=fonts.px(12), pady=(fonts.px(8), 0))
        self._name = tk.Label(head, font=fonts.get(18, True), background=theme.SURFACE, foreground=theme.INK, padx=0)
        self._name.pack(side="left")
        theme.button(head, "關閉", on_close).pack(side="right")
        self._summary = tk.Label(self, font=fonts.get(13), background=theme.SURFACE, foreground=theme.MUTED,
                                 anchor="w", justify="left", padx=0)
        self._summary.pack(fill="x", padx=fonts.px(12), pady=(fonts.px(2), fonts.px(6)))

        body = tk.Frame(self, background=theme.SURFACE)
        body.pack(fill="both", expand=True, padx=(fonts.px(6), 0), pady=(0, fonts.px(6)))
        style = ttk.Style(self)
        style.configure("Visits.Treeview", font=fonts.get(13), rowheight=fonts.px(25), borderwidth=0,
                        background=theme.SURFACE, fieldbackground=theme.SURFACE)
        style.configure("Visits.Treeview.Heading", font=fonts.get(12), foreground=theme.MUTED)
        style.layout("Visits.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])      # 不要外框
        self._table = ttk.Treeview(body, style="Visits.Treeview", show="headings", selectmode="none",
                                   columns=[key for key, *_ in self._COLUMNS])
        for key, title, width, anchor in self._COLUMNS:
            self._table.heading(key, text=title, anchor=anchor)      # type: ignore[arg-type]
            self._table.column(key, width=fonts.px(width), anchor=anchor, stretch=key == "note")  # type: ignore[arg-type]
        for tag, tone in (("full", theme.STOPPED), ("alert", theme.NEAR), ("off", theme.OFF)):
            self._table.tag_configure(tag, foreground=tone.ink, background=tone.fill or theme.SURFACE)
        self._table.tag_configure("week", font=fonts.get(13, True), foreground=theme.INK, background=theme.KEY)
        bar = ttk.Scrollbar(body, orient="vertical", command=self._table.yview)
        self._table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._table.pack(side="left", fill="both", expand=True)
        self._shown: tuple[str, list[Visit], str] | None = None
        self._rows: dict[str, Visit] = {}
        self._under = ""
        self._table.tag_configure("under", foreground=theme.LINK, background=theme.SELECTED)
        self._table.bind("<Motion>", lambda event: self._point_at(self._table.identify_row(event.y)))
        self._table.bind("<Leave>", lambda _event: self._point_at(""))
        self._table.bind("<ButtonRelease-1>", lambda event: self._pressed(self._table.identify_row(event.y), on_book))

    def _pressed(self, line: str, on_book: Callable[[Visit], None]) -> None:
        if line in self._rows:
            on_book(self._rows[line])

    def _point_at(self, line: str) -> None:
        """可以掛號的那一列，滑鼠指到時變色。"""
        line = line if line in self._rows else ""
        if line == self._under:
            return
        if self._under and self._table.exists(self._under):
            self._table.item(self._under, tags=self._table.item(self._under, "tags")[:1])
        if line:
            self._table.item(line, tags=(*self._table.item(line, "tags"), "under"))
        self._under = line
        self._table.configure(cursor="hand2" if line else "")

    def show(self, doctor: str, visits: list[Visit], seen_at: str) -> None:
        """`seen_at`：這位醫師的人數幾點查到的；空字串表示還是舊資料。"""
        if (doctor, visits, seen_at) == self._shown:
            return
        same_doctor = self._shown is not None and self._shown[0] == doctor
        place = self._table.yview()[0] if same_doctor else 0.0
        self._shown = (doctor, visits, seen_at)
        self._name.configure(text=doctor)
        self._summary.configure(text=f"{summary(visits)}\n" + (f"{seen_at} 的人數" if seen_at else "還是上次的人數，更新中")
                                + ("　·　點一節可以預約掛號" if any(v.bookable for v in visits) else ""))
        self._table.delete(*self._table.get_children())
        self._rows.clear()
        last, week = "", -1
        for visit in visits:
            if visit.week != week:
                week = visit.week
                self._table.insert("", "end", tags=("week",), values=(week_name(week),))
            number, note = visit.row.parts()
            if visit.row.old and seen_at:           # 只有這個分院沒查到
                note = "　".join(filter(None, (note, "上次的人數")))
            tag = "off" if visit.row.tone is theme.OFF else visit.row.tag
            line = self._table.insert("", "end", tags=(tag,), values=(
                visit.date_text if visit.date_text != last else "", visit.session, visit.row.place, number, note))
            last = visit.date_text
            if visit.bookable:
                self._rows[line] = visit
        self._table.yview_moveto(place)
