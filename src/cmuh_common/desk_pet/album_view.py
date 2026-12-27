"""相簿翻開的樣子：左右兩頁米色的紙，照片用四個角貼起來，下面寫哪一天、什麼事（使用者 2026-12-27）。

從第一張排到最新的一張，打開就翻到最後一頁；按左右鍵、滾輪或下面的箭頭翻頁，點照片在左邊放大看。
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any, NamedTuple

from .. import ui_theme as theme
from . import album, showcase

_PAPER, _SEAM, _EDGE, _CORNER, _INK, _SOFT = "#F6EFE0", "#E4D8C0", "#CDBE9F", "#B9A27C", "#4A382C", "#8A7762"
ACROSS = 2                                                  # 一頁橫的幾張；直的看視窗多高


class Slot(NamedTuple):
    key: str
    x: int                                                  # 照片的左上角
    y: int


class AlbumBook(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, pick: Callable[[str], None]) -> None:
        super().__init__(parent)
        self._fonts, self._pick = fonts, pick
        self._rows: Sequence[dict] = ()
        self._soon = self._chosen = ""
        self._photos: list[Any] = []
        self._page = 0                                      # 左邊那一頁是第幾頁（雙數）
        self.slots: list[Slot] = []
        self._k = max(1, fonts.px(3))
        self._down = 2
        self.canvas = tk.Canvas(self, highlightthickness=0, width=10, height=10, background=theme.SURFACE, takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        foot = ttk.Frame(self)
        foot.pack(fill="x", pady=(fonts.px(8), 0))
        self.back = ttk.Button(foot, text="上一頁", command=lambda: self.turn(-1))
        self.back.pack(side="left")
        self.on = ttk.Button(foot, text="下一頁", command=lambda: self.turn(1))
        self.on.pack(side="right")
        self.where = ttk.Label(foot, font=fonts.get(13), foreground=theme.MUTED, padding=0, anchor="center")
        self.where.pack(fill="x", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        self.canvas.bind("<ButtonRelease-1>", lambda e: self._clicked(e.x, e.y))
        self.canvas.bind("<Motion>", lambda e: theme.hand(self.canvas, bool(self.at(e.x, e.y))))
        self.canvas.bind("<MouseWheel>", lambda e: self.turn(-1 if e.delta > 0 else 1))
        for key, way in (("<Left>", -1), ("<Right>", 1), ("<Prior>", -1), ("<Next>", 1)):
            self.canvas.bind(key, lambda _e, w=way: self.turn(w))

    def fill(self, rows: Sequence[dict], chosen: str, soon: str) -> None:
        """`rows` 由舊到新。換了要看的那一張就翻到那一頁。"""
        turned = chosen != self._chosen or len(rows) != len(self._rows)
        self._rows, self._chosen, self._soon = rows, chosen, soon
        if turned:
            self._open()
        self._draw()

    @property
    def per_page(self) -> int:
        return ACROSS * self._down

    def _open(self) -> None:
        """翻到現在看的那一張。"""
        n = next((n for n, row in enumerate(self._rows) if row["key"] == self._chosen), len(self._rows) - 1)
        self._page = max(0, n) // self.per_page // 2 * 2

    @property
    def pages(self) -> int:
        """一共幾頁：最新一張後面留一格給下一張。"""
        count = len(self._rows) // self.per_page + 1
        return count + count % 2

    def turn(self, way: int) -> str:
        page = self._page + way * 2
        if 0 <= page < self.pages:
            self._page = page
            self._draw()
        return "break"

    def at(self, x: float, y: float) -> str:
        wide, tall = showcase.WIDE * self._k, showcase.TALL * self._k
        return next((s.key for s in self.slots if s.x <= x < s.x + wide and s.y <= y < s.y + tall), "")

    def _clicked(self, x: float, y: float) -> None:
        self.canvas.focus_set()
        if key := self.at(x, y):
            self._pick(key)

    def _draw(self) -> None:
        from PIL import Image, ImageTk
        cv, fonts, k = self.canvas, self._fonts, self._k
        wide, tall = cv.winfo_width(), cv.winfo_height()
        if wide < 50:
            return
        cv.delete("all")
        self._photos, self.slots = [], []
        px = fonts.px
        middle, foot = wide // 2, tall - px(6)
        w, h = showcase.WIDE * k, showcase.TALL * k
        if (down := max(1, (foot - px(40)) // (h + px(38)))) != self._down:
            self._down = down
            self._open()
        each = self.per_page
        theme.rounded(cv, px(3), px(5), wide - px(3), tall - 1, px(8), "#D9CCB2")                # 底下還有好幾頁
        theme.rounded(cv, 1, 1, wide - 1, foot, px(8), _PAPER, _EDGE)
        for n, colour in enumerate(("#EFE6D3", "#E9DEC8", _SEAM)):                               # 中間的書縫
            cv.create_rectangle(middle - px(9 - n * 3), 2, middle + px(9 - n * 3), foot - 1, fill=colour, width=0)
        cv.create_line(middle, 2, middle, foot - 1, fill=_EDGE)
        self.where.configure(text=f"第 {self._page // 2 + 1} / {self.pages // 2} 頁　一共 {len(self._rows)} 張")
        self.back.configure(state="normal" if self._page else "disabled")
        self.on.configure(state="normal" if self._page + 2 < self.pages else "disabled")
        half = middle - px(12)
        gap = max(px(4), (half - ACROSS * w) // (ACROSS + 1))
        top, line = px(38), max(h + px(38), (foot - px(40)) // self._down)
        for side in range(2):
            left = px(4) if side == 0 else middle + px(8)
            page = self._rows[(self._page + side) * each:(self._page + side + 1) * each]
            if page:
                first, last = page[0]["day"], page[-1]["day"]
                title = f"{int(first[:4])} 年 {int(first[5:7])} 月" + ("" if first[:7] == last[:7] else f" — {'' if first[:4] == last[:4] else last[:4] + ' 年 '}{int(last[5:7])} 月")
                cv.create_text(left + half // 2, px(20), text=title, font=fonts.get(14, bold=True), fill=_INK)
            for n in range(each):
                x, y = left + gap + n % ACROSS * (w + gap), top + n // ACROSS * line
                number = (self._page + side) * each + n
                if number > len(self._rows):
                    continue
                if number == len(self._rows):                                                   # 下一張的位置先留好
                    self._corners(x, y, w, h)
                    cv.create_text(x + w // 2, y + h // 2, text="下一張\n" + self._soon.replace("：", "\n"), font=fonts.get(13), fill=_SOFT, justify="center", width=w - px(20))
                    continue
                photo = page[n]
                image = album.picture(photo).convert("RGB")
                shown = ImageTk.PhotoImage(image.resize((w, h), Image.Resampling.NEAREST), master=cv)
                self._photos.append(shown)
                on = photo["key"] == self._chosen
                cv.create_rectangle(x + px(2), y + px(3), x + w + px(3), y + h + px(4), fill="#DCCFB4", width=0)
                cv.create_image(x, y, anchor="nw", image=shown)
                cv.create_rectangle(x - 1, y - 1, x + w, y + h, outline=theme.LINK if on else "#FFFFFF", width=px(3) if on else px(2))
                self._corners(x, y, w, h)
                day = f"{int(photo['day'][5:7])}/{int(photo['day'][8:])}"
                cv.create_text(x + w // 2, y + h + px(8), anchor="n", text=f"{day}　{photo['text']}", font=fonts.get(12.5), fill=_INK, width=w + gap - px(2), justify="center")
                self.slots.append(Slot(photo["key"], x, y))

    def _corners(self, x: int, y: int, w: int, h: int) -> None:
        """四個三角形的貼角。"""
        far, out = self._fonts.px(15), self._fonts.px(4)
        for at, down, dx, dy in ((x - out, y - out, 1, 1), (x + w + out, y - out, -1, 1), (x - out, y + h + out, 1, -1), (x + w + out, y + h + out, -1, -1)):
            self.canvas.create_polygon(at, down, at + dx * far, down, at, down + dy * far, fill=_CORNER, outline="#A08A64")
