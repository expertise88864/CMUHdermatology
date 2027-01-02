"""F6 先勾好的診斷碼，醫師有沒有留著：只在這台電腦記代碼和次數（使用者 2026-12-30 同意）。

不記病歷內容、病人、日期，不上傳，也不會自己改變勾選。用來看哪些代碼常被取消，再決定要不要改規則。
"""
from __future__ import annotations

import logging
import os
import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import TYPE_CHECKING, NamedTuple

from cmuh_common import ui_theme as theme
from cmuh_common.atomic_io import atomic_write_json, safe_load_json_ex
from main_window.page_dialog import PageDialog

if TYPE_CHECKING:
    from main_window.diagnosis_fill import Option

FEWEST = 5              # 先勾不到這麼多次的不列：次數太少看不出什麼
SHOWN = 12


class Kept(NamedTuple):
    code: str
    ticked: int         # 先勾過幾次
    undone: int         # 其中幾次被取消或換成別的代碼


def load(path: str) -> dict[str, tuple[int, int]]:
    return _load(path)[0]


def _load(path: str) -> tuple[dict[str, tuple[int, int]], bool]:
    """第二個：這一刻讀不到（檔案還在，被別的程式鎖住）。"""
    saved, how = safe_load_json_ex(path, {})
    good: dict[str, tuple[int, int]] = {}
    for code, pair in (saved.items() if isinstance(saved, dict) else ()):
        try:
            good[str(code)] = int(pair[0]), int(pair[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    return good, how == "error"


def begin(path: str) -> None:
    """有人按了 F6：先放一個空的。下次開程式看到它，就會先把字典讀進來。"""
    if not os.path.exists(path):
        _save(path, {})


def _save(path: str, counts: dict[str, tuple[int, int]]) -> None:
    try:
        atomic_write_json(path, counts)
    except OSError as wrong:
        logging.warning("[診斷碼] 勾選次數存不起來（不影響帶入）：%s", type(wrong).__name__)


def record(path: str, offered: Sequence[Option], answer: Sequence[Option]) -> None:
    """`offered`：視窗剛打開時的列；`answer`：按「帶入」時的列。前面的順序一樣，醫師自己加的在最後。"""
    counts, locked = _load(path)
    if locked:                      # 存下去會把以前的次數蓋掉：這一次不記
        return
    seen = False
    for first, last in zip(offered, answer, strict=False):
        if first.place is None and first.ticked:
            ticked, undone = counts.get(first.code, (0, 0))
            counts[first.code] = ticked + 1, undone + (not last.ticked or last.code != first.code)
            seen = True
    if seen:
        _save(path, counts)


def often_undone(path: str) -> list[Kept]:
    """常被取消的排前面。"""
    some = [Kept(code, *pair) for code, pair in load(path).items() if pair[0] >= FEWEST]
    return sorted(some, key=lambda one: (-one.undone / one.ticked, -one.ticked, one.code))


class KeptDialog(PageDialog):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, path: str, names: Callable[[Sequence[str]], Sequence[str]]) -> None:
        super().__init__(parent, fonts, "先勾好的診斷碼")
        some, px = often_undone(path), fonts.px
        body, buttons = self._page("先勾好的診斷碼，您有沒有留著", f"只記在這台電腦，只有代碼和次數，沒有病人資料。先勾過 {FEWEST} 次以上的才列，常取消的在前面。")
        if not some:
            ttk.Label(body, text="次數還不夠，用一陣子再來看。", padding=0).pack(anchor="w", pady=(px(14), 0))
        table = ttk.Frame(body)
        table.pack(anchor="w", pady=(px(12), 0))
        shown = some[:SHOWN]
        for line, (one, name) in enumerate(zip(shown, names([one.code for one in shown]), strict=True)):
            for column, words in enumerate((one.code, name, f"先勾 {one.ticked} 次", f"取消 {one.undone} 次")):
                ttk.Label(table, text=words, padding=0, wraplength=px(260) if column == 1 else 0, justify="left").grid(
                    row=line, column=column, sticky="nw" if column < 2 else "ne", padx=(0, px(18)), pady=px(3))
        if len(some) > SHOWN:
            ttk.Label(body, text=f"另外還有 {len(some) - SHOWN} 個。", style="Note.TLabel", padding=0).pack(anchor="w", pady=(px(8), 0))
        self._buttons(buttons, ("關閉", self.destroy, "Primary.TButton"))
        self._appear(parent)
