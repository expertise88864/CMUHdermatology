"""按鈕、輸入框、勾選框、捲軸、下拉選單的共用外觀。

程式啟動時呼叫一次 `install(root, ...)`，之後所有 ttk 元件（含彈出視窗）都是同一個樣子，
個別畫面不必再設定顏色。Windows 內建的 ttk 樣式不能改框線和底色，所以這裡另建一個樣式。

圓角、勾勾、箭頭是依螢幕縮放現算的小圖，不需要圖檔，也不需要 Pillow。算好的存在 `settings` 裡，
下次啟動直接用（`_Drawn`）；程式改過、螢幕縮放不同、檔案壞掉時重算。
"""
from __future__ import annotations

import base64
import functools
import hashlib
import json
import logging
import math
import struct
import tkinter as tk
import zlib
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.atomic_io import atomic_write_json
from cmuh_common.paths import get_conf_path

THEME = "cmuh"
_EDGE = "#D3CFCA"           # 按鈕的框
_FIELD_EDGE = "#8F8A84"     # 可以填字的地方，框要深一點才看得出來
_EDGE_HOVER = "#B5B0AA"
_CHECK_EDGE = "#8F8A84"     # 勾選框較小，框要深一點才看得清楚
_THUMB = "#CFCBC6"
_THUMB_HOVER = "#A8A39D"
_PRIMARY_HOVER, _PRIMARY_DOWN = "#2B5F8C", "#1A3C5A"
_ARROW = theme.MUTED

_Point = tuple[float, float]
#: 到邊界的距離，負的在裡面。同樣的形狀是同一個物件，`_cover` 才認得出來、不必重算
_Shape = Callable[[float, float], float]
_Layer = tuple[_Shape, str]


# ── 小圖 ─────────────────────────────────────────────────────────────
def _png(width: int, height: int, rows: Sequence[bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows), 1)) + chunk(b"IEND", b""))


@functools.lru_cache(maxsize=None)
def _box(width: float, height: float, radius: float, inset: float = 0.0) -> _Shape:
    """圓角方塊。"""
    half_w, half_h, r = width / 2 - inset, height / 2 - inset, max(0.0, radius - inset)

    def distance(x: float, y: float) -> float:
        dx, dy = abs(x - width / 2) - half_w + r, abs(y - height / 2) - half_h + r
        return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - r
    return distance


