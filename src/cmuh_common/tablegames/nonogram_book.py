# -*- coding: utf-8 -*-
"""數織的畫冊：畫出來的圖（一頁 56 張）、大圖和每日一題的月曆。畫在數織視窗的畫布上。"""
from __future__ import annotations

from datetime import date
from typing import Any

from .. import game_art, game_table
from ..game_window import FONT
from . import nonogram_mural, puzzle_month
from .nonogram_pictures import COLOURS, Picture, every

_ACROSS, _WIDE, _TALL, _SMALL, _PAGE = 8, 71, 80, 50, 56
_INK, _SOFT, _FAINT = "#3e3a33", "#6d6457", "#c9bfab"


class Book:
    def __init__(self, win: Any) -> None:
        self.win, self.open, self.seen = win, False, ""
        self.page, self.mural = "small", ""                  # 圖案或大圖；看哪一張大圖
        self.halfway: set[str] = set()                       # 拼到一半的塊
        self.leaf, self.size = 0, 10                         # 圖案翻到第幾頁；月曆看 10×10 還是 15×15
        self._photos: dict[tuple[str, int], Any] = {}

    def show(self, page: str = "small") -> None:
        self.open, self.page = True, page
        self.halfway = self.win.halfway() if page == "big" else set()
        known = {p.key for p in every()}
        self.seen = self.win.picture.key if self.win.picture and self.win.picture.key in known else next((k for k in reversed(self._have()) if k in known), "")
        if page == "month":
            self.win.month = self.win._today().replace(day=1)
        elif self.seen:
            self.leaf = next(k for k, p in enumerate(every()) if p.key == self.seen) // _PAGE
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
        for k, (page, name) in enumerate((("small", "圖案"), ("big", "大圖"), ("month", "月曆"))):
            game_table.button(self.win, x + k * 91, y, 82, 40, name, lambda page=page: self.show(page), on=page == self.page)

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
        for k, (page, name) in enumerate((("small", "畫冊"), ("big", "拼大圖"), ("month", "月曆"))):
            game_table.button(win, x + k * 91, y + 94, 82, 40, name, lambda page=page: self.show(page))

    def draw(self) -> None:
        if self.page == "big":
            nonogram_mural.draw(self)
            return
        if self.page == "month":
            self._month(652)
            return
        win, cv, have = self.win, self.win.cv, self._have()
        game_art.draw_panel(win, 24, 18, 584, 600, "#fffdf8", "#f8f1e1", "#d5c8ab")
        for k, picture in enumerate(every()[self.leaf * _PAGE:][:_PAGE]):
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

    def _turn(self, step: int) -> None:
        self.leaf += step
        self.win.render()

    def _resize(self, size: int) -> None:
        self.size = size
        self.win.render()

    def _month(self, x: float) -> None:
        """每日一題的月曆：做完的那天放當天畫出來的圖。"""
        win, store, by_key = self.win, self.win.store, {p.key: p for p in every()}

        half = win.half_done(f"p{self.size}")

        def cell(day: date) -> puzzle_month.Cell:
            key = f"d{self.size}|{day.isoformat()}"
            picture, secs = store.day_done("nonogram", key), store.daily_time("nonogram", key)
            if picture is None:
                return puzzle_month.Cell(puzzle_month.HALF if day.isoformat() in half else "")
            return puzzle_month.Cell(done=f"{int(secs) // 60}:{int(secs) % 60:02d}" if secs else "完成", image=self._photo(by_key[picture], 32) if picture in by_key else None)
        sheet = puzzle_month.Sheet(24, 18, 584, 600, 20, ("#fffdf8", "#f8f1e1", "#d5c8ab"))
        puzzle_month.draw(win, sheet, win.month or win._today(), win._today(), cell, lambda done: f"畫了 {done} 張，沒畫的隨時可以補", win.turn_page, win.open_day)
        game_table.heading(win, x, 48, "每日一題")
        self.tabs(x, 72)
        for k, size in enumerate((10, 15)):
            game_table.button(win, x + k * 136, 128, 128, 40, f"{size}×{size}", lambda size=size: self._resize(size), on=size == self.size)
        win.cv.create_text(x, 192, anchor="nw", fill=_SOFT, font=(FONT, win.fs(11.5)), text=game_table.wrap(
            win, "每天一張，每台電腦都一樣。畫完的那天會放上那張圖和花了多久；寫「完成」的那天用了提示。以前沒畫的點一下就能補。", 11.5, 264))
        game_table.button(win, x, 548, 264, 44, "回到題目", self._back, on=True)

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
        pages = -(-len(every()) // _PAGE)
        game_table.button(win, x, 488, 82, 40, "上一頁", (lambda: self._turn(-1)) if self.leaf else None)
        cv.create_text(x + 132, 508, text=f"第 {self.leaf + 1} / {pages} 頁", fill=_SOFT, font=(FONT, win.fs(10.5)))
        game_table.button(win, x + 182, 488, 82, 40, "下一頁", (lambda: self._turn(1)) if self.leaf + 1 < pages else None)
        game_table.button(win, x, 548, 264, 44, "回到題目", self._back, on=True)
