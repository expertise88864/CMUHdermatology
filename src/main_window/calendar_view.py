# -*- coding: utf-8 -*-
"""門診月曆的畫面：把算好的 `Day` 畫在一張 Canvas 上。

只管怎麼畫，不查資料、不判斷止掛（那些在 `calendar_grid.py`）。
用一張 Canvas，而不是每格一個元件：兩週有 144 列，舊做法要建約 500 個元件，
切換分頁時 Windows 得逐一重畫，這是切分頁會頓的主因。

放不下的列不會悄悄消失：最後一列改成「還有 N 位」，點下去看全部。
"""
from __future__ import annotations

import re
import tkinter as tk
from dataclasses import dataclass
from typing import Any

from cmuh_common import ui_theme as theme

SESSIONS = ("上午", "下午", "晚上")
_COUNT = re.compile(r"^(\d+)人(.*)$")
_TONES = {"full": theme.STOPPED, "alert": theme.NEAR,
          "dayoff": theme.OFF, "no_clinic": theme.OFF, "session_past": theme.OFF}
#: 窄螢幕放不下全名時的分院簡稱
_SHORT_PLACE = {"東區分院": "東區", "惠和醫院": "惠和", "惠盛醫院": "惠盛", "老人醫院": "老人"}


@dataclass(frozen=True)
class Row:
    """一位醫師的一節門診。"""
    name: str
    place: str        # 診間或分院
    status: str       # 例：「58人」「58人(止掛)」「休診」
    tag: str          # normal / full / alert / dayoff / no_clinic / past_time / session_past

    @property
    def tone(self) -> theme.Tone:
        return _TONES.get(self.tag, theme.NORMAL)

    def parts(self) -> tuple[str, str]:
        """(人數, 說明)。「止掛」是院方已停止掛號；「達門檻」是人數到了、還沒停。"""
        found = _COUNT.match(self.status)
        number = found.group(1) if found else ""
        rest = (found.group(2) if found else self.status).replace("(止掛)", " 止掛").strip()
        if self.tag == "session_past" and not number:
            rest = "已結束"
        elif not rest:
            rest = {"full": "達門檻", "alert": "將滿"}.get(self.tag, "")
        return number, rest


@dataclass(frozen=True)
class Day:
    date_text: str
    weekday: str
    today: bool = False
    past: bool = False                      # 過去的日期只留標題
    sessions: tuple[tuple[Row, ...], ...] = ((), (), ())