@functools.lru_cache(maxsize=None)
def _line(points: tuple[_Point, ...], width: float) -> _Shape:
    """折線。"""
    def distance(x: float, y: float) -> float:
        nearest = math.inf
        for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
            nearest = min(nearest, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
        return nearest - width / 2
    return distance


@functools.lru_cache(maxsize=None)
def _moved(shape: _Shape, right: float, down: float, turned: bool = False) -> _Shape:
    """把形狀移到別的位置；`turned` 是轉成橫的。"""
    return (lambda x, y: shape(y - down, x - right)) if turned else (lambda x, y: shape(x - right, y - down))


@functools.lru_cache(maxsize=None)
def _cover(shape: _Shape, width: int, height: int) -> list[list[float]]:
    """每一點被形狀蓋住多少（0 到 1）。同一個形狀常要畫好幾種顏色，所以只算一次。"""
    return [[max(0.0, min(1.0, 0.5 - shape(x + 0.5, y + 0.5))) for x in range(width)] for y in range(height)]


def _paint(width: int, height: int, layers: Sequence[_Layer], wide: int = 0, tall: int = 0) -> bytes:
    """由下往上疊各層。`wide`、`tall` 把正中間那一行、一列重複到這個大小。

    ttk 是用小圖一塊塊鋪滿的，圖太小時一個寬輸入框要鋪幾十次，所以中間先放長。
    邊緣直接和底色混好，不留半透明：Windows 上畫半透明的圖要先讀回螢幕，每個按鈕會多花一毫秒以上。
    """
    paper = [int(theme.SURFACE[i:i + 2], 16) for i in (1, 3, 5)]
    colours = [(_cover(shape, width, height), *(int(colour[i:i + 2], 16) for i in (1, 3, 5))) for shape, colour in layers]
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            r, g, b = map(float, paper)
            for covers, cr, cg, cb in colours:
                cover = covers[y][x]
                if cover:
                    r, g, b = (new * cover + old * (1 - cover) for new, old in ((cr, r), (cg, g), (cb, b)))
            row.append(bytes((round(r), round(g), round(b))))
        row[width // 2:width // 2 + 1] = [row[width // 2]] * max(1, wide - width + 1)
        rows.append(b"".join(row))
    rows[height // 2:height // 2 + 1] = [rows[height // 2]] * max(1, tall - height + 1)
    return _png(max(width, wide), max(height, tall), rows)


class _Drawn:
    """`install` 畫的圖，照順序記著。同一份程式、同一個縮放，第幾張就一定是同一張。"""

    FILE = "cache_widget_pictures.json"

    def __init__(self, factor: float) -> None:
        self._made: list[str] = []
        self._kept: list[str] = []
        self._new, self._mark = False, ""
        try:
            with open(__file__, "rb") as code, open(theme.__file__, "rb") as colours:
                self._mark = f"{hashlib.sha256(code.read() + colours.read()).hexdigest()} {factor}"
            with open(get_conf_path(self.FILE), encoding="utf-8") as file:
                saved = json.load(file)
            if saved["mark"] == self._mark and saved["sum"] == self._sum(saved["pictures"]):
                self._kept = saved["pictures"]
        except (OSError, ValueError, KeyError, TypeError):
            pass                                                # 沒有或不能用：這次重算，再存一份

    @staticmethod
    def _sum(pictures: list[str]) -> str:
        return hashlib.sha256("".join(pictures).encode()).hexdigest()

    def next(self, paint: Callable[[], bytes]) -> bytes:
        at = len(self._made)
        if at < len(self._kept):
            self._made.append(self._kept[at])
        else:
            self._new = True
            self._made.append(base64.b64encode(paint()).decode("ascii"))
        return base64.b64decode(self._made[at])

    def save(self) -> None:
        if not self._new or not self._mark:
            return
        try:
            atomic_write_json(get_conf_path(self.FILE), {"mark": self._mark, "sum": self._sum(self._made), "pictures": self._made}, indent=None)
        except Exception:  # noqa: BLE001 — 存不了只是下次再算一遍
            logging.debug("按鈕的小圖存不起來", exc_info=True)


class _Images:
    """依螢幕縮放畫出各元件要用的圖。Tk 不會保留圖片，所以這個物件要一直留著。"""

    def __init__(self, root: tk.Misc, factor: float) -> None:
        self._root, self._factor = root, factor
        self.drawn: _Drawn | None = None
        self.kept: list[tk.PhotoImage] = []

    def px(self, size: float) -> int:
        return max(1, round(size * self._factor))

    def paint(self, width: int, height: int, layers: Sequence[_Layer], wide: int = 0, tall: int = 0) -> tk.PhotoImage:
        def paint() -> bytes:
            return _paint(width, height, layers, wide, tall)
        image = tk.PhotoImage(master=self._root, data=self.drawn.next(paint) if self.drawn else paint(), format="png")
        self.kept.append(image)
        return image

    def frame(self, fill: str, edge: str, line: float = 1.0, wide: int = 96, tall: int = 40, on: str = "") -> tk.PhotoImage:
        """按鈕、輸入框的圓角框；`on` 是圓角外面的底色。"""
        radius = self.px(6)
        size, line = radius * 2 + 3, line * max(1.0, round(self._factor))
        ground = [(_box(size, size, 0), on)] if on else []
        return self.paint(size, size, [*ground, (_box(size, size, radius), edge), (_box(size, size, radius, line), fill)], wide, tall)

    def mark(self, fill: str, edge: str, tick: str = "", dot: bool = False, on: str = "") -> tk.PhotoImage:
        """勾選框；`dot` 是圓的（單選）。右邊留一點空，和文字隔開。"""
        side, gap = self.px(16), self.px(6)
        radius, line = side / 2 if dot else self.px(4), max(1.0, round(self._factor))
        layers: list[_Layer] = [(_box(side + gap, side, 0), on)] if on else []
        layers += [(_box(side, side, radius), edge), (_box(side, side, radius, line), fill)]
        if tick and dot:
            layers.append((_box(side, side, radius, side * 0.31), tick))
        elif tick:
            points = tuple((side * x, side * y) for x, y in ((0.25, 0.52), (0.43, 0.70), (0.76, 0.32)))
            layers.append((_line(points, 1.7 * self._factor), tick))
        return self.paint(side + gap, side, layers)

    def arrow(self, colour: str, up: bool = False, size: float = 16, height: float = 16, right: bool = False, on: str = "") -> tk.PhotoImage:
        """`on`：畫在這個底色上（圖片沒有透明的部分）。"""
        w, h, reach = self.px(size), self.px(height), 3.6 * self._factor
        lift = reach / 2 * (1 if up else -1)
        points = ((w / 2 - reach, h / 2 + lift), (w / 2, h / 2 - lift), (w / 2 + reach, h / 2 + lift))
        if right:
            points = ((w / 2 - reach / 2, h / 2 - reach), (w / 2 + reach / 2, h / 2), (w / 2 - reach / 2, h / 2 + reach))
        ground = [(_box(w, h, 0), on)] if on else []
        return self.paint(w, h, [*ground, (_line(points, 1.4 * self._factor), colour)])

    def thumb(self, colour: str, upright: bool) -> tk.PhotoImage:
        """捲軸：細長、兩端圓，四周留白。"""
        across, bar = self.px(12), self.px(6)
        shape, offset = _box(bar, bar + 1, bar / 2), (across - bar) / 2
        if upright:
            return self.paint(across, bar + 1, [(_moved(shape, offset, 0), colour)], tall=60)
        return self.paint(bar + 1, across, [(_moved(shape, 0, offset, turned=True), colour)], wide=60)


# ── 樣式 ─────────────────────────────────────────────────────────────
def install(root: tk.Misc, large: int = 10, medium: int = 9, small: int = 8) -> ttk.Style:
    """套用到整個程式；字級是點數。重複呼叫沒有影響。"""
    theme.fit_screen(root)
    style = ttk.Style(root)
    if THEME in style.theme_names():
        style.theme_use(THEME)
        return style
    style.theme_create(THEME, parent="clam")
    style.theme_use(THEME)
    images = _Images(root, max(1.0, root.winfo_fpixels("1i") / 96.0))
    images.drawn = _Drawn(images._factor)
    root.nametowidget(".")._ui_widget_images = images       # 樣式是整個程式共用的，圖不能跟著某個視窗消失
    fonts = [(theme.TEXT_FAMILY, size) for size in (large, medium, small)]
    style.configure(".", background=theme.SURFACE, foreground=theme.INK, font=fonts[1], borderwidth=0,
                    troughcolor=theme.SURFACE, selectbackground=theme.PICKED.fill, selectforeground=theme.INK,
                    insertcolor=theme.INK, focuscolor=theme.LINK)
    style.map(".", foreground=[("disabled", theme.FADED)])
    _labels(style, *fonts)
    _buttons(style, images, fonts[1])
    _marks(style, images)
    _switch(style, images)
    _fields(style, images, fonts[1])
    _bars(style, images)
    _tables(style, fonts[1], theme.Fonts(root).px(max(24, medium * 2 + 6)))
    _classic(root, images, fonts[1])
    images.drawn.save()
    images.drawn = None
    return style


def _labels(style: ttk.Style, large: Any, medium: Any, small: Any) -> None:
    style.configure("TLabel", font=large, padding=2)
    style.configure("Small.TLabel", font=small)
    style.configure("Heading.TLabel", font=(*large, "bold"))
    style.configure("Section.TLabel", font=(theme.TEXT_FAMILY, large[1] + 1, "bold"))       # 一段的標題
    style.configure("Note.TLabel", font=medium, foreground=theme.MUTED)
    style.configure("LazyHint.TLabel", font=medium, foreground=theme.MUTED)
    # 一組設定只用標題和間距分開，不畫框
    style.configure("TLabelframe", borderwidth=0, relief="flat", labeloutside=True, labelmargins=(2, 8, 0, 4))
    style.configure("TLabelframe.Label", font=(*large, "bold"), foreground=theme.INK)


def _buttons(style: ttk.Style, images: _Images, font: Any) -> None:
    """`TButton`、`Primary.TButton`（這一頁最主要的動作）、`Link.TButton`（沒有框）、`Choice.TRadiobutton`（幾選一）。"""
    white, frame = theme.SURFACE, images.frame
    faces: Any
    quiet = (frame(white, _EDGE), ("disabled", frame(theme.WINDOW, theme.LINE)), ("pressed", frame(theme.SELECTED, _EDGE_HOVER)),
             ("focus", "active", frame(theme.WINDOW, theme.LINK)), ("focus", frame(white, theme.LINK)), ("active", frame(theme.WINDOW, _EDGE_HOVER)))
    filled = frame(_PRIMARY_HOVER, _PRIMARY_HOVER)
    primary = (frame(theme.LINK, theme.LINK), ("disabled", frame(theme.WINDOW, theme.LINE)), ("pressed", frame(_PRIMARY_DOWN, _PRIMARY_DOWN)),
               ("focus", "active", frame(_PRIMARY_HOVER, theme.INK)), ("active", filled), ("focus", frame(theme.LINK, theme.INK)))
    plain = (frame(white, white), ("pressed", frame(theme.SELECTED, theme.SELECTED)),
             ("focus", "active", frame(theme.HOVER, theme.LINK)), ("focus", frame(white, theme.LINK)), ("active", frame(theme.HOVER, theme.HOVER)))
    choice = (frame(white, _EDGE), ("focus", "selected", frame(theme.SELECTED, theme.LINK)), ("focus", frame(white, theme.LINK)),
              ("selected", frame(theme.SELECTED, _EDGE_HOVER)), ("active", frame(theme.WINDOW, _EDGE_HOVER)))
    later = (frame(white, _EDGE), ("focus", "selected", frame(theme.LINK, theme.INK)), ("focus", frame(white, theme.LINK)),
             ("selected", frame(theme.LINK, theme.LINK)), ("active", frame(theme.WINDOW, _EDGE_HOVER)))
    side = (frame(white, white), ("focus", "selected", frame(theme.SELECTED, theme.LINK)),
            ("selected", frame(theme.SELECTED, theme.SELECTED)), ("active", frame(theme.HOVER, theme.HOVER)))
    border = images.px(6) + 1
    style.element_create("Field.downarrow", "image", images.arrow(_ARROW, size=20),
                         ("disabled", images.arrow(theme.LINE, size=20)), sticky="")
    for name, faces in (("Quiet", quiet), ("Primary", primary), ("Plain", plain), ("Choice", choice), ("Later", later), ("Side", side)):
        style.element_create(f"{name}.face", "image", *faces, border=border, padding=0, width=border * 2, height=border * 2,
                             sticky="nswe")

    def card(edge: str) -> tk.PhotoImage:
        """卡片常常佔滿整頁，用按鈕那種小圖要鋪上千次，每畫一次多花 20 毫秒。"""
        return frame(white, edge, wide=480, tall=320)

    style.element_create("Card.face", "image", card(theme.LINE), border=border, padding=0,
                         width=border * 2, height=border * 2, sticky="nswe")
    style.layout("Card.TFrame", [("Card.face", {"sticky": "nswe"})])
    style.element_create("Tool.face", "image", card(theme.LINE), ("active", card(theme.LINK)), border=border, padding=0,
                         width=border * 2, height=border * 2, sticky="nswe")
    style.layout("Tool.TFrame", [("Tool.face", {"sticky": "nswe"})])              # 整塊可以點的卡片

    def layout(face: str, kind: str) -> Any:
        return [(f"{face}.face", {"sticky": "nswe", "children": [
            (f"{kind}.padding", {"sticky": "nswe", "children": [(f"{kind}.label", {"sticky": "nswe"})]})]})]

    padding = (images.px(14), images.px(6))
    for name, face in (("TButton", "Quiet"), ("Primary.TButton", "Primary"), ("Link.TButton", "Plain")):
        style.layout(name, layout(face, "Button"))
        style.configure(name, font=font, padding=padding, anchor="center", width=0, foreground=theme.INK)
        style.map(name, foreground=[("disabled", theme.FADED)], background=[])
    style.element_create("Menu.face", "image", *quiet, border=border, padding=(0, 0, images.px(3), 0),
                         width=border * 2, height=border * 2, sticky="nswe")
    style.layout("TMenubutton", [("Menu.face", {"sticky": "nswe", "children": [     # 按了會打開選單
        ("Field.downarrow", {"side": "right", "sticky": ""}),
        ("Menubutton.padding", {"sticky": "nswe", "children": [("Menubutton.label", {"sticky": "nswe"})]})]})])
    style.configure("TMenubutton", font=font, padding=(images.px(14), images.px(6), images.px(2), images.px(6)),
                    foreground=theme.INK)
    style.map("TMenubutton", foreground=[("disabled", theme.FADED)], background=[])
    style.element_create("Pick.arrow", "image", images.arrow(_ARROW, up=True), sticky="")
    style.layout("Pick.TButton", [("Quiet.face", {"sticky": "nswe", "children": [("Button.padding", {"sticky": "nswe", "children": [   # 按了往上打開面板
        ("Pick.arrow", {"side": "right", "sticky": ""}), ("Button.label", {"side": "left", "sticky": "nswe"})]})]})])
    style.configure("Pick.TButton", font=font, anchor="w", padding=(images.px(12), images.px(6), images.px(8), images.px(6)), width=0)
    style.configure("Primary.TButton", foreground=theme.SURFACE)
    style.configure("Link.TButton", foreground=theme.MUTED, padding=(images.px(8), images.px(3)), anchor="w")
    style.map("Link.TButton", foreground=[("active", theme.INK)])
    style.configure("Tall.Link.TButton", padding=(images.px(8), images.px(7)))                     # 一整排的捷徑：高一點才好點
    style.layout("Choice.TRadiobutton", layout("Choice", "Radiobutton"))
    style.configure("Choice.TRadiobutton", font=font, padding=padding, foreground=theme.MUTED)
    style.map("Choice.TRadiobutton", foreground=[("selected", theme.INK), ("active", theme.INK)])
    style.layout("Later.TRadiobutton", layout("Later", "Radiobutton"))       # 選到時要特別醒目：看的不是平常那一份
    style.configure("Later.TRadiobutton", font=font, padding=padding, foreground=theme.MUTED)
    style.map("Later.TRadiobutton", foreground=[("selected", theme.SURFACE), ("active", theme.INK)])
    style.configure("Name.Later.TRadiobutton", foreground=theme.INK)          # 人名：沒選到也要清楚
    for name in ("Choice", "Later"):                                        # 視窗很窄時用的
        style.configure(f"Narrow.{name}.TRadiobutton", padding=(images.px(3), padding[1]))
    style.layout("Side.TRadiobutton", layout("Side", "Radiobutton"))         # 頁內左邊的分類
    style.configure("Side.TRadiobutton", font=font, padding=(images.px(12), images.px(7)), foreground=theme.MUTED)
    style.map("Side.TRadiobutton", foreground=[("selected", theme.INK), ("active", theme.INK)])
    for name, right in (("Shut", True), ("Open", False)):                                     # 可以收合的分類：右邊的箭頭表示開合
        style.element_create(f"{name}.arrow", "image", images.arrow(_ARROW, right=right), ("selected", images.arrow(theme.INK, right=right, on=theme.SELECTED)),
                             ("active", images.arrow(theme.INK, right=right, on=theme.HOVER)), sticky="")
        style.layout(f"{name}.Side.TRadiobutton", [("Side.face", {"sticky": "nswe", "children": [("Radiobutton.padding", {"sticky": "nswe", "children": [
            (f"{name}.arrow", {"side": "right", "sticky": ""}), ("Radiobutton.label", {"side": "left", "sticky": "nswe"})]})]})])
        style.configure(f"{name}.Side.TRadiobutton", padding=(images.px(12), images.px(7), images.px(8), images.px(7)))
    style.configure("Open.Side.TRadiobutton", font=(*font, "bold"), foreground=theme.INK)
    style.configure("Inner.Side.TRadiobutton", padding=(images.px(10), images.px(5)))            # 它下面的次分類


def _marks(style: ttk.Style, images: _Images) -> None:
    for kind, dot in (("Checkbutton", False), ("Radiobutton", True)):
        def mark(fill: str, edge: str, tick: str = "", dot: bool = dot) -> tk.PhotoImage:
            return images.mark(fill, edge, tick, dot)

        style.element_create(
            f"{kind}.mark", "image", mark(theme.SURFACE, _CHECK_EDGE),
            ("disabled", "selected", mark(theme.LINE, theme.LINE, theme.FADED)), ("disabled", mark(theme.WINDOW, theme.LINE)),
            ("selected", "active", mark(_PRIMARY_HOVER, _PRIMARY_HOVER, theme.SURFACE)),
            ("selected", mark(theme.LINK, theme.LINK, theme.SURFACE)),
            ("focus", mark(theme.SURFACE, theme.LINK)), ("active", mark(theme.WINDOW, theme.MUTED)), sticky="")
        style.layout(f"T{kind}", [(f"{kind}.padding", {"sticky": "nswe", "children": [
            (f"{kind}.mark", {"side": "left", "sticky": ""}),
            (f"{kind}.focus", {"side": "left", "sticky": "", "children": [(f"{kind}.label", {"sticky": "nswe"})]})]})])
        style.configure(f"T{kind}", padding=(2, 3), focuscolor=theme.SURFACE)
        style.map(f"T{kind}", background=[], focuscolor=[("focus", theme.LINE)])


def _switch(style: ttk.Style, images: _Images) -> None:
    """`Switch.TCheckbutton`：開關。用在按了就代表「開著／關著」的項目。"""
    def face(track: str, knob: str, on: bool) -> tk.PhotoImage:
        width, height, gap = images.px(34), images.px(20), images.px(3)
        size = height - 2 * gap
        left = width - gap - size if on else gap
        circle = _box(size, size, size / 2)
        return images.paint(width, height, [(_box(width, height, height / 2), track),
                                            (_moved(circle, left, gap), knob)])

    white = theme.SURFACE
    style.element_create(
        "Switch.mark", "image", face(_CHECK_EDGE, white, False),
        ("disabled", "selected", face(theme.LINE, white, True)), ("disabled", face(theme.LINE, white, False)),
        ("selected", "active", face(_PRIMARY_HOVER, white, True)), ("selected", "focus", face(_PRIMARY_HOVER, white, True)),
        ("selected", face(theme.LINK, white, True)), ("focus", face(theme.MUTED, white, False)),
        ("active", face(theme.MUTED, white, False)), sticky="")
    style.layout("Switch.TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Switch.mark", {"side": "left", "sticky": ""}), ("Checkbutton.label", {"side": "left", "sticky": "nswe"})]})])


