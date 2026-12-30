"""各頁共用的排版：標題、圓角卡片、一行一項（左邊名稱與說明，右邊開關或欄位）、可捲動的內容區、
左邊選分類右邊看內容（`SidePages`）。

規則：一行不能拉太長，所以內容寬度有上限；整頁只有一塊內容時置中，兩邊留白一樣多，不要全擠在左邊
（使用者 2026-12-23）；有分類選單的設定頁例外，靠左緊接主選單。說明寫一行，不超過 40 個字。
"""
from __future__ import annotations

import functools
import re
import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import Any

from . import ui_theme as theme

#: 內容寬度的上限（96 dpi 的像素）：表單一欄；整頁一塊、裡面分兩三欄
FORM_WIDTH, PAGE_WIDTH = 860, 1160


def px(widget: tk.Misc, size: float) -> int:
    return max(1, round(size * max(1.0, widget.winfo_fpixels("1i") / 96.0)))


def open_window(window: tk.Tk | tk.Toplevel, width: int, height: int, least: tuple[int, int]) -> None:
    """設定視窗一開始和最小的大小（96 dpi 的像素），不會比螢幕大。"""
    # 扣掉工作列和標題列
    most = window.winfo_screenwidth() - px(window, 16), window.winfo_screenheight() - px(window, 80)
    window.geometry("x".join(str(min(px(window, n), limit)) for n, limit in zip((width, height), most, strict=True)))
    window.minsize(*(min(px(window, n), limit) for n, limit in zip(least, most, strict=True)))


def wrap_to(label: tk.Label | ttk.Label, room: int) -> None:
    """文字換行的寬度跟著外框走；只差一兩個像素時不改。

    幾欄並排、總寬除不盡時，多出來的一個像素給哪一欄要看誰的內容比較寬；如果換行後內容變窄，
    那個像素就換人，又變回不用換行，這樣來回不停，整個視窗會卡住。
    """
    if abs(int(str(label.cget("wraplength")) or 0) - room) > 2:
        label.configure(wraplength=room)


