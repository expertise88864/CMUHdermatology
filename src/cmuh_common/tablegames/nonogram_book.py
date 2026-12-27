# -*- coding: utf-8 -*-
"""數織的畫冊：畫出來的圖都在這裡，點一張看大圖。畫在數織視窗的畫布上。"""
from __future__ import annotations

from typing import Any

from .. import game_art, game_table
from ..game_window import FONT
from .nonogram_pictures import COLOURS, Picture, every

_ACROSS, _WIDE, _TALL, _SMALL = 8, 71, 80, 50
_INK, _SOFT, _FAINT = "#3e3a33", "#6d6457", "#c9bfab"


class Book:
    def __init__(self, win: Any) -> None:
        self.win, self.open, self.seen = win, False, ""
        self._photos: dict[tuple[str, int], Any] = {}

    def show(self) -> None:
        self.open = True
        self.seen = self.win.picture.key if self.win.picture else next(reversed(self._have()), "")
        self.win.pause_clock(True)
        self.win.render()

    def close(self) -> None:
        if self.open:
            self.open = False
            self.win.pause_clock(False)

    def _back(self) -> None:
        self.close()
        self.win.render()

    def _have(self) -> dict[str, str]:
        return self.win.store.pictures("nonogram")

    def _photo(self, picture: Picture, side: float) -> Any:
        """大小是 `side`（基準座標）以內、每格一樣大的圖；空白的地方是透明的。"""
        each = max(1, int(side * self.win.s) // picture.size)
        key = picture.key, each
        if key not in self._photos:
            from PIL import Image, ImageTk
            image = Image.new("RGBA", (picture.size, picture.size))
            image.putdata([(*bytes.fromhex(COLOURS[c.upper()][1:]), 255) if c != "." else (0, 0, 0, 0) for c in picture.cells])
            self._photos[key] = ImageTk.PhotoImage(image.resize((picture.size * each, picture.size * each), Image.Resampling.NEAREST), master=self.win.cv)
        return self._photos[key]

    def corner(self, x: float, y: float) -> None:
        """遊戲右下角：收集了幾張、最近四張、打開畫冊。"""
        win, have = self.win, self._have()
        by_key = {p.key: p for p in every()}
        game_table.heading(win, x, y, f"畫冊　{sum(k in by_key for k in have)} / {len(by_key)}")
        last = [by_key[k] for k in have if k in by_key][-4:][::-1]
        for k in range(4):
            left = x + k * 68
            win.cv.create_rectangle(left, y + 20, left + 60, y + 80, fill="#fffefb", outline="#ddd2bc")
            if k < len(last):
                win.cv.create_image(left + 30, y + 50, image=self._photo(last[k], _SMALL))
        game_table.button(win, x, y + 94, 264, 40, "打開畫冊", self.show)

    def draw(self) -> None:
        win, cv, have = self.win, self.win.cv, self._have()
        game_art.draw_panel(win, 24, 18, 584, 600, "#fffdf8", "#f8f1e1", "#d5c8ab")
        for k, picture in enumerate(every()):
            x, y = 32 + k % _ACROSS * _WIDE, 32 + k // _ACROSS * (_TALL + 4)
            got = picture.key in have
            if picture.key == self.seen:
                cv.create_rectangle(x + 1, y - 4, x + _WIDE - 1, y + _TALL - 2, fill="#efe2c4", outline="")
            if got:
                cv.create_image(x + _WIDE / 2, y + 28, image=self._photo(picture, _SMALL))
                win.hit(x, y - 4, x + _WIDE, y + _TALL, lambda key=picture.key: self._look(key))
            else:
                cv.create_rectangle(x + 11, y + 4, x + _WIDE - 11, y + 53, fill="", outline="#ddd2bc", dash=(3, 3))
            cv.create_text(x + _WIDE / 2, y + 66, text=picture.name if got else f"{picture.size}×{picture.size}", fill=_SOFT if got else _FAINT,
                           font=(FONT, win.fs(9.5)))
        self._big(652, have)

    def _look(self, key: str) -> None:
        self.seen = key
        self.win.render()

    def _big(self, x: float, have: dict[str, str]) -> None:
        win, cv = self.win, self.win.cv
        game_table.heading(win, x, 48, f"畫冊　{sum(p.key in have for p in every())} / {len(every())}")
        cv.create_rectangle(x, 72, x + 264, 336, fill="#fffefb", outline="#ddd2bc")
        picture = next((p for p in every() if p.key == self.seen and p.key in have), None)
        if picture is None:
            cv.create_text(x + 132, 204, text="完成一題，圖就會收在這裡。\n每日一題和隨機的題目\n都有圖。", justify="center", fill=_SOFT, font=(FONT, win.fs(12)))
        else:
            cv.create_image(x + 132, 204, image=self._photo(picture, 230))
            cv.create_text(x, 366, text=picture.name, anchor="w", fill=_INK, font=(FONT, win.fs(19), "bold"))
            cv.create_text(x, 396, text=f"{have[picture.key].replace('-', '/')} 畫出來的，{picture.size}×{picture.size}", anchor="w", fill=_SOFT, font=(FONT, win.fs(11.5)))
        game_table.button(win, x, 548, 264, 44, "回到題目", self._back, on=True)