def _fields(style: ttk.Style, images: _Images, font: Any) -> None:
    frame, border = images.frame, images.px(6) + 1
    style.element_create(
        "Field.face", "image", frame(theme.SURFACE, _FIELD_EDGE), ("disabled", frame(theme.WINDOW, theme.LINE)),
        ("focus", frame(theme.SURFACE, theme.LINK)), ("readonly", "active", frame(theme.WINDOW, theme.MUTED)),
        ("active", frame(theme.SURFACE, theme.MUTED)), border=border, padding=(0, 0, 2, 0), width=border * 2, height=border * 2, sticky="nswe")
    for name, up in (("Spin.uparrow", True), ("Spin.downarrow", False)):
        style.element_create(name, "image", images.arrow(_ARROW, up, 20, 10), ("active", images.arrow(theme.INK, up, 20, 10)),
                             sticky="")

    def inside(kind: str) -> list[Any]:
        return [(f"{kind}.padding", {"sticky": "nswe", "children": [(f"{kind}.textarea", {"sticky": "nswe"})]})]

    style.layout("TEntry", [("Field.face", {"sticky": "nswe", "children": inside("Entry")})])
    style.layout("TCombobox", [("Field.face", {"sticky": "nswe", "children": [
        ("Field.downarrow", {"side": "right", "sticky": "ns"}), *inside("Combobox")]})])
    style.layout("TSpinbox", [("Field.face", {"sticky": "nswe", "children": [
        ("null", {"side": "right", "sticky": "", "children": [
            ("Spin.uparrow", {"side": "top", "sticky": "e"}), ("Spin.downarrow", {"side": "bottom", "sticky": "e"})]}),
        *inside("Spinbox")]})])
    padding = (images.px(8), images.px(5))
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, font=font, padding=padding, foreground=theme.INK)
        style.map(name, foreground=[("disabled", theme.FADED)], selectbackground=[("!focus", theme.SURFACE)])
    style.configure("Tight.TEntry", padding=(images.px(6), images.px(2)))         # 表格裡的小格


