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
from datetime import date
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common import doctor_directory, doctor_lists, his_orders, updater as _updater_mod
from cmuh_common.clock_status import CLOCK_ERR_DISABLED, _clock_error
from cmuh_common.paths import get_settings_dir
from cmuh_common.settings_defaults import F8_QUICK_TEXT_DEFAULT
from cmuh_common.reg52_parse import parse_appt_item_for_alert
from cmuh_common.threshold_policy import Slot, slot_of, suggested_limits
from cmuh_common.ui_layout import SaveBar, ScrollArea, card, row, section
from cmuh_common.ui_messages import UiClockStatusMessage, put_ui_message
from cmuh_common.version import CURRENT_VERSION
from main_window.alert_settings import AlertTable, MailList
from main_window.doctor_finder import DoctorFinder
from main_window.order_menu import OrderList
from main_window.whats_new import NEWS

GENERAL, ORDERS, DOCTORS, ALERTS, CHECKS, LOG, ABOUT = "一般", "F4 醫令", "醫師名單", "止掛提醒", "系統檢查", "系統日誌", "版本與更新"

#: 存檔時會一起寫入的主視窗變數
NOBODY = "不標"                 # 「我是哪一位」沒有選
_SAVED_VARIABLES = ("quick_text_f8_var", "ui_font_scale_var")


def _value(var: tk.Variable) -> object:
    """變數目前的值；數字欄打到一半（空白、'1.'）時回原來的文字，不可以出錯。"""
    try:
        return var.get()
    except tk.TclError:
        return str(var._tk.globalgetvar(str(var)))       # type: ignore[attr-defined]


class SettingsPageMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    my_name: str = ""           # 「我是哪一位」；空的是不標

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _doctor_data_lock: Any
        _remember_letters: Any
        alert_email_recipients: list
        all_doctors_data: dict[str, Any]
        doctors_list: list
        shown_department: str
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

        def _add_doctor(self) -> None: ...
        def _blackout_now(self) -> None: ...
        def _check_audit_health_ui(self) -> None: ...
        def _create_log_tab(self, parent: Any) -> None: ...
        def _delete_doctor(self) -> None: ...
        def _show_kept_diagnoses(self) -> None: ...
        def _sort_doctors_treeview(self) -> None: ...
        def _fit_doctors(self) -> None: ...
        def _on_watchdog_toggle(self) -> None: ...
        def _recalibrate_his_canary(self) -> None: ...
        def _refresh_canary_status(self) -> None: ...
        def _remember_out_of_hospital(self) -> None: ...
        def _saved_alerts(self) -> dict[str, dict[str, object]]: ...
        def _submit_update_check(self, manual: bool) -> None: ...
        def _trigger_refresh(self, is_manual: bool = ..., target_doctors: Any = ...) -> None: ...
        def ensure_settings_promo_loaded(self) -> None: ...
        def open_restore_defaults_dialog(self) -> None: ...
        def refresh_doctors_treeview(self) -> None: ...
        def save_all_settings(self) -> None: ...
        def setup_hotkeys(self) -> Any: ...
        def shutdown_app(self) -> None: ...
        def update_clock_status_from_web(self) -> None: ...

    def _create_settings_tab(self, settings_tab: tk.Misc) -> None:
        # 靠左，緊接著主選單：放中間的話，眼睛要跳過一大片空白才看到分類（使用者 2026-12-23）
        settings_tab.grid_columnconfigure(1, weight=1)
        settings_tab.grid_rowconfigure(0, weight=1)
        builders = {GENERAL: self._build_general_settings, ORDERS: self._build_order_settings, DOCTORS: self._build_doctor_settings,
                    ALERTS: self._build_alert_settings, CHECKS: self._build_check_settings,
                    LOG: self._create_log_tab, ABOUT: self._build_about_settings}
        menu = ttk.Frame(settings_tab)
        menu.grid(row=0, column=0, sticky="n", padx=(0, 28))
        self._settings_category = tk.StringVar(self.root, GENERAL)
        for title in builders:
            ttk.Radiobutton(menu, text=title, value=title, variable=self._settings_category, width=11, cursor="hand2",
                            style="Side.TRadiobutton", command=self._show_settings_category).pack(fill="x", pady=1)

        self._settings_area = ScrollArea(settings_tab)
        self._settings_area.grid(row=0, column=1, sticky="nsew")
        self._settings_frames = {title: ttk.Frame(settings_tab if title == LOG else self._settings_area.body) for title in builders}
        self._settings_unbuilt = builders

        self._prepare_settings_fields()
        self._create_settings_footer(settings_tab)
        self._fill_alerts()
        self._show_settings_category()
        self._settings_baseline = self._settings_values()
        self._settings_check_id: str | None = None
        self._watch_settings_fields()

    # ── 分類 ─────────────────────────────────────────────────────────
    def _show_settings_category(self) -> None:
        title = self._settings_category.get()
        for other, frame in self._settings_frames.items():
            if other != title:
                frame.grid_remove() if other == LOG else frame.pack_forget()
        frame = self._settings_frames[title]
        build = self._settings_unbuilt.pop(title, None)
        if build is not None:
            build(frame)
            self._settings_area.follow_wheel(frame)
        self._place_settings_footer()
        if title == LOG:                    # 日誌自己會捲
            self._settings_area.grid_remove()
            frame.grid(row=0, column=1, sticky="nsew")
            return
        self._settings_area.grid()
        frame.pack(fill="both", expand=True)
        self._settings_area.to_top()
        if title == ALERTS:
            self.alert_table.refresh()
        self._remember_letters(f"設定／{title}", frame, False)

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
        self.new_doctor_code_var, self.new_doctor_name_var = tk.StringVar(self.root), tk.StringVar(self.root)

        self._doctors_box = ttk.Frame(self._settings_frames[DOCTORS])
        tree = self.doctors_tree = ttk.Treeview(self._doctors_box, columns=("doc_no", "name"), show="headings", height=10)
        for column, title, width in (("doc_no", "醫師代號", 150), ("name", "醫師姓名", 200)):
            tree.heading(column, text=title, anchor="w")
            tree.column(column, width=width, anchor="w")
        tree.bind("<MouseWheel>", self._settings_area.wheel)
        tree.bind("<Delete>", lambda _e: self._delete_doctor())
        tree.pack(fill="x")
        self.refresh_doctors_treeview()
        self._my_name_box = ttk.Combobox(self._settings_frames[DOCTORS], state="readonly", width=14, postcommand=self._list_names)
        self._my_name_box.set(self.my_name or NOBODY)
        self._my_name_box.bind("<<ComboboxSelected>>", lambda _e: self._my_name_chosen())
        self._doctor_lists = doctor_lists.load()            # 已存檔的；下面兩個是畫面上的
        self._department, self._other_lists = self._doctor_lists.department, dict(self._doctor_lists.others)

        self.order_list = OrderList(self._settings_frames[ORDERS], self._settings_edited, lambda: self._settings_area.follow_wheel(self.order_list))
        self.order_list.set(his_orders.load(self.threshold_settings))

        frame = self._settings_frames[ALERTS]
        self.alert_table = AlertTable(
            frame, lambda: [doctor["name"] for doctor in self.doctors_list], self._weekly_clinics,
            lambda name: suggested_limits(name, self.threshold_settings), self._look_up_doctor, self._settings_edited,
            lambda: self._settings_area.follow_wheel(self.alert_table))
        self.alert_mails = MailList(frame, self._settings_edited, lambda: self._settings_area.follow_wheel(self.alert_mails))

    def _fill_alerts(self) -> None:
        self.alert_table.set(self._saved_alerts())
        self.alert_mails.set(self.alert_email_recipients)

    def _doctor_named(self, name: str) -> dict | None:
        return next((doctor for doctor in self.doctors_list if doctor["name"] == name), None)

    def _weekly_clinics(self, name: str) -> dict[Slot, int]:
        """這位醫師目前查得到的診次，和最近一診的人數。"""
        doctor, found = self._doctor_named(name), {}
        if doctor is None:
            return {}
        with self._doctor_data_lock:
            data = self.all_doctors_data.get(str(doctor["doc_no"])) or self.all_doctors_data.get(name)
            days = sorted((day, list(items)) for day, items in data.items() if isinstance(day, date) and day >= date.today()
                          and isinstance(items, (list, tuple))) if isinstance(data, dict) else []
        for day, items in days:
            for item in items:
                parsed = parse_appt_item_for_alert(item)
                if parsed and slot_of(f"{day.weekday()}{parsed[0]}"):
                    found.setdefault((day.weekday(), parsed[0]), parsed[1])
        return found

    def _look_up_doctor(self, name: str) -> None:
        doctor = self._doctor_named(name)
        if doctor is not None:
            self._trigger_refresh(False, [doctor])

    def _clinics_updated(self) -> None:
        """門診人數有更新；止掛提醒開著的話，診次和人數跟著更新。"""
        if hasattr(self, "alert_table") and self.alert_table.winfo_ismapped():
            self.alert_table.refresh()

    def _settings_values(self) -> dict[str, Any]:
        """畫面上目前的值，用來判斷有沒有修改。"""
        tree = self.doctors_tree
        return {
            "variables": {name: _value(getattr(self, name)) for name in _SAVED_VARIABLES},
            "residents": {key: entry["name_var"].get() for key, entry in self.r_doctor_entries.items()},
            "alerts": self.alert_table.value(),
            "doctors": [tuple(str(v) for v in tree.item(i, "values")) for i in tree.get_children()],
            "mails": self.alert_mails.value(),
            "orders": self.order_list.value(),
            "department": self._department,
            "mine": self._my_name(),
            "other_departments": {name: list(rows) for name, rows in self._other_lists.items()},
        }

    def _watch_settings_fields(self) -> None:
        for var in (*(getattr(self, name) for name in _SAVED_VARIABLES),
                    *(entry["name_var"] for entry in self.r_doctor_entries.values())):
            var.trace_add("write", lambda *_a: self._settings_edited())

    def _settings_edited(self) -> None:
        """欄位有變動。連續變動只比對一次；分頁還沒開過時不做事。"""
        if getattr(self, "_settings_baseline", None) is not None and self._settings_check_id is None:
            self._settings_check_id = self.root.after_idle(self._show_settings_changes)

    def _show_settings_changes(self) -> None:
        self._settings_check_id = None
        changed = self._settings_values() != self._settings_baseline
        self._saving.show(changed)
        self._place_settings_footer()
        self.sidebar.nav.mark("設定", changed)

    def _settings_saved(self) -> None:
        """畫面和設定檔已經一致（存檔成功或重新讀檔之後）。"""
        if getattr(self, "_settings_baseline", None) is not None:
            self._settings_baseline = self._settings_values()
            self._show_settings_changes()
            self._show_department()

    def _discard_settings_changes(self) -> None:
        before = self._settings_baseline
        for name, value in before["variables"].items():
            getattr(self, name).set(value)
        for key, value in before["residents"].items():
            self.r_doctor_entries[key]["name_var"].set(value)
        self.alert_table.set(before["alerts"])
        self.doctors_tree.delete(*self.doctors_tree.get_children())
        for values in before["doctors"]:
            self.doctors_tree.insert("", "end", values=values)
        self._fit_doctors()
        self._department, self._other_lists = before["department"], dict(self._doctor_lists.others)
        self._show_department()
        self._my_name_box.set(before["mine"] or NOBODY)
        self.alert_mails.set(before["mails"])
        self.order_list.set(before["orders"])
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
        line = ttk.Separator(parent)
        line.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        footer = ttk.Frame(parent)
        footer.grid(row=2, column=1, sticky="ew", pady=(10, 4))
        self._saving = SaveBar(footer, self.save_all_settings, self._discard_settings_changes)
        self._saving.pack(fill="x")
        restore = ttk.Button(parent, text="還原預設設定…", style="Link.TButton", command=self.open_restore_defaults_dialog)
        restore.grid(row=2, column=0, sticky="w", pady=(10, 4))
        self._settings_footer = (line, footer, restore)

    def _place_settings_footer(self) -> None:
        """只能看、或按了馬上生效的分類不放儲存列；別處有修改還沒儲存時一定看得到。"""
        shown = self._saving.changed or self._settings_category.get() not in (LOG, CHECKS, ABOUT)
        for part in self._settings_footer:
            part.grid() if shown else part.grid_remove()

    # ── 各分類的內容 ─────────────────────────────────────────────────
    def _build_general_settings(self, page: ttk.Frame) -> None:
        section(page, "使用環境", first=True)
        box = card(page)
        ttk.Checkbutton(row(box, "院外模式", "停用 HIS 熱鍵，門診動態（F7）照常。馬上生效，下次啟動也會維持。"),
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

    def _build_order_settings(self, page: ttk.Frame) -> None:
        section(page, "F4 選單的醫令", "按 F4 會跳出這份清單，勾選後依照由上到下的順序輸入。前九項可以按數字鍵勾選。", first=True)
        self.order_list.pack(anchor="w")

    def _out_of_hospital_changed(self) -> None:
        self.val_out_of_hospital = self.out_of_hospital_var.get()
        logging.info("切換至 [%s]", "醫院外模式" if self.val_out_of_hospital else "院內模式")
        self.setup_hotkeys()
        self._remember_out_of_hospital()
        if self.val_out_of_hospital:
            self.status_text.set("狀態: 院外模式 (HIS 熱鍵停用，F7 門診動態可用)")
            # 打卡燈號設為灰色表示停用（disabled → 不觸發自動重試）
            put_ui_message(self.ui_queue, UiClockStatusMessage(status_data=_clock_error("院外模式停用", CLOCK_ERR_DISABLED)))
        else:
            self.status_text.set("狀態: 院內模式")
            self.update_clock_status_from_web()

    def _build_doctor_settings(self, page: ttk.Frame) -> None:
        section(page, "總覽顯示哪一科", "選一科，那一科的醫師會全部帶進下面的名單。每一科改過的名單都會記住，換回來就還原。", first=True)
        line = ttk.Frame(page)
        line.pack(fill="x")
        self._group_box = ttk.Combobox(line, state="readonly", width=24, values=[title for title, _names in doctor_directory.GROUPS])
        self._department_box = ttk.Combobox(line, state="readonly", width=30, height=20)
        for box, chosen in ((self._group_box, self._group_chosen), (self._department_box, self._department_chosen)):
            box.pack(side="left", padx=(0, 12))
            box.bind("<<ComboboxSelected>>", lambda _e, chosen=chosen: chosen())
        ttk.Button(line, text="重新帶入整科", command=self._whole_department).pack(side="left")
        self._department_note = ttk.Label(page, style="Note.TLabel", padding=0)
        self._department_note.pack(anchor="w", pady=(8, 0))
        if not self._doctor_lists.readable:
            for box in (self._group_box, self._department_box):
                box.configure(state="disabled")
        self._show_department()

        section(page, "門診醫師", "總覽會查這些醫師的掛號人數。可以自己加減，別科的醫師也能加；按住 Ctrl 或 Shift 可以一次選多位，再按 Delete 刪除。")
        finder = self.doctor_finder = DoctorFinder(page, self._take_doctor, lambda: [code for code, _name in self._doctor_rows()])
        finder.pack(fill="x")
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(8, 10))
        ttk.Label(line, text="查不到的，自己填", padding=0).pack(side="left", padx=(0, 12))
        for text, var, width in (("代號", self.new_doctor_code_var, 9), ("姓名", self.new_doctor_name_var, 11)):
            ttk.Label(line, text=text, padding=0).pack(side="left", padx=(0, 6))
            ttk.Entry(line, textvariable=var, width=width).pack(side="left", padx=(0, 12))
        ttk.Button(line, text="新增", command=self._add_doctor).pack(side="left")
        ttk.Button(line, text="刪除選取的醫師", command=self._delete_doctor).pack(side="right")
        self._doctors_box.pack(fill="x")

        section(page, "我是哪一位", "總覽裡，這位醫師的名字下面會有一條線，自己的診比較好找。大家共用的電腦選「不標」就好。")
        self._my_name_box.pack(anchor="w")

        section(page, "住院醫師", "值班表上的 R1–R4 會換成這裡的姓名。")
        line = ttk.Frame(page)
        line.pack(fill="x")
        for column, (key, entry) in enumerate(self.r_doctor_entries.items()):
            ttk.Label(line, text=key, padding=0).grid(row=0, column=column * 2, padx=(0 if column == 0 else 18, 6))
            ttk.Entry(line, textvariable=entry["name_var"], width=9).grid(row=0, column=column * 2 + 1, sticky="ew")
            line.columnconfigure(column * 2 + 1, weight=1)

    def _my_name(self) -> str:
        chosen = self._my_name_box.get()
        return "" if chosen == NOBODY else chosen

    def _my_name_chosen(self) -> None:
        self._my_name_box.selection_clear()
        self._settings_edited()

    def _list_names(self) -> None:
        """選單照醫師名單；選過的那一位不在這一科的名單裡也留著。"""
        names = dict.fromkeys(name for _code, name in self._doctor_rows())
        self._my_name_box.configure(values=[NOBODY, *names, *([mine] if (mine := self._my_name()) and mine not in names else [])])

    # ── 換科別 ───────────────────────────────────────────────────────
    def _doctor_rows(self) -> list[tuple[str, str]]:
        """名單目前的（代號, 姓名）。"""
        tree = self.doctors_tree
        return [(str(tree.set(item, "doc_no")), str(tree.set(item, "name"))) for item in tree.get_children()]

    def _show_doctor_rows(self, rows: list[tuple[str, str]]) -> None:
        self.doctors_tree.delete(*self.doctors_tree.get_children())
        for values in rows:
            self.doctors_tree.insert("", "end", values=values)
        self._sort_doctors_treeview()

    def _show_department(self) -> None:
        """選單和說明跟上目前的科別；這一頁還沒畫過就不必。"""
        if not hasattr(self, "_department_box"):
            return
        group = doctor_directory.group_of(self._department)
        self._group_box.set(group)
        self._department_box.configure(values=dict(doctor_directory.GROUPS).get(group, ()))
        self._department_box.set(self._department)
        names = {name for _code, name in self._doctor_rows()}
        paused = [name for name in self.alert_table.value() if name not in names]
        if not self._doctor_lists.readable:
            self._department_note.configure(text="科別設定檔暫時讀不到，這次不能換科。請重新啟動主程式。")
            return
        self._department_note.configure(text=f"現在是 {self._department}，{len(names)} 位醫師。" + ("按「儲存」後總覽才會換。" if self._department != self.shown_department else "") + (
            f"\n{'、'.join(paused)}不在這份名單裡，止掛提醒會暫停，換回來就恢復。" if paused else ""))

    def _group_chosen(self) -> None:
        """換了分類：右邊改列這一類的科別，等使用者選。"""
        self._group_box.selection_clear()
        self._department_box.configure(values=dict(doctor_directory.GROUPS)[self._group_box.get()])
        self._department_box.set("選科別…")

    def _department_chosen(self) -> None:
        self._department_box.selection_clear()
        chosen = self._department_box.get()
        if chosen == self._department:
            return
        rows = self._doctor_rows()
        if {code for code, _name in rows} != {doctor.code for doctor in doctor_directory.of(self._department)}:
            self._other_lists[self._department] = rows          # 改過的才記；沒改過的下次帶最新的整科名單
        self._department = chosen
        kept = self._other_lists.pop(chosen, None)                  # 自己刪到空的也照樣還原，不會又長出整科
        self._show_doctor_rows([(one.code, one.name) for one in doctor_directory.of(chosen)] if kept is None else kept)
        self._show_department()
        self._settings_edited()

    def _whole_department(self) -> None:
        """把這一科門診表上的醫師全部放回名單；自己加的留著。"""
        rows = self._doctor_rows()
        have = {doctor_directory.clean_code(code) for code, _name in rows}
        self._show_doctor_rows(rows + [(one.code, one.name) for one in doctor_directory.of(self._department) if one.code not in have])
        self._show_department()
        self._settings_edited()

    def _take_doctor(self, code: str, name: str) -> None:
        self._show_doctor_rows([*self._doctor_rows(), (code, name)])
        self._show_department()
        self._settings_edited()

    def _build_alert_settings(self, page: ttk.Frame) -> None:
        # 按儲存才生效：背景提醒讀的是存檔成功後才更新的名單（2026-08-08 外審）
        section(page, "達到幾人時提醒", "空白的不提醒；格子後面是最近一診目前的人數，到了會變紅。", first=True)
        self.alert_table.pack(fill="x")
        ttk.Label(page, text="半夜 0–8 點只寄信、不跳視窗。每台電腦各自設定，同一位醫師只要一台提醒就好，才不會重複寄信。",
                  style="Note.TLabel", padding=0).pack(anchor="w", pady=(8, 0))
        section(page, "寄信通知", "達到人數時寄給這些人。")
        self.alert_mails.pack(fill="x")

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
        ttk.Checkbutton(row(card(page), "監看會診查詢和打卡程式", "每 30 秒檢查一次，卡住就自動關掉重開。馬上生效。"),
                        style="Switch.TCheckbutton", variable=self.watchdog_enabled_var,
                        command=self._on_watchdog_toggle).pack()

    def _build_canary_settings(self, page: tk.Misc) -> None:
        section(page, "HIS 改版偵測", "HIS 改版時會寄信通知止掛提醒的收件人，不會擋住自動寫入。", first=True)
        # 按了才去找 HIS 視窗，開分頁時不等它
        self._canary_status_var = tk.StringVar(self.root, "按「重新整理」查看")
        box = card(page)
        ttk.Button(row(box, "目前狀態", self._canary_status_var), text="重新整理", command=self._refresh_canary_status).pack()
        ttk.Button(row(box, "把目前的 HIS 當成正常版本", "確認新版的欄位和選單都對了再按，之後就不會再通知。"),
                   text="新版沒問題", command=self._recalibrate_his_canary).pack()
        ttk.Label(page, text="F1–F11 有異常時，請先不要用那個熱鍵，並通知開發者。", style="Note.TLabel",
                  padding=0).pack(anchor="w", pady=(8, 0))

        # 開機與每日 07:20 會自動檢查，有異常會寄信
        self._audit_health_var = tk.StringVar(self.root, "開機時和每天 07:20 會自動檢查有沒有遺失或損壞。")
        section(page, "操作紀錄")
        ttk.Button(row(card(page), "自動輸入的紀錄", self._audit_health_var), text="檢查紀錄",
                   command=self._check_audit_health_ui).pack()

        section(page, "F6 先勾好的診斷碼")
        ttk.Button(row(card(page), "您留下還是取消", "只在這台電腦記代碼和次數，沒有病人資料，也不會上傳。"), text="看次數",
                   command=self._show_kept_diagnoses).pack()

    def _build_about_settings(self, page: ttk.Frame) -> None:
        section(page, "版本", first=True)
        ttk.Button(row(card(page), "皮膚科主程式", CURRENT_VERSION), text="檢查更新",
                   command=lambda: self._submit_update_check(True)).pack()
        section(page, "最近改了什麼")
        for line in NEWS[:6]:
            ttk.Label(page, text=line, padding=(0, 0, 0, 6)).pack(anchor="w")
        self.promo_img_url = (f"https://github.com/{_updater_mod.GITHUB_OWNER}"
                              "/CMUH_repository/blob/main/IMG_6975.JPG?raw=true")
        self.promo_img_path = os.path.join(get_settings_dir(), "promo_poster.jpg")
        self.promo_frame = ttk.Frame(page)
        self.promo_frame.pack(anchor="w", pady=(20, 0))
        self.promo_placeholder_label = ttk.Label(self.promo_frame, text="", style="Note.TLabel", padding=0)
        self.promo_placeholder_label.pack()
        self.root.after(150, self.ensure_settings_promo_loaded)
