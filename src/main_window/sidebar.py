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
from main_window.page_art import PageArt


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
#: 下面那一區：文字從 SIDE 開始；三個燈號和三欄鍵帽都隔 STEP，才會上下對齊
SIDE, STEP = 18, 53
#: 熱鍵說明一格的高度
_KEY_ROW = 49
_KEY_EDGE = "#CFC9C1"        # 鍵帽的框和下緣
_DOTS = {"ready": theme.GOOD, "busy": theme.LINK, "skipped": theme.NEAR.ink, "off": theme.FADED,
         "loading": theme.FADED, "failed": theme.STOPPED.ink}


class Brand(tk.Canvas):
    """最上面的小標誌和名稱。選單縮窄時只有標誌。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0)
        self._fonts, self._art = fonts, PageArt(self)

    def arrange(self, width: int, narrow: bool) -> None:
        f = self._fonts
        self.configure(width=width, height=f.px(44))
        self.delete("all")
        middle = f.px(25)
        self.create_image(width // 2 if narrow else f.px(29), middle, image=self._art.mark(f.px(26)))
        if not narrow:
            self.create_text(f.px(50), middle, text="中國醫皮膚科", anchor="w", font=f.get(15, True), fill=theme.INK)


class NavList(tk.Canvas):
    """分頁選單。可以用 Tab 移到，再用上下鍵換頁。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_open: Callable[[str], None]) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0, takefocus=True,
                         cursor="hand2")
        self._fonts, self._open, self._art = fonts, on_open, PageArt(self)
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
        for top, page in self._tops:
            on = page.title == self._current
            if on or page.title == self._hover:
                theme.rounded(self, side, top + 1, width - side, top + self._row - 1, f.px(6),
                              theme.SELECTED if on else theme.HOVER,
                              theme.LINK if on and self._focused else "")
            ink = theme.INK if on else theme.MUTED
            icon = self._art.icon(page.title, f.px(18), theme.TODAY if on else theme.FADED)
            unsaved = page.title == self._unsaved
            if self._narrow:
                self.create_image(width // 2, top + round(self._row * 0.32), image=icon)
                self.create_text(width / 2, top + self._row * 0.7, text="未儲存" if unsaved else page.short, font=f.get(12, on),
                                 fill=theme.NEAR.ink if unsaved else ink)
            else:
                middle = top + self._row / 2
                self.create_image(side + f.px(18), round(middle), image=icon)
                self.create_text(side + f.px(36), middle, text=page.title, anchor="w",
                                 font=f.get(14, on), fill=ink)
                if unsaved:
                    self.create_text(width - side - f.px(8), middle, text="未儲存", anchor="e", font=f.get(12),
                                     fill=theme.NEAR.ink)


def duty_day(text: str) -> tuple[str, str]:
    """'今日(12/22 週二) 值班:' → ('今天', '12/22')，'當週(12/26 週六) 值班:' → ('週六', '12/26')；看不懂的原樣顯示。"""
    found = re.fullmatch(r"(\S+?)\((\S+) (\S+?)\)\s*值班:", text.strip())
    if not found:
        return text.replace(" 值班:", "").replace("值班:", "").strip(), ""
    return "今天" if found[1] == "今日" else found[3], found[2]


class DutyCard(tk.Canvas):
    """值班：左邊今天、右邊週六，各一位住院醫師和一位主治醫師。選單縮窄時改成上下排、不畫外框。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, duty: tuple[tuple[tk.StringVar, tk.StringVar, tk.StringVar], ...]) -> None:
        super().__init__(parent, background=theme.WINDOW, highlightthickness=0, borderwidth=0, width=1, height=1)
        self._fonts, self._duty, self._narrow, self._waiting = fonts, duty, False, ""
        for texts in duty:
            for var in texts:
                var.trace_add("write", self._changed)

    def _changed(self, *_a: Any) -> None:
        """六段文字常常一起換，等手邊的事做完再畫一次。"""
        if not self._waiting:
            self._waiting = self.after_idle(self._draw)

    def arrange(self, width: int, narrow: bool) -> None:
        self._narrow = narrow
        self.configure(width=width, height=self._fonts.px(118 if narrow else 92))
        self._draw()

    def _fit(self, x: float, y: float, text: str, room: float, size: int, ink: str, bold: bool = False) -> None:
        """放不下時先縮小字，還是放不下才省略。"""
        f = self._fonts
        while size > 11 and f.get(size, bold).measure(text) > room:
            size -= 1
        font = f.get(size, bold)
        if font.measure(text) > room:
            while text and font.measure(text + "…") > room:
                text = text[:-1]
            text += "…"
        self.create_text(x, y, text=text, anchor="w", font=font, fill=ink)

    def _draw(self) -> None:
        self._waiting = ""
        self.delete("all")
        f, width = self._fonts, int(self["width"])
        shown = [(duty_day(head.get()), name.get(), vs.get()) for head, name, vs in self._duty]
        if self._narrow:
            for i, ((day, _date), name, vs) in enumerate(shown):
                x, top, room = f.px(8), f.px(i * 58), width - f.px(10)
                self._fit(x, top + f.px(9), day, room, 12, theme.MUTED)
                self._fit(x, top + f.px(26), name, room, 12, theme.INK)
                self._fit(x, top + f.px(43), vs, room, 12, theme.INK)
            return
        theme.rounded(self, f.px(10), 1, width - f.px(10), f.px(90), f.px(8), theme.SURFACE, theme.LINE)
        middle = width // 2
        self.create_line(middle, f.px(12), middle, f.px(79), fill=theme.LINE)
        for i, ((day, date), name, vs) in enumerate(shown):
            x, today = (middle + f.px(9) if i else f.px(SIDE)), i == 0
            room = (width - f.px(12) if i else middle - f.px(4)) - x
            font = f.get(12, today)
            self.create_text(x, f.px(18), text=day, anchor="w", font=font, fill=theme.LINK if today else theme.MUTED)
            self.create_text(x + font.measure(day) + f.px(5), f.px(18), text=date, anchor="w", font=f.get(12), fill=theme.MUTED)
            self._fit(x, f.px(44), name, room, 13, theme.INK, today)
            self.create_text(x, f.px(69), text="VS", anchor="w", font=f.get(12), fill=theme.MUTED)
            beside = f.get(12).measure("VS") + f.px(4)
            self._fit(x + beside, f.px(69), vs, room - beside, 13, theme.INK, today)


class ShuttleLine(tk.Canvas):
    """值班下面的一行：往急重症中心的下一班還有幾分鐘。顏色和接駁車頁相同，點了就到那一頁。

    底色和值班卡、選單選到的那一塊一樣寬、一樣圓角。"""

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
            words = "今天沒車了" if shuttle.LINES[0].there.times(today) else "今天沒有車"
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
            coming = words[0].isdigit() or words == "開車中"
            self.create_text(f.px(SIDE), tall / 2, text="往急重症", anchor="w", font=f.get(12), fill=quiet)
            self.create_text(width - f.px(SIDE), tall / 2, text=words, anchor="e", font=f.get(14 if coming else 13, coming),
                             fill=ink if soon or not coming else theme.LINK)


class KeyList(tk.Canvas):
    """每個熱鍵做什麼：三欄鍵帽，用途寫在鍵的下面，和鍵盤上看到的一樣。"""

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, background: str = theme.WINDOW) -> None:
        super().__init__(parent, background=background, highlightthickness=0, borderwidth=0, width=1, height=1)
        self._fonts, self.pairs = fonts, ()

    def show(self, keys: tuple[tuple[str, str], ...], inset: int = 0) -> None:
        self.pairs = keys
        self.delete("all")
        f = self._fonts
        wide, tall, row = f.px(46), f.px(22), f.px(_KEY_ROW)
        for i, (key, what) in enumerate(keys):
            x, y = inset + i % 3 * f.px(STEP), inset + i // 3 * row + 1
            theme.rounded(self, x, y + f.px(2), x + wide, y + tall + f.px(2), f.px(5), _KEY_EDGE)
            theme.rounded(self, x, y, x + wide, y + tall, f.px(5), theme.SURFACE, _KEY_EDGE)
            self.create_text(x + wide / 2, y + tall / 2, text=key, font=f.get(11, True), fill=theme.INK)
            self.create_text(x + wide / 2, y + f.px(34), text=what, font=f.get(12), fill=theme.MUTED)
        self.configure(width=2 * inset + 2 * f.px(STEP) + wide + 1, height=row * -(-len(keys) // 3) + 2 * inset)


class Sidebar(tk.Frame):
    """由上到下：分頁選單、值班、接駁車、三個燈號（上班、下班、熱鍵）、按鍵說明、版本（使用者 2026-12-25 選的「丙」）。

    熱鍵平常只亮一個燈；不能用、沒有執行或有訊息時，才在燈號下面寫出來。
    視窗不夠高（或選單縮窄）時按鍵說明收起來，滑鼠移到「熱鍵」上才顯示。"""

    WIDE, NARROW = 188, 72

    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, on_open: Callable[[str], None],
                 duty: tuple[tuple[tk.StringVar, tk.StringVar, tk.StringVar], ...], version: tk.StringVar) -> None:
        super().__init__(parent, background=theme.WINDOW)
        self.pack_propagate(False)
        self._fonts, self._duty, self._version_text = fonts, duty, version
        self._no_text = tk.StringVar(self)
        self._narrow: bool | None = None
        self._state = HotkeyStatus("loading", "熱鍵載入中")
        self.brand = Brand(self, fonts)
        self.brand.pack(side="top", anchor="nw")
        self.nav = NavList(self, fonts, on_open)
        self.nav.pack(side="top", anchor="nw")

        self._version = tk.Label(self, textvariable=version, font=fonts.get(12), background=theme.WINDOW,
                                 foreground=theme.FADED, anchor="w", padx=0, pady=0, borderwidth=0)
        self._version.pack(side="bottom", fill="x")
        self._keys_box = tk.Frame(self, background=theme.WINDOW)
        self._keys_box.pack(side="bottom", fill="x")
        self._says = tk.Frame(self._keys_box, background=theme.WINDOW)
        self._title = tk.Label(self._says, background=theme.WINDOW, foreground=theme.INK,
                               anchor="w", justify="left", padx=0, pady=0, borderwidth=0)
        self._hint = tk.Label(self._says, font=fonts.get(12), background=theme.WINDOW, foreground=theme.MUTED,
                              anchor="w", justify="left", padx=0, pady=0, borderwidth=0)
        self._title.pack(fill="x")
        self._hint.pack(fill="x")
        self._keys = KeyList(self._keys_box, fonts)
        self._keys_popup: KeyList | None = None
        self._keys_inline = False
        self.bind("<Configure>", lambda _e: self._fit_keys())
        self._row = tk.Frame(self, background=theme.WINDOW)
        self._row.pack(side="bottom", fill="x")
        self.lights = tk.Canvas(self._row, background=theme.WINDOW, highlightthickness=0, cursor="hand2")
        self.light_in, self.text_in, self.light_out, self.text_out = (
            self.lights.create_oval(0, 0, 0, 0, fill="gray", outline="gray"),
            self.lights.create_text(0, 0, text="上班", anchor="w", font=fonts.get(13), fill=theme.INK),
            self.lights.create_oval(0, 0, 0, 0, fill="gray", outline="gray"),
            self.lights.create_text(0, 0, text="下班", anchor="w", font=fonts.get(13), fill=theme.INK))
        # 上班、下班點了會開帳號設定，熱鍵不會，所以另外一張
        self._hotkey = tk.Canvas(self._row, background=theme.WINDOW, highlightthickness=0)
        self._dot = self._hotkey.create_oval(0, 0, 0, 0, outline="", fill=theme.FADED)
        self._word = self._hotkey.create_text(0, 0, text="熱鍵", anchor="w", font=fonts.get(13), fill=theme.INK)
        self._hotkey.bind("<Enter>", lambda _e: self._pop_keys(True))
        self._hotkey.bind("<Leave>", lambda _e: self._pop_keys(False))
        self._line = tk.Frame(self, background=theme.LINE, height=1)
        self._line.pack(side="bottom", fill="x")
        self.shuttle = ShuttleLine(self, fonts, lambda: on_open("接駁車資訊"))
        self.shuttle.pack(side="bottom", anchor="w")
        self.duty = DutyCard(self, fonts, duty)
        self.duty.pack(side="bottom", anchor="w")
        self.arrange(False)

    def arrange(self, narrow: bool) -> None:
        """換成寬的或窄的排法；沒變就不動。"""
        if narrow == self._narrow:
            return
        self._narrow = narrow
        f = self._fonts
        width, side = f.px(self.NARROW if narrow else self.WIDE), f.px(8 if narrow else SIDE)
        self.configure(width=width)
        self.brand.arrange(width, narrow)
        self.nav.arrange(width, narrow)
        # 窄的放不下版本號；視窗標題也有
        self._version.configure(textvariable=self._no_text if narrow else self._version_text)
        self._version.pack_configure(padx=(side, 0), pady=(f.px(4), f.px(8)))
        self._keys_box.pack_configure(padx=(side, 0), pady=0)
        self._line.pack_configure(padx=side, pady=f.px(3 if narrow else 5))
        self.shuttle.pack_configure(pady=(f.px(2 if narrow else 4), 0))
        self.shuttle.arrange(width, narrow)
        self.duty.arrange(width, narrow)
        self._place_lights(side, narrow)
        room = width - side - f.px(6 if narrow else SIDE)
        self._title.configure(wraplength=room, font=f.get(12 if narrow else 13, True))
        self._hint.configure(wraplength=room)
        self._fit_keys()

    def _place_lights(self, side: int, narrow: bool) -> None:
        f, r, gap, line = self._fonts, self._fonts.px(8), self._fonts.px(12), self._fonts.px(20)
        middle = f.px(12)

        def put(canvas: tk.Canvas, light: int, text: int, x: int, y: int) -> None:
            canvas.coords(light, x, y - r / 2, x + r, y + r / 2)
            canvas.coords(text, x + gap, y)

        put(self.lights, self.light_in, self.text_in, side, middle)
        put(self.lights, self.light_out, self.text_out, side if narrow else side + f.px(STEP), middle + (line if narrow else 0))
        width, both = f.px(self.NARROW if narrow else self.WIDE), side + 2 * f.px(STEP)
        self.lights.configure(width=width if narrow else both, height=2 * line + f.px(4) if narrow else f.px(24))
        self._hotkey.configure(width=width if narrow else width - both, height=line if narrow else f.px(24))
        put(self._hotkey, self._dot, self._word, side if narrow else 0, f.px(9) if narrow else middle)
        self.lights.pack(side="top" if narrow else "left", anchor="w")
        self._hotkey.pack(side="top" if narrow else "left", anchor="w")

    def show_hotkeys(self, state: HotkeyStatus) -> None:
        if state == self._state:
            return
        self._state = state
        self._hotkey.itemconfigure(self._dot, fill=_DOTS[state.kind])
        self._title.configure(text=state.title,
                              foreground=_DOTS[state.kind] if state.kind in ("skipped", "failed") else theme.INK)
        self._show_hint()

    def show_keys(self, text: str) -> None:
        """`text`：「F1–F3 照光　F4 醫令…」，其他的字不理會。"""
        self._keys.show(tuple(re.findall(r"(F\d+(?:–F\d+)?) (\S+)", text)))
        self._fit_keys()

    def _fit_keys(self) -> None:
        """放得下才把按鍵說明排在下面；連值班都快放不下時，先收起最上面的標誌。"""
        rest = [self.nav, self.duty, self.shuttle, self._line, self.lights, self._version, *([self._hotkey] if self._narrow else [])]
        used = sum(part.winfo_reqheight() for part in rest)
        if used + self.brand.winfo_reqheight() + self._fonts.px(16) <= self.winfo_height():
            self.brand.pack(side="top", anchor="nw", before=self.nav)
            used += self.brand.winfo_reqheight()
        else:
            self.brand.pack_forget()
        used += self._fonts.px(40)                        # 各區之間的留白
        self._keys_inline = bool(self._keys.pairs) and not self._narrow and used + self._keys.winfo_reqheight() <= self.winfo_height()
        if self._keys_inline:
            self._pop_keys(False)
        self._show_hint()

    def _show_hint(self) -> None:
        """熱鍵有話要說時寫在燈號下面；排得下就蓋住整排的鍵，出現和消失時上面的值班才不會跟著跳。"""
        state, says = self._state, self._says
        text = state.hint
        if self._narrow and len(text) > 24:
            text = text[:23] + "…"
        self._hint.configure(text=text)
        if text:
            self._hint.pack(fill="x")
        else:
            self._hint.pack_forget()
        says.place_forget()
        says.pack_forget()
        self._keys.pack_forget()
        speaks = bool(text) or state.kind != "ready"
        row = self._fonts.px(_KEY_ROW)
        rows = -(-(self._title.winfo_reqheight() + (self._hint.winfo_reqheight() if text else 0)) // row)
        covers = self._keys_inline and rows * row <= self._keys.winfo_reqheight()
        if self._keys_inline and (covers or not speaks):
            self._keys.pack(anchor="w", pady=(self._fonts.px(6), 0))
        if speaks and covers:
            says.place(in_=self._keys, x=0, y=0, width=self._fonts.px(self.WIDE - SIDE), height=rows * row)
            tk.Misc.tkraise(says)
        elif speaks:
            says.pack(fill="x", pady=(self._fonts.px(3), 0))       # 院外模式只有 F7 一排，蓋不住兩行的說明：改成只寫說明
        elif not self._keys_inline:
            self._keys_box.configure(height=1)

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
        popup.place(x=self.winfo_rootx() - window.winfo_rootx() + self._fonts.px(8), y=self._hotkey.winfo_rooty() - window.winfo_rooty(),
                    anchor="sw")
        tk.Misc.tkraise(popup)
