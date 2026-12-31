"""接駁車的路線圖：像捷運圖一樣把院區畫在中間，各院照實際方向排在外圍，距離不照比例。

平常只畫各院到院區邊緣的線（今天沒有車的畫虛線）；選到的那一條才畫出在院區裡經過哪幾棟，看得出要在哪一棟上車。
底圖和路線是圖片（`shuttle_art`），文字由 Canvas 寫。不畫大樓和公車的圖示（使用者 2026-12-24：有圖示更醜）。
方向查自 OpenStreetMap（2026-12-24）：立夫、第一、兒童、眼耳鼻喉在西北邊相鄰，急重症在東南邊約 450 公尺。
"""
from __future__ import annotations

import itertools
import math
import time
import tkinter as tk
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple

from cmuh_common import ui_theme as theme
from cmuh_common.shuttle import Line, Way
from cmuh_common.window_cover import covered
from main_window import shuttle_art as art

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
#: 平常就畫出來的院區道路；其他的只在選到那條路線時才畫，不然太亂
_ROADS = (("立夫醫療", "急重症"), ("急重症", "第一醫療"), ("第一醫療", "眼耳鼻喉"), ("眼耳鼻喉", "立夫醫療"), ("兒童醫院", "急重症"))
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
_LOOK = 0.5                                        # 每半秒看一次整張圖是不是被蓋住；蓋住時圓點先不移


