# -*- coding: utf-8 -*-
"""「門診動態」的表格：一間診間一列，各間的待診人數可以直接上下比。

`room_view()` 決定要說什麼（純函式，看得到、測得到），`ClinicTable` 只負責畫。
**最重要的是目前診號和待診人數**（使用者定案 2026-12-23）：緊接在醫師後面、字最大、有底色；
其他欄位只是輔助，用小而淡的字。
原則：**號碼只在資料是這一輪查到的時候才用深色**。上次留下的資料變淡並寫明是幾點的；
連不上、停診都寫明原因。醫師會看這個號碼決定要不要現在過去診間。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Callable

from cmuh_common import ui_theme as theme
from cmuh_common.reg64_utils import _reg64_tc_to_session_cn as slot_name

VALUES = ("掛號總數", "總完成數", "照光完成", "推估剩餘\n時間", "近月此刻\n平均診號", "上一時段\n關診")
NONE = "—"
#: 標題、相對寬度、靠哪一邊
COLUMNS = (("診間", 62, "w"), ("醫師", 82, "w"), ("時段", 92, "w"), ("目前診號", 134, "c"), ("待診人數", 134, "c"),
           *zip(VALUES, (74, 74, 74, 84, 84, 80), ("e",) * 6, strict=True), ("資料時間", 166, "w"))
#: 這兩欄最重要；數字後面的單位
KEYS = {3: "號", 4: "人"}
_MODES = (("auto", "自動（依電腦時間）"), ("1", "固定看上午"), ("2", "固定看下午"), ("3", "固定看晚上"))


@dataclass(frozen=True)
class RoomView:
    """一列此刻的內容。"""
    kind: str = "waiting"        # live / closed / off / not_open / stale / error / waiting
    state: str = ""              # 看診中、已關診、連線逾時…
    light: str = ""              # 目前診號；空字串時那一格改寫 `state`
    waiting: str = ""            # 幾個人在等；空字串不顯示
    doctor: str = ""
    slot: str = ""
    values: tuple[str, ...] = (NONE,) * len(VALUES)
    foot: str = ""               # 資料時間那一格
    old: bool = False            # 上次存的數字，不是剛查到的


def _text(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    return NONE if text in ("", "-", "--") else text


def room_view(result: dict, tracker: dict, now: datetime, *, est: str = "", hist: str = "",
              prev: str = "", retrying: bool = False) -> RoomView:
    """查詢結果 → 一列的內容。`retrying`：這一輪連不上，正拿上次的資料頂著。"""
    status = str(result.get("status", ""))
    light = _text(result.get("light"))
    if light in ("0", "休"):                 # 「0」是網頁解析不到號碼，不是 0 號
        light = NONE
    closed_at = tracker.get("actual_closing_dt")
    saved = str(result.get("saved_at", ""))[11:16]
    foot, old = "", False
    saved_foot = (f"{saved} 的資料" if saved else "上次的資料") + ("\n連不上，自動重試中" if retrying else "，更新中")
    if closed_at:
        kind, state, foot = "closed", "已關診", f"{closed_at:%H:%M} 關診"
    elif result.get("is_closed"):
        kind, state = "closed", "已關診"
        foot = state if light != NONE else ""      # 有號碼時燈號那一格寫號碼，要在這裡說明
    elif "休診" in status:
        kind, state = "off", "休診"
    elif "尚未開診" in status:
        kind, state = "not_open", "尚未開診"
        old = bool(result.get("from_cache"))
        foot = saved_foot if old else ""
    elif "本日停診" in status or (result.get("is_stopped") and result.get("true_schedule_dayoff")):
        kind, state = "off", "本日停診"
    elif result.get("from_cache") or "快取" in status:
        kind, state = "stale", "不是即時資料"
        old, foot = True, saved_foot
    else:
        kind, state = "live", "看診中"
        foot = f"{now:%H:%M} 更新"

    number = light if kind in ("live", "stale", "closed") else ""
    if kind == "closed" and light == NONE:
        number = ""
    values = (NONE,) * len(VALUES)
    waiting = ""
    if kind != "off" and str(result.get("light", "")) != "休":
        people = _text(result.get("waiting"))
        if kind in ("live", "stale") or people not in (NONE, "0"):
            waiting = people
        values = (_text(result.get("total")), _text(result.get("completed", 0)),
                  _text(tracker.get("phototherapy_count", 0)),
                  _text(est).replace("~", "約 ").replace("分", " 分").replace("時", " 小時"),
                  _text(hist), _text(prev))
    return RoomView(kind, state, number, waiting, str(result.get("doc_name") or tracker.get("doc_name") or ""),
                    slot_name(result.get("reg64_time_code")), values, foot, old)


def error_view(result: dict) -> RoomView:
    """連不上，也沒有今天的舊資料可以頂著。"""
    return RoomView("error", str(result.get("status") or "連線異常"),
                    slot=slot_name(result.get("reg64_time_code")), foot="自動重試中")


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
        total, x = sum(weight for _title, weight, _side in COLUMNS), 0.0
        self._edges = [0.0]
        for _title, weight, _side in COLUMNS:
            x += width * weight / total
            self._edges.append(x)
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
        self._cell(1, y, view.doctor, 16, theme.FADED if view.kind == "off" else theme.INK, bold=True, side="w",
                   tags=tag)
        if view.light:
            self._number(3, y, view.light, ink, fresh, tag)
        else:
            self._cell(3, y, view.state, 15, alarm or theme.FADED, side="c", tags=tag)
        if view.waiting and view.waiting != NONE:
            self._number(4, y, view.waiting, ink, fresh, tag)
        else:
            self._cell(4, y, NONE, 15, theme.FADED, side="c", tags=tag)
        for i, value in enumerate(view.values):
            self._cell(5 + i, y, value, 14, theme.MUTED if fresh and value != NONE else theme.FADED, tags=tag)
        self._cell(11, y, view.foot, 13, alarm or theme.MUTED, side="w", tags=tag)
