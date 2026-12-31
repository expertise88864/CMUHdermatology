"""「帶入診斷碼」（F6，或 F7 視窗標題列的按鈕）：讀病歷 → 找診斷 → 醫師勾選 → 打進 HIS 的診斷欄。

使用者定案（2026-12-23）：
  * 一律先開視窗列出找到的診斷，醫師勾選並按「帶入」之後才輸入；
  * 病歷裡的診斷全部列出（含每一個 r/o、三個月內較早日期的皮膚科診斷；超過三個月的收在一顆按鈕裡，點了才列；近三個月完全沒有診斷時直接列出來），先幫忙勾到合計 5 個，最多可以勾 6 個；
  * 不確定的也列出來、附病歷原文、不先勾；病歷寫沒有的收在最下面一行，點開才看得到；
  * 視窗裡可以打字找其他診斷，加進來的先勾好；病歷裡沒找到診斷時也開視窗；
  * 帶入之後，診斷欄就是勾選的那幾個（使用者 2026-12-25）：放得下 6 格時原有的都留著，只填空格；
    放不下時，勾新的就從最後面的原有診斷開始讓位，沒有勾的先被換掉。打完再核對一次；
  * 右邊畫出帶入後的六格，哪一格是新的、取代了誰都寫在那一格（使用者 2026-12-29；`diagnosis_cells.py`）。

怎麼從病歷找診斷在 `dxcodes/notes.py`，怎麼讀寫 HIS 在 `cmuh_common/his_diagnosis.py`。
"""
from __future__ import annotations

import ctypes
import itertools
import logging
import os
import threading
import time
import tkinter as tk
import traceback
from collections import Counter
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import TYPE_CHECKING, Any, NamedTuple

from cmuh_common import his_diagnosis, ui_theme as theme
from cmuh_common.atomic_io import safe_load_json
from cmuh_common.his_diagnosis import Chart, Stopped
from cmuh_common.paths import get_conf_path, get_settings_dir
from cmuh_common.ui_layout import ScrollArea
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.hotkey_state import SubsystemInterrupted, check_stop
from cmuh_common.his_window import bring_window_front
from cmuh_common.window_icon import apply_tk_window_icon
from cmuh_common import doctor_lists
from main_window import diagnosis_kept
from main_window.ask_doctor import ask
from main_window.diagnosis_cells import NAMELESS, Name, SixCells, look
from main_window.diagnosis_finer import FinerPanel, Link
from main_window.diagnosis_search import SearchBox, typing_method

if TYPE_CHECKING:
    from dxcodes.better import Better
    from dxcodes.book import Book
    from dxcodes.finer import Finer
    from dxcodes.notes import Finding, Reader, Reading
    from dxcodes.search import Search

SUGGESTED, MOST = 5, 6
EXISTING, OTHERS, ADDED = "原有診斷", "其他病史", "自己加的"
LATEST, LASTING = "最近一次", "過去病史"
UNSURE, REFUSED = "不確定，請對照病歷原文", "病歷寫沒有"
OLD = "超過三個月"
NAME = "帶入診斷碼"


#: 不夠確定、只列出來的（`dxcodes.sure.ASK`，這裡不先載入判讀程式）
NOT_SURE = "不確定，請確認"


class Option(NamedTuple):
    """勾選視窗裡的一列。`place`：原有診斷在第幾組；新找到的是 None。"""
    code: str
    name: str
    text: str               # 病歷裡寫的字；原有診斷是空的
    place: int | None
    ticked: bool
    group: str = ""         # 哪一個問題；同一組的列在一起
    when: str = ""
    quote: str = ""         # 不確定、寫沒有的：病歷原文
    was: str = ""           # 選細之前的代碼；原有診斷的話，就是醫院系統裡現在的
    was_name: str = ""
    better: Better | None = None        # 病歷寫得更清楚：「建議改成…」
    against: str = ""       # 病歷寫了什麼，和這個代碼不合
    plain: tuple[str, str, Better] | None = None        # 已經直接用了病歷寫明的型別：「改回…」換成這一個


def aside(reading: Reading) -> list[Option]:
    """不確定的和病歷寫沒有的：都不先勾，排在最後。"""
    return [Option(one.code, one.name, ("家人　" if one.doubt == "家人" else "") + one.text, None, False, group, group, one.quote)
            for group, some in ((UNSURE, reading.doubtful), (REFUSED, reading.denied)) for one in some]


def options(codes: Sequence[tuple[str, str]], found: Sequence[Finding], name_of: Callable[[str], str]) -> list[Option]:
    """原有的全部先勾，再依序勾新的，合計勾到 5 個；r/o 和這次沒寫到的過去病史不先勾（`notes.py`）。

    排列：原有診斷、每個問題一組（鑑別診斷和它同一組）、其他病史。輸入也照這個順序。
    """
    codes = [(his_diagnosis.dotted(ten), nine) for ten, nine in codes]                # HIS 裡有時是 L309
    rows = [Option(ten or nine, name_of(ten), "", place, True, EXISTING) for place, (ten, nine) in enumerate(codes) if ten or nine]
    room = SUGGESTED - len(rows)
    groups: dict[int, list[Option]] = {}
    for one in found:
        text = ("r/o " if one.unsure else "") + one.text
        groups.setdefault(one.problem, []).append(Option(one.code, one.name, text, None, not one.spare and room > 0, OTHERS, one.when, better=one.better, against=one.against, plain=one.plain))
        room -= not one.spare
    others = groups.pop(0, [])
    for n, group in enumerate(sorted(groups.values(), key=lambda group: (not group[0].when.startswith(LATEST), group[0].when != LASTING)), 1):
        rows += [row._replace(group=f"問題 {n}") for row in group]
    return rows + others


def plan(codes: Sequence[tuple[str, str]], rows: Sequence[Option]) -> list[tuple[int, str]]:
    """勾選的結果換成「第幾組打什麼」。"""
    new = [row.code for row in rows if row.ticked and row.place is None]
    drop = [row.place for row in rows if not row.ticked and row.place is not None]
    finer = [(row.place, row.code) for row in rows if row.ticked and row.place is not None and row.was]           # 原有診斷選細了：改寫同一格
    return finer + list(zip(his_diagnosis.targets(codes, drop), new, strict=False))


