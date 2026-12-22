# -*- coding: utf-8 -*-
"""主視窗的「設定」分頁：畫面、存檔、還原預設，以及 HIS 改版檢查的狀態與重新校準。

存檔（`save_all_settings`）的規矩：
  * 啟動時讀不到的設定檔，畫面上是預設值，這時一律拒絕存檔，免得蓋掉真正的設定；
  * 先檢查每個欄位，再把所有檔案一起寫入；中途失敗要說清楚哪些檔已經變了；
  * 全部寫成功之後，才更新記憶體裡的設定，背景工作不會用到沒存成功的值。

加一個設定時，`_reload_settings_into_ui` 也要加一行，還原預設之後畫面才會跟著變。
設定檔的讀取與預設值在 `cmuh_common/app_settings.py`、`cmuh_common/settings_defaults.py`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import os
import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common import updater as _updater_mod
from cmuh_common.app_settings import (
    settings_recovery_incomplete as _settings_recovery_incomplete,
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
from cmuh_common.clock_status import CLOCK_ERR_DISABLED, _clock_error
from cmuh_common.his_audit import (
    audit_health_check,
    _CANARY_HIS_SURFACE,
    _contract_baseline,
    _his_write_verdict_for,
    sample_his_current_fp,
)
from cmuh_common.his_input import _find_hospital_main_window
from cmuh_common.his_window import get_window_text_with_timeout as _his_title_of
from cmuh_common.paths import get_settings_dir, get_conf_path
from cmuh_common.settings_defaults import (
    SETTINGS_GROUPS,
    F8_QUICK_TEXT_DEFAULT,
    describe as _describe_settings_default,
    group as _settings_group,
    restore_defaults as _restore_settings_defaults,
)
from cmuh_common.threshold_policy import DEFAULT_THRESHOLDS, validate_threshold_entry
from cmuh_common.ui_messages import UiClockStatusMessage, put_ui_message
from cmuh_common.version import CURRENT_VERSION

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
        _update_clinic_lights_loop: Any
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

        def _bind_mousewheel_recursive(self, *args: Any, **kwargs: Any) -> Any: ...
        def _blackout_now(self, *args: Any, **kwargs: Any) -> Any: ...
        def _publish_doctor_list(self, *args: Any, **kwargs: Any) -> Any: ...
        def _run_on_ui_thread(self, *args: Any, **kwargs: Any) -> Any: ...
        def _show_notice(self, *args: Any, **kwargs: Any) -> Any: ...
        def _submit_update_check(self, *args: Any, **kwargs: Any) -> Any: ...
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
        validated_thresholds = {}
        for key, var in self.threshold_entries.items():
            value, err = validate_threshold_entry(key, var.get())
            if err:
                bad_thresholds.append(
                    f"  {self.threshold_labels.get(key, key)} {err}")
            else:
                validated_thresholds[key] = value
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

        # 上面已經驗過(不合法就不會走到這裡);留空 = 這個診次不設門檻、不提醒。
        for key, value in validated_thresholds.items():
            _new_thresholds[key] = value
        try:
            ufs = float(self.ui_font_scale_var.get())
        except (TypeError, ValueError):
            ufs = 1.0
        _new_thresholds['ui_font_scale'] = max(0.85, min(1.45, ufs))

        _new_thresholds['alert_shen_enabled'] = self.alert_shen_enabled.get()
        _new_thresholds['alert_chen_enabled'] = self.alert_chen_enabled.get()
        _new_thresholds['alert_huang_enabled'] = self.alert_huang_enabled.get()
        _new_thresholds['alert_hsieh_enabled'] = self.alert_hsieh_enabled.get()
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
        # 從 Listbox 同步止掛提醒收件人（若 UI 已建立）
        _new_alert_recipients = list(self.alert_email_recipients)
        if hasattr(self, 'alert_mail_listbox') and self.alert_mail_listbox is not None:
            try:
                _new_alert_recipients = [
                    a for a in self.alert_mail_listbox.get(0, tk.END)
                    if str(a).strip()
                ]
            except Exception:
                logging.debug("讀取止掛提醒收件人 Listbox 失敗", exc_info=True)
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
        # [2026-12-02 使用者] 醫師清單一次性覆蓋:使用者存過的清單就是答案 → 記號跟
        #   清單同一筆交易寫,之後啟動不會再蓋回預設(外審 PR #39 第 2 輪)。
        _pending_writes.append(_doctors_overwrite_done_write())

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
        for _k, _v in validated_thresholds.items():
            self.threshold_entries[_k].set(_v)
        self._sync_alert_enabled_snapshot()
        self.doctors_list = new_doctors_list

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

        self._show_notice("設定已儲存", "所有設定已寫入檔案。\n若變更「介面字體縮放」，請重新啟動程式後才會套用。", level="info", auto_close_ms=4500)
        self._publish_doctor_list()
        self.refresh_all_calendars()
        self._trigger_refresh(is_manual=True)

    def _on_watchdog_toggle(self):
        """切換 watchdog master_enabled 並寫回 settings/watchdog_config.json。"""
        try:
            from cmuh_common.watchdog_core import (
                load_config as _wd_load,
                CONFIG_PATH as _wd_cfg_path,
            )
            new_val = bool(self.watchdog_enabled_var.get())
            cfg = _wd_load()
            cfg["master_enabled"] = new_val
            _atomic_write_json(str(_wd_cfg_path), cfg, indent=2)
            state = "啟用" if new_val else "停用"
            logging.info("[watchdog] master_enabled 改為 %s (由設定 UI 切換)", new_val)
            self.status_text.set(
                f"狀態: watchdog 已{state}（下次 30s 內生效；不需重啟主程式）")
        except Exception as e:
            logging.error("watchdog 切換失敗: %s", e, exc_info=True)
            messagebox.showerror("失敗", f"切換 watchdog 失敗: {e}")

    # ── 契約金絲雀（院方改版偵測）設定區塊 ──────────────────────────────────
    def _canary_status_text_now(self) -> str:
        """[codex] 即時採樣算 HIS 寫入契約顯示文字(自足,不讀全域→顯示永不 stale)。
        找不到主視窗＝尚未偵測(誠實);找到就用當下 title 現算裁決。"""
        try:
            hwnd = _find_hospital_main_window()
        except Exception:
            hwnd = 0
        if not hwnd:
            return "HIS 寫入契約：尚未偵測（找不到 HIS 主視窗，開啟後按「重新整理」）"
        return "HIS 寫入契約：" + _his_write_verdict_for(_his_title_of(hwnd)).human()

    def _build_canary_settings(self, parent) -> None:
        cf = ttk.LabelFrame(parent, text="契約金絲雀（院方改版偵測）", padding=10)
        cf.pack(fill=tk.X, pady=(0, 15))
        # 初始不主動找視窗(免建 UI 卡逾時);按「重新整理」才即時採樣
        self._canary_status_var = tk.StringVar(
            value="HIS 寫入契約：按「重新整理」查詢")
        ttk.Label(cf, textvariable=self._canary_status_var, wraplength=300,
                  justify="left", style="Small.TLabel").pack(anchor="w", pady=(0, 6))
        btns = ttk.Frame(cf)
        btns.pack(fill=tk.X)
        ttk.Button(btns, text="重新整理",
                   command=self._refresh_canary_status).pack(side=tk.LEFT)
        ttk.Button(btns, text="重新校正",
                   command=self._recalibrate_his_canary).pack(side=tk.LEFT, padx=6)
        ttk.Label(cf, text="偵測到院方改版（主視窗版本與基線不符）時，會【寄信通知】"
                  "(止掛提醒收件人),但【不會擋住自動寫入、不影響操作、不重複跳窗】。"
                  "若發現 F1–F11 功能異常，請手動停用該熱鍵並通知開發者核對選單 id；"
                  "確認新版無誤後按「重新校正」把現況記為新基線、停止通知。",
                  foreground="gray", wraplength=300, justify="left",
                  style="Small.TLabel").pack(anchor="w", pady=(6, 0))
        # [GPT-5.6 批次三] 稽核帳本健康狀態:遺失/毀損不可只留在 log 裡靜默。
        # 開機與每日 07:20 會自動檢查+異常寄信;這裡提供手動檢查與可見狀態。
        self._audit_health_var = tk.StringVar(
            value="稽核帳本:按「檢查」驗證(開機與每日 07:20 也會自動檢查)")
        ttk.Label(cf, textvariable=self._audit_health_var, wraplength=300,
                  justify="left", style="Small.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Button(cf, text="檢查稽核帳本",
                   command=self._check_audit_health_ui).pack(anchor="w", pady=(2, 0))

    def _check_audit_health_ui(self) -> None:
        """設定頁按鈕:背景跑健康檢查(同步檔案 IO 不可在 UI 緒),完成後主緒更新顯示。"""
        if hasattr(self, "_audit_health_var"):
            self._audit_health_var.set("稽核帳本:檢查中…")

        def _bg():
            snap = audit_health_check(notify=False)   # 手動檢查只顯示,不重複寄信
            mark = {"ok": "✅", "warn": "⚠", "error": "❌"}.get(snap["level"], "?")
            text = f"稽核帳本:{mark} {snap['summary']}"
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
                        "稽核帳本:系統忙碌,檢查未執行,請稍後再按"))
                except Exception:
                    pass

        try:
            self.bg_executor.submit(_bg).add_done_callback(_on_done)
        except Exception:
            logging.debug("[audit-health] 檢查任務提交失敗", exc_info=True)
            self._audit_health_var.set("稽核帳本:檢查啟動失敗(見 log)")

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
                "無法校正金絲雀",
                "找不到 HIS 主視窗、或主視窗標題沒有版本號，無法校正。\n"
                "請先確認「西醫門診醫師作業」主程式已開啟，再試一次。")
            return
        ver = fp["title_version"]
        if not messagebox.askyesno(
                "確認重新校正金絲雀",
                f"將把目前 HIS 版本 {ver} 記為新基線。\n\n"
                f"⚠ 請只在你【已確認新版本的 F 鍵選單/欄位都正確】後才校正——\n"
                f"校正後金絲雀不再對此版本示警，F 鍵自動寫入會照常進行。\n\n確定校正？"):
            return
        try:
            saved = _contract_baseline().set(_CANARY_HIS_SURFACE, fp,
                                             note=f"UI 校正 v{ver}")
        except Exception:
            logging.exception("[金絲雀] 重新校正失敗")
            messagebox.showerror("校正失敗", "寫入基線檔失敗，請查看日誌。")
            return
        if not saved:
            # [codex] 基線檔為較新版本 schema → 拒絕覆寫(防降版毀損),不可誤報成功
            messagebox.showerror(
                "校正被拒（防降版）",
                "契約基線檔是較新版本程式寫的，已拒絕用舊版覆寫以免毀損。\n"
                "請先把本程式更新到最新版，再重新校正。")
            return
        if hasattr(self, "_canary_status_var"):
            self._canary_status_var.set(self._canary_status_text_now())
        messagebox.showinfo("金絲雀已校正",
                            f"已記錄 HIS 版本 {ver} 為新基線，自動寫入恢復。")

    def _create_settings_tab(self, settings_tab):
        canvas = tk.Canvas(settings_tab)
        scrollbar = ttk.Scrollbar(settings_tab, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, padding=20)

        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_frame = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        def on_canvas_configure(event): canvas.itemconfig(canvas_frame, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            return "break"

        # [修正] 遞迴綁定設定頁內所有子元件，避免 bind_all 影響其他分頁，同時確保任意區塊都可滾動
        self._bind_mousewheel_recursive(settings_tab, _on_mousewheel)

        # --- 內容 ---
        top_bar_frame = ttk.Frame(scrollable_frame)
        top_bar_frame.pack(fill=tk.X, pady=(0, 20))
        ttk.Label(top_bar_frame, text=f"目前版本: {CURRENT_VERSION}", foreground="gray", font=("Microsoft JhengHei UI", self.f_sm)).pack(side=tk.LEFT, anchor='w')
        ttk.Button(top_bar_frame, text="檢查線上更新", command=lambda: self._submit_update_check(True)).pack(side=tk.RIGHT)
        # [2026-06-01] 主題切換按鈕已移除（固定 Windows 原生主題，維持原本外觀）。

        # [修改] 建立容器，並定義三個直行
        columns_container = ttk.Frame(scrollable_frame)
        columns_container.pack(fill=tk.BOTH, expand=True)

        # 1. 左欄 (設定開關)
        left_column = ttk.Frame(columns_container)
        left_column.grid(row=0, column=0, sticky="nw", padx=(0, 20))

        # 2. 中欄 (原本的右欄 - 醫師列表)
        right_column = ttk.Frame(columns_container)
        right_column.grid(row=0, column=1, sticky="nw", padx=(0, 20))

        # 3. [新增] 右欄 (最右邊 - 放置圖片)
        # [v9] 1024×768 等窄螢幕：設定頁 canvas 只縱向捲動，三欄並排會讓第三欄
        # (250px 海報) 被右緣裁切。低解析度時改把第三欄堆疊到下方 (row=1)，
        # 跨兩欄寬，確保不裁切。
        third_column = ttk.Frame(columns_container)
        if getattr(self, 'screen_width', 1920) <= 1024:
            third_column.grid(row=1, column=0, columnspan=2, sticky="nw", pady=(15, 0))
        else:
            third_column.grid(row=0, column=2, sticky="nw", padx=(0, 0))

        # --- 左欄內容 (保持不變) ---
        mode_frame = ttk.LabelFrame(left_column, text="模式與顯示設定", padding=10)
        mode_frame.pack(fill=tk.X, pady=(0, 15))
        # [2026-07-13 使用者] 已移除「提醒勿擾時段」「半夜也監測」「顯示外院/分院」三個設定；行為固定：
        # 止掛提醒 email 全天候照寄、夜間(00–08)只不跳彈窗；外院/分院固定顯示；reg64 固定 00–07 暫停。
        ttk.Label(mode_frame,
                  text="止掛提醒 24 小時偵測（夜間 00–08 只寄 email、不跳彈窗）；外院/分院固定顯示；"
                       "門診進度 00–07 暫停刷新。",
                  foreground="gray", style="Small.TLabel", wraplength=320,
                  justify="left").pack(anchor="w")

        # 在 _create_settings_tab 內部
        def on_mode_change():
            self.val_out_of_hospital = self.out_of_hospital_var.get()

            if self.out_of_hospital_var.get():
                logging.info("切換至 [醫院外模式]")
                self.setup_hotkeys()
                self.status_text.set("狀態: 院外模式 (HIS 熱鍵停用，F7 門診動態可用)")
                # 打卡燈號設為灰色表示停用（disabled → 不觸發自動重試）
                put_ui_message(self.ui_queue, UiClockStatusMessage(
                    status_data=_clock_error("院外模式停用", CLOCK_ERR_DISABLED)))
            else:
                logging.info("切換至 [院內模式]")
                self.setup_hotkeys()
                self.status_text.set("狀態: 院內模式")
                self.update_clock_status_from_web()

        ttk.Checkbutton(mode_frame, text="開啟「醫院外模式」", variable=self.out_of_hospital_var, command=on_mode_change).pack(anchor="w", pady=2)

        # ─── 螢幕（2026-07-31 使用者）───────────────────────────────────
        # 自動關螢幕的兩層（電源計畫 monitor-timeout 15 分、閒置 watchdog）已依
        # 使用者要求移除；螢幕只由這顆按鈕控制。
        screen_frame = ttk.LabelFrame(left_column, text="螢幕", padding=10)
        screen_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Button(screen_frame, text="立即黑螢幕",
                   command=self._blackout_now).pack(anchor="w")
        ttk.Label(screen_frame,
                  text="黑色畫面會蓋滿所有螢幕（含副螢幕與工作列）。"
                       "放開滑鼠後，任何滑鼠移動或按鍵都會馬上恢復。",
                  foreground="gray", style="Small.TLabel", wraplength=320,
                  justify="left").pack(anchor="w", pady=(4, 0))

        ui_scale_frame = ttk.LabelFrame(left_column, text="介面字體", padding=10)
        ui_scale_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Label(ui_scale_frame, text="縮放 (0.85–1.45，儲存後重新啟動生效):").pack(anchor="w")
        sp_font = tk.Spinbox(ui_scale_frame, from_=0.85, to=1.45, increment=0.05, width=6, textvariable=self.ui_font_scale_var, format="%.2f")
        sp_font.pack(anchor="w", pady=(4, 0))

        self._build_canary_settings(left_column)   # [金絲雀] 院方改版偵測狀態 + 重新校正

        r_doctor_frame = ttk.LabelFrame(left_column, text="R1-R4 醫師姓名（值班對照）", padding=10)
        r_doctor_frame.pack(fill=tk.X, pady=(0, 15))
        self.r_doctor_entries = {}
        # ★[使用者定案 2026-08-03] R4 補進來★ 原本硬寫到 R3，所以就算預設值
        #   有 R4，設定頁也編不到、存檔時還會把它漏掉。
        for i, r_key in enumerate(["R1", "R2", "R3", "R4"]):
            ttk.Label(r_doctor_frame, text=f"{r_key} 姓名:").grid(row=i, column=0, padx=5, pady=5, sticky='e')
            name_var = tk.StringVar(value=self.r_doctor_map.get(r_key, {}).get('name', ''))
            name_entry = ttk.Entry(r_doctor_frame, textvariable=name_var, width=12); name_entry.grid(row=i, column=1, padx=5, pady=5, sticky='w')
            self.r_doctor_entries[r_key] = {'name_var': name_var}

        # ─── 程式監看 (watchdog) 總開關 ─────────────────────────────────
        # 預設關閉：沒設定過 會診查詢/打卡 的電腦完全不會啟動 watchdog，
        # 不會跳出莫名的 ClockApp 設定視窗。要在本機跑 watchdog 就勾起來。
        watchdog_frame = ttk.LabelFrame(left_column, text="背景監看 (watchdog)", padding=10)
        watchdog_frame.pack(fill=tk.X, pady=(0, 15))
        try:
            from cmuh_common.watchdog_core import load_config as _wd_load
            _wd_cfg = _wd_load()
            self.watchdog_enabled_var = tk.BooleanVar(
                value=bool(_wd_cfg.get("master_enabled", False)))
        except Exception:
            self.watchdog_enabled_var = tk.BooleanVar(value=False)
        ttk.Label(
            watchdog_frame,
            text=(
                "勾選後，主程式會在背景每 30 秒檢查【會診查詢】/【打卡】是否卡死，"
                "卡住自動 kill+重啟。沒設定過該功能的電腦不會被打擾 (per-machine opt-in)。"
            ),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(0, 4))
        ttk.Checkbutton(
            watchdog_frame,
            text="啟用 watchdog 監看背景程式",
            variable=self.watchdog_enabled_var,
            command=self._on_watchdog_toggle,
        ).pack(anchor="w")

        # 註:浮動門診動態小視窗的開關 + 透明度已移到「小工具」分頁的「目前門診動態」區
        #     (_create_other_programs_tab),就近與門診動態卡片同處。設定值/變數不變。

        threshold_main_frame = ttk.LabelFrame(left_column, text="個別醫師止掛人數提醒設定", padding=10)
        threshold_main_frame.pack(fill=tk.X, pady=(0, 15))
        self.threshold_entries = {}
        self.threshold_labels = {}          # key → 「沈冠宇 三晚」之類的人話標籤

        def on_doctor_alert_change():
            # ★[2026-08-08 外審] 勾選【不是】設定生效的時點★
            #   舊版在這裡就同步影子快照(背景掃描讀那一份)。於是使用者只是
            #   勾一下看看、還沒按儲存,背景就可能立刻寄出一封原設定不允許的
            #   止掛信;取消勾選則會立刻停掉本來該有的提醒。存檔失敗時更糟:
            #   UI 說「一個檔都沒有變更」,行為卻已經改了。
            #   同步移到 `save_all_settings` 的 commit 成功之後。
            self.status_text.set("狀態: 已變更（按「儲存設定」後生效）")
            self._trigger_refresh(True)

        # [2026-08-05 使用者定案] 張廖年峰不再做止掛提醒;改為沈冠宇。
        #   一早/一午/三午【刻意留空】——沒填數字就不會有門檻、不會提醒,
        #   等使用者自己決定要不要設。只有三晚預設 100 人。
        shen_frame = ttk.Frame(threshold_main_frame); shen_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(shen_frame, text="啟用 [沈冠宇]    ", variable=self.alert_shen_enabled, command=on_doctor_alert_change).pack(side=tk.LEFT, padx=(0, 10))
        shen_labels = {'shen_mon_morning': '一早:', 'shen_mon_afternoon': '一午:', 'shen_wed_afternoon': '三午:', 'shen_wed_night': '三晚:'}
        for key, label in shen_labels.items():
            ttk.Label(shen_frame, text=label).pack(side=tk.LEFT, padx=(5, 2))
            var = tk.StringVar(value=self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, '')))
            ttk.Entry(shen_frame, textvariable=var, width=4).pack(side=tk.LEFT, padx=0)
            self.threshold_entries[key] = var
            self.threshold_labels[key] = f"[沈冠宇] {label.rstrip(':')}"

        ttk.Separator(threshold_main_frame, orient='horizontal').pack(fill='x', pady=8)

        chen_frame = ttk.Frame(threshold_main_frame); chen_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(chen_frame, text="啟用 [陳駿升]    ", variable=self.alert_chen_enabled, command=on_doctor_alert_change).pack(side=tk.LEFT, padx=(0, 10))
        chen_labels = {'chen_mon_afternoon': '一午:', 'chen_tue_night': '二晚:', 'chen_thu_morning': '四早:', 'chen_thu_afternoon': '四午:'}
        for key, label in chen_labels.items():
            ttk.Label(chen_frame, text=label).pack(side=tk.LEFT, padx=(5, 2))
            var = tk.StringVar(value=self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, '')))
            ttk.Entry(chen_frame, textvariable=var, width=4).pack(side=tk.LEFT, padx=0)
            self.threshold_entries[key] = var
            self.threshold_labels[key] = f"[陳駿升] {label.rstrip(':')}"

        # [2026-08-06 使用者] 黃建仁:三早預設 60。
        # [2026-08-26 使用者] 謝佳陵:四早/四晚/五午/六早,預設一律 70(原 75 作廢)。
        # 開關預設關(多台同跑會重複寄信),要提醒的那台自己勾開。
        ttk.Separator(threshold_main_frame, orient='horizontal').pack(fill='x', pady=8)
        huang_frame = ttk.Frame(threshold_main_frame); huang_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(huang_frame, text="啟用 [黃建仁]    ", variable=self.alert_huang_enabled, command=on_doctor_alert_change).pack(side=tk.LEFT, padx=(0, 10))
        huang_labels = {'huang_wed_morning': '三早:'}
        for key, label in huang_labels.items():
            ttk.Label(huang_frame, text=label).pack(side=tk.LEFT, padx=(5, 2))
            var = tk.StringVar(value=self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, '')))
            ttk.Entry(huang_frame, textvariable=var, width=4).pack(side=tk.LEFT, padx=0)
            self.threshold_entries[key] = var
            self.threshold_labels[key] = f"[黃建仁] {label.rstrip(':')}"

        ttk.Separator(threshold_main_frame, orient='horizontal').pack(fill='x', pady=8)
        hsieh_frame = ttk.Frame(threshold_main_frame); hsieh_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(hsieh_frame, text="啟用 [謝佳陵]    ", variable=self.alert_hsieh_enabled, command=on_doctor_alert_change).pack(side=tk.LEFT, padx=(0, 10))
        hsieh_labels = {'hsieh_thu_morning': '四早:', 'hsieh_thu_night': '四晚:', 'hsieh_fri_afternoon': '五午:', 'hsieh_sat_morning': '六早:'}
        for key, label in hsieh_labels.items():
            ttk.Label(hsieh_frame, text=label).pack(side=tk.LEFT, padx=(5, 2))
            var = tk.StringVar(value=self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, '')))
            ttk.Entry(hsieh_frame, textvariable=var, width=4).pack(side=tk.LEFT, padx=0)
            self.threshold_entries[key] = var
            self.threshold_labels[key] = f"[謝佳陵] {label.rstrip(':')}"

        # 止掛達門檻時 → 用 Outlook 寄信通知（可多位收件人，留空=不寄）
        ttk.Separator(threshold_main_frame, orient='horizontal').pack(fill='x', pady=8)
        mail_block = ttk.Frame(threshold_main_frame); mail_block.pack(fill=tk.X, pady=2)
        ttk.Label(mail_block, text="止掛達門檻寄信通知（收件人 Email，可多人）:",
                  font=("Microsoft JhengHei UI", self.f_sm, "bold")
                  ).pack(anchor="w")
        mail_row = ttk.Frame(mail_block); mail_row.pack(fill=tk.X, pady=(2, 0))
        self.alert_mail_listbox = tk.Listbox(mail_row, height=3, font=("Consolas", 10))
        self.alert_mail_listbox.pack(side=tk.LEFT, fill=tk.X, expand=True)
        for r in self.alert_email_recipients:
            self.alert_mail_listbox.insert(tk.END, r)
        mail_btns = ttk.Frame(mail_row); mail_btns.pack(side=tk.LEFT, padx=4)
        self.alert_mail_entry = ttk.Entry(mail_btns, width=22, font=("Consolas", 10))
        self.alert_mail_entry.pack(pady=1)
        ttk.Button(mail_btns, text="新增", width=8,
                   command=self._add_alert_mail).pack(fill=tk.X, pady=1)
        ttk.Button(mail_btns, text="刪除選定", width=8,
                   command=self._del_alert_mail).pack(fill=tk.X, pady=1)
        ttk.Label(mail_block,
                  text="（透過本機 Outlook 寄出；留空則只跳 Windows 通知不寄信。記得按下方「儲存所有設定」）",
                  foreground="#666", font=("Microsoft JhengHei UI", self.f_sm)
                  ).pack(anchor="w", pady=(2, 0))

        # F8 快速輸入文字設定 — 按 F8 → 輸入此欄位文字到目前 focused 控件
        f8_frame = ttk.LabelFrame(left_column, text="F8 快速輸入文字", padding=10)
        f8_frame.pack(fill=tk.X, pady=(0, 15))
        f8_row = ttk.Frame(f8_frame)
        f8_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(f8_row, text="輸入內容:").pack(side=tk.LEFT)
        ttk.Entry(f8_row, textvariable=self.quick_text_f8_var, width=24).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Label(f8_frame,
                  text=f"按 F8 會在目前游標位置輸入此文字 (預設 {F8_QUICK_TEXT_DEFAULT})。儲存後即時生效，不需重啟。",
                  foreground="gray", style="Small.TLabel", wraplength=420, justify="left").pack(anchor="w", pady=(2, 0))

        # --- 中欄 (原本的右欄 - 醫師列表) ---
        doctors_frame = ttk.LabelFrame(right_column, text="門診醫師代號設定", padding=(12, 12, 12, 10))
        doctors_frame.pack(fill=tk.BOTH, expand=True)
        list_container = ttk.Frame(doctors_frame); list_container.pack(fill=tk.BOTH, expand=True, pady=(0, 12))
        _tv_font = ("Microsoft JhengHei UI", self.f_md)
        _row_h = max(26, self.f_md + 16)
        self.style.configure("Doctors.Treeview", font=_tv_font, rowheight=_row_h)
        self.style.configure("Doctors.Treeview.Heading", font=("Microsoft JhengHei UI", self.f_md, "bold"))
        self.style.configure("Doctors.TEntry", font=("Microsoft JhengHei UI", self.f_md))
        # 可見列數略減，搭配 expand 較不易出現大塊空白；欄寬加大以利閱讀
        self.doctors_tree = ttk.Treeview(
            list_container, columns=('doc_no', 'name'), show='headings', height=14, style="Doctors.Treeview"
        )
        self.doctors_tree.column('doc_no', width=128, anchor='center', minwidth=90)
        self.doctors_tree.column('name', width=168, anchor='w', minwidth=100)
        self.doctors_tree.heading('doc_no', text='醫師代號')
        self.doctors_tree.heading('name', text='醫師姓名')
        tree_scroll = ttk.Scrollbar(list_container, orient="vertical", command=self.doctors_tree.yview)
        self.doctors_tree.configure(yscrollcommand=tree_scroll.set)
        self.doctors_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True); tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.refresh_doctors_treeview()

        entry_frame = ttk.Frame(doctors_frame)
        entry_frame.pack(fill=tk.X, pady=(4, 0))
        input_row = ttk.Frame(entry_frame)
        input_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(input_row, text="醫師代號", font=("Microsoft JhengHei UI", self.f_md)).pack(side=tk.LEFT, padx=(0, 8))
        self.new_doctor_code_var = tk.StringVar()
        ttk.Entry(input_row, textvariable=self.new_doctor_code_var, width=14, style="Doctors.TEntry").pack(side=tk.LEFT, padx=(0, 20))
        ttk.Label(input_row, text="醫師姓名", font=("Microsoft JhengHei UI", self.f_md)).pack(side=tk.LEFT, padx=(0, 8))
        self.new_doctor_name_var = tk.StringVar()
        ttk.Entry(input_row, textvariable=self.new_doctor_name_var, width=16, style="Doctors.TEntry").pack(side=tk.LEFT, padx=(0, 0))

        btn_row = ttk.Frame(entry_frame)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="新增至列表", command=self._add_doctor).pack(side=tk.LEFT, padx=(0, 12), ipady=2)
        ttk.Button(btn_row, text="刪除選定", command=self._delete_doctor).pack(side=tk.LEFT, ipady=2)

        # =========================================================================
        # [修改] 圖片邏輯移至 第三欄 (third_column)
        # =========================================================================
        self.promo_img_url = (f"https://github.com/{_updater_mod.GITHUB_OWNER}"
                              "/CMUH_repository/blob/main/IMG_6975.JPG?raw=true")
        self.promo_img_path = os.path.join(get_settings_dir(), "promo_poster.jpg")

        self.promo_frame = ttk.Frame(third_column)
        self.promo_frame.pack(fill=tk.X, pady=(0, 0), anchor='center')
        self.promo_placeholder_label = ttk.Label(self.promo_frame, text="切換到設定頁後載入圖片", foreground="gray")
        self.promo_placeholder_label.pack(pady=6)
        # =========================================================================

        # [這行保持在原本的最下方]
        _bottom = ttk.Frame(scrollable_frame)
        _bottom.pack(pady=20)
        ttk.Button(_bottom, text="儲存所有設定", command=self.save_all_settings).pack(
            side=tk.LEFT, ipady=5, ipadx=30)
        ttk.Button(_bottom, text="還原預設設定…", command=self.open_restore_defaults_dialog
                   ).pack(side=tk.LEFT, padx=(16, 0), ipady=5, ipadx=12)
        self._bind_mousewheel_recursive(scrollable_frame, _on_mousewheel)

    # ─── 還原預設設定 ────────────────────────────────────────────────────
    # [2026-07-27 使用者] 「新增一個返回預設設定功能(可以直接載入設定頁面預設的設定,
    # 如原本預設醫師代號/原本預設止掛提醒email等等)」。
    # 擴充規約:群組清單來自 cmuh_common.settings_defaults.SETTINGS_GROUPS —— 之後新增
    # 設定檔只要在那邊加一個 SettingsGroup,這個對話框會自動長出那一項,不必改 UI。
    def open_restore_defaults_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("還原預設設定")
        win.transient(self.root)
        win.grab_set()
        frm = ttk.Frame(win, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            frm,
            text="勾選要還原成【原廠預設】的項目。還原前會自動把現有設定檔另存備份。",
            wraplength=560, justify="left",
            font=("Microsoft JhengHei UI", self.f_md, "bold")).pack(anchor="w")
        ttk.Label(
            frm,
            text="⚠ 還原後畫面會立即套用預設值,並【直接寫入檔案】(不需再按「儲存所有設定」)。",
            wraplength=560, justify="left", foreground="#B00020",
            font=("Microsoft JhengHei UI", self.f_sm)).pack(anchor="w", pady=(2, 10))

        vars_by_key = {}
        for g in SETTINGS_GROUPS:
            row = ttk.Frame(frm)
            row.pack(fill=tk.X, pady=(0, 6))
            var = tk.BooleanVar(value=True)
            vars_by_key[g.key] = var
            ttk.Checkbutton(row, text=g.label, variable=var).pack(anchor="w")
            # 讓使用者按下去【之前】就看得到會變成什麼,而不是按完才發現
            ttk.Label(row, text=f"    → {_describe_settings_default(g.key)}",
                      wraplength=540, justify="left", foreground="#666",
                      font=("Microsoft JhengHei UI", self.f_sm)).pack(anchor="w")

        btns = ttk.Frame(frm)
        btns.pack(fill=tk.X, pady=(10, 0))

        def _do():
            keys = [k for k, v in vars_by_key.items() if v.get()]
            if not keys:
                messagebox.showinfo("沒有選擇項目", "請至少勾選一項再還原。", parent=win)
                return
            labels = "\n".join(f"  • {g.label}" for g in SETTINGS_GROUPS
                               if g.key in keys)
            if not messagebox.askyesno(
                    "確認還原預設",
                    f"將把下列設定還原成原廠預設:\n\n{labels}\n\n"
                    "現有設定會先備份成 .before-reset-<時間> 檔案。確定要還原嗎?",
                    parent=win):
                return
            win.destroy()
            self._restore_settings_defaults(keys)

        ttk.Button(btns, text="還原選定項目", command=_do).pack(side=tk.RIGHT)
        ttk.Button(btns, text="取消", command=win.destroy).pack(side=tk.RIGHT, padx=(0, 8))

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
        try:
            self._reload_settings_into_ui()
        except Exception:
            logging.error("[設定] 還原後更新畫面失敗", exc_info=True)
            messagebox.showwarning(
                "已還原,但畫面未更新",
                "設定檔已還原成預設,但畫面重整失敗。請重新啟動主程式。",
                parent=self.root)
            return
        lines = []
        if report.restored:
            lines.append("已還原:\n" + "\n".join(
                f"  • {_settings_group(k).label}" for k, _ in report.restored))
        if report.backups:
            lines.append(f"原設定已備份 {len(report.backups)} 個檔案"
                         f"(settings 資料夾內的 .before-reset-* )。")
        if report.failures:
            lines.append("下列項目【沒有】還原:\n" + "\n".join(
                f"  • {_settings_group(k).label}:{why}"
                for k, why in report.failures))
        self._show_notice(
            "還原預設設定" + ("" if report.ok else "(部分失敗)"),
            "\n\n".join(lines) or "沒有任何項目被還原。",
            level="info" if report.ok else "warn",
            auto_close_ms=None if not report.ok else 6000)

    def _reload_settings_into_ui(self):
        """把磁碟上的設定重新讀進記憶體並刷新設定頁控件。

        擴充規約:新增一個設定控件時,把「從 self.* 灌回控件」的那一行加到這裡,
        還原預設與未來任何「重讀設定」的需求就都自動涵蓋。
        """
        self.r_doctor_map = self.load_r_doctor_settings()
        self.threshold_settings = self.load_threshold_settings()
        self.doctors_list = self.load_doctors_settings()
        self.alert_email_recipients = list(
            self.threshold_settings.get('alert_email_recipients') or [])

        for r_key, entries in getattr(self, 'r_doctor_entries', {}).items():
            entries["name_var"].set(self.r_doctor_map.get(r_key, {}).get('name', ''))
        for key, var in getattr(self, 'threshold_entries', {}).items():
            var.set(self.threshold_settings.get(key, DEFAULT_THRESHOLDS.get(key, '')))
        for attr, key, fallback in (
                ('alert_shen_enabled', 'alert_shen_enabled', False),
                ('alert_chen_enabled', 'alert_chen_enabled', False),
                ('alert_huang_enabled', 'alert_huang_enabled', False),
                ('alert_hsieh_enabled', 'alert_hsieh_enabled', False),
                ('out_of_hospital_var', 'out_of_hospital_mode', False),
                ('quick_text_f8_var', 'quick_text_f8', F8_QUICK_TEXT_DEFAULT),
                ('ui_font_scale_var', 'ui_font_scale', 1.0)):
            var = getattr(self, attr, None)
            if var is not None:
                var.set(self.threshold_settings.get(key, fallback))
        # 影子快照要跟著走,否則止掛提醒仍沿用還原前的開關
        self._sync_alert_enabled_snapshot()

        if getattr(self, 'alert_mail_listbox', None) is not None:
            self.alert_mail_listbox.delete(0, tk.END)
            for r in self.alert_email_recipients:
                self.alert_mail_listbox.insert(tk.END, r)
        if getattr(self, 'doctors_tree', None) is not None:
            self.refresh_doctors_treeview()

        self._publish_doctor_list()
        self.refresh_all_calendars()
        self._trigger_refresh(is_manual=True)

    def refresh_doctors_treeview(self):
        for i in self.doctors_tree.get_children(): self.doctors_tree.delete(i)
        # [修改] 配合欄位順序: values=(doc_no, name)
        # [2026-09-02 使用者] 依醫師代號【由小到大】排序
        for doctor in sorted(self.doctors_list,
                             key=lambda d: _doctor_code_sort_key(d.get('doc_no'))):
            self.doctors_tree.insert('', 'end', values=(doctor['doc_no'], doctor['name']))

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

    def _add_doctor(self):
        name = self.new_doctor_name_var.get().strip()
        doc_no = self.new_doctor_code_var.get().strip()
        if name and doc_no:
            # [修改] 配合欄位順序: values=(doc_no, name)
            self.doctors_tree.insert('', 'end', values=(doc_no, name))
            self._sort_doctors_treeview()
            self.new_doctor_name_var.set("")
            self.new_doctor_code_var.set("")
        else:
            self._show_notice("輸入錯誤", "醫師姓名和代號不能為空。", level="warn", auto_close_ms=3500)

    def _delete_doctor(self):
        selected_items = self.doctors_tree.selection()
        if not selected_items: messagebox.showwarning("操作錯誤", "請先在列表中選擇要刪除的醫師！"); return
        if messagebox.askyesno("確認刪除", "您確定要刪除選定的醫師嗎？"):
            for item in selected_items: self.doctors_tree.delete(item)

    def _add_alert_mail(self):
        addr = self.alert_mail_entry.get().strip()
        if not addr:
            return
        if addr in self.alert_mail_listbox.get(0, tk.END):
            return
        self.alert_mail_listbox.insert(tk.END, addr)
        self.alert_mail_entry.delete(0, tk.END)

    def _del_alert_mail(self):
        sel = self.alert_mail_listbox.curselection()
        if sel:
            self.alert_mail_listbox.delete(sel[0])

    def ensure_settings_promo_loaded(self):
        if self._settings_promo_loaded or self._settings_promo_loading:
            return
        self._settings_promo_loading = True
        if hasattr(self, 'promo_placeholder_label'):
            self.promo_placeholder_label.config(text="圖片載入中...")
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
                    self.promo_placeholder_label.config(text="圖片稍後重試")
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
        ttk.Label(self.promo_frame, text="圖片載入失敗", foreground="red").pack(pady=6)
        logging.error(f"Promo image UI update failed: {error}")