def _bars(style: ttk.Style, images: _Images) -> None:
    """捲軸、滑桿、分隔線、進度條。

    Tk 靠名稱最後一段（thumb、trough、slider、uparrow、downarrow）判斷按到哪裡，不可以改名。
    全部看得到時 Tk 會把捲軸設成停用，這時整條不顯示。
    """
    end = images.px(3) + 1
    for name, upright in (("Vertical", True), ("Horizontal", False)):
        side = "ns" if upright else "ew"
        style.element_create(
            f"{name}.Slim.thumb", "image", images.thumb(_THUMB, upright),
            ("disabled", images.thumb(theme.SURFACE, upright)), ("pressed", images.thumb(theme.MUTED, upright)),
            ("active", images.thumb(_THUMB_HOVER, upright)), border=(0, end) if upright else (end, 0),
            **{"height" if upright else "width": images.px(28)}, sticky="nswe")
        layout: Any = [(f"{name}.Scrollbar.trough", {"sticky": side, "children": [
            (f"{name}.Slim.thumb", {"expand": "1", "sticky": "nswe"})]})]
        style.layout(f"{name}.TScrollbar", layout)
        style.map(f"{name}.TScrollbar", background=[])
    style.configure("TScrollbar", troughcolor=theme.SURFACE, bordercolor=theme.SURFACE, borderwidth=0, relief="flat")

    groove, knob = images.px(16), images.px(16)
    style.element_create("Slim.trough", "image", images.paint(
        7, groove, [(lambda x, y: abs(y - groove / 2) - images.px(3) / 2, _EDGE)], wide=96), border=(3, 0), width=images.px(30), sticky="ew")
    style.element_create("Slim.slider", "image", images.paint(knob, knob, [(_box(knob, knob, knob / 2, 1), theme.LINK)]),
                         ("active", images.paint(knob, knob, [(_box(knob, knob, knob / 2), _PRIMARY_HOVER)])), sticky="")
    style.layout("Horizontal.TScale", [("Slim.trough", {"sticky": "ew"}), ("Slim.slider", {"side": "left", "sticky": ""})])

    for name, size in (("Horizontal", (64, 1)), ("Vertical", (1, 64))):
        style.element_create(f"{name}.Hair.line", "image", images.paint(*size, [(lambda _x, _y: -1.0, theme.LINE)]),
                             sticky="ew" if name == "Horizontal" else "ns")
        style.layout(f"{name}.TSeparator", [(f"{name}.Hair.line", {"sticky": "nswe"})])
    style.configure("TProgressbar", background=theme.LINK, troughcolor=theme.HOVER, bordercolor=theme.HOVER,
                    lightcolor=theme.LINK, darkcolor=theme.LINK, thickness=images.px(6))


