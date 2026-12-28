# -*- coding: utf-8 -*-
"""排班 UI 的純函式與共用小元件（純函式可獨立測試，不需顯示器）。"""
from __future__ import annotations

import logging
import re
import threading
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk
from typing import Any

from cmuh_common import ui_theme as theme
from cmuh_common.roster.model import month_dates
from cmuh_common.ui_layout import ScrollArea, px

# 週一起始（與引擎 ISO 週一致；週六/日排在最右，方便看週末成對）
WEEKDAY_HEADERS = ("一", "二", "三", "四", "五", "六", "日")

# ── 月曆卡片共用視覺（2026-07-23 使用者：PGY/Clerk 總覽樣式套用到 R/VS）────────
# [2026-12-26 使用者] 顏色減少，和主程式一致：只有深藍和灰。一定要有人的工作淡藍，跟診房淺灰，放假只有灰字
_NAVY_TINT = "#DFE8F1"
OVR_STYLE = {
    "photo": (_NAVY_TINT, theme.TODAY),
    "tx": (_NAVY_TINT, theme.TODAY),
    "biopsy": (_NAVY_TINT, theme.TODAY),
    "room": (theme.HOVER, theme.MUTED),
    "rest": (theme.SURFACE, theme.FADED),
}
CARD_BG = theme.SURFACE
CARD_BORDER = theme.LINE
CARD_TODAY_BORDER = theme.TODAY         # 今天：深藍粗框，和主程式的總覽一樣
CARD_HDR_NORMAL = (theme.SURFACE, theme.INK)  # 平日標頭（底, 字）
CARD_HDR_WEEKEND = (theme.WINDOW, theme.STOPPED.ink)     # 週末標頭：和紙本月曆一樣，只有日期是紅字
CARD_HDR_HOLIDAY = (theme.NEAR.fill, theme.NEAR.ink)     # 平日國定假日標頭
CARD_SEP = theme.LINE                   # 早/午分隔線
CARD_HOVER_BORDER = theme.LINK          # 滑鼠懸停框（可點擊格的視覺回饋）
# [2026-07-24 使用者易讀性] 格「身」也上淡底（原本只有標頭有色、格身全白 → 掃視時
# 週末/假日欄不突出）。淡到不干擾成員色塊，但整欄一眼可辨。
CARD_BODY_WEEKEND = theme.WINDOW        # 週末格身＝極淡灰
CARD_BODY_HOLIDAY = "#FFFBF2"           # 平日國定假日格身＝極淡黃
# 週色塊（粉/綠，ColorRule「連續兩週末同色須換人」的依據）→ 週六格標頭色籤，
# 讓「為什麼這兩週換人」直接在月曆上看得懂。鍵值對齊 calendar_colors.PINK/GREEN。
WEEK_COLOR_CHIP = {"pink": ("#F8BBD0", "#7A2044", "粉週"),
                   "green": ("#C8E6C9", "#1B5E20", "綠週")}
# 警告面板逐列前景色（依 Precheck.severity）——紅=擋、橘=注意、灰=僅供參考。
WARN_SEVERITY_FG = {"stop": theme.STOPPED.ink, "error": theme.STOPPED.ink, "warn": theme.NEAR.ink, "info": theme.MUTED}
# [2026-07-24 使用者互動] 「筆刷」＝在圖例點一位成員後,直接點月曆格即指派該人
# （不必左鍵輪換 N 次或右鍵翻選單）。選中的那一位，月曆上他的每一班都會亮起來。
TALLY_GONE_FG = theme.FADED             # 已離名單列
EMPTY_FG = "#A8A29B"                    # 還沒排人的「—」
LEAVE_MARK = "⚠"                        # 值班者當天請假 → 格內警示（手動排班誤指派）


def card_body_bg(weekend: bool, holiday: bool) -> str:
    """月曆格「身」底色：平日假日＞週末＞平日白。holiday 語意同 duty 標頭
    （＝平日的國定假日；週末假日仍走週末色），caller 傳旗標、此處只管優先序。"""
    if holiday:
        return CARD_BODY_HOLIDAY
    if weekend:
        return CARD_BODY_WEEKEND
    return CARD_BG
# R/VS 合併分頁的線別色籤（chip 底色, chip 字色, 標籤）。
# [2026-12-28 使用者] 一線、三線不再用有顏色的標籤：一線黑字、三線灰字，月曆上每週只在左邊寫一次。
LINE_CHIP = {"r": ("", theme.INK, "一線"),
             "vs": ("", theme.MUTED, "三線")}


