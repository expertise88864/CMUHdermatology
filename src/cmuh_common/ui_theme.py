"""各程式共用的配色與字型。畫面要用顏色時取這裡的名稱，不要再寫色碼。按鈕等元件的外觀在 `ui_widgets.py`。

使用者 2026-12-22 選定的樣式：左側選單、暖灰底、白色內容、很少的線；只有需要注意的列才上色。
狀態一律同時用顏色和文字表示，不能只靠顏色分辨；每一組文字與底色的對比都在
WCAG AA（4.5:1）以上，由 `tests/test_ui_theme_2026_12_22.py` 檢查。
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any, NamedTuple

TEXT_FAMILY = "Microsoft JhengHei UI"
#: 數字與日期用的字體；沒有時用後面的
NUMBER_FAMILIES = ("Segoe UI", TEXT_FAMILY)
#: Windows 內建的圖示字體（11、10）；都沒有就不畫圖示
ICON_FAMILIES = ("Segoe Fluent Icons", "Segoe MDL2 Assets")

WINDOW = "#F6F5F4"          # 視窗與左側選單的底色
SURFACE = "#FFFFFF"         # 內容底色
INK = "#1F1E1D"             # 主要文字
MUTED = "#6B6762"           # 次要文字
FADED = "#73706B"           # 已結束、休診、不是最新的資料
LINE = "#E3E0DC"            # 區塊之間的線
HAIRLINE = "#EFEDEA"        # 區塊之內的線
SELECTED = "#E9E6E2"        # 選單目前頁、按鈕按下
HOVER = "#F0EEEB"
TODAY = "#234E75"           # 今天：日期的字和上面那條線，和接駁車看板同一個藍色
TODAY_COLUMN = "#F0F6FB"    # 今天那一欄的底色
RULE = "#B9C8D6"            # 日期列下面的線
KEY = "#EFF4F9"             # 最重要的數字後面的底色
LINK = "#2B5F8C"            # 可以按的文字、輸入框的焦點
GOOD = "#2E7D46"            # 熱鍵可用、已打卡


class Tone(NamedTuple):
    """一種狀態的文字色與底色；底色空字串表示不另外上色。"""
    ink: str
    fill: str = ""


STOPPED = Tone("#A8231C", "#FBEBE9")     # 止掛、達門檻
NEAR = Tone("#7D4A00", "#FFF4DD")        # 快到門檻
OFF = Tone(FADED)                        # 休診、已結束
NORMAL = Tone(INK)
DONE = Tone("#1E6B3A", "#E8F3EB")        # 確定完成（掛號成功）
PICKED = Tone(INK, "#D3E3F2")            # 點選或滑鼠指到的醫師

#: 醫師姓名前的小色條，照醫師清單的順序輪流用。亮度與彩度都一樣、只差色相，滿版才不會花（使用者 2026-12-23）；
#: 相鄰兩個的色相離得遠，也避開代表止掛的紅色。
PEOPLE = ("#8BA8C6", "#87B099", "#AA9DC3", "#B2A47D", "#7BAFB2", "#B999B5", "#9DAB86",
          "#7FACBF", "#BF9D82", "#9AA2C8", "#7FB0A6", "#B29BBD", "#A8A780", "#84ABC3")


def paler(colour: str) -> str:
    """和白底混合後的淡色；用在已結束、休診的列。"""
    return "#" + "".join(f"{round(int(colour[i:i + 2], 16) * 0.45 + 255 * 0.55):02X}" for i in (1, 3, 5))


def contrast(ink: str, fill: str) -> float:
    """WCAG 對比值（1～21）。"""
    def luminance(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((luminance(ink), luminance(fill)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def screen_scale(width: int, height: int, dpi: float) -> float:
    """整個畫面要再放大或縮小幾倍；`dpi` 是 Windows 的放大比例（125% 是 1.25）。

    基準是使用者 2026-12-23 看過院內電腦後定的：1920×1080、放大 125% 時縮成 0.9 倍。
    其他螢幕照同樣的比例；字不會比沒放大時的一般大小還小，也不會縮到 0.9 倍以下。
    """
    fits = min(width / dpi / 1707, height / dpi / 960)
    return max(0.9, 1 / dpi, min(1.4, round(fits * 40) / 40))


_windows_scaling: float | None = None       # 放大之前的換算比例（Windows 自己的 100%、125%…）


def fit_screen(window: tk.Misc) -> None:
    """字、按鈕、間距依主螢幕大小一起縮放。每支程式建立任何畫面之前呼叫。

    改的是 Tk 自己的換算比例，所以用點數的字、`px()`、`Fonts` 都會跟著變，不必各自處理。
    這個比例由同一個程式的所有視窗共用，視窗關掉也不還原，所以一律從原本的比例算起，
    重開設定視窗才不會越開越大。
    """
    global _windows_scaling
    root = window.nametowidget(".")
    if getattr(root, "_screen_scale", 0):
        return
    if _windows_scaling is None:
        _windows_scaling = float(root.tk.call("tk", "scaling"))
    dpi = max(1.0, _windows_scaling * 72 / 96)
    scale = screen_scale(root.winfo_screenwidth(), root.winfo_screenheight(), dpi)
    root._screen_scale = scale
    root.tk.call("tk", "scaling", _windows_scaling * scale)


def plain_points(widget: tk.Misc, points: float) -> int:
    """不跟著 `fit_screen` 縮放的字級；給尺寸寫死成像素的小視窗（浮動門診、桌寵）用。"""
    scale = getattr(widget.nametowidget("."), "_screen_scale", 1.0)
    return -max(1, round(points * float(widget.winfo_fpixels("1i")) / 72 / scale))


class Fonts:
    """依螢幕縮放與使用者的字體縮放給字型；同一種只建立一次。

    `size` 是 96 dpi 下的像素。Tk 的字型物件建立一次就要數毫秒，重畫時不可每次新建。
    """

    def __init__(self, widget: tk.Misc, scale: float = 1.0) -> None:
        self._root = widget.nametowidget(".")
        self.factor = max(1.0, float(widget.winfo_fpixels("1i")) / 96.0) * scale
        self._cache: dict[tuple[int, bool, bool], tkfont.Font] = {}
        self._icon: tkfont.Font | None = None
        known = set(tkfont.families(self._root))
        self._number_family = next((f for f in NUMBER_FAMILIES if f in known), TEXT_FAMILY)
        self._icon_family = next((f for f in ICON_FAMILIES if f in known), "")

    def px(self, size: float) -> int:
        return max(1, round(size * self.factor))

    def get(self, size: float, bold: bool = False, number: bool = False) -> tkfont.Font:
        key = (self.px(size), bold, number)
        if key not in self._cache:
            self._cache[key] = tkfont.Font(
                root=self._root, family=self._number_family if number else TEXT_FAMILY,
                size=-key[0], weight="bold" if bold else "normal")
        return self._cache[key]

    def icon(self, size: float) -> tkfont.Font | None:
        """圖示字型；這台電腦沒有時回 None。"""
        if not self._icon_family:
            return None
        if self._icon is None:
            self._icon = tkfont.Font(root=self._root, family=self._icon_family, size=-self.px(size))
        return self._icon


def padding(frame: tk.Misc) -> tuple[int, int, int, int]:
    """ttk 外框四邊的留白：左、上、右、下（只寫一兩個數字時，照 ttk 的規則補齊）。"""
    given = [int(float(str(n))) for n in frame.tk.splitlist(frame.cget("padding"))] or [0]
    left = given[0]
    top = given[1] if len(given) > 1 else left
    return left, top, given[2] if len(given) > 2 else left, given[3] if len(given) > 3 else top


def rounded(canvas: tk.Canvas, x0: float, y0: float, x1: float, y1: float, radius: float, fill: str,
            outline: str = "", tags: Any = ()) -> int:
    """圓角方塊。"""
    r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
    corners = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
               x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return canvas.create_polygon(corners, smooth=True, fill=fill, outline=outline, tags=tags)


def hand(canvas: tk.Canvas, clickable: bool) -> None:
    """可以點的地方游標變成手指。

    設在外框，不設在 Canvas：Canvas 一設定就整張重畫，月曆要 20 毫秒，滑鼠會頓。
    Canvas 自己沒有設游標時，Tk 會用外框的。"""
    cursor, frame = "hand2" if clickable else "", canvas.master
    if str(frame.cget("cursor")) != cursor:
        frame.configure(cursor=cursor)      # type: ignore[call-arg]


def button(parent: tk.Misc, text: str, command: Any) -> ttk.Button:
    """一般按鈕。可用 Tab 移到、空白鍵按下。"""
    return ttk.Button(parent, text=text, command=command, cursor="hand2")
