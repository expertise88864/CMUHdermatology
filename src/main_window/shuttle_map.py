"""接駁車的路線圖：像捷運圖一樣把院區畫在中間，各院照實際方向排在外圍，距離不照比例。

平常只畫各院到院區邊緣的淡線；選到的那一條才畫出在院區裡經過哪幾棟，看得出要在哪一棟上車。
方向查自 OpenStreetMap（2026-12-24）：立夫、第一、兒童、眼耳鼻喉在西北邊相鄰，急重症在東南邊約 450 公尺。
"""
from __future__ import annotations

import ctypes
import itertools
import math
import time
import tkinter as tk
from collections.abc import Callable, Sequence
from typing import NamedTuple

from cmuh_common import ui_theme as theme
from cmuh_common.shuttle import Line, Way

WIDTH, HEIGHT = 600, 400                            # 下面座標用的畫布大小，畫的時候照實際寬度放大
_Point = tuple[float, float]
#: 院區各棟在圖上的位置和名稱（一律寫在右上方，直線和橫線都不會壓到）；鍵是站名開頭
_CAMPUS: dict[str, tuple[_Point, str]] = {
    "第一醫療": ((280, 150), "第一醫療"),
    "眼耳鼻喉": ((190, 216), "眼耳鼻喉"),
    "立夫醫療": ((280, 216), "立夫"),
    "兒童醫院": ((366, 216), "兒童醫院"),
    "急重症": ((400, 270), ""),                       # 名稱寫在下面那塊牌子上
}
_BOX = (156, 104, 444, 330)
#: 院區裡兩棟之間怎麼走：只走直線、橫線和斜 45 度，避開各棟的名稱
_INSIDE: dict[tuple[str, str], tuple[_Point, ...]] = {
    ("立夫醫療", "急重症"): ((334, 270),),
    ("急重症", "第一醫療"): ((344, 270), (344, 198), (296, 150)),
    ("第一醫療", "眼耳鼻喉"): ((190, 150),),
    ("眼耳鼻喉", "立夫醫療"): (),
    ("急重症", "眼耳鼻喉"): ((222, 270), (190, 238)),
    ("眼耳鼻喉", "兒童醫院"): ((214, 240), (342, 240)),
    ("兒童醫院", "急重症"): ((400, 250),),
}
#: 各院：名稱、牌子放哪裡
_PLACES: dict[str, tuple[str, _Point]] = {
    "main": ("急重症中心", (344, 303)),
    "city": ("市立醫院", (534, 150)),
    "research": ("水湳質子", (72, 74)),
    "east": ("東區分院", (534, 232)),
    "asia": ("亞大醫院", (534, 336)),
    "huisheng": ("惠盛（豐原）", (280, 36)),
    "huihe": ("惠和（草屯）", (280, 366)),
    "peide": ("培德醫院", (72, 150)),
}
#: 從院區裡的哪一棟出去：先是院區邊緣那一點，再來是外面的轉角
_EXITS: dict[tuple[str, str], tuple[_Point, ...]] = {
    ("city", "第一醫療"): ((444, 150),),
    ("research", "兒童醫院"): ((366, 104), (366, 74)),
    ("research", "眼耳鼻喉"): ((190, 104), (190, 74)),
    ("east", "兒童醫院"): ((444, 216), (454, 216), (470, 232)),
    ("east", "急重症"): ((444, 270), (454, 270), (470, 254), (470, 232)),
    ("asia", "第一醫療"): ((444, 150), (468, 150), (468, 336)),
    ("asia", "急重症"): ((444, 270), (468, 270), (468, 336)),
    ("huisheng", "第一醫療"): ((280, 104),),
    ("huihe", "第一醫療"): ((156, 150), (142, 150), (142, 366)),
    ("peide", "第一醫療"): ((156, 150),),
}
_FRAME, _REST = 40, 0.8                            # 圓點每 40 毫秒移一次；到站停 0.8 秒
_QUIET, _EMPTY = "#D8D4CE", "#8C867F"               # 沒選到的路線；這條路線不停的那幾棟


class Sign(NamedTuple):
    """一條路線現在要寫在牌子上的字。"""
    line: Line
    way: Way
    words: str                      # 「4 分」「今天沒車」
    tone: theme.Tone
    urgent: bool                    # 5 分鐘內：整塊牌子上色


def buildings(way: Way) -> list[str]:
    """這個方向在院區裡依序停哪幾棟。"""
    return [key for stop in way.stops for key in _CAMPUS if stop.startswith(key)]


def _inside(stops: Sequence[str]) -> list[_Point]:
    """院區裡依序經過這幾棟的折線。"""
    path = [_CAMPUS[stops[0]][0]]
    for pair in itertools.pairwise(stops):
        path += _INSIDE[pair] if pair in _INSIDE else tuple(reversed(_INSIDE[pair[1], pair[0]]))
        path.append(_CAMPUS[pair[1]][0])
    return path


