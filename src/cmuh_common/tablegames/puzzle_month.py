"""每日一題的月曆：哪幾天做完了，沒做的隨時可以補，沒有連續天數（小蟎晚宴、數獨、數織共用）。"""
from __future__ import annotations

import calendar
from collections.abc import Callable
from datetime import date
from typing import Any, NamedTuple

from .. import game_art, game_table
from ..game_window import FONT

FIRST = date(2026, 12, 1)                                    # 月曆最早翻到這個月
_INK, _SOFT, _PALE, _GOLD, _GREEN = "#3b2f25", "#8a7460", "#c9bba4", "#a8730f", "#3f6b4b"
HALF = "做到一半"
_DONE = ("#e6eee1", "#dbe7d5", "#9db797")
_LATE = ("#fbf6ea", "#f7f0e0", "#e4d9c2")
_OPEN = ("#fffdf7", "#fbf3e2", "#cdb88f")
_BLUE_LATE, _BLUE_OPEN = ("#f8fafb", "#f3f6f8", "#dde5eb"), ("#ffffff", "#f3f7fa", "#b9c7d3")


class Cell(NamedTuple):
    """一天的格子。"""
    note: str = ""                                           # 日期下面一行小字；`HALF` 是做到一半
    done: str = ""                                           # 做完了寫什麼；空的就是還沒做
    image: Any = None                                        # 做完的那張圖


class Sheet(NamedTuple):
    """整張月曆放在哪裡。"""
    x: float
    y: float
    wide: float
    tall: float
    edge: float = 28                                         # 紙的邊到格子
    colours: tuple[str, ...] = ()
    tone: game_table.Tone = game_table.WOOD


def turned(month: date, step: int) -> date:
    """往前或往後幾個月的第一天。"""
    months = month.year * 12 + month.month - 1 + step
    return date(months // 12, months % 12 + 1, 1)


def draw(win: Any, sheet: Sheet, month: date, today: date, cell: Callable[[date], Cell], note: Callable[[int], str], turn: Callable[[int], None],
         pick: Callable[[date], None]) -> None:
    """`note` 是標題旁邊那句話（給這個月做完幾天），`pick` 是點了哪一天。"""
    cv, gap, big = win.cv, 6, sheet.wide > 700
    late_look, open_look = (_BLUE_LATE, _BLUE_OPEN) if sheet.tone is game_table.BLUE else (_LATE, _OPEN)
    game_art.draw_panel(win, *sheet[:4], *sheet.colours)
    left, right = sheet.x + sheet.edge, sheet.x + sheet.wide - sheet.edge
    first, days = calendar.monthrange(month.year, month.month)
    rows = (first + days + 6) // 7
    top = sheet.y + 102
    wide = (right - left - 6 * gap) / 7
    tall = min(88.0, (sheet.y + sheet.tall - 18 - top - (rows - 1) * gap) / rows)
    cv.create_text(left, sheet.y + (38 if big else 28), text=f"{month.year} 年 {month.month} 月", anchor="w", fill=_INK, font=(FONT, win.fs(17), "bold"))
    game_table.button(win, right - 164, sheet.y + 18, 78, 38, "上個月", (lambda: turn(-1)) if month > FIRST else None, tone=sheet.tone, size=10.5)
    game_table.button(win, right - 78, sheet.y + 18, 78, 38, "下個月", (lambda: turn(1)) if (month.year, month.month) < (today.year, today.month) else None,
                      tone=sheet.tone, size=10.5)
    for n, name in enumerate("一二三四五六日"):
        cv.create_text(left + n * (wide + gap) + wide / 2, sheet.y + 84, text=name, fill=_SOFT, font=(FONT, win.fs(10)))
    done = 0
    for day in range(1, days + 1):
        at = date(month.year, month.month, day)
        x, y = left + (first + day - 1) % 7 * (wide + gap), top + (first + day - 1) // 7 * (tall + gap)
        look, late = cell(at), at > today
        done += bool(look.done)
        colours = _DONE if look.done else late_look if late else open_look
        if late:
            game_art.draw_panel(win, x, y, wide, tall, *colours)
        else:
            game_table.button(win, x, y, wide, tall, "", lambda at=at: pick(at), tone=game_table.Tone(colours, colours, _INK))
        cv.create_text(x + 11, y + 16, text=str(day), anchor="w", fill=_PALE if late else _INK, font=(FONT, win.fs(12), "bold" if at == today else "normal"))
        if at == today:
            cv.create_text(x + wide - 11, y + 16, text="今天", anchor="e", fill=_GOLD, font=(FONT, win.fs(9), "bold"))
        if look.image is not None:
            cv.create_image(x + wide - 28, y + tall / 2 + (6 if at == today else 0), image=look.image)
        if look.note:
            cv.create_text(x + 11, y + 40, text=look.note, anchor="w", fill=_PALE if late else _GOLD if look.note == HALF else _SOFT, font=(FONT, win.fs(9)))
        if look.done:
            cv.create_text(x + 11, y + tall - 15, text=look.done, anchor="w", fill=_GREEN, font=(FONT, win.fs(9.5), "bold"))
    cv.create_text(left + 172 if big else left, sheet.y + (40 if big else 54), text=note(done), anchor="w", fill=_SOFT, font=(FONT, win.fs(10.5 if big else 10)))
