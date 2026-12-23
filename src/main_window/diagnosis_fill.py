"""F7 門診動態上的「帶入診斷碼」：讀病歷 → 找診斷 → 醫師勾選 → 打進 HIS 的診斷欄。

使用者定案（2026-12-23）：
  * 一律先開視窗列出找到的診斷，醫師勾選並按「帶入」之後才輸入；
  * 先幫忙勾到合計 5 個，最多可以勾 6 個；
  * 病人原有的診斷留著；全部放不下 6 格時才可以取消勾選，而且空格不夠時才會被取代。

怎麼從病歷找診斷在 `dxcodes/notes.py`，怎麼讀寫 HIS 在 `cmuh_common/his_diagnosis.py`。
"""
from __future__ import annotations

import logging
import threading
import time
import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk
from typing import TYPE_CHECKING, Any, NamedTuple

from cmuh_common import his_diagnosis, ui_theme as theme
from cmuh_common.his_diagnosis import Chart, Stopped
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.hotkey_state import SubsystemInterrupted, _hotkey_awaiting_user_scope, check_stop

if TYPE_CHECKING:
    from dxcodes.notes import Finding, Reader

SUGGESTED, MOST = 5, 6
NAME = "帶入診斷碼"


class Option(NamedTuple):
    """勾選視窗裡的一列。`place`：原有診斷在第幾組；新找到的是 None。"""
    code: str
    name: str
    note: str
    place: int | None
    ticked: bool


def options(codes: Sequence[tuple[str, str]], found: Sequence[Finding], name_of: Callable[[str], str]) -> list[Option]:
    """原有的全部先勾，再依序勾新的，合計勾到 5 個。"""
    rows = [Option(ten or nine, name_of(ten), "原有", place, True) for place, (ten, nine) in enumerate(codes) if ten or nine]
    room = SUGGESTED - len(rows)
    return rows + [Option(one.code, one.name, f"病歷寫「{one.text}」" + ("，r/o" if one.unsure else ""), None, n < room)
                   for n, one in enumerate(found)]


def plan(codes: Sequence[tuple[str, str]], rows: Sequence[Option], ticked: Sequence[bool]) -> list[tuple[int, str]]:
    """勾選的結果換成「第幾組打什麼」。"""
    new = [row.code for row, on in zip(rows, ticked, strict=True) if on and row.place is None]
    drop = [row.place for row, on in zip(rows, ticked, strict=True) if not on and row.place is not None]
    return list(zip(his_diagnosis.targets(codes, drop), new, strict=False))


class Chooser:
    """勾選要帶入哪些診斷。`answer` 是每一列有沒有勾；取消或關掉是 None。"""

    WIDTH = 520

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

        def label(parent: tk.Misc, text: str, size: float, ink: str = theme.INK, bold: bool = False, wrap: int = self.WIDTH) -> tk.Label:
            return tk.Label(parent, text=text, font=fonts.get(size, bold), background=theme.SURFACE, foreground=ink, anchor="w",
                            justify="left", padx=0, pady=0, wraplength=px(wrap))

        self._rows, self._crowded = rows, len(rows) > MOST
        label(box, "勾選要帶入的診斷", 16, bold=True).pack(fill="x")
        label(box, f"最多 {MOST} 個。" + ("沒有勾的原有診斷，只有在格子不夠時才會被取代。" if self._crowded else "原有的診斷會保留。"),
              13, theme.MUTED).pack(fill="x", pady=(px(3), px(10)))
        self._ticks = [tk.BooleanVar(window, row.ticked) for row in rows]
        self._boxes = []
        for row, tick in zip(rows, self._ticks, strict=True):
            line = tk.Frame(box, background=theme.SURFACE)
            line.pack(fill="x", pady=px(3))
            line.columnconfigure(2, weight=1)
            check = ttk.Checkbutton(line, variable=tick, command=self._count, takefocus=True)
            check.grid(row=0, column=0, sticky="n")
            code = label(line, row.code, 14, bold=True)
            code.configure(width=9)
            code.grid(row=0, column=1, sticky="nw", padx=(px(2), px(6)))
            words = [code, label(line, row.name or "（沒有中文名稱）", 14, wrap=self.WIDTH - 130),
                     label(line, row.note, 12, theme.MUTED, wrap=self.WIDTH - 130)]
            words[1].grid(row=0, column=2, sticky="w")
            words[2].grid(row=1, column=2, sticky="w")
            for word in words:
                word.bind("<Button-1>", lambda _e, check=check: check.invoke())
            self._boxes.append(check)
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
            if self._note_reader is None:
                from dxcodes.book import Book
                from dxcodes.notes import Reader
                self._note_reader = Reader(Book())
            check_stop()
            found = self._note_reader.read(*chart.texts, have=[ten for ten, _nine in chart.codes if ten])
            logging.info("[診斷碼] 原有 %d 個，病歷找到 %d 個", sum(any(pair) for pair in chart.codes), len(found))
            if not found:
                self._show_notice("沒有新增診斷碼", "病歷裡沒有找到還沒輸入的診斷。")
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
                while not (shown and shown[0].closed.is_set()):
                    if failed.is_set():
                        raise Stopped("勾選視窗開不起來，沒有輸入。")
                    check_stop()
                    time.sleep(0.05)
            except (SubsystemInterrupted, Stopped):
                if shown:
                    self._run_on_ui_thread(shown[0].close)
                raise
        return shown[0].answer
