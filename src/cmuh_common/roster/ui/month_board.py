# -*- coding: utf-8 -*-
"""排班用的月曆，值班與日排班兩頁共用（值班頁的畫法在 `duty_board.py`）。

整個月畫在同一張畫布上。以前每一格由十幾個小元件組成，點一下就要拆掉重建三百多個，
等半秒以上；畫在畫布上只要幾十毫秒。這裡只負責畫和回報點到哪裡，要顯示什麼由各頁決定。
"""
from __future__ import annotations

import math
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
    who: Any = None             # 這一列是誰；`light` 用它找出同一個人的每一班
    bold: bool = True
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
    alarm: str = ""             # 這一天有警告：標題後面的小圓點是什麼顏色
    holiday: bool = False       # 平日的國定假日
    today: bool = False


def day_card(day: date, holiday: bool, today: bool, **more: Any) -> Day:
    """依平日、週末、平日的國定假日與今天決定格子的顏色和標題。"""
    weekend = day.weekday() >= 5
    holiday = holiday and not weekend
    fill, ink = CARD_HDR_HOLIDAY if holiday else CARD_HDR_WEEKEND if weekend else CARD_HDR_NORMAL
    title = f"{day.day}（{WEEKDAY_HEADERS[day.weekday()]}）" + ("假" if holiday else "") + ("  ⬅今天" if today else "")
    return Day(day, title, fill, ink, card_body_bg(weekend, holiday), CARD_TODAY_BORDER if today else CARD_BORDER,
               2 if today else 1, holiday=holiday, today=today, **more)


