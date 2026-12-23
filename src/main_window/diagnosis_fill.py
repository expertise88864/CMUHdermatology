"""F7 門診動態上的「帶入診斷碼」：讀病歷 → 找診斷 → 醫師勾選 → 打進 HIS 的診斷欄。

使用者定案（2026-12-23）：
  * 一律先開視窗列出找到的診斷，醫師勾選並按「帶入」之後才輸入；
  * 病歷裡的診斷全部列出（含每一個 r/o、三個月內較早日期的皮膚科診斷），先幫忙勾到合計 5 個，最多可以勾 6 個；
  * 病人原有的診斷留著；全部放不下 6 格時才可以取消勾選，而且空格不夠時才會被取代。

怎麼從病歷找診斷在 `dxcodes/notes.py`，怎麼讀寫 HIS 在 `cmuh_common/his_diagnosis.py`。
"""
from __future__ import annotations

import itertools
import logging
import threading
import time
import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import TYPE_CHECKING, Any, NamedTuple

from cmuh_common import his_diagnosis, ui_theme as theme
from cmuh_common.his_diagnosis import Chart, Stopped
from cmuh_common.ui_layout import ScrollArea
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.hotkey_state import SubsystemInterrupted, _hotkey_awaiting_user_scope, check_stop

if TYPE_CHECKING:
    from dxcodes.notes import Finding, Reader

SUGGESTED, MOST = 5, 6
EXISTING, OTHERS = "原有診斷", "其他病史"
LATEST, LASTING = "最近一次", "過去病史"
NAME = "帶入診斷碼"


class Option(NamedTuple):
    """勾選視窗裡的一列。`place`：原有診斷在第幾組；新找到的是 None。"""
    code: str
    name: str
    text: str               # 病歷裡寫的字；原有診斷是空的
    place: int | None
    ticked: bool
    group: str = ""         # 哪一個問題；同一組的列在一起
    when: str = ""


def options(codes: Sequence[tuple[str, str]], found: Sequence[Finding], name_of: Callable[[str], str]) -> list[Option]:
    """原有的全部先勾，再依序勾新的，合計勾到 5 個；r/o 只先勾最近日期的第一個。

    排列：原有診斷、每個問題一組（鑑別診斷和它同一組）、其他病史。輸入也照這個順序。
    """
    rows = [Option(ten or nine, name_of(ten), "", place, True, EXISTING) for place, (ten, nine) in enumerate(codes) if ten or nine]
    room = SUGGESTED - len(rows)
    groups: dict[int, list[Option]] = {}
    for one in found:
        text = ("r/o " if one.unsure else "") + one.text
        groups.setdefault(one.problem, []).append(Option(one.code, one.name, text, None, not one.spare and room > 0, OTHERS, one.when))
        room -= not one.spare
    others = groups.pop(0, [])
    for n, group in enumerate(sorted(groups.values(), key=lambda group: (not group[0].when.startswith(LATEST), group[0].when != LASTING)), 1):
        rows += [row._replace(group=f"問題 {n}") for row in group]
    return rows + others


def plan(codes: Sequence[tuple[str, str]], rows: Sequence[Option], ticked: Sequence[bool]) -> list[tuple[int, str]]:
    """勾選的結果換成「第幾組打什麼」。"""
    new = [row.code for row, on in zip(rows, ticked, strict=True) if on and row.place is None]
    drop = [row.place for row, on in zip(rows, ticked, strict=True) if not on and row.place is not None]
    return list(zip(his_diagnosis.targets(codes, drop), new, strict=False))


