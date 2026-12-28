"""每日一題的難度：星期一最輕鬆，到星期五最難，週末換一種玩法（使用者 2026-12-28）。不碰 Tk。

從 `START`（星期一）那天開始照這張表；以前的日子維持原來的題目，月曆補做才不會變成別題，
每台電腦更新的時間不同也不會拿到不一樣的題目。晚宴和殘局自己有一週的難度（`dinner._WEEK`、`xiangqi_puzzles.STEPS`）。
"""
from __future__ import annotations

from datetime import date
from typing import NamedTuple

START = date(2027, 1, 4)
_WEEK = ("easy", "easy", "normal", "normal", "hard", "special", "special")
#: 數獨那一天是哪一級（`sudoku.generate`）
SUDOKU = {"easy": "簡單", "normal": "普通難度", "hard": "困難", "special": "對角線：兩條斜線也不能重複"}
NONOGRAM = {"easy": "10×10，好認的圖", "normal": "10×10", "hard": "10×10，要多想一點", "special": "15×15 的大圖"}


class Mines(NamedTuple):
    mode: str
    w: int
    h: int
    mines: int
    words: str


_MIDDLE = Mines("classic", 16, 16, 40, "中級，保證不用猜")
_MINES = (Mines("classic", 9, 9, 10, "9×9，10 顆地雷"), Mines("classic", 12, 12, 20, "12×12，20 顆地雷"), Mines("classic", 16, 16, 34, "16×16，34 顆地雷"),
          _MIDDLE, Mines("classic", 20, 16, 60, "20×16，60 顆地雷"), Mines("hex", 14, 14, 30, "六角形，旁邊只有 6 格"), Mines("torus", 12, 12, 20, "無邊界，左右上下連在一起"))


def step(day: date) -> str:
    """這一天是哪一級；還沒開始照表的日子是空的。"""
    return _WEEK[day.weekday()] if day >= START else ""


def mines(day: date) -> Mines:
    return _MINES[day.weekday()] if day >= START else _MIDDLE


def nonogram_size(day: date) -> int:
    """這一天的每日一題算哪一種大小。"""
    return 15 if step(day) == "special" else 10


def cards(day: date) -> dict[str, tuple[str, str]]:
    """今日挑戰的五題：遊戲 → (說明, 進度存在哪一格)。說明一樣的日子，難度就一樣。"""
    level = step(day)
    return {"dinner": ("今天誰偷吃了？", "dinner:daily"),
            "xiangqi": ("殘局，三步以內將死", "xiangqi:daily"),
            "sudoku": (SUDOKU[level or "normal"], "sudoku:daily"),
            "nonogram": (NONOGRAM[level or "normal"], f"nonogram:d{nonogram_size(day)}"),
            "minesweeper": (mines(day).words, "minesweeper:daily")}
