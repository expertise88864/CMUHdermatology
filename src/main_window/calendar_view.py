# -*- coding: utf-8 -*-
"""門診月曆的畫面：把算好的 `Day` 畫在一張 Canvas 上。

只管怎麼畫，不查資料、不判斷止掛（那些在 `calendar_grid.py`）。
用一張 Canvas，而不是每格一個元件：兩週有 144 列，舊做法要建約 500 個元件，
切換分頁時 Windows 得逐一重畫，這是切分頁會頓的主因。

每個時段都是同樣高的 4 列，整張表才會對齊。超過 4 位時最後一列改成「還有 N 位」，
點下去看沒列出來的那幾位（使用者 2026-12-23）。
月曆上方是全部醫師的姓名（照醫師清單的順序，位置不變）。
滑鼠指到誰，他的每一節就亮起來，其他人不變暗；點下去則一直亮著（`on_pick` 通知外面，兩張月曆才會一起標）。

用字的粗細分輕重，顏色很少（使用者 2026-12-24）：還掛得進去的是黑色粗體，掛不進去和已結束的退成灰色；
紅色只有「止掛」「額滿」「達門檻」的小標籤和人數，深黃色是「差 N 人」，深藍色是今天和看診中。
"""
from __future__ import annotations

import re
import time
import tkinter as tk
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Callable, NamedTuple

from cmuh_common import ui_theme as theme

SESSIONS = ("上午", "下午", "晚上")
ROWS = 4                                    # 一個時段平均留幾列；字級照這個決定
FEWEST, MOST = 2, 7                         # 小螢幕：人少的時段最少留幾列、人多的最多給幾列
HOVER_MS = 50                               # 指到的那一列馬上亮；停這麼久，同一位醫師的其他節次才跟著亮，掃過整張表時不會到處閃
PAINT_MS = 3                                # 一次最多畫這麼久，再讓滑鼠先走
LEAVE_MS = 90                               # 離開這麼久才熄；列與列之間有縫，經過時不能閃
_COUNT = re.compile(r"^(\d+)人(.*)$")
_TONES = {"full": theme.STOPPED, "alert": theme.NEAR,
          "dayoff": theme.OFF, "no_clinic": theme.OFF, "session_past": theme.OFF, "session_running": theme.DONE}
#: 窄螢幕放不下全名時的分院簡稱
_SHORT_PLACE = {"東區分院": "東區", "惠和醫院": "惠和", "惠盛醫院": "惠盛", "老人醫院": "老人"}
_SHORT_NOTE = {"結束看診": "看完", "已結束": "結束", "看診中": "看診"}


@dataclass(frozen=True)
class Row:
    """一位醫師的一節門診。"""
    name: str
    place: str        # 診間或分院
    status: str       # 例：「58人」「58人(止掛)」「休診」
    tag: str          # normal / full / alert / dayoff / no_clinic / past_time / session_past / session_running
    old: bool = False # 人數不是最近查到的
    short_of: int = 0 # 再幾個人就到門檻；只有 alert 才有

    @property
    def doctor(self) -> str:
        return self.name.removesuffix("*")          # 自費診的名字後面多一個星號

    @property
    def tone(self) -> theme.Tone:
        return _TONES.get(self.tag, theme.NORMAL)

    def parts(self) -> tuple[str, str]:
        """(人數, 說明)。「止掛」是院方已停止掛號；「達門檻」是人數到了、還沒停。"""
        found = _COUNT.match(self.status)
        number = found.group(1) if found else ""
        rest = (found.group(2) if found else self.status).replace("(止掛)", " 止掛").strip()
        if self.tag == "session_past" and not number:
            rest = "已結束"
        elif not rest:
            rest = {"full": "達門檻", "alert": f"差 {self.short_of} 人" if self.short_of else "將滿"}.get(self.tag, "")
        return number, rest

    @property
    def kind(self) -> str:
        """open：還能掛；near：快到門檻；limit：到了門檻、院方還沒停掛；full：止掛或額滿；running：看診中；off：其他。"""
        if self.tag == "full":
            return "limit" if self.parts()[1] == "達門檻" else "full"
        return {"normal": "open", "alert": "near", "session_running": "running"}.get(self.tag, "off")