class CalendarView(tk.Canvas):
    """`show()` 給資料；尺寸改變時自己重畫。"""

    def __init__(self, parent: tk.Misc, scale: float = 1.0) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0)
        self._fonts = theme.Fonts(self, scale)
        self._weeks: list[tuple[str, tuple[Day, ...]]] = []
        self._drawn: dict[tuple[int, int], Day] = {}
        self._layout: tuple[Any, ...] = ()
        self._resize_job: str | None = None
        self.bind("<Configure>", self._on_resize)

    def show(self, weeks: list[tuple[str, tuple[Day, ...]]]) -> None:
        """每週一組（左上角的標題，週一到週六）。內容沒變的日期不重畫。"""
        same_frame = [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in weeks] == \
                     [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in self._weeks]
        self._weeks = weeks
        self._draw(everything=not same_frame)

    # ── 版面 ─────────────────────────────────────────────────────────
    def _on_resize(self, _event: Any) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        # 拖拉視窗時一秒會來幾十次；等停下來再畫一次
        self._resize_job = self.after(15 if not self._drawn else 60, self._after_resize)

    def _after_resize(self) -> None:
        self._resize_job = None
        self._draw(everything=True)

    def _measure(self) -> tuple[Any, ...]:
        """由目前大小決定欄寬、列高和字級。字級先照設定，放不下四列才縮小。"""
        f, w, h = self._fonts, self.winfo_width(), self.winfo_height()
        gap = f.px(8)
        week_h = (h - gap * (len(self._weeks) - 1)) / max(1, len(self._weeks))
        roomy = week_h > f.px(330)
        head = f.px(38 if roomy else 26)
        band = (week_h - head) / len(SESSIONS)
        for size in (14, 13, 12, 11):
            line = f.get(size).metrics("linespace")
            if (line + 1) * 4 <= band - f.px(4):
                break
        gutter = f.get(size, True).measure("上午") + f.px(24 if roomy else 16)
        return w, h, gap, week_h, head, band, size, line, gutter, (w - gutter - 1) / 6, roomy

    def _draw(self, everything: bool) -> None:
        if not self._weeks or self.winfo_width() < 50 or self.winfo_height() < 50:
            return                              # 分頁還沒顯示；有了大小會再叫一次
        layout = (*self._measure(), len(self._weeks))
        if everything or layout != self._layout:
            self.delete("all")
            self._drawn.clear()
            self._layout = layout
            for w, (title, _days) in enumerate(self._weeks):
                self._draw_frame(w, title)
        for w, (_title, days) in enumerate(self._weeks):
            for d, day in enumerate(days):
                if self._drawn.get((w, d)) != day:
                    self.delete(f"day{w}_{d}")
                    self._draw_day(w, d, day)
                    self._drawn[(w, d)] = day

    # ── 畫 ───────────────────────────────────────────────────────────
    def _text(self, x: float, y: float, text: str, size: float, ink: str, *, bold: bool = False,
              number: bool = False, anchor: Any = "w", tags: Any = ()) -> int:
        return self.create_text(x, y, text=text, anchor=anchor, fill=ink, tags=tags,
                                font=self._fonts.get(size, bold, number))

    def _draw_frame(self, week: int, title: str) -> None:
        _w, _h, gap, week_h, head, band, size, line, gutter, col, _roomy = self._layout[:11]
        top, right = week * (week_h + gap), gutter + col * 6
        self.create_rectangle(0, top, right, top + week_h - 1, fill=theme.SURFACE, outline=theme.LINE)
        self._text(gutter / 2, top + head / 2, title, size - 1, theme.MUTED, anchor="center")
        for s, name in enumerate(SESSIONS):
            y = top + head + s * band
            self.create_line(0, y, right, y, fill=theme.HAIRLINE if s else theme.LINE)
            self._text(gutter / 2, y + self._fonts.px(3) + line / 2, name, size,
                       theme.SESSION_INK[name], bold=True, anchor="center")

    def _draw_day(self, week: int, column: int, day: Day) -> None:
        _w, _h, gap, week_h, head, band, size, line, gutter, col, roomy = self._layout[:11]
        f, tag = self._fonts, f"day{week}_{column}"
        x, top = gutter + column * col, week * (week_h + gap)
        pad = f.px(10 if roomy else 7)
        if day.past:
            self.create_rectangle(x, top + 1, x + col, top + week_h - 1, fill=theme.SURFACE_PAST,
                                  outline="", tags=tag)
        if day.today:
            self.create_rectangle(x, top, x + col, top + head, fill=theme.BRAND, outline="", tags=tag)
        self.create_line(x, top, x, top + week_h, fill=theme.BRAND if day.today else theme.LINE, tags=tag)
        ink = theme.ON_BRAND if day.today else theme.FADED if day.past else theme.INK
        big = 21 if roomy else 16
        self._text(x + pad, top + head / 2 + 1, day.date_text, big, ink, bold=True, number=True, tags=tag)
        self._text(x + pad + f.get(big, True, True).measure(day.date_text) + f.px(7), top + head / 2 + 1,
                   day.weekday + ("　今天" if day.today else ""), size,
                   theme.ON_BRAND if day.today else theme.FADED if day.past else theme.MUTED,
                   bold=day.today, tags=tag)
        if day.past:
            return
        for s, rows in enumerate(day.sessions):
            self._draw_session(x, top + head + s * band, col, band, pad, rows, tag, f"{tag}_{s}")

    def _draw_session(self, x: float, y: float, col: float, band: float, pad: int,
                      rows: tuple[Row, ...], tag: str, more_tag: str) -> None:
        size, line = self._layout[6], self._layout[7]
        f = self._fonts
        room = band - f.px(4)
        row_h = min(line + f.px(8), max(line + 1, room / max(4, len(rows))))
        fits = max(1, int(room / row_h + 0.01))
        shown = rows if len(rows) <= fits else rows[:fits - 1]
        for i, row in enumerate(shown):
            self._draw_row(x, y + f.px(3) + i * row_h, col, row_h, pad, row, size, tag)
        if len(shown) < len(rows):
            hidden = rows[len(shown):]
            ink = theme.STOPPED.ink if any(row.tone is theme.STOPPED for row in hidden) else theme.BRAND
            self._text(x + pad, y + f.px(3) + (len(shown) + 0.5) * row_h, f"還有 {len(hidden)} 位",
                       size - 1, ink, bold=True, tags=(tag, more_tag))
            self.tag_bind(more_tag, "<Button-1>", lambda e, all_rows=rows: self._show_all(e, all_rows))
            self.tag_bind(more_tag, "<Enter>", lambda _e: self.configure(cursor="hand2"))
            self.tag_bind(more_tag, "<Leave>", lambda _e: self.configure(cursor=""))

    def _draw_row(self, x: float, y: float, col: float, row_h: float, pad: int, row: Row,
                  size: float, tag: str) -> None:
        f, tone, middle = self._fonts, row.tone, y + row_h / 2
        if tone.fill:
            self.create_rectangle(x + 1, y + 1, x + col, y + row_h - 1, fill=tone.fill, outline="", tags=tag)
        strong = bool(tone.fill)
        number, note = row.parts()
        right = x + col - pad
        note_x = right - (f.get(size + 2, True, True).measure(number) + f.px(7) if number else 0)
        note_w = f.get(size - 1, strong).measure(note) if note else 0
        name_font = f.get(size, strong)
        place_x = x + pad + max(name_font.measure("王王王"), name_font.measure(row.name)) + f.px(6)
        place_font = f.get(size - 1, False, True)
        place = row.place
        if place_x + place_font.measure(place) > note_x - note_w - f.px(3):
            place = _SHORT_PLACE.get(place, place)
        self._text(x + pad, middle, row.name, size, tone.ink, bold=strong, tags=tag)
        self._text(place_x, middle, place, size - 1, tone.ink if strong or tone is theme.OFF else theme.MUTED,
                   number=True, tags=tag)
        if number:
            self._text(right, middle, number, size + 2, tone.ink, bold=True, number=True, anchor="e", tags=tag)
        if note:
            self._text(note_x, middle, note, size - 1, tone.ink, bold=strong, anchor="e", tags=tag)

    def _show_all(self, event: Any, rows: tuple[Row, ...]) -> None:
        menu = tk.Menu(self, tearoff=False, font=self._fonts.get(14))
        for row in rows:
            number, note = row.parts()
            menu.add_command(label="　".join(p for p in (row.name, row.place, f"{number}人" if number else "", note) if p))
        menu.tk_popup(event.x_root, event.y_root)
