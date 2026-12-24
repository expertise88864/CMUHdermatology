"""設定頁「門診醫師」的找醫師：打姓名、科別或代號，點一下就加入；名單沒有的可以自己填代號和姓名。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Collection
from tkinter import ttk

from cmuh_common import doctor_directory
from cmuh_common.ui_layout import px

_HINT = "打姓名、科別或代號，例如「陳」「骨科」「骨科 陳」。"
_ROWS = 8


class DoctorFinder(ttk.Frame):
    """`add(代號, 姓名)` 加進名單；`have()` 是已經加入的代號。"""

    def __init__(self, parent: tk.Misc, add: Callable[[str, str], None], have: Callable[[], Collection[str]]) -> None:
        super().__init__(parent)
        self._add, self._have = add, have
        self.query = tk.StringVar(self)
        line = ttk.Frame(self)
        line.pack(fill="x")
        ttk.Label(line, text="加入醫師", padding=0).pack(side="left", padx=(0, px(self, 6)))
        self.entry = ttk.Entry(line, textvariable=self.query, width=20)
        self.entry.pack(side="left", padx=(0, px(self, 12)))
        self.button = ttk.Button(line, text="加入", command=self.take, state="disabled")
        self.button.pack(side="left")
        self.note = ttk.Label(self, text=_HINT, style="Note.TLabel", padding=0)
        self.note.pack(anchor="w", pady=(px(self, 6), 0))

        self._box = ttk.Frame(self)
        self.found = ttk.Treeview(self._box, columns=("department", "name", "code", "times"), show="headings", height=_ROWS, selectmode="browse")
        for column, title, width in (("department", "科別", 170), ("name", "醫師", 110), ("code", "代號", 90), ("times", "固定看診", 330)):
            self.found.heading(column, text=title, anchor="w")
            self.found.column(column, width=px(self, width), anchor="w", stretch=column == "times")
        bar = ttk.Scrollbar(self._box, command=self.found.yview)
        self.found.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.found.pack(side="left", fill="x", expand=True)

        self.query.trace_add("write", lambda *_a: self.search())
        self.found.bind("<<TreeviewSelect>>", lambda _e: self._selected())
        self.found.bind("<Double-1>", lambda e: self.take() if self.found.identify_row(e.y) else None)
        self.found.bind("<Return>", lambda _e: self.take())
        self.entry.bind("<Return>", lambda _e: self.take())
        self.entry.bind("<Down>", lambda _e: self._into_list())

    def search(self) -> None:
        text = self.query.get().strip()
        doctors = doctor_directory.find(text)
        self.found.delete(*self.found.get_children())
        have = {doctor_directory.clean_code(code) for code in self._have()}
        for doctor in doctors:
            shown = next((name for name in doctor.departments if text and text in name), doctor.departments[0])
            self.found.insert("", "end", iid=doctor.code, values=(shown, doctor.name, doctor.code, "已加入" if doctor.code in have else doctor.schedule))
        if doctors:
            self.found.configure(height=min(_ROWS, max(3, len(doctors))))
            self._box.pack(fill="x", pady=(px(self, 8), 0))
            first = next((doctor.code for doctor in doctors if doctor.code not in have), None)
            if first:
                self.found.selection_set(first)
        else:
            self._box.pack_forget()
        self.note.configure(text=f"{len(doctors)} 位。點兩下，或選好按「加入」。" if doctors else
                            "查不到。請在下面自己填代號和姓名。" if text else _HINT)
        self._selected()

    def _selected(self) -> None:
        self.button.state(["!disabled" if self._chosen() else "disabled"])

    def _chosen(self) -> str:
        """選到的代號；已經加入的不算。"""
        picked = self.found.selection()
        have = {doctor_directory.clean_code(code) for code in self._have()}
        return picked[0] if picked and picked[0] not in have else ""

    def _into_list(self) -> str:
        if rows := self.found.get_children():
            self.found.focus_set()
            self.found.focus((self.found.selection() or rows)[0])
        return "break"

    def take(self) -> None:
        doctor = doctor_directory.by_code(self._chosen())
        if doctor is None:
            return
        self._add(doctor.code, doctor.name)
        self.query.set("")
        self.search()
        self.note.configure(text=f"已加入 {doctor.name}。按「儲存所有設定」後，月曆就會開始查。")
