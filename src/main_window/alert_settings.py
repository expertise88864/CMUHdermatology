"""設定頁「止掛提醒」的兩塊：哪些醫師的哪一診滿幾人要提醒、寄給誰。

這裡只管畫面和目前填的值；驗證和存檔在 `settings_tab.py`，判斷要不要提醒在 `cmuh_common/`。
"""
from __future__ import annotations

import re
import tkinter as tk
from collections.abc import Callable, Mapping
from tkinter import ttk

from cmuh_common import ui_theme as theme
from cmuh_common.threshold_policy import Slot, slot_key, slot_of, slot_words
from cmuh_common.ui_layout import px

_ACROSS = 4
_ADD = "加入醫師…"
_ORDER = {"上午": 0, "下午": 1, "晚上": 2}
_MAIL = re.compile(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+")


class AlertTable(ttk.Frame):
    """名單裡的醫師才提醒。每位列出他每週的診次，各填一個人數，空白的那一診不提醒。

    `clinics(姓名)`：目前查得到的診次 → 最近一診的人數。`suggest(姓名)`：加入時先填好的人數。
    """

    def __init__(self, parent: tk.Misc, doctors: Callable[[], list[str]], clinics: Callable[[str], Mapping[Slot, int]],
                 suggest: Callable[[str], Mapping[Slot, object]], look_up: Callable[[str], None],
                 edited: Callable[[], None], drawn: Callable[[], None]) -> None:
        super().__init__(parent)
        self._doctors, self._clinics, self._suggest, self._look_up = doctors, clinics, suggest, look_up
        self._edited, self._drawn = edited, drawn
        self._limits: dict[str, dict[Slot, tk.StringVar]] = {}
        self._counts: dict[tuple[str, Slot], ttk.Label] = {}
        self._table = ttk.Frame(self, style="Card.TFrame", padding=(px(self, 16), px(self, 3)))
        self._table.pack(fill="x")
        self._table.columnconfigure(1, weight=1)
        self.chooser = ttk.Combobox(self, state="readonly", width=14, postcommand=self._offer)
        self.chooser.set(_ADD)
        self.chooser.pack(anchor="w", pady=(px(self, 8), 0))
        self.chooser.bind("<<ComboboxSelected>>", lambda _e: self._chosen())

    # ── 值 ───────────────────────────────────────────────────────────
    def value(self) -> dict[str, dict[str, str]]:
        """{醫師: {'2晚上': '100'}}；沒填的不列。"""
        return {name: {slot_key(slot): var.get().strip() for slot, var in limits.items() if var.get().strip()}
                for name, limits in self._limits.items()}

    def set(self, value: Mapping[str, Mapping[str, object]]) -> None:
        self._limits = {name: {slot: self._var(text) for key, text in limits.items() if (slot := slot_of(key))}
                        for name, limits in value.items()}
        self._draw()

    def _var(self, text: object) -> tk.StringVar:
        var = tk.StringVar(self, str(text))
        var.trace_add("write", lambda *_a: self._edited())
        return var

    # ── 加入與移除 ───────────────────────────────────────────────────
    def _offer(self) -> None:
        self.chooser.configure(values=[name for name in self._doctors() if name not in self._limits])

    def _chosen(self) -> None:
        name = self.chooser.get()
        self.chooser.set(_ADD)
        self.chooser.selection_clear()
        if name in self._doctors():
            self.add(name)

    def add(self, name: str) -> None:
        if name in self._limits:
            return
        self._limits[name] = {slot: self._var(value) for slot, value in self._suggest(name).items()}
        self._draw()
        self._edited()
        self._look_up(name)

    def remove(self, name: str) -> None:
        self._limits.pop(name, None)
        self._draw()
        self._edited()

    # ── 畫面 ─────────────────────────────────────────────────────────
    def refresh(self) -> None:
        """門診資料更新了：人數跟著改；多了診次就重畫，正在這裡打字時等下一次更新。"""
        now = {name: self._clinics(name) for name in self._limits}
        focus = str(self.tk.call("focus", "-displayof", self))        # 下拉清單不是 Python 的元件，focus_get() 會出錯
        if any(now[name].keys() - limits.keys() for name, limits in self._limits.items()) \
                and not focus.startswith(str(self._table)):
            self._draw()
            return
        for (name, slot), label in self._counts.items():
            label.configure(text=f"{now[name][slot]} 人" if slot in now[name] else "")

    def _draw(self) -> None:
        for old in self._table.winfo_children():
            old.destroy()
        self._counts.clear()
        if not self._limits:
            ttk.Label(self._table, text="還沒有醫師，所以不會提醒。從下面的選單加入。", style="Note.TLabel", padding=0).grid(
                row=0, column=0, columnspan=3, sticky="w", pady=px(self, 10))
        for n, (name, limits) in enumerate(self._limits.items()):
            if n:
                tk.Frame(self._table, background=theme.HAIRLINE, height=1).grid(row=n * 2 - 1, column=0, columnspan=3, sticky="ew")
            now = self._clinics(name)
            for slot in now:
                limits.setdefault(slot, self._var(""))
            ttk.Label(self._table, text=name, style="Heading.TLabel", padding=0, width=8).grid(
                row=n * 2, column=0, sticky="nw", pady=px(self, 13))
            self._draw_slots(name, limits, now).grid(row=n * 2, column=1, sticky="ew", pady=px(self, 5))
            ttk.Button(self._table, text="移除", style="Link.TButton", command=lambda name=name: self.remove(name)).grid(
                row=n * 2, column=2, sticky="ne", padx=(px(self, 8), 0), pady=px(self, 8))
        self._drawn()

    def _draw_slots(self, name: str, limits: dict[Slot, tk.StringVar], now: Mapping[Slot, int]) -> ttk.Frame:
        box = ttk.Frame(self._table)
        for column in range(_ACROSS):
            box.columnconfigure(column, weight=1, uniform="slot")
        if not limits:
            ttk.Label(box, text="正在查他的診次，查到就會列在這裡。", style="Note.TLabel", padding=0).grid(
                row=0, column=0, columnspan=_ACROSS, sticky="w", pady=px(self, 8))
        for n, slot in enumerate(sorted(limits, key=lambda slot: (slot[0], _ORDER[slot[1]]))):
            one = ttk.Frame(box)
            one.grid(row=n // _ACROSS, column=n % _ACROSS, sticky="w", pady=px(self, 3))
            ttk.Label(one, text=slot_words(slot), padding=0).pack(side="left")
            ttk.Entry(one, textvariable=limits[slot], width=5).pack(side="left", padx=px(self, 6))
            count = ttk.Label(one, text=f"{now[slot]} 人" if slot in now else "", style="Note.TLabel", padding=0)
            count.pack(side="left")
            self._counts[name, slot] = count
        return box


class MailList(ttk.Frame):
    """收件人全部攤開，兩欄；每一個後面有「移除」。裡面不另外捲動。"""

    def __init__(self, parent: tk.Misc, edited: Callable[[], None], drawn: Callable[[], None]) -> None:
        super().__init__(parent)
        self._edited, self._drawn = edited, drawn
        self._mails: list[str] = []
        self._box = ttk.Frame(self, style="Card.TFrame", padding=(px(self, 16), px(self, 5)))
        self._box.pack(fill="x")
        for column in (0, 1):
            self._box.columnconfigure(column, uniform="mail")
        line = ttk.Frame(self)
        line.pack(fill="x", pady=(px(self, 8), 0))
        self.entry = ttk.Entry(line, width=34)
        self.entry.pack(side="left", padx=(0, px(self, 8)))
        self.entry.bind("<Return>", lambda _e: self.add())
        ttk.Button(line, text="新增收件人", command=self.add).pack(side="left")
        self.note = ttk.Label(line, foreground=theme.STOPPED.ink)
        self.note.pack(side="left", padx=px(self, 8))

    def value(self) -> list[str]:
        return list(self._mails)

    def set(self, mails: list[str]) -> None:
        self._mails = [str(mail) for mail in mails if str(mail).strip()]
        self._draw()

    def add(self) -> None:
        typed = self.entry.get().strip()
        if not typed:
            return
        if not _MAIL.fullmatch(typed):
            self.note.configure(text="信箱格式不對，例如 name@example.com")
            return
        if typed.lower() in (mail.lower() for mail in self._mails):
            self.note.configure(text="這個信箱已經在上面了")
            return
        self.note.configure(text="")
        self.entry.delete(0, "end")
        self._mails.append(typed)
        self._draw()
        self._edited()

    def remove(self, mail: str) -> None:
        self._mails.remove(mail)
        self._draw()
        self._edited()

    def _draw(self) -> None:
        for old in self._box.winfo_children():
            old.destroy()
        if not self._mails:
            ttk.Label(self._box, text="沒有收件人，只會跳 Windows 通知。", style="Note.TLabel", padding=0).grid(
                row=0, column=0, columnspan=2, sticky="w", pady=px(self, 8))
        for n, mail in enumerate(self._mails):
            one = ttk.Frame(self._box)
            one.grid(row=n // 2, column=n % 2, sticky="ew", padx=(px(self, 48) if n % 2 else 0, 0))
            one.columnconfigure(0, weight=1)
            ttk.Label(one, text=mail, padding=0).grid(row=0, column=0, sticky="w")
            ttk.Button(one, text="移除", style="Link.TButton", command=lambda mail=mail: self.remove(mail)).grid(
                row=0, column=1, padx=(px(self, 12), 0))
        self._drawn()
