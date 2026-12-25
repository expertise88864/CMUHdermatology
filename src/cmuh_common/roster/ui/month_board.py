# -*- coding: utf-8 -*-
"""排班用的月曆，值班與日排班兩頁共用。

整個月畫在同一張畫布上。以前每一格由十幾個小元件組成，點一下就要拆掉重建三百多個，
等半秒以上；畫在畫布上只要幾十毫秒。這裡只負責畫和回報點到哪裡，要顯示什麼由各頁決定。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import date
from tkinter import ttk
from typing import Any, NamedTuple

from cmuh_common import ui_theme as theme
from cmuh_common.roster.ui.common import (
    CARD_BORDER, CARD_HDR_HOLIDAY, CARD_HDR_NORMAL, CARD_HDR_WEEKEND, CARD_HOVER_BORDER, CARD_SEP,
    CARD_TODAY_BORDER, WEEKDAY_HEADERS, bind_canvas_mousewheel, card_body_bg,
)


class Tag(NamedTuple):
    """有底色的小標籤。"""
    text: str
    fill: str
    ink: str


class Line(NamedTuple):
    """格子裡的一列：標籤和人名。"""
    tag: Tag
    text: str
    ink: str = theme.INK
    fill: str = ""              # 人名的底色；有底色時畫滿到格子右邊
    lead: str = ""              # 標籤前面的字（早、午）
    lead_ink: str = theme.MUTED
    rule: bool = False          # 上面先畫一條細線
    hit: str = ""               # 點到這一列時回報的名稱


class Day(NamedTuple):
    """一天的格子。"""
    day: date
    title: str
    title_fill: str
    title_ink: str
    body: str
    border: str
    border_width: int
    note: str = ""              # 標題右邊的小字
    tag: Tag | None = None      # 標題後面的標籤
    lines: tuple[Line, ...] = ()


def day_card(day: date, holiday: bool, today: bool, **more: Any) -> Day:
    """依平日、週末、平日的國定假日與今天決定格子的顏色和標題。"""
    weekend = day.weekday() >= 5
    holiday = holiday and not weekend
    fill, ink = CARD_HDR_HOLIDAY if holiday else CARD_HDR_WEEKEND if weekend else CARD_HDR_NORMAL
    title = f"{day.day}（{WEEKDAY_HEADERS[day.weekday()]}）" + ("假" if holiday else "") + ("  ⬅今天" if today else "")
    return Day(day, title, fill, ink, card_body_bg(weekend, holiday), CARD_TODAY_BORDER if today else CARD_BORDER,
               2 if today else 1, **more)


class MonthBoard(ttk.Frame):
    """`show` 給每週七格的內容（不是這個月的放 None）。點到格子時呼叫 `on_press(event, day, hit)`。"""

    NARROWEST = 90              # 一格最窄多少（96 dpi 的像素）；視窗更窄時左右捲動
    ROOMY = 116                 # 一格比這個窄時，字和間距都縮小一級，七天才放得進畫面

    def __init__(self, master: tk.Misc, on_press: Callable[[Any, date, str], None]) -> None:
        super().__init__(master)
        self._on_press = on_press
        self.canvas = tk.Canvas(self, highlightthickness=0, background=theme.SURFACE, width=10, height=10)
        across = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        down = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=across.set, yscrollcommand=down.set)
        across.pack(side="bottom", fill="x")
        down.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        bind_canvas_mousewheel(self.canvas, self)
        self.weeks: list[list[Day | None]] = []
        self.active = False
        self._drawn: Any = None
        self._places: list[tuple[float, float, float, float, Day, list[tuple[float, float, str]]]] = []
        self._over: date | None = None
        self._timer = ""
        self._fonts = theme.Fonts(self)
        self._widths: dict[tuple[str, str], int] = {}
        self._tight = False
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Leave>", self._left)
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<Button-3>", self._press)

    # ── 內容 ─────────────────────────────────────────────────────────
    def show(self, weeks: list[list[Day | None]], active: bool = True) -> None:
        """`active=False`：只能看，點了沒有反應（例如已定案的月份）。"""
        self.weeks, self.active = weeks, active
        self._draw()

    def message(self, text: str) -> None:
        """不能顯示月曆時，改顯示一段說明。"""
        self.weeks, self.active, self._drawn = [], False, None
        self._places = []
        self.canvas.delete("all")
        self.canvas.create_text(self._fonts.px(12), self._fonts.px(12), text=text, anchor="nw", width=self._fonts.px(480),
                                font=self._fonts.get(13), fill=theme.INK)

    def texts(self) -> list[str]:
        """畫面上的文字，由左上往右下。"""
        return [self.canvas.itemcget(item, "text") for item in self.canvas.find_all() if self.canvas.type(item) == "text"]

    # ── 繪製 ─────────────────────────────────────────────────────────
    def _measure(self, kind: str, text: str) -> int:
        key = (kind, text)
        if key not in self._widths:
            self._widths[key] = self._face(kind).measure(text)
        return self._widths[key]

    def _face(self, kind: str) -> Any:
        size = {"title": 12.5, "name": 13, "tag": 11, "note": 11, "week": 12}[kind]
        return self._fonts.get(size - 1 if self._tight else size, bold=kind in ("title", "name", "tag"))

    def _pad(self, size: float) -> int:
        """格子裡的左右間距。"""
        return self._fonts.px(size / 2 if self._tight else size)

    def _wrap(self, text: str, width: float) -> list[str]:
        """放不下就換行；人名不可以被切掉。"""
        if self._measure("name", text) <= width:
            return [text]
        rows, row = [], ""
        for letter in text:
            if row and self._measure("name", row + letter) > width:
                rows.append(row)
                row = ""
            row += letter
        return [*rows, row]

    def _draw(self) -> None:
        if not self.weeks:
            return
        scale = max(1.0, float(self.winfo_fpixels("1i")) / 96.0)
        wanted = (self.weeks, self.canvas.winfo_width(), self.canvas.winfo_height(), scale)
        if wanted == self._drawn:
            return
        self._drawn = None               # 畫到一半出錯時，下一次要重畫
        if scale != self._fonts.factor:
            self._fonts, self._widths = theme.Fonts(self), {}
        px, canvas = self._fonts.px, self.canvas
        canvas.delete("all")
        self._places, self._over = [], None
        gap, top = px(3), px(24)
        width = max(self.canvas.winfo_width(), 7 * px(self.NARROWEST) + 8 * gap)
        across = (width - gap) / 7
        if self._tight != (tight := across < px(self.ROOMY)):
            self._tight, self._widths = tight, {}
        tag_height = self._face("tag").metrics("linespace") + px(4)
        name_height = self._face("name").metrics("linespace")
        head = self._face("title").metrics("linespace") + px(5)
        lead = px(16 if tight else 20) if any(line.lead for week in self.weeks for day in week if day for line in day.lines) else 0

        def laid(day: Day) -> list[tuple[Line, list[str], float]]:
            """每一列、換行後的文字與高度。"""
            out = []
            for line in day.lines:
                room = across - gap - self._pad(10) - lead - self._measure("tag", line.tag.text) - self._pad(8) - self._pad(10)
                rows = self._wrap(line.text, room)
                out.append((line, rows, max(tag_height, len(rows) * name_height + px(2))))
            return out

        plan = [[(day, laid(day)) if day else None for day in week] for week in self.weeks]
        needs = [max((head + px(8) + sum(h + px(3) + (px(6) if line.rule else 0) for line, _r, h in cell[1])
                      for cell in week if cell), default=0.0) + gap for week in plan]
        spare = max(0.0, (canvas.winfo_height() - top - gap - sum(needs)) / len(needs))
        for column, name in enumerate(WEEKDAY_HEADERS):
            canvas.create_text(gap + across * column + (across - gap) / 2, top / 2, text=name, font=self._face("week"),
                               fill=theme.STOPPED.ink if column >= 5 else theme.MUTED)
        y = float(top)
        for need, week in zip(needs, plan, strict=True):
            for column, cell in enumerate(week):
                if cell:
                    x = gap + across * column
                    self._cell(cell[0], cell[1], x, y, x + across - gap, y + need + spare - gap, head, lead, tag_height)
            y += need + spare
        canvas.configure(scrollregion=(0, 0, width, max(y, canvas.winfo_height())))
        self._drawn = wanted

    def _cell(self, day: Day, lines: list[tuple[Line, list[str], float]], x0: float, y0: float, x1: float, y1: float,
              head: float, lead: float, tag_height: float) -> None:
        px, canvas = self._fonts.px, self.canvas
        canvas.create_rectangle(x0, y0, x1, y1, fill=day.body, outline="")
        canvas.create_rectangle(x0, y0, x1, y0 + head, fill=day.title_fill, outline="")
        middle = y0 + head / 2
        canvas.create_text(x0 + self._pad(6), middle, text=day.title, anchor="w", font=self._face("title"), fill=day.title_ink)
        if day.tag:
            left = x0 + self._pad(10) + self._measure("title", day.title)
            self._tag(day.tag, left, middle, head - px(3))
        if day.note:
            canvas.create_text(x1 - self._pad(6), middle, text=day.note, anchor="e", font=self._face("note"), fill=day.title_ink)
        y, rows = y0 + head + px(4), []
        for line, words, height in lines:
            if line.rule:
                canvas.create_line(x0 + px(5), y + px(2), x1 - px(5), y + px(2), fill=CARD_SEP)
                y += px(6)
            first = y + tag_height / 2
            left = x0 + self._pad(5)
            if line.lead:
                canvas.create_text(left + px(1), first, text=line.lead, anchor="w", font=self._face("tag"), fill=line.lead_ink)
            left += lead
            left = self._tag(line.tag, left, first, tag_height) + self._pad(3)
            if line.fill:
                theme.rounded(canvas, left, y, x1 - self._pad(4), y + height, px(4), line.fill)
            canvas.create_text(left + self._pad(5), y + height / 2 if len(words) > 1 else first, text="\n".join(words), anchor="w",
                               font=self._face("name"), fill=line.ink)
            rows.append((y, y + height + px(3), line.hit))
            y += height + px(3)
        canvas.create_rectangle(x0, y0, x1, y1, outline=day.border, width=day.border_width, tags=f"edge{day.day.day}")
        self._places.append((x0, y0, x1, y1, day, rows))

    def _tag(self, tag: Tag, left: float, middle: float, height: float) -> float:
        """畫一個標籤，回傳它的右邊。"""
        px = self._fonts.px
        right = left + self._measure("tag", tag.text) + self._pad(8)
        theme.rounded(self.canvas, left, middle - height / 2, right, middle + height / 2, px(4), tag.fill)
        self.canvas.create_text(left + self._pad(4), middle, text=tag.text, anchor="w", font=self._face("tag"), fill=tag.ink)
        return right

    # ── 滑鼠 ─────────────────────────────────────────────────────────
    def at(self, x: float, y: float) -> tuple[Day, str] | None:
        """畫布上的位置是哪一天、哪一列。"""
        for x0, y0, x1, y1, day, rows in self._places:
            if x0 <= x < x1 and y0 <= y < y1:
                return day, next((hit for top, bottom, hit in rows if top <= y < bottom), "")
        return None

    def _under(self, event: Any) -> tuple[Day, str] | None:
        return self.at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)) if self.active else None

    def _press(self, event: Any) -> None:
        if found := self._under(event):
            self._on_press(event, found[0].day, found[1])

    def _hover(self, event: Any) -> None:
        found = self._under(event)
        self._light(found[0].day if found else None)
        # 有些頁只有其中幾列可以點；其他頁整格都可以。
        can = found and (found[1] or not any(line.hit for line in found[0].lines))
        theme.hand(self.canvas, bool(can))

    def _left(self, _event: Any) -> None:
        self._light(None)
        theme.hand(self.canvas, False)

    def point(self, days: tuple[date, ...]) -> None:
        """把這幾天框起來一下子，看不到時先捲過去；點警告時用。"""
        places = [place for place in self._places if place[4].day in days]
        if not places:
            return
        self._unpoint()
        px, canvas = self._fonts.px, self.canvas
        whole = float(str(canvas.cget("scrollregion")).split()[3])
        top, bottom, seen = places[0][1], places[0][3], canvas.canvasy(0)
        if top < seen or bottom > seen + canvas.winfo_height():
            canvas.yview_moveto(max(0.0, top - px(24)) / whole)
        for x0, y0, x1, y1, *_rest in places:
            canvas.create_rectangle(x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline=theme.LINK, width=px(3), tags="pointed")
        self._timer = self.after(1600, self._unpoint)

    def _unpoint(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""
        self.canvas.delete("pointed")

    def destroy(self) -> None:
        if self._timer:                      # 視窗關掉後就不再收框線
            self.after_cancel(self._timer)
            self._timer = ""
        super().destroy()

    def _light(self, day: date | None) -> None:
        """滑鼠指到的那一格換框線顏色，表示可以點。"""
        if day == self._over:
            return
        for *_place, cell, _rows in self._places:
            if cell.day in (day, self._over):
                self.canvas.itemconfigure(f"edge{cell.day.day}",
                                          outline=CARD_HOVER_BORDER if cell.day == day else cell.border)
        self._over = day