class Chooser:
    """勾選要帶入哪些診斷。`answer` 是全部的列（含自己加的）和最後有沒有勾；取消或關掉是 None。

    `search`：給了才有搜尋欄。`note`：病歷裡沒有新的診斷時，要告訴醫師的標題和說明。`open_old`：超過三個月的直接列出來。
    `finer`：籠統的代碼旁邊有「再選細一點」。
    """

    TEXT, NAME = 190, 200                   # 左邊的「病歷寫的字」「病名」各多寬
    PAUSE = 0.8                             # 選好更細的代碼後，這幾秒內的數字不算
    SETTLE = 0.3                            # 視窗剛出現的這一下，Enter 可能是打給別的視窗的
    SHOWN = 12                              # 左邊超過這麼多列就捲動
    FOLD = 6                                # 左邊超過這麼多列，就把較早的先收起來

    def __init__(self, root: tk.Misc, fonts: theme.Fonts, rows: Sequence[Option], search: Search | None = None, note: tuple[str, str] = ("", ""),
                 open_old: bool = False, finer: Finer | None = None) -> None:
        self.answer: list[Option] | None = None
        self.closed = threading.Event()
        px = fonts.px
        self._px = px
        self.window = window = tk.Toplevel(root, background=theme.SURFACE)
        window.withdraw()
        window.title("選擇要帶入的診斷")
        apply_tk_window_icon(window)
        window.resizable(False, False)
        window.attributes("-topmost", True)
        box = tk.Frame(window, background=theme.SURFACE)
        box.pack(fill="both", expand=True, padx=px(18), pady=px(14))

        def label(parent: tk.Misc, text: str, size: float, ink: str = theme.INK, bold: bool = False, wrap: int = 600) -> tk.Label:
            return tk.Label(parent, text=text, font=fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w",
                            justify="left", padx=0, pady=0, wraplength=px(wrap))

        self._rows, self._label = list(rows), label
        self._fonts, self._finer = fonts, finer
        self._panel: tuple[int, FinerPanel] | None = None                           # 正在選細一點的是哪一列
        self._cell_words: dict[int, Link] = {}                                      # 第幾格的「再選細一點」
        self._just_chosen = -self.PAUSE
        self._appeared, self._run_at = 0.0, -self.PAUSE
        self._run: tuple[str, tuple[list[bool], list[int]]] = ("", ([], []))     # 剛才連著打的數字，和打之前勾了哪些
        for text, size, ink, below in ((note[0], 16, theme.INK, 3 if note[1] else 8), (note[1], 13, theme.MUTED, 8)):
            if text:                                                                # 平常不寫：右邊的六格就說明了一切
                label(box, text, size, ink, bold=size == 16).pack(fill="x", pady=(0, px(below)))
        self._search = SearchBox(box, fonts, search, self._add, self._searching) if search else None
        page = self._search.under if self._search else box
        self._extra = tk.Frame(page, background=theme.SURFACE)
        self._extra.pack(fill="x")
        self._ticks = [tk.BooleanVar(window, row.ticked) for row in rows]
        result = SixCells(page, fonts, MOST, self._swap)                            # 不跟著左邊的清單捲動
        result.pack(side="right", fill="both", anchor="n", padx=(px(2), 0))
        left = [row for row in rows if row.place is None and row.group not in (OTHERS, UNSURE, REFUSED) and not row.when.endswith(OLD)]
        others = [row for row in rows if row.group == OTHERS]
        old = [row for row in rows if row.when.endswith(OLD)]
        unsure, refused = ([row for row in rows if row.group == group] for group in (UNSURE, REFUSED))
        shown = len(left) + len(others) + 2 * len(unsure)   # 不確定的多一行原文
        meanings = Counter((row.text, row.quote) for row in unsure)
        dates = sum(1 for _when in itertools.groupby(left, key=lambda row: row.when))           # 每個日期多一行小標題
        area, sheet = None, tk.Frame(page, background=theme.SURFACE)
        long = shown > self.SHOWN or shown + dates + 2 * len(old) > self.SHOWN + 3
        if long or finer is not None:                       # 選細一點會往下長，小螢幕要能捲
            area = ScrollArea(page, int(3.3 * self.NAME))
            sheet = tk.Frame(area.body, background=theme.SURFACE)
        (area or sheet).pack(fill="both", expand=True)
        if area is not None:
            sheet.pack(fill="both", expand=True)
        made: dict[int, ttk.Checkbutton] = {}
        self._gave_way: list[int] = []                      # 自動取消的原有診斷；格子空出來就勾回去

        def tick(parent: tk.Misc, row: Option, line: int) -> ttk.Checkbutton:
            n = rows.index(row)
            check = ttk.Checkbutton(parent, variable=self._ticks[n], command=lambda: self._tick(n), takefocus=True)
            check.grid(row=line, column=0, sticky="nw", pady=px(3))
            made[n] = check
            return check

        def heading(parent: tk.Misc, text: str, line: int) -> None:
            label(parent, text, 13, theme.MUTED, bold=True).grid(row=line, column=0, columnspan=5, sticky="w", pady=(px(10) if line else px(2), px(2)))
            tk.Frame(parent, height=1, background=theme.LINE).grid(row=line + 1, column=0, columnspan=5, sticky="ew", pady=(0, px(3)))

        def pick_list(parent: tk.Misc, some: Sequence[Option]) -> None:
            """一行一個：病歷寫的字、病名（英文在上、中文在下）、代碼。不同問題之間空一點。"""
            line, before = 0, None
            for row, after in zip(some, [*some[1:], None], strict=True):
                if before is None or before.when != row.when:
                    heading(parent, OTHERS if row.group == OTHERS else row.when or "病歷裡的診斷", line)
                    line += 2
                elif before.group != row.group:
                    tk.Frame(parent, height=px(9), background=theme.SURFACE).grid(row=line, column=0)
                    line += 1
                check = tick(parent, row, line)
                again = before is not None and row.quote and (row.text, row.quote) == (before.text, before.quote)       # 同一個縮寫的另一種意思
                said, named = label(parent, "" if again else row.text, 14, bold=True, wrap=self.TEXT), self._name(parent, row.code, row.name, self.NAME)
                code = label(parent, row.code, 13, theme.MUTED)
                named.pressed(lambda _e, check=check: check.invoke())                       # type: ignore[misc]
                for at, word in enumerate((said, named, code), 1):
                    word.grid(row=line, column=at, sticky="nw", pady=px(3), padx=(px(2) if at == 1 else px(12), 0))
                    word.bind("<Button-1>", lambda _e, check=check: check.invoke())
                self._can_be_finer(parent, rows.index(row), named, code, (line, 4), (line + 2, 1, 4), self.TEXT + self.NAME + 170)
                if row.quote and (after is None or (row.text, row.quote) != (after.text, after.quote)):
                    line += 1
                    many = meanings[row.text, row.quote]
                    label(parent, f"病歷：{row.quote}" + (f"　　有 {many} 種意思，請選對的" if many > 1 else ""), 12, theme.MUTED, wrap=self.TEXT + self.NAME + 60).grid(
                        row=line, column=1, columnspan=3, sticky="w", padx=(px(2), 0), pady=(0, px(5)))
                line, before = line + (4 if row.quote else 5), row
            for at, wide in ((1, self.TEXT), (2, self.NAME + 12), (3, 74), *(((4, 84),) if finer else ())):
                parent.columnconfigure(at, minsize=px(wide))

        def folded(parent: tk.Misc, some: Sequence[Option], title: str) -> None:
            """先收成一顆按鈕，點了才列出來。"""
            holder = tk.Frame(parent, background=theme.SURFACE)
            holder.pack(fill="x")
            inside = tk.Frame(holder, background=theme.SURFACE)
            pick_list(inside, some)

            def unfold() -> None:
                button.pack_forget()
                inside.pack(fill="x", pady=(px(6), 0))
                self._number([rows.index(row) for row in some])
                fit()

            button = theme.button(holder, title, unfold)
            button.pack(anchor="w", pady=(px(10), px(2)))

        if not (left or unsure or old or others):
            label(sheet, "沒有新的診斷可以勾。要加別的，直接打字。" if search else "沒有新的診斷可以勾。", 14, theme.MUTED, wrap=560).grid(row=1, column=0, sticky="nw", pady=px(6))
            tk.Frame(sheet, width=px(self.TEXT + self.NAME + 122), height=1, background=theme.SURFACE).grid(row=2, column=0)
        else:
            main = tk.Frame(sheet, background=theme.SURFACE)
            main.grid(row=1, column=0, sticky="new", padx=(0, px(6)))
            if not (left or unsure or others):                                    # 只有收起來的：先留好寬度，點開時右邊才不會跳
                tk.Frame(main, width=px(self.TEXT + self.NAME + 122), height=1, background=theme.SURFACE).pack()
            open_groups = {row.group for row in left if row.ticked or row.when.startswith(LATEST)} or {row.group for row in left[:1]}
            early = [row for row in left if row.group not in open_groups] if len(left) > self.FOLD else []
            for some, title in (([row for row in left if row not in early], ""), (early, f"顯示較早的 {len(early)} 個"),
                                (unsure, ""), (others, ""), (old, "" if open_old else f"{OLD}的診斷（{len(old)}）")):
                if some and title:
                    folded(main, some, title)
                elif some:
                    part = tk.Frame(main, background=theme.SURFACE)
                    part.pack(fill="x", pady=(px(8) if some is unsure and left or some is others and (left or unsure) else 0, 0))
                    pick_list(part, some)
        self._aside = tk.Frame(sheet, background=theme.SURFACE)                     # 原有診斷「再選細一點」在左邊展開
        self._at: list[int | None] = [None] * MOST                                  # 每一格原有的診斷是第幾列
        self._six = result
        for n, row in enumerate(rows):
            if row.place is not None:                       # 原有診斷沒有自己的一列，按格子就是勾它；規則仍用這顆看不見的勾
                self._at[row.place] = n
                made[n] = ttk.Checkbutton(sheet, variable=self._ticks[n], command=lambda n=n: self._tick(n))        # type: ignore[misc]
                cell, top = result.cells[row.place], result.top(row.place)
                self._can_be_finer(result.body, n, cell.name, cell.code, (top + 1, 3), (top + 2, 1, 4), 600)
        if refused:
            self._refused(box, refused, fonts, tick, label)
        self._boxes = [made[n] for n in range(len(rows))]
        self._keys: list[ttk.Checkbutton] = []
        order = [*left, *unsure, *old, *others]
        self._number([n for n in map(rows.index, order) if made[n].master.winfo_manager()])

        def fit() -> None:
            if area is not None:
                window.update_idletasks()
                screen, tall = window.winfo_screenheight() - px(90), sheet.winfo_reqheight()                    # 扣掉標題列和工作列
                rest = window.winfo_reqheight() - area.winfo_reqheight()
                area.ask_for(sheet.winfo_reqwidth(), max(px(120), min(tall, px(34) * self.SHOWN if long else tall, screen - rest)), theme.SURFACE)
                if self._panel:
                    window.update_idletasks()
                    area.reveal(self._panel[1], self._panel[1])
                if window.winfo_viewable() and (low := window.winfo_y() + window.winfo_reqheight() - screen) > 0:
                    window.geometry(f"+{window.winfo_x()}+{max(0, window.winfo_y() - low)}")                    # 「帶入」不可以跑到畫面外

        self._fit = fit
        fit()
        if area is not None:
            area.follow_wheel()
        foot = tk.Frame(box, background=theme.SURFACE)
        foot.pack(fill="x", pady=(px(12), 0))
        self._total = label(foot, "", 13, theme.MUTED)
        self._total.pack(side="left")                       # 有話要說才有字；後面空一格
        self._enter = theme.button(foot, "帶入", self._accept, main=True)
        no = theme.button(foot, "取消", self.close)
        no.pack(side="right")
        self._enter.pack(side="right", padx=(0, px(8)))
        self._help = label(foot, "", 13, theme.MUTED)
        self._help.pack(side="left")
        self._searching(False)
        window.bind("<Return>", lambda _e: self._entered(no))
        window.bind("<Escape>", lambda _e: self._search.clear() if self._search and self._search.busy else self._close_panel() if self._panel else self.close())
        window.bind("<Key>", self._typed)
        window.bind("<Control-Key>", self._cell_key)
        window.protocol("WM_DELETE_WINDOW", self.close)
        self._count()

    def _english(self, code: str) -> str:
        return self._finer.english(code) if self._finer is not None else ""

    def _name(self, parent: tk.Misc, code: str, name: str, wrap: int, bold: bool = False) -> Name:
        """清單裡的病名：英文在上，中文在下。"""
        one = Name(parent, self._fonts, wrap)
        one.show(self._english(code), name or NAMELESS, bold=bold)
        return one

    def _refused(self, box: tk.Frame, some: Sequence[Option], fonts: theme.Fonts, tick: Callable[..., ttk.Checkbutton], label: Callable[..., tk.Label]) -> None:
        """最下面固定一行「病歷寫沒有（n）」，點了才列出來；一行一個，先寫病歷原文。"""
        px = fonts.px
        holder = tk.Frame(box, background=theme.SURFACE)
        holder.pack(fill="x", pady=(px(10), 0))
        area = ScrollArea(holder, 4 * self.NAME)
        table = tk.Frame(area.body, background=theme.SURFACE)
        table.pack(fill="both", expand=True)
        table.columnconfigure(2, weight=1)
        for line, row in enumerate(some):
            check = tick(table, row, line)
            who = "家人　" if row.text.startswith("家人") else ""
            named = self._name(table, row.code, row.name, 300)
            named.pressed(lambda _e, check=check: check.invoke())                           # type: ignore[misc]
            for at, word in enumerate((label(table, who + (row.quote or row.text), 13, theme.MUTED, wrap=300), named, label(table, row.code, 13, theme.MUTED)), 1):
                word.grid(row=line, column=at, sticky="nw", pady=px(3), padx=(px(2) if at == 1 else px(16), 0))
                word.bind("<Button-1>", lambda _e, check=check: check.invoke())
        area.follow_wheel()

        def turn() -> None:
            if area.winfo_manager():
                area.pack_forget()
            else:
                area.pack(fill="x", pady=(px(6), 0))
                self.window.update_idletasks()
                area.ask_for(table.winfo_reqwidth(), min(table.winfo_reqheight(), px(150)), theme.SURFACE)

        theme.button(holder, f"{REFUSED}（{len(some)}）", turn).pack(anchor="w")

    # ── 再選細一點 ──────────────────────────────────────────────────
    def _can_be_finer(self, parent: tk.Misc, n: int, name: Name, code: tk.Label, at: tuple[int, int],
                      under: tuple[int, int, int], wide: int) -> None:
        """第 n 列後面放「再選細一點」，按了在下面展開；下面還有「建議改成…」和「病歷寫了…」。

        `at`：放在第幾列第幾欄。`under`：下面的放第幾列起、從哪一欄、跨幾欄。"""
        px, before = self._px, self._rows[n]
        if before.plain is not None:                                # 一開始就是「已經改好」的樣子
            before = before._replace(code=before.plain[0], name=before.plain[1], better=before.plain[2], plain=None)
        advice = before.better
        fine = self._finer is not None and bool(self._finer.start(before.code))
        below = {"column": under[1], "columnspan": under[2], "sticky": "w", "padx": (px(2), 0), "pady": (0, px(4))}
        if before.against:
            said = before.against if before.against == NOT_SURE else f"病歷寫了「{before.against}」，和這個代碼不合"
            self._label(parent, said, 12, theme.NEAR.ink, wrap=wide).grid(row=under[0], **below)
        if not fine and advice is None:
            return
        dropped: list[int] = []                                     # 改了以後不必再勾的那幾列；改回來時勾回去

        def put(one: Option) -> None:
            self._rows[n] = one
            name.show(self._english(one.code), one.name or NAMELESS)
            code.configure(text=one.code)
            word.configure(text="再選細一點" if one is before else f"改回 {before.code}")
            if one is not before or fine:
                word.grid()
            else:
                word.grid_remove()
            if hint is not None and advice is not None and advice.code != before.code:
                if one is before:
                    hint.grid()
                else:
                    hint.grid_remove()
            self._count()
            self._fit()

        def picked(new: str, what: str) -> None:
            self._close_panel()
            self.window.focus_set()                                 # 不停在這一段字上：它現在是「改回」，再按 Enter 就白選了
            self._just_chosen = time.monotonic()
            same = next((m for m, row in enumerate(self._rows) if row.code == new and m != n), None)
            if same is not None:                                    # 清單裡已經有那個代碼：勾那一列，不要重複
                stays = self._stays(n)
                if self._ticks[n].get() and not stays:
                    self._ticks[n].set(False)
                    if self._ticks[same].get():
                        self._tick(n)                               # 空出一個位置
                self._add(new, what)
                if stays:
                    self._say(f"清單裡已經有 {new}，原有的 {self._rows[n].code} 會留著")
                return
            put(before._replace(code=new, name=what, was=before.code, was_name=before.name))
            if not self._ticks[n].get():
                self._ticks[n].set(True)
                self._tick(n)

        def advised() -> None:
            """「建議改成…」「建議加上…」：按了才換。"""
            assert advice is not None and hint is not None
            for m, row in enumerate(self._rows):
                if row.code in advice.drops and row.place is None and m != n and self._ticks[m].get():
                    dropped.append(m)
                    self._ticks[m].set(False)
                    self._tick(m)
            if advice.code != before.code:
                picked(advice.code, advice.name)
            for code, what in advice.also:
                self._add(code, what)
            if {code for code, _what in advice.also} <= {row.code for row, tick in zip(self._rows, self._ticks, strict=True) if tick.get()}:
                hint.grid_remove()
            self._fit()
            self.window.focus_set()

        def pressed() -> None:
            opened = self._panel is not None and self._panel[0] == n
            self._close_panel()
            if self._rows[n] is not before:
                put(before)
                while dropped:
                    if not self._ticks[back := dropped.pop()].get() and sum(tick.get() for tick in self._ticks) < MOST:
                        self._ticks[back].set(True)
                        self._tick(back)
                twin = next((m for m, row in enumerate(self._rows) if row.code == before.code and m != n and self._ticks[m].get()), None)
                if twin is not None and self._ticks[n].get():              # 改回以前又用搜尋加了同一個：只留一個
                    drop = twin if self._rows[twin].place is None else n
                    self._ticks[drop].set(False)
                    self._tick(drop)
            elif not opened and self._finer is not None:
                inside: Any = parent if before.place is None else self._aside
                panel = FinerPanel(inside, self._fonts, self._finer, before.code, wide, picked, self._close_panel, self._fit)
                if before.place is None:
                    panel.grid(row=under[0] + 2, column=under[1], columnspan=under[2], sticky="ew", pady=(px(2), px(8)))
                else:
                    self._label(inside, f"第 {before.place + 1} 格　{self._english(before.code) or before.name}", 14, bold=True, wrap=wide).pack(
                        anchor="w", pady=(0, px(3)))
                    panel.pack(fill="x", pady=(0, px(12)))
                    inside.grid(row=0, column=0, sticky="ew", padx=(0, px(6)))
                self._panel = (n, panel)
                self._searching(False)
                self._fit()

        def both(new: str, what: str) -> str:
            return "　".join(filter(None, (new, self._english(new), what)))

        word = Link(parent, self._fonts, "再選細一點", pressed)
        if before.place is None:
            word.grid(row=at[0], column=at[1], sticky="ne", padx=(px(10), 0), pady=(px(3), 0))
        else:                                                       # 在格子裡：和「取代…」同一個位置，兩個不會同時出現
            word.grid(row=at[0], column=at[1], sticky="nw")
            self._cell_words[before.place] = word
        if not fine:
            word.grid_remove()
        hint: Link | None = None
        if advice is not None:
            text = f"建議改成 {both(advice.code, advice.name)}" if advice.code != before.code else "建議加上 " + "、".join(both(*one) for one in advice.also)
            hint = Link(parent, self._fonts, text, advised)
            hint.configure(wraplength=px(wide), justify="left", anchor="w")
            hint.grid(row=under[0] + 1, **below)
        if self._rows[n].plain is not None:
            word.configure(text=f"改回 {before.code}")
            word.grid()
            if hint is not None:
                hint.grid_remove()

    def _close_panel(self) -> None:
        if self._panel is not None:
            self._panel[1].destroy()
            self._panel = None
            for left in self._aside.winfo_children():
                left.destroy()
            self._aside.grid_forget()
            self._searching(False)
            self._fit()

    # ── 鍵盤與搜尋 ───────────────────────────────────────────────────
    def _number(self, some: Sequence[int]) -> None:
        """前九個標上數字，按那個數字就勾。展開較早的診斷時接著編，原來的號碼不變。"""
        for n in some:
            if len(self._keys) < 9:
                self._keys.append(self._boxes[n])
                self._boxes[n].configure(text=str(len(self._keys)))

    def _entered(self, no: ttk.Button) -> None:
        """Enter：停在「取消」或一段可以按的字上，就是按它；其他時候是帶入。"""
        at = self.window.focus_get()
        if at is no:
            no.invoke()
        elif isinstance(at, Link):
            at.invoke()
        elif self._search and self._search.busy:
            self._search.take()
        elif self._panel:
            self._say("還沒選是哪一種。按數字選，或按 Esc 收起。")
        elif time.monotonic() - self._appeared >= self.SETTLE:
            self._accept()

    def _typed(self, event: tk.Event) -> None:
        """游標不在搜尋欄時：數字是勾選，其他的字接著打進搜尋欄。"""
        letter = event.char
        if self._search and event.widget is self._search.entry or not letter.isprintable() or not letter.strip() or int(event.state) & 0x20004:
            return                                                  # 0x20004：按著 Ctrl 或 Alt
        now = time.monotonic()
        digits, before = self._run if now - self._run_at < self.PAUSE else ("", self._state())
        self._run, self._run_at = (digits + letter if letter in "0123456789" else "", before), now
        if letter == "." and len(digits) > 1 and self._search and not self._panel:      # 「692.9」是 ICD-9，不是在勾第 6、9、2 項
            self._restore(before)
            self._search.begin(digits + letter)
        elif letter.isdecimal():
            if self._panel and letter.isascii():
                self._panel[1].choose(int(letter))
            elif time.monotonic() - self._just_chosen < self.PAUSE:
                self._just_chosen = time.monotonic()                # 選到底後多按的數字，不是要勾左邊的第幾項
            elif letter.isascii() and 0 < int(letter) <= len(self._keys):
                self._keys[int(letter) - 1].invoke()
        elif self._search:
            self._search.begin(letter)

    def _state(self) -> tuple[list[bool], list[int]]:
        return [tick.get() for tick in self._ticks], list(self._gave_way)

    def _restore(self, state: tuple[list[bool], list[int]]) -> None:
        for tick, was in zip(self._ticks, state[0], strict=False):
            tick.set(was)
        self._gave_way = list(state[1])
        self._count()

    def _searching(self, on: bool) -> None:
        if on or self._panel:
            words = "↑↓ 選擇　Enter 加入　Esc 回清單" if on else "數字鍵 選哪一種　Esc 收起"
        else:
            words = ("數字鍵 勾選　" if self._keys else "") + ("Ctrl+數字 換第幾格　" if self._movable() else "")
            words += "Enter 帶入　Esc 關閉" if self._any_new() else ("直接打字 找其他診斷　" if self._search else "") + "Esc 關閉"
        self._help.configure(text=words)

    def _add(self, code: str, name: str) -> None:
        """加上搜尋到的診斷並勾好；清單裡已經有的就勾那一列。"""
        at = next((n for n, row in enumerate(self._rows) if row.code == code), None)
        if at is not None and self._ticks[at].get():
            self._say(f"{code} 已經勾了")
        elif sum(tick.get() for tick in self._ticks) >= MOST and self._gives_way() is None:
            self._say(f"已經勾 {MOST} 個。先取消一個，再加 {code}。")
        elif at is not None:
            self._ticks[at].set(True)
            self._tick(at)
        else:
            line, px = len(self._extra.winfo_children()), self._px
            self._rows.append(Option(code, name, "", None, True, ADDED))
            self._ticks.append(tk.BooleanVar(self.window, True))
            new = len(self._rows) - 1
            check = ttk.Checkbutton(self._extra, variable=self._ticks[-1], command=lambda: self._tick(new))
            check.grid(row=line, column=0, sticky="nw", pady=px(3))
            self._boxes.append(check)
            named, word = self._name(self._extra, code, name, 420, bold=True), self._label(self._extra, f"{code}　自己加的", 13, theme.MUTED)
            named.pressed(lambda _e: check.invoke())
            word.bind("<Button-1>", lambda _e: check.invoke())
            named.grid(row=line, column=1, sticky="nw", pady=px(3), padx=(px(2), 0))
            word.grid(row=line, column=2, sticky="nw", pady=px(3), padx=(px(12), 0))
            self._tick(new)

    def _say(self, text: str, ink: str = theme.NEAR.ink) -> None:
        self._total.configure(text=text and text + "　", foreground=ink)

    def show(self) -> None:
        window = self.window
        window.update_idletasks()
        wide, tall = window.winfo_reqwidth(), window.winfo_reqheight()
        window.geometry(f"+{max(0, (window.winfo_screenwidth() - wide) // 2)}+{max(0, (window.winfo_screenheight() - tall) // 3)}")
        window.deiconify()
        self._appeared = time.monotonic()
        window.lift()
        window.focus_force()
        if ctypes.windll.user32.GetForegroundWindow() != int(window.wm_frame(), 16):               # 按 F6 時醫院系統在前面，Windows 不一定讓我們拿到鍵盤
            bring_window_front(int(window.wm_frame(), 16))
            window.focus_force()
        if self._search:
            typing_method(window, False)

    def _gives_way(self, but: int = -1) -> int | None:
        """滿了的時候讓位給新診斷的：勾著的原有診斷裡最後面的那一個。第一個通常是主診斷，最後才輪到。"""
        return max((n for n, row in enumerate(self._rows) if row.place is not None and n != but and self._ticks[n].get()), default=None)

    def _tick(self, n: int) -> None:
        """第 n 列剛剛勾了或取消。超過 6 個就讓一個原有診斷讓位；空出來了就勾回去。"""
        if n in self._gave_way:
            self._gave_way.remove(n)
        total = sum(tick.get() for tick in self._ticks)
        if total > MOST:
            other = self._gives_way(but=n)
            if other is None:
                self._ticks[n].set(False)
            else:
                self._ticks[other].set(False)
                self._gave_way.append(other)
        elif self._gave_way and total < MOST and not self._ticks[n].get():
            self._ticks[self._gave_way.pop()].set(True)
        self._count()

    # ── 右邊的六格 ───────────────────────────────────────────────────
    def _after(self) -> dict[int, tuple[str, str]]:
        """按「帶入」的話，哪一格會打什麼（代碼、名稱）；用的就是真正輸入時的 `plan`。"""
        rows = [row._replace(ticked=tick.get()) for row, tick in zip(self._rows, self._ticks, strict=True)]
        names = {row.code: row.name for row in rows}
        return {at: (code, names[code]) for at, code in plan([("", "") if n is None else (self._rows[n].code, "") for n in self._at], rows)}

    def _movable(self) -> bool:
        """有原有診斷正要讓位：可以改成換別的一格。"""
        return len(self._rows) > MOST and any(row.place is not None and not tick.get() for row, tick in zip(self._rows, self._ticks, strict=True))

    def _swap(self, k: int) -> None:
        """第 k 格原有的診斷：換掉，或留住它（改由別格讓位）。和勾選、取消那一列完全一樣。"""
        n = self._at[k]
        if n is not None and self._boxes[n].instate(["!disabled"]):
            self._boxes[n].invoke()
            self.window.focus_set()                         # 不停在那一段字上，接著按 Enter 是帶入

    def _cell_key(self, event: tk.Event) -> None:
        if not (self._search and self._search.busy) and not self._panel and event.keysym in tuple("123456"):
            self._swap(int(event.keysym) - 1)

    def _draw_cells(self, now: dict[int, tuple[str, str]]) -> None:
        looks, movable = [], self._movable()
        for k, n in enumerate(self._at):
            one = look(None if n is None else self._rows[n], n is not None and self._ticks[n].get(), now.get(k), movable)
            looks.append(one)
            if (word := self._cell_words.get(k)) is not None:       # 「再選細一點」：這一格要換掉時不必選
                if one.change:
                    word.grid_remove()
                else:
                    word.grid()
        self._six.fill(looks, [n is not None for n in self._at], self._english)

    def _stays(self, n: int) -> bool:
        """第 n 列是原有診斷，而且全部放得下：一定保留，不能取消。"""
        return self._rows[n].place is not None and len(self._rows) <= MOST

    def _count(self) -> None:
        full = sum(tick.get() for tick in self._ticks) >= MOST and self._gives_way() is None
        for n, (tick, check) in enumerate(zip(self._ticks, self._boxes, strict=True)):
            check.state(["disabled" if self._stays(n) or full and not tick.get() else "!disabled"])
        now = self._after()
        self._draw_cells(now)
        out = sum(n is not None and k in now and not self._ticks[n].get() for k, n in enumerate(self._at))
        self._enter.configure(text=(f"帶入 {len(now)} 個" if now else "帶入") + (f"，換掉 {out} 個" if out else ""))
        waiting = not now and None not in self._at and len(self._rows) > MOST
        self._say("診斷欄滿了，勾新的會從第 6 格換起。" if waiting else f"已經勾滿 {MOST} 個" if full else "", theme.MUTED)
        if not (self._search and self._search.busy):
            self._searching(False)
        self._enter.state(["!disabled" if self._any_new() else "disabled"])

    def _any_new(self) -> bool:
        return any(tick.get() for row, tick in zip(self._rows, self._ticks, strict=True) if row.place is None or row.was)

    def _accept(self) -> None:
        if not self._any_new():
            return
        self.answer = [row._replace(ticked=tick.get()) for row, tick in zip(self._rows, self._ticks, strict=True)]
        self.close()

    def close(self) -> None:
        if not self.closed.is_set():
            try:
                self.window.destroy()           # 先消失再通知：接下來會檢查診斷欄有沒有被蓋住
            finally:
                self.closed.set()


class DiagnosisFillMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        root: tk.Tk
        _shell_fonts: theme.Fonts
        threshold_settings: dict

        def run_subsystem_in_thread(self, func: Callable[[], Any], hotkey_name: str) -> None: ...
        def _run_on_ui_thread(self, callback: Callable[[], Any]) -> bool: ...
        def _show_notice(self, title: str, message: str = "", level: str = "info", auto_close_ms: int | None = 4000) -> None: ...

    _note_reader: Reader | None = None
    _asked = False                              # 按過帶入診斷碼了
    _code_book: Book | None = None
    _reader_lock = threading.Lock()
    _book_lock = threading.Lock()
    _book_used = 0.0
    _offered: Sequence[Option] = ()             # 視窗剛打開時的列：帶入後和最後的比，記醫師留下幾個
    KEPT_FILE = "diagnosis_kept.json"
    _engine: Search | None = None               # 視窗裡的搜尋，和整本代碼一起放掉
    KEEP_BOOK = 600                             # 整本代碼幾秒沒用就放掉；再讀回來約 0.1 秒

    def _prepare_diagnoses(self) -> None:
        """開程式一陣子之後，或打開 F7 視窗後，先在背景把判讀病歷的字典準備好，第一次按就不必等。平常多占約 50 MB（使用者 2026-12-28）。

        這台電腦還沒有人按過 F6：只把檔案準備好，不讀進來；第一次按的那一次多等一下（使用者 2026-12-31）。"""
        def work() -> None:
            if self._used_here():
                self._reader().warm_up(lambda: self._asked)
            else:
                from dxcodes import saved
                saved.make_ready(get_settings_dir())

        if self._note_reader is None:
            threading.Thread(target=work, name="diagnosis-reader", daemon=True).start()

    def _used_here(self) -> bool:
        return os.path.exists(get_conf_path(self.KEPT_FILE))

    def _reader(self) -> Reader:
        with self._reader_lock:                 # 還在準備時就按了按鈕：等它好，不要做兩次
            if self._note_reader is None:
                from dxcodes import saved
                self._note_reader = saved.reader(get_settings_dir())
            return self._note_reader

    def _whole_book(self) -> Book:
        """整本代碼：選擇視窗要用。用完一陣子就放掉。"""
        with self._book_lock:
            self._book_used = time.monotonic()
            if self._code_book is None:
                from dxcodes import saved
                self._code_book = saved.book(get_settings_dir())
                threading.Thread(target=self._put_book_away, name="diagnosis-book", daemon=True).start()
            return self._code_book

    def _put_book_away(self) -> None:
        while (left := self._book_used + self.KEEP_BOOK - time.monotonic()) > 0:
            time.sleep(left)
        with self._book_lock:
            self._code_book = self._engine = None
        from dxcodes import words
        words.root.cache_clear()                # 搜尋時記住的字散在各處，不一起丟的話整塊記憶體還不回去

    def _fill_diagnoses(self) -> None:
        """按下按鈕。和熱鍵共用同一條流程：一次只跑一個，F12 可以中止。"""
        if hotkey_modules.pyautogui is None:
            self._show_notice("還不能帶入診斷碼", "程式還在準備，請過幾秒再按一次。", "warn")
            return
        self.run_subsystem_in_thread(self._fill_diagnoses_now, NAME)

    def _fill_diagnoses_now(self) -> bool:
        done: list[str] = []
        self._asked = True
        try:
            from dxcodes import saved
            saved.hurry()
            diagnosis_kept.begin(get_conf_path(self.KEPT_FILE))
            threading.Thread(target=self._whole_book, name="diagnosis-book-read", daemon=True).start()          # 讀病歷的同時先準備
            chart = his_diagnosis.read_chart()
            if self._note_reader is None:
                self._show_notice("正在準備診斷碼", "開主程式後第一次要等一下。", auto_close_ms=1500)
            reader = self._reader()
            check_stop()
            ticked = self._specialties()
            reading = reader.sort_out(*chart.texts, have=[ten for ten, _nine in chart.codes if ten], ticked=ticked)
            from dxcodes import department
            if not (trusted := department.may_tick(ticked)):       # 還沒通過考題的科別：全部列出，醫師自己勾
                reading = reading._replace(found=[one._replace(spare=True) for one in reading.found])
            logging.info("[診斷碼] 原有 %d 個，病歷找到 %d 個，不確定 %d 個，寫沒有 %d 個",
                         sum(any(pair) for pair in chart.codes), len(reading.found), len(reading.doubtful), len(reading.denied))
            older = [one for one in reading.found if one.when.endswith(OLD)]
            open_old = bool(older) and not reading.doubtful and not self._recent(reader.sort_out(*chart.texts, have=(), ticked=ticked))
            note = ("", "") if len(reading.found) > len(older) or reading.doubtful else self._nothing_new(chart, reader, bool(older), open_old, ticked)
            if not trusted and not any(note):
                note = ("勾選要帶入的診斷", "這一科的判讀還在試用，找到的都列在下面，沒有先勾。")
            rows = self._decide(chart, reading, note, open_old)
            steps = plan(chart.codes, rows)
            offered, self._offered = self._offered, ()
            if steps:
                his_diagnosis.write_codes(chart, steps, done)
                if missing := his_diagnosis.not_shown(chart, [row.code for row in rows if row.ticked]):
                    raise Stopped(f"診斷欄裡沒有看到您勾的 {'、'.join(missing)}，請看一下。")
                diagnosis_kept.record(get_conf_path(self.KEPT_FILE), offered, rows)
                logging.info("[診斷碼] 已帶入 %d 個", len(done))      # 全部打成就不跳提示：醫師剛剛才自己勾的（使用者 2026-12-24）
            return True
        except Stopped as reason:
            title = "診斷碼沒有全部帶入" if done else "沒有帶入診斷碼"
            self._show_notice(title, (f"已輸入：{'、'.join(done)}\n" if done else "") + str(reason), "warn", None)
            return False
        except SubsystemInterrupted:
            self._show_notice("已中止帶入診斷碼", f"已輸入：{'、'.join(done) or '沒有'}。請看一下診斷欄有沒有打到一半的內容。", "warn", None)
            raise
        except Exception as wrong:              # 沒料到的錯：人在醫院系統裡，不說的話會以為沒按到。錯誤訊息可能有病歷的字，只記種類和在哪一行
            logging.error("[診斷碼] 沒料到的錯誤 %s：%s", type(wrong).__name__, " < ".join(f"{os.path.basename(at.filename)}:{at.lineno}" for at in reversed(traceback.extract_tb(wrong.__traceback__)[-6:])))
            self._show_notice("帶入診斷碼出了問題", (f"已輸入：{'、'.join(done)}。\n" if done else "沒有輸入任何診斷碼。\n") + "請看一下診斷欄，再按一次；一直這樣的話，請先自己輸入並告訴開發者。", "warn", None)
            return False

    def _specialties(self) -> tuple[str, ...]:
        """診斷碼快查左下角勾了哪幾科的縮寫，沒選過就跟著主程式的科別；每次按都重讀，剛改的馬上算數。"""
        from dxcodes import department
        saved = safe_load_json(get_conf_path("diagnosis_codes.json"), {}, backup_on_corrupt=False)
        older = self.threshold_settings.get("diagnosis_specialties")            # 以前存在主程式的設定檔
        return department.chosen(saved, older, doctor_lists.load().department)

    @staticmethod
    def _recent(everything: Reading) -> bool:
        """近三個月（或沒寫日期）有沒有診斷，已經輸入的也算。高血壓這類其他病史每次都有，不算。"""
        return bool(everything.doubtful) or any(one.problem and not one.when.endswith(OLD) for one in everything.found)

    @staticmethod
    def _nothing_new(chart: Chart, reader: Reader, older: bool = False, open_old: bool = False, ticked: tuple[str, ...] = ("通用", "皮膚科")) -> tuple[str, str]:
        """病歷裡的診斷都輸入過了，和病歷裡沒有診斷，是兩回事。`older`：下面還有超過三個月的，收著或（`open_old`）已經列出來。"""
        history, signs, plan = chart.texts
        found = [one for one in reader.sort_out(history, signs, plan, ticked=ticked).found if not one.when.endswith(OLD)]
        skin = "皮膚科" if "皮膚科" in ticked else ""
        below = "" if not older else "下面是較早的診斷，需要的再勾。" if open_old else "較早的收在下面，點開可以選。"
        if not found:
            return "近三個月的病歷裡沒有找到診斷" if older else "病歷裡沒有找到診斷", below or f"{skin}診斷只看三個月內和沒寫日期的。"
        if open_old:
            return f"近三個月沒有找到{skin}診斷", below
        return ("近三個月的" if older else "病歷裡的") + "診斷都已經輸入了", below          # 輸入了哪幾個，右邊的六格就看得到

    def _decide(self, chart: Chart, reading: Reading, note: tuple[str, str], open_old: bool) -> list[Option]:
        """讓醫師勾選。取消時回空的。"""
        assert self._note_reader is not None
        names = self._note_reader.names([his_diagnosis.dotted(ten) for ten, _nine in chart.codes if ten], self._whole_book())
        self._offered = rows = [*options(chart.codes, reading.found, names.__getitem__), *aside(reading)]
        return self._ask_which(rows, note, open_old) or []

    def _show_kept_diagnoses(self) -> None:
        """設定頁的按鈕。"""
        def names(codes: Sequence[str]) -> Sequence[str]:
            if not codes:
                return []
            book = self._whole_book()
            return [book.chinese[book.row[code]] if code in book.row else "" for code in codes]
        diagnosis_kept.KeptDialog(self.root, self._shell_fonts, get_conf_path(self.KEPT_FILE), names)

    def _code_search(self) -> Search:
        """視窗裡的搜尋：和快查用同一本、同一套排序。"""
        from dxcodes.search import Search
        from dxcodes.usage import Usage
        usage = Usage(get_conf_path("diagnosis_codes.json"), older=self.threshold_settings.get("diagnosis_specialties"), place=doctor_lists.load().department)
        book = self._whole_book()
        if self._engine is None or self._engine._book is not book:
            self._engine = Search(book)
        return self._engine.follow(usage.score, lambda: usage.specialties, lambda: self._note_reader)

    def _ask_which(self, rows: Sequence[Option], note: tuple[str, str], open_old: bool = False) -> list[Option] | None:
        """在主執行緒開視窗，這條執行緒等醫師回答；按 F12 會關掉視窗並中止。"""
        from dxcodes.finer import Finer
        search, finer = self._code_search(), Finer(self._whole_book())
        window = ask(self._run_on_ui_thread, lambda: Chooser(self.root, self._shell_fonts, rows, search, note, open_old, finer))
        return window.answer if window else None
