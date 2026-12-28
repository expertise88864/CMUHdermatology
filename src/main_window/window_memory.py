# -*- coding: utf-8 -*-
"""記住主視窗的大小、位置和是否最大化。打開程式一律先看總覽的本週（使用者 2026-12-25）。

主程式開啟後先縮在工作列（使用者 2026-07-08 定案），第一次打開視窗時才套用。存在
`settings/main_window.json`，每台電腦各記各的。原本那個螢幕拔掉、或換了解析度而放不下時，
回到預設：在主螢幕放到最大。

縮在工作列時先照上次的大小把畫面排好、畫好（`_lay_out_hidden`，使用者 2026-12-28「速度」）：以前全部等到
點下去才做，而且月曆會先用錯的寬度畫一次。猜錯大小也沒關係，打開時照實際的再畫一次，和以前一樣。
"""
from __future__ import annotations

import logging
import time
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

FILENAME = "main_window.json"
#: 比這個小就不套用（多半是存壞了）。字沒有放大時，也是視窗能縮到的最小尺寸
SMALLEST = (640, 400)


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


def _make_windows(part: tk.Misc) -> None:
    """還沒顯示過的元件沒有真正的視窗，收不到「大小變了」，就不會先畫。"""
    part.winfo_id()
    for child in part.winfo_children():
        if not isinstance(child, (tk.Toplevel, tk.Menu)):
            _make_windows(child)


class WindowMemoryMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    #: 這次開程式之後，使用者打開過視窗沒有；沒有就不要用縮小時的狀態蓋掉上次記的
    _window_opened = False

    #: 視窗裡面的寬和高，大小改變時記下（`_on_window_resized`）；縮小以後已經量不到
    _inside: tuple[int, int] | tuple[()] = ()
    _hidden_layout: tuple[tuple[Any, dict[str, Any]], ...] = ()

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _shell_fonts: Any
        notebook: Any
        root: tk.Tk
        sidebar: Any

        def _open_page(self, title: str) -> None: ...

    def _lay_out_hidden(self) -> None:
        """縮在工作列時呼叫：視窗還沒有真正的大小，先把左右兩塊擺成上次的大小，裡面就會排好、畫好。"""
        if self._window_opened or self._hidden_layout:
            return
        try:
            width, height = (int(v) for v in load_json_dict(get_conf_path(FILENAME), {}, merge_defaults=False)["inside"])
        except (KeyError, TypeError, ValueError):
            return                               # 第一次用，不知道會多大
        if width < SMALLEST[0] or height < SMALLEST[1]:
            return
        side, content = self.sidebar, self.notebook.master
        self._hidden_layout = tuple((part, part.grid_info()) for part in (side, content))
        for part in (side, content):
            _make_windows(part)
        room, edge = side.winfo_reqwidth(), self._shell_fonts.px(6)
        side.place(x=0, y=0, width=room, height=height)
        content.place(x=room, y=edge, width=width - room - edge, height=height - 2 * edge)

    def _back_to_grid(self) -> None:
        for part, where in self._hidden_layout:
            part.place_forget()
            part.grid(**{k: v for k, v in where.items() if k != "in"})
        self._hidden_layout = ()

    def _restore_window(self) -> None:
        """第一次打開視窗時呼叫。"""
        start = time.perf_counter()
        self.root.after_idle(lambda: logging.info("[速度] 第一次打開視窗 %d 毫秒", (time.perf_counter() - start) * 1000))
        self._window_opened = True
        saved = load_json_dict(get_conf_path(FILENAME), {}, merge_defaults=False)
        monitors = get_active_physical_monitors()
        # 讀不到螢幕清單時，照 Tk 說的主螢幕大小
        screens = monitors or [MonitorRect(0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight(), True)]
        self.root.minsize(*smallest_size(self._shell_fonts.factor, screens))
        place = usable_place(saved, monitors)
        if place is None or not set_window_place(self.root, place, bool(saved.get("maximised"))):
            place_tk_window_on_preferred_monitor(self.root)
        self._back_to_grid()
        self._open_page("總覽")                 # 已經在總覽時會回到本週

    def _remember_window(self) -> None:
        """縮小或關閉時呼叫。存不進去只記錄，不影響關閉。"""
        if not self._window_opened:
            return
        try:
            found = read_window_place(self.root)
            if found is None:
                return
            place, maximised = found
            now = {"place": list(place), "maximised": maximised}
            path = get_conf_path(FILENAME)
            if self._inside:
                now["inside"] = list(self._inside)
            if load_json_dict(path, {}, merge_defaults=False) != now:
                atomic_write_json(path, now)
        except Exception:
            logging.debug("[視窗] 沒有記住大小和位置", exc_info=True)
