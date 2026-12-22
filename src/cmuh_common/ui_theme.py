# -*- coding: utf-8 -*-
"""各程式共用的配色與字型。畫面要用顏色時取這裡的名稱，不要再寫色碼。

設計方向是「診間看板」：白底、細線、大號數字，只有需要注意的列才上色。
狀態一律同時用顏色和文字表示，不能只靠顏色分辨；每一組文字與底色的對比都在
WCAG AA（4.5:1）以上，由 `tests/test_ui_theme_2026_12_22.py` 檢查。
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from typing import Any, NamedTuple

TEXT_FAMILY = "Microsoft JhengHei UI"
#: Windows 10 以後內建、字寬固定的看板字體；沒有時依序改用後面的字型。
NUMBER_FAMILIES = ("Bahnschrift", "Segoe UI", TEXT_FAMILY)

WINDOW = "#EDF1F2"          # 視窗底色
SURFACE = "#FFFFFF"         # 內容底色
SURFACE_PAST = "#F4F6F7"    # 已經過去的日期
INK = "#14242C"             # 主要文字
MUTED = "#53656E"           # 次要文字
FADED = "#5F6F76"           # 已結束、休診
LINE = "#D3DCDF"            # 區塊之間的線
HAIRLINE = "#E6ECEE"        # 區塊之內的線
BRAND = "#0A5A78"           # 今天、選取中、可以按的文字
ON_BRAND = "#FFFFFF"
BOARD = "#12222A"           # 看板亮著（資料是即時的）
BOARD_OFF = "#EFF3F4"       # 看板沒亮
LAMP = "#FFD27A"            # 看板上的號碼
ON_BOARD_MUTED = "#9FB4BD"
MORNING = "#A34A00"
AFTERNOON = "#0B6390"
EVENING = "#4B4F9A"


class Tone(NamedTuple):
    """一種狀態的文字色與底色；底色空字串表示不另外上色。"""
    ink: str
    fill: str = ""


STOPPED = Tone("#A61B1B", "#FBE6E3")     # 止掛、達門檻
NEAR = Tone("#7A4300", "#FFEFD2")        # 快到門檻
OFF = Tone(FADED)                        # 休診、已結束
NORMAL = Tone(INK)

SESSION_INK = {"上午": MORNING, "下午": AFTERNOON, "晚上": EVENING}


def contrast(ink: str, fill: str) -> float:
    """WCAG 對比值（1～21）。"""
    def luminance(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((luminance(ink), luminance(fill)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Fonts:
    """依螢幕縮放與使用者的字體縮放給字型；同一種只建立一次。

    `size` 是 96 dpi 下的像素。Tk 的字型物件建立一次就要數毫秒，重畫時不可每次新建。
    """

    def __init__(self, widget: tk.Misc, scale: float = 1.0) -> None:
        self._root = widget.nametowidget(".")
        self.factor = max(1.0, float(widget.winfo_fpixels("1i")) / 96.0) * scale
        self._cache: dict[tuple[int, bool, bool], tkfont.Font] = {}
        known = set(tkfont.families(self._root))
        self._number_family = next((f for f in NUMBER_FAMILIES if f in known), TEXT_FAMILY)

    def px(self, size: float) -> int:
        return max(1, round(size * self.factor))

    def get(self, size: float, bold: bool = False, number: bool = False) -> tkfont.Font:
        key = (self.px(size), bold, number)
        if key not in self._cache:
            self._cache[key] = tkfont.Font(
                root=self._root, family=self._number_family if number else TEXT_FAMILY,
                size=-key[0], weight="bold" if bold else "normal")
        return self._cache[key]


def button(parent: tk.Misc, text: str, command: Any, fonts: Fonts, *, primary: bool = False) -> tk.Button:
    """平面按鈕。一個畫面最多一顆 `primary`。可用 Tab 移到、空白鍵按下。"""
    ink, fill, press = ((ON_BRAND, BRAND, "#084A63") if primary else (BRAND, SURFACE, WINDOW))
    return tk.Button(parent, text=text, command=command, font=fonts.get(13, primary), relief="flat", borderwidth=0,
                     foreground=ink, background=fill, activeforeground=ink, activebackground=press,
                     padx=fonts.px(14), pady=fonts.px(4), cursor="hand2", takefocus=True,
                     highlightthickness=1, highlightbackground=fill if primary else LINE, highlightcolor=INK)