def right_click_menu(owner) -> tk.Menu:
    """右鍵選單。上一次的先收掉，不然每按一次就多留一個，直到程式關閉。"""
    old = getattr(owner, "_right_click_menu", None)
    if old is not None:
        old.destroy()
    menu = owner._right_click_menu = tk.Menu(owner, tearoff=0)
    return menu


def bind_canvas_mousewheel(canvas, wrap) -> None:
    """[2026-07-24 UI 互動] 讓 Canvas 月曆吃滑鼠滾輪（Shift+滾輪＝水平）。

    Windows 的 <MouseWheel> 不會自動送到指標下的 Canvas → 需要 bind_all；為避免
    「全域滾輪污染」（先前 codex 在總覽視窗抓過：bind_all 讓滾輪連別的分頁/元件都
    被劫走），handler 先檢查【指標當下是否落在 wrap 區域內】（含子元件，沿 master
    鏈判定），不在就完全不動作——Treeview/Listbox 等原生 class binding 不受影響。
    Enter/Leave 縮放式 bind/unbind 在這裡行不通：指標移進「格子（Canvas 子元件）」
    會對 Canvas 發 Leave（NotifyInferior），滾輪會在格子上失效。"""
    canvas.configure(yscrollincrement=24, xscrollincrement=24)

    def _hit(e) -> bool:
        try:
            w = canvas.winfo_containing(e.x_root, e.y_root)
        except (tk.TclError, KeyError):
            return False
        while w is not None:
            if w is wrap:
                return True
            w = getattr(w, "master", None)
        return False

    def _scroll(e, horizontal=False):
        if not _hit(e):
            return
        step = -3 if e.delta > 0 else 3
        (canvas.xview_scroll if horizontal else canvas.yview_scroll)(step,
                                                                     "units")

    canvas.bind_all("<MouseWheel>", _scroll, add="+")
    canvas.bind_all("<Shift-MouseWheel>",
                    lambda e: _scroll(e, horizontal=True), add="+")