def _outside(line: Line, way: Way) -> tuple[_Point, ...]:
    """從院區邊緣到那家醫院的牌子；急重症就在院區裡，沒有這一段。"""
    if line.key == "main":
        return ()
    stops = buildings(way)
    return (*_EXITS[line.key, stops[-1] if way is line.there else stops[0]], _PLACES[line.key][1])


def route(line: Line, way: Way) -> list[_Point]:
    """整條路線的折線，從院區裡畫到那家醫院。"""
    stops = buildings(way)
    return [*_inside(stops if way is line.there else stops[::-1]), *_outside(line, way)]


def _rounded_path(points: Sequence[_Point], radius: float) -> list[float]:
    """折線的轉角改成圓弧。"""
    path: list[float] = [*points[0]]
    for before, corner, after in zip(points, points[1:], points[2:], strict=False):
        ends = []
        for other in (before, after):
            far = max(abs(other[0] - corner[0]) + abs(other[1] - corner[1]), 1e-6)
            part = min(radius / far, 0.5)
            ends.append((corner[0] + (other[0] - corner[0]) * part, corner[1] + (other[1] - corner[1]) * part))
        for step in range(7):
            t = step / 6
            path += [(1 - t) ** 2 * ends[0][n] + 2 * t * (1 - t) * corner[n] + t * t * ends[1][n] for n in (0, 1)]
    return [*path, *points[-1]]


def _animated() -> bool:
    """Windows 的「動畫效果」有沒有開；讀不到就當作有開。"""
    on = ctypes.c_int(1)
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)     # SPI_GETCLIENTAREAANIMATION
    except (AttributeError, OSError):
        return True
    return bool(on.value)


class _Trip:
    """圓點沿著路線走一趟：慢慢起步、慢慢停下，到了停一下再從頭開始。"""

    def __init__(self, path: Sequence[float], seconds: float) -> None:
        self._points = list(zip(path[::2], path[1::2], strict=True))
        self._far = [0.0, *itertools.accumulate(math.dist(a, b) for a, b in itertools.pairwise(self._points))]
        self._seconds = seconds

    def at(self, elapsed: float) -> _Point:
        part = min(elapsed % (self._seconds + _REST) / self._seconds, 1.0)
        gone = part * part * (3 - 2 * part) * self._far[-1]
        n = max(1, next((n for n, far in enumerate(self._far) if far >= gone), len(self._far) - 1))
        (x0, y0), (x1, y1), step = self._points[n - 1], self._points[n], self._far[n] - self._far[n - 1]
        share = (gone - self._far[n - 1]) / step if step else 0.0
        return x0 + (x1 - x0) * share, y0 + (y1 - y0) * share