@dataclass(frozen=True)
class Day:
    date_text: str
    weekday: str
    today: bool = False
    past: bool = False                      # 過去的日期只留標題
    sessions: tuple[tuple[Row, ...], ...] = ((), (), ())

    def summary(self) -> str:
        """日期右邊的「6 診可掛」。有幾診的人數不是最近查到的，就只數確定的，寫「至少」。"""
        rows = [row for rows in self.sessions for row in rows if row.kind != "off"]
        free = [row for row in rows if row.kind != "full"]
        sure = [row for row in free if not row.old and row.parts()[0]]
        if self.today or not rows:
            return ""
        if len(sure) == len(free) and not any(row.old for row in rows):
            return f"{len(free)} 診可掛" if free else "都滿了"
        return f"至少 {len(sure)} 診可掛" if sure else ""

    def partly_old(self) -> bool:
        """有的人數是剛查到的、有的不是：不是的那幾位要寫「上次」。剛開程式時全部都是上次的，就不逐位寫。"""
        rows = [row for rows in self.sessions for row in rows if row.kind != "off" and row.parts()[0]]
        return any(row.old for row in rows) and not all(row.old for row in rows)


class _Names(NamedTuple):
    """上方醫師姓名的排法。"""
    size: int
    per_line: int
    step: float                             # 一個姓名多寬
    line_h: float
    height: float


class _DateStyle(NamedTuple):
    """日期那一格寫多少；六天都一樣，欄位窄的時候依序省略。"""
    size: int
    weekday: bool                           # 寫「週四」；不然只寫「四」
    today: bool                             # 今天那一格右邊再寫「今天」
    summary: bool                           # 其他日期右邊再寫「6 診可掛」


class _Layout(NamedTuple):
    """一次畫面的尺寸。字級和欄寬只跟視窗大小有關。大視窗每個時段一樣高（使用者 2026-12-23）；
    1024×768 這種放不下的，看那一週最多的那一天有幾位來分（使用者 2026-12-30）。"""
    width: int
    height: int
    roomy: bool
    head: float                             # 日期那一列
    size: int                               # 字級（96 dpi）
    rows: tuple[tuple[int, ...], ...]       # 每一週的上午、下午、晚上各放幾列
    row_h: float
    gutter: float                           # 左邊「上午」那一欄
    col: float
    gap: float                              # 兩天之間的留白；沒有直線
    tops: tuple[tuple[float, ...], ...]     # 每一週：日期列、上午、下午、晚上的上緣，和這一週的下緣
    names: _Names | None                    # 上方的醫師姓名；放了會讓月曆少一列時就不放
    date: _DateStyle


def share(need: list[int], room: int) -> tuple[int, ...]:
    """一週的 `room` 列怎麼分給三個時段：先給夠，不夠時從最多的那個減；都夠就照需要，多的當留白。"""
    out = [min(MOST, max(FEWEST, many)) for many in need]
    while sum(out) > max(room, len(out)):
        most = max(range(len(out)), key=lambda s: out[s])
        out[most] -= 1
    return tuple(out)


