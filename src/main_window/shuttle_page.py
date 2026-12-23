"""「接駁車」頁。上面是選到的路線：還有幾分鐘、停哪裡、整天時刻；下面一行一條，列出全部路線的下一班。

上方切換「從總院出發」和「回總院」，全部路線一起換方向。國定假日院方沒有公告，不列班次。剩 5 分鐘變黃、3 分鐘變紅。
每分鐘更新一次，看不到這一頁時就停。
"""
from __future__ import annotations

import itertools
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import ttk

from cmuh_common import shuttle, ui_theme as theme
from cmuh_common.shuttle import Departure, Line, Way
from cmuh_common.ui_layout import PAGE_WIDTH, ScrollArea

SOON, _NOW = 5, 3                                  # 剩幾分鐘時變黃、變紅
_CALM = theme.Tone(theme.INK, "#F3F2EF")
_YELLOW, _RED = theme.Tone("#4A3000", "#FFDD7A"), theme.Tone("#FFFFFF", "#C2382C")
_GONE = "#B4AFA9"                                   # 已經開走的班次
_DAYS = "一二三四五六日"
_ROW = 34                                           # 全部路線一列多高


def tone(minutes: int) -> theme.Tone:
    return _RED if minutes <= _NOW else _YELLOW if minutes <= SOON else _CALM


def left_text(minutes: int) -> str:
    return "開車中" if minutes <= 0 else f"{minutes} 分" if minutes < 60 else f"{minutes // 60} 小時 {minutes % 60} 分"


def later_text(coming: list[Departure], now: datetime) -> str:
    """大字那一班之後的三班；第一班寫還要多久，這班趕不上時馬上知道要等多久。"""
    if shuttle.is_holiday(now.date()):                  # 大字沒有寫時間，從下一個有車的第一班開始列
        return f"{day_text(coming[0].at, now)}  " + "   ".join(f"{one.at:%H:%M}" for one in coming[:3])
    words = [f"{one.at:%H:%M}" + ("（末班）" if one.last else "") for one in coming[1:4] if one.at.date() == coming[0].at.date()]
    if words and coming[1].at.date() == now.date():
        words[0] = f"{coming[1].at:%H:%M}（{left_text(shuttle.minutes_left(coming[1].at, now))}後" + ("，末班）" if coming[1].last else "）")
    return "接著  " + "   ".join(words) if words else ""


def why_none(way: Way, now: datetime) -> str:
    """今天沒有下一班的原因。"""
    if shuttle.is_holiday(now.date()):
        return "國定假日，請先向院方確認"
    return "今天已經開完" if way.times(now.date()) else "今天沒有車"


def day_text(at: datetime, now: datetime) -> str:
    days = (at.date() - now.date()).days
    return "今天" if days == 0 else "明天" if days == 1 else f"週{_DAYS[at.weekday()]}"


def kind_of(day: datetime) -> int:
    """這一天看哪一張時刻表：平日 0、週六 5、週日 6。"""
    return day.weekday() if day.weekday() > 4 else 0