def _tables(style: ttk.Style, font: Any, row_height: int) -> None:
    style.configure("Treeview", font=font, rowheight=row_height, background=theme.SURFACE, foreground=theme.INK,
                    fieldbackground=theme.SURFACE, bordercolor=theme.LINE, lightcolor=theme.SURFACE, borderwidth=1)
    style.map("Treeview", background=[("selected", theme.PICKED.fill)], foreground=[("selected", theme.INK)])
    style.configure("Treeview.Heading", font=font, foreground=theme.MUTED, background=theme.WINDOW, padding=(4, 5),
                    relief="flat", borderwidth=0)
    style.map("Treeview.Heading", background=[("active", theme.HOVER)])
    style.configure("TNotebook", background=theme.WINDOW, bordercolor=theme.LINE, lightcolor=theme.SURFACE, tabmargins=(8, 6, 8, 0))
    style.configure("TNotebook.Tab", font=font, padding=(12, 5), background=theme.WINDOW, foreground=theme.MUTED,
                    bordercolor=theme.LINE, lightcolor=theme.WINDOW)
    style.map("TNotebook.Tab", background=[("selected", theme.SURFACE), ("active", theme.HOVER)],
              foreground=[("selected", theme.INK)], lightcolor=[("selected", theme.SURFACE)], expand=[("selected", (0, 0, 0, 0))])


