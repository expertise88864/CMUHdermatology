"""數織的大圖（使用者 2026-12-27）：一張 30×20 切成六塊 10×10，解一塊亮一塊；六塊都好了，小窩可以掛這張壁畫。

畫在畫冊裡（`nonogram_book.Book`）。拼好的塊和其他圖一樣記在 `puzzles.json` 的 `pics`，代號是「大圖代號＋第幾塊」。
"""
from __future__ import annotations

from typing import Any

from .. import game_art, game_table
from ..game_window import FONT
from .nonogram_pictures import COLOURS, Mural, murals

_CELL = 18
_LEFT, _TOP = 46, 74
_INK, _SOFT, _FAINT = "#3e3a33", "#6d6457", "#c9bfab"


def chosen(win: Any) -> Mural:
    """現在看的那一張：正在拼的，不然就是第一張還沒拼完的。"""
    have = win.store.pictures("nonogram")
    return next((m for m in murals() if m.key == win.book.mural), None) or next((m for m in murals() if m.missing(have)), murals()[-1])


def _photo(book: Any, mural: Mural, each: int, have: Any) -> Any:
    """拼好的塊是彩色的，還沒拼的是透明的。"""
    done = tuple(k for k in range(6) if f"{mural.key}{k}" in have)
    key = f"{mural.key}{done}", each
    if key not in book._photos:
        from PIL import Image, ImageTk
        image = Image.new("RGBA", (mural.W, mural.H))
        image.putdata([(*bytes.fromhex(COLOURS[c.upper()][1:]), 255) if mural.piece_at(i) in done else (0, 0, 0, 0) for i, c in enumerate(mural.cells)])
        book._photos[key] = ImageTk.PhotoImage(image.resize((mural.W * each, mural.H * each), Image.Resampling.NEAREST), master=book.win.cv)
    return book._photos[key]


def _small(book: Any, mural: Mural, x: float, y: float, wide: float, have: Any) -> float:
    """縮小的整張圖；回傳高度。"""
    win, tall = book.win, wide * mural.H / mural.W
    win.cv.create_rectangle(x, y, x + wide, y + tall, fill="#fffefb", outline="#ddd2bc")
    for k in range(6):
        if f"{mural.key}{k}" not in have:
            left, top = x + k % 3 * wide / 3, y + k // 3 * tall / 2
            win.cv.create_rectangle(left, top, left + wide / 3, top + tall / 2, fill="", outline="#e4d9c2")
    win.cv.create_image(x + wide / 2, y + tall / 2, image=_photo(book, mural, max(1, int(wide * win.s) // mural.W), have))
    return tall


def corner(book: Any, x: float, y: float) -> None:
    """遊戲右下角：這一塊屬於哪張大圖、拼到哪裡。"""
    win, have, mural = book.win, book._have(), book.win.mural or chosen(book.win)
    game_table.heading(win, x, y, f"{mural.name}　{6 - len(mural.missing(have))} / 6")
    _small(book, mural, x, y + 18, 114, have)
    win.cv.create_text(x + 128, y + 56, text="六塊都解完，\n小窩可以掛\n這張壁畫。", anchor="w", fill=_SOFT, font=(FONT, win.fs(11)))
    game_table.button(win, x, y + 108, 264, 40, "看整張圖", lambda: book.show("big"))


def draw(book: Any) -> None:
    win, cv, have, mural = book.win, book.win.cv, book._have(), chosen(book.win)
    game_art.draw_panel(win, 24, 18, 584, 600, "#fffdf8", "#f8f1e1", "#d5c8ab")
    cv.create_text(_LEFT, 48, text=mural.name, anchor="w", fill=_INK, font=(FONT, win.fs(17), "bold"))
    each = max(1, int(_CELL * win.s))
    cell = each / win.s                                     # 圖的每一格是整數點，格線跟著它才對得齊
    wide, tall = mural.W * cell, mural.H * cell
    cv.create_rectangle(_LEFT, _TOP, _LEFT + wide, _TOP + tall, fill="#fffefb", outline="#cdbfa2")
    cv.create_image(_LEFT + wide / 2, _TOP + tall / 2, image=_photo(book, mural, each, have))
    side = 10 * cell
    for k in range(6):
        key, x, y = f"{mural.key}{k}", _LEFT + k % 3 * side, _TOP + k // 3 * side
        if key in have:
            win.hit(x, y, x + side, y + side, lambda key=key: book.play(key))
            continue
        for n in range(11):
            cv.create_line(x + n * cell, y, x + n * cell, y + side, fill="#eee5d2" if n % 10 else "#cdbfa2")
            cv.create_line(x, y + n * cell, x + side, y + n * cell, fill="#eee5d2" if n % 10 else "#cdbfa2")
        game_table.button(win, x + side / 2 - 48, y + side / 2 - 21, 96, 42, "接著拼" if key in book.halfway else f"第 {k + 1} 塊", lambda key=key: book.play(key), size=11.5)
    for n, other in enumerate(murals()):
        x, y, left = _LEFT + n % 4 * 137, 452 + n // 4 * 78, len(other.missing(have))
        if other is mural:
            cv.create_rectangle(x - 6, y, x + 128, y + 72, fill="#efe2c4", outline="")
        tall = _small(book, other, x, y + 6, 66, have)
        cv.create_text(x, y + 6 + tall + 14, text=other.name, anchor="w", fill=_INK, font=(FONT, win.fs(9.5)))
        cv.create_text(x + 74, y + 6 + tall / 2, text=f"拼好 {6 - left}" if left else "拼好了", anchor="w", fill=_SOFT if left else "#48704a", font=(FONT, win.fs(9.5)))
        win.hit(x - 6, y, x + 128, y + 72, lambda key=other.key: book.look_at(key))
    _side(book, mural, have, 652)


def _side(book: Any, mural: Mural, have: Any, x: float) -> None:
    win, cv, missing = book.win, book.win.cv, mural.missing(have)
    game_table.heading(win, x, 48, f"大圖　{sum(not m.missing(have) for m in murals())} / {len(murals())}")
    book.tabs(x, 72)
    done = 6 - len(missing)
    cv.create_rectangle(x, 146, x + 264, 156, fill="#e6dac0", outline="")
    if done:
        cv.create_rectangle(x, 146, x + 264 * done / 6, 156, fill="#7a5a48", outline="")
    cv.create_text(x, 176, text=f"拼好 {done} 塊，共 6 塊" if missing else "六塊都拼好了", anchor="w", fill=_INK, font=(FONT, win.fs(12.5), "bold"))
    said = ("每一塊是一題 10×10，先拼哪一塊\n都可以。換去拼別塊，進度會留著。" if missing else
            f"小窩的家具裡多了「{mural.name}」，\n可以掛在牆上。點一塊可以再解一次。")
    cv.create_text(x, 200, text=said, anchor="nw", fill=_SOFT, font=(FONT, win.fs(11.5)))
    if missing:
        half = next((key for key in missing if key in book.halfway), "")
        game_table.button(win, x, 268, 264, 44, "接著拼" if half else "拼下一塊" if done else "開始拼", lambda: book.play(half or missing[0]), on=True)
    game_table.button(win, x, 548, 264, 44, "回到題目", book._back, on=not missing)