class Sign(NamedTuple):
    """一條路線現在要寫在牌子上的字。"""
    line: Line
    way: Way
    words: str                      # 「4 分」「今天沒車」
    tone: theme.Tone
    urgent: bool                    # 5 分鐘內：分鐘數上色
    at: str = ""                    # 「18:15」；今天沒有車時是空的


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
        self._pictures = art.Pictures(self)
        self._corners: dict[Any, _Point] = {}            # 每張路線圖的左上角放哪裡
        self._signs: Sequence[Sign] = ()
        self._chosen = self._over = ""
        self._boxes: dict[str, tuple[float, float, float, float]] = {}
        self._trip: _Trip | None = None
        self._trip_of, self._since, self._timer = "", 0.0, ""
        self._looked, self._hidden = 0.0, False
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
        """滑鼠指到的路線（在圖上或下面的清單上）。"""
        if key != self._over:
            before, self._over = self._over, key
            theme.hand(self, bool(key))
            self._light()                               # 只換那條線和兩塊牌子，不整張重畫
            for sign in self._signs:
                if sign.line.key in (before, key):
                    self.delete(f"sign-{sign.line.key}")
                    self._sign(sign)

    def key_at(self, x: float, y: float) -> str:
        return next((key for key, (x0, y0, x1, y1) in self._boxes.items() if x0 <= x <= x1 and y0 <= y <= y1), "")

    def _clicked(self, event: tk.Event) -> None:
        key = self.key_at(event.x, event.y)
        for sign in self._signs:
            if sign.line.key == key:
                self._on_pick(sign.line)

    # ── 大小 ─────────────────────────────────────────────────────────
    def _tall(self) -> int:
        """畫布高度；還沒顯示時用原本設定的。"""
        return self.winfo_height() if self.winfo_height() > 1 else int(self.cget("height"))

    def _at(self, point: _Point) -> _Point:
        return point[0] * self.winfo_width() / WIDTH, point[1] * self._tall() / HEIGHT

    def _size(self, value: float) -> float:
        """線的粗細、站點跟著圖縮，矮的或窄的圖才不會擠在一起。"""
        return self._fonts.factor * value * min(1.15, max(0.7, min(self._tall() / self._fonts.px(HEIGHT), self.winfo_width() / self._fonts.px(720))))

    def _path(self, points: Sequence[_Point]) -> list[_Point]:
        flat = _rounded_path([self._at(p) for p in points], self._size(14))
        return list(zip(flat[::2], flat[1::2], strict=True))

    # ── 圖片 ─────────────────────────────────────────────────────────
    def _spot(self, sheet: art.Sheet, key: str, stops: bool, boards: bool) -> None:
        """站點。上車：最大的實心藍點；會停：白底粗藍圈；不停：小的灰點。"""
        at, size = self._at(_CAMPUS[key][0]), self._size
        if stops:
            sheet.ring(at, size(12), "#FFFFFF")
            sheet.ring(at, size(10), theme.LINK if boards else "#FFFFFF", theme.LINK, size(4))
            if boards:
                sheet.ring(at, size(3.5), "#FFFFFF")
        else:
            sheet.ring(at, size(6), "#8A97A4", "#FFFFFF", size(1.5))

    def _ground(self) -> Any:
        """底、路、院區，和沒選到的每一條路線。"""
        size, wide, tall = self._size, self.winfo_width(), self._tall()
        sheet = art.Sheet(wide, tall)
        sheet.box(0, 0, wide, tall, self._fonts.px(10), art.GROUND)
        lines = [(sign, self._path(outside)) for sign in self._signs if (outside := _outside(sign.line, sign.way))]
        for _sign, path in lines:
            sheet.line(path, art.ROAD, size(13))
        (x0, y0), (x1, y1) = self._at(_BOX[:2]), self._at(_BOX[2:])
        sheet.shade(x0, y0 + size(3), x1, y1 + size(3), size(14), size(6), 46)
        sheet.box(x0, y0, x1, y1, size(14), art.CAMPUS)
        for start, end in _ROADS:
            sheet.line(self._path(_inside((start, end))), art.PATH, size(9))
        for sign, path in lines:
            if sign.at:
                sheet.line(path, art.RUNS, size(3.5))
            else:
                sheet.dashes(path, art.OVER_TODAY, size(2.5), size(5), size(7))
        sheet.north((wide - self._fonts.px(20), self._fonts.px(26)), self._fonts.px(9), "#8A97A4")
        for key in _CAMPUS:
            self._spot(sheet, key, False, False)
        return sheet.done(theme.SURFACE)

    def _ribbon(self, points: Sequence[_Point], colour: str, width: float, stops: Sequence[str] = (), boards: str = "") -> tuple[Any, _Point]:
        """一條路線，只畫它經過的那一塊；回傳圖和左上角。"""
        path, size = self._path(points), self._size
        room = size(16)
        left, top = min(x for x, _y in path) - room, min(y for _x, y in path) - room
        sheet = art.Sheet(max(x for x, _y in path) + room - left, max(y for _x, y in path) + room - top, left, top)
        if stops:
            sheet.line(path, "#FFFFFF", size(width + 5))
        sheet.line(path, colour, size(width))
        for key in stops:
            self._spot(sheet, key, True, key == boards)
        return sheet.done(), (left, top)

    def _put_ribbon(self, sign: Sign, points: Sequence[_Point], colour: str, width: float, stops: Sequence[str] = (), boards: str = "") -> None:
        spots: list[_Point] = []

        def make() -> Any:
            picture, at = self._ribbon(points, colour, width, stops, boards)
            spots.append(at)
            return picture

        key = ("line", self.winfo_width(), self._tall(), sign.line.key, sign.way is sign.line.back, colour)
        photo = self._pictures.get(key, make)
        self._corners[key] = at = spots[0] if spots else self._corners[key]
        self.create_image(*at, image=photo, anchor="nw", tags="chosen" if stops else "lit")

    # ── 沿著路線走的圓點（只是好看，不是車子的位置） ───────────────
    # 院內電腦多半關了 Windows 的「動畫效果」，使用者還是要看到它走，所以不看那個設定。
    def _start(self, chosen: Sign) -> None:
        """換路線或換方向才從頭走；重畫時接著原來的地方。"""
        path = self._path(route(chosen.line, chosen.way))
        if chosen.way is chosen.line.back:              # 路線一律從院區畫出去，回程要倒過來走
            path.reverse()
        self._trip = _Trip([n for spot in path for n in spot], 7 if len(route(chosen.line, chosen.way)) > 6 else 5)
        if self._trip_of != (name := f"{chosen.line.key}{chosen.way is chosen.line.back}"):
            self._trip_of, self._since = name, time.monotonic()
        size = self._size(9)
        self.create_image(0, 0, image=self._pictures.get(("dot", size), lambda: art.dot(size)), tags="bus")
        self._place()
        self._run()

    def _place(self) -> None:
        if self._trip:
            self.coords("bus", *self._trip.at(time.monotonic() - self._since))

    def _run(self) -> None:
        if not self._timer and self._trip and self.winfo_viewable():
            self._timer = self.after(int(_LOOK * 1000) if self._unseen() else _FRAME, self._tick)

    def _unseen(self) -> bool:
        """被醫院系統整個蓋住：動了也沒有人看得到。位置照時間算，露出來時會接在該在的地方。"""
        if (now := time.monotonic()) - self._looked >= _LOOK:
            self._looked, self._hidden = now, covered(self)
        return self._hidden

    def _tick(self) -> None:
        self._timer = ""
        self._place()
        self._run()

    def _rest(self) -> None:
        """這一頁沒有顯示時不用動。"""
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""

    # ── 畫 ───────────────────────────────────────────────────────────
    def _draw(self) -> None:
        self.delete("all")
        self._boxes.clear()
        self._trip = None
        if self.winfo_width() < 50:                     # 還沒排好版
            return
        f, wide, tall = self._fonts, self.winfo_width(), self._tall()
        chosen = next((s for s in self._signs if s.line.key == self._chosen), None)
        running = tuple((s.line.key, s.way is s.line.back, bool(s.at)) for s in self._signs)
        self.create_image(0, 0, image=self._pictures.get(("ground", wide, tall, running), self._ground), anchor="nw", tags="ground")
        self._light()
        stops = buildings(chosen.way) if chosen else []
        boards = stops[0] if stops and self._boards_here(chosen) else ""
        if chosen:
            self._put_ribbon(chosen, route(chosen.line, chosen.way), theme.LINK, 6.5, stops, boards)
        size = 15 if wide > f.px(700) else 13           # 窄的時候字小一點，才不會碰到隔壁的站點
        for key, (point, name) in _CAMPUS.items():
            x, y = self._at(point)
            self.create_text(x + self._size(13), y - self._size(18), text=f"{name}上車" if key == boards and name else name, anchor="w",
                             font=f.get(size, bold=key in stops), fill=theme.LINK if key == boards else theme.INK if key in stops else theme.MUTED)
        x0, y1 = self._at((_BOX[0], _BOX[3]))
        self.create_text(x0 + f.px(12), y1 - f.px(14), text="總院院區", anchor="w", font=f.get(13), fill=theme.MUTED)
        if chosen:
            self._start(chosen)
        for sign in self._signs:
            self._sign(sign)
        self.create_text(f.px(12), tall - f.px(13), text="示意圖，不照比例", anchor="w", font=f.get(13), fill=theme.MUTED)
        self.create_text(wide - f.px(20), f.px(42), text="北", font=f.get(13), fill=theme.MUTED)

    def _light(self) -> None:
        """滑鼠指到的那一條路線畫深一點。"""
        self.delete("lit")
        for sign in self._signs:
            if sign.line.key == self._over != self._chosen and (outside := _outside(sign.line, sign.way)) and self.find_withtag("ground"):
                self._put_ribbon(sign, outside, "#5E88AF", 4)
                self.tag_raise("lit", "ground")

    @staticmethod
    def _boards_here(sign: Sign | None) -> bool:
        return sign is not None and (sign.way is sign.line.there or sign.line.key == "main")

    def _sign(self, sign: Sign) -> None:
        """一家醫院的牌子：名稱、還有幾分、幾點開。選到的是藍底，快開的分鐘數上色，今天沒有車的比較淡。"""
        f, key = self._fonts, sign.line.key
        if self.winfo_width() < 50:
            return
        (name, place), tag = _PLACES[key], f"sign-{key}"
        (x, y), on, over, flat = self._at(place), key == self._chosen, key == self._over, key == "main"
        low = self._tall() < f.px(HEIGHT) * 0.82
        title, big, small = f.get(14, bold=on or bool(sign.at)), f.get(15 if low else 16, bold=True), f.get(13, number=True)
        pad, gap = f.px(10), f.px(7)
        clock = sign.at if small.measure(sign.at) and len(sign.words) < 5 else ""
        words = big if sign.at else f.get(13)
        pill = words.measure(sign.words) + (f.px(12) if sign.urgent else 0)
        below = pill + (gap + small.measure(clock) if clock else 0)
        wide = round(title.measure(name) + gap + below if flat else max(title.measure(name), below)) + pad * 2
        tall = f.px(30 if flat else 42 if low else 50)
        x = min(max(x, wide / 2 + f.px(5)), self.winfo_width() - wide / 2 - f.px(5))
        x0, y0 = round(x - wide / 2), round(y - tall / 2)
        self._boxes[key] = (x0, y0, x0 + wide, y0 + tall)
        paper = theme.LINK if on else theme.SURFACE if sign.at else "#F3F6F8"
        edge = theme.LINK if on or over else "" if sign.at else "#D9E0E7"
        lift = f.px(4 if sign.at or on else 0)
        look = ("sign", wide, tall, paper, edge, over, lift)
        photo = self._pictures.get(look, lambda: art.card(wide, tall, f.px(8), paper, edge, 1.6 if over else 1, lift))
        self.create_image(x0 - lift * 2, y0 - lift * 2, image=photo, anchor="nw", tags=tag)
        ink = theme.SURFACE if on else theme.INK if sign.at else theme.MUTED
        left, line = (x0 + pad + title.measure(name) + gap, y) if flat else (round(x - below / 2), y + tall * 0.21)
        if flat:
            self.create_text(x0 + pad, y, text=name, anchor="w", font=title, fill=ink, tags=tag)
        else:
            self.create_text(x, y - tall * 0.23, text=name, font=title, fill=ink, tags=tag)
        colour = ink
        if sign.urgent:
            high, colour = f.px(20), sign.tone.ink
            self.create_image(left, line, anchor="w", tags=tag, image=self._pictures.get(
                ("pill", pill, high, sign.tone.fill), lambda: art.card(pill, high, f.px(6), sign.tone.fill)))
        self.create_text(left + (f.px(6) if sign.urgent else 0), line, text=sign.words, anchor="w", font=words, fill=colour, tags=tag)
        if clock:
            self.create_text(left + pill + gap, line, text=clock, anchor="w", font=small, fill="#D5E3F0" if on else theme.MUTED, tags=tag)