class RouteMap(tk.Canvas):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_pick: Callable[[Line], None], on_point: Callable[[str], None]) -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=0, borderwidth=0, width=10, height=fonts.px(HEIGHT))
        self._fonts, self._on_pick, self._on_point = fonts, on_pick, on_point
        self._signs: Sequence[Sign] = ()
        self._chosen = self._over = ""
        self._boxes: dict[str, tuple[float, float, float, float]] = {}
        self._trip: _Trip | None = None
        self._trip_of, self._since, self._timer, self._moving = "", 0.0, "", _animated()
        self.bind("<Map>", lambda _e: self._run())
        self.bind("<Unmap>", lambda _e: self._rest())
        self.bind("<Destroy>", lambda _e: self._rest())
        self.bind("<Motion>", lambda e: self._on_point(self.key_at(e.x, e.y)))
        self.bind("<Leave>", lambda _e: self._on_point(""))
        self.bind("<Button-1>", self._clicked)

    def show(self, signs: Sequence[Sign], chosen: str) -> None:
        self._signs, self._chosen = signs, chosen
        self._draw()

    def point(self, key: str) -> None:
        """滑鼠指到的路線（在圖上或右邊的清單上）。"""
        if key != self._over:
            self._over = key
            theme.hand(self, bool(key))
            self._draw()

    def key_at(self, x: float, y: float) -> str:
        return next((key for key, (x0, y0, x1, y1) in self._boxes.items() if x0 <= x <= x1 and y0 <= y <= y1), "")

    def _clicked(self, event: tk.Event) -> None:
        key = self.key_at(event.x, event.y)
        for sign in self._signs:
            if sign.line.key == key:
                self._on_pick(sign.line)

    # ── 畫 ───────────────────────────────────────────────────────────
    def _at(self, point: _Point) -> _Point:
        return point[0] * self.winfo_width() / WIDTH, point[1] * self._fonts.px(HEIGHT) / HEIGHT

    def _track(self, points: Sequence[_Point], colour: str, width: float) -> None:
        self.create_line(*_rounded_path([self._at(p) for p in points], self._fonts.px(14)), fill=colour, width=self._fonts.px(width),
                         capstyle="round", joinstyle="round")

    # ── 沿著路線走的圓點（只是好看，不是車子的位置） ─────────────────
    def _start(self, chosen: Sign) -> None:
        """換路線或換方向才從頭走；重畫時接著原來的地方。"""
        points = [self._at(p) for p in route(chosen.line, chosen.way)]
        if chosen.way is chosen.line.back:              # 路線一律從院區畫出去，回程要倒過來走
            points.reverse()
        self._trip = _Trip(_rounded_path(points, self._fonts.px(14)), 6 if len(points) > 6 else 4)
        if self._trip_of != (name := f"{chosen.line.key}{chosen.way is chosen.line.back}"):
            self._trip_of, self._since = name, time.monotonic()
        self.create_oval(0, 0, 0, 0, fill=theme.SURFACE, outline=theme.LINK, width=self._fonts.px(2), tags="bus")
        self._place()
        self._run()

    def _place(self) -> None:
        if self._trip:
            (x, y), r = self._trip.at(time.monotonic() - self._since), self._fonts.px(6)
            self.coords("bus", x - r, y - r, x + r, y + r)

    def _run(self) -> None:
        if not self._timer and self._trip and self.winfo_viewable():
            self._timer = self.after(_FRAME, self._tick)

    def _tick(self) -> None:
        self._timer = ""
        self._place()
        self._run()

    def _rest(self) -> None:
        """這一頁沒有顯示時不用動。"""
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""

    def _draw(self) -> None:
        self.delete("all")
        self._boxes.clear()
        self._trip = None
        f, chosen = self._fonts, next((s for s in self._signs if s.line.key == self._chosen), None)
        x0, y0 = self._at(_BOX[:2])
        x1, y1 = self._at(_BOX[2:])
        theme.rounded(self, x0, y0, x1, y1, f.px(12), theme.WINDOW)
        self.create_text(x0 + f.px(12), y1 - f.px(16), text="總院院區", anchor="w", font=f.get(13), fill=theme.MUTED)
        for lit in (False, True):                       # 指到的那一條後畫，才不會被別條蓋住
            for sign in self._signs:
                if sign is not chosen and (outside := _outside(sign.line, sign.way)) and (sign.line.key == self._over) == lit:
                    self._track(outside, theme.MUTED if lit else _QUIET, 3)
        stops = buildings(chosen.way) if chosen else []
        if chosen:
            self._track(route(chosen.line, chosen.way), theme.LINK, 5)
            if self._moving:
                self._start(chosen)
        for key, (point, name) in _CAMPUS.items():
            self._building(self._at(point), name, key in stops, key == stops[:1][0] and self._boards_here(chosen) if stops else False)
        for sign in self._signs:
            self._sign(sign)
        self.create_text(f.px(4), f.px(HEIGHT) - f.px(9), text="示意圖，不照比例", anchor="w", font=f.get(13), fill=theme.MUTED)

    @staticmethod
    def _boards_here(sign: Sign | None) -> bool:
        return sign is not None and (sign.way is sign.line.there or sign.line.key == "main")

    def _building(self, at: _Point, name: str, stops: bool, boards: bool) -> None:
        f, (x, y) = self._fonts, at
        # 上車：最大的實心藍點；會停：白底粗藍圈；不停：實心灰點。院內螢幕偏白，細的空心圈看不見
        r, edge = (f.px(11), 1) if boards else (f.px(8), f.px(4)) if stops else (f.px(7), 1)
        self.create_oval(x - r, y - r, x + r, y + r, width=edge, outline=theme.LINK if stops else _EMPTY,
                         fill=theme.LINK if boards else theme.SURFACE if stops else _EMPTY)
        self.create_text(x + f.px(13), y - f.px(18), text=f"{name}上車" if boards and name else name, anchor="w", font=f.get(15, bold=stops),
                         fill=theme.LINK if boards else theme.INK if stops else theme.MUTED)

    def _sign(self, sign: Sign) -> None:
        f, key = self._fonts, sign.line.key
        name, place = _PLACES[key]
        (x, y), on, over = self._at(place), key == self._chosen, key == self._over
        title, big = f.get(14, bold=on), f.get(15, bold=True)
        ink, paper = (sign.tone.ink, sign.tone.fill) if sign.urgent else (theme.INK, theme.HOVER if over else theme.SURFACE)
        flat = key == "main"                            # 在院區裡：一行，寫在急重症那一站下面
        wide = title.measure(name) + big.measure(sign.words) + f.px(34) if flat else max(title.measure(name), big.measure(sign.words), f.px(64)) + f.px(24)
        tall = f.px(30 if flat else 52)
        box = self._boxes[key] = (x - wide / 2, y - tall / 2, x + wide / 2, y + tall / 2)
        edge = f.px(2) if on else 1
        theme.rounded(self, *box, f.px(9), theme.LINK if on or over else paper if sign.urgent else _QUIET)
        theme.rounded(self, box[0] + edge, box[1] + edge, box[2] - edge, box[3] - edge, f.px(8), paper)
        if flat:
            self.create_text(box[0] + f.px(12), y, text=name, anchor="w", font=title, fill=ink)
            self.create_text(box[2] - f.px(12), y, text=sign.words, anchor="e", font=big, fill=sign.tone.ink)
        else:
            self.create_text(x, y - f.px(11), text=name, font=title, fill=ink)
            self.create_text(x, y + f.px(11), text=sign.words, font=big, fill=sign.tone.ink)
