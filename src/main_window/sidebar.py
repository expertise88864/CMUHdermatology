# -*- coding: utf-8 -*-
"""主視窗左側：分頁選單、值班、打卡燈號、熱鍵狀態。

只負責畫，內容由 `shell.py` 給。視窗太窄時自動縮成圖示加兩個字，把寬度讓給月曆。
"""
from __future__ import annotations

import re
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from cmuh_common import shuttle, ui_theme as theme
from main_window import shuttle_page
from main_window.hotkey_status import HotkeyStatus


@dataclass(frozen=True)
class Page:
    title: str          # 分頁全名，也是程式認分頁用的名稱
    short: str          # 選單縮窄時的兩個字
    icon: str           # Segoe 圖示字體的字元


PAGES = (
    Page("總覽", "總覽", "\ue787"),
    Page("診斷書", "診斷", "\ue8a5"),
    Page("門診動態", "門診", "\ue716"),
    Page("接駁車資訊", "接駁", "\ue806"),
    Page("小工具", "工具", "\ue90f"),
    Page("縮寫速寫", "縮寫", "\ue765"),
    Page("休閒模式", "休閒", "\ue7fc"),
    Page("設定", "設定", "\ue713"),
)
#: 設定不常用，和上面隔開
_GAP_BEFORE = "設定"
#: 下面那一區的文字從 SIDE 開始，第二欄再往右 SECOND；接駁車、值班、燈號都用同一條線，才不會參差不齊（使用者 2026-12-24）
SIDE, SECOND = 20, 66
_DOTS = {"ready": theme.GOOD, "busy": theme.LINK, "skipped": theme.NEAR.ink, "off": theme.FADED,
         "loading": theme.FADED, "failed": theme.STOPPED.ink}


