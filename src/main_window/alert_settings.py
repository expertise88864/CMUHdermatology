"""設定頁「止掛提醒」的兩塊：哪些醫師的哪一診滿幾人要提醒、寄給誰。

這裡只管畫面和目前填的值；驗證和存檔在 `settings_tab.py`，判斷要不要提醒在 `cmuh_common/`。
"""
from __future__ import annotations

import re
import tkinter as tk
from collections.abc import Callable, Mapping
from tkinter import ttk

from cmuh_common import ui_theme as theme
from cmuh_common.threshold_policy import Slot, slot_key, slot_of
from cmuh_common.ui_layout import hint, px

_ADD = "加入醫師…"
_SESSIONS, _DAYS = ("上午", "下午", "晚上"), "一二三四五六日"
_MAIL = re.compile(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+")


class AlertTable(ttk.Frame):
    """名單裡的醫師才提醒。排成一張週曆：上面是星期，左邊是時段，有診的那幾格各填一個人數，空白的不提醒。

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
        var.trace_add("write", lambda *_a: (self._tint(), self._edited()))
        return var

    def _tint(self) -> None:
        """已經到了填的人數，那一診的人數變紅。"""
        for (name, slot), label in self._counts.items():
            now, limit = str(label.cget("text")).removesuffix(" 人"), self._limits[name][slot].get().strip()
            reached = now.isdecimal() and limit.isdecimal() and int(now) >= int(limit) > 0
            label.configure(foreground=theme.STOPPED.ink if reached else theme.MUTED)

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
        self._tint()

    def _draw(self) -> None:
        for old in self._table.winfo_children():
            old.destroy()
        self._counts.clear()
        now = {name: self._clinics(name) for name in self._limits}
        for name, limits in self._limits.items():
            for slot in now[name]:
                limits.setdefault(slot, self._var(""))
        days = 7 if any(slot[0] == 6 for limits in self._limits.values() for slot in limits) else 6
        last = days + 2
        for column in range(2, 10):
            self._table.columnconfigure(column, weight=int(column < last), uniform="day" if column < last else "")
        if not self._limits:
            ttk.Label(self._table, text="還沒有醫師，所以不會提醒。從下面的選單加入。", style="Note.TLabel", padding=0).grid(
                row=0, column=0, columnspan=last + 1, sticky="w", pady=px(self, 10))
            self._drawn()
            return
        for day in range(days):
            ttk.Label(self._table, text=f"週{_DAYS[day]}", style="Note.TLabel", padding=0).grid(
                row=0, column=day + 2, sticky="w", pady=(px(self, 8), px(self, 6)))
        line = 1
        for name, limits in self._limits.items():
            tk.Frame(self._table, background=theme.HAIRLINE, height=1).grid(row=line, column=0, columnspan=last + 1, sticky="ew", pady=(0, px(self, 6)))
            ttk.Label(self._table, text=name, style="Heading.TLabel", padding=0).grid(
                row=line + 1, column=0, sticky="w", padx=(0, px(self, 14)), pady=px(self, 3))
            ttk.Button(self._table, text="移除", style="Link.TButton", command=lambda name=name: self.remove(name)).grid(
                row=line + 1, column=last, sticky="e")
            line = self._draw_slots(name, limits, now[name], line + 1, days)
        tk.Frame(self._table, background=theme.SURFACE, height=px(self, 4)).grid(row=line, column=0)
        self._tint()
        self._drawn()

    def _draw_slots(self, name: str, limits: dict[Slot, tk.StringVar], now: Mapping[Slot, int], line: int, days: int) -> int:
        """一位醫師的幾列，沒有診的時段不列；回傳下一列的位置。"""
        if not limits:
            ttk.Label(self._table, text="正在查他的診次，查到就會列在這裡。", style="Note.TLabel", padding=0).grid(
                row=line, column=2, columnspan=days, sticky="w", pady=px(self, 8))
            return line + 1
        for session in _SESSIONS:
            here = sorted(slot for slot in limits if slot[1] == session)
            if not here:
                continue
            ttk.Label(self._table, text=session, style="Note.TLabel", padding=0).grid(row=line, column=1, sticky="w", padx=(0, px(self, 12)))
            for slot in here:
                one = ttk.Frame(self._table)
                one.grid(row=line, column=slot[0] + 2, sticky="w", pady=px(self, 3))
                ttk.Entry(one, textvariable=limits[slot], width=4).pack(side="left", padx=(0, px(self, 6)))
                count = ttk.Label(one, text=f"{now[slot]} 人" if slot in now else "", style="Note.TLabel", padding=0)
                count.pack(side="left")
                self._counts[name, slot] = count
            line += 1
        return line


class MailList(ttk.Frame):
    """收件人全部攤開，一人一行，後面有「移除」。裡面不另外捲動。"""

    def __init__(self, parent: tk.Misc, edited: Callable[[], None], drawn: Callable[[], None]) -> None:
        super().__init__(parent)
        self._edited, self._drawn = edited, drawn
        self._mails: list[str] = []
        self._box = ttk.Frame(self, style="Card.TFrame", padding=(px(self, 16), px(self, 5)))
        self._box.pack(fill="x")
        line = ttk.Frame(self)
        line.pack(fill="x", pady=(px(self, 8), 0))
        typed = tk.StringVar(self)
        self.entry = ttk.Entry(line, width=34, textvariable=typed)
        hint(self.entry, "name@example.com", typed)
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
            ttk.Label(self._box, text="沒有收件人，只會跳 Windows 通知。", style="Note.TLabel", padding=0).pack(
                anchor="w", pady=px(self, 8))
        for n, mail in enumerate(self._mails):
            if n:
                tk.Frame(self._box, background=theme.HAIRLINE, height=1).pack(fill="x")
            one = ttk.Frame(self._box)
            one.pack(fill="x", pady=px(self, 2))
            ttk.Label(one, text=mail, padding=0).pack(side="left")
            ttk.Button(one, text="移除", style="Link.TButton", command=lambda mail=mail: self.remove(mail)).pack(side="right")
        self._drawn()
