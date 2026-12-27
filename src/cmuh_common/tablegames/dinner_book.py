"""小蟎晚宴的案件簿：哪幾天的案子破了、那天的結局。舊案子隨時可以補，沒有連續天數。

存在戰績檔的 `dinner_book`：{日期: {food, ending, hints}}。
"""
from __future__ import annotations

import calendar
import logging
from datetime import date
from typing import Any

from .. import game_art, game_records, game_table
from ..game_window import FONT
from . import dinner

KEY = "dinner_book"
FIRST = date(2026, 12, 1)                                    # 月曆最早翻到這個月
_INK, _SOFT, _PALE, _GOLD, _GREEN = "#3b2f25", "#8a7460", "#c9bba4", "#a8730f", "#3f6b4b"


def load(path: str) -> dict[str, dict]:
    rows = game_records._d((game_records._load(path) or {}).get(KEY))
    return {day: row for day, row in rows.items() if isinstance(row, dict)}


def add(path: str, day: str, case: dinner.Case, hints: int) -> bool:
    """破了這一天的案子；第一次破才記，回傳是不是第一次。"""
    data = game_records._load(path)
    if data is None:                                         # 暫時讀不到：不能寫，以免蓋掉
        return False
    rows = game_records._d(data.get(KEY))
    if day in rows:
        return False
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, data | {KEY: rows | {day: {"food": case.food, "ending": case.ending, "hints": hints}}})
    except Exception:  # noqa: BLE001 — 存不了不能影響遊戲
        logging.warning("[小蟎晚宴] 案件簿寫入失敗", exc_info=True)
        return False
    return True


def draw(win: Any, month: date, today: date) -> None:
    """整頁：左邊是這個月的月曆，右邊是最近幾件的結局。"""
    rows, cv = load(win.records_path), win.cv
    game_art.draw_panel(win, 28, 24, 780, win.H - 48)
    game_art.draw_panel(win, 824, 24, win.W - 852, win.H - 48)
    cv.create_text(56, 62, text=f"{month.year} 年 {month.month} 月", anchor="w", fill=_INK, font=(FONT, win.fs(17), "bold"))
    done = sum(day.startswith(f"{month:%Y-%m}") for day in rows)
    cv.create_text(230, 64, text=f"破了 {done} 件，沒破的隨時可以補", anchor="w", fill=_SOFT, font=(FONT, win.fs(10.5)))
    game_table.button(win, 612, 42, 78, 38, "上個月", (lambda: win.turn_page(-1)) if month > FIRST else None, size=10.5)
    game_table.button(win, 700, 42, 78, 38, "下個月", (lambda: win.turn_page(1)) if (month.year, month.month) < (today.year, today.month) else None, size=10.5)
    wide, tall, gap = 98, 88, 6
    for n, name in enumerate("一二三四五六日"):
        cv.create_text(56 + n * (wide + gap) + wide / 2, 108, text=name, fill=_SOFT, font=(FONT, win.fs(10)))
    first, days = calendar.monthrange(month.year, month.month)
    tall = 88 if first + days <= 35 else 88 * 5 / 6 - 1
    for day in range(1, days + 1):
        at = date(month.year, month.month, day)
        x, y = 56 + (first + day - 1) % 7 * (wide + gap), 126 + (first + day - 1) // 7 * (tall + gap)
        row, late = rows.get(at.isoformat()), at > today
        colours = ("#e6eee1", "#dbe7d5", "#9db797") if row else ("#fbf6ea", "#f7f0e0", "#e4d9c2") if late else ("#fffdf7", "#fbf3e2", "#cdb88f")
        if late:
            game_art.draw_panel(win, x, y, wide, tall, *colours)
        else:
            game_table.button(win, x, y, wide, tall, "", lambda at=at: win.open_day(at), tone=game_table.Tone(colours, colours, _INK))
        cv.create_text(x + 11, y + 16, text=str(day), anchor="w", fill=_PALE if late else _INK, font=(FONT, win.fs(12), "bold" if at == today else "normal"))
        if at == today:
            cv.create_text(x + wide - 11, y + 16, text="今天", anchor="e", fill=_GOLD, font=(FONT, win.fs(9), "bold"))
        cv.create_text(x + 11, y + 40, text=dinner.LEVELS[dinner.daily_level(at)], anchor="w", fill=_PALE if late else _SOFT, font=(FONT, win.fs(9)))
        if row:
            cv.create_text(x + 11, y + tall - 15, text="破案" if row.get("hints") else "自己破案", anchor="w", fill=_GREEN, font=(FONT, win.fs(9.5), "bold"))
    x, wide = 848, win.W - 900
    game_table.button(win, x, win.H - 84, wide, 40, "回到案子", win.toggle_book, tone=game_table.GOLD, on=True, size=11.5)
    cv.create_text(x, 62, text="最近的結局", anchor="w", fill=_INK, font=(FONT, win.fs(13), "bold"))
    if not rows:
        cv.create_text(x, 92, text=game_table.wrap(win, "還沒有。破一件案子，結局會寫在這裡。", 10.5, wide), anchor="nw", fill=_SOFT, font=(FONT, win.fs(10.5)))
    y = 92.0
    for day in sorted(rows, reverse=True)[:5]:
        row, (_year, month_, day_) = rows[day], (day.split("-") + ["", "", ""])[:3]
        cv.create_text(x, y, text=f"{month_.lstrip('0')} 月 {day_.lstrip('0')} 日　{row.get('food', '')}", anchor="nw", fill=_SOFT, font=(FONT, win.fs(9.5)))
        words = cv.create_text(x, y + 20, text=game_table.wrap(win, str(row.get("ending", "")), 10.5, wide), anchor="nw", fill=_INK, font=(FONT, win.fs(10.5)))
        _left, top, _right, bottom = cv.bbox(words)
        y += 20 + (bottom - top) / win.s + 20
