# -*- coding: utf-8 -*-
"""「門診動態」的診間卡：深色看板寫目前看診號，下面列出掛號、看完、還要多久。

`card_view()` 決定要說什麼（純函式，看得到、測得到），`ClinicCard` 只負責畫。
原則：**看板只在資料是這一輪查到的時候才亮**。上次留下的資料、連不上、停診都不亮，
並且寫明原因；醫師會看這個號碼決定要不要現在過去診間。
"""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from cmuh_common import ui_theme as theme
from cmuh_common.reg64_utils import _reg64_tc_to_session_cn as slot_name

ROWS = ("掛號", "看完", "照光（跳號）", "預估還要", "近月此時平均號", "上一節關診")
NONE = "—"
_MODES = (("auto", "自動（依電腦時間）"), ("1", "固定看上午"), ("2", "固定看下午"), ("3", "固定看晚上"))


@dataclass(frozen=True)
class CardView:
    """一張卡此刻的內容。"""
    kind: str = "waiting"        # live / closed / off / not_open / stale / error / waiting
    state: str = ""              # 看板右上角的狀態
    light: str = ""              # 看診號；空字串時改用大字寫 `state`
    waiting: str = ""            # 幾個人在等；空字串不顯示
    doctor: str = ""
    slot: str = ""
    values: tuple[str, ...] = (NONE,) * len(ROWS)
    foot: str = ""


