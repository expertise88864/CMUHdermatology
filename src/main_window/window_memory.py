# -*- coding: utf-8 -*-
"""記住主視窗的大小、位置、是否最大化，以及上次看的那一頁。

主程式開啟後先縮在工作列（使用者 2026-07-08 定案），第一次打開視窗時才套用。存在
`settings/main_window.json`，每台電腦各記各的。原本那個螢幕拔掉、或換了解析度而放不下時，
回到預設：在主螢幕放到最大。
"""
from __future__ import annotations

import logging
import tkinter as tk
from typing import TYPE_CHECKING, Any

from cmuh_common.atomic_io import atomic_write_json
from cmuh_common.config_io import load_json_dict
from cmuh_common.paths import get_conf_path
from cmuh_common.platform_win import (
    MonitorRect,
    get_active_physical_monitors,
    place_tk_window_on_preferred_monitor,
    read_window_place,
    set_window_place,
)
from main_window.sidebar import PAGES

FILENAME = "main_window.json"
#: 比這個小就不套用（多半是存壞了）。字沒有放大時，也是視窗能縮到的最小尺寸
SMALLEST = (640, 400)
#: 休閒模式不記：下次打開主程式不要直接跳到遊戲
_NOT_REMEMBERED = "休閒模式"


def usable_place(saved: dict, monitors: list[MonitorRect]) -> tuple[int, int, int, int] | None:
    """存下來的（左, 上, 右, 下）現在還能不能用：夠大、標題列在某個螢幕裡、整個放得進那個螢幕。"""
    try:
        left, top, right, bottom = (int(v) for v in saved["place"])
    except (KeyError, TypeError, ValueError):
        return None
    width, height = right - left, bottom - top
    if width < SMALLEST[0] or height < SMALLEST[1]:
        return None
    middle = left + width // 2
    for m in monitors:
        if (m.left <= middle < m.left + m.width and m.top - 10 <= top < m.top + m.height - 60
                and width <= m.width + 20 and height <= m.height + 20):
            return left, top, right, bottom
    return None


def smallest_size(factor: float, monitors: list[MonitorRect]) -> tuple[int, int]:
    """再小按鈕、日期和每一列就會擠在一起。字放大 `factor` 倍時跟著變大，但在最小的那個螢幕上，
    也要留位置給視窗的框和工作列。"""
    return (min(round(SMALLEST[0] * factor), *(m.width * 9 // 10 for m in monitors)),
            min(round(SMALLEST[1] * factor), *(m.height * 84 // 100 for m in monitors)))


class WindowMemoryMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    #: 這次開程式之後，使用者打開過視窗沒有；沒有就不要用縮小時的狀態蓋掉上次記的
    _window_opened = False

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _shell_fonts: Any
        notebook: Any
        root: tk.Tk

        def _open_page(self, title: str) -> None: ...

    def _restore_window(self) -> None:
        """第一次打開視窗時呼叫。"""
        self._window_opened = True
        saved = load_json_dict(get_conf_path(FILENAME), {}, merge_defaults=False)
        monitors = get_active_physical_monitors()
        # 讀不到螢幕清單時，照 Tk 說的主螢幕大小
        screens = monitors or [MonitorRect(0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight(), True)]
        self.root.minsize(*smallest_size(self._shell_fonts.factor, screens))
        place = usable_place(saved, monitors)
        if place is None or not set_window_place(self.root, place, bool(saved.get("maximised"))):
            place_tk_window_on_preferred_monitor(self.root)
        page = saved.get("page")
        if page != _NOT_REMEMBERED and page in [p.title for p in PAGES]:
            self._open_page(str(page))

    def _remember_window(self) -> None:
        """縮小或關閉時呼叫。存不進去只記錄，不影響關閉。"""
        if not self._window_opened:
            return
        try:
            found = read_window_place(self.root)
            if found is None:
                return
            place, maximised = found
            page = self.notebook.tab(self.notebook.select(), "text")
            now = {"place": list(place), "maximised": maximised, "page": "總覽" if page == _NOT_REMEMBERED else page}
            path = get_conf_path(FILENAME)
            if load_json_dict(path, {}, merge_defaults=False) != now:
                atomic_write_json(path, now)
        except Exception:
            logging.debug("[視窗] 沒有記住大小和位置", exc_info=True)
