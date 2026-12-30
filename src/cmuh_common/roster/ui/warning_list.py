"""警告清單：分成「一定要改」「請看一下」「只是告訴你」三組，同一類的合成一列（使用者 2026-12-28）。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from datetime import date
from typing import Any, NamedTuple

from cmuh_common import ui_theme as theme
from cmuh_common.roster.ui.common import LINE_CHIP, WARN_SEVERITY_FG, date_words, plain_dates
from cmuh_common.ui_layout import broken_up

GROUPS = ("stop", "error", "warn", "info")
_TITLES = {"stop": "一定要改，不改不能定案", "warn": "請看一下", "info": "只是告訴你"}
_MANY = 3                       # 同一個人超過這麼多天，就只寫幾次


class Warn(NamedTuple):
    """一則警告。`line` 是線別（"r"、"vs"），`days` 是寫到的日期，點了會在月曆上標出來。
    `kind` 一樣的合成一列，下面寫 `who`（和 `when`）。"""
    text: str
    severity: str = "warn"
    line: str = ""
    days: tuple[date, ...] = ()
    kind: str = ""
    who: str = ""
    when: str = ""


class Row(NamedTuple):
    """畫面上的一列。`more`：同一類的有誰。"""
    text: str
    severity: str
    line: str
    days: tuple[date, ...]
    more: str = ""


def alarms(rows: Sequence[Warn]) -> dict[date, str]:
    """月曆上哪幾天要標記號、什麼顏色；一天有好幾則時用最嚴重的。
    寫一整週的不標，不然那一週每天都有記號，看不出是哪一天。"""
    worst: dict[date, str] = {}
    for row in rows:
        whole_week = date_words(row.text).endswith("那週")
        for day in row.days if row.severity in GROUPS[:3] and not whole_week else ():
            worst[day] = min(worst.get(day, "info"), row.severity, key=GROUPS.index)
    return {day: WARN_SEVERITY_FG[severity] for day, severity in worst.items()}


def merged(found: Sequence[Warn]) -> list[Row]:
    """要緊的在前面，同一組裡照日期；同一條線、同一類的合成一列。"""
    same: dict[tuple, list[Warn]] = {}
    for n, one in enumerate(found):
        level = one.severity if one.severity in GROUPS else "warn"
        same.setdefault((level, one.line, one.kind or n), []).append(one)
    rows = []

    def when(item: tuple[tuple, list[Warn]]) -> tuple:
        days = item[1][0].days if len(item[1]) == 1 else ()
        return GROUPS.index(item[0][0]), not days, days[:1]

    for (level, line, _kind), some in sorted(same.items(), key=when):
        if len(some) == 1:
            rows.append(Row(some[0].text, level, line, some[0].days))
            continue
        people: dict[str, list[str]] = {}
        for one in some:
            people.setdefault(one.who, []).append(one.when)
        names = "、".join(who + ("" if not whens[0] else f"（{len(whens)} 次）" if len(whens) > _MANY else f"（{'、'.join(whens)}）")
                         for who, whens in people.items())
        rows.append(Row(some[0].kind, level, line, tuple(sorted({day for one in some for day in one.days})), names))
    return rows


class WarningList(tk.Canvas):
    """三組警告，每一則都看得到整句。「只是告訴你」先收著，按一下展開。

    有寫日期的可以點，月曆上會標出那一天；用 Tab 移過來後，上下鍵選、Enter 等於點。
    """

    FIRST = 10                  # 一組超過這麼多列時，其他的按一下再展開

    def __init__(self, master: tk.Misc, on_days: Callable[[tuple[date, ...]], None] | None = None) -> None:
        super().__init__(master, highlightthickness=0, background=theme.SURFACE, height=1, width=10, takefocus=True)
        self._on_days, self._fonts = on_days, theme.Fonts(self)
        self.rows: list[Row] = []
        self._nothing, self._open, self._over = "", False, -1
        self._all: set[str] = set()                     # 哪幾組已經展開成全部
        self._drawn: Any = None
        self._places: list[tuple[float, float, Callable[[], object] | None]] = []         # 每一列的上下、點了做什麼
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Motion>", lambda e: self._hover(self._row_at(e.y)))
        self.bind("<Leave>", lambda _e: self._hover(-1))
        self.bind("<Button-1>", lambda e: self._press(self._row_at(e.y)))
        for key, by in (("<Up>", -1), ("<Down>", 1)):
            self.bind(key, lambda _e, by=by: self._step(by))
        self.bind("<Return>", lambda _e: self._press(self._over))
        self.bind("<FocusOut>", lambda _e: self._point(-1))

    def fill(self, found: Sequence[Warn], nothing: str) -> int:
        """沒有警告時只寫 `nothing`。內容沒變就不重畫。回傳要看的有幾列（不算「只是告訴你」）。"""
        rows = merged(found)
        if [row.text for row in rows] != [row.text for row in self.rows]:
            self._all = set()
        self.rows, self._nothing = rows, nothing
        self._draw()
        return sum(row.severity != "info" for row in rows)

    def texts(self) -> list[str]:
        return [row.text + (f"：{row.more}" if row.more else "") for row in self.rows] or [self._nothing]

    def _turn(self, group: str) -> None:
        """「只是告訴你」整組收放；其他的是要不要列出全部。"""
        if group == "info":
            self._open = not self._open
        else:
            self._all ^= {group}
        self._draw()

    def _draw(self) -> None:
        width = self.winfo_width()
        wanted = (tuple(self.rows), self._nothing, frozenset(self._all), self._open, width)
        if width <= 10 or wanted == self._drawn:
            return
        self._drawn, self._over, self._places = wanted, -1, []
        f, px = self._fonts, self._fonts.px
        self.delete("all")
        y = float(px(2))
        if not self.rows:
            self.create_text(px(2), y, text=self._nothing, anchor="nw", font=f.get(13), fill=theme.MUTED)
            y += f.get(13).metrics("linespace") + px(4)
        for group, levels in (("stop", ("stop",)), ("warn", ("error", "warn")), ("info", ("info",))):
            rows = [row for row in self.rows if row.severity in levels]
            if not rows:
                continue
            y = self._head(group, len(rows), y, width)
            if group == "info" and not self._open:
                continue
            cut = group != "info" and len(rows) > self.FIRST + 2                # 只多一兩則時直接列完
            for row in rows[:self.FIRST] if cut and group not in self._all else rows:
                y = self._row(row, y, width)
            if cut:
                y = self._line("收合" if group in self._all else f"還有 {len(rows) - self.FIRST} 則，全部顯示", px(12), y, width, lambda group=group: self._turn(group))
        self.configure(height=int(y))

    def _head(self, group: str, count: int, y: float, width: float) -> float:
        font, px = self._fonts.get(13), self._fonts.px
        ink = {"stop": WARN_SEVERITY_FG["error"], "warn": WARN_SEVERITY_FG["warn"]}.get(group, theme.MUTED)
        if group == "info":
            return self._line(f"{_TITLES[group]}　{count}　{'收合' if self._open else '展開'}", px(2), y, width, lambda: self._turn("info"), ink)
        self.create_text(px(2), y + px(5), text=f"{_TITLES[group]}　{count}", anchor="nw", font=font, fill=ink)
        return y + font.metrics("linespace") + px(8)

    def _line(self, text: str, left: float, y: float, width: float, act: Callable[[], object], ink: str = theme.LINK) -> float:
        """一行可以按的字。"""
        font, px = self._fonts.get(13), self._fonts.px
        bottom = y + font.metrics("linespace") + px(10)
        self.create_rectangle(0, y, width, bottom, outline="", fill=theme.SURFACE, tags=f"row{len(self._places)}")
        self.create_text(left, y + px(5), text=text, anchor="nw", font=font, fill=ink)
        self._places.append((y, bottom, act))
        return bottom

    def _row(self, row: Row, y: float, width: float) -> float:
        font, small, px = self._fonts.get(13), self._fonts.get(11, bold=True), self._fonts.px
        paper = self.create_rectangle(0, y, width, y, outline="", fill=theme.SURFACE, tags=f"row{len(self._places)}")
        left = float(px(12))
        if row.line:
            _fill, ink, name = LINE_CHIP[row.line]
            self.create_text(left, y + px(4) + font.metrics("linespace") / 2, text=name, anchor="w", font=small, fill=ink)
            left += small.measure(name) + px(9)
        room = max(px(60), width - left - px(4))
        show = self._on_days
        act = (lambda: show(row.days)) if row.days and show else None
        ink = WARN_SEVERITY_FG["error"] if row.severity == "error" else theme.MUTED if row.severity == "info" else theme.INK
        bottom = self._words(left, y + px(4), broken_up(plain_dates(row.text), font, room), date_words(row.text) if act and not row.more else "", ink)
        if row.more:
            below = self.create_text(left, bottom + px(1), text=broken_up(row.more, font, room), anchor="nw", font=font, fill=theme.LINK if act else theme.MUTED)
            bottom = float(self.bbox(below)[3])
        bottom += px(4)
        self.coords(paper, 0, y, width, bottom)
        self._places.append((y, bottom, act))
        return bottom

    def _words(self, left: float, y: float, text: str, link: str, ink: str) -> float:
        """寫一則警告，`link`（日期）用連結的顏色，看得出來可以點。回傳最下面的位置。"""
        font = self._fonts.get(13)
        if not link or link not in text:
            return float(self.bbox(self.create_text(left, y, text=text, anchor="nw", font=font, fill=ink))[3])
        done = False                                # 只有第一個是可以點的那一天
        for line in text.split("\n"):
            before, found, after = (line, "", "") if done else line.partition(link)
            done, x = done or bool(found), left
            for part, fill in ((before, ink), (found, theme.LINK), (after, ink)):
                if part:
                    self.create_text(x, y, text=part, anchor="nw", font=font, fill=fill)
                    x += font.measure(part)
            y += font.metrics("linespace")
        return y

    def _row_at(self, y: float) -> int:
        return next((n for n, (top, bottom, _act) in enumerate(self._places) if top <= y < bottom), -1)

    def _clickable(self, n: int) -> bool:
        return 0 <= n < len(self._places) and self._places[n][2] is not None

    def _step(self, by: int) -> str:
        self._point(min(len(self._places) - 1, max(0, self._over + by)))
        return "break"

    def _point(self, n: int) -> None:
        if n != self._over:
            self.itemconfigure(f"row{self._over}", fill=theme.SURFACE)
            if self._clickable(n) or str(self.tk.call("focus")) == str(self):
                self.itemconfigure(f"row{n}", fill=theme.HOVER)
            self._over = n

    def _hover(self, n: int) -> None:
        self._point(n)
        theme.hand(self, self._clickable(n))

    def _press(self, n: int) -> None:
        if self._clickable(n):
            act = self._places[n][2]
            if act is not None:
                act()