#: 沒有排班的週六、週日，欄寬是平日的幾倍。
NARROW_WEEKEND = .42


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
        self._wanted: Any = None
        self._places: list[tuple[float, float, float, float, Day, list[tuple[float, float, str]]]] = []
        self._over: date | None = None
        self._rows_of: dict[Any, list[int]] = {}                # 每個人的每一班在畫布上的底色
        self._lit: Any = None                                   # 滑鼠指到的人
        self._held: frozenset[Any] = frozenset()                # 一直亮著的人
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

    def mark(self, alarms: dict[date, str]) -> None:
        """只換警告的記號，其他內容不變。"""
        self.weeks = [[day and day._replace(alarm=alarms.get(day.day, "")) for day in week] for week in self.weeks]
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
        size = {"title": 12.5, "name": 13, "plain": 13, "tag": 11, "note": 11, "week": 12}[kind]
        return self._fonts.get(size - 1 if self._tight else size, bold=kind in ("title", "name", "tag"))

    def _pad(self, size: float) -> int:
        """格子裡的左右間距。"""
        return self._fonts.px(size / 2 if self._tight else size)

    def _wrap(self, text: str, width: float, kind: str) -> list[str]:
        """放不下就換行；人名不可以被切掉。"""
        if self._measure(kind, text) <= width:
            return [text]
        code, space, name = text.partition(" ")
        if space and max(self._measure(kind, code), self._measure(kind, name)) <= width:
            return [code, name]                 # 代號一行、姓名一行，不把姓名拆開
        rows, row = [], ""
        for letter in text:
            if row and self._measure(kind, row + letter) > width:
                rows.append(row)
                row = ""
            row += letter
        return [*rows, row]

    def _begin(self) -> bool:
        """大小和內容都和上次一樣就不必畫；要畫時先清乾淨。"""
        scale = max(1.0, float(self.winfo_fpixels("1i")) / 96.0)
        self._wanted = (self.weeks, self.canvas.winfo_width(), self.canvas.winfo_height(), scale)
        if self._wanted == self._drawn:
            return False
        self._drawn = None               # 畫到一半出錯時，下一次要重畫
        if scale != self._fonts.factor:
            self._fonts, self._widths = theme.Fonts(self), {}
        self.canvas.delete("all")
        self._places, self._over, self._rows_of, self._lit = [], None, {}, None
        return True

    def _finish(self, width: float, bottom: float) -> None:
        self.canvas.configure(scrollregion=(0, 0, width, max(bottom, self.canvas.winfo_height())))
        self._drawn = self._wanted

    def _draw(self) -> None:
        if not self.weeks or not self._begin():
            return
        px, canvas = self._fonts.px, self.canvas
        gap, top = px(3), px(24)
        width = max(self.canvas.winfo_width(), 7 * px(self.NARROWEST) + 8 * gap)
        # 週六日整個月都沒有東西時窄一點，平日的人名才不容易換行
        thin = NARROW_WEEKEND if not any(day.lines for week in self.weeks for day in week[5:] if day) else 1.0
        across = (width - gap) / (5 + 2 * thin)
        edges = [gap + across * (n if n < 6 else 5 + (n - 5) * thin) for n in range(8)]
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
                if line.who is not None:
                    room -= px(8)                       # 人名前面多留的位置（`_cell`）
                rows = self._wrap(line.text, room, "name" if line.bold else "plain")
                out.append((line, rows, max(tag_height, len(rows) * name_height + px(2))))
            return out

        most = max((len(day.lines) for week in self.weeks for day in week if day), default=0)
        plan = [[(day, laid(day)) if day else None for day in week] for week in self.weeks]
        needs = [max((head + px(8) + sum(h + px(3) + (px(6) if line.rule else 0) for line, _r, h in cell[1])
                      for cell in week if cell), default=0.0) + gap for week in plan]
        spare = max(0.0, (canvas.winfo_height() - top - gap - sum(needs)) / len(needs))
        self._gap = px(3) + min(px(5), int(spare / (most + 2)))      # 格子有空時，每一列之間寬一點
        for column, name in enumerate(WEEKDAY_HEADERS):
            canvas.create_text((edges[column] + edges[column + 1] - gap) / 2, top / 2, text=name, font=self._face("week"),
                               fill=theme.STOPPED.ink if column >= 5 else theme.MUTED)
        y = float(top)
        for need, week in zip(needs, plan, strict=True):
            for column, cell in enumerate(week):
                if cell:
                    self._cell(cell[0], cell[1], edges[column], y, edges[column + 1] - gap, y + need + spare - gap, head, lead, tag_height)
            y += need + spare
        self._finish(width, y)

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
        if day.alarm:
            left = x0 + self._pad(11) + self._measure("title", day.title)
            left += self._measure("tag", day.tag.text) + self._pad(12) if day.tag else 0
            canvas.create_oval(left, middle - px(3.5), left + px(7), middle + px(3.5), outline="", fill=day.alarm)
        crowded = day.alarm and left + px(9) > x1 - self._pad(6) - self._measure("note", day.note)
        if day.note and not crowded:            # 格子太窄時，警告比點數重要
            canvas.create_text(x1 - self._pad(6), middle, text=day.note, anchor="e", font=self._face("note"), fill=day.title_ink)
        canvas.create_line(x0, y0 + head, x1, y0 + head, fill=theme.HAIRLINE)
        y, rows = y0 + head + self._gap + px(1), []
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
            if line.who is not None:
                self._rows_of.setdefault(line.who, []).append(
                    theme.rounded(canvas, left, y, x1 - self._pad(4), y + height, px(4), self._shade(line.who)))
                left += px(8)
            canvas.create_text(left + self._pad(5), y + height / 2 if len(words) > 1 else first, text="\n".join(words), anchor="w",
                               font=self._face("name" if line.bold else "plain"), fill=line.ink)
            rows.append((y, y + height + self._gap, line.hit))
            y += height + self._gap
        canvas.create_rectangle(x0, y0, x1, y1, outline=day.border, width=day.border_width, tags=f"edge{day.day.day}")
        self._places.append((x0, y0, x1, y1, day, rows))

    def _tag(self, tag: Tag, left: float, middle: float, height: float) -> float:
        """畫一個標籤，回傳它的右邊。"""
        px = self._fonts.px
        right = left + self._measure("tag", tag.text) + self._pad(8)
        theme.rounded(self.canvas, left, middle - height / 2, right, middle + height / 2, px(4), tag.fill)
        self.canvas.create_text(left + self._pad(4), middle, text=tag.text, anchor="w", font=self._face("tag"), fill=tag.ink)
        return right

    def where(self, day: date) -> tuple[int, int, int, int] | None:
        """這一天現在在畫面上的位置（左、上、右、下）。"""
        for x0, y0, x1, y1, cell, _rows in self._places:
            if cell.day == day:
                left, top = self.canvas.canvasx(0), self.canvas.canvasy(0)
                return int(x0 - left), int(y0 - top), int(x1 - left), int(y1 - top)
        return None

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
        self._unpoint()
        if found := self._under(event):
            self._on_press(event, found[0].day, found[1])

    def _hover(self, event: Any) -> None:
        found = self._under(event)
        self._light(found[0].day if found else None)
        # 有些頁只有其中幾列可以點；其他頁整格都可以。
        can = found and (found[1] or not any(line.hit for line in found[0].lines))
        theme.hand(self.canvas, bool(can))
        self.light(next((line.who for line in found[0].lines if line.hit == found[1]), None) if found and found[1] else None)

    def _left(self, _event: Any) -> None:
        self._light(None)
        self.light(None)
        theme.hand(self.canvas, False)

    # ── 找一個人的每一班 ─────────────────────────────────────────────
    def light(self, who: Any) -> None:
        """滑鼠指到一個人：他這個月的每一班都亮起來；`None` 是沒有指到人。"""
        if who != self._lit:
            before, self._lit = self._lit, who
            self._paint({before, who})

    def hold(self, people: frozenset[Any]) -> None:
        """這些人一直亮著（選起來準備排班的人）。"""
        if people != self._held:
            before, self._held = self._held, people
            self._paint(before | people)

    def _shade(self, who: Any) -> str:
        return theme.PICKED.fill if who is not None and (who == self._lit or who in self._held) else ""

    def _paint(self, people: Any) -> None:
        for who in people:
            for item in self._rows_of.get(who, ()):
                self.canvas.itemconfigure(item, fill=self._shade(who))

    def point(self, days: tuple[date, ...]) -> None:
        """框起這幾天，看不到時先捲過去；點警告時用。框線留到點了月曆或別的警告為止。"""
        places = [place for place in self._places if place[4].day in days]
        if not places:
            return
        self._unpoint()
        px, canvas = self._fonts.px, self.canvas
        whole = float(str(canvas.cget("scrollregion")).split()[3])
        top, bottom, seen = places[0][1], places[0][3], canvas.canvasy(0)
        if top < seen or bottom > seen + canvas.winfo_height():
            step = int(canvas.cget("yscrollincrement"))             # 畫布只能停在整格；停在這一天的上緣之前
            place = math.ceil(max(top - px(24), bottom - canvas.winfo_height()) / step) * step
            canvas.yview_moveto(max(0, place if place <= top else int(top // step) * step) / whole)
        for x0, y0, x1, y1, *_rest in places:
            canvas.create_rectangle(x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline=theme.LINK, width=px(3), tags="pointed")

    def _unpoint(self) -> None:
        self.canvas.delete("pointed")

    def _light(self, day: date | None) -> None:
        """滑鼠指到的那一格換框線顏色，表示可以點。"""
        if day == self._over:
            return
        for *_place, cell, _rows in self._places:
            if cell.day in (day, self._over):
                self.canvas.itemconfigure(f"edge{cell.day.day}",
                                          outline=CARD_HOVER_BORDER if cell.day == day else cell.border)
        self._over = day
