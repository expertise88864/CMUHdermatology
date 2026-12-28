"""一格一格的收藏架：圖、名稱、怎麼得到；點一格就選它。小窩、衣櫃、圖鑑共用。"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any, NamedTuple

from .. import ui_theme as theme

_SHADOW = (193, 187, 180)


class Entry(NamedTuple):
    id: str
    title: str
    note: str
    picture: Any                    # Pillow 圖，每格 1 點；None 是「不穿」
    on: bool = False                # 擺出來了、穿著
    locked: bool = False
    done: float = 0.0               # 還沒拿到的：做到幾成
    hint: Any = None                # 還沒拿到時改畫這張；沒有就是灰影子


class Shelf(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, pick: Callable[[str], None] | None, *,
                 wide: int = 132, tall: int = 78, lines: int = 1, look: Callable[[str | None], None] | None = None, any_card: bool = False) -> None:
        super().__init__(parent)
        self._fonts, self._pick, self._look, self._any = fonts, pick, look, any_card      # `look`：滑鼠移到哪一格；`any_card`：還沒拿到的也能點
        self._least, self._tall, self._lines = fonts.px(wide), fonts.px(tall), lines
        self._entries: Sequence[Entry] = ()
        self._photos: dict[tuple[str, bool], tuple[Any, int, Any]] = {}
        self._over = self._under = -1
        self._across = 1
        self._canvas = tk.Canvas(self, highlightthickness=0, width=10, height=10, background=theme.SURFACE)
        bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._canvas.bind("<Configure>", lambda _e: self._draw())
        self._canvas.bind("<MouseWheel>", self._wheel)
        self._canvas.bind("<ButtonRelease-1>", self._clicked)
        self._canvas.bind("<Motion>", lambda e: self._hover(self._at(e.x, e.y)))
        self._canvas.bind("<Leave>", lambda _e: self._hover(-1))

    def fill(self, entries: Sequence[Entry], *, top: bool = False) -> None:
        self._entries = entries
        keys = {(e.id, e.locked) for e in entries}
        self._photos = {k: v for k, v in self._photos.items() if k in keys}       # 圖沒有換的留著，點一格不必整頁重做
        if top:
            self._canvas.yview_moveto(0)
        self._draw()

    def see(self, entry_id: str) -> None:
        """捲到看得見這一格。"""
        n = next((n for n, e in enumerate(self._entries) if e.id == entry_id), -1)
        if n >= 0 and self._entries:
            self._canvas.yview_moveto(max(0, self._box(n)[1] - self._fonts.px(20)) / max(1, self._box(len(self._entries) - 1)[3]))

    # ── 操作 ──
    def _wheel(self, event: Any) -> str:
        if self._canvas.yview() != (0.0, 1.0):
            self._canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def _at(self, x: float, y: float) -> int:
        """滑鼠在第幾格；空白處是 -1。"""
        y = self._canvas.canvasy(y)
        for n in range(len(self._entries)):
            x0, y0, x1, y1 = self._box(n)
            if x0 <= x < x1 and y0 <= y < y1:
                return n
        return -1

    def _clicked(self, event: Any) -> None:
        n = self._at(event.x, event.y)
        if n >= 0 and self._pick is not None and (self._any or not self._entries[n].locked):
            self._pick(self._entries[n].id)

    def _hover(self, n: int) -> None:
        if self._look is not None and n != self._under:
            self._under = n
            self._look(self._entries[n].id if n >= 0 else None)
        if n >= 0 and (self._pick is None or self._entries[n].locked and not self._any):
            n = -1
        if n != self._over:
            for place, colour in ((self._over, None), (n, theme.LINK)):
                if place >= 0:
                    self._canvas.itemconfigure(f"edge{place}", outline=colour or self._edge(place))
            self._over = n
            theme.hand(self._canvas, n >= 0)

    # ── 畫面 ──
    def _edge(self, n: int) -> str:
        return theme.LINK if n < len(self._entries) and self._entries[n].on else theme.LINE

    def _box(self, n: int) -> tuple[int, int, int, int]:
        gap, wide = self._fonts.px(10), self._canvas.winfo_width() - self._fonts.px(6)
        each = (wide - gap * (self._across - 1)) // self._across
        high = self._tall + self._fonts.px(41 + 17 * self._lines if self._lines else 38)
        line, place = divmod(n, self._across)
        return place * (each + gap), line * (high + gap), place * (each + gap) + each, line * (high + gap) + high

    def _photo(self, entry: Entry, wide: int) -> Any:
        from PIL import Image, ImageTk
        key, image = (entry.id, entry.locked), entry.hint if entry.locked and entry.hint is not None else entry.picture
        kept = self._photos.get(key)
        if kept is None or kept[0] is not image or kept[1] != wide:
            shown = image
            if entry.locked and entry.hint is None:
                image = Image.new("RGBA", image.size)
                image.paste((*_SHADOW, 255), (0, 0), entry.picture.getchannel("A"))
                if entry.picture.getchannel("A").getextrema()[0]:                 # 整塊的背景只有剪影看不出是什麼：變淡就好
                    image = Image.blend(image, entry.picture, .3)
            k = max(1, min(self._fonts.px(4 if image.width > 12 else 6), wide // image.width, self._tall // image.height))
            kept = self._photos[key] = shown, wide, ImageTk.PhotoImage(image.resize((image.width * k, image.height * k), Image.Resampling.NEAREST), master=self)
        return kept[2]

    def _draw(self) -> None:
        cv, fonts = self._canvas, self._fonts
        if cv.winfo_width() < 20:
            return
        cv.delete("all")
        self._over = -1
        self._across = max(2, (cv.winfo_width() + fonts.px(4)) // (self._least + fonts.px(10)))
        bottom = 0
        for n, entry in enumerate(self._entries):
            x0, y0, x1, y1 = self._box(n)
            middle, bottom = (x0 + x1) // 2, y1
            theme.rounded(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, fonts.px(6), theme.KEY if entry.on else theme.SURFACE, self._edge(n), tags=f"edge{n}")
            if entry.picture is not None:
                cv.create_image(middle, y0 + fonts.px(8) + self._tall // 2, image=self._photo(entry, x1 - x0 - fonts.px(6 if self._any else 12)))
            top = y0 + self._tall + fonts.px(13)
            cv.create_text(middle, top, text=entry.title, anchor="n", font=fonts.get(13, bold=True), fill=theme.MUTED if entry.locked else theme.INK)
            if self._lines:
                cv.create_text(middle, top + fonts.px(18), text=entry.note.replace(" ", "\u00a0"), anchor="n", width=x1 - x0 - fonts.px(10), justify="center", font=fonts.get(12),
                               fill=theme.LINK if entry.on else theme.MUTED)
            if entry.locked and entry.done > 0:
                left, right, high = x0 + fonts.px(16), x1 - fonts.px(16), y1 - fonts.px(9)
                theme.rounded(cv, left, high, right, high + fonts.px(4), fonts.px(2), theme.SELECTED)
                theme.rounded(cv, left, high, left + max(fonts.px(4), (right - left) * entry.done), high + fonts.px(4), fonts.px(2), "#C98468")
        cv.configure(scrollregion=(0, 0, 1, bottom + 2), yscrollincrement=fonts.px(40))
