# -*- coding: utf-8 -*-
"""「門診動態」的表格：一間診間一列，各間的待診人數可以直接上下比。

`room_view()` 決定要說什麼（純函式，看得到、測得到），`ClinicTable` 只負責畫。
**最重要的是目前診號和待診人數**（使用者定案 2026-12-23）：緊接在醫師後面、字最大、有底色；
緊接著是「狀態」：在看診、關診、連不上，或這些號碼是幾點的；再來是大約幾點看完。
其他欄位只是輔助，放在最右邊，用小而淡的字（使用者 2026-12-30：平常少看，但有時會看）。
原則：**號碼只在資料是這一輪查到的時候才用深色**。上次留下的資料變淡並寫明是幾點的；
關診、停診、連不上時不留號碼，免得和還在看的診混在一起。醫師會看這個號碼決定要不要現在過去診間。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Callable

from cmuh_common import ui_theme as theme
from cmuh_common.refresh_policy import clinic_old_after_seconds
from cmuh_common.reg64_utils import _reg64_tc_to_session_cn as slot_name

VALUES = ("掛號", "看完", "照光", "平常這時候\n看到幾號", "上一節\n關診")
NONE = "—"
#: 標題、相對寬度、靠哪一邊
COLUMNS = (("診間", 62, "w"), ("醫師", 82, "w"), ("時段", 92, "w"), ("目前診號", 134, "c"), ("待診人數", 134, "c"),
           ("狀態", 184, "w"), ("預計看完", 108, "w"),
           *zip(VALUES, (62, 62, 62, 92, 72), ("e",) * 5, strict=True))
STATE, FINISH, FIRST_VALUE = 5, 6, 7
#: 這兩欄最重要；數字後面的單位
KEYS = {3: "號", 4: "人"}
_MODES = (("auto", "自動（依電腦時間）"), ("1", "固定看上午"), ("2", "固定看下午"), ("3", "固定看晚上"))


@dataclass(frozen=True)
class RoomView:
    """一列此刻的內容。"""
    kind: str = "waiting"        # live / closed / off / not_open / stale / error / waiting
    state: str = ""              # 看診中、20:41 關診、連線逾時…
    light: str = ""              # 目前診號；沒有在看診時是空字串
    waiting: str = ""            # 幾個人在等；空字串不顯示
    doctor: str = ""
    slot: str = ""
    values: tuple[str, ...] = (NONE,) * len(VALUES)
    foot: str = ""               # 狀態下面那一行：幾點查到的、是不是正在重試
    old: bool = False            # 上次存的數字，不是剛查到的
    finish: tuple[str, str] = ("", "")      # 大約幾點看完、還要多久
    at: datetime | None = None   # 「看診中」是幾點查到的


def _text(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    return NONE if text in ("", "-", "--") else text


def finish_time(est: str, at: datetime) -> tuple[str, str]:
    """「~42分」→（「約 19:16」、「還要 42 分」）；算不出來就都不寫。`at` 是這些號碼幾點查到的。"""
    amount, unit = est.strip().lstrip("~")[:-1], est.strip()[-1:]
    try:
        minutes = float(amount) * {"分": 1, "時": 60}[unit]
    except (KeyError, ValueError):
        return "", ""
    if minutes < 1:
        return "", ""
    return f"約 {at + timedelta(minutes=minutes):%H:%M}", f"還要 {amount} {'分' if unit == '分' else '小時'}"


def room_view(result: dict, tracker: dict, now: datetime, *, est: str = "", hist: str = "",
              prev: str = "", retrying: bool = False) -> RoomView:
    """查詢結果 → 一列的內容。`retrying`：這一輪連不上，正拿上次的資料頂著。"""
    status = str(result.get("status", ""))
    light = _text(result.get("light"))
    if light in ("0", "休"):                 # 「0」是網頁解析不到號碼，不是 0 號
        light = NONE
    closed_at = tracker.get("actual_closing_dt")
    saved = str(result.get("saved_at", ""))[11:16]
    foot, old, at = "", False, now
    saved_foot = (f"{saved} 的號碼" if saved else "上次的號碼") + ("，連不上" if retrying else "，更新中")
    if closed_at:
        kind, state = "closed", f"{closed_at:%H:%M} 關診"
    elif result.get("is_closed"):
        kind, state = "closed", "已關診"
    elif "休診" in status:
        kind, state = "off", "休診"
    elif "尚未開診" in status:
        kind, state = "not_open", "尚未開診"
        old = bool(result.get("from_cache"))
        foot = saved_foot if old else ""
    elif "本日停診" in status or (result.get("is_stopped") and result.get("true_schedule_dayoff")):
        kind, state = "off", "本日停診"
    elif result.get("from_cache") or "快取" in status:
        kind, state = "stale", "不是最新"
        old, foot = True, saved_foot
        try:
            at = datetime.fromisoformat(str(result.get("saved_at")))
        except ValueError:
            est = ""                             # 不知道是幾點的號碼，就推不出幾點看完
    else:
        kind, state = "live", "看診中"
        foot = f"{now:%H:%M} 查到"

    number = light if kind in ("live", "stale") else ""
    values = (NONE,) * len(VALUES)
    waiting = ""
    if kind != "off" and str(result.get("light", "")) != "休":
        people = _text(result.get("waiting"))
        if kind in ("live", "stale") or kind == "not_open" and people not in (NONE, "0"):
            waiting = people
        values = (_text(result.get("total")), _text(result.get("completed", 0)),
                  _text(tracker.get("phototherapy_count", 0)), _text(hist), _text(prev))
    return RoomView(kind, state, number, waiting, str(result.get("doc_name") or tracker.get("doc_name") or ""),
                    slot_name(result.get("reg64_time_code")), values, foot, old,
                    finish_time(est, at) if kind in ("live", "stale") else ("", ""),
                    now if kind in ("live", "not_open") and not old else None)


def aged(view: RoomView, now: datetime) -> RoomView:
    """太久沒有新的一輪（例如電腦剛從睡眠醒來）：原本「看診中」的號碼也要改說是幾點的；
    「尚未開診」還是那句話，只是變淡並寫出幾點查的，和用舊資料頂著時一樣。"""
    if view.at is None or 0 <= (now - view.at).total_seconds() <= clinic_old_after_seconds(now.hour):
        return view
    view = replace(view, foot=f"{view.at:%H:%M} 的號碼，更新中", old=True, at=None)
    return view if view.kind == "not_open" else replace(view, kind="stale", state="不是最新")


def error_view(result: dict) -> RoomView:
    """連不上，也沒有今天的舊資料可以頂著。"""
    return RoomView("error", str(result.get("status") or "連線異常"),
                    slot=slot_name(result.get("reg64_time_code")), foot="會自動再試")


class ClinicRow:
    """表格的一列。診間號碼可以直接改；時段選單裡另有「清除統計」。"""

    def __init__(self, table: ClinicTable, room: tk.StringVar, mode: tk.StringVar,
                 on_change: Callable[[], None], on_reset: Callable[[], None],
                 cleared: Callable[[], str], on_restore: Callable[[], None]) -> None:
        self._table, self._room, self._mode, self._on_change = table, room, mode, on_change
        self.view = RoomView()
        fonts = table.fonts
        self.entry = ttk.Entry(table, textvariable=room, width=4, style="Tight.TEntry", font=fonts.get(15, True, True))
        self._before = room.get()
        self.entry.bind("<FocusIn>", lambda _e: self._editing())
        self.entry.bind("<Return>", lambda _e: self._entered())
        self.entry.bind("<FocusOut>", lambda _e: self._left())
        self.entry.bind("<Escape>", lambda _e: self._cancelled())
        self.slot = tk.Menubutton(
            table, font=fonts.get(14), background=theme.SURFACE, activebackground=theme.HOVER, foreground=theme.INK,
            relief="flat", borderwidth=0, padx=fonts.px(4), pady=fonts.px(3), cursor="hand2", takefocus=True,
            highlightthickness=1, highlightbackground=theme.SURFACE, highlightcolor=theme.LINK)
        menu = tk.Menu(self.slot, tearoff=False, font=fonts.get(14))
        for key, label in _MODES:
            menu.add_radiobutton(label=label, value=key, variable=mode, command=self._mode_chosen)
        menu.add_separator()
        menu.add_command(label="清除這位醫師的統計…", command=on_reset)
        last = menu.index("end")

        def offer_restore() -> None:
            """清除過才有「復原」；選單每次打開時決定。"""
            if menu.index("end") != last:
                menu.delete("end")
            if doctor := cleared():
                menu.add_command(label=f"復原 {doctor} 的統計", command=on_restore)

        menu.configure(postcommand=offer_restore)
        self.slot.configure(menu=menu)
        self._refresh_slot()

    def show(self, view: RoomView) -> None:
        if view != self.view:
            self.view = view
            self._refresh_slot()
            self._table.draw_row(self)

    def _refresh_slot(self) -> None:
        fixed = self._mode.get() != "auto"
        slot = slot_name(self._mode.get()) if fixed else self.view.slot
        if fixed and self.view.slot not in ("", slot):          # 前一節還沒看完：這一列現在是那一節的
            fixed, slot = False, self.view.slot
        self.slot.configure(text=("固定" if fixed else "") + (slot or "時段") + " ▾")

    # ── 輸入 ─────────────────────────────────────────────────────────
    def _mode_chosen(self) -> None:
        self.view = replace(self.view, slot="")          # 還是上一個時段的資料；新的查到之前先寫選的時段
        self._refresh_slot()
        self._on_change()

    def mode_changed(self) -> None:
        """程式自己改了時段（跨午、跨晚時回到自動）。"""
        self._refresh_slot()

    def _editing(self) -> None:
        self._before = self._room.get()

    def _entered(self) -> None:
        self._before = self._room.get()
        self._on_change()

    def _left(self) -> None:
        if self._room.get() != self._before:
            self._entered()

    def _cancelled(self) -> str:
        self._room.set(self._before)
        self._table.focus_set()
        return "break"


class ClinicTable(tk.Canvas):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts) -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=0, borderwidth=0, width=10)
        self.fonts = fonts
        self.rows: list[ClinicRow] = []
        self._head, self._row = fonts.px(50), fonts.px(72)
        self._edges: list[float] = []
        self.bind("<Configure>", lambda _e: self.draw())
        self._timer = self.after(20000, self._look_again)
        self.bind("<Destroy>", lambda _e: self.after_cancel(self._timer))

    def _look_again(self) -> None:
        self._timer = self.after(20000, self._look_again)
        for row in self.rows:
            row.show(aged(row.view, datetime.now()))

    def add(self, room: tk.StringVar, mode: tk.StringVar, *, on_change: Callable[[], None],
            on_reset: Callable[[], None], cleared: Callable[[], str] = lambda: "",
            on_restore: Callable[[], None] = lambda: None) -> ClinicRow:
        row = ClinicRow(self, room, mode, on_change, on_reset, cleared, on_restore)
        self.rows.append(row)
        self.configure(height=self._head + self._row * len(self.rows) + 1)
        return row

    def draw(self) -> None:
        width, f = self.winfo_width(), self.fonts
        if width < 50:
            return
        self.delete("all")
        total = sum(weight for _title, weight, _side in COLUMNS)
        wide = [width * weight / total for _title, weight, _side in COLUMNS]
        # 小螢幕：診間的輸入框有固定寬度，那一欄至少要放得下，不然會貼到醫師的姓名；從兩個大數字的欄位借
        short = max(0.0, max((row.entry.winfo_reqwidth() for row in self.rows), default=0) + f.px(12) - wide[0])
        wide[0] += short
        for i in KEYS:
            wide[i] -= short / len(KEYS)
        self._edges = [0.0]
        for each in wide:
            self._edges.append(self._edges[-1] + each)
        for i, (title, _weight, side) in enumerate(COLUMNS):
            key = i in KEYS
            self._cell(i, self._head / 2, title, 15 if key else 12, theme.INK if key else theme.MUTED, bold=key, side=side, tags="head")
        gap, bottom = f.px(3), self._head + self._row * len(self.rows)
        for i in KEYS:
            self.create_rectangle(self._edges[i] + gap, self._head, self._edges[i + 1] - gap, bottom, fill=theme.KEY, width=0)
        self.create_line(0, self._head, width, self._head, fill=theme.LINE)
        for i, row in enumerate(self.rows):
            top = self._head + (i + 1) * self._row
            self.create_line(0, top, width, top, fill=theme.HAIRLINE)
            middle = top - self._row / 2
            self.create_window(self._edges[0] + f.px(10), middle, window=row.entry, anchor="w")
            self.create_window(self._edges[2] + f.px(6), middle, window=row.slot, anchor="w")
            self.draw_row(row)

    def _cell(self, column: int, y: float, text: str, size: float, ink: str, *, bold: bool = False,
              side: str = "e", tags: Any = ()) -> None:
        pad, (left, right) = self.fonts.px(10), self._edges[column:column + 2]
        where: dict[str, tuple[float, Any, Any]] = {
            "w": (left + pad, "w", "left"), "c": ((left + right) / 2, "center", "center"), "e": (right - pad, "e", "right")}
        x, anchor, justify = where[side]
        self.create_text(x, y, text=text, fill=ink, tags=tags, anchor=anchor, justify=justify,
                         width=right - left - pad, font=self.fonts.get(size, bold, text.isascii()))

    def _number(self, column: int, y: float, text: str, ink: str, bold: bool, tag: str) -> None:
        """最重要的數字：大字，個位數上下對齊，後面跟著小小的單位。"""
        px, middle = self.fonts.px, sum(self._edges[column:column + 2]) / 2
        self.create_text(middle + px(24), y, text=text, fill=ink, tags=tag, anchor="e", font=self.fonts.get(34, bold, True))
        self.create_text(middle + px(29), y + px(9), text=KEYS[column], fill=theme.MUTED, tags=tag, anchor="w", font=self.fonts.get(13))

    def draw_row(self, row: ClinicRow) -> None:
        if not self._edges:
            return                               # 還沒顯示；有了大小會整張畫
        index = self.rows.index(row)
        tag, view = f"row{index}", row.view
        self.delete(tag)
        y = self._head + (index + 0.5) * self._row
        fresh = view.kind in ("live", "not_open") and not view.old
        ink = theme.INK if fresh else theme.FADED
        alarm = {"stale": theme.NEAR.ink, "error": theme.STOPPED.ink}.get("stale" if view.old else view.kind)
        self._cell(1, y, view.doctor, 16, theme.FADED if view.kind in ("off", "closed") else theme.INK, bold=True, side="w",
                   tags=tag)
        for column, value in zip(KEYS, (view.light, view.waiting), strict=True):
            if value == NONE:
                self._cell(column, y, NONE, 15, theme.FADED, side="c", tags=tag)
            elif value:
                self._number(column, y, value, ink, fresh, tag)
        self._state(y, view, alarm, tag)
        self._pair(FINISH, y, view.finish, 15, theme.INK if fresh else theme.FADED, tag)
        for i, value in enumerate(view.values):
            if value != NONE:
                self._cell(FIRST_VALUE + i, y, value, 13, theme.MUTED if fresh else theme.FADED, tags=tag)

    def _pair(self, column: int, y: float, lines: tuple[str, str], size: float, ink: str, tag: str, *,
              bold: bool = False, indent: float = 0) -> None:
        """一格兩行：上面是重點，下面是小一點的說明；只有一行時放在正中間。"""
        x, room, f = self._edges[column] + self.fonts.px(10) + indent, self.fonts.px(11), self.fonts
        width = self._edges[column + 1] - x
        first, second = lines
        if first:
            self.create_text(x, y - (room if second else 0), text=first, fill=ink, tags=tag, anchor="w", width=width,
                             font=f.get(size, bold))
        if second:
            self.create_text(x, y + room, text=second, fill=theme.MUTED, tags=tag, anchor="w", width=width, font=f.get(12.5))

    def _state(self, y: float, view: RoomView, alarm: str | None, tag: str) -> None:
        """實心圓：在看診；空心圓：在看診，但號碼是舊的；叉：連不上。其他只寫字。形狀不同，不靠顏色分辨。"""
        px, shape = self.fonts.px, "live" if view.kind == "live" else "error" if view.kind == "error" else "old" if view.old else ""
        x, r = self._edges[STATE] + px(15), px(4.5)
        top = y - px(11)
        box = (x - r, top - r, x + r, top + r)
        if shape == "live":
            self.create_oval(*box, fill=theme.GOOD, outline="", tags=tag)
        elif shape == "old":
            self.create_oval(*box, outline=theme.NEAR.ink, width=px(1.8), tags=tag)
        elif shape:
            for start, end in ((top - r, top + r), (top + r, top - r)):
                self.create_line(x - r, start, x + r, end, fill=theme.STOPPED.ink, width=px(1.8), tags=tag)
        ink = alarm or (theme.INK if view.kind == "live" else theme.MUTED)
        self._pair(STATE, y, (view.state, view.foot), 15, ink, tag, bold=bool(shape), indent=px(18) if shape else 0)
