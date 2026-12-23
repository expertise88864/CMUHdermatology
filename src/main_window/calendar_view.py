# -*- coding: utf-8 -*-
"""門診月曆的畫面：把算好的 `Day` 畫在一張 Canvas 上。

只管怎麼畫，不查資料、不判斷止掛（那些在 `calendar_grid.py`）。
用一張 Canvas，而不是每格一個元件：兩週有 144 列，舊做法要建約 500 個元件，
切換分頁時 Windows 得逐一重畫，這是切分頁會頓的主因。

放不下的列不會悄悄消失：最後一列改成「還有 N 位」，點下去看全部。
點一位醫師，他的每一節都會標起來（`on_pick` 通知外面，兩張月曆才會一起標）。
"""
from __future__ import annotations

import re
import tkinter as tk
from dataclasses import dataclass
from typing import Any, Callable, NamedTuple

from cmuh_common import ui_theme as theme

SESSIONS = ("上午", "下午", "晚上")
_COUNT = re.compile(r"^(\d+)人(.*)$")
_TONES = {"full": theme.STOPPED, "alert": theme.NEAR,
          "dayoff": theme.OFF, "no_clinic": theme.OFF, "session_past": theme.OFF}
#: 窄螢幕放不下全名時的分院簡稱
_SHORT_PLACE = {"東區分院": "東區", "惠和醫院": "惠和", "惠盛醫院": "惠盛", "老人醫院": "老人"}

_SHORT_NOTE = {"結束看診": "看完"}


@dataclass(frozen=True)
class Row:
    """一位醫師的一節門診。"""
    name: str
    place: str        # 診間或分院
    status: str       # 例：「58人」「58人(止掛)」「休診」
    tag: str          # normal / full / alert / dayoff / no_clinic / past_time / session_past / session_running
    old: bool = False # 人數不是最近查到的

    @property
    def doctor(self) -> str:
        return self.name.removesuffix("*")          # 自費診的名字後面多一個星號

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


class _Layout(NamedTuple):
    """一次畫面的尺寸。內容讓高度需要重分時也會變，變了就整張重畫。"""
    width: int
    height: int
    roomy: bool
    head: float                             # 日期那一列
    size: int                               # 字級（96 dpi）
    row_h: float
    gutter: float                           # 左邊「上午」那一欄
    col: float
    tops: tuple[tuple[float, ...], ...]     # 每一週：日期列、上午、下午、晚上的上緣，和這一週的下緣


def share_rows(wanted: list[list[int]], room: int) -> list[list[int]]:
    """每個時段要幾列，總共只有 `room` 列時怎麼分：從最多的開始減，每段至少留一列。"""
    given = [list(week) for week in wanted]
    while sum(map(sum, given)) > room:
        most = max(max(week) for week in given)
        if most <= 1:
            break
        week = next(week for week in given if most in week)
        week[week.index(most)] -= 1
    return given


