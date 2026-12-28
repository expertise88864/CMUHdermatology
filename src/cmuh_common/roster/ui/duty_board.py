"""值班頁的月曆：不畫格子和標籤，每天上面一條線，人名放大；「一線、三線、切片」每週只在最左邊寫一次。

使用者 2026-12-28 選的樣子。滑鼠、捲動、亮起一個人的每一班都沿用 `MonthBoard`。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.roster.ui.common import CARD_SEP, WEEKDAY_HEADERS
from cmuh_common.roster.ui.month_board import Day, Line, MonthBoard

_SIZES = {"title": 14, "name": 15, "plain": 15, "tag": 12, "note": 12, "week": 13}


class DutyBoard(MonthBoard):
    """`notes`：星期一到星期日的標題右邊的小字（平常幾點）；某一天和平常不同時才寫在那一天。"""

    NARROWEST = 96
    ROOMY = 150

    notes: tuple[str, ...] = ("",) * 7

    def _face(self, kind: str) -> Any:
        return self._fonts.get(_SIZES[kind] - (2 if self._tight else 0), bold=kind in ("title", "name"))

    def _draw(self) -> None:
        if not self.weeks or not self._begin():
            return
        px, canvas = self._fonts.px, self.canvas
        gap, top = px(8 if self._tight else 16), px(30)
        side = px(8) + max(px(40), *(self._fonts.get(_SIZES["tag"]).measure(line.tag.text) for week in self.weeks for day in week if day for line in day.lines))
        width = max(canvas.winfo_width(), side + 7 * px(self.NARROWEST) + px(4))
        across = (width - side - px(4)) / 7
        if self._tight != (tight := across < px(self.ROOMY)):
            self._tight, self._widths = tight, {}
            gap = px(8 if tight else 16)
        name_height = self._face("name").metrics("linespace")
        head = self._face("title").metrics("linespace") + px(10)
        plan = []
        for week in self.weeks:
            words = [[self._wrap(line.text, across - gap, "name" if line.bold else "plain") for line in day.lines] if day else [] for day in week]
            tall = [max(len(day[n]) for day in words if len(day) > n) * name_height + px(2) for n in range(max(map(len, words)))]
            plan.append((week, words, tall))
        needs = [head + sum(tall) + px(3) * len(tall) + px(8) for _week, _words, tall in plan]
        spare = max(0.0, (canvas.winfo_height() - top - sum(needs)) / len(needs))
        self._gap = px(3) + min(px(4), int(spare / (max(len(tall) for _w, _t, tall in plan) + 2)))
        for column, name in enumerate(WEEKDAY_HEADERS):
            x = side + across * column
            canvas.create_text(x, top / 2, text=f"週{name}", anchor="w", font=self._face("week"), fill=theme.STOPPED.ink if column >= 5 else theme.INK)
            canvas.create_text(x + across - gap, top / 2, text=self.notes[column], anchor="e", font=self._face("note"), fill=theme.MUTED)
        y = float(top)
        for need, (week, words, tall) in zip(needs, plan, strict=True):
            starts, at = [], y + head
            for height in tall:
                starts.append((at, height))
                at += height + self._gap
            self._labels(week, starts, name_height)
            for column, day in enumerate(week):
                if day:
                    x = side + across * column
                    self._open_day(day, words[column], starts, (x, y, x + across - gap, y + need + spare - px(4)), head, name_height)
            y += need + spare
        self._finish(width, y)

    def _labels(self, week: list[Day | None], starts: list[tuple[float, float]], name_height: float) -> None:
        most = max((day.lines for day in week if day), key=len, default=())
        for line, (y, _height) in zip(most, starts, strict=True):
            self.canvas.create_text(self._fonts.px(6), y + name_height / 2 + 1, text=line.tag.text, anchor="w", font=self._face("tag"), fill=theme.MUTED)

    def _open_day(self, day: Day, words: list[list[str]], starts: list[tuple[float, float]], place: tuple[float, float, float, float],
                  head: float, name_height: float) -> None:
        px, canvas = self._fonts.px, self.canvas
        x0, y0, x1, y1 = place
        ink = theme.STOPPED.ink if day.day.weekday() >= 5 else theme.NEAR.ink if day.holiday else theme.INK
        canvas.create_rectangle(x0 - px(6), y0, x1 + px(4), y1, outline="", fill=theme.SURFACE, tags=f"edge{day.day.day}")
        canvas.create_line(x0, y0, x1, y0, fill=theme.LINK if day.today else theme.INK if self.active else CARD_SEP, width=px(3) if day.today else 1)
        middle, left = y0 + head / 2 + px(1), x0
        for text, face, colour in ((str(day.day.day), "title", ink), ("假" if day.holiday else "", "note", ink), ("今天" if day.today else "", "note", theme.LINK)):
            if text:
                canvas.create_text(left, middle, text=text, anchor="w", font=self._face(face), fill=colour)
                left += self._measure(face, text) + px(7)
        if day.tag:
            left = self._tag(day.tag, left, middle, self._face("tag").metrics("linespace") + px(3)) + px(6)
        if day.alarm:
            canvas.create_oval(left, middle - px(3.5), left + px(7), middle + px(3.5), outline="", fill=day.alarm)
            left += px(13)
        if day.note and left + self._measure("note", day.note) <= x1:       # 太窄時，警告比點數重要
            canvas.create_text(x1, middle, text=day.note, anchor="e", font=self._face("note"), fill=ink)
        rows = []
        for line, text, (y, height) in zip(day.lines, words, starts, strict=False):
            if line.who is not None:
                self._rows_of.setdefault(line.who, []).append(
                    theme.rounded(canvas, x0 - px(5), y - px(1), x1 + px(2), y + height, px(4), self._shade(line.who)))
            canvas.create_text(x0, y + px(1), text="\n".join(text), anchor="nw", font=self._face("name" if line.bold else "plain"), fill=line.ink)
            rows.append((y, y + height + self._gap, line.hit))
        self._places.append((x0 - px(6), y0, x1 + px(4), y1, day, rows))

    def _light(self, day: date | None) -> None:
        """滑鼠指到的那一天，底色淡淡變一下，表示可以點。"""
        for one, fill in ((self._over, theme.SURFACE), (day, theme.WINDOW)):
            if one and day != self._over:
                self.canvas.itemconfigure(f"edge{one.day}", fill=fill)
        self._over = day


__all__ = ["DutyBoard", "Line"]