def _classic(root: tk.Misc, images: _Images, font: Any) -> None:
    """ttk 沒有的元件：多行文字、清單、右鍵選單。用選項資料庫設定，畫面自己指定的仍然優先。"""
    flat = {"relief": "flat", "borderWidth": 0, "highlightThickness": 1, "highlightBackground": _EDGE,
            "highlightColor": theme.LINK, "background": theme.SURFACE, "foreground": theme.INK,
            "selectBackground": theme.PICKED.fill, "selectForeground": theme.INK, "font": font}
    menu = {"relief": "flat", "borderWidth": 1, "activeBorderWidth": images.px(3), "background": theme.SURFACE,
            "foreground": theme.INK, "activeBackground": theme.SELECTED, "activeForeground": theme.INK,
            "disabledForeground": theme.FADED, "font": font}
    for pattern, options in (("*Text", flat), ("*Listbox", flat | {"borderWidth": images.px(4)}), ("*Menu", menu),
                             ("*TCombobox*Listbox", flat | {"highlightThickness": 0})):
        for option, value in options.items():
            root.option_add(f"{pattern}.{option}", value)
    for kind in ("Toplevel", "Frame", "Label", "Canvas"):
        root.option_add(f"*{kind}.background", theme.SURFACE)
    root.option_add("*Listbox.activeStyle", "none")
    root.option_add("*Text.insertBackground", theme.INK)


