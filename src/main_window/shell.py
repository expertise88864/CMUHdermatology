# -*- coding: utf-8 -*-
"""主視窗的外框：左側選單、頁首、分頁、院內系統捷徑。

分頁仍由 ttk.Notebook 管理，只是把它的頁籤藏起來、改由左側選單切換；程式其他地方
照舊用分頁名稱認頁。每頁的內容在各自的檔案裡，第一次打開時才建立。
"""
from __future__ import annotations

import logging
import time
import tkinter as tk
from datetime import date
from tkinter import font as tkfont
from tkinter import ttk
from typing import TYPE_CHECKING, Any, Callable

from cmuh_common import glyph_warmup
from cmuh_common import ui_theme as theme
from cmuh_common.doctor_directory import HOME
from cmuh_common.platform_win import get_idle_duration
from cmuh_common.merged_json import merged
from cmuh_common.paths import get_conf_path
from cmuh_common.program_launcher import open_local_program, open_url
from cmuh_common.stop_signup_alerts import _EXT_BRANCH_DISPLAY_SUFFIX
from main_window import hotkey_status
from main_window.sidebar import Sidebar
from main_window.week_choice import WeekChoice, first_week

#: 比這個窄（96 dpi 的像素）時，左側選單只留圖示和兩個字
NARROW_WINDOW = 1180
#: 視窗比這個窄時，醫師面板蓋在月曆右邊，不再壓縮月曆
PANEL_BESIDE = 1240
#: 全部醫師每 3 小時更新一次；超過這個時間還沒更新成功，就當成舊資料
STALE_AFTER_SEC = 3.5 * 3600
RETRY_STALE_MINUTES = 10        # 沒查成功的醫師隔多久再查一次
RETRY_AT_MOST = 3
RETRY_SLOWLY_EVERY = 3          # 本院一直沒回答時，之後每三次機會（半小時）再查一次，直到查到
#: 月曆那一頁，頁首要有週次、更新時間和「立即更新」
_HOME_PAGE = "總覽"
_TIMES = "cache_counts_seen.json"         # 每位醫師的人數是幾點查到的
#: 第一次打開最慢的幾頁；沒有人在用電腦時先建好。其他頁一建立就會查詢或讀設定檔，等真的打開才建
PREPARED_PAGES = ("接駁車資訊", "小工具", "縮寫速寫", "休閒模式")
PREPARE_AFTER_IDLE_SEC = 5
PREPARE_FIRST_MS, _PREPARE_NEXT_MS = 15_000, 2000
LETTERS_HOME_MS, LETTERS_PAGE_MS = 60_000, 4000        # 打開多久以後記這一頁用到的字；總覽要等醫師的人數都查到
#: 標題和每一頁內容共用的左右留白；分頁從 `_PAGE_EDGE` 開始，其餘由各頁自己補足
_GUTTER, _PAGE_EDGE = 20, 14

LOCAL_PROGRAMS = (
    (("舊版住院系統", r"C:\admc\systemftp.exe"), ("西醫診間系統", r"C:\opdc\systemftp.exe"),
     ("排檢程式", r"C:\SCHDUAL\systemftp.exe")),
    (("急診系統", r"C:\newemr\急診系統.exe"), ("開刀房系統", r"C:\orsys\systemftp.exe"),
     ("電子簽章", r"C:\NewEmrSign\systemftp.exe")),
)
WEB_PAGES = (
    (("新版住院系統", "https://his.cmuh.org.tw/webapp/login/"),
     ("CMUH入口網站", "https://intranet.caaumed.org.tw/?BranchNo=1"),
     ("電子刷卡", "https://administration.cmuh.org.tw/47/peoplesystem/electron_card/login.aspx"),
     ("簽核表單", "https://bpm.cmuh.org.tw/YZSoft/login/2020/?ReturnUrl=/")),
    (("值班查詢", "https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx"),
     ("院內分機查詢", "https://forward01.cmuh.org.tw/MIS/TelQuery/TelQueryQNew.aspx"),
     ("病理看片", "https://dsr.cmuh.org.tw/view/v2/LApi.Case/202630242"),
     ("Google", "https://www.google.com")),
)


class ShellMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    _last_times: dict[str, float] | None = None

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _heavy_modules_ready: bool
        _hotkey_register_retry_count: int
        _live_data_times: dict[str, float]
        _window_opened: bool
        _inside: tuple[int, int] | tuple[()]
        _missing_places: dict[str, tuple[str, ...]]
        _refresh_misses: dict[str, int]
        _picked_doctor: str
        _subsystem_current_hotkey: str | None
        _subsystem_running: bool
        app_version_text: tk.StringVar
        doctor_panel: Any
        doctors_list: Any
        hotkey_display_note: tk.StringVar
        last_refresh_text: tk.StringVar
        lazy_tabs: dict
        root: tk.Tk
        show_external_clinics: tk.BooleanVar
        shown_department: str
        ui_font_scale: float

        def _pick_doctor(self, doctor: str) -> None: ...
        def _schedule_refresh(self) -> None: ...
        def _refresh_duty_summary_text(self) -> None: ...
        def _show_launch_error(self, outcome: Any) -> None: ...
        def _trigger_refresh(self, is_manual: bool = False, specific_doctors: Any = None) -> Any: ...
        def _show_weeks(self, start: int) -> None: ...
        def open_clock_account_dialog(self, _event: Any = None) -> Any: ...

    def _create_window_frame(self) -> None:
        """建立外框；分頁內容由呼叫端接著放進 `self.notebook`。"""
        self._picked_doctor = ""
        self._letters, self._letters_kept = glyph_warmup.Letters(get_conf_path(glyph_warmup.FILE)), set[str]()
        self._shell_fonts = fonts = theme.Fonts(self.root, self.ui_font_scale)
        self.root.configure(background=theme.WINDOW)
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)
        self._create_duty_texts()
        self.sidebar = Sidebar(self.root, fonts, self._open_page, (
            (self.duty_row1_prefix_var, self.duty_row1_name_var, self.duty_row1_vs_name_var),
            (self.duty_row2_prefix_var, self.duty_row2_name_var, self.duty_row2_vs_name_var),
        ), self.app_version_text)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self._said = ("", 0.0)                           # 剛才的訊息、什麼時候寫的
        self.status_text, self.hotkey_text = tk.StringVar(value="初始化中"), tk.StringVar()
        self.status_text.trace_add("write", self._note_message)
        self.hotkey_text.trace_add("write", lambda *_a: self.sidebar.show_keys(self.hotkey_text.get()))
        self.clock_canvas = self.sidebar.lights          # 燈號的更新在 clock_status.py
        self.light_in, self.text_in = self.sidebar.light_in, self.sidebar.text_in
        self.light_out, self.text_out = self.sidebar.light_out, self.sidebar.text_out
        self.clock_canvas.bind("<Button-1>", self.open_clock_account_dialog)     # 點燈號設定查詢帳號

        content = tk.Frame(self.root, background=theme.SURFACE, highlightthickness=1,
                           highlightbackground=theme.LINE)
        content.grid(row=0, column=1, sticky="nsew", padx=(0, fonts.px(6)), pady=fonts.px(6))
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(1, weight=1)
        self._create_page_header(content)
        ttk.Style().layout("Pages.TNotebook.Tab", [])
        ttk.Style().configure("Pages.TNotebook", tabmargins=0, background=theme.SURFACE)
        ttk.Style().layout("Pages.TNotebook", [])        # 沒有框，內容直接接在頁首下面
        self.notebook = ttk.Notebook(content, style="Pages.TNotebook")
        self.notebook.grid(row=1, column=0, sticky="nsew", padx=fonts.px(_PAGE_EDGE))
        self.notebook.enable_traversal()                 # Ctrl+Tab 換頁
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.links_frame = tk.Frame(content, background=theme.SURFACE)
        self.links_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=fonts.px(_GUTTER - 8), pady=fonts.px(4))
        self._populate_link_buttons(*self._build_links_grid(self.links_frame))
        self.root.bind("<Configure>", self._on_window_resized, add="+")
        self.root.bind("<Escape>", lambda _e: self._pick_doctor("") if self._picked_doctor else None, add="+")

    def _create_duty_texts(self) -> None:
        self.duty_doctor_var = tk.StringVar(value="今日值班: ...")
        self.duty_vs_var = tk.StringVar(value="當日值班VS: ...")
        self.saturday_duty_doctor_var = tk.StringVar(value="當週值班: ...")
        self.saturday_duty_vs_var = tk.StringVar(value="當週值班VS: ...")
        self.duty_row1_prefix_var = tk.StringVar()
        self.duty_row1_name_var = tk.StringVar()
        self.duty_row1_vs_lbl_var = tk.StringVar()
        self.duty_row1_vs_name_var = tk.StringVar()
        self.duty_row2_prefix_var = tk.StringVar()
        self.duty_row2_name_var = tk.StringVar()
        self.duty_row2_vs_lbl_var = tk.StringVar()
        self.duty_row2_vs_name_var = tk.StringVar()
        self._refresh_duty_summary_text()

    def _create_page_header(self, parent: tk.Misc) -> None:
        fonts = self._shell_fonts
        bar = tk.Frame(parent, background=theme.SURFACE)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=fonts.px(_GUTTER), pady=(fonts.px(10), fonts.px(8)))
        self._page_title = tk.Label(bar, font=fonts.get(18, True), background=theme.SURFACE, foreground=theme.INK,
                                    padx=0, pady=0)
        self._page_title.pack(side="left")
        self.week_choice = WeekChoice(bar, fonts, lambda start: self._show_weeks(start))
        self.refresh_button = theme.button(bar, "立即更新", lambda: self._trigger_refresh(is_manual=True))
        self._data_words = ""
        self._data_time = tk.Label(bar, font=fonts.get(13), background=theme.SURFACE, foreground=theme.MUTED)
        # 高度固定，換頁時內容才不會上下跳
        tk.Frame(bar, background=theme.SURFACE, width=1, height=self.refresh_button.winfo_reqheight()).pack(side="left")
        self.last_refresh_text.trace_add("write", self._after_refresh)
        for part in (bar, self._data_time):                 # 視窗變窄、右邊的字變長，週次按鈕就寫短一點
            part.bind("<Configure>", lambda _e: self._fit_weeks())

    def _on_window_resized(self, event: Any) -> None:
        if event.widget is not self.root:
            return
        if self._window_opened:
            self._inside = event.width, event.height
        self.sidebar.arrange(event.width < self._shell_fonts.px(NARROW_WINDOW))
        panel = getattr(self, "doctor_panel", None)
        if panel is not None and panel.winfo_manager() not in ("", "grid" if self._panel_fits_beside(event.width) else "place"):
            self._show_doctor_panel(True)          # 改放旁邊，或改蓋在月曆上

    # ── 分頁 ─────────────────────────────────────────────────────────
    def _page_padding(self, title: str) -> tuple[int, int, int, int]:
        edge = 0 if title in (_HOME_PAGE, "門診動態") else self._shell_fonts.px(_GUTTER - _PAGE_EDGE)
        return edge, edge, edge, 0

    def _register_lazy_tab(self, title: str, builder: Callable[[Any], Any]) -> None:
        frame = ttk.Frame(self.notebook, padding=self._page_padding(title))
        hint = ttk.Label(frame, text="首次開啟時載入中...", style="LazyHint.TLabel")
        hint.pack(expand=True, pady=20)
        self.notebook.add(frame, text=title)
        self.lazy_tabs[title] = {"frame": frame, "builder": builder, "built": False}

    def _ensure_lazy_tab_initialized(self, title: str) -> bool:
        """回傳 True 表示本次呼叫剛完成建置（首次開啟該分頁）。"""
        tab_info = self.lazy_tabs.get(title)
        if not tab_info or tab_info["built"]:
            return False
        frame = tab_info["frame"]
        for child in frame.winfo_children():
            child.destroy()
        tab_info["builder"](frame)
        tab_info["built"] = True
        return True

    def _prepare_pages(self) -> None:
        """視窗打開過以後，沒有人在用電腦、熱鍵也沒在跑時，一次先建好一頁。

        還縮在工作列時先建沒有用：那時畫不出真正大小的圖，打開時一樣要等（2026-12-28 量過）。"""
        waiting = [title for title in PREPARED_PAGES if title in self.lazy_tabs and not self.lazy_tabs[title]["built"]
                   and (title != "縮寫速寫" or getattr(self, "_abbrev_config_cache", None) is not None)]      # 清單確實讀到了才先建，不會把預設的當成使用者的
        if not waiting or getattr(self, "_shutting_down", False):
            return
        if self._window_opened and get_idle_duration() >= PREPARE_AFTER_IDLE_SEC and not getattr(self, "_subsystem_running", False):
            try:
                self._ensure_lazy_tab_initialized(waiting[0])
            except Exception:  # noqa: BLE001 — 沒先建好也沒關係，使用者打開時會再建一次
                logging.warning("[分頁] 先建立「%s」失敗", waiting[0], exc_info=True)
                return
        self.root.after(_PREPARE_NEXT_MS, self._prepare_pages)

    def _open_page(self, title: str) -> None:
        for tab in self.notebook.tabs():
            if self.notebook.tab(tab, "text") == title:
                if title == getattr(self, "_shown_page", ""):
                    self._back_to_this_week()           # 已經在這一頁：再點一次就回本週
                self.notebook.select(tab)
                return

    def _on_tab_changed(self, _event: Any) -> None:
        try:
            title = self.notebook.tab(self.notebook.select(), "text")
        except tk.TclError:
            return
        start = time.perf_counter()
        self.sidebar.nav.select(title)
        built = self._ensure_lazy_tab_initialized(title)
        self._show_header_for(title)
        if built:                                          # 每台電腦有多快，看記錄檔就知道，不必到診間量
            self.root.after_idle(lambda: logging.info("[速度] 第一次打開「%s」%d 毫秒", title, (time.perf_counter() - start) * 1000))
        self._back_to_this_week()
        self._remember_letters(title, self._page_title.nametowidget(self.notebook.select()), built)

    def _remember_letters(self, name: str, page: tk.Misc, built: bool) -> None:
        """這一頁用到哪些字，記下來下次開程式先準備（`glyph_warmup`）。內容都出來以後再看，每頁一次就好。

        `built`：剛建好，使用者還沒打過字；文字框裡的範本只在這時候看。"""
        if name in self._letters_kept:
            return
        self._letters_kept.add(name)
        home = name == _HOME_PAGE
        given = glyph_warmup.seen(page, ready_made=True) if built else {}

        def look() -> None:
            if getattr(self, "_shutting_down", False) or not page.winfo_ismapped() and not home:
                self._letters_kept.discard(name)            # 已經換頁了，下次打開再記
                return
            others = [tab for tab in map(self.root.nametowidget, self.notebook.tabs()) if tab is not page] if home else []
            self._letters.keep(name, glyph_warmup.together(given, glyph_warmup.seen(self.root if home else page, others)))
        self.root.after(LETTERS_HOME_MS if home else LETTERS_PAGE_MS, look)

    def _back_to_this_week(self) -> None:
        if self.week_choice.start:
            self._show_weeks(0)

    def _show_header_for(self, title: str) -> None:
        department = "" if title != _HOME_PAGE or self.shown_department == HOME else f"　{self.shown_department}"
        self._page_title.configure(text=title + department)
        self._shown_page = title
        if title == _HOME_PAGE:
            gap = self._shell_fonts.px(12)
            self.refresh_button.pack(side="right")
            self._data_time.pack(side="right", padx=gap)
            self.week_choice.pack(side="left", padx=(self._shell_fonts.px(18), 0))
            self._show_data_time()
            self._show_doctor_panel(bool(self._picked_doctor))
        else:
            self._show_doctor_panel(False)
            self.refresh_button.pack_forget()
            self._data_time.pack_forget()
            self.week_choice.pack_forget()

    def _fit_weeks(self) -> None:
        """五顆按鈕都要看得到：放不下時按鈕寫短，再不行右邊的更新時間也寫短。

        程式開著過週末，月曆換週時按鈕上的日期也要跟著換（`refresh_all_calendars`）。"""
        right = self.refresh_button.winfo_reqwidth() + self._shell_fonts.px(12) * 2 + self._shell_fonts.px(18) + 4
        room = self._page_title.master.winfo_width() - self._page_title.winfo_reqwidth() - right
        first = self._data_words.split("　")[0].split("，")[-1]        # 「19:30 更新」；再短就只有「19:30」。顏色不變
        words = (self._data_words, first, first.split(" ")[0])
        measure = tkfont.Font(font=self._data_time.cget("font")).measure
        used = self.week_choice.fit([room - measure(w) for w in words], *first_week(date.today()))
        self._data_time.configure(text=words[used])

    # ── 資料時間 ─────────────────────────────────────────────────────
    def _seen_at(self, doctor: dict) -> float:
        times = getattr(self, "_live_data_times", {})
        return max(times.get(str(doctor["doc_no"]), 0), times.get(doctor["name"], 0))

    def _stale_doctors(self) -> set[str]:
        """人數不是最近查到的醫師：這次開程式還沒查到，或太久沒有更新成功。"""
        limit = time.time() - STALE_AFTER_SEC
        return {d["name"] for d in self.doctors_list if self._seen_at(d) < limit}

    def _note_refresh(self, doctor: str, complete: bool, missing: tuple[str, ...] | None = None) -> None:
        """記下這位醫師這一輪有沒有完整查到；`doctor` 是代號或姓名，`missing` 是沒有回答的院區。"""
        if missing is not None:
            self._missing_places[doctor] = missing
        if complete and not missing:
            self._refresh_misses.pop(doctor, None)
        else:
            self._refresh_misses.setdefault(doctor, 0)

    def _doctors_to_retry(self) -> list[dict]:
        """沒有完整查到的醫師（常是某個分院暫時連不上）。每人再查三次，之後等下一輪全部更新；
        本院沒回答時整位都是舊的人數，不能等三小時：之後每半小時再查一次。"""
        again = []
        for doctor in self.doctors_list:
            for key in (str(doctor["doc_no"]), doctor["name"]):
                if key not in self._refresh_misses:
                    continue
                self._refresh_misses[key] += 1
                extra = self._refresh_misses[key] - RETRY_AT_MOST
                if extra <= 0 or extra % RETRY_SLOWLY_EVERY == 0 and "main" in self._missing_places.get(key, ()):
                    again.append(doctor)
                    break
        return again

    def _data_seen_at(self, doctor: str) -> str:
        """這位醫師的人數幾點查到的；還是舊資料時回空字串。"""
        seen = max((self._seen_at(d) for d in self.doctors_list if d["name"] == doctor), default=0)
        return "" if doctor in self._stale_doctors() or not seen else time.strftime("%H:%M", time.localtime(seen))

    def _saved_data_times(self) -> dict[str, float]:
        """上次開程式時，每位醫師的人數是幾點查到的。"""
        if self._last_times is None:
            try:
                self._last_times = {k: float(v) for k, v in merged(get_conf_path(_TIMES), dict).read().items()}
            except (OSError, TypeError, ValueError):
                self._last_times = {}
        return self._last_times

    def _old_data_words(self) -> str:
        """「12/27 17:40 的人數，更新中」：最舊的那一位。有一位不知道就不寫時間。"""
        saved = self._saved_data_times()
        seen = [max(saved.get(str(d["doc_no"]), 0), saved.get(d["name"], 0)) for d in self.doctors_list]
        if not seen or not min(seen):
            return "還是上次的人數，更新中"
        when = time.localtime(min(seen))
        day = "" if when[:3] == time.localtime()[:3] else f"{when.tm_mon}/{when.tm_mday} "
        return f"{day}{time.strftime('%H:%M', when)} 的人數，更新中"

    def _after_refresh(self, *_args: Any) -> None:
        live = getattr(self, "_live_data_times", None)
        if live:
            merged(get_conf_path(_TIMES), dict).put({**self._saved_data_times(), **live})
        self._show_data_time()
        self._schedule_refresh()        # 更新失敗的醫師沒有新資料進來，也要重畫成舊資料的樣子

    def _show_data_time(self) -> None:
        """寫最早查到的那一位的時間：說「19:30 更新」就表示每一位都不比 19:30 舊。"""
        stale = self._stale_doctors()
        old = [d["name"] for d in self.doctors_list if d["name"] in stale]
        fresh = [self._seen_at(d) for d in self.doctors_list if d["name"] not in stale]
        text = time.strftime("%H:%M 更新", time.localtime(min(fresh))) if fresh else ""
        if old and not fresh:
            text = self._old_data_words()
        elif old:
            text += f"　{'、'.join(old) if len(old) <= 3 else f'{len(old)} 位醫師'}還是舊資料"
        missing = self._unanswered_places()
        if missing:
            text += f"　{'、'.join(missing)}這次查不到"
        self._write_data_time(text, theme.NEAR.ink if old or missing else theme.MUTED)

    def _unanswered_places(self) -> list[str]:
        """這一輪沒有回答的院區；月曆上那裡的人數是上次的，寫成淡色。"""
        codes = {code for doctor in self.doctors_list for key in (str(doctor["doc_no"]), doctor["name"])
                 for code in self._missing_places.get(key, ())}
        if codes and not self.show_external_clinics.get():
            codes &= {"main"}
        return ["本院" if code == "main" else _EXT_BRANCH_DISPLAY_SUFFIX[code].strip("()")
                for code in ("main", *_EXT_BRANCH_DISPLAY_SUFFIX) if code in codes]

    def _show_progress(self, done: int, total: int) -> None:
        """更新時寫在按鈕旁邊，按了「立即更新」就看得到做到哪裡；結束後換回更新時間。"""
        self._write_data_time(f"更新中 {done}/{total}", theme.MUTED)

    def _write_data_time(self, words: str, ink: str) -> None:
        self._data_words = words
        self._data_time.configure(text=words, foreground=ink)
        self._fit_weeks()

    def _panel_fits_beside(self, width: int) -> bool:
        return width >= self._shell_fonts.px(PANEL_BESIDE)

    def _show_doctor_panel(self, shown: bool) -> None:
        """寬的視窗把月曆縮窄、放在旁邊；窄的直接蓋在右邊，不再壓縮月曆。"""
        panel = getattr(self, "doctor_panel", None)
        if panel is None:
            return
        panel.grid_forget()
        panel.place_forget()
        if not shown:
            return
        fonts = self._shell_fonts
        if self._panel_fits_beside(self.root.winfo_width()):
            panel.grid(row=1, column=1, sticky="ns", padx=(0, fonts.px(8)))
        else:
            panel.place(in_=self.notebook, relx=1.0, rely=0, relheight=1.0, anchor="ne")
            panel.tkraise()

    # ── 熱鍵狀態 ─────────────────────────────────────────────────────
    def _note_message(self, *_args: Any) -> None:
        if words := hotkey_status.message(self.status_text.get()):
            self._said = (words, time.monotonic())

    def _refresh_hotkey_state(self) -> None:
        """由 `process_ui_queue` 每輪呼叫；內容沒變就不重畫。"""
        note = self.hotkey_display_note.get()
        broken = "失敗" in self.hotkey_text.get()
        self.sidebar.show_hotkeys(hotkey_status.describe(
            loading=not self._heavy_modules_ready,
            failed=note if note.startswith("熱鍵註冊失敗") else "熱鍵模組載入失敗" if broken else "",
            retrying=self._heavy_modules_ready and getattr(self, "_hotkey_register_retry_count", 0) <= 5,
            disabled=note.partition("(")[2].partition(")")[0] if note.startswith("HIS 熱鍵停用") else "",
            said=self._said,
            running=(self._subsystem_current_hotkey or "") if self._subsystem_running else ""))

    # ── 院內系統捷徑 ─────────────────────────────────────────────────
    def _launch_program(self, path: str) -> None:
        self._show_launch_error(open_local_program(path))

    def _launch_browser(self, url: str) -> None:
        self._show_launch_error(open_url(url))

    #: 上下兩列、左右兩組用同一個間距，高度才會對齊（使用者 2026-07-31）
    _LINK_BTN_PADY = 0

    class _Row:
        """捷徑的一列，從第 `first` 欄放起。左右兩組共用一個 grid，每一欄都一樣寬、排滿整列，
        上下左右才會對齊（使用者 2026-08-04、2026-12-23）。"""

        def __init__(self, box: tk.Misc, row: int, first: int) -> None:
            self.box, self.row, self.first = box, row, first
            self._buttons: list[ttk.Button] = []

        def add(self, text: str, command: Callable[[], Any], padx: int, pady: int) -> ttk.Button:
            btn = ttk.Button(self.box, text=text, style="Tall.Link.TButton", command=command, cursor="hand2")
            column = self.first + len(self._buttons)
            btn.grid(row=self.row, column=column, padx=padx, pady=pady, sticky="ew")
            self.box.grid_columnconfigure(column, weight=1, uniform="links")
            self._buttons.append(btn)
            return btn

        def winfo_children(self) -> list[ttk.Button]:
            return list(self._buttons)

    @staticmethod
    def _build_links_grid(links_frame: tk.Misc) -> tuple[Any, Any, Any, Any]:
        """（本機列1, 本機列2, 網頁列1, 網頁列2）。本機程式在左、網頁在右，中間一條線。"""
        line = len(LOCAL_PROGRAMS[0])
        tk.Frame(links_frame, background=theme.LINE, width=1).grid(row=0, column=line, rowspan=2, sticky="ns", padx=8, pady=3)
        row = ShellMixin._Row
        return row(links_frame, 0, 0), row(links_frame, 1, 0), row(links_frame, 0, line + 1), row(links_frame, 1, line + 1)

    def _populate_link_buttons(self, local_row1: Any, local_row2: Any, web_row1: Any, web_row2: Any) -> None:
        for row, programs in zip((local_row1, local_row2), LOCAL_PROGRAMS, strict=True):
            for text, path in programs:
                row.add(text, lambda p=path: self._launch_program(p), padx=0, pady=self._LINK_BTN_PADY)
        for row, pages in zip((web_row1, web_row2), WEB_PAGES, strict=True):
            for text, url in pages:
                row.add(text, lambda u=url: self._launch_browser(u), padx=0, pady=self._LINK_BTN_PADY)