class Flow(ttk.Frame):
    """一排按鈕，放不下時換到下一列，不會有按鈕被切掉。用 `add` 依序加入。"""

    def __init__(self, parent: tk.Misc, gap: int = 5) -> None:
        super().__init__(parent)
        self._gap = px(self, gap)
        self._items: list[tuple[tk.Widget, int]] = []
        self._hidden: set[tk.Widget] = set()
        self.bind("<Configure>", lambda e: self._arrange(e.width))

    def show(self, widget: tk.Widget, shown: bool) -> None:
        """暫時收起來或再放出來；其他按鈕會補上位置。"""
        if shown != (widget not in self._hidden):
            (self._hidden.discard if shown else self._hidden.add)(widget)
            if not shown:
                widget.place_forget()
            self._arrange(self.winfo_width())

    def add(self, widget: Any, before: int = 0) -> Any:
        """`before`：不在一列開頭時，左邊多留多少。"""
        self._items.append((widget, px(self, before) if before else 0))
        widget.bind("<Configure>", lambda _e: self._arrange(self.winfo_width()), add="+")
        self._arrange(self.winfo_width())
        return widget

    def cut(self, count: int) -> None:
        """只留最前面 `count` 個，其他的移除。"""
        gone, self._items = self._items[count:], self._items[:count]
        for widget, _before in gone:
            self._hidden.discard(widget)
            widget.destroy()
        self._arrange(self.winfo_width())

    def _arrange(self, width: int) -> None:
        places, line, x, y = [], [], 0, 0

        def close_line() -> int:
            tall = max(widget.winfo_reqheight() for widget, _x in line)
            places.extend((widget, left, y + (tall - widget.winfo_reqheight()) // 2) for widget, left in line)
            return tall

        for widget, before in self._items:
            if widget in self._hidden:
                continue
            need = widget.winfo_reqwidth()
            if line and x + before + need > width > 1:
                y += close_line() + self._gap
                line, x = [], 0
            x += before if line else 0
            line.append((widget, x))
            x += need + self._gap
        if line:
            y += close_line()
        for widget, left, top in places:
            if (widget.winfo_manager(), widget.winfo_x(), widget.winfo_y()) != ("place", left, top):
                widget.place(x=left, y=top)
        if int(str(self.cget("height"))) != y or int(str(self.cget("width"))) != 1:
            self.configure(height=y, width=1)


def centered(parent: tk.Misc, widest: int) -> ttk.Frame:
    """放在正中間、寬度不超過 `widest` 的一塊，高度跟著 `parent`。"""
    frame, limit = ttk.Frame(parent), px(parent, widest)

    def fit(_event: Any = None) -> None:
        full = parent.winfo_width() <= limit
        frame.place(relx=0.5, anchor="n", relheight=1, relwidth=int(full), width=0 if full else limit)

    parent.bind("<Configure>", fit, add="+")
    fit()                   # 分頁常常先有大小才放內容，不會再有一次 <Configure>
    return frame


class Columns(ttk.Frame):
    """並排的幾欄，一樣寬；窄到每欄不足 `least` 時改成上下排。"""

    def __init__(self, parent: tk.Misc, least: int = 400, gap: int = 24) -> None:
        super().__init__(parent)
        self._least, self._gap, self._across = px(self, least), px(self, gap), 0
        self._columns: list[ttk.Frame] = []
        self.bind("<Configure>", lambda e: self._arrange(e.width))

    def add(self) -> ttk.Frame:
        self._columns.append(ttk.Frame(self))
        self._across = 0
        self._arrange(self.winfo_width())
        return self._columns[-1]

    def _arrange(self, width: int) -> None:
        count = len(self._columns)
        across = count if width >= count * self._least + (count - 1) * self._gap else 1
        if across == self._across:
            return
        self._across = across
        for n, column in enumerate(self._columns):
            line, place = divmod(n, across)
            # 間距平均攤給每一欄，欄才會真的一樣寬
            column.grid(row=line, column=place, sticky="nsew", pady=(self._gap if line else 0, 0),
                        padx=(self._gap * place // across, self._gap * (across - 1 - place) // across))
            self.columnconfigure(n, weight=int(n < across), uniform="columns" if n < across else "")


class _Heading(ttk.Frame):
    """標題，說明接在同一行；放不下就換到下一行。"""

    def __init__(self, parent: tk.Misc, title: str, note: str) -> None:
        super().__init__(parent)
        self._title = ttk.Label(self, text=title, style="Section.TLabel", padding=0)
        self._title.grid(row=0, column=0, sticky="sw")
        self._note = ttk.Label(self, text=note, style="Note.TLabel", padding=(0, 0, 0, px(self, 1)), justify="left") if note else None
        if self._note:
            self._wide = self._title.winfo_reqwidth() + px(self, 12) + self._note.winfo_reqwidth()
            self._several = "\n" in note
            self._place(1)
            self.bind("<Configure>", lambda e: self._place(e.width))

    def _place(self, width: int) -> None:
        assert self._note is not None
        beside = not self._several and self._wide <= width
        self._note.grid(row=int(not beside), column=int(beside), columnspan=1 if beside else 2, sticky="sw",
                        padx=(px(self, 12) if beside else 0, 0), pady=(0 if beside else px(self, 2), 0))
        wrap_to(self._note, 0 if beside or width < 50 else width)


def section(parent: tk.Misc, title: str, note: str = "", first: bool = False, below: int = 8) -> None:
    """一段的標題，後面可以接一句說明。"""
    _Heading(parent, title, note).pack(fill="x", pady=(0 if first else px(parent, 28), px(parent, below) if below else 0))


def hint(entry: ttk.Entry, text: str, value: tk.Variable, font: Any = None) -> tk.Label:
    """框裡還沒有字時，用灰字寫出要填什麼；一打字就不見。`value` 是這個框的變數。"""
    label = tk.Label(entry, text=text, font=font or ttk.Style(entry).lookup("Note.TLabel", "font"), foreground=theme.MUTED,
                     background=theme.SURFACE, cursor="xterm", padx=0, pady=0)

    def show(*_args: Any) -> None:
        if value.get():
            label.place_forget()
        else:
            label.place(x=px(entry, 10), rely=0.5, anchor="w")

    label.bind("<Button-1>", lambda _e: entry.focus_set())
    value.trace_add("write", show)
    show()
    return label


def card(parent: tk.Misc) -> ttk.Frame:
    """圓角外框。裡面用 `row` 一行一行加。"""
    frame = ttk.Frame(parent, style="Card.TFrame", padding=(px(parent, 16), px(parent, 3)))
    frame.pack(fill="x")
    return frame


def row(parent: ttk.Frame, title: str, note: str | tk.StringVar = "") -> ttk.Frame:
    """卡片裡的一行；回傳右邊放開關、欄位或按鈕的地方。

    `note` 是變數時，內容會變長變短，所以自動換行；固定的說明不換行（量中文換行很慢）。
    """
    if parent.winfo_children():
        tk.Frame(parent, background=theme.HAIRLINE, height=1).pack(fill="x")
    line = ttk.Frame(parent)
    line.pack(fill="x", pady=px(parent, 9))
    line.columnconfigure(0, weight=1)
    words = ttk.Frame(line)
    words.grid(row=0, column=0, sticky="w")
    ttk.Label(words, text=title, padding=0).pack(anchor="w")
    if isinstance(note, tk.StringVar):
        ttk.Label(words, textvariable=note, style="Note.TLabel", padding=0, justify="left",
                  wraplength=px(parent, 500)).pack(anchor="w", pady=(px(parent, 2), 0))
    elif note:
        ttk.Label(words, text=note, style="Note.TLabel", padding=0, justify="left").pack(anchor="w", pady=(px(parent, 2), 0))
    side = ttk.Frame(line)
    side.grid(row=0, column=1, sticky="e", padx=(px(parent, 16), 0))
    return side


def broken_up(text: str, font: Any, width: float) -> str:
    """放不下就換行。中文每個字都可以換，英文和數字不從中間斷；標點不放在一行的開頭，上引號不留在行尾。"""
    rows = []
    for line in text.split("\n"):
        row = ""
        for part in re.findall(r"[「（]*(?:[\x21-\x7e]+|[^\x21-\x7e\s])[，。、；：）」]*|\s", line):
            if row and font.measure(row + part) > width:
                rows.append(row.rstrip())
                row = ""
            if row or not part.isspace():
                row += part
        rows.append(row)
    return "\n".join(rows)


class ScrollArea(ttk.Frame):
    """放不下時可以捲動的內容區；內容放進 `body`，寬度不超過 `widest`，`centered` 時放在正中間。"""

    def __init__(self, parent: tk.Misc, widest: int = FORM_WIDTH, centered: bool = False) -> None:
        super().__init__(parent)
        self._canvas = tk.Canvas(self, highlightthickness=0, width=10, height=10)
        bar = self._bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self._canvas)
        inside = self._canvas.create_window((0, 0), window=self.body, anchor="nw")
        limit = self._limit = px(parent, widest)

        def fit(event: Any) -> None:
            width = min(event.width, limit)
            self._canvas.itemconfigure(inside, width=width)
            self._canvas.coords(inside, (event.width - width) // 2 if centered else 0, 0)

        self._canvas.bind("<Configure>", fit)
        self.body.bind("<Configure>", lambda _e: self._canvas.configure(
            scrollregion=(0, 0, 1, self.body.winfo_height())))
        self._canvas.bind("<MouseWheel>", self.wheel)

    def settled(self) -> bool:
        """已經是最後的寬度；剛打開時由外到內一層一層變寬，內容最晚。放滿整個上層時才能這樣問。"""
        room = self.master.winfo_width() - self._bar.winfo_width()
        return self._canvas.winfo_width() == room and self.body.winfo_width() == min(room, self._limit)

    def wheel(self, event: Any) -> str:
        if self._canvas.yview() != (0.0, 1.0):
            self._canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def to_top(self) -> None:
        self._canvas.yview_moveto(0)

    def reveal(self, first: tk.Misc, last: tk.Misc) -> None:
        """捲到從 `first` 到 `last` 都看得到；放不下時以 `first` 為準。"""
        whole, room = self.body.winfo_reqheight(), self._canvas.winfo_height()
        top, bottom = first.winfo_y(), last.winfo_y() + last.winfo_reqheight()
        seen = self._canvas.canvasy(0)
        self._canvas.configure(scrollregion=(0, 0, 1, whole))
        if bottom > seen + room or top < seen:
            self._canvas.yview_moveto(max(0, min(top, bottom - room)) / max(1, whole))

    def ask_for(self, width: int, height: int, background: str) -> None:
        """自己決定要多大（視窗跟著內容大小時用），以及底色。"""
        self._canvas.configure(width=width, height=height, background=background)

    def follow_wheel(self, widget: tk.Misc | None = None) -> None:
        """滑鼠停在內容上也能捲。自己會捲的元件（清單、多行文字）不動。

        下拉選單和數字欄也只捲這一頁：Tk 原本是滾一格就換掉裡面的值，捲頁面時會不小心改到設定。"""
        for child in (widget or self.body).winfo_children():
            if child.winfo_class() not in ("Treeview", "Text", "Listbox"):
                child.bind("<MouseWheel>", self.wheel)
                self.follow_wheel(child)


class SaveBar(ttk.Frame):
    """每支程式同一個規則：有修改才出現「儲存」，沒修改就只說都存好了。

    `more`：另外的按鈕（文字、要做的事），排在「儲存」後面。
    """

    SAVED, CHANGED = "設定都已儲存", "有修改還沒儲存"

    def __init__(self, parent: tk.Misc, save: Callable[[], object], discard: Callable[[], object],
                 more: Sequence[tuple[str, Callable[[], object]]] = ()) -> None:
        super().__init__(parent)
        self._buttons = ttk.Frame(self)
        ttk.Button(self._buttons, text="儲存", style="Primary.TButton", command=save).pack(side="left")
        for text, act in (*more, ("捨棄修改", discard)):
            ttk.Button(self._buttons, text=text, command=act).pack(side="left", padx=(px(self, 8), 0))
        self.note = ttk.Label(self, padding=0)
        self.note.pack(side="left")
        # 高度固定，按鈕出現時上面的內容不會跳動
        self.configure(height=self._buttons.winfo_children()[0].winfo_reqheight())
        self.pack_propagate(False)
        self.changed: bool | None = None
        self.show(False)

    def show(self, changed: bool) -> None:
        if changed == self.changed:
            return
        self.changed = changed
        self.note.configure(text=self.CHANGED if changed else self.SAVED, foreground=theme.NEAR.ink if changed else theme.MUTED)
        if changed:
            self._buttons.pack(side="left", before=self.note, padx=(0, px(self, 14)))
        else:
            self._buttons.pack_forget()


class SidePages(ttk.Frame):
    """左邊選分類，右邊顯示那一類。用到 `footer` 時，下面多一列固定看得到的地方，放儲存之類的按鈕。"""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._side = ttk.Frame(self)
        self._side.grid(row=0, column=0, sticky="ns", padx=(0, px(self, 22)))
        self.current = tk.StringVar(self)
        self._pages: dict[str, tuple[ttk.Frame, ScrollArea | None]] = {}

    @functools.cached_property
    def footer(self) -> ttk.Frame:
        ttk.Separator(self).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(self, 8), 0))
        frame = ttk.Frame(self)
        frame.grid(row=2, column=1, sticky="ew", pady=(px(self, 10), 0))
        return frame

    def add(self, title: str, scroll: bool = True) -> ttk.Frame:
        """新增一類，回傳放內容的地方。內容自己會捲動的（例如紀錄）用 `scroll=False`。"""
        outer = ttk.Frame(self)
        area = ScrollArea(outer) if scroll else None
        if area is not None:
            area.pack(fill="both", expand=True)
        self._pages[title] = (outer, area)
        ttk.Radiobutton(self._side, text=title, value=title, variable=self.current, style="Side.TRadiobutton",
                        width=9, command=lambda: self.open(title)).pack(fill="x", pady=1)
        return outer if area is None else area.body

    def open(self, title: str) -> None:
        self.current.set(title)
        for name, (outer, area) in self._pages.items():
            if name == title:
                outer.grid(row=0, column=1, sticky="nsew")
                if area is not None:
                    area.follow_wheel()
            else:
                outer.grid_remove()
