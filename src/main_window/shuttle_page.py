"""「接駁車」頁。左邊是選到的那一條：還有幾分鐘（左上角，使用者定案 2026-12-24）和現在幾點幾分幾秒、停哪裡、整天時刻；
右邊選路線：上面路線圖、下面全部路線的下一班。點圖上的牌子或清單的一行，左邊就換成那一條；滑鼠指到時圖和清單一起亮。
每一塊的高度跟著視窗分配（`_share`），1920×1080 和 1366×768 都不用捲動就看得完；更矮的視窗或上下排時才捲動。

排法參考各國車站（2026-12-24）：倫敦公車站的「從這裡出發」路線圖、瑞士鐵路月台看板（時間和目的地最大、停靠站在旁）、
新加坡公車站（全部班次列在同一頁，分鐘數最醒目）。顏色只用一種深藍，時間快到才變黃、變紅。

上方切換「從總院出發」和「回總院」，全部路線一起換方向。國定假日也照星期幾的班次。剩 5 分鐘變黃、3 分鐘變紅。
時鐘每秒走，其他的整分才更新；看不到這一頁時就停。
"""
from __future__ import annotations

import itertools
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import ttk
from typing import Any

from cmuh_common import shuttle, ui_theme as theme
from cmuh_common.shuttle import Departure, Line, Way
from cmuh_common.ui_layout import ScrollArea, px as limit_px
from cmuh_common.window_cover import covered
from main_window import shuttle_art as art
from main_window.shuttle_map import RouteMap, Sign

SOON, _NOW = 5, 3                                  # 剩幾分鐘時變黃、變紅
_CALM = theme.Tone("#FFFFFF", "#234E75")            # 看板平常的樣子：和路線圖上選到的那條線同一個藍色
_YELLOW, _RED = theme.Tone("#4A3000", "#FFDD7A"), theme.Tone("#FFFFFF", "#C2382C")
_GONE = theme.FADED                                 # 已經開走的班次
_DAYS = "一二三四五六日"
_WIDEST = 1500                                      # 1920 的螢幕剛好滿版；更寬的螢幕放中間（使用者定案 2026-12-24）
_HEAD, _ROW = 26, 31                                # 全部路線：標題列和每一列多高（夠高的時候）
_LOW, _HIGH = 474, 640                              # 兩張卡片裡面的高度：最擠、不用再擠；再高就給路線圖和整天時刻


def tone(minutes: int) -> theme.Tone:
    return _RED if minutes <= _NOW else _YELLOW if minutes <= SOON else _CALM


def left_text(minutes: int) -> str:
    return "開車中" if minutes <= 0 else f"{minutes} 分" if minutes < 60 else f"{minutes // 60} 小時 {minutes % 60} 分"


def later_text(coming: list[Departure], now: datetime) -> str:
    """大字那一班之後的三班，只寫時間（使用者 2026-12-24）。"""
    words = [f"{one.at:%H:%M}" + ("（末班）" if one.last else "") for one in coming[1:4] if one.at.date() == coming[0].at.date()]
    return "接著  " + "   ".join(words) if words else ""