def ym_add(ym: str, delta_months: int) -> str:
    """"2026-08" ± n 個月 → "YYYY-MM"（跨年自動進退位）。"""
    y, m = int(ym[:4]), int(ym[5:7])
    idx = y * 12 + (m - 1) + delta_months
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def ym_of(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def calendar_matrix(year: int, month: int) -> list:
    """回傳週列矩陣（每列 7 格，週一起始）；非本月格為 None。"""
    days = month_dates(year, month)
    lead = days[0].weekday()                 # 週一=0 → 月初前的空格數
    cells: list = [None] * lead + list(days)
    while len(cells) % 7:
        cells.append(None)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def fit_rows(tree: ttk.Treeview, least: int = 1, most: int = 14) -> None:
    """表格高度跟著列數，不留一塊空白；超過 `most` 列才在表格裡捲動。"""
    rows = max(least, min(most, len(tree.get_children())))
    if int(str(tree.cget("height"))) != rows:
        tree.configure(height=rows)


def day_mark(button: tk.Button, level: float) -> None:
    """請假視窗的日期按鈕：0＝沒選、0.5＝半天、1＝整天。"""
    fill, ink = ((theme.LINK, theme.SURFACE) if level >= 1 else (theme.PICKED.fill, theme.INK) if level
                 else (theme.SURFACE, theme.INK))
    button.config(relief="flat", borderwidth=0, bg=fill, fg=ink, activebackground=theme.SELECTED,
                  activeforeground=theme.INK, disabledforeground=EMPTY_FG, highlightthickness=1,
                  highlightbackground=theme.LINE, highlightcolor=theme.INK)


_DATE_IN_WARNING = (r"\d{4}-\d\d-\d\d", r"(\d{4})-W(\d\d)", r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:-(\d{1,2}))?(?![\d/])")


def days_in(text: str, ym: str) -> tuple[date, ...]:
    """警告裡寫到這個月的哪幾天：「1/2-3」、年-月-日，或「2026-W41」這種第幾週。"""
    whole = month_dates(int(ym[:4]), int(ym[5:7]))
    one, week, short = (re.search(pattern, text) for pattern in _DATE_IN_WARNING)
    if one:
        return tuple(d for d in whole if d.isoformat() == one[0])
    if week:
        return tuple(d for d in whole if d.isocalendar()[:2] == (int(week[1]), int(week[2])))
    if short and int(short[1]) == whole[0].month:
        return tuple(d for d in whole if int(short[2]) <= d.day <= int(short[3] or short[2]))
    return ()


def date_words(text: str) -> str:
    """`days_in` 用的是哪幾個字，寫成畫面上的樣子（「1/2-3」「1/4 那週」）。"""
    found = next(filter(None, (re.search(pattern, text) for pattern in _DATE_IN_WARNING)), None)
    return plain_dates(found[0]) if found else ""


def plain_dates(text: str) -> str:
    """年-月-日寫成「10/5」，「2026-W41」寫成「10/5 那週」（那一週的星期一）。"""
    def week(found: re.Match[str]) -> str:
        try:
            first = date.fromisocalendar(int(found[1]), int(found[2]), 1)
        except ValueError:
            return found[0]
        return f"{first.month}/{first.day} 那週"

    text = re.sub(r"(\d{4})-W(\d\d)", week, text)
    return re.sub(r"\d{4}-(\d\d)-(\d\d)", lambda found: f"{int(found[1])}/{int(found[2])}", text)


def broken_up(text: str, font: Any, width: float) -> str:
    """放不下就換行。中文每個字都可以換，英文和數字不從中間斷；標點不放在一行的開頭。"""
    rows, row = [], ""
    for part in re.findall(r"[\x21-\x7e]+[，。、；：）」]*|\s|[^\x21-\x7e\s][，。、；：）」]*", text):
        if row and font.measure(row + part) > width:
            rows.append(row.rstrip())
            row = ""
        if row or not part.isspace():
            row += part
    return "\n".join([*rows, row])


class SideColumn(ttk.Frame):
    """月曆右邊的警告與統計。

    視窗窄到月曆放不下七天時先收起來，`switch` 按鈕可以叫出來；按過之後就照使用者選的，
    視窗改變大小也不再自動收放。
    """

    def __init__(self, parent: tk.Misc, width: int, board_width: int) -> None:
        super().__init__(parent, width=px(parent, width))
        self.pack_propagate(False)
        self._needs = px(parent, width + board_width)
        self._chosen: bool | None = None
        self._warnings = 0
        self.shown = True
        self.switch: ttk.Button | None = None
        self.area = ScrollArea(self)
        self.area.pack(fill="both", expand=True, padx=(px(self, 10), px(self, 6)), pady=(0, px(self, 6)))
        self.pack(side="right", fill="y")
        parent.bind("<Configure>", lambda e: self._fit(e.width), add="+")

    def make_switch(self, parent: tk.Misc) -> ttk.Button:
        self.switch = ttk.Button(parent, command=self._toggle)
        self._label()
        return self.switch

    def count(self, warnings: int) -> None:
        """收起來時，按鈕上仍看得到有幾則警告。"""
        self._warnings = warnings
        self._label()

    def _toggle(self) -> None:
        self._chosen = not self.shown
        self._show(self._chosen)

    def _fit(self, width: int) -> None:
        if self._chosen is None:
            self._show(width >= self._needs)

    def _show(self, shown: bool) -> None:
        if shown == self.shown:
            return
        self.shown = shown
        if shown:
            others = self.master.pack_slaves()
            self.pack(side="right", fill="y")
            if others:
                self.pack_configure(before=others[0])       # 先放的先佔位置，月曆才不會把它擠掉
        else:
            self.pack_forget()
        self._label()

    def _label(self) -> None:
        if self.switch is not None:
            self.switch.configure(text="隱藏統計" if self.shown else
                                  f"顯示警告（{self._warnings}）與統計" if self._warnings else "顯示統計")


def menu_button(master: tk.Misc, text: str, items: tuple[tuple[str, Any], ...]) -> ttk.Menubutton:
    """把同一群人的動作收在一個按鈕裡。"""
    button = ttk.Menubutton(master, text=text)
    menu = tk.Menu(button, tearoff=0)
    for label, command in items:
        menu.add_command(label=label, command=command)
    button.configure(menu=menu)
    return button


class MenuItem:
    """選單裡的一項，用法和按鈕一樣可以 `config(state=…)`。"""

    def __init__(self, button: ttk.Menubutton, index: int) -> None:
        self._menu, self._index = button.nametowidget(button.cget("menu")), index

    def config(self, **options: Any) -> None:
        self._menu.entryconfigure(self._index, **options)

    def __getitem__(self, option: str) -> str:
        return str(self._menu.entrycget(self._index, option))


class MonthSelector(ttk.Frame):
    """◀ 年月 ▶；變更時呼叫 on_change(new_ym)。"""

    def __init__(self, master, initial_ym: str, on_change):
        super().__init__(master)
        self._ym = initial_ym
        self._on_change = on_change
        self._prev_btn = ttk.Button(self, text="◀", width=3,
                                    command=lambda: self._shift(-1))
        self._prev_btn.pack(side="left")
        self._label = ttk.Label(self, width=12, anchor="center",
                                style="Heading.TLabel")
        self._label.pack(side="left", padx=4)
        self._next_btn = ttk.Button(self, text="▶", width=3,
                                    command=lambda: self._shift(1))
        self._next_btn.pack(side="left")
        self._refresh()

    @property
    def ym(self) -> str:
        return self._ym

    def set_ym(self, ym: str) -> None:
        """外部同步月份（不觸發 on_change，避免回圈）。"""
        self._ym = ym
        self._refresh()

    def set_enabled(self, on: bool) -> None:
        """啟用/停用 ◀▶（求解中停用，避免切月造成錯月重解/套用）。"""
        st = "normal" if on else "disabled"
        self._prev_btn.config(state=st)
        self._next_btn.config(state=st)

    def _shift(self, delta: int) -> None:
        self._ym = ym_add(self._ym, delta)
        self._refresh()
        self._on_change(self._ym)

    def _refresh(self) -> None:
        y, m = int(self._ym[:4]), int(self._ym[5:7])
        self._label.config(text=f"{y} 年 {m:02d} 月")


class StatusBar(ttk.Frame):
    """底部狀態列 + 忙碌指示（自動排班時顯示訊息）。"""

    def __init__(self, master):
        super().__init__(master)
        self._var = tk.StringVar(value="就緒")
        ttk.Separator(self, orient="horizontal").pack(fill="x")
        ttk.Label(self, textvariable=self._var, anchor="w",
                  padding=(8, 2), style="Note.TLabel").pack(fill="x")

    def set(self, text: str) -> None:
        self._var.set(text)


def archive_finalize_pdf_async(parent, service, ym, sections=None) -> None:
    """定案後於背景 lazy 安裝 reportlab 並輸出定案 PDF 留底，完成以 messagebox 告知。
    非阻塞（背景執行緒）；reportlab 已在 → 直接產生；未安裝 → 下載後產生。

    `sections`＝★定案當下就取好的內容★(由 `service.finalize()` 回傳)。
    這個背景工作可能要先下載安裝 reportlab,期間帳本會被別的月份/別台電腦
    改動 —— 讓它自己事後重組的話,文件上的餘額就不是定案那一刻的
    (外審 RS-19 R1-2)。"""
    from tkinter import messagebox

    from cmuh_common.deps_runtime import ensure_dependencies

    def work():
        err, path = "", ""
        try:
            try:
                import reportlab  # noqa: F401,PLC0415
            except ImportError:
                ensure_dependencies([("reportlab", "reportlab")])
            path = service.archive_finalize_pdf(ym, sections)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            logging.exception("[roster.ui] 定案 PDF 留底失敗")
            err = str(e) or "已取消或安裝失敗"

        def done():
            if err:
                messagebox.showwarning("定案 PDF 留底", f"PDF 留底未完成：\n{err}")
            else:
                messagebox.showinfo("定案 PDF 留底", f"已輸出定案留底 PDF：\n{path}")
        try:
            parent.after(0, done)
        except (tk.TclError, RuntimeError):
            # [RP3-18] 背景輸出完成時視窗可能已關閉,after 指令失效會拋 TclError →
            # 靜默略過完成通知,別讓背景緒未捕捉例外炸掉。
            logging.info("[roster.ui] 定案 PDF 完成時視窗已關閉，略過完成通知")
    threading.Thread(target=work, name="finalize-pdf", daemon=True).start()


def guard_write(fn, *, title: str, parent=None) -> bool:
    """執行一個會寫檔的動作；失敗就跳訊息並回 False（呼叫端據此中止後續動作）。

    ★[2026-08-02 補審] 為什麼每一條寫入路徑都得包★
    `cmuh_common.tk_exception` 刻意只把 Tk callback 例外寫進 log、不跳窗，所以
    沒有自己攔例外的寫入失敗，在畫面上就只是「按了沒反應」。會拋的情況都不罕見：
      * 月檔被防毒/同步軟體鎖住（roster 目錄本身就是 git repo，GitSync 背景在跑 git）
      * 另一台電腦剛把該月定案 → FinalizedMonthError
      * 月檔壞掉 → storage 的 schema 守門拋 ValueError
    大動作（套用排班/清除/重算帳本/定案/匯出/停診）本來就都有 try + messagebox；
    缺的是【最常按的那幾個互動】。這條教訓 2026-07-25 已在 settings 的 `_save_cfg`
    寫下過（"Tk callback 例外只會進 log → 使用者以為改好了"），當時只修了設定分頁。
    """
    try:
        fn()
        return True
    except Exception as e:  # noqa: BLE001
        logging.exception("[roster.ui] %s 失敗", title)
        messagebox.showerror(title, f"{title}未能完成：\n{e}", parent=parent)
        return False
