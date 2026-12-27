# -*- coding: utf-8 -*-
"""數織的畫冊：畫出來的圖都在這裡，點一張看大圖。畫在數織視窗的畫布上。"""
from __future__ import annotations

from typing import Any

from .. import game_art, game_table
from ..game_window import FONT
from . import nonogram_mural
from .nonogram_pictures import COLOURS, Picture, every

_ACROSS, _WIDE, _TALL, _SMALL = 8, 71, 80, 50
_INK, _SOFT, _FAINT = "#3e3a33", "#6d6457", "#c9bfab"


class Book:
    def __init__(self, win: Any) -> None:
        self.win, self.open, self.seen = win, False, ""
        self.page, self.mural = "small", ""                  # 圖案或大圖；看哪一張大圖
        self.halfway: set[str] = set()                       # 拼到一半的塊
        self._photos: dict[tuple[str, int], Any] = {}

    def show(self, page: str = "small") -> None:
        self.open, self.page = True, page
        self.halfway = self.win.halfway() if page == "big" else set()
        known = {p.key for p in every()}
        self.seen = self.win.picture.key if self.win.picture and self.win.picture.key in known else next((k for k in reversed(self._have()) if k in known), "")
        self.win.pause_clock(True)
        self.win.render()

    def close(self) -> None:
        if self.open:
            self.open = False
            self.win.pause_clock(False)

    def _back(self) -> None:
        self.close()
        self.win.render()

    def look_at(self, mural: str) -> None:
        self.mural = mural
        self.win.render()

    def play(self, piece: str) -> None:
        """拼這一塊；正在拼的就直接回去，不重來。"""
        if piece == self.win.mode and self.win.done_secs is None:
            self._back()
        else:
            self.win.start(piece)

    def tabs(self, x: float, y: float) -> None:
        for k, (page, name) in enumerate((("small", "圖案"), ("big", "大圖"))):
            game_table.button(self.win, x + k * 136, y, 128, 40, name, lambda page=page: self.show(page), on=page == self.page)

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
        game_table.button(win, x, y + 94, 128, 40, "畫冊", self.show)
        game_table.button(win, x + 136, y + 94, 128, 40, "拼大圖", lambda: self.show("big"))

    def draw(self) -> None:
        if self.page == "big":
            nonogram_mural.draw(self)
            return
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
        self.tabs(x, 72)
        cv.create_rectangle(x, 128, x + 264, 392, fill="#fffefb", outline="#ddd2bc")
        picture = next((p for p in every() if p.key == self.seen and p.key in have), None)
        if picture is None:
            cv.create_text(x + 132, 260, text="完成一題，圖就會收在這裡。\n每日一題和隨機的題目\n都有圖。", justify="center", fill=_SOFT, font=(FONT, win.fs(12)))
        else:
            cv.create_image(x + 132, 260, image=self._photo(picture, 230))
            cv.create_text(x, 422, text=picture.name, anchor="w", fill=_INK, font=(FONT, win.fs(19), "bold"))
            cv.create_text(x, 452, text=f"{have[picture.key].replace('-', '/')} 畫出來的，{picture.size}×{picture.size}", anchor="w", fill=_SOFT, font=(FONT, win.fs(11.5)))
        game_table.button(win, x, 548, 264, 44, "回到題目", self._back, on=True)