class CalendarView(tk.Canvas):
    """`show()` 給資料；尺寸改變時自己重畫。"""

    def __init__(self, parent: tk.Misc, scale: float = 1.0, on_pick: Callable[[str], None] | None = None,
                 doctors: Callable[[], Sequence[str]] | None = None, mine: Callable[[], str] | None = None) -> None:
        super().__init__(parent, background=theme.SURFACE, highlightthickness=0, borderwidth=0)
        self._fonts = theme.Fonts(self, scale)
        self._on_pick = on_pick or self.pick
        self._doctors = doctors                 # 全部醫師，照醫師清單的順序；沒給就不畫上方的姓名
        self._names: tuple[str, ...] = ()
        self._whose = mine                      # 「我是哪一位」：名字下面畫一條線
        self._mine = ""
        self._picked = ""
        self._hovered = ""
        self._hover_job: str | None = None
        self._pointed = ""                      # 滑鼠下面那一塊的標籤
        self._lit: set[int] = set()             # 現在亮著的底色方塊
        self._want: set[int] = set()            # 應該亮的
        self._plain: dict[int, str] = {}        # 底色方塊 → 平常的底色
        self._paint_job: str | None = None
        self._weeks: list[tuple[str, tuple[Day, ...]]] = []
        self._drawn: dict[tuple[int, int], Day] = {}
        self._layout: _Layout | None = None
        self._resize_job: str | None = None
        self._people: dict[str, str] = {}       # 標籤 → 哪一位醫師
        self._cells: dict[str, list[tuple[int, str, frozenset[str]]]] = {}       # 日期 → 每一列的底色方塊、平常的底色、裡面的醫師
        self._commands: dict[str, Callable[[Any], Any]] = {}      # 標籤 → 點下去做什麼（「還有 N 位」）
        self._menu: tk.Menu | None = None
        self._drawing = False
        # 整張只綁一次。每列各自綁定的話，重畫不會釋放舊的，開著一整天會越積越多。
        self.bind("<Configure>", self._on_resize)
        self.bind("<Button-1>", self._on_press)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)

    def show(self, weeks: list[tuple[str, tuple[Day, ...]]]) -> None:
        """每週一組（左上角的標題，週一到週六）。內容沒變的日期不重畫。"""
        same_frame = [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in weeks] == \
                     [(t, [(d.date_text, d.today, d.past) for d in days]) for t, days in self._weeks]
        self._weeks = weeks
        names = tuple(dict.fromkeys(self._doctors())) if self._doctors else ()
        if names != self._names:
            self._names, same_frame = names, False
        mine = self._whose() if self._whose else ""
        if mine != self._mine:
            self._mine, same_frame = mine, False
        self._draw(everything=not same_frame)

    def pick(self, doctor: str) -> None:
        """標出這位醫師；空字串取消。"""
        self._picked = doctor
        self._light()

    def _light(self, now: bool = True) -> None:
        """一次只亮一位：滑鼠指到的優先，移開後回到點選的那位。

        只動底色有變的方塊，而且改一塊畫一塊：亮起來的分散在整張表，一起改的話 Tk 會把包住它們的
        範圍（等於整張）重畫一次，要 20 毫秒以上。`now=False` 時只馬上畫滑鼠下面那一格，其他的分小段畫，
        中間讓滑鼠先走；一次畫完十幾格要 15 毫秒，滑鼠快速移動就會頓（2026-12-25）。"""
        lit, self._plain = self._hovered or self._picked, {}
        want = set(self.find_withtag(self._pointed)[:1]) if self._pointed in self._people else set()
        first = sorted(want)
        for cells in self._cells.values():
            for item, fill, doctors in cells:
                self._plain[item] = fill
                if lit in doctors:
                    want.add(item)
        self._want, self._lit = want, self._lit & self._plain.keys()
        if now:
            self._paint(None)
            return
        for item in first:
            self._fill(item)
        if self._paint_job is None and self._want != self._lit:
            self._paint_job = self.after(1, self._paint, PAINT_MS)

    def _paint(self, limit: float | None) -> None:
        """把還沒換好底色的方塊換掉，先熄再亮；有 `limit` 時畫到這麼久就先停，下一次再繼續。"""
        if self._paint_job is not None:
            self.after_cancel(self._paint_job)
            self._paint_job = None
        start = time.perf_counter()
        for item in (*sorted(self._lit - self._want), *sorted(self._want - self._lit)):
            self._fill(item)
            if limit is not None and (time.perf_counter() - start) * 1000 >= limit:
                break
        if self._want != self._lit:
            self._paint_job = self.after(1, self._paint, PAINT_MS)

    def _fill(self, item: int) -> None:
        on = item in self._want
        if on == (item in self._lit):
            return
        self.itemconfigure(item, fill=theme.PICKED.fill if on else self._plain[item])
        self._lit ^= {item}
        if not self._drawing:
            self.update_idletasks()

    # ── 版面 ─────────────────────────────────────────────────────────
    def _on_resize(self, _event: Any) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        # 拖拉視窗時一秒會來幾十次；等停下來再畫一次
        self._resize_job = self.after(15 if not self._drawn else 60, self._after_resize)

    def _after_resize(self) -> None:
        self._resize_job = None
        self._draw(everything=True)

    def _measure(self) -> _Layout:
        """由視窗大小決定字級和列高。字級先照設定，四列放不下、或姓名和人數放不進一欄才縮小；大視窗每個時段一樣高。"""
        f, w, h, weeks = self._fonts, self.winfo_width(), self.winfo_height(), len(self._weeks)
        roomy = h / weeks > f.px(330)
        gap, head, edge = f.px(12), f.px(40 if roomy else 28), f.px(6)
        gutter = f.get(14, True).measure("8 週後") + f.px(20 if roomy else 14)      # 最長的標題；換看別週時欄位才不會移動
        between = f.px(8 if w < f.px(620) else 34 if roomy and w > f.px(1100) else 14)
        col = (w - gutter - f.px(8) - between * 5) / 6
        longest = max((row.name for _title, days in self._weeks for day in days for rows in day.sessions for row in rows), key=len, default="")

        def wide(size: int) -> int:             # 最長的姓名加上三位數的人數標籤
            return self._row_font(size, True).measure(longest) + f.px(3) + self._tag_width("100", max(11, size - 2))

        def whole(size: int) -> int:            # 再加上診間號碼和「額滿」：字大一點不能換來診間不見
            return (self._row_font(size, True).measure(longest) + f.get(size - 1, False, True).measure("103") + f.px(18)
                    + self._tag_width("額滿", max(11, size - 2)) + f.get(size + 1, True, True).measure("64"))

        for names in (self._measure_names(w - gutter, roomy), None):
            top = names.height if names else 0
            band = ((h - top - gap * (weeks - 1)) / weeks - head) / len(SESSIONS)
            for size in (14, 13, 12, 11):
                line = f.get(size).metrics("linespace") + 1
                if line * ROWS + edge <= band and (whole if size > 12 else wide)(size) <= col:
                    break
            rows = max(1, min(ROWS, int((band - edge) // line)))
            if rows == ROWS:
                break
        if wide(size) > col:
            size = 10
        row_h = max(line, min(line + f.px(8), (band - edge) / rows))
        room = int((band - edge) * len(SESSIONS) / row_h + .01)
        shares = ((rows,) * len(SESSIONS),) * weeks if roomy else tuple(share([max((len(day.sessions[s]) for day in days if not day.past), default=0) for s in range(len(SESSIONS))], room) for _title, days in self._weeks)
        tops = []
        for week, each in enumerate(shares):
            y = top + week * (h - top + gap) / weeks
            spare = max(0.0, (band - edge) * len(SESSIONS) - sum(each) * row_h) / len(SESSIONS)
            edges = [y, y + head]
            for many in each:
                edges.append(edges[-1] + edge + many * row_h + spare)
            tops.append(tuple(edges))
        return _Layout(w, h, roomy, head, size, shares, row_h, gutter, col, between, tuple(tops), names,
                       self._measure_date(col, size, roomy))

    def _measure_date(self, col: float, size: int, roomy: bool) -> _DateStyle:
        """最寬的日期也要放得下。省掉「今天」時，深藍線還在。"""
        f, normal = self._fonts, 18 if roomy else 15
        weekday = f.get(size)
        for style in (_DateStyle(normal, True, True, True), _DateStyle(normal, True, True, False), _DateStyle(normal, True, False, False),
                      _DateStyle(13, True, False, False), _DateStyle(13, False, False, False), _DateStyle(11, False, False, False)):
            need = weekday.measure("週三" if style.weekday else "三") + f.px(8) + f.get(style.size, True, True).measure("12/28")
            if style.today:
                need += f.px(8) + f.get(size - 1, True).measure("今天")
            if style.summary:
                need += f.get(size - 1).measure("12 診可掛") - f.get(size - 1, True).measure("今天")
            if need <= col:
                break
        return style

    def _measure_names(self, width: int, roomy: bool) -> _Names | None:
        """一行放得下就一行；放不下先縮小字級，再不行才分成兩行。"""
        if not self._names:
            return None
        f = self._fonts
        room = width - f.px(8)
        for size, between in ((14, 24 if roomy else 14), (13, 24 if roomy else 14), (13, 10), (12, 14), (12, 9)):
            need = max(f.get(size).measure(name) for name in self._names) + f.px(between)
            per_line = max(1, min(len(self._names), int(room // need)))
            if per_line == len(self._names):
                break
        line_h = f.px(34 if roomy else 25)
        lines = -(-len(self._names) // per_line)
        return _Names(size, per_line, min(need + f.px(6), room / per_line), line_h, line_h * lines + f.px(4 if roomy else 1))

    def _draw(self, everything: bool) -> None:
        if not self._weeks or self.winfo_width() < 50 or self.winfo_height() < 50:
            return                              # 分頁還沒顯示；有了大小會再叫一次
        self._drawing, self._pointed = True, "?"            # 舊的方塊可能不在了，下次滑鼠一動或離開再認一次
        layout = self._measure()
        if everything or layout != self._layout:
            self.delete("all")
            self._drawn.clear()
            self._commands.clear()
            self._people.clear()
            self._cells.clear()
            self._layout = layout
            self._draw_names()
            for w, (title, _days) in enumerate(self._weeks):
                self._draw_frame(w, title)
        for w, (_title, days) in enumerate(self._weeks):
            for d, day in enumerate(days):
                if self._drawn.get((w, d)) != day:
                    self.delete(f"day{w}_{d}")
                    self._cells.pop(f"day{w}_{d}", None)
                    for known in (self._commands, self._people):
                        for tag in [t for t in known if t.startswith(f"day{w}_{d}_")]:
                            del known[tag]
                    self._draw_day(w, d, day)
                    self._drawn[(w, d)] = day
        if self._hovered or self._picked:
            self._light()                       # 剛畫好的都是平常的底色
        self._drawing = False

    # ── 畫 ───────────────────────────────────────────────────────────
    def _text(self, x: float, y: float, text: str, size: float, ink: str, *, bold: bool = False,
              number: bool = False, anchor: Any = "w", tags: Any = ()) -> int:
        return self.create_text(x, y, text=text, anchor=anchor, fill=ink, tags=tags,
                                font=self._fonts.get(size, bold, number))

    def _cell(self, group: str, box: tuple[float, float, float, float], fill: str, doctors: frozenset[str], tags: Any) -> None:
        """一列的底色方塊。沒有底色的也要墊一塊，點到字與字之間的空白才有反應，醫師被指到時才有東西可以亮。"""
        item = theme.rounded(self, *box, self._fonts.px(4), fill, tags=tags)
        self._cells.setdefault(group, []).append((item, fill, doctors))

    def _draw_names(self) -> None:
        names, f = self._page().names, self._fonts
        if names is None:
            return
        edge = f.px(5)
        for n, name in enumerate(self._names):
            line, column = divmod(n, names.per_line)
            x, y, tag = self._page().gutter + column * names.step, line * names.line_h, f"name{n}"
            self._cell("names", (x - edge, y + 1, x + names.step - edge - f.px(2), y + names.line_h - 1), theme.SURFACE, frozenset((name,)), tag)
            self._text(x, y + names.line_h / 2, name, names.size, theme.INK, tags=tag)
            self._people[tag] = name

    def _tag(self, right: float, middle: float, text: str, size: float, tone: theme.Tone, tags: Any) -> None:
        """一小塊底色上的字，靠右放。"""
        f, font = self._fonts, self._tag_font(size)
        half, left = font.metrics("linespace") / 2, right - self._tag_width(text, size)
        self.create_rectangle(left, middle - half + f.px(1), right, middle + half, fill=tone.fill, width=0, tags=tags)
        self.create_text((left + right) / 2, middle, text=text, font=font, fill=tone.ink, tags=tags)

    def _tag_width(self, text: str, size: float) -> int:
        return self._tag_font(size).measure(text) + self._fonts.px(6 if size > 11 else 3) * 2

    def _row_font(self, size: float, strong: bool) -> Any:
        return self._fonts.get(size, strong and self._fonts.px(size) > 12)       # 更小的粗體字筆畫會糊在一起

    def _tag_font(self, size: float) -> Any:
        """粗體的小字在一般螢幕上筆畫會糊在一起，小的改用一般粗細。"""
        return self._fonts.get(size, self._fonts.px(size) > 11)

    def _draw_frame(self, week: int, title: str) -> None:
        page, f = self._page(), self._fonts
        middle = page.tops[week][0] + (page.head - f.px(3)) / 2
        self._text(f.px(6), middle, title, page.size, theme.INK, bold=True)
        for s, name in enumerate(SESSIONS):
            y = page.tops[week][s + 1]
            for x in (page.gutter + column * (page.col + page.gap) for column in range(6 if s else 0)):
                self.create_line(x, y, x + page.col, y, fill=theme.LINE)
            self._text(f.px(6), y + f.px(3) + page.row_h / 2, name, page.size - 1, theme.MUTED)

    def _page(self) -> _Layout:
        assert self._layout is not None         # `_draw` 先量好才會畫
        return self._layout

    def _draw_day(self, week: int, column: int, day: Day) -> None:
        page = self._page()
        tag, edges = f"day{week}_{column}", page.tops[week]
        x = page.gutter + column * (page.col + page.gap)
        self._draw_date(x, edges[0], day, tag)
        for s, rows in enumerate(day.sessions if not day.past else ()):
            self._draw_session(x, edges[s + 1], rows, page.rows[week][s], tag, f"{tag}_{s}", day.partly_old())

    def _draw_date(self, x: float, top: float, day: Day, tag: str) -> None:
        """「週四 12/24」和下面一條線。今天是深藍字、粗的深藍線；紅色只留給止掛和額滿。"""
        page, f = self._page(), self._fonts
        middle = top + (page.head - f.px(3)) / 2
        ink = theme.FADED if day.past else theme.TODAY if day.today else theme.INK
        base = top + page.head - f.px(3)
        self.create_rectangle(x, base - (f.px(2) if day.today else 0), x + page.col, base + 1,
                              fill=theme.LINE if day.past else ink, width=0, tags=tag)
        if day.today and page.date.today:
            self._text(x + page.col, middle, "今天", page.size - 1, ink, bold=True, anchor="e", tags=tag)
        elif page.date.summary and not day.past:
            said = day.summary()
            left = f.px(16) + f.get(page.size).measure("週三") + f.get(page.date.size, True, True).measure("12/28")
            if f.get(page.size - 1).measure(said) <= page.col - left:         # 窄螢幕放不下「至少」時就不寫
                self._text(x + page.col, middle, said, page.size - 1, theme.MUTED, anchor="e", tags=tag)
        weekday = self._text(x, middle + 1, day.weekday if page.date.weekday else day.weekday[-1], page.size,
                             theme.MUTED if ink == theme.INK else ink, tags=tag)
        self._text(self.bbox(weekday)[2] + f.px(8), middle, day.date_text, page.date.size, ink,
                   bold=not day.past, number=True, tags=tag)

    def _draw_session(self, x: float, y: float, rows: tuple[Row, ...], many: int, tag: str, more_tag: str,
                      mark_old: bool = False) -> None:
        page, f = self._page(), self._fonts
        size, row_h, col = page.size, page.row_h, page.col
        shown = rows if len(rows) <= many else rows[:many - 1]
        own = next((row for row in rows[len(shown):] if row.doctor == self._mine), None) if shown else None
        if own:                                                         # 自己的診不收進「還有 N 位」：換掉列出來的最後一位
            shown = (*shown[:-1], own)
        for i, row in enumerate(shown):
            self._draw_row(x, y + f.px(3) + i * row_h, col, row_h, row, size, tag, f"{more_tag}_{i}", mark_old)
        if hidden := tuple(row for row in rows if row not in shown):
            top, edge = y + f.px(3) + len(shown) * row_h, min(f.px(5), page.gap // 2)
            self._cell(tag, (x - edge, top, x + col + edge, top + row_h - 1), theme.SURFACE,
                       frozenset(row.doctor for row in hidden), (tag, more_tag))      # 沒列出來的醫師被指到，這裡也要亮
            kinds = {row.kind for row in hidden}
            ink = theme.STOPPED.ink if "limit" in kinds else theme.NEAR.ink if "near" in kinds else theme.LINK
            self._text(x, top + row_h / 2, f"還有 {len(hidden)} 位", size - 1, ink, bold=ink != theme.LINK, tags=(tag, more_tag))
            self._commands[more_tag] = lambda e: self._show_hidden(e, hidden)

    def _tag_at(self, event: Any) -> str:
        """滑鼠下面可以點的東西；沒有就回空字串。"""
        for item in reversed(self.find_overlapping(event.x, event.y, event.x, event.y)):
            for tag in self.gettags(item):
                if tag in self._people or tag in self._commands:
                    return tag
        return ""

    def _on_press(self, event: Any) -> None:
        tag = self._tag_at(event)
        if doctor := self._people.get(tag):
            self._on_pick("" if doctor == self._picked else doctor)
        elif tag:
            self._commands[tag](event)

    def _on_motion(self, event: Any) -> None:
        self._point_at(self._tag_at(event))

    def _on_leave(self, _event: Any) -> None:
        theme.hand(self, False)             # 游標設在外框：不馬上放掉，旁邊的東西也會是手指
        self._point_at("")

    def _point_at(self, tag: str) -> None:
        if tag == self._pointed:
            return                              # 還在同一塊上：不重新計時，滑鼠一直動也會亮
        doctor, before = self._people.get(tag, ""), self._people.get(self._pointed, "")
        self._pointed = tag
        if tag:
            theme.hand(self, True)
            if doctor:
                if self._hovered and doctor != self._hovered:
                    self._hovered = ""          # 前一位的整組馬上開始熄，不會拖在後面
                self._light(now=False)
        if self._hover_job is not None:
            if doctor and doctor == before:
                return
            self.after_cancel(self._hover_job)
            self._hover_job = None
        if doctor != self._hovered or not tag:
            self._hover_job = self.after(HOVER_MS if doctor else LEAVE_MS, lambda: self._hover(doctor))

    def _hover(self, doctor: str) -> None:
        self._hover_job, self._hovered = None, doctor
        if not self._pointed:
            theme.hand(self, False)
        self._light(now=False)

    def _draw_row(self, x: float, y: float, col: float, row_h: float, row: Row,
                  size: float, day_tag: str, row_tag: str, mark_old: bool = False) -> None:
        f, kind, middle, tag, edge = self._fonts, row.kind, y + row_h / 2, (day_tag, row_tag), min(self._fonts.px(5), self._page().gap // 2)
        self._cell(day_tag, (x - edge, y, x + col + edge, y + row_h - 1), theme.SURFACE, frozenset((row.doctor,)), tag)
        number, note = row.parts()
        alarm = {"limit": theme.STOPPED.ink, "full": theme.STOPPED.ink, "near": theme.NEAR.ink}.get(kind)
        label = {"limit": theme.LIMIT_TAG, "full": theme.FULL_TAG}.get(kind)
        if kind == "full":
            note = note.replace("已額滿", "額滿")
        if mark_old and row.old and number and not note:
            note = "上次"
        strong = kind not in ("off", "full")                     # 還掛得進去、正在看的才用粗體
        tag_size = max(11, size - 2)
        value_ink = alarm or (theme.QUIET if kind == "off" or row.old else theme.INK)      # 變成藍底時也要讀得清楚
        number_font = f.get(size + 1, kind != "off" and not row.old, True)

        def note_width(text: str) -> int:
            return 0 if not text else self._tag_width(text, tag_size) if label else f.get(size - 1, kind == "near").measure(text)

        right = x + col
        note_x = right - (number_font.measure(number) + f.px(9 if label else 7) if number else 0)
        name_font, place_font = self._row_font(size, strong), f.get(size - 1, False, True)
        base = middle + name_font.metrics("ascent") - name_font.metrics("linespace") / 2

        def on_line(font: Any) -> float:
            """數字和中文是兩種字型，中線對齊時底線會差 1 像素；這裡讓底線對齊。"""
            return round(base - font.metrics("ascent") + font.metrics("linespace") / 2)

        place_x = x + max(name_font.measure("王王王"), name_font.measure(row.name)) + f.px(6)
        place, room = row.place, note_x - f.px(3) - place_x
        if place_font.measure(place) + note_width(note) > room:
            place, note = _SHORT_PLACE.get(place, place), note.partition("・")[0]
        if place_font.measure(place) + note_width(note) > room:
            note = _SHORT_NOTE.get(note, note.replace(" ", ""))
            if place_font.measure(place) + note_width(note) > room:
                place = ""                  # 只有右邊開著醫師面板的小螢幕會到這裡；關掉面板就看得到
        tight = bool(note and number) and name_font.measure(row.name) + f.px(3) + note_width(note) > note_x - x
        if tight:
            note = ""                       # 連姓名旁邊都放不下：人數自己變成標籤，或只留警示色
        self.create_text(x, middle, text=row.name, anchor="w", font=name_font, tags=tag,
                         fill=theme.TODAY if kind == "running" else theme.INK if strong else theme.QUIET)
        if row.doctor == self._mine:
            low = middle + name_font.metrics("linespace") // 2 - f.px(1)
            self.create_line(x, low, x + name_font.measure(row.name), low, width=max(1, f.px(1.5)), tags=tag,
                             fill=theme.INK if strong else theme.QUIET)
        self._text(place_x, on_line(place_font), place, size - 1, theme.QUIET, number=True, tags=tag)
        if tight and label:
            self._tag(right, middle, number, tag_size, label, tag)
        elif number:
            self.create_text(right, on_line(number_font), text=number, anchor="e", fill=value_ink, font=number_font, tags=tag)
        if note and label:
            self._tag(note_x, middle, note, tag_size, label, tag)
        elif note:
            self._text(note_x, middle, note, size - 1, theme.TODAY if kind == "running" else alarm or theme.QUIET, bold=kind == "near",
                       anchor="e", tags=tag)
        self._people[row_tag] = row.doctor

    def _show_hidden(self, event: Any, rows: tuple[Row, ...]) -> None:
        menu = self._menu = self._menu or tk.Menu(self, tearoff=False, font=self._fonts.get(14))
        menu.delete(0, "end")
        for row in rows:
            number, note = row.parts()
            menu.add_command(label="　".join(p for p in (row.name, row.place, f"{number}人" if number else "", note) if p),
                             command=lambda doctor=row.doctor: self._on_pick(doctor))
        menu.tk_popup(event.x_root, event.y_root)
