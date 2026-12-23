"""設定分頁的畫面：左邊選分類，右邊一次只畫一類，下面固定是儲存列。

存檔、還原預設和醫師名單的處理在 `settings_tab.py`。存檔會讀所有分類的欄位，所以變數、醫師清單、
收件人清單在開啟分頁時就全部建好；其餘文字和按鈕等點到那一類才畫（整頁一次畫完要 0.6 秒以上）。

新增一個會存檔的欄位時：變數放進 `_prepare_settings_fields` 或 `_SAVED_VARIABLES`，
「有修改還沒儲存」和「捨棄修改」就會一起涵蓋。
"""
from __future__ import annotations

import logging
import os
import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common import ui_theme as theme, updater as _updater_mod
from cmuh_common.clock_status import CLOCK_ERR_DISABLED, _clock_error
from cmuh_common.paths import get_settings_dir
from cmuh_common.settings_defaults import F8_QUICK_TEXT_DEFAULT
from cmuh_common.threshold_policy import DEFAULT_THRESHOLDS
from cmuh_common.ui_layout import FORM_WIDTH, ScrollArea, card, centered, row, section
from cmuh_common.ui_messages import UiClockStatusMessage, put_ui_message
from cmuh_common.version import CURRENT_VERSION
from dxcodes import specialty

GENERAL, DOCTORS, ALERTS, CODES, CHECKS, ABOUT = "一般", "醫師名單", "止掛提醒", "診斷碼", "系統檢查", "版本與更新"

#: 可以設定止掛提醒的醫師：開關變數、姓名、診次。診次的鍵就是設定檔裡的名稱。
#: 沈冠宇只有三晚有預設人數，其餘留空（使用者 2026-08-05）；開關預設都關，要提醒的那台自己勾。
_ALERT_DOCTORS = (
    ("alert_shen_enabled", "沈冠宇", ("shen_mon_morning", "shen_mon_afternoon", "shen_wed_afternoon", "shen_wed_night")),
    ("alert_chen_enabled", "陳駿升", ("chen_mon_afternoon", "chen_tue_night", "chen_thu_morning", "chen_thu_afternoon")),
    ("alert_huang_enabled", "黃建仁", ("huang_wed_morning",)),
    ("alert_hsieh_enabled", "謝佳陵", ("hsieh_thu_morning", "hsieh_thu_night", "hsieh_fri_afternoon", "hsieh_sat_morning")),
)
_DAYS = {"mon": "週一", "tue": "週二", "wed": "週三", "thu": "週四", "fri": "週五", "sat": "週六"}
_SESSIONS = {"morning": "上午", "afternoon": "下午", "night": "晚上"}
#: 存檔時會一起寫入的主視窗變數
_SAVED_VARIABLES = ("alert_shen_enabled", "alert_chen_enabled", "alert_huang_enabled", "alert_hsieh_enabled",
                    "out_of_hospital_var", "quick_text_f8_var", "ui_font_scale_var",
                    "diagnosis_specialties_var")


def session_words(key: str) -> str:
    """'shen_wed_night' → '週三晚上'。"""
    _doctor, day, session = key.split("_")
    return _DAYS[day] + _SESSIONS[session]


def _value(var: tk.Variable) -> object:
    """變數目前的值；數字欄打到一半（空白、'1.'）時回原來的文字，不可以出錯。"""
    try:
        return var.get()
    except tk.TclError:
        return str(var._tk.globalgetvar(str(var)))       # type: ignore[attr-defined]


class SettingsPageMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        alert_email_recipients: list
        out_of_hospital_var: tk.BooleanVar
        quick_text_f8_var: tk.StringVar
        r_doctor_map: dict
        root: tk.Tk
        sidebar: Any
        status_text: tk.StringVar
        threshold_settings: dict
        ui_font_scale_var: tk.DoubleVar
        ui_queue: Any
        val_out_of_hospital: bool

        def _add_alert_mail(self) -> None: ...
        def _add_doctor(self) -> None: ...
        def _blackout_now(self) -> None: ...
        def _check_audit_health_ui(self) -> None: ...
        def _del_alert_mail(self) -> None: ...
        def _delete_doctor(self) -> None: ...
        def _on_watchdog_toggle(self) -> None: ...
        def _recalibrate_his_canary(self) -> None: ...
        def _refresh_canary_status(self) -> None: ...
        def _submit_update_check(self, manual: bool) -> None: ...
        def ensure_settings_promo_loaded(self) -> None: ...
        def open_restore_defaults_dialog(self) -> None: ...
        def refresh_doctors_treeview(self) -> None: ...
        def save_all_settings(self) -> None: ...
        def setup_hotkeys(self) -> Any: ...
        def shutdown_app(self) -> None: ...
        def update_clock_status_from_web(self) -> None: ...

    def _create_settings_tab(self, settings_tab: tk.Misc) -> None:
        settings_tab = centered(settings_tab, FORM_WIDTH + 170)
        settings_tab.grid_columnconfigure(1, weight=1)
        settings_tab.grid_rowconfigure(0, weight=1)
        builders = {GENERAL: self._build_general_settings, DOCTORS: self._build_doctor_settings,
                    ALERTS: self._build_alert_settings, CODES: self._build_code_settings, CHECKS: self._build_check_settings,
                    ABOUT: self._build_about_settings}
        menu = ttk.Frame(settings_tab)
        menu.grid(row=0, column=0, sticky="n", padx=(0, 28))
        self._settings_category = tk.StringVar(self.root, GENERAL)
        for title in builders:
            ttk.Radiobutton(menu, text=title, value=title, variable=self._settings_category, width=11, cursor="hand2",
                            style="Side.TRadiobutton", command=self._show_settings_category).pack(fill="x", pady=1)

        self._settings_area = ScrollArea(settings_tab)
        self._settings_area.grid(row=0, column=1, sticky="nsew")
        self._settings_frames = {title: ttk.Frame(self._settings_area.body) for title in builders}
        self._settings_unbuilt = builders

        self._prepare_settings_fields()
        self._create_settings_footer(settings_tab)
        self._show_settings_category()
        self._settings_baseline = self._settings_values()
        self._settings_check_id: str | None = None
        self._watch_settings_fields()

    # ── 分類 ─────────────────────────────────────────────────────────
    def _show_settings_category(self) -> None:
        title = self._settings_category.get()
        for other, frame in self._settings_frames.items():
            if other != title:
                frame.pack_forget()
        frame = self._settings_frames[title]
        build = self._settings_unbuilt.pop(title, None)
        if build is not None:
            build(frame)
            self._settings_area.follow_wheel(frame)
        frame.pack(fill="both", expand=True)
        self._settings_area.to_top()

    def _open_settings_category(self, title: str) -> None:
        """切到指定分類；分頁還沒開過時不做事。"""
        if hasattr(self, "_settings_category"):
            self._settings_category.set(title)
            self._show_settings_category()

    # ── 會存檔的欄位 ─────────────────────────────────────────────────
    def _prepare_settings_fields(self) -> None:
        """存檔要讀的東西全部先建好，不論使用者有沒有點過那一類。"""
        self.r_doctor_entries = {
            key: {"name_var": tk.StringVar(self.root, self.r_doctor_map.get(key, {}).get("name", ""))}
            for key in ("R1", "R2", "R3", "R4")}
        self.threshold_entries, self.threshold_labels = {}, {}
        for _switch, name, keys in _ALERT_DOCTORS:
            for key in keys:
                value = self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, ""))
                self.threshold_entries[key] = tk.StringVar(self.root, value)
                self.threshold_labels[key] = f"[{name}] {session_words(key)}"
        #: 勾選的科別用頓號連成一串：一個變數就能和其他欄位一樣判斷有沒有修改、捨棄修改
        self.diagnosis_specialties_var = tk.StringVar(self.root, "、".join(specialty.clean(self.threshold_settings.get("diagnosis_specialties"))))
        self.new_doctor_code_var, self.new_doctor_name_var = tk.StringVar(self.root), tk.StringVar(self.root)

        self._doctors_box = ttk.Frame(self._settings_frames[DOCTORS])
        tree = self.doctors_tree = ttk.Treeview(self._doctors_box, columns=("doc_no", "name"), show="headings", height=10)
        for column, title, width in (("doc_no", "醫師代號", 150), ("name", "醫師姓名", 200)):
            tree.heading(column, text=title, anchor="w")
            tree.column(column, width=width, anchor="w")
        bar = ttk.Scrollbar(self._doctors_box, orient="vertical", command=tree.yview)

        def scrolled(top: float, bottom: float) -> None:
            """捲軸疊在清單右邊（清單才會和下面的按鈕切齊），放得下就收起來。"""
            bar.set(top, bottom)
            if float(top) <= 0 and float(bottom) >= 1:
                bar.place_forget()
            else:
                bar.place(relx=1.0, x=-1, y=1, relheight=1.0, height=-2, anchor="ne")

        tree.configure(yscrollcommand=scrolled)
        tree.pack(fill="x")
        self.refresh_doctors_treeview()

        self._mail_box = ttk.Frame(self._settings_frames[ALERTS])
        self.alert_mail_listbox = tk.Listbox(self._mail_box, height=3, width=44)
        self.alert_mail_listbox.pack(fill="x")
        for address in self.alert_email_recipients:
            self.alert_mail_listbox.insert("end", address)

    def _settings_values(self) -> dict[str, Any]:
        """畫面上目前的值，用來判斷有沒有修改。"""
        tree = self.doctors_tree
        return {
            "variables": {name: _value(getattr(self, name)) for name in _SAVED_VARIABLES},
            "residents": {key: entry["name_var"].get() for key, entry in self.r_doctor_entries.items()},
            "thresholds": {key: var.get() for key, var in self.threshold_entries.items()},
            "doctors": [tuple(str(v) for v in tree.item(i, "values")) for i in tree.get_children()],
            "mails": list(self.alert_mail_listbox.get(0, "end")),
        }

    def _watch_settings_fields(self) -> None:
        for var in (*(getattr(self, name) for name in _SAVED_VARIABLES), *self.threshold_entries.values(),
                    *(entry["name_var"] for entry in self.r_doctor_entries.values())):
            var.trace_add("write", lambda *_a: self._settings_edited())

    def _settings_edited(self) -> None:
        """欄位有變動。連續變動只比對一次；分頁還沒開過時不做事。"""
        if getattr(self, "_settings_baseline", None) is not None and self._settings_check_id is None:
            self._settings_check_id = self.root.after_idle(self._show_settings_changes)

    def _show_settings_changes(self) -> None:
        self._settings_check_id = None
        changed = self._settings_values() != self._settings_baseline
        self._settings_note.configure(text="有修改還沒儲存" if changed else "")
        self._discard_button.state(["!disabled" if changed else "disabled"])
        self.sidebar.nav.mark("設定", changed)

    def _settings_saved(self) -> None:
        """畫面和設定檔已經一致（存檔成功或重新讀檔之後）。"""
        if getattr(self, "_settings_baseline", None) is not None:
            self._settings_baseline = self._settings_values()
            self._show_settings_changes()

    def _discard_settings_changes(self) -> None:
        before = self._settings_baseline
        outside = self.out_of_hospital_var.get()
        for name, value in before["variables"].items():
            getattr(self, name).set(value)
        for key, value in before["residents"].items():
            self.r_doctor_entries[key]["name_var"].set(value)
        for key, value in before["thresholds"].items():
            self.threshold_entries[key].set(value)
        self.doctors_tree.delete(*self.doctors_tree.get_children())
        for values in before["doctors"]:
            self.doctors_tree.insert("", "end", values=values)
        self.alert_mail_listbox.delete(0, "end")
        self.alert_mail_listbox.insert("end", *before["mails"])
        if self.out_of_hospital_var.get() != outside:
            self._out_of_hospital_changed()
        self._show_settings_changes()

    def _close_window(self) -> None:
        """使用者按視窗的關閉鈕：設定有修改時先問。"""
        if getattr(self, "_settings_baseline", None) is not None and self._settings_values() != self._settings_baseline:
            answer = messagebox.askyesnocancel("設定還沒儲存", "設定有修改還沒儲存。要先儲存再關閉嗎？", parent=self.root)
            if answer:
                self.save_all_settings()
            if answer is None or (answer and self._settings_values() != self._settings_baseline):
                return                       # 取消，或這次沒有存成功（原因已經顯示過）
        self.shutdown_app()

    def _create_settings_footer(self, parent: tk.Misc) -> None:
        """儲存列放在欄位正下方，靠左：大螢幕上也不會離內容太遠。"""
        ttk.Separator(parent).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        footer = ttk.Frame(parent)
        footer.grid(row=2, column=1, sticky="ew", pady=(10, 4))
        ttk.Button(footer, text="儲存所有設定", style="Primary.TButton", command=self.save_all_settings).pack(side="left")
        self._discard_button = ttk.Button(footer, text="捨棄修改", command=self._discard_settings_changes, state="disabled")
        self._discard_button.pack(side="left", padx=8)
        self._settings_note = ttk.Label(footer, foreground=theme.NEAR.ink)
        self._settings_note.pack(side="left", padx=8)
        ttk.Button(parent, text="還原預設設定…", style="Link.TButton",
                   command=self.open_restore_defaults_dialog).grid(row=2, column=0, sticky="w", pady=(10, 4))

    # ── 各分類的內容 ─────────────────────────────────────────────────
    def _build_general_settings(self, page: ttk.Frame) -> None:
        section(page, "使用環境", first=True)
        box = card(page)
        ttk.Checkbutton(row(box, "院外模式", "停用 HIS 熱鍵，門診動態（F7）照常。勾選後馬上生效，儲存後下次啟動也會維持。"),
                        style="Switch.TCheckbutton", variable=self.out_of_hospital_var,
                        command=self._out_of_hospital_changed).pack()
        # 螢幕只由這顆按鈕關；自動關螢幕已依使用者要求移除（2026-07-31）
        ttk.Button(row(box, "黑螢幕", "蓋住所有螢幕，動一下滑鼠或按任何鍵就恢復。"),
                   text="立即黑螢幕", command=self._blackout_now).pack()

        section(page, "輸入與顯示")
        box = card(page)
        ttk.Entry(row(box, "F8 快速輸入文字", f"在游標位置輸入這段文字。留空會用預設的 {F8_QUICK_TEXT_DEFAULT}。"),
                  textvariable=self.quick_text_f8_var, width=24).pack()
        ttk.Spinbox(row(box, "字體大小", "0.85 到 1.45 倍。儲存後，重新啟動程式才會改變。"),
                    from_=0.85, to=1.45, increment=0.05, width=6, format="%.2f",
                    textvariable=self.ui_font_scale_var).pack()

    def _out_of_hospital_changed(self) -> None:
        self.val_out_of_hospital = self.out_of_hospital_var.get()
        logging.info("切換至 [%s]", "醫院外模式" if self.val_out_of_hospital else "院內模式")
        self.setup_hotkeys()
        if self.val_out_of_hospital:
            self.status_text.set("狀態: 院外模式 (HIS 熱鍵停用，F7 門診動態可用)")
            # 打卡燈號設為灰色表示停用（disabled → 不觸發自動重試）
            put_ui_message(self.ui_queue, UiClockStatusMessage(status_data=_clock_error("院外模式停用", CLOCK_ERR_DISABLED)))
        else:
            self.status_text.set("狀態: 院內模式")
            self.update_clock_status_from_web()

    def _build_doctor_settings(self, page: ttk.Frame) -> None:
        section(page, "門診醫師", "月曆會查這些醫師的掛號人數。", first=True)
        self._doctors_box.pack(fill="x")
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(8, 0))
        for text, var, width in (("代號", self.new_doctor_code_var, 9), ("姓名", self.new_doctor_name_var, 11)):
            ttk.Label(line, text=text, padding=0).pack(side="left", padx=(0, 6))
            ttk.Entry(line, textvariable=var, width=width).pack(side="left", padx=(0, 12))
        ttk.Button(line, text="新增", command=self._add_doctor).pack(side="left")
        ttk.Button(line, text="刪除選取的醫師", command=self._delete_doctor).pack(side="right")

        section(page, "住院醫師", "值班表上的 R1–R4 會換成這裡的姓名。")
        line = ttk.Frame(page)
        line.pack(fill="x")
        for column, (key, entry) in enumerate(self.r_doctor_entries.items()):
            ttk.Label(line, text=key, padding=0).grid(row=0, column=column * 2, padx=(0 if column == 0 else 18, 6))
            ttk.Entry(line, textvariable=entry["name_var"], width=9).grid(row=0, column=column * 2 + 1, sticky="ew")
            line.columnconfigure(column * 2 + 1, weight=1)

    def _build_alert_settings(self, page: ttk.Frame) -> None:
        # 勾選只是修改，按儲存才生效：背景提醒讀的是存檔成功後才更新的快照（2026-08-08 外審）
        section(page, "達到幾人時提醒", "打開要提醒的醫師，填上人數；沒填的診次不提醒。半夜 0–8 點只寄信、不跳視窗。", first=True)
        table = card(page)
        for line, (switch, name, keys) in enumerate(_ALERT_DOCTORS):
            if line:
                tk.Frame(table, background=theme.HAIRLINE, height=1).grid(row=line * 2 - 1, column=0, columnspan=9, sticky="ew")
            ttk.Checkbutton(table, text=f"  {name}", style="Switch.TCheckbutton", variable=getattr(self, switch)).grid(
                row=line * 2, column=0, sticky="w", pady=8)
            for place, key in enumerate(keys):
                ttk.Label(table, text=session_words(key), style="Note.TLabel", padding=0).grid(
                    row=line * 2, column=1 + place * 2, sticky="e", padx=(0, 6))
                ttk.Entry(table, textvariable=self.threshold_entries[key], width=5).grid(
                    row=line * 2, column=2 + place * 2, sticky="e")
        for column in range(1, 9, 2):
            table.columnconfigure(column, weight=1)

        section(page, "寄信通知", "達到人數時，用這台電腦的 Outlook 寄給下面的人；沒有收件人就只跳 Windows 通知。")
        self._mail_box.pack(fill="x")
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(8, 0))
        self.alert_mail_entry = ttk.Entry(line, width=30)
        self.alert_mail_entry.pack(side="left", padx=(0, 12))
        ttk.Button(line, text="新增", command=self._add_alert_mail).pack(side="left")
        ttk.Button(line, text="刪除選取的收件人", command=self._del_alert_mail).pack(side="right")

    def _build_code_settings(self, page: ttk.Frame) -> None:
        section(page, "病歷縮寫要認哪幾科", "「帶入診斷碼」讀病歷時用。只影響縮寫，完整的病名每一科都認。\n"
                "同一個縮寫有好幾種意思時會全部列出來，由您自己選，皮膚科的排在前面。", first=True)
        box = card(page)
        grid = ttk.Frame(box)
        grid.pack(fill="x", pady=8)
        var, ticks = self.diagnosis_specialties_var, {}

        def ticked() -> None:
            var.set("、".join(name for name in specialty.NAMES if ticks[name].get()))

        def follow(*_args: str) -> None:                # 捨棄修改、還原預設時跟著變
            names = var.get().split("、")
            for name, tick in ticks.items():
                if tick.get() != (name in names):
                    tick.set(name in names)

        for n, name in enumerate(specialty.NAMES):
            ticks[name] = tk.BooleanVar(self.root, name in var.get().split("、"))
            ttk.Checkbutton(grid, text=name, variable=ticks[name], command=ticked, width=14).grid(row=n // 3, column=n % 3, sticky="w", pady=4, padx=(0, 12))
        var.trace_add("write", follow)
        ttk.Label(page, text="「通用」是各科都會寫的，例如 DM、HTN、CKD。", style="Note.TLabel", padding=0).pack(anchor="w", pady=(8, 0))

    def _build_check_settings(self, page: ttk.Frame) -> None:
        self._build_canary_settings(page)

        # 預設關閉：沒用過會診查詢、打卡的電腦不會被它打擾
        try:
            from cmuh_common.watchdog_core import load_config
            enabled = bool(load_config().get("master_enabled", False))
        except Exception:
            enabled = False
        self.watchdog_enabled_var = tk.BooleanVar(self.root, enabled)
        section(page, "背景監看")
        ttk.Checkbutton(row(card(page), "監看會診查詢和打卡程式", "每 30 秒檢查一次，卡住就自動關掉重開。馬上生效，不用按儲存。"),
                        style="Switch.TCheckbutton", variable=self.watchdog_enabled_var,
                        command=self._on_watchdog_toggle).pack()

    def _build_canary_settings(self, page: tk.Misc) -> None:
        section(page, "HIS 改版偵測", "HIS 改版時會寄信通知止掛提醒的收件人，不會擋住自動寫入。", first=True)
        # 按了才去找 HIS 視窗，開分頁時不等它
        self._canary_status_var = tk.StringVar(self.root, "HIS 寫入契約：按「重新整理」查詢")
        box = card(page)
        ttk.Button(row(box, "目前狀態", self._canary_status_var), text="重新整理", command=self._refresh_canary_status).pack()
        ttk.Button(row(box, "把目前的 HIS 當成正常版本", "確認新版沒問題後再按，之後就不會再通知。"),
                   text="重新校正", command=self._recalibrate_his_canary).pack()
        ttk.Label(page, text="F1–F11 有異常時，請先不要用那個熱鍵，並通知開發者。", style="Note.TLabel",
                  padding=0).pack(anchor="w", pady=(8, 0))

        # 開機與每日 07:20 會自動檢查，有異常會寄信
        self._audit_health_var = tk.StringVar(self.root, "開機時和每天 07:20 會自動檢查有沒有遺失或損壞。")
        section(page, "操作紀錄")
        ttk.Button(row(card(page), "稽核帳本", self._audit_health_var), text="檢查稽核帳本",
                   command=self._check_audit_health_ui).pack()

    def _build_about_settings(self, page: ttk.Frame) -> None:
        section(page, "版本", first=True)
        ttk.Button(row(card(page), "皮膚科主程式", CURRENT_VERSION), text="檢查更新",
                   command=lambda: self._submit_update_check(True)).pack()
        self.promo_img_url = (f"https://github.com/{_updater_mod.GITHUB_OWNER}"
                              "/CMUH_repository/blob/main/IMG_6975.JPG?raw=true")
        self.promo_img_path = os.path.join(get_settings_dir(), "promo_poster.jpg")
        self.promo_frame = ttk.Frame(page)
        self.promo_frame.pack(anchor="w", pady=(20, 0))
        self.promo_placeholder_label = ttk.Label(self.promo_frame, text="圖片載入中...", style="Note.TLabel", padding=0)
        self.promo_placeholder_label.pack()
        self.root.after(150, self.ensure_settings_promo_loaded)
