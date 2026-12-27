"""診斷碼快查的視窗：上面搜尋，左邊分類，中間清單，右邊部位圖與詳細資料。"""
from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from collections.abc import Callable, Iterable
from dataclasses import replace
from tkinter import ttk

from cmuh_common import ui_theme as theme, ui_widgets
from cmuh_common.ui_layout import open_window, px

from . import catalog, general, sites
from .body_map import BodyMap
from .book import Book, only_old, visit
from .details import Details
from .notes import Reader
from .result_list import Line, ResultList
from .search import Search
from .side import SideList, SpecialtyPicker
from .usage import Usage

TITLE = "診斷碼快查"
_HINT = "打疾病名稱、俗名、英文縮寫或代碼，例如：香港腳、bcc 鼻、右腳 蜂窩、L40.0、696.1"
_CHAPTERS = (*catalog.CHAPTERS, general.CHAPTER)
_VISITS = (("A", "初期"), ("D", "後續"), ("S", "後遺症"), ("", "全部"))        # 官方用語：初期照護、後續照護


class DiagnosisWindow:
    def __init__(self, window: tk.Tk, usage: Usage, copy: Callable[[str], bool], load: Callable[[], Book] = Book,
                 read: Callable[[Book], Reader] = Reader) -> None:
        self.window, self._usage, self._to_clipboard = window, usage, copy
        self.book: Book | None = None
        self._read = read
        self._group, self._place = "", "常用"           # 正在選部位的診斷；左邊的分類
        self._only: dict[str, frozenset[int]] = {}      # 搜尋時，部位診斷裡只有這幾列符合
        ui_widgets.install(window)
        window.title(TITLE)
        window.configure(background=theme.SURFACE)
        open_window(window, 1240, 800, least=(980, 600))
        self.fonts = theme.Fonts(window)
        self._build()
        for key, action in (("<Down>", lambda: self.list.step(1)), ("<Up>", lambda: self.list.step(-1)),
                            ("<Next>", lambda: self.list.step(8)), ("<Prior>", lambda: self.list.step(-8)),
                            ("<Escape>", self._clear)):
            window.bind(key, lambda _e, do=action: do())
        self.entry.bind("<Return>", lambda _e: self._open(self.list.current))
        self.entry.bind("<Shift-Return>", lambda _e: self._copy_old())
        self.query.trace_add("write", lambda *_a: self._typed())
        self.entry.focus_set()

        self._reader: Reader | None = None
        self._loaded: queue.Queue[Book | None] = queue.Queue()
        # 視窗畫好才開始讀：兩件事同時做會互相搶，視窗要多等將近一秒才出現
        window.after_idle(lambda: window.after(1, lambda: self._start(load)))

    # ── 畫面 ──
    def _build(self) -> None:
        window, fonts = self.window, self.fonts
        gap = px(window, 16)
        top = ttk.Frame(window, padding=(gap, gap, gap, px(window, 8)))
        top.pack(fill="x")
        self.query = tk.StringVar(window)
        self.entry = ttk.Entry(top, textvariable=self.query, font=fonts.get(18))
        self.entry.pack(side="left", fill="x", expand=True, ipady=px(window, 3))
        self._hint = tk.Label(self.entry, text=_HINT, font=fonts.get(15), foreground=theme.MUTED, background=theme.SURFACE,
                              cursor="xterm")
        self._hint.place(x=px(window, 12), rely=0.5, anchor="w")
        self._hint.bind("<Button-1>", lambda _e: self.entry.focus_set())
        ttk.Button(top, text="清除", command=self._clear).pack(side="left", padx=(px(window, 8), 0))

        foot = ttk.Frame(window, padding=(gap, px(window, 6), gap, px(window, 10)))
        foot.pack(side="bottom", fill="x")
        self.status = ttk.Label(foot, style="Note.TLabel", padding=0)
        self.status.pack(side="left")
        ttk.Label(foot, text="Enter 複製 ICD-10　Shift+Enter 複製 ICD-9　↑↓ 選擇　Esc 返回", style="Note.TLabel",
                  padding=0).pack(side="right")

        page = ttk.Frame(window, padding=(gap, 0))
        page.pack(fill="both", expand=True)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)
        left = ttk.Frame(page)
        left.grid(row=0, column=0, sticky="ns", padx=(0, gap))
        self.specialties = SpecialtyPicker(left, window, fonts, self._usage.specialties, self._specialties_changed, self.entry.focus_set)
        self.specialties.pack(side="bottom", fill="x")
        ttk.Separator(left).pack(side="bottom", fill="x", pady=px(window, 10))
        self.side = SideList(left, _CHAPTERS, self._place, self._browse, self._shows_category)
        self.side.pack(fill="both", expand=True)

        middle = ttk.Frame(page)
        middle.grid(row=0, column=1, sticky="nsew")
        head = ttk.Frame(middle)
        head.pack(fill="x", pady=(0, px(window, 4)))
        self._back = ttk.Button(head, text="← 回清單", command=self._to_list)
        self.heading = ttk.Label(head, style="Heading.TLabel", padding=(px(window, 12), px(window, 4)))
        self.heading.pack(side="left")
        self._visits = ttk.Frame(head)
        self.visit = tk.StringVar(window, "A")
        for value, text in _VISITS:
            ttk.Radiobutton(self._visits, text=text, value=value, variable=self.visit, style="Choice.TRadiobutton",
                            command=self._refresh).pack(side="left", padx=(px(window, 4), 0))
        self.note = ttk.Label(middle, style="Note.TLabel", padding=(px(window, 12), 0, 0, px(window, 6)))
        self.list = ResultList(middle, fonts, self._selected, self._open, self._copy_code)
        self.list.pack(fill="both", expand=True)

        right = ttk.Frame(page, width=fonts.px(340))
        right.grid(row=0, column=2, sticky="ns", padx=(gap, 0))
        right.pack_propagate(False)
        self._map_side = ttk.Frame(right)
        self.map = BodyMap(self._map_side, fonts, self._region)
        self.map.pack()
        self.details = Details(right, fonts, self._copy, self.search_for, self._pin)
        self.details.pack(side="bottom", fill="both", expand=True)
        self.list.show((), "正在讀取診斷碼…")

    def _shows_category(self) -> bool:
        return not self.query.get().strip() and not self._group

    # ── 讀資料 ──
    def _start(self, load: Callable[[], Book]) -> None:
        threading.Thread(target=self._load, args=(load,), name="DiagnosisCodes", daemon=True).start()
        self._wait()

    def _load(self, load: Callable[[], Book]) -> None:
        try:
            book = load()
        except Exception:
            logging.exception("[診斷碼] 讀不到資料")
            self._loaded.put(None)
            return
        self._loaded.put(book)
        book.prepare()
        self._reader = self._read(book)             # 準備好之前先用一般的搜尋

    def _wait(self) -> None:
        try:
            self.book = self._loaded.get_nowait()
        except queue.Empty:
            self.window.after(30, self._wait)
            return
        if self.book is None:
            self.list.show((), "讀不到診斷碼資料。請關掉這個視窗，從主程式重新開啟；還是不行請更新主程式。")
            return
        self._search = Search(self.book, self._usage.score, lambda: self._usage.specialties, lambda: self._reader)
        year, month, day = self.book.edition[:3], self.book.edition[3:5], self.book.edition[5:]
        self._source = f"資料來源：衛生福利部中央健康保險署（{year}/{month}/{day} 更新）"
        self.status.configure(text=self._source)
        self._refresh()

    # ── 清單的內容 ──
    def _line(self, name: str) -> Line | None:
        book = self.book
        assert book is not None
        pinned = name in self._usage.pinned
        if name.startswith("@"):
            group = catalog.GROUP.get(name[1:])
            return Line(group.name, name, "", group.english, (), pinned) if group else None
        if name not in book.row:                    # 換年度版本後不在了的舊代碼
            return None
        n = book.row[name]
        return Line(book.chinese[n], name, "" if only_old(name) else name, book.english[n], tuple((o.code, o.same) for o in book.old(n)), pinned)

    def _lines(self, blocks: Iterable[tuple[str, Iterable[str]]]) -> list[Line]:
        """（小標題, 有哪些）→ 清單；同一個診斷只出現一次，沒有內容的小標題不列。"""
        lines: list[Line] = []
        done: set[str] = set()
        for title, names in blocks:
            found = [line for name in names if name not in done and not done.add(name) and (line := self._line(name))]  # type: ignore[func-returns-value]
            if found:
                lines += [Line(title), *found] if title else found
        return lines

    def _refresh(self) -> None:
        """依現在的搜尋、分類或部位重新列。"""
        if self.book is None:
            return
        query, note, visits = self.query.get().strip(), "", ""
        self.side.current.set("" if query else self._place)
        if self._group:
            self._back.pack(side="left", padx=(px(self.window, 12), 0), before=self.heading)
            lines, title = self._group_lines()
            visits = "ADS" if catalog.GROUP[self._group].visits else ""
        else:
            self._map_side.pack_forget()
            self._back.pack_forget()
        if not self._group and query:
            found = self._search.find(query, self.visit.get())
            lines = [replace(line, known_as=self._search.known_as(line.name, query)) for line in self._lines((("", found.items),))]
            note, visits, self._only = found.note, found.visits, found.only
            more = found.total - len(found.items)
            title = f"找到 {found.total} 個"
            note += f"先列 {len(found.items)} 個，多打一個詞可以縮小範圍。" if more else ""
        elif not self._group:
            self._only = {}
            lines, title = self._category_lines()
        self.heading.configure(text=title if lines or not query else "找不到")
        if visits and visits != "A":
            self._visits.pack(side="right", before=self.heading)        # 先留位置給按鈕，標題太長就切標題
        else:
            self._visits.pack_forget()
        if note:
            self.note.configure(text=note)
            self.note.pack(fill="x", before=self.list)
        else:
            self.note.pack_forget()
        self.list.show(lines, "找不到符合的診斷碼。可以試試其他說法、英文，或只打前面幾個字。")
        self.details.clear("點一個診斷，這裡會列出完整名稱、俗名和所有對應的 ICD-9。" if lines and not self._group else "")
        if query and lines:
            self.list.step(1)

    def _category_lines(self) -> tuple[list[Line], str]:
        assert self.book is not None
        chapter, _, name = self._place.partition("/")
        if chapter == "常用":
            return self._lines((("已釘選", self._usage.pinned), ("最近常用", self._usage.most_used(12)),
                                ("皮膚科常用", catalog.COMMON))), "常用"
        sections = dict(_CHAPTERS)[chapter]
        if not name:
            return self._lines((section.name, section.first.split()) for section in sections), chapter
        section = next(section for section in sections if section.name == name)
        rest = ("@" + self.book.groups[n] if self.book.groups[n] else self.book.codes[n]
                for n in self.book.under(section.rest) if visit(self.book.codes[n]) in ("", "A"))
        return self._lines((("常見", section.first.split()), ("這一類的其他代碼", rest))), f"{chapter} › {name}"

    def _group_lines(self) -> tuple[list[Line], str]:
        """正在選部位的診斷：更新部位圖，回傳那個部位的代碼。"""
        book, group = self.book, catalog.GROUP[self._group]
        assert book is not None
        rows = self._show_map(self._group)
        region = self.map.region
        if region:
            rows = [n for n in rows if book.sites[n] & sites.bit(region)]
            rows.sort(key=lambda n: (book.sites[n].bit_count(), "nspecified" in book.english[n]))
        else:
            rows.sort(key=lambda n: "nspecified" in book.english[n])
        title = group.name + (f"：{sites.label(region)}" if region else "")
        return self._lines((("", (book.codes[n] for n in rows)),)), f"{title}（{len(rows)} 個）"

    def _show_map(self, key: str) -> list[int]:
        """畫出這個診斷有哪些部位可以選；回傳它的代碼在第幾列。"""
        book, wanted = self.book, self.visit.get()
        assert book is not None
        rows = [n for n in book.members[key] if (not wanted or visit(book.codes[n]) in ("", wanted)) and n in self._only.get("@" + key, book.members[key])]
        counts = {region: sum(1 for n in rows if book.sites[n] & sites.bit(region)) for region in sites.REGIONS}
        self.map.show(counts, self.map.region if counts.get(self.map.region) else "")
        self._map_side.pack(side="top", fill="x")
        return rows

    # ── 操作 ──
    def _typed(self) -> None:
        if self.query.get():
            self._hint.place_forget()
        else:
            self._hint.place(x=px(self.window, 12), rely=0.5, anchor="w")
        self._leave_group()
        if self.book is not None:
            self.status.configure(text=self._source, foreground=theme.MUTED)
        self._refresh()

    def search_for(self, text: str) -> None:
        self.query.set(text)
        self.entry.icursor("end")
        self.entry.focus_set()

    def _clear(self) -> None:
        """清掉搜尋；已經是空的就從部位圖退回清單，再回到常用。科別的面板開著時先關掉它。"""
        if self.specialties.close():
            return
        if not self.query.get():
            if self._group:
                self._leave_group()
            else:
                self._place = "常用"
                self.side.open("")
            self._refresh()
        self.query.set("")
        self.entry.focus_set()

    def _leave_group(self) -> None:
        self._group, self.map.region = "", ""

    def _to_list(self) -> None:
        self._leave_group()
        self._refresh()

    def _browse(self, place: str) -> None:
        if place == self._place and self._shows_category():
            return                              # 只是收合：清單停在原來的地方
        self._place = place
        self.entry.focus_set()                  # 點完分類可以直接打字
        self._leave_group()
        if self.query.get():
            self.query.set("")                  # 會重新列一次
        else:
            self._refresh()

    def _specialties_changed(self, ticked: tuple[str, ...]) -> None:
        if self._usage.set_specialties(ticked):
            self.status.configure(text="縮寫科別已儲存", foreground=theme.GOOD)
        else:
            self.status.configure(text="縮寫科別存不起來，關掉這個視窗後會回到原來的設定。", foreground=theme.STOPPED.ink)
        if self.query.get().strip():
            self._refresh()

    def _region(self, region: str) -> None:
        if not self._group:                     # 清單上選到「選部位」的診斷，直接在圖上點
            self._group = self.list.current[1:]
        self.map.region = region
        self._refresh()

    def _selected(self, name: str) -> None:
        book = self.book
        if book is None or not name:
            return
        if name.startswith("@"):
            self._show_map(name[1:])
            self.details.clear("在圖上點部位，就會列出那裡的代碼。按 Enter 可以看全部部位。")
            return
        if not self._group:
            self._map_side.pack_forget()
        self.details.show(book, name, name in self._usage.pinned)
        if self._group:
            self.map.show(self.map._counts, self.map.region, book.sites[book.row[name]])

    def _open(self, name: str) -> None:
        """Enter 或點兩下：複製 ICD-10；要選部位的打開部位圖。"""
        if name.startswith("@"):
            self._group, self.map.region = name[1:], ""
            self._refresh()
        elif name:
            code = only_old(name) or name
            if self._copy_code(name, code):
                self.list.flash(f"{name} {code}")

    def _copy_old(self) -> str:
        """Shift+Enter：只有一個 ICD-9 就複製；有好幾個要自己選。"""
        name = self.list.current
        if self.book is not None and name in self.book.row:
            old = self.book.old(self.book.row[name])
            if len(old) == 1:
                if self._copy_code(name, old[0].code):
                    self.list.flash(f"{name} {old[0].code}")
            else:
                self.status.configure(text=f"{name} 對應 {len(old)} 個 ICD-9，請在右邊點選要哪一個。" if old
                                      else f"{name} 沒有對應的 ICD-9。", foreground=theme.INK)
        return "break"

    def _copy_code(self, name: str, code: str) -> bool:
        return self._copy(code, code, name)

    def _copy(self, text: str, what: str, name: str = "") -> bool:
        if not self._to_clipboard(text):
            self.status.configure(text="複製失敗：剪貼簿正被其他程式使用，請再按一次。", foreground=theme.STOPPED.ink)
            return False
        self.status.configure(text=f"已複製　{what}", foreground=theme.GOOD)
        used = name or self.list.current
        if used:
            self._usage.add(used)
            if self._group:
                self._usage.add("@" + self._group)
        return True

    def _pin(self, name: str) -> None:
        pinned = self._usage.toggle_pin(name)
        self.status.configure(text=f"{only_old(name) or name} {'已釘選在第一頁' if pinned else '已取消釘選'}", foreground=theme.GOOD)
        if self.book is not None:
            self.details.show(self.book, name, pinned)
            self.list.show([replace(line, pinned=line.name in self._usage.pinned) for line in self.list.lines], keep=True)