def coloured_ground(widget: tk.Misc, name: str, ground: str, quiet: tuple[str, str, str], primary: tuple[str, str, str], ink: str,
                    edge: str = "", *, primary_ink: str = "", ground_ink: str = "", field_ink: str = "") -> None:
    """放在有顏色的底上的元件：`{name}.TButton`、`{name}.Primary.TButton`、
    `{name}.TCombobox`、`{name}.TSpinbox`、`{name}.TCheckbutton`。

    `quiet`、`primary` 是平常、滑鼠移過去、按下去的顏色；`edge` 是一般按鈕的邊，沒給就沒有。
    字的顏色：`ink` 在一般按鈕和欄位上，`primary_ink` 在主要按鈕上，`field_ink` 在白色的欄位上，`ground_ink` 直接在底色上（核取方塊）；沒給就同 `ink`。圖沒有透明的部分，所以每種底色要自己一組。
    """
    style = ttk.Style(widget)
    images = getattr(widget.nametowidget("."), "_ui_widget_images", None)
    if images is None or style.theme_use() != THEME or f"{name}.Quiet.face" in style.element_names():
        return
    border = images.px(6) + 1
    size: Any = {"border": border, "padding": 0, "width": border * 2, "height": border * 2, "sticky": "nswe"}

    def face(kind: str, plain: str, over: str, down: str, line: str = "") -> None:
        style.element_create(f"{name}.{kind}.face", "image", images.frame(plain, line or plain, on=ground),
                             ("pressed", images.frame(down, line or down, on=ground)), ("active", images.frame(over, line or over, on=ground)),
                             ("focus", images.frame(plain, theme.LINK, on=ground)), **size)
    face("Quiet", *quiet, edge)
    face("Primary", *primary)
    face("Field", theme.SURFACE, theme.SURFACE, theme.SURFACE, "" if field_ink else edge)
    for kind, own in (("TButton", "Quiet"), ("Primary.TButton", "Primary"), ("TCombobox", "Field"), ("TSpinbox", "Field")):
        layout: Any = style.layout(kind)
        style.layout(f"{name}.{kind}", [(f"{name}.{own}.face", {"sticky": "nswe", "children": layout[0][1]["children"]})])
        style.configure(f"{name}.{kind}", background=ground, foreground=(primary_ink if own == "Primary" else field_ink if own == "Field" else "") or ink)

    def box(fill: str, line: str, tick: str = "") -> tk.PhotoImage:
        return images.mark(fill, line, tick, on=ground)
    style.element_create(f"{name}.mark", "image", box(theme.SURFACE, _CHECK_EDGE),
                         ("selected", "active", box(_PRIMARY_HOVER, _PRIMARY_HOVER, theme.SURFACE)), ("selected", box(theme.LINK, theme.LINK, theme.SURFACE)),
                         ("focus", box(theme.SURFACE, theme.LINK)), ("active", box(theme.WINDOW, theme.MUTED)), sticky="")
    style.layout(f"{name}.TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        (f"{name}.mark", {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])
    style.configure(f"{name}.TCheckbutton", background=ground, foreground=ground_ink or ink, focuscolor=ground)


def scrolled_text(parent: tk.Misc, **options: Any) -> tk.Text:
    """附捲軸的多行文字。排版（grid、pack）作用在外框，其餘用法和 `tk.Text` 相同。"""
    outer = tk.Frame(parent, background=theme.SURFACE, highlightthickness=1, highlightbackground=_FIELD_EDGE)
    settings: dict[str, Any] = {"padx": 6, "pady": 5, "highlightthickness": 0} | options
    text = tk.Text(outer, **settings)
    bar = ttk.Scrollbar(outer, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    text.pack(side="left", fill="both", expand=True)
    text.bind("<FocusIn>", lambda _e: outer.configure(highlightbackground=theme.LINK), add="+")
    text.bind("<FocusOut>", lambda _e: outer.configure(highlightbackground=_FIELD_EDGE), add="+")
    for name in ("pack", "grid", "place", "pack_forget", "grid_forget", "place_forget", "grid_remove"):
        setattr(text, name, getattr(outer, name))
    return text