def two_lines(stop: str) -> str:
    """太長的站名分兩行，從詞的中間斷開才好讀，也不會只剩一個字在下一行。"""
    if "／" in stop:
        return stop.replace("／", "／\n")
    cut = next((stop.rfind(word) for word in ("服務中心", "大門口", "門口", "星巴克", "大樓", "中心") if stop.rfind(word) > 1), len(stop) // 2)
    return f"{stop[:cut]}\n{stop[cut:]}"


def why_none(way: Way, now: datetime) -> str:
    """今天沒有下一班的原因。"""
    return "今天已經開完" if way.times(now.date()) else "今天沒有車"


def none_words(way: Way, now: datetime) -> str:
    """同上，寫在路線圖牌子上的短句。"""
    return "今天開完了" if way.times(now.date()) else "今天沒車"


def day_text(at: datetime, now: datetime) -> str:
    days = (at.date() - now.date()).days
    return "今天" if days == 0 else "明天" if days == 1 else f"週{_DAYS[at.weekday()]}"


def kind_of(day: datetime) -> int:
    """這一天看哪一張時刻表：平日 0、週六 5、週日 6。"""
    return day.weekday() if day.weekday() > 4 else 0


def _next_size(tab: tk.Misc) -> tuple[int, int]:
    """還沒打開的分頁，打開後會多大：和現在顯示的那一頁一樣。不知道時是 (1, 1)。"""
    book = tab.master
    if tab.winfo_width() > 1 or not isinstance(book, ttk.Notebook) or not book.select():
        return 1, 1
    shown = book.nametowidget(book.select())
    left, top, right, bottom = theme.padding(tab)
    return shown.winfo_width() - left - right, shown.winfo_height() - top - bottom


class ShuttlePage(ttk.Frame):
    def __init__(self, parent: tk.Misc, fonts: theme.Fonts, now: Callable[[], datetime] = datetime.now) -> None:
        super().__init__(parent)
        self._fonts, self._now, self._line, self._timer, self._waiting = fonts, now, shuttle.LINES[0], "", ""
        self._late = ""                         # 大小一直對不齊時，到時候照樣畫
        self._rest = ""                         # 第一次打開：右邊等左邊出現後再畫
        self._ride = 0.0, 0.0, 0                # 停靠站那條線的起點、終點和高度
        self._minute = ""                       # 畫面上的倒數是幾點幾分算的
        px = fonts.px
        area = self._area = ScrollArea(self, _WIDEST, centered=True)
        area.pack(fill="both", expand=True)

        # 閒置時先準備好的頁還沒有大小；先撐到打開後的寬度，畫好的圖打開時就能直接用
        self._ahead = _next_size(parent)
        bar = next((part.winfo_reqwidth() for part in area.winfo_children() if part.winfo_class() == "TScrollbar"), 0)
        ttk.Frame(area.body, width=max(1, min(self._ahead[0] - bar, limit_px(self, _WIDEST))), height=0).pack()
        head = ttk.Frame(area.body)
        head.pack(fill="x", pady=(0, px(12)))
        self.back = tk.BooleanVar(self, False)
        for text, value in (("從總院出發", False), ("回總院", True)):
            ttk.Radiobutton(head, text=text, value=value, variable=self.back, style="Choice.TRadiobutton", command=lambda: self.choose(self._line),
                            cursor="hand2").pack(side="left", padx=(0, px(6)))
        ttk.Label(head, text=f"依院方時刻表推算，不是車子的實際位置。核對日期 {shuttle.CHECKED:%Y/%m/%d}", style="Note.TLabel", padding=0).pack(side="right")

        body = ttk.Frame(area.body)
        body.pack(fill="x")
        self._choice, self._detail = (ttk.Frame(body, style="Card.TFrame", padding=px(12)) for _ in range(2))
        self._body, self._over = body, ""
        self._narrow: bool | None = None
        self._sizes: tuple[str, ...] = ()
        self._rows: dict[str, tuple[int, str]] = {}         # 路線 → 那一列的底色方塊、平常的顏色
        self._pictures = art.Pictures(self, 24)
        self._tight, self._room = 0.0, (0, 0, 0)            # 0 是夠高，1 是最擠；`_room` 是上次照哪些高度分配的
        self.next, self.stops = self._canvas(self._detail, 196), self._canvas(self._detail, 132)
        self.next.pack(fill="x")
        self.stops.pack(fill="x", padx=px(6), pady=(px(12), 0))
        top = tk.Frame(self._detail, background=theme.SURFACE)
        top.pack(fill="x", padx=px(6), pady=(px(6), px(4)))
        tk.Label(top, text="整天發車時間", font=fonts.get(15, bold=True), foreground=theme.INK, background=theme.SURFACE, padx=0).pack(side="left")
        self.kind = tk.IntVar(self, 0)              # 看平日、週六還是週日的班次；和星期幾一樣，平日是 0
        for text, value in (("週日", 6), ("週六", 5), ("平日", 0)):
            ttk.Radiobutton(top, text=text, value=value, variable=self.kind, style="Choice.TRadiobutton", command=self.show,
                            cursor="hand2").pack(side="right", padx=(px(4), 0))
        self.day = self._canvas(self._detail, 236)
        self.day.pack(fill="x", padx=px(6))
        self.map = RouteMap(self._choice, fonts, self.choose, self._point)
        self.board = self._canvas(self._choice, _HEAD + _ROW * len(shuttle.LINES))
        self.map.pack(fill="x")
        self.board.pack(fill="x", pady=(px(6), 0))
        self._head, self._title = head, top
        body.bind("<Configure>", lambda e: self._arrange(e.width < px(940)))
        self.bind("<Configure>", lambda e: self._share() if e.widget is self else None)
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
        self._room = (0, 0, 0)
        self._share()

    def _share(self) -> None:
        """把看得到的高度分給每一塊，最後一列才不會被切掉。上下排時一定要捲動，就用寬鬆的高度。"""
        px, factor = self._fonts.px, self._fonts.factor
        room = 0 if self._narrow else self.winfo_height() if self.winfo_height() > 1 else self._ahead[1]
        given = room, self._head.winfo_reqheight(), self._title.winfo_reqheight()       # 剛建好時按鈕多高還不知道，之後再算一次
        if given == self._room or 0 < room < 50:
            return
        self._room = given
        inside = min(820.0, max(float(_LOW), (room - self._head.winfo_reqheight() - px(12)) / factor - 26)) if room else 700.0
        tight = self._tight = min(1.0, max(0.0, (_HIGH - inside) / (_HIGH - _LOW)))

        def between(roomy: float, low: float) -> int:
            return round(roomy + (low - roomy) * tight)

        board = between(_HEAD, 22) + self._row() * len(shuttle.LINES)
        top, stops, gap = between(196, 152), between(132, 100), between(12, 8)
        title = self._title.winfo_reqheight() / factor + 10
        self.stops.pack_configure(pady=(px(gap), 0))
        heights = {self.next: top, self.stops: stops, self.day: inside - top - stops - gap - title, self.board: board, self.map: inside - board - 6}
        for canvas, height in heights.items():
            if int(canvas.cget("height")) != int(height * factor):
                canvas.configure(height=int(height * factor))

    def _row(self) -> int:
        """清單一列多高。"""
        return round(_ROW + (24 - _ROW) * self._tight)

    def _canvas(self, parent: tk.Misc, height: int) -> tk.Canvas:
        canvas = tk.Canvas(parent, background=theme.SURFACE, highlightthickness=0, height=self._fonts.px(height), width=10)
        canvas.bind("<Configure>", lambda _e: self._soon())
        return canvas

    def _soon(self) -> None:
        """排版時四塊畫面會一起改大小好幾次，等都排好再畫一次。"""
        if not self._waiting:
            self._sizes = ()
            self._waiting = self.after_idle(self._drawn)

    def _drawn(self) -> None:
        """連續兩次看到一樣的大小才是排好了；排到一半就畫，打開這一頁會多畫好幾次。"""
        self._share()
        sizes = tuple(part.winfo_geometry() for part in (self, self.next, self.stops, self.day, self.map, self.board))
        if sizes != self._sizes:
            self._sizes = sizes
            self._waiting = self.after_idle(self._drawn)
            return
        self._waiting = ""
        # 剛打開還沒有大小、或裡面還沒跟著改時不畫，排好了會再叫一次；還沒打開時，知道會多大才先畫
        settled = self._area.settled() and self._body.winfo_width() == self._area.body.winfo_width()
        if settled if self.winfo_viewable() else self._ahead[0] > 1:
            self._draw_now()
        elif self.winfo_viewable() and not self._late:   # 萬一大小一直對不齊，也不能留白
            self._late = self.after(200, self._draw_now)

    def _draw_now(self) -> None:
        if self._late:
            self.after_cancel(self._late)
            self._late = ""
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
        if self._late:
            self.after_cancel(self._late)
            self._late = ""
        if self._rest:
            self.after_cancel(self._rest)
            self._rest = ""

    def _opened(self) -> None:
        """每次打開這一頁都回到今天；看別天的只在這一次有效。"""
        self._today = self._now().date()
        self._this_day()
        self._soon()                                    # 這時還沒排好版，等一下再畫
        self._wait_a_second()

    def _tick(self) -> None:
        """時鐘每秒走；倒數、班次和地圖整分才重畫。"""
        self._stop()
        if self.winfo_viewable():
            now = self._now()
            if self._today != now.date():                   # 開著過了一夜
                self._today = now.date()
                self._this_day()
            if f"{now:%H:%M}" == self._minute:
                if not covered(self.next):                  # 被別的視窗整個蓋住：秒針不用畫，露出來最多晚一秒
                    self._show_second(now)
                self._go(now)
            elif not self._waiting and not self._late:      # 還在排版：排好了自己會畫，先畫會變成畫兩次
                self.show()
            self._wait_a_second()

    def _wait_a_second(self) -> None:
        self._stop()
        self._timer = self.after(1_005 - datetime.now().microsecond // 1000, self._tick)

    def show(self) -> None:
        first = not self._minute
        self._draw_left()
        if first and self._minute:                      # 第一次要載入字型和地圖：先出現倒數，右邊緊接著畫
            self._rest = self._rest or self.after(1, self._draw_right)
        else:
            self._draw_right()

    def _draw_right(self) -> None:
        if self._rest:
            self.after_cancel(self._rest)
            self._rest = ""
        self._draw_board(self._now())

    def _draw_left(self) -> None:
        now, way = self._now(), self.way(self._line)
        coming = list(itertools.islice(shuttle.departures(way, now), 4))
        self._draw_next(way, coming, now)
        self._draw_stops(way, coming[0])
        self._draw_day(way, coming[0].at, now)

    def _show_second(self, now: datetime) -> None:
        """只換鐘面那一張圖和秒數，其他的不動。"""
        from PIL import ImageTk
        width, height, at, r = self._dial
        self._face = ImageTk.PhotoImage(art.clock(width, height, self._fonts.px(10), at, r, now.second), master=self)
        self.next.itemconfigure("face", image=self._face)
        self.next.itemconfigure("second", text=f"{now:%S}")

    def _draw_clock(self, wide: int, tall: int, now: datetime) -> int:
        """看板右邊的時鐘，外圈的圓點就是秒針；顏色固定，不跟著倒數變紅（使用者 2026-12-24）。回傳左邊的看板可以多寬。"""
        f, canvas = self._fonts, self.next
        room = max(0.6, min(1.0, wide / f.px(600)))     # 窄的視窗：鐘小一點，倒數才放得下
        size = round(min(tall, f.px(190) * room))
        left, r = wide - size, size * 0.40
        middle = left + size / 2, tall / 2
        self._dial = size, tall, (size / 2, middle[1]), r
        canvas.create_image(left, 0, anchor="nw", tags="face")
        canvas.create_text(middle[0], middle[1] - r * 0.52, text=f"{now.month}/{now.day} 週{_DAYS[now.weekday()]}", font=f.get(max(11, 13 * room)), fill=theme.MUTED)
        canvas.create_text(middle[0], middle[1], text=f"{now:%H:%M}", font=f.get(38 * room, bold=True, number=True), fill=art.DEEP, tags="minute")
        canvas.create_text(middle[0], middle[1] + r * 0.52, text=f"{now:%S}", font=f.get(20 * room, number=True), fill=theme.LINK, tags="second")
        self._show_second(now)
        self._minute = f"{now:%H:%M}"
        return left - f.px(10)

    def _fit(self, text: str, room: int, *sizes: int, bold: bool = False) -> Any:
        """放得下的最大字；都放不下就用最小的。"""
        fonts = [self._fonts.get(size, bold=bold) for size in sizes]
        return next((font for font in fonts if font.measure(text) <= room), fonts[-1])

    # ── 上面：選到的路線 ─────────────────────────────────────────────
    def _draw_next(self, way: Way, coming: list[Departure], now: datetime) -> None:
        f, canvas, first = self._fonts, self.next, coming[0]
        canvas.delete("all")
        left, today = shuttle.minutes_left(first.at, now), first.at.date() == now.date()
        ink, paper = tone(left) if today else _CALM
        wide, tall, x, k = canvas.winfo_width(), int(canvas.cget("height")), f.px(20), int(canvas.cget("height")) / f.px(196)
        if wide < 50:                                   # 還沒排好版
            return
        wide = self._draw_clock(wide, tall, now)
        strip = f.px(40) * max(k, 0.85)
        canvas.create_image(0, 0, anchor="nw", image=self._pictures.get(
            ("next", wide, tall, paper), lambda: art.board(wide, tall, f.px(10), paper, strip)))

        def write(y: float, text: str, size: float, bold: bool = False, number: bool = False, at: float = x) -> int:
            return canvas.create_text(at, y, text=text, anchor="w", fill=ink, font=f.get(size, bold, number))

        name, where = f"{way.start} → {way.end}", f"在{way.stops[0]}上車"
        for size, small in ((22, 15), (18, 13), (18, 0)):       # 還是放不下就不寫哪裡上車，下面的停靠站看得到
            if f.get(size, bold=True).measure(name) + (f.get(small).measure(where) + f.px(24) if small else 0) < wide - 2 * x:
                break
        write(f.px(28) * k, name, size, bold=True)
        if small:
            canvas.create_text(wide - x, f.px(28) * k, text=where, anchor="e", fill=ink, font=f.get(small))
        if today and left < 60:
            big, unit, below = (str(left), "分鐘後開車", f"{first.at:%H:%M} 開") if left else ("開車中", "", f"{first.at:%H:%M} 開")
        elif today:
            big, unit, below = f"{first.at:%H:%M}", "開車", f"還有 {left_text(left)}"
        else:
            big, unit = f"{first.at:%H:%M}", f"{day_text(first.at, now)}第一班"
            below = why_none(way, now)
        words, middle, slim = today and not left, f.px(98) * k, wide < f.px(360)
        number = write(middle, big, ((32 if slim else 44) if words else 50 if len(big) > 2 and slim else 76) * max(k, 0.8), bold=True, number=not words)
        beside = canvas.bbox(number)[2] + f.px(8 if unit else 16)
        below += ("，醫護專車" if first.staff else "") + ("，末班車" if first.last else "")
        font = f.get(20 if len(below) < 9 else 16, bold=True)
        if beside + f.get(18).measure(unit) + f.px(16) + font.measure(below) < wide - x:
            write(middle + f.px(17) * k, unit, 18, at=beside)
            canvas.create_text(wide - x, middle + f.px(15) * k, text=below, anchor="e", fill=ink, font=font)
        else:                                           # 窄的視窗：兩句疊在數字右邊
            words, room = below if unit else below.replace("，", "，\n"), int(wide - x - beside)
            font = self._fit(words, room, 16, 14, bold=True)
            lines = canvas.create_text(beside, middle + (f.px(15) * k if unit else 0), text=words, anchor="w", fill=ink, font=font, width=room)
            _left, top, _right, bottom = canvas.bbox(lines)
            up = max(0, (bottom - top) - f.px(28)) // 2 if unit else 0       # 說明折成兩行時，上面那一句往上讓
            canvas.move(lines, 0, up // 2)
            write(middle - f.px(17) * k - up, unit, 16, at=beside)
        room, later = wide - 2 * x, coming
        while f.get(16).measure(later_text(later, now)) > room and len(later) > 2:     # 寫不下就少列一班
            later = later[:-1]
        write(tall - strip / 2, later_text(later, now), 16)

    def _draw_stops(self, way: Way, first: Departure) -> None:
        """橫的停靠站，像車廂裡的路線條：由左往右開，左邊第一站上車。有車在路上時，圓點是它大約的位置（`_go`）。"""
        f, canvas = self._fonts, self.stops
        canvas.delete("all")
        wide, tall, times = canvas.winfo_width(), int(canvas.cget("height")), shuttle.arrivals(way, first.at)
        if wide < 50:
            return
        ride = shuttle.on_the_way(way, self._now())
        title, note = f.get(15, bold=True), f"{ride.at:%H:%M} 開的車，約 {ride.left} 分後到" if ride else self._line.note.replace("\n", "")
        if fits := title.measure("停靠站") + f.px(16) + f.get(13).measure(note) < wide:
            canvas.create_text(0, f.px(12), text="停靠站", anchor="w", font=title, fill=theme.INK)
        if note:                                        # 窄的視窗只留說明
            canvas.create_text(wide if fits else 0, f.px(12), text=note, anchor="e" if fits else "w", font=self._fit(note, wide, 13, 12, 11), fill=theme.MUTED)
        part, last, y = wide / len(way.stops), len(way.stops) - 1, f.px(24) + (tall - f.px(24)) * 0.4
        spots = [part * (n + 0.5) for n in range(last + 1)]
        r, thick = f.px(8), f.px(6)

        self._ride = spots[0], spots[-1], round(y)
        if last:
            far = spots[-1] - spots[0]
            canvas.create_image((spots[0] + spots[-1]) / 2, round(y), image=self._pictures.get(("track", round(far), thick), lambda: art.track(far, thick)))
            canvas.create_line(0, 0, 0, 0, width=thick, fill=theme.LINK, state="hidden", tags="gone")
        for n, x in enumerate(spots):
            size, fill = r if n in (0, last) else r * 0.8, theme.LINK if n == 0 else "#FFFFFF"
            canvas.create_image(x, round(y), image=self._pictures.get(("stop", size, fill), lambda size=size, fill=fill: art.stop(size, fill)))
        if last:
            canvas.create_image(spots[0], round(y), image=self._pictures.get(("ride", r), lambda: art.dot(r)), state="hidden", tags="ride")
        for n, (stop, at) in enumerate(zip(way.stops, times, strict=True)):
            end = n in (0, last)
            if at:
                canvas.create_text(spots[n], y - f.px(19), text=at, font=f.get(16 if end else 15, bold=end, number=True), fill=theme.INK if end else theme.MUTED)
            font = f.get(15 if part > f.px(120) else 13, bold=n == 0)
            if font.measure(stop) > part - f.px(6):
                stop = two_lines(stop)
            canvas.create_text(spots[n], y + f.px(14), text=stop, anchor="n", justify="center", width=int(part - f.px(4)),
                               font=font, fill=theme.INK if end else theme.MUTED)
        self._go(self._now())

    def _go(self, now: datetime) -> None:
        """剛開走的那一班大約開到哪裡：圓點照推估的車程慢慢走，走過的變深。沒有車在路上時什麼都不動（使用者 2026-12-24）。"""
        ride, canvas, (start, end, y) = shuttle.on_the_way(self.way(self._line), now), self.stops, self._ride
        state = "normal" if ride else "hidden"
        if ride:
            x = start + (end - start) * ride.part
            canvas.coords("ride", x, y)
            canvas.coords("gone", start, y, x, y)
        canvas.itemconfigure("ride", state=state)
        canvas.itemconfigure("gone", state=state)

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
        half = max(6, -(-len(hours) // 2))
        tall = min(f.px(32), max(f.px(20), int(canvas.cget("height")) // max(8, half)))
        for n, (hour, minutes) in enumerate(hours):
            x, y = canvas.winfo_width() // 2 * (n // half), tall // 2 + tall * (n % half)
            present = kind == kind_of(now) and hour == f"{now:%H}"      # 現在這一小時墊一條淡色，不必從頭找
            if present:
                band = canvas.winfo_width() // 2 - f.px(14)
                canvas.create_image(x - f.px(8), y - tall // 2 + 1, anchor="nw", image=self._pictures.get(
                    ("hour", band, tall), lambda band=band, tall=tall: art.card(band, tall - 2, f.px(6), theme.KEY)))
            canvas.create_text(x, y, text=hour, anchor="w", font=f.get(16, bold=True, number=True), fill=theme.INK if present else theme.MUTED)
            for k, minute in enumerate(minutes):
                at, start = f"{hour}:{minute}", x + f.px(36) + pitch * k
                nearest, gone = current and at == f"{first:%H:%M}", finished or current and not over and at < f"{first:%H:%M}"
                if nearest:
                    wide, high = f.px(31), min(f.px(24), tall)
                    canvas.create_image(start - f.px(6), y - high // 2, anchor="nw", image=self._pictures.get(
                        ("nearest", wide, high), lambda wide=wide, high=high: art.card(wide, high, f.px(6), theme.LINK)))
                canvas.create_text(start, y, text=minute, anchor="w", font=f.get(16, bold=nearest, number=True),
                                   fill=theme.SURFACE if nearest else _GONE if gone else theme.INK)

    # ── 下面：全部路線 ───────────────────────────────────────────────
    def _draw_board(self, now: datetime) -> None:
        f, canvas = self._fonts, self.board
        canvas.delete("all")
        self._rows.clear()
        width, tall, signs = canvas.winfo_width(), f.px(self._row()), []
        head = max(f.px(20), int(canvas.cget("height")) - tall * len(shuttle.LINES))
        at = [f.px(12), *(int(width * part) for part in (0.36, 0.62, 0.78, 0.9))]
        for x, title in zip(at, ("往" if not self.back.get() else "從", "在哪裡上車", "還有", "下一班", "末班"), strict=True):
            canvas.create_text(x, head / 2, text=title, anchor="w", font=f.get(13), fill=theme.MUTED)
        for n, line in enumerate(shuttle.LINES):
            way, top = self.way(line), head + tall * n
            first = next(shuttle.departures(way, now))
            today, chosen = first.at.date() == now.date(), line is self._line
            left, middle, paper = shuttle.minutes_left(first.at, now), top + tall // 2, theme.KEY if chosen else theme.SURFACE
            soon = today and left <= SOON
            signs.append(Sign(line, way, left_text(left) if today else none_words(way, now), tone(left) if soon else theme.NORMAL if today else theme.OFF, soon,
                              f"{first.at:%H:%M}" if today else ""))
            focused = chosen and self.focus_get() is canvas
            row = theme.rounded(canvas, 1, top + 1, width - 1, top + tall - 1, f.px(8), paper, theme.LINK if focused else "")
            self._rows[line.key] = row, paper
            gap = f.px(8)
            canvas.create_text(at[0], middle, text=line.name, anchor="w", font=self._fit(line.name, at[1] - at[0] - gap, 16, 13, 12, 11, bold=chosen),
                               fill=theme.INK if today else theme.MUTED)
            canvas.create_text(at[1], middle, text=way.stops[0], anchor="w", font=self._fit(way.stops[0], at[2] - at[1] - gap, 14, 13, 12, 11), fill=theme.MUTED)
            if not today:
                canvas.create_text(at[2], middle, text=f"{none_words(way, now)}，{day_text(first.at, now)} {first.at:%H:%M}", anchor="w", font=f.get(14), fill=theme.MUTED)
                continue
            words, bold = left_text(left), f.get(16, bold=True)
            if soon:
                wide, high, fill = bold.measure(words) + f.px(20), min(f.px(24), tall - 2), tone(left).fill
                canvas.create_image(at[2] - f.px(10), middle, anchor="w", image=self._pictures.get(
                    ("soon", wide, high, fill), lambda wide=wide, high=high, fill=fill: art.card(wide, high, f.px(7), fill)))
            canvas.create_text(at[2], middle, text=words, anchor="w", font=bold if left < 60 else f.get(14, bold=True), fill=tone(left).ink if soon else theme.INK)
            canvas.create_text(at[3], middle, text=f"{first.at:%H:%M}", anchor="w", font=f.get(16, number=True), fill=theme.INK)
            canvas.create_text(at[4], middle, text=way.times(now.date())[-1], anchor="w", font=f.get(15, number=True), fill=theme.MUTED)
        self.map.show(signs, self._line.key)
        self._light()

    def _row_at(self, y: int) -> str:
        tall = self._fonts.px(self._row())
        n = (y - int(self.board.cget("height")) + tall * len(shuttle.LINES)) // tall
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
