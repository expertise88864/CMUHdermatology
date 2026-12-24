"""「接駁車」頁。左邊是選到的那一條：還有幾分鐘（左上角，使用者定案 2026-12-24）、停哪裡、整天時刻；
右邊選路線：上面路線圖、下面全部路線的下一班。點圖上的牌子或清單的一行，左邊就換成那一條；滑鼠指到時圖和清單一起亮。1080p 的螢幕不用捲動就看得完。

排法參考各國車站（2026-12-24）：倫敦公車站的「從這裡出發」路線圖、瑞士鐵路月台看板（時間和目的地最大、停靠站在旁）、
新加坡公車站（全部班次列在同一頁，分鐘數最醒目）。顏色只用一種深藍，時間快到才變黃、變紅。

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
from cmuh_common.ui_layout import ScrollArea
from main_window.shuttle_map import RouteMap, Sign

SOON, _NOW = 5, 3                                  # 剩幾分鐘時變黃、變紅
_CALM = theme.Tone("#FFFFFF", "#234E75")            # 看板平常的樣子：和路線圖上選到的那條線同一個藍色
_YELLOW, _RED = theme.Tone("#4A3000", "#FFDD7A"), theme.Tone("#FFFFFF", "#C2382C")
_GONE = "#B4AFA9"                                   # 已經開走的班次
_DAYS = "一二三四五六日"
_WIDEST = 1500                                      # 1920 的螢幕剛好滿版；更寬的螢幕放中間（使用者定案 2026-12-24）
_HEAD, _ROW = 26, 31                                # 全部路線：標題列和每一列多高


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


def none_words(way: Way, now: datetime) -> str:
    """同上，寫在路線圖牌子上的短句。"""
    return "假日請確認" if shuttle.is_holiday(now.date()) else "今天開完了" if way.times(now.date()) else "今天沒車"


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
        area = ScrollArea(self, _WIDEST, centered=True)
        area.pack(fill="both", expand=True)

        head = ttk.Frame(area.body)
        head.pack(fill="x", pady=(0, px(12)))
        self.back = tk.BooleanVar(self, False)
        for text, value in (("從總院出發", False), ("回總院", True)):
            ttk.Radiobutton(head, text=text, value=value, variable=self.back, style="Choice.TRadiobutton", command=lambda: self.choose(self._line),
                            cursor="hand2").pack(side="left", padx=(0, px(6)))
        self.clock = tk.Label(head, font=fonts.get(16, bold=True), foreground=theme.INK, background=theme.SURFACE, padx=0)
        self.clock.pack(side="right")
        ttk.Label(head, text=f"依院方時刻表推算，不是車子的實際位置。核對日期 {shuttle.CHECKED:%Y/%m/%d}", style="Note.TLabel", padding=0).pack(side="right", padx=(0, px(16)))

        body = ttk.Frame(area.body)
        body.pack(fill="x")
        self._choice, self._detail = (ttk.Frame(body, style="Card.TFrame", padding=px(12)) for _ in range(2))
        self._body, self._over = body, ""
        self._narrow: bool | None = None
        self._rows: dict[str, tuple[int, str]] = {}         # 路線 → 那一列的底色方塊、平常的顏色
        self.next, self.stops = self._canvas(self._detail, 190), self._canvas(self._detail, 180)
        self.next.pack(fill="x")
        self.stops.pack(fill="x", padx=px(8), pady=(px(14), 0))
        top = tk.Frame(self._detail, background=theme.SURFACE)
        top.pack(fill="x", padx=px(8), pady=(px(10), px(4)))
        tk.Label(top, text="整天發車時間", font=fonts.get(15, bold=True), foreground=theme.INK, background=theme.SURFACE, padx=0).pack(side="left")
        self.kind = tk.IntVar(self, 0)              # 看平日、週六還是週日的班次；和星期幾一樣，平日是 0
        for text, value in (("週日", 6), ("週六", 5), ("平日", 0)):
            ttk.Radiobutton(top, text=text, value=value, variable=self.kind, style="Choice.TRadiobutton", command=self.show,
                            cursor="hand2").pack(side="right", padx=(px(4), 0))
        self.day = self._canvas(self._detail, 226)
        self.day.pack(fill="x", padx=px(8))
        self.map = RouteMap(self._choice, fonts, self.choose, self._point)
        self.board = self._canvas(self._choice, _HEAD + _ROW * len(shuttle.LINES))
        self.map.pack(fill="x")
        self.board.pack(fill="x", pady=(px(6), 0))
        body.bind("<Configure>", lambda e: self._arrange(e.width < px(940)))
        self._arrange(False)

        self.map.bind("<Configure>", lambda _e: self._soon())
        self.board.configure(takefocus=True)
        self.board.bind("<Motion>", lambda e: self._point(self._row_at(e.y)))
        self.board.bind("<Leave>", lambda _e: self._point(""))
        self.board.bind("<Button-1>", self._clicked)
        for key, by in (("<Up>", -1), ("<Down>", 1)):       # 用 Tab 移到清單後，上下鍵換路線
            self.board.bind(key, lambda _e, by=by: self._step(by))
        for event in ("<FocusIn>", "<FocusOut>"):
            self.board.bind(event, lambda _e: self._soon())
        area.follow_wheel()
        self._this_day()
        self._today = self._now().date()
        self.bind("<Map>", lambda _e: self._opened())
        self.bind("<Destroy>", lambda e: self._gone() if e.widget is self else None)

    def _arrange(self, narrow: bool) -> None:
        """寬的時候那班車在左、選路線在右；窄的時候上下排，那班車在上面。"""
        if narrow == self._narrow:
            return
        self._narrow, px = narrow, self._fonts.px
        for column, weight in enumerate((1, 0) if narrow else (10, 13)):
            self._body.columnconfigure(column, weight=weight, uniform="part" if weight else "")
        self._detail.grid(row=0, column=0, sticky="nsew")
        self._choice.grid(row=1 if narrow else 0, column=0 if narrow else 1, sticky="nsew", padx=(0 if narrow else px(12), 0), pady=(px(12) if narrow else 0, 0))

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
        self.clock.configure(text=f"現在 {now:%H:%M}")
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

        write(28, f"{way.start} → {way.end}", 22, bold=True)
        write(56, f"在{way.stops[0]}上車", 15)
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
        number = write(110, big, 40 if words else 64, bold=True, number=not words)
        write(126, unit, 18, at=canvas.bbox(number)[2] + f.px(8))
        below += "" if closed else ("，醫護專車" if first.staff else "") + ("，末班車" if first.last else "")
        side = f.get(18, bold=True)                     # 幾點開寫在右邊
        canvas.create_text(canvas.winfo_width() - x, f.px(126), text=below, anchor="e", fill=ink, font=side)
        room, later = canvas.winfo_width() - 2 * x, coming
        while f.get(16).measure(later_text(later, now)) > room and len(later) > 2:     # 寫不下就少列一班
            later = later[:-1]
        write(164, later_text(later, now), 16)

    def _draw_stops(self, way: Way, first: Departure) -> None:
        f, canvas = self._fonts, self.stops
        canvas.delete("all")
        times, step, top = shuttle.arrivals(way, first.at), f.px(29), f.px(46)
        clock, timed = f.get(15, number=True), any(shuttle.arrivals(way, first.at)[1:])
        canvas.create_text(0, f.px(14), text="停靠站", anchor="w", font=f.get(15, bold=True), fill=theme.INK)
        x, last = clock.measure("00:00") + f.px(18) if timed else f.px(7), len(way.stops) - 1
        canvas.create_line(x, top, x, top + step * last, fill=theme.LINK, width=f.px(3))
        for n, (stop, at) in enumerate(zip(way.stops, times, strict=True)):
            y, r, end = top + step * n, f.px(6), n in (0, last)
            canvas.create_oval(x - r, y - r, x + r, y + r, fill=theme.LINK if n == 0 else theme.SURFACE, outline=theme.LINK, width=f.px(2))
            if timed:
                canvas.create_text(0, y, text=at, anchor="w", font=clock, fill=theme.INK if n == 0 else theme.MUTED)
            canvas.create_text(x + f.px(18), y, text=stop, anchor="w", font=f.get(16, bold=n == 0), fill=theme.INK if end else theme.MUTED)
        if self._line.note:
            canvas.create_text(0, canvas.winfo_height(), text=self._line.note, anchor="sw", font=f.get(14), fill=theme.MUTED)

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
        self._rows.clear()
        width, head, tall, signs = canvas.winfo_width(), f.px(_HEAD), f.px(_ROW), []
        at = [f.px(12), *(int(width * part) for part in (0.36, 0.62, 0.78, 0.9))]
        for x, title in zip(at, ("往" if not self.back.get() else "從", "在哪裡上車", "還有", "下一班", "末班"), strict=True):
            canvas.create_text(x, head / 2, text=title, anchor="w", font=f.get(13), fill=theme.MUTED)
        for n, line in enumerate(shuttle.LINES):
            way, top = self.way(line), head + tall * n
            first = next(shuttle.departures(way, now))
            today, chosen = first.at.date() == now.date(), line is self._line
            left, middle, paper = shuttle.minutes_left(first.at, now), top + tall // 2, theme.KEY if chosen else theme.SURFACE
            soon = today and left <= SOON
            signs.append(Sign(line, way, left_text(left) if today else none_words(way, now), tone(left) if soon else theme.NORMAL if today else theme.OFF, soon))
            focused = chosen and self.focus_get() is canvas
            row = theme.rounded(canvas, 1, top + 1, width - 1, top + tall - 1, f.px(8), paper, theme.LINK if focused else "")
            self._rows[line.key] = row, paper
            canvas.create_text(at[0], middle, text=line.name, anchor="w", font=f.get(16, bold=chosen), fill=theme.INK if today else theme.MUTED)
            canvas.create_text(at[1], middle, text=way.stops[0], anchor="w", font=f.get(14), fill=theme.MUTED)
            if not today:
                canvas.create_text(at[2], middle, text=f"{none_words(way, now)}，{day_text(first.at, now)} {first.at:%H:%M}", anchor="w", font=f.get(14), fill=theme.MUTED)
                continue
            words, bold = left_text(left), f.get(16, bold=True)
            if soon:
                theme.rounded(canvas, at[2] - f.px(10), middle - f.px(12), at[2] + bold.measure(words) + f.px(10), middle + f.px(12), f.px(8), tone(left).fill)
            canvas.create_text(at[2], middle, text=words, anchor="w", font=bold if left < 60 else f.get(14, bold=True), fill=tone(left).ink if soon else theme.INK)
            canvas.create_text(at[3], middle, text=f"{first.at:%H:%M}", anchor="w", font=f.get(16, number=True), fill=theme.INK)
            canvas.create_text(at[4], middle, text=way.times(now.date())[-1], anchor="w", font=f.get(15, number=True), fill=theme.MUTED)
        self.map.show(signs, self._line.key)
        self._light()

    def _row_at(self, y: int) -> str:
        n = (y - self._fonts.px(_HEAD)) // self._fonts.px(_ROW)
        return shuttle.LINES[n].key if 0 <= n < len(shuttle.LINES) else ""

    def _point(self, key: str) -> None:
        """滑鼠指到這條路線：路線圖和清單一起亮。"""
        if key != self._over:
            self._over = key
            self.map.point(key)
            self._light()
            theme.hand(self.board, bool(key))

    def _light(self) -> None:
        for key, (row, paper) in self._rows.items():
            self.board.itemconfigure(row, fill=theme.HOVER if key == self._over and paper == theme.SURFACE else paper)

    def _clicked(self, event: tk.Event) -> None:
        for line in shuttle.LINES:
            if line.key == self._row_at(event.y):
                self.board.focus_set()
                self.choose(line)

    def _step(self, by: int) -> str:
        self.choose(shuttle.LINES[(shuttle.LINES.index(self._line) + by) % len(shuttle.LINES)])
        return "break"