class ShuttlePage(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, now: Callable[[], datetime] = datetime.now) -> None:
        super().__init__(parent)
        self._fonts, self._now, self._line, self._timer, self._waiting = fonts, now, shuttle.LINES[0], "", ""
        px = fonts.px
        area = ScrollArea(self, PAGE_WIDTH, centered=True)
        area.pack(fill="both", expand=True)

        head = ttk.Frame(area.body)
        head.pack(fill="x", pady=(0, px(12)))
        self.back = tk.BooleanVar(self, False)
        for text, value in (("從總院出發", False), ("回總院", True)):
            ttk.Radiobutton(head, text=text, value=value, variable=self.back, style="Choice.TRadiobutton", command=lambda: self.choose(self._line),
                            cursor="hand2").pack(side="left", padx=(0, px(6)))
        ttk.Label(head, text=f"依院方時刻表推算，不是車子的實際位置。核對日期 {shuttle.CHECKED:%Y/%m/%d}", style="Note.TLabel", padding=0).pack(side="right")

        card = ttk.Frame(area.body, style="Card.TFrame", padding=px(20))
        card.pack(fill="x")
        whole = tk.Frame(card, background=theme.SURFACE)
        self.next, self.stops, self.day = self._canvas(card, 264), self._canvas(card, 264), self._canvas(whole, 226)
        self._card, self._whole, self._narrow = card, whole, None
        card.bind("<Configure>", lambda e: self._arrange(e.width < px(1000)))
        self._arrange(False)
        top = tk.Frame(whole, background=theme.SURFACE)
        top.pack(fill="x", pady=(0, px(6)))
        tk.Label(top, text="整天發車時間", font=fonts.get(15, bold=True), foreground=theme.INK, background=theme.SURFACE, padx=0).pack(side="left")
        self.kind = tk.IntVar(self, 0)              # 看平日、週六還是週日的班次；和星期幾一樣，平日是 0
        for text, value in (("週日", 6), ("週六", 5), ("平日", 0)):
            ttk.Radiobutton(top, text=text, value=value, variable=self.kind, style="Choice.TRadiobutton", command=self.show,
                            cursor="hand2").pack(side="right", padx=(px(4), 0))
        self.day.pack(fill="both", expand=True)

        title = ttk.Frame(area.body)
        title.pack(fill="x", pady=(px(16), px(6)))
        ttk.Label(title, text="全部路線", style="Heading.TLabel", padding=0).pack(side="left")
        ttk.Label(title, text="點一條路線，上面就換成它的班次和停靠站。", style="Note.TLabel", padding=0).pack(side="left", padx=(px(12), 0))
        below = ttk.Frame(area.body, style="Card.TFrame", padding=(px(8), px(8)))
        below.pack(fill="x")
        self.board = self._canvas(below, _ROW * (len(shuttle.LINES) + 1))
        self.board.pack(fill="x")
        self._rows: list[int] = []
        self.board.bind("<Motion>", lambda e: self._light(self._row_at(e.y)))
        self.board.bind("<Leave>", lambda _e: self._light(-1))
        self.board.bind("<Button-1>", self._clicked)
        area.follow_wheel()
        self._this_day()
        self._today = self._now().date()
        self.bind("<Map>", lambda _e: self._opened())
        self.bind("<Destroy>", lambda e: self._gone() if e.widget is self else None)

    def _arrange(self, narrow: bool) -> None:
        """寬的時候三塊並排；窄的時候停靠站放到下面，時刻才不會擠在一起。"""
        if narrow == self._narrow:
            return
        self._narrow, px = narrow, self._fonts.px
        for column, weight in enumerate((10, 11, 0) if narrow else (9, 7, 11)):
            self._card.columnconfigure(column, weight=weight, uniform="part" if weight else "")
        self.next.grid(row=0, column=0, sticky="nsew")
        self._whole.grid(row=0, column=1 if narrow else 2, sticky="nsew", padx=(px(24), 0))
        self.stops.grid(row=1 if narrow else 0, column=0 if narrow else 1, columnspan=2 if narrow else 1, sticky="nsew",
                        padx=(0 if narrow else px(28), 0), pady=(px(18) if narrow else 0, 0))

    def _canvas(self, parent: tk.Misc, height: int) -> tk.Canvas:
        canvas = tk.Canvas(parent, background=theme.SURFACE, highlightthickness=0, height=self._fonts.px(height), width=10)
        canvas.bind("<Configure>", lambda _e: self._soon())
        return canvas

    def _soon(self) -> None:
        """排版時四塊畫面會一起改大小好幾次，等都排好再畫一次。"""
        if not self._waiting:
            self._waiting = self.after_idle(self._drawn)

    def _drawn(self) -> None:
        self._waiting = ""
        self.show()

    # ── 時間與選路線 ─────────────────────────────────────────────────
    def way(self, line: Line) -> Way:
        return line.back if self.back.get() else line.there

    def choose(self, line: Line) -> None:
        self._line = line
        self._this_day()
        self.show()

    def _this_day(self) -> None:
        """整天發車時間照電腦的日期選：週一到週五是平日，週六、週日各自一張（使用者定案 2026-12-23）。"""
        self.kind.set(kind_of(self._now()))

    def _stop(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = ""

    def _gone(self) -> None:
        self._stop()
        if self._waiting:
            self.after_cancel(self._waiting)
            self._waiting = ""

    def _opened(self) -> None:
        """每次打開這一頁都回到今天；看別天的只在這一次有效。"""
        self._this_day()
        self._tick()

    def _tick(self) -> None:
        self._stop()
        if self.winfo_viewable():
            if self._today != self._now().date():           # 開著過了一夜
                self._today = self._now().date()
                self._this_day()
            self.show()
            now = datetime.now()
            self._timer = self.after(60_100 - now.second * 1000 - now.microsecond // 1000, self._tick)

    def show(self) -> None:
        now, way = self._now(), self.way(self._line)
        coming = list(itertools.islice(shuttle.departures(way, now), 4))
        self._draw_next(way, coming, now)
        self._draw_stops(way, coming[0])
        self._draw_day(way, coming[0].at, now)
        self._draw_board(now)

    # ── 上面：選到的路線 ─────────────────────────────────────────────
    def _draw_next(self, way: Way, coming: list[Departure], now: datetime) -> None:
        f, canvas, first = self._fonts, self.next, coming[0]
        canvas.delete("all")
        left, today = shuttle.minutes_left(first.at, now), first.at.date() == now.date()
        ink, paper = tone(left) if today else _CALM
        theme.rounded(canvas, 0, 0, canvas.winfo_width(), canvas.winfo_height(), f.px(12), paper)
        x = f.px(22)

        def write(y: float, text: str, size: float, bold: bool = False, number: bool = False, at: float = x) -> int:
            return canvas.create_text(at, f.px(y), text=text, anchor="w", fill=ink, font=f.get(size, bold, number))

        write(30, f"{way.start} → {way.end}", 20, bold=True)
        write(58, f"在{way.stops[0]}上車", 15)
        closed = shuttle.is_holiday(now.date())
        if closed:
            big, unit, below = "國定假日", "", "院方沒有公告有沒有開車，請先確認"
        elif today and left < 60:
            big, unit, below = (str(left), "分鐘後開車", f"{first.at:%H:%M} 開") if left else ("開車中", "", f"{first.at:%H:%M} 開")
        elif today:
            big, unit, below = f"{first.at:%H:%M}", "開車", f"還有 {left_text(left)}"
        else:
            big, unit = f"{first.at:%H:%M}", f"{day_text(first.at, now)}第一班"
            below = why_none(way, now)
        words = closed or today and not left
        number = write(124, big, 46 if words else 78, bold=True, number=not words)
        write(144, unit, 20, at=canvas.bbox(number)[2] + f.px(8))
        write(190, below if closed else below + ("，醫護專車" if first.staff else "") + ("，末班車" if first.last else ""), 18, bold=True)
        write(224, later_text(coming, now), 16)

    def _draw_stops(self, way: Way, first: Departure) -> None:
        f, canvas = self._fonts, self.stops
        canvas.delete("all")
        canvas.configure(height=f.px(50 + 40 * len(way.stops) if self._narrow else 264))
        times, step, top = shuttle.arrivals(way, first.at), f.px(40), f.px(52)
        clock, timed = f.get(15, number=True), any(shuttle.arrivals(way, first.at)[1:])
        canvas.create_text(0, f.px(14), text="停靠站", anchor="w", font=f.get(14, bold=True), fill=theme.MUTED)
        x, last = clock.measure("00:00") + f.px(18) if timed else f.px(7), len(way.stops) - 1
        canvas.create_line(x, top, x, top + step * last, fill=theme.LINE, width=f.px(3))
        for n, (stop, at) in enumerate(zip(way.stops, times, strict=True)):
            y, r, end = top + step * n, f.px(6), n in (0, last)
            canvas.create_oval(x - r, y - r, x + r, y + r, fill=theme.LINK if n == 0 else theme.SURFACE, outline=theme.LINK if end else theme.MUTED, width=f.px(2))
            if timed:
                canvas.create_text(0, y, text=at, anchor="w", font=clock, fill=theme.INK if n == 0 else theme.MUTED)
            canvas.create_text(x + f.px(18), y, text=stop, anchor="w", font=f.get(16, bold=n == 0), fill=theme.INK if end else theme.MUTED)
        if self._line.note:
            wide = canvas.winfo_width()
            canvas.create_text(wide // 2 if self._narrow else 0, canvas.winfo_height(), text=self._line.note, anchor="sw", font=f.get(13), fill=theme.MUTED,
                               width=wide // 2 if self._narrow else wide)

    def _draw_day(self, way: Way, first: datetime, now: datetime) -> None:
        """站牌式的整天時刻：一小時一行，開走的變淡，下一班標出來。"""
        f, canvas = self._fonts, self.day
        canvas.delete("all")
        kind = self.kind.get()
        current, over = kind == kind_of(first), first.date() != now.date()         # 下一班車在這張表上；今天已經沒有車了
        finished = kind == kind_of(now) and over and not current                    # 例如週五晚上：整張都開走了
        hours = [(hour, [t[3:] for t in group]) for hour, group in itertools.groupby(way.table(kind), key=lambda t: t[:2])]
        if not hours:
            canvas.create_text(0, f.px(20), text="沒有車", anchor="w", font=f.get(16), fill=theme.MUTED)
        pitch = min(f.px(34), (canvas.winfo_width() // 2 - f.px(40)) // 5)
        half, tall = max(6, -(-len(hours) // 2)), f.px(27)
        for n, (hour, minutes) in enumerate(hours):
            x, y = canvas.winfo_width() // 2 * (n // half), f.px(16) + tall * (n % half)
            canvas.create_text(x, y, text=hour, anchor="w", font=f.get(16, bold=True, number=True), fill=theme.MUTED)
            for k, minute in enumerate(minutes):
                at, start = f"{hour}:{minute}", x + f.px(36) + pitch * k
                nearest, gone = current and at == f"{first:%H:%M}", finished or current and not over and at < f"{first:%H:%M}"
                if nearest:
                    theme.rounded(canvas, start - f.px(6), y - f.px(12), start + f.px(25), y + f.px(12), f.px(6), theme.LINK)
                canvas.create_text(start, y, text=minute, anchor="w", font=f.get(16, bold=nearest, number=True),
                                   fill=theme.SURFACE if nearest else _GONE if gone else theme.INK)

    # ── 下面：全部路線 ───────────────────────────────────────────────
    def _draw_board(self, now: datetime) -> None:
        f, canvas = self._fonts, self.board
        canvas.delete("all")
        width, tall = canvas.winfo_width(), f.px(_ROW)
        at = [f.px(14), *(int(width * part) for part in (0.24, 0.42, 0.54, 0.70, 0.90))]
        for x, title in zip(at, ("往" if not self.back.get() else "從", "上車地點", "下一班", "還有", "接著", "末班"), strict=True):
            canvas.create_text(x, tall / 2, text=title, anchor="w", font=f.get(13), fill=theme.MUTED)
        self._rows = []
        for n, line in enumerate(shuttle.LINES, 1):
            way, y = self.way(line), tall * n
            coming = list(itertools.islice(shuttle.departures(way, now), 3))
            first, today = coming[0], coming[0].at.date() == now.date()
            left, ink = shuttle.minutes_left(first.at, now), theme.INK if today else theme.MUTED
            self._rows.append(canvas.create_rectangle(0, y, width, y + tall, fill=theme.SURFACE, width=0))
            y += tall // 2
            chosen = line is self._line
            if chosen:
                canvas.create_rectangle(0, y - tall // 2 + f.px(4), f.px(4), y + tall // 2 - f.px(4), fill=theme.LINK, width=0)
            canvas.create_text(at[0], y, text=line.name, anchor="w", font=f.get(16, bold=chosen), fill=ink)
            canvas.create_text(at[1], y, text=way.stops[0], anchor="w", font=f.get(15), fill=theme.MUTED)
            canvas.create_text(at[2], y, text=f"{first.at:%H:%M}" if today else f"{day_text(first.at, now)} {first.at:%H:%M}", anchor="w", font=f.get(16, number=today), fill=ink)
            if today:
                color, words = tone(left), left_text(left)
                if left <= SOON:
                    theme.rounded(canvas, at[3] - f.px(10), y - f.px(13), at[3] + f.get(16, bold=True).measure(words) + f.px(10), y + f.px(13), f.px(8), color.fill)
                canvas.create_text(at[3], y, text=words, anchor="w", font=f.get(16, bold=True), fill=color.ink)
                later = "  ".join(f"{one.at:%H:%M}" for one in coming[1:] if one.at.date() == first.at.date())
                canvas.create_text(at[4], y, text=later, anchor="w", font=f.get(15, number=True), fill=theme.MUTED)
                canvas.create_text(at[5], y, text=way.times(now.date())[-1], anchor="w", font=f.get(15, number=True), fill=theme.MUTED)
            else:
                canvas.create_text(at[3], y, text=why_none(way, now), anchor="w", font=f.get(15), fill=theme.MUTED)

    def _row_at(self, y: int) -> int:
        n = y // self._fonts.px(_ROW) - 1
        return n if 0 <= n < len(self._rows) else -1

    def _light(self, over: int) -> None:
        for n, row in enumerate(self._rows):
            self.board.itemconfigure(row, fill=theme.HOVER if n == over else theme.SURFACE)
        theme.hand(self.board, over >= 0)

    def _clicked(self, event: tk.Event) -> None:
        if (n := self._row_at(event.y)) >= 0:
            self.choose(shuttle.LINES[n])