class CalendarView(tk.Canvas):
    """`show()` 給資料；尺寸改變時自己重畫。"""

    def __init__(self, parent: tk.Misc, scale: float = 1.0, on_pick: Callable[[str], None] | None = None) -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=0, borderwidth=0)
        self._fonts = theme.Fonts(self, scale)
        self._on_pick = on_pick or self.pick
        self._picked = ""
        self._weeks: list[tuple[str, tuple[Day, ...]]] = []
        self._drawn: dict[tuple[int, int], Day] = {}
        self._layout: _Layout | None = None
        self._resize_job: str | None = None
        self._commands: dict[str, Callable[[Any], Any]] = {}      # 標籤 → 點下去做什麼
        self._menu: tk.Menu | None = None
        # 整張只綁一次。每列各自綁定的話，重畫不會釋放舊的，開著一整天會越積越多。
        self.bind("<Configure>", self._on_resize)
        self.bind("<Button-1>", self._on_press)
        self.bind("<Motion>", lambda e: self.configure(cursor="hand2" if self._command_at(e) else ""))
        self.bind("<Leave>", lambda _e: self.configure(cursor=""))

    def show(self, weeks: list[tuple[str, tuple[Day, ...]]]) -> None:
        """每週一組（左上角的標題，週一到週六）。內容沒變的日期不重畫。"""
        same_frame = [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in weeks] == \
                     [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in self._weeks]
        self._weeks = weeks
        self._draw(everything=not same_frame)

    def pick(self, doctor: str) -> None:
        """標出這位醫師；空字串取消。只重畫有他的日期。"""
        changed, self._picked = {self._picked, doctor} - {""}, doctor
        for key, day in list(self._drawn.items()):
            if any(row.doctor in changed for rows in day.sessions for row in rows):
                del self._drawn[key]
        self._draw(everything=False)

    # ── 版面 ─────────────────────────────────────────────────────────
    def _on_resize(self, _event: Any) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        # 拖拉視窗時一秒會來幾十次；等停下來再畫一次
        self._resize_job = self.after(15 if not self._drawn else 60, self._after_resize)

    def _after_resize(self) -> None:
        self._resize_job = None
        self._draw(everything=True)

    def _measure(self) -> _Layout:
        """由視窗大小和各時段的人數決定字級、列高、每個時段多高。

        人多的時段高、沒有人的時段矮，所有列的列高都一樣。字級先照設定，放不下才縮小；
        縮到最小還放不下，才讓最多人的時段收成「還有 N 位」。
        """
        f, w, h, weeks = self._fonts, self.winfo_width(), self.winfo_height(), len(self._weeks)
        roomy = h / weeks > f.px(330)
        gap, head, edge = f.px(12), f.px(36 if roomy else 26), f.px(6)
        wanted = [[max(2, *(len(day.sessions[s]) for day in days if not day.past), 0) for s in range(len(SESSIONS))]
                  for _title, days in self._weeks]
        rows = sum(map(sum, wanted))
        room = h - gap * (weeks - 1) - (head + edge * len(SESSIONS)) * weeks
        for size in (14, 13, 12, 11):
            line = f.get(size).metrics("linespace") + 1
            if line * rows <= room:
                break
        given = share_rows(wanted, int(room // line))
        rows = sum(map(sum, given))
        row_h = min(line + f.px(8), max(line, room / rows))
        spare = max(0.0, room - row_h * rows) / (weeks * len(SESSIONS))
        tops, y = [], 0.0
        for week in given:
            edges = [y, y + head]
            for count in week:
                edges.append(edges[-1] + edge + count * row_h + spare)
            tops.append(tuple(edges))
            y = edges[-1] + gap
        gutter = f.get(size - 1).measure("上午") + f.px(18 if roomy else 12)
        return _Layout(w, h, roomy, head, size, row_h, gutter, (w - gutter - 1) / 6, tuple(tops))

    def _draw(self, everything: bool) -> None:
        if not self._weeks or self.winfo_width() < 50 or self.winfo_height() < 50:
            return                              # 分頁還沒顯示；有了大小會再叫一次
        layout = self._measure()
        if everything or layout != self._layout:
            self.delete("all")
            self._drawn.clear()
            self._commands.clear()
            self._layout = layout
            for w, (title, _days) in enumerate(self._weeks):
                self._draw_frame(w, title)
        for w, (_title, days) in enumerate(self._weeks):
            for d, day in enumerate(days):
                if self._drawn.get((w, d)) != day:
                    self.delete(f"day{w}_{d}")
                    for tag in [t for t in self._commands if t.startswith(f"day{w}_{d}_")]:
                        del self._commands[tag]
                    self._draw_day(w, d, day)
                    self._drawn[(w, d)] = day

    # ── 畫 ───────────────────────────────────────────────────────────
    def _text(self, x: float, y: float, text: str, size: float, ink: str, *, bold: bool = False,
              number: bool = False, anchor: Any = "w", tags: Any = ()) -> int:
        return self.create_text(x, y, text=text, anchor=anchor, fill=ink, tags=tags,
                                font=self._fonts.get(size, bold, number))

    def _draw_frame(self, week: int, title: str) -> None:
        page, f = self._page(), self._fonts
        top, right = page.tops[week][0], page.gutter + page.col * 6
        self._text(f.px(6), top + page.head / 2, title, page.size - 1, theme.MUTED)
        for s, name in enumerate(SESSIONS):
            y = page.tops[week][s + 1]
            self.create_line(0, y, right, y, fill=theme.HAIRLINE if s else theme.LINE)
            self._text(f.px(6), y + f.px(3) + page.row_h / 2, name, page.size - 1, theme.MUTED)

    def _page(self) -> _Layout:
        assert self._layout is not None         # `_draw` 先量好才會畫
        return self._layout

    def _draw_day(self, week: int, column: int, day: Day) -> None:
        _w, _h, roomy, head, size, _row_h, gutter, col, tops = self._page()
        f, tag, edges = self._fonts, f"day{week}_{column}", tops[week]
        x, top = gutter + column * col, edges[0]
        pad = f.px(10 if roomy else 7)
        self.create_line(x, top + f.px(4), x, edges[-1], fill=theme.HAIRLINE, tags=tag)
        ink, middle, big = theme.FADED if day.past else theme.INK, top + head / 2, 16 if roomy else 14
        weekday = self._text(x + pad, middle, day.weekday, size - 1, theme.FADED if day.past else theme.MUTED, tags=tag)
        left = self.bbox(weekday)[2] + f.px(6)
        if day.today:
            left += f.px(6)
            wide, tall = f.get(big, True, True).measure(day.date_text), min(head / 2 - 1, f.px(12))
            theme.rounded(self, left - f.px(6), middle - tall, left + wide + f.px(6), middle + tall, f.px(5),
                          theme.TODAY, tags=tag)
        self._text(left, middle, day.date_text, big, theme.ON_TODAY if day.today else ink, bold=day.today,
                   number=True, tags=tag)
        if day.past:
            return
        for s, rows in enumerate(day.sessions):
            self._draw_session(x, edges[s + 1], edges[s + 2] - edges[s + 1], pad, rows, tag, f"{tag}_{s}")

    def _draw_session(self, x: float, y: float, band: float, pad: int,
                      rows: tuple[Row, ...], tag: str, more_tag: str) -> None:
        page, f = self._page(), self._fonts
        size, row_h, col = page.size, page.row_h, page.col
        fits = max(1, int((band - f.px(3)) / row_h + 0.01))
        shown = rows if len(rows) <= fits else rows[:fits - 1]
        for i, row in enumerate(shown):
            self._draw_row(x, y + f.px(3) + i * row_h, col, row_h, pad, row, size, tag, f"{more_tag}_{i}")
        if len(shown) < len(rows):
            hidden = rows[len(shown):]
            ink = theme.STOPPED.ink if any(row.tone is theme.STOPPED for row in hidden) else theme.LINK
            self._text(x + pad, y + f.px(3) + (len(shown) + 0.5) * row_h, f"還有 {len(hidden)} 位",
                       size - 1, ink, bold=True, tags=(tag, more_tag))
            self._commands[more_tag] = lambda e: self._show_all(e, rows)

    def _command_at(self, event: Any) -> Callable[[Any], Any] | None:
        for item in reversed(self.find_overlapping(event.x, event.y, event.x, event.y)):
            for tag in self.gettags(item):
                if tag in self._commands:
                    return self._commands[tag]
        return None

    def _on_press(self, event: Any) -> None:
        if command := self._command_at(event):
            command(event)

    def _draw_row(self, x: float, y: float, col: float, row_h: float, pad: int, row: Row,
                  size: float, day_tag: str, row_tag: str) -> None:
        f, tone, middle, tag = self._fonts, row.tone, y + row_h / 2, (day_tag, row_tag)
        picked = row.doctor == self._picked
        edge = f.px(3)
        # 沒有底色的列也要墊一塊，點到字與字之間的空白才有反應
        theme.rounded(self, x + edge, y, x + col - edge, y + row_h - 1, f.px(4),
                      theme.PICKED.fill if picked else tone.fill or theme.SURFACE, tags=tag)
        strong = bool(tone.fill)
        number, note = row.parts()
        value_ink = theme.FADED if row.old and not strong else tone.ink
        right = x + col - pad
        number_font = f.get(size + 1, strong and not row.old, True)
        note_x = right - (number_font.measure(number) + f.px(7) if number else 0)
        note_w = f.get(size - 1).measure(note) if note else 0
        name_font = f.get(size, picked)
        place_font = f.get(size - 1, False, True)
        place_x = x + pad + max(name_font.measure("王王王"), name_font.measure(row.name)) + f.px(6)
        place = row.place
        room = note_x - f.px(3) - place_x
        if place_font.measure(place) + note_w > room:
            place, note = _SHORT_PLACE.get(place, place), _SHORT_NOTE.get(note, note)
            note_w = f.get(size - 1).measure(note) if note else 0
            if place_font.measure(place) + note_w > room:
                place = ""                  # 只有右邊開著醫師面板的小螢幕會到這裡；關掉面板就看得到
        self._text(x + pad, middle, row.name, size, tone.ink, bold=picked, tags=tag)
        self._text(place_x, middle, place, size - 1, tone.ink if strong else theme.FADED, number=True, tags=tag)
        if number:
            self.create_text(right, middle, text=number, anchor="e", fill=value_ink, font=number_font, tags=tag)
        if note:
            self._text(note_x, middle, note, size - 1, tone.ink, anchor="e", tags=tag)
        self._commands[row_tag] = lambda _e: self._on_pick("" if picked else row.doctor)

    def _show_all(self, event: Any, rows: tuple[Row, ...]) -> None:
        menu = self._menu = self._menu or tk.Menu(self, tearoff=False, font=self._fonts.get(14))
        menu.delete(0, "end")
        for row in rows:
            number, note = row.parts()
            menu.add_command(label="　".join(p for p in (row.name, row.place, f"{number}人" if number else "", note) if p),
                             command=lambda doctor=row.doctor: self._on_pick(doctor))
        menu.tk_popup(event.x_root, event.y_root)