class Chooser:
    """勾選要帶入哪些診斷。`answer` 是每一列有沒有勾；取消或關掉是 None。"""

    TEXT, NAME, SIDE = 190, 200, 230        # 左邊的「病歷寫的字」「中文名稱」、右邊一欄各多寬
    SHOWN = 12                              # 左邊超過這麼多列就捲動
    FOLD = 6                                # 左邊超過這麼多列，就把較早的先收起來

    def __init__(self, root: tk.Misc, fonts: theme.Fonts, rows: Sequence[Option]) -> None:
        self.answer: list[bool] | None = None
        self.closed = threading.Event()
        px = fonts.px
        self.window = window = tk.Toplevel(root, background=theme.SURFACE)
        window.withdraw()
        window.title("選擇要帶入的診斷")
        window.resizable(False, False)
        window.attributes("-topmost", True)
        box = tk.Frame(window, background=theme.SURFACE)
        box.pack(fill="both", expand=True, padx=px(18), pady=px(14))

        def label(parent: tk.Misc, text: str, size: float, ink: str = theme.INK, bold: bool = False, wrap: int = 600) -> tk.Label:
            return tk.Label(parent, text=text, font=fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w",
                            justify="left", padx=0, pady=0, wraplength=px(wrap))

        self._rows, self._crowded = rows, len(rows) > MOST
        label(box, "勾選要帶入的診斷", 16, bold=True).pack(fill="x")
        label(box, f"最多 {MOST} 個。" + ("沒有勾的原有診斷，只有在格子不夠時才會被取代。" if self._crowded else "原有的診斷會保留。"),
              13, theme.MUTED).pack(fill="x", pady=(px(3), px(8)))
        self._ticks = [tk.BooleanVar(window, row.ticked) for row in rows]
        left = [row for row in rows if row.group not in (EXISTING, OTHERS)]
        area, sheet = None, tk.Frame(box, background=theme.SURFACE)
        if max(len(left), len(rows) - len(left)) > self.SHOWN:
            area = ScrollArea(box, 4 * self.NAME)
            sheet = tk.Frame(area.body, background=theme.SURFACE)
        (area or sheet).pack(fill="both", expand=True)
        if area is not None:
            sheet.pack(fill="both", expand=True)
        made: dict[int, ttk.Checkbutton] = {}

        def tick(parent: tk.Misc, row: Option, line: int) -> ttk.Checkbutton:
            check = ttk.Checkbutton(parent, variable=self._ticks[rows.index(row)], command=self._count, takefocus=True)
            check.grid(row=line, column=0, sticky="n", pady=px(3))
            made[rows.index(row)] = check
            return check

        def heading(parent: tk.Misc, text: str, line: int) -> None:
            label(parent, text, 13, theme.MUTED, bold=True).grid(row=line, column=0, columnspan=4, sticky="w", pady=(px(10) if line else px(2), px(2)))
            tk.Frame(parent, height=1, background=theme.LINE).grid(row=line + 1, column=0, columnspan=4, sticky="ew", pady=(0, px(3)))

        def pick_list(parent: tk.Misc, some: Sequence[Option]) -> None:
            """一行一個：病歷寫的字、中文名稱、代碼。不同問題之間空一點。"""
            line, before = 0, None
            for row in some:
                if before is None or before.when != row.when:
                    heading(parent, row.when or "病歷裡的診斷", line)
                    line += 2
                elif before.group != row.group:
                    tk.Frame(parent, height=px(9), background=theme.SURFACE).grid(row=line, column=0)
                    line += 1
                check = tick(parent, row, line)
                words = [label(parent, row.text, 14, bold=True, wrap=self.TEXT), label(parent, row.name or "（沒有中文名稱）", 14, wrap=self.NAME),
                         label(parent, row.code, 13, theme.MUTED)]
                for at, word in enumerate(words, 1):
                    word.grid(row=line, column=at, sticky="nw", pady=px(3), padx=(px(2) if at == 1 else px(12), 0))
                    word.bind("<Button-1>", lambda _e, check=check: check.invoke())
                line, before = line + 1, row
            for at, wide in ((1, self.TEXT), (2, self.NAME + 12), (3, 74)):
                parent.columnconfigure(at, minsize=px(wide))

        if left:
            main = tk.Frame(sheet, background=theme.SURFACE)
            main.grid(row=0, column=0, sticky="new", padx=(0, px(28)))
            open_groups = {row.group for row in left if row.ticked or row.when.startswith(LATEST)} or {left[0].group}
            early = [row for row in left if row.group not in open_groups] if len(left) > self.FOLD else []
            top, more = tk.Frame(main, background=theme.SURFACE), tk.Frame(main, background=theme.SURFACE)
            top.pack(fill="x")
            pick_list(top, [row for row in left if row not in early])
            if early:
                pick_list(more, early)

                def unfold() -> None:
                    fold.pack_forget()
                    more.pack(fill="x", pady=(px(6), 0))
                    fit()

                fold = theme.button(main, f"顯示較早的 {len(early)} 個", unfold)
                fold.pack(anchor="w", pady=(px(10), px(2)))
        if len(left) < len(rows):
            side = tk.Frame(sheet, background=theme.SURFACE)
            side.grid(row=0, column=1, sticky="new")
            side.columnconfigure(1, minsize=px(self.SIDE))
            line = 0
            for title, group in itertools.groupby((row for row in rows if row not in left), key=lambda row: row.group):
                heading(side, title, line)
                line += 2
                for row in group:
                    check = tick(side, row, line)
                    words = [label(side, row.name or "（沒有中文名稱）", 14, wrap=self.SIDE),
                             label(side, f"{row.code}　{row.text}".rstrip(), 12, theme.MUTED, wrap=self.SIDE)]
                    for at, word in enumerate(words):
                        word.grid(row=line + at, column=1, sticky="w", padx=(px(2), 0), pady=(0 if at else px(3), px(3) if at else 0))
                        word.bind("<Button-1>", lambda _e, check=check: check.invoke())
                    line += 2
        self._boxes = [made[n] for n in range(len(rows))]

        def fit() -> None:
            if area is not None:
                window.update_idletasks()
                area.ask_for(sheet.winfo_reqwidth(), min(sheet.winfo_reqheight(), px(34) * self.SHOWN), theme.SURFACE)

        fit()
        if area is not None:
            area.follow_wheel()
        foot = tk.Frame(box, background=theme.SURFACE)
        foot.pack(fill="x", pady=(px(12), 0))
        self._total = label(foot, "", 13, theme.MUTED)
        self._total.pack(side="left")
        self._enter = theme.button(foot, "帶入", self._accept)
        self._enter.pack(side="right")
        theme.button(foot, "取消", self.close).pack(side="right", padx=(0, px(8)))
        window.bind("<Return>", lambda _e: self._accept())
        window.bind("<Escape>", lambda _e: self.close())
        window.protocol("WM_DELETE_WINDOW", self.close)
        self._count()

    def show(self) -> None:
        window = self.window
        window.update_idletasks()
        wide, tall = window.winfo_reqwidth(), window.winfo_reqheight()
        window.geometry(f"+{max(0, (window.winfo_screenwidth() - wide) // 2)}+{max(0, (window.winfo_screenheight() - tall) // 3)}")
        window.deiconify()
        window.lift()
        window.focus_force()

    def _count(self) -> None:
        total = sum(tick.get() for tick in self._ticks)
        self._total.configure(text=f"已勾 {total} 個，最多 {MOST} 個")
        for row, tick, check in zip(self._rows, self._ticks, self._boxes, strict=True):
            kept = row.place is not None and not self._crowded           # 放得下就一定保留，不必選
            check.state(["disabled" if kept or total >= MOST and not tick.get() else "!disabled"])
        self._enter.state(["!disabled" if self._any_new() else "disabled"])

    def _any_new(self) -> bool:
        return any(tick.get() for row, tick in zip(self._rows, self._ticks, strict=True) if row.place is None)

    def _accept(self) -> None:
        if not self._any_new():
            return
        self.answer = [tick.get() for tick in self._ticks]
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

        def run_subsystem_in_thread(self, func: Callable[[], Any], hotkey_name: str) -> None: ...
        def _run_on_ui_thread(self, callback: Callable[[], Any]) -> bool: ...
        def _show_notice(self, title: str, message: str = "", level: str = "info", auto_close_ms: int | None = 4000) -> None: ...

    _note_reader: Reader | None = None
    _reader_lock = threading.Lock()

    def _prepare_diagnoses(self) -> None:
        """打開 F7 視窗後先在背景把診斷碼整理好（約 1.5 秒），按下按鈕就不必等。"""
        if self._note_reader is None:
            threading.Thread(target=self._reader, name="diagnosis-reader", daemon=True).start()

    def _reader(self) -> Reader:
        with self._reader_lock:                 # 還在準備時就按了按鈕：等它好，不要做兩次
            if self._note_reader is None:
                from dxcodes.book import Book
                from dxcodes.notes import Reader
                self._note_reader = Reader(Book())
            return self._note_reader

    def _fill_diagnoses(self) -> None:
        """按下按鈕。和熱鍵共用同一條流程：一次只跑一個，F12 可以中止。"""
        if hotkey_modules.pyautogui is None:
            self._show_notice("還不能帶入診斷碼", "程式還在準備，請過幾秒再按一次。", "warn")
            return
        self.run_subsystem_in_thread(self._fill_diagnoses_now, NAME)

    def _fill_diagnoses_now(self) -> bool:
        done: list[str] = []
        try:
            chart = his_diagnosis.read_chart()
            reader = self._reader()
            check_stop()
            found = reader.read(*chart.texts, have=[ten for ten, _nine in chart.codes if ten])
            logging.info("[診斷碼] 原有 %d 個，病歷找到 %d 個", sum(any(pair) for pair in chart.codes), len(found))
            if not found:
                self._show_notice(*self._nothing_new(chart, reader))
                return True
            steps = self._decide(chart, found)
            if steps:
                his_diagnosis.write_codes(chart, steps, done)
                self._show_notice(f"已帶入 {len(done)} 個診斷碼", self._listed(done, found) + "\n請確認後再存檔。", auto_close_ms=8000)
            return True
        except Stopped as reason:
            title = "診斷碼沒有全部帶入" if done else "沒有帶入診斷碼"
            self._show_notice(title, (f"已輸入：{'、'.join(done)}\n" if done else "") + str(reason), "warn", None)
            return False
        except SubsystemInterrupted:
            self._show_notice("已中止帶入診斷碼", f"已輸入：{'、'.join(done) or '沒有'}。請看一下診斷欄有沒有打到一半的內容。", "warn", None)
            raise

    @staticmethod
    def _nothing_new(chart: Chart, reader: Reader) -> tuple[str, str]:
        """病歷裡的診斷都輸入過了，和病歷裡沒有診斷，是兩回事。"""
        history, signs, plan = chart.texts
        if not reader.read(history, signs, plan):
            return "病歷裡沒有找到診斷", "皮膚科診斷只看三個月內和沒寫日期的。"
        have = [ten for ten, _nine in chart.codes if ten]
        names = reader.names(have)
        return "病歷裡的診斷都已經輸入了", "\n".join(f"{code}  {names[code]}" for code in have) + "\n不需要再帶入。"

    @staticmethod
    def _listed(done: Sequence[str], found: Sequence[Finding]) -> str:
        names = {one.code: one for one in found}
        return "\n".join(f"{code}  {names[code].name}" + ("（病歷寫 r/o）" if names[code].unsure else "") for code in done)

    def _decide(self, chart: Chart, found: Sequence[Finding]) -> list[tuple[int, str]]:
        """讓醫師勾選。取消時回空的。"""
        assert self._note_reader is not None
        rows = options(chart.codes, found, self._note_reader.names([ten for ten, _nine in chart.codes if ten]).__getitem__)
        ticked = self._ask_which(rows)
        return plan(chart.codes, rows, ticked) if ticked else []

    def _ask_which(self, rows: Sequence[Option]) -> list[bool] | None:
        """在主執行緒開視窗，這條執行緒等醫師回答；按 F12 會關掉視窗並中止。"""
        shown: list[Chooser] = []
        failed = threading.Event()

        def open_window() -> None:
            try:
                shown.append(Chooser(self.root, self._shell_fonts, rows))
                shown[0].show()
            except Exception:
                logging.exception("[診斷碼] 勾選視窗開不起來")
                failed.set()

        if not self._run_on_ui_thread(open_window):
            return None
        with _hotkey_awaiting_user_scope():
            try:
                while not (shown and shown[0].closed.wait(0.02)):
                    if failed.is_set():
                        raise Stopped("勾選視窗開不起來，沒有輸入。")
                    check_stop()
                    if not shown:
                        time.sleep(0.01)
            except (SubsystemInterrupted, Stopped):
                if shown:
                    self._run_on_ui_thread(shown[0].close)
                raise
        return shown[0].answer