class NavList(tk.Canvas):
    """分頁選單。可以用 Tab 移到，再用上下鍵換頁。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_open: Callable[[str], None]) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0, takefocus=True,
                         cursor="hand2")
        self._fonts, self._open = fonts, on_open
        self._current, self._hover, self._narrow = PAGES[0].title, "", False
        self._focused = False
        self._unsaved = ""                    # 有修改還沒儲存的分頁
        self._tops: list[tuple[int, Page]] = []
        self.bind("<Button-1>", self._clicked)
        self.bind("<Motion>", lambda e: self._point_at(self._page_at(e.y)))
        self.bind("<Leave>", lambda _e: self._point_at(""))
        self.bind("<Up>", lambda _e: self._step(-1))
        self.bind("<Down>", lambda _e: self._step(1))
        self.bind("<FocusIn>", lambda _e: self._focus(True))
        self.bind("<FocusOut>", lambda _e: self._focus(False))

    def arrange(self, width: int, narrow: bool) -> None:
        f = self._fonts
        self._narrow = narrow
        self._row = f.px(44 if narrow else 32)
        top, self._tops = f.px(8), []
        for page in PAGES:
            if page.title == _GAP_BEFORE:
                top += f.px(6 if narrow else 14)
            self._tops.append((top, page))
            top += self._row
        self.configure(width=width, height=top)
        self._draw()

    def select(self, title: str) -> None:
        if title != self._current:
            self._current = title
            self._draw()

    def mark(self, title: str, unsaved: bool) -> None:
        """在這一頁旁邊標示「未儲存」。"""
        mark = title if unsaved else ""
        if mark != self._unsaved:
            self._unsaved = mark
            self._draw()

    def _page_at(self, y: int) -> str:
        return next((p.title for top, p in self._tops if top <= y < top + self._row), "")

    def _point_at(self, title: str) -> None:
        if title != self._hover:
            self._hover = title
            self._draw()

    def _focus(self, focused: bool) -> None:
        self._focused = focused
        self._draw()

    def _clicked(self, event: Any) -> None:
        title = self._page_at(event.y)
        if title:
            self._open(title)

    def _step(self, by: int) -> str:
        titles = [p.title for p in PAGES]
        self._open(titles[(titles.index(self._current) + by) % len(titles)])
        return "break"

    def _draw(self) -> None:
        self.delete("all")
        f, width = self._fonts, int(self["width"])
        side = f.px(4 if self._narrow else 10)
        icon = f.icon(16)
        for top, page in self._tops:
            on = page.title == self._current
            if on or page.title == self._hover:
                theme.rounded(self, side, top + 1, width - side, top + self._row - 1, f.px(6),
                              theme.SELECTED if on else theme.HOVER,
                              theme.LINK if on and self._focused else "")
            ink = theme.INK if on else theme.MUTED
            unsaved = page.title == self._unsaved
            if self._narrow:
                middle = top + self._row * (0.68 if icon else 0.5)
                if icon:
                    self.create_text(width / 2, top + self._row * 0.32, text=page.icon, font=icon, fill=ink)
                self.create_text(width / 2, middle, text="未儲存" if unsaved else page.short, font=f.get(12, on),
                                 fill=theme.NEAR.ink if unsaved else ink)
            else:
                middle = top + self._row / 2
                if icon:
                    self.create_text(side + f.px(16), middle, text=page.icon, font=icon, fill=ink)
                self.create_text(side + f.px(34 if icon else 12), middle, text=page.title, anchor="w",
                                 font=f.get(14, on), fill=ink)
                if unsaved:
                    self.create_text(width - side - f.px(8), middle, text="未儲存", anchor="e", font=f.get(12),
                                     fill=theme.NEAR.ink)


def duty_title(text: str) -> str:
    """'今日(12/22 週二) 值班:' → '今日值班　12/22 週二'；看不懂的原樣顯示。"""
    found = re.fullmatch(r"(\S+?)\((.+?)\)\s*值班:", text.strip())
    return f"{found[1]}值班　{found[2]}" if found else text


class ShuttleLine(tk.Canvas):
    """值班上面的一行：往急重症中心的下一班還有幾分鐘。顏色和接駁車頁相同，點了就到那一頁。

    底色和選單選到的那一塊一樣寬、一樣圓角；裡面的字對齊下面值班的兩欄。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_open: Callable[[], None], now: Callable[[], datetime] = datetime.now) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0, cursor="hand2")
        self._fonts, self._now, self.narrow, self._over = fonts, now, False, False
        self.shown: tuple[str, theme.Tone, bool] = ("", theme.NORMAL, False)
        self.bind("<Button-1>", lambda _e: on_open())
        self.bind("<Enter>", lambda _e: self._point(True))
        self.bind("<Leave>", lambda _e: self._point(False))
        self._tick()

    def _tick(self) -> None:
        self.show()
        now = datetime.now()
        self.after(60_100 - now.second * 1000 - now.microsecond // 1000, self._tick)

    def _point(self, over: bool) -> None:
        self._over = over
        self._draw()

    def show(self) -> None:
        now = self._now()
        first, today = next(shuttle.departures(shuttle.LINES[0].there, now)).at, now.date()
        left, tone = shuttle.minutes_left(first, now), theme.NORMAL
        if first.date() != today:
            words = "假日請確認" if shuttle.is_holiday(today) else "今天沒車了" if shuttle.LINES[0].there.times(today) else "今天沒有車"
        else:
            words, tone = shuttle_page.left_text(left), shuttle_page.tone(left)
        shown = words, tone, left <= shuttle_page.SOON and first.date() == today
        if shown != self.shown:                             # 一分鐘看一次，有變才重畫
            self.shown = shown
            self._draw()

    def arrange(self, width: int, narrow: bool) -> None:
        self.narrow = narrow
        self.configure(width=width, height=self._fonts.px(40 if narrow else 30))
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        f, (words, tone, soon) = self._fonts, self.shown
        width, tall = int(self["width"]), int(self["height"])
        edge = f.px(4 if self.narrow else 10)
        fill = tone.fill if soon else theme.HOVER if self._over else ""
        if fill:
            theme.rounded(self, edge, 0, width - edge, tall - 1, f.px(6), fill)
        ink, quiet = (tone.ink, tone.ink) if soon else (theme.INK, theme.MUTED)
        if self.narrow:
            self.create_text(f.px(8), tall * 0.3, text="往急重症", anchor="w", font=f.get(12), fill=quiet)
            self.create_text(f.px(8), tall * 0.72, text=words, anchor="w", font=f.get(12, soon), fill=ink)
        else:
            self.create_text(f.px(SIDE), tall / 2, text="往急重症", anchor="w", font=f.get(13), fill=quiet)
            self.create_text(f.px(SIDE) + f.px(SECOND), tall / 2, text=words, anchor="w", font=f.get(13, soon), fill=ink)


class KeyList(tk.Canvas):
    """每個熱鍵做什麼，一行一個；按鍵和說明對齊上面值班、燈號的兩欄。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, background: str = theme.WINDOW) -> None:
        super().__init__(parent, background=background, highlightthickness=0, borderwidth=0, width=1, height=1)
        self._fonts, self.pairs = fonts, ()

    def show(self, keys: tuple[tuple[str, str], ...], inset: int = 0) -> None:
        self.pairs = keys
        self.delete("all")
        f, font = self._fonts, self._fonts.get(13)
        line = f.px(19)
        for row, (key, what) in enumerate(keys):
            y = inset + line * (row + 0.5)
            self.create_text(inset, y, text=key, anchor="w", font=font, fill=theme.MUTED)
            self.create_text(inset + f.px(SECOND), y, text=what, anchor="w", font=font, fill=theme.INK)
        box = self.bbox("all") or (0, 0, 0, 0)
        self.configure(width=box[2] + inset, height=line * len(keys) + 2 * inset)


class Sidebar(tk.Frame):
    """由上到下：分頁選單、接駁車、值班、上下班燈號、熱鍵狀態與按鍵說明、版本。

    視窗不夠高（或選單縮窄）時按鍵說明收起來，滑鼠移到「熱鍵可用」上才顯示。"""

    WIDE, NARROW = 188, 72

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_open: Callable[[str], None],
                 duty: tuple[tuple[tk.StringVar, tk.StringVar, tk.StringVar], ...], version: tk.StringVar) -> None:
        super().__init__(parent, background=theme.WINDOW)
        self.pack_propagate(False)
        self._fonts, self._duty, self._version_text = fonts, duty, version
        self._no_text = tk.StringVar(self)
        self._titles = [(tk.StringVar(self), tk.StringVar(self)) for _one in duty]     # 「今日值班」和「12/22 週二」各在一欄
        for shown, (head, _name, _vs) in zip(self._titles, duty, strict=True):
            def split(*_a: Any, shown: tuple[tk.StringVar, tk.StringVar] = shown, head: tk.StringVar = head) -> None:
                for var, text in zip(shown, (*duty_title(head.get()).split("　", 1), ""), strict=False):
                    var.set(text)

            split()
            head.trace_add("write", split)
        self._narrow: bool | None = None
        self._state = HotkeyStatus("loading", "熱鍵載入中")
        self.nav = NavList(self, fonts, on_open)
        self.nav.pack(side="top", anchor="nw")

        self._version = tk.Label(self, textvariable=version, font=fonts.get(11), background=theme.WINDOW,
                                 foreground=theme.FADED, anchor="w", padx=0, pady=0, borderwidth=0)
        self._version.pack(side="bottom", fill="x")
        self._hotkey = tk.Frame(self, background=theme.WINDOW)
        self._hotkey.pack(side="bottom", fill="x")
        self._hotkey.columnconfigure(2, weight=1)
        self._head = tk.Label(self._hotkey, text="熱鍵", font=fonts.get(13), background=theme.WINDOW, foreground=theme.MUTED,
                              anchor="w", padx=0, pady=0, borderwidth=0)
        self._dot = tk.Canvas(self._hotkey, width=fonts.px(10), height=fonts.px(10), background=theme.WINDOW,
                              highlightthickness=0)
        self._dot.create_oval(0, 0, fonts.px(9), fonts.px(9), outline="", fill=theme.FADED, tags="dot")
        self._title = tk.Label(self._hotkey, font=fonts.get(13), background=theme.WINDOW, foreground=theme.INK,
                               anchor="w", justify="left", padx=0, pady=0, borderwidth=0)
        self._hint = tk.Label(self, font=fonts.get(12), background=theme.WINDOW, foreground=theme.MUTED,
                              anchor="w", justify="left", padx=0, pady=0, borderwidth=0)
        self._keys = KeyList(self._hotkey, fonts)
        self._keys_popup: KeyList | None = None
        self._keys_inline = False
        self._hotkey.bind("<Enter>", lambda _e: self._pop_keys(True))
        self._hotkey.bind("<Leave>", self._left_hotkeys)
        self.bind("<Configure>", lambda _e: self._fit_keys())
        self.lights = tk.Canvas(self, background=theme.WINDOW, highlightthickness=0, cursor="hand2",
                                height=fonts.px(24))
        self.lights.pack(side="bottom", anchor="w")
        self._clock = self.lights.create_text(0, 0, text="打卡", anchor="w", font=fonts.get(13), fill=theme.MUTED)
        self.light_in, self.text_in, self.light_out, self.text_out = (
            self.lights.create_oval(0, 0, 0, 0, fill="gray", outline="gray"),
            self.lights.create_text(0, 0, text="上班", anchor="w", font=fonts.get(13), fill=theme.INK),
            self.lights.create_oval(0, 0, 0, 0, fill="gray", outline="gray"),
            self.lights.create_text(0, 0, text="下班", anchor="w", font=fonts.get(13), fill=theme.INK))
        self._line = tk.Frame(self, background=theme.LINE, height=1)
        self._line.pack(side="bottom", fill="x")
        self._duty_box = tk.Frame(self, background=theme.WINDOW)
        self._duty_box.pack(side="bottom", fill="x")
        self.shuttle = ShuttleLine(self, fonts, lambda: on_open("接駁車資訊"))
        self.shuttle.pack(side="bottom", anchor="w")
        self.arrange(False)

    def arrange(self, narrow: bool) -> None:
        """換成寬的或窄的排法；沒變就不動。"""
        if narrow == self._narrow:
            return
        self._narrow = narrow
        f = self._fonts
        width, side = f.px(self.NARROW if narrow else self.WIDE), f.px(8 if narrow else SIDE)
        self.configure(width=width)
        self.nav.arrange(width, narrow)
        # 窄的放不下版本號；視窗標題也有
        self._version.configure(textvariable=self._no_text if narrow else self._version_text)
        self._version.pack_configure(padx=(side, 0), pady=(f.px(6), f.px(8)))
        self._hotkey.pack_configure(padx=(side, f.px(4)), pady=(f.px(4), 0))
        self._duty_box.pack_configure(padx=(side, 0), pady=0)
        self._line.pack_configure(padx=(side, f.px(8 if narrow else 12)), pady=f.px(3 if narrow else 8))
        self.shuttle.pack_configure(pady=(0, f.px(2 if narrow else 8)))
        self.shuttle.arrange(width, narrow)
        self._place_lights(side, narrow)
        self._place_duty(narrow)
        self._place_hotkey(width - side - f.px(6), narrow)
        self._show_title()

    def _place_lights(self, side: int, narrow: bool) -> None:
        f, r, gap = self._fonts, self._fonts.px(9), self._fonts.px(15)
        spots = ((side, 0), (side, 1)) if narrow else ((side + f.px(SECOND), 0), (side + f.px(SECOND + 48), 0))
        self.lights.itemconfigure(self._clock, state="hidden" if narrow else "normal")
        self.lights.coords(self._clock, side, f.px(12))
        line = f.px(20)
        for (x, row), light, text in zip(spots, (self.light_in, self.light_out), (self.text_in, self.text_out),
                                         strict=True):
            middle = f.px(12) + row * line
            self.lights.coords(light, x, middle - r / 2, x + r, middle + r / 2)
            self.lights.coords(text, x + gap, middle)
        self.lights.configure(width=f.px(self.NARROW if narrow else self.WIDE),
                              height=f.px(24) + (line if narrow else 0))

    def _place_duty(self, narrow: bool) -> None:
        for old in self._duty_box.winfo_children():
            old.destroy()
        f = self._fonts

        def label(var: tk.StringVar, ink: str, parent: tk.Misc = self._duty_box) -> tk.Label:
            return tk.Label(parent, textvariable=var, font=f.get(12 if narrow else 13), foreground=ink,
                            background=theme.WINDOW, anchor="w", padx=0, pady=0, borderwidth=0)

        def names(var: tk.StringVar, row: int, column: int) -> None:
            """「VS 李威儒」：前面兩個字淡一點。"""
            line = tk.Frame(self._duty_box, background=theme.WINDOW)
            line.grid(row=row, column=column, sticky="w")
            tk.Label(line, text="VS", font=f.get(12 if narrow else 13), foreground=theme.MUTED, background=theme.WINDOW,
                     padx=0, pady=0, borderwidth=0).pack(side="left", padx=(0, f.px(4)))
            label(var, theme.INK, line).pack(side="left")

        self._duty_box.columnconfigure(0, minsize=0 if narrow else f.px(SECOND))
        for i, (_head, name, vs) in enumerate(self._duty):
            above, row = f.px((9 if narrow else 10) if i else 0), i * 3
            if narrow:
                tk.Label(self._duty_box, text=("今日", "週六")[i], font=f.get(12), foreground=theme.MUTED,
                         background=theme.WINDOW, padx=0, pady=0, borderwidth=0).grid(row=row, column=0, sticky="w", pady=(above, f.px(1)))
            else:
                for column, var in enumerate(self._titles[i]):
                    label(var, theme.MUTED).grid(row=row, column=column, sticky="w", pady=(above, 0))
            label(name, theme.INK).grid(row=row + 1, column=0 if narrow else 1, sticky="w", pady=f.px(0 if narrow else 1))
            names(vs, row + 2, 0 if narrow else 1)

    def _place_hotkey(self, width: int, narrow: bool) -> None:
        f = self._fonts
        if narrow:
            self._head.grid_forget()
        else:
            self._head.grid(row=0, column=0, sticky="nw")
        self._hotkey.columnconfigure(0, minsize=0 if narrow else f.px(SECOND))
        self._dot.grid(row=0, column=0 if narrow else 1, sticky="nw", padx=(0, f.px(5)), pady=(f.px(4), 0))
        self._title.grid(row=1 if narrow else 0, column=0 if narrow else 2, sticky="w", columnspan=3 if narrow else 1)
        self._title.configure(wraplength=width if narrow else width - f.px(SECOND + 15), font=f.get(12, True) if narrow else f.get(13))
        self._hint.configure(wraplength=width)
        self._fit_keys()

    def _show_title(self) -> None:
        """寬的時候前面已經寫了「熱鍵」，後面只寫「可用」「載入中」。"""
        text = self._state.title
        self._title.configure(text=text if self._narrow else text.removeprefix("HIS ").removeprefix("熱鍵"),
                              foreground=_DOTS[self._state.kind] if self._state.kind in ("skipped", "failed") else theme.INK)

    def show_hotkeys(self, state: HotkeyStatus) -> None:
        if state == self._state:
            return
        self._state = state
        self._dot.itemconfigure("dot", fill=_DOTS[state.kind])
        self._show_title()
        self._show_hint()

    def show_keys(self, text: str) -> None:
        """`text`：「F1–F3 照光　F4 醫令…」，其他的字不理會。"""
        self._keys.show(tuple(re.findall(r"(F\d+(?:–F\d+)?) (\S+)", text)))
        self._fit_keys()

    def _fit_keys(self) -> None:
        """放得下才把按鍵說明排在下面。"""
        rest = (self.nav, self.shuttle, self._duty_box, self._line, self.lights, self._title, self._version)
        used = sum(part.winfo_reqheight() for part in rest) + self._fonts.px(50)      # 50：各區之間的留白
        self._keys_inline = bool(self._keys.pairs) and not self._narrow and used + self._keys.winfo_reqheight() <= self.winfo_height()
        if self._keys_inline:
            self._keys.grid(row=2, column=0, columnspan=3, sticky="w", pady=(self._fonts.px(3), 0))
            self._pop_keys(False)
        else:
            self._keys.grid_remove()
        self._show_hint()

    def _show_hint(self) -> None:
        """說明和訊息先借用最下面版本號那一行，按鍵說明不必收起來；字多才蓋在按鍵說明上。出現和消失時，上面的值班都不會跟著跳。"""
        text, f = self._state.hint, self._fonts
        if self._narrow and len(text) > 24:
            text = text[:23] + "…"
        self._hint.configure(text=text)
        self._hint.place_forget()
        self._hint.grid_forget()
        tall = self._hint.winfo_reqheight()
        below = self._keys_inline and tall <= self._version.winfo_reqheight() + f.px(14)
        covers = self._keys_inline and not below and tall <= self._keys.winfo_reqheight()
        if self._keys_inline:
            if below or covers or not text:
                self._keys.grid()
            else:
                self._keys.grid_remove()                    # 院外模式只列 F7 一行，蓋不住更長的說明：改成只寫說明
        if not text:
            return
        self._hint.configure(anchor="w" if below else "nw")
        if below:
            self._hint.place(in_=self._version, x=0, rely=0.5, anchor="w", relwidth=1)
        elif covers:
            self._hint.place(in_=self._keys, x=0, y=0, relwidth=1, relheight=1, width=f.px(self.WIDE - SIDE) - self._keys.winfo_reqwidth())
        else:
            self._hint.grid(in_=self._hotkey, row=2, column=0, columnspan=3, sticky="w")
        tk.Misc.tkraise(self._hint)

    def _left_hotkeys(self, event: Any) -> None:
        """移到裡面的字上也會收到離開；真的出去了才收起來。"""
        if not (0 <= event.x < self._hotkey.winfo_width() and 0 <= event.y < self._hotkey.winfo_height()):
            self._pop_keys(False)

    def _pop_keys(self, shown: bool) -> None:
        if self._keys_popup is not None:
            self._keys_popup.destroy()
            self._keys_popup = None
        if not shown or self._keys_inline or not self._keys.pairs:
            return
        window = self.winfo_toplevel()
        popup = self._keys_popup = KeyList(window, self._fonts, theme.SURFACE)
        popup.configure(highlightthickness=1, highlightbackground=theme.LINE)
        popup.show(self._keys.pairs, self._fonts.px(10))
        popup.place(x=self._hotkey.winfo_rootx() - window.winfo_rootx(), y=self._hotkey.winfo_rooty() - window.winfo_rooty(),
                    anchor="sw")
        tk.Misc.tkraise(popup)