def _text(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    return NONE if text in ("", "-", "--") else text


def card_view(result: dict, tracker: dict, now: datetime, *, est: str = "", hist: str = "",
              prev: str = "", retrying: bool = False) -> CardView:
    """查詢結果 → 卡片內容。`retrying`：這一輪連不上，正拿上次的資料頂著。"""
    status = str(result.get("status", ""))
    light = _text(result.get("light"))
    if light in ("0", "休"):                 # 「0」是網頁解析不到號碼，不是 0 號
        light = NONE
    closed_at = tracker.get("actual_closing_dt")
    saved = str(result.get("saved_at", ""))[11:16]
    foot = ""
    if closed_at:
        kind, state = "closed", f"{closed_at:%H:%M} 關診"
    elif result.get("is_closed"):
        kind, state = "closed", "已關診"
    elif "休診" in status:
        kind, state = "off", "休診"
    elif "尚未開診" in status:
        kind, state = "not_open", "尚未開診"
    elif "本日停診" in status or (result.get("is_stopped") and result.get("true_schedule_dayoff")):
        kind, state = "off", "本日停診"
    elif result.get("from_cache") or "快取" in status:
        kind, state = "stale", "不是即時資料"
        foot = (f"{saved} 的資料" if saved else "上次的資料") + ("，連線恢復後自動更新" if retrying else "，更新中")
    else:
        kind, state = "live", "看診中"
        foot = f"{now:%H:%M} 更新"

    number = light if kind in ("live", "stale", "closed") else ""
    if kind == "closed" and light == NONE:
        number = ""
    values = (NONE,) * len(ROWS)
    waiting = ""
    if kind != "off" and str(result.get("light", "")) != "休":
        people = _text(result.get("waiting"))
        if kind in ("live", "stale") or people not in (NONE, "0"):
            waiting = people
        values = (_text(result.get("total")), _text(result.get("completed", 0)),
                  _text(tracker.get("phototherapy_count", 0)),
                  _text(est).replace("~", "約 ").replace("分", " 分").replace("時", " 小時"),
                  _text(hist), _text(prev))
    return CardView(kind, state, number, waiting, str(result.get("doc_name") or tracker.get("doc_name") or ""),
                    slot_name(result.get("reg64_time_code")), values, foot)


def error_view(result: dict) -> CardView:
    """連不上，也沒有今天的舊資料可以頂著。"""
    return CardView("error", str(result.get("status") or "連線異常"),
                    slot=slot_name(result.get("reg64_time_code")), foot="會自動重試")


class ClinicCard(tk.Frame):
    """一間診間。診間號碼可以直接改；時段選單裡另有「清除統計」。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, room: tk.StringVar, mode: tk.StringVar, *,
                 compact: bool, on_change: Callable[[], None], on_reset: Callable[[], None]) -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=1,
                         highlightbackground=theme.LINE)
        self._fonts, self._room, self._mode, self._on_change = fonts, room, mode, on_change
        self._compact = compact
        self._view = CardView()
        self._size = 12 if compact else 13
        pad = fonts.px(10 if compact else 14)

        head = tk.Frame(self, background=theme.SURFACE)
        head.pack(fill="x", padx=pad, pady=(fonts.px(7), fonts.px(6)))
        self._slot_button = tk.Menubutton(
            head, font=fonts.get(self._size, True), background=theme.SURFACE, activebackground=theme.WINDOW,
            relief="flat", borderwidth=0, padx=fonts.px(4), pady=fonts.px(3), cursor="hand2", takefocus=True,
            highlightthickness=1, highlightbackground=theme.SURFACE, highlightcolor=theme.BRAND)
        self._slot_button.pack(side="right")
        menu = tk.Menu(self._slot_button, tearoff=False, font=fonts.get(14))
        for key, label in _MODES:
            menu.add_radiobutton(label=label, value=key, variable=mode, command=self._mode_chosen)
        menu.add_separator()
        menu.add_command(label="清除這位醫師的統計…", command=on_reset)
        self._slot_button.configure(menu=menu)

        box = tk.Frame(head, background=theme.SURFACE)
        box.pack(side="left")
        self._entry = tk.Entry(box, textvariable=room, width=4, justify="left", relief="flat", borderwidth=0,
                               font=fonts.get(19 if compact else 24, True, True), foreground=theme.INK,
                               background=theme.SURFACE, insertbackground=theme.INK, highlightthickness=0)
        self._entry.pack()
        self._underline = tk.Frame(box, background=theme.LINE, height=fonts.px(1))
        self._underline.pack(fill="x")
        self._before = room.get()
        self._entry.bind("<FocusIn>", self._editing)
        self._entry.bind("<Return>", self._entered)
        self._entry.bind("<FocusOut>", self._left)
        self._entry.bind("<Escape>", self._cancelled)
        self._name = tk.Label(head, font=fonts.get(14 if compact else 17, True), anchor="w", padx=0,
                              background=theme.SURFACE, foreground=theme.INK)
        self._name.pack(side="left", fill="x", expand=True, padx=(fonts.px(4), 0))

        self._board_h = fonts.px(124 if compact else 156)
        self._row_h = fonts.px(29 if compact else 35)
        self._pad = pad
        self._canvas = tk.Canvas(self, background=theme.SURFACE, highlightthickness=0, borderwidth=0, width=10,
                                 height=self._board_h + self._row_h * len(ROWS) + fonts.px(38))
        self._canvas.pack(fill="x")
        self._canvas.bind("<Configure>", lambda _e: self._draw())
        self._refresh_head()

    # ── 輸入 ─────────────────────────────────────────────────────────
    def _mode_chosen(self) -> None:
        self._refresh_head()
        self._on_change()

    def mode_changed(self) -> None:
        """程式自己改了時段（跨午、跨晚時回到自動）。"""
        self._refresh_head()

    def _editing(self, _event: Any) -> None:
        self._before = self._room.get()
        self._underline.configure(background=theme.BRAND)

    def _entered(self, _event: Any) -> None:
        self._before = self._room.get()
        self._on_change()

    def _left(self, _event: Any) -> None:
        self._underline.configure(background=theme.LINE)
        if self._room.get() != self._before:
            self._entered(_event)

    def _cancelled(self, _event: Any) -> None:
        self._room.set(self._before)
        self._canvas.focus_set()

    # ── 畫 ───────────────────────────────────────────────────────────
    def show(self, view: CardView) -> None:
        if view != self._view:
            self._view = view
            self._refresh_head()
            self._draw()

    def _refresh_head(self) -> None:
        slot = self._view.slot
        fixed = self._mode.get() != "auto"
        if fixed:
            slot = slot_name(self._mode.get())
        self._slot_button.configure(text=("固定" if fixed else "") + (slot or "時段") + " ▾",
                                    foreground=theme.SESSION_INK.get(slot, theme.MUTED))
        self._name.configure(text=self._view.doctor,
                             foreground=theme.FADED if self._view.kind == "off" else theme.INK)

    def _write(self, x: float, y: float, text: str, size: float, ink: str, *, bold: bool = False,
               number: bool = False, anchor: Any = "w") -> None:
        self._canvas.create_text(x, y, text=text, anchor=anchor, fill=ink,
                                 font=self._fonts.get(size, bold, number))

    def _draw(self) -> None:
        cv, f, v, width = self._canvas, self._fonts, self._view, self._canvas.winfo_width()
        if width < 50:
            return
        cv.delete("all")
        lit, left, right, height = v.kind == "live", self._pad, width - self._pad, self._board_h
        cv.create_rectangle(0, 0, width, height, outline="", fill=theme.BOARD if lit else theme.BOARD_OFF)
        quiet = theme.ON_BOARD_MUTED if lit else theme.FADED
        strong = {"live": theme.LAMP, "error": theme.STOPPED.ink, "stale": theme.NEAR.ink}.get(v.kind, theme.FADED)
        self._write(left, f.px(18), "目前看診號", self._size - 1, quiet)
        if v.light:
            self._write(right, f.px(18), v.state, self._size - 1, strong, bold=True, anchor="e")
            big = min(84, width / f.factor * 0.3)
            self._write(left, height / 2 + f.px(14), v.light, big, theme.LAMP if lit else theme.FADED,
                        bold=True, number=True)
        else:
            self._write(left, height / 2 + f.px(8), v.state or "等待更新", 19 if self._compact else 25, strong,
                        bold=True)
        if v.waiting:
            self._write(right, height / 2 + f.px(16), v.waiting, 30 if self._compact else 40,
                        theme.ON_BRAND if lit else theme.FADED, bold=True, number=True, anchor="e")
            self._write(right, height - f.px(16), "人在等", self._size - 1, quiet, anchor="e")

        top = height + f.px(6)
        for i, (label, value) in enumerate(zip(ROWS, v.values, strict=True)):
            y = top + i * self._row_h
            if i:
                cv.create_line(left, y, right, y, fill=theme.HAIRLINE)
            self._write(left, y + self._row_h / 2, label, self._size, theme.MUTED)
            self._write(right, y + self._row_h / 2, value, self._size + 3,
                        theme.INK if value != NONE and v.kind != "stale" else theme.FADED,
                        bold=value != NONE, number=value.isdigit() or ":" in value, anchor="e")
        y = top + len(ROWS) * self._row_h
        cv.create_line(left, y, right, y, fill=theme.HAIRLINE)
        self._write(left, y + f.px(15), v.foot, self._size - 1,
                    theme.NEAR.ink if v.kind in ("stale", "error") else theme.FADED)
