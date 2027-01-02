# -*- coding: utf-8 -*-
"""主視窗的「設定」分頁：存檔、還原預設、醫師名單，以及 HIS 改版檢查的狀態與重新校準。畫面在 `settings_page.py`。

存檔（`save_all_settings`）的規矩：
  * 啟動時讀不到的設定檔，畫面上是預設值，這時一律拒絕存檔，免得蓋掉真正的設定；
  * 先檢查每個欄位，再把所有檔案一起寫入；中途失敗要說清楚哪些檔已經變了；
  * 全部寫成功之後，才更新記憶體裡的設定，背景工作不會用到沒存成功的值。

加一個設定時，`_reload_settings_into_ui` 也要加一行，還原預設之後畫面才會跟著變。
設定檔的讀取與預設值在 `cmuh_common/app_settings.py`、`cmuh_common/settings_defaults.py`。

[2026-12-22] 從主程式搬出（使用者定案：主程式拆小）。
"""
from __future__ import annotations

import logging
import os
import tkinter as tk
from dataclasses import replace
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.app_settings import (
    DEFAULT_DOCTOR_SETTINGS,
    settings_recovery_incomplete as _settings_recovery_incomplete,
    doctors_added_done_write as _doctors_added_done_write,
    doctors_overwrite_done_write as _doctors_overwrite_done_write,
    clear_load_failed as _clear_settings_load_failed,
    settings_load_failed as _settings_load_failed,
    stamp_r_doctor_revision as _stamp_r_doctor_revision,
)
from cmuh_common.atomic_io import (
    atomic_write_json as _atomic_write_json,
    MultiWriteError,
    atomic_write_json_multi as _atomic_write_json_multi,
)
from cmuh_common.bounded_executor import RejectedExecutionError
from cmuh_common.his_audit import (
    audit_health_check,
    _CANARY_HIS_SURFACE,
    _contract_baseline,
    _his_write_verdict_for,
    sample_his_current_fp,
)
from cmuh_common.his_input import _find_hospital_main_window
from cmuh_common.his_window import get_window_text_with_timeout as _his_title_of
from cmuh_common.paths import get_conf_path
from cmuh_common.settings_defaults import (
    SETTINGS_GROUPS,
    F8_QUICK_TEXT_DEFAULT,
    describe as _describe_settings_default,
    group as _settings_group,
    restore_defaults as _restore_settings_defaults,
    undo_restore as _undo_settings_defaults,
)
from cmuh_common import doctor_directory, doctor_lists, his_orders, ui_theme as theme
from cmuh_common.threshold_policy import ALERTS_KEY, alert_doctors, slot_key, slot_of, slot_words, validate_threshold_entry
from main_window.alert_settings import AlertTable, MailList
from main_window.order_menu import OrderList
from main_window.page_dialog import PageDialog

# _appt_dict_ext_branch / _calendar_branch_sort_rank: 抽到 cmuh_common.appt_utils
def _doctor_code_sort_key(doc_no) -> tuple:
    """醫師代號的排序鍵:★數字由小到大★(2026-09-02 使用者)。

    代號有兩種寫法:帶前綴的 `D15728` 與純數字的 `101823`。
    直接用字串排序的話 `D6175` 會排在 `D15645` 後面(字元比大小),
    而使用者要的是「代號由小到大」—— 那指的是數字。
    故取出數字部分當主鍵;取不出數字的(空白/純文字)一律排到最後,
    再以原字串當次鍵讓順序穩定(同數字時不會每次重整就跳動)。
    """
    text = str(doc_no or "").strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        # ★沒有數字的排最後,而不是被當成 0 排到最前面★:那會讓一筆
        #   打錯的代號(或空白)跳到清單頂端,看起來像最小的代號。
        return (1, 0, text.lower())
    return (0, int(digits), text.lower())


class SettingsTabMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _audit_health_var: tk.StringVar
        _canary_status_var: tk.StringVar
        _update_clinic_lights_loop: Any
        alert_mails: MailList
        order_list: OrderList
        alert_table: AlertTable
        doctors_tree: ttk.Treeview
        new_doctor_code_var: tk.StringVar
        new_doctor_name_var: tk.StringVar
        promo_frame: ttk.Frame
        promo_img_path: str
        promo_img_url: str
        promo_placeholder_label: ttk.Label
        r_doctor_entries: dict
        threshold_entries: dict
        threshold_labels: dict
        watchdog_enabled_var: tk.BooleanVar
        alert_chen_enabled: Any
        alert_hsieh_enabled: Any
        alert_huang_enabled: Any
        alert_shen_enabled: Any
        bg_executor: Any
        f_md: int
        f_sm: int
        out_of_hospital_var: Any
        quick_text_f8_var: Any
        refresh_all_calendars: Any
        root: Any
        status_text: Any
        style: Any
        ui_font_scale_var: Any
        ui_queue: Any
        val_out_of_hospital: Any

        _shell_fonts: theme.Fonts
        _department: str
        _doctor_lists: doctor_lists.Lists
        _other_lists: dict[str, doctor_lists.Rows]
        shown_department: str
        my_name: str

        def _department_changed(self) -> None: ...
        def _my_name(self) -> str: ...
        def _doctor_rows(self) -> list[tuple[str, str]]: ...
        def _show_department(self) -> None: ...
        def _take_doctor(self, code: str, name: str) -> None: ...
        def _open_settings_category(self, title: str) -> None: ...
        def _publish_doctor_list(self, *args: Any, **kwargs: Any) -> Any: ...
        def _run_on_ui_thread(self, *args: Any, **kwargs: Any) -> Any: ...
        def _show_notice(self, *args: Any, **kwargs: Any) -> Any: ...
        def _settings_edited(self) -> None: ...
        def _settings_saved(self) -> None: ...
        def _sync_alert_enabled_snapshot(self, *args: Any, **kwargs: Any) -> Any: ...
        def _trigger_refresh(self, *args: Any, **kwargs: Any) -> Any: ...
        def load_doctors_settings(self, *args: Any, **kwargs: Any) -> Any: ...
        def load_r_doctor_settings(self, *args: Any, **kwargs: Any) -> Any: ...
        def load_threshold_settings(self, *args: Any, **kwargs: Any) -> Any: ...
        def setup_hotkeys(self, *args: Any, **kwargs: Any) -> Any: ...
        def update_clock_status_from_web(self, *args: Any, **kwargs: Any) -> Any: ...

    # 1. 儲存 所有設定 (包含 R醫師, 止掛, 醫師列表)
    def save_all_settings(self):
        # [2026-07-26 審查 ★設定永久消失★] 啟動時若設定檔剛好被防毒/備份鎖住,
        # loader 會回【預設值】並載進記憶體(門檻、止掛提醒收件人、醫師清單、F8 文字全部)。
        # 使用者接著在設定頁按一次「儲存」,就把那份預設值原子性地寫回磁碟 ——
        # 真正的設定永久消失,而且整個過程沒有任何徵兆。這是今天這批一路在修的
        # 「讀檔失敗被當成沒有資料,然後被正常寫回覆蓋」,只是換成主程式的設定檔。
        # 寫入咽喉就在這裡:只要本次執行曾經讀不到,一律拒絕存檔並告訴使用者為什麼。
        _failed = _settings_load_failed()
        if _failed:
            logging.error("[設定] 拒絕存檔:本次執行曾讀不到 %s(用的是預設值)", _failed)
            messagebox.showwarning(
                "設定未儲存",
                "偵測到本程式啟動時讀不到下列設定檔(檔案仍在,可能被防毒/備份軟體鎖住):\n"
                f"  {', '.join(sorted(_failed))}\n\n"
                "目前畫面上顯示的是【預設值】,不是您原本的設定。\n"
                "為了避免把您的門檻/收件人/醫師清單覆蓋成預設,這次【沒有存檔】。\n\n"
                "請重新啟動主程式;若重啟後仍然出現此訊息,請把 log 提供給開發者。",
                parent=self.root)
            return
        # ★[2026-08-05 外審第 5 輪 P2-09/P2-10] 門檻要在【寫任何檔案之前】驗完★
        #   驗證若排在後面,前面的 r_doctor_settings.json 已經寫下去了 ——
        #   「拒絕存檔」變成「存了一半」。
        bad_thresholds = []
        validated_thresholds: dict[str, dict[str, int]] = {}
        for name, limits in self.alert_table.value().items():
            validated_thresholds[name] = {}
            for key, text in limits.items():
                value, err = validate_threshold_entry(key, text)
                if err:
                    slot = slot_of(key)
                    bad_thresholds.append(f"  [{name}] {slot_words(slot) if slot else key} {err}")
                else:
                    validated_thresholds[name][key] = value
        if bad_thresholds:
            logging.warning("[設定] 拒絕存檔:門檻欄位不合法 %s", bad_thresholds)
            messagebox.showwarning(
                "設定未儲存",
                "下列止掛門檻欄位不合法,這次【沒有存檔】"
                "(原本的設定都還在):\n\n"
                + "\n".join(bad_thresholds)
                + "\n\n請更正後再按一次儲存。\n"
                  "(留空 = 這個診次不設門檻、不提醒)",
                parent=self.root)
            self._open_settings_category("止掛提醒")
            return
        orders = self.order_list.value()
        wrong = his_orders.problem(orders)
        if wrong:
            messagebox.showwarning("設定未儲存", f"F4 選單的醫令：{wrong}\n這次沒有存檔，請更正後再按一次儲存。", parent=self.root)
            self._open_settings_category("F4 醫令")
            return
        if not self.doctors_tree.get_children():            # 空的名單下次啟動會變回預設，和選的科別對不上
            messagebox.showwarning("設定未儲存", "醫師名單是空的，至少要有一位。\n要整科放回來，請按「重新帶入整科」。", parent=self.root)
            self._open_settings_category("醫師名單")
            return
        try:
            _font_scale = float(self.ui_font_scale_var.get())
        except (tk.TclError, TypeError, ValueError):       # 空白或打到一半
            _font_scale = 0.0
        if not 0.85 <= _font_scale <= 1.45:
            logging.warning("[設定] 拒絕存檔:字體大小不合法")
            messagebox.showwarning(
                "設定未儲存",
                "「字體大小」要填 0.85 到 1.45 的數字，這次沒有存檔。\n請更正後再按一次儲存。",
                parent=self.root)
            self._open_settings_category("一般")
            return
        # ★[2026-08-08 外審] payload 一律建在【副本】上★
        #   舊寫法直接改 `self.r_doctor_map` / `self.threshold_settings`,而
        #   commit 可能失敗 —— 那時 UI 會顯示「一個檔都沒有變更」,背景執行緒
        #   卻已經在用沒存進去的新門檻與新開關。畫面說沒改、行為卻改了,
        #   是最難查的那種不一致。
        _new_r_doctor_map = dict(self.r_doctor_map)
        for r_key, entries in self.r_doctor_entries.items():
            _new_r_doctor_map[r_key] = {
                "name": (entries["name_var"].get() or "").strip()}
        # ★[2026-08-06 外審 P1-07] 三個設定檔改成【兩階段一起 commit】★
        #   舊做法是這裡先寫 r_doctor_settings.json、後面再各寫 threshold_settings
        #   與 doctors.json —— 單檔各自原子,但三檔之間不是:第二/三個寫失敗時第一個
        #   早就生效了,使用者只看到例外,不知道設定卡在「R 醫師已更新、醫師清單還是
        #   舊的」這種半套狀態。現在把 payload 全部備好,最後一起寫(見下方 commit)。
        # 蓋上名單版號：之後這份存檔才會被尊重（見 app_settings 的說明）
        # 型別註記:三個 payload 分別是 dict / dict / list,故值型別為 object。
        _pending_writes: list[tuple[str, object]] = [
            (get_conf_path('r_doctor_settings.json'),
             _stamp_r_doctor_revision(_new_r_doctor_map))]
        _new_thresholds = dict(self.threshold_settings)

        # 上面已經驗過；沒填的診次不存，就不提醒。
        _new_thresholds[ALERTS_KEY] = validated_thresholds
        _new_thresholds['ui_font_scale'] = _font_scale
        font_scale_changed = _font_scale != self.threshold_settings.get('ui_font_scale', 1.0)

        # 快照同步移到 commit 成功之後(見下方)——存檔失敗時不可以讓背景緒
        # 用一份沒存進去的開關。
        _new_thresholds['out_of_hospital_mode'] = self.out_of_hospital_var.get()
        # [2026-07-13 使用者] show_external_clinics / notify_dnd / clinic_night_monitor 設定已移除；
        # 行為固定（外院分院固定顯示、勿擾窗固定 00–08 只不跳彈窗、reg64 固定 00–07 暫停），不再存這幾個鍵。
        # F8 快速輸入文字 — 空字串不存（讓 _load_f8_quick_text 回 default）
        try:
            qt = str(self.quick_text_f8_var.get())
        except Exception:
            qt = F8_QUICK_TEXT_DEFAULT
        _new_thresholds['quick_text_f8'] = qt if qt else F8_QUICK_TEXT_DEFAULT
        _new_thresholds[his_orders.KEY] = his_orders.dump(orders)
        _new_alert_recipients = self.alert_mails.value()
        _new_thresholds['alert_email_recipients'] = list(_new_alert_recipients)

        _pending_writes.append(
            (get_conf_path('threshold_settings.json'), _new_thresholds))

        new_doctors_list = []
        for item_id in self.doctors_tree.get_children():
            item = self.doctors_tree.item(item_id)
            doc_no, name = item['values']
            existing_doctor = next((doc for doc in self.doctors_list if doc['name'] == name), None)
            # [MG-03 2026-07-12] Treeview 對純數字代號回 int → str() 統一;notifications 缺鍵改 .get
            # 兜底(原本下標缺鍵 KeyError 會讓 doctors.json 沒寫成,但 r_doctor/threshold 已寫=半套且無提示)。
            notifications = existing_doctor.get('notifications', False) if existing_doctor else False
            new_doctors_list.append({"name": name, "doc_no": str(doc_no), "notifications": notifications})
        _pending_writes.append((get_conf_path('doctors.json'), new_doctors_list))
        new_lists = self._doctor_lists._replace(department=self._department, others=dict(self._other_lists), mine=self._my_name())
        department_changed = new_lists.department != self._doctor_lists.department
        if new_lists != self._doctor_lists and new_lists.readable:
            _pending_writes.append(doctor_lists.write(new_lists))
        # [2026-12-02 使用者] 醫師清單一次性覆蓋:使用者存過的清單就是答案 → 記號跟
        #   清單同一筆交易寫,之後啟動不會再蓋回預設(外審 PR #39 第 2 輪)。
        _pending_writes.append(_doctors_overwrite_done_write())
        _pending_writes.append(_doctors_added_done_write())

        # ★[2026-08-06 外審 P1-07] 三個檔一起 commit(兩階段:全部寫 tmp → 全部 replace)★
        #   失敗時要【講清楚】哪些生效了,不可以只丟一個例外讓使用者以為全存了。
        #   記憶體與磁碟的同步(self.doctors_list / DOCTORS)與所有副作用都排在
        #   commit 成功【之後】,避免「畫面已套用、磁碟沒存到」。
        # ★[外審第二輪 R2-P2-01] 上次的交易還沒撤銷乾淨就不可以再寫★
        #   在半舊半新的狀態上寫新設定,會把下次重試需要的備份與交易紀錄
        #   永久覆蓋掉 —— 把「還救得回來」變成「救不回來」。
        #   ★出口★:每次載入設定都會再試一次還原,檔案不再被鎖住就自動恢復;
        #   訊息說得出使用者可以怎麼做(而不是只丟一個紅字)。
        _rec = _settings_recovery_incomplete()
        if _rec is not None:
            logging.error("[設定] 拒絕存檔:上次的設定交易尚未撤銷乾淨(%s)",
                          _rec.describe())
            messagebox.showerror(
                "設定未儲存",
                "上次的設定存檔被中止,而且【還沒有還原乾淨】:\n\n"
                f"{_rec.describe()}\n\n"
                "現在存檔會蓋掉還原所需要的備份,所以這次【沒有存】"
                "(畫面上的修改還在,原本的設定也還在)。\n"
                "常見原因:設定檔被防毒/備份軟體鎖住。\n"
                "請關閉可能佔用檔案的程式,然後【重新啟動本程式】"
                "(啟動時會自動再還原一次);若仍持續,請看 log 的 [atomic_io] 訊息。",
                parent=self.root)
            return
        try:
            _atomic_write_json_multi(_pending_writes)
        except MultiWriteError as e:
            logging.error("[設定] 存檔失敗(phase=%s;已生效=%s;未生效=%s)",
                          e.phase, e.written, e.pending, exc_info=True)
            if e.phase == "stage":
                messagebox.showerror(
                    "設定未儲存",
                    "寫入設定檔失敗,這次【一個檔都沒有變更】"
                    "(原本的設定都還在):\n\n"
                    f"{e}\n\n"
                    "常見原因:磁碟空間不足、檔案被防毒/備份軟體鎖住。\n"
                    "請排除後再按一次儲存。",
                    parent=self.root)
            else:
                messagebox.showerror(
                    "設定只存了一部分",
                    "存檔中途失敗,設定目前處於【不一致】狀態:\n\n"
                    "已寫入:\n  "
                    + ("\n  ".join(os.path.basename(p) for p in e.written) or "(無)")
                    + "\n未寫入:\n  "
                    + ("\n  ".join(os.path.basename(p) for p in e.pending) or "(無)")
                    + f"\n\n{e}\n\n"
                    "請排除原因後再按一次儲存,讓三個檔回到一致。",
                    parent=self.root)
            return
        except Exception as e:                       # 非預期例外也不可宣稱已儲存
            logging.error("[設定] 存檔發生非預期錯誤", exc_info=True)
            messagebox.showerror("設定未儲存",
                                 f"寫入設定檔時發生非預期錯誤:\n{e}",
                                 parent=self.root)
            return

        # ★[2026-08-08 外審] 到這一行才算「設定確定生效」★
        #   三個檔都已經 replace 成功。副本現在可以指派回 instance,背景執行緒
        #   讀的快照也在這時才同步 —— 上面任何一條 return 都代表磁碟沒改完,
        #   那些路徑不可以留下任何已套用的新值。
        self.r_doctor_map = _new_r_doctor_map
        self.threshold_settings = _new_thresholds
        self.alert_email_recipients = _new_alert_recipients
        self.alert_table.set(validated_thresholds)
        self._sync_alert_enabled_snapshot()
        self.doctors_list = new_doctors_list
        self._doctor_lists, self.shown_department, self.my_name = new_lists, new_lists.department, new_lists.mine

        # [2026-07-04] 設定變更後立即讓門診監測套用新的「半夜監測」設定：取消可能仍
        # 停在 07:00 的排程、立刻重跑一次（否則在 00–07 點重新開啟時要等到 07:00）。
        try:
            if getattr(self, "clinic_loop_id", None) is not None:
                self.root.after_cancel(self.clinic_loop_id)
                self.clinic_loop_id = None
            if hasattr(self, "_update_clinic_lights_loop"):
                self.clinic_loop_id = self.root.after(1000, self._update_clinic_lights_loop)
        except Exception:
            logging.debug("設定變更後重啟門診監測迴圈失敗", exc_info=True)

        self._settings_saved()
        self._show_notice("設定已儲存", "字體大小要重新啟動主程式才會改變。" if font_scale_changed else "")
        self._publish_doctor_list()
        if department_changed:
            self._department_changed()
        self.refresh_all_calendars()
        self._trigger_refresh(is_manual=True)

    def _remember_out_of_hospital(self) -> None:
        """院外模式撥了就存，只動這一項；其他還沒儲存的修改不會跟著寫進去。"""
        changed = {**self.threshold_settings, "out_of_hospital_mode": bool(self.out_of_hospital_var.get())}
        try:
            if _settings_load_failed() or _settings_recovery_incomplete() is not None:
                raise OSError("設定檔暫時不能寫")
            _atomic_write_json(get_conf_path("threshold_settings.json"), changed)
        except OSError:
            logging.warning("[設定] 院外模式沒有存起來", exc_info=True)
            self._show_notice("院外模式已切換", "但是沒有存起來，下次啟動會變回原來的。", "warn")
            return
        self.threshold_settings = changed

    def _on_watchdog_toggle(self):
        """切換 watchdog master_enabled 並寫回 settings/watchdog_config.json。"""
        try:
            from cmuh_common.watchdog_core import (
                load_config as _wd_load,
                CONFIG_PATH as _wd_cfg_path, config_load_failed,
            )
            new_val = bool(self.watchdog_enabled_var.get())
            cfg = _wd_load()
            if config_load_failed():            # 讀到的是預設值，寫回去會蓋掉原來的
                raise OSError("監看的設定檔現在讀不到")
            cfg["master_enabled"] = new_val
            _atomic_write_json(str(_wd_cfg_path), cfg, indent=2)
            state = "啟用" if new_val else "停用"
            logging.info("[watchdog] master_enabled 改為 %s (由設定 UI 切換)", new_val)
            self.status_text.set(
                f"狀態: watchdog 已{state}（下次 30s 內生效；不需重啟主程式）")
        except Exception as e:
            logging.error("watchdog 切換失敗: %s", e, exc_info=True)
            messagebox.showerror("沒有改成功", "監看的開關沒有存起來，請再按一次。")

    # ── 契約金絲雀（院方改版偵測）設定區塊 ──────────────────────────────────
    def _canary_status_text_now(self) -> str:
        """[codex] 即時採樣算 HIS 寫入契約顯示文字(自足,不讀全域→顯示永不 stale)。
        找不到主視窗＝尚未偵測(誠實);找到就用當下 title 現算裁決。"""
        try:
            hwnd = _find_hospital_main_window()
        except Exception:
            hwnd = 0
        if not hwnd:
            return "找不到 HIS 主視窗，開啟後再按「重新整理」"
        verdict = _his_write_verdict_for(_his_title_of(hwnd))
        return {"ok": "和確認過的版本一樣，正常。", "drift": "HIS 改版了。請先核對欄位和選單，確認沒問題再按下面的「新版沒問題」。",
                "uncalibrated": "還沒有記下正常的版本。"}.get(verdict.status, "看不出 HIS 的版本，請稍後再按一次。")

    def _check_audit_health_ui(self) -> None:
        """設定頁按鈕:背景跑健康檢查(同步檔案 IO 不可在 UI 緒),完成後主緒更新顯示。"""
        if hasattr(self, "_audit_health_var"):
            self._audit_health_var.set("檢查中…")

        def _bg():
            snap = audit_health_check(notify=False)   # 手動檢查只顯示,不重複寄信
            mark = {"ok": "✅", "warn": "⚠", "error": "❌"}.get(snap["level"], "?")
            text = f"{mark} {snap['summary']}"
            try:
                self.root.after(0, lambda: self._audit_health_var.set(text))
            except Exception:
                logging.debug("[audit-health] UI 更新失敗", exc_info=True)

        # [codex P3] BoundedThreadPoolExecutor 滿載時不是 raise,而是回一個【已失敗的
        # Future】—— 只包 try/except 永遠接不到,UI 會永遠卡在「檢查中…」。用 done
        # callback 檢查 future 例外,失敗時把狀態改回可再試。
        def _on_done(fut):
            try:
                exc = fut.exception()
            except Exception:
                exc = None
            if exc is not None:
                logging.debug("[audit-health] 檢查任務未執行:%s", exc)
                try:
                    self.root.after(0, lambda: self._audit_health_var.set(
                        "系統忙碌，這次沒有檢查，請稍後再按。"))
                except Exception:
                    pass

        try:
            self.bg_executor.submit(_bg).add_done_callback(_on_done)
        except Exception:
            logging.debug("[audit-health] 檢查任務提交失敗", exc_info=True)
            self._audit_health_var.set("這次沒有檢查，請再按一次。")

    def _refresh_canary_status(self) -> None:
        """即時採樣並更新顯示（自足,找不到視窗顯示「尚未偵測」,永不 stale）。"""
        if hasattr(self, "_canary_status_var"):
            self._canary_status_var.set(self._canary_status_text_now())

    def _recalibrate_his_canary(self) -> None:
        """重新校正 HIS 寫入契約：把現況版本記為新基線（醫師確認新版無誤後）。

        [codex P1] 自足即時採樣:用當下找到的 hwnd 取 title 當場算指紋,不讀全域
        _his_current_fp(避免拿到被並行呼叫覆寫/清空的過期值)。"""
        try:
            hwnd = _find_hospital_main_window()
        except Exception:
            logging.debug("[金絲雀] 校正前找視窗失敗", exc_info=True)
            hwnd = 0
        fp = sample_his_current_fp(_his_title_of(hwnd)) if hwnd else None
        if not isinstance(fp, dict) or not fp.get("title_version"):
            messagebox.showwarning(
                "沒有記下來",
                "找不到 HIS 主視窗，或標題上沒有版本號。\n"
                "請先確認「西醫門診醫師作業」主程式已開啟，再試一次。")
            return
        ver = fp["title_version"]
        if not messagebox.askyesno(
                "HIS 新版沒問題嗎？",
                f"目前的 HIS 版本是 {ver}。\n\n"
                "請先確認這一版的欄位和選單都和以前一樣，再按「是」。\n"
                "按了以後，這個版本就不會再提醒。"):
            return
        try:
            saved = _contract_baseline().set(_CANARY_HIS_SURFACE, fp,
                                             note=f"UI 校正 v{ver}")
        except Exception:
            logging.exception("[金絲雀] 重新校正失敗")
            messagebox.showerror("沒有記下來", "檔案寫不進去，請再按一次；還是不行請找維護的人。")
            return
        if not saved:
            # [codex] 基線檔為較新版本 schema → 拒絕覆寫(防降版毀損),不可誤報成功
            messagebox.showerror(
                "沒有記下來",
                "這台電腦的紀錄是更新版的程式寫的。\n請先把主程式更新到最新版，再按一次。")
            return
        if hasattr(self, "_canary_status_var"):
            self._canary_status_var.set(self._canary_status_text_now())
        messagebox.showinfo("記下來了", f"HIS {ver} 記為正常的版本，之後不會再提醒。")

    # ─── 還原預設設定 ────────────────────────────────────────────────────
    # [2026-07-27 使用者] 「新增一個返回預設設定功能(可以直接載入設定頁面預設的設定,
    # 如原本預設醫師代號/原本預設止掛提醒email等等)」。
    # 擴充規約:群組清單來自 cmuh_common.settings_defaults.SETTINGS_GROUPS —— 之後新增
    # 設定檔只要在那邊加一個 SettingsGroup,這個對話框會自動長出那一項,不必改 UI。
    def open_restore_defaults_dialog(self):
        """選要還原哪幾組。都不先勾：按錯「還原」時不會整份設定被換掉。"""
        win = PageDialog(self.root, self._shell_fonts, "還原預設")
        body, buttons = win._page("要把哪幾組設定改回內建的？", "會直接存檔，不用再按「儲存」。原本的設定會先另存一份，做完還可以按「復原」。")
        px = self._shell_fonts.px
        picked = {}

        def count() -> None:
            wanted = sum(var.get() for var in picked.values())
            restore.configure(text=f"還原 {wanted} 組" if wanted else "還原", state="normal" if wanted else "disabled")

        for g in SETTINGS_GROUPS:
            picked[g.key] = tk.BooleanVar(win, value=False)
            ttk.Checkbutton(body, text=g.label, variable=picked[g.key], command=count).pack(anchor="w", pady=(px(14), 0))
            ttk.Label(body, text=_describe_settings_default(g.key), style="Note.TLabel", padding=0, justify="left",
                      wraplength=px(430)).pack(anchor="w", padx=(px(26), 0), pady=(px(2), 0))

        def go() -> None:
            keys = [key for key, var in picked.items() if var.get()]
            win.destroy()
            self._restore_settings_defaults(keys)

        restore, _cancel = win._buttons(buttons, ("還原", go, "Primary.TButton"), ("取消", win.destroy, ""))
        count()
        win._appear(self.root)
        win.grab_set()

    def _restore_settings_defaults(self, keys):
        """執行還原 → 重載記憶體 → 更新畫面。失敗只回報,不讓例外炸掉 UI。"""
        # ★[外審 deep R1-3] 還原預設也會寫到同一批交易目標★
        #   它是單檔寫入,原本完全繞過存檔閘門:未撤銷的交易還在時去覆蓋那些檔,
        #   之後的復原會把剛寫進去的預設值再撤銷掉,而 UI 已經回報「已還原」——
        #   一個假的成功。所以在★寫任何檔案之前★問同一道閘門。
        _rec = _settings_recovery_incomplete()
        if _rec is not None:
            logging.error("[設定] 拒絕還原預設:上次的設定交易尚未撤銷乾淨(%s)",
                          _rec.describe())
            messagebox.showerror(
                "沒有還原",
                "上次的設定存檔被中止,而且【還沒有還原乾淨】:\n\n"
                f"{_rec.describe()}\n\n"
                "現在寫入設定檔會蓋掉還原所需要的備份,而且稍後的自動還原會把"
                "剛寫進去的預設值再撤銷掉(等於一個假的成功),所以這次"
                "【什麼都沒有做】。\n"
                "請關閉可能佔用檔案的程式,然後【重新啟動本程式】"
                "(啟動時會自動再還原一次)。",
                parent=self.root)
            return
        report = _restore_settings_defaults(keys, conf_path=get_conf_path)
        for key, _fn in report.restored:
            # 成功寫入之後才解除「本次執行讀不到 → 拒絕存檔」的保護:使用者是明確
            # 要求覆蓋、而且原檔已備份,再擋著只會讓他重置完卻不能按儲存。
            try:
                _clear_settings_load_failed(_settings_group(key).filename)
            except Exception:
                logging.debug("[設定] 解除拒絕存檔保護失敗 key=%s", key, exc_info=True)
        before = getattr(self, "_doctor_lists", None)       # 名單還原成預設時會跟著回到皮膚科，另一個檔案也會改
        try:
            self._reload_settings_into_ui()
        except Exception:
            logging.error("[設定] 還原後更新畫面失敗", exc_info=True)
            messagebox.showwarning(
                "已還原,但畫面未更新",
                "設定檔已還原成預設,但畫面重整失敗。請重新啟動主程式。",
                parent=self.root)
            return
        after = getattr(self, "_doctor_lists", None)
        lines = [f"「{_settings_group(k).label}」已改回內建的。" for k, _ in report.restored]
        lines += [f"「{_settings_group(k).label}」沒有還原：{why}" for k, why in report.failures]
        self._show_notice(
            "已還原預設設定" if report.ok else "有些設定沒有還原",
            "\n".join(lines),
            level="info" if report.ok else "warn",
            auto_close_ms=20_000 if report.ok else None,
            action=("復原", lambda: self._undo_settings_restore(report, before, after)) if report.backups and report.restored else None)

    def _undo_settings_restore(self, report, before: doctor_lists.Lists | None = None, after: doctor_lists.Lists | None = None) -> None:
        """把剛才還原預設換掉的設定放回來。`before`、`after`：還原前後「目前是哪一科、其他科的名單」。"""
        if _settings_recovery_incomplete() is not None:         # 同上：上次的存檔還沒撤銷乾淨，先不要再寫
            self._show_notice("沒有復原", "上次的設定還沒整理好。請重新啟動主程式，再到 settings 資料夾找 .before-reset 的備份。",
                              level="warn", auto_close_ms=None)
            return
        failures = []
        back = before if before != after and "doctors" in {key for key, _name in report.restored} else None
        if back and after and self._doctor_lists[:2] != after[:2]:                      # 還原後又換過科：名單和科別要一起放回去，缺一個就會對不上
            report = replace(report, backups=[one for one in report.backups if one[0] != "doctors"])
            failures, back = [("doctors", "還原之後又改過，所以沒有動")], None
        failures += _undo_settings_defaults(report, conf_path=get_conf_path)
        if back and "doctors" not in {key for key, _why in failures}:
            self._doctor_lists = self._doctor_lists._replace(department=back.department, others=dict(back.others))     # 「我是哪一位」留現在的
            self._department = self.shown_department = back.department
            self._other_lists = dict(back.others)
            try:
                _atomic_write_json_multi([doctor_lists.write(self._doctor_lists)])
            except Exception as error:
                logging.error("[設定] 復原科別失敗：%s", type(error).__name__)
                failures.append(("doctors", "回來了，但「目前是哪一科」存不進去，請到「醫師名單」按儲存"))
        self._reload_settings_into_ui()
        self._show_notice(
            "有些設定沒有復原" if failures else "已復原原本的設定",
            "\n".join(f"「{_settings_group(k).label}」{why}。" for k, why in failures),
            level="warn" if failures else "info", auto_close_ms=None if failures else 4000)

    def _reload_settings_into_ui(self):
        """把磁碟上的設定重新讀進記憶體並刷新設定頁控件。

        擴充規約:新增一個設定控件時,把「從 self.* 灌回控件」的那一行加到這裡,
        還原預設與未來任何「重讀設定」的需求就都自動涵蓋。
        """
        self.r_doctor_map = self.load_r_doctor_settings()
        self.threshold_settings = self.load_threshold_settings()
        saved = [(str(one["doc_no"]), one["name"]) for one in self.doctors_list]        # 還原前存著的名單
        self.doctors_list = self.load_doctors_settings()
        self.alert_email_recipients = list(
            self.threshold_settings.get('alert_email_recipients') or [])

        for r_key, entries in getattr(self, 'r_doctor_entries', {}).items():
            entries["name_var"].set(self.r_doctor_map.get(r_key, {}).get('name', ''))
        for attr, key, fallback in (
                ('out_of_hospital_var', 'out_of_hospital_mode', False),
                ('quick_text_f8_var', 'quick_text_f8', F8_QUICK_TEXT_DEFAULT),
                ('ui_font_scale_var', 'ui_font_scale', 1.0)):
            var = getattr(self, attr, None)
            if var is not None:
                var.set(self.threshold_settings.get(key, fallback))
        # 影子快照要跟著走,否則止掛提醒仍沿用還原前的開關
        self._sync_alert_enabled_snapshot()

        if getattr(self, 'alert_table', None) is not None:
            self.alert_table.set(self._saved_alerts())
            self.alert_mails.set(self.alert_email_recipients)
            self.order_list.set(his_orders.load(self.threshold_settings))
        if getattr(self, 'doctors_tree', None) is not None:
            self.refresh_doctors_treeview()
            if {str(one["doc_no"]) for one in self.doctors_list} == {one["doc_no"] for one in DEFAULT_DOCTOR_SETTINGS}:
                self._back_to_home_department(saved)
            self._show_department()
        self._settings_saved()

        self._publish_doctor_list()
        self.refresh_all_calendars()
        self._trigger_refresh(is_manual=True)

    def _saved_alerts(self) -> dict[str, dict[str, object]]:
        return {name: {slot_key(slot): value for slot, value in limits.items()}
                for name, limits in alert_doctors(self.threshold_settings).items()}

    def _back_to_home_department(self, saved: list[tuple[str, str]]) -> None:
        """名單還原成預設，就是回到皮膚科；其他科記住的名單留著。`saved`：還原前那一科的名單。"""
        self._other_lists = dict(self._doctor_lists.others)
        before = self._doctor_lists.department
        if before != doctor_directory.HOME and {code for code, _name in saved} != {one.code for one in doctor_directory.of(before)}:
            self._other_lists[before] = saved
        self._department = self.shown_department = doctor_directory.HOME
        self._other_lists.pop(doctor_directory.HOME, None)
        if self._doctor_lists.department != doctor_directory.HOME and self._doctor_lists.readable:
            self._doctor_lists = self._doctor_lists._replace(department=doctor_directory.HOME, others=dict(self._other_lists))
            _atomic_write_json_multi([doctor_lists.write(self._doctor_lists)])

    def _fit_doctors(self) -> None:
        """醫師全部攤開，不在清單裡另外捲動。"""
        self.doctors_tree.configure(height=max(4, len(self.doctors_tree.get_children())))

    def refresh_doctors_treeview(self):
        for i in self.doctors_tree.get_children(): self.doctors_tree.delete(i)
        # [修改] 配合欄位順序: values=(doc_no, name)
        # [2026-09-02 使用者] 依醫師代號【由小到大】排序
        for doctor in sorted(self.doctors_list,
                             key=lambda d: _doctor_code_sort_key(d.get('doc_no'))):
            self.doctors_tree.insert('', 'end', values=(doctor['doc_no'], doctor['name']))
        self._fit_doctors()

    def _sort_doctors_treeview(self):
        """把目前 Treeview 裡的列依代號重排(不碰磁碟,存檔時才落地)。

        ★新增之後也要排★:`_add_doctor` 一律插在最後,不重排的話新加的醫師
        會停在清單尾巴 —— 使用者看到的順序就不是他要求的那個。
        """
        # `item(..., 'values')` 的型別是 `tuple | str` —— 明確收斂成 tuple,
        # 否則單欄列會被當成字串傳回 `insert(values=...)`。
        rows = [tuple(self.doctors_tree.item(i, 'values') or ())
                for i in self.doctors_tree.get_children()]
        rows.sort(key=lambda v: _doctor_code_sort_key(v[0] if v else ""))
        for i in self.doctors_tree.get_children():
            self.doctors_tree.delete(i)
        for values in rows:
            self.doctors_tree.insert('', 'end', values=values)
        self._fit_doctors()

    def _add_doctor(self):
        doc_no = self.new_doctor_code_var.get().strip().upper()
        known = doctor_directory.by_code(doc_no)
        if known is not None:                       # 只填代號就好；「34899」補成 D34899
            doc_no = known.code
        name = self.new_doctor_name_var.get().strip() or (known.name if known else "")
        if doc_no in {code.upper() for code, _name in self._doctor_rows()}:
            self._show_notice("這位醫師已經在名單裡", f"代號 {doc_no}", level="warn")
        elif name and doc_no:
            self._take_doctor(doc_no, name)
            self.new_doctor_name_var.set("")
            self.new_doctor_code_var.set("")
        else:
            self._show_notice("還沒有新增醫師", "請填好代號和姓名，再按「新增」。", level="warn")

    def _delete_doctor(self) -> None:
        """刪掉選取的醫師。還沒存檔前按「捨棄修改」都救得回來，所以不另外確認。"""
        chosen = self.doctors_tree.selection()
        if not chosen:
            self._show_notice("還沒有選醫師", "先在名單上點要刪除的醫師。", level="warn")
            return
        self.doctors_tree.delete(*chosen)
        self._fit_doctors()
        self._show_department()
        self._settings_edited()

    def ensure_settings_promo_loaded(self):
        if self._settings_promo_loaded or self._settings_promo_loading:
            return
        self._settings_promo_loading = True
        if hasattr(self, 'promo_placeholder_label'):
            self.promo_placeholder_label.config(text="")
        promo_future = self.bg_executor.submit(self._load_settings_promo_image)

        def _handle_promo_submit_rejected(fut):
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if not rejected or getattr(self, '_shutting_down', False):
                return
            logging.warning("設定頁圖片背景載入未啟動：背景佇列已滿")

            def _reset_promo_loading():
                self._settings_promo_loading = False
                if hasattr(self, 'promo_placeholder_label'):
                    self.promo_placeholder_label.config(text="")
                self.root.after(5000, self.ensure_settings_promo_loaded)

            self._run_on_ui_thread(_reset_promo_loading)

        promo_future.add_done_callback(_handle_promo_submit_rejected)

    def _load_settings_promo_image(self):
        import requests
        try:
            from PIL import Image, ImageTk

            if not os.path.exists(self.promo_img_path) or os.path.getsize(self.promo_img_path) == 0:
                logging.info("Downloading promo image from GitHub...")
                response = requests.get(self.promo_img_url, timeout=10, verify=True)
                response.raise_for_status()
                with open(self.promo_img_path, 'wb') as f:
                    f.write(response.content)

            if os.path.exists(self.promo_img_path):
                with Image.open(self.promo_img_path) as img:
                    pil_image = img.copy()

                target_width = 250
                w_percent = (target_width / float(pil_image.size[0]))
                h_size = int((float(pil_image.size[1]) * float(w_percent)))
                pil_image = pil_image.resize((target_width, h_size), Image.Resampling.LANCZOS)
                self.root.after(0, lambda img=pil_image, ImageTk=ImageTk: self._show_settings_promo_image(img, ImageTk))
                return

            raise FileNotFoundError("Promo image file missing after load.")
        except Exception as e:
            logging.error(f"Failed to load promo image: {e}")
            self.root.after(0, lambda e=e: self._show_settings_promo_error(e))

    def _show_settings_promo_image(self, pil_image, image_tk_module):
        self._settings_promo_loading = False
        self._settings_promo_loaded = True
        self.settings_promo_photo = image_tk_module.PhotoImage(pil_image)
        for w in self.promo_frame.winfo_children():
            w.destroy()
        ttk.Label(self.promo_frame, image=self.settings_promo_photo).pack()

    def _show_settings_promo_error(self, error):
        self._settings_promo_loading = False
        self._settings_promo_loaded = False
        for w in self.promo_frame.winfo_children():
            w.destroy()
        ttk.Label(self.promo_frame, text="圖片沒有下載到，不影響使用。", style="Note.TLabel").pack(pady=6)
        logging.error(f"Promo image UI update failed: {error}")
