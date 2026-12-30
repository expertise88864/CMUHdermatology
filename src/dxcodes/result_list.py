"""診斷碼清單：一列一個診斷，只畫看得到的那幾列，所以幾百筆也不會慢。

點藍色的 ICD-10 或右邊的 ICD-9 就複製那個碼；點其他地方是選起來看詳細資料。
"""
from __future__ import annotations

import tkinter as tk
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from tkinter import ttk
from typing import Any

from cmuh_common import ui_theme as theme

_ROW, _HEADING = 56, 46
_CODE, _NAME, _OLD = 14, 132, 128       # 代碼、名稱從左邊算起，ICD-9 這一欄的寬度
_OLD_AT_MOST = 860                      # 視窗很寬時 ICD-9 也不離名稱太遠，不然對不起來是哪一列


@dataclass(frozen=True)
class Line:
    """清單的一列。`name` 空的是小標題；`old` 是（ICD-9, 是不是相等）。"""
    title: str
    name: str = ""
    code: str = ""
    english: str = ""
    old: tuple[tuple[str, bool], ...] = field(default=())
    pinned: bool = False
    known_as: str = ""      # 用俗名找到的，寫出是哪一個俗名


class ResultList(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, select: Callable[[str], None], opened: Callable[[str], None],
                 copy: Callable[[str, str], bool]) -> None:
        """`select`：換一列；`opened`：按 Enter 或點兩下；`copy(name, 代碼)`：點了代碼。"""
        super().__init__(parent)
        self.fonts, self._select, self._opened, self._copy = fonts, select, opened, copy
        self.lines: Sequence[Line] = ()
        self._tops: list[int] = [0]
        self._zones: list[tuple[float, float, float, float, str, str]] = []
        self.current, self._hover, self._empty = "", "", ""
        self._copied, self._timer = "", ""
        self._canvas = tk.Canvas(self, background=theme.SURFACE, highlightthickness=0, width=10, height=10)
        self._head = tk.Canvas(self, background=theme.SURFACE, highlightthickness=0, width=10, height=fonts.px(24))
        self._head.pack(fill="x")
        bar = ttk.Scrollbar(self, orient="vertical", command=self._scroll)
        self._canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self.bind("<Destroy>", lambda _e: self._timer and self.after_cancel(self._timer))
        for event, action in (("<Configure>", lambda _e: self.draw()), ("<Button-1>", self._click), ("<Double-1>", self._double),
                              ("<Motion>", self._move), ("<Leave>", self._leave), ("<MouseWheel>", self._wheel)):
            self._canvas.bind(event, action)

    # ── 內容 ──
    def show(self, lines: Sequence[Line], empty: str = "", keep: bool = False) -> None:
        """換一份清單。`keep`：只是同一份的內容更新，捲動位置和選取不動。"""
        self.lines, self._empty, self._tops = lines, empty, [0]
        for line in lines:
            self._tops.append(self._tops[-1] + self.fonts.px(_ROW if line.name else _HEADING))
        if not keep:
            self.current = self._hover = ""
        self._canvas.configure(scrollregion=(0, 0, 1, self._tops[-1]))
        if not keep:
            self._canvas.yview_moveto(0)
        self.draw()

    def step(self, by: int) -> None:
        """往上或往下選 `by` 個診斷，跳過小標題。"""
        rows = [n for n, line in enumerate(self.lines) if line.name]
        if not rows:
            return
        now = next((k for k, n in enumerate(rows) if self.lines[n].name == self.current), -1 if by > 0 else 0)
        row = rows[max(0, min(len(rows) - 1, now + by))]
        top, bottom, height = self._tops[row], self._tops[row + 1], self._canvas.winfo_height()
        if row == rows[0]:
            top = 0                                         # 連小標題一起看得到
        seen = self._canvas.canvasy(0)
        if top < seen or bottom > seen + height:
            self._canvas.yview_moveto((top if top < seen else bottom - height) / self._tops[-1])
        self.pick(self.lines[row].name)

    def pick(self, name: str) -> None:
        if name != self.current:
            self.current = name
            self._select(name)
        self.draw()

    def flash(self, code: str) -> None:
        """剛複製的代碼變成綠色的「已複製」，一秒多之後變回來。"""
        if self._timer:
            self.after_cancel(self._timer)
        self._copied, self._timer = code, ""
        if code:
            self._timer = self.after(1300, lambda: self.flash(""))
        self.draw()

    # ── 畫 ──
    def _short(self, text: str, font: Any, width: int) -> str:
        if font.measure(text) <= width:
            return text
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if font.measure(text[:middle] + "…") <= width else (low, middle - 1)
        return text[:low] + "…"

    def draw(self) -> None:
        canvas, px, get = self._canvas, self.fonts.px, self.fonts.get
        canvas.delete("all")
        self._zones = []
        width, height = canvas.winfo_width(), canvas.winfo_height()
        self._head.delete("all")
        for x, text in ((px(_CODE), "ICD-10"), (px(_NAME), "診斷"), (self._old_at(width), "ICD-9（≈ 相近）")):
            self._head.create_text(x, px(12), text=text if self.lines else "", anchor="w", font=get(12), fill=theme.MUTED)
        if not self.lines:
            canvas.create_text(px(_CODE), px(24), text=self._empty, anchor="nw", font=get(15), fill=theme.MUTED,
                               width=max(1, width - px(40)))
            return
        seen = canvas.canvasy(0)
        first = max(0, bisect_right(self._tops, seen) - 1)
        for n in range(first, len(self.lines)):
            if self._tops[n] > seen + height:
                break
            if self.lines[n].name:
                self._draw_line(self.lines[n], self._tops[n], width)
            else:
                canvas.create_text(px(_CODE), self._tops[n + 1] - px(8), text=self.lines[n].title, anchor="sw",
                                   font=get(15, True), fill=theme.LINK)

    def _old_at(self, width: int) -> int:
        return min(width - self.fonts.px(_OLD), self.fonts.px(_OLD_AT_MOST))

    def _draw_line(self, line: Line, top: int, width: int) -> None:
        canvas, px, get = self._canvas, self.fonts.px, self.fonts.get
        bottom, upper, lower = top + px(_ROW), top + px(19), top + px(39)
        if line.name in (self.current, self._hover):
            theme.rounded(canvas, px(4), top + 1, width - px(4), bottom - 1, px(8),
                          theme.PICKED.fill if line.name == self.current else theme.HOVER)
        else:
            canvas.create_line(px(_CODE), bottom, width - px(_CODE), bottom, fill=theme.HAIRLINE)
        if line.code:
            self._code(line, line.code, line.code, px(_CODE), (top + bottom) // 2, get(17, True, True))
        else:
            canvas.create_text(px(_CODE), (top + bottom) // 2, text="選部位" if line.name.startswith("@") else "無 ICD-10", anchor="w",
                               font=get(14), fill=theme.MUTED)
        left, right = px(_NAME), self._old_at(width)
        room = right - left - px(26 if line.pinned else 8)
        title = get(16) if get(16).measure(line.title) <= room else get(14)
        text = self._short(line.title, title, room)
        canvas.create_text(left, upper, text=text, anchor="w", font=title, fill=theme.INK)
        if line.pinned and (pin := self.fonts.icon(12)):
            canvas.create_text(left + title.measure(text) + px(8), upper, text="\ue718", anchor="w", font=pin, fill=theme.MUTED)
        if line.known_as:
            also = canvas.create_text(left, lower, text=line.known_as, anchor="w", font=get(13, True), fill=theme.INK)
            left = canvas.bbox(also)[2] + px(10)
        canvas.create_text(left, lower, text=self._short(line.english, get(13), right - left - px(8)), anchor="w",
                           font=get(13), fill=theme.QUIET)
        if line.name.startswith("@"):
            if arrow := self.fonts.icon(13):
                canvas.create_text(width - px(24), (top + bottom) // 2, text="\ue76c", font=arrow, fill=theme.MUTED)
            return
        if not line.old:
            canvas.create_text(right, (top + bottom) // 2, text="無對應", anchor="w", font=get(13), fill=theme.QUIET)
        number = get(14, False, True)
        places = [(top + bottom) // 2] if len(line.old) == 1 else [upper, lower]
        for n, (y, (code, same)) in enumerate(zip(places, line.old, strict=False)):
            if n == 1 and len(line.old) > 2:                # 放不下，點了在右邊全部列出來
                more = canvas.create_text(right, y, text=f"共 {len(line.old)} 個", anchor="w", font=get(13), fill=theme.LINK)
                self._zone(more, "select", line.name)
            else:
                self._code(line, code, code if same else f"≈ {code}", right, y, number)

    def _code(self, line: Line, code: str, text: str, x: float, y: float, font: Any) -> None:
        done = self._copied == f"{line.name} {code}"
        item = self._canvas.create_text(x, y, text="已複製" if done else text, anchor="w", font=self.fonts.get(14, True) if done else font,
                                        fill=theme.DONE.ink if done else theme.LINK)
        self._zone(item, "copy", f"{line.name} {code}")

    def _zone(self, item: int, action: str, value: str) -> None:
        x0, y0, x1, y1 = self._canvas.bbox(item)
        room = self.fonts.px(5)
        self._zones.append((x0 - room, y0 - room / 2, x1 + room, y1 + room / 2, action, value))

    # ── 滑鼠 ──
    def _at(self, event: Any) -> tuple[str, str, str]:
        """滑鼠底下是哪一列、按了要做什麼。"""
        y = self._canvas.canvasy(event.y)
        row = bisect_right(self._tops, y) - 1
        name = self.lines[row].name if 0 <= row < len(self.lines) else ""
        for x0, y0, x1, y1, action, value in self._zones:
            if x0 <= event.x <= x1 and y0 <= y <= y1:
                return name, action, value
        return name, "", ""

    def _click(self, event: Any) -> None:
        name, action, value = self._at(event)
        if action == "copy":
            if self._copy(*value.split(" ")):
                self.flash(value)
        elif name:
            self.pick(name)
            if name.startswith("@"):
                self._opened(name)

    def _double(self, event: Any) -> None:
        name, action, _value = self._at(event)
        if name and not action and not name.startswith("@"):
            self._opened(name)

    def _move(self, event: Any) -> None:
        name, action, _value = self._at(event)
        theme.hand(self._canvas, bool(action) or name.startswith("@"))
        if name != self._hover:
            self._hover = name
            self.draw()

    def _leave(self, _event: Any) -> None:
        self._hover = ""
        theme.hand(self._canvas, False)
        self.draw()

    def _wheel(self, event: Any) -> str:
        self._scroll("scroll", int(-event.delta / 120), "units")
        return "break"

    def _scroll(self, *how: Any) -> None:
        if self._tops[-1] > self._canvas.winfo_height():
            self._canvas.configure(yscrollincrement=self.fonts.px(_ROW))
            self._canvas.yview(*how)
            self.draw()
