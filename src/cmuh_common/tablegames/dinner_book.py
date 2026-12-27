"""小蟎晚宴的案件簿：哪幾天的案子破了、那天的結局。舊案子隨時可以補，沒有連續天數。

存在戰績檔的 `dinner_book`：{日期: {food, ending, hints}}。
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

from .. import game_art, game_records, game_table
from ..game_saves import saved
from ..game_window import FONT
from . import dinner, puzzle_month

KEY = "dinner_book"
_INK, _SOFT = "#3b2f25", "#8a7460"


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
    half = {slot.partition(":")[2] for slot, _row in saved(win._saves)} if win._saves else set()        # 做到一半的，一天一格

    def cell(at: date) -> puzzle_month.Cell:
        row = rows.get(at.isoformat())
        note = puzzle_month.HALF if row is None and at.isoformat() in half else dinner.LEVELS[dinner.daily_level(at)]
        return puzzle_month.Cell(note, "" if row is None else "破案" if row.get("hints") else "自己破案")
    puzzle_month.draw(win, puzzle_month.Sheet(28, 24, 780, win.H - 48), month, today, cell, lambda done: f"破了 {done} 件，沒破的隨時可以補", win.turn_page, win.open_day)
    game_art.draw_panel(win, 824, 24, win.W - 852, win.H - 48)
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
