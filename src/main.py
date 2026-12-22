# -*- coding: utf-8 -*-
# =============================================================================
# 由 scripts/transform_pyw.py 自動生成。
# 重構自 _originals/中國醫皮膚科主程式.pyw
# 共用基底已抽出至 cmuh_common/，本檔僅保留業務邏輯（UI、抓網、熱鍵等）。
# =============================================================================
# [perf r5] PEP 563：讓所有型別註解(含函式簽章的 `session: "_RequestsSession"`)變成字串、
# 延後求值。這樣才能把重量級的 requests/urllib3/bs4 import 從模組頂層(splash 之前)延後到
# AutomationApp.__init__(splash 之後)，加快感知啟動。本檔無 get_type_hints/dataclass，
# 不會被 PEP 563 影響。
from __future__ import annotations

import os
import sys

# 把 src/ 加到 sys.path，讓 cmuh_common / network / hotkey / ui / clock 子套件可用
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# === cmuh_common 共用基底 ===
from cmuh_common.version import CURRENT_VERSION
from cmuh_common.his_memo_port import HisMemoPort, memo_written_back_intact
from cmuh_common.paths import (
    HANDSHAKE_READY, HANDSHAKE_WAITING_MUTEX,
    OWNER_OTHER, OWNER_SELF, OWNER_UNKNOWN, SPAWN_RECOVERY_FAILED,
    get_app_dir, get_logs_dir, get_settings_dir, get_conf_path, mutex_retry_sec,
    restart_handshake_active, restart_handshake_signal, restart_self,
)
from cmuh_common.win32_safe import call_with_timeout, WIN_ENUM_TIMEOUT_SEC
from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json
from cmuh_common.atomic_io import (  # noqa: E402
    MultiWriteError, atomic_write_json_multi as _atomic_write_json_multi,
)
from cmuh_common.atomic_io import safe_load_json_ex as _safe_load_json_ex
from cmuh_common.config_io import load_json_dict, load_json_list
from cmuh_common.app_settings import (
    settings_recovery_incomplete as _settings_recovery_incomplete,
    unprovable_settings as _settings_unprovable,
    load_doctors_settings as _load_doctors_settings,
    doctors_overwrite_done_write as _doctors_overwrite_done_write,
    clear_load_failed as _clear_settings_load_failed,
    settings_load_failed as _settings_load_failed,
    stamp_r_doctor_revision as _stamp_r_doctor_revision,
    load_r_doctor_settings as _load_r_doctor_settings,
    load_threshold_settings as _load_threshold_settings,
)
from cmuh_common.cache_state import (
    build_master_schedule_index,
    decode_date_keys as _decode_cache_date_keys,
    save_json_cache,
)
from cmuh_common.master_schedule_cache import (
    load_master_schedule_cache,
    refresh_master_schedule_if_needed,
)
from cmuh_common.refresh_policy import (
    partition_doctors_for_refresh_batches as _partition_refresh_batches,
)
from cmuh_common.threshold_policy import (
    DEFAULT_THRESHOLDS,
    build_doctor_threshold_map,
    is_near_alert_threshold,
    validate_threshold_entry,
)
from cmuh_common import his_contract as _HIS_CONTRACT
from cmuh_common import mail_contacts as _mail_contacts
from cmuh_common.alert_dedupe import AlertDeduper as _AlertDeduper
from cmuh_common.patient_locator import (
    INDEX_FILENAME as _LOCATOR_INDEX_FILENAME,
    MAX_CONTROLS_TO_SCAN as _LOCATOR_MAX_CONTROLS,
    SCAN_PER_CONTROL_TIMEOUT_MS as _LOCATOR_CONTROL_TIMEOUT_MS,
    SCAN_TOTAL_BUDGET_SEC as _LOCATOR_SCAN_BUDGET_SEC,
    format_for_log as _format_patient_locator_safe,
    append_index as _append_locator_index,
    format_for_alert as _format_patient_locator,
    parse_banner as _parse_patient_banner,
)
from cmuh_common.settings_defaults import (
    SETTINGS_GROUPS,
    developer_alert_recipients as _developer_alert_recipients_shared,
    F8_QUICK_TEXT_DEFAULT as _F8_QUICK_TEXT_DEFAULT,
    describe as _describe_settings_default,
    group as _settings_group,
    restore_defaults as _restore_settings_defaults,
)
from cmuh_common.clinic_state import (
    CLINIC_ROOM_COUNT,
    DEFAULT_CLINIC_ROOMS,
    apply_newly_completed,
    build_dynamic_state,
    clinic_dynamic_state_key,
    clinic_dynamic_today_str,
    matching_state_keys,
    new_clinic_tracker,
    normalize_clinic_rooms,
    prune_states_for_today,
    restore_tracker_from_state,
    state_matches,
)
from cmuh_common.clinic_history import (
    all_time_average_text,
    historical_duration_totals,
    last_closing_time as _history_last_closing_time,
    monthly_slot_metric_avgs as _history_monthly_slot_metric_avgs,
    prev_session_closing_clock as _history_prev_session_closing_clock,
    remove_doctor_history,
    prune_history_rows as _prune_history_rows,
    upsert_session_stat,
)
from cmuh_common.platform_win import (
    run_as_admin, set_dpi_awareness, set_app_user_model_id,
    get_primary_monitor_size,
    place_tk_window_on_preferred_monitor,
)
from cmuh_common.notifications import (
    show_windows_notification, show_windows_notification_async, show_winotify_toast)
from cmuh_common.window_icon import apply_tk_window_icon as _apply_tk_window_icon
from cmuh_common.contract_canary import (
    ACTION_NOTIFY as _CANARY_ACTION_NOTIFY,
    ACTION_PROCEED as _CANARY_ACTION_PROCEED,
    BASELINE_FILENAME as _CANARY_BASELINE_FILENAME,
    POLICY_NOTIFY_ONLY as _CANARY_POLICY_NOTIFY_ONLY,
    ContractBaseline as _ContractBaseline,
    compare_fingerprint as _canary_compare,
    policy_action as _canary_policy_action,
)
from cmuh_common.course_value import (
    CourseReadResult as _CourseReadResult,
    OK_EMPTY as _COURSE_OK_EMPTY,
    OK_VALUE as _COURSE_OK_VALUE,
    NOT_FOUND as _COURSE_NOT_FOUND,
    READ_FAILED as _COURSE_READ_FAILED,
    classify_course_value as _classify_course_value,
    normalize_course_value as _normalize_course_value,
)
from cmuh_common.audit_events import (
    # [P2-03] 稽核帳本的 value/detail 只收這些型別 —— 自由文字進不去(理由見該模組)
    render as _ev_render,
    to_field_payload as _ev_to_field_payload,
    Code as _EvCode,
    Measure as _EvMeasure,
    Observed as _EvObserved,
    Reason as _EvReason,
    Redacted as _EvRedacted,
    Transition as _EvTransition,
)
# [P2-06 分層第三刀 2026-07-31] 11 個純函式搬回【已經擁有那個概念的模組】。
#   不開雜物檔：分層的意義是「東西在該在的地方」，不是「main.py 變短」。
#   照樣只搬家、不改呼叫端（沿用舊的私有名）。
# [P2-06 第五刀(a) 第二批 2026-08-02] 勿擾窗判斷與「已寄止掛信」紀錄搬出 AutomationApp
# （兩支都完全不碰 self）。搬的過程中發現讀檔失敗會把紀錄整批覆蓋掉，一併修掉。
from cmuh_common.alert_state import (
    PENDING_EXPIRE as _PENDING_EXPIRE,
    PENDING_FILENAME as _ALERT_PENDING_FILENAME,
    PENDING_MAX_AGE_SEC as _ALERT_PENDING_MAX_AGE_SEC,
    PENDING_PROMOTE as _PENDING_PROMOTE,
    PENDING_RELEASE as _PENDING_RELEASE,
    decide_pending as _decide_alert_pending,
    is_within_dnd_window as _is_within_dnd_window,
    is_suppressing as _alert_pending_is_suppressing,
    load_alert_email_sent as _load_alert_email_sent_from,
    load_alert_pending as _load_alert_pending_from,
    new_pending_entry as _new_alert_pending_entry,
    pending_for_save as _alert_pending_for_save,
    same_pending_generation as _same_alert_pending_gen,
    records_for_save as _alert_records_for_save,
)
from cmuh_common.tk_stability import (
    ThrottledExceptionLog as _ThrottledExceptionLog,
    pump_log_records as _pump_log_records,
)
from cmuh_common.tk_widgets import (
    apply_calendar_slot_state as _apply_calendar_slot_state_to,
    config_if_changed as _config_if_changed,
)
from cmuh_common.appt_utils import (
    build_east_weekday_index as _build_east_weekday_index,
    east_index_has_other as _east_index_has_other,
    reg52_docno_for_dayoff_table as _reg52_docno_for_dayoff_table,
)
from cmuh_common.his_window import (
    get_window_text_with_timeout as _his_title_of,
)
from cmuh_common.platform_win import (
    tick_delta as _tick_delta,
)
from cmuh_common.refresh_policy import (
    clinic_refresh_seconds as _clinic_refresh_seconds,
    reg64_micro_ttl_seconds as _reg64_micro_ttl_seconds,
)
from cmuh_common.uvb_dose import (
    format_dose_and_count as _fmt_uvb_dc,
)
from cmuh_common.retention import default_rules as _retention_default_rules
# [P2-06 分層第四刀 2026-08-01] reg52/院方掛號頁的 HTML 解析器搬到
# cmuh_common/reg52_parse.py（10 個純函式 + 6 條 regex 常數）。
# 只搬家、不改呼叫端（沿用舊的私有名）。
from cmuh_common.reg52_contract import (
    classify_dayoff_html as _classify_dayoff_html,
    classify_main_html as _classify_main_html,
)
from cmuh_common.reg52_parse import (
    _RE_COUNT_DIGIT,
    parse_main_hospital_schedule as _parse_main_hospital_schedule,
    parse_doctor_info_dayoff as _parse_doctor_info_dayoff,
    parse_east_fh1_schedule as _parse_east_fh1_schedule,
    parse_huihe_schedule as _parse_huihe_schedule,
    parse_huisheng_schedule as _parse_huisheng_schedule,
    parse_tcmc_schedule as _parse_tcmc_schedule,
    parse_branch_schedule as _parse_branch_schedule,
    parse_auh_reg52_schedule as _parse_auh_reg52_schedule,
    parse_appt_item_for_alert as _parse_appt_item_for_alert,
)
# [P2-06 分層第四刀(b) 2026-08-01] 外部來源的韌性層（TTL 快取／解析快取／
# 熔斷器／來源退避節流）連同它們自己的模組級狀態搬到
# cmuh_common/fetch_resilience.py。只搬家、不改呼叫端。
from cmuh_common.fetch_resilience import (
    _cache_get,
    _cache_set,
    _parse_cache_get,
    _parse_cache_set,
    _source_backoff_allow,
    _source_backoff_fail,
    _source_backoff_success,
    _source_throttle_allow,
)
# [P2-06 分層第四刀(b) 2026-08-01] session 註冊表與院外 reg52 抓取搬出去。
# 只搬家、不改呼叫端（沿用舊的私有名）。
from cmuh_common.http_session_registry import (
    _atexit_clear_thread_local_sessions,
    _register_reg_session,
    _session_http_guard,
)
from cmuh_common.reg52_fetch import (
    _get_thread_local_reg52_session,
    transport_note,
    AUH_DOCTOR_DOCNO_MAP,
    REG52_AUH_TTL_SECONDS,
    REG52_EXTERNAL_BACKOFF_BASE_SECONDS,
    REG52_EXTERNAL_BACKOFF_MAX_SECONDS,
    REG52_STALE_CACHE_SECONDS,
    _fetch_auh_reg52_html,
    _fetch_east_district_reg52_html,
    _fetch_huihe_reg52_html,
    _fetch_huisheng_reg52_html,
    _fetch_tcmc_reg52_html,
)
# [P2-06 第四刀(c) 2026-08-01] 主院 session getter 併進 reg52_fetch；
# 「該不該去分院抓」的政策獨立成 reg52_branch_policy。只搬家、不改呼叫端。
from cmuh_common.reg52_branch_policy import (
    _should_fetch_east_district_reg52,
    _should_fetch_huihe_reg52,
    _should_fetch_huisheng_reg52,
    _should_fetch_tcmc_reg52,
)
from cmuh_common.action_ledger import (
    LEDGER_FILENAME as _LEDGER_FILENAME,
    OUTCOME_FAILED as _LEDGER_FAILED,
    OUTCOME_MISMATCH as _LEDGER_MISMATCH,
    OUTCOME_OK as _LEDGER_OK,
    OUTCOME_SKIPPED as _LEDGER_SKIPPED,
    OUTCOME_SUBMITTED_UNVERIFIED as _LEDGER_SUBMITTED,
    SURFACE_HIS_FIELD as _LEDGER_HIS_FIELD,
    SURFACE_HIS_MENU as _LEDGER_HIS_MENU,
    ActionLedger as _ActionLedger,
)
from cmuh_common.logging_setup import attach_queue_handler
from cmuh_common.bounded_executor import BoundedThreadPoolExecutor, RejectedExecutionError
from cmuh_common.outpatient_refresh_lifecycle import OutpatientRefreshLifecycle, RefreshRun
from cmuh_common.http_client import is_internal as _is_internal
from cmuh_common.ui_messages import (
    UiStatusMessage, UiRefreshTickMessage, UiClinicDataMessage, UiMasterScheduleMessage,
    UiDutyDoctorMessage, UiSaturdayDutyDoctorMessage, UiTodayVsMessage, UiSaturdayVsMessage,
    UiClockStatusMessage, UiAlertInfoMessage, UiAlertErrorMessage, UiMessage, put_ui_message,
    UiToggleFloatingClinicMessage,
)
from cmuh_common.deps_runtime import ensure_dependencies as _ensure_deps_runtime
from cmuh_common.single_instance import (
    INSTANCE_ACQUIRED, INSTANCE_ALREADY_RUNNING, INSTANCE_UNKNOWN,
    acquire_single_instance, release_single_instance,
)
from cmuh_common import program_launcher as _pl
from cmuh_common.program_launcher import (
    kill_orphan_chromedriver as _pl_kill_orphan_chromedriver,
    launch_helper_script as _pl_launch_helper_script,
    open_local_program as _pl_open_local_program,
    open_url as _pl_open_url,
)
from cmuh_common.clinic_store import (
    hist_avg_light as _cs_hist_avg_light,
    load_clinic_settings as _cs_load_clinic_settings,
    save_light_sample as _cs_save_light_sample,
)
from cmuh_common.duty_summary import build_duty_summary_parts
from cmuh_common.abbrev_engine import (
    AbbrevEngine,
    AbbrevConfig,
    DEFAULT_ITEMS as ABBREV_DEFAULT_ITEMS,
    IME_SKIP_NATIVE,
    MAX_ABBREV_LENGTH,
    ensure_config_file as ensure_abbrev_config_file,
    load_config as load_abbrev_config,
    save_config as save_abbrev_config,
    sort_abbrev_items,
)
# 【重構 2026-05-21】熱鍵座標縮放（原本 main.py 用 _scaled_xy 卻沒定義 — 潛在 NameError）
from cmuh_common.hotkey_scaling import (  # noqa: E402
    configure_hotkey_scaling,
    _scaled_xy,
)
from cmuh_common.hotkey_guardian import (
    GUARDIAN_INTERVAL_SEC,
    PROBE_VK,
    is_hook_probe_failure_confirmed,
    should_auto_restart_for_dead_hook,
    should_bypass_foreground_guard,
    should_emit_interrupt,
    should_emit_idle_status,
    should_probe_hook_health,
    should_show_busy_notice,
    system_idle_seconds,
)
# 【重構 2026-05-21】門診預約合併純函式（與 scheduler.py 共用）
from cmuh_common.appt_utils import (  # noqa: E402
    appointment_data_count as _appointments_data_count,
    _appt_dict_ext_branch,
    _calendar_branch_sort_rank,
    _strip_ext_appointments,
    _merge_appointments_by_date,
    _merge_dayoff_overrides,
)

# === 依賴清單（與原檔一致；指紋由 deps_runtime 處理）===
REQUIRED_LIBS = [
    ("requests", "requests"),
    ("beautifulsoup4", "bs4"),
    ("lxml", "lxml"),
    ("selenium", "selenium"),
    ("keyboard", "keyboard"),
    ("pyautogui", "pyautogui"),
    ("schedule", "schedule"),
    ("psutil", "psutil"),
    ("Pillow", "PIL"),
    ("pystray", "pystray"),
    ("pywin32", "win32gui"),
    ("sv-ttk", "sv_ttk"),  # [UI 美化] Sun Valley 主題：原生 Win11 風格
]
_ensure_deps_runtime(REQUIRED_LIBS, bootstrap=True)

# === BASE_DIR / SETTINGS_DIR 沿用原語意 ===
BASE_DIR = get_app_dir()
SETTINGS_DIR = get_settings_dir()

# === [雙軌相容] _set_windows_dpi_awareness / _set_windows_app_user_model_id 兼容名 ===
_set_windows_dpi_awareness = set_dpi_awareness
_set_windows_app_user_model_id = set_app_user_model_id

# === 線上更新（取代原 UPDATE_MANIFEST + check_and_update）===
from cmuh_common import updater as _updater_mod  # noqa: E402
from cmuh_common.update_policy import AUTO_UPDATE_CHECK_TIMES  # noqa: E402


# 【清理 2026-05-21】sys / os 已於檔首 import（line 7-8 為 sys.path 操作需要），這裡不重覆
import subprocess
import shutil
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

# =============================================================================
# [開機前導] 自動依賴安裝與進度條介面 (Dependency Installer UI)
# =============================================================================
import ctypes
from ctypes import wintypes
import logging
import random
import re
import schedule
from collections import defaultdict, deque
from copy import deepcopy
from concurrent.futures import ALL_COMPLETED, ThreadPoolExecutor, as_completed, wait
from datetime import date, datetime, timedelta, time as dt_time
from queue import Empty, Queue
from typing import TYPE_CHECKING, Any, Callable, NotRequired, Optional, TypedDict

class DoctorConfig(TypedDict):
    name: str
    doc_no: str
    notifications: NotRequired[bool]


# --- 延遲載入 pyautogui / keyboard（啟動後由 AutomationApp.load_heavy_modules 填入）---
class HotkeyModules:
    __slots__ = ("pyautogui", "keyboard")

    def __init__(self) -> None:
        self.pyautogui: Any = None
        self.keyboard: Any = None


hotkey_modules = HotkeyModules()


def _show_launch_error(outcome) -> None:
    """[P2-06 第五刀(a)] 把 `LaunchOutcome` 呈現給使用者。

    ★UI 只留在這裡★ `cmuh_common.program_launcher` 刻意不碰 tkinter：那些函式的
    真正邏輯（要跑哪個腳本、單一實例怎麼判、哪種錯誤算哪種）原本只能靠開 Tk 視窗
    才測得到，實務上等於沒測。現在那層回傳結果、這裡負責彈窗，行為不變。

    `already_running` 是刻意不啟動（正常狀況）→ 靜默，跟搬家前一樣不彈窗。
    """
    if outcome.failed:
        messagebox.showerror(outcome.error_title, outcome.error_message)


def _retention_rules() -> list:
    """[P2-06 第三刀] 內容搬到 `cmuh_common.retention.default_rules`。

    那邊改成【收 settings_dir】—— 三個 rule builder 本來就都收路徑，這樣才一致，
    也才測得到（不必去 monkeypatch 設定目錄）。這裡只負責補上本機的設定目錄。
    """
    return _retention_default_rules(get_settings_dir())

def safe_unhook_all_hotkeys(keyboard_backend=None) -> bool:
    """拔掉所有全域 hook。回 True=確實拔掉;False=`unhook_all()` 自己拋了例外。

    [R8-P2 外審 r1] 舊版只回 None、把例外吞成 warning —— 對「關程式」的呼叫端無所謂,
    但對「註冊交易 rollback」而言,★rollback 靜默失敗 = 半套熱鍵留在 registry 裡★,
    正是那一批要消滅的狀態。所以要回報;呼叫端決定要不要在乎。
    """
    try:
        backend = keyboard_backend if keyboard_backend is not None else hotkey_modules.keyboard
        if backend is not None:
            backend.unhook_all()
        return True
    except Exception as e:
        logging.warning(f"Failed to unhook hotkeys cleanly: {e}")
        return False


def _read_hotkey_foreground_window() -> tuple[int, str] | None:
    """Read only the foreground identity needed by the clinical hotkey guard."""
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd:
        return None
    cls_buf = ctypes.create_unicode_buffer(64)
    ctypes.windll.user32.GetClassNameW(hwnd, cls_buf, 64)
    return hwnd, cls_buf.value


# [2026-11-03] F 鍵改以單鍵 scan code 觸發後,「只有單按才算」改查 OS 實體按鍵狀態:
# Shift/Ctrl/Alt/左右 Win 任一按著就不是單按(與舊 add_hotkey 的組合鍵語意一致)。
# 狀態在 hook 執行緒、事件入佇列前拍快照,存在事件物件的這個屬性上(見 setup_hotkeys)。
_HOTKEY_MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C)
_HOTKEY_MODIFIER_SNAPSHOT_ATTR = "cmuh_modifier_held"


def _hotkey_modifier_held() -> bool:
    """觸發當下是否實際按著 Ctrl/Alt/Shift/Win。讀不到 OS 狀態時視為沒按(不擋熱鍵)。"""
    try:
        get_state = ctypes.windll.user32.GetAsyncKeyState
    except Exception:
        return False
    return any(get_state(vk) & 0x8000 for vk in _HOTKEY_MODIFIER_VKS)


# 熱鍵被前景/修飾鍵守衛略過時的 INFO 紀錄節流(每鍵 30 秒一筆),讓「按了沒反應」在
# 正式 log 看得到原因,又不會因連按洗版。
_HOTKEY_SKIP_LOG_INTERVAL_SEC = 30.0
_hotkey_skip_log_last: dict[str, float] = {}


def _log_hotkey_skip(key_name: str, reason: str, *args: object) -> None:
    now = time.monotonic()
    if now - _hotkey_skip_log_last.get(key_name, float("-inf")) < _HOTKEY_SKIP_LOG_INTERVAL_SEC:
        logging.debug("[hotkey] %s 未執行:" + reason, key_name, *args)
        return
    _hotkey_skip_log_last[key_name] = now
    logging.info("[hotkey] %s 未執行:" + reason, key_name, *args)

# 總覽門診表「本科主診間」:A101→A102→A103→A104→A105(自家固定診間)。語意:
#   1) [2026-11-03 user] 醫師列一律在名字後標診間(例「沈冠宇(101診)」);這五間顯示時
#      去掉 A 前綴(A101診→101診,與門診動態 101~105 一致),其餘診間照原字串顯示。
#      (取代 2026-06-19「本科主診間不標診間號」)
#   2) 排序依此序在最前 → 本院其他診間 → 分院最後。
# [2026-06-19] 院方診間改號(舊 181/182診 → A101/A102/A103診);此處只認門診表顯示用的實體診間字串。
# [2026-06-29] 本科固定診擴為 5 間,加入 A104診、A105診 → 這兩診醫師不再被當他科借診誤標「(診間)」、
#              排序緊接 A103 之後(與門診動態診間 101/102/103/104/105 一致)。
# 註:room 由 _RE_ROOM(ASCII 括號+英數)擷取,reg52 多年來都回半形(舊 \(\d+診\) 正常運作),
#     故此處直接 exact match;若實機出現大小寫/全形變體再依實際字串調整(同 _RE_ROOM 維護點)。
_OVERVIEW_PRIMARY_ROOMS = ("A101診", "A102診", "A103診", "A104診", "A105診")


def _overview_room_label(room: str) -> str:
    """總覽醫師列名字後的診間標示:本科主診間去 A 前綴,其餘照原字串。"""
    if room in _OVERVIEW_PRIMARY_ROOMS:
        return room[1:]
    return room

_RE_CLINIC_DOCTOR        = re.compile(r"醫師[：:]\s*(\S+)")
_RE_CLINIC_CLOSED        = re.compile(r"\(已關診\)|（已關診）")
_RE_CLINIC_CLOSE_LINE    = re.compile(r"診間目前燈號\s*[：:]\s*\d+[^\n\r]*已關診")
_RE_CLINIC_END_TIME      = re.compile(r"應診時間[：:]\s*[\d]+\s*~\s*(\d{4})")
_RE_CLINIC_LIGHT_NUM     = re.compile(r"診間目前燈號\s*[：:]\s*(\d+)")
_RE_DIGITS_ONLY          = re.compile(r"\D")

# [O16] 預編譯 soupsieve CSS selector（hot path: _parse_main_hospital_schedule 每醫師呼叫 1 次）
# 用 lazy-init 避免 import 順序問題（soupsieve 在 bs4 之後 import）
_CSS_SELECTORS_CACHE: dict = {}


def _css(selector: str):
    """[O16] 取得已編譯的 soupsieve CSS selector（一次編譯，永久重用）。"""
    cached = _CSS_SELECTORS_CACHE.get(selector)
    if cached is not None:
        return cached
    try:
        import soupsieve  # type: ignore[import-untyped]
        compiled = soupsieve.compile(selector)
        _CSS_SELECTORS_CACHE[selector] = compiled
        return compiled
    except Exception:
        # soupsieve 不可用或編譯失敗 → fallback 回字串（呼叫 .select 時 bs4 會自己處理）
        _CSS_SELECTORS_CACHE[selector] = selector
        return selector

# ---------------------------
# --- [修改] Log 處理器：改為 Queue 模式 (防止 UI 卡死) ---
# --- 2. 全域設定與日誌 ---
LOG_FILE = os.path.join(get_logs_dir(BASE_DIR), 'automation_ui.log')  # 絕對路徑;[2026-12-10] 放在 <app>/logs

# [修正] 改用 RotatingFileHandler，防止長期運行將磁碟空間耗盡
from logging.handlers import RotatingFileHandler
try:
    _rotating_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 每個 log 最大 5MB
        backupCount=3,              # 保留最近 3 個備份 (共最多 15MB)
        encoding='utf-8',
        delay=True,                 # 延遲開檔，略減啟動 I/O（Py3.9+）
    )
except TypeError:
    _rotating_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding='utf-8',
    )
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(threadName)s: %(message)s',
    handlers=[_rotating_handler]  # .pyw 無 console 視窗，StreamHandler 無作用且浪費資源
)


# [G] urllib3 「Connection pool is full」聚合：原本每次都印一筆 → 改每小時聚合
# urllib3.connectionpool 日誌等級 WARNING 印 "Connection pool is full, discarding..."
# 訊息。它意味著連線洩漏或 worker 太多。聚合避免洗 log，且每小時提示計數。
class _ConnPoolFullAggregator(logging.Filter):
    """攔截 urllib3.connectionpool 的 "Connection pool is full" 訊息。
    第 1 筆讓它過 (使用者看得到問題)，後續 1 小時內全部 swallow + 計數，
    過 1 小時印一筆 summary。
    """
    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self._first_seen = 0.0
        self._count_since_summary = 0
        self._last_summary = 0.0

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        if "Connection pool is full" not in msg:
            return True
        now = time.time()
        with self._lock:
            self._count_since_summary += 1
            if self._first_seen == 0.0:
                self._first_seen = now
                return True  # 第一筆讓使用者看見
            if now - self._last_summary > 3600:
                # 過 1 小時，印一筆 summary
                logging.warning(
                    "[urllib3 pool] 過去 1 小時共 %d 筆「Connection pool is full」"
                    "已聚合 (原本每筆都會 print)。如果頻率過高 (>100/小時) "
                    "代表 worker 太多或連線洩漏",
                    self._count_since_summary)
                self._count_since_summary = 0
                self._last_summary = now
            return False  # swallow 重複的


# 【清理 2026-05-21】threading 已在檔首 import；try/except 是死分支
_cp_filter = _ConnPoolFullAggregator()
logging.getLogger("urllib3.connectionpool").addFilter(_cp_filter)

# [perf r5] 重量級網路相依(requests/urllib3/bs4 累計約 400-500ms)原本在此模組頂層、
# 也就是 splash 視窗出現「之前」同步 import → 使用者按下圖示後約 0.5s 畫面全黑無回饋。
# 改為延後到 AutomationApp.__init__ 開頭(splash 之後)才載入，讓「正在初始化…」提早數百 ms
# 出現。模組頂層與 def 簽章預設值都不使用這些名稱(只有函式 body 用，跑在 __init__ 之後)，
# 加上檔首 `from __future__ import annotations` 讓 `session: "_RequestsSession"` 註解變字串、
# def 時不求值，故可安全延後。以下先佔位為 None，由 _ensure_network_imports() 填入模組全域。
if TYPE_CHECKING:
    # 型別檢查期(pyright)：看到真實模組型別，讓 requests.Session()/BeautifulSoup() 等
    # 呼叫都能正確解析。執行期不在此 import。
    import requests
    from bs4 import BeautifulSoup
    from requests import Session as _RequestsSession
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
else:
    # 執行期佔位，由 _ensure_network_imports() 在 splash 之後才真正 import 並填入。
    requests = None
    BeautifulSoup = None
    HTTPAdapter = None
    Retry = None
_network_imports_ready = False


def _ensure_network_imports():
    """延後載入 requests/urllib3/bs4 並填入模組全域(冪等)。在 splash 顯示後、任何網路
    呼叫之前(AutomationApp.__init__ 開頭)呼叫一次。缺件時跳 MessageBox 並 sys.exit(1)
    (與原模組頂層 try/except 行為一致)。"""
    global requests, BeautifulSoup, HTTPAdapter, Retry, _network_imports_ready
    if _network_imports_ready:
        return
    try:
        import requests as _requests
        # --- [修正] SSL 驗證策略：只對已知院內主機關閉驗證，外部主機保持驗證 ---
        # 全域停用 verify=False 是安全漏洞。改為只對院內 IP/域名例外。
        from urllib3.exceptions import InsecureRequestWarning
        _requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)
        from requests.adapters import HTTPAdapter as _HTTPAdapter
        from urllib3.util.retry import Retry as _Retry
        from bs4 import BeautifulSoup as _BeautifulSoup
    except ImportError as e:
        missing_module = str(e).split("'")[1] if "'" in str(e) else str(e)
        error_message = f"缺少必要的模組: {missing_module}\n\n請打開命令提示字元(cmd)並執行:\npip install {missing_module}"
        logging.critical(error_message)
        ctypes.windll.user32.MessageBoxW(0, error_message, "模組錯誤", 0x10)
        sys.exit(1)
    requests = _requests
    HTTPAdapter = _HTTPAdapter
    Retry = _Retry
    BeautifulSoup = _BeautifulSoup
    _network_imports_ready = True

# --- 3. 門診與醫師設定 ---
DOCTORS = []
DOCTOR_NAMES = []

GENERAL_ALERT_THRESHOLD = 60


REFRESH_QUERY_BATCH_1 = ("張廖年峰", "吳伯元", "陳駿升")
REFRESH_QUERY_BATCH_2 = ("謝佳陵", "方心禹", "沈冠宇")

def partition_doctors_for_refresh_batches(doctors):
    return _partition_refresh_batches(
        doctors,
        first_batch_names=REFRESH_QUERY_BATCH_1,
        second_batch_names=REFRESH_QUERY_BATCH_2,
    )

HOTKEY_SUPPORTED_RESOLUTIONS = ((1920, 1080), (1280, 1024), (1024, 768))
_HOTKEY_BASE_SIZE = {
    "1920x1080": (1920, 1080),
    "1280x1024": (1280, 1024),
    "1024x768": (1024, 768),
}
# --- 4. 全域執行緒控制事件 ---
stop_event_automation = threading.Event()
stop_event_main = threading.Event()

class SubsystemInterrupted(Exception): pass

# --- [新增] 系統閒置時間偵測結構 ---
import contextlib
_dummy_lock = contextlib.nullcontext()  # fallback 鎖，供無鎖環境使用


_duty_tls = threading.local()
_reg64_tls = threading.local()
# ★[2026-08-10 外審 SB #2/#3輪] reg52 fetch 容量:有界取得 + 世代隔離回收★
#
# 問題一(第2輪):兩個許可若都被卡在 native 呼叫的 worker 抱走(requests
# timeout 管不到的那種),age takeover 開出的新 worker 會在【無限期的
# acquire】上排隊 —— 接管等於沒接管。→ 有界等待(45s ≪ 900s 接管門檻)。
#
# 問題二(第3輪):等不到之後呢?
# ① 逾時不可以拋 RequestException:那會走進 `_source_backoff_fail`,把
#   【本地容量問題】記成【遠端失敗】—— 許可恢復後還被自己加的 backoff
#   拖延。改拋 `Reg52BackoffActive`(既有語意=「這一刻不該打遠端,走快取」,
#   它的 handler 不記 backoff)。
# ② 許可被抱死的話,每一輪 takeover 都只能退化成快取,容量永遠回不來。
#   → 偵測「有持有者超過 _REG52_SLOT_WEDGED_SEC」就【棄置整個 semaphore
#   換新的】:殭屍之後 release 到被棄置的舊物件上,不影響新容量。
#   代價:換代瞬間對掛號站的併發上限暫時 2+2 —— 有界(換代條件要求
#   持有 >5 分鐘,新 holders 表是空的,不會連環換代)。
_REG52_FETCH_SLOT_TIMEOUT_SEC = 45.0
_REG52_SLOT_WEDGED_SEC = 300.0
# ★[外審 SB 第4輪] 換代要有上限★ 卡死的根因(DNS/防毒掛鉤)若持續存在,
# 每次換代 = 再棄置 2 條 native thread + 佔死 1 個 bg_executor worker
# (共 10 個)—— 無上限的話幾小時就把 executor 吃光,回到「永久舊資料但
# UI/heartbeat 都活著」。到頂就不再換,改升級到既有的重啟路徑
# (重啟是唯一能終結 native-wedged thread 的手段)。
_REG52_SLOT_EPOCH_CAP = 3
_reg52_slot_lock = threading.Lock()
_reg52_slot_state: dict = {
    "sema": threading.Semaphore(2),
    "holders": {},        # token(object) -> 取得時的 monotonic
    "epoch": 0,
}


def _reg52_slot_reclaim_if_wedged() -> bool:
    """有持有者抱著許可超過門檻 → 棄置舊 semaphore、換新容量。→ 有沒有換。

    ★呼叫端必須已持有 _reg52_slot_lock★
    """
    now = time.monotonic()
    holders = _reg52_slot_state["holders"]
    wedged = [t0 for t0 in holders.values()
              if (now - t0) > _REG52_SLOT_WEDGED_SEC]
    if not wedged:
        return False
    if _reg52_slot_state["epoch"] >= _REG52_SLOT_EPOCH_CAP:
        # ★到頂★ 根因還在,再換只是多洩兩條 native thread。標記起來,
        #   由主緒的 takeover 路徑升級到重啟(這裡是模組層,拿不到 self)。
        if not _reg52_slot_state.get("exhausted"):
            _reg52_slot_state["exhausted"] = True
            logging.critical(
                "[refresh] reg52 容量已換代 %d 次仍持續被抱死 → 不再換代"
                "(避免 native thread 無上限堆積);等待重啟升級",
                _reg52_slot_state["epoch"])
        return False
    _reg52_slot_state["sema"] = threading.Semaphore(2)
    _reg52_slot_state["holders"] = {}
    _reg52_slot_state["epoch"] += 1
    logging.error(
        "[refresh] reg52 fetch 許可被抱死 >%.0fs(%d 個)→ 棄置舊 semaphore、"
        "換第 %d 代新容量(殭屍恢復後 release 到舊物件,無影響)",
        _REG52_SLOT_WEDGED_SEC, len(wedged), _reg52_slot_state["epoch"])
    return True


@contextlib.contextmanager
def _acquire_reg52_fetch_slot(timeout: float = _REG52_FETCH_SLOT_TIMEOUT_SEC):
    with _reg52_slot_lock:
        sema = _reg52_slot_state["sema"]
    acquired = sema.acquire(timeout=timeout)
    if not acquired:
        with _reg52_slot_lock:
            if sema is _reg52_slot_state["sema"]:
                replaced = _reg52_slot_reclaim_if_wedged()
            else:
                replaced = True          # 別人剛換過 → 直接用新的再試
            sema = _reg52_slot_state["sema"]
        acquired = replaced and sema.acquire(timeout=timeout)
        if not acquired:
            # ★本地容量問題,不是遠端失敗★ 不可以進 backoff 記帳。
            raise Reg52BackoffActive(
                f"reg52 fetch slot 等不到(>{timeout:.0f}s,無被抱死的許可"
                "可回收)→ 本輪走快取,不打遠端、不記遠端 backoff")
    token = object()
    with _reg52_slot_lock:
        if sema is _reg52_slot_state["sema"]:
            _reg52_slot_state["holders"][token] = time.monotonic()
    try:
        yield
    finally:
        sema.release()
        with _reg52_slot_lock:
            _reg52_slot_state["holders"].pop(token, None)

# =============================================================================
# [O9] IPv4-only 連線（只對院外醫療系統 host 生效）
# 原因：Windows 預設 IPv4+IPv6 雙堆疊；院外（auh/east/huisheng）若 DNS 解析到
# IPv6 但實際不通，會先試 IPv6 失敗後再試 IPv4，造成每次連線多 2 秒延遲。
# 解法：對 IPV4_ONLY_HOSTS 內的 host 強制只用 IPv4。
# 安全：GitHub、Wikipedia 等仍使用預設雙堆疊（不影響其它連線）。
# =============================================================================
import socket as _socket
from urllib3.util import connection as _urllib3_conn  # type: ignore[import-untyped]

# 院外醫療系統（IPv6 通常不通；強制 IPv4 + 只試前 1 個 IP，失敗 2s 內告終）
IPV4_ONLY_HOSTS = {
    "appointment.auh.org.tw",
    "appointment.cmuh.org.tw",       # 主院
    "forward01.cmuh.org.tw",         # 值班查詢
    "administration.cmuh.org.tw",    # 院內行政
    "10.20.8.47",                     # 內網打卡
    "61.66.117.10",                   # 惠盛 hs1
    "www.cmuh.cmu.edu.tw",           # 院方主站（master schedule）
}

#: [R3-P2-03] 這些 host 最多試幾個 IP。
#: ★原本只試 1 個 → 沒有備援★:第一個 A 記錄不通、其它還活著時,整台就被判成
#: 不通(院方主站與掛號系統都是多 A 的)。而當初改成 1 個是為了避免
#: 「N 個 IP × 逾時」累積成 21-42 秒。兩者要一起顧,所以取★有上限的多個★:
#: 最壞是 2 × 單次逾時(約 4 秒),仍遠低於原本的 21-42 秒,而備援回來了。
#: (不寫成「全部」是刻意的:CDN 可以回 5-10 個,那正是當初的病灶。)
IPV4_MAX_ADDRS = 2

_orig_create_connection = _urllib3_conn.create_connection
_orig_getaddrinfo = _socket.getaddrinfo

def _ipv4_first_only_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    """[O35 關鍵修正] 對 IPV4_ONLY_HOSTS 的 host 限制 DNS 結果為
    「IPv4 + 最多 `IPV4_MAX_ADDRS` 個 IP」。

    為何要 patch socket.getaddrinfo（而非只 patch urllib3）：
      urllib3.connection.HTTPConnection 在 module load 時就 import 了
      create_connection，後來在 urllib3.util.connection 上的 monkey-patch 對它無效。
      但 socket.getaddrinfo 是底層函式，所有 DNS 解析最終都走它，patch 它最可靠。

    效果：當 host 在 IPV4_ONLY_HOSTS：
      - 只回 IPv4 結果（跳過 IPv6 嘗試）
      - ★最多回前 `IPV4_MAX_ADDRS` 個 IP★（避免 N IP × timeout 累積，
        但保留備援 —— 只回 1 個等於「第一個 IP 掛了就整台不通」，
        外審 R3-P2-03）
      → AUH/east 不通時最壞約 4 秒 fail，不再 21-42s
    """
    try:
        if isinstance(host, str) and host in IPV4_ONLY_HOSTS:
            results = _orig_getaddrinfo(host, port, _socket.AF_INET, type, proto, flags)
            return results[:IPV4_MAX_ADDRS]
    except Exception:
        pass
    return _orig_getaddrinfo(host, port, family, type, proto, flags)


def _ipv4_aware_create_connection(address, *args, **kwargs):
    """[原方案，保留] 對 IPV4_ONLY_HOSTS 強制 AF_INET。"""
    try:
        host = address[0] if isinstance(address, tuple) else None
    except Exception:
        host = None
    if host and host in IPV4_ONLY_HOSTS:
        return _create_ipv4_connection(address, *args, **kwargs)
    return _orig_create_connection(address, *args, **kwargs)


def _create_ipv4_connection(address, *args, **kwargs):
    """socket 連線 wrapper：強制 AF_INET（IPv4 only）+ ★最多試前
    `IPV4_MAX_ADDRS` 個 IP★。

    【關鍵修正】DNS 解析常回傳多個 IP（CDN 5-10 個）。原版逐個試 IP，
    每個 timeout 2s × 10 個 = 20-40s 才失敗。
    ★但只試 1 個等於沒有備援★（外審 R3-P2-03）：第一個 A 不通、其它還活著時
    整台被判成不通。改成試前幾個 —— 最壞 2×逾時,備援回來了。
    """
    host, port = address
    addrs = _socket.getaddrinfo(host, port, _socket.AF_INET, _socket.SOCK_STREAM)
    if not addrs:
        raise OSError("getaddrinfo returns an empty list")
    err = None
    for af, socktype, proto, _canonname, sa in addrs[:IPV4_MAX_ADDRS]:
        sock = _socket.socket(af, socktype, proto)
        try:
            timeout = kwargs.get("timeout", _socket._GLOBAL_DEFAULT_TIMEOUT)
            if timeout is not _socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            source_addr = kwargs.get("source_address")
            if source_addr:
                sock.bind(source_addr)
            sock.connect(sa)
            return sock
        except OSError as e:
            err = e
            try:
                sock.close()
            except OSError:
                pass
    raise err if err is not None else OSError("no address to connect")


# ★[R3-P2-03] 刪掉了 `_create_ipv4_connection_OLD`★
#   它是「逐個試【所有】IP」的舊版,留著當 reference。現在正版已經是
#   「試前 `IPV4_MAX_ADDRS` 個」—— 那段死碼展示的正好是我們刻意設上限要避免
#   的行為(N×逾時累積 21-42 秒),留著只會讓下一個人以為那才是對的。
#   (它沒有任何呼叫端,git 歷史裡查得到。)

# [O35] 主要 patch：socket.getaddrinfo（所有 DNS 都走這個，最可靠）
_socket.getaddrinfo = _ipv4_first_only_getaddrinfo

# [備援] 也 patch urllib3.util.connection.create_connection（雙保險）
_urllib3_conn.create_connection = _ipv4_aware_create_connection
# 同時 patch urllib3.connection（HTTPConnection 在 module load 時 import 了 reference）
try:
    import urllib3.connection as _u3_conn_mod  # type: ignore[import-untyped]
    if hasattr(_u3_conn_mod, "create_connection"):
        _u3_conn_mod.create_connection = _ipv4_aware_create_connection
except Exception:
    pass


import atexit as _atexit_for_sessions
_atexit_for_sessions.register(_atexit_clear_thread_local_sessions)


def _get_thread_local_duty_session():
    s = getattr(_duty_tls, "session", None)
    if s is None:
        s = requests.Session()
        # 【效能 2026.05.20】retry total 2→1，避免 backoff 把首屏拖到 5-15s
        rtry = Retry(total=1, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
        s.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=4, max_retries=rtry))
        s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Referer": "https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx",
            "Connection": "keep-alive",
        })
        _register_reg_session(s)  # [v18] atexit cleanup
        _duty_tls.session = s
    return s


def _get_thread_local_reg64_session():
    s = getattr(_reg64_tls, "session", None)
    if s is None:
        s = requests.Session()
        # reg64 是高頻即時資料，逾時時優先快速返回，避免首屏卡在 retry。
        rtry = Retry(total=0, connect=0, read=0, redirect=0, status=0)
        s.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=4, max_retries=rtry))
        s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Connection": "keep-alive",
        })
        _register_reg_session(s)  # [v18] atexit cleanup
        _reg64_tls.session = s
    return s


def _make_forward01_duty_session():
    """單次值班查詢專用 Session（不設 _lock，可並行；每工作各用一個實例）。"""
    s = requests.Session()
    rtry = Retry(total=2, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(pool_connections=2, pool_maxsize=2, max_retries=rtry))
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Referer": "https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx",
        "Connection": "keep-alive",
    })
    return s


def check_stop():
    if stop_event_automation.is_set():
        raise SubsystemInterrupted("by F12 key press")
    with _hotkey_cancelled_threads_lock:
        if threading.get_ident() in _hotkey_cancelled_threads:
            raise SubsystemInterrupted("by F12 key press")


def _sleep_interruptible(seconds: float, *,
                         max_slice: float = 0.05) -> None:
    """Sleep in short slices so F12 can stop hotkey automation promptly."""
    try:
        remaining = max(0.0, float(seconds))
        slice_s = max(0.01, float(max_slice))
    except (TypeError, ValueError):
        remaining = 0.0
        slice_s = 0.05
    end_t = time.monotonic() + remaining
    while True:
        check_stop()
        left = end_t - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(slice_s, left))


def parse_color_spec(spec_string):
    spec = spec_string.replace(" ", "")
    rgb_match = re.search(r'\((\d+),(\d+),(\d+)\)', spec)
    if not rgb_match: return None, None
    try:
        rgb_tuple = (int(rgb_match.group(1)), int(rgb_match.group(2)), int(rgb_match.group(3)))
        if not all(0 <= val <= 255 for val in rgb_tuple): return None, None
        tolerance = None
        post_rgb_str = spec[rgb_match.end():]
        tol_match = re.match(r'(\d+)', post_rgb_str)
        if tol_match: tolerance = int(tol_match.group(1))
        return rgb_tuple, tolerance
    except ValueError: return None, None


class F11PixelFrameCache:
    """F11 while 單次迴圈內重複讀同一像素時快取，減少螢幕取樣次數。"""
    __slots__ = ("_pix",)

    def __init__(self):
        self._pix = {}

    def match_rgb(self, x, y, expected_rgb, tolerance=10):
        check_stop()
        try:
            sx, sy = _scaled_xy(x, y)
        except Exception:
            return False
        key = (sx, sy)
        if key not in self._pix:
            try:
                self._pix[key] = hotkey_modules.pyautogui.pixel(sx, sy)
            except Exception:
                self._pix[key] = None
        px = self._pix[key]
        if px is None:
            return False
        return all(abs(px[i] - expected_rgb[i]) <= tolerance for i in range(3))

    def match_spec_1024(self, x, y, spec_string):
        check_stop()
        rgb, tol = parse_color_spec(spec_string)
        if rgb is None:
            return False
        effective = tol if tol is not None else 10
        try:
            sx, sy = _scaled_xy(x, y, "1024x768")
        except Exception:
            return False
        key = (sx, sy)
        if key not in self._pix:
            try:
                self._pix[key] = hotkey_modules.pyautogui.pixel(sx, sy)
            except Exception:
                self._pix[key] = None
        px = self._pix[key]
        if px is None:
            return False
        return all(abs(px[i] - rgb[i]) <= effective for i in range(3))


# 【重構 2026-05-21】抽到 cmuh_common.ui_utils（與 scheduler.py 共用）
from cmuh_common.ui_utils import format_vertical_text  # noqa: E402

# --- 打卡狀態檢查 ---
LOGIN_URL = "http://10.20.8.47/peoplesystem/electron_card/login.aspx"
LOCATORS = { 
    "username": ("id", "TB_logid"), 
    "password": ("id", "TB_pwd"), 
    "login_button": ("id", "bt_login"), 
    "system_time": ("id", "lb_systime"), 
    "swipe_table": ("id", "Gv_attppre"), 
    "execute_button": ("id", "bt_electron"), 
    "login_error_message": ("id", 'lblErrorMessage'), 
}

# 【重構 2026-05-21】roc_to_gregorian_year / parse_roc_date_str 三支入口共用版抽到
# cmuh_common.date_utils（main/scheduler/autoclock 原本各有一份功能相同但寫法略異）

def _initialize_status_driver():
    """[2026-05-25 v15] 改用 cmuh_common.chrome_options.build_chrome_options
    共用版 — 跟 autoclock 用同一份 flag (含 mute-audio / renderer-process-limit /
    js-flags max-old-space-size 等省 RAM flag)。
    預期 headless Chrome RSS 從 ~250MB 降到 ~150MB。
    """
    logging.info("Initializing headless WebDriver for status check...")

    try:
        from selenium import webdriver
        from cmuh_common.chrome_options import build_chrome_options
    except ImportError:
        logging.error("Selenium modules not found during runtime import.")
        return None

    try:
        # [優化] Selenium 4.6+ 自動呼叫底層 Selenium Manager 載入驅動，秒開毫秒就緒
        driver = webdriver.Chrome(options=build_chrome_options(headless=True))
        # [2026-06-26] 設網頁載入逾時:院方系統半夜維護/網路閒置斷線時 driver.get 可能【無限期】
        # 卡住 → 打卡查詢執行緒永遠不結束 → _clock_status_worker_running 旗標卡死 → 之後 08:00/
        # 17:03/手動全部被「上一輪仍在查詢」擋掉(跨日後就再也不更新,得重開程式)。設逾時 → 卡住會
        # 丟 TimeoutException、查詢正常結束、旗標歸零。(比照 punch_status.query_accounts_today。)
        try:
            driver.set_page_load_timeout(_STATUS_DRIVER_PAGELOAD_TIMEOUT)
        except Exception:
            logging.debug("set_page_load_timeout 失敗", exc_info=True)
        logging.info("Headless WebDriver initialized successfully.")
        return driver
    except Exception as e:
        logging.error(f"Failed to initialize headless WebDriver: {e}")
        return None


# =============================================================================
# [O3] 常駐 Chrome 池：避免每次按打卡狀態都重新啟動 Chrome（省 ~3 秒）
# 30 分鐘 idle 後自動 quit；程式退出時 atexit 確保 quit
# =============================================================================
_status_driver_pool = {
    "driver": None,
    "last_used": 0.0,
    # 每次切離 driver 都遞增；讓仍在健康檢查／初始化的舊 caller 知道自己已失效。
    "epoch": 0,
    "lock": threading.Lock(),
    "init_lock": threading.Lock(),
}
# [2026-05-25 v15 RAM 優化] 30 分鐘 → 10 分鐘。打卡狀態查詢一天最多 3-4 次
# (08:00 / 17:03 daily + 手動觸發)，30 分鐘太久。10 分鐘 idle 釋放，
# 下次重新 spin up 約 1-2 秒對使用者觀感無差，省 ~150-250MB Chrome RAM。
_STATUS_DRIVER_IDLE_TIMEOUT = 10 * 60
# [2026-06-26] 常駐查詢 driver 的網頁載入逾時(秒)。防 driver.get 無限期卡住 → 查詢執行緒不死、
# _clock_status_worker_running 旗標不會卡死(跨日後打卡狀態查詢全停的根因)。
_STATUS_DRIVER_PAGELOAD_TIMEOUT = 30
# 打卡查詢「正在查詢」旗標的年齡上限(秒)。超過視為上一輪卡死、允許強制開新一輪(自癒雙保險)。
_CLOCK_WORKER_MAX_AGE_SEC = 180

# ★[2026-08-10 批次SB #3] refresh worker 的年齡上限★
#   worker 若卡在 requests timeout 管不到的地方(原生 DNS 解析、防毒掛鉤),
#   生命週期擁有權可能一直不釋放；逾齡時換代，舊結果不得覆蓋新資料。
#   與 `_CLOCK_WORKER_MAX_AGE_SEC` 同一套解法(那裡已經修過同形狀的坑)。
#   上限取激進刷新輪次worst case(多批×3次重試×逾時)的 3 倍以上。
_REFRESH_WORKER_MAX_AGE_SEC = 900

# ── 打卡查詢錯誤分類（2026-07-16）──────────────────────────────────────────────
# [GPT-5.6 架構審查 P1] 登入/帳密錯原本與逾時同走「灰燈 + 自動重試」→ 錯密碼會被
# 每波重試 5 次(一天 3 波)反覆送出,有【鎖帳號】風險。改成結構化 error_kind:只有
# transient(逾時/driver crash/網路)才自動重試;auth(帳密錯)與 disabled(刻意停用)絕不重試。
CLOCK_ERR_AUTH = "auth"            # 帳號/密碼錯、登入被拒 → 絕不自動重試(防鎖帳號)
CLOCK_ERR_DISABLED = "disabled"   # 刻意停用(院外模式)→ 不重試
CLOCK_ERR_TRANSIENT = "transient"  # 逾時 / driver crash / 網路 / 未分類 → 可自動重試
# [2026-07-16] 原 CLOCK_ERR_PORTAL_CHANGED(以表格元素缺當改版信號)已撤回:空表本來就不
# 渲染表格 → 會把「今天未打卡」誤判成改版。打卡表層級無可靠改版信號,故不設此類。


def _clock_error(text, kind: str = CLOCK_ERR_TRANSIENT) -> dict:
    """打卡查詢錯誤結果。error=UI 顯示字串(維持既有短字串);error_kind 供重試閘門判斷。"""
    return {"error": str(text)[:40], "error_kind": kind}


def _get_or_create_status_driver():
    """取得常駐 status driver。若不存在或已 idle 超時就重建。

    [2026-05-22 v45 P0-2 修補] driver.quit() 移到鎖外。原本持鎖 quit
    若 chromedriver hang 會卡 30s+，期間所有等 lock 的 caller (掛號狀態
    refresh、UI thread) 全部排隊。task #69 標 completed 但實際上沒改完。
    """
    import time as _t
    pool = _status_driver_pool
    with pool["lock"]:
        caller_epoch = pool["epoch"]
    while True:
        old_driver_to_quit = None
        with pool["lock"]:
            if pool["epoch"] != caller_epoch:
                return None
            driver = pool["driver"]
            now = _t.time()
            if (driver is not None
                    and (now - pool["last_used"]) > _STATUS_DRIVER_IDLE_TIMEOUT):
                old_driver_to_quit = driver
                pool["driver"] = None
                pool["last_used"] = 0.0
                pool["epoch"] += 1
                caller_epoch = pool["epoch"]
                driver = None
            init_lock = pool["init_lock"]

        if old_driver_to_quit is not None:
            _discard_status_driver(old_driver_to_quit)

        if driver is not None:
            # WebDriver RPC 可能永久卡住，絕不可持 pool lock 呼叫。否則 180 秒
            # 接管想 detach 舊 driver 時會連 UI thread 一起卡在這把鎖上。
            try:
                _ = driver.window_handles
            except Exception:
                logging.info("既有 status driver 已死，重建")
                with pool["lock"]:
                    # 晚到的失敗不能讓失效 caller 重試後借走接管者的新 session。
                    if pool["epoch"] != caller_epoch or pool["driver"] is not driver:
                        return None
                    pool["driver"] = None
                    pool["last_used"] = 0.0
                    pool["epoch"] += 1
                    caller_epoch = pool["epoch"]
                _discard_status_driver(driver)
                continue
            with pool["lock"]:
                # 健康檢查期間可能已被超齡接管切離；舊 driver 不可再交給 caller。
                if pool["epoch"] == caller_epoch and pool["driver"] is driver:
                    pool["last_used"] = _t.time()
                    return driver
            return None

        # 同世代共用 init_lock；接管會換鎖，不讓卡死的舊 initializer 阻塞新世代。
        with init_lock:
            with pool["lock"]:
                if pool["epoch"] != caller_epoch:
                    return None
                if pool["driver"] is not None:
                    continue
                init_epoch = pool["epoch"]
            candidate = _initialize_status_driver()
            with pool["lock"]:
                if pool["driver"] is None and pool["epoch"] == init_epoch:
                    pool["driver"] = candidate
                    pool["last_used"] = _t.time()
                    return candidate
            # 初始化期間已被超齡接管切離；這個舊 caller 不可重試後拿到新 session。
            if candidate is not None:
                _discard_status_driver(candidate)
            return None


# 丟棄 driver 時 graceful quit 的寬限秒數;逾時依該 driver 的 chromedriver PID 砍行程樹
# (正常 quit <2s;卡死才會走到砍樹)。
_STATUS_DISCARD_QUIT_GRACE_SEC = 8


def _kill_driver_tree(proc) -> None:
    """結束 chromedriver 與它的子行程;子行程列不出來或砍不掉,主行程仍一定要砍。

    [2026-12-22] 原本列舉與砍主行程在同一個 try:列舉一出例外就整段跳過,卡死的
    chromedriver 與 Chrome 全部留著。主行程砍不掉的例外交給呼叫端處理。"""
    try:
        children = proc.children(recursive=True)   # 要先列:主行程死後就查不到子行程
    except Exception:
        logging.warning("列舉 chromedriver PID %s 子行程失敗，只結束主行程",
                        proc.pid, exc_info=True)
        children = []
    for child in children:
        try:
            child.kill()
        except Exception:
            logging.debug("結束 chromedriver 子行程失敗（略過）", exc_info=True)
    proc.kill()


def _discard_status_driver(failed_driver=None) -> None:
    """丟棄失敗的常駐 driver（下一次查詢會重建全新 Chrome，spin up 約 1-2 秒）。

    [2026-07-15 跨夜] 打卡查詢失敗時呼叫：pool 健康檢查（window_handles）只驗 browser
    行程活著，renderer 已死（"tab crashed"/"disconnected"，程式放跨夜最常見）時仍會把
    壞 driver 交回 → 若不丟棄，之後每一輪（含失敗自動重試）都拿到同一個壞 driver 永久
    失敗；且重試會一直刷新 last_used，連 10 分鐘 idle 淘汰都永遠不觸發。

    [codex] 帶 failed_driver 做身分比對：180s worker-age 保險允許新舊查詢重疊，舊查詢
    「晚到的失敗」若無條件清池，會把新查詢正在用的【新 driver】quit 掉、害新查詢跟著
    失敗。只在池中仍是那個失敗的 driver 時才清池；已被汰換 → 只善後失敗的那份自己
    （新一輪汰換時多半已 quit 過，重複 quit 由 except 容忍）。None＝無條件清（相容）。
    比照 _get_or_create_status_driver：鎖內只 nullify、鎖外 quit（chromedriver hang 時
    不可佔住 pool lock 拖累掛號 refresh/UI）。"""
    pool = _status_driver_pool
    with pool["lock"]:
        cur = pool["driver"]
        if failed_driver is None or cur is failed_driver:
            pool["driver"] = None
            pool["last_used"] = 0.0
            pool["epoch"] += 1
            pool["init_lock"] = threading.Lock()
            to_quit = cur if cur is not None else failed_driver
        else:
            to_quit = failed_driver   # 池中已是新 driver → 不動池,只收失敗的那份
    if to_quit is not None:
        # [codex P1] quit 丟 daemon 緒非同步執行:chromedriver 卡死時 quit 可能永不返回
        # (repo 前例:_release_status_driver 因此改走 taskkill)。若在失敗路徑同步 quit,
        # 查詢的 error 回不去、worker 旗標清不掉、3 分鐘重試也排不了——修跨夜反被 quit
        # 卡死。
        # [codex P2] daemon 緒內做「有界清理」:graceful quit 給寬限秒數,逾時就依【該
        # driver 專屬的 chromedriver PID】精準砍行程樹——否則卡死的 quit 會讓整棵
        # Chrome 樹殘留,每次重試再開新 driver,一波最多累積 5 棵(程式跨夜長跑不會經過
        # atexit 清理)。砍樹後卡住的 quit 連線會斷開自行出錯返回,緒也跟著收掉;
        # 依 PID 鎖定該份 driver,不掃全域、不影響池中的新 driver(身分比對見上)。
        try:
            _svc_pid = to_quit.service.process.pid
        except Exception:
            _svc_pid = None

        def _quit_async(d=to_quit, svc_pid=_svc_pid):
            done = threading.Event()

            def _graceful():
                try:
                    d.quit()
                except Exception:
                    logging.debug("discard status driver quit 失敗", exc_info=True)
                finally:
                    done.set()

            try:
                threading.Thread(target=_graceful, name="StatusDriverQuit",
                                 daemon=True).start()
            except Exception:
                logging.debug("discard graceful quit 緒啟動失敗", exc_info=True)
                done.set()
            if done.wait(_STATUS_DISCARD_QUIT_GRACE_SEC):
                return
            if not svc_pid:
                logging.warning("打卡 driver quit 卡住且無 chromedriver PID 可砍（放生）")
                return
            try:
                import psutil as _ps
                _kill_driver_tree(_ps.Process(svc_pid))
                logging.warning("打卡 driver quit 卡住(>%ds)，已強制結束 chromedriver "
                                "PID %s 行程樹", _STATUS_DISCARD_QUIT_GRACE_SEC, svc_pid)
            except Exception:
                # 砍不掉就會殘留 → 要看得見(原本 debug,正式環境與 CI 都查不到原因)
                logging.warning("打卡 driver quit 卡住，強制結束 chromedriver PID %s 失敗",
                                svc_pid, exc_info=True)
        try:
            threading.Thread(target=_quit_async, name="StatusDriverDiscard",
                             daemon=True).start()
        except Exception:
            logging.debug("discard quit thread 啟動失敗（略過）", exc_info=True)


def _release_status_driver():
    """程式結束時 quit 常駐 driver。

    [2026-05-22 v45 P1-5 修補] 改 taskkill 不走 driver.quit()。
    atexit 路徑可能跟卡死的 thread 互相等鎖；taskkill chromedriver
    直接砍進程，不等 graceful shutdown，永遠不會 hang。
    """
    pool = _status_driver_pool
    # 鎖內只 nullify (不 quit)
    with pool["lock"]:
        pool["driver"] = None
    # 鎖外 taskkill chromedriver 子進程
    try:
        import psutil as _psutil
        my_pid = os.getpid()
        for p in _psutil.process_iter(["pid", "name", "ppid"]):
            try:
                n = (p.info.get("name") or "").lower()
                if "chromedriver" not in n:
                    continue
                if p.info.get("ppid") != my_pid:
                    continue
                _kill_driver_tree(p)
            except (_psutil.NoSuchProcess, _psutil.AccessDenied, Exception):
                continue
    except Exception:
        logging.debug("status driver release taskkill 例外", exc_info=True)


import atexit as _atexit
_atexit.register(_release_status_driver)


def _dismiss_status_driver_alert(driver) -> bool:
    """清掉常駐 Chrome 頁面上殘留的 JS alert，回傳是否清掉了至少一個。

    [2026-07-14 實機] 打卡網站閒置一段時間會彈「閒置時間過長，將被導向登入畫面！」的
    JS alert。常駐 status driver 上一輪查完停在打卡頁,放著跨過閒置逾時後那個【未處理的
    alert】會讓下一次查詢的 driver.get()／任何頁面指令直接拋 UnexpectedAlertPresentException
    → 整個打卡狀態查詢失敗、UI 顯示不出打卡狀態(reg64 掛號查詢不受影響,故只有打卡壞)。
    查詢開頭先把它 accept 掉即可恢復(本函式每次查詢都會重新 driver.get 登入頁+重登)。
    迴圈上限 3 次:accept 後極少數情況頁面會再冒一個,給幾次;正常一次就清完。"""
    cleared = False
    for _ in range(3):
        try:
            alert = driver.switch_to.alert
            txt = (alert.text or "").strip()
            alert.accept()
            cleared = True
            logging.info("[打卡] 清除殘留 alert：%s", txt[:40])
        except Exception:
            break
    return cleared


# --- [修正] 打卡狀態抓取 (修正密碼錯誤Alert處理 + TAB優化) ---
# [O3] 改用常駐 Chrome（_get_or_create_status_driver），首次後再按只要 1-2 秒
def _get_swipe_status_from_web(username, password):
    # 定義檢查區間
    AM_START = dt_time(7, 30); AM_END = dt_time(8, 0)
    PM_START = dt_time(17, 0); PM_END = dt_time(17, 30)

    driver = _get_or_create_status_driver()
    if not driver: return _clock_error("Driver失敗", CLOCK_ERR_TRANSIENT)
    
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    # [新增] 引入 UnexpectedAlertPresentException
    from selenium.common.exceptions import TimeoutException, StaleElementReferenceException, UnexpectedAlertPresentException
    from selenium.webdriver.common.keys import Keys 
    import time
    
    wait = WebDriverWait(driver, 15)
    result = {'上班': None, '下班': None} 

    try:
        # [2026-07-14] 常駐 Chrome 重用時,先清掉上一輪 session 閒置逾時殘留的 alert
        # (「閒置時間過長，將被導向登入畫面」)。否則接下來的 driver.get 會撞
        # UnexpectedAlertPresentException 而整個查詢失敗 → 放著跨過閒置逾時後打卡狀態就
        # 查不到。清完再照常重新 get 登入頁 + 重登。get 若仍撞殘留 alert(清除與 get 之間
        # races),再清一次重試一次。
        _dismiss_status_driver_alert(driver)
        try:
            driver.get(LOGIN_URL)
        except UnexpectedAlertPresentException:
            _dismiss_status_driver_alert(driver)
            driver.get(LOGIN_URL)

        # 1. 輸入帳號並觸發 PostBack
        try:
            user_elem = wait.until(EC.element_to_be_clickable((By.ID, "TB_logid")))
            user_elem.clear()
            user_elem.send_keys(username)
            user_elem.send_keys(Keys.TAB) # 模擬 TAB 觸發刷新
        except Exception as e:
            logging.error(f"輸入帳號時發生錯誤: {e}")

        time.sleep(0.5) # 等待PostBack刷新
        
        # 2. 輸入密碼
        try:
            pwd_elem = wait.until(EC.visibility_of_element_located((By.ID, "TB_pwd")))
            pwd_elem.clear()
            pwd_elem.send_keys(password)
        except StaleElementReferenceException:
            time.sleep(1)
            pwd_elem = driver.find_element(By.ID, "TB_pwd")
            pwd_elem.clear()
            pwd_elem.send_keys(password)

        # 3. 點擊登入
        login_success = False
        for attempt in range(2): 
            try:
                logging.info(f"嘗試點擊登入 (第 {attempt+1} 次)...")
                login_btn = wait.until(EC.element_to_be_clickable((By.ID, "bt_login")))
                driver.execute_script("arguments[0].click();", login_btn)
                
                # [2026-07-06] 登入成功錨點改用 lb_systime,不再等 Gv_attppre。空的 ASP.NET
                # GridView(當日尚無刷卡紀錄)不渲染任何 <table> → 等 Gv_attppre 會逾時 → 誤判
                # 「登入逾時/失敗」(打卡查詢整天壞掉的根因)。lb_systime 在登入後一定存在(空表
                # 也在);下方 JS querySelectorAll 對不存在的表安全回 []=今日無紀錄。
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "lb_systime")))
                login_success = True
                break 
            
            # [關鍵新增] 捕捉「密碼錯誤」或其他 Alert 彈窗
            except UnexpectedAlertPresentException as e:
                alert_text = e.alert_text
                logging.error(f"登入時遇到 Alert: {alert_text}")
                # [P1] 登入被 portal 以 alert 拒絕＝帳密/帳號問題 → AUTH,絕不自動重試(防鎖帳號)
                return _clock_error(alert_text, CLOCK_ERR_AUTH)

            except TimeoutException:
                logging.warning("點擊後未偵測到頁面跳轉，可能點擊無效，準備重試...")
                # 如果有 Alert 擋住，這裡也嘗試切換去接受它
                try:
                    driver.switch_to.alert.accept()
                    return _clock_error("密碼/帳號錯誤", CLOCK_ERR_AUTH)   # [P1] AUTH 不重試
                except Exception:
                    pass

                try:
                    driver.find_element(By.ID, "bt_login")
                except Exception:
                    break

        if not login_success:
            # 登入沒成功但也【沒】撞到帳密 alert(上面 AUTH 已先攔)→ 多為 portal 慢/頁面
            # 未跳轉的暫時性問題 → TRANSIENT,允許有界自動重試。
            return _clock_error("登入逾時/失敗", CLOCK_ERR_TRANSIENT)

        # 4. 解析資料
        sys_date = date.today()
        try:
            txt_elem = driver.find_element(By.ID, "lb_systime")
            txt = txt_elem.text 
            if "年" in txt:
                y_str = txt.split('年')[0]
                m_str = txt.split('年')[1].split('月')[0]
                d_str = txt.split('月')[1].split('日')[0]
                sys_date = date(int(y_str)+1911, int(m_str), int(d_str))
                logging.info(f"網站系統日期: {sys_date}")
        except Exception:
            logging.warning(f"解析網站日期失敗，使用本機日期: {sys_date}")

        # [2026-07-16 撤回打卡改版偵測] 原本想用「#Gv_attppre 表格元素是否存在」當 portal
        # 改版信號,但【空的 ASP.NET GridView(當日尚無刷卡紀錄)本來就不渲染任何 <table>】
        # (見上方 lb_systime 錨點註解、punch_status.py) → 表格不存在＝【今天還沒打卡】,
        # 不是改版。把它當改版會在「早上未打卡」(最該顯示未打卡的時刻)灰燈+不重試,反而
        # 隱藏最重要訊號(GPT-5.6/實測)。故還原:表格不在＝0 列＝未打卡,正常顯示。
        # (登入成功已由 lb_systime 錨點保護;若 portal 把 lb_systime 改名 → 等不到 → 走
        #  登入逾時。表格層級無可靠改版信號,不做勝過做錯——同 reg64 的保守判斷。)
        rows_data = driver.execute_script("""
            var rows = document.querySelectorAll("#Gv_attppre tbody tr");
            var data = [];
            for (var i = 1; i < rows.length; i++) {
                var cols = rows[i].querySelectorAll("td");
                if (cols.length >= 3) {
                    data.push([
                        cols[0].innerText.trim(),
                        cols[1].innerText.trim(),
                        cols[2].innerText.trim()
                    ]);
                }
            }
            return data;
        """) or []

        swipes = []
        if rows_data:
            for row in rows_data:
                d_str, t_str, type_str = row
                try:
                    if len(d_str) == 7:
                        r_year = int(d_str[:3])
                        r_month = int(d_str[3:5])
                        r_day = int(d_str[5:7])
                        row_date = date(r_year + 1911, r_month, r_day)
                        if row_date == sys_date:
                            t_str = t_str.zfill(4) 
                            swipes.append((t_str, type_str))
                            logging.info(f"找到今日打卡: {type_str} at {t_str}")
                except Exception:
                    continue

        def check_swipes(target_type, start_time, end_time):
            for t_str, typ in swipes:
                if typ == target_type:
                    try:
                        swipe_time = dt_time(int(t_str[:2]), int(t_str[2:]))
                        if start_time <= swipe_time <= end_time:
                            return True
                    except Exception:
                        continue
            return False

        if check_swipes("上班", AM_START, AM_END): result['上班'] = True
        else: result['上班'] = False if any(typ == "上班" for _, typ in swipes) else None

        if check_swipes("下班", PM_START, PM_END): result['下班'] = True
        else: result['下班'] = False if any(typ == "下班" for _, typ in swipes) else None

        return result

    except Exception as e:
        logging.error(f"打卡檢查發生錯誤: {e}")
        # [2026-07-15 跨夜] 走到這裡多半代表 driver/頁面已壞（tab crashed、載入逾時、
        # session 斷線）→ 丟棄【本輪失敗的】driver，下一輪（排程或失敗自動重試）重建全新
        # Chrome，不讓壞 driver 卡住之後所有查詢（健康檢查驗不出 renderer 死亡）。帶身分
        # 比對：重疊查詢時晚到的失敗不可清掉新查詢正在用的新 driver（見 discard 說明）。
        _discard_status_driver(driver)
        return _clock_error(str(e), CLOCK_ERR_TRANSIENT)
    # [O3] 注意：正常路徑不 driver.quit()！常駐 Chrome 由 _get_or_create_status_driver
    # 控管，10 分鐘 idle 自動 quit；程式結束時 atexit 也會清理。

# =============================================================================
# --- 6. 自動化腳本 ---
# =============================================================================

# =============================================================================
# --- [重構] 統一的熱鍵執行器 (HotkeyRunner) ---
# 現行 F1-F12 走 Win32 SendMessage（解析度無關），HotkeyRunner 僅保留
# _runner_1280.last_action_time 作為熱鍵自動化節流計時。
# =============================================================================
class HotkeyRunner:
    """熱鍵自動化節流計時用的輕量執行器（last_action_time）。"""

    def __init__(self, name: str):
        self.name = name
        self.last_action_time: float = 0.0


# 熱鍵自動化節流計時用的執行器實例（僅 _runner_1280 供 last_action_time 節流用）
_runner_1280 = HotkeyRunner("1280x1024")


def _mark_hotkey_action_time() -> None:
    """更新熱鍵自動化節流時間；集中處理避免失敗路徑漏更新。"""
    if hasattr(_runner_1280, "last_action_time"):
        _runner_1280.last_action_time = time.time()


# [MG-02] 自動更新「需重啟」不可在熱鍵自動化(F1-F12)進行中硬砍:重啟是 spawn+sys.exit,daemon 熱鍵緒
# 會在【任意指令中間】被切斷(不像 F12 只在 check_stop 安全點停)→ 醫令欄殘碼沒 Enter、F9/F10 同意書
# 半開、設定頁未存編輯蒸發。排程時點(07:00/13:00/18:00)全在門診時段,撞上機率不低。改為等『無 subsystem
# 在跑且距最後一次熱鍵動作 ≥N 秒』才重啟;忙碌時每隔幾秒重查,並設總延後上限(旗標卡死的極端情況由熱鍵
# watchdog 兜底清除,不讓自動更新永不生效)。
_UPDATE_RESTART_IDLE_GAP_SEC = 8.0        # 距最後一次熱鍵動作至少閒置這麼久才敢重啟
_UPDATE_RESTART_RECHECK_MS = 5000         # 忙碌時每 5 秒重查一次
# ~15 分(180×5s)。★[外審第五輪 R5-P2-02] 到頂【不再】強制重啟★
# 舊版到頂就 `_restart_app()`,理由寫著「旗標卡死另有熱鍵 watchdog 兜底」——
# ★那句話只對『worker thread 已死』成立★:`_hotkey_watchdog_action` 對
# 「卡住但 thread 還活著」回的是 `keep_stuck`,而它明寫【絕不解鎖】,理由正是
# 「worker 可能正卡在 HIS 半寫入狀態」。於是同一支程式裡兩個安全決定互相矛盾:
# watchdog 認定危險到連第二支熱鍵都不准進來,自動更新卻在 15 分鐘後把那個
# worker 連 process 一起殺掉。
# ★使用者定案(2026-09-02):絕不腰斬,改由人工決定★ —— 到頂之後只是持續等待
# 並把狀態講給使用者聽(他確認過 HIS 畫面後自己關掉重開,更新即生效)。
_UPDATE_RESTART_MAX_DEFER_ATTEMPTS = 180
#: 到頂之後「還在等」的提醒節流間隔。
#: ★[外審 r11] 哨兵是 None 不是 0.0★:`time.monotonic()` 是★開機以來★的秒數,
#: 拿 0.0 當「從未通知過」等於宣稱「上次通知發生在開機那一刻」—— 開機未滿本間隔時
#: 這個式子會把★第一次★的提醒吞掉。目前 attempts 要 180×5 秒=15 分鐘才會到頂,
#: 所以生產上還碰不到;但那是靠另一個常數擋著,不是這個判斷式自己成立
#: (重查間隔一旦調快就會踩到),而測試已經因此變成看 runner 開機多久的擲骰子。
_RESTART_WAIT_NOTICE_INTERVAL_SEC = 600.0


def _restart_monotonic() -> float:
    """Clock seam for restart-notice throttling and deterministic tests."""
    return time.monotonic()


# =============================================================================
# 解析度無關熱鍵 (adaptive) — 不依賴座標，直接 Win32 SendMessage 觸發選單
# =============================================================================
# 設計：主程式 (TFopdmain) 在任何解析度／DPI 下，「醫令」選單第三段的 menu
# command ID 是連續 ID。透過 SendMessage(WM_COMMAND, 代碼輸入 id) 就能觸發代碼輸入，焦點
# 自動跳到醫令代碼欄；之後用 pyautogui 模擬鍵盤打代碼 + Enter。
# [2026-06-29] HIS 改版 V.1150629.01 → 整批選單 id +1 位移(user 跑 test_yiling_menu_id.py 實測:
#   代碼輸入 218→219、同意書 668→669)。同段的 類別字首/代碼字首/名稱輸入(目前未被使用)一併 +1。
#
# 設計演化 (僅歷史說明 — 舊 script 已 2026-05-19 移除)：
#   舊版 = pyautogui.click(x, y) 點選單 + 點代碼輸入 — 三個解析度三份 code
#   adaptive = Win32 SendMessage — 一份 code 跨所有解析度
#
# 需要本程式以 admin 執行（UIPI 限制：非 admin 無法對 admin TFopdmain 送
# WM_COMMAND）。主程式本來就 admin，所以 OK。

_HOSPITAL_WIN_CLASS = "TFopdmain"
_HOSPITAL_WIN_TITLE_KW = "西醫門診醫師作業"

# [M1 2026-07-09] HIS 版本守門(偵測 + 警示)。選單 command id(代碼輸入/同意書/完成不印)是對特定
# HIS 版本【硬編碼校正】的;HIS 改版曾整批位移(2026-06-29 全部 +1)→ 舊 id 會觸發到別的選單功能。
# 若主視窗 title 帶的版本字串與校正版本不同 → 記 WARNING 提醒 id 可能已位移(需實測重新校正)。
# 【刻意只警示、不硬停 F 鍵】:硬停在版本字串誤判時會讓醫師整組熱鍵失效(比原 bug 更糟);且完成不印
# 已有 _find_menu_command_id_by_text 動態解析當備援。title 沒有可辨識版本字串 → 不動作(避免假警報)。
# 硬停 + 醫師對話框待有實機可確認 title 格式再補(不確定就不自動動作,連自己的守門也一樣)。
# [2026-07-28 擴充性] 值與校正沿革都在 cmuh_common.his_contract(單一宣告處)。
# ★下次院方改版只改那一支★:換 CALIBRATED_VERSION、必要時改 MENU_ID_*,
#   並在 CALIBRATION_HISTORY 補上憑據。本處保留同名別名,呼叫端不受影響。
_HIS_CALIBRATED_VERSION = _HIS_CONTRACT.CALIBRATED_VERSION
# [2026-08-26] 本機快速修正檔(settings/his_menu_override.json)生效/拒用都要在
# log 大聲說 —— 不允許「安靜地跑著本機特例」。(此處在 basicConfig 之後。)
if _HIS_CONTRACT.OVERRIDE_NOTE:
    logging.warning("[his-contract] ★%s★", _HIS_CONTRACT.OVERRIDE_NOTE)
if _HIS_CONTRACT.OVERRIDE_ERROR:
    logging.error("[his-contract] ★%s★", _HIS_CONTRACT.OVERRIDE_ERROR)
_HIS_VERSION_RE = re.compile(r"[Vv]\.?\s*(\d{6,8})")
# [金絲雀 2026-07-17] 另抓含尾碼的完整版本(V.1150629.01 → 1150629.01)。主版本相同但尾碼
# 不同(.01→.02)也可能是改版;但尾碼比對【只在基線本身帶尾碼時】才生效(見 sample_his_current_fp)
# ,故隱性硬編碼基線(只有主版本、無尾碼)不會一開機就因尾碼把 F 鍵全擋死。
_HIS_VERSION_FULL_RE = re.compile(r"[Vv]\.?\s*(\d{6,8}(?:\.\d{1,3})*)")

# ── 契約金絲雀:HIS 寫入面(2026-07-16;政策 2026-07-17 改 notify-only) ────────────
# F1–F12 靠硬編碼選單 command id 操作 HIS;院方改版(如 2026-06-29 整批 +1)會讓 F 鍵打到
# 別的選單功能 → 寫錯病歷。金絲雀:比對「主視窗版本」與基線偵測改版。指紋只用 title 版本號
# (HIS 選單多 owner-draw、動態文字讀不到 → 版本字串最可靠)。
# 【政策(見 contract_canary 的 verdict/policy 分離)】偵測到改版時該怎麼辦,由下面這個【單一
# 可見宣告】決定,不散在各處。現行 = NOTIFY_ONLY(使用者定案):只寄信通知,不擋自動寫入、
# 不跳窗。★未來若要改回擋寫入:把 _HIS_CANARY_POLICY 改成 POLICY_BLOCK_ON_DRIFT,並在
# _sample_his_write_contract 對 ACTION_BLOCK 加擋下路徑 —— 不要在別處偷接 gate。★
_CANARY_HIS_SURFACE = "his_menu"
_HIS_CANARY_POLICY = _CANARY_POLICY_NOTIFY_ONLY

# ── 設定不可證明時的止掛政策(單一可見宣告,與金絲雀同一個模式)────────────
# ★[R2-P2-01 使用者定案 2026-08-31:B 案]★ 設定交易被中止【且】某個交易前
# 存在的檔備份也遺失時,那份 live 設定無法證明是舊值還是未提交的新值 ——
# 用它算出來的止掛提醒可能是錯的,而★錯的通知會被當成對的★,比暫時沒有
# 通知更危險。定案:該狀態下【停用止掛提醒】(查詢/畫面等其餘功能照常),
# 復原完成(或備份回來)自動恢復,毋須人工開關。
# ★未來若要改回照發:把這個常數改成 False,不要在別處偷接判斷。★
_SUSPEND_STOP_ALERTS_ON_UNPROVABLE_SETTINGS = True
_unprovable_alert_logged = False        # 只記一次 log(避免每輪掃描洗版)


def _stop_alerts_suspended_reason() -> "str | None":
    """止掛提醒現在該不該停;該停回人話原因,否則 None。★兩條止掛路徑都問它★。"""
    global _unprovable_alert_logged
    if not _SUSPEND_STOP_ALERTS_ON_UNPROVABLE_SETTINGS:
        return None
    try:
        bad = _settings_unprovable()
    except Exception:
        logging.debug("[設定] 止掛暫停判定失敗(當作不暫停)", exc_info=True)
        return None
    if not bad:
        _unprovable_alert_logged = False   # 狀態解除 → 下次再發生要重新記
        return None
    reason = ("止掛提醒暫停:設定檔 " + "、".join(bad)
              + " 的上次存檔交易未完成且備份遺失,目前內容無法證明是哪一版 ——"
              "用它發提醒可能發錯。請重新啟動主程式讓還原再試一次;"
              "還原完成後提醒自動恢復(其餘功能不受影響)。")
    if not _unprovable_alert_logged:
        logging.error("[ALERT] %s", reason)
        _unprovable_alert_logged = True
    return reason
# [codex] 不再保留「最近裁決/現況指紋」的可變全域——安全關鍵路徑(寫入 gate、重新校正)
# 與設定頁顯示都【自足即時採樣】(用當下 hwnd 的 title 現算),徹底免除跨緒覆寫/清空競態。
_his_canary_warned = False      # 疑似改版警告只記一次 log(避免洗版),非競態敏感
# [金絲雀 2026-07-17 使用者定案] 改版時【不擋自動寫入、不跳窗】,只寄信通知一次(每個偵測到
# 的現況版本一次,避免洗版)。notified=寄信成功、終局去重;inflight=同版本寄送中(擋並發、
# 避免每次找視窗堆一條 60s 逾時背景緒);兩者共用同一 lock(去重跨緒安全)。
_his_drift_notified_versions: set = set()
_his_drift_inflight_versions: set = set()
_his_drift_notify_lock = threading.Lock()
# [GPT-5.6 P2-03] 改版通知去重【持久化】:notified 集合是記憶體,重啟(更新/watchdog/閒置
# 重啟很頻繁)就清空 → 同一改版版本會被重新通知。改成把「已成功通知」寫進 settings 檔,
# 重啟後載回,避免每次重啟都重寄。無收件人時每版本只記一次 log(免每次找視窗都堆一條緒)。
HIS_DRIFT_NOTIFIED_FILENAME = "his_drift_notified.json"
HIS_DRIFT_NOTIFIED_RETAIN_DAYS = 120     # 改版罕見,120 天足夠涵蓋一次改版週期,不會膨脹
_his_drift_no_recipient_logged: set = set()
_his_drift_persist_loaded = False
_his_drift_persist_lock = threading.Lock()   # 序列化持久化檔的讀-改-寫,不與 notify_lock 互卡
# [codex P2] 寄信成功但持久化失敗(磁碟被防毒/備份鎖住等)的版本 → 不重寄,但留待下次偵測
# 時補寫,直到真的落地。否則:記憶體已標記已通知(本 process 不再寄)、磁碟卻沒記 → 重啟後重寄。
_his_drift_persist_pending: set = set()
_his_drift_persist_retry_inflight: set = set()   # 補寫進行中(擋並發、避免每次找視窗堆一條緒)
# [codex P2] 找視窗時快照的 (HIS 完整版本, 金絲雀裁決),供稽核在【動作當下】O(1) 取用。
# 刻意是單一 tuple(整體換掉)→ 讀取端不會拿到撕裂的組合;這只餵稽核紀錄,不參與任何
# 安全決策(故與「gate 不得讀可變全域」的結論不衝突)。
_his_last_sample: tuple = ("", "")
_contract_baseline_singleton = None


def _contract_baseline() -> "_ContractBaseline":
    global _contract_baseline_singleton
    if _contract_baseline_singleton is None:
        _contract_baseline_singleton = _ContractBaseline(
            get_conf_path(_CANARY_BASELINE_FILENAME))
    return _contract_baseline_singleton


# ── 外部動作稽核帳本(ExternalActionGateway 第一片,2026-07-17)────────────────
# 使用者定案「改版不擋只通知」後,預防性控制沒了 → 補償控制是【偵測性】紀錄:每次真的動到
# HIS 都留一筆(值、當下 HIS 版本、金絲雀裁決、回讀結果),事後查得出寫了什麼。帳本落在
# settings/(已 gitignore,不會進 public repo);【不得】寫入病人明文識別資料。
_action_ledger_singleton = None
_action_ledger_lock = threading.Lock()


def _action_ledger() -> "_ActionLedger":
    global _action_ledger_singleton
    with _action_ledger_lock:
        if _action_ledger_singleton is None:
            _action_ledger_singleton = _ActionLedger(
                get_conf_path(_LEDGER_FILENAME))
        return _action_ledger_singleton


# [codex P1] 稽核【絕不可阻塞熱鍵】。「不拋例外」不等於「不阻塞」:取 HIS title 會等到
# WIN_ENUM_TIMEOUT_SEC(3s)、寫檔/輪替/搶鎖也可能卡住,而 _record_his_action 被夾在「已送
# 出完成指令」與「開始輪詢 popup」之間 —— 檔案 IO 一卡就把做到一半的臨床自動化懸住。故:
# 熱鍵緒只做 O(1) 入列;取 title 與所有檔案 IO 都在背景寫入緒。佇列滿就【丟棄並回報】,
# 絕不等待(寧可少一筆稽核,也不可拖住 F 鍵)。
_LEDGER_QUEUE_MAX = 256
_ledger_queue: "Queue" = Queue(maxsize=_LEDGER_QUEUE_MAX)
_ledger_writer_started = False
_ledger_writer_lock = threading.Lock()
_ledger_dropped = 0            # 佇列滿被丟棄(未入列)
_ledger_write_failures = 0     # 已入列但 record() 落地失敗(磁碟拒寫/硬上限)
# [2026-08-02 第二輪外審 P1-04] 已落地、但 anchor 沒更新成功 → 這幾筆【無法證明
# 沒被截尾】。與 write_failures 分開計:那個是「沒寫進去」,這個是「寫進去了但
# 證不了完整」,混在一起會讓兩種問題都失焦。
# ★兩個計數,不是一個★(外審第 1 輪):anchor 記的是【累計】末筆 seq/hash,所以
# 後來任何一次成功的 anchor 更新,就把先前那幾筆也一起證明了 —— 只留一個永不歸零
# 的計數,會讓一次短暫失敗之後【每一次】健康檢查都報「有紀錄無法證明完整」並持續
# 寄信,而那時鏈其實已經完整。故:
#   _ledger_unanchored       目前【尚未被任何 anchor 涵蓋】的筆數 → 成功即歸零
#   _ledger_anchor_incidents 本次執行發生過幾次(只增,供 log 判斷是否常態性失敗)
_ledger_unanchored = 0
_ledger_anchor_incidents = 0
# [GPT-5.6 P2-05] 交易關聯 ID:同一次 F 鍵按下(一個 subsystem run)產生的所有稽核紀錄
# 共用一組 correlation_id,事後才回答得出「這筆 UVB 寫回和哪次 51019、哪次 F11 完成是同一
# 個病人流程」。每次熱鍵在新 thread 跑(run_subsystem_in_thread.wrapper),故用 thread-local
# 天然逐次隔離;由 wrapper 設定、_record_his_action 讀取(兩者同在該熱鍵緒上)。
_his_correlation = threading.local()
# [P2-05 / codex R1] Per-process session nonce。correlation id 的 token 部分是
# self._subsystem_token,每次啟動都從 0 重數,而帳本 settings/action_ledger.jsonl
# 是跨重啟持久化的 —— 少了 nonce,今天這個 process 的 "F11#42" 會與明天重開後另
# 一位病人的 "F11#42" 在帳本裡撞成同一 id,事後分群把不相干的流程併在一起,正好
# 廢掉這個欄位存在的理由。加一組 process 唯一的前綴(啟動時戳+隨機尾碼,依審查建議;
# time/random 皆已 import,免加 uuid 相依)。兩次啟動要撞需同一秒 AND 同一 24-bit
# 隨機值 —— 對稽核分群而言可忽略。
_SESSION_NONCE = f"{int(time.time()):x}{random.randint(0, 0xFFFFFF):06x}"


def _current_correlation_id() -> str:
    return getattr(_his_correlation, "cid", "") or ""
# [批次三] 稽核健康通知去重:同一問題摘要每個 process 只寄一次;mismatch 即時信
# 以 (action, 日期) 去重(同一功能同一天寄一次,避免連按 F 鍵洗信箱)。
# [codex P1] 「已寄」只在【寄成功後】才記(與 drift/止掛通知同一鐵律,已在別處犯過兩次):
# 先記再寄的話,一次暫時性 SMTP 失敗就把該問題整個 process 永久滅音 —— 偵測控制自廢。
# inflight 擋並發,sent 才是終局去重。
# [2026-07-28 擴充性] 原本這裡是 4 個集合 + 1 把 lock,而且 HIS 改版通知那邊還有
# 另一組同構的 8 個全域 —— 同一套「inflight / 寄成功才終局去重 / 失敗下次重試」的
# 樣板被重寫了四次,而寫錯的後果(告警永久滅音)看起來跟一切正常一模一樣。
# 改用 AlertDeduper:新增一種告警只要再開一個實例,不必再自己管集合與鎖。
_AUDIT_HEALTH_ALERTS = _AlertDeduper("audit-health")
_MISMATCH_ALERTS = _AlertDeduper("audit-mismatch")


# ─── 保留期清掃（第二輪外審 P1-03 / P1-02 / P3-02）────────────────────────
# ★宣告了保留期卻不主動執行，等於沒有保留期★
#   每一種落地檔原本各自清自己的，而且清理只發生在「產生那種檔案的事情再度發生」
#   的時候、大多還只看數量不看時效。細節見 cmuh_common/retention.py 的檔頭。
#   這裡集中宣告「什麼東西留幾天」，由啟動與每日排程各跑一次。
#
# ★天數與規則都在 cmuh_common/retention.py★（單一權威）——
#   產生這些檔的模組(autoclock / consult_query)與這裡都從那邊取。兩處各寫一個
#   數字遲早會不一致：外審第 1 輪就抓到 `.corrupt-*` 同時被宣告成 30 天
#   (cache_cleanup)與 90 天(我新加的規則)，於是「有 90 天搶救窗」是謊話。
#   `.corrupt-*` 因此不在本清單內，歸 cache_cleanup 管。


def _sweep_restart_err_files() -> int:
    """早夭子行程的 stderr 檔。`sweep_old_restart_err_files` 本來就有 TTL
    (RESTART_ERR_KEEP_SEC = 1 天),只是原本沒有任何人定期叫它。"""
    import tempfile

    from cmuh_common.paths import sweep_old_restart_err_files
    return int(sweep_old_restart_err_files(tempfile.gettempdir()) or 0)


def run_retention_sweep() -> None:
    """跑一輪保留期清掃並記 log。同步檔案 IO —— 勿在 UI/熱鍵緒直接呼叫。不拋。"""
    try:
        from cmuh_common.retention import sweep
        res = sweep(
            _retention_rules(),
            extra_tasks=[
                # 定位索引是逐【列】修剪(檔案要留著),不是刪整個檔。
                ("定位索引", _prune_locator_index),
                # 早夭 stderr 檔本來就有 TTL,只是原本沒人定期叫它。
                ("重啟錯誤檔", _sweep_restart_err_files),
            ])
        if not res.clean:
            # ★[2026-08-02 外審 P2-04] 保留期沒跑完不可以只是 info★
            #   這是個資留存的控制：默默失敗＝病歷號超期留在磁碟上而沒人知道。
            # ★[外審第四輪 自查] 判準要問【權威的那一支】★:原本只看
            #   `res.failed`(刪不掉),於是 R2-P2-03 加的「年齡讀不到」與
            #   R4-P2-01 加的「目錄問不到/列舉不了」對主程式★完全隱形★ ——
            #   同一份結果,背景清掃緒(用 `res.clean`)記 error、主程式記 info。
            #   「有沒有完全確認保留期」只能有一份判準。
            logging.error("[retention] ★有項目沒有清掃成功★ %s", res.summary())
        else:
            logging.info("[retention] %s", res.summary())
    except Exception:
        logging.debug("[retention] 清掃失敗（不影響任何流程）", exc_info=True)


def _prune_locator_index() -> int:
    """給 `retention.sweep` 的 extra_task：回「刪掉幾列」，失敗則【拋】。

    ★為什麼用拋的★ `sweep` 的契約是「callable 回傳處理掉幾筆」，而它已經會把
    例外記進 `res.failed[label]` —— 那正是我們要的呈現。回 0 反而會被當成
    「沒有過期的列」，那就是 P2-04 要修掉的那個混淆。
    """
    from cmuh_common.patient_locator import prune_index
    result = prune_index(get_conf_path(_LOCATOR_INDEX_FILENAME))
    if not result.ok:
        raise RuntimeError(result.describe())
    if result.corruption_detected:
        # ★[2026-08-02 外審第 2 輪 P2] 損毀分類不能只留在 PruneResult 裡★
        #   `sweep` 的 extra_task 契約只收一個整數，摘要因此只會印
        #   「定位索引×N」—— 看不出那 N 列裡有幾列是時間戳異常／格式損毀。
        #   而「直接刪除但記錄數量」正是不做 quarantine 的前提條件，
        #   所以這裡一定要有一行把它講出來（不含任何內容）。
        logging.warning("[retention] 定位索引：%s", result.describe())
    return result.removed


def audit_health_check(notify: bool = True) -> dict:
    """[GPT-5.6 批次三] 稽核健康檢查:驗證帳本完整性 + 彙整本次執行的遺失計數。

    讓稽核從「被動鑑識」變成「主動偵測」:verify 失敗/有遺失 → 寄信(同一問題寄成功後
    每個 process 只寄一次;寄失敗下次檢查重試)。供開機檢查、每日排程與設定頁按鈕共用。
    同步檔案 IO,【勿】在 UI/熱鍵緒直接呼叫(排程與按鈕都丟背景)。不拋。

    [codex P2] 走 ActionLedger.health_check(持寫入鎖)而非模組級快照:與寫入/輪替並行
    時裸讀檔案會看到「新紀錄+舊 anchor」的暫態 → 誤報竄改、寄假警報。"""
    snap = _action_ledger().health_check(dropped=_ledger_dropped,
                                         write_failures=_ledger_write_failures)
    # [P1-04] anchor 失敗不影響 verify(鏈本身仍完好),但它代表「這幾筆無法證明
    # 沒被截尾」—— 必須出現在摘要裡,否則使用者只會看到一切正常。
    # 用 _ledger_unanchored(尚未被涵蓋的筆數)而非歷史次數:後來成功的 anchor
    # 已經把先前那幾筆一起證明了,不該永遠報警。
    if _ledger_unanchored:
        snap = dict(snap)
        snap["unanchored"] = _ledger_unanchored
        snap["ok"] = False
        # ★level 不可留在 "ok"★(外審第 1 輪):`snap.get("level") or "warn"` 會把
        #   既有的 "ok" 原樣留下 → 設定頁顯示綠色 ✅ 卻是一次失敗的健康檢查。
        #   已是 "error" 就保留(比 warn 嚴重),其餘一律升到 "warn"。
        snap["level"] = "error" if snap.get("level") == "error" else "warn"
        snap["summary"] = (
            f"{snap.get('summary', '')}；另有 {_ledger_unanchored} 筆已寫入但"
            f"anchor 更新失敗(該幾筆無法證明未被截尾)").lstrip("；")
    try:
        if snap["ok"]:
            logging.info("[audit-health] %s", snap["summary"])
            return snap
        logging.warning("[audit-health][%s] %s", snap["level"], snap["summary"])
        if not notify:
            return snap
        # [2026-07-28 擴充性] inflight / 終局去重 / 失敗重試的樣板改用共用去重器,
        # 四條告警路徑不再各寫一份。語意不變:寄成功才終局去重,失敗或無收件人
        # → 下次檢查重試。
        def _send() -> bool:
            recipients = _developer_alert_recipients()
            if not recipients:
                return False
            level_tag = "帳本異常" if snap["level"] == "error" else "紀錄遺失"
            return bool(_send_alert_email_via_smtp(
                f"[皮膚科自動化] 稽核{level_tag}:{_machine_name_safe()}",
                f"外部動作稽核帳本健康檢查未通過。\n\n{snap['summary']}\n\n"
                f"層級:{snap['level']}(error=帳本無法證明完整/偵測性控制已失效;"
                f"warn=帳本完整但本次執行有動作沒被記到)\n"
                f"(同一問題此信只寄一次;詳見 log 與 settings/{_LEDGER_FILENAME})",
                recipients, category="system"))

        _AUDIT_HEALTH_ALERTS.send_once(snap["summary"], _send)
    except Exception:
        logging.debug("[audit-health] 通知失敗(不影響檢查結果)", exc_info=True)
    return snap


def _sample_patient_locator(main_hwnd: int = 0):
    """列舉 HIS 主視窗子控件,找出病人資訊橫幅並擷取【白名單】定位欄位。

    [2026-07-28 使用者] 「沒有紀錄該病人診間/診號/或是病歷號,這樣我沒辦法查詢是
    哪個病人有錯誤」。主視窗**標題列只有版本號**,病人資訊在上方一條獨立橫幅:
        版本、時段、診間、序號與病人識別資料在獨立橫幅中。

    僅供稽核異常時定位；2026-10-01 使用者要求照光熱鍵不再辨識病人橫幅。
    列舉子視窗有成本，醫院電腦須量測。
    ★用內容過濾而非 class 名稱識別★ 與 `_find_disposition_memo` 同一套思路,改版時
      比較不會整組失效;而且我們只【讀】不寫,誤判最壞的後果是拿不到定位資訊。
    ★姓名/生日不會離開這個函式★ 原文只存在區域變數,`parse_banner` 只回白名單 dict。
    絕不拋、絕不阻塞(WM_GETTEXT 走既有的逾時版本)。
    """
    if not main_hwnd:
        return None
    children: list = []

    _EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @_EnumProc
    def _cb(child, _lparam):
        children.append(int(child))
        return len(children) < _LOCATOR_MAX_CONTROLS

    try:
        ctypes.windll.user32.EnumChildWindows(main_hwnd, _cb, 0)
    except Exception:
        logging.debug("[locator] EnumChildWindows 例外", exc_info=True)
        return None
    # ★[2026-08-02 補審 P1] 這裡跑在熱鍵緒,而 mismatch 的典型成因就是 HIS 沒回應。
    #   預設 2.5 秒 × 400 個控件 ≈ 1,000 秒,期間所有熱鍵全被鎖住。
    #   → 單控件逾時壓到 120ms、整體 2 秒 deadline、每圈檢查 F12。
    #   抓不到定位資訊只是「查不到是哪個病人」,鎖住熱鍵卻是診間停擺,孰輕孰重很清楚。★
    _deadline = time.monotonic() + _LOCATOR_SCAN_BUDGET_SEC
    for hwnd in children:
        if time.monotonic() > _deadline:
            logging.info("[locator] 掃描超過 %.1fs 預算 → 放棄取定位資訊(不拖住熱鍵)",
                         _LOCATOR_SCAN_BUDGET_SEC)
            return None
        # ★[2026-08-02 補審第 2 次] F12 只中止【採樣】,不可往上拋★
        #   check_stop() 丟 SubsystemInterrupted,而本函式是從 _record_his_action
        #   的 mismatch 分支呼叫的 —— 拋出去會被那裡的廣義 except 吞掉,
        #   結果整筆稽核紀錄、定位索引與告警信【全部消失】。那比不檢查 F12 更糟:
        #   醫師按取消,系統就把「剛剛寫錯了」這件事一起忘掉。
        try:
            check_stop()
        except SubsystemInterrupted:
            logging.info("[locator] F12 取消 → 中止取定位資訊(稽核紀錄照常寫入)")
            return None
        try:
            text = _wm_gettext_timeout(hwnd, timeout_ms=_LOCATOR_CONTROL_TIMEOUT_MS)
        except Exception:
            continue
        try:
            loc = _parse_patient_banner(text)
        except Exception:
            logging.debug("[locator] 橫幅解析例外", exc_info=True)
            continue
        if loc:
            return loc
    logging.info("[locator] 掃過 %d 個控件仍找不到病人資訊橫幅"
                 "(院方改版或當下沒開病歷?)", len(children))
    return None


def _machine_name_safe() -> str:
    try:
        return str(os.environ.get("COMPUTERNAME") or "本機")
    except Exception:
        return "本機"


def _notify_audit_mismatch(action: str, detail: str, locator=None,
                           ts: str = "", expected: str = "") -> None:
    """[批次三] 回讀 mismatch 的即時通知:mismatch = 自動化寫的值與 HIS 讀回的不一致,
    正是「改版寫錯病歷」的第一時間訊號,不能等人翻帳本才發現。醫師端已有警告視窗
    (呼叫點既有),這封信給維護者。同功能同日去重;背景 daemon 緒寄,不卡帳本寫入緒。

    [2026-07-28 使用者] locator = 病人定位資訊(診間/診號/病歷號,白名單擷取)。
    ★索引檔的寫入在去重【之前】★ —— 去重擋掉的是信,不是紀錄:同一天第二個出問題
    的病人本來完全查不到,而 SMTP 掛掉時連第一個都會遺失。索引與 hash-chain 稽核
    帳本分開,帳本「不存病人明文識別」的既有定案不動。"""
    _loc_text = _format_patient_locator(locator)
    try:
        _append_locator_index(
            get_conf_path(_LOCATOR_INDEX_FILENAME),
            ts=ts or datetime.now().isoformat(timespec="seconds"),
            action=str(action), detail=str(detail), locator=locator)
    except Exception:
        logging.debug("[locator] 索引寫入失敗(不影響告警)", exc_info=True)
    # ★[2026-08-02 補審 P2] 一般 log 不可寫病歷號★
    #   automation_ui.log 是容量輪替(5MB×3)、沒有 30 天期限,而且常被整包交給
    #   開發者除錯 —— 本檔第 ~3996 行早就明訂病歷號不得寫進這個 log。
    #   這裡只留診間/診號(定位夠用),病歷號留在有明確保存期限的定位索引與告警信。
    logging.warning("[audit] 回讀不符:%s | 預期 %s | %s | 病人定位:%s"
                    "(完整定位含病歷號請查 settings/%s)",
                    action, expected or "(未提供)", detail,
                    _format_patient_locator_safe(locator), _LOCATOR_INDEX_FILENAME)

    key = f"{action}|{date.today().isoformat()}"
    # [codex P1] 先佔 inflight —— 必須在 spawn【之前】同步佔,否則兩次呼叫之間會各堆
    # 一條 60 秒逾時的寄信緒。寄成功才終局去重:寄失敗要能在下一次 mismatch 時重試,
    # 不可一次 SMTP 故障就把該功能整天滅音。[2026-07-28] 這套語意改由共用去重器保證。
    if not _MISMATCH_ALERTS.claim(key):
        return

    def _bg():
        sent_ok = False
        try:
            recipients = _developer_alert_recipients()
            if recipients:
                sent_ok = bool(_send_alert_email_via_smtp(
                    f"[皮膚科自動化] 回讀不符:{action}",
                    f"自動化寫入後回讀驗證不一致(該次寫入已依既有流程中止/警告醫師)。\n\n"
                    f"功能:{action}\n"
                    # [2026-07-28] 原本只印回讀值,看不出「本來要寫什麼」——
                    # 少了預期值就分不出是「寫錯」還是「讀錯/根本沒寫進去」。
                    f"預期寫入:{expected or '(未提供)'}\n"
                    f"實際回讀:{detail}\n"
                    f"病人定位:{_loc_text}\n"
                    f"時間:{ts or '(未提供)'}\n電腦:{_machine_name_safe()}\n\n"
                    f"這通常代表 HIS 改版/欄位位移 —— 請核對後於設定頁重新校正金絲雀。\n"
                    f"(同一功能同一天只寄一次;但【每一筆】都會記進 "
                    f"settings/{_LOCATOR_INDEX_FILENAME},同一天後續的病人請查該檔。)",
                    recipients))
        except Exception:
            logging.debug("[audit-health] mismatch 通知寄信失敗", exc_info=True)
        finally:
            _MISMATCH_ALERTS.release(key, sent_ok)

    try:
        threading.Thread(target=_bg, daemon=True, name="audit-mismatch-mail").start()
    except Exception:
        _MISMATCH_ALERTS.release(key, False)   # 緒沒起來 → 歸還,下次還能重試
        logging.debug("[audit-health] mismatch 通知緒啟動失敗", exc_info=True)


def _ledger_writer_loop(q=None) -> None:
    """背景寫入緒:只做落檔(鎖/輪替/寫檔)。這裡阻塞不影響臨床流程。
    [codex P2] 版本/裁決已在入列時就快照好,這裡不再做任何 Win32 採樣。

    q:綁定的佇列(啟動時決定,不每圈重讀全域 —— 否則測試/重設全域時,舊的寫入緒會跑去
    消費新的佇列)。收到 None 哨兵即收工。"""
    q = q if q is not None else _ledger_queue
    while True:
        try:
            item = q.get()
        except Exception:
            logging.debug("[ledger] 取佇列失敗", exc_info=True)
            continue
        try:
            if item is None:            # 哨兵 → 收工
                return
            # [2026-07-28] 項目多了第 5 個欄位(病人定位資訊,不進帳本)。
            # 容忍 4 元素的舊格式:關機排空時佇列裡可能還有改版前入列的項目。
            if len(item) >= 5:
                surface, action, fields, ts, locator = item[:5]
            else:
                surface, action, fields, ts = item
                locator = None
            # [GPT-5.6 第三輪] record() 回 False = 這筆稽核【沒有落地】(磁碟拒寫/硬上限)。
            # 原本丟棄回傳值 → 關機 flush 看 task_done 以為都寫完了、遺失無人知。至少要
            # 計數 + warning(完整的 audit health 面板待後續批次)。
            _res = _action_ledger().record(surface, action, ts=ts, **fields)
            if not _res:
                global _ledger_write_failures
                _ledger_write_failures += 1
                logging.warning("[ledger] 稽核寫入失敗(未落地,累計 %d 筆):%s %s",
                                _ledger_write_failures, surface, action)
            else:
                # getattr 預設 True:測試會把 record 換成回 bool 的 stub;
                # 「不知道 anchor 狀態」不該被算成一筆 anchor 失敗(假警報)。
                global _ledger_unanchored, _ledger_anchor_incidents
                if getattr(_res, "anchor_written", True):
                    _ledger_unanchored = 0       # 這次的 anchor 把先前那幾筆也涵蓋了
                else:
                    _ledger_unanchored += 1
                    _ledger_anchor_incidents += 1
                    logging.warning(
                        "[ledger] 稽核已寫入但 anchor 更新失敗(目前 %d 筆無法證明"
                        "完整;本次執行累計發生 %d 次):%s %s",
                        _ledger_unanchored, _ledger_anchor_incidents,
                        surface, action)
            # [批次三] 回讀不符 → 即時通知維護者(醫師端警告視窗在呼叫點既有;這封信
            # 讓改版寫錯不用等人翻帳本才發現)。async 寄,不卡本寫入緒。
            if str(fields.get("outcome", "")) == _LEDGER_MISMATCH:
                # ★[2026-08-01 外審 P2] 告警信/log/定位索引必須走【和帳本同一個】
                #   正規化★
                #   原本這裡對【原始物件】做 `str()`，理由是「value/detail 一定是
                #   audit_events 的型別，渲染不出原文」。但那正是呼叫端【漏改】時
                #   不成立的前提：傳進來的若是一段自由文字（例如誤傳的採樣原文），
                #   `ActionLedger.record()` 會把它記成 violation（內容不落地），
                #   而這裡的 `str()` 卻把**原文**送進 automation_ui.log、定位索引檔
                #   與告警信 —— 帳本守住了，旁邊三個出口全漏。
                #   這也讓「漏改的代價只是那一筆少了 value/detail」這個宣稱不成立。
                #   改成先過 `to_field_payload()`（與帳本同一條路）再 `render()`：
                #   未宣告型別的東西在這裡也只會渲染成 violation 描述。
                _notify_audit_mismatch(
                    action,
                    _ev_render(_ev_to_field_payload(
                        "detail", fields.get("detail", ""))),
                    locator=locator, ts=ts,
                    expected=_ev_render(_ev_to_field_payload(
                        "value", fields.get("value", ""))))
        except Exception:
            logging.debug("[ledger] 背景寫入失敗(不影響操作)", exc_info=True)
        finally:
            try:
                q.task_done()
            except Exception:
                pass


def _ensure_ledger_writer() -> None:
    global _ledger_writer_started
    if _ledger_writer_started:
        return
    with _ledger_writer_lock:
        if _ledger_writer_started:
            return
        threading.Thread(target=_ledger_writer_loop, args=(_ledger_queue,),
                         daemon=True, name="action-ledger-writer").start()
        _ledger_writer_started = True


# 關閉前排空稽核佇列的上限(秒)。夠久到寫完少量積壓,又不會讓使用者點 X 後枯等。
_LEDGER_FLUSH_TIMEOUT_SEC = 2.0
_ledger_shutting_down = False


def _flush_delivery_ledger_before_exit() -> None:
    """關閉前把【寄送帳本】還沒落地的變更補寫一次。

    ★[2026-08-08 外審第 10 輪第 3 回 P2-2]★ 這裡原本只排空【動作稽核】帳本
    (`_flush_ledger_before_exit`),寄送帳本完全沒被收尾 —— 而主程式是走
    `os._exit(0)` 結束的,`atexit` 不會跑。寫回失敗用完有界重試之後,
    那筆終局狀態就只留在記憶體,磁碟上還是 SUBMITTING。
    """
    try:
        led = _alert_ledger_obj
    except Exception:
        return
    if led is None:
        return
    try:
        led.flush()
    except Exception:
        logging.debug("[delivery] 關閉前補寫寄送帳本失敗(忽略)", exc_info=True)


# [2026-08-10 穩定性] 診間燈號迴圈例外的節流器(5 秒重排=不節流會洗版)
_CLINIC_LOOP_THROTTLE = _ThrottledExceptionLog()

_alert_reconciler = None
_alert_reconciler_lock = threading.Lock()
_alert_reconcile_inflight = False


def _kick_off_alert_reconcile(after=None) -> bool:
    """在背景跑一輪止掛信回查。→ 有沒有真的開起來（single-flight）。

    ★[外審第 2 輪 #3] 絕不可以串在刷新的關鍵路徑上★
    第一版直接在刷新 worker 裡同步呼叫。一輪最多回查 5 筆，每一筆
    `find_message_in_sent()` 各自開一條 IMAP 連線、socket timeout 12 秒 ——
    IMAP 主機不可達時，**掛號資料在送出第一個查詢之前就先卡 60 秒以上**，
    而且每 10 分鐘重來一次。止掛提醒本身就會跟著延遲。
    為了觀測寄信結果而延後臨床資料，方向完全反了。

    ★single-flight★ 上一輪還沒跑完就不要再開一條：IMAP 慢的時候，
    每次刷新各開一條執行緒會累積成一堆卡住的連線（而它們正是慢的原因）。
    """
    global _alert_reconcile_inflight
    with _alert_reconciler_lock:
        if _alert_reconcile_inflight:
            logging.debug("[delivery] 上一輪回查還沒結束 → 這次不另開")
            return False
        _alert_reconcile_inflight = True

    def _worker():
        global _alert_reconcile_inflight
        try:
            try:
                _reconcile_alert_deliveries()
            except Exception:
                logging.debug("[delivery] 背景回查失敗(不影響任何事)",
                              exc_info=True)
            # ★[#71] 掃描【一定要在回查之後】★ 它要用的是收斂【之後】的
            #   帳本狀態；排在前面的話，每一輪看到的都是上一輪的結果。
            # ★而且回查失敗時照樣要跑★ 逾期解除抑制那條路不可以依賴
            #   回查成功 —— 那正是「出口依賴一個會壞的東西」。
            #   所以它在【外層】try 裡、自己再包一層，不是接在 except 後面。
            if after is not None:
                try:
                    after()
                except Exception:
                    logging.debug("[ALERT] 抑制紀錄掃描失敗", exc_info=True)
        finally:
            with _alert_reconciler_lock:
                _alert_reconcile_inflight = False

    try:
        threading.Thread(target=_worker, name="AlertReconcile",
                         daemon=True).start()
        return True
    except Exception:
        # 開不出執行緒(資源耗盡)→ 放掉旗標，下一輪再試。★不可以留著卡住★
        with _alert_reconciler_lock:
            _alert_reconcile_inflight = False
        logging.debug("[delivery] 開不出回查執行緒", exc_info=True)
        return False


def _reconcile_alert_deliveries(now=None, finder=None) -> int:
    """把【止掛信】帳上的 UNKNOWN／卡住的 SUBMITTING 拿去寄件備份回查。

    ★[2026-08-09 外審 P1-04] 主程式也必須自己收斂★
    回查原本只寫在 `consult_query.py` 裡,但寫進這本帳的有兩支程式 ——
    止掛提醒信是【主程式】寄的。只跑主程式、沒裝會診查詢的診間電腦,
    那些 UNKNOWN 與卡住的 SUBMITTING **永遠不會有人去收斂**;
    一旦把帳本接成寄送閘門,它們會永久擋住同一個 business key 的重寄。

    實作與會診端共用 `cmuh_common.delivery_reconcile`,節流是跨 process 的
    (同一台機器上兩支程式不會同時回查同一批)。fail-open:壞掉不影響刷新。
    """
    global _alert_reconciler
    try:
        with _alert_reconciler_lock:
            if _alert_reconciler is None:
                from cmuh_common.delivery_reconcile import Reconciler
                # lambda = 延遲查找（見 consult_query 同一處的說明）
                _alert_reconciler = Reconciler(lambda: _get_alert_ledger(),
                                               tag="delivery/alert")
            rec = _alert_reconciler
        return rec.run_once(now=now, finder=finder)
    except Exception:
        logging.debug("[delivery] 止掛信回查失敗(不影響刷新)", exc_info=True)
        return 0


def _flush_ledger_before_exit(timeout: float = _LEDGER_FLUSH_TIMEOUT_SEC) -> bool:
    """[codex P2] os._exit(0) 前把佇列中的稽核紀錄盡量寫完(daemon 緒會被直接砍掉)。

    【必須等到 task_done】而不是 queue.empty():最後一筆被取走的瞬間佇列就空了,但
    ActionLedger.record() 可能還在寫 —— 那時 os._exit 會把寫到一半的動作砍掉。故等
    unfinished_tasks 歸零(= 真的寫完),並停止收新項目。有硬逾時,絕不拖延關閉。"""
    global _ledger_shutting_down
    try:
        _ledger_shutting_down = True          # 不再收新的稽核項目
        if not _ledger_writer_started:
            return _ledger_queue.unfinished_tasks == 0
        deadline = time.time() + max(0.0, float(timeout))
        with _ledger_queue.all_tasks_done:
            while _ledger_queue.unfinished_tasks:
                remaining = deadline - time.time()
                if remaining <= 0:
                    logging.warning("[ledger] 關閉前排空逾時,尚有 %d 筆稽核未寫入",
                                    _ledger_queue.unfinished_tasks)
                    return False
                _ledger_queue.all_tasks_done.wait(remaining)
        return True
    except Exception:
        logging.debug("[ledger] 關閉前排空失敗(忽略)", exc_info=True)
        return False


def _record_his_action(surface: str, action: str, main_hwnd: int = 0,
                       **fields) -> None:
    """記一筆 HIS 外部動作(非同步)。補上【動作當下】的 HIS 版本與金絲雀裁決。

    【絕不阻塞、絕不拋】:熱鍵緒只做 O(1)(讀快照 tuple + 入列),寫檔在背景緒。
    [codex P2] 版本/裁決取自 _his_last_sample(找視窗時的快照),不在此做 Win32 採樣 ——
    既不會等 3s,也不會像「背景緒稍後才採樣」那樣在佇列積壓時記到 HIS 重啟後的新版本。
    main_hwnd 僅為呼叫端相容保留,不再用於採樣。
    【不得傳入 PII】:value/detail 只放非 PII 的值(醫令代碼/劑量/療程數);病歷號、姓名、
    卡號,以及【採樣到的 HIS 欄位原文】(可能誤抓到識別資料)一律不得傳入。"""
    global _ledger_dropped
    try:
        if _ledger_shutting_down:
            # 關閉排空中 → 不再收新項目(否則排空永遠追不上、拖延關閉)
            return
        if "his_version" not in fields or "canary" not in fields:
            ver, canary = _his_last_sample          # 單次 tuple 讀取,不會撕裂
            fields.setdefault("his_version", ver)
            fields.setdefault("canary", canary)
        fields.setdefault("app_version", str(CURRENT_VERSION))
        # [P2-05] 同一次熱鍵流程的所有紀錄共用 correlation_id(在熱鍵緒讀 thread-local,
        # 非空才設 → 非熱鍵路徑呼叫時留空,不硬塞)。
        _cid = _current_correlation_id()
        if _cid:
            fields.setdefault("correlation_id", _cid)
        ts = datetime.now().isoformat(timespec="seconds")   # 動作發生當下的時間
        # [2026-07-28 使用者] 回讀不符時,在【動作當下】採樣病人定位資訊 —— 這是
        # 唯一能保證抓到正確病人的時機(背景緒稍後才採樣可能已經換病人了)。
        # ★不進 fields★ fields 會落進 hash-chain 稽核帳本,而帳本明訂不存病人明文
        #   識別;定位資訊走佇列的獨立欄位,只給告警信與定位索引檔用。
        # 只在 mismatch 時採樣:列舉子視窗有成本,不可放進正常路徑。
        locator = None
        if str(fields.get("outcome", "")) == _LEDGER_MISMATCH:
            locator = _sample_patient_locator(main_hwnd)
        _ensure_ledger_writer()
        _ledger_queue.put_nowait(
            (str(surface), str(action), dict(fields), ts, locator))
    except Exception:
        # 佇列滿(Full)或其他任何問題 → 丟棄,絕不等待
        _ledger_dropped += 1
        logging.warning("[ledger] 稽核紀錄入列失敗/佇列滿 → 丟棄(累計 %d 筆)",
                        _ledger_dropped)


def _his_title_version(title: str):
    """從主視窗 title 取 HIS 主版本號(6-8 位數字,如 1150629);找不到回 None。純函式,好測。"""
    m = _HIS_VERSION_RE.search(title or "")
    return m.group(1) if m else None


def _his_title_version_full(title: str):
    """[金絲雀 2026-07-17] 取含尾碼的完整版本(如 1150629.01);無尾碼時等同主版本;找不到回 None。
    純函式。尾碼是否納入 DRIFT 判定,取決於基線是否帶尾碼(見 sample_his_current_fp)。"""
    m = _HIS_VERSION_FULL_RE.search(title or "")
    return m.group(1) if m else None


def _code_calibration_supersedes(machine_calibrated_at) -> bool:
    """程式碼的校正是不是比這台機器上那一次「重新校正」**更晚做的**。

    ★判準是「哪一次驗證比較新」,不是「哪個 HIS 版本號比較大」★
    版本號大小是代理指標,而且會答錯最重要的那一題:一台 HIS 仍停在舊版的機器,
    使用者今天在該機實測完按下「重新校正」—— 版本號比較會判程式碼勝出,
    於是按鈕顯示「已記錄為新基線」卻立刻又報改版,★變成謊報成功的空操作★。
    兩邊記的其實都是【一次人做的驗證】:機器基線檔有 `calibrated_at`,
    程式碼的 `CALIBRATION_HISTORY[0].date` 是那次實測的日期。比時間才對得上。

    ★比不出來一律回 False(保留機器基線)★:格式怪、缺欄位、檔被改壞時,
    使用者親手按過的那次校正不可以被無聲蓋掉。
    ★而「比不比得出來」要真的去解析,不可以只看長度★(外審 2026-08-27):
    `0000-00-00` 長度剛好 10 卻不是日期,字典序又必然小於任何真日期 ——
    只檢查形狀的話,一個壞掉的時間戳反而會讓程式碼無條件接手,
    正好違反這裡宣告的 fail-safe 方向。
    """
    try:
        code_day = date.fromisoformat(
            str(_HIS_CONTRACT.CALIBRATION_HISTORY[0].date).strip())
        machine_day = date.fromisoformat(
            str(machine_calibrated_at or "").strip()[:10])
    except (AttributeError, IndexError, TypeError, ValueError):
        return False
    return code_day > machine_day


def _his_write_baseline_fp() -> dict:
    """HIS 寫入契約基線指紋:優先使用者校正過的基線檔;無則以硬編碼校正版本為隱性基線。

    ★[2026-08-27 使用者定案] 程式碼的校正比機器那次校正【更晚】時,以程式碼為準★
    每次院方改版,每一台【曾經按過「重新校正」】的機器都會各自留一份基線檔,
    而那份檔會蓋掉程式碼的校正版本 —— 於是團隊已經實測、寫進
    `CALIBRATION_HISTORY`(帶憑據)的新校正,對那些機器完全不算數:每台都要
    有人再按一次按鈕,不按就一直收改版通知。`CALIBRATION_HISTORY` 是團隊級的
    驗證紀錄,比某台機器七月按下的那一次晚,就該接手。

    (2026-11-25 起選單 id 依 HIS 版本取用;已登記的版本見 `_his_write_verdict_for`,
    下面這段只剩【沒登記】的版本適用。)
    ★這不會讓落後的機器變得比較安全,而是相反★:沒登記的版本沒有專屬 id。一台 HIS 仍停在舊版的機器,原本因為「基線=現況」
    而靜悄悄地用新版 id 去按舊版選單;接手之後那台會被判為改版而通知 ——
    這正是它本來就該收到的警告。而使用者若在該機實測後按「重新校正」,
    那次校正比程式碼晚 → 立刻蓋回機器的基線,按鈕仍然真的有效。
    """
    rec = _contract_baseline().info(_CANARY_HIS_SURFACE)
    fp = (rec or {}).get("fingerprint")
    if isinstance(fp, dict) and fp.get("title_version"):
        if _code_calibration_supersedes((rec or {}).get("calibrated_at")):
            return {"title_version": _HIS_CALIBRATED_VERSION}
        return fp
    return {"title_version": _HIS_CALIBRATED_VERSION}


def sample_his_current_fp(title: str):
    """從 title 採樣 HIS 寫入契約現況指紋;採不到版本回 None(→ 裁決 UNKNOWN,不擋)。純函式。

    [金絲雀 2026-07-17] 除主版本 title_version(1150629)外,另存含尾碼的 title_version_full
    (1150629.01)。compare_fingerprint 以【基線的鍵】為比對範圍,而隱性硬編碼基線只含
    title_version → 尾碼預設【不】比對(不會一開機就把 F 鍵全擋死);唯有使用者在實機
    「重新校正」把現況(含 full)寫進基線後,尾碼變動(.01→.02)才會被判 DRIFT。這樣
    既補上 GPT 指出的尾碼 false-negative,又不冒盲抓尾碼把熱鍵全擋死的風險。"""
    ver = _his_title_version(title)
    if ver is None:
        return None
    fp = {"title_version": ver}
    full = _his_title_version_full(title)
    if full is not None:
        fp["title_version_full"] = full
    return fp


def _his_write_verdict_for(title: str):
    """純函式:給 title 算 HIS 寫入契約裁決(現況 vs 基線)。gate/顯示/校正共用,無副作用。"""
    current = sample_his_current_fp(title)
    baseline = _his_write_baseline_fp()
    # [2026-11-25 使用者] 已登記 id 的版本(各機可能不同)都算已校正,不是改版。
    # 主版本與基線相同時仍照基線比對(保留「重新校正」的尾碼敏感度)。
    ver = (current or {}).get("title_version")
    if (ver in _HIS_CONTRACT.MENU_IDS_BY_VERSION
            and ver != baseline.get("title_version")):
        baseline = {"title_version": ver}
    return _canary_compare(_CANARY_HIS_SURFACE, baseline, current)


# [使用者定案 2026-07-20] 金絲雀改版偵測、稽核健康/回讀不符等「開發者維護訊息」只寄給
# 開發者本人,【不】寄給止掛提醒那組臨床收件人(改版訊息不該騷擾其他醫師)。
# [2026-12-22] 名單在本機設定 settings/mail_contacts.json,見 cmuh_common.mail_contacts;
# consult_query 也用同一份。
def _developer_alert_recipients() -> list:
    """開發者維護通知(金絲雀改版、稽核健康/mismatch)的收件人 = 開發者本人。
    與臨床止掛提醒收件人(AutomationApp.alert_email_recipients)刻意分開。

    ★[2026-08-02 第二輪外審 P1-05] 這裡原本還有一支模組級的
    `_load_alert_recipients()`,用裸 except 把任何讀取失敗都回成空 list。外審指出
    那違反 repo 自己的規約(讀取失敗必須分 ok/missing/corrupt/error,暫時性 error
    不可當成沒有資料)—— 機制上完全正確,但它自 2026-07-28 開發者告警拆出去之後
    就【沒有任何呼叫端】了,是孤兒。臨床止掛提醒走的是
    `load_threshold_settings()`(已用 load_json_dict_ex 分級,且 2026-07-26 補了
    「本次執行曾讀不到就拒絕存檔」的閘門),不受影響。
    所以正確處置是刪掉,不是替一支沒人用的函式加固。"""
    return _developer_alert_recipients_shared()


def _his_drift_current_version(verdict) -> str:
    """從裁決取現況版本(顯示用)。
    [codex] 優先用含尾碼的完整版本(title_version_full)—— 否則同主版本的點版(如 1150714.01
    與 1150714.02)會共用同一 key、後者被去重吃掉、漏通知。無 full 差異則退主版本,再退 detail。"""
    cur_major = None
    for ch in (verdict.changes or []):
        if not ch:
            continue
        if ch[0] == "title_version_full":
            return str(ch[2])
        if ch[0] == "title_version":
            cur_major = str(ch[2])
    if cur_major is not None:
        return cur_major
    return verdict.detail or "unknown"


def _his_drift_notify_key(verdict) -> str:
    """[P2-03] 通知去重/持久化 key = 現況版本 @ 基線版本。
    含【基線】的用意:使用者重新校正後(基線變),若對新基線仍偵測到改版,視為新情況、
    允許再通知一次,不會被舊記錄永久壓住(否則校正到一半的錯基線會讓真改版靜音)。"""
    cur = _his_drift_current_version(verdict)
    base = ""
    for ch in (verdict.changes or []):
        if not ch:
            continue
        if ch[0] == "title_version_full":
            base = str(ch[1])
            break
        if ch[0] == "title_version":
            base = str(ch[1])
    return f"{cur}@{base}"


def _load_his_drift_notified() -> tuple:
    """讀持久化的『已通知改版版本』{ver_key: iso_ts},剪掉超過保留天數的舊項。不拋。
    回 (dict, transient_error):transient_error=True 代表【暫時性】讀取失敗(檔案被防毒/備份
    軟體鎖住等,原檔通常仍完好)—— 呼叫端【不可】拿回傳的空 dict 去覆寫原檔、也不該把它
    當權威而標記 seed 完成(那會把已通知記錄清成空 → 重啟重寄)。missing/corrupt 則非暫時,
    回空 dict + False(檔案已不存在/已被 backup 移走,可安全覆寫)。"""
    d, status = _safe_load_json_ex(get_conf_path(HIS_DRIFT_NOTIFIED_FILENAME),
                                   default={})
    if status == "error":
        return ({}, True)
    if not isinstance(d, dict):
        return ({}, False)
    cutoff = (date.today()
              - timedelta(days=HIS_DRIFT_NOTIFIED_RETAIN_DAYS)).isoformat()
    return ({str(k): str(v) for k, v in d.items()
             if isinstance(v, str) and v[:10] >= cutoff}, False)


def _seed_his_drift_notified_once() -> None:
    """[P2-03] 把磁碟記錄載入記憶體集合(冪等)→ 重啟後同一改版版本不再重寄。
    檔案 IO 在 persist_lock 內做,只把結果快速塞進 notify_lock 保護的集合(鎖序 persist→notify,
    無其他路徑反向,故不會死鎖)。開機背景任務先跑;偵測到改版時也會呼叫作為後備。

    [codex P2] 暫時性讀取失敗(transient)時【不標記完成】—— 否則把暫時讀不到當成「沒有任何
    已通知記錄」,會讓先前已通知的版本重寄。下次呼叫會再試。回是否已成功載入(供呼叫端在
    載不進來時延後通知,避免以空集合為權威而重寄)。"""
    global _his_drift_persist_loaded
    with _his_drift_persist_lock:
        if _his_drift_persist_loaded:
            return True
        d, transient = _load_his_drift_notified()
        with _his_drift_notify_lock:
            _his_drift_notified_versions.update(d.keys())
        if not transient:
            _his_drift_persist_loaded = True
        return _his_drift_persist_loaded


def _persist_his_drift_notified(ver_key: str) -> bool:
    """把某改版版本標記為『已通知』寫入磁碟(讀-改-寫在 persist_lock 內序列化,附時間戳、
    順帶剪舊)。回是否成功持久化。檔案 IO 不持 notify_lock,不拖住找視窗/熱鍵去重檢查。不拋。

    [codex P2] 讀到暫時性錯誤 →【不覆寫】(否則用只含新 key 的 dict 清掉既有記錄);寫失敗
    也回 False,呼叫端把 key 留在 pending、下次偵測時(不重寄)再補寫。"""
    try:
        with _his_drift_persist_lock:
            d, transient = _load_his_drift_notified()
            if transient:
                return False        # 原檔可能完好 → 不可用殘缺 dict 覆寫
            d[str(ver_key)] = datetime.now().isoformat(timespec="seconds")
            _atomic_write_json(get_conf_path(HIS_DRIFT_NOTIFIED_FILENAME), d)
            return True
    except Exception:
        logging.debug("[金絲雀] 寫入已通知改版記錄失敗(留待重試)", exc_info=True)
        return False


def _retry_pending_his_drift_persist(ver_key: str) -> None:
    """[codex P2] 某版本先前寄成功但持久化失敗(留在 pending)→ 補寫一次(不重寄)。
    補寫是檔案 IO(讀-改-寫 + 可能觸發 0.55s 重試),【不可】在找視窗/熱鍵路徑同步做 →
    丟背景 daemon 緒。retry_inflight 擋並發,避免每次找視窗都堆一條補寫緒。寫成功清 pending。"""
    with _his_drift_notify_lock:
        if (ver_key not in _his_drift_persist_pending
                or ver_key in _his_drift_persist_retry_inflight):
            return
        _his_drift_persist_retry_inflight.add(ver_key)

    def _bg() -> None:
        try:
            if _persist_his_drift_notified(ver_key):
                with _his_drift_notify_lock:
                    _his_drift_persist_pending.discard(ver_key)
        finally:
            with _his_drift_notify_lock:
                _his_drift_persist_retry_inflight.discard(ver_key)

    try:
        threading.Thread(target=_bg, daemon=True,
                         name="canary-drift-persist-retry").start()
    except Exception:
        with _his_drift_notify_lock:
            _his_drift_persist_retry_inflight.discard(ver_key)
        logging.debug("[金絲雀] 持久化補寫緒啟動失敗(下次再試)", exc_info=True)


# [2026-07-23 使用者] 金絲雀「HIS 改版」通知的寄件閘:只由【本機啟用 watchdog】的電腦寄出。
_his_drift_watchdog_gate_logged = False


def _watchdog_enabled_on_this_machine() -> bool:
    """本機 watchdog 總開關(settings/watchdog_config.json 的 master_enabled)是否啟用。
    讀取失敗一律回 False —— 保守:寧可這台不寄,也不要因讀取例外讓每台機器又都改回亂寄。"""
    try:
        from cmuh_common.watchdog_core import load_config as _wd_load
        return bool(_wd_load().get("master_enabled", False))
    except Exception:
        logging.debug("[金絲雀] 讀 watchdog master_enabled 失敗 → 視為未啟用,不寄改版通知",
                      exc_info=True)
        return False


def _seed_his_drift_notified_if_watchdog() -> None:
    """[codex R1] 開機預載去重狀態的 watchdog gate。只有【本機啟用 watchdog】(=會寄改版通知
    的機器)才需要把 his_drift_notified.json 載回記憶體;非 watchdog 機完全【不碰】該檔——不
    seed、不會因壞檔被 safe_load_json_ex 改名成 .corrupt-*,與 _notify_his_drift 的寄件 gate
    契約一致(非 watchdog 機不參與改版通知的任何持久化狀態)。"""
    if _watchdog_enabled_on_this_machine():
        _seed_his_drift_notified_once()


def _notify_his_drift(verdict) -> None:
    """[金絲雀 2026-07-17 使用者定案] 偵測到 HIS 改版 → 【寄信通知一次】(每個現況版本只寄
    一次,避免洗版),但【不擋自動寫入、不跳警告視窗】。功能照常執行;醫師若發現異常會自行
    停用。理由:實務上「誤擋 + 每按一次跳窗」比偶發改版更難用;改版風險由醫師現場判斷兜底。
    寄信丟背景 daemon 緒(SMTP 逾時可達 60s,絕不可卡住熱鍵/找視窗流程)。

    [codex] 「已通知」只在【寄信成功後】才記,寄失敗/起緒失敗則釋放、留待下次找視窗重試
    (否則一次暫時性 SMTP 失敗就讓該版本整個 process 再也不通知)。同時用 in-flight 集合鎖住
    「同版本同時只允許一次寄送」,避免每次找視窗都堆一條 60s 逾時的背景緒。

    [P2-03] 去重跨重啟持久化(_persist_his_drift_notified);key 含基線(_his_drift_notify_key)。
    無收件人時【不起緒】,只每版本記一次 log —— 否則沒設收件人時每次找視窗都堆一條立即結束
    的緒。"""
    global _his_drift_watchdog_gate_logged
    # [2026-07-23 使用者] 只有本機啟用 watchdog 才寄 HIS 改版通知。HIS 改版是【全域事件】,
    # 每台診間機都會各自偵測到 → 不 gate 的話開發者信箱會被 N 台灌同一封信。watchdog
    # master_enabled 是 per-machine opt-in(常開的那台主機才勾)→ 天然收斂成單一寄件來源。
    # ★取捨:若那台 watchdog 機當下沒開,這封改版通知就沒人寄(使用者接受:寧可單一來源偶
    # 爾漏,也不要 N 台狂寄)。★ 本機【本地】的偵測 warning(_sample_his_write_contract 的
    # _his_canary_warned)不受影響,現場診斷仍在;此處被 gate 掉時另記一次 process 級 log。
    if not _watchdog_enabled_on_this_machine():
        if not _his_drift_watchdog_gate_logged:
            _his_drift_watchdog_gate_logged = True
            logging.info("[金絲雀] 偵測到 HIS 改版,但本機未啟用 watchdog → 不寄改版通知"
                         "(由 watchdog 主機統一寄,避免多台重複灌信)。")
        return
    if not _seed_his_drift_notified_once():        # 冪等;開機背景已載,這裡後備
        # [codex P2] 持久化去重狀態這次載不進來(檔案暫時被鎖)→ 本次【不寄】,避免把已通知
        # 的版本重寄。改版是持久狀態,下次找視窗會再試 seed,載到後才寄(頂多延後幾次)。
        logging.debug("[金絲雀] 去重狀態暫時載不進 → 本次延後改版通知,避免重寄")
        return
    ver = _his_drift_current_version(verdict)      # 顯示用
    ver_key = _his_drift_notify_key(verdict)       # 去重/持久化用(現況@基線)
    with _his_drift_notify_lock:
        already = ver_key in _his_drift_notified_versions
        inflight = ver_key in _his_drift_inflight_versions
    if inflight:
        return
    if already:
        # 已寄過(本 process);若當初持久化失敗留在 pending → 這次(不重寄)補寫一次
        _retry_pending_his_drift_persist(ver_key)
        return
    # [P2-03] 收件人檢查便宜(讀 JSON)且只在偵測到改版(罕見)才走到 → 同步檢查;沒收件人
    # 就【不起緒】,每版本記一次 log。有收件人才進 in-flight + 起背景緒寄(SMTP 才是慢的)。
    recipients = _developer_alert_recipients()
    if not recipients:
        with _his_drift_notify_lock:
            if ver_key not in _his_drift_no_recipient_logged:
                _his_drift_no_recipient_logged.add(ver_key)
                logging.warning("[金絲雀] 偵測到改版(%s)但未設定通知收件人 → 無法寄信;"
                                "請於設定頁設定止掛提醒收件人", ver)
        return
    with _his_drift_notify_lock:
        if (ver_key in _his_drift_notified_versions
                or ver_key in _his_drift_inflight_versions):
            return
        _his_drift_inflight_versions.add(ver_key)

    subject = f"[皮膚科自動化] 偵測到 HIS 主視窗改版:{ver}"
    body = (f"HIS 主視窗版本與金絲雀校正基線不符。\n\n{verdict.human()}\n\n"
            f"F 鍵自動化【未被擋下、仍照常執行】(依使用者設定:改版只通知、不停用)。\n"
            f"請盡快核對 F1–F11 選單 id 是否仍正確;若功能異常,請先手動停用該熱鍵,並更新"
            f"校正版本(_HIS_CALIBRATED_VERSION)或於設定頁按「重新校正」把現況記為新基線。\n\n"
            f"(同一版本此信只寄一次;跨重啟亦不重寄。)")

    def _bg() -> None:
        ok = False
        try:
            ok = bool(_send_alert_email_via_smtp(subject, body, list(recipients),
                                                category="system"))
        except Exception:
            logging.debug("[金絲雀] 改版通知寄信失敗(不影響操作),稍後重試", exc_info=True)
        finally:
            with _his_drift_notify_lock:
                _his_drift_inflight_versions.discard(ver_key)
                if ok:   # 只有真的寄成功才標記「已通知」,失敗留待重試
                    _his_drift_notified_versions.add(ver_key)
            if ok:       # 持久化在鎖外(檔案 IO 不拖住去重檢查)
                if not _persist_his_drift_notified(ver_key):
                    # [codex P2] 寄成功但沒能持久化 → 記憶體已標記(本 process 不再寄),留 pending
                    # 下次偵測時補寫;否則重啟後磁碟無記錄 → 重寄。
                    with _his_drift_notify_lock:
                        _his_drift_persist_pending.add(ver_key)

    try:
        threading.Thread(target=_bg, daemon=True, name="canary-drift-mail").start()
    except Exception:
        # 連背景緒都起不了 → 釋放 in-flight,讓下次找視窗可重試(不永久卡住通知)
        with _his_drift_notify_lock:
            _his_drift_inflight_versions.discard(ver_key)
        logging.debug("[金絲雀] 通知背景緒啟動失敗(稍後重試)", exc_info=True)


def _sample_his_write_contract(title: str) -> None:
    """[金絲雀 2026-07-17 使用者定案] 找到主視窗時採樣裁決:偵測到院方改版(DRIFT)→ 記一次
    warning log + 【寄信通知一次】(每個新版本一次);【不擋自動寫入、不跳窗】——誤擋+洗版
    比偶發改版更難用,改版風險由醫師現場判斷兜底(發現功能異常自行停用)。

    [codex P2] 順手把「版本 + 裁決」快照進 _his_last_sample:稽核要記的是【動作當下】的
    版本,不能等背景緒稍後自己去採樣(佇列積壓時 HIS 可能已重啟/升版,會記到錯的版本,
    甚至撞到 hwnd 重用)。這裡本來就在每次找視窗時執行,快取等於動作前一刻的真實版本。"""
    global _his_canary_warned, _his_last_sample
    v = _his_write_verdict_for(title)
    # 單一 tuple 指派 → 讀取端不會拿到撕裂的 (版本, 裁決) 組合
    _his_last_sample = (_his_title_version_full(title) or "", v.status)
    # 裁決(v.status,事實)→ 套政策 → 動作。現行政策 NOTIFY_ONLY 下:DRIFT→NOTIFY、
    # 其餘→PROCEED。走 policy_action 而非 v.is_drift 直判,是為了讓「政策」真的驅動行為
    # (未來改 POLICY_BLOCK_ON_DRIFT,這裡才會收到 ACTION_BLOCK 而需要加擋下路徑)。
    action = _canary_policy_action(v.status, _HIS_CANARY_POLICY)
    if action == _CANARY_ACTION_PROCEED:
        return
    if action == _CANARY_ACTION_NOTIFY:
        if not _his_canary_warned:
            _his_canary_warned = True
            logging.warning("[金絲雀] %s", v.human())
        _notify_his_drift(v)
    # ACTION_BLOCK:NOTIFY_ONLY 政策下不會走到;未來改擋寫入政策時在此加擋下訊號。


def _his_menu_id(name: str, main_hwnd: int) -> int:
    """這個 HIS 視窗要送的選單 id(F1~F5 代碼輸入、F9/F10 同意書、F11 完成不印)。

    [2026-11-25 使用者] 各台電腦的 HIS 版本可能不同 → 依標題版本查 his_contract。
    標題這次讀不到 → 用剛才找視窗時的版本快照;都沒有 → 預設版本。

    [外審 2026-12-10] 都讀不到版本、這台也沒有用本機快速修正指定版本,而且各登記版本對
    這個功能的 id 不一致 → 回 0(不送):猜錯 = 熱鍵打到別的功能。呼叫端把 0 當成送出失敗。"""
    ver = (_his_title_version(_his_title_of(main_hwnd))
           or _his_title_version(f"V.{_his_last_sample[0]}"))
    if not ver and not _HIS_CONTRACT.machine_calibrated() and _HIS_CONTRACT.unambiguous_id(name) is None:
        logging.warning("[his-contract] 讀不到 HIS 版本,各版本的 %s 不一致 → 不送(避免打到別的功能)", name)
        return 0
    menu_id = _HIS_CONTRACT.menu_ids_for(ver)[name]
    logging.info("[his-contract] HIS 版本 %s → %s=%s", ver or "(讀不到)", name, menu_id)
    return menu_id


def _find_hospital_main_window() -> int:
    """找主程式視窗 (class=TFopdmain, title 含「西醫門診醫師作業」)。
    回傳 hwnd；找不到回 0。

    [W2 2026-07-03] callback 內用 raw GetWindowTextW(送 WM_GETTEXT),HIS GUI 執行緒
    凍結時會【無限期阻塞】。此函式是每支熱鍵最先呼叫的入口 → 一卡整個熱鍵子系統死。
    故整個列舉丟到 daemon thread + 逾時,逾時回 0(當作沒找到),讓熱鍵乾淨中止而非卡死。"""
    def _enum() -> int:
        found = [0]

        EnumWindowsProc = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @EnumWindowsProc
        def cb(hwnd, lparam):
            try:
                if not ctypes.windll.user32.IsWindowVisible(hwnd):
                    return True
                cls_buf = ctypes.create_unicode_buffer(64)
                ctypes.windll.user32.GetClassNameW(hwnd, cls_buf, 64)
                if cls_buf.value != _HOSPITAL_WIN_CLASS:
                    return True
                n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if n > 0:
                    t_buf = ctypes.create_unicode_buffer(n + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, t_buf, n + 1)
                    if _HOSPITAL_WIN_TITLE_KW in t_buf.value:
                        found[0] = hwnd
                        # [金絲雀] 採樣 HIS 寫入契約(版本)並裁決,供危險寫入 gate 讀
                        _sample_his_write_contract(t_buf.value)
                        return False  # 停止枚舉
            except Exception:
                pass
            return True

        ctypes.windll.user32.EnumWindows(cb, 0)
        return found[0]

    # [金絲雀] cb 內呼叫 _sample_his_write_contract 只做「開機/找視窗時 DRIFT 一次性警告
    # log」,【不存任何全域】。安全關鍵路徑(寫入 gate、重新校正)與設定頁顯示都自足即時採樣
    # (用自己拿到的 hwnd 取 title 現算,見 _his_write_verdict_for),故無跨緒覆寫/清空競態。
    return call_with_timeout(_enum, WIN_ENUM_TIMEOUT_SEC, default=0,
                             name="find_hospital_main_window")


def _wait_for_code_input_focus(target_hwnd: int, *,
                               previous_focus: int = 0,
                               timeout: float = 0.6,
                               poll: float = 0.03) -> int:
    """等代碼輸入 menu 讓焦點移到可輸入控件，避免固定 sleep 抓到舊焦點。

    [M2 2026-07-09 + codex] previous_focus 讀不到(=0)時【不可】只憑「有 edit 就通過」——若選單命令
    沒生效(如 HIS 改版 menu id 漂移),焦點可能仍停在醫師的病歷 TMemo/TRichEdit,或病人其他一般
    TEdit 欄位 → 代碼(51019 等)會被打進錯的欄位。改嚴格:previous_focus 未知時必須【正面辨識】
    為格線內嵌代碼輸入器(class 含 inplace / grid),不接受一般 edit/memo/rich;寧可 return 0
    (caller 放棄自動化,交人工)也不把代碼 key 到不確定的欄位。有 previous_focus 時維持原本行為。"""
    end_t = time.time() + timeout
    # 代碼輸入欄是 Delphi 格線的內嵌編輯器(TInplaceEdit / TStringGrid…),用這個正面辨識。
    _GRID_CODE_EDITOR = ("inplace", "grid")
    while time.time() < end_t:
        focus = _get_thread_focus(target_hwnd)
        if focus and focus != target_hwnd:
            cls = _get_class_name_of(focus).lower()
            if previous_focus:
                # 有前焦點:input-like 且焦點確實已從舊焦點移開(維持原本行為)。
                # [2026-07-26 審查 ★病歷污染★] memo / rich 一律拒絕。
                # 本函式存在的理由就是「選單命令沒生效時,焦點可能仍停在醫師的病歷
                # TMemo/TRichEdit」;焦點從甲 memo 移到乙 memo 一樣通過
                # `focus != previous_focus` → 接著就是 WM_CHAR 打入 51019 等代碼 + Enter,
                # 直接寫進病歷內文。事後 log 只留證據,擋不住污染。
                # 這是【窄的否定規則】,不需要假設合法輸入器一定含 inplace/grid ——
                # 其餘 edit/grid 的相容行為完全不動,所以不會因為猜錯而誤擋 F1-F5;
                # 而嚴格分支(前焦點未知)本來就拒絕 memo/rich,兩邊假設終於一致。
                # ★不可用白名單擋★ "TRichEdit"/"TDBRichEdit" 的 class 名裡就含 "edit",
                # 只把 memo/rich 從白名單拿掉【擋不住】它們(測試抓到過)。必須明確排除。
                is_memo_like = any(s in cls for s in ("memo", "rich"))
                is_input_like = (not is_memo_like
                                 and any(s in cls for s in ("edit", "grid")))
                if is_memo_like and focus != previous_focus:
                    logging.warning(
                        "[代碼輸入] 焦點跑到 class=%r(病歷內文類控件)→ 不輸入代碼,"
                        "交人工。多半是代碼輸入選單命令沒生效(HIS 改版 menu id 漂移?)", cls)
                if is_input_like and focus != previous_focus:
                    if not any(s in cls for s in _GRID_CODE_EDITOR):
                        # 收下了,但不是正面辨識出的格線內嵌編輯器 → 留證據。
                        # 要把這分支也收成「正面辨識」需要實機日誌佐證合法 class 長怎樣,
                        # 沒有證據就收緊等於拿假設去擋 F1-F5,誤擋的代價是診間停擺。
                        logging.warning(
                            "[代碼輸入] 焦點控件 class=%r 不是格線內嵌代碼編輯器,"
                            "僅因「input-like 且焦點已移動」而接受。若代碼曾被打錯欄位,"
                            "請把這行提供給開發者(用於收緊此判斷)。", cls)
                    return focus
            else:
                # 前焦點未知:嚴格 —— 只收正面辨識為格線內嵌代碼輸入器者,其餘(一般 edit/memo/
                # rich/病人其他欄位)一律不收,回 0 交人工,避免把代碼 key 錯地方。
                if any(s in cls for s in _GRID_CODE_EDITOR):
                    return focus
        _sleep_interruptible(poll)
    return 0


def _wm_settext_timeout(hwnd: int, text: str, timeout_ms: int = 2500) -> int:
    """WM_SETTEXT，但走 SendMessageTimeout(SMTO_ABORTIFHUNG)。

    [stability] 原本裸 SendMessageW(WM_SETTEXT) 對跨行程視窗是同步阻塞：醫院
    Delphi app 的 GUI 緒卡住(server roundtrip freeze / modal)時會無限期卡住
    hotkey 工作緒 → run_subsystem 的 finally 跑不到 → _subsystem_running 永遠
    True → 之後所有熱鍵失效。改走帶逾時的版本，最多等 timeout_ms 就放棄。
    透過 _send_message_timeout 傳「字串緩衝位址」(OS 會跨行程 marshal WM_SETTEXT)。
    回傳 LRESULT（成功為非 0）。"""
    try:
        buf = ctypes.create_unicode_buffer(text or "")
        addr = ctypes.cast(buf, ctypes.c_void_p).value or 0
        return int(_send_message_timeout(hwnd, 0x000C, 0, addr,
                                         timeout_ms=timeout_ms))  # WM_SETTEXT
    except Exception:
        logging.debug("_wm_settext_timeout 失敗 hwnd=%s", hwnd, exc_info=True)
        return 0


def _wm_gettext_timeout_ex(hwnd: int, timeout_ms: int = 2500):
    """同 _wm_gettext_timeout,但額外回傳「這次讀取有沒有成功」。回 (text, ok)。

    [2026-07-26 審查] 舊介面對【逾時/視窗凍住】與【欄位真的是空的】都回 ""——
    呼叫端無法區分,於是「讀不到」被當成「欄位是空的」而放行寫入(見 _set_療程_only
    的原值合理性檢查)。ok=False 代表「不知道欄位裡是什麼」,呼叫端該保守中止。
    """
    try:
        ok, n = _send_message_timeout_ex(hwnd, 0x000E, 0, 0,
                                         timeout_ms=timeout_ms)  # WM_GETTEXTLENGTH
        if not ok:
            return "", False
        try:
            n = int(n)
        except (TypeError, ValueError):
            n = 0
        if n <= 0:
            return "", True          # 真的是空欄位(訊息有回應)
        buf = ctypes.create_unicode_buffer(n + 1)
        addr = ctypes.cast(buf, ctypes.c_void_p).value or 0
        ok2, _ = _send_message_timeout_ex(hwnd, 0x000D, n + 1, addr,
                                          timeout_ms=timeout_ms)  # WM_GETTEXT
        if not ok2:
            return "", False
        return (buf.value or ""), True
    except Exception:
        logging.debug("_wm_gettext_timeout 失敗 hwnd=%s", hwnd, exc_info=True)
        return "", False


def _wm_gettext_timeout(hwnd: int, timeout_ms: int = 2500) -> str:
    """WM_GETTEXTLENGTH + WM_GETTEXT，走 SendMessageTimeout(SMTO_ABORTIFHUNG)。
    理由同 _wm_settext_timeout（避免讀文字時被凍住的醫院 app 永久阻塞）。
    無法區分「讀取失敗」與「空欄位」;需要區分請用 _wm_gettext_timeout_ex。"""
    return _wm_gettext_timeout_ex(hwnd, timeout_ms)[0]


def _script_code_input_adaptive(code: str, label: str = "",
                                  set_療程=None,
                                  warn_on_silent_failure: bool = True) -> bool:
    """共通流程：找視窗 → SendMessage 觸發代碼輸入 → 等焦點 → 打代碼 → Enter。
    可選 set_療程：完成代碼輸入後動態找頂部「療程」欄並改成該值。

    code="" 時跳過 typewrite + Enter（只開啟代碼輸入 dialog，由使用者手動
    輸入代碼+Enter）。用於 F5 KOH 場景。

    warn_on_silent_failure：「什麼都沒發生」時要不要在這裡跳警告視窗。
    [2026-07-26 外審] F1/F2/F3 的呼叫端已有 `_show_light_code_incomplete_warning`,
    那則訊息更重要(會說明 UVB 劑量已經被改、處於半套狀態、該怎麼收拾)。這裡再跳一個
    通用視窗只會擋在前面、延後真正該看的訊息,程式若在第一個視窗開著時結束更會讓它
    完全不出現。故 F1-F3 傳 False;F4/F5(呼叫端沒有自己的警告)維持 True。

    set_療程=None 表示不改 療程（F4 冷凍 / F5 KOH 用）。
    set_療程=1/2/3 用於 F1/F2/F3 照光不同療程次數。

    回傳 True 表示代碼輸入與可選療程修改皆確認完成；False 表示任一步驟失敗。"""
    hwnd = _find_hospital_main_window()
    if not hwnd:
        logging.warning("[%s adaptive] 找不到主程式視窗 (class=%s, title 含 %s)",
                        label or "code-input", _HOSPITAL_WIN_CLASS,
                        _HOSPITAL_WIN_TITLE_KW)
        return False
    workflow_ok = True
    _ensure_hospital_foreground(hwnd)
    time.sleep(0.03)
    # 雖然我們用 WM_CHAR 不經 IME，但 _force_ime_english 留著保險（萬一某
    # 控制項對 IME 狀態敏感）
    _force_ime_english(hwnd)
    previous_focus = _get_thread_focus(hwnd)
    menu_id = _his_menu_id("MENU_ID_代碼輸入", hwnd)
    if not menu_id or not _send_yiling_menu_command(hwnd, menu_id):    # 0 = 版本讀不到、不敢送
        logging.warning("[%s] 代碼輸入 menu command 送出失敗", label)
        # [2026-07-26 審查] 同上:連選單命令都送不出去時,醫師更需要知道「什麼都沒發生」。
        if warn_on_silent_failure:
            _show_uvb_warning(
                hwnd, f"{label or '代碼輸入'} 未送出",
                f"無法開啟「醫令→代碼輸入」(選單命令送出失敗)。\n"
                f"請醫師手動操作{('並輸入 ' + str(code)) if code else ''}。")
        _mark_hotkey_action_time()
        return False
    # 等焦點移到醫令代碼欄；快時立即通過，慢時最多等 0.6 秒。
    focused = _wait_for_code_input_focus(hwnd, previous_focus=previous_focus)
    _force_ime_english(hwnd)
    check_stop()
    # code 非空才打字 + Enter
    if code:
        # 代碼輸入觸發後，焦點應在 grid 內的 inplace edit。
        if focused:
            logging.info("[%s] 焦點 hwnd=%s (cls=%s)，用 WM_CHAR 送 %r",
                          label, focused, _get_class_name_of(focused), code)
            chars_ok = _send_chars_to_window(focused, code)
            time.sleep(0.05)
            check_stop()
            # [codex P1] 字元沒送完整就【絕不可按 Enter】—— Enter 會把欄位裡的半截代碼
            # (如 51019 只送到 510)真的提交進 HIS。字元不完整 → 跳過 Enter,交醫師手動
            # 清掉殘碼(下方警告路徑);這比「送出錯的醫令」安全得多。
            enter_ok = _send_enter_to_window(focused) if chars_ok else False
            if not (chars_ok and enter_ok):
                logging.warning("[%s] 代碼輸入訊息送出不完整 chars=%s enter=%s%s",
                                label, chars_ok, enter_ok,
                                "(字元不完整,已跳過 Enter 避免送出半截醫令,"
                                "請手動清掉輸入欄殘碼)" if not chars_ok else "")
                workflow_ok = False
            # [稽核 2026-07-17] 醫令代碼是後果最高的寫入,且【無回讀】(只確認訊息送出,
            # 不確認代碼真的落進欄位)。改版不擋之後,至少要留下「幾點、哪支熱鍵、送了什麼
            # 代碼、當時 HIS 版本/金絲雀裁決」的紀錄,事後查得出寫錯了什麼。
            # [GPT-5.6 第三輪] 無回讀 → 最多只能記 submitted_unverified,不可記 ok:
            # 「PostMessage 被 Windows 接受」≠「HIS 真的處理了醫令」,記 ok 會讓帳本
            # 產生錯誤安全感。
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label or '代碼輸入'} 醫令代碼", main_hwnd=hwnd,
                target=f"menu:{menu_id}", value=_EvCode("醫令代碼", code),
                outcome=_LEDGER_SUBMITTED if (chars_ok and enter_ok)
                        else _LEDGER_FAILED,
                detail=_EvReason("no_readback") if (chars_ok and enter_ok)
                       else _EvReason("send_failed", chars_ok=bool(chars_ok),
                                      enter_ok=bool(enter_ok)))
        else:
            logging.warning("[%s] 等不到可信的代碼輸入焦點，停止送出 %r",
                            label, code)
            workflow_ok = False
            # 焦點沒落在代碼輸入欄 → 沒有真的送出(選單 id 位移時就是走這條)
            # [外審] 稽核【必須排在阻塞對話框之前】:_show_uvb_warning 是同步 MessageBoxW,
            # 排在它後面會讓紀錄時間變成「醫師關掉視窗的時間」;而且對話框開著時若程式被
            # 關閉/強制重啟,這筆紀錄根本不會產生 —— 帳本契約是「動作發生的當下」。
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label or '代碼輸入'} 醫令代碼", main_hwnd=hwnd,
                target=f"menu:{menu_id}", value=_EvCode("醫令代碼", code),
                outcome=_LEDGER_SKIPPED, detail=_EvReason("no_focus"))
            # [2026-07-26 審查] 醫師按了 F1-F5 卻【完全沒有東西發生】——舊版只寫 log,
            # 醫師會以為醫令已下(這條路徑正是 HIS 改版把選單 id 位移時會走到的)。
            # 熱鍵的價值就在「按了就會下」,靜默失敗比跳一個窗糟糕得多。
            if warn_on_silent_failure:
                _show_uvb_warning(
                    hwnd, f"{label or '代碼輸入'} 未送出",
                    f"代碼 {code} 沒有送出 —— 等不到代碼輸入欄位取得焦點。\n"
                    f"常見原因是醫院系統改版讓「醫令→代碼輸入」選單位置改變。\n\n"
                    f"請醫師手動輸入 {code},並把這個訊息告知開發者。")
    if code and not workflow_ok:
        logging.warning("[%s] 代碼輸入未完成，跳過療程欄位修改", label)
        _mark_hotkey_action_time()
        return False
    # 可選：改 療程 欄位 — 用 WM_SETTEXT 直接設值（繞 IME、不動滑鼠）
    if set_療程 is not None:
        time.sleep(0.08)  # 從 0.15s 降到 0.08s
        check_stop()
        if not _set_療程_only(hwnd, set_療程, label=label):
            workflow_ok = False
    _mark_hotkey_action_time()
    return workflow_ok


def _set_療程_only(main_hwnd: int, value, label: str = "") -> bool:
    """只設頂部「療程」欄=value(WM_SETTEXT→失敗 fallback click→寫回後 read-verify),
    不經代碼輸入。供 F1/F2/F3 的 set_療程,以及 F1 純 Excimer(填療程但不 key 51019)
    共用 —— 單一實作避免分歧。任一步失敗或驗證不符回 False。"""
    liaocheng_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not liaocheng_hwnd:
        logging.warning("[%s] 找不到 療程 欄位（請手動填）", label)
        return False
    # [UD-05 audit 2026-07-12] 寫入前正向把關(比照 _set_身份_自費):療程欄合法原值=空白或個位
    # 數字(1/2/3)。定位到的欄原值若「非空且非個位數」→ 疑似版面漂移抓錯窄欄 → 不寫,交醫師手動,
    # 避免把 1/2/3 寫進別欄(且身份欄以療程為錨、連帶錯)。
    # [2026-07-26 審查] 舊版把「讀不到」與「欄位是空的」都當成空字串放行 —— 但
    # _wm_gettext_timeout 對【逾時/視窗凍住】也回 ""。HIS 卡住時等於整個原值把關被繞過:
    # 抓錯欄位也照寫。改用帶狀態的讀取,讀取本身失敗就不寫(這道把關存在的理由就是
    # 「不確定就不要寫」,而讀不到正是最不確定的情況)。
    try:
        _療程_raw, _read_ok = _wm_gettext_timeout_ex(liaocheng_hwnd)
        _療程_before = (_療程_raw or "").strip()
    except Exception:
        _療程_before, _read_ok = "", False
    if not _read_ok:
        logging.warning("[%s] 療程欄原值讀取失敗(逾時/視窗無回應)→ 不寫,交醫師手動", label)
        _show_uvb_warning(main_hwnd, "療程未自動設定",
                          f"讀不到療程欄目前的內容(醫院程式無回應),\n"
                          f"為避免寫錯欄位,療程沒有自動設定。\n"
                          f"請醫師手動把療程改成 {value}。")
        return False
    if _療程_before and not re.fullmatch(r"\d", _療程_before):
        # 抓錯欄位時原值可能是姓名/病歷號 → log 只記長度
        logging.warning("[%s] 療程欄原值長度=%d 不像療程(非空且非個位數)→ 疑似定位錯欄,不寫",
                        label, len(_療程_before))
        _show_uvb_warning(main_hwnd, "療程未自動設定",
                          f"自動定位到的療程欄內容看起來不對(原值:{_療程_before!r})。\n"
                          f"請醫師手動把療程改成 {value}。")
        # [codex P1] 【不可】把 _療程_before 原文寫進帳本:這條分支正是「疑似抓錯欄位」時
        # 觸發的,那個欄位的內容可能是姓名/病歷號/卡號等識別資料。只記固定原因 + 長度。
        _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 療程", main_hwnd=main_hwnd,
                           target="field:療程", value=_EvCode("療程", value),
                           outcome=_LEDGER_SKIPPED,
                           detail=_EvReason("field_value_unexpected",
                                            before_len=len(_療程_before)))
        return False
    ok = True
    try:
        ret = _wm_settext_timeout(liaocheng_hwnd, str(value))
        logging.info("[%s] 療程欄位 (hwnd=%s) WM_SETTEXT='%s'",
                     label, liaocheng_hwnd, value)
        if not ret:
            logging.warning("[%s] WM_SETTEXT 療程 回傳失敗，fallback click", label)
            if not _replace_edit_text(liaocheng_hwnd, str(value), main_hwnd=main_hwnd):
                ok = False
    except SubsystemInterrupted:
        # [外審 2026-12-04 第 2 輪] F12 中斷不是「WM_SETTEXT 失敗」:不可再補點一次欄位。
        raise
    except Exception:
        logging.warning("[%s] WM_SETTEXT 療程 失敗，fallback click", label,
                        exc_info=True)
        if not _replace_edit_text(liaocheng_hwnd, str(value), main_hwnd=main_hwnd):
            ok = False
    actual_療程 = None
    try:
        actual_療程 = _read_tmemo_text(liaocheng_hwnd).strip()
        if actual_療程 != str(value):
            logging.warning("[%s] 療程欄位驗證失敗，預期=%s 實際長度=%d",
                            label, value, len(actual_療程))
            ok = False
    except Exception:
        logging.debug("[%s] 療程欄位驗證例外", label, exc_info=True)
    # [稽核 2026-07-17] 記錄「寫了什麼 + 回讀對不對」。回讀不符(mismatch)正是改版寫錯欄
    # 位時最關鍵的事後線索。
    # [codex P1] 回讀原文同樣可能是誤抓到的識別資料 → 只記長度,不記內容。
    _record_his_action(
        _LEDGER_HIS_FIELD, f"{label or 'F'} 療程", main_hwnd=main_hwnd,
        target="field:療程", value=_EvCode("療程", value),
        outcome=_LEDGER_OK if ok else _LEDGER_MISMATCH,
        detail="" if ok else
               _EvReason("readback_mismatch",
                         readback_len=len(actual_療程 or "")))
    return ok


def _read_tmemo_text(hwnd: int) -> str:
    """讀 TMemo 全文。[stability] 走帶逾時的 WM_GETTEXT(SMTO_ABORTIFHUNG)，避免
    被凍住的醫院 app 同步阻塞 hotkey 工作緒（原裸 SendMessageW 會無限期卡住）。"""
    return _wm_gettext_timeout(hwnd)


def _find_disposition_memo(main_hwnd: int, keywords: tuple = ("UVB",)) -> int:
    """[v20.1 2026-05-26] 找處置 TMemo — 寬鬆 class 比對 + 內容過濾。

    原本只試 class="TMemo"，但醫院程式的處置欄可能是 TMemoExt / TDBMemo /
    TRichEdit / TRichEdit95 等 Delphi 變體。改成：
      1. 列舉所有 descendant
      2. class 名稱含 "Memo" 或 "Edit" 或 "Rich" (case-insensitive)
      3. text 含 keywords 任一 (UVB / Phototherapy / 光療…)
      4. 回第一個 match

    [2026-06-01] keyword 改 keywords(tuple)：處置行可能寫 "phototherapy"/"光療"
    而非 "UVB"(曾大鈞實機 case)，需多關鍵字才找得到。

    同時 log 出所有候選 (class + hwnd + text 前 80 字) 給 debug 用。
    """
    found = [0]
    candidates: list[tuple[int, str, str]] = []  # (hwnd, class, text_preview)
    keywords_lower = tuple(str(k).lower() for k in keywords)

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            cls = cls_buf.value
            cls_lower = cls.lower()
            # 寬鬆比對：class 含 memo / edit / rich
            if not any(s in cls_lower for s in ("memo", "edit", "rich")):
                return True
            text = _read_tmemo_text(child)
            if not text:
                return True
            preview = text[:80].replace("\n", " ").replace("\r", "")
            candidates.append((child, cls, preview))
            text_lower = text.lower()
            if any(k in text_lower for k in keywords_lower):
                found[0] = child
                return False  # stop enumeration
        except Exception:
            pass
        return True

    try:
        ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    except Exception:
        logging.debug("EnumChildWindows 例外", exc_info=True)

    if found[0]:
        # 找到了：log 命中的那個
        for h, c, p in candidates:
            if h == found[0]:
                logging.info("[UVB][find] 命中處置 hwnd=%s class='%s' "
                              "text='%s...'", h, c, p)
                break
    else:
        # 沒找到：log 所有候選給 user debug
        if candidates:
            logging.warning(
                "[UVB][find] 找不到含 '%s' 的 Memo/Edit 控件。所有候選 "
                "(%d 個):", "/".join(keywords_lower), len(candidates))
            for h, c, p in candidates[:10]:  # 最多印 10 個避免洗 log
                logging.warning("[UVB][find]   hwnd=%s class='%s' "
                                "text='%s...'", h, c, p)
        else:
            logging.warning(
                "[UVB][find] 主視窗下完全沒抓到任何 Memo/Edit 控件 — "
                "可能 class 命名跟想的不同，請拍 snapshot")
    return found[0]


def _write_tmemo_text(hwnd: int, new_text: str) -> bool:
    """寫 TMemo 全文。[stability] 走帶逾時的 WM_SETTEXT(SMTO_ABORTIFHUNG)，避免
    被凍住的醫院 app 同步阻塞 hotkey 工作緒。"""
    return bool(_wm_settext_timeout(hwnd, new_text))


def _show_uvb_warning(main_hwnd: int, title: str, msg: str) -> None:
    """[v20.5 2026-05-26] 統一的 UVB 警告 MessageBox — 三管齊下強制曝光:
      1. owner = 醫院程式 main_hwnd → modal 到醫院程式之上
      2. flags: MB_ICONWARNING + MB_TOPMOST + MB_SETFOREGROUND
      3. winsound beep + FlashWindowEx 醫院視窗 5 次
    """
    try:
        import winsound
        winsound.MessageBeep(0x30)  # MB_ICONWARNING beep
    except Exception:
        pass
    if main_hwnd:
        try:
            class FLASHWINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", ctypes.c_uint),
                    ("hwnd", wintypes.HWND),
                    ("dwFlags", ctypes.c_uint),
                    ("uCount", ctypes.c_uint),
                    ("dwTimeout", ctypes.c_uint),
                ]
            fi = FLASHWINFO(
                cbSize=ctypes.sizeof(FLASHWINFO),
                hwnd=main_hwnd,
                dwFlags=0x03,  # FLASHW_ALL (caption + taskbar)
                uCount=5,
                dwTimeout=0,
            )
            ctypes.windll.user32.FlashWindowEx(ctypes.byref(fi))
        except Exception:
            logging.debug("FlashWindowEx 例外", exc_info=True)
    try:
        # MB_ICONWARNING(0x30) | MB_TOPMOST(0x40000) | MB_SETFOREGROUND(0x10000)
        flags = 0x30 | 0x40000 | 0x10000
        # HIS may have closed between the failed write/read and this warning.
        # An invalid owner makes MessageBoxW fail without displaying the alert.
        owner = (main_hwnd if main_hwnd and ctypes.windll.user32.IsWindow(main_hwnd)
                 else 0)
        # [UD-13 2026-07-12] 阻塞對話框期間標記「等待使用者」,watchdog 不誤報 keep_stuck
        # (比照 _photo_confirm_yesno)。
        with _hotkey_awaiting_user_scope():
            shown = ctypes.windll.user32.MessageBoxW(owner, msg, title, flags)
            if not shown and owner:
                shown = ctypes.windll.user32.MessageBoxW(0, msg, title, flags)
            if not shown:
                logging.warning("UVB warning dialog could not be shown: %s", title)
    except Exception:
        logging.debug("MessageBox 例外", exc_info=True)


def _warn_excimer_segment_skipped(main_hwnd: int, label: str,
                                  note: Optional[str]) -> None:
    """[2026-07-25 外審 F3 ★病人安全★] 有 excimer 段因為「不是加量醫囑」(遞減/方向不明)
    刻意沒更新 → 醫師會以為整條處置都自動處理好了,必須明講是哪一段沒動。

    抽成函式是因為純 excimer 有【兩條】寫回路徑(直接更新、stale 確認後重算),
    外審 R5 指出第二條漏接 —— 重複的處理碼就是會漏,統一走這裡。"""
    if not note:
        return
    logging.warning("[%s][Excimer] 有段落未自動更新(非加量醫囑):%s", label, note)
    _show_uvb_warning(
        main_hwnd, "Excimer 有段落未自動更新",
        f"處置中的「{note}」未被判定為加量醫囑,\n"
        f"該段劑量【沒有】自動更新(其他段已更新)。\n\n"
        f"請醫師確認該段後手動調整。")


def _excimer_identity_note(label: str) -> str:
    if label == "F1":
        return "F1 不自動設定身份 01；若已輸入醫令或療程，請醫師一併核對。"
    return ("確認仍為原 HIS 主視窗與原處置欄後，才會嘗試設定自費身份 01；"
            "若無法確認，請醫師人工核對，勿直接重按熱鍵。")


def _warn_excimer_not_updated(main_hwnd: int, label: str, result) -> None:
    """[外審 F3/R5] 純 excimer 的「沒有更新任何一段」收尾:SANITY_FAIL 代表程式解析出的值
    不可信(或整段不是加量醫囑)→ 必須讓醫師看到並手動處理,不可只寫 log 就去設身份 01。

    同 HIS 主視窗與處置目標可確認時仍嘗試身份 01；無法確認時交醫師核對。"""
    from cmuh_common.uvb_dose import UvbAction
    if result.action == UvbAction.SANITY_FAIL:
        logging.warning("[%s][Excimer] sanity check 失敗: %s → 劑量未更新",
                        label, result.sanity_reason)
        _show_uvb_warning(
            main_hwnd, "Excimer 劑量未自動更新",
            f"{result.sanity_reason}\n\n"
            f"劑量【沒有】自動更新；{_excimer_identity_note(label)}\n"
            "請醫師確認處置後手動調整。")
        return
    logging.warning("[%s][Excimer] 劑量未自動更新(action=%s)", label, result.action)
    _show_uvb_warning(
        main_hwnd, "Excimer 劑量未自動更新",
        "未取得可安全更新的 Excimer 劑量與次數，處置【沒有】自動更新。\n\n"
        + _excimer_identity_note(label) + "\n請醫師確認處置後手動調整。")


def _photo_confirm_yesno(main_hwnd: int, title: str, intro: str, reason: str,
                         *, tag: str = "UVB", label: str = "F2") -> bool:
    """[2026-06-29] F2/F3 醫囑流程統一的 Yes/No 確認元件(stale 舊紀錄 / 劑量超限共用)。

    原本 excimer 與 UVB 兩條路徑各有一份幾乎相同的確認對話(beep + MessageBoxW),收斂成此單一元件 ——
    日後要改確認文案 / 旗標 / 行為只需動一處。Windows MessageBoxW:
      MB_ICONQUESTION|YESNO|TOPMOST|SETFOREGROUND|DEFBUTTON2(預設『否』,避免隨手 Enter 通過異常劑量)。
    訊息固定 "{intro}\\n\\n{reason}\\n\\n要繼續執行變更嗎?"。
    回 True=按『是』;按『否』/取消/MessageBoxW 失敗一律回 False(保守:不自動更新),失敗會記 traceback。"""
    try:
        import winsound
        winsound.MessageBeep(0x30)
    except Exception:
        pass
    # MB_ICONQUESTION(0x20)|MB_YESNO(0x4)|MB_TOPMOST(0x40000)|MB_SETFOREGROUND(0x10000)
    # |MB_DEFBUTTON2(0x100,預設『否』)
    flags = 0x20 | 0x4 | 0x40000 | 0x10000 | 0x100
    try:
        with _hotkey_awaiting_user_scope():
            ans = ctypes.windll.user32.MessageBoxW(
                main_hwnd, f"{intro}\n\n{reason}\n\n要繼續執行變更嗎?", title, flags)
    except Exception:
        logging.exception("[%s][%s] CONFIRM_NEEDED MessageBoxW 失敗", label, tag)
        return False   # 失敗保守視為『否』:不自動更新劑量
    return ans == 6   # IDYES


# [W7 2026-07-03] 半套帳務精準對帳:記錄本次 F2/F3 實際寫回的 UVB「原值→新值」,供
# 「UVB 已寫、但 51019/療程失敗」時的警告精準列出,醫師可據以【手動補 51019+療程】或
# 【手動把 UVB 改回原值】——保守路線,不自動 rollback(再寫一次也可能失敗、更難收拾)。
# 每次 _update_uvb_dose_core 開頭清空,只在確實寫回+verify 通過後填;只反映本次流程
# (熱鍵序列化執行,無並發)。None = 本次沒有實際改動 UVB。
_last_uvb_write = None


def _record_uvb_write(label, old_dose, old_count, new_dose, new_count,
                      extra_lines: int = 0) -> None:
    # [UD-11 2026-07-12] extra_lines=同批一併更新的其他行/續行/uncertain 行數 —— W7
    # 半套警告的「(B) 改回原值」若只提主行,醫師會漏還原這些行,一併記錄供文案提醒。
    global _last_uvb_write
    _last_uvb_write = {
        "label": label, "old_dose": old_dose, "old_count": old_count,
        "new_dose": new_dose, "new_count": new_count,
        "extra_lines": extra_lines,
    }


def _show_light_code_incomplete_warning(label: str, set_療程: int,
                                        *, uvb_already_updated: bool) -> None:
    """照光代碼/療程未確認完成時，用前景警告避免半套狀態被忽略。
    [W7] 若本次確實改過 UVB(_last_uvb_write 有值)→ 精準列出原值→新值 + 兩個手動選項。"""
    main_hwnd = _find_hospital_main_window()
    rec = _last_uvb_write
    if uvb_already_updated and isinstance(rec, dict) and rec.get("label") == label:
        old = _fmt_uvb_dc(rec.get("old_dose"), rec.get("old_count"))
        new = _fmt_uvb_dc(rec.get("new_dose"), rec.get("new_count"))
        # [UD-11] 同批還更新了其他行/續行/uncertain 行 → (B) 只改回主行不完整,追加提醒
        _extra = rec.get("extra_lines") or 0
        extra_note = (
            f"\n    (注意:另有 {_extra} 處其他光療行/同行續行的次數/日期"
            f"也已一併更新,選 (B) 時請一併改回。)"
        ) if _extra else ""
        msg = (
            f"⚠ {label} 半套狀態需要你手動處理:\n\n"
            f"● UVB 處置【已寫回】:\n    原 {old}\n    → 已改為 {new}\n"
            f"● 但 51019 醫令 或 療程 {set_療程} 【沒有】確認完成。\n\n"
            f"請二選一手動處理:\n"
            f"(A) 補齊:手動下 51019 醫令、並把療程欄設為 {set_療程}(維持這次的新劑量);或\n"
            f"(B) 取消:把 UVB 劑量/次數手動改回原值({old})。{extra_note}\n\n"
            f"務必擇一完成再送出,以免病歷只改了劑量卻沒有對應醫令。"
        )
    elif uvb_already_updated:
        # 走到 UVB 步驟成功但本次沒有實際改動 UVB(例如無 UVB 行可改)→ 不誤稱「已更新」
        msg = (
            f"{label} 的 51019 或療程 {set_療程} 沒有確認完成。\n\n"
            f"請檢查醫令是否已有 51019、療程欄位是否為 {set_療程},並手動補齊。"
        )
    else:
        msg = (
            f"{label} 的 51019 或療程 {set_療程} 沒有確認完成。\n\n"
            f"UVB 尚未更新；請檢查醫令與療程欄位後手動處理。"
        )
    _show_uvb_warning(main_hwnd, "照光代碼輸入未完成", msg)


# [stability r4] F2/F3 UVB 會用阻塞式 MessageBoxW 同步等醫師按 Yes/No(劑量異常確認、
# uncertain 行確認)。期間熱鍵工作緒「阻塞但不是卡死」，若醫師離開讓對話框開著超過
# HOTKEY_HARD_TIMEOUT_SEC(180s)，run_subsystem_in_thread 的硬上限看門狗會把它誤判成卡死
# 強制解除 _subsystem_running → 醫師回應前第二支熱鍵(F9/F10/F11 lenient)可重入、與仍卡在
# 對話框的第一流程並行操作同一 HIS 視窗 → 醫令重複 / 療程欄被覆寫。下面的 module 級旗標讓
# 看門狗辨識「正在等使用者」狀態而不強制解鎖(同一時間只有一個熱鍵流程在跑，旗標無並發歧義)。
# 讀寫單一 bool 在 CPython GIL 下為原子，看門狗只讀、context manager 以 try/finally 保證還原。
_hotkey_awaiting_user = False
_hotkey_cancelled_threads = set()
_hotkey_cancelled_threads_lock = threading.Lock()


def _hotkey_watchdog_action(still_ours: bool, alive: bool, awaiting: bool) -> str:
    """[W1 2026-07-03] 硬逾時看門狗的純決策(可測試):
      'gone'         → 流程已正常結束/被後續熱鍵取代,看門狗可退出。
      'clear_dead'   → 旗標殘留但 worker thread 已死(finally 沒清到)→ 清旗標(安全)。
      'keep_awaiting'→ 正卡在「等醫師回應對話框」→ 維持鎖定、再等一個週期。
      'keep_stuck'   → 卡住且 thread 仍活著 → 【維持鎖定】+警告,絕不解鎖。

    關鍵安全變更:舊版在 'keep_stuck' 情況會強制清 _subsystem_running(解鎖),但卡住的
    worker 仍活著、可能正卡在 HIS 半寫入狀態 → 放第二支熱鍵進來並行寫同一病歷/醫令
    會造成 billing 錯亂。改為『thread 還活著就絕不解鎖』;真的卡死請 F12/重啟(卡住的
    worker 一旦結束或 HIS 恢復,其 finally 會自行清旗標、熱鍵自動恢復)。"""
    if not still_ours:
        return "gone"
    if not alive:
        return "clear_dead"
    if awaiting:
        return "keep_awaiting"
    return "keep_stuck"


@contextlib.contextmanager
def _hotkey_awaiting_user_scope():
    """標記目前熱鍵流程正阻塞等待使用者回應(MessageBoxW)。離開時還原為先前狀態
    (支援巢狀)，即使對話框呼叫拋例外也保證清除，不會讓旗標永久卡 True。"""
    global _hotkey_awaiting_user
    prev = _hotkey_awaiting_user
    _hotkey_awaiting_user = True
    try:
        yield
    finally:
        _hotkey_awaiting_user = prev


def _collect_phototherapy_memos(main_hwnd: int) -> tuple[list, bool]:
    """列舉 memo/edit/rich 控件，回傳 (照光候選, 所有讀取已確認)。

    任何候選控件讀取逾時時，不能把空候選誤認成確定沒有 UVB。
    這裡的 'uv' 等寬鬆字串只是【粗篩】,真正分類交給 detect_phototherapy_kind(用
    \\bUV\\b 等精準規則),所以粗篩多收到的無關欄位會被歸成 none、不影響結果。"""
    items: list = []
    read_uncertain = [False]
    keywords = ("uvb", "紫外線", "phototherapy", "photo therapy", "光療",
                "excimer", "excime", "準分子", "uv")
    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            if not ctypes.windll.user32.GetClassNameW(child, cls_buf, 64):
                read_uncertain[0] = True
                return True
            cls_lower = (cls_buf.value or "").lower()
            if not cls_lower:
                read_uncertain[0] = True
                return True
            if not any(s in cls_lower for s in ("memo", "edit", "rich")):
                return True
            text, ok = _wm_gettext_timeout_ex(child)
            if not ok:
                read_uncertain[0] = True
                return True
            if not text:
                return True
            tl = text.lower()
            if any(k in tl for k in keywords):
                items.append((child, text))
        except Exception:
            read_uncertain[0] = True
        return True

    try:
        if not ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0):
            read_uncertain[0] = True
    except Exception:
        logging.debug("[Excimer] 列舉照光 memo 例外", exc_info=True)
        read_uncertain[0] = True
    return items, not read_uncertain[0]


# [2026-10-29 使用者定案] UVB 與 Excimer 並存(同一欄、或分屬不同欄位)時不再一律中止,
# 改跳視窗讓醫師選本次做哪一個。選擇只在【這一次熱鍵】有效:F1/F2/F3 開頭清掉,
# 之後同一流程裡的重新分流(寫前快照、身份目標核對)都照醫師的選擇,不會再問、也不會變卦。
_photo_route_choice: dict | None = None     # {"main", "uvb", "exc", "choice": "excimer"|"uvb"}
_last_photo_ambiguity: dict | None = None   # 最近一次判 ambiguous 的位置(給詢問視窗用)
# 最近一次分流判 none 時,因日期太舊(超過 2 個月)被忽略的照光日期(只給警告文字用)
_last_stale_photo_date: date | None = None


def _reset_photo_route_choice() -> None:
    global _photo_route_choice, _last_photo_ambiguity
    _photo_route_choice = None
    _last_photo_ambiguity = None


def _ask_photo_route(label: str) -> str | None:
    """問醫師本次是 Excimer 還是 UVB → "excimer" / "uvb" / None(取消、視窗失敗、沒有歧義資訊)。

    MessageBoxW 只有是/否/取消三顆鈕,所以文案把每顆鈕的意思寫清楚;預設鈕是【取消】,
    隨手 Enter 不會選到任何一種計費路線。"""
    global _photo_route_choice
    amb = _last_photo_ambiguity
    if not amb:
        return None
    where = "同一欄" if amb.get("same_field") else "不同欄位"
    excimer_effect = ("key 1850159＋療程 1，身份不動" if label == "F1"
                      else "身份設 01，不 key 51019")
    text = (f"這位病人的處置{where}同時有 UVB 與 Excimer 醫令，\n"
            f"程式無法判斷本次要做哪一個。\n\n"
            f"按「是」＝自費 Excimer（更新 Excimer 劑量；{excimer_effect}）\n"
            f"按「否」＝健保 UVB（更新 UVB 劑量；key 51019＋療程）\n"
            f"按「取消」＝停止，由醫師手動處理")
    try:
        import winsound
        winsound.MessageBeep(0x30)
    except Exception:
        pass
    # MB_ICONQUESTION(0x20)|MB_YESNOCANCEL(0x3)|MB_TOPMOST|MB_SETFOREGROUND|MB_DEFBUTTON3(0x200,預設取消)
    flags = 0x20 | 0x3 | 0x40000 | 0x10000 | 0x200
    try:
        with _hotkey_awaiting_user_scope():
            ans = ctypes.windll.user32.MessageBoxW(
                amb.get("main") or 0, text, f"UVB 與 Excimer 同時存在 - {label}", flags)
    except Exception:
        logging.exception("[%s][phototherapy] 分流詢問視窗失敗", label)
        return None
    # [外審 PR #14 第 1 輪] F12 會在視窗還開著時就放掉熱鍵鎖、讓新的熱鍵開始;這個被取消的
    # 流程之後才按下的答案【不可】寫進全域選擇(會蓋掉新流程的選擇)→ 先確認沒被取消再記。
    check_stop()
    choice = {6: "excimer", 7: "uvb"}.get(ans)   # IDYES=6 / IDNO=7 / 其餘(取消/失敗)=None
    logging.info("[%s][phototherapy] UVB/Excimer 並存(%s)→ 醫師選擇:%s",
                 label, where, choice or "取消")
    if choice is not None:
        _photo_route_choice = {"main": amb.get("main"), "uvb": amb.get("uvb"),
                               "exc": amb.get("exc"), "choice": choice}
    return choice


def _resolve_phototherapy_disposition(main_hwnd: int):
    """回 (memo_hwnd, kind),kind ∈ "uvb" / "pure_excimer" / "ambiguous" / "none"。

    對【每一個】含照光關鍵字的 memo 各自用 detect_phototherapy_kind 分類(UVB-specific→uvb;
    有 excimer 無 UVB-specific→pure_excimer;只有泛稱光療→uvb_generic),再跨控件彙整:
      - 同時出現【UVB-specific 的 uvb】memo 與 pure_excimer memo(不同控件)→ "ambiguous"
        (真的無法判斷哪個是本次處置 → 交醫師手動)。
      - 泛稱光療(uvb_generic)+ excimer → excimer 涵蓋 → "pure_excimer"(不歧義):
        避免病史/轉介單的「refer for phototherapy」與處置的 excimer 互打而卡住 F2。
      - 只有 uvb/uvb_generic → "uvb";只有 pure_excimer → "pure_excimer";都沒有 → "none"。

    逐 memo 用 detect 分類(而非用關鍵字猜 UVB 側):即使現行 UVB 處置寫成 UVB-specific
    字眼,也會被正確歸成 uvb 而參與歧義判斷,不會被別控件的舊 excimer 靜默搶走
    (Codex 審查連續抓到的誤分流類別)。"""
    from cmuh_common.uvb_dose import (
        combine_phototherapy_kinds, detect_phototherapy_kind, latest_stale_photo_date,
        mentions_treatment, needs_route_choice)
    global _last_photo_ambiguity, _last_stale_photo_date
    _last_stale_photo_date = None
    # [2026-06-23 user] 傳今天進去 → 日期早於 2 個月前的照光段落(極可能已暫停)分流時忽略,
    # 避免「本月 UVB + 一年多前舊 excimer」被誤判成 ambiguous 而卡住 F2(實機:圖二)。
    today = date.today()
    uvb_hwnd = exc_hwnd = 0
    same_field = False
    kinds = []
    candidates, all_read = _collect_phototherapy_memos(main_hwnd)
    if not all_read:
        logging.warning("[phototherapy] 處置候選讀取失敗，無法確定照光分流")
        return 0, "unknown"
    for hwnd, text in candidates:
        k = detect_phototherapy_kind(text, today)
        kinds.append(k)
        if k == "uvb" and needs_route_choice(text, today):
            # [2026-10-29] 同一欄同時有本次 UVB 與進行中的 excimer(非同日搭配)→ 視同兩種並存
            kinds.append("pure_excimer")
            same_field = True
            uvb_hwnd = uvb_hwnd or hwnd
            exc_hwnd = exc_hwnd or hwnd
        elif k in ("uvb", "uvb_generic") and not uvb_hwnd:
            uvb_hwnd = hwnd   # 泛稱光療也記為 UVB 更新目標(只有泛稱時 combine 會收斂成 uvb)
        elif k == "pure_excimer" and not exc_hwnd:
            exc_hwnd = hwnd
    choice = _photo_route_choice
    if choice is not None and choice["main"] == main_hwnd:
        # 醫師本次已在視窗裡選過 → 之後所有重新分流(寫前快照、身份目標核對)都照那個選擇。
        # [外審 PR #14 第 1 輪] 不要求欄位【仍是並存】:選 Excimer 寫入後兩行日期可能變成同一天,
        # 欄位就不再「需要選擇」,但身份 01 的目標核對仍要認得剛寫的那一欄。只要求選中的那一欄
        # 還在、而且仍有該種治療字眼。
        chosen_excimer = choice["choice"] == "excimer"
        target = choice["exc"] if chosen_excimer else choice["uvb"]
        texts = dict(candidates)
        if target in texts and mentions_treatment(
                texts[target], "excimer" if chosen_excimer else "uvb"):
            return target, ("pure_excimer" if chosen_excimer else "uvb")
    combined = combine_phototherapy_kinds(kinds)
    if combined == "ambiguous":
        _last_photo_ambiguity = {"main": main_hwnd, "uvb": uvb_hwnd,
                                 "exc": exc_hwnd, "same_field": same_field}
        logging.warning(
            "[Excimer] 同時偵測到 UVB(hwnd=%s)與 Excimer(hwnd=%s)%s → ambiguous",
            uvb_hwnd, exc_hwnd, "於同一欄" if same_field else "於不同欄位")
        return uvb_hwnd, "ambiguous"
    if combined == "uvb":
        return uvb_hwnd, "uvb"
    if combined == "pure_excimer":
        return exc_hwnd, "pure_excimer"
    _last_stale_photo_date = max(
        (d for _hwnd, text in candidates
         if (d := latest_stale_photo_date(text, today)) is not None), default=None)
    return 0, "none"


def _f1_phototherapy_route(label: str = "") -> str:
    """只讀:給 F1 在 key 51019 前判斷本次照光走向。回 "pure_excimer" / "ambiguous" /
    "unknown" / "normal"。只有已確認為 UVB 或無照光處置才走 normal；讀取不明
    不能先下可能與純自費 Excimer 衝突的健保醫令。"""
    try:
        main_hwnd = _find_hospital_main_window()
        if not main_hwnd:
            return "unknown"
        _memo, kind = _resolve_phototherapy_disposition(main_hwnd)
        if kind == "unknown":
            return "unknown"
        if kind == "ambiguous":
            return "ambiguous"
        if kind == "pure_excimer":
            return "pure_excimer"
        if kind in ("uvb", "none"):
            return "normal"
        logging.warning("[%s][Excimer] F1 照光分流回傳未知類型 %r", label, kind)
        return "unknown"
    except SubsystemInterrupted:
        raise
    except Exception:
        logging.exception(
            "[%s][Excimer] F1 照光分流偵測例外 → 結果不明", label)
        return "unknown"


# [2026-06-18] 純自費 Excimer 哨符:_update_uvb_dose_core 偵測到「只有 Excimer、
# 沒有 UVB」時回傳此值(truthy,所以 `if not res` 不會誤判成 abort;caller 用
# `res == _F23_PURE_EXCIMER` 區分,代表要設身份=01、不 key 51019/療程)。其餘路徑
# 仍回 True(正常)/False(中止),不需大改。
_F23_PURE_EXCIMER = "pure_excimer"
_F23_PURE_EXCIMER_UNVERIFIED = "pure_excimer_unverified"
_F23_PURE_EXCIMER_NOT_UPDATED = "pure_excimer_not_updated"


class _ExcimerIdentityAnchor(TypedDict):
    main_hwnd: int
    memo_hwnd: int


def _excimer_identity_anchor(main_hwnd: int, memo_hwnd: int
                             ) -> _ExcimerIdentityAnchor | None:
    """2026-10-01 physician decision: retain target checks without banner identity."""
    if not main_hwnd or not memo_hwnd:
        return None
    return {"main_hwnd": main_hwnd, "memo_hwnd": memo_hwnd}


def _excimer_identity_target_current(
        anchor: _ExcimerIdentityAnchor | None, *,
        memo_port: HisMemoPort | None = None,
        expected_memo_text: str | None = None) -> bool:
    """Verify the original HIS window and pure-Excimer target, without patient scanning."""
    if anchor is None:
        return False
    try:
        check_stop()
        main_hwnd = (memo_port.find_main_window() if memo_port is not None
                     else _find_hospital_main_window())
        if not main_hwnd or main_hwnd != anchor["main_hwnd"]:
            return False
        memo_hwnd, kind = (
            memo_port.locate_phototherapy(main_hwnd) if memo_port is not None
            else _resolve_phototherapy_disposition(main_hwnd))
        if memo_hwnd != anchor["memo_hwnd"] or kind != "pure_excimer":
            return False
        check_stop()
        if expected_memo_text is not None:
            # Re-read the original field after target resolution so an intervening HIS edit is not
            # overwritten by the pending dose write.
            current_text = (memo_port.read_memo(memo_hwnd) if memo_port is not None
                            else _read_tmemo_text(memo_hwnd))
            check_stop()
            return current_text == expected_memo_text
        return True
    except SubsystemInterrupted:
        raise
    except Exception:
        logging.exception("[Excimer][身份] 寫前 HIS 視窗或處置目標核對失敗")
        return False


class _PureExcimerAbortedType(str):
    """[UD-14 codex 2026-07-12] 「純自費 Excimer 分流【成立】、但劑量更新中止
    (如 TOO_CLOSE)」的哨符 —— 分流結論與更新成敗分離,讓 F1 能對這種情況也跳
    分流矛盾警告(舊版此路徑回 False,分流資訊丟失)。

    刻意 falsy:任何未特別處理的呼叫端(F2/F3 的 `if not res`)一律當「中止」
    (fail-closed:不 key 51019、不設身份,與原本回 False 的行為完全相同)。"""
    def __bool__(self) -> bool:
        return False


_F23_PURE_EXCIMER_ABORTED = _PureExcimerAbortedType("pure_excimer_aborted")


def _photo_memo_snapshot_current(main_hwnd: int, memo_hwnd: int, kind: str,
                                 original_text: str, label: str,
                                 *, memo_port: HisMemoPort | None = None,
                                 placed_note: str = "") -> bool:
    """Do not replace a memo or target that changed during calculation/confirmation."""
    check_stop()
    try:
        current_main = (memo_port.find_main_window() if memo_port is not None
                        else _find_hospital_main_window())
        check_stop()
        current_memo, current_kind = (
            (memo_port.locate_phototherapy(current_main) if memo_port is not None
             else _resolve_phototherapy_disposition(current_main))
            if current_main else (0, "none"))
        check_stop()
        current_text = (memo_port.read_memo(current_memo) if memo_port is not None
                        else _read_tmemo_text(current_memo)) if current_memo else ""
        check_stop()
    except SubsystemInterrupted:
        raise
    except Exception:
        logging.exception("[%s][phototherapy] 寫前快照重新讀取失敗", label)
        current_main = current_memo = 0
        current_kind = "unknown"
        current_text = ""
    if (current_main == main_hwnd and current_memo == memo_hwnd
            and current_kind == kind and current_text == original_text):
        return True
    logging.warning(
        "[%s][phototherapy] 寫前快照已變動或無法讀取: main=%s/%s memo=%s/%s "
        "kind=%s/%s text_equal=%s → 不寫回",
        label, main_hwnd, current_main, memo_hwnd, current_memo,
        kind, current_kind, current_text == original_text)
    _show_uvb_warning(
        main_hwnd, "照光處置已變動或無法確認",
        "計算劑量期間，HIS 視窗、處置欄或其內容已變動，或重新讀取失敗。\n"
        "本次未寫回處置，請核對目前病歷後重新執行。" + placed_note)
    return False


def _write_excimer_memo_checked(main_hwnd: int, memo_hwnd: int, original: str,
                                result, label: str, *,
                                memo_port: HisMemoPort | None = None,
                                identity_anchor: _ExcimerIdentityAnchor | None = None
                                ) -> bool | None:
    """Return verified / unverified / stale-target; billing remains caller policy."""
    def audit(outcome: str, reason: str = "") -> None:
        # 純 Excimer 更新結果沒有 parsed 原值；只記確知的新劑量／次數，
        # 避免把空的 before 值偽裝成已知的原值→新值轉換。
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} Excimer 劑量",
            main_hwnd=main_hwnd, target="field:處置memo",
            value=_EvMeasure(dose=result.new_dose, count=result.new_count),
            outcome=outcome, detail=_EvReason(reason) if reason else "")

    identity_note = _excimer_identity_note(label)
    stale_note = (
        "\nF1 不自動設定身份 01；若已輸入醫令或療程，請醫師一併核對。"
        if label == "F1" else
        "\n身份(自費 01)尚未自動設定；請醫師核對。")
    unverified_skip_note = (
        f"\n原處置中的「{result.decrease_note}」被判定為非加量醫囑，"
        "程式原本不會調整該段；目前寫回結果未確認，請醫師核對。"
        if result.decrease_note else "")

    if not _photo_memo_snapshot_current(
            main_hwnd, memo_hwnd, "pure_excimer", original, label,
            memo_port=memo_port,
            placed_note=stale_note):
        return None
    check_stop()
    if identity_anchor is not None and not _excimer_identity_target_current(
            identity_anchor, memo_port=memo_port,
            expected_memo_text=original):
        _show_uvb_warning(
            main_hwnd, "Excimer 視窗或處置目標已變動",
            "無法確認目前仍是計算劑量時的 HIS 主視窗與處置欄。\n"
            "本次未送出處置寫入，也未自動設定身份 01；"
            "請醫師核對目前病歷後手動處理。")
        return None
    check_stop()
    try:
        wrote = (memo_port.write_memo(memo_hwnd, result.new_text)
                 if memo_port is not None
                 else _write_tmemo_text(memo_hwnd, result.new_text))
    except SubsystemInterrupted:
        audit(_LEDGER_SUBMITTED, "f12_during_write")
        _show_uvb_warning(
            main_hwnd, "Excimer 寫入中 F12 中止",
            "處置可能已寫入但尚未回讀確認；身份與後續醫令不會自動處理。"
            "請醫師核對，勿直接重按熱鍵。" + unverified_skip_note)
        raise
    except Exception:
        logging.exception("[%s][Excimer] 寫回處置發生例外", label)
        wrote = False
    try:
        check_stop()
    except SubsystemInterrupted:
        audit(_LEDGER_SUBMITTED, "f12_after_write")
        _show_uvb_warning(
            main_hwnd, "Excimer 寫入後 F12 中止",
            "寫入期間已取消，處置可能已更新但尚未回讀確認；"
            "身份與後續醫令不會自動處理。請醫師逐行核對，勿直接重按熱鍵。"
            + unverified_skip_note)
        raise
    if not wrote:
        audit(_LEDGER_SUBMITTED, "settext_unconfirmed")
        _show_uvb_warning(
            main_hwnd, "Excimer 劑量寫回結果不明",
            "自費 Excimer 處置寫回未獲確認，不能判定是否已更新。\n"
            + identity_note + unverified_skip_note)
        return False
    try:
        actual = (memo_port.read_memo(memo_hwnd) if memo_port is not None
                  else _read_tmemo_text(memo_hwnd))
    except SubsystemInterrupted:
        audit(_LEDGER_SUBMITTED, "f12_during_readback")
        _show_uvb_warning(
            main_hwnd, "Excimer 回讀中 F12 中止",
            "處置可能已寫入但尚未確認；身份與後續醫令不會自動處理。"
            "請醫師逐行核對，勿直接重按熱鍵。" + unverified_skip_note)
        raise
    except Exception:
        logging.exception("[%s][Excimer] 寫後回讀處置發生例外", label)
        actual = ""
    try:
        check_stop()
    except SubsystemInterrupted:
        audit(_LEDGER_SUBMITTED, "f12_after_readback")
        _show_uvb_warning(
            main_hwnd, "Excimer 回讀後 F12 中止",
            "處置寫入後已取消；身份與後續醫令不會自動處理。"
            "請醫師核對目前處置與身份，勿直接重按熱鍵。"
            + unverified_skip_note)
        raise
    if not actual:
        audit(_LEDGER_SUBMITTED, "readback_empty")
        _show_uvb_warning(
            main_hwnd, "Excimer 劑量寫回無法驗證",
            "寫入後讀不到處置全文，不能確認劑量是否更新。\n"
            + identity_note + unverified_skip_note)
        return False
    if not memo_written_back_intact(original, result.new_text, actual):
        audit(_LEDGER_MISMATCH, "readback_mismatch")
        _show_uvb_warning(
            main_hwnd, "Excimer 劑量寫回驗證失敗",
            "寫入後的處置與預計內容不一致，可能有其他病史行遺失或劑量未更新。\n"
            + identity_note + unverified_skip_note)
        return False
    logging.info("[%s][Excimer] 劑量已回讀確認(次數→%s、劑量→%s)",
                 label, result.new_count, result.new_dose)
    audit(_LEDGER_OK)
    _warn_excimer_segment_skipped(main_hwnd, label, result.decrease_note)
    return True


def _f23_pure_excimer_update(main_hwnd: int, memo_hwnd: int, text: str,
                            label: str = "F2", *,
                            memo_port: HisMemoPort | None = None,
                            identity_anchor: _ExcimerIdentityAnchor | None = None,
                            route: str | None = None):
    """[2026-06-19] 純自費 Excimer:把 excimer 劑量行更新(次數+1、日期→今天、劑量
    decay/加量並 cap 在 MAX,跟 UVB 一樣)後,回 _F23_PURE_EXCIMER(caller 設身份=01、
    跳過 51019/療程)。

    劑量未更新或結果不明仍依既有計費規則嘗試身份=01，但 caller 不得回報完成。
    例外:TOO_CLOSE(間隔太短)回 falsy 的 _F23_PURE_EXCIMER_ABORTED —— 中止、
    不設身份(同一般 UVB),但保留「分流=純 excimer」結論供 F1 矛盾警告([UD-14])。"""
    try:
        from cmuh_common.uvb_dose import UvbAction, update_uvb_in_text
        # route="excimer":醫師在並存視窗選了 Excimer → 只動 excimer 行(同欄的 UVB 行不動)
        result = update_uvb_in_text(text, route=route)
        if result.action == UvbAction.UPDATED and result.new_text:
            write_status = _write_excimer_memo_checked(
                main_hwnd, memo_hwnd, text, result, label,
                memo_port=memo_port, identity_anchor=identity_anchor)
            if write_status is None:
                return _F23_PURE_EXCIMER_ABORTED
            if not write_status:
                return _F23_PURE_EXCIMER_UNVERIFIED
        elif result.action == UvbAction.TOO_CLOSE:
            # [2026-06-25 user] 距上次照光 < 2 天 → 同一般 UVB:跳提示、不加劑量、【不設身份】。
            logging.warning(
                "[%s][Excimer] 距上次照光僅 %s 天 → 不更新劑量、不設身份(同一般 UVB)",
                label, result.days_diff)
            _show_uvb_warning(
                main_hwnd, "Excimer 照光間隔太短",
                f"距上次照光僅 {result.days_diff} 天。\n\n"
                "未自動更新劑量,也【未設定身份(自費 01)】。\n"
                "若確實要照光,請醫師手動設定身份與劑量。")
            # [UD-14 codex] 回 falsy 哨符而非 False:F2/F3 的 `if not res` 行為不變
            # (中止、不設身份),但保留「分流=純 excimer」結論給 F1 判斷矛盾警告。
            return _F23_PURE_EXCIMER_ABORTED   # 不設身份、不續做(同一般 UVB 的太近 → 中止)
        elif result.action == UvbAction.CONFIRM_NEEDED:
            # [2026-06-24] 純 excimer 也可能跳 stale 確認(>1 月舊紀錄)/ 劑量超限確認。
            # 跳 Yes/No;Yes → 帶 skip 旗標重跑並寫回。No → 不改劑量(身份仍設 01)。
            confirm_reason = result.confirm_reason or "請確認"
            is_stale = "距今" in confirm_reason and "天" in confirm_reason
            dlg_title = (f"Excimer 距上次照光時間過長 - {label}" if is_stale
                         else f"Excimer 劑量超過建議上限 - {label}")
            dlg_intro = ("請確認是否要按舊紀錄繼續更新" if is_stale
                         else "請確認劑量")
            _confirmed = _photo_confirm_yesno(
                main_hwnd, dlg_title, dlg_intro,
                confirm_reason, tag="Excimer", label=label)
            # [UD-02/H4 2026-07-10] 不論 Yes/No,對話框返回後一律 check_stop:醫師停在對話框時按 F12
            # → interrupt 會清 _subsystem_running 並把本緒加入取消集合。舊版只在 Yes 分支有 check_stop,
            # 按【否】會 fall-through 到 return _F23_PURE_EXCIMER → caller 照樣寫身份=01,且醫師此刻可
            # 啟新熱鍵 → 兩流程並行操作 HIS(W1 力避)。移到 if 之前,涵蓋 Yes/No 兩分支。
            check_stop()
            if _confirmed:
                result = update_uvb_in_text(
                    text, skip_dose_sanity=True, skip_stale_check=True, route=route)
                if result.action == UvbAction.UPDATED and result.new_text:
                    write_status = _write_excimer_memo_checked(
                        main_hwnd, memo_hwnd, text, result, label,
                        memo_port=memo_port, identity_anchor=identity_anchor)
                    if write_status is None:
                        return _F23_PURE_EXCIMER_ABORTED
                    if not write_status:
                        return _F23_PURE_EXCIMER_UNVERIFIED
                else:
                    _warn_excimer_not_updated(main_hwnd, label, result)
                    return _F23_PURE_EXCIMER_NOT_UPDATED
            else:
                logging.info(
                    "[%s][Excimer] 使用者按否 → 劑量未更新(身份仍設 01)", label)
                return _F23_PURE_EXCIMER_NOT_UPDATED
        else:
            # [2026-07-25 外審 F3 ★病人安全★] 舊版所有非 UPDATED 的 action 一律只寫 log 就
            # 往下設身份 01 —— 醫師完全看不到「劑量沒被自動更新」。改由共用 helper 處理。
            _warn_excimer_not_updated(main_hwnd, label, result)
            return _F23_PURE_EXCIMER_NOT_UPDATED
    except SubsystemInterrupted:
        # [H4 2026-07-09] F12 取消【必須】往上傳,不可被下面的 except Exception 吞掉
        # (否則舊 worker 會照樣寫回處置欄+設身份,違背 F12 取消語意)。
        raise
    except Exception:
        logging.exception("[%s][Excimer] 劑量更新例外", label)
        _show_uvb_warning(
            main_hwnd, "Excimer 劑量更新無法確認",
            "自費 Excimer 劑量處理發生例外，無法確認處置是否更新。"
            + _excimer_identity_note(label))
        return _F23_PURE_EXCIMER_UNVERIFIED
    return _F23_PURE_EXCIMER


def _update_uvb_dose_core(label: str, *, strict: bool,
                          codes_already_placed: str = "",
                          memo_port: HisMemoPort | None = None,
                          identity_anchor_out: list[_ExcimerIdentityAnchor | None] | None = None):
    """[v20.9 2026-05-26] F1 / F2/F3 共用核心邏輯。

    [UD-09 2026-07-12] codes_already_placed:非空=呼叫端在本函式【之前】已輸入完成的
    醫令/療程描述(F1 是「先 51019+療程 後 UVB」)。更新失敗時附在警告文案,提醒醫師
    若因此決定不照光,記得手動刪除已下的醫令。F2/F3(先 UVB 後 51019)不傳。

    [2026-06-18] 回傳值:True(正常,可續 51019/療程)/ False(中止)/
    _F23_PURE_EXCIMER(純自費 Excimer — caller 應設身份=01、跳過 51019/療程)。

    strict=True (F2/F3): 沒 UVB / TMemo 空 / 找不到主視窗 → 警告 + return False
        (call site: F2/F3 — 第 2/3 次照光，處置一定要有 UVB 行)

    strict=False (F1): 只有確定找不到 UVB 行才跳過並回 True；
        HIS 視窗／讀值不明或更新未確認則回 False，提醒核對已輸入醫令。

    其他 uncertain (PARSE_FAIL / SANITY_FAIL / TOO_CLOSE / 寫回失敗) 兩個 mode
    都會跳警告 — 這些是真實異常，user 都該知道。

    回 True → caller 可繼續 (UPDATED / strict=False 且確定沒有 UVB 行)
    回 False → caller 應顯示未完成，F1 已輸入的醫令需人工核對。
    """
    global _last_uvb_write, _last_stale_photo_date
    _last_uvb_write = None  # [W7] 清空;只在本次確實寫回 UVB 後才填,供半套對帳警告
    _last_stale_photo_date = None   # 不沿用上一位病人的日期
    # [UD-09] 失敗警告的附註:醫令已先行輸入(F1)時提醒勿忘刪除;F2/F3 為空字串無影響。
    _placed_note = (
        f"\n\n注意:{codes_already_placed} 已在本次 {label} 先行輸入完成。\n"
        f"若醫師因此決定今天不照光,請記得手動刪除該醫令與療程設定。"
    ) if codes_already_placed else ""
    main_hwnd = (memo_port.find_main_window() if memo_port is not None
                 else _find_hospital_main_window())
    if not main_hwnd:
        if strict:
            logging.warning("[%s][UVB] 找不到主程式視窗 → 終止", label)
            _show_uvb_warning(
                0, "UVB 自動更新失敗",
                f"找不到西醫門診主視窗\n\n{label} 已停止，請檢查主程式狀態。")
            return False
        logging.warning("[%s][UVB] 找不到主程式視窗，無法確認本次 UVB 狀態", label)
        _show_uvb_warning(
            0, "F1 照光結果無法確認",
            f"{label} 已輸入的醫令可能仍在，但後續找不到 HIS 主視窗，"
            "無法確認 UVB 處置。請醫師核對醫令與處置。" + _placed_note)
        return False

    # 2026-10-01 使用者要求刪除病人橫幅辨識；保留取消、目標與全文回讀檢查。
    check_stop()
    # [2026-06-01/06-18] 找照光處置 memo + 分類(見 _resolve_phototherapy_disposition)。
    memo_hwnd, photo_kind = (
        memo_port.locate_phototherapy(main_hwnd) if memo_port is not None
        else _resolve_phototherapy_disposition(main_hwnd))
    # [2026-06-18] UVB 與 excimer 並存 → 無法自動判斷本次是健保 UVB 還是自費 Excimer。
    # [2026-10-29 使用者定案] 不再一律中止:跳視窗讓醫師選(F1 在 key 醫令前已問過,
    # 這裡的重新分流會直接照那個選擇,不會再問)。取消 → 停止,交醫師手動。
    photo_route_forced = None
    if photo_kind == "ambiguous":
        choice = _ask_photo_route(label)
        check_stop()
        if choice is None:
            logging.info("[%s][phototherapy] 醫師取消 UVB/Excimer 選擇 → 停止", label)
            return False
        memo_hwnd, photo_kind = (
            memo_port.locate_phototherapy(main_hwnd) if memo_port is not None
            else _resolve_phototherapy_disposition(main_hwnd))
        if photo_kind == "ambiguous":
            logging.warning("[%s][phototherapy] 已選 %s 但重新分流仍無法套用 → 停止",
                            label, choice)
            _show_uvb_warning(
                main_hwnd, "照光分流無法判斷",
                "處置同時有 UVB 與 Excimer，但無法套用剛才的選擇"
                "(處置欄可能已變動)。\n\n"
                f"{label} 已停止自動處理 — 請醫師手動下醫令並確認身份別。")
            return False
        photo_route_forced = choice
    elif (_photo_route_choice is not None
          and _photo_route_choice.get("main") == main_hwnd):
        photo_route_forced = _photo_route_choice["choice"]   # F1 事先問過
    if photo_kind == "unknown":
        logging.warning("[%s][UVB] 照光欄位搜尋不完整，不能當作沒有 UVB", label)
        _show_uvb_warning(
            main_hwnd, "照光處置讀取無法確認",
            f"{label} 搜尋照光欄位時 HIS 有欄位讀取失敗；不能判定沒有 UVB。"
            "請醫師核對處置與已輸入醫令。" + _placed_note)
        return False
    if not memo_hwnd:
        if strict and _last_stale_photo_date is not None:
            # [2026-12-16 實機] 有照光行但日期超過 2 個月(常見:年份打錯)→ 照舊停止,但講明原因
            stale_days = (date.today() - _last_stale_photo_date).days
            # 日期與天數只給醫師看,不寫進記錄檔(外審 2026-12-16)
            logging.warning("[%s][UVB] 照光紀錄都超過 2 個月,視為已停的舊紀錄 → 終止", label)
            _show_uvb_warning(
                main_hwnd, "照光日期太舊",
                f"上次照光日期 {_last_stale_photo_date:%Y/%m/%d}，距今 {stale_days} 天"
                f"（超過 2 個月）\n\n"
                f"{label} 已停止，處置沒有更動。請確認:\n"
                f"  • 年份或月份是否打錯? 改正後再按一次 {label}\n"
                f"  • 若真的這麼久沒照光，請醫師手動處理")
            return False
        if strict:
            logging.warning(
                "[%s][UVB] 處置內無 UVB 行 (見 [UVB][find] candidates) "
                "→ 終止", label)
            _show_uvb_warning(
                main_hwnd, "UVB 自動更新失敗",
                f"處置欄找不到含 UVB 的內容\n\n"
                f"{label} 已停止 — 請確認:\n"
                f"  • 病人是否真的有照光療程?\n"
                f"  • 處置欄是否需要先填 UVB 行 (用 DITTO/醫師上次帶入)?\n\n"
                f"確認後請手動處理。")
            return False
        if _last_stale_photo_date is not None:
            # [2026-12-16 使用者定案] F1 也提醒;只提醒、不改流程(醫令已先輸入,照舊算完成)
            stale_days = (date.today() - _last_stale_photo_date).days
            logging.warning("[%s][UVB] 照光紀錄都超過 2 個月 → 劑量未更新,已提醒", label)
            _show_uvb_warning(
                main_hwnd, "照光日期太舊",
                f"上次照光日期 {_last_stale_photo_date:%Y/%m/%d}，距今 {stale_days} 天"
                f"（超過 2 個月）\n\n"
                f"{label} 把它當成舊紀錄，劑量沒有更新。請確認:\n"
                f"  • 年份或月份是否打錯? 若打錯，請手動改正日期、次數與劑量，"
                f"不要再按 {label}（醫令會重複輸入）\n"
                f"  • 若是重新開始照光，請確認處置的劑量{_placed_note}")
            return True
        logging.info("[%s][UVB] 處置內無 UVB 行 — 跳過 (新病人正常情況)", label)
        return True

    identity_anchor: _ExcimerIdentityAnchor | None = None
    if photo_kind == "pure_excimer":
        identity_anchor = _excimer_identity_anchor(main_hwnd, memo_hwnd)
        if not _excimer_identity_target_current(
                identity_anchor, memo_port=memo_port):
            _show_uvb_warning(
                main_hwnd, "Excimer 視窗或處置目標無法確認",
                "尋找照光處置欄期間，無法確認仍是原 HIS 主視窗與處置欄。\n"
                "本次未更新劑量，也未自動設定身份 01；"
                "請醫師核對目前病歷後手動處理。")
            return _F23_PURE_EXCIMER_ABORTED
        if identity_anchor_out is not None:
            identity_anchor_out.append(identity_anchor)
    text = (memo_port.read_memo(memo_hwnd) if memo_port is not None
            else _read_tmemo_text(memo_hwnd))
    if not text:
        if strict:
            logging.warning("[%s][UVB] TMemo hwnd=%s 讀文字為空 → 終止",
                            label, memo_hwnd)
            _show_uvb_warning(
                main_hwnd, "UVB 自動更新失敗",
                f"處置 TMemo 讀取為空\n\n{label} 已停止。")
            return False
        logging.warning("[%s][UVB] 已找到處置欄但讀值為空，結果不明", label)
        _show_uvb_warning(
            main_hwnd, "F1 處置讀取無法確認",
            f"{label} 已找到照光處置欄，但讀取結果為空，無法確認是否有內容。\n"
            "已輸入醫令不代表劑量更新完成；請醫師核對。" + _placed_note)
        return False

    # [v20.13 2026-05-26] 留紀錄 — repr() 把不可見字元/控制字元都印出來，
    # 方便事後 debug「為什麼 parse 失敗」之類問題 (前 500 字夠看 UVB 行)
    logging.info("[%s][UVB] memo hwnd=%s len=%d text=%r",
                 label, memo_hwnd, len(text), text[:500])

    # [2026-06-18/19] 照光分流:純自費 Excimer(已由 _resolve_phototherapy_disposition
    # 分類)→ 更新 excimer 劑量行(次數/日期/劑量,best-effort)後設身份=01、不 key
    # 51019/療程。劑量更新走 excimer 專屬路徑(excimer 行非 UVB,不能用 UVB 的 round-trip
    # verify),見 _f23_pure_excimer_update。
    if photo_kind == "pure_excimer":
        logging.info(
            "[%s][Excimer] 純自費 Excimer(無 UVB)→ 更新 excimer 劑量；"
            "身份與醫令由上層決定", label)
        try:
            return _f23_pure_excimer_update(
                main_hwnd, memo_hwnd, text, label, memo_port=memo_port,
                identity_anchor=identity_anchor,
                route="excimer" if photo_route_forced == "excimer" else None)
        except SubsystemInterrupted:
            if label == "F1":
                _show_uvb_warning(
                    main_hwnd, "F1 照光分流矛盾且已中止",
                    "F1 前段已輸入 51019 醫令與療程 1，後段卻偵測為純自費 "
                    "Excimer 並因 F12 中止；處置可能已有部分寫入。\n"
                    "若本次為自費 Excimer，請醫師核對並手動刪除不相容的 51019 醫令，"
                    "確認正確的 Excimer 醫令、療程 1、身份與處置。")
            raise

    try:
        from cmuh_common.uvb_dose import update_uvb_in_text, UvbAction
    except Exception:
        logging.exception("[%s][UVB] import cmuh_common.uvb_dose 失敗", label)
        if strict:
            _show_uvb_warning(
                main_hwnd, "UVB 自動更新失敗",
                f"UVB 邏輯模組載入失敗\n\n{label} 已停止，請聯絡開發者。")
            return False
        _show_uvb_warning(
            main_hwnd, "F1 照光更新無法執行",
            f"{label} 劑量邏輯模組無法載入，已輸入醫令仍需人工核對。"
            + _placed_note)
        return False

    # 醫師在並存視窗選了 UVB → 只做 UVB(不順手改各自有日期的 excimer)
    _uvb_route = "uvb" if photo_route_forced == "uvb" else None
    result = update_uvb_in_text(text, route=_uvb_route)

    # [v20.12 2026-05-26] CONFIRM_NEEDED — dose / MAX 超過建議上限 (1500 mj/cm2)
    # 跳 Yes/No dialog，按 Yes 重 call 帶 skip_dose_sanity=True 跳過上限檢查。
    # [v20.14 2026-05-26] 也用於 stale check (距上次 > 30 天) — confirm_reason
    # 文字會包含「天」字眼，title 也跟著改。
    # [UD-07 2026-07-12] 舊版按「是」後【同時】帶 skip_dose_sanity+skip_stale_check 重
    # call:一筆既 stale 又劑量超限的紀錄,醫師只確認了其中一種,另一種確認被靜默跳過。
    # 改成迴圈:每次只帶「已確認那種」的 skip flag,另一種 CONFIRM 會再跳一次窗;同種
    # confirm 帶了對應 flag 仍重複出現(理論上不可能)→ 保守中止,防無限跳窗。
    _skip_flags: dict = {}
    _confirmed_kinds: set = set()
    while result.action == UvbAction.CONFIRM_NEEDED:
        confirm_reason = result.confirm_reason or "原劑量或 MAX 超過建議上限"
        # [v20.17] 沒日期已改成 silent first-time update，不會再跳到這裡。
        # 這個 path 只剩 dose-over-limit / stale-record 兩種。
        is_stale = "距今" in confirm_reason and "天" in confirm_reason
        if is_stale:
            dialog_title = f"UVB 距上次照光時間過長 - {label}"
            dialog_intro = "請確認是否要按舊紀錄繼續更新"
            kind = "stale"
            skip_flag = "skip_stale_check"
        else:
            dialog_title = f"UVB 劑量超過建議上限 - {label}"
            dialog_intro = "請確認劑量"
            kind = "dose"
            skip_flag = "skip_dose_sanity"
        if kind in _confirmed_kinds:
            logging.warning(
                "[%s][UVB] CONFIRM_NEEDED (%s) 已確認過仍重複出現 → 保守中止",
                label, kind)
            _show_uvb_warning(
                main_hwnd, "UVB 確認流程異常",
                f"確認後仍重複要求同種確認(程式異常)。\n\n"
                f"{label} 已停止，請醫師確認處置後手動處理。{_placed_note}")
            return False
        logging.info("[%s][UVB] CONFIRM_NEEDED (%s): %s — 跳 Yes/No 確認",
                     label, kind, confirm_reason)
        _confirmed = _photo_confirm_yesno(
            main_hwnd, dialog_title, dialog_intro, confirm_reason,
            tag="UVB", label=label)
        check_stop()
        if not _confirmed:   # 否 / 取消 / MessageBoxW 失敗 → 一律停止(保守)
            logging.info("[%s][UVB] CONFIRM_NEEDED user 按否/取消/失敗 → 停止", label)
            return False
        _confirmed_kinds.add(kind)
        _skip_flags[skip_flag] = True
        logging.info("[%s][UVB] CONFIRM_NEEDED (%s) user 按是 → 重 call 帶 %s",
                     label, kind, skip_flag)
        result = update_uvb_in_text(text, route=_uvb_route, **_skip_flags)

    # [v20.17] SILENT_SKIP — 處置有 UVB+dose 但缺 MAX/increase (e.g. 梁雯琳
    # "keep UVB 850 mj/cm2") → 不修改處置但繼續執行 51019+療程
    if result.action == UvbAction.SILENT_SKIP:
        logging.info("[%s][UVB] SILENT_SKIP — 處置 UVB 行結構不完整 "
                     "(只有 dose 沒 MAX)，不修改但繼續執行", label)
        return True

    if result.action == UvbAction.NO_UVB_LINE:
        # parse_uvb_line 找不到 — 對 F1 是正常情況、F2/F3 是異常
        if strict:
            logging.warning("[%s][UVB] NO_UVB_LINE → 終止", label)
            _show_uvb_warning(
                main_hwnd, "UVB 自動更新失敗",
                f"處置內找不到可解析的 UVB 行\n\n{label} 已停止。")
            return False
        logging.info("[%s][UVB] NO_UVB_LINE — 跳過 (新病人正常)", label)
        return True

    if result.action == UvbAction.PARSE_FAIL:
        logging.warning(
            "[%s][UVB] 處置有 UVB 但 parse 失敗 → 終止 "
            "(處置前 200 字: %r)", label, text[:200])
        _show_uvb_warning(
            main_hwnd, "UVB parse 失敗",
            f"處置含 UVB 字串但無法解析格式\n\n"
            f"預期: UVB 劑量mj/cm2 (次數) on (日期), increase N, MAX:N\n\n"
            f"{label} 已停止，請醫師確認處置欄 UVB 行格式後手動處理。{_placed_note}")
        return False

    if result.action == UvbAction.SANITY_FAIL:
        logging.warning("[%s][UVB] sanity check 失敗: %s → 終止",
                        label, result.sanity_reason)
        _show_uvb_warning(
            main_hwnd, "UVB 數值異常",
            f"處置 UVB 行的數值看起來不對:\n\n"
            f"{result.sanity_reason}\n\n"
            f"{label} 已停止，請醫師確認後手動處理。{_placed_note}")
        return False

    if result.action == UvbAction.TOO_CLOSE:
        last_str = result.last_date.strftime("%Y/%m/%d")
        logging.warning("[%s][UVB] 距上次 %s 僅 %d 天 → 終止",
                        label, last_str, result.days_diff)
        _show_uvb_warning(
            main_hwnd, "UVB 照光間隔太短",
            f"病人 {last_str} 已照光 (距今僅 {result.days_diff} 天)\n\n"
            f"間隔不足 ≥ 2 天 — 已停止 {label} 自動處理。\n"
            f"若仍要照光，請醫師確認後手動處理。{_placed_note}")
        return False

    # [v20.13 2026-05-26] UPDATED 但偵測到「不確定的其他 triplet」(日期不同
    # 於第一行 UVB) — 跳 Yes/No 給醫師確認:
    #   Yes = 套用全部 (含這些 triplet 的 count+1, date→今天) + 繼續執行
    #   No  = 取消，不寫入處置、不執行 51019 (避免半套更新)
    uncertain = getattr(result, 'uncertain_other_triplets', None) or []
    final_text = result.new_text
    _uncertain_applied = 0   # [UD-11] 實際套用的 uncertain 行數(供 W7 對帳記錄)
    if uncertain:
        _driver_date_text = (result.last_date.strftime('%Y/%m/%d')
                             if result.last_date is not None else "未填日期")
        lines_show = "\n".join(
            f"  • [{u['date'].strftime('%m/%d')} ({u['days_ago']}天前) "
            f"次數 {u['count']}]"
            # [2026-07-26 審查] 間隔久了要衰減劑量。能歸屬到該行劑量的,程式會一起算好
            # 並寫進去;歸屬不到的【不會重算】,必須明講,不可讓醫師以為全部處理好了。
            + (f" 劑量 {u['old_dose']}→{u['new_dose']}"
               if u.get('new_dose') else "")
            + (" ★該行劑量不會自動重算(間隔已超過 7 天,請醫師自行判斷是否要降)★"
               if u.get('dose_not_recalculated') else "")
            + f"\n      {u['line'][:100]}"
            for u in uncertain
        )
        update_summary = (
            f"  • UVB: {result.parsed.dose}→{result.new_dose} mj/cm2\n"
            f"  • 次數: {result.parsed.count}→{result.new_count}\n"
            f"  • 日期: {_driver_date_text}"
            + ("→今天" if result.last_date is not None else " (維持未填)")
        )
        msg = (
            f"處置內偵測到 {len(uncertain)} 行 (count) ... (日期) 看起來像光療"
            f"紀錄，\n但日期不同於第一行 UVB ({_driver_date_text})\n\n"
            f"=== 不確定的行 ===\n{lines_show}\n\n"
            f"=== 程式預計更新 (確定) ===\n{update_summary}\n\n"
            f"是 = 套用上述更新 + 上面不確定的行也 count+1, 日期→今天，"
            f"並繼續執行 {label}\n"
            f"否 = 全部取消，不更新處置、不執行 {label}"
        )
        logging.info("[%s][UVB] uncertain others detected (%d) — 跳 Yes/No",
                     label, len(uncertain))
        for u in uncertain:
            logging.info("[%s][UVB]   uncertain: count=%d date=%s line=%r",
                         label, u['count'], u['date'], u['line'][:200])
        try:
            import winsound
            winsound.MessageBeep(0x30)
        except Exception:
            pass
        # MB_ICONQUESTION(0x20) | MB_YESNO(0x4) | MB_TOPMOST(0x40000)
        # | MB_SETFOREGROUND(0x10000) | MB_DEFBUTTON2(0x100) — 預設「否」
        flags = 0x20 | 0x4 | 0x40000 | 0x10000 | 0x100
        try:
            with _hotkey_awaiting_user_scope():
                ans = ctypes.windll.user32.MessageBoxW(
                    main_hwnd, msg,
                    f"UVB 偵測到不確定的其他行 - {label}", flags,
                )
        except Exception:
            logging.exception("[%s][UVB] uncertain MessageBoxW 失敗", label)
            return False
        check_stop()
        if ans != 6:  # not IDYES
            logging.info("[%s][UVB] uncertain user 按否 → 終止 (不寫處置)",
                         label)
            return False
        # Yes — 套用 uncertain triplets 到 new_text
        try:
            from cmuh_common.uvb_dose import apply_uncertain_updates
            final_text = apply_uncertain_updates(result.new_text, uncertain)
            _uncertain_applied = len(uncertain)
            logging.info("[%s][UVB] uncertain user 按是 → 套用 %d 個額外行",
                         label, len(uncertain))
        except Exception:
            logging.exception("[%s][UVB] apply_uncertain_updates 失敗", label)
            final_text = result.new_text
            # [UD-10 2026-07-12] 醫師剛按「是」承諾這些行會一併更新;套用失敗若靜默
            # fallback,醫師會誤以為額外行已更新。跳警告點名【沒有】更新;主行更新
            # (獨立產生、後續有 round-trip verify)照常寫回,不因額外行失敗放棄。
            _show_uvb_warning(
                main_hwnd, "UVB 額外行未更新",
                f"你剛按「是」要一併更新 {len(uncertain)} 行其他光療紀錄,"
                f"但套用時發生程式錯誤。\n\n"
                f"主要 UVB 行仍會正常更新;上述額外行【沒有】更新\n"
                f"(次數/日期維持原樣),請於 {label} 完成後手動檢查並自行更新。")

    # UPDATED: 寫回 TMemo
    if not isinstance(final_text, str):
        _show_uvb_warning(main_hwnd, "UVB 更新內容缺失",
                          f"{label} 未取得可寫回的處置文字，已停止。{_placed_note}")
        return False
    # [UD-04 2026-07-10] 寫回處置欄是全鏈唯一直接改病歷的動作,卻是唯一沒有取消閘門的步驟:從
    # wrapper 的 check_stop 到此要經過『找主視窗+列舉控件+逐一 gettext(各 2.5s 上限)+parse』,
    # HIS 慢時達數秒,期間按 F12 原本完全不被理會、memo 照樣被覆寫。補上最終 check_stop(近零成本)。
    check_stop()
    if not _photo_memo_snapshot_current(
            main_hwnd, memo_hwnd, photo_kind, text, label,
            memo_port=memo_port, placed_note=_placed_note):
        return False
    try:
        wrote = (memo_port.write_memo(memo_hwnd, final_text) if memo_port is not None
                 else _write_tmemo_text(memo_hwnd, final_text))
    except SubsystemInterrupted:
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
            target="field:處置memo",
            value=_EvMeasure(dose=result.new_dose, count=result.new_count),
            outcome=_LEDGER_SUBMITTED,
            detail=_EvReason("f12_during_write"))
        _show_uvb_warning(
            main_hwnd, "UVB 寫入中 F12 中止",
            f"{label} 寫入要求可能已生效，但尚未回讀確認。"
            f"請醫師核對處置與醫令，勿直接重按熱鍵。{_placed_note}")
        raise
    except Exception:
        logging.exception("[%s][UVB] 寫入處置發生例外，結果不明", label)
        wrote = False
    try:
        check_stop()
    except SubsystemInterrupted:
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
            target="field:處置memo",
            value=_EvMeasure(dose=result.new_dose, count=result.new_count),
            outcome=_LEDGER_SUBMITTED,
            detail=_EvReason("f12_after_write"))
        _show_uvb_warning(
            main_hwnd, "UVB 寫入後 F12 中止",
            f"{label} 寫入處置期間已取消；寫入要求可能已生效，但尚未回讀確認，"
            f"後續醫令不會執行。請醫師核對處置與醫令，勿直接重按熱鍵。{_placed_note}")
        raise
    if not wrote:
        logging.warning("[%s][UVB] WM_SETTEXT 未獲確認，寫入結果不明 → 終止", label)
        _show_uvb_warning(
            main_hwnd, "UVB 寫回結果不明",
            f"寫入處置欄未獲確認 (WM_SETTEXT)；可能已寫入，不能判定為未更新。\n\n"
            f"{label} 已停止，請醫師核對處置與醫令，勿直接重按熱鍵。{_placed_note}")
        _record_his_action(_LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
                           target="field:處置memo",
                           value=_EvMeasure(dose=result.new_dose,
                                            count=result.new_count),
                           outcome=_LEDGER_SUBMITTED,
                           detail=_EvReason("settext_unconfirmed"))
        return False

    # 寫回後實機 read 驗證 — Delphi onChange 可能 reformat 過
    try:
        actual_text = (memo_port.read_memo(memo_hwnd) if memo_port is not None
                       else _read_tmemo_text(memo_hwnd))
    except SubsystemInterrupted:
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
            target="field:處置memo",
            value=_EvMeasure(dose=result.new_dose, count=result.new_count),
            outcome=_LEDGER_SUBMITTED,
            detail=_EvReason("f12_during_readback"))
        _show_uvb_warning(
            main_hwnd, "UVB 回讀中 F12 中止",
            f"{label} 寫入可能已生效，但尚未確認完整處置。"
            f"請醫師核對處置與醫令，勿直接重按熱鍵。{_placed_note}")
        raise
    except Exception:
        logging.exception("[%s][UVB] 寫後回讀處置發生例外", label)
        actual_text = ""
    try:
        check_stop()
    except SubsystemInterrupted:
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
            target="field:處置memo",
            value=_EvMeasure(dose=result.new_dose, count=result.new_count),
            outcome=_LEDGER_SUBMITTED,
            detail=_EvReason("f12_after_readback"))
        _show_uvb_warning(
            main_hwnd, "UVB 回讀後 F12 中止",
            f"{label} 處置寫入後已取消，後續醫令不會執行。\n"
            f"請醫師核對處置與醫令，勿直接重按熱鍵。{_placed_note}")
        raise
    if not actual_text:
        # [UD-08 2026-07-12] read-back 讀回空字串(HIS 卡頓/WM_GETTEXT 逾時)→ 無法驗證寫回是否
        # 成功。保守中止(strict):避免「寫回其實失敗但 51019 照下」的反向不一致無人把關;已跳警告
        # 請醫師手動核對(原本空字串會靜默跳過 verify、照樣續跑 51019)。
        logging.warning("[%s][UVB] 寫回後 read-back 空字串,無法驗證 → 保守中止", label)
        _show_uvb_warning(
            main_hwnd, "UVB 寫回無法驗證",
            f"{label} 寫回後讀不到處置內容,無法確認是否成功。\n請醫師手動核對後再送出。"
            f"{_placed_note}")
        _record_his_action(_LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
                           target="field:處置memo",
                           value=_EvMeasure(dose=result.new_dose,
                                            count=result.new_count),
                           outcome=_LEDGER_SUBMITTED,
                           detail=_EvReason("readback_empty"))
        return False
    if actual_text:
        from cmuh_common.uvb_dose import (
            parse_uvb_line, parse_uvb_partial, uvb_written_back_ok,
            uvb_updated_lines_written_back_ok)
        # [2026-06-04] 處置「無日期」時 parse_uvb_line 會回 None(它要求 on (日期))，
        # 但 update_uvb_in_text 是用 parse_uvb_partial 處理無日期 → 寫回後也無日期。
        # verify 必須同樣容忍無日期(partial fallback)，否則「劑量其實已改」卻被誤判
        # verify 失敗而中止、跳過 51019(沈冠宇實機 case: "UVB: 950 mj/cm2 (10)" 無日期)。
        # [2026-06-24] 改用 uvb_written_back_ok 掃【所有】UVB 行比對 —— driver 重選
        # (舊行在上、改下面近期行)後,更新的驅動行未必是第一條;只看第一行會把已正確
        # 寫回的 stale-above-fresh 情境誤判失敗。verify 變數仍保留供失敗時的 log/提示顯示。
        if (not memo_written_back_intact(text, final_text, actual_text)
                or not uvb_written_back_ok(actual_text, result.new_dose, result.new_count)
                or not uvb_updated_lines_written_back_ok(
                    actual_text, {index: final_text.splitlines()[index]
                                  for index in (getattr(result, 'updated_uvb_lines', None) or {})})):
            verify = parse_uvb_line(actual_text) or parse_uvb_partial(actual_text)
            logging.warning(
                "[%s][UVB] 寫回後實機 verify 失敗 — 預期 dose=%s count=%s, "
                "實際=%r → 終止", label, result.new_dose, result.new_count,
                verify)
            _show_uvb_warning(
                main_hwnd, "UVB 寫回驗證失敗",
                f"寫回處置欄後驗證不通過\n\n"
                f"請逐行核對 UVB，包含其他部位的劑量、次數與日期。\n"
                f"預期: dose={result.new_dose} count={result.new_count}\n"
                f"實際讀回: dose={getattr(verify, 'dose', '?')} "
                f"count={getattr(verify, 'count', '?')}\n\n"
                f"{label} 已停止，請醫師手動確認處置內容。{_placed_note}")
            # [稽核] 回讀對不上 —— 改版/欄位漂移把劑量寫錯時,這是最關鍵的事後線索
            _record_his_action(
                _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
                target="field:處置memo",
                value=_EvMeasure(dose=result.new_dose, count=result.new_count),
                outcome=_LEDGER_MISMATCH,
                detail=_EvReason("readback_mismatch",
                                 readback_dose=getattr(verify, "dose", None),
                                 readback_count=getattr(verify, "count", None)))
            return False
        # [W7 codex review] 只在「讀回成功(actual_text 非空)且 verify 通過」時才記錄
        # 原值→新值。讀回失敗(_read_tmemo_text 逾時回空字串,跳過整個 if actual_text)
        # 時不記 → 半套警告退回一般版,不精準宣稱「已寫回 X→Y」(寫入未經確認)。
        _record_uvb_write(
            label, getattr(result.parsed, "dose", None),
            getattr(result.parsed, "count", None),
            result.new_dose, result.new_count,
            # [UD-11] 同批一併更新的行數:Step B 同日附加行 + Step C/D 同日 triplet
            # + 醫師按「是」後套用的 uncertain 行(套用失敗時為 0,與實況一致)
            extra_lines=(result.additional_lines_updated
                         + getattr(result, 'additional_triplets_updated', 0)
                         + _uncertain_applied))
        # [稽核 2026-07-17] 已回讀驗證通過的劑量寫入(記原值→新值,非 PII)
        _record_his_action(
            _LEDGER_HIS_FIELD, f"{label} UVB 劑量", main_hwnd=main_hwnd,
            target="field:處置memo",
            value=_EvTransition(
                _EvMeasure(dose=getattr(result.parsed, "dose", None),
                           count=getattr(result.parsed, "count", None)),
                _EvMeasure(dose=result.new_dose, count=result.new_count)),
            outcome=_LEDGER_OK)

    # [2026-07-25 外審 F3 ★病人安全★] Step D 有 excimer 段因為「不是加量醫囑」(遞減/方向
    # 不明)被刻意跳過。UVB 主行已正確寫回,但那一段【沒動】—— 醫師看到 UVB 更新成功,很容易
    # 以為整條處置都處理好了。必須明講,且要在回讀驗證通過之後(不精準宣稱未經確認的事)。
    if getattr(result, 'decrease_note', None):
        logging.warning("[%s][UVB] 有 excimer 段未自動更新(非加量醫囑):%s",
                        label, result.decrease_note)
        _show_uvb_warning(
            main_hwnd, "有 excimer 段未自動更新",
            f"UVB 劑量已更新,但處置中的「{result.decrease_note}」\n"
            f"未被判定為加量醫囑,該 excimer 段的劑量【沒有】自動更新。\n\n"
            f"請醫師確認該段後手動調整。")

    if result.additional_lines_updated > 0:
        logging.info(
            "[%s][UVB] UVB 行共 %d 筆都已更新 (第一行 + %d 行)",
            label, 1 + result.additional_lines_updated,
            result.additional_lines_updated)
    elif result.uvb_line_count >= 2:
        logging.info(
            "[%s][UVB] 處置含 %d 行 UVB (只改第一行，其他日期不同不動)",
            label, result.uvb_line_count)
    if getattr(result, 'additional_triplets_updated', 0) > 0:
        # [v20.12] 同日期 triplet (e.g. excimer light、同行繼續) 額外更新
        logging.info(
            "[%s][UVB] 同日期 triplet 額外更新 %d 個 "
            "(e.g. excimer light、同行繼續 UVB segment)",
            label, result.additional_triplets_updated)

    # [v20.7] count 可能 None (處置沒寫)，log 適配
    # [2026-06-02 修正] first-time 路徑(處置沒日期)的 result.last_date / days_diff
    # 為 None；原本 else 分支呼叫 result.last_date.strftime() → AttributeError →
    # F2/F3 在「UVB 已寫回成功、verify 已通過」之後崩潰 → 例外冒泡 → 51019 沒進、
    # 療程也沒設(簡碧實機 case，log 連續多次 'NoneType has no strftime')。先處理
    # last_date is None，避免在這個收尾 log 把整個流程帶崩。
    if result.last_date is None:
        logging.info(
            "[%s][UVB] (處置首行無日期) 劑量 %s→%s, 次數 →%s, 首行維持未填日期",
            label, result.parsed.dose, result.new_dose, result.new_count)
    elif result.new_count is None:
        logging.info(
            "[%s][UVB] 劑量 %d→%d, 次數 (處置沒寫 N 跳過), 日期 %s→今天 (差 %d 天)",
            label, result.parsed.dose, result.new_dose,
            result.last_date.strftime("%m/%d"), result.days_diff)
    else:
        logging.info(
            "[%s][UVB] 劑量 %d→%d, 次數 %d→%d, 日期 %s→今天 (差 %d 天)",
            label, result.parsed.dose, result.new_dose,
            result.parsed.count, result.new_count,
            result.last_date.strftime("%m/%d"), result.days_diff)
    return True


def _f23_update_uvb_dose(
        label: str = "F2", *,
        identity_anchor_out: list[_ExcimerIdentityAnchor | None] | None = None):
    """F2/F3 UVB 自動更新 — strict mode。回傳:
      False            → caller 應終止 (不跑 51019)。
      _F23_PURE_EXCIMER → 純自費 Excimer:caller 應設身份=01、跳過 51019/療程。
      True             → 正常,caller 續跑 51019/療程。
    """
    _reset_photo_route_choice()   # 醫師的 UVB/Excimer 選擇只在本次熱鍵有效
    return _update_uvb_dose_core(
        label, strict=True, identity_anchor_out=identity_anchor_out)


def _f1_update_uvb_dose_if_present(label: str = "F1") -> bool:
    """[v20.9] F1 UVB 自動更新 — 寬鬆 mode。

    F1 = 第一次照光，處置可能沒寫 UVB → NO_UVB_LINE 是正常情境不警告。
    其他真實異常 (parse fail / sanity fail / too close / 寫回失敗) 仍警告
    ([UD-09] 文案附「51019+療程1 已下」提醒 — F1 先醫令後 UVB,失敗時醫師
    若決定不照光,容易忘刪已下的醫令)。

    F1 是先 51019 後 UVB；回 False 只表示後段需人工核對，
    不會自動撤銷已輸入的醫令或療程。
    """
    res = _update_uvb_dose_core(label, strict=False,
                                codes_already_placed="51019 醫令與療程 1")
    # [UD-14 2026-07-12] F1 是「先 51019 後 UVB」:key 51019 前的 _f1_phototherapy_route
    # 偵測【例外/找不到視窗時 fallback normal】,此處 core 二次分流卻判為純自費 Excimer
    # → 健保醫令+自費處置並存的矛盾狀態,原本無任何警示。兩個修正方向(刪醫令 vs 還原
    # excimer 行)都涉計費,不自動回退 → 跳人工核對警告。
    # [codex P2] 更新中止(如 TOO_CLOSE 回 falsy 哨符 _F23_PURE_EXCIMER_ABORTED)時分流
    # 一樣是純 excimer、矛盾一樣存在 → 兩種結局都要警告,僅文案區分行有沒有被更新。
    # (route 正常判到 pure_excimer 的 F1 走 _f1_pure_excimer,不會進到這裡。)
    if res in (_F23_PURE_EXCIMER, _F23_PURE_EXCIMER_UNVERIFIED,
               _F23_PURE_EXCIMER_NOT_UPDATED,
               _F23_PURE_EXCIMER_ABORTED):
        _exc_state = (
            "excimer 行更新結果不明，需回讀核對"
            if res == _F23_PURE_EXCIMER_UNVERIFIED else
            "excimer 行可能已更新次數/日期/劑量"
            if res == _F23_PURE_EXCIMER else
            "excimer 行【未】更新(更新因間隔太短等原因中止)")
        logging.warning(
            "[%s] route=normal 已 key 51019,但 core 二次分流=純自費 Excimer(%s) "
            "→ 矛盾,跳人工核對警告", label, res)
        _show_uvb_warning(
            _find_hospital_main_window() or 0,
            "F1 照光分流矛盾,請人工核對",
            f"F1 前段已輸入 51019 醫令+療程 1(當時判定走健保 UVB),\n"
            f"但處置更新階段偵測為【純自費 Excimer】({_exc_state})。\n\n"
            f"健保醫令與自費處置並存,請人工核對本次實際照光種類:\n"
            f"  • 若為自費 Excimer:請刪除不相容的 51019 醫令,並確認正確的 Excimer 醫令、療程 1、身份別與 excimer 行;\n"
            f"  • 若為健保 UVB:請檢查 excimer 行是否被誤更新並改回。")
        return False
    return res is True


# [2026-06-19] F1 純自費 Excimer 要 key 的醫令代碼(自費 Excimer 專用,非健保 51019)。
# 使用者確認 = 1850159 → F1 純 Excimer 走『key 1850159 + 療程1』(仍不動身份、不 key 51019)。
# (留空時則只設療程 1、不 key 醫令 —— 保留為日後關閉用的安全退路。)
F1_PURE_EXCIMER_CODE = "1850159"


def _f1_pure_excimer(label: str = "F1") -> bool:
    """F1 純自費 Excimer(使用者 2026-06-18 拍板,僅 F1 改):
      - 不動左上角「身份」(維持原樣,不寫 01,也不改健保)
      - 不 key 51019
      - 把「療程」設為 1(等同 UVB 的療程1)
    F1_PURE_EXCIMER_CODE 有設定(明天確認代碼後)時,改走『key 該醫令 + 療程1』
    (同 51019 流程但換代碼,仍不動身份)。"""
    code = (F1_PURE_EXCIMER_CODE or "").strip()
    if code:
        ok = _script_code_input_adaptive(code, label=label, set_療程=1,
                                         warn_on_silent_failure=False)
        logging.info("[%s] 純 Excimer:醫令 %s + 療程1 → %s",
                     label, code, "done" if ok else "skipped")
        if not ok:
            _show_uvb_warning(
                0, "純 Excimer 自動處理未完成",
                f"{label} 純 Excimer 的醫令 {code} 或療程 1 沒有確認完成。\n\n"
                "請手動確認醫令與療程=1。")
        return ok
    # 尚未設定醫令代碼:只設療程 1(不動身份、不 key 51019)
    main_hwnd = _find_hospital_main_window()
    療程_ok = bool(main_hwnd) and _set_療程_only(main_hwnd, 1, label=label)
    if not 療程_ok:
        logging.warning("[%s] 純 Excimer:療程 1 未確認完成", label)
        _show_uvb_warning(
            main_hwnd or 0, "療程未自動設定",
            f"{label} 純 Excimer 的療程 1 沒有確認完成。\n\n請手動把療程改成 1。")
    logging.info("[%s] 純 Excimer:已設療程 1(未 key 醫令/51019、身份不動)", label)
    return 療程_ok


def script_F1_adaptive():
    """F1: 照光 (1) — 51019 + 療程 1，之後若有 UVB 行則更新 (寬鬆 mode)。

    [v20.9 2026-05-26] 加 UVB 更新 (best-effort)。
    流程跟 F2/F3 相反: F1 是先 51019 後 UVB。
      - 沒 UVB → 跳過、不警告 (新病人正常情況)
      - 有 UVB → 套同樣劑量規則更新
      - PARSE_FAIL/SANITY_FAIL/TOO_CLOSE/寫回失敗 仍警告 (跟 F2/F3 同)
    [2026-06-18] 純自費 Excimer 只在 F1 改:不動身份、不 key 51019、只設療程1
    (見 _f1_pure_excimer);未來會改 key 另一個醫令(待確認)。F2/F3 維持身份01。
    """
    logging.info("--- Executing F1 (照光 1) ---")
    _reset_photo_route_choice()   # 醫師的 UVB/Excimer 選擇只在本次熱鍵有效
    # F1 是「先 51019 後 UVB」,所以要在 key 51019 【之前】先判斷照光走向。
    # 分流讀取不明時不可先下 51019，以免純自費 Excimer 被誤作健保 UVB。
    f1_route = _f1_phototherapy_route(label="F1")
    if f1_route == "ambiguous":
        # [2026-10-29 使用者定案] 並存 → 在 key 任何醫令【之前】問醫師;選了之後後段的
        # 重新分流(_update_uvb_dose_core)會照這個選擇走,不會再問。
        choice = _ask_photo_route("F1")
        check_stop()
        if choice is None:
            logging.info("F1: 醫師取消 UVB/Excimer 選擇 → 醫令與療程皆未輸入")
            return False
        f1_route = "pure_excimer" if choice == "excimer" else "normal"
    if f1_route == "unknown":
        logging.warning("F1: 照光分流讀取不明 → 醫令與療程皆未輸入")
        _show_uvb_warning(
            0, "照光分流讀取不明",
            "HIS 視窗或照光處置欄無法完整讀取，不能確認本次是健保 UVB "
            "或純自費 Excimer。\n\n"
            "F1 未輸入醫令或療程，也未更新劑量；請醫師核對後手動處理。")
        return False
    if f1_route == "pure_excimer":
        return _f1_pure_excimer(label="F1")
    ok = _script_code_input_adaptive("51019", label="F1", set_療程=1,
                                     warn_on_silent_failure=False)
    logging.info("F1 (照光 1) 51019+療程: %s", "done" if ok else "skipped")
    if not ok:
        logging.warning("F1: 51019/療程未完成，跳過 UVB 更新以避免半套寫入")
        _show_light_code_incomplete_warning(
            "F1", 1, uvb_already_updated=False)
        return False
    # 接著 UVB 更新 (best-effort, 沒 UVB 不警告也不終止)
    return _f1_update_uvb_dose_if_present(label="F1")


def script_F2_adaptive():
    """F2: 照光 (2) — UVB 劑量更新 (若有) + 51019 + 療程 2。

    [v20 2026-05-26] 新增 UVB 自動劑量更新前處理。
    """
    logging.info("--- Executing F2 (照光 2) ---")
    identity_anchor: list[_ExcimerIdentityAnchor | None] = []
    res = _f23_update_uvb_dose(
        label="F2", identity_anchor_out=identity_anchor)
    if not res:
        logging.info("F2: UVB 前置檢查/更新未完成，已終止 (跳過 51019)")
        return False
    if res in (_F23_PURE_EXCIMER, _F23_PURE_EXCIMER_UNVERIFIED,
               _F23_PURE_EXCIMER_NOT_UPDATED):
        # 純自費 Excimer:不 key 51019/療程,把身份改成 01
        # [audit 2026-07-12] 寫身份(計費欄)前的最終 F12 閘門:pure-excimer 內部 check_stop 通過
        # 後,劑量寫回(可阻塞 SendMessage)期間醫師若按 F12,此處 check_stop 會 raise → 不改身份。
        # 與 UD-04「寫回處置欄前尊重取消」同一語意,補齊下游身份欄。
        check_stop()
        identity_ok = _set_身份_自費(
            "01", label="F2",
            prewrite_check=lambda: _excimer_identity_target_current(
                identity_anchor[0] if identity_anchor else None))
        logging.info("F2 (照光 2): 純自費 Excimer — 身份確認=%s,處置確認=%s,未 key 51019/療程",
                     identity_ok, res == _F23_PURE_EXCIMER)
        return bool(identity_ok and res == _F23_PURE_EXCIMER)
    # UVB 前置檢查過了(已 commit 要下 51019)才帶卡號 — 否則 precheck 中止卻已寫計費欄
    # [UD-03 2026-07-10] UVB 已寫回後,51019 階段若以【例外/F12】(而非正常回 False)收場,原本 W7
    # 『UVB 已改 X→Y、請補 51019 或改回』精準警告不會出現(只被 wrapper 改成一行狀態列)→ 病歷已改
    # +醫令沒進的半套狀態無人把關。包 try:攔到任何例外(含 SubsystemInterrupted)→ 若本次確實改過
    # UVB(_last_uvb_write 有本 label 紀錄)→ 先跳 W7 半套警告,再 re-raise 讓 wrapper 照常處理。
    try:
        _autofill_卡號_from_醫師上次(label="F2")
        ok = _script_code_input_adaptive("51019", label="F2", set_療程=2,
                                         warn_on_silent_failure=False)
    except Exception:
        try:
            _rec = _last_uvb_write
            if isinstance(_rec, dict) and _rec.get("label") == "F2":
                _show_light_code_incomplete_warning("F2", 2, uvb_already_updated=True)
        except Exception:
            logging.exception("[F2] 半套警告顯示失敗(仍照常 re-raise 原例外)")
        raise   # 原例外(含 F12 SubsystemInterrupted)照常往上,由 wrapper 處理
    logging.info("F2 (照光 2): %s", "done" if ok else "skipped")
    if not ok:
        logging.warning("F2: UVB 已更新，但 51019/療程2 未確認完成")
        _show_light_code_incomplete_warning(
            "F2", 2, uvb_already_updated=True)
        return False
    return True


def script_F3_adaptive():
    """F3: 照光 (3) — UVB 劑量更新 (若有) + 51019 + 療程 3。

    [v20 2026-05-26] 新增 UVB 自動劑量更新前處理。
    """
    logging.info("--- Executing F3 (照光 3) ---")
    identity_anchor: list[_ExcimerIdentityAnchor | None] = []
    res = _f23_update_uvb_dose(
        label="F3", identity_anchor_out=identity_anchor)
    if not res:
        logging.info("F3: UVB 前置檢查/更新未完成，已終止 (跳過 51019)")
        return False
    if res in (_F23_PURE_EXCIMER, _F23_PURE_EXCIMER_UNVERIFIED,
               _F23_PURE_EXCIMER_NOT_UPDATED):
        # 純自費 Excimer:不 key 51019/療程,把身份改成 01
        # [audit 2026-07-12] 同 F2:寫身份(計費欄)前的最終 F12 閘門(見 script_F2_adaptive 說明)。
        check_stop()
        identity_ok = _set_身份_自費(
            "01", label="F3",
            prewrite_check=lambda: _excimer_identity_target_current(
                identity_anchor[0] if identity_anchor else None))
        logging.info("F3 (照光 3): 純自費 Excimer — 身份確認=%s,處置確認=%s,未 key 51019/療程",
                     identity_ok, res == _F23_PURE_EXCIMER)
        return bool(identity_ok and res == _F23_PURE_EXCIMER)
    # UVB 前置檢查過了(已 commit 要下 51019)才帶卡號 — 否則 precheck 中止卻已寫計費欄
    # [UD-03 2026-07-10] 同 F2:51019 階段以例外/F12 收場時,若已改過 UVB → 先跳 W7 半套警告再 re-raise。
    try:
        _autofill_卡號_from_醫師上次(label="F3")
        ok = _script_code_input_adaptive("51019", label="F3", set_療程=3,
                                         warn_on_silent_failure=False)
    except Exception:
        try:
            _rec = _last_uvb_write
            if isinstance(_rec, dict) and _rec.get("label") == "F3":
                _show_light_code_incomplete_warning("F3", 3, uvb_already_updated=True)
        except Exception:
            logging.exception("[F3] 半套警告顯示失敗(仍照常 re-raise 原例外)")
        raise   # 原例外(含 F12 SubsystemInterrupted)照常往上,由 wrapper 處理
    logging.info("F3 (照光 3): %s", "done" if ok else "skipped")
    if not ok:
        logging.warning("F3: UVB 已更新，但 51019/療程3 未確認完成")
        _show_light_code_incomplete_warning(
            "F3", 3, uvb_already_updated=True)
        return False
    return True


def script_F5_adaptive():
    """F5: KOH — 醫令→代碼輸入 → 13017 → Enter (不改療程)。"""
    logging.info("--- Executing F5 (KOH 13017) ---")
    ok = _script_code_input_adaptive("13017", label="F5", set_療程=None)
    logging.info("F5 (KOH): %s", "done" if ok else "skipped")
    return bool(ok)


# =============================================================================
# F8 — 快速輸入文字 (可在設定頁修改，預設 A126585189)
# =============================================================================

# [2026-07-27] 值本身搬到 cmuh_common.settings_defaults(設定預設值的單一事實來源);
# 此處保留同名別名,既有呼叫端與測試不受影響。
F8_QUICK_TEXT_DEFAULT = _F8_QUICK_TEXT_DEFAULT

# [v10] F8 quick text mtime-guarded 快取：避免每次按 F8 都重讀+parse JSON，
# 但檔案被改 (mtime 變) 時自動重讀 → 維持「設定頁改完不用重啟即時生效」。
_F8_QUICK_TEXT_CACHE = {"mtime": None, "value": F8_QUICK_TEXT_DEFAULT}


def _load_f8_quick_text() -> str:
    """從 threshold_settings.json 讀 quick_text_f8，失敗回預設 A126585189。
    mtime 沒變就回快取；變了 (設定頁存檔) 才重讀，兼顧效率與即時生效。"""
    path = get_conf_path('threshold_settings.json')
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    if mtime is not None and mtime == _F8_QUICK_TEXT_CACHE["mtime"]:
        return _F8_QUICK_TEXT_CACHE["value"]
    cfg = load_json_dict(path, {}, merge_defaults=False)
    t = cfg.get('quick_text_f8', F8_QUICK_TEXT_DEFAULT)
    value = str(t) if t else F8_QUICK_TEXT_DEFAULT
    _F8_QUICK_TEXT_CACHE["mtime"] = mtime
    _F8_QUICK_TEXT_CACHE["value"] = value
    return value


_COORD_DETECTOR_TITLE_KW = "座標與顏色偵測器"


def _coord_detector_window_open() -> bool:
    """座標偵測器是否還開著(不論它是不是前景)。

    [2026-07-26 外審] 量座標時前景本來就是被量的那個視窗(HIS),所以判斷不能用前景,
    要看它的視窗【存不存在】。列舉頂層視窗比對標題;任何失敗都回 False(fail-open:
    寧可照常輸入,也不要因為偵測不到就讓 F8 整個失效)。"""
    found = [False]

    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                         wintypes.LPARAM)

    @EnumWindowsProc
    def _cb(hwnd, _lparam):
        try:
            if not ctypes.windll.user32.IsWindowVisible(hwnd):
                return True
            if _COORD_DETECTOR_TITLE_KW in (_get_window_text(hwnd) or ""):
                found[0] = True
                return False
        except Exception:
            pass
        return True

    try:
        ctypes.windll.user32.EnumWindows(_cb, 0)
    except Exception:
        logging.debug("F8: 列舉視窗判斷座標偵測器失敗(照常輸入)", exc_info=True)
        return False
    return found[0]


def script_F8_quick_text():
    """F8: 快速輸入文字到目前 focused 控件。
    文字從 settings (quick_text_f8) 讀，預設 A126585189。
    用 keyboard.write() — 走 OS 鍵盤事件，支援所有 unicode。"""
    text = _load_f8_quick_text()
    if not text:
        logging.info("F8: quick_text 為空，跳過")
        return
    # [2026-07-26 審查] 【不可】把 quick text 原文寫進 log:預設值就是身分證字號格式,
    # 使用者也可能設成病歷號等 PII,而 automation_ui.log 是 RotatingFileHandler
    # 持久保存並輪替備份的。只記長度。
    logging.info("--- Executing F8 (快速輸入 %d 字) ---", len(text))
    kb = getattr(hotkey_modules, 'keyboard', None)
    if kb is None:
        logging.warning("F8: keyboard 模組未就緒，跳過")
        return
    # [2026-07-26 審查 ★誤打字進 HIS★] 座標偵測器【也用 F8】(它的記錄熱鍵),而 F8 在
    # NO_GUARD_HOTKEYS 裡、刻意跳過醫院視窗檢查 → 任何 app 都會觸發。
    # ★關鍵(外審指正)★ 判斷條件【不能】是「偵測器是不是前景」——量座標的整個重點就是
    # 量【別的視窗】:偵測器只設 topmost、不搶前景,使用者是點開 HIS 要量的畫面、
    # 把滑鼠移到目標位置再按 F8。那一刻前景是 HIS,舊寫法的守衛完全不會生效,
    # 身分證字號照樣被打進病歷/醫令欄 —— 保護了不重要的情況、漏掉真正危險的那個。
    # 正確條件:只要偵測器【還開著】,F8 就是它的記錄熱鍵,主程式一律不注入文字。
    if _coord_detector_window_open():
        logging.info("F8: 座標偵測器開著 → 跳過快速輸入"
                     "(此時 F8 是它的記錄熱鍵,注入文字會打進正在量測的視窗)")
        return
    # [2026-07-26 審查] F8 是【對 HIS 欄位注入文字】的外部動作,卻是唯一沒進稽核帳本的
    # 熱鍵。帳本的用途正是「事後查得出程式對 HIS 做過什麼」——改版/欄位漂移把文字打到
    # 錯的地方時,沒有紀錄就查不出來。目標欄位是「當下焦點」,連 target 都無法事先確定,
    # 更需要留痕。記的是欄位識別與長度,不記內容(內容可能是病歷號等 PII)。
    _focus_hwnd = 0
    _focus_cls = ""
    try:
        _fg = ctypes.windll.user32.GetForegroundWindow()
        _focus_hwnd = _get_thread_focus(_fg) if _fg else 0
        _focus_cls = _get_class_name_of(_focus_hwnd) if _focus_hwnd else ""
    except Exception:
        logging.debug("F8: 取焦點控件失敗(不影響輸入)", exc_info=True)
    try:
        kb.write(text)
        logging.info("F8: 已輸入 %d 字", len(text))
        _record_his_action(
            _LEDGER_HIS_FIELD, "F8 快速輸入",
            target=f"focus:{_focus_cls or '未知'}#{_focus_hwnd}",
            value=_EvObserved(len(text)), outcome=_LEDGER_OK)
    except Exception:
        logging.error("F8: keyboard.write 失敗", exc_info=True)
        _record_his_action(
            _LEDGER_HIS_FIELD, "F8 快速輸入",
            target=f"focus:{_focus_cls or '未知'}#{_focus_hwnd}",
            value=_EvObserved(len(text)), outcome=_LEDGER_FAILED,
            detail=_EvReason("write_exception"))


# =============================================================================
# F11 — 快速完成 (adaptive)
# =============================================================================
# 流程：
#   1. 主程式 TFopdmain 點「全部完成」TButton
#   2. 進入「popup 任意順序輪詢」迴圈 — 以下 popup 可能任意出現、可能跳過：
#      a. 疼痛指數 TFOpdMsg1 → 勾 0 radio (最左) → 點「處理」
#      b. 過敏記錄維護-醫師端 TFrmAllergyM01 → 點「回」
#      c. 藥物過敏記錄 TFAllergyB → 點「完  成」(空白寬鬆比對)
#      d. 健保藥費 TfAskDlg2 → 點「確認」
#      e. 診間預約掛號 TFOPDPreg → 點「處理」
#   迴圈條件：總時間上限 45s；連續 5s 沒看到任何 popup 視為完成
# 全程 PostMessage 不動滑鼠；ForegroundProtector 支援使用者切走後背景完成。

def _wait_window_closed(hwnd: int, timeout: float = 5.0) -> bool:
    """等視窗關閉，最多 timeout 秒。回傳 True 表示已關。"""
    end_t = time.time() + timeout
    while time.time() < end_t:
        if not ctypes.windll.user32.IsWindow(hwnd):
            return True
        time.sleep(0.1)
        check_stop()
    return False


def _f11_handle_pain(hwnd: int, label: str = "") -> bool:
    """疼痛指數 popup：勾 0 radio + 點「處理」。hwnd 由 caller 找到後傳入。"""
    logging.info("[%s] 疼痛指數 popup hwnd=%s → 勾 0 + 處理", label, hwnd)
    time.sleep(0.15)
    check_stop()

    # [外審 R5] 預設 False:只有 BM_GETCHECK 回讀確認「0 分已選取」才算成功。
    # 預設 True 的話,連一個 TGroupButton 都找不到(popup 版面改版)時完全沒有驗證,
    # 卻照樣回報成功 → watcher 標記 handled、不再重試,疼痛指數一直沒設。
    radio_ok = False
    radios = _enum_class_in_window(hwnd, "TGroupButton")
    if not radios:
        logging.warning("[%s]   疼痛指數 popup 內找不到任何 TGroupButton(版面改版?)"
                        "→ 沒有勾到 0 分,本 handler 回報未完成", label)
    if radios:
        from collections import Counter
        tops = Counter(r[1] for r in radios)
        target_top, count = tops.most_common(1)[0]
        same_row = sorted([r for r in radios if r[1] == target_top],
                           key=lambda r: r[2])
        if len(same_row) >= 6:
            _radio_hwnd = same_row[0][0]
            _post_click_to_control(_radio_hwnd)
            time.sleep(0.08)
            # [2026-07-26 審查] 開迴路動作要回讀。原本直接 log「已勾 0 radio」——
            # 那是【推斷】:PostMessage 送出去 ≠ radio 真的被選取(Delphi 的
            # TGroupButton 在 disabled/尚未 paint 完時吃掉訊息是常見的)。
            # 用 BM_GETCHECK 回讀;沒選到就照實說,別讓 log 顯示成功。
            try:
                _checked = _send_message_timeout(_radio_hwnd, 0x00F0, 0, 0)  # BM_GETCHECK
            except Exception:
                _checked = 0
            if _checked:
                radio_ok = True
                logging.info("[%s]   已勾 0 radio (hwnd=%s,回讀確認)",
                             label, _radio_hwnd)
            else:
                logging.warning(
                    "[%s]   0 radio 送出點擊後回讀【未選取】(hwnd=%s)—— 仍會點「處理」"
                    "讓流程不卡住,但本 handler 回報未完成(疼痛指數可能沒設定)",
                    label, _radio_hwnd)
        else:
            logging.warning("[%s]   量表 row 只 %d 個 radios，跳過勾選",
                              label, len(same_row))
    check_stop()

    if not radio_ok:
        # [2026-07-26 外審 R6] 沒確認勾到 0 分就【不要點「處理」】。
        # 上一版仍然點下去,結果 popup 關閉 → watcher 的
        # `if ok or not popup_still_open` 照樣標記 handled → 永遠不會重試,
        # 疼痛指數就這樣沒被設定。不點的話 popup 留著:watcher 會重試(最多 3 次),
        # 都失敗時 popup 仍開著,醫師看得到、可以手動處理 —— 這比靜默送出好。
        logging.warning("[%s]   未確認勾到 0 分 → 不點「處理」,保留 popup 交由重試/醫師處理",
                        label)
        return False
    if _click_button_normalized_text(hwnd, "處理"):
        logging.info("[%s]   已點 處理", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 處理 button", label)
    return False


def _f11_handle_appt(hwnd: int, label: str = "") -> bool:
    """診間預約掛號 popup：直接點「處理」(不勾任何項)。"""
    logging.info("[%s] 預約掛號 popup hwnd=%s → 處理", label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "處理"):
        logging.info("[%s]   已點 處理", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 處理 button", label)
    return False


class _ScrollInfo(ctypes.Structure):
    """SCROLLINFO 結構 (給 GetScrollInfo 用，跨 process 安全)。"""
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("fMask", ctypes.c_uint),
        ("nMin", ctypes.c_int),
        ("nMax", ctypes.c_int),
        ("nPage", ctypes.c_uint),
        ("nPos", ctypes.c_int),
        ("nTrackPos", ctypes.c_int),
    ]


def _grid_has_rows(grid_hwnd: int) -> bool:
    """用 GetScrollInfo(SB_VERT) 推斷 TXStringGrid 是否有資料列。
    有 scroll range > 1 → 多列；否則可能空或只 1 列。"""
    try:
        si = _ScrollInfo()
        si.cbSize = ctypes.sizeof(si)
        si.fMask = 0x07  # SIF_RANGE | SIF_PAGE | SIF_POS
        SB_VERT = 1
        if ctypes.windll.user32.GetScrollInfo(grid_hwnd, SB_VERT,
                                                ctypes.byref(si)):
            return (si.nMax - si.nMin) > 1
    except Exception:
        logging.debug("[grid] GetScrollInfo 失敗", exc_info=True)
    return False


def _f11_detect_allergy_state(hwnd: int, label: str = "") -> str:
    """判別 TFrmAllergyM01 popup 是 state A 還是 state B。

    state A：病人有過敏記錄 → 該按「回」(dismiss)
    state B：病人無過敏記錄、下方 4 個 radio 顯示 → 該按 radio + 處理

    判別策略：
      1. 找「藥物過敏訊息不確定」TRadioButton
      2. 若 IsWindowVisible+IsWindowEnabled → 表示「過敏訊息不確定」tab 是當前
         active tab，是 state B
      3. 若同時 TXStringGrid 有多列 scroll → state A (即使 radio 在某個 tab，但
         grid 有資料優先按回)
      4. 偵測失敗或不確定 → fallback state A (安全，不會誤改病歷)
    """
    radios = _find_descendants_by_exact_text(
        hwnd, "TRadioButton", "藥物過敏訊息不確定")
    visible_radio = 0
    for rh, _, _ in radios:
        try:
            if (ctypes.windll.user32.IsWindowVisible(rh)
                    and ctypes.windll.user32.IsWindowEnabled(rh)):
                visible_radio = rh
                break
        except Exception:
            continue

    # 查 TXStringGrid 有沒有多筆資料
    grid_has_data = False
    try:
        grids = _enum_class_in_window(hwnd, "TXStringGrid")
        for gh, _, _ in grids:
            if _grid_has_rows(gh):
                grid_has_data = True
                break
    except Exception:
        logging.debug("[%s] grid 偵測失敗", label, exc_info=True)

    logging.info(
        "[%s] 過敏 popup 狀態偵測：visible_radio=%s, grid_has_data=%s",
        label, visible_radio, grid_has_data)

    if visible_radio and not grid_has_data:
        return "B"  # 有可見 radio 且 grid 沒多筆 → 無過敏案例
    return "A"  # 否則保守處理


def _f11_handle_allergy_m01(hwnd: int, label: str = "") -> bool:
    """過敏記錄維護-醫師端 popup：依狀態決定行為。

    state A (有過敏記錄)：點「回」dismiss，不動病歷
    state B (無過敏記錄)：勾「藥物過敏訊息不確定」+ 點「處理」
    """
    logging.info("[%s] 過敏記錄維護 popup hwnd=%s", label, hwnd)
    time.sleep(0.15)
    check_stop()

    state = _f11_detect_allergy_state(hwnd, label=label)

    if state == "B":
        logging.info("[%s]   state=B → 勾「藥物過敏訊息不確定」+ 點「處理」", label)
        radios = _find_descendants_by_exact_text(
            hwnd, "TRadioButton", "藥物過敏訊息不確定")
        target_radio = 0
        for rh, _, _ in radios:
            try:
                if (ctypes.windll.user32.IsWindowVisible(rh)
                        and ctypes.windll.user32.IsWindowEnabled(rh)):
                    target_radio = rh
                    break
            except Exception:
                continue
        if not target_radio:
            logging.warning("[%s]   找不到可點的 radio，fallback 點「回」", label)
        else:
            _post_click_to_control(target_radio)
            logging.info("[%s]   已勾 radio (hwnd=%s)", label, target_radio)
            time.sleep(0.12)
            check_stop()
            if _click_button_normalized_text(hwnd, "處理"):
                logging.info("[%s]   已點 處理", label)
                _wait_window_closed(hwnd, timeout=5)
                return True
            logging.warning("[%s]   找不到 處理 button，fallback 點「回」", label)

    # state A 或 state B fallback → 點「回」(安全 dismiss，不改病歷)
    # [2026-05-22 v31] 加 retry — 實測 user 報告 popup 開啟後第一次 PostMessage
    # WM_LBUTTONDOWN 偶爾沒生效 (可能 Delphi OnShow 還在跑、button 還沒 enable)，
    # 第二次按 F11 才work。Handler 內 retry 一次 → 不必 user 手動 F11 第二次。
    logging.info("[%s]   state=A → 點「回」dismiss", label)
    for attempt in range(2):
        if _click_button_normalized_text(hwnd, "回"):
            logging.info("[%s]   已點 回 (attempt %d)", label, attempt + 1)
            if _wait_window_closed(hwnd, timeout=2.5):
                return True
            logging.warning("[%s]   點 回 後 popup 未關 (attempt %d/2)",
                              label, attempt + 1)
        else:
            logging.warning("[%s]   找不到 回 button (attempt %d/2)",
                              label, attempt + 1)
        # 第一次失敗：給 popup 多點時間 settle 後再 retry
        if attempt == 0:
            time.sleep(0.3)
            check_stop()
    logging.warning("[%s]   點 回 retry 2 次仍失敗 — popup 可能卡住", label)
    return False


def _f11_handle_allergy_b(hwnd: int, label: str = "") -> bool:
    """藥物過敏記錄 popup：點「完成」(實際 text 是「完  成」)。"""
    logging.info("[%s] 藥物過敏記錄 popup hwnd=%s → 完成", label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "完成"):
        logging.info("[%s]   已點 完成", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 完成 button", label)
    return False


def _f11_handle_ask_dlg(hwnd: int, label: str = "") -> bool:
    """健保藥費/品項管控目標確認 popup：點「確認」。"""
    logging.info("[%s] 健保藥費確認 popup hwnd=%s → 確認", label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "確認"):
        logging.info("[%s]   已點 確認", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 確認 button", label)
    return False


def _f11_handle_breast_screening(hwnd: int, label: str = "") -> bool:
    """乳房篩檢訊息 popup (class=TfAskDlg, title 含 '乳房篩檢')：點「自訴未懷孕」。

    安全考量：TfAskDlg 是通用 ask-dialog class，watcher 已用 title_kw='乳房篩檢'
    精確過濾，這裡 handler 再確認一次「自訴未懷孕」TButton 存在才點，避免誤觸。
    """
    logging.info("[%s] 乳房篩檢 popup hwnd=%s → 自訴未懷孕", label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "自訴未懷孕"):
        logging.info("[%s]   已點 自訴未懷孕", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 自訴未懷孕 button", label)
    return False


def _f11_handle_oral_screening(hwnd: int, label: str = "") -> bool:
    """口腔黏膜篩檢提示 popup (class=TfAskDlg, title 含 '口腔黏膜篩檢')：
    點「暫不需要」(皮膚科病人不需要做口腔篩檢)。

    [2026-05-25] snapshot_20260525_090405 證實 popup 結構：
      - class=TfAskDlg, title=口腔黏膜篩檢提示
      - 2 個 TButton: 「執行」/「暫不需要」
    跟 _f11_handle_breast_screening 共用 class，靠 watcher 的 title_kw 過濾分流。
    這裡 handler 再驗證「暫不需要」button 存在才點，避免誤觸其他 TfAskDlg。
    """
    logging.info("[%s] 口腔黏膜篩檢 popup hwnd=%s → 暫不需要", label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "暫不需要"):
        logging.info("[%s]   已點 暫不需要", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 暫不需要 button", label)
    return False


def _f11_handle_history_ditto_confirm(hwnd: int, label: str = "") -> bool:
    """門診病史徵候確認事項 popup (class=TfAskDlg, title 含 '門診病史徵候確認')：
    點「本次看診不修改」(Ditto 病歷異動超過 10% 提醒，皮膚科 F11 跳過修改)。

    [2026-05-26] snapshot_20260526_101708 證實 popup 結構：
      - class=TfAskDlg, title=門診病史徵候確認事項
      - 2 個 TButton: 「回主畫面」/「本次看診不修改」
      - 內容: 「病委會決議 Ditto 資料後病歷，需異動超過 10%，目前尚需異動 N 個字」
    跟其他 TfAskDlg handlers 共用 class，靠 watcher 的 title_kw 過濾分流。
    """
    logging.info("[%s] 門診病史徵候確認 popup hwnd=%s → 本次看診不修改",
                 label, hwnd)
    time.sleep(0.15)
    check_stop()
    if _click_button_normalized_text(hwnd, "本次看診不修改"):
        logging.info("[%s]   已點 本次看診不修改", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   找不到 本次看診不修改 button", label)
    return False


def _f11_handle_primary_care_refer(hwnd: int, label: str = "") -> bool:
    """健保初級照護轉診訊息 (class=TfChkSpecList)：
    勾「99.本院療程尚未結束，本次不轉院」TGroupButton → 點「確認」TButton。

    [2026-05-22 v32] 加 readiness poll + retry — 實測 popup 開後 radio 不一定
    立刻 Enabled，硬 sleep 0.12s 偶爾不夠 → 找不到 target_radio → handler 失敗
    → user 看到 popup 沒被處理。修法：poll 等 radio Enabled (up to 1.5s)
    + click 失敗 retry 一次。
    """
    logging.info("[%s] 健保初級照護轉診 popup hwnd=%s → 勾 99.本院療程尚未結束 + 確認",
                  label, hwnd)

    # Poll 等 radio 變 Enabled (Delphi popup OnShow 後可能還在 init)
    target_radio = 0
    ready_deadline = time.time() + 1.5
    while time.time() < ready_deadline:
        radios = _find_descendants_by_exact_text(
            hwnd, "TGroupButton", "99.本院療程尚未結束，本次不轉院")
        for rh, _, _ in radios:
            try:
                if (ctypes.windll.user32.IsWindowVisible(rh)
                        and ctypes.windll.user32.IsWindowEnabled(rh)):
                    target_radio = rh
                    break
            except Exception:
                continue
        if target_radio:
            break
        time.sleep(0.05)
        check_stop()

    if not target_radio:
        logging.warning("[%s]   1.5s 內找不到可點的 99.本院療程尚未結束 radio", label)
        return False

    # Try radio click + 確認 click, retry once if popup didn't close
    for attempt in range(2):
        _post_click_to_control(target_radio)
        logging.info("[%s]   已勾 radio (hwnd=%s, attempt %d)",
                      label, target_radio, attempt + 1)
        time.sleep(0.12)
        check_stop()

        if _click_button_normalized_text(hwnd, "確認"):
            logging.info("[%s]   已點 確認 (attempt %d)", label, attempt + 1)
            if _wait_window_closed(hwnd, timeout=3):
                return True
            logging.warning("[%s]   點 確認 後 popup 未關 (attempt %d/2)",
                              label, attempt + 1)
        else:
            logging.warning("[%s]   找不到 確認 button (attempt %d/2)",
                              label, attempt + 1)
        if attempt == 0:
            time.sleep(0.3)
            check_stop()
    logging.warning("[%s]   retry 2 次仍失敗", label)
    return False


# [2026-06-29] 轉診視窗『本次門診預掛紀錄』TXStringGrid 是 owner-drawn,UIA/MSAA/Win32 都讀不到
# 內容(user 探測 _referral_uia_probe 確認:無 Grid pattern、0 個有文字、accChildCount=0)。改用
# 畫面取樣:表頭以下的資料列區若出現『深色文字』(資料列的黑字)→ 有預約列。門檻給寬(空表幾乎 0 個
# 內容像素,有列則數十~數百);log 印出實測 content 值方便在實機微調這兩個常數。
# 表格用既有的 _find_first_descendant_by_class(定義在後方 ~line 3870,EnumChildWindows 第一個)找;
# 轉診視窗內只有一個 TXStringGrid(探測確認),故「第一個」即預掛紀錄表格,不另重複定義。
_APPT_GRID_HEADER_SKIP_PX = 24   # 跳過表頭(欄位標題)那一列再取樣
_APPT_GRID_CONTENT_MIN = 12      # 內容像素 >= 此值 → 視為「有預約列」


def _referral_grid_has_appointments(dialog_hwnd: int, label: str = "") -> bool:
    """轉診視窗的『本次門診預掛紀錄』(TXStringGrid)有沒有預約列。owner-drawn 讀不到內容,改用畫面
    取樣表頭以下的資料列區:有足夠『深色文字』(資料列黑字)→ True。任何失敗一律回 False → 保守走『轉回
    原診所』(等同本功能加入前的既有行為,不會更糟)。"""
    try:
        grid = _find_first_descendant_by_class(dialog_hwnd, "TXStringGrid")
        if not grid:
            logging.info("[%s] 轉診:找不到預掛表格,當作沒預約", label)
            return False
        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(grid, ctypes.byref(r)):
            return False
        left, data_top = r.left, r.top + _APPT_GRID_HEADER_SKIP_PX
        w, h = r.right - r.left, r.bottom - data_top
        if w < 20 or h < 8:
            return False
        # [H5 2026-07-09] F11 全程掛 ForegroundProtector,使用者切到 Chrome 時本轉診視窗在背景
        # 被處理;pyautogui 抓的是【螢幕最上層】像素 → 若被 Chrome 等視窗遮住,會抓到網頁的深色
        # 文字 → 誤判「有預約」→ 誤勾本科門診、漏印轉回單(高風險方向)。取樣前用 WindowFromPoint
        # 驗證表格中心垂直線三點都仍屬於本視窗;有任一被遮 → 保守當沒預約(轉回原診所),不亂取樣。
        cx = left + w // 2
        probe_ys = (data_top + 3, data_top + h // 2, data_top + h - 3)
        if not all(_screen_point_in_window(dialog_hwnd, cx, py) for py in probe_ys):
            logging.warning("[%s] 轉診:預掛表格被遮住/不在最上層 → 保守當沒預約(轉回原診所)",
                            label)
            return False
        pag = getattr(hotkey_modules, "pyautogui", None)
        if pag is None:
            logging.warning("[%s] 轉診:pyautogui 未就緒,保守當沒預約", label)
            return False
        img = pag.screenshot(region=(left, data_top, w, h))
        px = img.load()
        iw, ih = img.size
        content = 0
        for y in range(0, ih, 3):
            for x in range(0, iw, 5):
                p = px[x, y]
                rr, gg, bb = p[0], p[1], p[2]
                # [Codex] 只數【深色文字】像素;【不】把藍色選取列當內容 —— 否則空表若仍畫出空白選取
                # 帶,會誤判成有預約 → 誤選本科門診、漏印轉回單(高風險方向)。空表幾乎 0 個深色像素。
                # 代價:被選取那一列若是白字藍底會數不到,但其餘列的深色文字仍足以判定有預約。
                if rr < 110 and gg < 110 and bb < 110:
                    content += 1
        has = content >= _APPT_GRID_CONTENT_MIN
        logging.info("[%s] 轉診:預掛表格內容取樣 content=%s(門檻 %s)→ %s",
                     label, content, _APPT_GRID_CONTENT_MIN,
                     "有預約→本科門診" if has else "沒預約→轉回原診所")
        return has
    except Exception:
        logging.exception("[%s] 轉診:偵測預掛表格例外,保守當沒預約", label)
        return False


def _f11_first_visible_enabled(parent_hwnd: int, target_class: str,
                               target_text: str) -> int:
    """回第一個 class+exact-text 且【可見+enabled】的子孫 hwnd;沒有回 0。
    用 IsWindowVisible gate 過濾 Delphi 隱藏分頁(TTabSheet)上的同名控件。"""
    for h, _, _ in _find_descendants_by_exact_text(parent_hwnd, target_class, target_text):
        try:
            if (ctypes.windll.user32.IsWindowVisible(h)
                    and ctypes.windll.user32.IsWindowEnabled(h)):
                return h
        except Exception:
            continue
    return 0


def _f11_handle_transfer_msg(hwnd: int, label: str = "") -> bool:
    """病人轉診提示畫面 popup (class=TFTunMsg)。[2026-06-29] 依『本次門診預掛紀錄』有無預約決定動向:
      有預約(病人要回本科)→ 勾「本科門診進一步追蹤治療」→ 點「處理/離開」→ 視窗直接關(無 state B);
      沒預約 → 維持原本:勾「轉回原診所繼續治療」→ 點「處理/離開」→ state B 點「印轉回單後離開」。
    預掛表格是 owner-drawn(UIA/MSAA 讀不到),用畫面取樣判斷(_referral_grid_has_appointments);
    偵測失敗一律當『沒預約』走轉回原診所(保守,等同本分支加入前的行為)。
    """
    logging.info("[%s] 轉診提示 popup hwnd=%s", label, hwnd)
    time.sleep(0.12)
    check_stop()

    # [2026-06-30][Codex] 復原:watcher 重進來時,視窗可能已停在『部分負擔提示』分頁(TabSheet6)。
    # 特徵 = 有【可見】的「離開」鈕,且【沒有】可見的「處理/離開」鈕與動向 radio(動向頁的控件都被
    # 切到背景隱藏了)。此時直接按「離開」收尾,讓重試能從這頁恢復,不會掉進『沒預約→轉回原診所』而卡死。
    # 用強門檻(同時要求離開可見+處理離開/radio 都不可見)避免在動向頁誤觸,不新增誤點面。
    if (not _f11_first_visible_enabled(hwnd, "TButton", "處理/離開")
            and not _f11_first_visible_enabled(hwnd, "TGroupButton", "本科門診進一步追蹤治療")
            and not _f11_first_visible_enabled(hwnd, "TGroupButton", "轉回原診所繼續治療")):
        leave_only = _f11_first_visible_enabled(hwnd, "TButton", "離開")
        if leave_only:
            clicked = _post_click_to_control(leave_only)
            logging.info("[%s] 轉診:停在部分負擔提示頁 → 按「離開」(hwnd=%s, sent=%s)",
                         label, leave_only, clicked)
            return _wait_window_closed(hwnd, timeout=5)

    # [2026-06-29] 有預約 → 本科門診進一步追蹤治療(選 + 處理/離開,視窗直接關,無 state B)。
    if _referral_grid_has_appointments(hwnd, label):
        appt_radios = _find_descendants_by_exact_text(
            hwnd, "TGroupButton", "本科門診進一步追蹤治療")
        appt_target = 0
        for rh, _, _ in appt_radios:
            try:
                if (ctypes.windll.user32.IsWindowVisible(rh)
                        and ctypes.windll.user32.IsWindowEnabled(rh)):
                    appt_target = rh
                    break
            except Exception:
                continue
        if appt_target:
            _post_click_to_control(appt_target)
            logging.info("[%s]   有預約 → 已勾「本科門診進一步追蹤治療」", label)
            time.sleep(0.12)
            check_stop()
            if _click_button_normalized_text(hwnd, "處理/離開"):
                # [Codex] 成功條件 = 視窗真的關閉;沒關回 False 讓 watcher 重試,別誤標 handled。
                # [2026-06-30] 處理/離開 後有兩種結果,同一迴圈擇先處理:
                #   ① 視窗直接關(非轉診-in 病人)→ 完成;
                #   ② 轉診-in 病人會切到『部分負擔提示』分頁(TFTunMsg 內 TPageControl 的
                #      TabSheet6,只剩一顆「離開」鈕)→ 需再按「離開」才會關(= user 回報的
                #      「點了本科門診後還是跳出要按離開的畫面」)。只在「離開」鈕真的【可見】
                #      (分頁已切過去)時才點,避免誤點到隱藏分頁上的鈕。
                # 實測:會關就會在 ~1s 內關、部分負擔頁也會在 ~1s 內跳出 → 窗口給 2s(含餘裕)就夠,
                # 不用等 6s。真有更慢的情況,handler 最上面的『部分負擔頁復原』會在 watcher 重進來時兜底。
                end_t = time.time() + 2
                while time.time() < end_t:
                    check_stop()
                    if not ctypes.windll.user32.IsWindow(hwnd):
                        logging.info("[%s]   本科門診:已點處理/離開、視窗已關", label)
                        return True
                    leave_btn = _f11_first_visible_enabled(hwnd, "TButton", "離開")
                    if leave_btn:
                        clicked = _post_click_to_control(leave_btn)
                        logging.info("[%s]   本科門診:部分負擔提示頁按「離開」(hwnd=%s, sent=%s)",
                                     label, leave_btn, clicked)
                        if _wait_window_closed(hwnd, timeout=5):
                            logging.info("[%s]   本科門診:離開後視窗已關", label)
                            return True
                        logging.warning("[%s]   本科門診:按了離開但視窗未關 → 交 watcher 重試", label)
                        return False
                    time.sleep(0.15)
                logging.warning("[%s]   本科門診:處理/離開後 2s 內視窗未關、也沒出現「離開」鈕 "
                                "→ 交 watcher 重試(最上面復原會兜底)", label)
                return False
            logging.warning("[%s]   本科門診路徑:找不到「處理/離開」", label)
            return False
        # [Codex] 已判定有預約但定位不到「本科門診」radio = 矛盾狀態;【不】退回去點轉回原診所
        # (會選錯動向、誤印轉回單)。回 False 讓 watcher 重試;真的一直找不到就交醫師手動。
        logging.warning("[%s]   有預約但找不到「本科門診」radio → 停手交人工(不誤走轉回原診所)", label)
        return False

    # Step A: 如果還在 state A，勾 radio + 點 處理/離開
    radios = _find_descendants_by_exact_text(
        hwnd, "TGroupButton", "轉回原診所繼續治療")
    visible_radio = 0
    for rh, _, _ in radios:
        try:
            if (ctypes.windll.user32.IsWindowVisible(rh)
                    and ctypes.windll.user32.IsWindowEnabled(rh)):
                visible_radio = rh
                break
        except Exception:
            continue

    if visible_radio:
        _post_click_to_control(visible_radio)
        logging.info("[%s]   state A: 已勾「轉回原診所繼續治療」radio", label)
        time.sleep(0.12)
        check_stop()
        if _click_button_normalized_text(hwnd, "處理/離開"):
            logging.info("[%s]   state A: 已點「處理/離開」", label)
        else:
            logging.warning("[%s]   state A: 找不到「處理/離開」", label)
            return False
        # 等 state B 出現 (印轉回單 button 可見)
        time.sleep(0.2)
        check_stop()

    # Step B：找「印轉回單後離開」(可見+enabled) 並點。
    # 即使 state A 跳過 (popup 一開始就是 state B)，這邊也會正常處理。
    end_t = time.time() + 6
    while time.time() < end_t:
        check_stop()
        btns = _find_descendants_by_exact_text(
            hwnd, "TButton", "印轉回單後離開")
        target = 0
        for bh, _, _ in btns:
            try:
                if (ctypes.windll.user32.IsWindowVisible(bh)
                        and ctypes.windll.user32.IsWindowEnabled(bh)):
                    target = bh
                    break
            except Exception:
                continue
        if target:
            _post_click_to_control(target)
            logging.info("[%s]   state B: 已點「印轉回單後離開」(hwnd=%s)",
                          label, target)
            _wait_window_closed(hwnd, timeout=5)
            return True
        time.sleep(0.15)

    logging.warning("[%s]   等不到 state B「印轉回單後離開」(6s)", label)
    return False


def _f11_handle_message_ok(hwnd: int, label: str = "") -> bool:
    """西醫門診系統 OK 對話框 (class=TMessageForm, title 含 '西醫門診系統')：點 OK。

    例：「請確認IC卡必須插好!! 在讀卡機橙色燈停止閃爍後再按【OK】，寫入 IC 卡
    預防保健註記!!」這類 routine 提示。

    TMessageForm 是 Delphi 通用 message box class，超多東西用它。watcher 用
    title_kw='西醫門診系統' 過濾；這裡 handler 再驗：必須剛好只有 1 個 TButton
    且 text='OK' (避免誤觸 Yes/No / OK/Cancel 型對話框)。
    """
    logging.info("[%s] 西醫門診系統 message popup hwnd=%s", label, hwnd)
    time.sleep(0.15)
    check_stop()
    # 安全檢查：必須有「OK」button 且只有這一顆 button (避免誤觸選項型對話框)
    ok_btns = _find_descendants_by_exact_text(hwnd, "TButton", "OK")
    if not ok_btns:
        logging.info("[%s]   沒「OK」button，跳過 (不是 routine 提示)", label)
        return False
    all_btns = _enum_class_in_window(hwnd, "TButton")
    if len(all_btns) != 1:
        logging.info("[%s]   有 %d 顆 TButton (非單 OK)，跳過避免誤觸",
                      label, len(all_btns))
        return False
    if _click_button_normalized_text(hwnd, "OK"):
        logging.info("[%s]   已點 OK", label)
        _wait_window_closed(hwnd, timeout=5)
        return True
    logging.warning("[%s]   點 OK 失敗", label)
    return False


# (class_name, title_kw, handler_fn) — 順序不重要 (任意順序輪詢)
# title_kw='' 表示任何 title 都 match (純靠 class 即可唯一識別)；
# title_kw 非空 表示 class 是通用的，必須加 title 過濾
_F11_POPUP_HANDLERS = [
    ("TFOpdMsg1",       "",              _f11_handle_pain),
    ("TFrmAllergyM01",  "",              _f11_handle_allergy_m01),
    ("TFAllergyB",      "",              _f11_handle_allergy_b),
    ("TfAskDlg2",       "",              _f11_handle_ask_dlg),
    ("TFOPDPreg",       "",              _f11_handle_appt),
    ("TfAskDlg",        "乳房篩檢",       _f11_handle_breast_screening),
    ("TfAskDlg",        "口腔黏膜篩檢",    _f11_handle_oral_screening),
    ("TfAskDlg",        "門診病史徵候確認", _f11_handle_history_ditto_confirm),
    ("TMessageForm",    "西醫門診系統",   _f11_handle_message_ok),
    ("TFTunMsg",        "病人轉診",       _f11_handle_transfer_msg),
    ("TfChkSpecList",   "健保初級照護",   _f11_handle_primary_care_refer),
]


def _popup_identity(hwnd: int) -> tuple:
    """[M3/codex 2026-07-09] 輕量視窗『身分』:(標題文字, 直系子視窗數)。同 class 但【不同實例】
    (內容不同,如 chained Delphi dialog 換了一個)時身分會不同 —— 用來偵測某 hwnd 被同 class 的
    新 popup 重用(此時身分變了 → 應重新處理,不可沿用舊 handled 記錄而跳過)。handler 只是按鈕
    click,同一實例的標題/子視窗數穩定 → 身分不變 → 正確視為已處理、不重複動作。"""
    try:
        txt = _get_window_text(hwnd)
    except Exception:
        txt = ""
    try:
        cnt = len(_enum_direct_children(hwnd))
    except Exception:
        cnt = -1
    return (txt, cnt)


def _f11_popup_watcher(label: str = "F11",
                        total_timeout: float = 60.0) -> int:
    """輪詢已知 popup → 依現身順序執行對應 handler。

    退出條件 (任一即退出)：
      1. F12 中止 (check_stop 拋例外)
      2. 病患選擇畫面 TFOpdselpt 變成 foreground (整個 checkout 流程完成)
      3. total_timeout 60s 安全上限到期

    [2026-05-22 v35] 移除 idle timeout — user 報告若任一 popup 卡住、user 手動
      點掉之後 watcher 已 idle out 退出，後續 popup 不會繼續按。改成持續輪詢
      直到回到病患清單 / F12 / 60s 安全上限。

    回傳：處理過的 popup 數量
    """
    start = time.time()
    # [M3 2026-07-09 + codex] key=(hwnd, class),value=該實例的 _popup_identity(標題+子視窗數)。
    # 裸 hwnd 會被系統回收重用 —— 舊 popup 關閉後同 class 新 popup 撿到同一 hwnd 會被誤判
    # already-handled 而永久跳過。三重保險:(1)key 加 class;(2)迴圈內以 IsWindow prune 掉已消失項;
    # (3)value 存視窗身分,同 hwnd+class 但身分不同(內容變了=新實例)即重新處理。
    handled: dict = {}       # (hwnd, class) → 已處理該實例的身分
    # 每個 (hwnd, class) 的 retry 次數 — handler 回 False 但 popup 還在 (race 沒按到 /
    # radio 還沒 enable) 時給最多 3 次機會，超過放棄不卡
    retry_counter: dict = {}
    handled_count = 0
    last_progress_log = time.time()
    # [perf r5] _scan_unknown_popups 走全域 EnumWindows + Python callback(遍歷所有
    # top-level window，~5-15ms/次)，純診斷用(只印 unknown-popup WARNING，不參與實際
    # popup 處理)。原本每輪(0.3-0.4s)都跑，整趟 F11 燒掉數百次。改成 ≥2s 才掃一次：
    # 診斷足夠(unknown popup 不會 200ms 內生滅、且 seen dict 去重)，省下無謂 CPU。
    # 實際 popup 偵測(下方 FindWindowExW 迴圈)不受影響，零正確性風險。
    UNKNOWN_SCAN_INTERVAL = 2.0
    last_unknown_scan = 0.0
    # [2026-05-22 v41] 未知 popup 偵測 — 列出所有 visible top-level windows
    # 跟已知 9 個 class 比對，找出我們不認識的視窗 (這是 user 報「F11 卡死」
    # 但 watcher 0 個 popup 的根因 — 真的有 popup，只是我們不知道它的 class)。
    known_classes = {c for c, _, _ in _F11_POPUP_HANDLERS}
    known_classes.update({
        "TFopdmain", "TFOpdselpt",  # 主程式 + 病患選擇
        "Button", "Static", "Edit", "msctls_statusbar32",  # Windows 標準
        "Shell_TrayWnd", "Progman", "WorkerW",  # Windows shell
        "MSCTFIME UI", "IME", "Default IME",  # IME
        "tooltips_class32", "TToolBar95",  # tooltips/toolbar
        # [2026-05-25 v14] 補白名單 — user log 顯示每次 F11 都把這些印成
        # WARNING unknown popup 把真正問題淹沒。實測都不會擋 F11：
        "TFormMain",                  # 主程式另一個 Form (不是 TFopdmain)
        "Tformupdate", "Tformm1100s", # 主程式更新/診間切換 form
        "TkTopLevel",                 # 我們自己 Tk UI (主程式視窗)
        "Chrome_WidgetWin_1",         # Chrome window (背景開的)
        "ApplicationFrameWindow",     # Windows UWP frame
        "Windows.UI.Core.CoreWindow", # Windows UWP core
        "TfGaugeAPI_SimpleProgress",  # 醫院 app 進度條 (F11 流程中會閃出)
        "TfIspTakMark",               # 醫院 app 簽核相關 (F11 流程內視窗)
    })
    unknown_seen: dict = {}  # hwnd → (class, title, first_seen_ts)

    while time.time() - start < total_timeout:
        check_stop()
        # [快結束信號] 病患選擇畫面 (TFOpdselpt) 變成 foreground →
        # 整個 patient checkout 流程已完成，可以提早結束 watcher。
        try:
            fg = ctypes.windll.user32.GetForegroundWindow()
            if fg:
                fg_cls_buf = ctypes.create_unicode_buffer(64)
                ctypes.windll.user32.GetClassNameW(fg, fg_cls_buf, 64)
                if fg_cls_buf.value == "TFOpdselpt":
                    if unknown_seen:
                        logging.warning(
                            "[%s] 未知 popup 統計 (F11 期間觀察到 %d 個 unknown "
                            "視窗 — 若有 popup 卡住沒處理可能就是這些):",
                            label, len(unknown_seen))
                        for h, (c, t, _) in unknown_seen.items():
                            logging.warning(
                                "[%s]   unknown hwnd=%s class='%s' title='%s'",
                                label, h, c, t[:60])
                    logging.info(
                        "[%s] 偵測到病患選擇畫面 (TFOpdselpt) 為前景 → "
                        "F11 流程完成，watcher 結束 (處理 %d 個 popup)",
                        label, handled_count)
                    return handled_count
        except Exception:
            pass

        # [v41] 偵測 unknown popup — 列舉所有 visible top-level windows([perf r5] 節流 ≥2s)
        _now = time.time()
        if _now - last_unknown_scan >= UNKNOWN_SCAN_INTERVAL:
            last_unknown_scan = _now
            try:
                _scan_unknown_popups(known_classes, unknown_seen, label)
            except Exception:
                logging.debug("[%s] unknown popup scan 例外", label, exc_info=True)

        # [M3] 清掉 hwnd 已被系統回收(IsWindow=False)的 handled/retry 項,避免重用的 hwnd 被
        # 永久跳過。與下方 (hwnd, class) key 雙保險。
        try:
            _dead = [k for k in handled
                     if not ctypes.windll.user32.IsWindow(k[0])]
            for _k in _dead:
                handled.pop(_k, None)
                retry_counter.pop(_k, None)
        except Exception:
            pass

        found_one = False
        for cls_name, title_kw, handler in _F11_POPUP_HANDLERS:
            hwnd = _find_window_by_class_title(cls_name, title_kw)
            key = (hwnd, cls_name)
            # 身分(標題+子視窗數)不同於上次處理 → 視為新實例(hwnd 被同 class 新 popup 重用),重處理。
            # [限制] 若新舊實例的 class/title/子視窗數全同且中間沒被 prune 觀察到關閉,身分無法區分 —— 這是
            # 對外部 owner-drawn Delphi 視窗做去重的先天限制(Win32 無穩定 per-instance id)。實際
            # _F11_POPUP_HANDLERS 各 popup 為【不同 class】,此殘留情境幾乎不會發生。
            ident = _popup_identity(hwnd) if hwnd else None
            if hwnd and handled.get(key) != ident:
                # [codex P2] retry 次數綁定 identity —— hwnd 被新實例重用(身分變)時歸零,讓新
                # popup 拿到完整重試次數,不會沿用舊實例殘留的計數而提早放棄。
                _rc = retry_counter.get(key)
                attempts = _rc[1] if (_rc and _rc[0] == ident) else 0
                # [2026-05-22 v40] 每 popup 處理前後打 timestamp，定位卡死
                t_handler_start = time.time()
                logging.info("[%s][timeline] 偵測到 popup %s hwnd=%s "
                              "(+%.1fs since F11 start)，呼叫 handler",
                              label, cls_name, hwnd,
                              time.time() - start)
                ok = False
                try:
                    ok = bool(handler(hwnd, label=label))
                except Exception:
                    logging.error("[%s] handler %s 例外", label, cls_name,
                                    exc_info=True)
                t_handler_end = time.time()
                logging.info("[%s][timeline] handler %s 完成 (ok=%s, 耗時 %.0fms)",
                              label, cls_name, ok,
                              (t_handler_end - t_handler_start) * 1000)
                # 若 handler 成功 OR popup 已關 (user 可能手動關了) OR 已試 3 次
                # → 標記 handled，不再 retry
                popup_still_open = bool(
                    ctypes.windll.user32.IsWindow(hwnd))
                if ok or not popup_still_open or attempts >= 2:
                    handled[key] = ident   # 記下已處理【這個實例】的身分
                    handled_count += 1
                    if not ok and not popup_still_open:
                        logging.info("[%s] %s popup 已關 (可能 user 手動)，"
                                       "標記 handled", label, cls_name)
                    elif ok and popup_still_open:
                        # [M3/codex 2026-07-09] 成功處理但 popup 尚未關 → 短暫等它關閉,讓該 hwnd
                        # 先釋放,縮小「同 class 的下一個 popup 立刻撿到同一 hwnd、下輪被誤判
                        # already-handled 而跳過」的視窗(chained Delphi dialog 常見)。最多 ~1.2s,
                        # 期間可 F12 中止;popup 通常按完很快就關,多半提早 break。
                        _close_deadline = time.time() + 1.2
                        while time.time() < _close_deadline:
                            if not ctypes.windll.user32.IsWindow(hwnd):
                                break
                            _sleep_interruptible(0.05)
                else:
                    retry_counter[key] = (ident, attempts + 1)   # [codex P2] 綁 identity
                    logging.warning(
                        "[%s] %s handler 回 False 且 popup 仍存在 → "
                        "第 %d 次後 retry", label, cls_name, attempts + 1)
                last_progress_log = time.time()
                found_one = True
                # [2026-05-22 v40] v39 的 0.8s 沒解決卡死 (卡死是醫院 app 自己
                # 處理 server roundtrip)，反而拖慢偵測。回到 0.3s — 給 app
                # 處理我們 click 跟可能下個 popup 開啟的時間，但不過度。
                _sleep_interruptible(0.3)
                break  # 從頭再掃一輪 (這次處理完可能觸發下個 popup)

        if not found_one:
            # 每 5s 印一次「仍在等」log 方便 debug
            if time.time() - last_progress_log >= 5.0:
                elapsed = time.time() - start
                logging.info(
                    "[%s] watcher 等候中... 已處理 %d 個 popup，"
                    "已執行 %.1fs (上限 %.0fs，F12 可中止)",
                    label, handled_count, elapsed, total_timeout)
                last_progress_log = time.time()
            # 沒 popup 時 0.4s polling — 體感即時 + 對 message pump 負擔輕
            _sleep_interruptible(0.4)

    logging.info("[%s] watcher 達總時限 %.0fs (處理 %d 個)",
                  label, total_timeout, handled_count)
    return handled_count


_menu_tree_dumped_once = False


def _dump_menu_tree(main_hwnd: int) -> None:
    """[diagnostic] 把主視窗 menu bar 各子選單項目(text + command id + ownerdraw)印到
    log。HIS 選單是 Delphi owner-drawn 時 GetMenuStringW 抓不到文字，需靠 id+位置對照。

    [perf r5] HIS「完成不印」選單是 owner-draw，_find_menu_command_id_by_text 每次都比不到
    文字 → 每次 F11 route A(照光病人)都 dump 整棵選單樹(~200 行)，是 automation_ui.log
    暴漲(4.4MB/session)的最大單一來源。fallback id(MENU_ID_FINISH_NO_PRINT,見 his_contract;1151020 起=278)
    已知且穩定，故每個 session 只 dump 一次供對照即可，之後跳過。若 HIS 改版選單結構變動,下次啟動
    的首次 F11 仍會重新 dump 一次。"""
    global _menu_tree_dumped_once
    if _menu_tree_dumped_once:
        return
    _menu_tree_dumped_once = True
    user32 = ctypes.windll.user32
    MF_BYPOSITION = 0x400
    MF_OWNERDRAW = 0x100
    try:
        hmenu = user32.GetMenu(main_hwnd)
        if not hmenu:
            logging.warning("[menu][dump] GetMenu 回 0 — 主視窗無 menu bar?")
            return
        top_n = user32.GetMenuItemCount(hmenu)
        logging.info("[menu][dump] menu bar 共 %d 個頂層項目 (hmenu=%s)", top_n, hmenu)
        for i in range(top_n):
            tbuf = ctypes.create_unicode_buffer(256)
            user32.GetMenuStringW(hmenu, i, tbuf, 256, MF_BYPOSITION)
            sub = user32.GetSubMenu(hmenu, i)
            logging.info("[menu][dump] top[%d] text=%r 有子選單=%s", i, tbuf.value, bool(sub))
            if not sub:
                continue
            for j in range(user32.GetMenuItemCount(sub)):
                sbuf = ctypes.create_unicode_buffer(256)
                slen = user32.GetMenuStringW(sub, j, sbuf, 256, MF_BYPOSITION)
                cid = int(user32.GetMenuItemID(sub, j))
                od = bool(int(user32.GetMenuState(sub, j, MF_BYPOSITION)) & MF_OWNERDRAW)
                logging.info("[menu][dump]    top[%d].sub[%d] id=%s ownerdraw=%s "
                             "textlen=%d text=%r", i, j, cid, od, slen, sbuf.value)
    except Exception:
        logging.debug("[menu][dump] 例外", exc_info=True)


def _find_menu_command_id_by_text(main_hwnd: int, target_text: str) -> int:
    """走主視窗 menu bar → 各子選單，找文字含 target_text 的項目，回其 WM_COMMAND id。

    [2026-06-04] 用 Win32 menu API 依「文字」動態解析(不寫死 id)，比 hardcode 穩。
    找不到回 0，並 dump 整個選單樹到 log(owner-draw menu 抓不到文字時靠這對照 id)。
    """
    user32 = ctypes.windll.user32
    target = target_text.replace(" ", "")
    MF_BYPOSITION = 0x400
    try:
        hmenu = user32.GetMenu(main_hwnd)
        if not hmenu:
            logging.warning("[menu] GetMenu 回 0 — 主視窗無 menu bar?")
            return 0
        for i in range(user32.GetMenuItemCount(hmenu)):
            submenu = user32.GetSubMenu(hmenu, i)
            if not submenu:
                continue
            for j in range(user32.GetMenuItemCount(submenu)):
                buf = ctypes.create_unicode_buffer(256)
                n = user32.GetMenuStringW(submenu, j, buf, 256, MF_BYPOSITION)
                if n <= 0:
                    continue
                txt = buf.value
                if target and target in txt.replace(" ", ""):
                    cmd_id = int(user32.GetMenuItemID(submenu, j))
                    if cmd_id not in (0, -1, 0xFFFFFFFF):
                        logging.info("[menu] 找到 '%s' → command id=%s",
                                     txt.strip(), cmd_id)
                        return cmd_id
        logging.warning("[menu] 選單中找不到含 '%s' 的項目 → dump 選單樹供對照",
                        target_text)
        _dump_menu_tree(main_hwnd)
        return 0
    except Exception:
        logging.debug("[menu] _find_menu_command_id_by_text 例外", exc_info=True)
        return 0


def _f11_normalize_course_value(raw_value: str) -> str:
    """[2026-08-01] 內容搬到 `cmuh_common.course_value.normalize_course_value`。

    只做正規化、不做把關 —— 卡號檢查那條路仍需要拿到正規化後的字串來比對 2/3。
    """
    return _normalize_course_value(raw_value)


def _f11_read_course_value(main_hwnd: int, label: str = "F11"):
    """讀療程欄 → `CourseReadResult`（★不含原值★）。

    ★[2026-08-01 外部 review P1-03] 原本回字串，而且會把原值寫進 log★
    三種完全不同的情況都回 `""`（找不到欄位／讀取例外／真的空白），呼叫端分不出
    「HIS 說沒有」與「我們沒讀到」；而 `logging.info("讀到療程=%r", ...)` 會把
    讀到的東西原封不動寫進 automation_ui.log —— 定位一漂到姓名欄，病人姓名就進了
    一個 5MB×3 輪替、沒有保存期限、常整包交給開發者除錯的檔案。

    ★臨床行為不變★（使用者定案 2026-08-01）：讀到無法辨識的內容仍照舊按
    「全部完成」，不擋不跳窗；只是改成記 violation ＋ 寄通知，而 log 只留長度。
    """
    try:
        course_hwnd = _find_療程_edit_hwnd(main_hwnd)
        if not course_hwnd:
            result = _CourseReadResult(_COURSE_NOT_FOUND)
        else:
            result = _classify_course_value(_read_tmemo_text(course_hwnd))
    except Exception:
        logging.debug("[%s] 讀療程欄失敗", label, exc_info=True)
        result = _CourseReadResult(_COURSE_READ_FAILED)
    # ★只印 describe()★ 它保證不含原值（見 course_value 模組）
    logging.info("[%s] %s，F11 走「%s」路徑", label, result.describe(),
                 "完成不印" if result.is_phototherapy_2_or_3 else "全部完成")
    if result.needs_attention:
        _f11_report_unreadable_course(result, main_hwnd, label)
    return result


def _f11_report_unreadable_course(result, main_hwnd: int, label: str) -> None:
    """療程欄讀不到／讀到怪東西 → 記帳本 + 寄【專屬】通知。★不改變按哪顆按鈕★

    這是「疑似定位漂移」最早的訊號：F11 照舊完成，但維護者當天就會知道。
    帳本與信件都只帶長度，不帶原值（帳本本來就明訂不存病人明文識別）。

    ★[2026-08-01 外審 P2] 不可以借用 mismatch 那條通知★
    `_LEDGER_MISMATCH` 會被 `_ledger_writer_loop` 路由到 `_notify_audit_mismatch`，
    而那封信的固定模板寫著「自動化寫入後回讀驗證不一致（該次寫入已依既有流程
    中止/警告醫師）」。用在這裡每一句都是假的：**沒有寫入、沒有回讀、沒有警告
    醫師，而且 F11 是刻意繼續走「全部完成」的**。收到那封信的人會照著去查一個
    根本不存在的寫入錯誤。改用 `_LEDGER_SKIPPED`（誠實：這一筆沒有動作可驗證）
    ＋下面自己的一封信。
    """
    try:
        _record_his_action(
            "his_field", f"{label} 療程讀值", main_hwnd=main_hwnd,
            value=_EvReason("course_unreadable",
                            length=result.observed_length),
            detail=_EvObserved(result.observed_length),
            outcome=_LEDGER_SKIPPED)
    except Exception:
        logging.debug("[%s] 療程讀值 violation 記錄失敗（不影響流程）", label,
                      exc_info=True)
    _notify_course_unreadable(label, result)


_COURSE_ALERTS = _AlertDeduper("f11-course-unreadable")


def _notify_course_unreadable(label: str, result) -> None:
    """療程欄讀不到的專屬通知。★措辭只講這條路真的發生的事★

    與 mismatch 通知的差別（也正是它必須自己一封的理由）：
      * 這裡【沒有】任何寫入，也沒有回讀比對 —— 問題在【讀取】階段；
      * F11 【不會因此中止】（使用者定案：不擋不跳窗）；
      * 醫師端【沒有】任何警告視窗。
    信裡只帶長度，不帶原值。同一個 label 同一天只寄一次。

    ★[2026-08-01 外審第 3 輪 P1] SMTP 一定要在背景緒★
    本函式是從熱鍵緒呼叫的。`_send_alert_email_via_smtp` 有 60 秒逾時＋重試＋退避，
    同步跑會把 F11【以及所有其他熱鍵】卡住將近三分鐘，而 F12 打不斷 socket 等待
    與退避 sleep。與 `_notify_audit_mismatch` 一致：同步佔去重、背景緒寄信與歸還。
    """
    key = f"{label}|{date.today().isoformat()}"
    # 先同步佔 inflight —— 否則兩次呼叫之間會各堆一條 60 秒逾時的寄信緒
    if not _COURSE_ALERTS.claim(key):
        return

    # ★措辭只講【已經確定】的事★（2026-08-01 外審第 3 輪 P2）
    #   這封信是在【讀值當下】寄的，那時完成動作還沒送出去 —— F12 可能剛被按下、
    #   「全部完成」按鈕可能找不到、click 也可能送失敗。原本寫「仍照常按了
    #   『全部完成』」是在陳述一件尚未發生、而且不一定會發生的事。
    #   改成描述【政策】（會照原路繼續，不因此中止），那才是這一刻確知的。
    snapshot = (f"狀況:{result.describe()}\n"
                f"電腦:{_machine_name_safe()}\n"
                f"時間:{datetime.now().isoformat(timespec='seconds')}\n")

    def _bg():
        sent_ok = False
        try:
            recipients = _developer_alert_recipients()
            if recipients:
                sent_ok = bool(_send_alert_email_via_smtp(
                    f"[皮膚科自動化] 療程欄讀值異常:{label}",
                    f"{label} 讀療程欄時拿到無法辨識的內容，"
                    f"這通常代表 HIS 改版或欄位位移（定位漂掉）。\n\n"
                    f"{snapshot}\n"
                    f"★{label} 不會因此中止★(依使用者定案:不擋、不跳窗，維持診間"
                    f"動線) —— 讀值異常時它會照原路走「全部完成」。\n"
                    f"醫師端沒有任何警告視窗。\n"
                    f"沒有任何值被寫入 HIS，也沒有做回讀比對 —— "
                    f"問題發生在【讀取】階段。\n"
                    f"(這封信是在讀值當下寄出的:該次實際上有沒有送出完成動作，"
                    f"請查稽核帳本那一筆的 outcome。)\n\n"
                    f"請核對療程欄位置後於設定頁重新校正金絲雀。\n"
                    f"(讀到的內容不會被記錄在任何地方，只留長度:那可能是病人姓名或"
                    f"病歷號，不得寫進 log。)\n"
                    f"(同一功能同一天只寄一次。)",
                    recipients))
        except Exception:
            logging.debug("[%s] 療程讀值異常通知寄信失敗", label, exc_info=True)
        finally:
            _COURSE_ALERTS.release(key, sent_ok)

    try:
        threading.Thread(target=_bg, daemon=True,
                         name="course-unreadable-mail").start()
    except Exception:
        _COURSE_ALERTS.release(key, False)   # 緒沒起來 → 歸還,下次還能重試
        logging.debug("[%s] 療程讀值異常通知緒啟動失敗", label, exc_info=True)


def _f11_send_finish_no_print(main_hwnd: int, course_value: str,
                              label: str, started_at: float) -> bool:
    """F11 route A: phototherapy course 2/3 -> 完成不印, then same popup flow."""
    dynamic_id = _find_menu_command_id_by_text(main_hwnd, "完成不印")
    calibrated_id = _his_menu_id("MENU_ID_FINISH_NO_PRINT", main_hwnd)
    candidate_ids = []
    if dynamic_id:
        candidate_ids.append(dynamic_id)
        if dynamic_id != calibrated_id:
            logging.info("[%s] 完成不印動態 id=%s（既有備援 id=%s）",
                         label, dynamic_id, calibrated_id)
    else:
        # owner-draw 選單 GetMenuStringW 讀不到文字 → 按文字解析本就比不到「完成不印」,
        # 屬預期;靠該 HIS 版本校正過的 id。降為 INFO 避免假警報(非真失敗)。
        logging.info("[%s] 完成不印:owner-draw 選單無文字(預期),使用校正 id=%s",
                     label, calibrated_id)
    if calibrated_id and calibrated_id not in candidate_ids:      # 0 = 版本讀不到、不敢猜
        candidate_ids.append(calibrated_id)

    for cmd_id in candidate_ids:
        if _send_yiling_menu_command(main_hwnd, cmd_id):
            logging.info("[%s][timeline] route=完成不印 療程=%s → 已送 menu id=%s "
                         "(+%.0fms total)",
                         label, course_value, cmd_id,
                         (time.time() - started_at) * 1000)
            # [稽核 2026-07-17] 完成動作無回讀(送出即結束)→ 至少留下送了哪個 id、當時
            # HIS 版本。改版讓 id 位移誤觸別的選單時,這是唯一的事後線索。
            # [GPT-5.6 第三輪] 無回讀 → 記 submitted_unverified,不可記 ok。
            _record_his_action(_LEDGER_HIS_MENU, f"{label} 完成不印",
                               main_hwnd=main_hwnd, target=f"menu:{cmd_id}",
                               value=_EvCode("療程", course_value),
                               outcome=_LEDGER_SUBMITTED,
                               detail=_EvReason("no_readback"))
            return True
        logging.warning("[%s] 完成不印 menu id=%s 送出失敗，嘗試下一個候選",
                        label, cmd_id)
    logging.error("[%s] 療程=%s 但「完成不印」menu 找不到/送出失敗；"
                  "照光病人不改按 全部完成，以免印出繳費單",
                  label, course_value)
    _record_his_action(_LEDGER_HIS_MENU, f"{label} 完成不印", main_hwnd=main_hwnd,
                       target=f"menu:{','.join(str(i) for i in candidate_ids)}",
                       value=_EvCode("療程", course_value),
                       outcome=_LEDGER_FAILED,
                       detail=_EvReason("no_candidate_worked"))
    return False


def _f11_course_ledger_value(course):
    """把 `CourseReadResult` 轉成帳本收得下的 typed 值。★不可含原值★

    ★措辭鐵律★ 讀不到時【不可以】記成 `療程=(空白)` —— 那是在宣稱「HIS 說沒有
    療程」，而事實是「我們沒讀到」。兩者對事後查問題是完全不同的線索。
    """
    if course.status == _COURSE_OK_VALUE:
        return _EvCode("療程", course.value)
    if course.status == _COURSE_OK_EMPTY:
        return _EvCode("療程", "")
    return _EvReason("course_unreadable", length=course.observed_length)


def _f11_click_finish_all(main_hwnd: int, course, label: str,
                          started_at: float) -> bool:
    """F11 route B: non-phototherapy course -> 直接按「全部完成」。

    [2026-06-05] 依使用者要求移除「偵測卡號空白→自動補 IC」與卡號把關，
    一律直接按「全部完成」（卡號交由醫院系統 / 醫師自行處理）。

    ★[2026-08-01] `course` 是 `CourseReadResult`，不是字串★
    原本收字串並直接印進 timeline log —— 那是第二個把原值寫進 automation_ui.log
    的地方（第一個在 `_f11_read_course_value`）。改收 typed 結果之後，
    這裡只印得出 `describe()`，型別上就不可能洩漏。
    """
    btns = _find_descendants_by_exact_text(main_hwnd, "TButton", "全部完成")
    logging.info("[%s][timeline] route=全部完成 %s，找到 button: %d 個 "
                 "(+%.0fms total)",
                 label, course.describe(), len(btns),
                 (time.time() - started_at) * 1000)
    if not btns:
        logging.warning("[%s] 找不到 全部完成 button", label)
        _record_his_action(_LEDGER_HIS_MENU, f"{label} 全部完成",
                           main_hwnd=main_hwnd, target="button:全部完成",
                           value=_f11_course_ledger_value(course),
                           outcome=_LEDGER_FAILED,
                           detail=_EvReason("control_not_found"))
        return False
    # [GPT-5.6 第三輪] 原本忽略 _post_click_to_control 的回傳、click 失敗照樣回 True →
    # 主流程當成完成成功、稽核也漏記。route B 與 route A(完成不印)同為 F11 的完成動作,
    # 必須同樣誠實:click 送出失敗回 False;送出成功也只是 submitted_unverified(無回讀)。
    click_ok = _post_click_to_control(btns[0][0])
    _record_his_action(_LEDGER_HIS_MENU, f"{label} 全部完成",
                       main_hwnd=main_hwnd, target="button:全部完成",
                       value=_f11_course_ledger_value(course),
                       outcome=_LEDGER_SUBMITTED if click_ok else _LEDGER_FAILED,
                       detail=_EvReason("no_readback") if click_ok
                              else _EvReason("send_failed"))
    if not click_ok:
        logging.warning("[%s] 全部完成 click 送出失敗", label)
        return False
    logging.info("[%s][timeline] PostMessage 全部完成 click 完成 (hwnd=%s)，"
                 "sleep 0.5s 給 app settle", label, btns[0][0])
    return True


def _f11_快速完成_main(label: str = "F11") -> bool:
    """F11 主流程：依療程選擇完成路徑 → 輪詢任意順序 popup。

    [2026-05-22 v40] 加 timing log 全程診斷 user 報告的「西醫門診系統當機卡死」。
    每個關鍵點都打 timestamp，跑一次後查 log 看是哪一步觸發 freeze。
    """
    t_f11_start = time.time()
    main_hwnd = _find_hospital_main_window()
    if not main_hwnd:
        logging.warning("[%s] 找不到主程式視窗", label)
        return False
    logging.info("[%s][timeline] 找到 main_hwnd=%s (+%.0fms)",
                  label, main_hwnd, (time.time() - t_f11_start) * 1000)

    # Step 1: 完成路徑分流。
    #   Route A: 療程=2/3（照光）→ 完成不印，不按「全部完成」。
    #   Route B: 療程不是 2/3 或讀不到 → 直接按「全部完成」（不再讀卡號/補 IC）。
    # 兩條路徑送出完成動作後，都進同一套 popup watcher。
    # ★[2026-08-01 外部 review P1-03] 分流【行為不變】，只是判準改成 typed★
    #   使用者定案：讀到無法辨識的內容仍照舊按「全部完成」（不擋不跳窗），
    #   由 `_f11_read_course_value` 負責記 violation ＋ 寄通知。
    course = _f11_read_course_value(main_hwnd, label=label)
    # ★[2026-08-01 外審 P1] 送出完成動作【之前】要再確認一次 F12★
    #   讀值異常時 `_f11_read_course_value` 會去記帳本，而那條路會呼叫
    #   `_sample_patient_locator()` —— 那支【刻意】把 F12 的 SubsystemInterrupted
    #   吞掉並正常返回（2026-08-02 的定案：F12 不可以讓整筆稽核紀錄消失）。
    #   那個「吞掉」在當時是安全的，因為 mismatch 只發生在動作【之後】。
    #   現在多了一條動作【之前】就會記帳本的路，同一個吞掉就變成：
    #   醫師按了 F12 → 被採樣器吃掉 → 這裡照樣按下「全部完成」→ 之後的
    #   interruptible sleep 才發現 F12，於是 UI 顯示「已由 F12 手動終止」，
    #   而完成動作其實已經送出去了。所以這裡補一道明確的閘門。
    check_stop()
    if course.is_phototherapy_2_or_3:
        if not _f11_send_finish_no_print(main_hwnd, course.value, label, t_f11_start):
            return False
    else:
        if not _f11_click_finish_all(main_hwnd, course, label, t_f11_start):
            return False

    # [2026-05-22 v40] 退回 v39 的 2s → 0.5s。實測 2s 沒解決「卡死」(因為卡死是
    # 醫院 app 自己在處理 server roundtrip，跟我們 polling 無關)，反而拖慢
    # popup 偵測。0.5s 給 app 進入 OnAllComplete 把 first popup 開出來。
    _sleep_interruptible(0.5)
    logging.info("[%s][timeline] 0.5s 後開始 watcher polling (+%.0fs total)",
                  label, time.time() - t_f11_start)

    # Step 2: 輪詢已知 popup (任意順序、可能跳過)
    _f11_popup_watcher(label=label)
    logging.info("[%s][timeline] F11 完整結束，總執行時間 %.1fs",
                  label, time.time() - t_f11_start)
    return True


def _f11_precheck_card_for_phototherapy(label: str = "F11") -> bool:
    """[2026-06-19] F11 前置:若頂部「療程」是 2 或 3(照光 2/3)且「卡號」欄目前空白
    → 中止 F11 並提示「目前卡號未輸入」(照光要計費,卡號不能漏)。

    回 True=可繼續;False=中止。找不到主視窗/療程/卡號欄、或讀取例外 → 一律放行
    (保守:不確定就不擋,避免誤擋一般快速完成)。"""
    try:
        main_hwnd = _find_hospital_main_window()
        if not main_hwnd:
            return True
        liao_hwnd = _find_療程_edit_hwnd(main_hwnd)
        if not liao_hwnd:
            return True
        # [M5 2026-07-09] 與 _f11_read_course_value 共用同一 normalize —— 否則療程欄若是全形
        # 「２」/「３」會不等於 "2"/"3" → 跳過卡號檢查、照光仍「完成不印」→ 卡號空白照樣完成。
        療程 = _f11_normalize_course_value(_read_tmemo_text(liao_hwnd))
        if 療程 not in ("2", "3"):
            return True  # 不是照光 2/3 → 不檢查
        card_hwnd = _find_療程卡號_edit_hwnd(main_hwnd)
        if not card_hwnd:
            return True  # 找不到卡號欄 → 不擋
        card = (_read_tmemo_text(card_hwnd) or "").strip()
        if card:
            return True  # 卡號有值 → 放行
        logging.warning("[%s] 療程=%s(照光)但卡號空白 → 中止 F11,提示醫師", label, 療程)
        _show_uvb_warning(
            main_hwnd, "目前卡號未輸入",
            f"目前卡號未輸入。\n\n照光(療程 {療程})需要先輸入卡號,F11 已中止。\n"
            "請輸入卡號後再按一次 F11。")
        return False
    except Exception:
        logging.exception("[%s] F11 卡號前置檢查例外 → 放行", label)
        return True


def script_F11_adaptive():
    """F11 (解析度無關)：快速完成 — 全部完成 + 任意順序 popup 處理。

    [2026-05-22 v44] 重新加回 ForegroundProtector — user 確認需要這個保護：
    切到 Chrome / 其他視窗看資料時，popup 不要搶回 focus 打斷工作。

    Protector 機制：背景 thread 每 0.1s 偵測 foreground，user 切到非醫院視窗
    時記下；popup 搶 foreground 時 SetForegroundWindow 回 user 視窗。
    我們的 click 走 PostMessage 不需 foreground → popup 在背景一樣會被點掉。

    對醫院 app 額外送的訊息：GetForegroundWindow 是 kernel-only (零訊息)，
    SetForegroundWindow 只在 user 切走時偶發呼叫 (1-2 個 system 訊息)，
    不會塞爆 app message pump。
    """
    logging.info("--- Executing F11 (快速完成 adaptive) ---")
    # [2026-06-19] 照光(療程 2/3)但卡號空白 → 中止 + 提示「目前卡號未輸入」
    if not _f11_precheck_card_for_phototherapy(label="F11"):
        logging.info("F11: 療程 2/3 但卡號空白 → 已中止(提示醫師輸入卡號)")
        return False
    ok = _run_with_foreground_protector(_f11_快速完成_main, label="F11")
    logging.info("F11: %s", "done" if ok else "中斷")
    return bool(ok)


def _find_療程_edit_hwnd(main_hwnd: int) -> int:
    """動態找頂部 header「療程」輸入欄的 hwnd。

    策略 (2026-05-19 修)：用 width 過濾。療程跟類別在所有解析度上都是
    窄數字欄位 (width 35-50)，比其他長文字欄位 (width 60+) 明顯小。
    依 left 排序後第一個窄欄位 = 療程，第二個 = 類別。

    probe 觀察：
      1280x1024: 7 個 TEditExt，療程=(554,104,40)、類別=(666,104,38)
      1920x1080: 19 個 TEditExt (多了 ICD 等欄位)，療程=(557,?,40)、
                  類別=(669,?,38) — 寬度依舊 40/38

    舊版用「第 5 個」算法在 1280x1024 work，但 1920x1080 上多了 5 個欄位
    所以 idx=4 變成錯的欄位 (log 2026-05-19 08:53 證實)。"""
    main_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0

    edits = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            if cls_buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            rel_y = r.top - main_r.top
            # 頂部 row：相對 y 80-135
            if 80 <= rel_y <= 135:
                edits.append((child, r.left, r.top, r.right - r.left))
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    # 去重
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    uniq.sort(key=lambda e: e[1])  # by left
    logging.info("頂部 row TEditExt 從左至右 (%d 個): %s",
                  len(uniq), [(e[0], e[1] - main_r.left, e[3]) for e in uniq])

    # 找 width 在 35-50 之間的（療程跟類別都在這範圍）
    narrow = [e for e in uniq if 35 <= e[3] <= 50]
    logging.info("窄欄位 (w 35-50): %d 個 → %s", len(narrow),
                  [(e[0], e[1] - main_r.left, e[3]) for e in narrow])
    if not narrow:
        logging.warning("頂部 row 找不到窄欄位 (療程)，回 0")
        return 0
    # [2026-07-26 審查 ★寫錯欄位★] 原本直接取 narrow[0] —— 沒有任何結構驗證。
    # 上面的 rel_y 80-135 是【寬頻帶】,在非最大化視窗可能同時框到「療程排」與
    # 「診斷排」(_find_身份_edit_hwnd 的註解就記著這個定位脆弱點)。兩排混在一起再
    # 依 left 排序,最左的窄欄位未必是療程 → 療程次數被寫進別的欄位,而且【寫回不回讀】。
    # 正面辨識:療程與類別是【同一排的兩個相鄰窄欄位】(probe 在 1280x1024 與 1920x1080
    # 都是這個結構)。先依 top 分排,取「該排至少有兩個窄欄位」的那一排;找不到或有多排
    # 都符合(無法區分)→ 回 0 交人工,不猜。
    rows: list = []          # [(top, [窄欄位…])]
    for e in sorted(narrow, key=lambda x: (x[2], x[1])):
        for row in rows:
            if abs(e[2] - row[0]) <= 8:
                row[1].append(e)
                break
        else:
            rows.append((e[2], [e]))
    candidate_rows = [row for row in rows if len(row[1]) >= 2]
    if len(candidate_rows) != 1:
        logging.warning(
            "療程定位放棄:窄欄位分成 %d 排、其中有兩個以上窄欄位的排有 %d 排"
            "(需要剛好 1 排 = 療程+類別)。各排:%s",
            len(rows), len(candidate_rows),
            [(row[0] - main_r.top, [(e[0], e[1] - main_r.left, e[3])
                                    for e in row[1]]) for row in rows])
        return 0
    row_fields = sorted(candidate_rows[0][1], key=lambda e: e[1])
    # 左到右第一個窄欄位 = 療程 (第二個 = 類別)
    療程_hwnd = row_fields[0][0]
    logging.info("療程 hwnd=%s (療程排 rel_y=%s 的第 1 個窄欄位,同排共 %d 個)",
                 療程_hwnd, candidate_rows[0][0] - main_r.top, len(row_fields))
    return 療程_hwnd


def _find_身份_edit_hwnd(main_hwnd: int) -> int:
    """動態找頂部 header「身份」輸入欄(原顯示 40/01 等代碼)的 hwnd。

    身份欄與療程在【同一排】(probe:皆 top≈110),身份是該排最左的 TEditExt。
    定位策略:先用已驗證、且有寬度過濾的 _find_療程_edit_hwnd 取得「療程」當錨點,
    再找與療程【同一 y(±8px)】的 TEditExt 取最左 = 身份。
    這樣可避開「診斷排」(top≈136,最左欄 left 與身份相同=81 會撞)—— 之前單用
    rel_y 80-135 的寬頻帶在非最大化視窗可能同時框到兩排、靠 z-order 決勝而誤抓
    (工作流審查抓到的定位脆弱點)。
    probe(2026-06-18 張廖年峰機):身份 rel_left≈84、w≈89;其右為(空白)、負擔(A12)、
    卡號、療程、類別、體重。"""
    療程_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not 療程_hwnd:
        logging.warning("[身份] 找不到療程錨點 → 無法定位身份欄,回 0")
        return 0
    main_r = wintypes.RECT()
    療程_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0
    if not ctypes.windll.user32.GetWindowRect(療程_hwnd, ctypes.byref(療程_r)):
        return 0
    療程_top = 療程_r.top

    edits = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            if cls_buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            # 只收與療程【同一排】的欄位(±8px),排除診斷排等其他排
            if abs(r.top - 療程_top) <= 8:
                edits.append((child, r.left, r.top, r.right - r.left))
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    if not uniq:
        logging.warning("[身份] 療程同排找不到 TEditExt,回 0")
        return 0
    uniq.sort(key=lambda e: e[1])  # by left
    logging.info("[身份] 療程同排(top≈%d) TEditExt 從左至右 (%d): %s",
                 療程_top - main_r.top, len(uniq),
                 [(e[0], e[1] - main_r.left, e[3]) for e in uniq])
    身份_hwnd, 身份_left, _t, 身份_w = uniq[0]  # 最左 = 身份
    logging.info("[身份] 身份 hwnd=%s rel_left=%d w=%d (療程同排最左)",
                 身份_hwnd, 身份_left - main_r.left, 身份_w)
    return 身份_hwnd


def _set_身份_自費(value: str = "01", label: str = "", *,
                prewrite_check: Callable[[], bool] | None = None) -> bool:
    """純自費 Excimer:把左上角「身份」欄(原本 40 等)改成 value(預設 01)。

    比照療程/卡號:WM_SETTEXT(逾時版)→ 失敗 fallback click → 寫回後 read-verify。
    身份屬計費敏感欄位,任何一步失敗或驗證不符都【警告醫師手動確認】而不靜默放過。
    依使用者拍板:不管原值(空白/40/其他)一律寫成 value。
    F2/F3 純 Excimer 傳入 prewrite_check，核對原 HIS 主視窗及處置目標後才能寫。"""
    # [UD-02 2026-07-10] 身份=01 是計費敏感寫入。放在 try 之前 check_stop(不會被下方 except 吞掉):
    # 醫師若在前一步(確認框等)按 F12,到此已被取消 → 不可再寫身份欄。
    check_stop()
    write_attempted = False
    main_hwnd = 0
    try:
        main_hwnd = _find_hospital_main_window()
        if not main_hwnd:
            logging.warning("[%s][身份] 找不到主視窗 → 無法設身份=%s", label, value)
            _show_uvb_warning(
                0, "身份未自動設定",
                f"找不到西醫門診主視窗,無法把身份改成 {value}。\n\n"
                f"請手動把左上角身份改成 {value} 再送出。")
            return False
        身份_hwnd = _find_身份_edit_hwnd(main_hwnd)
        if not 身份_hwnd:
            logging.warning("[%s][身份] 找不到身份欄 → 無法設 %s", label, value)
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                f"找不到左上角身份欄,無法自動改成 {value}。\n\n"
                f"請手動把身份改成 {value} 再送出。")
            return False
        before = (_read_tmemo_text(身份_hwnd) or "").strip()
        # 安全把關(正向辨識):身份別是「空白或 1-3 位純數字代碼」(40/01/10…)。
        # 若原值非空且不符這個樣式(例如抓到負擔 'A12'、卡號 'IC49'、姓名或其他長
        # 文字欄)→ 極可能定位錯欄位 → 不寫、警告。寫入前先正向確認這格「像身份欄」,
        # 補上「寫回後讀同一 hwnd 的驗證會自我參照、寫錯欄仍會 pass」的破口
        # (工作流審查抓到的中心風險)。
        if before and not re.fullmatch(r"\d{1,3}", before):
            logging.warning(
                "[%s][身份] 定位到的欄位原值長度=%d 不像身份代碼"
                " → 疑似定位錯欄位,不寫入", label, len(before))
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                f"自動定位到的身份欄內容看起來不對(原值:{before!r})。\n\n"
                f"為安全起見未自動修改,請手動把身份改成 {value} 再送出。")
            # [codex P1] 原值可能是誤抓到的識別資料 → 帳本只記長度,不記內容
            # (跳警告視窗給醫師看無妨,那是他自己的螢幕;落地成檔案才是外洩風險)。
            _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                               main_hwnd=main_hwnd, target="field:身份",
                               value=_EvCode("身份", value),
                               outcome=_LEDGER_SKIPPED,
                               detail=_EvReason("field_value_unexpected",
                                                before_len=len(before)))
            return False

        def target_still_safe(*, write_attempted: bool = False) -> bool:
            check_stop()
            if prewrite_check is None:
                return True
            try:
                if prewrite_check():
                    return True
            except SubsystemInterrupted:
                raise
            except Exception:
                logging.exception("[%s][身份] 寫前病人／目標核對例外", label)
            logging.warning("[%s][身份] 原 HIS 主視窗或 Excimer 處置目標無法確認 → 不寫身份", label)
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                "無法確認目前仍是本次純 Excimer 的 HIS 主視窗與處置欄。\n"
                + ("身份 01 的寫入已嘗試，結果無法確認；"
                   if write_attempted else "身份 01 未自動設定；")
                + "劑量處置可能已有部分寫入。\n"
                "請醫師人工核對目前病人、處置與身份後補正，勿直接重按熱鍵。")
            _record_his_action(
                _LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                main_hwnd=main_hwnd, target="field:身份",
                value=_EvCode("身份", value),
                outcome=(_LEDGER_SUBMITTED if write_attempted else _LEDGER_SKIPPED),
                detail=_EvReason("patient_or_target_unverified"))
            return False

        if not target_still_safe():
            return False
        write_attempted = True
        ret = _wm_settext_timeout(身份_hwnd, value)
        if not ret:
            logging.warning("[%s][身份] WM_SETTEXT 回傳失敗 → fallback click", label)
            if not target_still_safe(write_attempted=True):
                return False
            _replace_edit_text(身份_hwnd, value, main_hwnd=main_hwnd)
        time.sleep(0.05)
        after = (_read_tmemo_text(身份_hwnd) or "").strip()
        if after != value:
            # 再試一次 fallback click(WM_SETTEXT 對某些 Delphi 自訂欄位無效)
            if not target_still_safe(write_attempted=True):
                return False
            _replace_edit_text(身份_hwnd, value, main_hwnd=main_hwnd)
            time.sleep(0.05)
            after = (_read_tmemo_text(身份_hwnd) or "").strip()
        if after == value:
            if not target_still_safe(write_attempted=True):
                return False
            logging.info("[%s][身份] 已設身份 %r→%r(自費 Excimer)",
                         label, before, value)
            _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                               main_hwnd=main_hwnd, target="field:身份",
                               value=_EvTransition(_EvCode("身份", before),
                                                   _EvCode("身份", value)),
                               outcome=_LEDGER_OK)
            return True
        logging.warning("[%s][身份] 設身份失敗 期望=%r 實際長度=%d → 警告醫師",
                        label, value, len(after))
        _show_uvb_warning(
            main_hwnd, "身份設定驗證失敗",
            f"自動把身份改成 {value} 後讀回驗證不符(實際:{after!r})。\n\n"
            f"請手動確認左上角身份是否為 {value} 再送出。")
        # [codex P1] 回讀原文可能是誤抓到的識別資料 → 只記長度,不記內容。
        _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                           main_hwnd=main_hwnd, target="field:身份",
                           value=_EvCode("身份", value),
                           outcome=_LEDGER_MISMATCH,
                           detail=_EvReason("readback_mismatch",
                                            readback_len=len(after or "")))
        return False
    except SubsystemInterrupted:
        if write_attempted:
            _record_his_action(
                _LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                main_hwnd=main_hwnd, target="field:身份",
                value=_EvCode("身份", value), outcome=_LEDGER_SUBMITTED,
                detail=_EvReason("f12_after_identity_write"))
            _show_uvb_warning(
                main_hwnd, "身份寫入中 F12 中止",
                "身份 01 的寫入要求可能已生效，但尚未確認結果。\n"
                "請醫師核對目前病人、處置與身份，勿直接重按熱鍵。")
        raise
    except Exception:
        # 例外路徑也要【警告醫師】—— caller(F1/F2/F3)已跳過 51019/療程,若這裡靜默
        # 失敗會變成「沒 key 51019 又沒設身份」且無提示(Codex 審查抓到的破口)。
        logging.exception("[%s][身份] 設身份例外 → 警告醫師手動確認", label)
        try:
            _show_uvb_warning(
                0, "身份未自動設定",
                f"自動設定身份時發生例外,可能未改成 {value}。\n\n"
                f"請手動確認左上角身份是否為 {value} 再送出。")
        except Exception:
            logging.debug("[%s][身份] 例外警告顯示也失敗", label, exc_info=True)
        return False


# [外審 2026-12-04 第 2 輪] F8 只對「當下焦點」打字、不點擊也不取樣;藏掉正在用的寵物
# 對話框會讓焦點跳到別的視窗(可能是 HIS),所以 F8 不經過寵物隱藏。
_PET_OVERLAY_EXEMPT_HOTKEYS = frozenset({'F8'})


def _warn_pets_not_hidden(key: str) -> None:
    """寵物沒能及時藏起來 → 這次熱鍵不做,提醒醫師再按一次。"""
    logging.warning("[%s] 桌面寵物沒能及時藏起來 → 本次熱鍵中止,未點擊/未擷取畫面", key)
    try:
        _show_uvb_warning(
            0, "這次熱鍵沒有執行",
            f"桌面寵物沒能及時藏起來,為了避免點錯或看錯畫面,{key} 這次沒有執行。\n\n"
            "請再按一次;若一直出現,請到「休閒模式」關掉寵物模式。")
    except Exception:
        logging.debug("[%s] 寵物未藏警告顯示失敗", key, exc_info=True)


def _desk_pet_overlays_hidden():
    """熱鍵動作期間藏起桌面寵物的 context manager;寵物模組載不到就什麼都不做(給 None)。"""
    try:
        from cmuh_common.desk_pet.overlay import GUARD
        return GUARD.hidden()
    except Exception:
        logging.debug("[桌面寵物] 無法取得熱鍵期間的隱藏機制", exc_info=True)
        import contextlib
        return contextlib.nullcontext()


def _replace_edit_text(field_hwnd: int, new_text: str,
                       main_hwnd: int = 0) -> bool:
    """把 field_hwnd 那個 Edit 的內容換成 new_text。

    策略：click 該欄位中心 → 全選 (Ctrl+A) → typewrite 新值。比 SendMessage
    WM_SETTEXT 更可靠（後者可能不會觸發 Delphi onChange 事件，server 端
    submit 時拿到舊值）。

    位置是 runtime 從 GetWindowRect 抓的，跟解析度無關。"""
    try:
        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(field_hwnd, ctypes.byref(r)):
            return False
        cx = (r.left + r.right) // 2
        cy = (r.top + r.bottom) // 2

        # [M4 2026-07-09] 這是【螢幕座標實體點擊+typewrite】—— HIS 被別視窗(Chrome 等)蓋住時,
        # click 會落在覆蓋視窗上、把值(身份 01/療程)打進別的應用程式。動作前:(1)把 HIS 拉到前景;
        # (2)用 WindowFromPoint 驗點擊中心【確實屬於目標欄位】,被遮/不在最上層就中止不亂打,
        # 交由 caller(F1/F2/F3 設身份/療程)走既有的失敗警示路徑,由醫師手動確認。
        _ensure_hospital_foreground(main_hwnd or field_hwnd)
        time.sleep(0.05)   # 等前景切換 + 重繪
        if not _screen_point_in_window(field_hwnd, cx, cy):
            logging.warning(
                "_replace_edit_text: 目標欄位被遮住/不在最上層 → 中止,不把值打到別的視窗")
            return False

        # 暫存滑鼠位置 (操作完還原)
        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        saved_x, saved_y = pt.x, pt.y

        # 切英文 IME
        if main_hwnd:
            _force_ime_english(main_hwnd)
        else:
            _force_ime_english(field_hwnd)

        # Click 進欄位 → 全選 → 換值
        hotkey_modules.pyautogui.click(cx, cy)
        time.sleep(0.05)
        if main_hwnd:
            _force_ime_english(main_hwnd)
        # [外審 2026-12-04 P1] 點擊可能被別的置頂小窗接走(不搶焦點的小窗 → 焦點仍在 HIS 上一個
        # 欄位),或別的程式剛好跳到前景。緊接在送鍵之前確認【前景】鍵盤焦點真的在目標欄位,
        # 否則中止,交由 caller 走既有的失敗警示。
        if not _wait_field_focus(field_hwnd):
            logging.warning(
                "_replace_edit_text: 點擊後焦點不在目標欄位 → 中止,不把值打到別的欄位")
            try:
                ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
            except Exception:
                pass
            return False
        # [外審 2026-12-04 第 2 輪] 等焦點那段時間醫師可能按了 F12 → 送鍵前再看一次,
        # 中斷要往上丟(下面的 except SubsystemInterrupted),不能被當成一般失敗吞掉。
        try:
            check_stop()
        except SubsystemInterrupted:
            try:
                ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
            except Exception:
                pass
            raise
        hotkey_modules.pyautogui.hotkey("ctrl", "a")
        time.sleep(0.02)
        hotkey_modules.pyautogui.typewrite(new_text, interval=0.02)

        # 還原滑鼠
        try:
            ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
        except Exception:
            pass
        return True
    except SubsystemInterrupted:
        raise
    except Exception:
        logging.error("_replace_edit_text 失敗", exc_info=True)
        return False


# =============================================================================
# 照光 F2/F3 — 自動帶入「醫師上次」療程卡號 (OCR)
# =============================================================================
# 卡號欄常空白,卡號只在「醫師上次」那個 Delphi 格線 (TStringAlignGrid) 裡,而該
# 格線直接畫到螢幕、Win32/UIA/MSAA/複製/PrintWindow 全部讀不到 (實測全黑/空) →
# 唯一可行 = 視窗顯示時螢幕擷取 + Windows 內建 OCR。規則:取最上面「療程=1」那一
# 列的卡號 (使用者指定)。解析/把關邏輯在 cmuh_common.ditto_card_ocr。
#
# 安全 (計費欄位):只在卡號欄「空白」時動作;只有 OCR 有把握 (4 位數字 + 同卡交叉
# 驗證 + 最上列貼近表頭) 才填,沒把握不填只嗶聲提示;填完跳『非阻塞』提示讓醫師核對;
# 寫入只用 WM_SETTEXT (瞬間、不動滑鼠、無空窗);整段 fail-open,絕不影響 51019 order。
#
# 醫師上次 = 主視窗上的 TButton text="醫師上次" (snapshot 證實);格線 class=
# TStringAlignGrid (在 TFOpdditto1 視窗內)。可用 settings/card_autofill_config.json
# {"enabled": true} 才啟用。[2026-06-17] 預設『關閉』:OCR 偶有誤判,暫時停用自動
# 帶卡號(程式碼保留,待 OCR 準確度修正後再開)。F2/F3 仍會呼叫但立即 early-return,
# 等同回到沒有自動帶卡號的舊行為。
_CARD_AUTOFILL_CONFIG = os.path.join(SETTINGS_DIR, "card_autofill_config.json")


def _card_autofill_enabled() -> bool:
    """讀 settings/card_autofill_config.json 的 enabled。

    [2026-06-17] 預設『關閉』(OCR 待修正);只有設定檔存在且 enabled=true 才啟用。"""
    import json
    try:
        with open(_CARD_AUTOFILL_CONFIG, encoding="utf-8") as f:
            return bool(json.load(f).get("enabled", False))
    except FileNotFoundError:
        return False
    except Exception:
        logging.debug("讀 card_autofill_config 失敗,預設停用", exc_info=True)
        return False


def _card_notify_async(title: str, msg: str) -> None:
    """非阻塞提示:在背景緒跳 MessageBox,避免 modal 卡住 hotkey 工作緒(否則
    autofill 在 51019 之前,未關掉的對話框會擋住後面的 order 輸入)。"""
    import threading
    try:
        threading.Thread(
            target=lambda: show_windows_notification(title, msg),
            daemon=True).start()
    except Exception:
        logging.debug("[卡號] 背景通知啟動失敗", exc_info=True)


def _find_療程卡號_edit_hwnd(main_hwnd: int) -> int:
    """找頂部 header「卡號」輸入欄 hwnd = 與「療程」同一列、緊鄰其左邊的一般寬度欄。

    用 production 驗證過的 _find_療程_edit_hwnd 定位療程欄(它若定位錯,療程輸入
    早就壞了),再取「同一列 (top 接近療程)、在療程左邊、寬度像卡號欄 (60-115)」中
    left 最大(最靠近療程)的那個。比自行重算窄欄更穩,也避免抓到別列的欄位。
    snapshot:卡號 rel_left≈509 w≈85(內容為 4 位療程卡號如 0009/0033)。"""
    liao_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not liao_hwnd:
        logging.warning("[卡號] 定位不到療程欄,無法推算卡號欄")
        return 0
    main_r = wintypes.RECT()
    liao_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0
    if not ctypes.windll.user32.GetWindowRect(liao_hwnd, ctypes.byref(liao_r)):
        return 0
    liao_left, liao_top = liao_r.left, liao_r.top
    edits = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, buf, 64)
            if buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            w = r.right - r.left
            if (abs(r.top - liao_top) <= 8 and r.left < liao_left
                    and 60 <= w <= 115):
                edits.append((child, r.left, w))
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    if not uniq:
        logging.warning("[卡號] 找不到療程左邊同列的卡號欄")
        return 0
    card = max(uniq, key=lambda e: e[1])  # 最靠近療程(left 最大)
    logging.info("[卡號] 卡號欄 hwnd=%s rel_left=%s w=%s (療程 hwnd=%s)",
                 card[0], card[1] - main_r.left, card[2], liao_hwnd)
    return card[0]


def _read_card_from_ditto_window(ditto_hwnd: int):
    """醫師上次視窗已開:叫到最前 → 找格線 → 螢幕截圖 → OCR → 回 CardResult/None。"""
    import tempfile

    from cmuh_common import ditto_card_ocr
    _bring_window_front(ditto_hwnd)
    time.sleep(0.35)  # 等 Delphi 把格線畫到螢幕
    # 安全:螢幕擷取前確認醫師上次『真的在最前景』。否則可能截到被遮住/別的視窗,
    # OCR 出無關數字 → 誤填計費欄。叫不到前景就放棄(fail-open 退回手動)。
    fg = ctypes.windll.user32.GetForegroundWindow()
    if fg != ditto_hwnd:
        logging.warning("[卡號] 醫師上次未在最前景(fg=%s ditto=%s),放棄擷取避免誤讀",
                        fg, ditto_hwnd)
        return None
    grid = _find_first_descendant_by_class(ditto_hwnd, "TStringAlignGrid")
    if not grid:
        logging.warning("[卡號] 醫師上次視窗內找不到格線 TStringAlignGrid")
        return None
    r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(grid, ctypes.byref(r)):
        return None
    img = ditto_card_ocr.capture_grid_image(
        grid, (r.left, r.top, r.right, r.bottom))
    return ditto_card_ocr.read_card_from_image(img, tmp_dir=tempfile.gettempdir())


def _autofill_卡號_from_醫師上次(label: str = "") -> None:
    """照光 F2/F3:卡號欄空白時,開醫師上次 → OCR → 填「療程=1」那列卡號。

    完全 fail-open:任何問題都只記 log / 提示,絕不丟例外影響後續 order。"""
    try:
        if not _card_autofill_enabled():
            return
        main_hwnd = _find_hospital_main_window()
        if not main_hwnd:
            return
        card_hwnd = _find_療程卡號_edit_hwnd(main_hwnd)
        if not card_hwnd:
            return
        cur = _wm_gettext_timeout(card_hwnd).strip()
        if cur:   # 只在「空白」時動作:任何非空內容一律不碰(不覆蓋既有值)
            logging.info("[%s 卡號] 卡號欄非空(%r),不動作", label, cur)
            return
        btn = _find_descendant_by_class_text(main_hwnd, "TButton", "醫師上次")
        if not btn:
            logging.info("[%s 卡號] 找不到『醫師上次』按鈕,略過", label)
            return
        existing = _find_window_by_class_title("TFOpdditto1")
        # 從『按下按鈕』就進 try:即使等視窗時被 F12/取消打斷拋例外,finally 也保證
        # 關掉我們開的醫師上次、還原前景,不會留下孤兒視窗。
        ditto = None
        result = None
        try:
            if not _post_click_to_control(btn):
                logging.warning("[%s 卡號] 點『醫師上次』按鈕失敗", label)
                return
            ditto = _wait_for_window("TFOpdditto1", timeout=4.0,
                                     exclude_hwnd=existing)
            if not ditto:
                # 可能在逾時後才開 → 再給一點時間抓,避免留下沒關的視窗
                time.sleep(0.3)
                ditto = _find_window_by_class_title("TFOpdditto1",
                                                    exclude_hwnd=existing)
            if not ditto:
                logging.warning("[%s 卡號] 等不到醫師上次視窗", label)
                return
            result = _read_card_from_ditto_window(ditto)
        finally:
            # 不論成敗/中斷:關掉「我們開的」醫師上次(含逾時後才開的)+ 還原醫院前景。
            # 不關使用者本來就開著的那個(existing)。
            to_close = ditto or _find_window_by_class_title(
                "TFOpdditto1", exclude_hwnd=existing)
            if to_close and to_close != existing:
                _close_window(to_close)
                time.sleep(0.1)
            _ensure_hospital_foreground(main_hwnd)
            time.sleep(0.05)

        filled = False
        if result is not None and result.ok and result.card:
            # 寫入前『緊接著』再確認一次仍空白(OCR 期間可能剛被填)→ 不覆蓋。
            again = _wm_gettext_timeout(card_hwnd).strip()
            if again:
                logging.info("[%s 卡號] OCR 後卡號欄已有值(%r),不覆蓋", label, again)
                return
            # 只用 WM_SETTEXT:同緒、瞬間、不動滑鼠、寫入前後無空窗。計費欄『不』採用
            # click+type 補寫(那會動滑鼠且 click→sleep→type 間有空窗,可能蓋掉別人剛
            # 填的值,風險高於效益)。WM_SETTEXT 對 TEditExt 已於療程欄 production 驗證。
            # [UD-01b audit 2026-07-12] 寫入計費欄(卡號)前的最終 F12 閘門:OCR/cleanup/gettext
            # 期間(數秒)F12 不會經過 check_stop → 若不補,取消後仍會寫卡號。此處 raise 由下方
            # `except SubsystemInterrupted: raise` 傳播,乾淨中止(UD-01 已備妥傳播路徑)。
            check_stop()
            _wm_settext_timeout(card_hwnd, result.card)
            verify = _wm_gettext_timeout(card_hwnd).strip()
            if verify == result.card:
                filled = True
                logging.info("[%s 卡號] 已填卡號=%s", label, result.card)
                _card_notify_async(
                    "照光卡號", f"已自動帶入療程卡號 {result.card}\n(請核對是否正確)")
                # [稽核 2026-07-17] 卡號屬計費/識別資料 → 帳本【不記明文】,只記回讀結果。
                _record_his_action(_LEDGER_HIS_FIELD, f"{label} 卡號自動帶入",
                                   main_hwnd=main_hwnd, target="field:卡號",
                                   value=_EvRedacted("卡號"), outcome=_LEDGER_OK)
            else:
                logging.warning("[%s 卡號] WM_SETTEXT 未生效(verify=%r),改提示手動",
                                label, verify)
                _record_his_action(_LEDGER_HIS_FIELD, f"{label} 卡號自動帶入",
                                   main_hwnd=main_hwnd, target="field:卡號",
                                   value=_EvRedacted("卡號"),
                                   outcome=_LEDGER_MISMATCH,
                                   detail=_EvReason("readback_mismatch"))
        if not filled:
            reason = result.reason if result is not None else "讀取失敗"
            logging.warning("[%s 卡號] 未自動填:%s", label, reason)
            try:
                import winsound
                winsound.MessageBeep(0x30)
            except Exception:
                pass
            _card_notify_async(
                "照光卡號", "卡號自動讀取不確定,請手動填入卡號。")
    except SubsystemInterrupted:
        # [UD-01 2026-07-10] 卡號 OCR 要開『醫師上次』視窗+截圖辨識,耗時數秒,是 F2/F3 全程中醫師
        # 最有機會按 F12 的窗口(發現按錯病人)。此函式的 fail-open 只該涵蓋『自身功能失敗』,不可把
        # 『醫師取消(F12)』也吞掉 —— 吞掉會讓 F2/F3 照樣往下進 51019/設身份。往上傳,乾淨中止。
        raise
    except Exception:
        logging.error("[%s 卡號] 自動帶卡號流程例外(已忽略)", label, exc_info=True)


def script_F4_adaptive():
    """F4: 冷凍 — 51017 (no 療程)。"""
    logging.info("--- Executing F4 (冷凍 51017) ---")
    ok = _script_code_input_adaptive("51017", label="F4", set_療程=None)
    logging.info("F4 (冷凍): %s", "done" if ok else "skipped")
    return bool(ok)


# =============================================================================
# F9/F10 (同意書) — 通用 Win32 helpers
# =============================================================================
# 同意書開立作業 視窗 class = TOrMain（snapshot 2026-05-18 證實）。
# 「其他 → 同意書」menu id：668(原始)→669(2026-06-29 V.1150629.01,整批+1)→670(2026-07-20 V.1150720.01,
#   使用者 test_yiling_menu_id.py 實測確認 F9/F10 壞掉、669→670;同時 F1~F5 代碼輸入 id=219 仍正常，
#   代表這次只有「其他」選單位移、「醫令」段沒動，故非整批位移)。
# 流程：
#   1. SendMessage(TFopdmain, WM_COMMAND, 670)  → 打開 TOrMain 視窗
#   2. 等 TOrMain 出現 (FindWindow loop)
#   3. 切到「手術及治療」TTabSheet（點 tab header）
#   4. 點 MO04 (F9) / MU02 (F10) radio (TGroupButton text 含 code)
#   5. 點「開立電子」TButton
#   6+ 後續 popup 操作（Round 2 之後加）

# 選單 id 依 HIS 版本取用(見 _his_menu_id),沿革在 cmuh_common.his_contract。

    # [2026-05-25 v15 死碼清除] 移除舊 Python callback 路徑 (~50 行) — 上方
    # while True FindWindowExW loop 一定 return (hwnd or 0)，下面永遠到不了。


def _wait_for_window(class_name: str, title_kw: str = "",
                       timeout: float = 10.0,
                       exclude_hwnd: int = 0,
                       poll_sec: float = 0.03,
                       require_pid: int = 0,
                       exclude_hwnds: tuple = ()) -> int:
    """每 poll_sec 找一次，最多等 timeout 秒。回傳 hwnd 或 0。
    poll_sec 預設 30ms (比早期 100ms 快 — 對 F9/F10 警告 dialog 反應更即時)。
    [H1] require_pid 非 0 時只等【該 HIS 行程】的視窗(不會被別程式的同 class 對話框攔截)。
    [2026-07-26 審查] exclude_hwnds:呼叫前【已存在】的同 class 視窗。不排除的話,
    上一次流程留下沒關的視窗會讓本函式【立刻回傳那個舊視窗】,後續全部操作都打在
    舊視窗上(而且看起來完全正常)。"""
    end = time.time() + timeout
    while time.time() < end:
        hwnd = _find_window_by_class_title(class_name, title_kw, exclude_hwnd,
                                           require_pid=require_pid,
                                           exclude_hwnds=exclude_hwnds)
        if hwnd:
            return hwnd
        _sleep_interruptible(min(poll_sec, max(0.0, end - time.time())))
    return 0


# =============================================================================
# Smart Foreground Protector — F9/F10 背景執行時保護使用者焦點
# =============================================================================
# 設計：背景 thread 監看 foreground。
#   - 預設不動：使用者在醫院視窗，新 popup 開了就讓它開（正常前景）
#   - 偵測到使用者切到「非醫院視窗」(Chrome / Notepad / ...) → 記住該視窗
#   - 此後若有醫院視窗搶 foreground → 立刻 SetForegroundWindow 回到使用者視窗
#
# 這樣 UX：
#   - 「不切走」= 使用者看著流程跑（popup 正常顯示，可監視）
#   - 「切走」= popup 全在背景，使用者不受打擾
# 比硬 HWND_BOTTOM 好太多（後者把 popup 推到底層使用者看不到、且每次都搶
# 一下 focus 跳回主視窗）

HOSPITAL_WINDOW_CLASSES = {
    "TFopdmain",         # 主程式 (西醫門診醫師作業)
    "TOrMain",           # 同意書開立作業
    "Tfm_agree",         # 列印同意/說明書 popup
    "TfrmOrrSentence",   # 請選擇片語 popup
    "#32770",            # Windows 標準警告對話框
    "TFOpdselpt",        # 門診診間選擇病人 (F11 結束、回到病患列表)
}


class _ForegroundProtector:
    """背景 thread 保護使用者非醫院視窗的 focus。"""

    def __init__(self):
        self._stop = threading.Event()
        self._thread = None
        self.tracked_user_hwnd = 0
        self._tracked_identity = None   # (pid, class) —— 見 _tracked_still_valid
        self._restore_count = 0
        self._his_pid = 0

    @staticmethod
    def _window_identity(hwnd: int):
        """視窗身分 = (PID, class, title)。用來偵測 HWND 被回收後換了個視窗。
        取不到 PID(視窗已消失)回 None。

        [外審 R4] 只用 (PID, class) 擋不住「同一個程式關掉一個視窗、又開一個同 class
        的新視窗」剛好拿到同一個 HWND(例:瀏覽器關一個視窗再開一個)。加上標題後,
        這種情況幾乎必然被偵測到(不同分頁/文件標題不同)。
        三者【全都相同】時仍會被當成同一個視窗 —— 那代表同程式、同類型、同標題,
        把焦點還回去本來就無害,不值得為它引入 SetWinEventHook 這種重機制。
        代價方向也對:標題合法變動導致誤判失效,後果只是「暫時不保護」,
        使用者下次點回該視窗就會重新追蹤。"""
        pid = _get_window_pid(hwnd)
        if not pid:
            return None
        try:
            n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(max(0, n) + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, max(0, n) + 1)
            title = buf.value
        except Exception:
            title = ""
        return (pid, _get_class_name_of(hwnd), title)

    def _track(self, hwnd: int, ident=None) -> None:
        self.tracked_user_hwnd = hwnd
        self._tracked_identity = ident or self._window_identity(hwnd)

    def _tracked_still_valid(self) -> bool:
        """[2026-07-26 外審 R2] 只檢查 IsWindow 不夠:視窗在兩次輪詢(300ms)之間關閉、
        HWND 又被【回收】給另一個視窗時,IsWindow 仍為真 → SetForegroundWindow 會把
        焦點搶去那個毫不相干的新視窗。故連 (PID, class) 身分一起比對。"""
        if not self.tracked_user_hwnd:
            return False
        if not ctypes.windll.user32.IsWindow(self.tracked_user_hwnd):
            return False
        if self._tracked_identity is None:
            return False
        return self._window_identity(self.tracked_user_hwnd) == self._tracked_identity

    def _is_hospital_window(self, hwnd: int, cls: str) -> bool:
        """[2026-07-26 審查] 醫院視窗要【class + 行程】兩者都對。

        只比 class 的話,別的 Delphi 程式(class 名稱本來就容易撞)一取得前景就會被
        當成「醫院搶焦點」→ 保護器把使用者正在用的視窗搶回去,反而是它在搶焦點。
        取不到 HIS PID 時一律回 False(= 不做保護)—— 見下方說明。"""
        if cls not in HOSPITAL_WINDOW_CLASSES:
            return False
        if not self._his_pid:
            # [外審 R3] 不可退回「只比 class」:HOSPITAL_WINDOW_CLASSES 裡有 #32770
            # (Windows 標準對話框,任何程式都在用)→ 別的程式一跳存檔/警告框就會被當成
            # 「醫院搶焦點」,保護器反而把使用者正在用的視窗搶走。
            # 認不出 HIS 就【不做保護】(頂多焦點被 HIS 搶走=困擾),絕不亂搶。
            return False
        # [外審] HIS PID 已知時,候選視窗的 PID 取不到【不可】當成醫院視窗 ——
        # 那正是「class 撞名的別程式視窗」最可能發生的情況,放行等於這個修正沒做。
        # 退回只比 class 的後備只適用於「連 HIS PID 都拿不到」。
        return _get_window_pid(hwnd) == self._his_pid

    def start(self):
        # HIS 行程 PID:用來把「醫院視窗」與「剛好同 class 的別程式視窗」分開。
        try:
            his_main = _find_hospital_main_window()
            self._his_pid = _get_window_pid(his_main) if his_main else 0
        except Exception:
            self._his_pid = 0
        # 初始：若 foreground 是非醫院視窗，先記下來（保護它）
        cur = ctypes.windll.user32.GetForegroundWindow()
        if cur and not self._is_hospital_window(cur, _get_class_name_of(cur)):
            self._track(cur)
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="F9_F10_ForegroundProtector", daemon=True)
        self._thread.start()
        logging.info("ForegroundProtector started, tracked=%s",
                     self.tracked_user_hwnd)

    def stop(self):
        self._stop.set()
        logging.info("ForegroundProtector stopped (restored %d times)",
                     self._restore_count)

    def _run(self):
        # [2026-05-25 v15 CPU 優化] 0.1s → 0.3s polling — F11 期間 (10-60s) 跑
        # GetForegroundWindow + GetClassName 每 100ms 沒必要；300ms 仍體感即時
        # 且 restore foreground 不需秒級精度，CPU 用量降 3x。
        POLL_SEC = 0.3
        while not self._stop.is_set():
            try:
                cur = ctypes.windll.user32.GetForegroundWindow()
                if not cur:
                    time.sleep(POLL_SEC)
                    continue
                cur_cls = _get_class_name_of(cur)
                is_hospital = self._is_hospital_window(cur, cur_cls)
                # [2026-07-26 審查] 追蹤的視窗關掉後要【清掉】。舊版只在 restore 前
                # 檢查 IsWindow 卻不清空 —— Windows 會回收 HWND 值,同一個數字之後可能
                # 屬於【別的視窗(甚至 HIS 自己的)】,那時 SetForegroundWindow 就把焦點
                # 拉到一個使用者根本沒在用的視窗。
                if self.tracked_user_hwnd and not self._tracked_still_valid():
                    logging.debug(
                        "ForegroundProtector 追蹤視窗 %s 已關閉或 HWND 被回收 → 清除追蹤",
                        self.tracked_user_hwnd)
                    self.tracked_user_hwnd = 0
                    self._tracked_identity = None
                if is_hospital:
                    # 醫院視窗成為 foreground。如果使用者有追蹤的非醫院視窗，
                    # 就 restore 它。否則 (使用者本來就在醫院視窗) 不動。
                    if self.tracked_user_hwnd:
                        ctypes.windll.user32.SetForegroundWindow(self.tracked_user_hwnd)
                        self._restore_count += 1
                else:
                    # 非醫院視窗 = 使用者「真的」想用的視窗，記下來
                    ident = self._window_identity(cur)
                    if cur != self.tracked_user_hwnd or ident != self._tracked_identity:
                        self._track(cur, ident)
                        logging.debug("ForegroundProtector tracked=%s (%s)",
                                       cur, cur_cls)
            except Exception:
                pass
            time.sleep(POLL_SEC)


# =============================================================================
# F9/F10 Round 4 — popup 開立電子 + 警告對話框 (是)
# =============================================================================
# snapshot (settings/snapshot_20260518_130851.txt) 證實確認對話框是標準
# Windows MessageBox：
#   class = "#32770" (Windows DialogBoxClass)
#   title = "警告"
#   children = 3:
#     Button "是(&Y)" hwnd=??? at (571, 547) ← 要按這個
#     Button "否(&N)" hwnd=??? at (669, 547)
#     Static  "確定沒有病人問題答覆..." at (523, 495)
#
# 對 #32770 標準對話框，PostMessage WM_COMMAND IDYES (=6) 等同按下「是」。
# 比找 Button hwnd 再 click 更乾淨。

IDYES = 6
IDOK = 1
IDCANCEL = 2


def _f9_f10_round4_submit_and_confirm(popup_hwnd: int, label: str = "") -> bool:
    """點 popup 內 開立電子 → 等警告對話框 → 點 是 → 等對話框關。

    若另跳「未滿 18」對話框（同樣是 #32770 但 title 可能不同），也按 是/確定。
    若沒跳對話框（罕見情況），靜默繼續。

    [2026-05-22 v38] 加 timing log 量化每階段延遲，方便 user 跟我們確認
    2-3s 卡頓究竟是 (a) server 自然延遲 (無法優化) 還是 (b) 我們可控的部分。
    """
    t_round_start = time.time()
    # [H1 2026-07-09] 取 popup(確定是 HIS 視窗)的 PID,後續只對【同一 HIS 行程】的
    # #32770 對話框自動按「是」—— 避免 10s 等待窗內別的程式跳出的標準對話框(存檔/刪除/
    # 警告)被誤按「是」而造成文書/資料事故。
    # [F3 audit 2026-07-12] PID 取不到改 fail-closed(原本退回舊 fail-open 行為):require_pid=0
    # 會對【任一行程】的 #32770 自動按是,萬一是別程式的存檔/刪除框即釀事故。popup_hwnd 歷經
    # round1-3 必為有效視窗,取不到 PID 幾乎不可能;真發生時不自動確認、交醫師手動按「是」。
    popup_pid = _get_window_pid(popup_hwnd)
    # Step A: 點 popup 內的 開立電子 button (async)
    if not _click_button_by_text(popup_hwnd, "開立電子"):
        logging.warning("[%s] popup 找不到 開立電子 button", label)
        return False
    t_clicked = time.time()
    logging.info("[%s] 已點 popup 開立電子 (+%.0fms)，等警告對話框",
                  label, (t_clicked - t_round_start) * 1000)
    if not popup_pid:
        logging.warning(
            "[%s] 無法取得同意書 popup 的 HIS 行程 PID → 不自動確認 #32770 警告框"
            "(fail-closed,避免誤按別程式對話框),請醫師手動按「是」", label)
        # [2026-07-26 審查] 這裡是【交給醫師手動】,不是流程完成 —— 回 True 會讓呼叫端
        # 記「整段 F9/F10 流程完成」、UI 顯示「操作完成」,醫師看到就走了。回 False。
        return False

    # Step B: 等警告對話框出現 (class #32770)
    # title 可能是 "警告" 或其他變體，用 class 即可
    dlg = _wait_for_window("#32770", title_kw="", timeout=10,
                            exclude_hwnd=popup_hwnd, require_pid=popup_pid)
    t_dlg_appeared = time.time()
    if not dlg:
        # [2026-07-26 審查] 「可能直接送出」是推測。程式確知的只有「沒看到警告框」——
        # 用可觀察的事實(popup 有沒有關)來判定,不用推測當成功。
        logging.info("[%s] 沒等到警告對話框,改以同意書 popup 是否關閉判定", label)
        return _f9_f10_wait_consent_popup_closed(popup_hwnd, label=label)
    server_resp_ms = (t_dlg_appeared - t_clicked) * 1000
    logging.info("[%s] 警告對話框 hwnd=%s (server 處理 %.0fms — 自然延遲)",
                  label, dlg, server_resp_ms)
    time.sleep(0.05)  # 30ms+50ms ≈ 80ms 總 latency；舊版 100ms+300ms = 400ms
    check_stop()

    # Step C: 對對話框 PostMessage WM_COMMAND IDYES
    # 也可以 _post_click_to_control 找 "是(&Y)" button，但對標準 #32770
    # 對話框 WM_COMMAND IDYES 是最乾淨的方式。
    WM_COMMAND = 0x0111
    ctypes.windll.user32.PostMessageW(dlg, WM_COMMAND, IDYES, 0)
    t_idyes_posted = time.time()
    logging.info("[%s] 已 PostMessage WM_COMMAND IDYES (=是) 給對話框", label)

    # 等對話框關 (30ms poll → 對話框關閉延遲最多 30ms)
    # [2026-07-27 外審] 迴圈的離開條件也要用可見性 —— 只看 IsWindow 的話,
    # Delphi 保留表單物件時每次都會白等滿 5 秒,而且下面還會把它記成
    # 「server 寫入時間 5000ms」(把等待誤植成伺服器耗時)。
    end_t = time.time() + 5
    while time.time() < end_t:
        _u32 = ctypes.windll.user32
        if not _u32.IsWindow(dlg) or not _u32.IsWindowVisible(dlg):
            break
        time.sleep(0.03)
        check_stop()
    t_dlg_closed = time.time()
    dlg_close_ms = (t_dlg_closed - t_idyes_posted) * 1000
    # [2026-07-26 審查] 迴圈也可能是【逾時】才離開 —— 那代表「是」沒被接受,
    # 舊版照樣印「已關」並繼續往下走到 return True。要先確認它真的關了。
    if (ctypes.windll.user32.IsWindow(dlg)
            and ctypes.windll.user32.IsWindowVisible(dlg)):
        logging.warning(
            "[%s] 警告對話框送出 IDYES 後 5 秒仍未關閉(hwnd=%s)→ 無法確認已送出,"
            "回報未完成,請醫師確認同意書狀態", label, dlg)
        return False
    logging.info("[%s] 警告對話框已關 (是→關 %.0fms — server 寫入時間)",
                  label, dlg_close_ms)

    # Step D: 等等看是否還有「未滿 18」之類的後續對話框
    # [2026-05-22 v33] 從硬 sleep 0.4s 改 event-driven poll — 三個 exit 條件：
    #   (a) popup_hwnd 已消失 → 同意書送出完成，無第二 dialog → 立刻 return
    #   (b) 偵測到 dlg2 出現 → 跳出 poll 進入處理
    #   (c) 0.5s 超時 → 認定沒有第二 dialog
    # 常見情況 (無第二 dialog) 通常 50-200ms popup 就消失 → 省 200-350ms。
    dlg2 = 0
    poll_deadline = time.time() + 0.5
    while time.time() < poll_deadline:
        _u32 = ctypes.windll.user32
        if not _u32.IsWindow(popup_hwnd) or not _u32.IsWindowVisible(popup_hwnd):
            logging.info("[%s] popup 已關 → 無第二 dialog 需處理", label)
            return True
        dlg2 = _find_window_by_class_title(
            "#32770", "", exclude_hwnd=popup_hwnd, require_pid=popup_pid,
            exclude_hwnds=(dlg,) if dlg else ())   # 排除已處理的第一個對話框,避免重複轟
        if dlg2:
            break
        time.sleep(0.05)
        check_stop()

    if dlg2:
        logging.info("[%s] 偵測到第二個對話框 hwnd=%s (可能是未滿 18)", label, dlg2)
        # 同樣送 IDYES（IDOK=1 也試）
        ctypes.windll.user32.PostMessageW(dlg2, WM_COMMAND, IDYES, 0)
        time.sleep(0.15)
        # IDOK 備援（某些對話框「確定」是 IDOK 不是 IDYES）
        ctypes.windll.user32.PostMessageW(dlg2, WM_COMMAND, IDOK, 0)
        end_t = time.time() + 5
        while time.time() < end_t:
            _u32 = ctypes.windll.user32
            if not _u32.IsWindow(dlg2) or not _u32.IsWindowVisible(dlg2):
                break
            time.sleep(0.05)
        if (ctypes.windll.user32.IsWindow(dlg2)
                and ctypes.windll.user32.IsWindowVisible(dlg2)):
            # [外審 R3] 已知有一個確認框沒被解掉 → 不可回報成功。即使同意書 popup
            # 剛好也關了(可能是別的原因),「還有確認框開著」本身就是未完成的事實。
            logging.warning(
                "[%s] 第二個對話框送出 IDYES/IDOK 後仍未關閉(hwnd=%s)→ 回報未完成,"
                "請醫師確認該對話框與同意書狀態", label, dlg2)
            return False
        logging.info("[%s] 第二個對話框處理完", label)
    return _f9_f10_wait_consent_popup_closed(popup_hwnd, label=label)


def _f9_f10_wait_consent_popup_closed(popup_hwnd: int, *, label: str = "",
                                      timeout: float = 5.0) -> bool:
    """[2026-07-26 審查 ★假成功★] 等同意書 popup 真的關閉 —— 這是本流程唯一可觀察的
    「送出完成」訊號(上面 poll 的 exit 條件 (a) 就是這樣判定的)。

    舊版最後無條件 `return True`:警告框沒關、第二個對話框沒關、popup 還開著,
    通通回報成功 → 呼叫端記「Round 4 完成 (整段 F9/F10 流程完成)」、UI 顯示「操作完成」。
    醫師看到完成訊息就走了,同意書其實沒送出 —— 故障與正常長得一模一樣。
    """
    # [2026-07-27 實機修正] 判定「關閉」要看【可見性】—— Delphi modal form 關閉多半只是
    # Hide,IsWindow 會永遠是真。只看 IsWindow 會讓這裡必定逾時 → 每次都回報
    # 「同意書未送出」的假警報(與片語 popup 同一個地雷,同批修)。
    end_t = time.time() + max(0.0, timeout)
    while time.time() < end_t:
        _u32 = ctypes.windll.user32
        if (not _u32.IsWindow(popup_hwnd)
                or not _u32.IsWindowVisible(popup_hwnd)):
            return True
        time.sleep(0.05)
        check_stop()
    logging.warning(
        "[%s] 同意書 popup 在 %.1fs 後仍開著(hwnd=%s)→ 無法確認已送出,回報未完成。"
        "請醫師確認同意書狀態", label, timeout, popup_hwnd)
    return False


def _find_page_control_by_tab_set(or_hwnd: int, expected_tabs: list) -> int:
    """找 TPageControl 的直系 TTabSheet text 集合『包含』所有 expected_tabs
    的那個。視窗裡可能有很多 nested PageControl（snapshot 顯示 29 個），
    用這個判斷篩出『正確那個』，不會誤觸隱藏的 nested tab。"""
    page_controls = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            if cls_buf.value == "TPageControl":
                page_controls.append(child)
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(or_hwnd, cb, 0)

    expected_set = set(expected_tabs)
    for pc in page_controls:
        sheets = _enum_direct_children(pc, "TTabSheet")
        texts = {_get_window_text(s) for s in sheets}
        # 必須【完整包含】所有 expected_tabs（允許多）
        if expected_set.issubset(texts):
            logging.info("_find_page_control: pc=%s sheets_texts=%s",
                          pc, sorted(texts))
            return pc
    return 0


def _send_message_timeout(hwnd: int, msg: int, wparam: int, lparam: int,
                           timeout_ms: int = 2000) -> int:
    """SendMessage with timeout — 防止對方視窗 hang 住卡死我們的 thread。
    SMTO_ABORTIFHUNG=0x0002 | SMTO_NORMAL=0x0000.

    [fix] 結果用 c_size_t（=DWORD_PTR，64 位元下 8 bytes）。原因：
    ctypes.windll.user32 是 process 全域共用物件，cmuh_common.abbrev_engine 的
    原生欄位取代會把 SendMessageTimeoutW.argtypes[6] 設成 POINTER(c_size_t)。
    一旦縮寫功能（使用者多半開著）碰過原生欄位，這裡若用 c_long → byref 型別
    不符 → ctypes.ArgumentError（症狀：F9/F10 點「局麻」radio 時整個流程當掉，
    且與螢幕解析度無關）。用 c_size_t 對「有設/沒設 argtypes」兩種情況都正確。"""
    return _send_message_timeout_ex(hwnd, msg, wparam, lparam,
                                    timeout_ms=timeout_ms)[1]


# Kernel32 argtypes 顯式設定 — 64-bit Python ctypes 預設把指標當 c_int (4 bytes)
# 會截斷高位址，VirtualFreeEx 拿錯 address → 漏 4KB。設成 c_void_p (8 bytes) 才對。
_kernel32 = ctypes.windll.kernel32
try:
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID,
                                          ctypes.c_size_t, wintypes.DWORD,
                                          wintypes.DWORD]
    _kernel32.VirtualAllocEx.restype = wintypes.LPVOID
    _kernel32.VirtualFreeEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID,
                                         ctypes.c_size_t, wintypes.DWORD]
    _kernel32.VirtualFreeEx.restype = wintypes.BOOL
    _kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID,
                                              wintypes.LPVOID, ctypes.c_size_t,
                                              ctypes.POINTER(ctypes.c_size_t)]
    _kernel32.ReadProcessMemory.restype = wintypes.BOOL
    _kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID,
                                               wintypes.LPVOID, ctypes.c_size_t,
                                               ctypes.POINTER(ctypes.c_size_t)]
    _kernel32.WriteProcessMemory.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL
except Exception:
    logging.debug("kernel32 argtypes 設定失敗", exc_info=True)


# user32.SendMessageTimeoutW 權威簽章 — ctypes.windll.user32 是 process 全域共用
# 物件，cmuh_common.abbrev_engine 也會（lazy）設定同一個函式的 argtypes。這裡在
# main.py 匯入時就設成「與 abbrev_engine 完全相同」的簽章，讓 _send_message_timeout
# 與跨行程 TCM_GETITEMRECT 不論縮寫功能有沒有先跑過都行為一致。
#   第 7 參數 = POINTER(c_size_t)，配 byref(c_size_t) 結果（見 _send_message_timeout）。
#   lParam = c_ssize_t：才容得下 >2^31 的跨行程位址（remote_addr）；若沒設 argtypes
#   ctypes 預設把它當 c_int → OverflowError → 同意書(F9/F10)分頁矩形抓不到、靜默退回估算。
try:
    ctypes.windll.user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    ]
    ctypes.windll.user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t
except Exception:
    logging.debug("user32 SendMessageTimeoutW argtypes 設定失敗", exc_info=True)


def _get_tab_item_rect_cross_process(tab_hwnd: int, item_index: int):
    """[2026-05-22 任務 B] Cross-process TCM_GETITEMRECT — 抓 tab N 的精準
    client rect。回傳 (left, top, right, bottom) 或 None。

    TCM_GETITEMRECT 的 lParam 是「目標 process 位址空間」的 RECT pointer。
    本 process 直接傳本地 pointer 會段錯誤。正規做法：
      1. OpenProcess (VM_OPERATION|VM_READ|VM_WRITE)
      2. VirtualAllocEx 在目標 process 配 16 bytes (RECT)
      3. SendMessageTimeoutW 用 remote_addr 當 lParam (帶 timeout 防 hang)
      4. ReadProcessMemory 從 remote 讀 RECT 回本地
      5. VirtualFreeEx + CloseHandle

    任一步失敗 → None，呼叫端 fallback 估算座標。

    為何要這個：估算座標 (105, 12) 在不同 DPI / 字體 / Delphi 設計下會落空，
    特別是 1920x1080。精準 rect 才能保證 click 落在正確 tab header。
    """
    PROCESS_VM_OPERATION = 0x0008
    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    MEM_COMMIT = 0x1000
    MEM_RELEASE = 0x8000
    PAGE_READWRITE = 0x04
    TCM_GETITEMRECT = 0x130A

    pid = wintypes.DWORD()
    try:
        ctypes.windll.user32.GetWindowThreadProcessId(
            tab_hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        process = _kernel32.OpenProcess(
            PROCESS_VM_OPERATION | PROCESS_VM_READ | PROCESS_VM_WRITE,
            False, pid.value)
        if not process:
            return None
        remote_addr = None
        try:
            rect_size = ctypes.sizeof(wintypes.RECT)
            remote_addr = _kernel32.VirtualAllocEx(
                process, None, rect_size, MEM_COMMIT, PAGE_READWRITE)
            if not remote_addr:
                return None
            # 用 timeout 版避免 cross-process call hang
            # c_size_t（DWORD_PTR）：見 _send_message_timeout 說明（全域 argtypes 污染）
            result = ctypes.c_size_t(0)
            SMTO_ABORTIFHUNG = 0x0002
            ret = ctypes.windll.user32.SendMessageTimeoutW(
                tab_hwnd, TCM_GETITEMRECT, item_index, remote_addr,
                SMTO_ABORTIFHUNG, 1500, ctypes.byref(result))
            if ret == 0 or not result.value:
                return None
            local_rect = wintypes.RECT()
            bytes_read = ctypes.c_size_t()
            ok = _kernel32.ReadProcessMemory(
                process, remote_addr, ctypes.byref(local_rect),
                rect_size, ctypes.byref(bytes_read))
            if not ok:
                return None
            return (local_rect.left, local_rect.top,
                     local_rect.right, local_rect.bottom)
        finally:
            if remote_addr:
                try:
                    _kernel32.VirtualFreeEx(process, remote_addr, 0, MEM_RELEASE)
                except Exception:
                    pass
            try:
                _kernel32.CloseHandle(process)
            except Exception:
                pass
    except Exception:
        logging.debug("_get_tab_item_rect_cross_process 例外", exc_info=True)
        return None


def _send_wm_notify_tcn_selchange(tabctrl_hwnd: int) -> bool:
    """[2026-05-22 v29] 跨 process 對 TabCtrl 的 parent 發 WM_NOTIFY TCN_SELCHANGE
    強制 Delphi VCL TPageControl swap ActivePage。

    為何要這個：cross-process PostMessage WM_LBUTTONDOWN 到 TabCtrl 雖然視覺
    切到 target tab，但有時 Delphi VCL 的 CNNotify 沒收到對應 TCN_SELCHANGE
    (timing / message order / reflect 問題) → ActivePage 不 swap → 下方 radio
    區還是舊 tab → 開立電子 submit 錯 radio。

    機制：
      1. TabCtrl 子控制項，發 WM_NOTIFY 必須給「parent」(form)，由 form 的
         WndProc reflect 回 TabCtrl 自己的 CN_NOTIFY → TPageControl.CNNotify
         處理 → SetActivePage。
      2. NMHDR struct = {hwndFrom, idFrom, code}。64-bit: 8 + 8 + 4 padded
         to 16 (struct alignment) = 24 bytes 安全。
      3. NMHDR pointer 必須是 target process 的位址 → VirtualAllocEx +
         WriteProcessMemory。
    """
    WM_NOTIFY = 0x004E
    TCN_FIRST = 0xFFFFFDDA  # -550 unsigned
    TCN_SELCHANGE = (TCN_FIRST - 1) & 0xFFFFFFFF  # -551 unsigned = 0xFFFFFDD9
    PROCESS_VM_OPERATION = 0x0008
    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    MEM_COMMIT = 0x1000
    MEM_RELEASE = 0x8000
    PAGE_READWRITE = 0x04

    try:
        parent = ctypes.windll.user32.GetParent(tabctrl_hwnd)
        if not parent:
            logging.debug("_send_wm_notify_tcn_selchange: 找不到 TabCtrl parent")
            return False
        ctrl_id = ctypes.windll.user32.GetDlgCtrlID(tabctrl_hwnd)
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(tabctrl_hwnd, ctypes.byref(pid))
        if not pid.value:
            return False
        process = _kernel32.OpenProcess(
            PROCESS_VM_OPERATION | PROCESS_VM_READ | PROCESS_VM_WRITE,
            False, pid.value)
        if not process:
            return False
        remote_addr = None
        try:
            # NMHDR 在 x64 是 24 bytes (HWND=8, UINT_PTR=8, UINT=4+pad=8)
            class NMHDR(ctypes.Structure):
                _fields_ = [("hwndFrom", wintypes.HWND),
                             ("idFrom", ctypes.c_void_p),  # UINT_PTR
                             ("code", ctypes.c_uint)]
            nmhdr = NMHDR()
            nmhdr.hwndFrom = tabctrl_hwnd
            nmhdr.idFrom = ctrl_id
            nmhdr.code = TCN_SELCHANGE
            sz = ctypes.sizeof(NMHDR)
            remote_addr = _kernel32.VirtualAllocEx(
                process, None, sz, MEM_COMMIT, PAGE_READWRITE)
            if not remote_addr:
                return False
            written = ctypes.c_size_t()
            ok = _kernel32.WriteProcessMemory(
                process, remote_addr, ctypes.byref(nmhdr), sz,
                ctypes.byref(written))
            if not ok:
                return False
            # 發給 parent (form)，form 收到後 reflect CN_NOTIFY 給 TabCtrl，
            # TPageControl.CNNotify 看到 TCN_SELCHANGE → SetActivePage
            _send_message_timeout(parent, WM_NOTIFY, ctrl_id, remote_addr,
                                    timeout_ms=1500)
            return True
        finally:
            if remote_addr:
                try:
                    _kernel32.VirtualFreeEx(process, remote_addr, 0, MEM_RELEASE)
                except Exception:
                    pass
            try:
                _kernel32.CloseHandle(process)
            except Exception:
                pass
    except Exception:
        logging.debug("_send_wm_notify_tcn_selchange 例外", exc_info=True)
        return False


def _switch_tab_by_text(or_hwnd: int, tab_text: str) -> tuple[bool, int]:
    """切到指定 text 的 TTabSheet。回傳 (success, target_sheet_hwnd)。

    [2026-05-22 v29 重寫] 解決 v27/v28「上方 tab strip 切了但 ActivePage 不 swap」
    bug — F9/F10 開立電子產出錯誤同意書 (微小皮膚移植 而非 預期類型)。

    Root cause v28：
      v28 在 PostMessage mouse click 之後立刻 SendMessage TCM_SETCURSEL。
      SendMessage 同步先抵達 → tab strip idx 已是 target_idx。然後 mouse
      click 才被 TabCtrl 處理 → HitTest 看到 idx 沒變 → 不發 TCN_SELCHANGE
      → TPageControl.CNNotify 沒被叫 → ActivePage 不 swap。

    v29 修法：
      1. 只送 mouse click，不再事後 TCM_SETCURSEL 蓋掉 SELCHANGE。
      2. 驗證用 z-order — Delphi VCL TPageControl 切 ActivePage 時把 active
         TTabSheet 拉到 Z-order 最上。_enum_direct_children 用 GW_HWNDNEXT
         走 Z-order → sheets[0] 就是 active sheet。實測 snapshot 證實。
         不再用 IsWindowVisible (3 個 sheet 可能都 VISIBLE，不分 active)。
      3. 失敗 fallback：跨 process VirtualAllocEx 配 NMHDR + SendMessage
         WM_NOTIFY TCN_SELCHANGE 給 TabCtrl 的 parent，強制觸發
         TPageControl.CNNotify → SetActivePage。
      4. target_sheet hwnd 用 text 比對 (不靠 array index，避免 Z-order 亂)

    回傳 (True, target_sheet_hwnd) 表示 sheet 找到；success 是否 ActivePage
    真的 swap 寫在 log。即使 swap 失敗，caller 仍可用 target_sheet 做 scope
    search — 但 開立電子 行為依視覺 ActivePage 決定 → 失敗會送錯同意書。
    """
    TAB_DISPLAY_ORDER = ["手術", "手術及治療", "檢查"]
    pc = _find_page_control_by_tab_set(or_hwnd, TAB_DISPLAY_ORDER)
    if not pc:
        logging.warning("_switch_tab: 找不到 包含 3 個 tab 的 PageControl")
        return False, 0
    sheets = _enum_direct_children(pc, "TTabSheet")
    # target_sheet: 用 text 比對找 hwnd (給 caller scope)
    target_sheet = 0
    for s in sheets:
        try:
            if _get_window_text(s) == tab_text:
                target_sheet = s
                break
        except Exception:
            continue
    if not target_sheet:
        logging.warning("_switch_tab: PageControl 內找不到 text='%s' 的 sheet", tab_text)
        return False, 0
    # target_idx: 顯示位置 (= TabCtrl 內部 idx)
    try:
        target_idx = TAB_DISPLAY_ORDER.index(tab_text)
    except ValueError:
        logging.warning("_switch_tab: tab_text='%s' 不在 TAB_DISPLAY_ORDER", tab_text)
        return False, 0
    logging.info("_switch_tab: pc=%s 顯示位置 idx=%d (tab=%s) target_sheet=%s",
                  pc, target_idx, tab_text, target_sheet)

    def _do_mouse_click():
        item_rect = _get_tab_item_rect_cross_process(pc, target_idx)
        if item_rect:
            cx = (item_rect[0] + item_rect[2]) // 2
            cy = (item_rect[1] + item_rect[3]) // 2
            logging.info("_switch_tab: TCM_GETITEMRECT 精準 rect=%s 中心=(%d,%d)",
                          item_rect, cx, cy)
            _post_click_to_control(pc, client_x=cx, client_y=cy)
            return
        # Fallback: 估算 (1280x1024 經驗值)
        est_x = {0: 30, 1: 105, 2: 195}.get(target_idx, 30 + target_idx * 75)
        est_y = 12
        logging.info("_switch_tab: 估算 click client=(%d,%d) [fallback]",
                      est_x, est_y)
        _post_click_to_control(pc, client_x=est_x, client_y=est_y)

    def _is_target_active() -> bool:
        """ActivePage 真切到 target 的可靠判定：z-order 最上 sheet == target_sheet。
        Delphi VCL TPageControl.SetActivePage 會 BringWindowToTop(新 page)
        → EnumChildWindows(GW_HWNDNEXT) 走 Z-order → sheets[0] 就是 active。"""
        try:
            cur_sheets = _enum_direct_children(pc, "TTabSheet")
            return bool(cur_sheets) and cur_sheets[0] == target_sheet
        except Exception:
            return False

    # 第一輪：純 mouse click，不要事後 TCM_SETCURSEL 蓋掉 SELCHANGE
    _do_mouse_click()
    end_t = time.time() + 0.8
    success = False
    while time.time() < end_t:
        if _is_target_active():
            success = True
            break
        time.sleep(0.05)

    if not success:
        # 第二輪 fallback：跨 process WM_NOTIFY TCN_SELCHANGE 強制 swap ActivePage
        logging.warning("_switch_tab: mouse click 後 800ms 內 ActivePage 沒切，"
                          "fallback 用 WM_NOTIFY TCN_SELCHANGE")
        TCM_SETCURSEL = 0x130C
        # 先把 tab strip 對齊 (純視覺，無 SELCHANGE)，再強制發 SELCHANGE
        _send_message_timeout(pc, TCM_SETCURSEL, target_idx, 0, timeout_ms=1000)
        sent = _send_wm_notify_tcn_selchange(pc)
        logging.info("_switch_tab: WM_NOTIFY TCN_SELCHANGE %s",
                      "已送出" if sent else "送出失敗")
        end_t = time.time() + 0.8
        while time.time() < end_t:
            if _is_target_active():
                success = True
                break
            time.sleep(0.05)

    if success:
        logging.info("_switch_tab: ActivePage 已切到 target_sheet (z-order 驗證通過)")
    else:
        logging.warning("_switch_tab: ActivePage 切換失敗 — 視覺仍可能在錯 tab，"
                          "開立電子可能 submit 錯誤頁面 → 回傳 success=False 讓 caller 中止")
    # [H3 2026-07-09] 第一個回傳值改回報【ActivePage 是否真的切成功】,不再永遠 True。
    # 開立電子的 submit 依【視覺 ActivePage】決定,swap 失敗仍送出=歷史上的「微小皮膚移植」
    # 錯誤同意書事故(v27/v28)。改成失敗即讓 caller 中止、交人工開立,寧可不自動也不送錯。
    return success, target_sheet


def _click_radio_by_text(parent_hwnd: int, text_keyword: str) -> bool:
    """找 TGroupButton text 含 keyword → click 中心。TGroupButton 在
    Delphi 是 RadioGroup 的內部 child；BM_CLICK 對 TGroupButton 不可靠，
    用 mouse click 較穩。"""
    radio = _find_descendant_by_class_text(parent_hwnd, "TGroupButton",
                                             text_keyword)
    if not radio:
        return False
    return _click_control_center(radio)


# =============================================================================
# F9/F10 Round 3 — 片語選擇 popup (TfrmOrrSentence)
# =============================================================================
# user 觀察 (2026-05-18) row index 對應：
#   所患疾病 popup 列表 (固定順序所有電腦一致)：
#     [0] 皮膚疾患       ← F10 用這個
#     [1] 指甲內生
#     [2] 皮膚角化症
#     [3] 皮膚腫瘤       ← F9 用這個
#     [4] 血管瘤
#     ...
#   手術原因 popup 列表：
#     [0] 治療           ← F9 用這個
#     [1] 確診           ← F10 用這個
#     [2] 改善
#     [3] 外觀改善
#
# popup 結構：
#   TfrmOrrSentence (popup, 850x600)
#     ├── TPanel (top toolbar)
#     │   ├── TButton "帶回" ← 確認選擇 + 關閉 popup
#     │   └── TButton "離開"
#     └── TPageControl → TTabSheet → TStringAlignGrid ← phrase 列表


def _select_phrase_and_return(片語_btn_hwnd: int, row_idx: int,
                                label: str = "") -> bool:
    """單一片語欄位流程：點片語按鈕 → 等 popup → grid VK_DOWN N 次 →
    點帶回 → 等 popup 關。

    Default 高亮列 = row 0（user 觀察）。若 row_idx > 0 就 VK_DOWN row_idx 次。
    """
    # [2026-07-26 審查] 同 TOrMain:先記下已存在的片語 popup 與 HIS PID,只認新開的。
    # PID 取自片語按鈕本身 —— 它是同意書 popup 的子控件,必屬 HIS 行程。
    _his_pid = _get_window_pid(片語_btn_hwnd)
    if not _his_pid:
        logging.warning("[%s] 取不到片語按鈕的 HIS 行程 PID → 不自動選片語"
                        "(fail-closed,避免選到別行程的片語視窗),請醫師手動操作", label)
        return False
    _stale_phrase = _collect_windows_by_class("TfrmOrrSentence", "請選擇片語",
                                              require_pid=_his_pid)
    if _stale_phrase:
        logging.warning("[%s] 點片語前已存在 %d 個片語 popup %s → 一律排除,只認新開的",
                        label, len(_stale_phrase), _stale_phrase)
    # 點 片語 button (async, opens TfrmOrrSentence popup)
    if not _post_click_to_control(片語_btn_hwnd):
        logging.warning("[%s] 點 片語 button 失敗", label)
        return False
    logging.info("[%s] 已點 片語 button hwnd=%s", label, 片語_btn_hwnd)

    # Wait for 片語 popup (timeout 8s)
    phrase_popup = _wait_for_window("TfrmOrrSentence",
                                      title_kw="請選擇片語", timeout=8,
                                      require_pid=_his_pid,
                                      exclude_hwnds=_stale_phrase)
    if not phrase_popup:
        logging.warning("[%s] 等不到 TfrmOrrSentence popup", label)
        return False
    logging.info("[%s] 片語 popup hwnd=%s", label, phrase_popup)
    # [2026-05-22 v31] 從硬 sleep 0.4s 改成 event-driven poll — 等 grid 出現代表
    # popup 已 paint。實測通常 50-150ms 就有 grid，省 250-350ms。
    grid = 0
    paint_deadline = time.time() + 1.0
    while time.time() < paint_deadline:
        grids = _enum_class_in_window(phrase_popup, "TStringAlignGrid")
        if grids:
            grid = grids[0][0]
            break
        time.sleep(0.03)
        check_stop()
    if not grid:
        logging.warning("[%s] popup 內 1.0s 內找不到 TStringAlignGrid", label)
        return False
    logging.info("[%s] grid hwnd=%s", label, grid)

    # Navigate to row_idx by sending VK_DOWN (default selected = row 0)
    # [2026-05-22 v31] interval 0.05→0.03 (省 ~40-90ms 每次)；post-VK_DOWN
    # 0.2→0.08 (省 120ms)。Delphi TStringAlignGrid 對 VK_DOWN 即時反應。
    VK_DOWN = 0x28
    if row_idx > 0:
        # ★[2026-08-01 外部 review P1-05] 送鍵不可以「送出去就當成功」★
        #   原本忽略每一次 PostMessageW 的回傳，然後無條件 log
        #   「已 VK_DOWN N 次 → row N」再按「帶回」。少送一次就選到【上一列】的
        #   片語，然後照樣帶回並在 Round 4 送出同意書 —— 寫錯病歷等級的後果。
        seq = _send_key_to_window(grid, VK_DOWN, count=row_idx, interval=0.03)
        if not seq.complete:
            # ★不可以按「帶回」★ 現在 grid 停在哪一列是未知的。
            #   popup 保留著不關，讓醫師看得到並自己選。
            logging.warning("[%s] ★方向鍵沒有全部送出，選取列位置未知 → 不按「帶回」★"
                            " %s", label, seq.describe())
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label} 片語選列", main_hwnd=phrase_popup,
                target="grid:TStringAlignGrid",
                value=_EvMeasure(requested=seq.requested,
                                 keydown=seq.keydown_posted,
                                 keyup=seq.keyup_posted),
                outcome=_LEDGER_FAILED, detail=_EvReason("send_failed"))
            return False
        # ★措辭鐵律★ 我們確知的是「N 次方向鍵都送出去了」，不是「grid 在第 N 列」——
        #   `TStringAlignGrid` 的選取列讀不回來（Delphi owner-draw，沒有標準訊息），
        #   所以這裡只能陳述送出的事實。
        logging.info("[%s] grid 已送出 %d 次 VK_DOWN（選取列無法回讀，"
                     "預期 row %d）", label, row_idx, row_idx)
        time.sleep(0.08)
    else:
        logging.info("[%s] row=0 (default highlight)，無需 VK_DOWN", label)
    check_stop()

    # 點 帶回 button (async)
    if not _click_button_by_text(phrase_popup, "帶回"):
        logging.warning("[%s] popup 內找不到 帶回 button", label)
        return False
    logging.info("[%s] 已點 帶回", label)

    # 等 popup 關閉 —— [2026-07-26 審查] 要等【這一個 hwnd】關,不可用 class 全域找:
    #  (a) 殘留的舊 popup 會讓全域查詢一直有結果 → 每個片語都白等滿 5 秒,最後還回 True;
    #  (b) 沒關成功卻回 True → 片語根本沒帶回,流程照樣進 Round 4 送出同意書。
    # [2026-07-27 實機修正 ★F9/F10 全面卡住★] 判定「關閉」必須看【可見性】,不是視窗物件
    # 是否被銷毀。Delphi 的 modal form 關閉時多半只是 Hide(表單物件留著重用)→
    # `IsWindow(hwnd)` 永遠是真 → 這個迴圈必定跑滿 5 秒 → Round 3 一律判失敗 →
    # F9/F10 從此都停在「片語沒選成,交醫師手動確認」。
    # 舊版用 `_find_window_by_class_title` 之所以會過,正是因為它內部會跳過
    # 不可見視窗(IsWindowVisible)—— 我 2026-07-26 改成只看 IsWindow 時弄丟了這個語意。
    # 這裡保留「只看這一個 hwnd」的改進(不會被殘留的別的 popup 誤導),
    # 但把條件改回「這個 hwnd 不再可見」= 已關閉。
    end_t = time.time() + 5
    while time.time() < end_t:
        _u32 = ctypes.windll.user32
        if (not _u32.IsWindow(phrase_popup)
                or not _u32.IsWindowVisible(phrase_popup)):
            logging.info("[%s] 片語 popup 已關閉", label)
            return True
        time.sleep(0.1)
        check_stop()
    logging.warning("[%s] 片語 popup(hwnd=%s)未在 5 秒內關閉 → 片語可能沒帶回,"
                    "回報未完成,交醫師確認", label, phrase_popup)
    return False


def _f9_f10_round3_phrases(popup_hwnd: int, row_所患: int, row_手術: int,
                              label: str = "") -> bool:
    """對 popup 內 2 個片語欄位依序執行選擇流程。

    row_所患: 所患疾病 popup 內目標 row (從 0 開始)
    row_手術: 手術原因 popup 內目標 row (從 0 開始)
    """
    # 用 EXACT text="片語" 過濾，避免抓到 "單張片語"（同 class TButton、x 差
    # 1 px、sort 順序不穩，曾誤抓 row2 單張片語當成 row3 片語，導致誤填
    # 實施手術名稱）
    pien = _find_descendants_by_exact_text(popup_hwnd, "TButton", "片語")
    if len(pien) < 3:
        logging.warning("[%s] 找不到 3 個 text='片語' 的 button (找到 %d 個)",
                         label, len(pien))
        return False
    btn_所患 = pien[0][0]    # row 1 (y 最小)
    # pien[1] = 實施手術名稱旁邊 (不用)
    btn_手術 = pien[2][0]    # row 3 (y 最大)
    logging.info("[%s] 片語 buttons (text='片語'): 所患=%s 手術=%s",
                  label, btn_所患, btn_手術)

    # Step A: 所患疾病 片語
    if not _select_phrase_and_return(btn_所患, row_所患,
                                       label=label + "/所患疾病片語"):
        return False
    # [2026-05-22 v31] 0.3→0.12s — Tfm_agree popup 重 paint 新值通常 < 100ms
    time.sleep(0.12)

    # Step B: 手術原因 片語
    if not _select_phrase_and_return(btn_手術, row_手術,
                                       label=label + "/手術原因片語"):
        return False
    # [2026-05-22 v31] 0.3→0.08s — Round 4 接著 _f9_f10_round4 也有自己的等待
    time.sleep(0.08)
    return True


# =============================================================================
# F9/F10 Round 2 — popup 視窗 (Tfm_agree) 內操作
# =============================================================================
# Popup class = "Tfm_agree", title 含 "列印同意"
# 結構（snapshot 2026-05-18）：
#   3 個 TEdit 直系子（top-to-bottom 排序）：
#     [0] 所患疾病     popup-rel y=53  (要清空)
#     [1] 實施手術名稱  popup-rel y=109 (read-only，不動)
#     [2] 手術原因     popup-rel y=170 (要清空)
#   3 個 TGroupButton 在麻醉方式 group y=694 (popup-rel 526):
#     leftmost  = 全麻
#     middle    = 半麻
#     rightmost = 局麻  (F9/F10 都要勾)
#   popup 內 開立電子 TButton text="開立電子"
#
# Round 2 只做「清空 + 勾局麻」，不點 片語 也不按 開立電子（保留給 user 手動
# 操作 + 後續 Round 3/4 加自動化）。


def _clear_edit_text(edit_hwnd: int) -> bool:
    """把 TEdit 內容設為空字串。用 WM_SETTEXT 空字串。

    對 Delphi TEdit，Text property 讀取走 GetWindowText，所以 WM_SETTEXT 空
    立刻反映在 Text 上，server 送單時拿到空字串。

    比 「click + Ctrl+A + Delete」乾淨：不會動到 IME 跟焦點。"""
    if not edit_hwnd:
        return False
    # [stability] 走帶逾時的 WM_SETTEXT(SMTO_ABORTIFHUNG)：F9/F10 round2 清空欄位
    # 在 hotkey 工作緒上，原裸 SendMessageW 遇醫院 app 凍住會無限期阻塞 → 永久
    # 鎖死全部熱鍵。
    _wm_settext_timeout(edit_hwnd, "")
    return True


def _f9_f10_round2_popup_actions(popup_hwnd: int, label: str = "") -> bool:
    """popup 開啟後執行：清空 所患疾病 + 清空 手術原因 + 勾 局麻。

    依 (top, left) 排序的 enumeration 找控制項位置，跟解析度無關。"""
    edits = _enum_class_in_window(popup_hwnd, "TEdit")
    logging.info("[%s] popup TEdit count=%d", label, len(edits))
    if len(edits) < 3:
        logging.warning("[%s] popup 找到 TEdit 不足 3 個 (預期 所患疾病/實施/手術原因)",
                         label)
        return False
    # 由上到下：[0] 所患疾病, [1] 實施手術名稱, [2] 手術原因
    edit_所患疾病 = edits[0][0]
    edit_手術原因 = edits[2][0]
    logging.info("[%s] 所患疾病 hwnd=%s, 手術原因 hwnd=%s", label,
                  edit_所患疾病, edit_手術原因)

    # 清空 所患疾病
    _clear_edit_text(edit_所患疾病)
    logging.info("[%s] 已清空 所患疾病", label)
    # 清空 手術原因（即使已是空白，也保險再清一次）
    _clear_edit_text(edit_手術原因)
    logging.info("[%s] 已清空 手術原因", label)

    # 找 麻醉方式 group 內 3 個 TGroupButton（在 popup 下半部 y > popup top + 400）
    popup_r = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(popup_hwnd, ctypes.byref(popup_r))
    all_gb = _enum_class_in_window(popup_hwnd, "TGroupButton")
    # 過濾 popup 下半部（麻醉 group 在 popup-rel y ≈ 526），排除頂部其他 group
    bottom_half = [g for g in all_gb if (g[1] - popup_r.top) > 400]
    # 排序：取 y 範圍接近的 3 個（同一 row）
    if len(bottom_half) < 3:
        logging.warning("[%s] popup 下半 TGroupButton 數不足 3 (麻醉 group)", label)
        return False
    # 找最右邊（局麻）— 同一 row（top 接近）中 left 最大的
    first_row_top = bottom_half[0][1]
    same_row = [g for g in bottom_half if abs(g[1] - first_row_top) <= 5]
    same_row.sort(key=lambda g: g[2])  # 由左至右
    if len(same_row) < 3:
        # 退而求其次：取整批 bottom_half 最右邊
        same_row = sorted(bottom_half, key=lambda g: g[2])
    radio_局麻 = same_row[-1][0]  # 最右邊
    logging.info("[%s] 局麻 radio hwnd=%s (左到右 row 共 %d 個)",
                  label, radio_局麻, len(same_row))

    # 勾 局麻 — 用 BM_CLICK 觸發 Delphi onClick (radio group 會自動 uncheck 其他)
    # [2026-05-22 v33/重新套用] 從 SendMessageW 改 SendMessageTimeoutW 100ms —
    # 原本 SendMessage 同步等 Delphi onClick handler 跑完 (re-render radio group +
    # 觸發 paint cycle)，user 報 1-2s 卡頓 stall。SendMessageTimeout 100ms
    # 內不回就 abort 等待 (Delphi 仍會處理該訊息，只是我們不卡)。
    BM_CLICK = 0x00F5
    _send_message_timeout(radio_局麻, BM_CLICK, 0, 0, timeout_ms=100)
    # 補：PostMessage click 作備援（某些 TGroupButton BM_CLICK 不一定觸發）
    _post_click_to_control(radio_局麻)
    logging.info("[%s] 已勾 局麻 (BM_CLICK + LBUTTON)", label)

    return True


def _run_with_foreground_protector(fn, *args, **kwargs):
    """跑 fn 時啟動 ForegroundProtector 保護使用者非醫院視窗 focus。"""
    protector = _ForegroundProtector()
    protector.start()
    try:
        return fn(*args, **kwargs)
    finally:
        protector.stop()


def script_F9_F10_consent_form_adaptive(form_code: str,
                                          phrase_row_所患: int = 0,
                                          phrase_row_手術: int = 0,
                                          label: str = "") -> bool:
    """Round 1：從主程式 → 開同意書視窗 → 選 tab → 選 radio → 開立電子。

    form_code：'MO04' (F9) 或 'MU02' (F10)，會在 手術及治療 tab 找對應 radio
    回傳 True = 跑到 開立電子 那步；False = 中間某步失敗。

    Round 2+ 還要做：popup 內 所患疾病/手術原因/片語/麻醉 + 開立電子 + 確認"""
    # Step 1: 找主程式 → 觸發 其他→同意書
    main_hwnd = _find_hospital_main_window()
    if not main_hwnd:
        logging.warning("[%s] 找不到主程式視窗", label)
        return False
    # [2026-07-26 審查] 送命令【之前】先記下已存在的同意書視窗與 HIS PID:
    #  - 舊視窗沒排除 → _wait_for_window 會立刻回傳上一次殘留的 TOrMain,
    #    接下來整段 R1-R4 都打在舊視窗上(表面上完全正常);
    #  - 不限定 PID → 別程式剛好有同 class 視窗時會被攔截。
    _his_pid = _get_window_pid(main_hwnd)
    if not _his_pid:
        # [外審] require_pid=0 等於【關掉】行程過濾 —— 另一個 HIS instance 的同意書視窗
        # 會被選中,最後對錯的行程/病人送出同意書。Round 4 對取不到 PID 早就是 fail-closed,
        # 這條同樣是身分敏感路徑,取捨要一致。
        logging.warning("[%s] 取不到主程式視窗的 HIS 行程 PID → 不自動開同意書"
                        "(fail-closed,避免對錯的行程送出),請醫師手動操作", label)
        return False
    _stale_ormain = _collect_windows_by_class("TOrMain", "同意書開立作業",
                                              require_pid=_his_pid)
    if _stale_ormain:
        logging.warning("[%s] 送出同意書命令前已存在 %d 個同意書視窗 %s → 一律排除,"
                        "只認新開的", label, len(_stale_ormain), _stale_ormain)
    # 用 Post (非同步) 避免 SendMessage 卡住 (實測 2026-05-18 12:43)
    menu_id = _his_menu_id("MENU_ID_同意書", main_hwnd)
    if not menu_id or not _send_yiling_menu_command(main_hwnd, menu_id):    # 0 = 版本讀不到、不敢送
        logging.warning("[%s] 同意書 WM_COMMAND 送出失敗", label)
        return False
    logging.info("[%s] 已觸發 其他→同意書 (id=%s, Post)", label, menu_id)

    # Step 2: 等 TOrMain 視窗出現
    # [穩定性] 25s timeout + 失敗 retry 1 次。實測 2026-05-19 11:47 醫院後端慢
    # (reg52.cgi 500 error 同期間) 導致 8s 不夠 → TOrMain 沒開出來。25s 給
    # server slow 時段充裕時間。retry 一次防偶發 message lost。
    or_hwnd = _wait_for_window("TOrMain", title_kw="同意書開立作業",
                                 timeout=25, require_pid=_his_pid,
                                 exclude_hwnds=_stale_ormain)
    if not or_hwnd:
        logging.warning("[%s] 等 TOrMain 25s 超時，重 Post WM_COMMAND 再試 1 次", label)
        if not _send_yiling_menu_command(main_hwnd, menu_id):
            logging.warning("[%s] 同意書 retry WM_COMMAND 送出失敗", label)
            return False
        or_hwnd = _wait_for_window("TOrMain", title_kw="同意書開立作業",
                                     timeout=15, require_pid=_his_pid,
                                     exclude_hwnds=_stale_ormain)
        if not or_hwnd:
            logging.warning(
                "[%s] 重試後仍等不到 TOrMain — 可能醫院後端慢/同意書系統未啟動",
                label)
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label} 同意書開啟", main_hwnd=main_hwnd,
                target=f"menu:{menu_id}", value=_EvCode("同意書", form_code),
                outcome=_LEDGER_FAILED, detail=_EvReason("window_not_opened"))
            return False
        logging.info("[%s] 重試成功", label)
    logging.info("[%s] TOrMain hwnd=%s 已開啟", label, or_hwnd)
    # [稽核 2026-07-17] 同意書視窗真的開起來 = 選單 id 仍正確(隱含驗證)。記下開了哪種
    # 同意書(MO04 腫瘤手術 / MU02 切片)與當時 HIS 版本。
    _record_his_action(_LEDGER_HIS_MENU, f"{label} 同意書開啟", main_hwnd=main_hwnd,
                       target=f"menu:{menu_id}",
                       value=_EvCode("同意書", form_code), outcome=_LEDGER_OK)
    # 不主動推到底層 — ForegroundProtector 會在使用者切走時才保護
    _sleep_interruptible(0.3)  # 等視窗 paint 完成

    # Step 3: 切到「手術及治療」tab
    tab_ok, target_sheet = _switch_tab_by_text(or_hwnd, "手術及治療")
    if not tab_ok:
        logging.warning("[%s] 找不到/切換 手術及治療 tab 失敗", label)
        return False
    logging.info("[%s] 已切到 手術及治療 tab (sheet=%s)", label, target_sheet)
    _sleep_interruptible(0.5)   # 等 tab 切完 + radio 重繪

    # Step 4: 點 form_code 對應的 radio (MO04 / MU02)
    # [2026-05-22 任務 B] scope 在 target_sheet 而非 or_hwnd — 確保 click 到
    # 「手術及治療」分頁的 radio (即使視覺切換失敗也對)。F9 (MO04) 在「手術」
    # tab 也有相似代號 radio，搜整個 or_hwnd 會抓到隱藏 tab 的同名 radio。
    if not _click_radio_by_text(target_sheet, form_code):
        logging.warning("[%s] target_sheet 下找不到 radio %s，fallback or_hwnd 全域搜",
                         label, form_code)
        if not _click_radio_by_text(or_hwnd, form_code):
            logging.warning("[%s] or_hwnd 全域也找不到 radio %s", label, form_code)
            return False
        logging.warning("[%s] 已用 or_hwnd fallback 點到 %s — 可能誤點分頁",
                         label, form_code)
    else:
        logging.info("[%s] 已選 radio %s (scope=target_sheet)", label, form_code)
    _sleep_interruptible(0.2)

    # Step 5: 點 同意書視窗的 開立電子 按鈕
    # [F1 audit 2026-07-12] 點擊前先記下本 HIS 行程 PID + 既有 Tfm_agree popup:之後只認
    # 【本 HIS 行程新開】的同意書 popup,避免選到殘留(前一份沒關)或別行程/別 HIS 實例的
    # 同一 class 同標題 popup,而對錯病人清欄位+送出。
    or_pid = _get_window_pid(or_hwnd)
    stale_popup = _find_window_by_class_title("Tfm_agree", title_kw="列印同意")
    # 先試 target_sheet (若按鈕在分頁內)，找不到再用 or_hwnd (按鈕通常在
    # TOrMain 底層 panel 不在 tab 頁內)
    if not _click_button_by_text(target_sheet, "開立電子"):
        if not _click_button_by_text(or_hwnd, "開立電子"):
            logging.warning("[%s] 找不到 開立電子 按鈕", label)
            return False
    logging.info("[%s] 已點 開立電子，等 popup 跳出", label)

    # Step 6 (Round 2): 等 popup (Tfm_agree) 出現
    # popup 可能要等 hospital app 從 server load 病歷資料、塞 TEdit、render UI，
    # 約 5-30 秒。timeout 60s 留充裕空間，poll 100ms 一次。
    # [2026-05-22 v37] 若病患未滿 18 歲，Delphi 會先跳一個 TMessageForm
    # title=Information 的 modal dialog (只有 &Yes button) 擋住 popup。
    # 必須先點 Yes 才會繼續開 Tfm_agree。所以這個 loop 也 poll 該 dialog
    # 並自動 click Yes。
    popup = None
    age_dlg_handled = False
    popup_deadline = time.time() + 60
    while time.time() < popup_deadline:
        # 先檢查目標 popup(只認本 HIS 行程新開、且非點擊前既有的 stale popup)
        candidate = _find_window_by_class_title("Tfm_agree",
                                                  title_kw="列印同意",
                                                  exclude_hwnd=stale_popup,
                                                  require_pid=or_pid)
        if candidate:
            popup = candidate
            break
        # 同時檢查 未滿18歲 Information dialog (TMessageForm + title=Information)
        if not age_dlg_handled:
            info_dlg = _find_window_by_class_title("TMessageForm",
                                                     title_kw="Information")
            if info_dlg:
                buttons = _enum_class_in_window(info_dlg, "TButton")
                # [L1 2026-07-09] 原本盲點 buttons[0]。標準未滿18 Information 只有一顆 &Yes;
                # 但若是 Yes/No 等多鈕變體,盲點第一顆可能點到「否」。改:單顆才直接點;多顆時
                # 只點文字為 Yes/確定/是/OK 的那顆,認不出就【不自動點】交醫師,避免誤點。
                target_btn = 0
                if len(buttons) == 1:
                    target_btn = buttons[0][0]
                elif len(buttons) > 1:
                    for b in buttons:
                        try:
                            bt = _get_window_text(b[0]).replace("&", "").strip().lower()
                        except Exception:
                            bt = ""
                        if bt in ("yes", "ok", "確定", "是"):
                            target_btn = b[0]
                            break
                if target_btn:
                    _post_click_to_control(target_btn)
                    logging.info(
                        "[%s] 偵測到未滿18歲 Information dialog (hwnd=%s)，"
                        "已自動點 Yes (button hwnd=%s, 共 %d 顆)",
                        label, info_dlg, target_btn, len(buttons))
                    age_dlg_handled = True
                    _sleep_interruptible(0.3)  # 給 Delphi 處理 dismiss + 開 popup
                    continue
                elif buttons:
                    logging.warning(
                        "[%s] Information dialog 有 %d 顆按鈕但認不出 Yes → 不自動點,交醫師",
                        label, len(buttons))
        _sleep_interruptible(0.1)
    if not popup:
        logging.warning("[%s] 等不到 popup (Tfm_agree) 60s 超時", label)
        return False
    logging.info("[%s] popup hwnd=%s 已開啟 (年齡 dialog 處理=%s)",
                  label, popup, age_dlg_handled)
    # popup 視窗出現 ≠ 資料 load 完。Delphi 通常 popup 先 paint 空白 → 再從病歷
    # 帶入欄位資料。若太早 clear，後續 load 會覆蓋掉我們清空的字。
    # [2026-05-22 v30] 改成 event-driven poll — 等 所患疾病 TEdit 有內容才視為
    # server fill 完成。原本硬 sleep 2.0s 不論快慢一律等滿；poll 50ms 一次，
    # 通常 200-600ms 就回，省 1.4-1.8s。Cap 3.0s 防 server 異常時無限等。
    fill_deadline = time.time() + 3.0
    filled = False
    while time.time() < fill_deadline:
        try:
            edits_now = _enum_class_in_window(popup, "TEdit")
            if len(edits_now) >= 3 and _get_window_text(edits_now[0][0]):
                # 所患疾病 已被 server 帶入內容 → 可以清空了
                filled = True
                break
        except Exception:
            logging.debug("[%s] poll TEdit fill 例外", label, exc_info=True)
        time.sleep(0.05)
        check_stop()
    if filled:
        logging.info("[%s] popup TEdit fill 偵測完成 (%.2fs)", label,
                      3.0 - (fill_deadline - time.time()))
    else:
        logging.warning("[%s] popup 3.0s 內未偵測到 server fill，仍繼續清空", label)
    check_stop()

    # Step 7 (Round 2): 清空 2 個 edit + 勾 局麻
    # [H2 2026-07-09] round2 失敗(TEdit/局麻 radio 找不到 → 欄位沒清成/局麻沒勾)【不可】照樣
    # 進 Round 4 自動送出電子同意書 —— 否則會送出一份沒清空既往內容/沒勾局麻的錯誤文書。中止交人工。
    if not _f9_f10_round2_popup_actions(popup, label=label):
        logging.warning("[%s] Round 2 失敗(欄位沒清成/局麻沒勾)→ 不自動送出,交醫師手動確認", label)
        return False
    logging.info("[%s] Round 2 完成 (清空+局麻)", label)

    # Step 8 (Round 3): 對 2 個片語欄位執行 click 片語→選 row→帶回
    check_stop()
    # [H2] 片語沒選成也一樣不可自動送出(內容不完整的同意書)→ 中止交人工。
    if not _f9_f10_round3_phrases(popup, phrase_row_所患, phrase_row_手術, label=label):
        logging.warning("[%s] Round 3 失敗(片語沒選成)→ 不自動送出,交醫師手動確認", label)
        return False
    logging.info("[%s] Round 3 完成 (片語)", label)

    # Step 9 (Round 4): 點 popup 開立電子 + 警告對話框「是」+ (未滿 18 對話框)
    # [2026-05-22 v38] 0.3s→0.1s — 片語選擇完 popup 已穩定，不需這麼久 settle
    check_stop()
    time.sleep(0.1)
    # [H2] round4 若連 開立電子 都沒點成(找不到按鈕)→ 回報未完成,不假裝成功。
    if not _f9_f10_round4_submit_and_confirm(popup, label=label):
        logging.warning("[%s] Round 4 未完整完成(開立電子/確認框未如預期)", label)
        return False
    logging.info("[%s] Round 4 完成 (整段 F9/F10 流程完成)", label)
    return True


def script_F9_adaptive():
    """F9 (解析度無關)：腫瘤手術同意書全自動流程 R1-R4。
    流程：開同意書 → 手術及治療 → MO04 → 開立電子 → popup 清空+局麻
         → 兩片語自動選 (皮膚腫瘤 / 治療) → popup 開立電子 → 警告對話框「是」
    全程不主動推到背景；ForegroundProtector 只在使用者切到非醫院視窗時
    才保護其 focus（讓使用者可選擇看或不看）。"""
    logging.info("--- Executing F9 (adaptive R1-R4) ---")
    # F9 row index: 所患疾病=3 (皮膚腫瘤), 手術原因=0 (治療)
    ok = _run_with_foreground_protector(
        script_F9_F10_consent_form_adaptive,
        "MO04", phrase_row_所患=3, phrase_row_手術=0, label="F9")
    logging.info("F9 (adaptive): %s", "R1-R4 done" if ok else "中斷")
    return bool(ok)


def script_F10_adaptive():
    """F10 (解析度無關)：切片同意書全自動流程 R1-R4。
    流程：開同意書 → 手術及治療 → MU02 → 開立電子 → popup 清空+局麻
         → 兩片語自動選 (皮膚疾患 / 確診) → popup 開立電子 → 警告對話框「是」
    背景保護同 F9。"""
    logging.info("--- Executing F10 (adaptive R1-R4) ---")
    # F10 row index: 所患疾病=0 (皮膚疾患), 手術原因=1 (確診)
    ok = _run_with_foreground_protector(
        script_F9_F10_consent_form_adaptive,
        "MU02", phrase_row_所患=0, phrase_row_手術=1, label="F10")
    logging.info("F10 (adaptive): %s", "R1-R4 done" if ok else "中斷")
    return bool(ok)


def _ime_close() -> bool:
    """關閉前景視窗的中文輸入法，回傳原本是否開啟（供還原用）。"""
    try:
        hwnd = _get_ime_focus_hwnd()
        himc = ctypes.windll.imm32.ImmGetContext(hwnd)
        was_open = bool(ctypes.windll.imm32.ImmGetOpenStatus(himc))
        if was_open:
            ctypes.windll.imm32.ImmSetOpenStatus(himc, 0)
            ctypes.windll.imm32.ImmSetConversionStatus(himc, 0, 0)
        ctypes.windll.imm32.ImmReleaseContext(hwnd, himc)
        return was_open
    except Exception:
        return False

def _ime_restore(was_open: bool) -> None:
    """還原輸入法狀態（_ime_close 的配對呼叫）。"""
    if not was_open:
        return
    try:
        hwnd = _get_ime_focus_hwnd()
        himc = ctypes.windll.imm32.ImmGetContext(hwnd)
        ctypes.windll.imm32.ImmSetOpenStatus(himc, 1)
        ctypes.windll.imm32.ImmReleaseContext(hwnd, himc)
    except Exception:
        pass


# =============================================================================
# --- 7. 門診檢查與動態門診表 ---
# =============================================================================
def create_master_schedule_from_web():
    master_schedule_url = "https://www.cmuh.cmu.edu.tw/OnlineAppointment/DymSchedule?table=37000A&flag=second"
    logging.info(f"Attempting to create master schedule from {master_schedule_url}")
    # [修正] 重命名為 result_schedule 避免遮蔽全域 schedule 模組
    result_schedule = {}
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(master_schedule_url, headers=headers, timeout=10, verify=True)
        response.raise_for_status()
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text,  'lxml')
        table = soup.find('table', class_='table-bordered')
        rows = table.find('tbody').find_all('tr')
        for row in rows:
            time_header = row.find('th')
            if not time_header: continue
            time_text = time_header.text.strip()
            current_slot = ""
            if "上午" in time_text: current_slot = "上午"
            elif "下午" in time_text: current_slot = "下午"
            elif "晚上" in time_text: current_slot = "晚上"
            else: continue
            cells = row.find_all('td')
            for day_idx, cell in enumerate(cells):
                if day_idx >= 6: break
                links = cell.find_all('a')
                for link in links:
                    full_name = link.text.strip()
                    is_self_paid = "(自費門診)" in full_name
                    clean_name = full_name.split('(')[0].strip()
                    if clean_name in DOCTOR_NAMES:
                        if clean_name not in result_schedule: result_schedule[clean_name] = {}
                        if day_idx not in result_schedule[clean_name]: result_schedule[clean_name][day_idx] = []
                        found = False
                        for entry in result_schedule[clean_name][day_idx]:
                            if entry['session'] == current_slot: found = True; break
                        if not found: result_schedule[clean_name][day_idx].append({'session': current_slot, 'is_self_paid': is_self_paid})
        logging.info(f"Successfully created master schedule for {len(result_schedule)} doctors.")
        return result_schedule
    except Exception as e:
        logging.error(f"Failed to create master schedule from web: {e}")
        return {}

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


_EXT_BRANCH_DISPLAY_SUFFIX = {
    "east": "(東區分院)",
    "auh": "(亞大)",
    "huihe": "(惠和醫院)",
    "huisheng": "(惠盛醫院)",
    # [2026-09-01 使用者] 臺中市立老人復健綜合醫院 —— 張廖年峰醫師的門診
    #   已移到這裡,本院不再有他的門診;總覽表以「(老人醫院)」標示為外院。
    "tcmc": "(老人醫院)",
}


# _strip_ext_appointments: 抽到 cmuh_common.appt_utils


class Reg52BackoffActive(Exception):
    pass


def _reg52_stale_candidate(cache_key):
    """先把「萬一抓不到時的備援」拿在手上 —— ★這不代表這一輪用了它★。

    [2026-08-02 外審第 2 輪 P1] 我上一版把這裡也算成降級，那是錯的：
    外院來源的流程是「先備好 stale、再去即時抓」，抓成功就用新的。
    在【抓之前】就標記降級 → 即使整輪都是新鮮資料，這位醫師仍以
    `is_live_final=False` 送出 → 掃描把他從資格名單移除 → ★該寄的止掛提醒
    不會寄★。真正該標記的地方是「確實採用了 stale」的那一刻。
    """
    return _cache_get(cache_key, REG52_STALE_CACHE_SECONDS, evict_expired=False)


def _reg52_stale_fallback(cache_key, label, degraded):
    """退回「超過 TTL 但還在容忍窗內」的舊快取，★並且記下這個來源已降級★。

    [2026-08-02 外部 code review P1-04]
    原本每個退回點都直接呼叫 `_cache_get(..., REG52_STALE_CACHE_SECONDS, ...)`，
    拿到就當一般資料往下走 —— 呼叫端完全看不出這一筆是 15 分鐘前的。
    整位醫師最後仍以 `is_live_final=True` 送出，而那正是止掛提醒【可以寄信】
    的資格條件：主院是即時的、東區其實是 15 分鐘前的，系統卻當成一次
    「完整成功的即時資料」，於是用過期的掛號數寄出止掛提醒。

    ★TTL 內的快取不算降級★ 那是設計上的新鮮度；這裡專指【超過 TTL】的退路。
    """
    value = _cache_get(cache_key, REG52_STALE_CACHE_SECONDS, evict_expired=False)
    if value:
        degraded.add(label)
    return value


def check_appointment_count(ui_queue: "Queue[UiMessage]", doctor_config: DoctorConfig):
    session = _get_thread_local_reg52_session()
    # ★[外審 SB #2] 這一輪的世代戳,跟著每一筆 UiClinicDataMessage 走★
    _rgen = doctor_config.get("_refresh_gen")
    doctor_name = doctor_config["name"]
    doc_no = str(doctor_config["doc_no"])
    target_url = f"https://appointment.cmuh.org.tw/cgi-bin/reg52.cgi?DocNo={doc_no}"
    last_exception = None
    cached_appointments = doctor_config.get("_cached_appointments")
    cached_count = _appointments_data_count(cached_appointments)
    is_manual_refresh = bool(doctor_config.get("_is_manual_refresh", False))

    def _emit_cached_appointments(reason):
        if cached_count <= 0:
            return False
        logging.warning(
            f"[CACHE_FALLBACK] {doctor_name} ({doc_no}) 使用已載入門診人數快取，原因: {reason}; slots={cached_count}"
        )
        put_ui_message(ui_queue, UiRefreshTickMessage(doctor_name=doctor_name, refresh_gen=_rgen))
        put_ui_message(ui_queue, UiClinicDataMessage(doctor_name=doc_no, data=deepcopy(cached_appointments), refresh_gen=_rgen))
        return True

    for attempt in range(3):
        try:
            appointments_by_date = {}
            source_timing = {}
            source_timing["cache_hit_html"] = 0
            source_timing["cache_hit_parse"] = 0
            source_timing["cache_hit_reg64"] = 0
            source_timing["backoff_skip"] = 0

            logging.info(f"Attempt {attempt + 1} for {doctor_name} ({doc_no}) at {target_url}")
            html_dayoff = ""
            html_east = ""
            html_huihe = ""
            html_huisheng = ""
            html_tcmc = ""
            html_auh = ""
            cache_main_key = ("main_html", doc_no)
            dayoff_url = (
                "https://appointment.cmuh.org.tw/cgi-bin/reg52.cgi"
                f"?DocNo={_reg52_docno_for_dayoff_table(doc_no)}"
            )
            dayoff_cache_key = ("dayoff_html", doc_no)
            verify_main = not _is_internal(target_url)
            verify_dayoff = not _is_internal(dayoff_url)

            html_main = _cache_get(cache_main_key, REG52_MAIN_TTL_SECONDS, evict_expired=False)
            html_dayoff = _cache_get(dayoff_cache_key, REG52_DAYOFF_TTL_SECONDS, evict_expired=False)
            need_main = html_main is None
            need_dayoff = html_dayoff is None
            # 「這一輪主表是新抓回來的」——只有新抓的才需要在解析後判定語意並寫快取。
            # 用快取／stale 進來的不必再判一次（它們當初就是通過判定才存進去的）。
            main_fetched_fresh = False
            # ★[2026-08-02 外審 P1-04] 哪些來源這一輪其實是舊資料★
            #   只要有任何一個來源退回 stale，這位醫師就【不是】完整的即時資料，
            #   不可以取得止掛提醒的寄信資格。
            degraded_sources: set = set()
            # backoff key 在兩條抓取路徑裡各自定義；解析後的判定也要用它，
            # 所以提到這裡統一宣告（值是決定性的，不依賴走了哪一條）。
            sk_main = f"main:{doc_no}"
            if need_main and need_dayoff and cached_count > 0:
                # 啟動時已有門診人數快取可保底；先把主表抓回來更新人數，
                # 休診表留給後續主表已快取的輪次，避免 dayoff 逾時拖住整批刷新。
                need_dayoff = False
                _source_throttle_allow(
                    f"dayoff-bg:{doc_no}",
                    REG52_DAYOFF_BACKGROUND_MIN_INTERVAL_SECONDS,
                )
                source_timing["dayoff_fetch_ms"] = 0
                source_timing["backoff_skip"] += 1
            elif need_dayoff and cached_count > 0 and not is_manual_refresh:
                ok_dayoff_bg, remain_dayoff_bg = _source_throttle_allow(
                    f"dayoff-bg:{doc_no}",
                    REG52_DAYOFF_BACKGROUND_MIN_INTERVAL_SECONDS,
                )
                if not ok_dayoff_bg:
                    logging.info(
                        f"[THROTTLE] skip dayoff fetch {doctor_name} {doc_no}, remaining={remain_dayoff_bg:.1f}s"
                    )
                    need_dayoff = False
                    source_timing["dayoff_fetch_ms"] = 0
                    source_timing["backoff_skip"] += 1

            if not need_main:
                source_timing["main_fetch_ms"] = 0
                source_timing["cache_hit_html"] += 1
            if not need_dayoff:
                source_timing["dayoff_fetch_ms"] = 0
                source_timing["cache_hit_html"] += 1

            if need_main and need_dayoff:
                def _parallel_fetch_main():
                    t0 = time.perf_counter()
                    sess = _get_thread_local_reg52_session()
                    ok_main, remain_main = _source_backoff_allow(sk_main)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                    if not ok_main:
                        stale = _reg52_stale_fallback(cache_main_key, "main", degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        if stale is not None:
                            source_timing["backoff_skip"] += 1  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                            # ★三元組★ 這條 backoff-stale 分支上一版漏改，
                            #   呼叫端解包三個值 → ValueError，整輪刷新直接爆掉。
                            #   stale 不是新抓的 → fresh=False。
                            return stale, 0, False
                        raise Reg52BackoffActive(f"main source backoff active ({remain_main:.1f}s)")
                    try:
                        with _acquire_reg52_fetch_slot():
                            with _session_http_guard(sess):
                                response = sess.get(target_url, timeout=REG52_MAIN_TIMEOUT, verify=verify_main)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                                response.raise_for_status()
                                response.encoding = 'big5'
                                hm = response.text
                    except requests.exceptions.RequestException:
                        delay, cnt = _source_backoff_fail(
                            sk_main,  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                            REG52_MAIN_BACKOFF_BASE_SECONDS,
                            REG52_MAIN_BACKOFF_MAX_SECONDS,
                        )
                        logging.warning(f"[BACKOFF] main fetch fail {doctor_name} {doc_no}, fail={cnt}, delay={delay:.1f}s")
                        stale = _reg52_stale_fallback(cache_main_key, "main", degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        if stale is not None:
                            source_timing["backoff_skip"] += 1  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                            return stale, int((time.perf_counter() - t0) * 1000), False
                        raise
                    # ★[2026-08-02 外審 P1] 這裡【還不能】寫快取或宣告成功★
                    #   主院維護頁一樣是 200、長度也可能夠，真正的判準是「解析得
                    #   出時段嗎」—— 那要等下面 parse 完才知道。原本抓完就
                    #   `_cache_set`，於是壞頁進了快取之後三次 retry 都拿同一份重解析，
                    #   在 TTL 內一直有效：每次都失敗，卻連一次重新連線都沒有。
                    #   第三個回傳值 = 「這一輪是新抓的，成敗留待解析後宣告」。
                    return hm, int((time.perf_counter() - t0) * 1000), True

                def _parallel_fetch_dayoff():
                    t0 = time.perf_counter()
                    sess = _get_thread_local_reg52_session()
                    sk_dayoff = f"dayoff:{doc_no}"
                    ok_dayoff, _ = _source_backoff_allow(sk_dayoff)
                    if not ok_dayoff:
                        stale = _reg52_stale_fallback(dayoff_cache_key, "dayoff", degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        return (stale or ""), 0, True
                    try:
                        with _acquire_reg52_fetch_slot():
                            with _session_http_guard(sess):
                                dayoff_response = sess.get(dayoff_url, timeout=REG52_DAYOFF_TIMEOUT, verify=verify_dayoff)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                                dayoff_response.raise_for_status()
                                dayoff_response.encoding = "big5"
                                hd = dayoff_response.text
                        # ★[2026-08-02 外審 P1-03] HTTP 200 不代表這是休診表★
                        #   維護頁/登入頁/空殼頁都是 200。原本抓完就寫快取並清
                        #   退避 —— 壞頁會蓋掉上一份好的休診資料，而休診覆蓋
                        #   消失＝★停診的診次被顯示成正常門診★。
                        _do = _classify_dayoff_html(hd)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        if not _do.ok:
                            # ★[2026-08-08 外審 P1] 本機的錯不記在遠端頭上★
                            #   `parser_unavailable`(bs4/lxml 壞掉)是 LOCAL_ERROR:
                            #   一樣不寫快取、一樣退回 stale,但【不累加退避】——
                            #   否則我們自己的環境壞掉會把健康的主機擋掉數十分鐘,
                            #   而 log 指向遠端。
                            if _do.blames_remote:
                                logging.warning(
                                    "休診表回應不是 reg52 頁（%s）→ 不寫快取、記退避",
                                    _do.describe())
                                _source_backoff_fail(
                                    sk_dayoff,  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                                    REG52_EXTERNAL_BACKOFF_BASE_SECONDS,
                                    REG52_EXTERNAL_BACKOFF_MAX_SECONDS,
                                )
                            else:
                                degraded_sources.add("dayoff")  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                                logging.error(
                                    "[本機] 休診表無法判定（%s）→ 不寫快取、"
                                    "★不取得止掛寄信資格★（不記遠端退避）",
                                    _do.describe())
                            stale = _reg52_stale_fallback(dayoff_cache_key, "dayoff", degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                            return (stale or ""), int((time.perf_counter() - t0) * 1000), False
                        _cache_set(dayoff_cache_key, hd)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        _source_backoff_success(sk_dayoff)
                        return hd, int((time.perf_counter() - t0) * 1000), False
                    except requests.exceptions.RequestException as e:
                        logging.warning(f"休診表 reg52 抓取失敗 ({doctor_name} {doc_no}): {e}")
                        delay, cnt = _source_backoff_fail(
                            f"dayoff:{doc_no}",
                            REG52_EXTERNAL_BACKOFF_BASE_SECONDS,
                            REG52_EXTERNAL_BACKOFF_MAX_SECONDS,
                        )
                        logging.warning(f"[BACKOFF] dayoff fetch fail {doctor_name} {doc_no}, fail={cnt}, delay={delay:.1f}s")
                        stale = _reg52_stale_fallback(dayoff_cache_key, "dayoff", degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        return (stale or ""), int((time.perf_counter() - t0) * 1000), False

                with ThreadPoolExecutor(max_workers=2, thread_name_prefix="r52pair") as pool:
                    fut_m = pool.submit(_parallel_fetch_main)
                    fut_d = pool.submit(_parallel_fetch_dayoff)
                    (html_main, source_timing["main_fetch_ms"],
                     main_fetched_fresh) = fut_m.result()
                    html_dayoff, source_timing["dayoff_fetch_ms"], dayoff_backoff = fut_d.result()
                    if dayoff_backoff:
                        source_timing["backoff_skip"] += 1

            elif need_main:
                t0 = time.perf_counter()
                ok_main, remain_main = _source_backoff_allow(sk_main)
                if not ok_main:
                    stale = _reg52_stale_fallback(cache_main_key, "main", degraded_sources)
                    if stale is not None:
                        html_main = stale
                        source_timing["main_fetch_ms"] = 0
                        source_timing["backoff_skip"] += 1
                        need_main = False
                    else:
                        raise Reg52BackoffActive(f"main source backoff active ({remain_main:.1f}s)")
                if need_main:
                    try:
                        with _acquire_reg52_fetch_slot():
                            with _session_http_guard(session):
                                response = session.get(target_url, timeout=REG52_MAIN_TIMEOUT, verify=verify_main)
                                response.raise_for_status()
                                response.encoding = 'big5'
                                html_main = response.text
                        main_fetched_fresh = True   # 成敗留待解析後宣告（見上）
                    except requests.exceptions.RequestException:
                        delay, cnt = _source_backoff_fail(
                            sk_main,
                            REG52_MAIN_BACKOFF_BASE_SECONDS,
                            REG52_MAIN_BACKOFF_MAX_SECONDS,
                        )
                        logging.warning(f"[BACKOFF] main fetch fail {doctor_name} {doc_no}, fail={cnt}, delay={delay:.1f}s")
                        stale = _reg52_stale_fallback(cache_main_key, "main", degraded_sources)
                        if stale is not None:
                            html_main = stale
                            source_timing["backoff_skip"] += 1
                        else:
                            raise
                    source_timing["main_fetch_ms"] = int((time.perf_counter() - t0) * 1000)

            elif need_dayoff:
                t_dayoff = time.perf_counter()
                with _session_http_guard(session):
                    try:
                        sk_dayoff = f"dayoff:{doc_no}"
                        ok_dayoff, _ = _source_backoff_allow(sk_dayoff)
                        if ok_dayoff:
                            with _acquire_reg52_fetch_slot():
                                dayoff_response = session.get(dayoff_url, timeout=REG52_DAYOFF_TIMEOUT, verify=verify_dayoff)
                                dayoff_response.raise_for_status()
                                dayoff_response.encoding = "big5"
                                html_dayoff = dayoff_response.text
                            # ★[2026-08-02 外審 P1-03] 同上：先驗語意再寫快取★
                            _do = _classify_dayoff_html(html_dayoff)
                            if not _do.ok:
                                # ★[2026-08-08 外審 P1] 同上:本機的錯不記遠端★
                                if _do.blames_remote:
                                    logging.warning(
                                        "休診表回應不是 reg52 頁（%s）→ 不寫快取、記退避",
                                        _do.describe())
                                    _source_backoff_fail(
                                        sk_dayoff,
                                        REG52_EXTERNAL_BACKOFF_BASE_SECONDS,
                                        REG52_EXTERNAL_BACKOFF_MAX_SECONDS,
                                    )
                                else:
                                    degraded_sources.add("dayoff")
                                    logging.error(
                                        "[本機] 休診表無法判定（%s）→ 不寫快取、"
                                        "★不取得止掛寄信資格★（不記遠端退避）",
                                        _do.describe())
                                html_dayoff = _reg52_stale_fallback(
                                    dayoff_cache_key, "dayoff", degraded_sources) or ""
                            else:
                                _cache_set(dayoff_cache_key, html_dayoff)
                                _source_backoff_success(sk_dayoff)
                        else:
                            stale = _reg52_stale_fallback(dayoff_cache_key, "dayoff", degraded_sources)
                            if stale is not None:
                                html_dayoff = stale
                            source_timing["backoff_skip"] += 1
                    except requests.exceptions.RequestException as e:
                        logging.warning(f"休診表 reg52 抓取失敗 ({doctor_name} {doc_no}): {e}")
                        delay, cnt = _source_backoff_fail(
                            f"dayoff:{doc_no}",
                            REG52_EXTERNAL_BACKOFF_BASE_SECONDS,
                            REG52_EXTERNAL_BACKOFF_MAX_SECONDS,
                        )
                        logging.warning(f"[BACKOFF] dayoff fetch fail {doctor_name} {doc_no}, fail={cnt}, delay={delay:.1f}s")
                source_timing["dayoff_fetch_ms"] = int((time.perf_counter() - t_dayoff) * 1000)

            # ★[2026-08-08 外審 P1] 解析器壞掉不可以繞過 LOCAL_ERROR★
            #   這一行原本是【無條件、而且排在分類之前】的:lxml 裝壞時它先丟
            #   例外,於是 `_classify_main_html` 的 LOCAL_ERROR 判定、以及
            #   「這是本機問題」的 log,一個都跑不到 —— 例外往上被當成一般抓取
            #   失敗處理(而那條路是會記遠端退避的)。
            #   壞掉時 `soup_main = None`,兩個使用點各自守住。
            try:
                soup_main = BeautifulSoup(html_main, 'lxml')
            except Exception:
                # ★同上★ 主表沒解析成功 = 這一輪不是完整的即時資料。
                degraded_sources.add("main")
                logging.error("[本機] 主院頁面解析器不可用 → 本輪不解析主院、"
                              "★不取得止掛寄信資格★（不記遠端退避）",
                              exc_info=True)
                soup_main = None
            parsed = _parse_cache_get("main", html_main)
            if parsed is not None:
                source_timing["main_parse_ms"] = 0
                source_timing["cache_hit_parse"] += 1
            elif soup_main is not None:
                t_parse = time.perf_counter()
                parsed = _parse_main_hospital_schedule(soup_main)
                _parse_cache_set("main", html_main, parsed)
                source_timing["main_parse_ms"] = int((time.perf_counter() - t_parse) * 1000)
            else:
                # ★不可以記成 cache_hit★ 沒命中快取，也沒解析 —— 是本機解析器
                #   不可用。把它算進命中率會讓那個數字說謊。
                source_timing["main_parse_ms"] = 0
            # ★[2026-08-02 外審 P1] 解析完才決定「這頁算不算數」★
            if main_fetched_fresh:
                main_outcome = _classify_main_html(html_main)
                if main_outcome.ok:
                    _cache_set(cache_main_key, html_main)
                    _source_backoff_success(sk_main)
                elif not main_outcome.blames_remote:
                    # ★[2026-08-08 外審 P1] 本機的錯不記在遠端頭上★
                    #   一樣不寫快取(下一輪重新連線),但不累加退避 ——
                    #   主院的退避還會連帶擋掉後面的分院抓取。
                    degraded_sources.add("main")
                    logging.error("[本機] 主院掛號表無法判定: %s (%s) → %s"
                                  " → 不寫快取、★不取得止掛寄信資格★"
                                  "（不記遠端退避）",
                                  doctor_name, doc_no, main_outcome.describe())
                else:
                    # ★不寫快取★ 讓下一輪真的重新連線，而不是重解析同一份壞頁。
                    logging.warning("主院回應不是掛號表: %s (%s) → %s",
                                    doctor_name, doc_no, main_outcome.describe())
                    delay, cnt = _source_backoff_fail(
                        sk_main,
                        REG52_MAIN_BACKOFF_BASE_SECONDS,
                        REG52_MAIN_BACKOFF_MAX_SECONDS,
                    )
                    logging.warning("[BACKOFF] main semantic-invalid %s %s, "
                                    "fail=%s, delay=%.1fs",
                                    doctor_name, doc_no, cnt, delay)
            # ★[2026-08-08 外審第 3 輪 P1] 休診表要在「漸進式送出」之【前】解析★
            #   UI 端有 `[CACHE_PROTECT]`:錯誤結果遇到已有資料會被略過。所以只要
            #   先送出這份【還沒併休診覆蓋】的半套班表,後面再送錯誤結果也蓋不掉它
            #   —— ★停診的診次就這樣留在畫面上被顯示成正常門診★。
            #   解析放到送出之前:補不完的那一輪在【還沒發布任何東西】時就收手。
            # ★[2026-08-08 外審 P1] 同一個形狀:解析器不可用時不要炸在這裡★
            #   休診表【走快取進來】的輪次不會再分類一次(它當初就是通過判定才
            #   存進去的),所以 LOCAL_ERROR 那條路擋不到這一行。lxml 壞掉時
            #   `BeautifulSoup` 是 None → TypeError 往上竄,被當成一般抓取失敗。
            #   休診資料拿不到就當「沒有休診覆蓋」——與這一行原本 `html_dayoff`
            #   為空時的行為一致。
            dayoff_data = {}
            if html_dayoff:
                try:
                    dayoff_data = _parse_doctor_info_dayoff(
                        BeautifulSoup(html_dayoff, "lxml"))
                except Exception:
                    # ★[2026-08-08 外審第 2 輪 P1] 這是我上一回修出來的新問題★
                    #   上一版只是 log 一句就往下走,`dayoff_data` 留在 `{}` ——
                    #   於是「解析不了休診表」被當成「這位醫師沒有休診」,而且
                    #   結果照樣以 `is_live_final=True` 發布:
                    #     ★停診的診次被顯示成正常門診★,而且取得止掛寄信資格。
                    #   把漏報換成假平安,比原本的誤罰遠端更糟。
                    #   ① 標記降級 → 這一輪絕不可能是 live_final;
                    #   ② 有上一份完整快取就用它(那份是併過休診覆蓋的),
                    #      不要拿這一輪半套的東西去覆蓋畫面。
                    # ★[2026-08-08 外審第 3 輪 P1] 只擋寄信資格【還不夠】★
                    #   上一版沒有完整快取時仍然往下走,把【沒有休診覆蓋】的
                    #   班表發到畫面上 —— 止掛提醒是不寄了,但★停診的診次照樣
                    #   被顯示成正常門診★,醫師看到的是錯的。
                    #   這一輪的班表【不完整而且無法補全】,所以:
                    #     ① 有上一份併過休診覆蓋的完整快取 → 用它;
                    #     ② 沒有 → 送錯誤結果,不發布這份半套班表。
                    #   兩條路都不記遠端退避(錯在本機)。
                    degraded_sources.add("dayoff")
                    logging.error("[本機] 休診表解析器不可用 → ★不套用休診覆蓋、"
                                  "不發布這一輪的班表★（不記遠端退避）",
                                  exc_info=True)
                    if _emit_cached_appointments("休診表解析器不可用"):
                        return
                    put_ui_message(ui_queue, UiClinicDataMessage(
                        doctor_name=doc_no,
                        data={"error": "休診表解析失敗（本機），暫無完整班表"},
                        refresh_gen=_rgen))
                    return

            if parsed:
                _merge_appointments_by_date(appointments_by_date, parsed)
                # 先回主院資料，分院/亞大再補齊（漸進更新）
                put_ui_message(ui_queue, UiClinicDataMessage(doctor_name=doc_no, data=deepcopy(appointments_by_date), refresh_gen=_rgen))

            external_jobs = []

            def _queue_external_html(label, cache_key, ttl_seconds, fetcher, source_key=None):
                cached = _cache_get(cache_key, ttl_seconds, evict_expired=False)
                timing_key = f"{label}_fetch_ms"
                if cached is not None:
                    source_timing[timing_key] = 0  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                    source_timing["cache_hit_html"] += 1  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                    return cached
                if source_key:
                    ok_external, remain_external = _source_backoff_allow(source_key)
                    if not ok_external:
                        logging.info(f"[BACKOFF] skip {label} fetch {doctor_name} {doc_no}, remaining={remain_external:.1f}s")
                        source_timing[timing_key] = 0  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        source_timing["backoff_skip"] += 1  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        stale = _reg52_stale_fallback(cache_key, label, degraded_sources)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                        return stale or ""
                # ★只是備援候選，不是「用了舊資料」★（見 _reg52_stale_candidate）
                stale = _reg52_stale_candidate(cache_key)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                external_jobs.append((label, cache_key, fetcher, stale))  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                return ""

            # ★[2026-08-01 外審] 這四支【一定要傳 None】★
            #   下面的 external_jobs 會丟進 ThreadPoolExecutor 併行跑。傳 `session`
            #   的話，多個 worker 會共用同一個 `requests.Session` —— 本 repo 自己在
            #   `http_session_registry._session_http_guard` 明寫它非執行緒安全
            #   （連線池與 cookie 會競態）；而且那是【主院】的 session，retry 設定
            #   與院外那組（零重試）也不一樣。
            #   傳 None → 每個 worker 各自取自己的 external thread-local session。
            #   參數保留下來是給單獨呼叫與測試注入用的，不是給這裡用的。
            if _should_fetch_east_district_reg52(html_main, doctor_name):
                html_east = _queue_external_html(
                    "east",
                    ("east_html", doc_no),
                    REG52_BRANCH_TTL_SECONDS,
                    lambda: _fetch_east_district_reg52_html(None, doc_no, doctor_name),
                    f"east:{doc_no}",
                )

            if _should_fetch_huihe_reg52(doctor_name):
                html_huihe = _queue_external_html(
                    "huihe",
                    ("huihe_html", doc_no),
                    REG52_BRANCH_TTL_SECONDS,
                    lambda: _fetch_huihe_reg52_html(None, doc_no, doctor_name),
                    f"huihe:{doc_no}",
                )

            if _should_fetch_huisheng_reg52(doctor_name):
                html_huisheng = _queue_external_html(
                    "huisheng",
                    ("huisheng_html", doc_no),
                    REG52_BRANCH_TTL_SECONDS,
                    lambda: _fetch_huisheng_reg52_html(None, doc_no, doctor_name),
                    f"huisheng:{doc_no}",
                )

            if _should_fetch_tcmc_reg52(doctor_name):
                html_tcmc = _queue_external_html(
                    "tcmc",
                    ("tcmc_html", doc_no),
                    REG52_BRANCH_TTL_SECONDS,
                    lambda: _fetch_tcmc_reg52_html(None, doc_no, doctor_name),
                    f"tcmc:{doc_no}",
                )

            if doctor_name in AUH_DOCTOR_DOCNO_MAP:
                html_auh = _queue_external_html(
                    "auh",
                    ("auh_html", doctor_name, AUH_DOCTOR_DOCNO_MAP.get(doctor_name)),
                    REG52_AUH_TTL_SECONDS,
                    lambda: _fetch_auh_reg52_html(None, doctor_name),
                    f"auh:{AUH_DOCTOR_DOCNO_MAP.get(doctor_name)}",
                )

            def _run_external_job(label, cache_key, fetcher, stale_html=""):
                t0 = time.perf_counter()
                html = fetcher() or ""
                if html:
                    _cache_set(cache_key, html)
                elif stale_html:
                    # ★這裡才是「確實用了舊資料」★ 即時抓取失敗、改吃備援。
                    html = stale_html
                    degraded_sources.add(label)  # noqa: B023  closure 在同一輪內同步執行完，見 pyproject.toml
                return label, html, int((time.perf_counter() - t0) * 1000)

            if external_jobs:
                if len(external_jobs) == 1:
                    completed_external_jobs = [_run_external_job(*external_jobs[0])]
                else:
                    completed_external_jobs = []
                    max_workers = min(REG52_EXTERNAL_MAX_WORKERS, len(external_jobs))
                    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="r52ext") as pool:
                        futures = [
                            pool.submit(_run_external_job, label, cache_key, fetcher, stale_html)
                            for label, cache_key, fetcher, stale_html in external_jobs
                        ]
                        for fut in as_completed(futures):
                            completed_external_jobs.append(fut.result())
                for label, html, elapsed_ms in completed_external_jobs:
                    source_timing[f"{label}_fetch_ms"] = elapsed_ms
                    if label == "east":
                        html_east = html
                    elif label == "huihe":
                        html_huihe = html
                    elif label == "huisheng":
                        html_huisheng = html
                    elif label == "tcmc":
                        html_tcmc = html
                    elif label == "auh":
                        html_auh = html

            east_ok = False
            soup_east = None
            if html_east:
                soup_east = BeautifulSoup(html_east, "lxml")
                if soup_east.select_one("div.visitDate") or soup_east.select_one("table#dayoff"):
                    east_ok = True
            if east_ok:
                _strip_ext_appointments(appointments_by_date)
                parsed_east = _parse_east_fh1_schedule(soup_east)
                if parsed_east:
                    _merge_appointments_by_date(appointments_by_date, parsed_east)
            else:
                # 東區主機失敗時仍嘗試主院內嵌週表（FrontPage_Form1）
                # soup_main 可能是 None(本機解析器不可用) —— 見上面的說明
                parsed_branch = (_parse_branch_schedule(soup_main)
                                 if soup_main is not None else None)
                if parsed_branch:
                    _merge_appointments_by_date(appointments_by_date, parsed_branch)

            huihe_ok = False
            soup_huihe = None
            if html_huihe:
                soup_huihe = BeautifulSoup(html_huihe, "lxml")
                if soup_huihe.select_one("div.visitDate") or soup_huihe.select_one("table#dayoff"):
                    huihe_ok = True
            if huihe_ok:
                parsed_huihe = _parse_huihe_schedule(soup_huihe)
                if parsed_huihe:
                    _merge_appointments_by_date(appointments_by_date, parsed_huihe)

            huisheng_ok = False
            soup_huisheng = None
            if html_huisheng:
                soup_huisheng = BeautifulSoup(html_huisheng, "lxml")
                if soup_huisheng.select_one("div.visitDate") or soup_huisheng.select_one("table#dayoff"):
                    huisheng_ok = True
            if huisheng_ok:
                parsed_huisheng = _parse_huisheng_schedule(soup_huisheng)
                if parsed_huisheng:
                    _merge_appointments_by_date(appointments_by_date, parsed_huisheng)

            tcmc_ok = False
            soup_tcmc = None
            if html_tcmc:
                soup_tcmc = BeautifulSoup(html_tcmc, "lxml")
                if soup_tcmc.select_one("div.visitDate") or soup_tcmc.select_one("table#dayoff"):
                    tcmc_ok = True
                else:
                    # ★這一列是【新來源】,版型沒有實機驗證過★(見
                    #   `_fetch_tcmc_reg52_html`)。抓得到頁面卻不是掛號表版型時
                    #   若一聲不吭,總覽只是少一列 —— 使用者看到的是「醫師不見了」,
                    #   而查的人沒有任何線索。這一行就是那個線索。
                    logging.warning("老人醫院頁面取得了,但不是預期的掛號表版型:"
                                    "%s —— 總覽不會有這一列", doctor_name)
            if tcmc_ok:
                parsed_tcmc = _parse_tcmc_schedule(soup_tcmc)
                if parsed_tcmc:
                    _merge_appointments_by_date(appointments_by_date, parsed_tcmc)
                    logging.info("老人醫院 tcmc 併入 %d 天門診 (%s)",
                                 len(parsed_tcmc), doctor_name)
                else:
                    logging.warning("老人醫院掛號表解析後無可用門診資料: %s",
                                    doctor_name)
            if html_auh:
                soup_auh = BeautifulSoup(html_auh, "lxml")
                parsed_auh = _parse_cache_get("auh", html_auh)
                if parsed_auh is None:
                    parsed_auh = _parse_auh_reg52_schedule(soup_auh)
                    _parse_cache_set("auh", html_auh, parsed_auh)
                else:
                    source_timing["cache_hit_parse"] += 1
                auh_merged_slots = sum(len(v) for v in parsed_auh.values()) if parsed_auh else 0
                if parsed_auh:
                    _merge_appointments_by_date(appointments_by_date, parsed_auh)
                else:
                    logging.warning(f"亞大附醫解析後無可用門診資料: {doctor_name}")
                logging.info(f"AUH merged slots = {auh_merged_slots} ({doctor_name})")

            if html_east or html_huihe or html_huisheng or html_tcmc or html_auh:
                # [MG-01] 這是「先送一版讓 UI 有東西」的預備送出,但緊接著下面 _merge_dayoff_overrides
                # 會【原地】改寫同一個 appointments_by_date;若原樣把活 dict 交給 UI,UI 緒存進
                # all_doctors_data、主緒 _update_grid_data 無鎖迭代時 worker 正在原地合併 → 偶發
                # dict-changed-size 月曆重繪炸掉/畫出合併到一半的休診。與 6719 對齊:交出 deepcopy 快照。
                put_ui_message(ui_queue, UiClinicDataMessage(doctor_name=doc_no, data=deepcopy(appointments_by_date), refresh_gen=_rgen))

            if dayoff_data:
                _merge_dayoff_overrides(appointments_by_date, dayoff_data)

            if east_ok:
                east_dayoff = _parse_doctor_info_dayoff(soup_east, assume_east_branch=True)
                if east_dayoff:
                    _merge_dayoff_overrides(appointments_by_date, east_dayoff)

            if huihe_ok:
                huihe_dayoff = _parse_doctor_info_dayoff(soup_huihe, assume_huihe_branch=True)
                if huihe_dayoff:
                    _merge_dayoff_overrides(appointments_by_date, huihe_dayoff)

            if huisheng_ok:
                huisheng_dayoff = _parse_doctor_info_dayoff(soup_huisheng, assume_huisheng_branch=True)
                if huisheng_dayoff:
                    _merge_dayoff_overrides(appointments_by_date, huisheng_dayoff)

            if tcmc_ok:
                tcmc_dayoff = _parse_doctor_info_dayoff(soup_tcmc, assume_tcmc_branch=True)
                if tcmc_dayoff:
                    _merge_dayoff_overrides(appointments_by_date, tcmc_dayoff)

            data_count = sum(len(v) for v in appointments_by_date.values())
            if data_count == 0:
                raise ValueError("查無任何可用門診資料")

            if source_timing:
                logging.info(f"[SOURCE_TIMING] {doctor_name}: {source_timing}")
            logging.info(f"Check for {doctor_name} ({doc_no}) successful. Found {data_count} slots.")
            put_ui_message(ui_queue, UiRefreshTickMessage(doctor_name=doctor_name, refresh_gen=_rgen))
            # [codex] 這裡才是「完整成功的即時資料」(已併休診覆蓋)→ 唯一可以解鎖遠期止掛
            # 提醒掃描的來源。其他 emit(磁碟快取 fallback / 漸進式部分結果 / 快照重播 /
            # 錯誤)一律維持 is_live_final=False,不得讓掃描拿它們去寄信。
            #
            # ★[2026-08-02 外審 P1-04] 「完整成功」原本是【假的】★
            #   走到這裡只代表「合併之後有資料」，不代表每個來源都是新抓的。
            #   任何一個分院退回 stale（最久 15 分鐘前）時，這裡照樣宣告
            #   is_live_final=True —— 而那正是止掛提醒可以寄信的資格條件。
            #   於是主院是即時的、東區其實是 15 分鐘前的，系統當成一次完整的
            #   即時資料，用過期的掛號數寄出止掛提醒。
            #   ★宣稱要對得上實際知道的事★：有來源降級就不是即時資料。
            #   UI 照樣顯示（醫師看得到號碼），只是不取得寄信資格。
            live_final = not degraded_sources
            if degraded_sources:
                logging.warning(
                    "[SOURCE] %s 這一輪有來源退回舊資料（%s）→ 不取得止掛提醒的"
                    "寄信資格（畫面照常顯示）", doctor_name,
                    "、".join(sorted(degraded_sources)))
            put_ui_message(ui_queue, UiClinicDataMessage(
                doctor_name=doc_no, data=appointments_by_date,
                is_live_final=live_final, refresh_gen=_rgen))
            return

        except Reg52BackoffActive as e:
            last_exception = e
            if _emit_cached_appointments(str(e)):
                return
            logging.warning(f"Attempt {attempt + 1} for {doctor_name} skipped: {e}.")
            break

        except (requests.exceptions.RequestException, ValueError) as e:
            last_exception = e
            if _emit_cached_appointments(type(e).__name__):
                return
            wait_time = (attempt + 1) * 2
            logging.warning(f"Attempt {attempt + 1} for {doctor_name} failed: {e}. Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

    error_type = type(last_exception).__name__ if last_exception else "Unknown Error"
    if _emit_cached_appointments(f"all attempts failed ({error_type})"):
        return
    logging.error(f"All 3 attempts to check for {doctor_name} failed.")
    put_ui_message(ui_queue, UiRefreshTickMessage(
        doctor_name=doctor_name, refresh_gen=doctor_config.get("_refresh_gen")))
    put_ui_message(
        ui_queue,
        UiClinicDataMessage(doctor_name=doc_no, data={"error": f"查詢失敗 ({error_type})"},
                            refresh_gen=doctor_config.get("_refresh_gen")),
    )

def load_master_schedule_in_background(ui_queue: "Queue[UiMessage]", *, force: bool = False):
    logging.info("Loading master schedule in background...")
    refresh_master_schedule_if_needed(
        ui_queue,
        create_master_schedule_from_web,
        get_conf_path('cache_master_schedule.json'),
        force=force,
    )

# --- 8. 值班醫師查詢 ---
# 【效能 2026.05.20】duty timeout 從 40 降為 (connect=3, read=8)。內網應該快，
# 慢就是壞掉 — 等 40 秒只會把首屏拖垮。
_DUTY_HTTP_TIMEOUT = (3, 8)

def _perform_duty_query(session, roc_date_str):
    """forward01 值班查詢（GET 表單 + POST）。專用 session + 重試，避免與掛號搶鎖或單次逾時即失敗。"""
    duty_url = "https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx"
    cache_key = ("duty_query_html", roc_date_str)
    cached_html = _cache_get(cache_key, DUTY_CACHE_TTL_SECONDS)
    if cached_html is not None:
        return BeautifulSoup(cached_html, 'lxml')
    verify = not _is_internal(duty_url)
    last_exc = None
    for attempt in range(3):
        try:
            with _session_http_guard(session):
                response_get = session.get(duty_url, timeout=_DUTY_HTTP_TIMEOUT, verify=verify)
                response_get.raise_for_status()
                soup_get = BeautifulSoup(response_get.text, 'lxml')

                form_data = {}
                for input_tag in soup_get.find_all('input'):
                    input_type = input_tag.get('type', '').lower()
                    name = input_tag.get('name')
                    if name and input_type not in ['submit', 'image']:
                        form_data[name] = input_tag.get('value', '')

                for select_tag in soup_get.find_all('select'):
                    name = select_tag.get('name')
                    if name:
                        selected_option = select_tag.find('option', selected=True)
                        if selected_option and selected_option.has_attr('value'):
                            form_data[name] = selected_option['value']
                        else:
                            first_option = select_tag.find('option')
                            form_data[name] = first_option['value'] if first_option and first_option.has_attr('value') else ''

                form_data['Tb_sdate'] = roc_date_str
                form_data['Tb_edate'] = roc_date_str
                form_data['Bt_query'] = '查詢'

                response_post = session.post(duty_url, data=form_data, timeout=_DUTY_HTTP_TIMEOUT, verify=verify)
                response_post.raise_for_status()
                _cache_set(cache_key, response_post.text)
                return BeautifulSoup(response_post.text, 'lxml')
        except requests.exceptions.RequestException as e:
            last_exc = e
            logging.warning(f"DutyQuery ({roc_date_str}) attempt {attempt + 1}/3 failed: {e}")
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise RuntimeError("DutyQuery failed")

def fetch_duty_doctor(ui_queue: "Queue[UiMessage]", session: "_RequestsSession", r_doctor_map: dict[str, Any]):
    logging.info("Attempting to fetch today's duty doctor (Night Shift 1700-0800)...")
    doctor_name = "查詢失敗"
    found_target = False

    try:
        today = datetime.now()
        roc_year = today.year - 1911
        roc_date_str = f"{roc_year}{today.strftime('%m%d')}"
        logging.info(f"Looking for today's ROC date: {roc_date_str}")
        
        soup_post = _perform_duty_query(session, roc_date_str)
        rows = soup_post.find_all('tr')
        
        for row in rows:
            cells = row.find_all('td')
            # 確保欄位足夠 (HTML 表格結構: 日期/單位/地點/順序/類別/代碼/姓名/開始/結束/電話)
            if len(cells) > 8:
                date_cell_text = cells[0].get_text(strip=True)
                dept_cell_text = cells[1].get_text(strip=True)
                
                # [修正關鍵] 直接讀取第 8 欄 (Index 7) 的「開始時間」
                # HTML: <td>1700</td>
                start_time_text = cells[7].get_text(strip=True)
                
                if date_cell_text == roc_date_str and "皮膚科" in dept_cell_text:
                    
                    # 判斷開始時間是否為夜班時段 (17:00, 17:30, 18:00)
                    if start_time_text in ["1700", "1730", "1800"]:
                        
                        name_span = cells[6].find('span')
                        if not name_span: continue
                        
                        scraped_name = name_span.get_text(strip=True)
                        
                        # 找到名字後，去對應 R1/R2/R3 的姓名設定
                        matched_r_key = None
                        matched_r_info = None
                        
                        for r_key, r_info in r_doctor_map.items():
                            if r_info['name'] == scraped_name:
                                matched_r_key = r_key
                                matched_r_info = r_info
                                break
                        
                        if matched_r_key:
                            doctor_name = f"{matched_r_key} {matched_r_info['name']}"
                        else:
                            # 如果設定檔沒這個人，直接顯示抓到的名字
                            doctor_name = scraped_name
                            
                        logging.info(f"MATCH: Found Night Shift Doctor (Start: {start_time_text}): {doctor_name}")
                        found_target = True
                        break 

        if not found_target:
            if doctor_name == "查詢失敗": 
                logging.warning("Could not find suitable Night Shift R (Start time 1700/1730/1800).")
                doctor_name = "未找到"
                
    except requests.exceptions.RequestException:
        logging.error("A connection error occurred while fetching duty doctor.", exc_info=True)
        doctor_name = "網路錯誤"
    except Exception as e:
        logging.error(f"An unexpected error occurred while fetching duty doctor: {e}", exc_info=True)
        doctor_name = "查詢錯誤"
    
    put_ui_message(ui_queue, UiDutyDoctorMessage(doctor_name=doctor_name))
    return doctor_name not in {"查詢失敗", "網路錯誤", "查詢錯誤"}

def fetch_saturday_duty_doctor(ui_queue: "Queue[UiMessage]", session: "_RequestsSession", r_doctor_map: dict[str, Any]):
    logging.info("Attempting to fetch this week's Saturday duty doctor...")
    doctor_name = "查詢失敗"
    saturday_date = date.today()
    try:
        today = date.today()
        days_ahead = (5 - today.weekday() + 7) % 7
        saturday_date = today + timedelta(days=days_ahead)
        roc_year = saturday_date.year - 1911
        saturday_roc_date_str = f"{roc_year}{saturday_date.strftime('%m%d')}"
        logging.info(f"Looking for Saturday's ROC date: {saturday_roc_date_str}")
        soup_post = _perform_duty_query(session, saturday_roc_date_str)
        rows = soup_post.find_all('tr')
        for row in rows:
            cells = row.find_all('td')
            if len(cells) > 7:
                date_cell_text = cells[0].get_text(strip=True)
                dept_cell_text = ' '.join(cells[1].get_text(strip=True).split())
                time_cell_text = ' '.join(cells[2].get_text(strip=True).split())
                if (date_cell_text == saturday_roc_date_str and "1850 -皮膚科" in dept_cell_text and "On call(1700-0800)" in time_cell_text):
                    name_span = cells[6].find('span')
                    if name_span:
                        scraped_name = name_span.get_text(strip=True)
                        logging.info(f"Found Saturday duty doctor: {scraped_name}")
                        for r_key, r_info in r_doctor_map.items():
                            if r_info['name'] == scraped_name:
                                doctor_name = f"{r_key} {r_info['name']}"; break
                        else: doctor_name = scraped_name
                        break
        else:
            if doctor_name == "查詢失敗": logging.warning("Could not find Saturday's duty doctor for Dermatology."); doctor_name = "未找到"
    except requests.exceptions.RequestException: logging.error("A connection error occurred while fetching Saturday's duty doctor.", exc_info=True); doctor_name = "網路錯誤"
    except Exception as e: logging.error(f"An unexpected error occurred while fetching Saturday's duty doctor: {e}", exc_info=True); doctor_name = "查詢錯誤"
    put_ui_message(
        ui_queue,
        UiSaturdayDutyDoctorMessage(saturday_date=saturday_date, doctor_name=doctor_name),
    )
    return doctor_name not in {"查詢失敗", "網路錯誤", "查詢錯誤"}

def fetch_duty_vs(ui_queue: "Queue[UiMessage]", session: "_RequestsSession", vs_type: str):
    is_saturday = (vs_type == 'saturday_vs')
    log_prefix = "Saturday" if is_saturday else "Today's"
    logging.info(f"Attempting to fetch {log_prefix} duty VS...")
    doctor_name = "查詢失敗"
    try:
        today = date.today()
        target_date = today
        if is_saturday:
            days_ahead = (5 - today.weekday() + 7) % 7
            target_date = today + timedelta(days=days_ahead)
        
        roc_year = target_date.year - 1911
        roc_date_str = f"{roc_year}{target_date.strftime('%m%d')}"
        logging.info(f"Looking for {log_prefix} VS on ROC date: {roc_date_str}")
        
        soup_post = _perform_duty_query(session, roc_date_str)
        rows = soup_post.find_all('tr')
        
        found = False
        for row in rows:
            cells = row.find_all('td')
            if len(cells) > 7:
                date_cell_text = cells[0].get_text(strip=True)
                dept_cell_text = cells[1].get_text(strip=True)
                duty_type_text = cells[4].get_text(strip=True)
                
                # [修改] 移除 DEBUG Log
                # if date_cell_text == roc_date_str:
                #    logging.info(f"DEBUG ROW (VS): Dept='{dept_cell_text}' | Type='{duty_type_text}'")

                if (date_cell_text == roc_date_str and 
                    "皮膚科" in dept_cell_text and 
                    ("主治" in duty_type_text or "專科" in duty_type_text)):
                    
                    name_span = cells[6].find('span')
                    if name_span:
                        doctor_name = name_span.get_text(strip=True)
                        logging.info(f"Found {log_prefix} duty VS: {doctor_name}")
                        found = True
                        break
        
        if not found:
            if doctor_name == "查詢失敗": 
                logging.warning(f"Could not find {log_prefix} duty VS for Dermatology.")
                doctor_name = "未找到"

    except requests.exceptions.RequestException:
        logging.error(f"A connection error occurred while fetching {log_prefix} duty VS.", exc_info=True)
        doctor_name = "網路錯誤"
    except Exception as e:
        logging.error(f"An unexpected error occurred while fetching {log_prefix} duty VS: {e}", exc_info=True)
        doctor_name = "查詢錯誤"
        
    if vs_type == "saturday_vs":
        put_ui_message(ui_queue, UiSaturdayVsMessage(doctor_name=doctor_name))
    else:
        put_ui_message(ui_queue, UiTodayVsMessage(doctor_name=doctor_name))
    return doctor_name not in {"查詢失敗", "網路錯誤", "查詢錯誤"}

# --- 門診動態 reg64.cgi TimeCode（與 appointment.cmuh.org.tw/cgi-bin/reg64.cgi 參數一致）---
# 【重構 2026-05-21】reg64 / clinic display mode 函式 + CLINIC_DISPLAY_MODE_OPTIONS
# 抽到 cmuh_common.reg64_utils（與 scheduler.py 共用）
from cmuh_common.reg64_utils import (  # noqa: E402
    canonical_clinic_session_str as _canonical_clinic_session_str,
    clinic_int_count as _clinic_int_count,
    prev_session_cn as _prev_session_cn,
    reg64_clinic_quiet_hours as _reg64_clinic_quiet_hours,
    reg64_next_allowed_fetch_time as _reg64_next_allowed_fetch_time,
    reg64_time_code_from_local_clock,
    overrun_effective_time_code,
    is_residual_stale_closed,
    reg64_slot_cn,
    reg64_slot_label_color,
    session_boundary_datetime as _session_boundary_datetime,
    CLINIC_DISPLAY_MODE_OPTIONS,
    _normalize_clinic_display_mode,
    _clinic_display_mode_label,
    _clinic_display_mode_from_label,
    resolve_clinic_reg64_time_code,
)


# 門診動態燈號／候診輪詢間隔（秒）；07:00-00:00 一律 45-75 秒隨機，00:00-07:00 完全靜默
CLINIC_LIGHT_REFRESH_SECONDS = 60
# reg64 單次 HTTP 逾時（秒）；院方尖峰易逾時，略增並搭配共用退避與序向請求。
CLINIC_REG64_HTTP_TIMEOUT = 10
# 同一主機 reg64 共用退避計數，避免 181／182 兩 URL 各自累加 fail 至 90s 仍同時狂打
REG64_CMUH_BACKOFF_KEY = "reg64:appointment.cmuh.org.tw"
# 門診動態：近一月統計天數、關診判定（時段底線後連續無變動秒數）
CLINIC_METRIC_HISTORY_DAYS = 30
CLINIC_LIGHT_HISTORY_DAYS = 30

# [2026-08-01 外審 P2] 燈號歷史連續寫失敗幾次才出聲。門診輪詢很密（每診間每輪一次），
# 一次失敗多半是暫時鎖檔，講出來只是噪音；連續 20 次代表真的寫不進去了。
_CLINIC_LIGHT_WRITE_FAIL_ALERT_AT = 20
# 浮動視窗:連續「錯誤/逾時」達此次數,才把該診間【候選】視為「今天沒這個診」並隱藏。
# 給暫時性連線異常(冷啟動、換節、院方瞬斷)幾輪緩衝,避免把其實有診的診間從 pending 誤藏。
# 候選還要再過「有別的診間連得上(網路正常)」這關(_floating_network_seems_up 看
# _reg64_room_reachable);冷啟動 + 全網斷線時沒有任何診間可達 → 不隱藏(連線錯誤本身不是「沒診」
# 的證據,須有別的診間可達佐證網路正常)。
FLOATING_ERROR_HIDE_STREAK = 3
CLINIC_LIGHT_HISTORY_WINDOW_MINUTES = 9
CLINIC_DYNAMIC_STATE_FILENAME = "clinic_dynamic_state.json"
# ── 止掛提醒:不依賴 UI 的背景掃描前瞻天數(使用者定案 2026-07-17)────────────────
# 【為何存在】原本止掛提醒是寄生在主行事曆 refresh(_update_grid_data 且 is_future=False)
# 裡,而主行事曆錨在【本週一 + 2 週】→ 實際可提前偵測的天數會隨週內遞減(週一 13 天、
# 週五只剩 9 天、週日只剩 7 天);更遠的診次只出現在「未來週次」分頁,那裡傳 is_future=True
# 直接把寄信關掉、且資料只在該分頁被點開時才更新。結果:兩三週前就掛滿的熱門診次【永遠
# 不會提醒】(使用者實例 2026-07-17:7/30 晚上張廖年峰已 >129 人卻沒收到信)。
# 改為固定「今天起 N 天」,與日曆週脫鉤。
STOP_SIGNUP_SCAN_DAYS = 28

# 已寄出的止掛提醒信記錄(跨重啟去重用)。notify_key 內含日期。
# [MN-04] 止掛不限今天:對遠期診次寄信後,若在該診次到來前重啟,保留期以「寄出日」過濾
# ——保留期若短於前瞻視窗,遠期診次的記錄會在該診次到來【之前】就被剪掉 → 去重失效 →
# 同一診次重寄。故保留期【必須】大於 STOP_SIGNUP_SCAN_DAYS,且兩者綁在一起,免得日後有人
# 只調前瞻天數卻忘了同步保留期(28 天前瞻 + 21 天保留 = 第 21 天重寄一次)。
ALERT_EMAIL_SENT_FILENAME = "alert_email_sent.json"
ALERT_EMAIL_SENT_RETAIN_DAYS = STOP_SIGNUP_SCAN_DAYS + 14


# ── 止掛提醒醫師註冊表(單一真實來源)──────────────────────────────────────────
# 【為何存在:2026-08-06 外審 P1-01 的教訓】
# 舊做法把「哪些醫師要止掛提醒」用一條條 `if doc_name == "X" and self.alert_x_enabled`
# 散在【四條互不相干的路徑】:當週行事曆上色/通知、遠期背景掃描、優先刷新分級、設定頁。
# 2026-08-06 新增黃建仁/謝佳陵時接了門檻表、開關、存檔、UI、當週行事曆共九處,唯獨漏了
# 【遠期背景掃描】—— 於是使用者勾了開關,兩三週前就掛滿的診次永遠不寄提醒,而那正是遠期
# 掃描當初存在的唯一理由。最惡劣的是它【靜默】:UI 一切正常,信就是不來。
# 【修法】名字→開關屬性名 的註冊表當單一來源;所有通知路徑一律走
# `_enabled_doctor_threshold_maps()` / `_is_doctor_alert_enabled()`,不再各自 if。
# 【新增醫師只要改兩個地方】:這裡 + threshold_policy.DEFAULT_THRESHOLDS(與設定頁欄位)。
ALERT_DOCTORS = {
    "沈冠宇": "alert_shen_enabled",
    "陳駿升": "alert_chen_enabled",
    "黃建仁": "alert_huang_enabled",
    "謝佳陵": "alert_hsieh_enabled",
}


# ── 個別醫師止掛「優先刷新」分級（2026-07-13 使用者需求）───────────────────────
# 越接近門檻刷越密（只刷【該醫師】、不連動其他醫師）：
#   門檻-10(near)→ 30 分、門檻-5(mid)→ 15 分、門檻-3(critical)→ 10 分。
# tier 名稱 →(margin, 基準間隔秒)。判級時由最接近門檻往外試（critical→mid→near）。
PRIORITY_REFRESH_TIERS = (
    ("critical", 3, 10 * 60),
    ("mid", 5, 15 * 60),
    ("near", 10, 30 * 60),
)
PRIORITY_REFRESH_TIER_BASE = {name: base for name, _m, base in PRIORITY_REFRESH_TIERS}
# 反 bot 抖動幅度：實際間隔為基準的 ±(10%~20%)（幅度恆落在 10-20%、不會退化成固定
# 節拍被判為 bot、也不超過 20% 讓資料太舊）。
PRIORITY_REFRESH_JITTER_MIN = 0.10
PRIORITY_REFRESH_JITTER_MAX = 0.20
# 優先刷新檢查【喚醒間隔】（秒）。排程每 PRIORITY_REFRESH_CHECK_SECONDS 喚醒一次評估
# 「距上次是否已達目標間隔」。30 秒遠細於最短基準 10 分。
PRIORITY_REFRESH_CHECK_SECONDS = 30
# 排程喚醒延遲上限估計（秒）：schedule 於工作完成後才排下一次、master loop 每 5 秒 pump，
# 故實際喚醒可能比「上次觸發 + N×間隔」晚達近一個檢查間隔。抖動候選須【內縮】此邊際 →
# 即使喚醒延遲,實際觸發間隔仍落在 ±[10%,20%]、且絕不進位回基準（codex 第二輪指出：純
# 30s 網格假設完美對齊、未計排程延遲 → -10% 候選可能被延成 -4%）。取 2×檢查間隔保守覆蓋
# 實測 <35s 的最壞延遲；候選 t 之 [t, t+guard] 需完整落在子帶內。
PRIORITY_REFRESH_DRIFT_GUARD = 2 * PRIORITY_REFRESH_CHECK_SECONDS   # 60s


def _priority_refresh_jitter_choices(
        base_seconds: int,
        step: int = PRIORITY_REFRESH_CHECK_SECONDS,
        guard: int = PRIORITY_REFRESH_DRIFT_GUARD) -> tuple:
    """回傳基準的 ±(10%~20%) 抖動候選（秒），對齊 step 網格、且【排除基準值本身】。

    每個候選 t 皆滿足 [t, t+guard] 完整落在負向子帶 [-20%,-10%] 或正向子帶 [+10%,+20%]
    → 即使排程喚醒比目標晚（延遲 <guard），實際觸發間隔 = t + 延遲 仍落在 ±[10%,20%] 帶內
    且永不等於基準（反 bot、且忠實 10-20% 抖動）。候選 t 的 [t,t+guard] 相鄰重疊 → 加上
    連續的喚醒延遲,實際觸發時點連續覆蓋整個子帶。純函式以便測試。"""
    lo = base_seconds - base_seconds // 5           # -20%
    lo_edge = base_seconds - base_seconds // 10     # -10%
    hi_edge = base_seconds + base_seconds // 10     # +10%
    hi = base_seconds + base_seconds // 5           # +20%
    out = []
    v = (lo // step) * step
    if v < lo:
        v += step
    while v <= hi:
        # [t, t+guard] 需完整落在某一子帶（內縮 guard 抵銷喚醒延遲）
        if (lo <= v and v + guard <= lo_edge) or (hi_edge <= v and v + guard <= hi):
            out.append(v)
        v += step
    return tuple(out)


PRIORITY_REFRESH_JITTER_CHOICES = {
    name: _priority_refresh_jitter_choices(base)
    for name, base in PRIORITY_REFRESH_TIER_BASE.items()
}


def _priority_refresh_interval_seconds(base_seconds: int) -> int:
    """從該基準的 ±(10%~20%) 抖動候選中隨機取一（反 bot、避免固定節拍）。純函式以便測試。"""
    choices = _priority_refresh_jitter_choices(base_seconds)
    return random.choice(choices) if choices else base_seconds


NOTIFY_DO_NOT_DISTURB_START_HOUR = 0
NOTIFY_DO_NOT_DISTURB_END_HOUR = 8


# ── 電源策略 ────────────────────────────────────────────────────────────────
# 目標：主機【不休眠】（夜間監測/止掛提醒要繼續跑）。
#
# ★[2026-07-31 使用者定案] 螢幕逾時已從這裡拿掉★
#   原本會用 powercfg 把 monitor-timeout 設成 15 分鐘。使用者要求「刪除原本 15 分鐘
#   進入螢幕關閉的模式」，並定案【兩層都刪、螢幕只由按鈕控制】。
#
# ★[2026-08-01 外審 P2] 「不再設定」≠「已經刪掉」★
#   第一版只是把那兩條指令拿掉。但 `powercfg /change` 寫進的是【電源計畫】——
#   它留在機器上，不會因為改版或重開機而消失。於是所有已經跑過舊版的診間機，
#   螢幕【照樣】15 分鐘自己關掉：使用者要求刪掉的東西根本還在，而當時的註解卻寫著
#   「機器上原本是什麼就是什麼」—— 那句話在唯一有差別的那批機器上是錯的。
#   現在改成把 monitor-timeout(AC/DC) 設成 0（永不自動關），理由是使用者定案
#   【螢幕只由按鈕控制】：要做到這件事，OS 的計時器就必須是關的。
#   （沒有選外審建議的「一次性 migration」：那個做法假設我們之後不再管這個值，
#     可是院內 GPO 或別人手動改回 15 分鐘時，螢幕就又會自己關 —— 與定案矛盾。
#     每次啟動重設是冪等的，也跟下面睡眠/休眠的處置一致。舊值我們從來沒存過，
#     所以本來就不存在「還原成原值」這個選項，只能明講我們選了 0。）
#   本程式自己【從不】設 ES_DISPLAY_REQUIRED，所以也不會反過來擋住螢幕關閉。
_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001          # 只保系統不睡；【刻意不含】顯示器


def _keep_system_awake_display_free() -> None:
    """主緒呼叫：主程式存活期間系統不進睡眠（ES_CONTINUOUS 綁呼叫緒壽命→必須主緒），
    但不設 ES_DISPLAY_REQUIRED → 螢幕照電源計畫時間關閉。失敗僅記 log（非致命）。
    [codex P2] API 被拒時回 0（不拋例外）→ 檢查回傳值,不得誤報成功。"""
    try:
        prev = ctypes.windll.kernel32.SetThreadExecutionState(
            _ES_CONTINUOUS | _ES_SYSTEM_REQUIRED)
        if prev:
            logging.info("[電源] 已設定：主機不休眠（不含顯示器，螢幕可正常關閉）")
        else:
            logging.warning("[電源] SetThreadExecutionState 被拒（回 0），"
                            "主機防睡眠未生效——依電源計畫的睡眠停用兜底")
    except Exception:
        logging.warning("[電源] SetThreadExecutionState 失敗", exc_info=True)


def _apply_never_sleep_power_plan() -> None:
    """背景執行：以 powercfg 停用睡眠/休眠與螢幕逾時（主程式以 admin，權限足夠）。

    ★[2026-07-31 使用者定案；2026-08-01 外審 P2 修正] 螢幕逾時設 0，不是「不碰」★
    原本這裡把 monitor-timeout(AC/DC) 設成 15 分鐘。使用者要求刪除 15 分鐘進入螢幕
    關閉的模式，並定案【兩層都刪、螢幕只由設定頁的按鈕控制】。第一版只是不再送那
    兩條指令 —— 但 `powercfg /change` 是寫進電源計畫的，舊版寫下的 15 分鐘會留在
    機器上，跑過舊版的診間機因此【依然】15 分鐘關螢幕。要真的做到「只由按鈕控制」，
    這裡就得把它設成 0（永不自動關）。
    （函式也跟著改名：舊名 `_apply_screen_off_power_plan` 已經不描述它在做什麼了。）

    ★【刻意永久性——使用者定案 2026-07-24】這是診間機的「常態」電源設定，程式退出
    後【不還原】：這批機器需要主機永不睡（夜間監測/止掛提醒與 watchdog 都要跑）。
    （codex 曾提退出還原，屬一般軟體慣例，與本機群的使用情境相反，故明文不採）。★
    Chrome wake-lock 的處理【不在這裡】：只在我們自己啟動的 status driver 關掉
    Wake Lock API（chrome_options 的 disable-blink-features=WakeLock）——[codex P1]
    不可用全機 powercfg requestsoverride 壓 chrome.exe/python.exe 的 DISPLAY
    （永久生效且波及使用者自己的 Chrome 看影片等正當 keep-awake）。
    每條各自失敗只記 log，不影響其他條與主流程。"""
    cmds = (
        ("standby-timeout-ac", "0"), ("standby-timeout-dc", "0"),
        ("hibernate-timeout-ac", "0"), ("hibernate-timeout-dc", "0"),
        # ★0＝永不自動關螢幕★ 這一條同時也是在清掉【舊版自己寫下的 15 分鐘】
        ("monitor-timeout-ac", "0"), ("monitor-timeout-dc", "0"),
    )
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    failed = []
    for key, val in cmds:
        try:
            cp = subprocess.run(["powercfg", "/change", key, val],
                                creationflags=flags, capture_output=True,
                                timeout=15, check=False)
            # [codex P2] 檢查 returncode：無權限/不支援時不得無聲當成功
            if cp.returncode != 0:
                failed.append(key)
                logging.warning("[電源] powercfg /change %s 失敗 rc=%s: %r",
                                key, cp.returncode,
                                (cp.stderr or cp.stdout or b"")[:200])
        except Exception:
            failed.append(key)
            logging.debug("[電源] powercfg /change %s 例外", key, exc_info=True)
    if failed:
        logging.warning("[電源] 電源計畫【部分未生效】：%s（其餘已套用）",
                        "、".join(failed))
    else:
        # ★措辭鐵律★ 只講這支函式真的做過的事。
        logging.info("[電源] 電源計畫已強制：睡眠/休眠停用、螢幕逾時 0（永不自動關，"
                     "螢幕只由設定頁的按鈕控制）")


# ★[2026-07-31 使用者定案] 自動關螢幕【兩層都已移除】，螢幕只由設定頁的按鈕控制★
#   （移除的方式見上：monitor-timeout 設 0，不是「不再設定」—— 舊版寫下的 15 分鐘
#     會留在電源計畫裡，只是不再送指令的話等於沒刪掉。）
#   原本有：(1) 電源計畫 monitor-timeout 15 分鐘；(2) 閒置滿 15 分鐘的 watchdog
#   （廣播 SC_MONITORPOWER + 自動蓋黑幕）。使用者要求改成手動按鈕。
#   `_idle_seconds` 留著 —— 黑幕靠它判斷「使用者回來了沒」（見 screen_blackout.py）。
#   ★不要因為「以前有」就把 watchdog 加回來★：那是使用者明確刪掉的。


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def _idle_seconds() -> "float | None":
    """使用者最後一次鍵盤/滑鼠輸入距今秒數。

    ★[2026-07-30] 查不到回 `None`，不再回 0.0。★
    舊版失敗回 0.0（「當作剛有輸入 → 寧可不關」），方向是對的 —— 但那讓
    「`GetLastInputInfo` 一直失敗」跟「剛剛真的有人碰過鍵盤」長得一模一樣：
    螢幕永遠不會關，而 log 一行都沒有。這正是本 repo 的老病灶「讀取失敗被當成
    『沒有資料』」。呼叫端自己決定怎麼辦（仍然不關，但要講出來）。"""
    try:
        lii = _LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(lii)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            return None
        return _tick_delta(ctypes.windll.kernel32.GetTickCount(),
                           lii.dwTime) / 1000.0
    except Exception:
        logging.debug("[電源] GetLastInputInfo 例外", exc_info=True)
        return None


# 黑幕（自製全黑螢幕保護）。由主緒建立、watchdog 緒只透過 root.after 排程操作 ——
# Tk 不是 thread-safe，從 watchdog 緒直接動視窗會隨機炸掉整個 UI。
_screen_blackout = None
_screen_blackout_root = None


def screen_blackout_should_eat_this_hotkey() -> bool:
    """這一下熱鍵要不要吃掉？★熱鍵閘門用，會消耗一次性喚醒 token★

    任何例外都回 False（＝放行）。絕不可能卡在 True：黑幕狀態是從視窗狀態算出來的
    （不是記下來的旗標），而喚醒 token 是【一次性】的 —— 否則所有 F1-F12 會從此
    失效而沒人知道原因。

    ★[外審第 3 輪] 一次性★ 醫師按 F1 喚醒螢幕、馬上再按一次 F1，第二下必須正常
    動作。舊版用「1.5 秒時間窗」會把兩下都吃掉。"""
    bo = _screen_blackout
    if bo is None:
        return False
    try:
        # ★必須用 consume_wake_gate（純 Win32 + 一次性喚醒 token）★
        #   這個函式是在 `keyboard` 的 hook 緒上被呼叫的，不是 Tk 主緒。
        #   用 `bo.active`（winfo_*）會拋 `RuntimeError: main thread is not in
        #   main loop` → 下面的 except 把它當成「沒黑幕」 → 閘門在正式環境
        #   完全不生效（外審第 1 輪抓到）。
        return bool(bo.consume_wake_gate())
    except Exception:
        return False


# [O10] 拉長主院 cache TTL 120s → 300s（5 分鐘）；分院 180 → 600s（10 分鐘）
# 院方主機自身慢（~3-7s），cache 命中時 UI 立即顯示，不必每 2 分鐘抓一次
REG52_MAIN_TTL_SECONDS = 300
REG52_BRANCH_TTL_SECONDS = 600
REG52_DAYOFF_TTL_SECONDS = 600
REG52_MAIN_TIMEOUT = (5, 10)
REG52_DAYOFF_TIMEOUT = (3, 5)
REG52_EXTERNAL_MAX_WORKERS = 2
REG52_DAYOFF_BACKGROUND_MIN_INTERVAL_SECONDS = 30 * 60
REG52_EXTERNAL_BACKGROUND_MIN_INTERVAL_SECONDS = 20 * 60
DUTY_CACHE_TTL_SECONDS = 3600
REG64_MICRO_CACHE_SECONDS = 8
REG64_STALE_CACHE_SECONDS = 5 * 60
REG52_MAIN_BACKOFF_BASE_SECONDS = 30
REG52_MAIN_BACKOFF_MAX_SECONDS = 5 * 60
REG64_BACKOFF_BASE_SECONDS = 60
REG64_BACKOFF_MAX_SECONDS = 5 * 60
GLOBAL_REFRESH_SNAPSHOT_TTL_SECONDS = 180
CLINIC_CLOSE_PLATEAU_SECONDS = 30 * 60
# [2026-06-26] 拖班診(最後一次看診進展 last_activity_ts 發生在「過關診時間之後」)久久沒變更,可能是
# 醫師在看一個很久的病人/中間有空檔,而非真的關診。對這種「確認拖班」的診把 plateau 門檻拉長為 60 分,
# 避免把還在看的診誤判關診、從浮動視窗消失(實機:早診拖到下午 14:42 還在看卻不見了)。在關診時間前就停
# (last_activity_ts < boundary)的診維持 30 分正常偵測,不受影響。
# [Codex] 用 last_activity_ts(絕對時戳)判定 → 不必處理「過關診 > N 小時」太晚套門檻、或「剛好在 boundary
# 前後之間才進展」的漏判;且前一節/前一天的活動時戳必早於本節 boundary,跨日/跨節不會誤判。
CLINIC_CLOSE_PLATEAU_SECONDS_OVERRUN = 60 * 60  # 確認拖班(最後進展在關診時間後)的 plateau 門檻 = 60 分


from cmuh_common.reg64_utils import _reg64_tc_to_session_cn  # noqa: E402
# [P2-06 分層第一刀 2026-07-31] HIS 視窗／控制項的 Win32 原語搬到
# cmuh_common/his_window.py（15 個函式、427 行）。那一層正是本 repo 反覆出事的
# 地方（IsWindow/IsWindowVisible 混用、同 class 對話框誤判、殘留舊視窗），集中
# 之後才有一個地方可以加固，也才測得到（新模組有 _user32() 測試接縫）。
# ★沿用舊的私有名稱★：main.py 內部有 100+ 個呼叫點、tests/ 有多支直接用
#   `main._find_window_by_class_title` 這種名字。這一刀【只搬家、不改呼叫端】。
from cmuh_common.his_window import (
    # ── P2-06 第二刀（2026-07-31）：剩下的 Win32 葉子，14 個 / 216 行。
    #   `_dismiss_status_driver_alert` 刻意留在 main.py —— 那是 Selenium
    #   （打卡頁的 JS alert），放進 his_window 會是錯的分層。
    get_window_pid as _get_window_pid,
    get_class_name_of as _get_class_name_of,
    get_window_text as _get_window_text,
    screen_point_in_window as _screen_point_in_window,
    get_ime_focus_hwnd as _get_ime_focus_hwnd,
    send_key_to_window as _send_key_to_window,
    send_message_timeout_ex as _send_message_timeout_ex,
    send_yiling_menu_command as _send_yiling_menu_command,
    close_window as _close_window,
    click_control_center as _click_control_center,
    click_button_by_text as _click_button_by_text,
    click_button_normalized_text as _click_button_normalized_text,
    ensure_hospital_foreground as _ensure_hospital_foreground,
    scan_unknown_popups as _scan_unknown_popups,
    find_window_by_class_title as _find_window_by_class_title,
    collect_windows_by_class as _collect_windows_by_class,
    enum_class_in_window as _enum_class_in_window,
    enum_direct_children as _enum_direct_children,
    find_descendants_by_exact_text as _find_descendants_by_exact_text,
    find_descendant_by_class_text as _find_descendant_by_class_text,
    find_first_descendant_by_class as _find_first_descendant_by_class,
    # window_is_ancestor 第二刀後不再匯入：main.py 裡唯一的呼叫端
    # （_screen_point_in_window）也搬進 his_window 了，那個呼叫變成模組內部的。
    post_click_to_control as _post_click_to_control,
    send_enter_to_window as _send_enter_to_window,
    send_chars_to_window as _send_chars_to_window,
    bring_window_front as _bring_window_front,
    # send_window_to_back 刻意不匯入：全 repo 沒有任何呼叫端（搬家時才發現，
    # 它的舊 docstring 卻宣稱「用於 F9/F10 流程」）。見 his_window.py 的說明。
    force_ime_english as _force_ime_english,
    get_thread_focus as _get_thread_focus,
    wait_field_focus as _wait_field_focus,
)


def _hotkey_builtin_map_for_profile(profile: str) -> dict:
    """profile → 熱鍵鍵名 → 內建函式（覆寫載入失敗時回退）。

    新熱鍵配置 (2026-05-18 重排, F11 adaptive 2026-05-19)：
      F1=照光1, F2=照光2, F3=照光3, F4=冷凍, F5=KOH(13017),
      F9=腫瘤同意書, F10=切片同意書, F11=快速完成 (adaptive),
      F12=中止 (special key)
    F1-F5 + F9 + F10 + F11 全部 adaptive (Win32, 跨解析度)。"""
    common_adaptive = {
        "F1": script_F1_adaptive,
        "F2": script_F2_adaptive,
        "F3": script_F3_adaptive,
        "F4": script_F4_adaptive,
        "F5": script_F5_adaptive,
        "F9": script_F9_adaptive,
        "F10": script_F10_adaptive,
        "F11": script_F11_adaptive,
    }
    if profile in ("1920x1080", "1280x1024", "1024x768"):
        return dict(common_adaptive)
    return {}


# [2026-07-26 審查 ★該來的信永遠不來★] 「觸發了止掛提醒、但收件人清單是空的」原本是
# 完全靜默的:兩條寄送路徑都只是 `if not recipients: return False` / `if rcpts:`,
# 沒有任何 log。使用者看到功能開著、門檻也設了,信卻永遠不來,而且查 log 也查不到原因。
# 這裡做節流告警(同一天只講一次),避免掃描迴圈洗版。
_REG64_TABLE_MISSING_LOGGED: dict = {}


def _log_reg64_table_missing_once(room_code, had_light_anchor: bool,
                                  is_closed: bool, is_stopped: bool) -> None:
    """reg64 找不到病人清單表格時留一則診斷(每個診間每天一次)。

    [2026-07-26 審查] 只記錄、不改變行為 —— 見呼叫點說明。記下「燈號錨點有沒有出現」
    是關鍵鑑別資訊:錨點有=頁面是對的但表格不見了(可疑);錨點也沒有=多半根本不是該頁面。

    [外審] 節流鍵必須含【訊號等級】,不能只用 (診間, 日期):
    同一診間清晨常因未開診而合法缺表(低訊號),若那筆先佔掉當天的額度,
    稍後真正要蒐證的「看診中、有燈號錨點、表格卻不見」(高訊號)就永遠不會被記下 ——
    等於這個診斷專門漏掉唯一有價值的案例。
    """
    try:
        today_s = datetime.now().strftime("%Y-%m-%d")
        # 高訊號 = 頁面是對的(有錨點)、而且正在看診(非關診/未開診),表格卻不見了。
        level = ("high" if (had_light_anchor and not is_closed and not is_stopped)
                 else "low")
        key = (str(room_code), level)
        if _REG64_TABLE_MISSING_LOGGED.get(key) == today_s:
            return
        _REG64_TABLE_MISSING_LOGGED[key] = today_s
        logging.warning(
            "[reg64] 診間 %s 找不到病人清單表格(bgcolor=#fffff0)——"
            "現場人數會顯示 0。訊號=%s、燈號錨點=%s、已關診=%s、未開診=%s。"
            "若當下實際【有】候診病人,請把這行提供給開發者"
            "(本日每診間、每種訊號各記一次)",
            room_code, level, "有" if had_light_anchor else "無",
            is_closed, is_stopped)
    except Exception:
        logging.debug("[reg64] 表格缺失診斷記錄失敗", exc_info=True)


_ALERT_NO_RECIPIENT_WARNED_DAY = [""]


def _warn_alert_has_no_recipients(where: str, *,
                                  threshold_reached: bool = True) -> None:
    """收件人清單是空的 → 告警不會寄出。節流成一天一次(掃描是分鐘級迴圈,不節流會洗版)。

    threshold_reached:呼叫點是否【已經確認有診次達到門檻】。
    [外審] 措辭必須跟呼叫點確知的事實一致 —— 遠期掃描是在【還沒檢查任何診次之前】
    就因為沒有收件人而返回,那時說「已達門檻」是程式不知道的事。
    """
    today_s = datetime.now().strftime("%Y-%m-%d")
    if _ALERT_NO_RECIPIENT_WARNED_DAY[0] == today_s:
        return
    _ALERT_NO_RECIPIENT_WARNED_DAY[0] = today_s
    what = ("已達止掛門檻但【收件人清單是空的】→ 這封提醒不會寄出"
            if threshold_reached else
            "【收件人清單是空的】→ 本輪不執行(就算有診次達門檻也不會通知)")
    logging.warning(
        "[ALERT] %s:%s。請到設定頁的「止掛提醒收件人」加入 email(本日只提示一次)",
        where, what)


_alert_ledger_lock = threading.Lock()
_alert_ledger_obj = None


def _get_alert_ledger():
    """止掛/系統信共用的寄送帳本（第一次用才建；失敗回 None → 呼叫端略過）。

    ★[2026-08-07 外審 AT/AW]★ 帳本是【觀測】用的,絕不可因為它壞掉就寄不出信,
    所以所有接點都 fail-open。與 consult_query 用的是同一個檔案、同一套 contract。
    """
    global _alert_ledger_obj
    with _alert_ledger_lock:
        if _alert_ledger_obj is None:
            try:
                from cmuh_common.delivery_ledger import DeliveryLedger
                _alert_ledger_obj = DeliveryLedger()
            except Exception:
                logging.warning("[delivery] 帳本初始化失敗(寄信不受影響)",
                                exc_info=True)
                return None
        return _alert_ledger_obj


class SendResult:
    """止掛信的寄送結果。★是布林、但不只是布林★（#71 批次 Z 下半）

    四個既有呼叫端都寫 `bool(_send_alert_email_via_smtp(...))`，兩個止掛呼叫端
    寫 `if _send_alert_email_via_smtp(...)` —— 所以這個物件必須在 `if` 底下
    表現得跟舊的 `True`/`False` 一模一樣，否則就是偷偷改掉六個地方的行為。

    ★但「結果不明」不可以繼續假裝成「已送達」★
    回 True 讓呼叫端寫下【永久】去重記號；而批次 U 之後回查會把它收斂成
    「其實沒寄到」—— 兩個真相來源打架，且錯的那個(永久記號)贏，
    那一則止掛提醒就永遠不會再寄。`unknown` 讓呼叫端改寫**暫時性**抑制。
    """

    __slots__ = ("sent", "unknown", "delivery_id", "message_id", "business_key")

    def __init__(self, sent: bool, *, unknown: bool = False,
                 delivery_id: str = "", message_id: str = "",
                 business_key: str = ""):
        self.sent = bool(sent)
        self.unknown = bool(unknown)
        self.delivery_id = delivery_id
        self.message_id = message_id
        self.business_key = business_key

    def __bool__(self) -> bool:
        """★不重寄★ —— 送達與「結果不明」都回 True（與舊行為相同）。"""
        return self.sent

    def __repr__(self) -> str:                       # pragma: no cover
        return "SendResult(sent=%r, unknown=%r)" % (self.sent, self.unknown)


def _send_alert_email_via_smtp(subject: str, body: str,
                                recipients: list, timeout: float = 60.0,
                                category: "str | None" = None,
                                business_key: str = "",
                                durable_body: bool = False) -> "SendResult":
    """達到門檻時透過 SMTP (Gmail) 寄信。回傳是否成功（失敗只 log，不影響主程式）。

    為何用 SMTP 不用 Outlook：admin 行程的 Outlook COM 會起一個 admin Outlook
    實例，用 administrator 的 MAPI profile（通常沒設定郵件帳號），mail.Send()
    成功但信永遠卡在隱形 Outbox 寄不出。SMTP 跳過整個 UAC 跟 Outlook profile
    地獄，admin/user 任何權限都能寄。設定見 settings/smtp_credentials.json。"""
    if not recipients:
        _warn_alert_has_no_recipients("SMTP 寄信")
        return SendResult(False)
    try:
        from cmuh_common.smtp_mail import (
            CATEGORY_CLINICAL, DeliveryOutcomeUnknown, SmtpNotConfiguredError,
            send_mail,
        )
    except Exception:
        logging.warning("smtp_mail 模組載入失敗，止掛信跳過", exc_info=True)
        return SendResult(False)
    # ★[2026-08-07 外審 AT/AW] 每一則通知都進寄送帳本★
    #   begin 在送出【之前】：送出當下斷電時，重啟後看到的是一筆待查的
    #   SUBMITTING，而不是「什麼都沒發生」。business_key 預設用主旨
    #   （止掛的主旨已含日期/診次/醫師，足以識別同一則事件）。
    # ★[2026-08-08 外審第 10 輪 P2-07] Message-ID 要在寄之前就決定★
    #   舊寫法完全不傳:`_build_message` 每次自己 `make_msgid()`,而帳本記的
    #   `message_id` 是空字串。於是「結果不明」那一筆根本沒有東西可以拿去
    #   Gmail 寄件備份回查 —— 而「回查收斂」正是我們對 UNKNOWN 的整套說法。
    #   宣稱要對得上實作:先產生、同時交給帳本與信本身。
    try:
        from email.utils import make_msgid as _make_msgid
        _msgid = _make_msgid()
    except Exception:
        _msgid = ""
    _led = _get_alert_ledger()
    _did = ""
    if _led is not None:
        # ★business_key 要是【事件】的識別,不是主旨★
        #   主旨含「目前人數」,人數一變就成了另一件事;而呼叫端本來就有一把
        #   跨重啟去重用的 `notify_key`(含日期/診次/醫師)。兩邊用同一把鑰匙,
        #   帳本才有機會跟去重機制對得起來。
        try:
            # ★同一個事件只有一個 sender 可以開始★(外審 2026-08-18 P1-01)
            #   自動更新交棒【刻意】先放開單例互斥、才收背景工作:舊
            #   generation 的 SMTP 還在飛(帳上是 SUBMITTING、去重檔還沒
            #   寫),新 generation 掃到同一則止掛事件就會再寄一封。
            #   同一筆交易仲裁「同 key 還活著的初次紀錄 + 它底下結果未定的
            #   補寄」;拿不到就這一輪不寄(那位 sender 的結果會自己入帳,
            #   失敗的話下一輪就 claim 得到)。
            _did = _led.claim_initial_delivery(
                business_key=business_key or f"alert:{subject}",
                category=category or "clinical",
                recipients=list(recipients), subject=subject,
                message_id=_msgid,
                # ★落地與否由呼叫端【明確】決定★(外審 AD-3 第 1
                #   輪 P1-3):這是共用 helper,別的呼叫端(讀回
                #   稽核不符等)的內文含病歷號 —— 預設不落地,
                #   只有止掛那兩條臨床路徑 opt-in(它們的補寄
                #   價值明確,且帳本另有獨立的 body 保留期)。
                body_text=(body or "") if durable_body else "",
                # ★只有【呼叫端明講】的 key 才拿來當寄送機會識別★
                #   (批次AE-8):止掛信傳進來的 `notify_key` 本來就是
                #   「哪一天、哪一診次、哪位醫師」= 一次機會。而退化用的
                #   `alert:{主旨}` 不是 —— 開發者告警的主旨天天一樣,
                #   拿它當機會識別會讓第一封成功之後【再也不會有第二封】。
                occurrence_keys=((business_key,) if business_key else ()))
            if not _did:
                logging.warning("[delivery] ★同一則通知已有其他寄送者負責 →"
                                " 本輪不寄★(business_key=%s)",
                                business_key or subject)
                # ★回 False:呼叫端不會記去重★ —— 那位 sender 若失敗,
                #   下一輪掃描會重新嘗試(不會因此漏掉這則提醒)。
                return SendResult(False)
        except Exception:
            # 帳本這一刻不可用 → ★依既有定案照寄★(availability-first,
            #   2026-08-05 事故後的產品政策:帳本壞掉不停臨床通知)。
            logging.warning("[delivery] 取得事件所有權失敗 → 照既有政策仍寄出"
                            "(這一封沒有帳)", exc_info=True)
            _did = ""
        if _did:
            try:
                _led.mark_submitting(_did)
            except Exception:
                # 紀錄已經落地了 —— 不可以把 _did 丟掉,否則沒人會結案它,
                # 磁碟上會留一筆永遠 PREPARED、其實已寄出的孤兒。
                logging.warning("[delivery] 標記止掛 SUBMITTING 失敗(仍會結案)",
                                exc_info=True)

    def _settle(**kw_settle):
        if not (_led is not None and _did):
            return
        try:
            _led.settle(_did, **kw_settle)
        except Exception:
            logging.debug("[delivery] 寫回止掛寄送結果失敗(略過)", exc_info=True)

    try:
        # [2026-07-30 外審 P2-02] category 決定吃哪一份寄信配額。不傳＝臨床
        # （止掛提醒是這個 helper 的主要用途）；系統／除錯類的呼叫端自己標明。
        # ★具名參數,不用 `**kw`★:那個 dict 是 `dict[str, str]`,展開時
        #   pyright 會拿 str 去比對【每一個】關鍵字參數的型別(含新加的
        #   bool/int 參數)—— 每加一個參數就多一筆假的型別債。
        def _rcpt_landed(accepted, refused) -> bool:
            """★逐位 RCPT 結果在 DATA 之前落地★(外審 2026-08-17 P1-01)。

            止掛信也走同一條路:「A 收 B 拒」若等 send 回來才寫帳,中間
            crash 就只剩「信在寄件備份裡」—— 整封 Message-ID 回查會把 B
            也判成已送達。落不了地不中止(臨床通知 availability-first),
            只是那一封退回舊的風險等級。

            ★帳本寫不進去時,在 DATA 之前改存跨 process 寄存處★
            (外審第五輪 P1-02):`LedgerUnavailable` 是這套設計明確要處理
            的故障,而寄存處是純檔案 —— 帳本掛了照樣寫得進去。舊寫法要等
            SMTP 回來、呼叫端跑到 `_persist_known_refusals()` 才會存;
            中間斷電就什麼證據都沒有,回查把被拒的那位判成已送達。
            """
            if not (_led is not None and _did and refused):
                return True
            try:
                _led.record_refusals(_did, refused)
                return True
            except Exception:
                logging.debug("[delivery] 止掛信逐位拒收落地失敗",
                              exc_info=True)
            try:
                from cmuh_common.delivery_reconcile import (  # noqa: PLC0415
                    stash_refusal,
                )
                if stash_refusal(_did, refused):
                    logging.warning("[delivery] 止掛信逐位拒收改存寄存處"
                                    "(帳本此刻不可用)")
                    return True
            except Exception:
                logging.debug("[delivery] 止掛信拒收寄存也失敗", exc_info=True)
            logging.error("[delivery] ★這一封止掛信沒有 durable 的逐位證據★"
                          " —— 帳本與寄存處都寫不進去;若中途斷電,"
                          "被拒的收件人可能被回查誤判成已送達")
            return False

        refused = send_mail(recipients=recipients, subject=subject, body=body,
                            attachment_path=None, timeout=timeout,
                            # 不傳＝臨床(止掛提醒是這個 helper 的主要用途);
                            # 系統／除錯類的呼叫端自己標明(外審 P2-02)。
                            category=(category or CATEGORY_CLINICAL),
                            message_id=(_msgid or None),
                            # ★只留一層重試★(外審第五輪 P1-01):內層重試
                            #   會讓 RCPT 證據跨嘗試累積(第一次被拒、第二次
                            #   收下 → 帳上還留著 TRANSIENT → 補寄再寄一封
                            #   給已經收到的人)。失敗不記去重,下一輪掃描
                            #   本來就會再寄,所以不會因此漏掉這則提醒。
                            max_retries=0,
                            on_rcpt_result=_rcpt_landed) or {}
        _settle(refused=refused)
        if refused:
            # [2026-07-26 外審] send_mail 的回傳值【不可】丟掉:部分收件人被拒時
            # smtplib 是正常返回的,舊版一律回 True → 呼叫端把這則告警記成「已寄出」
            # 並永久去重 → 那些人這輩子都收不到這則止掛/稽核/改版告警,而且無跡可循。
            #
            # 為什麼仍回 True(而不是 False):至少有一個人收到了,這則事件確實已發出。
            # 回 False 會讓呼叫端不記錄去重 → 每個掃描週期都重寄 → 已收到的人被重複
            # 轟炸,而被拒的位址(打錯字/不存在)不會因為重寄就變好。真正的修法是把
            # 錯的收件人改掉,所以這裡把「誰沒收到」用 error 級別講清楚給人看。
            logging.error(
                "[ALERT] 「%s」有收件人沒收到信:%s —— 請檢查收件人設定(位址打錯/"
                "信箱已滿);其餘收件人已送達,本則不會重寄以免重複轟炸",
                subject, ", ".join(sorted(str(r) for r in refused)))
        return SendResult(True)
    except SmtpNotConfiguredError as e:
        _settle(failed=True)
        logging.warning("止掛提醒寄信跳過（SMTP 尚未設定）：%s", e)
        return SendResult(False)
    except DeliveryOutcomeUnknown as e:
        _settle(unknown=True)
        # ★[2026-08-07 外審] 「結果不明」不可以當成失敗★
        #   舊版讓它掉進下面的 `except Exception` → 回 False → 呼叫端釋放 claim
        #   → 下一輪掃描再寄一次。但 UNKNOWN 的定義正是「伺服器可能已經收下」,
        #   於是醫師收到兩封(甚至每輪一封)同樣的止掛提醒。
        #
        #   ★為什麼回 True(視為已寄)★
        #   ★[2026-08-08 外審第 10 輪 P1-03] 這裡原本寫著「UNKNOWN 只在
        #    【DATA 已提交】時才成立」—— 那句話當時【是假的】★:smtp_mail 的
        #    `_submit` 包住的是整個 `send_message()`,連 MAIL FROM / RCPT TO
        #    階段的逾時都被蓋上「已提交」的章,然後在這裡被當成已寄、永久去重。
        #    現在 `_submit` 改用低階流程,ambiguous 的邊界真的落在 `data()` 上,
        #    這句話才第一次成立。留著這段歷史,是因為「註解宣稱的性質，實作
        #    未必真的有」正是這個專案反覆踩到的那個坑。
        #   那個時點 Gmail 幾乎必然已經收下。相較之下:
        #     回 False → 幾乎一定重複寄(而且會每輪重複);
        #     回 True  → 只有在「真的沒送到」的少數情況才會漏一則。
        #   兩害相權取其輕,並且用 error 級別把它講清楚,讓人可以事後查證。
        #   (真正的解法是持久化 delivery ledger + Message-ID 回查 Gmail Sent,
        #    屬於還沒做的架構項;在那之前這是最不傷人的選擇。)
        logging.error(
            "[ALERT] 「%s」寄送結果不明(伺服器可能已收下,逾時沒看到最終回應)"
            " → 本則【視為已寄、不重寄】以免醫師收到重複提醒;"
            "請到 Gmail 寄件備份確認是否送達:%s", subject, e)
        return SendResult(True, unknown=True, delivery_id=_did,
                          message_id=_msgid,
                          business_key=business_key)
    except Exception as e:
        _settle(failed=True)
        logging.warning("止掛提醒 SMTP 寄信失敗：%s", e)
        return SendResult(False)


def _send_alert_email_via_outlook(subject: str, body: str,
                                  recipients: list, timeout: float = 60.0,
                                  sender_account: str = "") -> bool:
    """【已淘汰，保留作為備援】透過 Outlook 寄信。
    主流請用 _send_alert_email_via_smtp（直接走 Gmail SMTP，不會卡 Outbox）。

    sender_account：強制用此 SMTP 地址對應的 Outlook 帳號寄。找不到時退回
    預設帳號，並在 log 留 warning。空字串則直接用 Outlook 預設帳號。

    回傳是否成功（失敗只記 log，不影響主程式運作）。"""
    if not recipients:
        return False
    result: dict = {}

    def _worker() -> None:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            try:
                outlook = win32com.client.GetActiveObject("Outlook.Application")
            except Exception:
                outlook = win32com.client.DispatchEx("Outlook.Application")
            mail = outlook.CreateItem(0)  # olMailItem
            mail.To = "; ".join(recipients)
            mail.Subject = subject
            mail.Body = body
            # 強制寄件人帳號（SendUsingAccount）
            if sender_account:
                target = sender_account.strip().lower()
                picked = None
                try:
                    accounts = outlook.Session.Accounts
                    for i in range(1, accounts.Count + 1):
                        acc = accounts.Item(i)
                        try:
                            smtp = (acc.SmtpAddress or "").strip().lower()
                        except Exception:
                            smtp = ""
                        if smtp == target:
                            picked = acc
                            break
                except Exception:
                    logging.warning("列舉 Outlook accounts 失敗", exc_info=True)
                if picked is not None:
                    try:
                        # SendUsingAccount 在某些 Outlook 版本要走 _oleobj_ Invoke
                        mail._oleobj_.Invoke(*(0xF01C, 0, 8, 0, picked))
                    except Exception:
                        try:
                            mail.SendUsingAccount = picked
                        except Exception:
                            logging.warning("無法套用 SendUsingAccount，將以預設帳號寄",
                                            exc_info=True)
                else:
                    logging.warning(
                        "Outlook 找不到帳號 %r，將以預設帳號寄止掛提醒信",
                        sender_account)
            mail.Send()
            result["ok"] = True
        except Exception as e:  # noqa: BLE001
            result["error"] = e
        finally:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass

    t = threading.Thread(target=_worker, name="AlertMailSender", daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        logging.warning("止掛提醒寄信逾時（>%ss），放棄", int(timeout))
        return False
    if result.get("error"):
        logging.warning("止掛提醒寄信失敗：%s", result["error"])
        return False
    return bool(result.get("ok"))


# --- 9. UI 與應用程式主體 ---
class AutomationApp:
    def __init__(self, root: tk.Tk, master_schedule: dict):
        # [perf r5] splash 已顯示 → 此時才載入延後的重量級網路相依(requests/urllib3/bs4)，
        # 填入模組全域供後續抓網函式使用。必須在任何網路呼叫之前(放 __init__ 最前)。
        _ensure_network_imports()
        self.root = root
        version_date, version_build = CURRENT_VERSION.rsplit(".", 1)
        self.root.title(f"中國醫皮膚科主程式 v{version_date}.{version_build.zfill(2)}")
        place_tk_window_on_preferred_monitor(self.root)
        _apply_tk_window_icon(self.root)
        
        # [雙螢幕] 解析度偵測一律以「主螢幕」為準(GetSystemMetrics)，而非虛擬桌面。
        # winfo_screenwidth() 在 Windows 雖然也回主螢幕，但用 GetSystemMetrics 可確保
        # 「精準命中 1920×1080 → 不縮放」的行為，不受 Tk 版本差異影響(避免誤觸座標縮放)。
        _prim_w, _prim_h = get_primary_monitor_size()
        self.screen_width = _prim_w or self.root.winfo_screenwidth()
        self.screen_height = _prim_h or self.root.winfo_screenheight()
        self.hotkey_version = None
        if self.screen_width == 1920 and self.screen_height == 1080:
            self.hotkey_version = '1920x1080'
        elif self.screen_width == 1280 and self.screen_height == 1024:
            self.hotkey_version = '1280x1024'
        elif self.screen_width == 1024 and self.screen_height == 768:
            self.hotkey_version = '1024x768'
        self.hotkey_profile = self.hotkey_version or self._select_adaptive_hotkey_profile()

        self.f_lg = 10
        self.f_md = 9
        self.f_sm = 8
        if self.screen_width <= 1024:
            self.f_lg = 9
            self.f_md = 8
            self.f_sm = 7
        logging.info(f"Resolution: {self.screen_width}x{self.screen_height}. Fonts: {self.f_lg}/{self.f_md}/{self.f_sm}")

        self.root.resizable(True, True)
        self.root.protocol("WM_DELETE_WINDOW", self.shutdown_app)

        self.clinic_trackers = {}
        self.history_cache = []
        self._load_history_cache()

        self._shutting_down = False
        self._exit_cleanup_done = False
        self._ui_queue_poll_id = None
        self._refresh_pending = False
        self._save_cache_pending = {}
        self._save_cache_latest = {}
        self._avg_history_cache = {}  # [優化] 快取歷史平均，避免每次重算
        self._refresh_lifecycle = OutpatientRefreshLifecycle(
            max_age_seconds=_REFRESH_WORKER_MAX_AGE_SEC)
        self._refresh_progress_total = 0
        self._refresh_progress_done = 0
        self._heavy_modules_ready = False
        self._heavy_modules_loading = False
        self._settings_promo_loaded = False
        self._settings_promo_loading = False
        self._clock_status_worker_running = False
        # [GPT-5.6 P1 2026-07-16] 打卡查詢「世代序號」:180s age 保險允許卡死的舊 worker 尚未
        # 結束就開新一輪,兩者共用 driver。序號只由主緒在開新一輪時 +1;worker 收尾/發布結果
        # 前比對自己的 gen 是否仍是最新 → 晚完成的舊 worker 不清新一輪的旗標、不覆寫新結果。
        self._clock_status_generation = 0
        # [2026-07-15 跨夜] 打卡查詢失敗自動重試（3 分鐘、連續上限 5 次、成功歸零）：
        # 排程一天只有 07:40/08:00/17:03，任一次暫時性失敗原本會灰燈掛到下個排程。
        self._clock_status_retry_count = 0
        self._clock_status_retry_after_id = None
        self._clinic_duplicate_rooms_notice = ()
        self._clinic_lights_worker_running = False
        self._clinic_stat_pending_keys = set()
        self._clinic_stat_pending_lock = threading.Lock()
        self._future_tab_grid_stale = True  # 未來週次分頁需在資料更新後重繪；切回時若未過期可跳過以減少卡頓
        self._bottom_links_hidden = False  # 與 links_frame 顯示狀態同步，避免重複 grid 觸發版面重算
        self._subsystem_running = False
        self._subsystem_lock = threading.Lock()
        self._subsystem_token = 0
        self._subsystem_thread_ident = None   # 目前流程 thread 的 ident(供搶占/取消)
        self._subsystem_thread = None          # 目前流程 thread 物件(供搶占判斷)
        self._subsystem_current_hotkey = None  # 目前流程的熱鍵名稱(供同熱鍵搶占判斷)
        self._last_hotkey_busy_notice_at = 0.0
        # === 熱鍵健康監看狀態 ===
        # heartbeat hook 最近一次看到任何按鍵事件的時間（monotonic）。
        self._hk_last_event_monotonic = time.monotonic()
        self._hk_heartbeat_handle = None        # keyboard.hook() 回傳的移除把手
        self._hk_dead_strikes = 0               # 連續探針未回應次數
        self._hk_auto_restart_count = 0         # 本 session 已自動重啟次數
        self._hk_last_auto_restart_monotonic = 0.0
        self._active_notices = []
        self.startup_phase_text = tk.StringVar(value="啟動中")
        self.app_version_text = tk.StringVar(value=f"v{CURRENT_VERSION}")
        self.last_refresh_text = tk.StringVar(value="更新: --")
        self.hotkey_display_note = tk.StringVar(value="")
        self._log_backlog = []

        # [O15] Queue 加上界，避免極端狀況 OOM；UI 端用 get_nowait 批次拉取
        self.ui_queue = Queue(maxsize=10000)
        self.all_doctors_data = {}
        self.master_schedule = master_schedule
        self._master_schedule_by_weekday = defaultdict(list)
        self._master_schedule_self_paid = {}
        self._rebuild_master_schedule_index()

        # [核心修正]：全域執行緒任務池與互斥鎖，阻絕無限制的 Thread spawning 與字典寫入衝突
        self.bg_executor = BoundedThreadPoolExecutor(
            max_workers=10,
            max_pending=60,
            thread_name_prefix="AppBgTask",
            reject_message="main background task backlog is full",
        )
        # [2026-06-16 韌性] 鎖使用守則(避免 ABBA 死鎖):原則上一次只持有一把鎖，
        # 且不在持鎖時做網路/磁碟/子行程 I/O。需要巢狀時，固定由外而內取得：
        #   _refresh_lifecycle._lock → _subsystem_lock → _tracker_lock
        #   → _doctor_data_lock → _clinic_dynamic_state_lock → _history_lock
        #   → _alert_state_lock
        # 門診資料寫入會在生命週期鎖內取得 _doctor_data_lock 和 _alert_state_lock；
        # 因此持有後兩者時不得呼叫生命週期方法。submit_if_current 所收的函式
        # 在生命週期鎖內執行，只能做短暫的本機提交，不得阻塞或回呼生命週期。
        # status_driver_pool 的 init_lock→lock 為獨立子系統，不與上列交叉持有。
        self._tracker_lock = threading.Lock()
        self._history_lock = threading.Lock()
        self._doctor_data_lock = threading.Lock()
        self._clinic_dynamic_state_lock = threading.Lock()
        self._clinic_dynamic_state_cache = self._load_clinic_dynamic_state_cache()
        # 門診動態 reg64 → 總覽月曆「逾時後補掛號人數」用：(醫師, 上午|下午|晚上)
        self._reg64_public_snapshot = {}
        self._reg64_last_good_total = {}
        # [stability r4] 背景燈號 worker 寫、main thread 月曆繪製讀，加一把專屬輕量鎖
        # (不複用 _tracker_lock 以免無謂耦合)。臨界區只做小 dict 讀寫、不含阻塞 I/O。
        self._reg64_cache_lock = threading.Lock()
        self._reg64_dynamic_ttl_seconds = REG64_MICRO_CACHE_SECONDS
        self._duty_last_fetch_date = None
        self._duty_fetch_worker_running = False
        self._duty_fetch_lock = threading.Lock()
        self._update_check_running = False
        self._update_check_lock = threading.Lock()
        self._last_full_refresh_snapshot = None
        self._last_full_refresh_ts = 0.0
        self._initial_priority_refresh_done = False
        self._background_tasks_started = False
        # 啟動時優先批次完成後再跑全體刷新，避免與固定延遲重疊造成「Refresh already running; queued」
        self._startup_defer_full_until_priority_done = False
        self._startup_priority_phase_b_pending = False

        _mail_contacts.ensure_local_file()
        self.threshold_settings = self.load_threshold_settings()
        # [2026-06-29] 載入可選的 UVB 劑量規則覆寫(settings/uvb_rules.json):沒檔→寫出預設模板供編輯,
        # 壞值→逐欄退回程式內預設。best-effort,任何失敗都不影響啟動與劑量計算。
        try:
            from cmuh_common.uvb_dose import load_and_apply_uvb_rules
            load_and_apply_uvb_rules()
        except Exception:
            pass
        try:
            _ufs = float(self.threshold_settings.get("ui_font_scale", 1.0))
        except (TypeError, ValueError):
            _ufs = 1.0
        self.ui_font_scale_var = tk.DoubleVar(value=max(0.85, min(1.45, _ufs)))
        # [預設關閉] 多台電腦同時跑時，若有人達到止掛門檻會重複寄信 → 預設關。
        # 想開啟止掛提醒/寄信的電腦，到設定頁勾選對應醫師即可。
        self.alert_shen_enabled = tk.BooleanVar(value=self.threshold_settings.get("alert_shen_enabled", False))
        self.alert_chen_enabled = tk.BooleanVar(value=self.threshold_settings.get("alert_chen_enabled", False))
        # [2026-08-06 使用者] 黃建仁/謝佳陵止掛提醒(同規則:預設關,自己那台手動勾開)
        self.alert_huang_enabled = tk.BooleanVar(value=self.threshold_settings.get("alert_huang_enabled", False))
        self.alert_hsieh_enabled = tk.BooleanVar(value=self.threshold_settings.get("alert_hsieh_enabled", False))
        # 止掛達門檻時要寄信通知的收件人（可多人）
        # 沒設定過的電腦由 load_threshold_settings 補上預設名單(mail_contacts)
        self.alert_email_recipients = list(
            self.threshold_settings.get("alert_email_recipients") or [])
        # [2026-08-06 外審] 移除 self.alert_email_sender —— 它只被賦值、全檔沒有任何
        # 讀取點(死設定)。止掛提醒信實際走 _send_alert_email_via_smtp,寄件人一律取
        # settings/smtp_credentials.json 的 from_address;留著這個欄位只會讓維護者
        # 誤以為可以在 threshold_settings 指定寄件帳號。
        self.out_of_hospital_var = tk.BooleanVar(value=self.threshold_settings.get("out_of_hospital_mode", False))
        # [2026-07-13 使用者] 外院/分院診次固定顯示（設定已移除、不再讓使用者勾選）。
        self.show_external_clinics = tk.BooleanVar(value=True)

        # [2026-08-06 外審] 各醫師止掛開關 → 背景執行緒可安全讀取的純 bool 快照
        # (取代原本只寫不讀的 val_alert_shen/chen/huang/hsieh 死碼)。
        self._sync_alert_enabled_snapshot()
        self.val_out_of_hospital = self.out_of_hospital_var.get()

        self.r_doctor_map = self.load_r_doctor_settings()
        self.doctors_list = self.load_doctors_settings()

        self.notified_counts = defaultdict(int)
        self.alert_frequency = defaultdict(int)
        self._alert_popup_active = defaultdict(bool)
        # [codex 2026-07-17] 止掛信「正在寄」的 notify_key —— 行事曆 notify 與遠期背景掃描
        # 【共用】這一組(以前各自用不同的 gate,兩邊都會看到「還沒寄」而各寄一封:持久化
        # 的「已寄」記號是【寄成功之後】才寫的,中間有窗)。見 _claim_alert_email。
        self._alert_email_inflight = set()
        # [2026-07-17] 開機時會先用【磁碟舊快取】渲染一次行事曆 → 若讓掃描吃到舊資料,可能
        # 寄出過期的錯誤提醒,而且會把該診次永久標記成已寄 → 之後真的爆掉反而不提醒。
        # 故:只有本次執行【已收到該醫師的即時 reg52 資料】才納入掃描。存的是 all_doctors_data
        # 用到的 key(doc_no 或醫師姓名皆可能)。
        self._live_clinic_data_keys = set()
        self._alert_state_lock = threading.Lock()
        # 已寄出止掛信的記錄(跨重啟去重;寄信前先查、寄成功後寫)
        # ★[P2-06 第五刀 2026-08-02] 記住這次到底有沒有讀成功★
        #   讀不到時 records 是空的；若照樣拿它去覆蓋磁碟，使用者先前所有
        #   「已寄過」的紀錄就永久消失 → 止掛提醒整批重寄。見 alert_state。
        _alert_load = _load_alert_email_sent_from(
            get_conf_path(ALERT_EMAIL_SENT_FILENAME),
            ALERT_EMAIL_SENT_RETAIN_DAYS)
        self._alert_email_sent = _alert_load.records
        self._alert_sent_load_failed = _alert_load.unreadable
        if _alert_load.unreadable:
            logging.error(
                "[ALERT] 讀不到已寄止掛信紀錄(%s，檔案仍在，可能被防毒/備份鎖住)"
                " → 本次執行不會用空紀錄覆蓋它", ALERT_EMAIL_SENT_FILENAME)
        # ★[#71] 「結果不明」的暫時性抑制★（與上面的【永久】記號分開兩個檔）
        #   永久記號的值是日期字串、走 `records_for_save` 那條已驗證過的
        #   「讀不到不可以覆蓋」路徑。改它的值結構會牽動那條路徑，所以另開一檔。
        #   ★跨重啟要活得下來★ 否則重啟就等於解除抑制 → 重複寄。
        _pending_load = _load_alert_pending_from(
            get_conf_path(_ALERT_PENDING_FILENAME))
        self._alert_email_pending = _pending_load.records
        self._alert_pending_load_failed = _pending_load.unreadable
        self._alert_pending_dirty = False
        if _pending_load.unreadable:
            # ★讀不到【不可以】當成「沒有 pending」★ 那會讓一則結果不明的
            #   提醒立刻被重寄；也不可以當成「有 pending」全部擋住。
            #   這裡的選擇：這次執行【不寫回】(不覆蓋磁碟)，但抑制以記憶體
            #   為準(空的)→ 最多重寄一則，且下面會明講。
            logging.error(
                "[ALERT] 讀不到止掛信的『結果不明』抑制紀錄(%s，檔案仍在)"
                " → 本次執行不覆蓋它；期間可能重寄一則結果不明的提醒",
                _ALERT_PENDING_FILENAME)
        self._dnd_suppressed_count = 0
        # [2026-07-13 使用者] 「提醒勿擾時段」與「半夜也監測」設定已移除、不再讓使用者勾選；
        # 固定行為：止掛提醒(reg52)email 全天候照寄；夜間 00:00–08:00 只寄 email+記 log、不跳彈窗
        # (見 _is_notification_suppressed_now)；門診進度/現場人數(reg64)固定 00:00–07:00 不刷新
        # (見 _update_clinic_lights_loop 的 _reg64_clinic_quiet_hours 閘)。
        # F8 快速輸入文字 (預設 A126585189，可在設定頁修改)
        self.quick_text_f8_var = tk.StringVar(value=str(self.threshold_settings.get("quick_text_f8", F8_QUICK_TEXT_DEFAULT)))
        self._live_count_samples = defaultdict(lambda: deque(maxlen=12))

        self.cl_check_interval = 30
        self.cl_last_check_time = 0
        self._priority_refresh_last_check_time = defaultdict(float)
        # [2026-07-13 user] 鄰近門檻醫師的「下一次優先刷新」計畫：{doc_name: (tier, 目標間隔秒)}。
        # tier='critical'(門檻-3)→10分、'mid'(門檻-5)→15分、'near'(門檻-10)→30分，各帶 ±10-20% 抖動。
        # 存 tier 是為了在 tier 升/降級時(例如從門檻-10 追進門檻-3)立刻改用新間隔，而非等舊間隔跑完。
        # 每次刷新後依當前 tier 重隨機(抖動)。
        self._priority_refresh_plan = {}
        self._refresh_tick_after_id = None
        self._pending_refresh_tick_ui = None

        # 【效能 2026.05.20】retry total 3→1：內網慢就是壞，3 次 backoff 把首屏拖到 10s+
        retries = Retry(total=1, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
        self.session = requests.Session()
        self.session.mount('https://', HTTPAdapter(max_retries=retries))
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx',
            'Connection': 'keep-alive'
        })
        self.session._lock = threading.Lock()

        self.duty_session = requests.Session()
        self.duty_session.mount('https://', HTTPAdapter(max_retries=retries))
        self.duty_session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx',
            'Connection': 'keep-alive'
        })
        self.duty_session._lock = threading.Lock()

        self._init_styles()
        self._init_ui()

        self.load_cached_data()
        # 【UX 2026-05-21】立刻觸發 UI refresh 顯示已載入的快取資料
        # 原本 _init_ui 建空白 widgets → load_cached_data 填 self.all_doctors_data
        # → 但沒人通知 UI refresh → 使用者看到「窗開了內容空白」直到第一次網路
        # 結果回來才觸發 _schedule_refresh。新增此行讓 160ms debounce 後立刻畫快取。
        self._schedule_refresh()
        self.startup_phase_text.set("快取完成")

        # ─── 浮動門診動態小視窗(半透明置頂、預設關) ───────────────────
        # 以「診間號」為 key(非 index)→ 不受診間重排影響;且輪詢時【無論視窗開沒開
        # 都更新】,使用者一開視窗就有最新資料,不會卡在 60-90 秒前的 "?"。
        self._floating_status_by_room = {}             # room_code -> floating_clinic.RoomStatus
        # ★[2026-09-02 使用者] 拖班診間「目前這一節」的額外卡★
        #   room_code -> RoomStatus。與上面那份是【不同時段】的同一個診間:
        #   上面那份被 `_overrun_effective_tc` 釘在更早那一節(例:101 下午),
        #   這一份是它此刻的那一節(101 晚上)。見 `_poll_overrun_current_sessions`。
        self._floating_extra_status_by_room = {}
        # room_code -> 連續「錯誤/逾時且無今日快取」次數。達門檻才視為「今天真的沒這個診」
        # 而以 error 旗標餵浮動視窗隱藏;單次/前幾次連線異常(冷啟動、換節、院方瞬斷)只是暫時
        # 性,不馬上藏掉「其實有診」的診間(成功/有快取的那輪會在 _capture_floating_status 歸零)。
        self._floating_error_streak = {}
        # 每個診間【本輪】reg64 是否可達(room_code -> bool;每輪輪詢預掃時逐診間覆寫)。可達 =
        # 非 backoff 用舊快取(stale fallback 代表 reg64 正在失敗)且非錯誤/逾時(含 TTL 內 cache
        # 命中,代表近期連得到)。_floating_network_seems_up 用它判斷「有沒有別的診間連得上(網路
        # 正常)」,才決定要不要把持續連不上的診間隱藏(見 update_single_clinic_ui_error)。
        self._reg64_room_reachable = {}
        self.floating_clinic_win = None
        self.floating_clinic_tick_id = None
        self._floating_clinic_settings = self._load_floating_clinic_settings()
        # 門診動態顯示方式(單一真實來源):off / floating(浮動視窗)
        self.clinic_widget_mode = tk.StringVar(
            value=self._normalize_widget_mode(self._floating_clinic_settings.get("mode", "off")))
        self.floating_clinic_opacity = tk.DoubleVar(
            value=float(self._floating_clinic_settings.get("opacity", 0.85)))

        # ─── 桌面寵物「小蟎」(2026-12-04 使用者定案:預設關閉,勾選「寵物模式」才出現) ───
        #   餵食時段跟著上面同一份門診燈號(_collect_widget_room_status),不另外查網站。
        #   寵物視窗一律不搶焦點;出錯只關掉寵物,不影響熱鍵與門診刷新。
        self.desk_pet = None
        self.desk_pet_enabled = tk.BooleanVar(value=False)
        try:
            from cmuh_common.desk_pet.window import DeskPetController
            self.desk_pet = DeskPetController(
                self.root,
                state_path=get_conf_path('desk_pet_state.json'),
                status_provider=self._collect_widget_room_status,
                on_user_disable=lambda: self.desk_pet_enabled.set(False),
            )
            self.desk_pet_enabled.set(self.desk_pet.enabled)
        except Exception:
            logging.warning("[桌面寵物] 初始化失敗(不影響其他功能)", exc_info=True)
            self.desk_pet = None

        self.root.after(50, self.deferred_initialization)
        self.root.after(100, self.process_ui_queue)

    def _cleanup_for_exit(self):
        if self._exit_cleanup_done:
            return
        self._exit_cleanup_done = True
        self._shutting_down = True
        lifecycle = getattr(self, "_refresh_lifecycle", None)
        if lifecycle is not None:
            lifecycle.stop()
        logging.info("Shutdown signal received.")
        # 門診動態小工具:關閉前存好設定並銷毀浮動視窗(fail-open)
        try:
            self._save_floating_clinic_settings()
            self._close_floating_clinic()
        except Exception:
            pass
        # 桌面寵物:存檔並關掉寵物視窗(fail-open)
        try:
            _pet = getattr(self, "desk_pet", None)
            if _pet is not None:
                _pet.shutdown()
        except Exception:
            logging.debug("[桌面寵物] 結束時關閉失敗", exc_info=True)
        stop_event_main.set()
        # [O21] stop_event_automation 也設，讓所有業務迴圈即時退出
        try:
            stop_event_automation.set()
        except Exception:
            logging.debug("stop_event_automation.set 失敗", exc_info=True)
        safe_unhook_all_hotkeys(getattr(self, "_hotkey_backend", None))
        try:
            self._cancel_pending_refresh_tick_ui()
        except Exception:
            pass
        try:
            cid = getattr(self, 'clinic_loop_id', None)
            if cid:
                self.root.after_cancel(cid)
        except Exception:
            pass
        try:
            uq = getattr(self, '_ui_queue_poll_id', None)
            if uq:
                self.root.after_cancel(uq)
        except Exception:
            pass
        self._ui_queue_poll_id = None

        # [O21 v3] 加速關閉：跳過慢的 driver.quit() (~1-2s 等 Chrome graceful
        # shutdown)，直接 taskkill chromedriver+chrome 子進程 (~100ms)。
        # 先 nullify pool 引用避免別人重用死 driver，再快速砍 process。
        try:
            pool = _status_driver_pool
            with pool["lock"]:
                pool["driver"] = None
                pool["last_used"] = 0.0
                pool["epoch"] += 1
        except Exception:
            logging.debug("status driver pool reset 失敗", exc_info=True)

        if hasattr(self, 'bg_executor'):
            try:
                self.bg_executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                self.bg_executor.shutdown(wait=False)
        # 【穩定性 2026-05-21】不要呼叫 session.close()，會等所有未完成 request；
        # 卡 read 就 hang 0.5-2s。改 clear poolmanager 強制斷所有連線、立刻返回。
        for _attr in ('duty_session', 'session'):
            session = getattr(self, _attr, None)
            if session is None:
                continue
            try:
                for adapter in session.adapters.values():
                    try:
                        adapter.poolmanager.clear()
                    except Exception:
                        pass
            except Exception as e:
                logging.warning(f"Failed to clear requests session pool ({_attr}): {e}")

        # [O21 v3] 同步 (而非 background) taskkill chromedriver/chrome：
        # 用 psutil 直接 SIGKILL 比 selenium driver.quit() 快 10x。同步跑是因為
        # 主流程立刻會 os._exit(0)，background thread 沒機會收尾。100ms 內完成。
        try:
            _pl_kill_orphan_chromedriver()
        except Exception:
            logging.debug("taskkill chromedriver 失敗", exc_info=True)

        logging.info("Cleanup done: hotkeys unhooked, Chrome released, executor released.")


    def _restart_app(self):
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self._restart_app)
            return
        logging.info("Restart requested.")

        def _teardown_for_handover():
            """[2026-07-26 審查 ★可用性★] 破壞性拆解【延後到 restart_self 確認新行程存活
            之後】才做。舊版在 spawn 前就 _cleanup_for_exit()(拔熱鍵、收 Chrome/executor)
            + root.destroy() + 釋放 mutex,於是 restart_self 內「新行程早夭 → 保留舊行程
            不退出」的保護 return 回來時,舊行程其實已經被拆光:沒有熱鍵、沒有視窗、
            mutex 也放了 —— 主程式等於整個消失,診間要人工重開。與 autoclock.restart_program
            同款修法(見 restart_self 的 on_confirmed 說明)。

            mutex 也一併延後:新行程的 ensure_single_instance 對 ALREADY_EXISTS 會重試
            retry_sec(1.5s),而 restart_self 只等 0.6s 就會呼叫本函式 → 新行程一定還在
            重試窗內就拿得到 mutex(見 test_restart_defers_teardown_until_handover)。"""
            # ★順序有時間預算★ [外審] 新行程只重試 1.5 秒就會放棄 mutex 並跳
            # 「已在執行中」。本函式已在 spawn 後 0.6 秒才被呼叫,剩不到 0.9 秒,
            # 而 _flush_ledger_before_exit 上限 2.0 秒、_cleanup_for_exit 還要收
            # Chrome/executor —— 排在它們後面釋放 mutex 一定來不及。
            # 故【快而關鍵的兩件事先做】:拔熱鍵(順帶消除新舊行程同時吃熱鍵的空窗)、
            # 放 mutex;慢動作全部排在後面。
            # [第九輪 §4] 這兩件事拆成 _preready(子行程回報「即將搶 mutex」時做);本函式
            # 只剩慢的拆解,等子行程 READY 才做 —— 子行程在兩者之間死掉,_recover 會把
            # mutex 與熱鍵拿回來,本行程繼續服務,不再有零個可用 instance。
            try:
                # [codex P2] 稽核寫入緒是 daemon,行程退出會直接砍掉 → 重啟前剛入列的
                # 動作紀錄會憑空消失。自動更新重啟很頻繁,這不是罕見路徑。
                _flush_ledger_before_exit()
                _flush_delivery_ledger_before_exit()
                # ★[外審第 2 輪 #2] 抑制紀錄上次沒落地的，這裡最後再試一次★
                #   只在掃描裡重試的話，「寫失敗 → 磁碟恢復 → 還沒輪到下一次
                #   掃描就重啟」這條路上，抑制只活在記憶體 → 重啟後那則
                #   結果不明的信會被重寄。自動更新重啟很頻繁，不是罕見路徑。
                self._retry_alert_pending_save()
            except Exception:
                logging.debug("[ledger] 重啟前排空例外(忽略)", exc_info=True)
            try:
                self._cleanup_for_exit()
            except Exception:
                logging.debug("cleanup during restart failed.", exc_info=True)
            try:
                self.root.update_idletasks()
            except Exception:
                logging.debug("update_idletasks before restart failed.", exc_info=True)
            try:
                self.root.destroy()
            except Exception:
                logging.debug("root.destroy during restart failed.", exc_info=True)

        def _preready_for_handover():
            """[第九輪 §4] 子行程回報「即將搶 mutex」(或 0.6s 仍活著)時做的★快而關鍵★兩件事。"""
            try:
                safe_unhook_all_hotkeys(getattr(self, "_hotkey_backend", None))
            except Exception:
                logging.debug("unhook hotkeys during restart failed.", exc_info=True)
            # [2026-05-22 v29] mutex 一定要釋放,否則新 process 的 ensure_single_instance
            # 看到 mutex → 跳「已在執行中」→ exit → 使用者看到「自動更新沒重啟」。
            # atexit handler 在 subprocess+sys.exit 路徑不保證會跑,必須顯式釋放。
            try:
                release_single_instance()
                logging.info("[restart] mutex released (child pre-ready)")
            except Exception:
                logging.debug("release_single_instance during restart failed.",
                              exc_info=True)

        def _recover_after_failed_handover() -> str:
            """[第九輪 §4 / 外審 r10] ★所有權探針★:此刻誰持有單例?

            交棒沒有走到 READY 時(子行程死了、或活著卻遲遲不就緒),父行程唯一可靠的判準
            就是這個 —— 不是「子行程還活著」。
            * 重取成功(INSTANCE_ACQUIRED)→ OWNER_SELF:子行程沒接手,本行程重掛熱鍵
              (setup_hotkeys 會一併重掛 abbrev)繼續服務;
            * INSTANCE_ALREADY_RUNNING → OWNER_OTHER:接手者(通常就是子行程,可能是不懂
              交握的舊版本、或訊號寫失敗的新版本)真的拿到了單例 → 本行程安靜退出;
            * 其餘(UNKNOWN / 拋例外)→ OWNER_UNKNOWN:★不可以★再掛全域熱鍵當一個沒守衛的
              instance(兩份 keyboard hook 搶同一組熱鍵),由呼叫端安全退場。
            """
            st = None
            try:
                st = acquire_single_instance("Local\\CMUH_Skin_Main_SingleInstance_v1")
            except Exception:
                logging.exception("[restart] 查詢單例所有權失敗")
            if st == INSTANCE_ACQUIRED:
                logging.warning("[restart] 單例已回到本行程 → 重掛熱鍵繼續服務")
                try:
                    self.root.after(0, self.setup_hotkeys)
                except Exception:
                    logging.exception("[restart] 復原時重掛熱鍵失敗")
                return OWNER_SELF
            if st == INSTANCE_ALREADY_RUNNING:
                logging.info("[restart] 單例已由接手者持有 → 本行程安靜退出")
                return OWNER_OTHER
            logging.critical("[restart] 查不出誰持有單例(state=%s)→ 不當沒守衛的 instance", st)
            return OWNER_UNKNOWN

        # 帶 --background：重啟後的新行程靜默啟動（不開 splash、最小化進工作列），
        # 不打斷使用者當下操作。此方法是所有 app 端重啟（自動更新 / 閒置熱鍵恢復）的匯流點。
        outcome = restart_self(["--background"], on_preready=_preready_for_handover,
                               on_confirmed=_teardown_for_handover,
                               on_recover=_recover_after_failed_handover,
                               allow_repair_only=True)
        # [外審 r10] 走到這裡＝沒有交棒。查不出誰持有單例時本行程沒有守衛,不可以繼續
        # 掛全域熱鍵 → 安全退場(探針已據實記 CRITICAL)。其餘情況本行程仍是單例擁有者,
        # 照常服務;自動更新下次再試。
        if outcome == SPAWN_RECOVERY_FAILED:
            try:
                self.root.after(0, _teardown_for_handover)
            except Exception:
                logging.exception("[restart] 退場排程失敗")

    def _restart_when_hotkey_idle(self, attempts: int = 0):
        """[MG-02] 自動更新需重啟時的閘門:熱鍵自動化進行中【不可】重啟(見 _UPDATE_RESTART_* 常數旁
        說明)。等『無 subsystem 在跑且距最後一次熱鍵動作 ≥N 秒』才 _restart_app;忙碌則每隔幾秒重查。
        到延後上限仍未閒置就重啟(旗標卡死由熱鍵 watchdog 兜底,不讓更新永不生效)。只在主緒操作。

        ★[外審第五輪 R5-P2-01/02] 這是【所有自動重啟】的唯一閘門,而且永不強制★
        以前有一個 `force_after_max` 參數,自動更新用 True(15 分鐘後照殺)、
        reg52 升級用 False。RAM 爆表那條更是連這個閘門都沒經過,由 health
        監看緒直接 `restart_self()` —— 也就是可以在 HIS 寫入中途腰斬 process,
        而且少做了正常重啟會做的收尾。
        現在三條路(自動更新 / reg52 升級 / RAM 爆表)全部走這裡,語意只有一個:
        ★只要可能有未完成的 HIS 操作,自動機制就沒有權力終止這個 process★。
        到延後上限之後不再強制,改成持續等待 + 把狀態講給使用者聽 ——
        人工的出口是他確認過 HIS 畫面後自己關掉重開(與熱鍵卡住時的既有指引
        「請按 F12,無效則重新啟動程式」同一個做法)。

        ★為什麼不順便「停止接受新熱鍵」★(審查建議的 draining):
        走到上限代表【連續 15 分鐘找不到 8 秒的空檔】(`_UPDATE_RESTART_IDLE_GAP_SEC`),
        實務上只發生在旗標卡死 —— 而那時新熱鍵早就被派送端既有的
        `if self._subsystem_running:` 擋住了。再加一道只會多一個沒有出口的閘門,
        對真正會發生的情況一點差別也沒有。
        """
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, lambda: self._restart_when_hotkey_idle(attempts))
            return
        # ★冪等★ RAM 爆表那條是【每個 tick 都會再要求一次】(health 對「callback
        #   回來了」的解讀是「重啟沒成功,下一輪再試」)。不擋的話每 5 分鐘就多疊
        #   一條 after 重查鏈,log 與排程無限膨脹。
        if attempts == 0 and getattr(self, "_restart_gate_active", False):
            logging.debug("[restart] 重啟閘門已在等待中 → 本次請求併入")
            return
        self._restart_gate_active = True
        busy = bool(getattr(self, "_subsystem_running", False))
        idle_gap = time.time() - getattr(_runner_1280, "last_action_time", 0.0)
        if attempts >= _UPDATE_RESTART_MAX_DEFER_ATTEMPTS:
            # ★絕不強制★ 停在上限值繼續等閒置。提醒用時間戳節流
            #   (attempts 已凍結,拿它取模的話提醒只會出現一次)。
            _now = _restart_monotonic()
            _last = getattr(self, "_reg52_restart_wait_last_log", None)
            if _last is None or _now - _last > _RESTART_WAIT_NOTICE_INTERVAL_SEC:
                self._reg52_restart_wait_last_log = _now
                logging.warning(
                    "[restart] 自動重啟持續等待熱鍵閒置(busy=%s, idle_gap=%.1fs)"
                    " —— 不強制重啟,避免腰斬 HIS 寫入", busy, idle_gap)
                # ★等待要看得見★:只寫 log 的話,使用者不知道有一個更新/釋放
                #   記憶體的重啟一直沒發生,也不知道人工出口是什麼。
                self._notify_restart_waiting(busy, idle_gap)
        if not busy and idle_gap >= _UPDATE_RESTART_IDLE_GAP_SEC:
            # ★[外審第五輪 R1] 讀到「不忙」與真正結束 process 之間有一段窗★
            #   `_restart_app()` → `restart_self()` 會先 spawn、等約 0.6 秒確認
            #   新行程活著,★之後★才在 `_teardown_for_handover` 裡解除熱鍵。
            #   那 0.6 秒熱鍵仍然活著:醫師按下 F9,`run_subsystem_in_thread`
            #   在鎖內把 `_subsystem_running` 設成 True、開始寫 HIS,然後舊行程
            #   就退出了 —— 正是這一批要消滅的「腰斬進行中的 HIS 寫入」,
            #   只是換成一個更窄的窗。閘門的「讀 busy」與派送端的「接納新熱鍵」
            #   之間必須有共同的鎖。
            #   ★這才是 draining 真正該存在的位置★:不是在「等閒置」的那 15 分鐘
            #   (那時 busy 守衛本來就擋著),而是在【已經決定要重啟】之後的交棒窗。
            with self._subsystem_lock:
                if getattr(self, "_subsystem_running", False):
                    busy = True          # 剛剛才有人進來 → 這一輪不重啟
                else:
                    self._restart_committing = True
            if not busy:
                self._restart_gate_active = False
                try:
                    self._restart_app()
                finally:
                    # ★走到這裡代表 restart_self 返回 = 接手【沒有成功】★
                    #   (成功的話這個行程已經不在了)。旗標必須收回,
                    #   否則熱鍵從此被一道「永遠不會結束的重啟」擋死。
                    self._restart_committing = False
                # 接手失敗:重新排一次重查,不要靜靜停在這裡
                self.root.after(_UPDATE_RESTART_RECHECK_MS,
                                lambda: self._restart_when_hotkey_idle(attempts))
                return
            logging.info("[restart] 交棒前重查發現熱鍵剛開始 → 本輪不重啟")
        if attempts < _UPDATE_RESTART_MAX_DEFER_ATTEMPTS:
            logging.info("[restart] 熱鍵自動化進行中,延後重啟(busy=%s, idle_gap=%.1fs, 第 %d 次重查)",
                         busy, idle_gap, attempts + 1)
        # attempts 凍結在上限(維持「已到頂」的分支,不無限成長)
        next_attempts = min(attempts + 1, _UPDATE_RESTART_MAX_DEFER_ATTEMPTS)
        self.root.after(_UPDATE_RESTART_RECHECK_MS,
                        lambda: self._restart_when_hotkey_idle(next_attempts))

    def _notify_restart_waiting(self, busy: bool, idle_gap: float) -> None:
        """告訴使用者「有一個自動重啟正在等 HIS 操作結束」。絕不拋。

        ★人工出口就在這句話裡★:程式自己不會腰斬 HIS 寫入,所以如果它一直等
        (旗標卡死),要由看得到 HIS 畫面的人決定 —— 確認畫面沒有半開的單/同意書
        之後,自己關掉程式再開,重啟就完成了。
        """
        try:
            show_windows_notification_async(
                "重新啟動等待中",
                "有一項自動重啟(更新或釋放記憶體)正在等 HIS 熱鍵操作結束,"
                "程式不會中途強制重啟。若您確認 HIS 畫面沒有未完成的操作,"
                "可以自行關閉本程式再開啟以完成重啟。")
        except Exception:
            logging.debug("[restart] 等待通知失敗(不影響)", exc_info=True)

    def shutdown_app(self):
        """關閉時不可在主執行緒上 executor.shutdown(wait=True)，否則會卡到背景 HTTP／排程結束。

        [加速] cleanup 跑完立刻 destroy；不等待背景任何工作。Daemon thread/Chrome
        會被 _kill_orphan_chromedriver 處理或隨進程結束。

        【穩定性 2026.05.20】os._exit(0) 跳過 atexit，但 mutex / log handler 需顯式釋放。
        """
        # [加速關閉] 先把視窗即時藏起 → 使用者「點 X 立刻消失」的感受;隨後的 cleanup
        # (解鉤熱鍵、砍殘留 chromedriver 等約 100-400ms)在視窗已不可見時進行,不再讓
        # 使用者盯著還沒消失的視窗枯等。cleanup 仍同步完成(砍 chromedriver 必須在
        # os._exit 前跑完,否則留孤兒),只是移到「視覺上已關閉」之後。
        # 註:withdraw() 在 Windows 即時 SW_HIDE,毋需 update_idletasks();刻意不呼叫
        # 它 —— 那會 pump 待處理的 after_idle(可能含阻塞式覆蓋窗,拖慢關閉)。
        try:
            self.root.withdraw()
        except Exception:
            pass
        try:
            self._cleanup_for_exit()
        except Exception:
            logging.debug("cleanup 例外（忽略，繼續退出）", exc_info=True)
        try:
            self.root.destroy()
        except Exception:
            pass

        # 顯式 cleanup（os._exit 會跳過 atexit）
        # [codex P2] 稽核寫入緒是 daemon,os._exit(0) 會直接砍掉它 → 關閉/更新重啟前剛入列
        # 的動作紀錄會憑空消失(更新重啟很頻繁,這不是罕見路徑)。在此做【有上限】的排空,
        # 寧可少等一下也不要丟稽核;但絕不可拖延關閉,故有硬逾時。
        try:
            _flush_ledger_before_exit()
            _flush_delivery_ledger_before_exit()
            # ★[外審第 2 輪 #2] 見重啟路徑同一段說明★
            self._retry_alert_pending_save()
        except Exception:
            logging.debug("[ledger] 關閉前排空例外(忽略)", exc_info=True)
        _flush_delivery_ledger_before_exit()
        try:
            release_single_instance()
        except Exception:
            pass
        try:
            # ★[2026-08-10 批次SD #7] 不可以呼叫 logging.shutdown()★
            #   它會對每個 handler 拿 lock 再 close;若某條背景緒正持有
            #   handler lock(正在 emit/rotation),這裡就【無限期等】——
            #   視窗已經消失、單例已釋放,舊 process 卻變成看不見的殭屍;
            #   使用者重開程式會出現兩個行程並存,「關掉重開」這條最重要的
            #   人工恢復路徑反而失效。consult 的 _hard_exit 在 2026-05-22
            #   就修過同一個坑:只做【非阻塞】flush,lock 拿不到就跳過,
            #   反正下一行就 os._exit 了,close 不 close 沒有差別。
            _root_logger = logging.getLogger()
            for _h in list(_root_logger.handlers):
                _hlock = getattr(_h, "lock", None)
                _got = False
                try:
                    if _hlock is not None:
                        _got = _hlock.acquire(blocking=False)
                        if not _got:
                            continue
                    _h.flush()
                except Exception:
                    pass
                finally:
                    if _hlock is not None and _got:
                        try:
                            _hlock.release()
                        except Exception:
                            pass
        except Exception:
            pass

        # 強制立刻終止進程
        try:
            os._exit(0)
        except SystemExit:
            raise
        except Exception:
            sys.exit(0)

    # --- [修改] 儲存快取通用函式 (加入 Key 轉換) ---
    def _save_cache(self, filename, data):
        try:
            # [O22] cache_clinic_counts 改用 SQLite 增量寫入；其他仍用 JSON
            if filename == 'cache_clinic_counts.json':
                from cmuh_common.sqlite_cache import save_clinic_counts
                save_clinic_counts(data)
                return
            save_json_cache(get_conf_path(filename), data)
        except Exception as e:
            logging.error(f"儲存快取 {filename} 失敗: {e}")

    def _rebuild_master_schedule_index(self):
        indexes = build_master_schedule_index(self.master_schedule)
        self._master_schedule_by_weekday, self._master_schedule_self_paid = indexes

    # --- [修改] 載入快取資料 (加入損壞自動刪除機制) ---
    def load_cached_data(self):
        """啟動時先讀取本地 cache，加快顯示速度。
        [O22] 門診人數改用 SQLite（自動從舊 JSON 一次性遷移）。
        """
        try:
            # 1. [O22] 載入 門診人數 (all_doctors_data) — SQLite
            try:
                from cmuh_common.sqlite_cache import load_clinic_counts
                raw_data = load_clinic_counts()
                if raw_data:
                    for doc_no, doc_data in raw_data.items():
                        if isinstance(doc_data, dict) and 'error' not in doc_data:
                            with self._doctor_data_lock:
                                self.all_doctors_data[doc_no] = _decode_cache_date_keys(doc_data)
                    logging.info("[O22] 已載入門診人數快取（SQLite，%d 醫師）", len(raw_data))
            except Exception:
                logging.warning("[O22] SQLite cache 載入失敗，fallback 到 JSON", exc_info=True)
                # Fallback：舊 JSON 還在的話讀取
                cache_path = get_conf_path('cache_clinic_counts.json')
                raw_data = load_json_dict(cache_path, {}, merge_defaults=False)
                if raw_data:
                    for doc_no, doc_data in raw_data.items():
                        if isinstance(doc_data, dict) and 'error' not in doc_data:
                            with self._doctor_data_lock:
                                self.all_doctors_data[doc_no] = _decode_cache_date_keys(doc_data)
                    logging.info("已載入門診人數快取（JSON fallback）。")

            # [perf r5] 清一次過老(>30天)的門診人數 row,避免 DB 隨運行天數累積舊日期
            # row 拖慢全表載入。顯示只用近期/未來日期,刪舊不影響 UI。
            # [perf 2026-06-15] 改丟背景 daemon 緒:此 DELETE 與啟動畫面無關,放背景不卡
            # 開啟。SQLite 自行序列化讀寫;刪的是舊日期、UI 讀的是近期/未來,無邏輯衝突。
            def _vacuum_old_counts_bg():
                try:
                    from cmuh_common.sqlite_cache import vacuum_old_entries
                    _removed = vacuum_old_entries(older_than_days=30)
                    if _removed:
                        logging.info("[O22] 背景清理 %d 筆過老門診人數 row(>30天)", _removed)
                except Exception:
                    logging.debug("[O22] vacuum 過老 row 失敗(忽略)", exc_info=True)
            try:
                threading.Thread(target=_vacuum_old_counts_bg,
                                 name="VacuumOldCounts", daemon=True).start()
            except Exception:
                logging.debug("[O22] 啟動 vacuum 背景緒失敗(忽略)", exc_info=True)

            # 2. 載入 主門診表 (master_schedule)
            sched_path = get_conf_path('cache_master_schedule.json')
            cached_schedule = load_master_schedule_cache(sched_path)
            if cached_schedule:
                self.master_schedule = cached_schedule
                self._rebuild_master_schedule_index()
                logging.info("已載入主門診表快取。")

            # 3. 載入 值班資訊 (Duty Info)
            duty_path = get_conf_path('cache_duty_info.json')
            duty_info = load_json_dict(duty_path, {}, merge_defaults=False)
            if duty_info:
                today_str = date.today().strftime("%Y-%m-%d")
                if duty_info.get('date') == today_str:
                    if 'duty_doctor' in duty_info: self.duty_doctor_var.set(duty_info['duty_doctor'])
                if 'today_vs' in duty_info: self.duty_vs_var.set(duty_info['today_vs'])

                if 'saturday_duty' in duty_info: self.saturday_duty_doctor_var.set(duty_info['saturday_duty'])
                if 'saturday_vs' in duty_info: self.saturday_duty_vs_var.set(duty_info['saturday_vs'])
                self._refresh_duty_summary_text()
                logging.info("已載入值班資訊快取。")

        except Exception as e:
            logging.error(f"載入快取失敗: {e}")

# [新增] 載入歷史緩存
    def _load_history_cache(self):
        file_path = get_conf_path('clinic_stats_history.json')
        self.history_cache = load_json_list(file_path, [])
        self._avg_history_cache = {}  # [優化] 歷史資料更新，清除計算快取

    def _load_clinic_dynamic_state_cache(self):
        file_path = get_conf_path(CLINIC_DYNAMIC_STATE_FILENAME)
        payload = load_json_dict(file_path, {}, merge_defaults=False)
        if payload.get("date") != clinic_dynamic_today_str():
            return {}
        states = payload.get("states", {})
        return states if isinstance(states, dict) else {}

    def _write_clinic_dynamic_state_cache(self):
        payload = {
            "date": clinic_dynamic_today_str(),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "states": self._clinic_dynamic_state_cache,
        }
        _atomic_write_json(get_conf_path(CLINIC_DYNAMIC_STATE_FILENAME), payload)

    # ── 止掛提醒信「跨重啟去重」──────────────────────────────────────────
    # 問題:寄信去重原本只靠記憶體 (self.alert_frequency / _alert_popup_active),
    # 重開程式就歸零 → 同一診次當天會再寄一次。改為持久化『已寄出』的 notify_key,
    # 寄信前先讀此記錄;已寄過就跳過,確保每個診次當天只寄一封。
    def _has_alert_email_been_sent(self, notify_key: str) -> bool:
        with self._alert_state_lock:
            return self._alert_dedup_hit_locked(notify_key)

    def _alert_dedup_hit_locked(self, notify_key: str) -> bool:
        """這一則現在算不算「已經寄過」。★呼叫端必須已持有 _alert_state_lock★

        兩個來源：
          * **永久記號**：確定寄出去了。
          * **暫時性抑制**（#71）：結果不明，還在等 Message-ID 回查的結果。
            逾期就不再抑制 —— 見 `alert_state.is_suppressing` 的說明
            （出口不可以依賴掃描有沒有跑）。
        """
        if notify_key in self._alert_email_sent:
            return True
        entry = self._alert_email_pending.get(notify_key)
        return bool(entry) and _alert_pending_is_suppressing(entry, time.time())

    def _claim_alert_email(self, notify_key: str) -> bool:
        """[codex 2026-07-17] 原子取得某止掛信的【寄送權】。

        為何需要:止掛信有兩條寄送路徑(行事曆 notify、遠期背景掃描),而持久化的「已寄」
        記號是【寄成功之後】才寫的 → 原本各自「先查已寄、再寄」的非原子序列會讓兩邊同時
        看到「還沒寄」→ 同一診次寄出兩封。這裡在同一把鎖內同時檢查【已寄過】與【正在寄】,
        兩條路徑都必須先取得寄送權才可以寄。

        回 True = 你可以寄(且已登記為寄送中,寄完【務必】呼叫 _release_alert_email_claim)。
        回 False = 已經寄過、或另一條路徑正在寄 → 不要寄。"""
        with self._alert_state_lock:
            # ★[#71] 這裡也要看暫時性抑制★ 只看永久記號的話，「結果不明」
            #   那一則會在下一輪被當成沒寄過而重寄 —— 正是這個機制要避免的事。
            if self._alert_dedup_hit_locked(notify_key):
                return False
            if notify_key in self._alert_email_inflight:
                return False
            self._alert_email_inflight.add(notify_key)
            return True

    def _release_alert_email_claim(self, notify_key: str) -> None:
        """釋放寄送權(寄成功與否都要釋放:成功已由 _mark_alert_email_sent 永久去重,
        失敗則讓下次觸發/掃描可以重試,不會因為卡住旗標而整個診次再也不寄)。"""
        with self._alert_state_lock:
            self._alert_email_inflight.discard(notify_key)

    def _mark_alert_email_pending(self, notify_key: str, result) -> None:
        """記下「這一則的寄送結果不明」。★這【不是】永久去重記號★（#71）

        以前 UNKNOWN 直接寫永久記號，於是回查把它收斂成「其實沒寄到」之後，
        兩個真相來源打架而錯的那個贏 —— 那一則永遠不會再寄。
        改記成暫時性抑制：不重寄，但也不宣稱已送達；由
        `_sweep_alert_pending()` 依帳本結果升級或解除。
        """
        entry = _new_alert_pending_entry(
            delivery_id=getattr(result, "delivery_id", "") or "",
            message_id=getattr(result, "message_id", "") or "",
            business_key=getattr(result, "business_key", "") or "",
            now=time.time())
        with self._alert_state_lock:
            self._alert_email_pending[notify_key] = entry
            self._save_alert_pending_locked()
        logging.error(
            "[ALERT] 「%s」寄送結果不明 → 【暫時】抑制重寄 %.0f 小時，"
            "期間會用 Message-ID 回查寄件備份；查無就會解除抑制並重寄，"
            "查不出來則逾期後解除並告警", notify_key,
            _ALERT_PENDING_MAX_AGE_SEC / 3600.0)

    def _save_alert_pending_locked(self) -> None:
        """把抑制紀錄落地。★呼叫端必須已持有 _alert_state_lock★

        ★[外審 2026-08-09 #2] 寫失敗不可以就這樣算了★
        抑制只活在記憶體的話，重啟後既沒有永久記號、也沒有 pending ——
        那一則結果不明的提醒會被重寄，即使帳本裡那筆仍是 UNKNOWN。
        失敗就留下 dirty 旗標，由下一次異動或每一輪掃描再試。
        （防毒掃到檔案、備份鎖住都是幾秒鐘的事，重試幾乎一定會成功。）
        """
        path = get_conf_path(_ALERT_PENDING_FILENAME)
        decision = _alert_pending_for_save(
            path, self._alert_email_pending,
            load_failed=self._alert_pending_load_failed)
        if not decision.should_write:
            logging.warning("[ALERT] %s", decision.describe())
            self._alert_pending_dirty = True
            return
        try:
            _atomic_write_json(path, decision.payload)
            self._alert_pending_dirty = False
            if self._alert_pending_load_failed:
                self._alert_email_pending = dict(decision.payload)
                self._alert_pending_load_failed = False
                logging.info("[ALERT] 已讀回先前的抑制紀錄並合併，解除覆蓋保護")
        except Exception:
            self._alert_pending_dirty = True
            logging.warning("[ALERT] 寫入止掛信抑制紀錄失敗(下一輪會再試)",
                            exc_info=True)

    def _retry_alert_pending_save(self) -> bool:
        """上次沒落地就再試一次。→ 這一輪有沒有需要重試。"""
        with self._alert_state_lock:
            if not getattr(self, "_alert_pending_dirty", False):
                return False
            logging.info("[ALERT] 抑制紀錄上次沒落地 → 再試一次")
            self._save_alert_pending_locked()
            return True

    def _sweep_alert_pending(self, now=None) -> dict:
        """把每一筆抑制拿去問帳本，該升級的升級、該解除的解除。→ 各發生幾次。

        ★這是抑制的【出口】★
        IMAP 長期不可用時回查永遠拿不到答案。沒有出口的話，這個機制會從
        「防重複」變成**永久靜默漏寄** —— 2026-08-05 事故那個形狀。
        所以逾期一律解除 + 告警：
        **寧可讓人收到一則重複，也不要讓一則該寄的永遠不寄而且沒人知道。**

        ★整段 fail-open★ 問不到帳本就維持原狀，下一輪再問（逾期那條路仍在）。
        """
        now = float(now if now is not None else time.time())
        # ★[外審 #2] 上次沒落地的先補寫★ 抑制只活在記憶體＝重啟就重寄。
        self._retry_alert_pending_save()
        led = _get_alert_ledger()
        with self._alert_state_lock:
            items = list(self._alert_email_pending.items())
        counts = {"promote": 0, "release": 0, "expire": 0, "keep": 0}
        for nk, entry in items:
            state = ""
            did = str((entry or {}).get("delivery_id") or "")
            if led is not None and did:
                try:
                    state = led.state_of(did)
                except Exception:
                    # ★問不到 ≠ 沒送到★ 留空字串 → decide 會回 KEEP 或 EXPIRE
                    logging.debug("[ALERT] 問不到 %s 的寄送狀態", did,
                                  exc_info=True)
                    state = ""
            action = _decide_alert_pending(entry, state, now)
            # ★把【當初看到的那一筆】帶下去★（外審 2026-08-09 #1）
            #   下面的 I/O 期間，同一個 notify_key 可能已經逾期、被重寄、
            #   又寫了一筆【新的】抑制。照 key 無條件刪的話刪到的是新的
            #   那一筆 → 抑制消失 → 下一輪再寄，而且會一直循環。
            if action == _PENDING_PROMOTE:
                self._promote_alert_pending(nk, entry)
            elif action == _PENDING_RELEASE:
                self._release_alert_pending(
                    nk, entry, "寄件備份查無 → 這封沒有寄出去，解除抑制讓它重寄")
            elif action == _PENDING_EXPIRE:
                self._release_alert_pending(
                    nk, entry,
                    "超過 %.0f 小時仍查不出結果 → ★解除抑制★，"
                    "下一輪會重寄；若醫師其實已經收到，會收到第二封 —— "
                    "那比永遠不寄好" % (_ALERT_PENDING_MAX_AGE_SEC / 3600.0))
            counts[action] = counts.get(action, 0) + 1
        return counts

    def _promote_alert_pending(self, notify_key: str, entry) -> None:
        """帳本確認送達 → 升級成永久記號，抑制紀錄功成身退。

        ★只有在【還是同一筆】時才動它★（外審 2026-08-09 第 1 輪 #1）

        ★★兩件事必須在同一個臨界區、而且順序不能反★★（第 2 輪 #1）
        上一版是「先刪 pending（一次上鎖）→ 再寫永久記號（另一次上鎖）」。
        那兩次上鎖之間，通知掃描緒若呼叫 `_claim_alert_email()`，
        **兩個去重來源都看不到這一則** → 它取得寄送權 → 重寄一封
        帳本已經確認送達的信。修正抑制漏寄，卻換來重複寄送。
        先立記號、再刪抑制：任何時刻至少有一個來源擋著。
        """
        with self._alert_state_lock:
            current = self._alert_email_pending.get(notify_key)
            if current is None or not _same_alert_pending_gen(current, entry):
                logging.info("[ALERT] 「%s」在掃描期間已被換成新的一筆 → 不動它",
                             notify_key)
                return
            # ★順序★ 先永久記號（新的擋路者就位），才拆掉舊的擋路者。
            self._mark_alert_email_sent_locked(notify_key)
            self._alert_email_pending.pop(notify_key, None)
            self._save_alert_pending_locked()
        logging.info("[ALERT] 「%s」已在寄件備份查到 → 轉為永久去重記號",
                     notify_key)

    def _release_alert_pending(self, notify_key: str, entry, why: str) -> None:
        """解除抑制：下一輪的掃描／通知就可以再寄一次。"""
        if not self._drop_alert_pending_if_same(notify_key, entry):
            logging.info("[ALERT] 「%s」在掃描期間已被換成新的一筆 → 不解除",
                         notify_key)
            return
        logging.error("[ALERT] 「%s」解除重寄抑制：%s", notify_key, why)

    def _drop_alert_pending_if_same(self, notify_key: str, entry) -> bool:
        """在鎖內刪掉那一筆 —— 但**只有它還是我看到的那一筆**時。

        ★分不出來就不刪★ 少刪一次只是下一輪再處理；錯刪會直接造成重複寄信。
        """
        with self._alert_state_lock:
            current = self._alert_email_pending.get(notify_key)
            if current is None:
                return False
            if not _same_alert_pending_gen(current, entry):
                return False
            self._alert_email_pending.pop(notify_key, None)
            self._save_alert_pending_locked()
            return True

    def _mark_alert_email_sent(self, notify_key: str) -> None:
        """記錄某止掛信已寄出並持久化(僅在『確實寄出成功』後呼叫)。

        寫檔在鎖內完成:把「快照建立」與「落地」序列化,避免兩個通知緒各自在鎖外
        以不同順序寫入 → 較舊的快照後到、覆蓋掉較新的(漏記 key → 重啟後重寄)。
        寄信頻率極低(一天數次),寫檔僅 atomic rename(~毫秒),持鎖成本可忽略。"""
        with self._alert_state_lock:
            self._mark_alert_email_sent_locked(notify_key)

    def _mark_alert_email_sent_locked(self, notify_key: str) -> None:
        """同上，但★呼叫端必須已持有 `_alert_state_lock`★。

        抽出來的理由見 `_promote_alert_pending`：升級那條路必須把
        「立永久記號」與「刪抑制紀錄」放進同一個臨界區，否則兩者之間
        會出現一個【兩個去重來源都看不到】的空窗 → 重複寄信。
        （`_alert_state_lock` 是 `threading.Lock`，不可重入，所以不能直接
        在鎖內呼叫上面那支。）
        """
        self._alert_email_sent[notify_key] = date.today().isoformat()
        path = get_conf_path(ALERT_EMAIL_SENT_FILENAME)
        # ★[P2-06 第五刀 2026-08-02] 開機時讀不到就不可以直接覆蓋★
        #   直接寫等於把磁碟上既有的「已寄過」紀錄整批抹掉 → 重複寄信。
        #   讀得回來就合併(自我修復)，仍讀不到就這次不寫。
        decision = _alert_records_for_save(
            path, self._alert_email_sent,
            load_failed=self._alert_sent_load_failed,
            retain_days=ALERT_EMAIL_SENT_RETAIN_DAYS)
        if not decision.should_write:
            logging.warning("[ALERT] %s", decision.describe())
            return
        try:
            _atomic_write_json(path, decision.payload)
            if self._alert_sent_load_failed:
                # 合併成功 → 記憶體那份已經含磁碟的舊紀錄，疑慮解除。
                self._alert_email_sent = dict(decision.payload)
                self._alert_sent_load_failed = False
                logging.info("[ALERT] 已讀回先前的止掛信紀錄並合併，解除覆蓋保護")
        except Exception:
            logging.warning("寫入止掛信寄出記錄失敗(不影響本次提醒)", exc_info=True)

    def _clinic_dynamic_state_matches(self, state, room_code, time_code, doc_name=None, session_cn=None):
        return state_matches(
            state, room_code, time_code, clinic_dynamic_today_str(),
            _canonical_clinic_session_str, doc_name, session_cn)

    def _restore_clinic_tracker_from_state(self, state, curr_session_i, current_timestamp):
        return restore_tracker_from_state(
            state, curr_session_i, current_timestamp,
            _canonical_clinic_session_str)

    def _get_clinic_dynamic_state(self, room_code, time_code, doc_name=None, session_cn=None):
        key = clinic_dynamic_state_key(room_code, time_code)
        # [stability r5] persist 會整個 rebind cache(prune→新 dict)、clear 會 .pop，皆在
        # _clinic_dynamic_state_lock 下。讀取取同一鎖避免讀到過渡狀態(背景 worker 呼叫)。
        with self._clinic_dynamic_state_lock:
            state = self._clinic_dynamic_state_cache.get(key)
        if self._clinic_dynamic_state_matches(state, room_code, time_code, doc_name, session_cn):
            return state
        return None

    def _persist_clinic_dynamic_state(self, room_code, time_code, tracker, result, curr_avg="-", est_remain="—", hist_light="—", prev_close="—"):
        doc_name = (tracker.get("doc_name") or result.get("doc_name") or "").strip()
        session_cn = _canonical_clinic_session_str(tracker.get("session_period")) or reg64_slot_cn(time_code)
        if not room_code or not time_code or not doc_name or not session_cn:
            return
        today_s = clinic_dynamic_today_str()
        state = build_dynamic_state(
            today_s,
            datetime.now().isoformat(timespec="seconds"),
            room_code,
            time_code,
            session_cn,
            doc_name,
            tracker,
            result,
            current_timestamp=time.time(),
            curr_avg=curr_avg,
            est_remain=est_remain,
            hist_light=hist_light,
            prev_close=prev_close,
        )
        key = clinic_dynamic_state_key(room_code, time_code)
        try:
            with self._clinic_dynamic_state_lock:
                self._clinic_dynamic_state_cache = prune_states_for_today(
                    self._clinic_dynamic_state_cache, today_s)
                self._clinic_dynamic_state_cache[key] = state
                self._write_clinic_dynamic_state_cache()
        except Exception as e:
            logging.warning(f"儲存門診動態即時快取失敗: {e}")

    def _clear_clinic_dynamic_state(self, room_code, time_code=None, doc_name=None):
        try:
            with self._clinic_dynamic_state_lock:
                keys_to_delete = matching_state_keys(
                    self._clinic_dynamic_state_cache, room_code, time_code, doc_name)
                for key in keys_to_delete:
                    self._clinic_dynamic_state_cache.pop(key, None)
                if keys_to_delete:
                    self._write_clinic_dynamic_state_cache()
        except Exception as e:
            logging.warning(f"清除門診動態即時快取失敗: {e}")

    def _prepaint_clinic_dynamic_state(self):
        if not getattr(self, "clinic_ui_elements", None):
            return
        now = datetime.now()
        for idx, ui in enumerate(self.clinic_ui_elements[:CLINIC_ROOM_COUNT]):
            if idx >= len(getattr(self, "clinic_room_vars", [])):
                continue
            room_code = self.clinic_room_vars[idx].get().strip()
            if not room_code:
                continue
            mode = (
                self.clinic_display_mode_vars[idx].get()
                if idx < len(getattr(self, "clinic_display_mode_vars", []))
                else "auto"
            )
            time_code = resolve_clinic_reg64_time_code(mode, now)
            session_cn = reg64_slot_cn(time_code)
            state = self._get_clinic_dynamic_state(room_code, time_code, session_cn=session_cn)
            if not state:
                continue
            tracker_key = clinic_dynamic_state_key(room_code, time_code)
            tracker = self._restore_clinic_tracker_from_state(state, session_cn, time.time())
            with self._tracker_lock:
                self.clinic_trackers.setdefault(tracker_key, tracker)
            result = dict(state.get("last_result") or {})
            result.setdefault("doc_name", tracker.get("doc_name", ""))
            result.setdefault("reg64_time_code", str(time_code))
            result.setdefault("light", "--")
            result.setdefault("total", "-")
            result.setdefault("waiting", "-")
            result.setdefault("completed", 0)
            # [2026-07-26 外審] 【不可】用 `or` 標記快取:持久化的 last_result 本來就帶
            # status="更新成功",`result.get("status") or "上次快取"` 永遠不會生效。
            # 改用專用旗標,不會被任何既有狀態字串遮蔽。
            result["status"] = result.get("status") or "上次快取"
            result["from_cache"] = True
            display = state.get("last_display") or {}
            self.update_single_clinic_ui(idx, result, tracker, display.get("curr_avg", "-"))
            self._smart_widget_config(ui["comp_all"], text=str(result.get("completed", 0)))
            self._smart_widget_config(ui["est_remain"], text=display.get("est_remain", "—"), fg="#E65100")
            self._smart_widget_config(ui["hist_light"], text=display.get("hist_light", "—"))
            self._smart_widget_config(ui["prev_sess_close"], text=display.get("prev_close", "—"))
            self._smart_widget_config(ui["status"], text="已載入上次快取，等待更新", fg="#607D8B")
            logging.info(f"[CACHE] restored clinic dynamic state: room={room_code}, session={session_cn}, doctor={tracker.get('doc_name', '')}")
        
    # =========================================================================
    # UI 主題（深淺色）切換
    # =========================================================================
    def _get_ui_theme_mode(self) -> str:
        """[2026-06-01] 主題切換功能已移除：一律使用 Windows 原生主題 (vista)，維持原本外觀。
        （不再讀 clinic_settings 的 ui_theme，避免有人之前切到深色而卡住。）"""
        return "vista"

    # [2026-06-01] _toggle_ui_theme 已移除：主題切換(深/淺色)功能取消，固定 Windows 原生主題。

    def _safe_load_clinic_settings(self) -> dict:
        settings = load_json_dict(get_conf_path('clinic_settings.json'), {},
                                  merge_defaults=False)
        settings["rooms"], _changed = normalize_clinic_rooms(settings.get("rooms"))
        return settings

    def _init_styles(self):
        try:
            scale = float(self.threshold_settings.get('ui_font_scale', 1.0))
        except (TypeError, ValueError):
            scale = 1.0
        scale = max(0.85, min(1.45, scale))
        self.f_lg = max(8, int(round(self.f_lg * scale)))
        self.f_md = max(7, int(round(self.f_md * scale)))
        self.f_sm = max(6, int(round(self.f_sm * scale)))
        logging.info(f"UI font scale applied: {scale:.2f} → fonts {self.f_lg}/{self.f_md}/{self.f_sm}")

        self.style = ttk.Style()

        # [UI 主題] 依使用者設定套用：dark / light（sv-ttk）或 vista（原生最快）
        theme_mode = self._get_ui_theme_mode()
        sv_ttk_applied = False
        if theme_mode == "vista":
            # 使用者選原生主題（切換最快）
            try:
                self.style.theme_use("vista")
                logging.info("[UI] 套用 vista 原生主題")
            except Exception:
                try:
                    self.style.theme_use("clam")
                except Exception:
                    pass
        else:
            # sv-ttk light / dark
            try:
                import sv_ttk  # type: ignore[import-not-found]
                sv_ttk.set_theme(theme_mode)
                sv_ttk_applied = True
                logging.info("[UI] 已套用 sv-ttk %s 主題（Win11 風格）", theme_mode)
            except Exception:
                logging.debug("sv-ttk 不可用，fallback vista/clam", exc_info=True)
                try:
                    available = self.style.theme_names()
                    for preferred in ('vista', 'xpnative', 'clam', 'default'):
                        if preferred in available:
                            self.style.theme_use(preferred)
                            break
                except Exception:
                    pass
        self._sv_ttk_applied = sv_ttk_applied
        # 使用動態字體變數
        self.style.configure("TLabel", font=("Microsoft JhengHei UI", self.f_lg), padding=2)
        self.style.configure("Header.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), anchor="center")
        
        # [修改] 確保日期標籤背景透明或白色，去除邊框感
        self.style.configure("Date.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), background="white")
        self.style.configure("Highlight.Date.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), background='SystemHighlight', foreground='SystemHighlightText')
        self.style.configure("Past.Date.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), foreground="gray", background="white")
        self.style.configure("Today.Date.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), background="yellow")
        
        self.style.configure("NoAppt.TFrame", relief="groove", background="white")
        
        # [關鍵修改] 將 HasAppt (有診) 的背景色改為白色，消除藍色框框
        self.style.configure("HasAppt.TFrame", background='white', relief="groove") 
        
        self.style.configure("Today.TFrame", relief="solid", borderwidth=2)
        self.style.map("Today.TFrame", bordercolor=[("!focus", "red")])
        self.style.configure("Appt.TLabel", font=("Microsoft JhengHei UI", self.f_md))
        self.style.configure("Highlight.Appt.TLabel", font=("Microsoft JhengHei UI", self.f_md), background='SystemHighlight', foreground='SystemHighlightText')
        self.style.configure("Full.Appt.TLabel", font=("Microsoft JhengHei UI", self.f_md, "bold"), background='red', foreground='white')
        self.style.configure("Link.TButton", padding=(4, 1), font=("Microsoft JhengHei UI", self.f_sm, "bold"))
        self.style.configure("SmallDuty.TLabel", font=("Microsoft JhengHei UI", self.f_sm, "bold"), foreground="#005A9C")
        self.style.configure("Links.TLabelframe", padding=1)
        self.style.configure("Links.TLabelframe.Label", font=("Microsoft JhengHei UI", self.f_sm, "bold"))
        self.style.configure('TNotebook.Tab', font=('Microsoft JhengHei UI', self.f_lg + 1, 'bold'), padding=[10, 5])
        self.style.map('TNotebook.Tab', background=[('selected', 'SystemHighlight'), ('active', '#E1E1E1')])
        self.style.configure("LazyHint.TLabel", font=("Microsoft JhengHei UI", self.f_md), foreground="gray")

        # =============================================================
        # [UI 美化] 統一配色 + 互動效果（hover / pressed）
        # =============================================================
        # 主題色：中國醫深藍
        BRAND_BLUE = "#005A9C"
        BRAND_BLUE_LIGHT = "#1976D2"
        BRAND_BLUE_PRESS = "#003F73"
        ACCENT = "#00897B"        # 強調色（搶眼但不刺眼）
        SURFACE = "#FAFAFA"
        BORDER = "#DDDDDD"

        # 一般按鈕 hover/active 高亮
        try:
            self.style.map("TButton",
                           background=[("active", "#E3F2FD"), ("pressed", "#BBDEFB")])
        except Exception:
            pass

        # 主要按鈕（重要動作）
        self.style.configure("Primary.TButton",
                             font=("Microsoft JhengHei UI", self.f_md, "bold"),
                             padding=(10, 6))
        try:
            self.style.map("Primary.TButton",
                           foreground=[("active", BRAND_BLUE_PRESS),
                                       ("!active", BRAND_BLUE)])
        except Exception:
            pass

        # 次要按鈕（用於大量按鈕排列）
        self.style.configure("Secondary.TButton",
                             font=("Microsoft JhengHei UI", self.f_md),
                             padding=(8, 4))

        # 危險按鈕（刪除/重啟等）
        self.style.configure("Danger.TButton",
                             font=("Microsoft JhengHei UI", self.f_md, "bold"),
                             foreground="#C62828",
                             padding=(10, 6))

        # LabelFrame 邊框淡化、文字深藍 bold
        self.style.configure("TLabelframe", borderwidth=1, relief="solid",
                             bordercolor=BORDER)
        self.style.configure("TLabelframe.Label",
                             font=("Microsoft JhengHei UI", self.f_md, "bold"),
                             foreground=BRAND_BLUE)

        # Combobox 高度 / 字級統一
        self.style.configure("TCombobox",
                             font=("Microsoft JhengHei UI", self.f_md),
                             padding=2)

        # Entry 文字較深、padding 統一
        self.style.configure("TEntry", padding=4)

        # Notebook：sv-ttk / vista 主題已有完善樣式，不要強制覆寫 foreground/background
        # 否則會造成「白底白字」（如 sv-ttk light 選中分頁背景為白，被我們設成白字 → 看不到）
        # 只在 clam / default 主題下才覆寫
        try:
            current_theme = self.style.theme_use()
        except Exception:
            current_theme = ""
        if current_theme in ("clam", "default") and not self._sv_ttk_applied:
            try:
                self.style.map('TNotebook.Tab',
                               background=[('selected', BRAND_BLUE),
                                           ('active', '#E3F2FD'),
                                           ('!active', '#F0F0F0')],
                               foreground=[('selected', 'white'),
                                           ('active', BRAND_BLUE),
                                           ('!active', '#333333')])
            except Exception:
                pass

        # Treeview 行距加大、選中色加深
        self.style.configure("Treeview",
                             font=("Microsoft JhengHei UI", self.f_md),
                             rowheight=max(22, self.f_md * 2))
        self.style.configure("Treeview.Heading",
                             font=("Microsoft JhengHei UI", self.f_md, "bold"),
                             background=SURFACE,
                             foreground=BRAND_BLUE,
                             padding=(4, 4))

        # Progressbar 顏色
        self.style.configure("TProgressbar",
                             troughcolor=SURFACE,
                             background=BRAND_BLUE,
                             bordercolor=BORDER,
                             lightcolor=BRAND_BLUE,
                             darkcolor=BRAND_BLUE)

        # 儲存色票供後續使用（也可被別的方法引用）
        self._brand_blue = BRAND_BLUE
        self._brand_blue_light = BRAND_BLUE_LIGHT
        self._accent = ACCENT
        self._surface = SURFACE
        self._border = BORDER

    def _init_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=0)
        self.root.grid_columnconfigure(0, weight=1)
        self.lazy_tabs = {}
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky="nsew", padx=10, pady=(5,0))
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.bottom_frame = ttk.Frame(self.root)
        self.bottom_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(2,1))
        
        # [修改] 將 padding=10 改為 padding=2，爭取更多空間
        summary_tab = ttk.Frame(self.notebook, padding=2) 
        self.notebook.add(summary_tab, text="總覽")
        self._create_summary_tab_content(summary_tab)

        self._register_lazy_tab("未來週次查詢", lambda frame: self._create_future_weeks_tab(frame))
        self._register_lazy_tab("診斷書", lambda frame: self._create_certificate_tab(frame))
        self._register_lazy_tab("小工具", lambda frame: self._create_other_programs_tab(frame))
        self._register_lazy_tab("縮寫速寫", lambda frame: self._create_abbrev_tab(frame))
        # [2026-12-04 使用者] 「休閒模式」放在「設定」前面:寵物模式開關 + 踩地雷
        self._register_lazy_tab("休閒模式", lambda frame: self._create_leisure_tab(frame))
        self._register_lazy_tab("設定", lambda frame: self._create_settings_tab(frame))
        self._register_lazy_tab("系統日誌", lambda frame: self._create_log_tab(frame))

        # 建立 Queue 與 Handler
        self.log_queue = Queue(maxsize=5000)
        queue_handler = attach_queue_handler(self.log_queue, replace_existing=True)
        formatter = logging.Formatter('%(asctime)s [%(levelname)s]: %(message)s', datefmt='%H:%M:%S')
        queue_handler.setFormatter(formatter)
        # Log 輪詢已合併至 process_ui_queue，不需要額外排程
        # -------------------------------------------

        self._create_bottom_panel_content()
        
        # [關鍵修正] 在這裡初始化 clinic_trackers 字典，避免 AttributeError
        self.clinic_trackers = {}

# --- [修正] Log 輪詢已合併至 process_ui_queue，此函式保留為相容接口 ---
    def poll_log_queue(self):
        """[廢棄] Log 輪詢已合併到 process_ui_queue，此方法保留以防外部呼叫"""
        pass

    def format_log_record(self, record):
        """手動格式化 Log (因為 QueueHandler 存的是原始 record)"""
        time_str = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        return f"{time_str} [{record.levelname}]: {record.getMessage()}"

    def _run_on_ui_thread(self, callback):
        if getattr(self, "_shutting_down", False) or stop_event_main.is_set():
            return False
        if threading.current_thread() is threading.main_thread():
            callback()
            return True
        else:
            try:
                self.root.after(0, callback)
            except (tk.TclError, RuntimeError):
                logging.debug("略過已關閉 UI 的 callback", exc_info=True)
                return False
            return True

    def _refresh_duty_summary_text(self):
        if not hasattr(self, "duty_row1_prefix_var"):
            return
        parts = build_duty_summary_parts(
            self.duty_doctor_var.get(),
            self.duty_vs_var.get(),
            self.saturday_duty_doctor_var.get(),
            self.saturday_duty_vs_var.get(),
        )
        self.duty_row1_prefix_var.set(parts["row1_prefix"])
        self.duty_row1_name_var.set(parts["row1_name"])
        self.duty_row1_vs_lbl_var.set(parts["row1_vs_label"])
        self.duty_row1_vs_name_var.set(parts["row1_vs_name"])
        self.duty_row2_prefix_var.set(parts["row2_prefix"])
        self.duty_row2_name_var.set(parts["row2_name"])
        self.duty_row2_vs_lbl_var.set(parts["row2_vs_label"])
        self.duty_row2_vs_name_var.set(parts["row2_vs_name"])

    def _show_notice(self, title, message, level="info", auto_close_ms=4000):
        def render_notice():
            try:
                notice = tk.Toplevel(self.root)
                notice.title(title)
                notice.transient(self.root)
                notice.attributes("-topmost", True)
                notice.resizable(False, False)

                bg = "#E8F5E9"
                fg = "#1B5E20"
                if level == "error":
                    bg = "#FFEBEE"
                    fg = "#B71C1C"
                elif level == "warn":
                    bg = "#FFF8E1"
                    fg = "#E65100"

                def cleanup():
                    if notice in self._active_notices:
                        self._active_notices.remove(notice)
                    try:
                        notice.destroy()
                    except Exception:
                        pass

                frame = tk.Frame(notice, bg=bg, padx=12, pady=10)
                frame.pack(fill="both", expand=True)
                tk.Label(frame, text=title, bg=bg, fg=fg, font=("Microsoft JhengHei UI", 10, "bold"), anchor="w").pack(fill="x")
                tk.Label(frame, text=message, bg=bg, fg=fg, justify="left", anchor="w", font=("Microsoft JhengHei UI", 9), wraplength=360).pack(fill="x", pady=(6, 0))
                # ★[2026-08-10 穩定性] 關閉鈕必須走 cleanup，不是裸 destroy★
                #   `command=notice.destroy` 不會把自己從 `_active_notices` 移掉：
                #   每按一次就留一個死 Toplevel 在清單裡，而新通知的位置是
                #   `len(_active_notices) * 110` —— 幾次之後通知全部疊到螢幕
                #   外面，「熱鍵忙碌中」「更新失敗」這類提示變成永遠看不到。
                ttk.Button(frame, text="關閉", command=cleanup).pack(anchor="e", pady=(10, 0))

                base_x = self.root.winfo_rootx() + self.root.winfo_width() - 420
                base_y = self.root.winfo_rooty() + 80 + (len(self._active_notices) * 110)
                notice.geometry(f"400x110+{max(base_x, 40)}+{max(base_y, 40)}")

                self._active_notices.append(notice)

                notice.protocol("WM_DELETE_WINDOW", cleanup)
                if auto_close_ms:
                    notice.after(auto_close_ms, cleanup)
            except Exception as e:
                logging.error(f"Failed to show notice: {e}")

        self._run_on_ui_thread(render_notice)

    def _cancel_pending_refresh_tick_ui(self):
        """取消節流中的整理人數進度更新，避免刷新已結束後延遲 callback 覆蓋「閒置」狀態。"""
        rid = getattr(self, '_refresh_tick_after_id', None)
        if rid:
            try:
                self.root.after_cancel(rid)
            except Exception:
                pass
        self._refresh_tick_after_id = None
        self._pending_refresh_tick_ui = None

    def _flush_refresh_tick_ui(self):
        """整理人數進度列更新節流，避免短時間內多次改 status_text。"""
        if getattr(self, '_shutting_down', False):
            return
        self._refresh_tick_after_id = None
        pending = getattr(self, '_pending_refresh_tick_ui', None)
        if not pending:
            return
        self._pending_refresh_tick_ui = None
        done, total, doc_name, generation = pending
        lifecycle = getattr(self, '_refresh_lifecycle', None)
        if lifecycle is not None and not lifecycle.accepts_message(generation):
            return
        if total > 0:
            self.status_text.set(f"狀態: 整理人數 {done}/{total} ({doc_name})")

    def _select_adaptive_hotkey_profile(self):
        target_w = max(1, int(self.screen_width))
        target_h = max(1, int(self.screen_height))
        target_ratio = target_w / float(target_h)
        target_area = target_w * target_h
        candidates = []
        for version, (base_w, base_h) in _HOTKEY_BASE_SIZE.items():
            base_ratio = base_w / float(base_h)
            base_area = base_w * base_h
            ratio_penalty = abs(base_ratio - target_ratio) * 100.0
            area_penalty = abs(base_area - target_area) / float(base_area)
            score = ratio_penalty + area_penalty
            candidates.append((score, version))
        candidates.sort(key=lambda x: x[0])
        return candidates[0][1] if candidates else None

    def _bind_mousewheel_recursive(self, widget, callback):
        try:
            widget.bind("<MouseWheel>", callback)
        except Exception:
            pass
        for child in widget.winfo_children():
            self._bind_mousewheel_recursive(child, callback)

    def _smart_widget_config(self, widget, **kwargs):
        # [P2-06 第五刀 2026-08-02] 邏輯搬到 tk_widgets.config_if_changed（可用假
        # widget 測）。★這裡刻意留一層轉發★：全檔有 57 個呼叫點，為了拿掉一行
        # 轉發而改 57 處，風險與雜訊都大於收穫 —— 分層要的是「東西在該在的地方」，
        # 不是「main.py 少一個 method」。
        _config_if_changed(widget, **kwargs)

    def _register_lazy_tab(self, title, builder):
        frame = ttk.Frame(self.notebook, padding=10)
        hint = ttk.Label(frame, text="首次開啟時載入中...", style="LazyHint.TLabel")
        hint.pack(expand=True, pady=20)
        self.notebook.add(frame, text=title)
        self.lazy_tabs[title] = {"frame": frame, "builder": builder, "built": False}

    def _ensure_lazy_tab_initialized(self, title):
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

    def _create_log_tab(self, parent):
        self.log_text_widget = scrolledtext.ScrolledText(parent, state='disabled', font=("Consolas", 10))
        self.log_text_widget.pack(fill=tk.BOTH, expand=True)
        if self._log_backlog:
            self.log_text_widget.configure(state='normal')
            for line in self._log_backlog[-300:]:
                self.log_text_widget.insert(tk.END, line + '\n')
            self.log_text_widget.see(tk.END)
            self.log_text_widget.configure(state='disabled')

    def _is_notification_suppressed_now(self):
        # [2026-07-13 使用者] 「提醒勿擾時段」可調設定已移除，固定 00:00–08:00 為勿擾窗：此時段止掛提醒
        # 只寄 email + 記 log、【不跳彈窗】(夜間診間無人看螢幕)，其餘時段照跳。email 一律 24 小時照寄
        # (本函式只管『要不要跳彈窗』，不影響寄信偵測)。
        # [P2-06 第五刀 2026-08-02] 跨午夜的判斷搬到 alert_state.is_within_dnd_window
        # （原本只能靠整支 app 才驗得到）；這裡保留 method 是因為它是 UI 層的問句。
        return _is_within_dnd_window(datetime.now(),
                                     NOTIFY_DO_NOT_DISTURB_START_HOUR,
                                     NOTIFY_DO_NOT_DISTURB_END_HOUR)

    def _on_tab_changed(self, event):
        try: selected_tab_text = self.notebook.tab(self.notebook.select(), "text")
        except tk.TclError: return

        lazy_just_built = self._ensure_lazy_tab_initialized(selected_tab_text)

        # 1. 確保最外層的 Frame 是顯示的
        self.bottom_frame.grid()

        # 2. [修正] 用 grid_remove()/grid() 取代 pack_forget()/pack()
        #    僅在狀態改變時呼叫，減少不必要的版面重算
        hide_links = selected_tab_text in ("診斷書", "小工具", "縮寫速寫", "休閒模式", "設定")
        if hide_links != self._bottom_links_hidden:
            self._bottom_links_hidden = hide_links
            if hide_links:
                self.links_frame.grid_remove()
            else:
                self.links_frame.grid()

        # 3. 未來週次：首次建置時 _create_future_weeks_tab 已同步 on_future_week_selected，勿再 after(0) 重複全量重繪。
        #    資料未過期時跳過，避免每次切回分頁都跑完整 _update_grid_data。
        if selected_tab_text == "未來週次查詢":
            if hasattr(self, 'on_future_week_selected'):
                need_future = lazy_just_built or getattr(self, '_future_tab_grid_stale', True)
                # 首次建置已在 builder 內同步 on_future_week_selected，這裡勿再排程
                if need_future and not lazy_just_built:
                    self.root.after(0, self.on_future_week_selected)
        elif selected_tab_text == "設定":
            self.root.after(150, self.ensure_settings_promo_loaded)

    # 1. 讀取 R1-R3 設定
    def load_r_doctor_settings(self):
        return _load_r_doctor_settings()

    # 2. 讀取 止掛人數 設定
    def load_threshold_settings(self):
        return _load_threshold_settings(
            dnd_start_hour=NOTIFY_DO_NOT_DISTURB_START_HOUR,
            dnd_end_hour=NOTIFY_DO_NOT_DISTURB_END_HOUR,
        )

    # 3. 讀取 醫師代號 設定
    def load_doctors_settings(self):
        return _load_doctors_settings()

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
        global DOCTORS, DOCTOR_NAMES
        DOCTORS = self.doctors_list
        DOCTOR_NAMES = [d["name"] for d in DOCTORS]
        self.refresh_all_calendars()
        self._trigger_refresh(is_manual=True)

    def load_heavy_modules(self):
        """將拖慢啟動速度的硬體綁定庫延遲至背景載入"""
        if hotkey_modules.pyautogui is not None and hotkey_modules.keyboard is not None:
            self._heavy_modules_ready = True
            return True

        logging.info("延遲載入巨型模組 (pyautogui, keyboard)...")
        import pyautogui as pa
        import keyboard as kb

        hotkey_modules.pyautogui = pa
        hotkey_modules.keyboard = kb
        hotkey_modules.pyautogui.FAILSAFE = False
        self._heavy_modules_ready = True
        return True

    def _prepare_hotkeys_background(self):
        try:
            self.load_heavy_modules()
            self.root.after(0, self._finalize_hotkey_setup)
        except Exception as e:
            logging.error(f"Failed to load heavy modules: {e}", exc_info=True)
            self.root.after(0, lambda e=e: self._handle_hotkey_setup_failure(e))

    def _finalize_hotkey_setup(self):
        self._heavy_modules_loading = False
        self._heavy_modules_ready = True
        self.startup_phase_text.set("熱鍵就緒")
        self.setup_hotkeys()
        # [第九輪 §4] 關鍵初始化(mutex 已取得、heavy modules 已載、熱鍵已註冊或已依模式
        # 停用)到此完成 → 向父行程回報 READY,它才做慢的拆解並退出。冷啟動時是 no-op。
        # [外審 r10-2] ★送不到要讓它看得見★:父行程收不到 READY 會在寬限後終止本行程
        # (它分不出「卡死」與「訊號寫不進去」)。留 CRITICAL 才查得出真正的原因。
        if restart_handshake_active() and not restart_handshake_signal(HANDSHAKE_READY):
            logging.critical('[交握] READY 送不到父行程 —— 本行程其實已就緒;'
                             '父行程可能在寬限後終止本行程並收回單例')

    def _handle_hotkey_setup_failure(self, error):
        self._heavy_modules_loading = False
        self._heavy_modules_ready = False
        self.startup_phase_text.set("熱鍵失敗")
        self.hotkey_text_label.config(text="熱鍵模組載入失敗")
        self.status_text.set("狀態: 熱鍵模組載入失敗，請檢查環境")
        logging.error(f"Hotkey module initialization failed: {error}")
        # [第九輪 §4] 「試過了、失敗也已處理」同樣算關鍵初始化完成:本行程會繼續以無熱鍵
        # 模式服務(門診面板/會診仍在),父行程可以退出;不回報的話父行程會等到逾時。
        # [外審 r10-4] ★每一個 READY 發送點都要檢查送達結果★(這條降級路徑原本漏了):
        # 送不到 = 父行程會判定本行程卡死並收回單例,留 CRITICAL 才查得出真正的原因。
        if restart_handshake_active() and not restart_handshake_signal(HANDSHAKE_READY):
            logging.critical('[交握] READY 送不到父行程 —— 本行程其實已就緒(無熱鍵降級模式)')

    def _start_hotkey_module_loading(self):
        if self._heavy_modules_ready:
            self._finalize_hotkey_setup()
            return
        if self._heavy_modules_loading:
            return

        self._heavy_modules_loading = True
        self.hotkey_text_label.config(text="熱鍵模組載入中...")
        self.status_text.set("狀態: 啟動中，正在背景載入熱鍵模組...")
        self.startup_phase_text.set("載入熱鍵")

        def _handle_hotkey_loader_rejected(fut):
            if fut.cancelled():
                rejected = True
            else:
                try:
                    rejected = isinstance(fut.exception(), RejectedExecutionError)
                except Exception:
                    rejected = False
            if not rejected:
                return
            logging.warning("熱鍵模組背景載入未啟動：背景佇列已滿")

            def _retry_hotkey_loader():
                self._heavy_modules_loading = False
                self.hotkey_text_label.config(text="熱鍵模組等待重試...")
                self.status_text.set("狀態: 背景佇列忙碌，熱鍵模組稍後重試")
                self.startup_phase_text.set("熱鍵待重試")
                if not getattr(self, '_shutting_down', False):
                    self.root.after(5000, self._start_hotkey_module_loading)

            if threading.current_thread() is threading.main_thread():
                _retry_hotkey_loader()
            elif not getattr(self, '_shutting_down', False):
                self.root.after(0, _retry_hotkey_loader)

        hotkey_future = self.bg_executor.submit(self._prepare_hotkeys_background)
        hotkey_future.add_done_callback(_handle_hotkey_loader_rejected)

    def deferred_initialization(self):
        """在 UI 渲染完成後才執行的初始化任務。

        [2026-07-26 審查] 每一步各自隔離。原本是一條直線:`start_background_tasks()`
        一拋例外,後面的門診動態輪詢與【熱鍵模組載入】就整個不會執行 ——
        熱鍵是本程式的核心功能,使用者只會看到「按 F1 沒反應」,而畫面一切正常。
        彼此沒有依賴關係,一步壞不該拖垮其餘。
        """
        def _step(name, fn):
            try:
                fn()
            except Exception:
                logging.exception("[startup] 延後初始化步驟失敗(其餘照常進行):%s", name)

        _step("階段文字", lambda: self.startup_phase_text.set("背景任務"))
        _step("背景任務", self.start_background_tasks)
        # 門診動態：勿等「小工具」懶載入才輪詢，否則無法累積關診／掛號統計與總覽 reg64 快取
        _step("門診動態輪詢",
              lambda: self.root.after(450, self._start_clinic_lights_polling_once))
        _step("熱鍵模組載入", self._start_hotkey_module_loading)

        # 門診動態小工具:依上次選的顯示方式,延後自動開窗(fail-open)。
        # 排 _apply_clinic_widget_mode(而非直接 _open_*),讓回呼於觸發當下重新讀 mode →
        # 即使使用者在這 800ms 內改了顯示方式,也只會開出符合目前選擇的那一種(且兩者互斥)。
        try:
            if self._normalize_widget_mode(self.clinic_widget_mode.get()) != "off":
                self.root.after(800, self._apply_clinic_widget_mode)
        except Exception:
            pass
        # 桌面寵物:上次有勾「寵物模式」才叫出來(延後,讓主視窗先完成啟動)
        try:
            _pet = getattr(self, "desk_pet", None)
            if _pet is not None and _pet.enabled:
                self.root.after(1500, self._apply_desk_pet)
        except Exception:
            pass

    def _create_summary_tab_content(self, summary_tab):
        # 值班資訊改置於底部「院內系統捷徑」網頁列最右側，總覽僅保留月曆以加大門診區
        summary_tab.rowconfigure(0, weight=1)
        summary_tab.columnconfigure(0, weight=1)

        calendar_frame = ttk.Frame(summary_tab)
        calendar_frame.grid(row=0, column=0, sticky='nsew', pady=0)
        
        calendar_frame.rowconfigure(0, weight=1) 
        calendar_frame.columnconfigure(0, weight=1)

        self.summary_calendar_widgets = self._create_calendar_grid(calendar_frame)

    def _create_bottom_panel_content(self):
        # [修正] 改用 grid 管理底部兩個子框架，使 grid_remove() 不觸發 layout reflow，解決閃爍問題
        self.bottom_frame.grid_columnconfigure(0, weight=1)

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

        self.links_frame = ttk.LabelFrame(self.bottom_frame, text="院內系統捷徑", style="Links.TLabelframe")
        self.links_frame.grid(row=0, column=0, sticky='ew', pady=(1, 1))
        self._populate_link_buttons(*self._build_links_grid(self.links_frame))

        self.controls_frame = ttk.Frame(self.bottom_frame)
        self.controls_frame.grid(row=1, column=0, sticky='ew', pady=(1, 0))

        for col in range(4):
            self.controls_frame.grid_columnconfigure(col, weight=0)
        self.controls_frame.grid_columnconfigure(0, weight=1)

        _fs = max(6, int(self.f_sm))
        _fsb = max(7, _fs + 1)
        s_small = ttk.Style()
        s_small.configure("Small.TLabel", font=("Microsoft JhengHei UI", _fs))
        s_small.configure("Small.TButton", font=("Microsoft JhengHei UI", _fsb), padding=(4, 1))
        s_small.configure("Small.TLabelframe.Label", font=("Microsoft JhengHei UI", _fsb, "bold"))
        s_small.configure("Small.TLabelframe", padding=1)
        self.status_text = tk.StringVar(value="初始化中")
        merged_status = ttk.LabelFrame(self.controls_frame, text="系統與熱鍵狀態", style="Small.TLabelframe")
        merged_status.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        mrow = ttk.Frame(merged_status)
        mrow.pack(fill="x", padx=4, pady=2)
        mrow.columnconfigure(0, weight=1)
        ttk.Label(mrow, textvariable=self.status_text, font=("Microsoft JhengHei UI", _fsb, "bold"), foreground="blue").grid(row=0, column=0, sticky="w")
        meta_row = ttk.Frame(mrow)
        meta_row.grid(row=0, column=1, sticky="e")
        ttk.Label(meta_row, textvariable=self.app_version_text, style="Small.TLabel", foreground="#616161").pack(side="left", padx=(3, 2), pady=1)
        ttk.Separator(meta_row, orient="vertical").pack(side="left", fill="y", padx=2, pady=1)
        ttk.Label(meta_row, textvariable=self.startup_phase_text, style="Small.TLabel", foreground="gray").pack(side="left", padx=(2, 2), pady=1)
        ttk.Separator(meta_row, orient="vertical").pack(side="left", fill="y", padx=2, pady=1)
        ttk.Label(meta_row, textvariable=self.last_refresh_text, style="Small.TLabel", foreground="gray").pack(side="left", padx=(2, 3), pady=1)
        ttk.Separator(meta_row, orient="vertical").pack(side="left", fill="y", padx=2, pady=1)
        ttk.Label(meta_row, textvariable=self.hotkey_display_note, style="Small.TLabel", foreground="#5D4037", wraplength=280).pack(side="left", padx=(2, 3), pady=1)

        autoclock_frame = ttk.LabelFrame(self.controls_frame, text="打卡狀態", style="Small.TLabelframe")
        autoclock_frame.grid(row=0, column=1, padx=4, sticky="ew")
        
        # [修正] Canvas 寬度依字體縮放，避免「打卡狀態」在高 DPI/大字體下擁塞。
        clock_canvas_w = max(112, int(round(112 * (_fsb / 8.0))))
        self.clock_canvas = tk.Canvas(autoclock_frame, width=clock_canvas_w, height=22, bg="#F0F0F0", highlightthickness=0)
        self.clock_canvas.pack(side="left", padx=4, pady=1)
        
        # 繪製燈號與文字 (只顯示 上班 / 下班)
        # 上班燈 (左)
        self.light_in = self.clock_canvas.create_oval(5, 4, 18, 17, fill="gray", outline="gray")
        self.text_in = self.clock_canvas.create_text(23, 10, text="上班", anchor="w", font=("Microsoft JhengHei UI", _fsb, "bold"))
        
        # 下班燈 (右) - 座標往左移，緊湊排列
        out_x = max(56, clock_canvas_w // 2)
        self.light_out = self.clock_canvas.create_oval(out_x, 4, out_x + 13, 17, fill="gray", outline="gray")
        self.text_out = self.clock_canvas.create_text(out_x + 18, 10, text="下班", anchor="w", font=("Microsoft JhengHei UI", _fsb, "bold"))
        
        hotkey_frame = ttk.LabelFrame(self.controls_frame, text="熱鍵說明", style="Small.TLabelframe")
        hotkey_frame.grid(row=0, column=2, padx=4, sticky="ew")
        self.hotkey_text_label = ttk.Label(hotkey_frame, text="準備中...", style="Small.TLabel")
        self.hotkey_text_label.pack(padx=4, pady=0, anchor='w')
        manual_ops_frame = ttk.LabelFrame(self.controls_frame, text="手動操作", style="Small.TLabelframe")
        manual_ops_frame.grid(row=0, column=3, padx=(4, 0), sticky="e")
        self.refresh_button = ttk.Button(manual_ops_frame, text="整理人數", style="Small.TButton", command=lambda: self._trigger_refresh(is_manual=True)); self.refresh_button.pack(side="left", pady=1, padx=(4,4))

    def _launch_program(self, path):
        _show_launch_error(_pl_open_local_program(path))

    def _launch_browser(self, url):
        _show_launch_error(_pl_open_url(url))

    # ★[2026-08-04 使用者] 一組（本機／網頁）的兩列共用同一個 grid★
    #   見 _build_links_grid 的說明：欄用 uniform 綁等寬，第 N 欄才會上下對齊。
    #   介面刻意只暴露 add()，填充函式不必知道底層是 grid；winfo_children() 回本列
    #   按鈕，讓「量按鈕真實座標」的對齊測試沿用同一套寫法。
    # ★[2026-07-31 使用者] 院內系統捷徑：左右兩排按鈕的垂直間距必須用【同一個值】★
    #   舊版左邊 pady=1、右邊 pady=0 → 第一列差 1px；左邊第二列的 frame 又多一個
    #   pady=(1,0) → 第二列累積差到 3-4px（「電子簽章 vs 值班查詢」看起來最明顯）。
    #   寫成一個常數，就沒有「只改了一邊」這種可能。
    _LINK_BTN_PADY = 1

    class _Row:
        """捷徑列的一列（共用父 grid 的某一 row）。"""

        def __init__(self, box, row: int, uniform: str):
            self.box, self.row, self.uniform = box, row, uniform
            self._col = 0
            self._buttons: list = []

        def add(self, text: str, command, padx: int, pady: int):
            btn = ttk.Button(self.box, text=text, style="Link.TButton",
                             command=command)
            btn.grid(row=self.row, column=self._col, padx=padx, pady=pady,
                     sticky="ew")
            # uniform：同一組所有欄等寬 → 兩列的第 N 欄必然同寬同位置
            self.box.grid_columnconfigure(self._col, weight=0,
                                          uniform=self.uniform)
            self._col += 1
            self._buttons.append(btn)
            return btn

        def winfo_children(self):
            return list(self._buttons)

    @staticmethod
    def _build_links_grid(links_frame):
        """「院內系統捷徑」的骨架 → (本機列1, 本機列2, 網頁列1, 網頁列2, 值班區)。

        ★[2026-07-31 使用者] 左右兩排按鈕的高度要對齊★
        舊寫法左右各自是一個 `rowspan=2` 的容器：左邊 `sticky="nw"` + 內部 pack
        （每顆 pady=1、第二列的 frame 再多一個 pady=(1,0)），右邊 `sticky="nsew"`
        + 內部 grid（pady=0）。**兩邊的列高沒有任何東西綁在一起**，於是
        「排檢程式 vs 新版住院系統」差 1px、「電子簽章 vs 值班查詢」差到 3-4px。
        右邊原本還把值班資訊放在自己容器內的 `col5, rowspan=2`，它會反過來撐開
        右側的列高，按鈕（`sticky='ew'`，不含 ns）在變高的列裡被垂直置中，
        再位移一次 —— 而且位移量會隨字體縮放而變。

        改法：左右兩排【共用 links_frame 的同兩列】，值班資訊移到自己的欄。
        列高由 grid 保證一致，不是靠人工對 padding —— 那種對法下次有人改字體
        大小又會歪掉。

        ★抽成獨立方法是為了【測得到】★：測試可以拿真的骨架量按鈕的實際 y 座標
        （見 tests/test_links_alignment_2026_07_31.py），而不是去斷言 padding 數字。
        """
        links_frame.grid_columnconfigure(0, weight=0)   # 本機程式兩排
        links_frame.grid_columnconfigure(1, weight=0)   # 分隔線
        links_frame.grid_columnconfigure(2, weight=0)   # 網頁兩排
        links_frame.grid_columnconfigure(3, weight=1)   # 值班資訊吃掉多餘寬度
        # ★[2026-08-04 使用者] 上下兩列的【欄】也要對齊★
        #   原本每一列各自是一個 Frame + `pack(side="left")`：按鈕寬度隨字數而變,
        #   兩列的欄邊界因此不可能對齊 —— 使用者指名「電子刷卡 vs 病理看片」、
        #   「簽核表單 vs Google」左緣不同,正是這個原因(前一列的 CMUH入口網站
        #   比 院內分機查詢 窄,後面每一欄就一路錯開)。
        #   改法：同一組的兩列共用【同一個 grid】,欄用 uniform 綁成等寬 →
        #   第 N 欄在兩列必然同寬同位置。這是幾何保證,不是靠人工湊 padding。
        #   (上一版 2026-07-31 修的是左右兩排的 y 對齊,那是另一個軸,仍然有效。)
        local_box = ttk.Frame(links_frame)
        local_box.grid(row=0, column=0, rowspan=2, padx=(8, 0), pady=0,
                       sticky='w')
        web_box = ttk.Frame(links_frame)
        local_row1 = AutomationApp._Row(local_box, 0, "lk")
        local_row2 = AutomationApp._Row(local_box, 1, "lk")
        ttk.Separator(links_frame, orient='vertical').grid(
            row=0, column=1, rowspan=2, sticky="ns", padx=4, pady=3)
        web_box.grid(row=0, column=2, rowspan=2, padx=(8, 0), pady=0,
                     sticky='w')
        web_row1 = AutomationApp._Row(web_box, 0, "wk")
        web_row2 = AutomationApp._Row(web_box, 1, "wk")
        duty_container = ttk.Frame(links_frame)
        duty_container.grid(row=0, column=3, rowspan=2, padx=(10, 6), pady=0,
                            sticky="ne")
        return (local_row1, local_row2, web_row1, web_row2, duty_container)

    def _populate_link_buttons(self, local_frame_row1, local_frame_row2,
                               web_frame_row1, web_frame_row2, duty_container):
        local_buttons_row1 = [("舊版住院系統", r"C:\admc\systemftp.exe"), ("西醫診間系統", r"C:\opdc\systemftp.exe"), ("排檢程式", r"C:\SCHDUAL\systemftp.exe")]
        local_buttons_row2 = [("急診系統", r"C:\newemr\急診系統.exe"), ("開刀房系統", r"C:\orsys\systemftp.exe"), ("電子簽章", r"C:\NewEmrSign\systemftp.exe")]
        
        # ★[2026-07-31 使用者] pady 兩側必須一致★ 舊版左邊 pady=1、右邊 pady=0，
        #   再加上左邊第二列 frame 的 pady=(1,0)，第二列就累積差到 3-4px。
        for text, path in local_buttons_row1:
            local_frame_row1.add(text, lambda p=path: self._launch_program(p),
                                 padx=3, pady=self._LINK_BTN_PADY)
        for text, path in local_buttons_row2:
            local_frame_row2.add(text, lambda p=path: self._launch_program(p),
                                 padx=3, pady=self._LINK_BTN_PADY)


        web_buttons_row1 = [
            ("新版住院系統", "https://his.cmuh.org.tw/webapp/login/"),
            ("CMUH入口網站", "https://intranet.caaumed.org.tw/?BranchNo=1"),
            ("電子刷卡", "https://administration.cmuh.org.tw/47/peoplesystem/electron_card/login.aspx"),
            ("簽核表單", "https://bpm.cmuh.org.tw/YZSoft/login/2020/?ReturnUrl=/"),
        ]

        web_buttons_row2 = [
            ("值班查詢", "https://forward01.cmuh.org.tw/peoplesystem/Duty/DutyQuery.aspx"),
            ("院內分機查詢", "https://forward01.cmuh.org.tw/MIS/TelQuery/TelQueryQNew.aspx"),
            ("病理看片", "https://dsr.cmuh.org.tw/view/v2/LApi.Case/202630242"),
            ("Google", "https://www.google.com"),
        ]
        
        # 左右兩排現在住在 links_frame 的【同一組列】裡，pady 也用同一個常數 ——
        # 對齊由 grid 的列高保證，不是靠人工湊 padding（見 links_frame 那段說明）。
        for text, url in web_buttons_row1:
            web_frame_row1.add(text, lambda u=url: self._launch_browser(u),
                               padx=2, pady=self._LINK_BTN_PADY)

        duty_grid = duty_container
        for dc in range(5):
            duty_grid.columnconfigure(dc, weight=0)
        _duty_pad = {"padx": (0, 4), "pady": 0}
        ttk.Label(duty_grid, textvariable=self.duty_row1_prefix_var, style="SmallDuty.TLabel", anchor="e").grid(row=0, column=0, sticky="e", **_duty_pad)
        ttk.Label(duty_grid, textvariable=self.duty_row1_name_var, style="SmallDuty.TLabel", anchor="w").grid(row=0, column=1, sticky="w", **_duty_pad)
        ttk.Label(duty_grid, text="｜", style="SmallDuty.TLabel").grid(row=0, column=2, sticky="w", padx=(2, 4), pady=0)
        ttk.Label(duty_grid, textvariable=self.duty_row1_vs_lbl_var, style="SmallDuty.TLabel", anchor="e").grid(row=0, column=3, sticky="e", **_duty_pad)
        ttk.Label(duty_grid, textvariable=self.duty_row1_vs_name_var, style="SmallDuty.TLabel", anchor="w").grid(row=0, column=4, sticky="w", **_duty_pad)
        ttk.Label(duty_grid, textvariable=self.duty_row2_prefix_var, style="SmallDuty.TLabel", anchor="e").grid(row=1, column=0, sticky="e", **_duty_pad)
        ttk.Label(duty_grid, textvariable=self.duty_row2_name_var, style="SmallDuty.TLabel", anchor="w").grid(row=1, column=1, sticky="w", **_duty_pad)
        ttk.Label(duty_grid, text="｜", style="SmallDuty.TLabel").grid(row=1, column=2, sticky="w", padx=(2, 4), pady=0)
        ttk.Label(duty_grid, textvariable=self.duty_row2_vs_lbl_var, style="SmallDuty.TLabel", anchor="e").grid(row=1, column=3, sticky="e", **_duty_pad)
        ttk.Label(duty_grid, textvariable=self.duty_row2_vs_name_var, style="SmallDuty.TLabel", anchor="w").grid(row=1, column=4, sticky="w", **_duty_pad)

        for text, url in web_buttons_row2:
            web_frame_row2.add(text, lambda u=url: self._launch_browser(u),
                               padx=2, pady=self._LINK_BTN_PADY)

    def _launch_scheduler_program(self):
        _show_launch_error(_pl_launch_helper_script(_pl.SCHEDULER))

    def _launch_autoclock_program(self):
        # [2026-08-02] 打卡程式在【沒有可用設定】時已改為不啟動(使用者定案:
        # 沒設定的電腦不用跑 autoclock)。這顆按鈕是「設定」那條路,所以一律帶
        # --configure-if-empty(見 `_pl.AUTOCLOCK.args`):有設定就進背景模式,
        # 沒有就開設定視窗。
        # ★不可在這裡自己判斷檔案在不在★ —— 檔案可能存在卻是 `[]`(使用者刪光最後
        #   一個帳號),那樣按鈕會啟動背景模式、autoclock 靜默結束,設定視窗再也
        #   叫不出來。「什麼算可用設定」只由 autoclock 判斷一次。
        _show_launch_error(_pl_launch_helper_script(_pl.AUTOCLOCK))

    def _launch_coordinate_detector_program(self):
        _show_launch_error(_pl_launch_helper_script(_pl.COORDINATE_DETECTOR))

    def _launch_consult_query_program(self):
        # 只啟動常駐托盤（不帶 --run-now），讓使用者由托盤選單或排程觸發；
        # 已啟動則靜默結束（不彈視窗）。需要立即執行可右鍵托盤「立即執行一次」。
        _show_launch_error(_pl_launch_helper_script(_pl.CONSULT_QUERY))

    def _create_other_programs_tab(self, tools_tab):
        
        # --- 定義樣式 (Styles) ---
        # [UI 美化] Big.TButton 縮小 padding，避免過於高大
        self.style.configure("Big.TButton",
                             font=("Microsoft JhengHei UI", 12, "bold"),
                             padding=(10, 6))
        try:
            self.style.map("Big.TButton",
                           background=[("active", "#E3F2FD"), ("pressed", "#BBDEFB")],
                           foreground=[("active", "#003F73"), ("!active", "#005A9C")])
        except Exception:
            pass
        self.style.configure("Reset.TButton", font=("Microsoft JhengHei UI", 8), foreground="black", padding=1)
        self.style.configure("Card.TLabelframe", padding=0, borderwidth=1, relief="solid")
        
        # =================================================================
        # --- 區塊 1: 常用程式捷徑 ---
        # =================================================================
        prog_frame = ttk.LabelFrame(tools_tab, text="常用程式捷徑")
        prog_frame.pack(fill='x', pady=(0, 10), anchor='n') 
        
        programs = [
            ("排班程式", self._launch_scheduler_program),
            ("打卡程式", self._launch_autoclock_program),
            ("偵測點座標", self._launch_coordinate_detector_program),
            ("會診查詢", self._launch_consult_query_program)
        ]

        for idx, (name, cmd) in enumerate(programs):
            prog_frame.columnconfigure(idx, weight=1)
            btn = ttk.Button(prog_frame, text=name, command=cmd, style="Big.TButton") 
            btn.grid(row=0, column=idx, padx=5, pady=5, sticky='ew')

        # =================================================================
        # --- 區塊 2: 縮網址工具 ---
        # =================================================================
        url_frame = ttk.LabelFrame(tools_tab, text="縮網址產生器")
        url_frame.pack(fill='x', pady=(0, 10), anchor='n') 
        
        input_frame = ttk.Frame(url_frame)
        input_frame.pack(fill='x', padx=10, pady=(5, 2)) 
        
        ttk.Label(input_frame, text="長網址:", font=("Microsoft JhengHei UI", 10)).pack(side='left', padx=(0, 5))
        self.url_input_var = tk.StringVar()
        self.url_entry = ttk.Entry(input_frame, textvariable=self.url_input_var, font=("Consolas", 11))
        self.url_entry.pack(side='left', fill='x', expand=True, padx=5)
        self.url_entry.bind('<Return>', lambda e: self._start_shorten_url()) 
        
        self.shorten_btn = ttk.Button(input_frame, text="縮網址", command=self._start_shorten_url)
        self.shorten_btn.pack(side='left', padx=5)
        
        result_frame = ttk.Frame(url_frame)
        result_frame.pack(fill='x', padx=10, pady=(0, 5))
        ttk.Label(result_frame, text="短網址:", font=("Microsoft JhengHei UI", 10, "bold"), foreground="#0055aa").pack(side='left', padx=(0, 5))
        self.url_output_var = tk.StringVar()
        self.url_output_entry = ttk.Entry(result_frame, textvariable=self.url_output_var, font=("Consolas", 12, "bold"), state='readonly')
        self.url_output_entry.pack(side='left', fill='x', expand=True, padx=5)
        self.url_status_label = ttk.Label(result_frame, text="就緒", foreground="gray")
        self.url_status_label.pack(side='left', padx=5)

        # =================================================================
        # --- 區塊 3: 目前門診動態 ---
        # =================================================================
        clinic_status_frame = ttk.LabelFrame(tools_tab, text="目前門診動態")
        clinic_status_frame.pack(fill='both', expand=True, pady=0, anchor='n')

        # ─── 浮動門診動態視窗:啟用開關 + 透明度(由「設定」分頁移來,就近放門診動態區) ───
        floating_frame = ttk.LabelFrame(clinic_status_frame, text="浮動門診動態視窗", padding=8)
        floating_frame.pack(fill='x', padx=5, pady=(4, 6))
        _op_row = ttk.Frame(floating_frame)
        _op_row.pack(fill='x')
        ttk.Checkbutton(
            _op_row,
            text="啟用（半透明置頂、點擊穿透小窗）",
            variable=self.clinic_widget_mode,
            onvalue="floating", offvalue="off",
            command=self._apply_clinic_widget_mode,
        ).pack(side='left', pady=2)
        ttk.Label(_op_row, text="透明度:").pack(side='left', padx=(16, 4))
        ttk.Scale(
            _op_row,
            from_=0.25,
            to=0.95,
            variable=self.floating_clinic_opacity,
            command=lambda v: self._set_floating_clinic_opacity(),
            orient="horizontal",
        ).pack(side='left', fill='x', expand=True)
        ttk.Label(
            floating_frame,
            text=("半透明可拖曳小窗、點擊穿透(點得到後方 HIS),顯示下方三診、"
                  "依電腦時間自動切早/午/晚。"),
            foreground="gray",
            style="Small.TLabel",
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        self._ensure_clinic_room_model_from_disk()

        status_container = ttk.Frame(clinic_status_frame)
        status_container.pack(fill='both', expand=True, padx=5, pady=(0, 5))

        self.clinic_timecode_combos = []

        self.clinic_ui_elements = []
        # 門診動態：說明／標題再小一號；統計數字與大燈號字級維持
        _cvf = max(11, self.f_sm + 4)
        _ccf = max(7, self.f_sm)
        _chdr_txt = max(9, self.f_sm + 1)
        _chdr_room_slot = max(10, self.f_sm + 2)
        _chdr_room_entry = max(11, self.f_sm + 3)
        _clinic_cap = ("Microsoft JhengHei UI", _ccf)
        _clinic_num = ("Arial", _cvf, "bold")
        _clinic_sep_h = max(36, _cvf * 2 + 8)
        _clinic_cap_fg = "#607D8B"
        _clinic_hdr = ("Microsoft JhengHei UI", _chdr_txt)
        _clinic_hdr_b = ("Microsoft JhengHei UI", _chdr_room_slot, "bold")
        _clinic_room_font = ("Arial", _chdr_room_entry, "bold")

        for i in range(CLINIC_ROOM_COUNT):
            status_container.columnconfigure(i, weight=1)
            shadow_frame = tk.Frame(status_container, bg="#E0E0E0")
            shadow_frame.grid(row=0, column=i, padx=5, pady=2, sticky="nsew")
            card_frame = tk.Frame(shadow_frame, bg="white")
            card_frame.pack(fill="both", expand=True, padx=1, pady=1)

            # --- 1. 標題列 ---
            header_frame = tk.Frame(card_frame, bg="#F5F5F5", height=30)
            header_frame.pack(fill='x', side='top')
            tk.Label(header_frame, text="診間", font=_clinic_hdr, bg="#F5F5F5", fg="#555").pack(side='left', padx=(10, 2), pady=2)
            entry = tk.Entry(header_frame, textvariable=self.clinic_room_vars[i], width=4, 
                             font=_clinic_room_font, justify='center',
                             bd=0, bg="#F5F5F5", fg="#005A9C")
            entry.pack(side='left', pady=2)
            entry.bind('<Return>', self.force_refresh_clinic_lights)
            entry.bind('<FocusOut>', self.force_refresh_clinic_lights)

            lbl_slot = tk.Label(
                header_frame,
                text="—",
                font=_clinic_hdr_b,
                bg="#F5F5F5",
                fg="#78909C",
            )
            lbl_slot.pack(side='left', padx=(4, 8), pady=2)

            _combo_fs = max(8, _chdr_txt - 1)
            tk.Label(header_frame, text="顯示時段", font=("Microsoft JhengHei UI", _combo_fs), bg="#F5F5F5", fg="#555").pack(side='left', padx=(0, 2), pady=2)
            tc_combo = ttk.Combobox(
                header_frame,
                state="readonly",
                width=14,
                font=("Microsoft JhengHei UI", _combo_fs),
                values=[lab for _, lab in CLINIC_DISPLAY_MODE_OPTIONS],
            )
            tc_combo.set(_clinic_display_mode_label(self.clinic_display_mode_vars[i].get()))
            tc_combo.pack(side='left', pady=2)
            self.clinic_timecode_combos.append(tc_combo)

            def _on_clinic_display_mode_change(idx, combo, event=None):
                key = _clinic_display_mode_from_label(combo.get())
                self.clinic_display_mode_vars[idx].set(key)
                self.force_refresh_clinic_lights()

            tc_combo.bind("<<ComboboxSelected>>", lambda e, idx=i, c=tc_combo: _on_clinic_display_mode_change(idx, c))

            lbl_doc_name = tk.Label(header_frame, text="", font=("Microsoft JhengHei UI", max(_chdr_room_slot + 1, 11), "bold"), bg="#F5F5F5", fg="#00796B")
            lbl_doc_name.pack(side='left', padx=(5, 5), pady=2)
            
            btn_reset = ttk.Button(header_frame, text="重製平均", style="Reset.TButton", 
                                   command=lambda idx=i: self.reset_clinic_stats(idx))
            btn_reset.pack(side='right', padx=5, pady=2)

            tk.Frame(card_frame, bg="#005A9C", height=2).pack(fill='x')

            # --- 2. 燈號顯示區 ---
            light_container = tk.Frame(card_frame, bg="white", pady=5)
            light_container.pack(fill='x')
            tk.Label(light_container, text="目前燈號", font=_clinic_cap, bg="white", fg=_clinic_cap_fg).pack(anchor="center")
            led_box = tk.Frame(light_container, bg="black", padx=15, pady=2)
            led_box.pack(pady=2, anchor="center")
            lbl_light = tk.Label(led_box, text="--", font=("Arial", 36, "bold"), fg="#FF3333", bg="black", width=3)
            lbl_light.pack()
            lbl_status = tk.Label(light_container, text="等待更新...", font=_clinic_cap, bg="white", fg=_clinic_cap_fg)
            lbl_status.pack(pady=(2, 0), anchor="center")

            # --- 3. 數據統計區：列0 即時四欄；列2 剩餘/歷史燈號/上一時段關診 ---
            stats_frame = tk.Frame(card_frame, bg="white", pady=4)
            stats_frame.pack(fill='x', padx=10, pady=(0, 6))

            for _c in (0, 2, 4, 6):
                stats_frame.columnconfigure(_c, weight=1)

            # 列0：即時四欄
            f_col1 = tk.Frame(stats_frame, bg="white"); f_col1.grid(row=0, column=0, sticky="nsew", padx=2)
            tk.Label(f_col1, text="掛號總數", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_total = tk.Label(f_col1, text="-", font=_clinic_num, bg="white", fg="#333333"); lbl_total.pack(anchor="center")
            tk.Frame(stats_frame, width=1, bg="#E0E0E0", height=_clinic_sep_h).grid(row=0, column=1, sticky="ns")

            f_col2 = tk.Frame(stats_frame, bg="white"); f_col2.grid(row=0, column=2, sticky="nsew", padx=2)
            tk.Label(f_col2, text="總完成數", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_comp_all = tk.Label(f_col2, text="-", font=_clinic_num, bg="white", fg="#1565C0"); lbl_comp_all.pack(anchor="center")
            tk.Frame(stats_frame, width=1, bg="#E0E0E0", height=_clinic_sep_h).grid(row=0, column=3, sticky="ns")

            f_col3 = tk.Frame(stats_frame, bg="white"); f_col3.grid(row=0, column=4, sticky="nsew", padx=2)
            tk.Label(f_col3, text="照光(跳號)完成", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_photo = tk.Label(f_col3, text="-", font=_clinic_num, bg="white", fg="#7B1FA2"); lbl_photo.pack(anchor="center")
            tk.Frame(stats_frame, width=1, bg="#E0E0E0", height=_clinic_sep_h).grid(row=0, column=5, sticky="ns")

            f_col4 = tk.Frame(stats_frame, bg="white"); f_col4.grid(row=0, column=6, sticky="nsew", padx=2)
            tk.Label(f_col4, text="候診(已報到)", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_waiting = tk.Label(f_col4, text="-", font=_clinic_num, bg="white", fg="#009688"); lbl_waiting.pack(anchor="center")

            tk.Frame(stats_frame, bg="#E0E0E0", height=1).grid(row=1, column=0, columnspan=7, sticky="ew", pady=6)

            # 列2：推估剩餘 | 歷史平均當前診號 | 上一時段關診時間
            t_est = tk.Frame(stats_frame, bg="white"); t_est.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=2)
            tk.Label(t_est, text="推估剩餘時間", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_est_remain = tk.Label(t_est, text="—", font=_clinic_num, bg="white", fg="#E65100"); lbl_est_remain.pack(anchor="center")
            tk.Frame(stats_frame, width=1, bg="#E0E0E0", height=_clinic_sep_h).grid(row=2, column=2, sticky="ns")

            t_hist = tk.Frame(stats_frame, bg="white"); t_hist.grid(row=2, column=3, columnspan=2, sticky="nsew", padx=2)
            tk.Label(t_hist, text="近月此刻平均診號", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_hist_light = tk.Label(t_hist, text="—", font=_clinic_num, bg="white", fg="#6A1B9A"); lbl_hist_light.pack(anchor="center")
            tk.Frame(stats_frame, width=1, bg="#E0E0E0", height=_clinic_sep_h).grid(row=2, column=5, sticky="ns")

            t_prev = tk.Frame(stats_frame, bg="white"); t_prev.grid(row=2, column=6, sticky="nsew", padx=2)
            tk.Label(t_prev, text="上一時段關診", font=_clinic_cap, bg="white", fg=_clinic_cap_fg, justify="center").pack(anchor="center", pady=(0, 2))
            lbl_prev_close = tk.Label(t_prev, text="—", font=_clinic_num, bg="white", fg="#5D4037"); lbl_prev_close.pack(anchor="center")

            # curr_avg: 背景計算用，不顯示於 UI
            lbl_curr_avg = tk.Label(card_frame, text="-", font=_clinic_num, bg="white", fg="#1976D2")
            # 故意不 pack/grid，保持不可見

            self.clinic_ui_elements.append({
                "light": lbl_light, "total": lbl_total, "waiting": lbl_waiting,
                "photo": lbl_photo, "comp_all": lbl_comp_all,
                "status": lbl_status, "card_bg": card_frame,
                "doc_name": lbl_doc_name,
                "slot_banner": lbl_slot,
                "curr_avg": lbl_curr_avg,
                "est_remain": lbl_est_remain,
                "hist_light": lbl_hist_light,
                "prev_sess_close": lbl_prev_close,
            })

        for idx in range(CLINIC_ROOM_COUNT):
            tc0 = resolve_clinic_reg64_time_code(self.clinic_display_mode_vars[idx].get())
            sb = self.clinic_ui_elements[idx]["slot_banner"]
            sb.config(text=reg64_slot_cn(tc0) or "—", fg=reg64_slot_label_color(tc0))

        self._prepaint_clinic_dynamic_state()

        if getattr(self, "_clinic_lights_poll_armed", False):
            self.root.after(80, self._clinic_tab_first_paint_refresh)
        else:
            self._start_clinic_lights_polling_once()

    def _reset_clinic_display_modes_to_auto(self):
        """跨越預設時段切換點時，將兩張卡的顯示時段重設為依電腦時間。"""
        if not hasattr(self, "clinic_display_mode_vars"):
            return
        for idx, var in enumerate(self.clinic_display_mode_vars):
            var.set("auto")
            if idx < len(getattr(self, "clinic_timecode_combos", [])):
                try:
                    self.clinic_timecode_combos[idx].set(_clinic_display_mode_label("auto"))
                except tk.TclError:
                    pass
        self.save_clinic_settings()

    def _update_reg64_public_cache(self, room_code, data):
        """門診動態成功抓取時更新，供總覽今日逾時列顯示掛號總數。"""
        dn = (data.get("doc_name") or "").strip()
        tc = str(data.get("reg64_time_code") or "")
        sn = _reg64_tc_to_session_cn(tc)
        tot = data.get("total")
        if not dn or not sn:
            return
        if not isinstance(tot, int) or tot < 0:
            return
        with self._reg64_cache_lock:
            self._reg64_public_snapshot[(dn, sn)] = {
                "total": tot,
                "room": str(room_code),
                "ts": time.time(),
            }
            self._reg64_last_good_total[(dn, sn)] = tot

    def _appointment_today_shows_dayoff(self, doc_name, session_cn):
        """主程式快取中，今日該醫師該診別是否明確為休診／停診。"""
        if not doc_name or not session_cn:
            return False
        today_d = date.today()
        doc_no = None
        for d in self.doctors_list:
            if d.get("name") == doc_name:
                doc_no = str(d.get("doc_no", ""))
                break
        for key in (doc_no, doc_name):
            if not key:
                continue
            bucket = self.all_doctors_data.get(key)
            if not bucket or not isinstance(bucket, dict) or "error" in bucket:
                continue
            items = bucket.get(today_d)
            if not items:
                continue
            for item in items:
                sn, _ext = AutomationApp._appt_item_session_ext(item)
                if sn != session_cn:
                    continue
                if isinstance(item, dict):
                    raw = item.get("count", "")
                    st = str(raw)
                else:
                    parts = item.split("|")
                    st = parts[0].split(":", 1)[-1].strip() if parts else ""
                if "休診" in st or "停診" in st:
                    return True
        return False

    def _refine_clinic_reg64_for_display(self, data, mode, now_dt, tc_effective):
        """網頁 (未開診) 未必是停診：手動選未到的時段→尚未開診；否則對照今日掛號快取是否休診。"""
        if not data.get("is_stopped"):
            return data
        out = dict(data)
        session_cn = _reg64_tc_to_session_cn(str(tc_effective))
        dn = (out.get("doc_name") or "").strip()
        real_tc = reg64_time_code_from_local_clock(now_dt)
        if _normalize_clinic_display_mode(mode) != "auto" and str(tc_effective) != str(real_tc):
            out["status"] = "尚未開診"
            out["true_schedule_dayoff"] = False
            return out
        if dn and session_cn and self._appointment_today_shows_dayoff(dn, session_cn):
            out["status"] = "本日停診"
            out["true_schedule_dayoff"] = True
        else:
            out["status"] = "尚未開診"
            out["true_schedule_dayoff"] = False
        return out

    def _ensure_clinic_room_model_from_disk(self):
        """建立門診動態用的診間／時段變數（不依賴小工具分頁 UI），供背景輪詢使用。"""
        if getattr(self, "clinic_room_vars", None):
            return
        saved_settings = self.load_clinic_settings()
        saved_rooms, _changed = normalize_clinic_rooms(saved_settings.get("rooms"))
        saved_modes = saved_settings.get("time_modes")
        if not isinstance(saved_modes, list):
            saved_modes = []
        while len(saved_modes) < CLINIC_ROOM_COUNT:
            saved_modes.append("auto")
        while len(saved_rooms) < CLINIC_ROOM_COUNT:
            saved_rooms.append("")
        self.clinic_room_vars = [
            tk.StringVar(value=saved_rooms[j])
            for j in range(CLINIC_ROOM_COUNT)
        ]
        self.clinic_display_mode_vars = [
            tk.StringVar(value=_normalize_clinic_display_mode(saved_modes[j]))
            for j in range(CLINIC_ROOM_COUNT)
        ]
        if not hasattr(self, "clinic_timecode_combos"):
            self.clinic_timecode_combos = []
        if not hasattr(self, "clinic_ui_elements"):
            self.clinic_ui_elements = []

    def _start_clinic_lights_polling_once(self):
        if getattr(self, "_shutting_down", False):
            return
        self._ensure_clinic_room_model_from_disk()
        if getattr(self, "_clinic_lights_poll_armed", False):
            return
        self._clinic_lights_poll_armed = True
        self._update_clinic_lights_loop()

    def _clinic_tab_first_paint_refresh(self):
        """小工具分頁首次建置後立刻拉一次資料，讓卡片有初值且不與背景排程打架。"""
        if getattr(self, "_shutting_down", False):
            return
        cid = getattr(self, "clinic_loop_id", None)
        if cid:
            try:
                self.root.after_cancel(cid)
            except Exception:
                pass
            self.clinic_loop_id = None
        self._update_clinic_lights_loop()

    def _reg64_total_for_calendar_cell(self, doc_name, session_name):
        """回傳 (掛號總數字串含「人」, tag)；無則 None。供今日逾時列優先顯示門診動態人數。"""
        if not doc_name:
            return None
        with self._reg64_cache_lock:
            snap = self._reg64_public_snapshot.get((doc_name, session_name))
            lastg = self._reg64_last_good_total.get((doc_name, session_name))
        now_ts = time.time()
        if snap and (now_ts - snap.get("ts", 0)) <= 3 * 3600:
            return f"{snap['total']}人", "session_past"
        if lastg is not None:
            return f"{lastg}人", "session_past"
        return None

    def _calendar_today_session_ended_text(self, doc_name, session_name):
        """今日該診別已過顯示時段：優先門診動態總掛號，否則最近一次成功人數，再否則「逾時」。"""
        pair = self._reg64_total_for_calendar_cell(doc_name, session_name)
        if pair:
            return pair[0]
        return "逾時"

# --- [新增] 抓取門診燈號與人數邏輯 ---
    # --- [新增] 抓取門診燈號與人數邏輯 ---
    def _reg64_get_html(self, target_url: str) -> str:
        """reg64.cgi 為公開讀取；同一院區主機共用退避，減少雙診間並行打爆連線。"""
        if not hasattr(self, "_reg64_last_cache_hit"):
            self._reg64_last_cache_hit = False
        if not hasattr(self, "_reg64_last_backoff_skip"):
            self._reg64_last_backoff_skip = False
        self._reg64_last_cache_hit = False
        self._reg64_last_backoff_skip = False
        ck = ("reg64_html", target_url)
        ttl_s = max(5, int(getattr(self, "_reg64_dynamic_ttl_seconds", REG64_MICRO_CACHE_SECONDS)))
        hit = _cache_get(ck, ttl_s, evict_expired=False)
        if hit is not None:
            self._reg64_last_cache_hit = True
            return hit
        ok, remain = _source_backoff_allow(REG64_CMUH_BACKOFF_KEY)
        if not ok:
            stale = _cache_get(ck, REG64_STALE_CACHE_SECONDS, evict_expired=False)
            if stale is not None:
                logging.debug(f"[BACKOFF] reg64 use stale cache, remaining={remain:.1f}s")
                self._reg64_last_backoff_skip = True
                return stale
            raise requests.exceptions.Timeout(f"reg64 backoff active ({remain:.1f}s)")
        verify = not _is_internal(target_url)
        s = _get_thread_local_reg64_session()
        try:
            response = s.get(target_url, timeout=CLINIC_REG64_HTTP_TIMEOUT, verify=verify)
            response.raise_for_status()
            response.encoding = "big5"
            text = response.text
            _cache_set(ck, text)
            _source_backoff_success(REG64_CMUH_BACKOFF_KEY)
            return text
        except requests.exceptions.RequestException:
            delay, cnt = _source_backoff_fail(
                REG64_CMUH_BACKOFF_KEY,
                REG64_BACKOFF_BASE_SECONDS,
                REG64_BACKOFF_MAX_SECONDS,
            )
            logging.warning(f"[BACKOFF] reg64 fail {target_url}, fail={cnt}, delay={delay:.1f}s")
            stale = _cache_get(ck, REG64_STALE_CACHE_SECONDS, evict_expired=False)
            if stale is not None:
                logging.debug("[BACKOFF] reg64 request failed; using stale cache")
                self._reg64_last_backoff_skip = True
                return stale
            raise

    def fetch_clinic_light_status(self, room_code, time_code=None):
        if time_code is None:
            time_code = reg64_time_code_from_local_clock()
        try:
            target_url = f"https://appointment.cmuh.org.tw/cgi-bin/reg64.cgi?CliRoom={room_code}&TimeCode={time_code}"

            try:
                page_html = self._reg64_get_html(target_url)
            except requests.exceptions.Timeout:
                return {"light": "休", "total": "-", "waiting": "-", "completed": 0, "status": "連線逾時", "doc_name": "", "waiting_set": set(), "completed_set": set(), "reg64_time_code": time_code}
            except Exception:
                return {"light": "--", "total": "-", "waiting": "-", "completed": 0, "status": "連線錯誤", "doc_name": "", "waiting_set": set(), "completed_set": set(), "reg64_time_code": time_code}

            soup = BeautifulSoup(page_html, 'lxml')

            doc_name = ""
            page_text = soup.get_text()
            match = _RE_CLINIC_DOCTOR.search(page_text)  # [O16]
            if match: doc_name = match.group(1).strip()

            if "查無此診間的資料" in page_html:
                return {"light": "休", "total": "-", "waiting": "-", "completed": 0, "status": "休診", "doc_name": doc_name, "waiting_set": set(), "completed_set": set(), "reg64_time_code": time_code}

            # 已關診：常見為「診間目前燈號：99 (已關診)」或全形括號
            is_closed = bool(
                _RE_CLINIC_CLOSE_LINE.search(page_text)  # [O16]
                or _RE_CLINIC_CLOSED.search(page_text)
            )
            is_stopped = "(未開診)" in page_text
            
            close_time_str = ""
            if is_closed:
                time_match = _RE_CLINIC_END_TIME.search(page_text)  # [O16]
                if time_match:
                    raw_time = time_match.group(1) 
                    close_time_str = f"{raw_time[:2]}:{raw_time[2:]}" if len(raw_time) == 4 else raw_time

            light_num = "0"
            match_light = _RE_CLINIC_LIGHT_NUM.search(page_text)  # [O16]
            if match_light:
                light_num = match_light.group(1)
            if is_closed and light_num == "0":
                m2 = re.search(r"診間目前燈號\s*[：:]\s*(\d+)", page_text.replace("\u3000", " "))
                if m2:
                    light_num = m2.group(1)
            
            table = soup.find('table', attrs={'bgcolor': '#fffff0'})
            # [2026-07-26 審查] 這個選擇器是寫死的 bgcolor。若網站改版,table 會是 None →
            # 下面 total/waiting/completed 全部維持 0,而回傳的 status 仍是「更新成功」
            # → 畫面顯示「現場 0 人等待」,醫師看到的是一個【空診間】,而不是「讀取失敗」。
            # 【刻意不改行為、只留證據】:我不知道這個頁面在「今天真的還沒有病人」時
            # 會不會渲染這張表 —— 若不會,把「表格不存在」當成改版就會在最需要顯示的時刻
            # 誤報,那正是 2026-07-16 打卡 portal 撤回過的錯誤(見 punch_status 註解)。
            # 先讓實機日誌累積:等看到「有燈號錨點、卻沒有表格」的實際案例與當下情境,
            # 才有依據決定要不要升級成錯誤狀態。節流成每個診間每天一次,不洗版。
            if table is None:
                _log_reg64_table_missing_once(room_code, bool(match_light),
                                              is_closed, is_stopped)
            total_count = 0 
            waiting_count = 0
            completed_count = 0 
            
            waiting_set = set()   
            completed_set = set() 

            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        status_text = cells[1].get_text(strip=True)
                        if "目前看診情形" in status_text: continue 
                        
                        try:
                            pt_num = int(cells[0].get_text(strip=True))
                        except Exception:
                            pt_num = -1

                        bg_color = cells[1].get('bgcolor', '').upper()
                        
                        is_completed = (bg_color == '#FFBBBB' or "完成" in status_text)
                        is_reserved = (bg_color == '#FFDDDD' or "保留" in status_text)
                        is_checked_in = ("已報到" in status_text)

                        total_count += 1
                        
                        if is_completed:
                            completed_count += 1
                            if pt_num != -1: completed_set.add(pt_num)
                        else:
                            if is_checked_in or is_reserved:
                                waiting_count += 1
                                if pt_num != -1: waiting_set.add(pt_num)
            
            return {
                "light": light_num, 
                "total": total_count, 
                "waiting": waiting_count, 
                "completed": completed_count,
                "waiting_set": waiting_set,      
                "completed_set": completed_set, 
                "status": "更新成功", 
                "doc_name": doc_name,
                "is_closed": is_closed,
                "is_stopped": is_stopped,
                "close_time": close_time_str,
                "reg64_time_code": time_code,
            }

        except Exception as e:
            logging.error(f"Fetch light error: {e}")
            return {"light": "--", "total": "-", "waiting": "-", "completed": 0, "status": "解析錯誤", "doc_name": "", "waiting_set": set(), "completed_set": set(), "reg64_time_code": time_code}

# --- [新增] 門診燈號更新迴圈 ---
    def _update_clinic_lights_loop(self):
        """reg64 診間燈號輪詢的【駕駛座】：本體丟例外也不可以讓迴圈死掉。

        ★[2026-08-10 穩定性] 這是自我重排的 after 迴圈★
        本體有近 600 行、重排在最後一行 —— 任何一個例外（Tcl 在關閉瞬間、
        設定檔壞掉、tracker 資料異常）都會讓「做事 → 重排」走不到重排，
        整條 reg64 管線（燈號/浮動視窗/現場人數）**永久凍結**，而且在
        pythonw 下完全無聲。所以：本體放 `_body`，例外時記 log（有節流，
        別以每小時 720 條灌爆輪替）並以固定 5 秒重排，迴圈永遠活著。

        ★不會重複排程★ 本體內部的重排全部都是「排完立刻 return」的
        early-return；會走到這裡 except 的，必然還沒排過這一輪。
        """
        try:
            self._update_clinic_lights_loop_body()
        except Exception:
            if getattr(self, "_shutting_down", False):
                return
            _CLINIC_LOOP_THROTTLE.log("主程式(_update_clinic_lights_loop)",
                                      *sys.exc_info())
            try:
                self.clinic_loop_id = self.root.after(
                    5_000, self._update_clinic_lights_loop)
            except Exception:  # noqa: BLE001  root 已死 → 程式本身在收了
                logging.debug("診間燈號迴圈重排失敗", exc_info=True)

    def _update_clinic_lights_loop_body(self):
        if getattr(self, "_shutting_down", False):
            return
        if not hasattr(self, 'clinic_trackers'):
            self.clinic_trackers = {}
        if not hasattr(self, '_clinic_dynamic_refresh_seconds'):
            self._clinic_dynamic_refresh_seconds = CLINIC_LIGHT_REFRESH_SECONDS

        now_gate = datetime.now()
        # [2026-07-13 使用者] 「半夜也監測」設定已移除；固定在 00:00–07:00 暫停 reg64（門診進度/現場
        # 人數），此時段不刷新。止掛提醒(reg52 掛號數)另有排程、全天候，不受此閘影響。
        if _reg64_clinic_quiet_hours(now_gate):
            nxt = _reg64_next_allowed_fetch_time(now_gate)
            delay_ms = max(int((nxt - datetime.now()).total_seconds() * 1000), 5_000)
            self.clinic_loop_id = self.root.after(delay_ms, self._update_clinic_lights_loop)
            return
        if getattr(self, "_clinic_lights_worker_running", False):
            logging.info("診間燈號上一輪仍在執行，延後下一次輪詢")
            self.clinic_loop_id = self.root.after(5_000, self._update_clinic_lights_loop)
            return

        rooms_to_check = []
        for i in range(CLINIC_ROOM_COUNT):
            code = self.clinic_room_vars[i].get().strip()
            mode = (
                self.clinic_display_mode_vars[i].get()
                if hasattr(self, "clinic_display_mode_vars") and i < len(self.clinic_display_mode_vars)
                else "auto"
            )
            rooms_to_check.append((code, mode))

        def run_update(rooms):
            source_timing = {"cache_hit_html": 0, "cache_hit_parse": 0, "cache_hit_reg64": 0, "backoff_skip": 0}
            abnormal_rooms = []
            current_timestamp = time.time()
            now = datetime.now()
            tc_auto = reg64_time_code_from_local_clock(now)
            prev_seg = getattr(self, "_clinic_reg64_auto_segment", None)
            reg64_segment_just_changed = prev_seg is not None and tc_auto != prev_seg
            if reg64_segment_just_changed:
                self.root.after(0, self._reset_clinic_display_modes_to_auto)
            self._clinic_reg64_auto_segment = tc_auto

            specs = []
            seen_spec_keys = set()
            duplicate_specs = set()
            overrun_rooms = []      # [(診間, 此刻的時段)] —— 見下方額外輪詢
            for i, (room_code, configured_mode) in enumerate(rooms):
                if not room_code:
                    continue
                mode = configured_mode
                if reg64_segment_just_changed:
                    mode = "auto"
                tc_effective = resolve_clinic_reg64_time_code(mode, now)
                # [2026-06-19] 早診拖班:時段雖已前進,但前一節今天看過診且尚未關診 → 繼續輪前一節
                # (同一診間同時只有一節在看診 → 不增加負載),直到它真的關診才前進。
                tc_requested = tc_effective
                tc_effective = self._overrun_effective_tc(room_code, tc_effective)
                # ★[2026-09-02 使用者] 被拉回更早那一節的診間,目前這一節也要看得到★
                #   拉回之後這一格就只輪那一節,該診間【此刻】那一節於是永遠沒人查
                #   (101 晚上看不到;102 若下午也在拖,連 102 晚上都整個消失)。
                #   記下來,主迴圈跑完之後多輪一次,結果只多一張浮動卡。
                if str(tc_effective) != str(tc_requested):
                    overrun_rooms.append((room_code, str(tc_requested)))
                spec_key = (str(room_code), str(tc_effective))
                if spec_key in seen_spec_keys:
                    duplicate_specs.add(spec_key)
                    continue
                seen_spec_keys.add(spec_key)
                specs.append((i, room_code, mode, tc_effective))

            duplicate_specs_key = tuple(sorted(duplicate_specs))
            if duplicate_specs_key != getattr(self, "_clinic_duplicate_rooms_notice", ()):
                self._clinic_duplicate_rooms_notice = duplicate_specs_key
                if duplicate_specs_key:
                    dup_text = ", ".join(f"{room}/{tc}" for room, tc in duplicate_specs_key)
                    logging.warning(f"診間輪詢略過重複設定: {dup_text}")

            def _fetch_reg64_pack(spec):
                i, room_code, mode, tc_effective = spec
                data = self.fetch_clinic_light_status(room_code, time_code=tc_effective)
                cache_hit = bool(getattr(self, "_reg64_last_cache_hit", False))
                backoff_skip = bool(getattr(self, "_reg64_last_backoff_skip", False))
                return i, room_code, mode, tc_effective, data, cache_hit, backoff_skip

            # 序向抓取：尖峰時並行 reg64 易觸發院方限制與連線錯誤
            packed_rows = []
            for si, spec in enumerate(specs):
                if si > 0:
                    time.sleep(0.4)
                packed_rows.append(_fetch_reg64_pack(spec))

            # [2026-06-22] 先逐診間記錄「本輪 reg64 是否可達」:可達 = 非 backoff 用舊快取
            # (stale fallback 代表 reg64 正在失敗)且非錯誤/逾時(TTL 內 cache 命中算可達,代表近
            # TTL 內連得到)。必須在下方處理迴圈用 root.after 排任何「錯誤診間是否隱藏」之前就把
            # 【所有診間】這輪的可達狀態設好 —— 否則 UI 執行緒可能搶在 worker 設好前就跑隱藏判斷
            # (race),連不上的診間排在前面時會讀到上一輪殘留而誤判。每輪逐診間覆寫;冷啟動 + 全網
            # 斷線時沒有任何診間可達(連舊快取都沒有 → 不是 cache 命中、會走 backoff/錯誤)→ 全 False。
            for _pk in packed_rows:
                _room_pk = str(_pk[1])
                _st = (_pk[4] or {}).get("status", "") if _pk[4] else ""
                _bs_pk = _pk[6]
                self._reg64_room_reachable[_room_pk] = (
                    not _bs_pk and "錯誤" not in _st and "逾時" not in _st)

            for pack in packed_rows:
                i, room_code, mode, tc_effective, data, cache_hit, backoff_skip = pack
                if cache_hit:
                    source_timing["cache_hit_reg64"] += 1
                if backoff_skip:
                    source_timing["backoff_skip"] += 1
                curr_session_i = reg64_slot_cn(tc_effective) or "晚上"

                tracker_key = f"{room_code}/{tc_effective}"
                status_check = data.get('status', '')
                if "錯誤" in status_check or "逾時" in status_check:
                    cached_state = self._get_clinic_dynamic_state(
                        room_code,
                        tc_effective,
                        session_cn=curr_session_i,
                    )
                    if cached_state:
                        tracker = self._restore_clinic_tracker_from_state(
                            cached_state,
                            curr_session_i,
                            current_timestamp,
                        )
                        with self._tracker_lock:
                            self.clinic_trackers.setdefault(tracker_key, tracker)
                        cached_result = dict(cached_state.get("last_result") or {})
                        cached_result.setdefault("doc_name", tracker.get("doc_name", ""))
                        cached_result.setdefault("reg64_time_code", str(tc_effective))
                        cached_result.setdefault("light", "--")
                        cached_result.setdefault("total", "-")
                        cached_result.setdefault("waiting", "-")
                        cached_result.setdefault("completed", 0)
                        # [2026-07-26 外審] 這條退避/斷線回退路徑同樣是快取,要標記。
                        cached_result["from_cache"] = True
                        display = cached_state.get("last_display") or {}

                        def update_cached_ui(
                            index=i,
                            result=cached_result,
                            track=tracker,
                            display_cache=display,
                        ):
                            # [2026-06-19] 先呼叫(最前面會擷取浮動快取、自身有 els 防護),
                            # 再 guard 後面額外 widget → 沒開過門診分頁也能餵浮動視窗。
                            self.update_single_clinic_ui(index, result, track, display_cache.get("curr_avg", "-"))
                            if index >= len(getattr(self, "clinic_ui_elements", ())):
                                return
                            ui = self.clinic_ui_elements[index]
                            self._smart_widget_config(ui["comp_all"], text=str(result.get("completed", 0)))
                            self._smart_widget_config(ui["est_remain"], text=display_cache.get("est_remain", "—"), fg="#E65100")
                            self._smart_widget_config(ui["hist_light"], text=display_cache.get("hist_light", "—"))
                            self._smart_widget_config(ui["prev_sess_close"], text=display_cache.get("prev_close", "—"))
                            self._smart_widget_config(ui["status"], text="保留上次快取，等待連線恢復", fg="#607D8B")

                        self.root.after(0, update_cached_ui)
                        source_timing["backoff_skip"] += 1
                        continue
                    abnormal_rooms.append(tracker_key)
                    logging.warning(f"[{room_code}] 資料抓取異常 ({status_check})，跳過本次計算以保護狀態。")
                    self.root.after(0, lambda idx=i, res=data: self.update_single_clinic_ui_error(idx, res))
                    continue

                # 新鮮成功時間戳已在上方 packed_rows 預掃時設好(在排任何隱藏判斷之前,避免 race)。
                data = self._refine_clinic_reg64_for_display(data, mode, now, tc_effective)
                self._update_reg64_public_cache(room_code, data)

                current_session_avg_str = "-"
                estimated_remain_str = "-"
                
                # [核心修正] 強制鎖定 tracker 狀態讀寫，解決 Race Condition
                with self._tracker_lock:
                    if tracker_key not in self.clinic_trackers:
                        cached_state = self._get_clinic_dynamic_state(
                            room_code,
                            tc_effective,
                            doc_name=data.get("doc_name"),
                            session_cn=curr_session_i,
                        )
                        if cached_state:
                            self.clinic_trackers[tracker_key] = self._restore_clinic_tracker_from_state(
                                cached_state,
                                curr_session_i,
                                current_timestamp,
                            )
                        else:
                            self.clinic_trackers[tracker_key] = new_clinic_tracker(
                                curr_session_i,
                                current_timestamp,
                            )
                    
                    tracker = self.clinic_trackers[tracker_key]
                    
                    try:
                        curr_doc = data.get('doc_name', '')
                        
                        is_doctor_changed = (curr_doc and tracker['doc_name'] and curr_doc != tracker['doc_name'])
                        is_session_changed = (tracker['session_period'] != curr_session_i)
                        # [2026-06-22] 跨日重置:記憶體 tracker 沒有日期概念,連續執行跨午夜時昨天的
                        # actual_closing_dt/had_any_activity 會殘留 → 今天早上誤判「已關診」。日期一變就清。
                        today_str = now.strftime("%Y/%m/%d")
                        is_new_day = tracker.get('date') != today_str

                        if is_doctor_changed or is_session_changed or is_new_day:
                            logging.info(f"[{room_code}] 偵測到換診/換時段/跨日，重置所有統計數據。")
                            tracker['last_completed_set'] = set()
                            tracker['last_waiting_set'] = set()
                            tracker['durations'] = []
                            tracker['waiting_durations'] = []
                            tracker['is_saved'] = False
                            tracker['last_valid_completion_time'] = current_timestamp
                            tracker['actual_closing_dt'] = None
                            tracker['first_valid_skipped'] = False
                            tracker['phototherapy_count'] = 0
                            tracker['patient_checkin_times'] = {}
                            tracker['is_first_run'] = True
                            tracker['session_period'] = curr_session_i
                            tracker['had_any_activity'] = False
                            tracker['is_ended'] = False
                            tracker['stable_since_ts'] = None
                            tracker['last_monitor_pair'] = None
                            # [2026-06-26 Codex] 換診/跨日重置要清 last_activity_ts,否則新診次的第一輪
                            # (is_first_run)因新加的 guard 不會覆寫它 → 會繼承上一節「過關診時間後的活動
                            # 時戳」而誤判拖班用 60 分門檻。
                            tracker['last_activity_ts'] = None
                        tracker['date'] = today_str

                        tracker['doc_name'] = curr_doc

                        # [2026-06-22] 早晨殘留盤面防呆 —— 必須在任何 tracker 統計被本輪 data 污染【之前】做:
                        # reg64 盤面在今天該時段開診前,可能還停留在上一個看診日同時段(已關診)。盤面說已關診,
                        # 但「今天稍早尚無活動(had_any_activity,跨日 reset 已清 False)+ 還沒到該時段正常關診
                        # 時間」→ 八成是殘留盤面 → 視為尚未開診,把顯示用 data 蓋成 pending;這樣後續 completed_set/
                        # first-run/關診偵測都看 pending,不會把昨天的看診號吃進今天 tracker、也不誤判已關診。
                        # had_any_activity 用「本輪尚未更新前」的值(就在下面幾行才會被本輪 completed/waiting 更新)。
                        if is_residual_stale_closed(
                                data.get('is_closed', False),
                                bool(data.get('is_stopped')) and bool(data.get('true_schedule_dayoff')),
                                tracker.get('had_any_activity'),
                                now < _session_boundary_datetime(curr_session_i, now)):
                            logging.info(
                                "[%s] 早晨殘留盤面(已關診但今天尚無活動、未到關診時間)→ 視為尚未開診",
                                room_code)
                            tracker['actual_closing_dt'] = None
                            data['is_closed'] = False
                            data['is_stopped'] = True
                            data['status'] = "尚未開診"
                            data['light'] = "--"
                            data['total'] = "-"
                            data['waiting'] = "-"
                            data['completed'] = 0
                            data['waiting_set'] = set()
                            data['completed_set'] = set()

                        current_completed_set = data.get('completed_set', set())
                        current_waiting_set = data.get('waiting_set', set())

                        waiting_count_ui = _clinic_int_count(data.get('waiting'), 0)
                        completed_count_ui = _clinic_int_count(data.get('completed'), 0)
                        if completed_count_ui > 0 or waiting_count_ui > 0:
                            tracker['had_any_activity'] = True

                        # [2026-05-22] 記 last_activity_ts — completed/waiting set 有變化才更新。
                        # [2026-06-26 Codex] 第一次觀測(is_first_run)只是建立基準、不算「進展」—— 否則
                        # 重啟/快取 miss 後遇到「其實早就停了」的診,會把初次快照(空集合→非空)誤當成
                        # boundary 後的進展,讓拖班 plateau 門檻誤用 60 分。基準不更新時戳,第二輪起真的有變才記。
                        if (not tracker['is_first_run']
                                and (current_completed_set != tracker.get('last_completed_set', set())
                                     or current_waiting_set != tracker.get('last_waiting_set', set()))):
                            tracker['last_activity_ts'] = current_timestamp

                        if tracker['is_first_run']:
                            tracker['last_completed_set'] = current_completed_set
                            tracker['last_waiting_set'] = current_waiting_set
                            for pt_num in current_waiting_set:
                                tracker['patient_checkin_times'][pt_num] = current_timestamp
                            tracker['is_first_run'] = False
                        
                        else:
                            new_arrivals = current_waiting_set - tracker['last_waiting_set']
                            for pt_num in new_arrivals:
                                if pt_num not in tracker['patient_checkin_times']:
                                    tracker['patient_checkin_times'][pt_num] = current_timestamp

                            newly_completed = current_completed_set - tracker['last_completed_set']
                            # [2026-07-27 review] 同一輪可能有多位病人一起完成,間隔要整批
                            # 平分(原本只有第一位拿到完整間隔、其餘記 0)。抽成純函式便於測試。
                            has_valid_completion = apply_newly_completed(
                                tracker, newly_completed, current_timestamp)

                            tracker['last_completed_set'] = current_completed_set
                            tracker['last_waiting_set'] = current_waiting_set

                            real_avg_min = 0.0
                            if tracker['durations']:
                                total_sec = sum(tracker['durations'])
                                count = len(tracker['durations'])
                                real_avg_min = (total_sec / count) / 60.0
                                current_session_avg_str = f"{real_avg_min:.1f}"
                            
                            if real_avg_min > 0 and waiting_count_ui > 0:
                                est_min = real_avg_min * waiting_count_ui
                                if est_min > 120: estimated_remain_str = f"{est_min/60:.1f}時"
                                else: estimated_remain_str = f"{est_min:.0f}分"
                            elif waiting_count_ui == 0:
                                estimated_remain_str = "0分"

                            stz = data.get('status', '')
                            lv = data.get('light', '')
                            skip_plateau = (
                                "休診" in stz
                                or "停診" in stz
                                or lv == "休"
                                or stz == "尚未開診"
                                or data.get("is_closed")
                            )

                            # 殘留盤面已在本輪稍早(任何 tracker 污染前)蓋成 pending(見上方 is_residual_stale_closed),
                            # 故此處 is_closed_page 已是 False、不會誤判已關診。
                            is_closed_page = data.get('is_closed', False)
                            is_stopped_page = bool(data.get('is_stopped')) and bool(data.get('true_schedule_dayoff'))
                            is_ended = False
                            boundary = _session_boundary_datetime(curr_session_i, now)

                            # [2026-06-22] 自我修復:盤面【現在】不是已關診/停診、且還沒到該時段正常關診時間
                            # (plateau 偵測本就只在過 boundary 後才跑)→ 此時段不可能已關診。主動清掉先前殘留/誤設
                            # 的 actual_closing_dt。不論殘留怎麼來的(跨日殘留/還原舊狀態/瞬時誤判),只要盤面現在
                            # 在看診、又還沒到關診時間,下一輪就清掉 → 解掉「明明在看診卻一直顯示已關診」
                            # (實機:101 早診 09:51 顯示已關診12:00)。盤面真的顯示已關診時不在此清(交下方處理)。
                            if (not is_closed_page and not is_stopped_page and now < boundary
                                    and tracker.get('actual_closing_dt') is not None):
                                logging.info("[%s] 盤面非關診且未到關診時間 → 清除殘留已關診標記", room_code)
                                tracker['actual_closing_dt'] = None

                            if is_closed_page or is_stopped_page:
                                is_ended = True
                                if tracker['actual_closing_dt'] is None:
                                    ct = (data.get('close_time') or '').strip()
                                    parsed_dt = None
                                    if ct:
                                        try:
                                            if ":" in ct:
                                                hp, mp = ct.split(":", 1)
                                                hh, mm = int(hp), int(mp[:2])
                                            else:
                                                ctn = _RE_DIGITS_ONLY.sub("", ct)  # [O16]
                                                if len(ctn) >= 4:
                                                    hh, mm = int(ctn[:2]), int(ctn[2:4])
                                                else:
                                                    raise ValueError()
                                            parsed_dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
                                        except Exception:
                                            parsed_dt = None
                                    # [2026-05-22 修] 用 last_activity_ts 取代網頁抓的應診時間結束。
                                    # 網頁 close_time 抓的是「應診時間：1700~2100」的 2100，
                                    # 是預定關診時間 (= 排班結束)，不是醫師實際關診時刻。
                                    # 若 tracker 有記到最後活動時間 (last completed/waiting 變化)，
                                    # 那更貼近真實關診時刻 (= 最後一位病人完成 ± 數秒)。
                                    activity_ts = tracker.get('last_activity_ts')
                                    if activity_ts:
                                        try:
                                            activity_dt = datetime.fromtimestamp(activity_ts)
                                            # 用兩者中較早的 (真實關診 < 排班結束 是常態)
                                            if parsed_dt and activity_dt < parsed_dt:
                                                logging.info(
                                                    "[close_time] 採用 last_activity_ts=%s (網頁 close_time=%s 較晚)",
                                                    activity_dt.strftime("%H:%M"),
                                                    parsed_dt.strftime("%H:%M"))
                                                parsed_dt = activity_dt
                                            elif not parsed_dt:
                                                parsed_dt = activity_dt
                                        except Exception:
                                            logging.debug("last_activity_ts 轉換失敗", exc_info=True)
                                    # 僅在能解析到關診時刻時記錄；否則維持 None，UI 顯示「已關診」不附時間
                                    tracker['actual_closing_dt'] = parsed_dt
                            elif not skip_plateau and tracker.get('had_any_activity'):
                                if now >= boundary:
                                    pair = (completed_count_ui, waiting_count_ui)
                                    if tracker.get('last_monitor_pair') != pair:
                                        # 進展有變(還在看診/拖班過了關診時間又動)→ 重置 plateau 計時,
                                        # 並清掉先前殘留的關診標記(明明還在動,不算已關診)。
                                        tracker['last_monitor_pair'] = pair
                                        tracker['stable_since_ts'] = current_timestamp
                                        tracker['actual_closing_dt'] = None
                                    else:
                                        ss = tracker.get('stable_since_ts')
                                        if ss is None:
                                            tracker['stable_since_ts'] = current_timestamp
                                            ss = current_timestamp
                                        # [2026-06-26] 確認拖班 = 最後一次看診進展(last_activity_ts)發生在「過關診
                                        # 時間之後」→ plateau 門檻拉長 30→60 分,避免把還在看的久病人/空檔誤判關診而
                                        # 從浮窗消失。在關診時間前就停的診(last_activity_ts < boundary)維持 30 分。
                                        # 用絕對時戳判定 → 自動不受跨日/跨節漏判或殘留影響(前一節/前一天的活動時戳
                                        # 必早於本節 boundary);也涵蓋「在 boundary 前後之間才進展」的邊界 case(Codex)。
                                        last_act = tracker.get('last_activity_ts')
                                        overran = (last_act is not None
                                                   and last_act >= boundary.timestamp())
                                        plateau_sec = (CLINIC_CLOSE_PLATEAU_SECONDS_OVERRUN
                                                       if overran else CLINIC_CLOSE_PLATEAU_SECONDS)
                                        if current_timestamp - ss >= plateau_sec:
                                            if tracker['actual_closing_dt'] is None:
                                                tracker['actual_closing_dt'] = datetime.fromtimestamp(ss)
                                            is_ended = True
                                else:
                                    tracker['stable_since_ts'] = None
                                    tracker['last_monitor_pair'] = None
                            if skip_plateau:
                                tracker['stable_since_ts'] = None
                                tracker['last_monitor_pair'] = None

                            # [2026-06-19] 持久化關診狀態供早診拖班(overrun)判定:actual_closing_dt 在
                            # 「網頁已關診但解析不到關診時刻」時會維持 None,故另存 is_ended 旗標。
                            tracker['is_ended'] = bool(is_ended)

                            should_save = False
                            if has_valid_completion and not is_ended: should_save = True 
                            if is_ended and not tracker['is_saved']: should_save = True

                            close_time_save = ""
                            if tracker.get('actual_closing_dt'):
                                close_time_save = tracker['actual_closing_dt'].strftime("%H:%M")
                            elif is_closed_page and (data.get('close_time') or '').strip():
                                close_time_save = (data.get('close_time') or '').strip()

                            save_durations = list(tracker['durations'])
                            traw = data.get('total')
                            total_reg_save = _clinic_int_count(traw, -1)
                            if total_reg_save < 0:
                                total_reg_save = None

                            want_metrics = bool(save_durations) and completed_count_ui > 0
                            want_closing = bool(is_ended and close_time_save)
                            if should_save and tracker['doc_name'] and (want_metrics or want_closing):
                                stat_submitted = self._submit_clinic_session_stat(
                                    room_code,
                                    tracker['doc_name'],
                                    completed_count_ui,
                                    save_durations,
                                    close_time_save,
                                    curr_session_i,
                                    total_reg_save,
                                    int(tracker.get('phototherapy_count', 0)),
                                )
                                if is_ended and stat_submitted:
                                    tracker['is_saved'] = True
                                
                    except Exception as e: 
                        logging.error(f"Tracking error for {room_code}: {e}", exc_info=True)

                    all_time_avg_str = self._calculate_all_time_avg(tracker['doc_name'], tracker['durations'])
                    track_copy = tracker.copy()

                # [新增] 若本診次尚無計時樣本，以歷史平均作為推估剩餘的備援
                if estimated_remain_str == "-":
                    _wc_fb = _clinic_int_count(data.get('waiting'), 0)
                    if _wc_fb == 0:
                        estimated_remain_str = "0分"
                    elif all_time_avg_str and all_time_avg_str not in ("-", ""):
                        try:
                            _ha_fb = float(all_time_avg_str)
                            if _ha_fb > 0:
                                _em_fb = _ha_fb * _wc_fb
                                if _em_fb > 120:
                                    estimated_remain_str = f"~{_em_fb/60:.1f}時"
                                else:
                                    estimated_remain_str = f"~{int(_em_fb)}分"
                        except (ValueError, TypeError):
                            pass

                sess_for_avg = reg64_slot_cn(data.get('reg64_time_code', '')) or "晚上"
                prev_sess_close_str = self._get_prev_session_closing_clock(
                    room_code, track_copy.get('doc_name'), sess_for_avg
                )
                _doc_for_hist = track_copy.get('doc_name', '')
                _light_val_raw = data.get('light', '')
                _is_active = (
                    _light_val_raw not in ('--', '休', '', '0')
                    and not data.get('is_closed')
                    and 'status' in data
                    and "休診" not in data.get('status', '')
                    and "停診" not in data.get('status', '')
                )
                if _is_active and _doc_for_hist and _light_val_raw:
                    try:
                        int(_light_val_raw)
                        self._save_clinic_light_sample(room_code, _doc_for_hist, sess_for_avg, _light_val_raw, now)
                    except (ValueError, TypeError):
                        pass
                hist_light_str = self._get_hist_avg_light(room_code, _doc_for_hist, sess_for_avg, now)

                self._persist_clinic_dynamic_state(
                    room_code,
                    tc_effective,
                    track_copy,
                    data,
                    current_session_avg_str,
                    estimated_remain_str,
                    hist_light_str,
                    prev_sess_close_str,
                )

                def update_ui(
                    index=i,
                    result=data,
                    c_avg=current_session_avg_str,
                    est=estimated_remain_str,
                    track=track_copy,
                    psc=prev_sess_close_str,
                    hl=hist_light_str,
                ):
                    # [2026-06-19] 先呼叫(它最前面會擷取浮動門診快取,且自身有 els 防護)
                    # → 即使使用者沒開過門診分頁(clinic_ui_elements 空)也能餵浮動視窗;
                    # 再 guard 後面只在有 UI 時才跑的額外 widget。
                    self.update_single_clinic_ui(index, result, track, c_avg)
                    if index >= len(getattr(self, "clinic_ui_elements", ())):
                        return
                    ui = self.clinic_ui_elements[index]

                    self._smart_widget_config(ui['comp_all'], text=str(result.get('completed', 0)))
                    self._smart_widget_config(ui['prev_sess_close'], text=psc)
                    self._smart_widget_config(ui['hist_light'], text=hl)
                    est_disp = est if est and est != "-" else "—"
                    self._smart_widget_config(ui['est_remain'], text=est_disp, fg="#E65100")

                    status_txt = result.get('status', '')
                    light_val = result.get('light', '')

                    if "休診" in status_txt or light_val == "休" or status_txt == "本日停診":
                        self._smart_widget_config(ui['total'], text="-")
                        self._smart_widget_config(ui['comp_all'], text="-")
                        self._smart_widget_config(ui['waiting'], text="-")
                        self._smart_widget_config(ui['photo'], text="-")
                        self._smart_widget_config(ui['curr_avg'], text="-")
                        self._smart_widget_config(ui['est_remain'], text="—")
                        self._smart_widget_config(ui['hist_light'], text="—")
                        self._smart_widget_config(ui['prev_sess_close'], text="—")

                self.root.after(0, update_ui)

            # ★[2026-09-02 使用者;外審第 1 輪 P2-1] 拖班診間「目前這一節」的額外查詢★
            #   ★必須排在主結果【處理並派送】完之後★,不是只排在抓取之後 ——
            #   我第一版放在 `packed_rows` 抓完、處理迴圈之前,於是一次慢的
            #   額外請求(最壞是 10 秒 HTTP 逾時 + 0.4 秒間隔)會讓★已經抓回來的
            #   五格主資料整整晚那麼久才上畫面★,正好違反我自己寫的
            #   「主資料優先、附加價值不可拖慢正事」。
            self._poll_overrun_current_sessions(overrun_rooms)

            # 門診動態快取更新後一併重繪總覽／未來週次月曆（逾時列、reg64 人數），與 _schedule_refresh 節流一致
            def _after_clinic_fetch_schedule_calendar():
                if getattr(self, "_shutting_down", False):
                    return
                if not hasattr(self, "summary_calendar_widgets"):
                    return
                try:
                    self._schedule_refresh()
                except Exception:
                    logging.debug("月曆重繪排程失敗（門診動態後）", exc_info=True)

            self.root.after(0, _after_clinic_fetch_schedule_calendar)
            # [2026-06-22] 07:00–00:00 一律 45-75 秒隨機輪詢(隨機避免固定節拍打爆院方限制)。
            # [MN-03/舊註解訂正] 舊註解稱「00:00–07:00 由 reg64_clinic_quiet_hours 暫停」——僅在
            # 使用者【關閉半夜監測】時才暫停(見上方 gate);預設半夜監測開啟時 00-07 仍會走到這裡。
            # 半夜監測開啟時 00-07 點放慢輪詢(多機夜間負載禮貌;白天不變)。本段在 bg_executor
            # worker 執行,用 datetime.now() 取時(勿讀 tk 變數);間隔邏輯抽成純函式以便測試。
            _now_hour = datetime.now().hour
            self._clinic_dynamic_refresh_seconds = _clinic_refresh_seconds(_now_hour)
            self._reg64_dynamic_ttl_seconds = _reg64_micro_ttl_seconds(_now_hour)
            if source_timing.get("backoff_skip", 0) > 0 or abnormal_rooms:
                now_ts = time.time()
                last_ts = float(getattr(self, "_reg64_abnormal_log_ts", 0.0))
                log_interval = 300.0 if source_timing.get("backoff_skip", 0) > 0 and not abnormal_rooms else 120.0
                if now_ts - last_ts >= log_interval:
                    self._reg64_abnormal_log_ts = now_ts
                    logging.warning(
                        f"[SOURCE_TIMING][reg64] {source_timing}, abnormal_rooms={abnormal_rooms}"
                    )

        def guarded_run_update(rooms):
            try:
                run_update(rooms)
            except Exception:
                # [MN-05] run_update 例外原本被丟進 future、done_callback 只認
                # RejectedExecutionError → 靜默吞掉、除錯全盲。這裡先記下再吞
                # (下一輪已在主緒排程,監測不中斷;僅需可見的錯誤軌跡)。
                logging.exception("診間燈號輪詢例外")
            finally:
                self._clinic_lights_worker_running = False

        def _handle_clinic_submit_rejected(fut):
            if fut.cancelled():
                rejected = True
            else:
                try:
                    rejected = isinstance(fut.exception(), RejectedExecutionError)
                except Exception:
                    rejected = False
            if rejected:
                logging.warning("診間燈號背景工作未啟動：背景佇列已滿")
                self._clinic_lights_worker_running = False

        # [核心修正] 投遞至執行緒池
        self._clinic_lights_worker_running = True
        clinic_future = self.bg_executor.submit(guarded_run_update, rooms_to_check)
        clinic_future.add_done_callback(_handle_clinic_submit_rejected)
        
        seconds = getattr(self, '_clinic_dynamic_refresh_seconds', 60)
        if seconds < 45:   # [2026-06-22] 下限 60→45,讓早上起跑窗的 45-75 秒不被夾回 60
            seconds = 45
        next_refresh_ms = seconds * 1000
        self.clinic_loop_id = self.root.after(next_refresh_ms, self._update_clinic_lights_loop)

    # [新增] 用於錯誤時的 UI 更新函式，只更新狀態文字，不影響數值
    def update_single_clinic_ui_error(self, index, result):
        # [2026-06-22 user 選「積極」] 浮動視窗:reg64 連線逾時/錯誤(無今日明確訊號)的診間,
        # 要同時滿足兩個條件才視為「今天真的沒這個診」(例 102)並隱藏,避免誤藏其實有診的診間:
        #   (1) 連續錯誤達門檻 FLOATING_ERROR_HIDE_STREAK(給暫時性瞬斷幾輪緩衝);且
        #   (2) 同一時間【其他診間連得上、正在顯示有診】(_floating_network_seems_up)→ 佐證
        #       reg64/網路是通的,那這一診持續連不上多半是它本來就沒診;全網斷線/冷啟動時
        #       沒有任何診間有資料 → 不隱藏(連線錯誤本身不是「沒診」的證據)。
        # 達標才以 error 旗標餵浮動視窗 → should_show_room 隱藏無醫師的錯誤診間;否則維持
        # pending 顯示。成功/有快取那輪會在 _capture_floating_status 把連續計數歸零。
        try:
            room = (self.clinic_room_vars[index].get().strip()
                    if index < len(self.clinic_room_vars) else "")
            if room:
                streak = self._floating_error_streak.get(room, 0) + 1
                self._floating_error_streak[room] = streak
                if (streak >= FLOATING_ERROR_HIDE_STREAK
                        and self._floating_network_seems_up(room)):
                    self._capture_floating_status(index, result, {})
        except Exception:
            logging.debug("[浮動門診] 錯誤狀態擷取失敗", exc_info=True)
        els = getattr(self, "clinic_ui_elements", None)
        if not els or index >= len(els):
            return
        ui = els[index]
        status_txt = result.get('status', '連線異常')
        self._smart_widget_config(ui['status'], text=status_txt, fg="red")
        self._smart_widget_config(ui['light'], text="--", fg="gray")
        tc_raw = result.get("reg64_time_code", "")
        cn = reg64_slot_cn(tc_raw)
        if "slot_banner" in ui:
            self._smart_widget_config(
                ui["slot_banner"],
                text=cn or "—",
                fg=reg64_slot_label_color(tc_raw),
            )
        if cn:
            self._smart_widget_config(ui['doc_name'], text="", fg="#00796B")
        for k in ("prev_sess_close", "est_remain", "hist_light"):
            if k in ui:
                self._smart_widget_config(ui[k], text="—")

    # [新增] 獨立的 UI 更新函數，方便在「停止查詢」時也能呼叫
    def update_single_clinic_ui(self, index, result, tracker, c_avg="-"):
        # [2026-06-19] 浮動門診動態:在最前面就擷取(不依賴門診分頁是否已建好 UI)。
        # 之前掛在函式尾端,但若使用者沒開過門診分頁,clinic_ui_elements 為空 → 下面
        # 提早 return → 浮動視窗永遠拿不到資料而顯示 "?"。改放最前面、與 UI 無關。
        try:
            self._capture_floating_status(index, result, tracker)
        except Exception:
            pass
        els = getattr(self, "clinic_ui_elements", None)
        if not els or index >= len(els):
            return
        ui = els[index]

        # 醫師姓名（早午晚已顯示於診間代號後方）
        doc_name = result.get('doc_name') or tracker.get('doc_name', '')
        slot_cn = reg64_slot_cn(result.get("reg64_time_code", ""))
        doc_line = doc_name or (f"（{slot_cn}）" if slot_cn else "")
        self._smart_widget_config(ui['doc_name'], text=doc_line, fg="#00796B")

        if "slot_banner" in ui:
            self._smart_widget_config(
                ui["slot_banner"],
                text=slot_cn or "—",
                fg=reg64_slot_label_color(result.get("reg64_time_code", "")),
            )

        # [修正] season_avg 由呼叫端 update_ui 計算後傳入並更新，這裡跳過避免雙重計算
        # (update_ui closure 在 L2814 設定 ui['season_avg'])
        
        # 目前平均（預估剩餘由 update_ui 寫入 est_remain）
        self._smart_widget_config(ui['curr_avg'], text=c_avg)
        self._smart_widget_config(ui['photo'], text=str(tracker.get('phototherapy_count', 0)))

        # 燈號
        light_val = result.get('light', '--')
        if light_val == "0" or light_val == "--":
            self._smart_widget_config(ui['light'], text="--", fg="#FF3333")
        else:
            self._smart_widget_config(ui['light'], text=light_val, fg="#FF0000")

        # 狀態與背景
        status_txt = result.get('status', '')
        
        if tracker.get('actual_closing_dt'):
            # 已關診且程式有記錄到關診時刻時才附時間
            t_str = tracker['actual_closing_dt'].strftime("%H:%M")
            self._smart_widget_config(ui['status'], text=f"已關診 ({t_str})", fg="#D32F2F")
            self._smart_widget_config(ui['card_bg'], bg="#F0F0F0")
            self._smart_widget_config(ui['total'], text=str(result.get('total', '-')))
            self._smart_widget_config(ui['waiting'], text=str(result.get('waiting', '-')))
        elif result.get("is_closed"):
            # 網頁已關診（如燈號 99 (已關診)）但無解析到關診時刻：只顯示「已關診」
            self._smart_widget_config(ui['status'], text="已關診", fg="#D32F2F")
            self._smart_widget_config(ui['card_bg'], bg="#F0F0F0")
            self._smart_widget_config(ui['total'], text=str(result.get('total', '-')))
            self._smart_widget_config(ui['waiting'], text=str(result.get('waiting', '-')))
        elif "休診" in status_txt:
            self._smart_widget_config(ui['status'], text="本日/時段休診", fg="#78909C")
            self._smart_widget_config(ui['card_bg'], bg="#ECEFF1")
            self._smart_widget_config(ui['doc_name'], fg="#90A4AE")
        elif "尚未開診" in status_txt:
            self._smart_widget_config(ui['status'], text="尚未開診", fg="#1565C0")
            self._smart_widget_config(ui['card_bg'], bg="#F5F9FF")
        elif "本日停診" in status_txt or (result.get('is_stopped') and result.get('true_schedule_dayoff')):
            self._smart_widget_config(ui['status'], text="本日停診", fg="#78909C")
            self._smart_widget_config(ui['card_bg'], bg="#ECEFF1")
            self._smart_widget_config(ui['doc_name'], fg="#90A4AE")
        elif result.get("from_cache") or "快取" in status_txt:
            # [2026-07-26 審查 ★把舊資料講成即時★] 從磁碟狀態還原的路徑(開窗/切分頁時)
            # 會把 status 設成「上次快取」,但這裡原本沒有對應分支 → 掉進下面的
            # 「正常看診中」→ 顯示【綠色的「更新於 <現在時刻>」】。
            # 那份候診人數可能是幾小時前、甚至上一個時段留下的,醫師卻會據此判斷
            # 要不要現在過去診間。顯示層必須說出程式確知的事:這是快取、不是即時。
            # (顏色與另一條快取路徑「保留上次快取,等待連線恢復」一致。)
            self._smart_widget_config(ui['card_bg'], bg="#FAFAFA")
            self._smart_widget_config(ui['status'], text="上次快取(非即時)", fg="#607D8B")
            self._smart_widget_config(ui['total'], text=str(result.get('total', '-')))
            self._smart_widget_config(ui['waiting'], text=str(result.get('waiting', '-')))
        else:
            # 正常看診中
            self._smart_widget_config(ui['card_bg'], bg="white")
            self._smart_widget_config(ui['status'], text=f"更新於 {datetime.now().strftime('%H:%M')}", fg="green")
            self._smart_widget_config(ui['total'], text=str(result.get('total', '-')))
            self._smart_widget_config(ui['waiting'], text=str(result.get('waiting', '-')))

    # ─── 浮動門診動態小視窗 ────────────────────────────────────────────
    @staticmethod
    def _normalize_widget_mode(mode):
        """門診動態顯示方式正規化:只認 off / floating。
        [2026-06-19] 邊緣常駐條(appbar)已移除(保留空間會與強制近全螢幕的醫囑系統衝突)
        → 舊設定 "appbar" 一律遷移為 "floating"。"""
        m = str(mode).strip().lower() if mode is not None else "off"
        if m == "appbar":
            return "floating"
        return m if m in ("off", "floating") else "off"

    def _load_floating_clinic_settings(self):
        defaults = {"mode": "off", "opacity": 0.85, "geometry": ""}
        try:
            cfg = load_json_dict(
                get_conf_path('floating_clinic_settings.json'), dict(defaults))
        except Exception:
            logging.debug("[浮動門診] 讀取設定失敗", exc_info=True)
            cfg = dict(defaults)
        # 欄位型別正規化:設定檔可能被手改成壞值(opacity=null/字串),__init__ 會直接
        # float() → 不正規化會在建構期就炸掉整個程式。clamp_opacity 對壞值回 0.85。
        from cmuh_common.floating_clinic import clamp_opacity
        cfg["opacity"] = clamp_opacity(cfg.get("opacity"))
        # 顯示方式:相容舊版只有 "enabled" 布林的設定檔 → 推導 mode;舊 "appbar" → "floating"。
        _mode = cfg.get("mode")
        if _mode in ("off", "floating", "appbar"):
            _mode = self._normalize_widget_mode(_mode)   # appbar 一律遷移為 floating
        else:
            _mode = "floating" if bool(cfg.get("enabled", False)) else "off"
        cfg["mode"] = _mode
        if not isinstance(cfg.get("geometry"), str):
            cfg["geometry"] = ""
        return cfg

    def _save_floating_clinic_settings(self):
        try:
            cfg = {
                "mode": self._normalize_widget_mode(self.clinic_widget_mode.get()),
                "opacity": round(float(self.floating_clinic_opacity.get()), 2),
                "geometry": self._floating_clinic_settings.get("geometry", ""),
            }
            self._floating_clinic_settings = cfg
            _atomic_write_json(get_conf_path('floating_clinic_settings.json'), cfg)
        except Exception:
            logging.debug("[浮動門診] 儲存設定失敗", exc_info=True)

    def _on_floating_clinic_geometry(self, geometry):
        # 視窗關閉/銷毀時回呼;先存起來,下次 save 時寫檔
        self._floating_clinic_settings["geometry"] = geometry

    def _on_floating_clinic_user_closed(self):
        # 使用者按了視窗右上角 X → 顯示方式改 off、存檔、銷毀視窗
        try:
            self.clinic_widget_mode.set("off")
        except Exception:
            pass
        self._save_floating_clinic_settings()
        self._close_floating_clinic()

    def _open_floating_clinic(self):
        if getattr(self, "_shutting_down", False):
            return  # 結束中不可再開窗(延後排程的回呼若在清理後觸發)
        if getattr(self, "floating_clinic_win", None) is not None:
            try:
                if self.floating_clinic_win.exists():
                    return
            except Exception:
                pass
        try:
            from cmuh_common import floating_clinic
            self.floating_clinic_win = floating_clinic.ClinicFloatingWindow(
                self.root,
                opacity=float(self.floating_clinic_opacity.get()),
                geometry=self._floating_clinic_settings.get("geometry", ""),
                on_close=self._on_floating_clinic_user_closed,
                on_geometry_change=self._on_floating_clinic_geometry,
            )
            self._floating_clinic_tick()
        except Exception:
            logging.debug("[浮動門診] 開啟視窗失敗", exc_info=True)
            self.floating_clinic_win = None

    def _close_floating_clinic(self):
        if getattr(self, "floating_clinic_tick_id", None):
            try:
                self.root.after_cancel(self.floating_clinic_tick_id)
            except Exception:
                pass
            self.floating_clinic_tick_id = None
        if getattr(self, "floating_clinic_win", None):
            try:
                self.floating_clinic_win.destroy()
            except Exception:
                pass
            self.floating_clinic_win = None

    def _floating_clinic_tick(self):
        if getattr(self, "_shutting_down", False):
            return
        win = getattr(self, "floating_clinic_win", None)
        try:
            if not win or not win.exists():
                return
        except Exception:
            return
        try:
            # [2026-06-19] 直接顯示輪詢到的「正在看診中的時段」(含早診拖班,見
            # _collect_widget_room_status / _overrun_effective_tc);已關診的診間會被隱藏。
            win.update_rooms(self._collect_widget_room_status())
            win.lift_to_top()
        except Exception:
            logging.debug("[浮動門診] tick 更新失敗", exc_info=True)
        finally:
            # 永遠重新排程,讓暫時性錯誤不會殺掉整個迴圈
            try:
                if not getattr(self, "_shutting_down", False) and win and win.exists():
                    self.floating_clinic_tick_id = self.root.after(
                        15000, self._floating_clinic_tick)
            except Exception:
                pass

    def _request_floating_clinic_toggle(self):
        """Keyboard callback: enqueue only; never touch Tk from its worker thread."""
        if not getattr(self, '_shutting_down', False):
            put_ui_message(self.ui_queue, UiToggleFloatingClinicMessage())

    def _toggle_floating_clinic(self):
        """Toggle the same setting used by the checkbox and window close button."""
        if getattr(self, '_shutting_down', False):
            return
        mode = self._normalize_widget_mode(self.clinic_widget_mode.get())
        self.clinic_widget_mode.set("off" if mode == "floating" else "floating")
        self._apply_clinic_widget_mode()

    def _apply_clinic_widget_mode(self):
        """依目前選的顯示方式(off/floating)開關浮動視窗。"""
        if getattr(self, "_shutting_down", False):
            return  # 結束中:延後排程的此回呼若在 _cleanup_for_exit 後才觸發,不可再開窗
        mode = self._normalize_widget_mode(self.clinic_widget_mode.get())
        try:
            if mode == "floating":
                self._open_floating_clinic()
            else:  # off
                self._close_floating_clinic()
        except Exception:
            logging.debug("[門診小工具] 切換顯示方式失敗", exc_info=True)
        self._save_floating_clinic_settings()

    def _create_leisure_tab(self, parent):
        """「休閒模式」分頁:寵物模式開關 + 小遊戲(內容在 cmuh_common/leisure_tab.py)。"""
        from cmuh_common.leisure_tab import build_leisure_tab
        build_leisure_tab(
            parent,
            pet_var=self.desk_pet_enabled,
            on_pet_toggle=self._apply_desk_pet,
            pet_available=getattr(self, "desk_pet", None) is not None,
            open_minesweeper=self._open_minesweeper,
        )

    def _open_minesweeper(self):
        """開踩地雷視窗;已經開著就叫到前面。紀錄存在 settings/minesweeper_stats.json。"""
        if getattr(self, "_shutting_down", False):
            return
        win = getattr(self, "_minesweeper_win", None)
        if win is not None and win.exists():
            win.lift()
            return
        try:
            from cmuh_common.minesweeper.ui import MinesweeperWindow
            self._minesweeper_win = MinesweeperWindow(
                self.root, stats_path=get_conf_path('minesweeper_stats.json'))
        except Exception:
            logging.warning("[踩地雷] 開啟失敗(不影響其他功能)", exc_info=True)
            self._minesweeper_win = None

    def _apply_desk_pet(self):
        """依「寵物模式」勾選框開關桌面寵物(設定存在 settings/desk_pet_state.json)。"""
        if getattr(self, "_shutting_down", False):
            return
        pet = getattr(self, "desk_pet", None)
        if pet is None:
            return
        try:
            pet.set_enabled(bool(self.desk_pet_enabled.get()))
        except Exception:
            logging.warning("[桌面寵物] 切換失敗(不影響其他功能)", exc_info=True)

    def _set_floating_clinic_opacity(self, *args):
        try:
            win = getattr(self, "floating_clinic_win", None)
            if win and win.exists():
                win.set_opacity(float(self.floating_clinic_opacity.get()))
            self._save_floating_clinic_settings()
        except Exception:
            logging.debug("[門診小工具] 調整透明度失敗", exc_info=True)

    def _overrun_effective_tc(self, room_code, tc):
        """早診/午診拖班的有效輪詢時段:讀「所有更早時段」tracker 狀態(最早→最晚),委派純函式
        overrun_effective_time_code 判定(見其 docstring)。純讀 tracker、不增加負載。

        關診以 is_ended 旗標為準(網頁已關診但解析不到關診時刻時 actual_closing_dt 仍為 None,
        故不能只看 actual_closing_dt,否則會卡住一直拖)。"""
        try:
            tc_i = int(tc)
        except (TypeError, ValueError):
            return tc
        if tc_i <= 1:
            return tc   # 早上(1)沒有更早時段可拖,免讀 tracker
        # 先讀 in-memory tracker(最即時)。鎖內只讀、不呼叫別的鎖(避免巢狀)。
        in_mem = {}
        try:
            with self._tracker_lock:
                for s in range(1, tc_i):   # 最早 → 最晚
                    t = self.clinic_trackers.get(f"{room_code}/{s}")
                    if t is not None:
                        in_mem[s] = (
                            bool(t.get('had_any_activity')),
                            bool(t.get('is_ended') or t.get('actual_closing_dt')))
        except Exception:
            return tc
        # [2026-06-26 user] in-memory 沒有的早時段 → 從持久化狀態(clinic_dynamic_state.json)補。
        # 下午【重啟】程式時,早上的 tracker 還沒在本次行程建起來(本行程只會輪詢目前時段)→ 少了這層
        # 補償就讀不到「早診今天看過診且還沒關」→ overrun 判定不到 → 早診拖班直接被隱藏(使用者實機)。
        # cache 載入時已用日期過濾(只今日),故不會誤用昨日;讀不到 → (False, False)。
        earlier = []
        for s in range(1, tc_i):
            if s in in_mem:
                had, closed = in_mem[s]
            else:
                had, closed = self._persisted_session_overrun_state(room_code, s)
            earlier.append((s, had, closed))
        return overrun_effective_time_code(tc, earlier)

    def _persisted_session_overrun_state(self, room_code, s):
        """讀持久化門診動態狀態裡某早時段的 (had_activity, closed),供 overrun 在【重啟後早上 tracker
        還沒建】時判定早診是否還在拖。cache 只含今日;讀不到/壞值 → (False, False)。純讀、取自己的鎖。"""
        try:
            key = clinic_dynamic_state_key(room_code, s)
            with self._clinic_dynamic_state_lock:
                st = self._clinic_dynamic_state_cache.get(key)
            if not isinstance(st, dict):
                return (False, False)
            # [FC-02] 只信「今日」的持久化狀態。cache 只在 load 時整批以日期過濾、且只在 persist 時
            # prune_states_for_today;若程式【跨午夜連續執行】,早診昨天的 state(had_activity 但當時
            # 崩潰沒落 is_ended)會殘留在 cache 裡 → 今日誤判早診仍在拖班、把昨天早診當「還在看」。
            # 與權威讀取器 _get_clinic_dynamic_state → state_matches 的日期守門(clinic_state.py:105)
            # 一致:state.date != 今日 → 視同無早診狀態,回 (False, False)。
            if st.get("date") != clinic_dynamic_today_str():
                return (False, False)
            return (bool(st.get('had_any_activity')),
                    bool(st.get('is_ended') or st.get('actual_closing_dt')))
        except Exception:
            return (False, False)

    def _collect_widget_room_status(self):
        """收集要餵給浮動視窗的各診間狀態:直接顯示輪詢到的「正在看診中的時段」
        (含早診拖班 → 持續顯示早診直到關診)。已關診的診間由 should_show_room 隱藏。"""
        from cmuh_common import floating_clinic
        rooms = []
        seen = set()      # (診間, 時段) —— 同一格診間設兩次時不要畫出兩張一樣的卡
        extras = dict(getattr(self, "_floating_extra_status_by_room", {}) or {})
        for i in range(CLINIC_ROOM_COUNT):
            try:
                code = self.clinic_room_vars[i].get().strip()
            except Exception:
                continue
            if not code:
                continue
            rs = self._floating_status_by_room.get(code)
            if rs is None:
                rs = floating_clinic.RoomStatus(room=code, light="")  # 還沒輪到 → pending
            key = (str(rs.room), str(rs.slot or ""))
            if key not in seen:
                seen.add(key)
                rooms.append(rs)
            # ★[2026-09-02 使用者] 拖班診間【目前這一節】緊接在它自己後面★
            #   (例:101 下午拖班 → 「101 下午」之後接一張「101 晚上」)。
            #   它不佔五格中的任何一格,所以 102/105 都不會被擠掉。
            ex = extras.get(code)
            if ex is not None:
                ex_key = (str(ex.room), str(ex.slot or ""))
                if ex_key not in seen:
                    seen.add(ex_key)
                    rooms.append(ex)
        return rooms

    def _floating_network_seems_up(self, exclude_room):
        """是否有【其他】診間本輪 reg64 可達(見 _update_clinic_lights_loop 預掃 _reg64_room_reachable:
        非 backoff stale fallback、非錯誤/逾時)→ 佐證 reg64/網路正常,那這一診持續連不上多半是它
        今天真的沒診。冷啟動 + 全網斷線時所有診間都不可達(連舊快取都沒得命中)→ 回 False → 不把
        連不上的診間誤藏。
        [關鍵] 判定用『可達』(會排除 backoff stale fallback)而非『畫面上還顯示著』:斷線時其他診間
        雖仍顯示舊快取,但它們本輪是 backoff stale → 不算可達(Codex 第 3 輪指出的盲點)。"""
        exclude = str(exclude_room)
        # [FC-03 audit 2026-07-12] 讀端快照:bg worker 會寫此 dict,主緒直接迭代可能 dict-changed-size。
        for code, reachable in list(self._reg64_room_reachable.items()):
            if code != exclude and reachable:
                return True
        return False

    def _capture_floating_status(self, index, result, tracker):
        # [2026-06-19] 無論浮動視窗開沒開都快取(成本極小:只是組一個 dataclass),
        # 這樣使用者一打開視窗就有最新資料,不會卡在前一輪 60-90 秒的 "?"。以診間號為 key。
        try:
            room = (self.clinic_room_vars[index].get().strip()
                    if index < len(self.clinic_room_vars) else "")
            if not room:
                return
            rs = self._build_floating_status(room, result, tracker,
                                             reset_error_streak=True)
            if rs is not None:
                self._floating_status_by_room[room] = rs
        except Exception:
            logging.debug("[浮動門診] 擷取狀態失敗", exc_info=True)

    def _build_floating_status(self, room, result, tracker,
                               *, reset_error_streak: bool = False):
        """把一次 reg64 結果組成浮動視窗要的 `RoomStatus`。組不出來回 None。

        ★[2026-09-02] 抽出來的理由★:拖班時要多輪一次「該診間目前這一節」,
        那一筆★沒有表格列、也沒有 tracker★(見 `_poll_overrun_current_sessions`),
        所以不能沿用「用 slot index 反查診間號」的舊入口。組裝邏輯只有一份。
        """
        try:
            room = str(room or "").strip()
            if not room:
                return None
            slot = reg64_slot_cn(result.get("reg64_time_code", "")) or ""
            doctor = result.get("doc_name") or tracker.get("doc_name", "")
            status_txt = result.get("status", "") or ""
            error = ("錯誤" in status_txt) or ("逾時" in status_txt)
            stopped = (bool(result.get("is_stopped"))
                       or ("尚未開診" in status_txt) or ("休診" in status_txt))
            closed = bool(result.get("is_closed")) or bool(tracker.get("actual_closing_dt"))
            try:
                waiting = int(result.get("waiting"))
            except (TypeError, ValueError):
                waiting = None
            light = str(result.get("light", "") or "")
            # 這一輪有成功/有快取(非 error)→ 連續錯誤計數歸零:有診的診間遇到暫時性瞬斷後
            # 恢復,就不會被先前累積的錯誤次數誤判成「沒診」而隱藏。
            # ★[外審第 1 輪 P2-2] 只有【主路徑】可以歸零★
            #   那個計數是【以診間為單位】的,而拖班時同一個診間有兩筆查詢
            #   (被釘住的那一節 + 此刻這一節)。額外那一筆若也歸零,就會變成:
            #   主路徑那一節每輪錯一次 → 計數加到 1 → 額外那一筆成功 → 歸零 →
            #   ★永遠到不了隱藏門檻★,一張過期/無效的卡就這樣一直留在畫面上。
            #   額外那一筆的連線健康不代表被釘住那一節的健康。
            if not error and reset_error_streak:
                self._floating_error_streak[room] = 0
            from cmuh_common import floating_clinic
            return floating_clinic.RoomStatus(
                room=room,
                slot=slot,
                doctor=doctor,
                light=light,
                waiting=waiting,
                closed=closed,
                stopped=stopped,
                error=error,
                fetched=True,  # 已從 reg64 查到資料 → 浮動視窗才會依「有無醫師」決定隱藏
                # ★[2026-08-09 #22] 這一筆是不是上次的快取★
                #   主表格早就用同一個旗標顯示「已載入上次快取，等待更新」
                #   (line 11752),浮窗卻把快取畫得跟即時的一模一樣。
                stale=bool(result.get("from_cache")),
            )
        except Exception:
            logging.debug("[浮動門診] 組裝狀態失敗", exc_info=True)
            return None

    def _poll_overrun_current_sessions(self, overrun_rooms):
        """★[2026-09-02 使用者] 拖班時,該診間【目前這一節】也要看得到★

        `_overrun_effective_tc()` 會把一個「更早時段今天看過診、還沒判定關診」
        的診間整格拉回那一節 —— 於是它★目前這一節永遠不會被輪詢★:
          * 101 下午還沒看完 → 101 那格顯示下午,101 晚上看不到;
          * 102 若下午也有診而沒被判定關診 → 102 那格也被拉回下午,
            下午沒東西 → 卡片被隱藏 → ★完全看不到 102 診晚上★(使用者實機)。

        使用者定案(2026-09-02):★兩節都要★。做法是為拖班的診間多輪一次目前
        這一節,結果只餵浮動視窗(多一張卡),★不佔表格的五格、不寫 tracker★:
          * 不佔格 → 不會把 105 之類的診間擠掉(使用者原本提議「從後方取代」,
            而不佔格比取代更好:誰都不必被犧牲);
          * 不寫 tracker → 關診偵測的狀態機只由主路徑那一節維護,
            不會被這筆額外查詢污染(卡片自己的 `closed` 直接讀 reg64 的結果)。
        成本:每個拖班中的診間每輪多一次 reg64(實務上同時只有一兩間在拖)。
        `overrun_rooms`: [(room_code, tc_now)]。絕不拋例外。
        """
        extras = {}
        for room_code, tc_now in (overrun_rooms or ()):
            try:
                time.sleep(0.4)          # 與主路徑同樣的序向間隔,別打爆院方
                data = self.fetch_clinic_light_status(room_code,
                                                      time_code=tc_now)
                rs = self._build_floating_status(room_code, data or {}, {})
                if rs is not None:
                    extras[str(room_code)] = rs
            except Exception:
                logging.debug("[浮動門診] 拖班診間目前時段查詢失敗:%s",
                              room_code, exc_info=True)
        # ★整批換掉★:不再拖班的診間,它的額外卡要跟著消失(留著就是一張
        #   永遠不會更新的殭屍卡)。這一輪查不到的也不留舊值。
        self._floating_extra_status_by_room = extras

    def _get_last_closing_time(self, doc_name, weekday_int, session_str):
        with self._history_lock:
            rows = list(self.history_cache)
        return _history_last_closing_time(
            rows, doc_name, weekday_int, session_str, _canonical_clinic_session_str)

    def _get_prev_session_closing_clock(self, room_code, doc_name, curr_session_cn):
        """今日、同診間、同醫師之「上一時段」關診時間 (HH:MM)。"""
        curr_c = _canonical_clinic_session_str(curr_session_cn)
        prev_s = _canonical_clinic_session_str(_prev_session_cn(curr_c))
        today_s = date.today().strftime("%Y/%m/%d")
        with self._history_lock:
            rows = list(self.history_cache)
        return _history_prev_session_closing_clock(
            rows, room_code, doc_name, prev_s, today_s,
            _canonical_clinic_session_str)

    def _monthly_slot_metric_avgs(self, doc_name, room_code, session_cn):
        """近 CLINIC_METRIC_HISTORY_DAYS 日、同診間／時段／醫師之掛號、完成、照光平均。"""
        cutoff = date.today() - timedelta(days=CLINIC_METRIC_HISTORY_DAYS)
        with self._history_lock:
            rows = list(self.history_cache)
        return _history_monthly_slot_metric_avgs(
            rows, doc_name, room_code, session_cn, cutoff,
            _canonical_clinic_session_str)

# --- [新增] 歷史燈號樣本（三分鐘桶）---
    def _save_clinic_light_sample(self, room_code, doc_name, session_cn, light_val, now=None):
        """[P2-06 第五刀(a)] 內容搬到 `cmuh_common.clinic_store.save_light_sample`。

        ★[2026-08-01 外審 P2] 寫入結果要往上帶★
        存取層特地回了 bool，但 wrapper 沒有 return、呼叫端也沒接 —— 那個可觀測性
        等於沒有加。歷史檔寫不進去（磁碟滿／防毒鎖檔／權限）時不該打斷看診，
        但**也不可以永久靜默失效**：連續失敗要累計，健康頁才看得到「歷史統計已經
        很久沒寫成功了」，否則等到有人想查歷史均值才發現整批都沒存。
        """
        ok = _cs_save_light_sample(room_code, doc_name, session_cn, light_val,
                                   now=now,
                                   history_days=CLINIC_LIGHT_HISTORY_DAYS)
        if ok:
            self._clinic_light_write_fail_streak = 0
        else:
            n = getattr(self, "_clinic_light_write_fail_streak", 0) + 1
            self._clinic_light_write_fail_streak = n
            # 只在跨過門檻的那一次講話，避免每次輪詢都刷一行
            if n == _CLINIC_LIGHT_WRITE_FAIL_ALERT_AT:
                logging.warning("[診間燈號] 歷史檔已連續 %d 次寫不進去 —— "
                                "看診不受影響，但歷史均值會停在舊資料", n)
        return ok

    def _get_hist_avg_light(self, room_code, doc_name, session_cn, now=None):
        """[P2-06 第五刀(a)] 內容搬到 `cmuh_common.clinic_store.hist_avg_light`。"""
        return _cs_hist_avg_light(
            room_code, doc_name, session_cn, now=now,
            history_days=CLINIC_LIGHT_HISTORY_DAYS,
            window_minutes=CLINIC_LIGHT_HISTORY_WINDOW_MINUTES)

# --- [新增] 計算統計數據並存檔 ---
    def _submit_clinic_session_stat(self, room_code, doc_name, completed_count, durations, closing_time_str="", session_str=None, total_reg=None, phototherapy=0):
        """同診間、醫師、時段僅保留一筆待寫入工作，避免輪詢期間重複堆積。"""
        pending_key = (str(room_code), str(doc_name), str(session_str or ""))
        with self._clinic_stat_pending_lock:
            if pending_key in self._clinic_stat_pending_keys:
                logging.debug("診間統計仍在寫入，略過重複提交: %s", pending_key)
                return False
            self._clinic_stat_pending_keys.add(pending_key)

        try:
            future = self.bg_executor.submit(
                self._save_clinic_session_stat,
                room_code,
                doc_name,
                completed_count,
                durations,
                closing_time_str,
                session_str,
                total_reg,
                phototherapy,
            )
        except RuntimeError:
            with self._clinic_stat_pending_lock:
                self._clinic_stat_pending_keys.discard(pending_key)
            logging.warning("診間統計背景工作未啟動：executor 已關閉")
            return False

        def _release_pending_key(fut):
            with self._clinic_stat_pending_lock:
                self._clinic_stat_pending_keys.discard(pending_key)
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if rejected:
                logging.warning("診間統計背景工作未啟動：背景佇列已滿")

        future.add_done_callback(_release_pending_key)
        try:
            return not (
                future.cancelled()
                or (future.done() and isinstance(future.exception(), RejectedExecutionError))
            )
        except Exception:
            return True

    def _save_clinic_session_stat(self, room_code, doc_name, completed_count, durations, closing_time_str="", session_str=None, total_reg=None, phototherapy=0):
        today_str = date.today().strftime("%Y/%m/%d")
        session = _canonical_clinic_session_str(
            session_str or reg64_slot_cn(reg64_time_code_from_local_clock()) or "晚上"
        )

        file_path = get_conf_path('clinic_stats_history.json')

        with self._history_lock:
            history_data = load_json_list(file_path, [])
            history_data, changed = upsert_session_stat(
                history_data,
                today_str=today_str,
                week_str=date.today().strftime("%W"),
                room_code=room_code,
                doc_name=doc_name,
                completed_count=completed_count,
                durations=durations,
                session=session,
                closing_time=closing_time_str,
                total_reg=total_reg,
                phototherapy=phototherapy,
                canonical_session=_canonical_clinic_session_str,
                match_room=True,
                allow_empty_sample=True,
            )
            if not changed:
                return

            # [2026-08-10 批次SD #10] 寫回前套保留期(730 天):
            # 這個檔原本無上限成長,常駐數月後每次更新線性變慢。
            history_data = _prune_history_rows(history_data, today=date.today())

            try:
                _atomic_write_json(file_path, history_data)
                self.history_cache = history_data
                self._avg_history_cache = {}
            except Exception as e:
                logging.error(f"儲存統計失敗: {e}")

    def reset_clinic_stats(self, room_index):
        """
        [新增] 重置指定診間的統計數據
        1. 清除目前平均 (記憶體中的 durations 與 照光計數)
        2. 清除該醫師的近一月歷史樣本 (修改 JSON 檔案，刪除該醫師所有紀錄)
        """
        try:
            # 取得診間代號
            room_code = self.clinic_room_vars[room_index].get().strip()
            mode = (
                self.clinic_display_mode_vars[room_index].get()
                if hasattr(self, "clinic_display_mode_vars") and room_index < len(self.clinic_display_mode_vars)
                else "auto"
            )
            tracker_key = f"{room_code}/{resolve_clinic_reg64_time_code(mode, datetime.now())}"
            
            # 防呆: 檢查追蹤器是否存在
            if not room_code or not hasattr(self, 'clinic_trackers') or (
                tracker_key not in self.clinic_trackers and room_code not in self.clinic_trackers
            ):
                messagebox.showwarning("無法重置", "目前沒有該診間的追蹤資料，無法執行重置。")
                return

            tracker = self.clinic_trackers.get(tracker_key) or self.clinic_trackers[room_code]
            doc_name = tracker.get('doc_name', '')
            
            # 防呆: 檢查是否已抓到醫師姓名 (因為刪除歷史紀錄依賴醫師姓名)
            if not doc_name:
                messagebox.showwarning("無法重置", "目前尚未偵測到醫師姓名，無法執行針對該醫師的歷程清除。")
                return

            # 確認對話框
            if not messagebox.askyesno("確認重置", f"確定要重置 [{doc_name}] 的所有時間統計嗎？\n\n這將會執行：\n1. 清除目前的平均時間與照光計數\n2. 刪除該醫師所有近一月統計相關歷史紀錄 (JSON檔案)"):
                return

# --- 1. 重置目前狀態 (記憶體) ---
            # [stability r5] 與背景燈號 worker(run_update 全程持 _tracker_lock 改寫同一
            # tracker)序列化：避免 main thread 在此清空 dict/set 的同時，worker 正在迭代
            # last_waiting_set / 對 patient_checkin_times 做 membership+del，觸發 KeyError /
            # 'dict changed size' 殺背景緒，或剛重置又被舊計算寫回(lost update)。
            # 鎖內重新取 tracker 引用(askyesno 對話框可能等了很久，原引用可能過時)。
            with self._tracker_lock:
                tracker = (self.clinic_trackers.get(tracker_key)
                           or self.clinic_trackers.get(room_code))
                if tracker is not None:
                    tracker['durations'] = []
                    tracker['waiting_durations'] = []
                    tracker['last_completed_set'] = set()
                    tracker['last_waiting_set'] = set()
                    tracker['last_valid_completion_time'] = time.time()
                    tracker['first_valid_skipped'] = False
                    tracker['is_first_run'] = True
                    tracker['had_any_activity'] = False
                    tracker['stable_since_ts'] = None
                    tracker['last_monitor_pair'] = None
                    tracker['last_activity_ts'] = None  # [2026-06-26 Codex] 重置清活動時戳,別讓拖班門檻誤繼承
                    tracker['actual_closing_dt'] = None
                    tracker['phototherapy_count'] = 0
                    # [新增] 重置等待時間相關
                    tracker['patient_checkin_times'] = {}

            # _clear_clinic_dynamic_state 用不同鎖(_clinic_dynamic_state_lock)且含檔案 I/O，
            # 留在 _tracker_lock 外，避免持鎖做磁碟 I/O / 巢狀鎖。
            self._clear_clinic_dynamic_state(
                room_code,
                resolve_clinic_reg64_time_code(mode, datetime.now()),
                doc_name,
            )
            
            logging.info(f"[{room_code}] 目前平均時間與計數已重置。")

            # --- 2. 重置長期紀錄 (檔案) ---
            file_path = get_conf_path('clinic_stats_history.json')
            try:
                # [stability] 讀-改-寫 + 更新快取整段包進 _history_lock，與背景的
                # _save_clinic_session_stat(同樣持 _history_lock)序列化，避免兩者
                # 交錯造成 lost-update / history 資料回退。
                with self._history_lock:
                    history = load_json_list(file_path, [])
                    new_history = remove_doctor_history(history, doc_name)

                    # 寫回檔案 (使用原子寫入防止中途崩潰損壞)
                    _atomic_write_json(file_path, new_history)
                    self.history_cache = new_history
                    self._avg_history_cache = {}  # [優化] 清除計算快取

                logging.info(f"[{doc_name}] 歷史統計資料已從檔案中移除。")

            except Exception as e:
                logging.error(f"重置歷史檔案失敗: {e}")
                messagebox.showerror("錯誤", f"重置歷史檔案失敗:\n{e}")
                return

            # 強制刷新 UI 以顯示歸零後的狀態
            self.force_refresh_clinic_lights()
            messagebox.showinfo("成功", f"[{doc_name}] 的統計資料已重置成功。")

        except Exception as e:
            logging.error(f"Reset stats error: {e}")
            messagebox.showerror("錯誤", f"執行重置時發生錯誤:\n{e}")

    def force_refresh_clinic_lights(self, event=None):
        """偵測到輸入變更時，取消舊排程，自動存檔並執行更新"""
        logging.info("偵測到門診動態設定變更...")
        
        # 存檔改為下一個事件迴圈再寫檔，讓本方法先送出 HTTP（避免磁碟 I/O 擠在點選當下）
        self.root.after(0, self.save_clinic_settings)
        
        # 1. 如果有正在倒數的排程，先取消它
        if hasattr(self, 'clinic_loop_id') and self.clinic_loop_id:
            try:
                self.root.after_cancel(self.clinic_loop_id)
            except Exception:
                pass
        
        # 2. 立即執行一次更新
        self._update_clinic_lights_loop()

    def _calculate_all_time_avg(self, doc_name, current_durations=None):
        if not doc_name: return "-"

        cutoff = date.today() - timedelta(days=CLINIC_METRIC_HISTORY_DAYS)
        cache_key = (doc_name, cutoff.toordinal())
        # [優化] 先查快取；近一月範圍變更時以 cutoff 區分
        with self._history_lock:
            if cache_key not in self._avg_history_cache:
                self._avg_history_cache[cache_key] = historical_duration_totals(
                    self.history_cache, doc_name, cutoff)
            totals = self._avg_history_cache[cache_key]

        return all_time_average_text(totals, current_durations)

# --- [新增] 讀取門診動態設定 ---
    # --- [新增] 讀取門診動態設定 ---
    def load_clinic_settings(self):
        """[P2-06 第五刀(a)] 內容搬到 `cmuh_common.clinic_store.load_clinic_settings`。"""
        return _cs_load_clinic_settings(
            DEFAULT_CLINIC_ROOMS, CLINIC_ROOM_COUNT, normalize_clinic_rooms)

    # --- [新增] 儲存門診動態設定 ---
    def save_clinic_settings(self):
        try:
            rooms = [var.get().strip() for var in self.clinic_room_vars]
            time_modes = [
                _normalize_clinic_display_mode(self.clinic_display_mode_vars[j].get())
                for j in range(len(self.clinic_room_vars))
            ]
            # rooms 與 time_modes 皆按 self.clinic_room_vars 逐一建立 → 長度必然相等,
            # strict=True 當防呆(若日後兩者建法分歧會立刻炸出來,而非默默截斷)。
            duplicate_pairs = sorted({
                (room, mode)
                for room, mode in zip(rooms, time_modes, strict=True)
                if room and sum(1 for r, m in zip(rooms, time_modes, strict=True) if r == room and m == mode) > 1
            })
            data = {
                "rooms": rooms,
                "time_modes": time_modes,
            }
            _atomic_write_json(get_conf_path('clinic_settings.json'), data)
            if duplicate_pairs:
                dup_text = ", ".join(f"{room}/{mode}" for room, mode in duplicate_pairs)
                logging.warning(f"診間設定含重複診號，輪詢時將自動略過重複項目: {dup_text}")
                if hasattr(self, "status_text"):
                    self.status_text.set(f"狀態: 診間 {dup_text} 重複，輪詢時會自動略過重複項目")
            logging.info("門診動態設定已自動儲存。")
        except Exception as e:
            logging.error(f"Failed to save clinic settings: {e}")

    def _start_shorten_url(self):
        """觸發縮網址背景任務"""
        long_url = self.url_input_var.get().strip()
        if not long_url:
            messagebox.showwarning("提示", "請先輸入要縮短的網址！")
            self.url_entry.focus()
            return
            
        if not long_url.startswith("http"):
            long_url = "http://" + long_url
            
        self.shorten_btn.config(state="disabled")
        self.url_status_label.config(text="處理中 (約5-10秒)...", foreground="blue")
        self.url_output_var.set("") # 清空舊結果
        
        # 使用既有執行緒池避免額外 thread 開銷
        shorten_future = self.bg_executor.submit(self._run_url_shortener, long_url)

        def _handle_shorten_submit_rejected(fut):
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if not rejected or getattr(self, '_shutting_down', False):
                return
            logging.warning("縮網址背景工作未啟動：背景佇列已滿")

            def _reset_shorten_ui():
                self.shorten_btn.config(state="normal")
                self.url_status_label.config(text="背景忙碌，請稍後再試", foreground="red")

            self._run_on_ui_thread(_reset_shorten_ui)

        shorten_future.add_done_callback(_handle_shorten_submit_rejected)

    def _run_url_shortener(self, long_url):
        try:
            # 直接使用 TinyURL 官方 API；params 正確編碼避免含 &、% 等字元時失敗
            response = requests.get(
                "https://tinyurl.com/api-create.php",
                params={"url": long_url},
                timeout=8,
                verify=True,
            )
            response.raise_for_status()
            short_url = response.text.strip()
            
            if short_url and short_url.startswith("http"):
                # 複製到系統剪貼簿
                self.root.after(0, lambda: self.root.clipboard_clear())
                self.root.after(0, lambda: self.root.clipboard_append(short_url))
                
                # 更新介面顯示
                def update_ui_success():
                    self.url_output_var.set(short_url)
                    self.url_status_label.config(text="成功！(已複製)", foreground="green")
                    self.url_input_var.set("") # 清空輸入框
                    self.url_output_entry.focus()
                    self.url_output_entry.select_range(0, tk.END)
                
                self.root.after(0, update_ui_success)
            else:
                raise Exception("API 回傳異常")

        except Exception as e:
            # 須先保存訊息：Python 3.12+ 在 except 區塊結束後會清除 e，after(0) 回調不可再讀 e
            err_msg = str(e)
            logging.error(f"Shorten URL failed: {e}")
            def update_ui_fail():
                self.url_status_label.config(text="失敗", foreground="red")
                messagebox.showerror("縮網址失敗", f"無法縮短網址，原因：\n{err_msg}")
            self.root.after(0, update_ui_fail)
            
        finally:
            self.root.after(0, lambda: self.shorten_btn.config(state="normal"))
        
    def _trigger_refresh(self, is_manual=False, specific_doctors=None):
        """Request a refresh; only the lifecycle owns its queue and generation."""
        if getattr(self, "_shutting_down", False):
            return
        decision = self._refresh_lifecycle.request(is_manual, specific_doctors)
        if decision.kind == "duplicate":
            logging.info("Duplicate refresh request skipped")
        elif decision.kind == "merged":
            logging.info("Merged partial refresh request. queue_size=%d", decision.queue_size)
        elif decision.kind == "queued":
            logging.info("Refresh already running; queued request. queue_size=%d", decision.queue_size)
        elif decision.kind == "too_many_doctors":
            logging.error("Refresh partial request exceeds %d doctors", self._refresh_lifecycle.MAX_PARTIAL_DOCTORS)
            put_ui_message(self.ui_queue, UiStatusMessage("局部刷新醫師數超過安全上限，請檢查設定"))
        # Background callers never use root.after or any other Tk method. The
        # existing UI queue poll takes the claimed start on its next pass.
        if decision.kind == "started" and threading.current_thread() is threading.main_thread():
            self._start_claimed_refresh()

    def _start_claimed_refresh(self):
        """Tk thread submits a run already claimed by the lifecycle."""
        if threading.current_thread() is not threading.main_thread():
            return
        lifecycle = getattr(self, "_refresh_lifecycle", None)
        if lifecycle is None or getattr(self, "_shutting_down", False):
            return
        run: RefreshRun | None = lifecycle.take_start()
        if run is None:
            return
        try:
            self._start_claimed_refresh_run(lifecycle, run)
        except Exception:
            logging.exception("門診刷新啟動失敗；釋放本輪擁有權")
            lifecycle.mark_finished(run.generation, rejected=True)

    def _start_claimed_refresh_run(self, lifecycle: OutpatientRefreshLifecycle, run: RefreshRun):
        """Set up the claimed run; the caller records any setup failure."""
        is_manual = run.request.manual
        specific_doctors = run.request.doctors
        generation = run.generation
        # A full run already queued after the priority batches fulfils the
        # startup handoff; do not schedule another full run on a later partial.
        if specific_doctors is None:
            self._startup_defer_full_until_priority_done = False
        if run.took_over:
            self._cancel_pending_refresh_tick_ui()
            logging.error(
                "[refresh] previous worker exceeded %d seconds; generation %d takes over",
                _REFRESH_WORKER_MAX_AGE_SEC, generation)
            if (_reg52_slot_state.get("exhausted")
                    and not getattr(self, "_reg52_restart_requested", False)):
                self._reg52_restart_requested = True
                logging.critical("[refresh] reg52 capacity exhausted; schedule idle restart")
                try:
                    self.root.after(0, self._restart_when_hotkey_idle)
                except Exception:
                    logging.exception("[refresh] restart escalation scheduling failed")

        if specific_doctors is None:
            snap = getattr(self, "_last_full_refresh_snapshot", None)
            snap_ts = getattr(self, "_last_full_refresh_ts", 0.0)
            if snap and time.time() - snap_ts <= GLOBAL_REFRESH_SNAPSHOT_TTL_SECONDS:
                for key, value in snap.items():
                    put_ui_message(self.ui_queue, UiClinicDataMessage(
                        doctor_name=key, data=value, refresh_gen=generation))
                logging.info("[SNAPSHOT] replayed full refresh cache, doctors=%d", len(snap))

        self.status_text.set("狀態: 手動整理中..." if is_manual else "狀態: 自動更新中...")
        self.startup_phase_text.set("更新資料")
        self.refresh_button.config(state="disabled")
        doctors_to_check = specific_doctors if specific_doctors is not None else DOCTORS
        self._refresh_progress_total = len(doctors_to_check)
        self._refresh_progress_done = 0

        def run_parallel_checks():
            try:
                if not lifecycle.can_dispatch_batch(generation):
                    return
                try:
                    def sweep_if_open():
                        # Suppression state is global, not refresh-generation data.
                        # A slow IMAP check must release expired suppression even
                        # if another refresh took over in the meantime.
                        if not lifecycle.stopped and not getattr(self, "_shutting_down", False):
                            self._sweep_alert_pending()

                    lifecycle.submit_if_current(
                        generation, _kick_off_alert_reconcile, after=sweep_if_open)
                except Exception:
                    logging.debug("[delivery] alert reconcile kickoff failed", exc_info=True)
                batches = partition_doctors_for_refresh_batches(doctors_to_check)
                appointment_fetcher: Callable[..., Any] = getattr(
                    self, "_appointment_fetcher", check_appointment_count)
                for batch_index, batch in enumerate(batches):
                    if not lifecycle.can_dispatch_batch(generation):
                        break
                    futures = []
                    batch_workers = max(1, min(len(batch), 6))
                    with ThreadPoolExecutor(
                        max_workers=batch_workers,
                        thread_name_prefix="RefreshBatch",
                    ) as refresh_pool:
                        for doctor_config in batch:
                            if not lifecycle.can_dispatch_batch(generation):
                                break
                            worker_config = dict(doctor_config)
                            doc_no = str(worker_config.get("doc_no", ""))
                            doc_name = str(worker_config.get("name", ""))
                            with self._doctor_data_lock:
                                cached_data = self.all_doctors_data.get(doc_no) or self.all_doctors_data.get(doc_name)
                                if _appointments_data_count(cached_data) > 0:
                                    worker_config["_cached_appointments"] = deepcopy(cached_data)
                            worker_config["_is_manual_refresh"] = bool(is_manual)
                            worker_config["_refresh_gen"] = generation
                            future = lifecycle.submit_if_current(
                                generation, refresh_pool.submit,
                                appointment_fetcher, self.ui_queue, worker_config)
                            if future is None:
                                break
                            futures.append(future)
                        wait(futures, return_when=ALL_COMPLETED)
                    for future in futures:
                        try:
                            future.result()
                        except Exception:
                            logging.exception("掛號資料擷取背景工作失敗（單一醫師工作緒）")
                    if batch_index < len(batches) - 1 and lifecycle.can_dispatch_batch(generation):
                        time.sleep(0.18)
            finally:
                if not lifecycle.mark_finished(generation):
                    logging.warning("[refresh] stale worker gen=%d released no newer state", generation)

        def on_submit_done(future):
            if future.cancelled():
                rejected = True
            else:
                try:
                    rejected = isinstance(future.exception(), RejectedExecutionError)
                except Exception:
                    rejected = False
            if rejected:
                logging.warning("掛號刷新背景工作未啟動：背景佇列已滿")
                lifecycle.mark_finished(generation, rejected=True)

        try:
            refresh_future = lifecycle.submit_if_current(
                generation, self.bg_executor.submit, run_parallel_checks)
        except RuntimeError:
            logging.warning("掛號刷新背景工作未啟動：executor 已關閉")
            lifecycle.mark_finished(generation, rejected=True)
        else:
            if refresh_future is not None:
                refresh_future.add_done_callback(on_submit_done)

    def _drain_refresh_lifecycle_ui(self):
        """After data messages, settle one run and hand off queued work on Tk."""
        lifecycle = getattr(self, "_refresh_lifecycle", None)
        if lifecycle is None or getattr(self, "_shutting_down", False):
            return
        # A background caller may have claimed a fresh run while unrelated UI
        # messages keep arriving; starting it must not wait for that backlog.
        self._start_claimed_refresh()
        # The fetcher enqueues its final data before mark_finished. Keep that
        # generation current until its data/ticks are consumed; unrelated UI
        # traffic must not starve the next queued refresh indefinitely.
        completed_gen = lifecycle.pending_completion_generation
        if completed_gen is None:
            # mark_finished can race this read. Never acknowledge a completion
            # we did not observe before checking the remaining UI messages.
            return
        with self.ui_queue.mutex:
            if any(
                isinstance(item, (UiClinicDataMessage, UiRefreshTickMessage))
                and getattr(item, "refresh_gen", None) == completed_gen
                for item in self.ui_queue.queue
            ):
                return
        completed = lifecycle.finish_on_ui()
        if completed is not None:
            run = completed.run
            refresh_time = datetime.now().strftime("%H:%M:%S")
            if not completed.rejected and run.request.doctors is None:
                try:
                    with self._doctor_data_lock:
                        snapshot = deepcopy(self.all_doctors_data)
                except Exception:
                    logging.exception("門診刷新快照建立失敗；仍完成 UI 收尾")
                else:
                    self._last_full_refresh_snapshot = snapshot
                    self._last_full_refresh_ts = time.time()
            self._cancel_pending_refresh_tick_ui()
            if completed.next_run is None:
                self.refresh_button.config(state="normal")
                if not completed.rejected:
                    self.last_refresh_text.set(f"更新: {refresh_time}")
                    if self._heavy_modules_ready:
                        self.startup_phase_text.set("完成")
                    self.status_text.set(f"狀態: 閒置（最新更新: {refresh_time}）")
                else:
                    self.status_text.set("狀態: 門診刷新未啟動，稍後重試")
                if (getattr(self, "_startup_defer_full_until_priority_done", False)
                        and run.request.doctors is not None
                        and not getattr(self, "_startup_priority_phase_b_pending", False)):
                    self._startup_defer_full_until_priority_done = False
                    self._trigger_refresh(False)
            elif not completed.rejected:
                self.last_refresh_text.set(f"更新: {refresh_time}")
        self._start_claimed_refresh()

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

    def _copy_to_clipboard(self, text_widget):
        try:
            text_to_copy = text_widget.get("1.0", tk.END).strip()
            if text_to_copy: self.root.clipboard_clear(); self.root.clipboard_append(text_to_copy); self.status_text.set("狀態: 內容已複製到剪貼簿！"); self.root.after(3000, lambda: self.status_text.set("狀態: 閒置"))
            else: self.status_text.set("狀態: 沒有內容可以複製。")
        except Exception as e: self.status_text.set("狀態: 複製失敗！"); logging.error(f"Failed to copy to clipboard: {e}")

    def _create_certificate_tab(self, cert_tab):
        content_frame = ttk.Frame(cert_tab)
        content_frame.pack(fill=tk.BOTH, expand=True)
        content_frame.columnconfigure(0, weight=1)
        content_frame.columnconfigure(1, weight=1)
        content_frame.rowconfigure(0, weight=1)
        content_frame.rowconfigure(1, weight=1)
        cert_data = load_json_list(get_conf_path('certificate_templates.json'),
                                   self._get_default_cert_data())
        if len(cert_data) != 4:
            cert_data = self._get_default_cert_data()

        self.cert_widgets_list = []
        for i, data in enumerate(cert_data):
            row = i // 2
            col = i % 2
            lf = ttk.LabelFrame(content_frame, text=data["title"])
            lf.grid(row=row, column=col, sticky="nsew", padx=5, pady=5)
            lf.rowconfigure(0, weight=1)
            lf.columnconfigure(0, weight=1)
            txt = scrolledtext.ScrolledText(lf, wrap=tk.WORD, height=5, font=("Microsoft JhengHei UI", 10))
            txt.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
            txt.insert("1.0", data["content"])
            self.cert_widgets_list.append({"frame": lf, "text": txt})
            ttk.Button(lf, text="複製內容", command=lambda t=txt: self._copy_to_clipboard(t)).grid(row=1, column=0, sticky="se", padx=5, pady=(0, 5))

        button_frame = ttk.Frame(cert_tab)
        button_frame.pack(fill=tk.X, pady=10)
        ttk.Button(button_frame, text="儲存目前內容", command=self._save_certificate_templates).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="還原為預設範本", command=self._reset_certificate_templates).pack(side=tk.RIGHT, padx=5)

    def _save_certificate_templates(self):
        cert_data = []
        titles = ["常用診斷書", "許主任診斷書", "駿升診斷書", "常用中文診斷"] 
        try:
            for i, widget_dict in enumerate(self.cert_widgets_list):
                content = widget_dict["text"].get("1.0", tk.END).strip()
                cert_data.append({"title": titles[i], "content": content}) 
            
            _atomic_write_json(get_conf_path('certificate_templates.json'), cert_data)
            messagebox.showinfo("成功", "診斷書內容已儲存！下次開啟時將會自動載入。")
        except Exception as e: 
            logging.error(f"Failed to save certificate templates: {e}")
            messagebox.showerror("失敗", f"儲存失敗: {e}")

    def _reset_certificate_templates(self):
        if not messagebox.askyesno("確認", "您確定要將所有診斷書內容還原為預設範本嗎？"): return
        default_cert_data = self._get_default_cert_data()
        for i, widget_dict in enumerate(self.cert_widgets_list):
            widget_dict["frame"].config(text=default_cert_data[i]["title"])
            text_widget = widget_dict["text"]
            text_widget.config(state="normal")
            text_widget.delete("1.0", tk.END)
            text_widget.insert("1.0", default_cert_data[i]["content"])
        messagebox.showinfo("完成", "已還原為預設範本。")
    
    def _get_default_cert_data(self):
        return [
            {"title": "常用診斷書", "content": "患者因上述皮膚疾病，於2025年9月25日至本院皮膚科門診就醫治療，後續接受局部麻醉下皮膚腫瘤切除手術及縫合，術後病理檢查結果合乎上述疾患。患者於2025年9月25日返回本院皮膚科門診接受術後照護並拆除手術縫線。"},
            {"title": "許主任診斷書", "content": "患者因上述皮膚疾病，曾於中華民國114年8月4日至本院皮膚科門診就醫，後續於同年8月8日接受局部麻醉下之皮膚腫瘤切除及縫合手術，術後病理檢查結果符合上述疾患。患者於術後之同年8月11日返回本院皮膚科門診接受照護，並分別於8月18日及8月25日分次拆除手術縫線。"},
            
            # [修改] 更新駿升診斷書內容
            {"title": "駿升診斷書", "content": "患者因上述疾病，於民國114年9月25日至本院就診，於民國114年9月26日接受局部麻醉下皮膚腫瘤切除手術並縫合，使用自費生長因子、自費膠原蛋白、自費組織黏膠、自費皮膚接合自黏網片、自費免打結縫線，於民國114年9月27日回診。\n\n\nDERMABOND=皮膚接合自黏網片\nSFX=免打結縫線\n固麗齊組織黏膠=組織黏膠\n速原水性創傷敷料NEWEPI=生長因子\n海昌膠原蛋白、癒立安膠原蛋白=膠原蛋白"},
            
            {"title": "常用中文診斷", "content": "表淺性脂肪瘤母斑(Nevus lipomatosus superficialis)\n小痣(Lentigo)\n毛髮基質瘤(Pilomatrixoma)\n色素性紫斑性皮膚病(Pigmented purpuric dermatosis, PPD)\n侷限性硬皮病(Morphea)"}
        ]

    def _create_future_weeks_tab(self, future_tab):
        controls_frame = ttk.Frame(future_tab); controls_frame.pack(fill='x', pady=5, anchor='n'); ttk.Label(controls_frame, text="請選擇週次:").pack(side='left', padx=(0, 10))
        self.future_week_ranges = {}; options = []; today = date.today(); start_of_this_week_monday = today - timedelta(days=today.weekday())
        for i in range(3):
            weeks_to_add = (i * 2) + 2; start_week_num = weeks_to_add + 1; end_week_num = weeks_to_add + 2
            start_date = start_of_this_week_monday + timedelta(weeks=weeks_to_add); label = f"{end_week_num}周內 (顯示第{start_week_num}-{end_week_num}週)"; options.append(label); self.future_week_ranges[label] = (start_date, [f"第 {start_week_num} 週", f"第 {end_week_num} 週"])
        self.future_week_selector = ttk.Combobox(controls_frame, values=options, state='readonly'); self.future_week_selector.pack(side='left'); self.future_week_selector.bind("<<ComboboxSelected>>", self.on_future_week_selected)
        future_display_frame = ttk.Frame(future_tab); future_display_frame.pack(fill="both", expand=True, pady=(5,0)); labels_frame = ttk.Frame(future_display_frame); labels_frame.pack(side="left", fill="y", padx=(0, 5)); calendar_container = ttk.Frame(future_display_frame); calendar_container.pack(side="left", fill="both", expand=True)
        self.future_week_labels = []; ttk.Label(labels_frame, text="", style="Header.TLabel").pack(pady=1)
        for _ in range(2): label = ttk.Label(labels_frame, text="", font=("Microsoft JhengHei UI", 9, "bold"), anchor="center"); label.pack(fill="both", expand=True); self.future_week_labels.append(label)
        self.future_calendar_widgets = self._create_calendar_grid(calendar_container, num_weeks=2)
        if options: self.future_week_selector.set(options[0]); self.on_future_week_selected()

    def on_future_week_selected(self, event=None):
        if getattr(self, '_shutting_down', False):
            return
        selected_label = self.future_week_selector.get()
        if not selected_label or not hasattr(self, 'future_week_labels'): return
        start_date, week_names = self.future_week_ranges[selected_label]; self._update_grid_data(start_date, self.future_calendar_widgets, 2, is_future=True)
        for i, label in enumerate(self.future_week_labels):
            if i < len(week_names): label.config(text=format_vertical_text(week_names[i]))
        self._future_tab_grid_stale = False
        
    # =================================================================
    # 縮寫速寫（PhraseExpress-like text expansion）
    # =================================================================
    def _abbrev_settings_path(self):
        return get_conf_path('abbrev_settings.json')

    def _ensure_abbrev_engine(self):
        """確保 abbrev_engine 物件存在；keyboard 模組未就緒時回 None。"""
        if not getattr(self, '_heavy_modules_ready', False):
            return None
        if hotkey_modules.keyboard is None:
            return None
        eng = getattr(self, 'abbrev_engine', None)
        if eng is None:
            eng = AbbrevEngine(hotkey_modules.keyboard)
            self.abbrev_engine = eng
            # [AB-09] 「因輸入法而跳過展開」要說出來:那是唯一會依當前視窗不同的
            # 閘門(HIS 展得開、瀏覽器展不開的來源),舊版完全沒有回饋。
            try:
                eng.set_ime_skip_notifier(self._on_abbrev_ime_skip)
            except Exception:
                logging.debug("[abbrev] 掛 IME 跳過通報失敗", exc_info=True)
            # [v6] 啟動週期監看：外部文字展開程式 (PhraseExpress 等) 出現/消失
            # 時自動暫停/恢復本程式縮寫
            if not getattr(self, '_abbrev_monitor_started', False):
                self._abbrev_monitor_started = True
                try:
                    self.root.after(180000, self._abbrev_monitor_external)
                except Exception:
                    logging.debug("[abbrev] 啟動 external monitor 失敗",
                                  exc_info=True)
        return eng

    def _on_abbrev_ime_skip(self, reason: str, abbrev: str) -> None:
        """縮寫因輸入法被跳過時的通報(★由 keyboard hook 執行緒呼叫★)。

        所以這裡★只能走 put_ui_message 佇列★,不可以直接碰 Tk 元件。
        引擎端已限流(同一原因每 60s 一次),這裡不再擋。
        """
        try:
            if reason == IME_SKIP_NATIVE:
                text = (f"狀態: 縮寫「{abbrev}」未展開 —— 這個視窗的輸入法在中文模式,"
                        "按 Shift 切成英數即可(輸入法模式是逐視窗記憶的)")
            else:
                text = f"狀態: 縮寫「{abbrev}」未展開 —— 輸入法組字中,打完這個字即可"
            put_ui_message(self.ui_queue, UiStatusMessage(text=text))
        except Exception:
            logging.debug("[abbrev] IME 跳過通報推送失敗", exc_info=True)

    def _maybe_warn_abbrev_external_conflict(self, ext: str | None) -> None:
        """縮寫啟用且偵測到其他展開器時，單次提示使用者目前本程式會暫停縮寫。"""
        if not ext or getattr(self, '_abbrev_external_warning_shown', False):
            return
        self._abbrev_external_warning_shown = True
        logging.warning("[abbrev] 偵測到外部縮寫/展開程式 '%s'，本程式縮寫暫停", ext)

        def _show_warning() -> None:
            if getattr(self, '_shutting_down', False):
                return
            try:
                messagebox.showwarning(
                    "偵測到其他縮寫軟體",
                    f"目前偵測到其他縮寫/文字展開軟體正在執行：{ext}\n\n"
                    "為避免同一段文字被重複展開，本程式縮寫功能會先暫停。\n"
                    "若要改用本程式縮寫，請先關閉該軟體，或到縮寫設定中手動開啟"
                    "「允許自動關閉其他縮寫軟體」。",
                    parent=getattr(self, "root", None),
                )
            except Exception:
                logging.debug("[abbrev] 外部縮寫提示顯示失敗", exc_info=True)

        try:
            self.root.after(0, _show_warning)
        except Exception:
            _show_warning()

    def _maybe_notify_abbrev_closed_external(self, closed) -> None:
        """[2026-06-08] 縮寫啟用且這次 install 真的自動關閉了其他展開軟體 → 主動跳提示
        告知使用者(預設開啟自動關閉，但要讓使用者知道剛剛關掉了什麼)。"""
        if not closed:
            return
        names = "、".join(str(c) for c in closed)
        logging.warning("[abbrev] 已自動關閉其他展開軟體 %s，改用本程式縮寫", names)

        def _show() -> None:
            if getattr(self, '_shutting_down', False):
                return
            try:
                self._show_notice(
                    "已切換為本程式縮寫",
                    f"偵測到其他縮寫/文字展開軟體（{names}），已自動關閉它、改用本程式縮寫，"
                    "避免同一段文字被重複展開。\n"
                    "若想改用該軟體：請先在「縮寫設定」關閉「啟用縮寫速寫」，再開啟該軟體。",
                    level="info", auto_close_ms=6000)
            except Exception:
                logging.debug("[abbrev] 自動關閉提示顯示失敗", exc_info=True)

        try:
            self.root.after(0, _show)
        except Exception:
            _show()

    def _abbrev_monitor_external(self):
        """[v6] 週期檢查外部文字展開程式 (PhraseExpress 等)。
        狀態改變 (出現/消失) → 重新 install (install 內部會依偵測結果決定
        掛 hook 或暫停)，避免雙重展開衝突。[perf r5] 每 ~180s 跑一次（v9 由 20s→60s，
        本輪 60s→180s：detect 走 psutil.process_iter 全行程列舉、跑在 Tk main thread，
        屬粗粒度防呆，使用者極少在 session 中途開關 PhraseExpress，降頻減少 UI thread 負擔）。
        """
        try:
            eng = getattr(self, 'abbrev_engine', None)
            cfg = getattr(self, '_abbrev_config_cache', None)
            if (eng is not None and cfg is not None and cfg.enabled
                    and not getattr(self, '_shutting_down', False)):
                from cmuh_common.abbrev_engine import detect_external_expander
                ext = detect_external_expander()
                last = getattr(self, '_abbrev_last_external', None)
                if ext != last:
                    # [fix B 2026-06-09] last 改由 install 完成後依「實際結果」更新
                    # (_finish_install_abbrev)：自動關閉成功 → last=None，對方若自動重啟，
                    # 下一輪 ext!=None 會再次處理(受 close 冷卻保護)。原本這裡直接記
                    # last=ext，自動關閉成功後對方重啟 → ext==last → 永不再處理 →
                    # 兩套縮寫並存、同段文字雙重展開。
                    if ext:
                        logging.info(
                            "[abbrev] 偵測到外部展開程式 '%s' → 重新評估"
                            "(依設定自動關閉或禮讓暫停)", ext)
                    else:
                        logging.info(
                            "[abbrev] 外部展開程式已關閉 → 恢復本程式縮寫")
                    self._install_abbrev_listeners()
        except Exception:
            logging.debug("[abbrev] external monitor 例外", exc_info=True)
        finally:
            # reschedule (即使這次例外也要繼續監看)
            if not getattr(self, '_shutting_down', False):
                try:
                    self.root.after(180000, self._abbrev_monitor_external)
                except Exception:
                    logging.debug("[abbrev] reschedule monitor 失敗",
                                  exc_info=True)

    def _install_abbrev_listeners(self):
        """依目前 cfg 掛上 hook。keyboard 未就緒會自動 noop。"""
        eng = self._ensure_abbrev_engine()
        if eng is None:
            return
        # 此處是「unhook_all 後重新掛載」的共同匯流點（所有解除全域 hook 的路徑
        # 之後都會呼叫到這）。順手重掛健康監看 heartbeat，確保它不會在 unhook_all
        # 後永久消失。heartbeat 與縮寫無關，獨立於 abbrev enabled 狀態。
        self._install_hotkey_heartbeat()
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            try:
                cfg = load_abbrev_config(self._abbrev_settings_path())
            except Exception:
                logging.exception("[abbrev] 載入設定失敗，使用空 cfg")
                cfg = AbbrevConfig()
                # [fix D] 設定損毀原本只寫 log 就靜默停用縮寫，使用者不知道 → 主動提示
                self._show_notice(
                    "縮寫設定載入失敗",
                    "縮寫設定檔讀取失敗，縮寫功能已暫停。\n"
                    "請開啟「縮寫設定」重新儲存一次，或檢查 settings/abbrev_settings.json。",
                    level="error", auto_close_ms=8000)
            # [AB-08] load_abbrev_config 內部吞例外回 defaults、幾乎不 raise → 上面 except 是
            # 死路徑。改由 recovered_from_corrupt 旗標觸發提示：設定檔曾損壞、已 backup 為
            # .corrupt-* 並還原成預設，使用者才知道自訂縮寫可能要手動救回。
            if getattr(cfg, "recovered_from_corrupt", False):
                self._show_notice(
                    "縮寫設定曾損壞",
                    "縮寫設定檔內容損壞，已備份為 .corrupt-* 並還原成預設。\n"
                    "自訂縮寫可能遺失，請開啟「縮寫設定」重新確認，"
                    "或從 settings/ 的 .corrupt-* 備份手動還原。",
                    level="warn", auto_close_ms=8000)
            # [AB-04/codex P1] 設定「持續讀取失敗」回的是 fallback 預設 → 不可快取為權威
            # （否則日後存檔會用預設覆寫使用者好檔）。本次仍以 cfg 掛載（多半停用），但不快取，
            # 下輪 _install_abbrev_listeners 會重載重試，鎖解除後即恢復真正的設定。
            if getattr(cfg, "load_failed", False):
                logging.warning("[abbrev] 設定載入持續失敗，本次不快取，下輪重試")
            else:
                self._abbrev_config_cache = cfg
        # [fix A 2026-06-09] 自動關閉外部展開程式的 taskkill(最壞 3s/個)不可在 Tk UI
        # thread 跑(monitor/設定儲存/guardian 重掛都在 UI thread 呼叫本函式)。偵測到
        # 「可自動關閉」的展開程式時 → 先丟背景執行緒把 taskkill 做完，再回 UI thread
        # 掛 hook；其他情況(無外部程式/只剩 AHK)維持原同步路徑(engine 內部不會 taskkill)。
        try:
            if (cfg.enabled and cfg.close_external_expander
                    and not getattr(self, '_abbrev_bg_close_running', False)):
                from cmuh_common.abbrev_engine import (
                    detect_external_expander, is_auto_closable)
                _ext = detect_external_expander()
                if _ext and is_auto_closable(_ext):
                    self._abbrev_bg_close_running = True

                    def _bg_close():
                        closed = []
                        try:
                            from cmuh_common.abbrev_engine import (
                                close_auto_closable_expanders)
                            closed = close_auto_closable_expanders()
                        except Exception:
                            logging.debug("[abbrev] 背景關閉外部展開程式例外",
                                          exc_info=True)

                        def _finish(closed=closed):
                            self._abbrev_bg_close_running = False
                            self._finish_install_abbrev(eng, cfg, pre_closed=closed)
                        try:
                            self.root.after(0, _finish)
                        except Exception:
                            self._abbrev_bg_close_running = False
                    # [review C 2026-06-12] submit 可能被 BoundedExecutor 拒絕；原本被
                    # 外層 except 吃掉但旗標已設 True 且永不重置 → 整個 session 的背景
                    # 關閉路徑永久停用。失敗時重置旗標並 fall through 同步收尾路徑。
                    try:
                        self.bg_executor.submit(_bg_close)
                        return
                    except Exception:
                        self._abbrev_bg_close_running = False
                        logging.warning("[abbrev] 背景關閉任務提交失敗，改走同步路徑",
                                        exc_info=True)
        except Exception:
            logging.debug("[abbrev] 背景關閉前置判斷例外", exc_info=True)
        self._finish_install_abbrev(eng, cfg)

    def _finish_install_abbrev(self, eng, cfg, pre_closed=None):
        """install 的收尾(掛 hook + 依實際結果跳提示/警告 + 同步監看狀態)。
        pre_closed: [fix A] 背景執行緒已先關閉的展開程式清單(供跳提示)。"""
        try:
            eng.install(cfg)
            if cfg.enabled:
                # [2026-06-08] 若這次自動關閉了其他展開軟體 → 主動跳提示告知
                closed = list(pre_closed or []) + list(
                    getattr(eng, '_closed_expanders', None) or [])
                self._maybe_notify_abbrev_closed_external(closed)
                self._maybe_warn_abbrev_external_conflict(
                    getattr(eng, '_external_expander', None))
            # [fix B] 監看狀態同步：記「install 後的實際狀態」(自動關閉成功=None)。
            # 對方自動重啟時 ext!=None 才會再次觸發處理；冷卻保護避免無限互殺。
            self._abbrev_last_external = getattr(eng, '_external_expander', None)
        except Exception:
            logging.exception("[abbrev] install 失敗")

    def _uninstall_abbrev_listeners(self):
        eng = getattr(self, 'abbrev_engine', None)
        if eng is None:
            return
        try:
            eng.uninstall()
        except Exception:
            logging.debug("[abbrev] uninstall 失敗", exc_info=True)

    def _abbrev_save_and_reload(self):
        """把 self._abbrev_config_cache 寫回檔，再重新 install。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        try:
            save_abbrev_config(self._abbrev_settings_path(), cfg)
        except Exception:
            logging.exception("[abbrev] 存檔失敗")
            messagebox.showerror("縮寫速寫", "設定存檔失敗，請查看系統日誌。")
            return
        self._install_abbrev_listeners()

    def _abbrev_export_settings(self):
        """[新功能 2026-06-11] 匯出縮寫設定到使用者選的 json(換電腦搬設定用)。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None or not cfg.items:
            messagebox.showwarning("縮寫速寫", "目前沒有可匯出的縮寫。")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="匯出縮寫設定",
            defaultextension=".json",
            initialfile=f"abbrev_settings_{date.today().isoformat()}.json",
            filetypes=[("JSON 設定檔", "*.json")])
        if not path:
            return
        try:
            save_abbrev_config(path, cfg)
            messagebox.showinfo(
                "縮寫速寫", f"已匯出 {len(cfg.items)} 筆縮寫到：\n{path}")
        except Exception:
            logging.exception("[abbrev] 匯出失敗")
            messagebox.showerror("縮寫速寫", "匯出失敗，請查看系統日誌。")

    def _abbrev_import_settings(self):
        """[新功能 2026-06-11] 從 json 匯入縮寫清單(完整取代、匯入前確認)。
        只取代縮寫項目；enabled/IME/自動關閉等開關維持本機現值(那些是機台偏好)。
        先驗證檔案確實含 items 清單，避免亂選檔案被 load 的預設值機制靜默變成
        「匯入了內建預設清單」。"""
        path = filedialog.askopenfilename(
            parent=self.root, title="匯入縮寫設定",
            filetypes=[("JSON 設定檔", "*.json"), ("所有檔案", "*.*")])
        if not path:
            return
        try:
            raw = load_json_dict(path, {}, merge_defaults=False)
        except Exception:
            raw = {}
        if (not isinstance(raw, dict)
                or not isinstance(raw.get("items"), list)
                or not raw.get("items")):
            messagebox.showerror(
                "縮寫速寫", "檔案格式不正確（找不到縮寫項目清單），已取消匯入。")
            return
        try:
            # 走既有驗證/去重/排序；persist_migrations=False 唯讀解析 ——
            # 匯入來源檔(可能是使用者 USB 上的備份)不可被遷移寫回改動。
            new_cfg = load_abbrev_config(path, persist_migrations=False)
        except Exception:
            logging.exception("[abbrev] 匯入解析失敗")
            messagebox.showerror("縮寫速寫", "檔案無法解析為縮寫設定，已取消匯入。")
            return
        if not new_cfg.items:
            messagebox.showwarning("縮寫速寫", "檔案內沒有有效縮寫項目，已取消匯入。")
            return
        cur = getattr(self, '_abbrev_config_cache', None)
        cur_n = len(cur.items) if cur is not None else 0
        if not messagebox.askyesno(
                "確認匯入",
                f"將以匯入檔的 {len(new_cfg.items)} 筆縮寫「完整取代」目前的 "
                f"{cur_n} 筆。\n\n確定要匯入嗎？\n（建議先用「匯出設定」備份目前清單）"):
            return
        if cur is not None:
            cur.items = new_cfg.items
        else:
            self._abbrev_config_cache = new_cfg
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()
        messagebox.showinfo("縮寫速寫", f"已匯入 {len(new_cfg.items)} 筆縮寫。")

    def _abbrev_refresh_tree(self):
        tree = getattr(self, '_abbrev_tree', None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        # 排序：縮寫字首 A -> Z，方便編輯時快速定位。
        items = sort_abbrev_items(cfg.items)
        for idx, it in enumerate(items):
            abbrev = str(it.get('abbrev', ''))
            expansion = str(it.get('expansion', ''))
            display = expansion if len(expansion) <= 80 else expansion[:77] + '...'
            tree.insert('', 'end', iid=f"row_{idx}", values=(abbrev, display))
        # 更新計數
        lbl = getattr(self, '_abbrev_count_label', None)
        if lbl is not None:
            try:
                lbl.config(text=f"共 {len(cfg.items)} 筆")
            except Exception:
                pass

    def _abbrev_on_toggle(self):
        """啟用 checkbox 變動時即時存檔 + reload。
        [2026-07-13 使用者] IME 暫停/保留結尾空白/自動關閉其他縮寫軟體不再讓使用者勾選，
        一律固定開啟（from_dict 已強制 True），這裡只同步「啟用」開關。"""
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is None:
            return
        cfg.enabled = bool(self.abbrev_enabled_var.get())
        cfg.skip_when_ime_active = True
        cfg.preserve_trailing_space = True
        cfg.close_external_expander = True
        self._abbrev_save_and_reload()

    def _abbrev_validate_input(self, abbrev_text, expansion_text, *, ignore_dup=None):
        """回傳 (abbrev_clean, error_msg)。error_msg=None 表示通過。"""
        abbrev = (abbrev_text or '').strip()
        if not abbrev:
            return abbrev, "縮寫不可為空"
        # 限制：只能英數，避免和 token regex 衝突
        if not re.fullmatch(r"[A-Za-z0-9]+", abbrev):
            return abbrev, "縮寫只能用英數字（不可有空白或符號）"
        if len(abbrev) > MAX_ABBREV_LENGTH:
            return abbrev, f"縮寫不可超過 {MAX_ABBREV_LENGTH} 個字元"
        if (expansion_text or '') == '':
            return abbrev, "展開內文不可為空"
        cfg = getattr(self, '_abbrev_config_cache', None)
        if cfg is not None:
            key = abbrev.lower()
            for it in cfg.items:
                if str(it.get('abbrev', '')).lower() == key and key != (ignore_dup or '').lower():
                    return abbrev, f"縮寫 '{abbrev}' 已存在"
        return abbrev, None

    def _abbrev_add_item(self):
        abbrev = self.abbrev_new_abbrev_var.get()
        expansion = self.abbrev_new_expansion_text.get("1.0", "end-1c")
        abbrev_clean, err = self._abbrev_validate_input(abbrev, expansion)
        if err:
            messagebox.showwarning("縮寫速寫", err)
            return
        cfg = self._abbrev_config_cache
        cfg.items.append({"abbrev": abbrev_clean, "expansion": expansion})
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()
        self.abbrev_new_abbrev_var.set("")
        self.abbrev_new_expansion_text.delete("1.0", "end")

    def _abbrev_delete_selected(self):
        tree = self._abbrev_tree
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("縮寫速寫", "請先選擇要刪除的縮寫")
            return
        cfg = self._abbrev_config_cache
        to_delete: set[str] = set()
        for iid in sel:
            try:
                abbrev = tree.item(iid, 'values')[0]
                to_delete.add(str(abbrev).lower())
            except Exception:
                continue
        if not to_delete:
            return
        if not messagebox.askyesno("縮寫速寫", f"確定刪除 {len(to_delete)} 筆縮寫？"):
            return
        cfg.items = [it for it in cfg.items
                     if str(it.get('abbrev', '')).lower() not in to_delete]
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()

    def _abbrev_edit_selected(self, event=None):
        tree = self._abbrev_tree
        sel = tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            abbrev = tree.item(iid, 'values')[0]
        except Exception:
            return
        cfg = self._abbrev_config_cache
        target = None
        for it in cfg.items:
            if str(it.get('abbrev', '')).lower() == str(abbrev).lower():
                target = it
                break
        if target is None:
            return
        self._open_abbrev_editor(target)

    def _open_abbrev_editor(self, item_ref):
        """彈出編輯視窗。item_ref 是 cfg.items 中的 dict（原地修改）。"""
        dlg = tk.Toplevel(self.root)
        dlg.title("編輯縮寫")
        dlg.transient(self.root)
        dlg.grab_set()
        try:
            _apply_tk_window_icon(dlg)
        except Exception:
            pass
        dlg.resizable(True, True)
        dlg.geometry("560x360")

        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill='both', expand=True)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(1, weight=1)

        ttk.Label(frm, text="縮寫:", font=("Microsoft JhengHei UI", 10)).grid(row=0, column=0, sticky='w', padx=(0, 6), pady=(0, 6))
        abbrev_var = tk.StringVar(value=str(item_ref.get('abbrev', '')))
        abbrev_entry = ttk.Entry(frm, textvariable=abbrev_var, font=("Consolas", 12), width=18)
        abbrev_entry.grid(row=0, column=1, sticky='ew', pady=(0, 6))

        ttk.Label(frm, text="展開內文:", font=("Microsoft JhengHei UI", 10)).grid(row=1, column=0, sticky='nw', padx=(0, 6))
        text_widget = tk.Text(frm, wrap='word', font=("Microsoft JhengHei UI", 11), height=8)
        text_widget.grid(row=1, column=1, sticky='nsew')
        text_widget.insert("1.0", str(item_ref.get('expansion', '')))

        scrollbar = ttk.Scrollbar(frm, orient='vertical', command=text_widget.yview)
        scrollbar.grid(row=1, column=2, sticky='ns')
        text_widget.configure(yscrollcommand=scrollbar.set)

        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(10, 0))

        def on_save():
            new_abbrev = abbrev_var.get()
            new_expansion = text_widget.get("1.0", "end-1c")
            cleaned, err = self._abbrev_validate_input(
                new_abbrev, new_expansion,
                ignore_dup=str(item_ref.get('abbrev', '')))
            if err:
                messagebox.showwarning("縮寫速寫", err, parent=dlg)
                return
            item_ref['abbrev'] = cleaned
            item_ref['expansion'] = new_expansion
            self._abbrev_save_and_reload()
            self._abbrev_refresh_tree()
            dlg.destroy()

        def on_cancel():
            dlg.destroy()

        ttk.Button(btn_frame, text="儲存", command=on_save).pack(side='right', padx=(6, 0))
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side='right')

        abbrev_entry.focus_set()

    def _abbrev_reset_defaults(self):
        if not messagebox.askyesno(
            "縮寫速寫",
            "確定要把所有縮寫還原成內建預設？（你目前自訂的全部會被覆蓋）"
        ):
            return
        cfg = self._abbrev_config_cache
        cfg.items = [dict(it) for it in ABBREV_DEFAULT_ITEMS]
        self._abbrev_save_and_reload()
        self._abbrev_refresh_tree()

    def _create_abbrev_tab(self, abbrev_tab):
        # 載入設定（首次啟動會自動寫入預設檔）
        try:
            cfg = ensure_abbrev_config_file(self._abbrev_settings_path())
        except Exception:
            logging.exception("[abbrev] 建立設定檔失敗，改用記憶體預設值")
            cfg = AbbrevConfig(
                enabled=False,
                skip_when_ime_active=True,
                preserve_trailing_space=True,
                items=[dict(it) for it in ABBREV_DEFAULT_ITEMS],
            )
        self._abbrev_config_cache = cfg

        # 控制變數（[2026-07-13 使用者] IME暫停/保留結尾空白/自動關閉其他縮寫軟體不再給勾選，固定開啟）
        self.abbrev_enabled_var = tk.BooleanVar(value=cfg.enabled)
        self.abbrev_new_abbrev_var = tk.StringVar()

        # [2026-06-15] 整頁可捲動:原本「動態日期 token」說明在最底,視窗不夠高時
        # 被截掉看不到下半。改與「設定」頁相同作法,用 Canvas 包一層可垂直捲動內容區。
        _abbrev_canvas = tk.Canvas(abbrev_tab, highlightthickness=0)
        _abbrev_sb = ttk.Scrollbar(abbrev_tab, orient="vertical",
                                   command=_abbrev_canvas.yview)
        _body = ttk.Frame(_abbrev_canvas)
        _body.bind("<Configure>", lambda e: _abbrev_canvas.configure(
            scrollregion=_abbrev_canvas.bbox("all")))
        _body_win = _abbrev_canvas.create_window((0, 0), window=_body, anchor="nw")
        _abbrev_canvas.bind("<Configure>", lambda e: _abbrev_canvas.itemconfig(
            _body_win, width=e.width))
        _abbrev_canvas.configure(yscrollcommand=_abbrev_sb.set)
        _abbrev_canvas.pack(side="left", fill="both", expand=True)
        _abbrev_sb.pack(side="right", fill="y")

        # 上方控制列
        ctrl_frame = ttk.LabelFrame(_body, text="總開關")
        ctrl_frame.pack(fill='x', pady=(0, 8))
        row1 = ttk.Frame(ctrl_frame)
        row1.pack(fill='x', padx=10, pady=(6, 2))
        ttk.Checkbutton(
            row1, text="啟用縮寫速寫（打縮寫 + 空白鍵自動展開）",
            variable=self.abbrev_enabled_var,
            command=self._abbrev_on_toggle,
        ).pack(side='left')
        self._abbrev_count_label = ttk.Label(
            row1, text=f"共 {len(cfg.items)} 筆", foreground="#607D8B")
        self._abbrev_count_label.pack(side='right')

        # [2026-07-13 使用者] 三項行為（中文組字中暫停、保留結尾空白、自動關閉其他縮寫
        # 軟體）啟用縮寫速寫後一律自動開啟；不再顯示勾選，也不顯示說明文字。
        # [AB-09 2026-09-03] 但「適用範圍」要講:縮寫掛的是全域鍵盤 hook,HIS 以外
        # (瀏覽器、記事本、Word…)本來就會展開。使用者回報「只有 HIS 有效」,實際是
        # 上面那個「中文組字中暫停」——它★依當前視窗的輸入法模式★判斷,而 Windows
        # 是逐視窗記住中/英模式的。這一行是回答那個困惑,不是把設定選項加回來。
        ttk.Label(
            ctrl_frame,
            text=("適用於所有程式（瀏覽器、記事本、Word 等），不限 HIS。"
                  "若某個視窗打了縮寫沒反應，多半是該視窗的輸入法在中文模式——"
                  "按 Shift 切成英數即可（中/英模式是逐視窗記憶的）。"),
            foreground="#607D8B", wraplength=560, justify="left",
        ).pack(anchor='w', padx=10, pady=(0, 6))

        # 縮寫列表
        list_frame = ttk.LabelFrame(_body, text="縮寫清單（雙擊可編輯）")
        list_frame.pack(fill='both', expand=True, pady=(0, 8))

        tree_container = ttk.Frame(list_frame)
        tree_container.pack(fill='both', expand=True, padx=8, pady=(6, 6))

        columns = ("abbrev", "expansion")
        tree = ttk.Treeview(tree_container, columns=columns, show='headings', height=12)
        tree.heading("abbrev", text="縮寫")
        tree.heading("expansion", text="展開內文")
        tree.column("abbrev", width=110, anchor='w', stretch=False)
        tree.column("expansion", width=560, anchor='w', stretch=True)
        ysb = ttk.Scrollbar(tree_container, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=ysb.set)
        tree.pack(side='left', fill='both', expand=True)
        ysb.pack(side='right', fill='y')
        tree.bind("<Double-1>", self._abbrev_edit_selected)
        self._abbrev_tree = tree

        btn_row = ttk.Frame(list_frame)
        btn_row.pack(fill='x', padx=8, pady=(0, 6))
        ttk.Button(btn_row, text="編輯選取", command=self._abbrev_edit_selected).pack(side='left')
        ttk.Button(btn_row, text="刪除選取", command=self._abbrev_delete_selected).pack(side='left', padx=(6, 0))
        # [新功能 2026-06-11] 匯出/匯入：方便換電腦搬縮寫設定
        ttk.Button(btn_row, text="匯出設定", command=self._abbrev_export_settings).pack(side='left', padx=(18, 0))
        ttk.Button(btn_row, text="匯入設定", command=self._abbrev_import_settings).pack(side='left', padx=(6, 0))
        ttk.Button(btn_row, text="重設為預設清單", command=self._abbrev_reset_defaults).pack(side='right')

        # 新增區塊
        add_frame = ttk.LabelFrame(_body, text="新增縮寫")
        add_frame.pack(fill='x', pady=(0, 8))
        add_inner = ttk.Frame(add_frame)
        add_inner.pack(fill='x', padx=10, pady=8)
        add_inner.columnconfigure(1, weight=1)

        ttk.Label(add_inner, text="縮寫:", font=("Microsoft JhengHei UI", 10)).grid(
            row=0, column=0, sticky='w', padx=(0, 6))
        abbrev_entry = ttk.Entry(
            add_inner, textvariable=self.abbrev_new_abbrev_var,
            font=("Consolas", 12), width=14)
        abbrev_entry.grid(row=0, column=1, sticky='w', pady=(0, 4))

        ttk.Label(add_inner, text="展開內文:", font=("Microsoft JhengHei UI", 10)).grid(
            row=1, column=0, sticky='nw', padx=(0, 6), pady=(4, 0))
        expansion_text = tk.Text(
            add_inner, wrap='word', height=4,
            font=("Microsoft JhengHei UI", 11))
        expansion_text.grid(row=1, column=1, sticky='ew', pady=(4, 4))
        self.abbrev_new_expansion_text = expansion_text

        ttk.Button(add_inner, text="加入清單", command=self._abbrev_add_item).grid(
            row=2, column=1, sticky='e', pady=(4, 0))

        # token 說明區
        hint_frame = ttk.LabelFrame(_body, text="動態日期 token（可寫在「展開內文」裡）")
        hint_frame.pack(fill='x', pady=(0, 8))
        hint_text = (
            "  da        → 今日日期（斜線），例：(2026/5/27)\n"
            "  da1       → 現在時間，例：23:34\n"
            "  da2       → 今日日期 + 現在時間，例：(2026/5/27) 23:34\n"
            "  da+N      → 今日 + N 天（斜線），例：da+7 → (2026/6/3)\n"
            "  da-N      → 今日 - N 天（斜線），例：da-21 → (2026/5/6)\n"
            "  da_zh     → 今日日期（中文），例：2026年5月27日\n"
            "  da_zh+N   → 今日 + N 天（中文），例：da_zh+7 → 2026年6月3日\n"
            "  da_zh-N   → 今日 - N 天（中文），例：da_zh-21 → 2026年5月6日\n"
            "\n"
            "  - 觸發方式：打縮寫後直接按「空白鍵」自動展開。\n"
            "  - 大小寫不敏感（DA / Da / dA / da 都可以）。\n"
            "  - 中文輸入法組字中會盡量自動暫停；若仍誤觸，可暫時取消上方\n"
            "    「啟用縮寫速寫」即可。"
        )
        ttk.Label(hint_frame, text=hint_text, justify='left', foreground="#37474F",
                  font=("Consolas", 10)).pack(anchor='w', padx=10, pady=8)

        # 列表填資料
        self._abbrev_refresh_tree()

        # 滑鼠滾輪:整頁捲動;游標在縮寫清單(tree)上時改捲動清單本身。
        def _abbrev_wheel(event):
            _abbrev_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        self._bind_mousewheel_recursive(abbrev_tab, _abbrev_wheel)

        def _tree_wheel(event):
            tree.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        tree.bind("<MouseWheel>", _tree_wheel)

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
        self.promo_img_path = os.path.join(SETTINGS_DIR, "promo_poster.jpg")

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

    def _blackout_now(self) -> None:
        """[2026-07-31 使用者] 設定頁的「立即黑螢幕」按鈕。

        ★只講回讀到的事★ `ScreenBlackout.show()` 回的是【視窗真的 mapped 了沒】，
        不是「我送出了指令」。沒黑成功一定要說出來 —— 否則使用者按了按鈕、螢幕沒
        變黑、程式卻一聲不吭（這正是舊版 SC_MONITORPOWER 「log 說關了、實機沒關」
        查了兩次都查不出來的那個形狀）。

        自動化執行中不黑屏：主程式有「螢幕擷取 + OCR」的路徑（F2/F3 照光卡號），
        topmost 黑視窗會讓它擷到全黑。這時要告訴使用者為什麼沒反應。
        """
        bo = _screen_blackout
        if bo is None:
            messagebox.showwarning(
                "無法黑螢幕",
                "黑幕元件沒有初始化成功（啟動時的錯誤請見 automation_ui.log）。",
                parent=self.root)
            return
        if bool(getattr(self, "_subsystem_running", False)):
            messagebox.showinfo(
                "暫時無法黑螢幕",
                "目前正在執行自動化流程（螢幕擷取/OCR 會擷到全黑），"
                "等它跑完再按一次。",
                parent=self.root)
            return
        try:
            shown = bool(bo.show())
        except Exception:
            logging.warning("[黑幕] 手動觸發失敗", exc_info=True)
            shown = False
        if shown:
            logging.info("[黑幕] 使用者按下「立即黑螢幕」→ 已顯示（回讀 ismapped=True）")
            return
        logging.warning("[黑幕] 使用者按下「立即黑螢幕」→ 沒有顯示出來")
        messagebox.showwarning(
            "黑螢幕沒有出現",
            "已嘗試蓋上黑色畫面，但回讀確認它【沒有顯示出來】。\n"
            "詳細原因請見 automation_ui.log 的 [黑幕] 訊息。",
            parent=self.root)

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

        global DOCTORS, DOCTOR_NAMES
        DOCTORS = self.doctors_list
        DOCTOR_NAMES = [d["name"] for d in DOCTORS]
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

    def _create_calendar_grid(self, parent_frame, num_weeks=2, is_future=False):
        calendar_widgets = {}
        weekdays = ["週一", "週二", "週三", "週四", "週五", "週六"]
        
        is_low_res = self.screen_height <= 1024
        base_font_size = self.f_sm - 1 if is_low_res else self.f_sm
        header_font_size = base_font_size
        FIXED_SLOTS = 4

        session_styles = {
            "上午": ("【☀上午】", "#E65100"),
            "下午": ("【☁下午】", "#0277BD"),
            "晚上": ("【☾晚上】", "#37474F")
        }
        
        for i in range(6): 
            parent_frame.grid_columnconfigure(i, weight=1, uniform="col")
            ttk.Label(parent_frame, text=weekdays[i], style="Header.TLabel").grid(row=0, column=i, sticky="nsew", padx=1, pady=1)
        
        parent_frame.grid_rowconfigure(0, weight=0) 
        for i in range(1, num_weeks + 1): 
            parent_frame.grid_rowconfigure(i, weight=1, uniform="row")
        
        for week in range(num_weeks):
            for day_idx in range(6):
                cell_key = (week, day_idx)
                cell_frame = ttk.Frame(parent_frame, borderwidth=1, relief="groove")
                cell_frame.grid(row=week + 1, column=day_idx, sticky="nsew", padx=0, pady=0)
                
                cell_frame.columnconfigure(0, weight=1)
                cell_frame.rowconfigure(1, weight=1) 
                
                date_label = ttk.Label(cell_frame, text="", style="Date.TLabel")
                date_label.grid(row=0, column=0, sticky="nw", padx=2, pady=(1,0))
                
                content_frame = tk.Frame(cell_frame, bg="white")
                content_frame.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
                
                # --- [優化核心] 預先渲染物件池 (Object Pool)，拒絕後續重複摧毀重建 ---
                sessions_ui = {}
                for session_name in ["上午", "下午", "晚上"]:
                    header_text, header_fg = session_styles.get(session_name)
                    header_frame = tk.Frame(content_frame, bg="white")
                    header_frame.pack(fill="x", pady=(2, 0))
                    tk.Label(header_frame, text=header_text, fg=header_fg, bg="white",
                                font=("Microsoft JhengHei UI", header_font_size, "bold"), anchor="center").pack(fill="x", pady=0)
                    
                    slots = []
                    for _ in range(FIXED_SLOTS):
                        card = tk.Frame(content_frame, bg="white")
                        card.pack(fill="x", pady=0, ipadx=1)
                        card.columnconfigure(0, weight=1); card.columnconfigure(1, weight=0)
                        
                        name_lbl = tk.Label(card, text=" ", bg="white", fg="#333333", 
                                    font=("Microsoft JhengHei UI", base_font_size, "bold"), anchor="w")
                        name_lbl.grid(row=0, column=0, sticky="w", padx=(2,0))
                        
                        status_lbl = tk.Label(card, text=" ", bg="white", fg="#333333", 
                                    font=("Microsoft JhengHei UI", base_font_size))
                        status_lbl.grid(row=0, column=1, sticky="e", padx=(0,2))
                        
                        slots.append({"card": card, "name_lbl": name_lbl, "status_lbl": status_lbl})
                    
                    sessions_ui[session_name] = slots
                
                calendar_widgets[cell_key] = {
                    "frame": cell_frame, 
                    "date_label": date_label, 
                    "content_frame": content_frame,
                    "sessions_ui": sessions_ui,
                    "_render_signature": None
                }
        return calendar_widgets

    @staticmethod
    def _appt_item_session_ext(appt_item):
        if isinstance(appt_item, dict):
            return appt_item.get('session', ''), _appt_dict_ext_branch(appt_item)
        parts = appt_item.split('|')
        status_part = parts[0]
        session_name = status_part.split(':')[0]
        ext_branch = None
        for p in parts[1:]:
            if p.startswith("Ext:"):
                val = p.split(":", 1)[1]
                if val in ("1", "east"):
                    ext_branch = "east"
                elif val == "auh":
                    ext_branch = "auh"
                elif val == "huihe":
                    ext_branch = "huihe"
                elif val == "huisheng":
                    ext_branch = "huisheng"
                elif val == "tcmc":
                    ext_branch = "tcmc"
        return session_name, ext_branch

    def _doctor_has_other_ext_on_weekday(self, doc_no, doc_name, weekday_idx, session_name, exclude_date):
        """是否曾在其他同日（同 weekday）、非 exclude_date 的資料中出現東區該診別。"""
        for lookup in (doc_no, doc_name):
            data = self.all_doctors_data.get(lookup)
            if not data or not isinstance(data, dict) or 'error' in data:
                continue
            for dkey, items in data.items():
                if not isinstance(dkey, date) or dkey.weekday() != weekday_idx or dkey == exclude_date:
                    continue
                for item in items:
                    sn, ext = self._appt_item_session_ext(item)
                    if sn == session_name and ext == "east":
                        return True
        return False

    def _update_grid_data(self, start_date, target_widgets, num_weeks, is_future=False):
        today_date = date.today()
        now = datetime.now()
        now_time = now.time()
        is_low_res = self.screen_height <= 1024

        base_font_size = self.f_sm - 1 if is_low_res else self.f_sm
        FIXED_SLOTS = 4

        # [2026-08-06 外審 P1-01] 只取【已啟用】的醫師門檻表(共用註冊表,與遠期
        # 背景掃描、優先刷新同一份來源)。舊版在這裡硬列四位、又在下面各寫一條
        # `elif doc_name == "X" and self.alert_x_enabled.get()`,新增醫師必漏。
        doctor_threshold_maps = self._enabled_doctor_threshold_maps()

        time_morning_end = dt_time(12, 0)
        time_afternoon_end = dt_time(17, 0)
        time_night_end = dt_time(21, 0)

        # [優化] 移出內層迴圈：每次 refresh 只建一次，而非每個格子(12次)都重建
        current_order = [d['name'] for d in self.doctors_list]
        order_map = {name: i for i, name in enumerate(current_order)}

        # [perf r5] 東區休診推論索引：每次 refresh 只全掃一次建索引(取代每格重掃整月，
        # 見 _build_east_weekday_index 上方說明)。只在顯示東區時才建。
        east_weekday_index = (
            _build_east_weekday_index(self.all_doctors_data, self._appt_item_session_ext)
            if self.show_external_clinics.get() else {}
        )

        for week in range(num_weeks):
            for day_idx in range(6):
                current_date = start_date + timedelta(days=(week * 7) + day_idx)
                cell = target_widgets.get((week, day_idx))
                if not cell: continue
                
                date_text = current_date.strftime("%m/%d")

                if not is_future and current_date < today_date:
                    if cell.get("_past_rendered"):
                        continue
                    # [優化] 隱藏外層，不再暴力摧毀子物件
                    cell["content_frame"].grid_remove()
                    cell["frame"].config(style="NoAppt.TFrame")
                    cell["date_label"].config(text=date_text, style="Past.Date.TLabel")
                    cell["_past_rendered"] = True
                    continue
                else:
                    if cell.get("_past_rendered", True):
                        cell["content_frame"].grid() # 恢復顯示
                        cell["_past_rendered"] = False

                if not is_future and current_date == today_date:
                    date_label_text = f"{date_text} [今日]"
                    date_label_style = "Today.Date.TLabel"
                    frame_style = "Today.TFrame"
                else:
                    date_label_text = f"{date_text}"
                    date_label_style = "Date.TLabel"
                    frame_style = None

                display_data = {"上午": {}, "下午": {}, "晚上": {}}; weekday_idx = current_date.weekday()
                
                show_ext_clinics = self.show_external_clinics.get()
                for doc_info in self.doctors_list:
                    doc_name = doc_info['name']
                    doc_no = str(doc_info['doc_no'])
                    doc_order_idx = order_map.get(doc_name, 99)

                    doc_data = self.all_doctors_data.get(doc_no)
                    if not doc_data: doc_data = self.all_doctors_data.get(doc_name)
                    
                    if doc_data and isinstance(doc_data, dict) and 'error' not in doc_data and current_date in doc_data:
                        for appt_item in doc_data[current_date]:
                            if isinstance(appt_item, dict):
                                session_name   = appt_item.get('session', '')
                                ext_branch     = _appt_dict_ext_branch(appt_item)
                                raw_count      = appt_item.get('count', 0)
                                room           = appt_item.get('room', '')
                                is_stopped_signup = appt_item.get('is_stopped', False)
                                status_text    = str(raw_count)
                                if isinstance(raw_count, int):
                                    status_text += "人"
                            else:
                                parts = appt_item.split('|')
                                status_part = parts[0]
                                ext_branch = None
                                is_stopped_signup = False
                                room = ""
                                for p in parts[1:]:
                                    if p.startswith("Ext:"):
                                        val = p.split(":", 1)[1]
                                        if val in ("1", "east"):
                                            ext_branch = "east"
                                        elif val == "auh":
                                            ext_branch = "auh"
                                        elif val == "huihe":
                                            ext_branch = "huihe"
                                        elif val == "huisheng":
                                            ext_branch = "huisheng"
                                        elif val == "tcmc":
                                            ext_branch = "tcmc"
                                    if p.startswith("Rm:"):   room = p.split(":")[1]
                                    if p.startswith("Stop:"): is_stopped_signup = (p.split(":")[1] == "1")
                                session_name = status_part.split(':')[0]
                                status_text  = status_part.split(':')[1].strip()

                            if ext_branch and not show_ext_clinics:
                                continue

                            if session_name in display_data:
                                is_self_paid = self._master_schedule_self_paid.get((doc_name, weekday_idx, session_name), False)
                                slot_key = (doc_name, ext_branch)

                                tag = 'normal'
                                is_timeout = False
                                if not is_future and current_date == today_date:
                                    if (session_name == "上午" and now_time > time_morning_end) or (session_name == "下午" and now_time > time_afternoon_end) or (session_name == "晚上" and now_time > time_night_end):
                                        status_text = self._calendar_today_session_ended_text(doc_name, session_name)
                                        tag = "session_past"
                                        is_timeout = True

                                if not is_timeout:
                                    if "休診" in status_text or "停診" in status_text: tag = 'dayoff'
                                    elif "已額滿" in status_text: tag = 'full'
                                    elif "截止" in status_text: tag = 'past_time'
                                    else:
                                        if is_stopped_signup:
                                            tag = 'full'
                                            if "人" in status_text and "(止掛)" not in status_text:
                                                status_text += "(止掛)"
                                            elif "人" not in status_text: 
                                                status_text += "(止掛)"

                                        try:
                                            count_match = _RE_COUNT_DIGIT.search(status_text)
                                            if count_match:
                                                count = int(count_match.group(1))
                                                if (not is_future) and current_date == today_date:
                                                    sample_key = (doc_name, session_name)
                                                    samples = self._live_count_samples[sample_key]
                                                    now_ts = time.time()
                                                    if (not samples) or abs(samples[-1][1] - count) >= 1 or (now_ts - samples[-1][0]) >= 300:
                                                        samples.append((now_ts, count))
                                                
                                                alert_threshold = None 
                                                full_threshold = None
                                                session_key = (weekday_idx, session_name)
                                                
                                                # [2026-08-06 外審 P1-01] 由註冊表查表取代逐位 if/elif。
                                                # doctor_threshold_maps 已只含【啟用】的醫師,查得到就是該提醒。
                                                _tmap = doctor_threshold_maps.get(doc_name)
                                                if _tmap and session_key in _tmap:
                                                    full_threshold = int(_tmap[session_key])
                                                    alert_threshold = full_threshold - 10
                                                
                                                if full_threshold is not None and count >= full_threshold: 
                                                    tag = 'full'
                                                
                                                if alert_threshold is not None and tag not in ('full', 'dayoff', 'no_clinic', 'session_past') and count >= alert_threshold: 
                                                    tag = 'alert'

                                                if tag == 'full' and not is_future and not is_stopped_signup:
                                                    # [R2-P2-01 B案] 設定無法證明版本 → 暫停止掛提醒
                                                    #   (在 claim 之前擋:不佔提醒次數,復原完成自動恢復)。
                                                    if _stop_alerts_suspended_reason():
                                                        pass
                                                    elif full_threshold is not None:
                                                        notify_key = f"{current_date}_{session_name}_{doc_name}_{ext_branch or 'main'}"
                                                        should_notify = False
                                                        notify_level = 0
                                                        with self._alert_state_lock:
                                                            if (not self._alert_popup_active[notify_key]) and self.alert_frequency[notify_key] < 2:
                                                                self._alert_popup_active[notify_key] = True
                                                                self.alert_frequency[notify_key] += 1
                                                                should_notify = True
                                                                notify_level = self.alert_frequency[notify_key]
                                                        if should_notify:
                                                            logging.info(f"[ALERT TRIGGERED] {doc_name} {session_name} count {count} >= {full_threshold}")
                                                            diff = int(count) - int(full_threshold)
                                                            if diff >= 0:
                                                                diff_text = f"距離門檻已超過 {diff} 人"
                                                            else:
                                                                diff_text = f"距離門檻差 {-diff} 人"
                                                            level_prefix = "【第一次提醒】" if notify_level == 1 else "【第二次加強提醒】"
                                                            # 詳細通知(toast 與 email 共用):年/月/日(週X)、早上/下午/晚上、
                                                            # 醫師、診間(例 101/102/103)、目前人數。依需求不寫預設/止掛門檻人數。
                                                            _sess_label = {"上午": "早上"}.get(session_name, session_name)
                                                            _wd = "一二三四五六日"[current_date.weekday()]
                                                            _date_str = (f"{current_date.year}/{current_date.month}/"
                                                                         f"{current_date.day}(週{_wd})")
                                                            _branch_suffix = (_EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch, "")
                                                                              if ext_branch else "")
                                                            # _RE_ROOM 擷取的 room 已含「診」(如 101診);僅缺時才補,避免「101診診」。
                                                            # [2026-06-19] 掛號資料沒帶診間時(如張廖年峰),回填 reg64 門診動態
                                                            # 即時抓到的診間(同醫師同時段)。止掛當下診間燈亮著、reg64 有在輪詢,
                                                            # snapshot 多半有值;仍取不到才顯示「(診間未提供)」。
                                                            _room = room
                                                            if not _room:
                                                                with self._reg64_cache_lock:
                                                                    _snap = self._reg64_public_snapshot.get(
                                                                        (doc_name, session_name))
                                                                if _snap and _snap.get("room"):
                                                                    _room = str(_snap["room"])
                                                            _room_label = ((_room if "診" in _room else f"{_room}診")
                                                                           if _room else "(診間未提供)")
                                                            _where = f"{doc_name}醫師 {_room_label}{_branch_suffix}"
                                                            msg = (f"{level_prefix}\n"
                                                                   f"{_date_str} {_sess_label}\n"
                                                                   f"{_where}\n"
                                                                   f"目前掛號 {count} 人")
                                                            # ★[外審第 2 輪 P2] 止掛提醒有【兩條】路徑★
                                                            #   我上一版只標註了遠期那條(_dispatch_future_stop_alert_inner)，
                                                            #   本週行事曆這條原封不動 —— 同一個偽造的數字換條路
                                                            #   就又變回「看起來已驗證」。兩條都要標。
                                                            # [外審 R3-P2-02] 明文 HTTP 與「未驗證憑證的 HTTPS」都要標,
                                                            #   兩者的實際保證不同,句子也不同(見 transport_note)。
                                                            _note = transport_note(ext_branch)
                                                            if _note:
                                                                msg += "\n\n" + _note
                                                            # DND 邏輯改動 (2026-05-18)：
                                                            # 原本 DND 時直接 continue → toast 跟 email 都被擋掉，導致使用者
                                                            # 醒來完全不知道半夜門檻爆掉。改成：DND 只抑制 toast (避免半夜
                                                            # 跳訊息打擾)，email 仍然寄 (醒來就能在信箱看到)。
                                                            is_dnd = self._is_notification_suppressed_now()
                                                            if is_dnd:
                                                                self._dnd_suppressed_count += 1
                                                                # [MN-06] DND 只抑制 toast;email 是否真的會寄取決於 level 與是否已寄過
                                                                # (見 _notify_worker 的 MN-01/02)。狀態文字須據實——第二次提醒若前次
                                                                # 已成功寄出,這次純略過(不再寄信),顯示「僅寄 email」會誤導。
                                                                # _notify_worker 實際會寄 email 的充要條件=「此 notify_key 尚未成功寄過」
                                                                # (lvl==1 未寄過才寄;lvl==2 也只在未寄過時補寄)。狀態文字據此判斷,
                                                                # 涵蓋:重啟後記憶體 frequency 歸零→首觸發 lvl=1,但持久化記錄顯示已寄過
                                                                # → worker 其實跳過不寄,狀態就不能再說「僅寄 email」。
                                                                _will_email = not self._has_alert_email_been_sent(notify_key)
                                                                if _will_email:
                                                                    self.status_text.set(f"狀態: 勿擾時段，僅寄 email（{doc_name}{session_name}，{diff_text}）")
                                                                    logging.info(f"[ALERT DND] toast 抑制但 email 仍寄 {doc_name} {session_name} count={count} threshold={full_threshold} {diff_text}")
                                                                else:
                                                                    self.status_text.set(f"狀態: 勿擾時段，第二次提醒略過（{doc_name}{session_name}，前次已寄）")
                                                                    logging.info(f"[ALERT DND] 第二次提醒略過(前次已寄,僅抑制 toast) {doc_name} {session_name} count={count} {diff_text}")
                                                            _dnd_tag = "【夜間勿擾】" if is_dnd else ""
                                                            # 主旨同樣帶日期/時段/診間/醫師/目前人數,不寫門檻人數
                                                            alert_subject = (
                                                                f"【止掛提醒】{_dnd_tag}{_date_str} {_sess_label} "
                                                                f"{_where} 目前 {count} 人")
                                                            def _notify_worker(nk=notify_key, m=msg,
                                                                                subj=alert_subject,
                                                                                lvl=notify_level, dnd=is_dnd):
                                                                try:
                                                                    # [MN-01] email 先寄,再跳通知。原本先跳阻塞式 MessageBox 再寄信 →
                                                                    # 診間無人按掉彈窗時 email 被卡住;期間程式被關(daemon 緒死)→
                                                                    # 該信永遠沒寄也沒記錄。寄信擺前面確保不被 UI 阻塞/中止。
                                                                    # email：DND 也寄(第一次提醒)。
                                                                    # [2026-06-15] 跨重啟去重:寄前查持久化記錄,已寄過就跳過
                                                                    # (避免重開程式/刷新人數重複寄同一診次的信);寄成功才記錄。
                                                                    # [MN-02] 第二次加強提醒(lvl=2)原本一律不寄 → 第一次遇 SMTP 暫時
                                                                    # 故障失敗後當天整診次零封信。改成:前次已成功寄出者 lvl=2 仍只跳
                                                                    # 通知(不重複信);前次未成功者,lvl=2 給一次補寄機會。
                                                                    # [codex 2026-07-17] 改走共用的原子 claim:同時擋掉「已寄過」與
                                                                    # 「另一條路徑(遠期背景掃描)正在寄」。原本「先查已寄、再寄」是
                                                                    # 非原子的,兩條路徑會同時看到還沒寄 → 同一診次寄兩封。
                                                                    # claim 失敗即代表已寄過或正在寄 → 不寄(涵蓋舊 lvl==2 的語意:
                                                                    # 前次寄失敗沒留記號 → claim 會成功 → 仍有補寄機會)。
                                                                    if self._claim_alert_email(nk):
                                                                        try:
                                                                            rcpts = list(self.alert_email_recipients)
                                                                            if not rcpts:
                                                                                _warn_alert_has_no_recipients("行事曆止掛通知")
                                                                            if rcpts:
                                                                                _res = _send_alert_email_via_smtp(
                                                                                    subj, m, rcpts,
                                                                                    business_key=f"alert:{nk}",
                                                                                    durable_body=True)
                                                                                # ★[#71] 「結果不明」不可以寫【永久】記號★
                                                                                #   回查會把它收斂成「其實沒寄到」,而永久記號會贏
                                                                                #   → 那一則永遠不會再寄。改記暫時性抑制。
                                                                                if _res and getattr(_res, "unknown", False):
                                                                                    self._mark_alert_email_pending(nk, _res)
                                                                                elif _res:
                                                                                    self._mark_alert_email_sent(nk)
                                                                        except Exception:
                                                                            logging.warning("止掛提醒寄信例外", exc_info=True)
                                                                        finally:
                                                                            self._release_alert_email_claim(nk)
                                                                    else:
                                                                        logging.info("[ALERT] 止掛信已寄出或正在寄,跳過重寄：%s", nk)
                                                                    # toast 只在非 DND 時跳;優先用非阻塞 winotify,失敗才 fallback
                                                                    # 阻塞式 MessageBox(MN-01:即使 fallback,email 已在上面寄完)。
                                                                    if not dnd:
                                                                        if not show_winotify_toast("止掛提醒", m):
                                                                            show_windows_notification("止掛提醒", m)
                                                                finally:
                                                                    with self._alert_state_lock:
                                                                        self._alert_popup_active[nk] = False
                                                            # [v10] 防 latch：start() 失敗（thread 耗盡等）會讓 gate
                                                            # 永久卡 True → 該診次當天不再提醒。失敗即重置 gate。
                                                            try:
                                                                threading.Thread(target=_notify_worker, name="NotifyThread", daemon=True).start()
                                                            except Exception:
                                                                logging.exception("[ALERT] NotifyThread 啟動失敗，重置 gate 避免永久卡死")
                                                                with self._alert_state_lock:
                                                                    self._alert_popup_active[notify_key] = False
                                        except Exception as e: 
                                            logging.error(f"Error checking threshold: {e}")
                                
                                display_name = doc_name
                                _suf = _EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch)
                                if _suf:
                                    display_name += _suf
                                elif room:
                                    display_name += f"({_overview_room_label(room)})"
                                if is_self_paid: display_name += "*"
                                
                                # 排序：(1) 非休診列優先，休診／無門診列一律置底
                                # (2) A101→A102→A103→本院其他→分院；分院內：東區→亞大→惠和→惠盛→其他→老人醫院 (3) 醫師清單順序
                                is_dayoff_row = (
                                    tag in ("dayoff", "no_clinic")
                                    or ("休診" in status_text)
                                    or ("停診" in status_text)
                                )
                                dayoff_tier = 1 if is_dayoff_row else 0
                                if ext_branch:
                                    zone_bucket = len(_OVERVIEW_PRIMARY_ROOMS) + 1   # 分院最後
                                    brank = _calendar_branch_sort_rank(ext_branch)
                                elif room in _OVERVIEW_PRIMARY_ROOMS:
                                    zone_bucket = _OVERVIEW_PRIMARY_ROOMS.index(room)  # A101→0 A102→1 A103→2
                                    brank = 0
                                else:
                                    zone_bucket = len(_OVERVIEW_PRIMARY_ROOMS)       # 本院其他診間
                                    brank = 0
                                sort_key = (dayoff_tier, zone_bucket, brank, doc_order_idx)
                                
                                display_data[session_name][slot_key] = (display_name, status_text, tag, sort_key)
                
                for doc_name, session_name, is_self_paid in self._master_schedule_by_weekday.get(weekday_idx, ()):
                    key_main = (doc_name, None)
                    if key_main not in display_data[session_name]:
                        status_text = "休診"
                        tag = "no_clinic"
                        if not is_future and current_date == today_date:
                            if (session_name == "上午" and now_time > time_morning_end) or (session_name == "下午" and now_time > time_afternoon_end) or (session_name == "晚上" and now_time > time_night_end):
                                status_text = self._calendar_today_session_ended_text(doc_name, session_name)
                                tag = "session_past"
                        
                        suffix = "*" if is_self_paid else ""
                        # 主院預設列無掛號資料＝休診：置底；區域視為本院其他診間
                        sort_key = (1, len(_OVERVIEW_PRIMARY_ROOMS), 0, order_map.get(doc_name, 99))
                        display_data[session_name][key_main] = (doc_name + suffix, status_text, tag, sort_key)

                # 東區慣例推論：其他「同星期幾」曾出現東區同診別，當日卻無東區列時，補「休診」(與網頁未列東區休診之情形)
                if show_ext_clinics:
                    for doc_info in self.doctors_list:
                        doc_name = doc_info['name']
                        doc_no = str(doc_info['doc_no'])
                        for session_name in ("上午", "下午", "晚上"):
                            key_ext = (doc_name, "east")
                            if key_ext in display_data[session_name]:
                                continue
                            # [perf r5] O(1) 索引查詢取代每格重掃整月(語意等價，見上方索引建置)
                            if not _east_index_has_other(
                                east_weekday_index, doc_no, doc_name,
                                weekday_idx, session_name, current_date
                            ):
                                continue
                            display_data[session_name][key_ext] = (
                                doc_name + "(東區分院)",
                                "休診",
                                "dayoff",
                                (1, len(_OVERVIEW_PRIMARY_ROOMS) + 1, 0, order_map.get(doc_name, 99)),
                            )

                has_content = False
                render_signature = []
                prepared_session_states = {}
                
                # 先為整格建立簽章；若完全沒變，直接跳過整格更新
                for session_name in ["上午", "下午", "晚上"]:
                    items = display_data.get(session_name, {})
                    if items: has_content = True
                    sorted_clinics = sorted(
                        items.items(),
                        key=lambda item: item[1][3],
                    )
                    render_signature.append((session_name, tuple((clinic[0], clinic[1], clinic[2]) for _, clinic in sorted_clinics[:FIXED_SLOTS])))
                    prepared_states = []
                    for _idx, (_doc_name_key, clinic_data) in enumerate(sorted_clinics[:FIXED_SLOTS]):
                        final_name, status_text, tag, _ = clinic_data

                        # 一般列白底；休診用淡灰底標記；逾時與一般列同白底（不另套色票）
                        default_bg = "white"
                        bg_color = default_bg
                        fg_color = "#333333"
                        if tag == 'full':
                            bg_color = "#FFEBEE"
                            fg_color = "#C62828"
                        elif tag == 'alert':
                            bg_color = "#FFF3E0"
                            fg_color = "#EF6C00"
                        elif tag in ('dayoff', 'no_clinic'):
                            bg_color = "#ECEFF1"
                            fg_color = "#90A4AE"
                        elif tag in ('past_time', 'session_past'):
                            bg_color = "white"
                            fg_color = "#333333"

                        font_style = ("Microsoft JhengHei UI", base_font_size)
                        if any(char.isdigit() for char in status_text):
                            font_style = ("Arial", base_font_size, "bold")
                        prepared_states.append((final_name, status_text, bg_color, fg_color, font_style))
                    while len(prepared_states) < FIXED_SLOTS:
                        prepared_states.append((" ", " ", "white", "#333333", ("Microsoft JhengHei UI", base_font_size)))
                    prepared_session_states[session_name] = prepared_states

                if frame_style is None:
                    frame_style = "HasAppt.TFrame" if has_content else "NoAppt.TFrame"

                final_signature = (
                    date_label_text,
                    date_label_style,
                    frame_style,
                    tuple(render_signature),
                )
                if cell.get("_render_signature") == final_signature:
                    continue
                    
                # --- [優化核心] 只對有變化的格子套用 UI 狀態 ---
                for session_name in ["上午", "下午", "晚上"]:
                    slots_ui = cell["sessions_ui"][session_name]
                    for i, slot_state in enumerate(prepared_session_states[session_name]):
                        slot = slots_ui[i]
                        _apply_calendar_slot_state_to(slot, *slot_state)

                cell["date_label"].config(text=date_label_text, style=date_label_style)
                if cell["frame"].cget("style") != frame_style:
                    cell["frame"].config(style=frame_style)

                cell["_render_signature"] = final_signature

    def _schedule_refresh(self):
        """[修正] 節流 (Debounce)：160ms 內多次資料到達只觸發一次重繪，避免多位醫師觸發多次全重繪"""
        if getattr(self, '_shutting_down', False):
            return
        if not self._refresh_pending:
            self._refresh_pending = True
            self.root.after(160, self._do_deferred_refresh)

    def _do_deferred_refresh(self):
        self._refresh_pending = False
        if getattr(self, '_shutting_down', False):
            return
        self.refresh_all_calendars()

    def _schedule_save_cache(self, filename, data):
        """節流 (Debounce)：500ms 內多次資料到達只寫最後一份資料。"""
        if getattr(self, '_shutting_down', False):
            return
        self._save_cache_latest[filename] = data
        if not self._save_cache_pending.get(filename):
            self._save_cache_pending[filename] = True
            self.root.after(500, lambda: self._do_deferred_save_cache(filename))

    def _do_deferred_save_cache(self, filename):
        self._save_cache_pending[filename] = False
        data = self._save_cache_latest.pop(filename, None)
        if getattr(self, '_shutting_down', False):
            return
        if data is None:
            return
        # [效能] data 可為 thunk(callable)：把昂貴的快照(deepcopy 整份門診資料)延後到
        # 真正寫檔這一刻才做一次，避免 500ms debounce 視窗內每則訊息都先 deepcopy 又被丟棄。
        if callable(data):
            try:
                data = data()
            except Exception:
                logging.exception("[save_cache] 快照 thunk 失敗: %s", filename)
                return
            if data is None:
                return
        self._save_cache(filename, data)

    def _duty_cache_mem_ensure(self) -> dict[str, Any]:
        """值班資訊 UI 用記憶體快取（啟動時自檔案載入一次）。"""
        if not hasattr(self, "_duty_cache_mem"):
            self._duty_cache_mem = load_json_dict(
                get_conf_path("cache_duty_info.json"), {}, merge_defaults=False)
        return self._duty_cache_mem

    def process_ui_queue(self):
        """[修正] 合併 UI 訊息處理 + Log 輪詢為單一迴圈，減少 root.after() 排程次數"""
        if getattr(self, '_shutting_down', False):
            return
        had_work = False
        try:
            for _ in range(250):
                try:
                    msg = self.ui_queue.get_nowait()
                except Empty:
                    break
                had_work = True
                match msg:
                    case UiToggleFloatingClinicMessage():
                        self._toggle_floating_clinic()
                    case UiStatusMessage(text=t):
                        self.status_text.set(t)
                    case UiRefreshTickMessage(doctor_name=doc_name):
                        tick_generation = getattr(msg, "refresh_gen", None)
                        lifecycle = getattr(self, "_refresh_lifecycle", None)
                        if (lifecycle is not None
                                and not lifecycle.accepts_message(tick_generation)):
                            continue
                        self._refresh_progress_done = getattr(self, '_refresh_progress_done', 0) + 1
                        total = getattr(self, '_refresh_progress_total', 0)
                        self._pending_refresh_tick_ui = (
                            self._refresh_progress_done, total, doc_name, tick_generation)
                        if getattr(self, '_refresh_tick_after_id', None):
                            try:
                                self.root.after_cancel(self._refresh_tick_after_id)
                            except Exception:
                                logging.debug("after_cancel refresh_tick 失敗", exc_info=True)
                        self._refresh_tick_after_id = self.root.after(240, self._flush_refresh_tick_ui)
                    case UiAlertInfoMessage(title=title, msg=amsg, need_restart=need_restart):
                        self._show_notice(title, amsg, level="info", auto_close_ms=5000 if not need_restart else 2000)
                        if need_restart:
                            # [MG-02] 不再無條件 2 秒後硬砍;改走閘門:熱鍵自動化進行中會延後到閒置才重啟,
                            # 避免把 daemon 熱鍵緒在指令中間切斷(醫令殘碼/同意書半開)。
                            self.root.after(2000, self._restart_when_hotkey_idle)
                    case UiAlertErrorMessage(title=title, msg=emsg):
                        self._show_notice(title, emsg, level="error", auto_close_ms=7000)
                    case UiClinicDataMessage(doctor_name=doctor_name, data=appointment_data,
                                            is_live_final=is_live_final):
                        # ★[外審 SB #2] 殭屍 worker 的過期資料不得覆蓋新資料★
                        #   被 age takeover 接管的那一輪醒來後仍會把舊掛號數丟進
                        #   佇列;世代不符就整筆丟棄(None=非 refresh 來源,照收)。
                        _mgen = getattr(msg, "refresh_gen", None)
                        lifecycle = getattr(self, "_refresh_lifecycle", None)
                        if (lifecycle is not None
                                and not lifecycle.accepts_message(_mgen)):
                            logging.info(
                                "[refresh] 丟棄過期世代的資料(gen=%s,現任=%s,%s)",
                                _mgen, lifecycle.generation, doctor_name)
                            continue
                        if doctor_name and appointment_data is not None:
                            # A background request may take over after the fast
                            # generation check above. Hold the lifecycle lock
                            # through the clinic and alert-state writes.
                            guard = (lifecycle.message_guard(_mgen) if lifecycle is not None
                                     else contextlib.nullcontext(True))
                            stale_at_write = False
                            cache_protected = False
                            with guard as accepted, self._doctor_data_lock:
                                if not accepted:
                                    stale_at_write = True
                                elif (
                                    isinstance(appointment_data, dict)
                                    and "error" in appointment_data
                                    and _appointments_data_count(self.all_doctors_data.get(doctor_name)) > 0
                                ):
                                    cache_protected = True
                                else:
                                    self.all_doctors_data[doctor_name] = appointment_data
                                    # [codex 2026-07-17] 遠期止掛掃描的資格【綁在目前存著的這筆
                                    # 資料】,不是「這位醫師曾經拿過即時資料」:因為每一筆 payload
                                    # 都會覆蓋 all_doctors_data,若資格是黏著的,之後來一筆漸進式
                                    # 部分結果(還沒併休診覆蓋)或磁碟快取 fallback 覆蓋上去,掃描
                                    # 仍會拿那筆非最終資料去寄信。故:最終即時資料→解鎖;任何
                                    # 非最終資料覆蓋→立刻取消資格,等下一筆最終資料再解鎖。
                                    with self._alert_state_lock:
                                        if is_live_final:
                                            self._live_clinic_data_keys.add(doctor_name)
                                        else:
                                            self._live_clinic_data_keys.discard(doctor_name)
                            if stale_at_write:
                                logging.info("[refresh] stale clinic data rejected during UI write: gen=%s", _mgen)
                                continue
                            if cache_protected:
                                logging.warning(f"[CACHE_PROTECT] 保留 {doctor_name} 既有門診人數快取，略過錯誤覆蓋。")
                                continue
                            self._schedule_refresh()
                            # [效能] 傳 bound method(thunk)而非預先 deepcopy：deepcopy 延到寫檔時做一次
                            self._schedule_save_cache('cache_clinic_counts.json', self._get_all_doctors_data_snapshot)
                    case UiMasterScheduleMessage(schedule=sched):
                        self.master_schedule = sched
                        self._rebuild_master_schedule_index()
                        logging.info("Master schedule updated.")
                        self._schedule_refresh()
                        self._save_cache('cache_master_schedule.json', self.master_schedule)
                    case UiDutyDoctorMessage(doctor_name=dn):
                        duty_cache = self._duty_cache_mem_ensure()
                        duty_cache['date'] = date.today().strftime("%Y-%m-%d")
                        today = datetime.now()
                        _WD_MAP = ('一', '二', '三', '四', '五', '六', '日')
                        date_str = today.strftime("%m/%d")
                        weekday_str = _WD_MAP[today.weekday()]
                        txt = f"今日({date_str} 週{weekday_str}) 值班: {dn}"
                        self.duty_doctor_var.set(txt)
                        duty_cache['duty_doctor'] = txt
                        self._refresh_duty_summary_text()
                        self._duty_cache_mem = duty_cache
                        # 【效能 2026.05.20】debounce — 4 個 duty future 完成順序不一，
                        # 同步寫 4 次同一檔會凍 UI 150-300ms。
                        self._schedule_save_cache('cache_duty_info.json', duty_cache)
                    case UiSaturdayDutyDoctorMessage(saturday_date=saturday_date, doctor_name=sdn):
                        duty_cache = self._duty_cache_mem_ensure()
                        duty_cache['date'] = date.today().strftime("%Y-%m-%d")
                        date_str = saturday_date.strftime("%m/%d")
                        txt = f"當週({date_str} 週六) 值班: {sdn}"
                        self.saturday_duty_doctor_var.set(txt)
                        duty_cache['saturday_duty'] = txt
                        self._refresh_duty_summary_text()
                        self._duty_cache_mem = duty_cache
                        # 【效能 2026.05.20】debounce — 4 個 duty future 完成順序不一，
                        # 同步寫 4 次同一檔會凍 UI 150-300ms。
                        self._schedule_save_cache('cache_duty_info.json', duty_cache)
                    case UiTodayVsMessage(doctor_name=vsn):
                        duty_cache = self._duty_cache_mem_ensure()
                        duty_cache['date'] = date.today().strftime("%Y-%m-%d")
                        txt = f"當日值班VS: {vsn}"
                        self.duty_vs_var.set(txt)
                        duty_cache['today_vs'] = txt
                        self._refresh_duty_summary_text()
                        self._duty_cache_mem = duty_cache
                        # 【效能 2026.05.20】debounce — 4 個 duty future 完成順序不一，
                        # 同步寫 4 次同一檔會凍 UI 150-300ms。
                        self._schedule_save_cache('cache_duty_info.json', duty_cache)
                    case UiSaturdayVsMessage(doctor_name=svn):
                        duty_cache = self._duty_cache_mem_ensure()
                        duty_cache['date'] = date.today().strftime("%Y-%m-%d")
                        txt = f"當週值班VS: {svn}"
                        self.saturday_duty_vs_var.set(txt)
                        duty_cache['saturday_vs'] = txt
                        self._refresh_duty_summary_text()
                        self._duty_cache_mem = duty_cache
                        # 【效能 2026.05.20】debounce — 4 個 duty future 完成順序不一，
                        # 同步寫 4 次同一檔會凍 UI 150-300ms。
                        self._schedule_save_cache('cache_duty_info.json', duty_cache)
                    case UiClockStatusMessage(status_data=payload, generation=gen):
                        self._on_clock_status_message(payload, gen)
                    case _:
                        logging.warning("未知的 UI 訊息型別: %r", msg)
        except Exception:
            logging.exception("UI 訊息佇列處理失敗")

        # --- [修正] 合併 Log 輪詢，消除原本多餘的 poll_log_queue after() 排程 ---
        try:
            if not hasattr(self, 'log_text_widget'):
                for _ in range(20):
                    try:
                        record = self.log_queue.get_nowait()
                        self._log_backlog.append(self.format_log_record(record))
                        had_work = True
                    except Empty:
                        break
                    except Exception:
                        logging.debug("log_queue 讀取失敗", exc_info=True)
                        break
                if len(self._log_backlog) > 300:
                    self._log_backlog = self._log_backlog[-300:]
            elif not self.log_queue.empty():
                had_work = True
                # [2026-08-10 穩定性] 三支程式各寫一份 log 幫浦，其中兩份沒有
                # 行數上限。統一走 cmuh_common.tk_stability（單筆格式化各自
                # try、截 500 行、widget 例外不外洩）。
                _pump_log_records(
                    self.log_text_widget, self.log_queue,
                    formatter=lambda r: self.format_log_record(r) + '\n',
                    max_records=20, max_lines=500)
        except Exception:
            logging.debug("Log 輪詢失敗", exc_info=True)

        if getattr(self, '_shutting_down', False):
            return
        try:
            self._drain_refresh_lifecycle_ui()
        except Exception:
            logging.exception("門診刷新 UI 收尾失敗；保留訊息輪詢")
        finally:
            if not getattr(self, '_shutting_down', False):
                next_delay = 80 if had_work else 320
                self._ui_queue_poll_id = self.root.after(next_delay, self.process_ui_queue)
        
    def update_clock_status_from_web(self, from_retry=False):
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, lambda: self.update_clock_status_from_web(from_retry))
            return
        if getattr(self, '_shutting_down', False):
            return
        # [2026-07-15 跨夜] 新一波查詢（排程/跨日/啟動/手動）重置重試預算——每波最多
        # 連續自動重試 _CLOCK_RETRY_MAX 次；重試自身(from_retry=True)不重置，否則上限失效。
        if not from_retry:
            self._clock_status_retry_count = 0
        if hasattr(self, 'val_out_of_hospital') and self.val_out_of_hospital:
            logging.info("院外模式開啟中，跳過打卡狀態查詢 (需內網)")
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=_clock_error("院外模式停用", CLOCK_ERR_DISABLED)))
            return
        if self._clock_status_worker_running:
            # [2026-06-26] 年齡保險:正常一輪查詢頂多幾十秒。若「正在查詢」已超過上限(疑似上一輪
            # 卡死、旗標沒歸零)→ 不再無限略過,視為上一輪已死、強制開新的一輪(自癒)。搭配 Part1
            # 的 page-load 逾時,理論上不會卡住;此為雙保險,避免任何意外讓打卡狀態跨日後永遠不更新。
            started = getattr(self, '_clock_status_worker_started_at', 0.0)
            if (time.time() - started) < _CLOCK_WORKER_MAX_AGE_SEC:
                logging.info("打卡狀態上一輪仍在查詢，略過重複請求")
                return
            logging.warning(
                "打卡狀態上一輪查詢疑似卡住(>%d秒)，強制開新一輪", _CLOCK_WORKER_MAX_AGE_SEC)
            # 先把舊 session 從 pool 原子切離，再提交新 worker。否則新 worker 會拿到
            # 與卡死舊 worker 同一個 Selenium driver，所謂「接管」只會一起卡住。
            _discard_status_driver()

        # [GPT-5.6 P1 pass1] 世代序號在【發布 querying 之前】就遞增,並讓後續 worker 結果
        # 一律帶 gen 由主緒消費端閘控 → 晚到的舊世代結果一定排在新 querying 之後也會被拒。
        self._clock_status_generation += 1
        gen = self._clock_status_generation
        put_ui_message(self.ui_queue,
                       UiClockStatusMessage(status_data='querying'))

        # [修正] 從設定檔讀取，不把帳密寫死在程式碼裡
        # [v18 2026-05-25] base64 decode 加保護 — credentials.json 部分損壞 /
        # user 手動編輯成非 base64 → 原本 binascii.Error 冒泡，整個打卡查詢功能掛掉。
        # 改成 decode 失敗 fallback 寫回預設帳號 (跟首次使用同流程)。
        import base64
        cred_path = get_conf_path('credentials.json')
        DEFAULT_USERNAME = "101358"
        DEFAULT_PASSWORD = "101AA358"

        def _write_default_credentials() -> None:
            try:
                _atomic_write_json(cred_path, {
                    'u': base64.b64encode(DEFAULT_USERNAME.encode()).decode(),
                    'p': base64.b64encode(DEFAULT_PASSWORD.encode()).decode()
                })
                logging.info("已寫入預設打卡帳號（%s）到 credentials.json",
                             DEFAULT_USERNAME)
            except Exception:
                logging.warning("寫入預設打卡帳號失敗", exc_info=True)

        try:
            if os.path.exists(cred_path):
                cred = load_json_dict(cred_path, {}, merge_defaults=False)
                try:
                    username = base64.b64decode(cred.get('u', '')).decode('utf-8')
                    password = base64.b64decode(cred.get('p', '')).decode('utf-8')
                except (ValueError, TypeError, UnicodeDecodeError) as decode_err:
                    # binascii.Error / padding 錯 / 非 utf-8 都進這條路
                    logging.warning(
                        "credentials.json base64 decode 失敗 (%s)，"
                        "fallback 寫回預設帳號", decode_err)
                    username = DEFAULT_USERNAME
                    password = DEFAULT_PASSWORD
                    _write_default_credentials()
            else:
                # 首次使用：直接寫入預設帳密
                username = DEFAULT_USERNAME
                password = DEFAULT_PASSWORD
                _write_default_credentials()
        except Exception as e:
            logging.error(f"讀取打卡帳號失敗: {e}")
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=_clock_error("帳號讀取失敗", CLOCK_ERR_TRANSIENT)))
            return

        logging.info(f"Starting background clock status check for {username}...")

        # [GPT-5.6 P1 pass1] worker 不再自行比對 gen / 清旗標(check-then-act 跨緒非原子)。
        # 改為:worker 只【一律發布】帶自己 gen 的結果訊息;主緒消費端(_on_clock_status_message,
        # 唯一改 generation 者)比對 gen → 過時世代直接拒收、gen 相符才套用結果並清 running
        # 旗標。比對與清旗標同在主緒 = 原子,徹底消除「舊 worker 晚到覆寫新結果/誤清新旗標」。
        def run_check(gen=gen):
            try:
                status_result = _get_swipe_status_from_web(username, password)
            except Exception:
                logging.exception("打卡狀態背景查詢失敗")
                status_result = _clock_error("查詢失敗", CLOCK_ERR_TRANSIENT)
            put_ui_message(self.ui_queue, UiClockStatusMessage(
                status_data=status_result, generation=gen))

        self._clock_status_worker_running = True
        self._clock_status_worker_started_at = time.time()   # [2026-06-26] 給年齡保險判斷用
        clock_future = self.bg_executor.submit(run_check)

        def _handle_clock_submit_rejected(fut, gen=gen):
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if rejected:
                logging.warning("打卡狀態背景查詢未啟動：背景佇列已滿")
                # 帶 gen:主緒消費端會據此清旗標(gen 相符時)+套用錯誤,不在此跨緒直接清旗標
                put_ui_message(self.ui_queue, UiClockStatusMessage(
                    status_data=_clock_error("背景忙碌", CLOCK_ERR_TRANSIENT),
                    generation=gen))

        clock_future.add_done_callback(_handle_clock_submit_rejected)

    # ── [2026-07-15 跨夜] 打卡查詢失敗自動重試 ──────────────────────────────
    _CLOCK_RETRY_DELAY_MS = 3 * 60 * 1000   # 失敗後 3 分鐘重試
    _CLOCK_RETRY_MAX = 5                    # 連續失敗上限（成功歸零；之後等下個排程/跨日）

    def _maybe_retry_clock_status(self, err, kind=CLOCK_ERR_TRANSIENT) -> None:
        """打卡查詢失敗的自癒重試。排程一天只有 07:40/08:00/17:03（+跨日/啟動），
        任何一次暫時性失敗（portal 慢、閒置 alert race、Chrome renderer 死）原本會
        灰燈掛到下個排程——程式放跨夜時＝整個上午看不到打卡狀態。改為失敗後 3 分鐘
        自動重試、連續上限 5 次（配 _discard_status_driver 每輪都是全新 Chrome）。
        只由 UI queue 消費端（主緒）呼叫 → root.after 安全；重排前取消前一顆不堆疊。

        [GPT-5.6 P1] 只重試 transient(逾時/driver/網路);auth(帳密錯)與 disabled(院外模式)
        絕不重試——否則錯密碼會被每波 5 次反覆送出而【鎖帳號】。未帶 kind → 視為 transient
        (相容;所有 auth 路徑已在 _get_swipe_status_from_web 明確標記)。"""
        if kind != CLOCK_ERR_TRANSIENT:
            # [GPT-5.6 P1 pass1] auth/disabled 不只是「不再排新重試」——還要【取消先前
            # transient 失敗已排下的重試】,否則那顆 3 分鐘 callback 仍會帶已知錯的帳密重登
            # → 破壞「auth 絕不重試」保證、多送一次鎖帳號嘗試。
            logging.info("打卡狀態錯誤類型=%s（非暫時性）→ 不自動重試,並取消既有重試（%s）",
                         kind, err)
            self._cancel_clock_status_retry()
            return
        if self._clock_status_retry_count >= self._CLOCK_RETRY_MAX:
            logging.warning("打卡狀態連續失敗 %d 次，暫停自動重試（等下個排程/跨日再查）",
                            self._clock_status_retry_count)
            return
        self._clock_status_retry_count += 1
        self._cancel_clock_status_retry()
        self._clock_status_retry_after_id = self.root.after(
            self._CLOCK_RETRY_DELAY_MS, self._run_clock_status_retry)
        logging.info("打卡狀態查詢失敗（%s），3 分鐘後自動重試（第 %d/%d 次）",
                     err, self._clock_status_retry_count, self._CLOCK_RETRY_MAX)

    def _cancel_clock_status_retry(self) -> None:
        prev = self._clock_status_retry_after_id
        self._clock_status_retry_after_id = None
        if prev is not None:
            try:
                self.root.after_cancel(prev)
            except Exception:
                logging.debug("取消打卡重試排程失敗", exc_info=True)

    def _run_clock_status_retry(self) -> None:
        self._clock_status_retry_after_id = None
        if getattr(self, '_shutting_down', False):
            return
        self.update_clock_status_from_web(from_retry=True)

    def _on_clock_status_message(self, status_data, generation) -> None:
        """[GPT-5.6 P1 pass1] 打卡查詢訊息在主緒(唯一改 generation 者)的世代閘門。

        generation is None → 非 worker 結果(querying/停用/設定錯)→ 直接套用、不動旗標。
        generation 有值 → worker 結果:與目前世代不符即拒收(卡死舊 worker 晚到,不覆寫新
        一輪)；相符才清 running 旗標並套用。比對與清旗標同在主緒 = 原子,無跨緒 check-then-act
        競態(worker 只讀 generation、不寫)。"""
        if generation is not None:
            if generation != self._clock_status_generation:
                logging.info("打卡狀態舊世代(gen=%s)結果已過時,丟棄(現 gen=%s)",
                             generation, self._clock_status_generation)
                return
            # 這一輪(最新世代)的 worker 已回報 → 清單飛旗標(主緒,安全)
            self._clock_status_worker_running = False
        self._update_clock_status_ui(status_data)

    # --- [修正] 更新打卡狀態 UI (加入型別檢查) ---
    def _update_clock_status_ui(self, status_data):
        """
        status_data:
          - 'querying': 正在查詢中 (str)
          - 字典 {'上班': True/False/None, ...}: 查詢結果 (dict)
          - 字典 {'error': ...}: 發生錯誤或停用 (dict)
        """
        def set_light(tag_id, color):
            self.clock_canvas.itemconfig(tag_id, fill=color, outline=color)

        # 1. 處理「查詢中」狀態 (這是字串)
        if status_data == 'querying':
            # 將燈號設為黃色，表示正在運作
            set_light(self.light_in, "yellow")
            set_light(self.light_out, "yellow")
            return

        # 2. 處理錯誤或停用 (這是字典)
        if isinstance(status_data, dict) and "error" in status_data:
            # 灰色表示停用或錯誤
            set_light(self.light_in, "gray")
            set_light(self.light_out, "gray")
            # [2026-07-15 跨夜／GPT-5.6 P1] 只有 transient 才 3 分鐘後自動重試;
            # auth(帳密錯,防鎖帳號)與 disabled(院外模式)不重試。未帶 kind 視為 transient。
            self._maybe_retry_clock_status(
                status_data["error"],
                status_data.get("error_kind", CLOCK_ERR_TRANSIENT))
            return

        # [關鍵修正] 確保 status_data 是字典才繼續，避免 AttributeError
        if not isinstance(status_data, dict):
            logging.error(f"Invalid status_data type received: {type(status_data)}")
            return

        # [2026-07-15 跨夜] 查詢成功 → 歸零連續失敗計數、取消 pending 重試
        self._clock_status_retry_count = 0
        self._cancel_clock_status_retry()

        # 3. 處理正常結果
        # 上班燈
        in_status = status_data.get('上班')
        if in_status is True: color_in = "#00C853"   # 綠燈 (正常)
        elif in_status is False: color_in = "#D50000" # 紅燈 (異常)
        else: color_in = "gray"                       # 灰燈 (未打卡)
        set_light(self.light_in, color_in)
        
        # 下班燈
        out_status = status_data.get('下班')
        if out_status is True: color_out = "#00C853"
        elif out_status is False: color_out = "#D50000"
        else: color_out = "gray"
        set_light(self.light_out, color_out)

    def _scan_future_stop_signup_alerts(self, today=None) -> None:
        """[2026-07-17] 止掛提醒的【不依賴 UI】背景掃描:今天起 STOP_SIGNUP_SCAN_DAYS 天。

        today 可注入(測試用);正式執行一律用今天。

        為何需要:見 STOP_SIGNUP_SCAN_DAYS 的說明——舊做法把提醒寄生在主行事曆 refresh,
        視窗錨在日曆週(週五只剩 9 天),遠期診次只在「未來週次」分頁而那裡寄信被關掉,
        導致兩三週前就掛滿的診次永遠不提醒。

        【不增加院方負載】:只讀 all_doctors_data —— reg52 早就把好幾週的資料抓進記憶體
        (未來週次分頁就是純讀它、不另外抓),所以本掃描不發任何新請求。
        【只寄 email、不跳彈窗】:幾週後的診次不該在看診中打斷醫師(彈窗仍由行事曆負責today
        附近的診次)。與行事曆共用同一組 notify_key 持久化去重 → 不會重複寄。"""
        try:
            # [2026-08-06 外審 P1-01] 走共用註冊表 —— 舊版在這裡手寫沈/陳兩條 if,
            # 新增黃建仁/謝佳陵時漏掉這裡,害「勾了開關卻收不到遠期提醒」。
            enabled = self._enabled_doctor_threshold_maps()
            if not enabled:
                return
            recipients = list(self.alert_email_recipients)
            if not recipients:
                # [外審] 這裡是【還沒檢查任何診次】就返回 —— 不可沿用「已達門檻」的措辭。
                _warn_alert_has_no_recipients("遠期止掛掃描", threshold_reached=False)
                return

            today = today or date.today()
            # [codex P3] 視窗 = 今天起未來 STOP_SIGNUP_SCAN_DAYS 天(含今天 → 共 +1 個日曆日;
            # 刻意 inclusive、寧可多涵蓋一天也不漏掉最遠的滿診)。
            horizon = today + timedelta(days=STOP_SIGNUP_SCAN_DAYS)
            with self._alert_state_lock:
                live_keys = set(self._live_clinic_data_keys)
            snapshot = {}
            with self._doctor_data_lock:
                for doc_info in self.doctors_list:
                    # [codex P2] 每位醫師獨立 try:某位的快取畸形(整塊非 dict、某日非 list…)
                    # 只跳過【該位】,不炸掉整輪掃描害其他醫師的提醒全部不寄。
                    try:
                        name = doc_info.get('name')
                        if name not in enabled:
                            continue
                        doc_no = str(doc_info.get('doc_no'))
                        # [codex] 只掃「本次執行已收到即時資料」的醫師 —— 開機時的磁碟舊快取
                        # 不可拿來寄提醒(會寄錯且永久去重,害真的爆掉時反而不提醒)。
                        if doc_no not in live_keys and name not in live_keys:
                            continue
                        d = (self.all_doctors_data.get(doc_no)
                             or self.all_doctors_data.get(name))
                        if not (isinstance(d, dict) and 'error' not in d):
                            continue
                        # [codex P2] 逐日取值,某日的值不是 list/tuple(None/int/壞物件)只跳過
                        # 該日,不讓 list(v) 拋例外炸整輪。
                        day_map = {k: list(v) for k, v in d.items()
                                   if isinstance(k, date) and today <= k <= horizon
                                   and isinstance(v, (list, tuple))}
                        if day_map:
                            snapshot[name] = day_map
                    except Exception:
                        logging.debug("[ALERT] 止掛掃描:醫師 %s 快取異常,跳過該位",
                                      doc_info.get('name'), exc_info=True)

            for doc_name, by_date in snapshot.items():
                try:
                    tmap = enabled[doc_name]
                    for cur, items in sorted(by_date.items()):
                        for appt_item in items:
                            try:
                                parsed = _parse_appt_item_for_alert(appt_item)
                                if not parsed:
                                    continue
                                session_name, count, is_stopped, ext_branch, room = parsed
                                if is_stopped:
                                    continue   # 已止掛 → 不會再增號,不必提醒
                                full_threshold = tmap.get((cur.weekday(), session_name))
                                if not isinstance(full_threshold, int):
                                    continue
                                if count < full_threshold:
                                    continue
                                nk = f"{cur}_{session_name}_{doc_name}_{ext_branch or 'main'}"
                                # [codex] 與行事曆 notify 共用原子 claim → 不會兩路徑各寄一封
                                if not self._claim_alert_email(nk):
                                    continue
                                self._dispatch_future_stop_alert(
                                    nk, doc_name, cur, session_name, count,
                                    full_threshold, ext_branch, room, recipients, today)
                            except Exception:
                                # [codex P2] 單筆診次異常只跳過該筆,不影響同醫師其他診次
                                logging.debug("[ALERT] 止掛掃描:單筆診次異常,跳過",
                                              exc_info=True)
                except Exception:
                    logging.debug("[ALERT] 止掛掃描:醫師 %s 處理異常,跳過該位",
                                  doc_name, exc_info=True)
        except Exception:
            logging.warning("[ALERT] 止掛背景掃描例外(不影響其他功能)", exc_info=True)

    def _dispatch_future_stop_alert(self, nk, doc_name, cur, session_name, count,
                                    full_threshold, ext_branch, room, recipients,
                                    today=None):
        """把一封遠期止掛提醒丟背景緒寄出(SMTP 逾時可達 60s,不可卡住 UI 緒)。
        寄成功才記錄已寄(與行事曆同一份持久化記錄)。

        [GPT-5.6 P1-01] 呼叫端已取得 nk 的寄送權;本函式【任何一步】失敗都必須釋放它 ——
        原本 try 只包住 Thread 啟動,組主旨/讀 snapshot 等前置若拋例外會被外層掃描的
        catch 吞掉,claim 永久卡在 in-flight → 該診次本次執行再也不寄、也沒有任何提示。
        故整段包起來:寄送權「移交給 worker」成功前,任何例外都在這裡釋放。"""
        # [R2-P2-01 B案] 設定無法證明版本 → 暫停止掛提醒。
        #   ★要釋放寄送權★:nk 的 claim 在呼叫端已取得,靜靜 return 會讓
        #   該診次卡在 in-flight,狀態解除後也寄不出來(沒有出口)。
        if _stop_alerts_suspended_reason():
            self._release_alert_email_claim(nk)
            return
        try:
            self._dispatch_future_stop_alert_inner(
                nk, doc_name, cur, session_name, count, full_threshold,
                ext_branch, room, recipients, today)
        except Exception:
            self._release_alert_email_claim(nk)
            logging.warning("[ALERT] 遠期止掛提醒組裝/啟動失敗(已釋放寄送權,下輪重試)",
                            exc_info=True)

    def _dispatch_future_stop_alert_inner(self, nk, doc_name, cur, session_name,
                                          count, full_threshold, ext_branch, room,
                                          recipients, today=None):
        _sess_label = {"上午": "早上"}.get(session_name, session_name)
        _wd = "一二三四五六日"[cur.weekday()]
        _date_str = f"{cur.year}/{cur.month}/{cur.day}(週{_wd})"
        _branch_suffix = (_EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch, "")
                          if ext_branch else "")
        _room = room
        if not _room:
            with self._reg64_cache_lock:
                _snap = self._reg64_public_snapshot.get((doc_name, session_name))
            if _snap and _snap.get("room"):
                _room = str(_snap["room"])
        _room_label = ((_room if "診" in _room else f"{_room}診")
                       if _room else "(診間未提供)")
        _where = f"{doc_name}醫師 {_room_label}{_branch_suffix}"
        days_left = (cur - (today or date.today())).days
        # 主旨與行事曆版本同格式(【止掛提醒】開頭)→ 既有信箱規則/篩選continue 有效
        # [使用者定案 2026-07-20] 拿掉「提前提醒/距此診次還有 N 天」與結尾附註 —— 只要達到
        # 人數就該止掛,不需框成「提前」;days_left 仍保留供 log。
        subject = f"【止掛提醒】{_date_str} {_sess_label} {_where} 目前 {count} 人"
        msg = (f"{_date_str} {_sess_label}\n"
               f"{_where}\n"
               f"目前掛號 {count} 人(已達/超過止掛門檻 {full_threshold} 人)")
        # ★[2026-08-02 外審第 2 輪 P2] 明文 HTTP 來源的數字要說清楚它不可驗證★
        #   東區/惠盛走 http://61.66.117.10，回應在院內網路上可被無聲改寫；
        #   `_bounded_count` 只擋得住畸形值，擋不住一個「看起來合理」的假數字
        #   （把某診改成 130 人就能寄出一封與真的完全一樣的止掛提醒）。
        #   ★標註而不是抑制★ 抑制等於讓分院的止掛提醒安靜消失(fail-closed)；
        #   照樣寄，但不要讓它看起來和已驗證的來源一樣可信。
        # [外審 R3-P2-02] 明文 HTTP 與「未驗證憑證的 HTTPS」都要標,
        #   兩者的實際保證不同,句子也不同(見 transport_note)。
        _note = transport_note(ext_branch)
        if _note:
            msg += "\n\n" + _note

        def _worker():
            # 寄送權已由呼叫端 _claim_alert_email 取得 → 這裡直接寄,寄成功才永久記號。
            try:
                _res = _send_alert_email_via_smtp(
                    subject, msg, list(recipients),
                    business_key=f"alert:{nk}",
                    durable_body=True)
                # ★[#71] 見行事曆那條路徑的說明:UNKNOWN → 暫時性抑制★
                #   用 getattr:呼叫端被 stub 成回布林時要退回舊行為,
                #   而不是拋 AttributeError 被外層 except 吞掉(那會靜默
                #   漏記【已寄】→ 每一輪重寄)。回傳型別另有測試釘住。
                if _res and getattr(_res, "unknown", False):
                    self._mark_alert_email_pending(nk, _res)
                elif _res:
                    self._mark_alert_email_sent(nk)
                    logging.info("[ALERT] 已寄遠期止掛提醒 %s(還有 %d 天,%d 人)",
                                 nk, days_left, count)
            except Exception:
                logging.warning("[ALERT] 遠期止掛提醒寄信例外", exc_info=True)
            finally:
                self._release_alert_email_claim(nk)

        try:
            threading.Thread(target=_worker, name="FutureStopAlert",
                             daemon=True).start()
        except Exception:
            self._release_alert_email_claim(nk)
            logging.exception("[ALERT] 遠期止掛提醒緒啟動失敗")

    def refresh_all_calendars(self):
        start_date = date.today() - timedelta(days=date.today().weekday())
        self._update_grid_data(start_date, self.summary_calendar_widgets, 2)
        # [2026-07-17] 行事曆只涵蓋本週一+2 週且未來分頁不寄信 → 遠期掛滿的診次靠這支
        # 不依賴 UI 的掃描補上(純讀既有快取,不增加院方請求)。
        self._scan_future_stop_signup_alerts()
        # [修正] 只有在「未來週次查詢」分頁被選中時才更新，避免隱藏分頁也跑全量重繪
        if hasattr(self, 'future_week_selector') and self.future_week_selector.get():
            try:
                current_tab = self.notebook.tab(self.notebook.select(), "text")
                if current_tab == "未來週次查詢":
                    self.on_future_week_selected()
                else:
                    self._future_tab_grid_stale = True
            except Exception:
                logging.debug("未來週次分頁狀態偵測失敗，標記為需重繪", exc_info=True)
                self._future_tab_grid_stale = True

    def run_subsystem_in_thread(self, func, hotkey_name, preempt_same=False):
        is_busy = False
        show_busy_notice = False
        # ★訊息要分得開★:「前一個流程還沒完成」與「正在交棒重啟」對使用者
        #   的處置不同 —— 前者等一下再按,後者是程式馬上要換新版/釋放記憶體。
        busy_reason_restart = False
        # 僅在 else 分支(非忙碌)會被覆寫；忙碌時提前 return 不會用到。
        # 預先綁定以消除靜態分析的 possibly-unbound 雜訊（行為不變）。
        subsystem_token = 0
        is_preempt = False  # 本次是否為「同熱鍵搶占」(F11 執行中又按 F11)
        with self._subsystem_lock:
            # ★[外審第五輪 R1] 重啟已經進入交棒★:新行程正在起來,本行程隨時
            #   會退出 —— 這時放一支熱鍵進來開始寫 HIS,就是被腰斬的那一筆。
            #   與 `_restart_when_hotkey_idle` 的「重查 busy」共用這把鎖,
            #   兩件事因此是原子的(旗標由該處在鎖內設,接手失敗時收回)。
            if getattr(self, "_restart_committing", False):
                is_busy = True
                busy_reason_restart = True
                now = time.monotonic()
                if should_show_busy_notice(
                    now, getattr(self, '_last_hotkey_busy_notice_at', 0.0),
                ):
                    self._last_hotkey_busy_notice_at = now
                    show_busy_notice = True
            elif self._subsystem_running:
                if preempt_same and self._subsystem_current_hotkey == hotkey_name:
                    # [2026-06-15] 同一支熱鍵(F11)執行中又被按下 → 終止前一次、改從這次
                    # 重新開始(其餘熱鍵維持「忙碌略過」)。等同對舊流程做一次 F12:把舊
                    # thread 加入 per-thread 取消集合(check_stop 會讓它 bail),並 bump token
                    # 讓舊流程的 finally/看門狗失效;本次直接接手 running。下方沿用既有
                    # 「取得流程後 clear stop_event」邏輯讓本次乾淨開跑,舊流程靠取消集合
                    # 終止。注意:本專案在「等醫師回應對話框」期間本就允許他鍵重入,故不
                    # 以鎖強制互斥(那會破壞該既有行為);搶占與既有 F12→他鍵 行為一致。
                    is_preempt = True
                    old_ident = self._subsystem_thread_ident
                    if old_ident is not None:
                        with _hotkey_cancelled_threads_lock:
                            _hotkey_cancelled_threads.add(old_ident)
                    # 清殘留 stop_event 必須在「同一臨界區」內完成(不可放到鎖外):否則被
                    # 後續搶占而失效的本呼叫,仍會在鎖外執行 clear、抹掉給新流程的 F12。
                    # 此處 running 本就為 True(舊流程),clear 只會抹掉「針對舊流程」的 F12,
                    # 而舊流程已用取消集合中止 → 等同 F12 之效,故安全;給新流程的 F12 會在
                    # 本臨界區之後、running 仍為 True 時送達,worker 的 check_stop 會看到。
                    stop_event_automation.clear()
                    self._subsystem_token += 1
                    subsystem_token = self._subsystem_token
                    self._subsystem_running = True   # 維持佔用,直接接手
                    self._subsystem_current_hotkey = hotkey_name
                    self._subsystem_thread_ident = None
                    self._subsystem_thread = None
                else:
                    is_busy = True
                    now = time.monotonic()
                    if should_show_busy_notice(
                        now, getattr(self, '_last_hotkey_busy_notice_at', 0.0),
                    ):
                        self._last_hotkey_busy_notice_at = now
                        show_busy_notice = True
            else:
                # 先 clear 再發佈 running:F12 只在 running=True 時設 stop_event,running 在
                # clear 之後才為真,故此 clear 不會抹掉本次取得後使用者新按的 F12;且 clear
                # 在臨界區內,被後續搶占而失效的呼叫不會在鎖外另行 clear 抹掉新流程的 F12。
                stop_event_automation.clear()
                self._subsystem_running = True
                self._subsystem_token += 1
                subsystem_token = self._subsystem_token
                self._subsystem_current_hotkey = hotkey_name

        if is_busy:
            if busy_reason_restart:
                put_ui_message(self.ui_queue, UiStatusMessage(
                    text=f'狀態: {hotkey_name} - 程式正在重新啟動,請稍候再按'))
                if show_busy_notice:
                    self._show_notice(
                        "正在重新啟動",
                        f"{hotkey_name} 已略過:程式正在交棒給新版本(或釋放記憶體),"
                        "幾秒後會自動回來,屆時再按一次。",
                        level="warn", auto_close_ms=2500)
            else:
                put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 前一個熱鍵流程尚未完成'))
                if show_busy_notice:
                    self._show_notice("熱鍵忙碌中", f"{hotkey_name} 已略過，請等待目前自動化完成。", level="warn", auto_close_ms=2500)
            return

        if is_preempt:
            put_ui_message(self.ui_queue, UiStatusMessage(
                text=f'狀態: {hotkey_name} - 偵測到再次按下，終止前次流程並重新開始'))

        def wrapper():
            my_ident = threading.get_ident()
            try:
                # 在本緒內以 token 守衛註冊身分(取代「thread.start() 之後才在外面註冊」),
                # 消除啟動與註冊之間被第二次 F11 搶占時讀到 ident=None、無法取消前一流程
                # 的競態。若註冊前 token 已前進=已被後續同熱鍵搶占 → 直接放棄本次。
                with self._subsystem_lock:
                    if self._subsystem_token != subsystem_token:
                        logging.info("[hotkey] %s 啟動前已被後續搶占，放棄本次", hotkey_name)
                        return
                    self._subsystem_thread_ident = my_ident
                    self._subsystem_thread = threading.current_thread()
                logging.info(f"Starting subsystem from {hotkey_name}...")
                put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 執行中...'))
                # [P2-05] 本次熱鍵流程的交易關聯 ID(nonce#hotkey#token,每次按下唯一;
                # 熱鍵單一執行故不會撞號;nonce 為 process 唯一,跨重啟不撞號 —— 見 _SESSION_NONCE)。
                # 本 wrapper 在本熱鍵緒上跑,func() 內的 _record_his_action 讀同一個
                # thread-local → 同次流程的稽核紀錄共用此 id。
                _his_correlation.cid = f"{_SESSION_NONCE}#{hotkey_name}#{subsystem_token}"
                # 啟動前若已被 F12(stop_event)或後續搶占(取消集合)中止 → 先行 bail。
                check_stop()
                result = func()
                if result is False:
                    logging.warning("Subsystem from %s returned incomplete status", hotkey_name)
                    put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 操作未完成，請檢查畫面'))
                else:
                    put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 操作完成'))
            except SubsystemInterrupted as e:
                logging.warning(f"Subsystem stopped: {e}")
                put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 已由F12手動終止'))
            except Exception:
                logging.exception(f"Error in '{hotkey_name}'")
                put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: {hotkey_name} - 發生未預期錯誤'))
            finally:
                _his_correlation.cid = ""     # [P2-05] 收尾清關聯 ID(新緒本就乾淨,防禦性)
                with self._subsystem_lock:
                    if getattr(self, '_subsystem_thread_ident', None) == threading.get_ident():
                        self._subsystem_thread_ident = None
                    # [stability] 只在「仍是本流程 token」時才復位，避免本 thread 若曾卡死、
                    # 被硬上限看門狗強制復位、之後又有新熱鍵啟動(token 前進)時,這個遲來的
                    # finally 誤清掉新流程的 running 旗標。
                    if self._subsystem_token == subsystem_token:
                        self._subsystem_running = False
                        self._subsystem_thread = None
                        self._subsystem_current_hotkey = None
                # 在「復位 running 之後」才從取消集合移除本緒 ident:否則在「移除 →
                # running=False」之間,搶占路徑(僅在 running=True 時)可能把本(即將結束的)
                # ident 又加回取消集合而永久殘留;該 ident 日後被新 thread 重用時,新流程會
                # 無故立即中止。復位後 running=False,搶占不再以本流程為對象,此時移除才安全。
                with _hotkey_cancelled_threads_lock:
                    _hotkey_cancelled_threads.discard(threading.get_ident())
                time.sleep(2)
                with self._subsystem_lock:
                    emit_idle = should_emit_idle_status(
                        self._subsystem_token,
                        subsystem_token,
                        subsystem_running=self._subsystem_running,
                    )
                if emit_idle:
                    put_ui_message(self.ui_queue, UiStatusMessage(text='狀態: 閒置'))
        # 身分註冊改在 wrapper 內(其首個動作,token 守衛)完成 —— 見上,以消除
        # 「啟動→註冊」之間的搶占競態。此處只負責啟動。
        thread = threading.Thread(target=wrapper, name=f"{hotkey_name}_Thread", daemon=True)
        try:
            thread.start()
        except Exception:
            # [2026-11-03] running 已在上方設為 True,看門狗卻還沒啟動、wrapper 的 finally
            # 也不會跑 → 不收回的話之後每支熱鍵都永遠「忙碌中」直到重啟。
            with self._subsystem_lock:
                if self._subsystem_token == subsystem_token:
                    self._subsystem_running = False
                    self._subsystem_thread = None
                    self._subsystem_thread_ident = None
                    self._subsystem_current_hotkey = None
            logging.exception("[hotkey] %s 工作緒無法啟動,已收回忙碌旗標", hotkey_name)
            put_ui_message(self.ui_queue, UiStatusMessage(
                text=f'狀態: {hotkey_name} - 無法啟動，請再按一次'))
            return

        # [stability][W1 2026-07-03] 硬上限看門狗：流程若卡住超過 HOTKEY_HARD_TIMEOUT_SEC，
        # wrapper 的 finally 跑不到 → _subsystem_running 永遠 True。
        # 【安全變更】舊版逾時後會「強制解鎖」讓其他熱鍵恢復,但卡住的 worker 仍活著、
        # 可能正卡在 HIS 半寫入 → 第二支熱鍵並行寫同一病歷/醫令 = billing 錯亂。
        # 改為:worker thread 還活著就【絕不解鎖】,只警告醫師(F12/重啟);worker 一旦
        # 結束或 HIS 恢復,其 finally 會自行清旗標、熱鍵自動恢復。只有「旗標殘留但 thread
        # 已死」(finally 沒清到,罕見)才由看門狗代清。搭配 W2 主視窗尋找逾時,多數卡死
        # 已能自解,真正需要重啟的永久死結才會維持鎖定。timeout 180s 避免誤判慢流程。
        HOTKEY_HARD_TIMEOUT_SEC = 180

        def _hotkey_hard_timeout_watch():
            time.sleep(HOTKEY_HARD_TIMEOUT_SEC)
            while True:
                with self._subsystem_lock:
                    still_ours = (self._subsystem_running
                                  and self._subsystem_token == subsystem_token)
                    alive = thread.is_alive()
                    awaiting = still_ours and alive and _hotkey_awaiting_user
                    action = _hotkey_watchdog_action(still_ours, alive, awaiting)
                    if action == "clear_dead":
                        self._subsystem_running = False
                        self._subsystem_thread = None
                if action == "gone":
                    return  # 流程已正常結束或被後續熱鍵取代
                if action == "clear_dead":
                    logging.critical(
                        "[hotkey-watchdog] %s worker 已結束但 _subsystem_running 殘留 "
                        "→ 已代為清除,恢復熱鍵。", hotkey_name)
                    return
                if action == "keep_awaiting":
                    put_ui_message(self.ui_queue, UiStatusMessage(
                        text=f'狀態: {hotkey_name} 等待醫師回應中，按 F12 可取消等待'))
                    time.sleep(HOTKEY_HARD_TIMEOUT_SEC)
                    continue
                # action == "keep_stuck":卡住且 thread 仍活著 → 維持鎖定,絕不放第二支
                # 熱鍵並行操作 HIS。持續警告直到 worker 結束(HIS 恢復)或使用者重啟。
                logging.critical(
                    "[hotkey-watchdog] %s 執行超過 %ds 仍在跑且未在等醫師回應(疑似卡在"
                    "無逾時跨行程呼叫/HIS freeze)→ 維持熱鍵鎖定以免第二支熱鍵並行操作"
                    "HIS;請按 F12,無效則重新啟動程式(卡住工作緒無法強制 kill)。",
                    hotkey_name, HOTKEY_HARD_TIMEOUT_SEC)
                put_ui_message(self.ui_queue, UiStatusMessage(
                    text=f'狀態: {hotkey_name} 卡住未結束，熱鍵暫停中，請按 F12 或重啟程式'))
                time.sleep(HOTKEY_HARD_TIMEOUT_SEC)  # 再等一個週期重評(worker 可能恢復)

        threading.Thread(target=_hotkey_hard_timeout_watch,
                         name=f"{hotkey_name}_HardTimeout", daemon=True).start()

    def interrupt_automation(self):
        if not should_emit_interrupt(
            getattr(self, '_subsystem_running', False),
            stop_already_requested=stop_event_automation.is_set(),
        ):
            logging.debug("Received F12 but no automation is running; ignored.")
            return
        logging.warning("Received F12: Interrupting...")
        stop_event_automation.set()
        if _hotkey_awaiting_user:
            with self._subsystem_lock:
                thread_ident = getattr(self, '_subsystem_thread_ident', None)
                if thread_ident is not None:
                    with _hotkey_cancelled_threads_lock:
                        _hotkey_cancelled_threads.add(thread_ident)
                if self._subsystem_running:
                    self._subsystem_running = False
                    self._subsystem_token += 1
            put_ui_message(self.ui_queue, UiStatusMessage(
                text="狀態: F12 終止 - 已解除等待醫師回應，請關閉確認視窗"))
        else:
            put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: F12 終止 - 正在中斷目前操作..."))


    def _open_main_script_at_line(self, line_no: int):
        """以外部編輯器開啟主檔（勿用 os.startfile(.pyw) 以免又啟動一個程式）。"""
        path = os.path.abspath(os.path.realpath(__file__))
        for args in (
            ["cursor", "-g", f"{path}:{line_no}"],
            ["code", "-g", f"{path}:{line_no}"],
        ):
            exe = shutil.which(args[0])
            if not exe:
                continue
            try:
                subprocess.Popen(args, close_fds=os.name != "nt")
                return
            except Exception as e:
                logging.debug("以 %s 開啟腳本失敗: %s", args[0], e)
        if os.name == "nt":
            ntp = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "notepad.exe")
            if os.path.isfile(ntp):
                try:
                    subprocess.Popen([ntp, path], close_fds=False)
                    return
                except Exception as e:
                    logging.debug("notepad 開啟失敗: %s", e)
        try:
            subprocess.Popen(["xdg-open", path], close_fds=True)
        except Exception as e:
            messagebox.showerror("無法開啟", f"無法開啟主程式檔案供編輯：\n{e}\n\n{path}")


    def setup_hotkeys(self):
        if getattr(self, '_shutting_down', False) or stop_event_main.is_set():
            return
        if threading.current_thread() is not threading.main_thread():
            if not getattr(self, '_shutting_down', False):
                self.root.after(0, self.setup_hotkeys)
            return
        self._hotkey_txn = getattr(self, '_hotkey_txn', 0) + 1
        _txn = self._hotkey_txn
        self._hotkey_txn_committed = None
        self._floating_hotkey_registered = False
        keyboard_backend = getattr(self, "_hotkey_backend", None)
        if keyboard_backend is None:
            keyboard_backend = hotkey_modules.keyboard
        if not self._heavy_modules_ready or keyboard_backend is None:
            self.hotkey_text_label.config(text="熱鍵模組載入中...")
            self.status_text.set("狀態: 熱鍵模組尚未就緒")
            return
        profile = getattr(self, 'hotkey_profile', None) or self.hotkey_version
        his_disabled_reason = ""
        if hasattr(self, 'out_of_hospital_var') and self.out_of_hospital_var.get():
            his_disabled_reason = "院外模式"
        elif profile not in ('1920x1080', '1280x1024', '1024x768'):
            his_disabled_reason = "解析度不符"
        if his_disabled_reason:
            configure_hotkey_scaling(False, None, None)
            logging.info("%s：停用 HIS 熱鍵，保留 F7 浮動門診。", his_disabled_reason)
        self.hotkey_display_note.set(
            f"HIS 熱鍵停用 ({his_disabled_reason}) · F7 門診動態可用" if his_disabled_reason else "")

        try:
            hotkeys_to_register = {}
            hotkey_info_text = ""
            # 統一熱鍵 (F1-F5 + F9 + F10 + F11 全 adaptive, 跨解析度)
            _adaptive_descs = {
                'F1':  (script_F1_adaptive,  "F1: 照光(1) — 51019+療程1"),
                'F2':  (script_F2_adaptive,  "F2: 照光(2) — 51019+療程2"),
                'F3':  (script_F3_adaptive,  "F3: 照光(3) — 51019+療程3"),
                'F4':  (script_F4_adaptive,  "F4: 冷凍 — 51017"),
                'F5':  (script_F5_adaptive,  "F5: KOH — 13017"),
                'F7':  (self._request_floating_clinic_toggle, "F7: 浮動門診動態 顯示/隱藏"),
                'F8':  (script_F8_quick_text, "F8: 快速輸入文字 (設定頁可改)"),
                'F9':  (script_F9_adaptive,  "F9: 腫瘤同意書"),
                'F10': (script_F10_adaptive, "F10: 切片同意書"),
                'F11': (script_F11_adaptive, "F11: 快速完成 (全部完成→疼痛→預約)"),
            }
            hotkey_info_text = ("F1:照光(1) F2:照光(2) F3:照光(3) F4:冷凍 F5:KOH\n"
                                "F7:門診動態開關 F8:快速輸入 F9:腫瘤 F10:切片 F11:快速完成 F12:中止")
            if his_disabled_reason:
                hotkeys_to_register = {'F7': _adaptive_descs['F7']}
                hotkey_info_text = f"F7:門診動態開關 · HIS 熱鍵已停用 ({his_disabled_reason})"
            else:
                hotkeys_to_register = dict(_adaptive_descs)

            # ─── 熱鍵守門：F1-F5 嚴格 (僅 TFopdmain)；F9-F12 寬鬆 (含醫院子視窗) ────
            # 使用者反映：
            #   1. F5 在 Chrome 會卡到瀏覽器刷新 → suppress=False (放過 keypress)
            #   2. F1-F5 在 TfrmOpdCS (排檢) 不能執行 → 必須嚴格 (only TFopdmain)
            #   3. F11/F9/F10/F12 在醫院子視窗 (popup/同意書/警告 dialog) 點要
            #      還能觸發 → 寬鬆，允許所有已知醫院 class
            #   4. F7 浮動門診動態 / F8 快速輸入可在任何 app 觸發
            #      → 完全不檢查 class
            HOTKEY_STRICT_CLASSES = {"TFopdmain"}
            HOTKEY_LENIENT_CLASSES = {
                "TFopdmain",       # 主視窗
                "TOrMain",         # 同意書視窗
                "Tfm_agree",       # 列印同意 popup
                "TfrmOrrSentence", # 片語 popup
                "#32770",          # Windows 標準對話框 (警告/確認等)
                "TFOpdMsg1",       # 疼痛指數
                "TFOPDPreg",       # 預約掛號
                "TfAskDlg",        # 乳房篩檢 / 一般 ask
                "TfAskDlg2",       # 健保藥費管控
                "TMessageForm",    # Delphi 通用 message box
                "TFTunMsg",        # 轉診提示
                "TFAllergyB",      # 藥物過敏記錄
                "TFrmAllergyM01",  # 過敏記錄維護-醫師端
            }
            STRICT_HOTKEYS = {'F1', 'F2', 'F3', 'F4', 'F5'}
            NO_GUARD_HOTKEYS = {'F7', 'F8'}  # 跳過 class 檢查，任何 app 都能觸發

            def _hotkey_guard(action_fn, key_name, strict):
                allow = HOTKEY_STRICT_CLASSES if strict else HOTKEY_LENIENT_CLASSES
                tag = "(嚴格)" if strict else "(寬鬆)"
                def _wrapped():
                    try:
                        foreground_reader = getattr(
                            self, "_hotkey_foreground_reader", _read_hotkey_foreground_window)
                        foreground = foreground_reader()
                        if foreground is None:
                            _log_hotkey_skip(key_name, "讀不到前景視窗")
                            return
                        fg_hwnd, class_name = foreground
                        if class_name not in allow:
                            _log_hotkey_skip(
                                key_name, "前景=%r 不在 allow list %s",
                                class_name, tag)
                            return
                        # [L5 2026-07-09] #32770 是【任何程式】共用的 Windows 標準對話框 class;
                        # 只憑 class 放行會讓別的程式的對話框在前景時也能觸發 F9-F12(對 HIS 背景
                        # 亂動)。額外要求該 #32770 確實屬於 HIS 行程,否則 skip。其餘 class 都是 HIS
                        # 專屬,不需此檢查。找不到 HIS/取不到 PID → 保守 skip。
                        if class_name == "#32770":
                            find_his_window = getattr(
                                self, "_hotkey_his_window_finder", _find_hospital_main_window)
                            get_window_pid = getattr(
                                self, "_hotkey_window_pid_reader", _get_window_pid)
                            his_hwnd = find_his_window()
                            his_pid = get_window_pid(his_hwnd) if his_hwnd else 0
                            if not his_pid or get_window_pid(fg_hwnd) != his_pid:
                                _log_hotkey_skip(key_name, "前景 #32770 不屬 HIS 行程")
                                return
                    except Exception:
                        _log_hotkey_skip(key_name, "前景偵測失敗(保險略過)")
                        logging.debug("[hotkey] 前景偵測失敗細節", exc_info=True)
                        return
                    action_fn()
                return _wrapped

            def _blackout_gate(callback, key_name):
                """★[2026-07-30] 黑幕蓋著時吃掉這一次熱鍵。★

                醫師為了喚醒螢幕按的那一下，可能就是 F1/F9 —— 若照樣觸發，就會在他
                【還看不見畫面】的狀態下對 HIS 寫劑量/計費。黑幕會被同一下按鍵收起，
                所以再按一次就正常運作；代價是喚醒後要多按一次，安全遠大於便利。
                （F12 中止不走這裡：救援鍵不可被吃掉，而且中止從不造成傷害。）"""
                def _gated():
                    if screen_blackout_should_eat_this_hotkey():
                        logging.info("[hotkey] %s 在黑幕期間觸發 → 只喚醒螢幕，"
                                     "本次不執行（請再按一次）", key_name)
                        return
                    callback()
                return _gated

            # [R8-P2 外審 r1] ★交易閘門★:rollback 靠 `keyboard.unhook_all()`,而它可能
            # 失敗(add_hotkey 會失敗的時候,正是 hook 機制不健康的時候 —— 兩者相關聯)。
            # 不變量「未完整提交的熱鍵不可執行」★不可以依賴 unhook 成功★:每個 callback
            # 外面包一層閘門,只有「本交易已提交」時才放行。交易開始就把 committed 清成
            # None → 上一筆交易殘留的 callback(若開頭 unhook 也失敗)同樣變成 inert。

            def _txn_gate(callback, key_name, txn=_txn):
                def _gated():
                    if getattr(self, '_shutting_down', False) or stop_event_main.is_set():
                        return
                    if getattr(self, '_hotkey_txn_committed', None) != txn:
                        logging.warning(
                            "[hotkey] %s 屬於未完整提交的註冊交易(txn=%s)→ 不執行",
                            key_name, txn)
                        return
                    # [2026-11-03] keyboard 套件的事件處理緒不攔例外:任何 callback 拋出 →
                    # 該緒結束,F1~F12、縮寫、心跳全部無聲失效到重啟。最外層一律攔下。
                    try:
                        callback()
                    except Exception:
                        logging.exception(
                            "[hotkey] %s 處理例外(已攔下,其他熱鍵維持可用)", key_name)
                return _gated

            def _read_modifier_held():
                return bool(getattr(
                    self, "_hotkey_modifier_reader", _hotkey_modifier_held)())

            key_down = getattr(keyboard_backend, "KEY_DOWN", "down")

            def _snapshot_modifiers(event):
                """跑在 Windows LL hook 執行緒、事件入佇列之前(blocking_keys):記下按下
                F 鍵那一刻的 OS 修飾鍵狀態。處理緒可能延遲(例:縮寫的 IME 查詢),到時候
                才讀會把已經放開的 Ctrl+F1 誤當單按 F1。必須極快、一律回 True(不攔截按鍵)、
                不可拋出。"""
                if getattr(event, "event_type", None) == key_down:
                    try:
                        setattr(event, _HOTKEY_MODIFIER_SNAPSHOT_ATTR, _read_modifier_held())
                    except Exception:
                        pass
                return True

            def _plain_key_gate(callback, key_name):
                """F 鍵改用單鍵 scan code 觸發後,保留「只有單按才執行」:按下那一刻
                Ctrl/Alt/Shift/Win 有按著就略過(與舊 add_hotkey 的組合鍵語意一致)。
                callback 已由 _txn_gate 包住、不會拋出;本層的判斷也自己攔例外。"""
                def _gated(event=None):
                    try:
                        held = getattr(event, _HOTKEY_MODIFIER_SNAPSHOT_ATTR, None)
                        if held is None:   # 沒有 hook 執行緒快照(不應發生)→ 退回現讀
                            held = _read_modifier_held()
                        if held:
                            _log_hotkey_skip(key_name, "同時按著 Ctrl/Alt/Shift/Win")
                            return
                    except Exception:
                        logging.exception("[hotkey] %s 修飾鍵判斷例外 → 本次不執行", key_name)
                        return
                    callback()
                return _gated

            if not safe_unhook_all_hotkeys(keyboard_backend):
                logging.error(
                    "[hotkey] 交易開頭 unhook_all 失敗 —— 上一筆交易的熱鍵可能仍掛著,"
                    "已由交易閘門封鎖(committed=None),本次註冊繼續")
            for key, (func, name) in hotkeys_to_register.items():
                f_use = func
                # F11(快速完成)執行中再按 F11 → 終止前一次、改從這次重新開始;
                # 其餘熱鍵維持「忙碌中略過」。
                _preempt = (key == 'F11')
                def _clinical_action(f=f_use, n=name, p=_preempt, txn=_txn, k=key):
                    if (getattr(self, 'val_out_of_hospital', False)
                            or getattr(self, '_hotkey_txn_committed', None) != txn):
                        return

                    def run_if_still_enabled():
                        if (not getattr(self, 'val_out_of_hospital', False)
                                and getattr(self, '_hotkey_txn_committed', None) == txn):
                            if k in _PET_OVERLAY_EXEMPT_HOTKEYS:
                                return f()
                            # [外審 2026-12-04 P1] 熱鍵動作期間把桌面寵物全部藏起來:動作裡有
                            # 實體點擊 HIS 欄位與螢幕取樣,寵物爬過去會接走點擊或被當成畫面內容。
                            # 第 2 輪:藏不好(確認不了看不見)就整個中止,不冒險。
                            with _desk_pet_overlays_hidden() as pets_hidden:
                                if pets_hidden is not False:
                                    return f()
                            _warn_pets_not_hidden(k)
                        return False

                    self.run_subsystem_in_thread(run_if_still_enabled, n, preempt_same=p)
                action: Callable[[], None] = (self._request_floating_clinic_toggle
                                               if key == 'F7' else _clinical_action)
                if key in NO_GUARD_HOTKEYS:
                    # 完全跳過 class guard — 任何 app 都觸發 (e.g. F8 在瀏覽器)
                    callback = action
                else:
                    strict = key in STRICT_HOTKEYS
                    callback = _hotkey_guard(action, key, strict)
                callback = _blackout_gate(callback, key)
                callback = _txn_gate(callback, key)   # 未提交一律不執行
                if key == 'F7':
                    # Non-suppressing add_hotkey release callbacks lose the released
                    # key from the library's pressed-key table before dispatch.
                    keyboard_backend.on_release_key(
                        key, lambda _event, action=callback: action(), suppress=False)
                else:
                    # [2026-11-03] 不用 add_hotkey:它要求「keyboard 記錄的按住鍵整組 ==
                    # (F1,)」才觸發。鎖定螢幕/UAC/Ctrl+Alt+Del/遠端桌面切換常漏收某鍵的
                    # KEY_UP,該鍵永遠留在套件的按住表 → 之後每次 F1 都被當成組合鍵,
                    # 無聲失效到重啟。on_press_key 只比對本鍵 scan code;組合鍵由
                    # _plain_key_gate 依 hook 執行緒拍下的 OS 修飾鍵快照排除。
                    keyboard_backend.hook_key(key, _snapshot_modifiers, suppress=True)
                    keyboard_backend.on_press_key(
                        key, _plain_key_gate(callback, key), suppress=False)
            if not his_disabled_reason:
                # F12 (中止) 是救援鍵：自動化執行中不做前景限制；平常仍用寬鬆 guard。
                f12_guarded = _hotkey_guard(
                    self.interrupt_automation, 'F12', strict=False)

                def _f12_callback():
                    if should_bypass_foreground_guard(
                        'F12',
                        subsystem_running=getattr(self, '_subsystem_running', False),
                    ):
                        self.interrupt_automation()
                        return
                    f12_guarded()

                # 中止鍵同樣不走 add_hotkey(理由同上);救援鍵不查修飾鍵,任何 F12 都可中止。
                f12_action = _txn_gate(_f12_callback, 'F12')
                keyboard_backend.on_press_key(
                    'F12', lambda _event: f12_action(), suppress=False)
            # 全部適用熱鍵註冊成功才提交（院外／解析度不符僅 F7）。
            self._hotkey_txn_committed = _txn
            self._floating_hotkey_registered = True

            self.hotkey_text_label.config(text=hotkey_info_text)
            put_ui_message(self.ui_queue, UiStatusMessage(text=f'狀態: 熱鍵註冊成功 ({profile})，等待指令...'))
            logging.info(f"Hotkeys registered successfully for {profile}.")
            # [穩定性] 註冊成功 → 重置 retry 計數
            self._hotkey_register_retry_count = 0
            # 縮寫速寫：F1-F12 註冊完成後重掛 abbrev hook（unhook_all 會清掉）
            try:
                self._install_abbrev_listeners()
            except Exception:
                logging.exception("[abbrev] setup_hotkeys 結尾 install 失敗")
        except Exception as e:
            # [外審 r2] ★進來第一件事:撤銷提交★。提交點在 F12 掛上之後,但後面的
            # label/UI 佇列/log 仍可能拋例外 —— 那時 committed 已經等於本交易,若 rollback
            # 的 unhook_all 又失敗,整組 callback 會在「畫面說註冊失敗」的狀態下照樣執行。
            # 不論例外發生在哪一步,離開本函式時 committed 一律不等於任何存活的交易。
            self._hotkey_txn_committed = None
            self._floating_hotkey_registered = False
            logging.error(f"Failed to register hotkeys: {e}", exc_info=True)
            # [R8-P2 2026-09-03] ★註冊是一筆交易:中途任何一鍵失敗 → 全部 rollback★。
            # F1~F11 是逐一 add_hotkey、F12(中止=救援鍵)排在最後。第 k 鍵拋例外時,
            # 前 k-1 鍵已經掛上而且★仍然有效★:畫面說「熱鍵註冊失敗」,實際上會對
            # HIS 寫劑量/計費的 F1~F5 還按得動,而中止鍵可能剛好不存在。30 秒後 retry
            # 才會再 unhook_all;第 5 次仍失敗就放棄 → 半套熱鍵一直留到手動重啟。
            # 本函式結束時只允許兩種狀態:★完整成功,或 clinical hotkeys = 0★。
            # [外審 r1] rollback 本身也可能失敗 —— 那時 registry 裡仍有半套,但它們
            # 全部包著交易閘門而 committed 仍是 None → ★一顆都不會執行★。這裡據實
            # 記 ERROR,不可以假裝拔乾淨了。
            if not safe_unhook_all_hotkeys(keyboard_backend):
                logging.error(
                    "[hotkey] 註冊失敗後 rollback(unhook_all)也失敗 —— 半套熱鍵仍在"
                    " registry,但已由交易閘門封鎖(committed=None),不會執行")
            # [AB-09] ★縮寫速寫獨立於熱鍵,失敗路徑也一定要重掛★,而且★要排在
            # rollback 之後★(反過來會把剛掛好的 abbrev hook 又拔掉)。
            # 其餘每一條 unhook 路徑(院外模式、解析度不符)都有重掛,只有這裡漏了。
            try:
                self._install_abbrev_listeners()
            except Exception:
                logging.exception("[abbrev] 熱鍵註冊失敗路徑 install 失敗")
            put_ui_message(self.ui_queue, UiStatusMessage(text='狀態: 熱鍵註冊失敗! 請檢查權限'))
            self.hotkey_text_label.config(text="熱鍵註冊失敗!")
            es = str(e)
            self.hotkey_display_note.set(f"熱鍵註冊失敗 · {es[:42]}…" if len(es) > 42 else f"熱鍵註冊失敗 · {es}")
            # [穩定性] 失敗自動 retry：30 秒後重試，最多 5 次 (給管理員授權 / 鍵盤
            # hook 隊伍清空時間)。超過 5 次就放棄，使用者要手動重啟主程式。
            try:
                self._hotkey_register_retry_count = getattr(
                    self, '_hotkey_register_retry_count', 0) + 1
                if self._hotkey_register_retry_count <= 5:
                    delay_ms = 30 * 1000
                    logging.warning(
                        "熱鍵註冊失敗，第 %d 次重試將在 30s 後 (最多 5 次)",
                        self._hotkey_register_retry_count)
                    if not getattr(self, '_shutting_down', False):
                        self.root.after(delay_ms, self.setup_hotkeys)
                else:
                    logging.error(
                        "熱鍵註冊已連續失敗 %d 次，放棄自動 retry — 請手動重啟主程式",
                        self._hotkey_register_retry_count)
            except Exception:
                logging.debug("hotkey retry 排程失敗", exc_info=True)

    def _on_hotkey_heartbeat_event(self, _event=None):
        """heartbeat hook callback：每個按鍵事件都會觸發。必須極快（跑在 keyboard
        listener thread，太慢會害 LL hook 被 Windows timeout 移除——正是我們要防的）。
        只記一個時間戳，不做任何其他事。"""
        self._hk_last_event_monotonic = time.monotonic()

    def _install_hotkey_heartbeat(self):
        """(重)掛一個輕量全域鍵盤 hook，對每個按鍵事件蓋時間戳。守護程式用它跟
        OS 層級的輸入時間比對，偵測「Windows 已靜默移除我們的 hook」。任何
        unhook_all() 之後都要重掛。本方法可重複呼叫（先移除舊把手再掛，不累積）。"""
        kb = hotkey_modules.keyboard
        if kb is None:
            return
        old = getattr(self, '_hk_heartbeat_handle', None)
        if old is not None:
            try:
                kb.unhook(old)
            except Exception:
                pass  # unhook_all 可能已清掉它，把手失效屬正常
            self._hk_heartbeat_handle = None
        try:
            self._hk_heartbeat_handle = kb.hook(self._on_hotkey_heartbeat_event)
            # 剛掛好視為「剛確認存活」，避免裝好瞬間就被誤判為安靜
            self._hk_last_event_monotonic = time.monotonic()
            self._hk_dead_strikes = 0
        except Exception:
            logging.exception("[hotkey] heartbeat hook 安裝失敗")
            self._hk_heartbeat_handle = None

    def _probe_hotkey_hook_alive(self, timeout_sec: float = 0.6) -> bool:
        """主動探針：注入一個無副作用的 F24，看 heartbeat hook 有沒有在
        timeout 內捕捉到（hook 活著一定攔得到自己注入的鍵；被 Windows 移除則攔不到）。
        判定方式不依賴鍵名解析，只看 heartbeat 時間戳有沒有前進，較穩健。
        無法注入/keyboard 未就緒時回 True（無從判定就不誤殺）。"""
        kb = hotkey_modules.keyboard
        if kb is None:
            return True
        before = getattr(self, '_hk_last_event_monotonic', 0.0)
        try:
            from cmuh_common.abbrev_engine import inject_vk_tap
            if not inject_vk_tap(PROBE_VK):
                return True  # SendInput 沒送出，無從判定，不誤殺
        except Exception:
            logging.debug("[hotkey] 探針注入失敗", exc_info=True)
            return True
        deadline = time.monotonic() + max(0.1, timeout_sec)
        while time.monotonic() < deadline:
            if getattr(self, '_hk_last_event_monotonic', 0.0) != before:
                return True  # heartbeat 前進 → hook 活著（攔到了注入的鍵）
            time.sleep(0.03)
        return False

    def _hotkey_health_tick(self):
        """守護程式每輪：偵測全域熱鍵 hook 是否已失效；確認失效且閒置時自動重啟。"""
        # 自動化執行中跳過：(1) 此時熱鍵剛觸發過、hook 必然活著；(2) 不在自動化
        # 流程中途注入 F24 探針，避免干擾。
        if (getattr(self, '_shutting_down', False)
                or getattr(self, '_subsystem_running', False)
                or not getattr(self, '_heavy_modules_ready', False)
                or hotkey_modules.keyboard is None):
            return
        has_profile = bool(getattr(self, 'hotkey_profile', None)
                           or getattr(self, 'hotkey_version', None))
        # [fix C 2026-06-09] 縮寫速寫獨立於 HIS 模式：院外模式/解析度不符雖沒掛 F 鍵，
        # 縮寫 hook 仍可能在跑(共用同一個 keyboard 底層 hook)。原本 has_profile=False
        # 直接 return → 這種模式下 hook 被 Windows 移除(LowLevelHooksTimeout)時縮寫
        # 無聲失效、沒人偵測。改為「有 F 鍵 profile 或 縮寫啟用中」都要監看。
        _abbrev_cfg = getattr(self, '_abbrev_config_cache', None)
        abbrev_active = bool(_abbrev_cfg is not None
                             and getattr(_abbrev_cfg, 'enabled', False))
        if not has_profile and not abbrev_active and not getattr(self, '_floating_hotkey_registered', False):
            return  # 沒 F 鍵熱鍵也沒啟用縮寫：無 hook 可監看

        now = time.monotonic()
        hook_silent = now - getattr(self, '_hk_last_event_monotonic', now)
        # 近期看過真實按鍵 → hook 確定活著，連 strike 歸零、不浪費注入探針
        if not should_probe_hook_health(hook_silent):
            self._hk_dead_strikes = 0
            return

        # [2026-11-03] 閒置秒數必須在探針【之前】讀:探針以 SendInput 注入 F24,Windows
        # 會把它算成使用者輸入、閒置歸零 → 之後讀永遠 < 30s,自動重啟條件永遠達不到。
        idle = system_idle_seconds()
        # hook 安靜一段時間（可能只是沒人打字，也可能 hook 死了）→ 主動探針確認
        if self._probe_hotkey_hook_alive():
            self._hk_dead_strikes = 0
            return

        self._hk_dead_strikes = getattr(self, '_hk_dead_strikes', 0) + 1
        logging.warning("[hotkey] 健康探針未回應（連續 %d 次）", self._hk_dead_strikes)
        if not is_hook_probe_failure_confirmed(self._hk_dead_strikes):
            return  # 單次可能是暫態 race，等下一輪再確認

        last_restart = getattr(self, '_hk_last_auto_restart_monotonic', 0.0)
        secs_since_restart = (now - last_restart) if last_restart else 1e9
        if should_auto_restart_for_dead_hook(
            hook_dead=True,
            shutting_down=getattr(self, '_shutting_down', False),
            subsystem_running=getattr(self, '_subsystem_running', False),
            modules_ready=getattr(self, '_heavy_modules_ready', False),
            system_idle_sec=idle,
            seconds_since_last_restart=secs_since_restart,
            restarts_this_session=getattr(self, '_hk_auto_restart_count', 0),
            # [SP-03 2026-07-12] idle 門檻 3s→30s:僅在使用者閒置較久才自動重啟,避免操作中打斷。
            # (重啟計數跨行程持久化屬 SP-03 之(b),涉 settings 檔隔離,緩修。)
            idle_required_sec=30.0,
        ):
            self._hk_last_auto_restart_monotonic = now
            self._hk_auto_restart_count = getattr(self, '_hk_auto_restart_count', 0) + 1
            logging.error(
                "[hotkey] 全域熱鍵 hook 已確認失效且使用者閒置 → 自動重啟程式以恢復"
                "（本 session 第 %d 次）", self._hk_auto_restart_count)
            put_ui_message(self.ui_queue, UiStatusMessage(
                text="狀態: 熱鍵失效，正在自動重啟以恢復…"))
            self.root.after(0, self._restart_app)
        else:
            logging.warning(
                "[hotkey] hook 已失效但暫不重啟（idle=%.1fs, automation=%s, "
                "已重啟=%d 次）— 待安全時機再處理",
                idle, getattr(self, '_subsystem_running', False),
                getattr(self, '_hk_auto_restart_count', 0))

    def run_hotkey_guardian(self):
        existing = getattr(self, "_hotkey_guardian_thread", None)
        if existing is not None and existing.is_alive():
            logging.debug("Hotkey guardian already running; duplicate start ignored.")
            return

        def guardian_loop():
            while not stop_event_main.is_set():
                if stop_event_main.wait(GUARDIAN_INTERVAL_SEC):
                    break
                try:
                    self._hotkey_health_tick()
                except Exception:
                    logging.exception("[hotkey] guardian tick 例外")

        self._hotkey_guardian_thread = threading.Thread(
            target=guardian_loop,
            name="HotkeyGuardian",
            daemon=True,
        )
        self._hotkey_guardian_thread.start()
    
    def _run_single_duty_query(self, fn, third_arg):
        s = _get_thread_local_duty_session()
        try:
            return bool(fn(self.ui_queue, s, third_arg))
        except Exception as e:
            logging.error(f"_fetch_all_duty_info: {fn.__name__} error: {e}", exc_info=True)
            return False

    def _fetch_all_duty_info(self, force=False):
        """並行查詢值班（forward01）。每筆獨立 Session，總耗時約為最慢一筆，而非四筆相加。
        若院內伺服器對併發敏感，可改回循序或改為 submit 單一 worker 內 for 迴圈。
        """
        if self.val_out_of_hospital:
            logging.info("院外模式開啟中，跳過所有值班查詢")
            return False
        today_str = date.today().isoformat()
        with self._duty_fetch_lock:
            if self._duty_fetch_worker_running:
                logging.info("值班資訊上一輪仍在查詢，略過重複請求")
                return False
            if (not force) and self._duty_last_fetch_date == today_str:
                logging.info("值班資訊今日已查詢，略過重抓（跨日才強制更新）")
                return True
            self._duty_fetch_worker_running = True

        try:
            duty_jobs = [
                (fetch_duty_doctor, self.r_doctor_map),
                (fetch_saturday_duty_doctor, self.r_doctor_map),
                (fetch_duty_vs, "today_vs"),
                (fetch_duty_vs, "saturday_vs"),
            ]
            all_succeeded = True
            with ThreadPoolExecutor(
                max_workers=len(duty_jobs),
                thread_name_prefix="DutyInfo",
            ) as duty_pool:
                futures = [
                    duty_pool.submit(self._run_single_duty_query, fetch_func, third_arg)
                    for fetch_func, third_arg in duty_jobs
                ]
                for f in as_completed(futures):
                    try:
                        if not f.result():
                            all_succeeded = False
                    except Exception as e:
                        all_succeeded = False
                        logging.error(f"_fetch_all_duty_info future: {e}", exc_info=True)
            if all_succeeded:
                self._duty_last_fetch_date = today_str
            else:
                logging.warning("值班資訊部分查詢失敗，不寫入今日完成快取")
            return all_succeeded
        finally:
            with self._duty_fetch_lock:
                self._duty_fetch_worker_running = False

    def _get_doctor_threshold_map(self, doctor_name):
        return build_doctor_threshold_map(doctor_name, self.threshold_settings)

    def _sync_alert_enabled_snapshot(self) -> None:
        """把各醫師止掛提醒開關讀成【純 bool 快照】,供背景執行緒安全讀取。

        ★必須在 UI 執行緒呼叫★(這裡才會碰 tk BooleanVar)。呼叫時機:建構、開關被
        勾選/取消、還原預設 —— 與舊的 val_alert_* 賦值點完全相同。

        [2026-08-06 外審] 舊的 self.val_alert_shen/chen/huang/hsieh 是【只寫不讀】的
        死碼(12 個賦值、0 個讀取),卻被源碼字串測試保護著。改成這份真的會被
        `_is_doctor_alert_enabled()` 讀取的快照 —— 同 val_out_of_hospital 的既有理由:
        排程執行緒的 dynamic_cl_checker 不可以直接 .get() tk 變數。"""
        snapshot = {}
        for doctor_name, attr in ALERT_DOCTORS.items():
            flag = getattr(self, attr, None)
            try:
                snapshot[doctor_name] = bool(flag is not None and flag.get())
            except Exception:
                logging.debug("[ALERT] 讀取 %s 開關失敗,視為關閉", attr, exc_info=True)
                snapshot[doctor_name] = False
        self._alert_enabled = snapshot

    def _is_doctor_alert_enabled(self, doctor_name) -> bool:
        """該醫師的止掛提醒開關是否開著。不在 ALERT_DOCTORS 註冊表 → False。

        [2026-08-06 外審 P1-01] 所有通知路徑共用此判斷,不再各自寫
        `doc_name == "X" and self.alert_x_enabled.get()`(那正是漏接的根源)。
        優先讀 `_sync_alert_enabled_snapshot()` 建立的純 bool 快照(背景執行緒安全);
        快照尚未建立時(建構中途)才退回直接讀開關。狀態不明一律當關閉(fail-closed):
        寧可不寄,也不要在狀態不明時寄錯信。"""
        attr = ALERT_DOCTORS.get(doctor_name)
        if not attr:
            return False
        snapshot = getattr(self, "_alert_enabled", None)
        if isinstance(snapshot, dict) and doctor_name in snapshot:
            return bool(snapshot[doctor_name])
        flag = getattr(self, attr, None)
        if flag is None:
            return False
        try:
            return bool(flag.get())
        except Exception:
            logging.debug("[ALERT] 讀取 %s 開關失敗,視為關閉", attr, exc_info=True)
            return False

    def _enabled_doctor_threshold_maps(self) -> dict:
        """{醫師: 門檻表} —— 只含【開關已開且有門檻】者。通知路徑的單一入口。

        當週行事曆、遠期背景掃描、優先刷新分級都用這個,確保「新增一位醫師」不可能
        只有部分路徑生效(2026-08-06 P1-01)。"""
        result = {}
        for doctor_name in ALERT_DOCTORS:
            if not self._is_doctor_alert_enabled(doctor_name):
                continue
            threshold_map = self._get_doctor_threshold_map(doctor_name)
            if threshold_map:
                result[doctor_name] = threshold_map
        return result

    def _get_all_doctors_data_snapshot(self):
        with self._doctor_data_lock:
            return deepcopy(self.all_doctors_data)

    def _is_doctor_near_alert_threshold(self, doctor_name, doctors_data_snapshot=None):
        if not doctor_name:
            return False
        today = date.today()
        weekday_idx = today.weekday()
        data_source = doctors_data_snapshot if doctors_data_snapshot is not None else self._get_all_doctors_data_snapshot()
        threshold_map = self._get_doctor_threshold_map(doctor_name)
        if not threshold_map:
            return False
        doc_no = ""
        for doc in self.doctors_list:
            if doc.get("name") == doctor_name:
                doc_no = str(doc.get("doc_no", ""))
                break
        for lookup_key in (doc_no, doctor_name):
            if not lookup_key:
                continue
            doc_data = data_source.get(lookup_key)
            if not doc_data or not isinstance(doc_data, dict) or "error" in doc_data:
                continue
            sessions = doc_data.get(today)
            if not sessions:
                continue
            return is_near_alert_threshold(sessions, weekday_idx, threshold_map, margin=10)
        return False

    def _doctor_alert_proximity_tier(self, doctor_name, doctors_data_snapshot=None):
        """[2026-07-13 使用者] 回傳醫師鄰近止掛門檻的等級（決定優先刷新間隔）：
          'critical' 已達門檻-3  → 每 10 分刷新該醫師一次（±10-20% 抖動）
          'mid'      已達門檻-5  → 每 15 分刷新該醫師一次（±10-20% 抖動）
          'near'     已達門檻-10 → 每 30 分刷新該醫師一次（±10-20% 抖動）
          None       皆非        → 不納入優先刷新（走一般 3 小時全體刷新）
        純讀當前快取，只刷該醫師、不連動其他醫師。

        [2026-08-06 外審 P2-01] 提醒開關關閉的醫師一律回 None ——「這台不負責該醫師
        的止掛監測」時，把他升到 10/15/30 分高頻刷新只是白白增加院方請求（行事曆
        上色與寄信同樣受開關管控，不刷也不影響顯示）。黃建仁/謝佳陵有原廠門檻，
        若不擋，即使開關預設關也會被拉進高頻刷新。"""
        if not doctor_name:
            return None
        if not self._is_doctor_alert_enabled(doctor_name):
            return None
        threshold_map = self._get_doctor_threshold_map(doctor_name)
        if not threshold_map:
            return None
        today = date.today()
        weekday_idx = today.weekday()
        data_source = (doctors_data_snapshot if doctors_data_snapshot is not None
                       else self._get_all_doctors_data_snapshot())
        doc_no = ""
        for doc in self.doctors_list:
            if doc.get("name") == doctor_name:
                doc_no = str(doc.get("doc_no", ""))
                break
        for lookup_key in (doc_no, doctor_name):
            if not lookup_key:
                continue
            doc_data = data_source.get(lookup_key)
            if not doc_data or not isinstance(doc_data, dict) or "error" in doc_data:
                continue
            sessions = doc_data.get(today)
            if not sessions:
                continue
            # 由最接近門檻往外判：門檻-3→critical、門檻-5→mid、門檻-10→near。
            if is_near_alert_threshold(sessions, weekday_idx, threshold_map, margin=3):
                return "critical"
            if is_near_alert_threshold(sessions, weekday_idx, threshold_map, margin=5):
                return "mid"
            if is_near_alert_threshold(sessions, weekday_idx, threshold_map, margin=10):
                return "near"
            return None
        return None

    @staticmethod
    def _priority_refresh_interval_for_tier(tier: str) -> int:
        """優先刷新目標間隔(秒)，帶 ±(10%~20%) 隨機避免固定節拍（反 bot，同 reg64 隨機的
        理由）：門檻-3(critical)→ 10 分、門檻-5(mid)→ 15 分、門檻-10(near)→ 30 分，各
        套 ±10-20% 抖動（對齊 30 秒喚醒網格 → 實際觸發即此值、不回退基準）。未知 tier
        退回 near(30 分)基準。"""
        base = PRIORITY_REFRESH_TIER_BASE.get(tier, PRIORITY_REFRESH_TIER_BASE["near"])
        return _priority_refresh_interval_seconds(base)

# --- [修正] 背景任務啟動 (修正重開機邏輯) ---
    def start_background_tasks(self):
        if self._background_tasks_started:
            logging.warning("Background tasks already started; duplicate start ignored.")
            return
        self._background_tasks_started = True
        logging.info("Starting background tasks loop via ThreadPoolExecutor...")

        def _submit_startup_background(task_name, fn, *args, attempt=1):
            future = self.bg_executor.submit(fn, *args)

            def _retry_if_rejected(fut):
                try:
                    rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
                except Exception:
                    rejected = False
                if not rejected or getattr(self, '_shutting_down', False):
                    return
                if attempt >= 3:
                    logging.error("[STARTUP] %s 放棄：背景佇列持續滿載", task_name)
                    return
                logging.warning("[STARTUP] %s 延後重試 (%d/3)：背景佇列已滿", task_name, attempt + 1)
                self._run_on_ui_thread(
                    lambda: self.root.after(
                        2000,
                        lambda: _submit_startup_background(
                            task_name,
                            fn,
                            *args,
                            attempt=attempt + 1,
                        ),
                    )
                )

            future.add_done_callback(_retry_if_rejected)
            return future

        # ===== 背景下載所有子程式 (manifest.json 列出的全部檔案) =====
        # 【穩定性 2026.05.20】改回 fire-and-forget。.result(timeout=180) 會阻塞
        # UI thread 等 GitHub raw，院內網路慢時 splash 卡 8-180s。子程式自己也會
        # 做 check_and_update，不必由主程式同步保證。
        _submit_startup_background("update-check", self.check_and_update, False)

        # [2026-07-24 使用者] 螢幕 15 分鐘後可關閉、但主機不休眠。
        # SetThreadExecutionState 必須在【主緒】呼叫(ES_CONTINUOUS 綁定呼叫緒的存活,
        # 主緒=Tk mainloop 與行程同壽命);powercfg 批次丟背景(subprocess 不卡 UI)。
        _keep_system_awake_display_free()
        _submit_startup_background("power-policy", _apply_never_sleep_power_plan)
        # [2026-07-30 使用者] 黑幕（自製全黑螢幕保護）——SC_MONITORPOWER 被 DISPLAY
        # wake lock 壓住時螢幕根本不會關，而那件事【無法回讀】。黑幕是我們自己畫的
        # 視窗，不受電源管理影響，而且可以回讀（見 cmuh_common/screen_blackout.py）。
        # busy_fn 用本行程的自動化旗標：主程式有「螢幕擷取 + OCR」路徑（F2/F3 照光
        # 卡號），topmost 黑視窗會讓它擷到全黑。
        global _screen_blackout, _screen_blackout_root
        try:
            from cmuh_common.screen_blackout import ScreenBlackout
            _screen_blackout_root = self.root
            _screen_blackout = ScreenBlackout(
                self.root,
                idle_seconds_fn=_idle_seconds,
                busy_fn=lambda: bool(getattr(self, "_subsystem_running", False)))
        except Exception:
            logging.warning("[黑幕] 初始化失敗（仍會送 SC_MONITORPOWER）",
                            exc_info=True)
            _screen_blackout = None
            _screen_blackout_root = None
        # ★[2026-07-31 使用者定案] 閒置 15 分鐘自動關螢幕的 watchdog 已移除★
        #   螢幕只由「設定頁 →『立即黑螢幕』按鈕」控制（`_blackout_now`）。

        self.startup_phase_text.set("任務排程")

        def _startup_priority_refresh():
            """[O5 優化] 拆兩波啟動：BATCH_1（主院多）500ms 立即跑、
            BATCH_2（含院外 AUH/東區）1500ms 後再跑，讓首屏更快出現資料。"""
            if self._initial_priority_refresh_done:
                return
            by_name = {d.get("name"): d for d in DOCTORS}
            batch_1 = [by_name[n] for n in REFRESH_QUERY_BATCH_1 if n in by_name]
            batch_2 = [by_name[n] for n in REFRESH_QUERY_BATCH_2 if n in by_name]

            self._startup_defer_full_until_priority_done = bool(batch_1 or batch_2)
            self._startup_priority_phase_b_pending = bool(batch_2)

            if batch_1:
                logging.info(f"[STARTUP] phase A refresh doctors={len(batch_1)} (主院優先)")
                self._trigger_refresh(False, batch_1)

            if batch_2:
                # 1.5 秒後跑第二波（含院外，timeout 已縮短為 2s 不會卡太久）
                def _phase_b():
                    logging.info(f"[STARTUP] phase B refresh doctors={len(batch_2)} (含院外)")
                    self._startup_priority_phase_b_pending = False
                    self._trigger_refresh(False, batch_2)
                self.root.after(1500, _phase_b)

            if not (batch_1 or batch_2):
                # 無 priority 醫師則直接跑全部
                self._trigger_refresh(False)

            self._initial_priority_refresh_done = True

        self.root.after(500, _startup_priority_refresh)
        self.root.after(1500, lambda: _submit_startup_background(
            "master-schedule", load_master_schedule_in_background, self.ui_queue))
        self.root.after(3500, self.update_clock_status_from_web)

        # 值班四筆在 _fetch_all_duty_info 內並行，每筆獨立 Session；啟動略提前以縮短首屏等待
        self.root.after(2500, lambda: _submit_startup_background(
            "duty-info", self._fetch_all_duty_info))

        # [O13] 啟動後 6 秒背景暖機 Chrome：使用者第一次按打卡狀態時 Chrome 已就緒（省 ~3 秒）
        # 條件：credentials.json 存在（使用者已設定過帳密）才暖機，避免無謂啟動
        def _prewarm_chrome():
            try:
                cred_path = get_conf_path('credentials.json')
                if not os.path.exists(cred_path):
                    logging.debug("[O13] credentials.json 不存在，跳過 Chrome 暖機")
                    return
                logging.info("[O13] 背景暖機 Chrome ...")
                d = _get_or_create_status_driver()
                if d:
                    logging.info("[O13] Chrome 暖機完成（下次打卡狀態查詢免等啟動）")
            except Exception:
                logging.debug("[O13] Chrome 暖機例外（忽略）", exc_info=True)
        self.root.after(6000, lambda: _submit_startup_background(
            "chrome-prewarm", _prewarm_chrome))

        # [GPT-5.6 批次三] 開機稽核健康檢查:上次執行若有截斷/毀損(當機、磁碟滿),
        # 開機就發現並寄信,而不是等事故後翻帳本。延後 12s 避開啟動高峰;背景跑。
        self.root.after(12000, lambda: _submit_startup_background(
            "audit-health-startup", audit_health_check))

        # [P1-03] 開機也清一次保留期:每天重開程式的機器不會跑到 07:15 那個排程,
        # 只有排程就等於「這台機器永遠不清」。18s 排在稽核檢查之後,避開啟動高峰。
        self.root.after(18000, lambda: _submit_startup_background(
            "retention-sweep-startup", run_retention_sweep))

        # [GPT-5.6 P2-03] 開機把「已通知改版版本」從磁碟載回記憶體 → 重啟後同一改版不重寄。
        # 早點做(400ms),趕在使用者按第一個 F 鍵、偵測到改版之前;檔案 IO 因此不落在熱鍵路徑。
        # [codex R1 2026-07-23] 走 _if_watchdog 版:非 watchdog 機不寄改版通知,也就不需要(也
        # 不該)碰 his_drift_notified.json;gate 判斷在背景緒做,不落主緒。
        self.root.after(400, lambda: _submit_startup_background(
            "canary-drift-seed", _seed_his_drift_notified_if_watchdog))

        # [O17] 啟動 30 秒後背景清理舊 cache、log 備份、tmp、過期 pyc
        try:
            from cmuh_common.cache_cleanup import schedule_cleanup_in_background
            schedule_cleanup_in_background(self.bg_executor, delay_seconds=30)
        except Exception:
            logging.debug("[O17] schedule_cleanup_in_background 失敗", exc_info=True)

        # [2026-12-16] 戀愛遊戲的圖片不再跟著線上更新:啟動 3 分鐘後、電腦沒人在用時才在背景下載
        try:
            from cmuh_common.romance import assets as _game_pictures
            _game_pictures.start_background(_idle_seconds)
        except Exception:
            logging.debug("[遊戲圖片] 背景下載啟動失敗", exc_info=True)
        
        def run_schedule():
            def _future_was_rejected(future):
                if future is None or not hasattr(future, "done") or not future.done():
                    return False
                try:
                    return isinstance(future.exception(), RejectedExecutionError)
                except Exception:
                    return False

            def run_named_job(job_tag, fn):
                t0 = time.perf_counter()
                logging.info(f"[SCHEDULE:{job_tag}] started")
                try:
                    result = fn()
                    elapsed = time.perf_counter() - t0
                    if _future_was_rejected(result):
                        logging.warning(
                            f"[SCHEDULE:{job_tag}] skipped in {elapsed:.2f}s: background queue full"
                        )
                        return
                    logging.info(f"[SCHEDULE:{job_tag}] finished in {elapsed:.2f}s")
                except Exception as e:
                    elapsed = time.perf_counter() - t0
                    logging.error(f"[SCHEDULE:{job_tag}] failed in {elapsed:.2f}s: {e}", exc_info=True)
                finally:
                    pass

            def dynamic_cl_checker():
                # [2026-07-13 user] 依鄰近門檻等級分三級縮短該醫師的刷新間隔（只刷該醫師、不連動他人）：
                #   門檻-10(near)→ 每 30 分；門檻-5(mid)→ 每 15 分；門檻-3(critical)→ 每 10 分（各 ±10-20% 抖動）。
                #   tier 升/降級即刻改用新間隔。
                try:
                    doctors_data_snapshot = self._get_all_doctors_data_snapshot()
                    now_ts = time.time()
                    for doc in DOCTORS:
                        doc_name = doc.get("name")
                        if not doc_name:
                            continue
                        # [2026-08-06 外審 P2-01] 提醒開關關閉 → 不納入優先刷新
                        # (不寄信也不上色的醫師,高頻刷新只是白增院方請求)。
                        if not self._is_doctor_alert_enabled(doc_name):
                            self._priority_refresh_plan.pop(doc_name, None)
                            continue
                        threshold_map = self._get_doctor_threshold_map(doc_name)
                        if not threshold_map:
                            continue  # 無設定門檻的醫師不納入
                        tier = self._doctor_alert_proximity_tier(
                            doc_name, doctors_data_snapshot=doctors_data_snapshot)
                        if tier is None:
                            self._priority_refresh_plan.pop(doc_name, None)  # 離開門檻區 → 清計畫
                            continue
                        plan = self._priority_refresh_plan.get(doc_name)
                        # tier 首見或改變(升/降級)→ 立刻以新 tier 的目標間隔評估，不等舊間隔跑完
                        if plan is None or plan[0] != tier:
                            target = self._priority_refresh_interval_for_tier(tier)
                            self._priority_refresh_plan[doc_name] = (tier, target)
                        else:
                            target = plan[1]
                        elapsed = now_ts - self._priority_refresh_last_check_time[doc_name]
                        if elapsed >= target:
                            logging.info(
                                f"[SCHEDULE:priority-check] 觸發優先刷新：{doc_name}"
                                f"（{tier} 且距上次≥{int(target // 60)}分）"
                            )
                            future = self.bg_executor.submit(self._trigger_refresh, False, [doc])
                            if _future_was_rejected(future):
                                logging.warning(
                                    f"[SCHEDULE:priority-check] 略過優先刷新：{doc_name}，背景佇列已滿"
                                )
                                continue
                            self._priority_refresh_last_check_time[doc_name] = now_ts
                            # 下一輪依當前 tier 重新隨機間隔，讓刷新時點不固定
                            self._priority_refresh_plan[doc_name] = (
                                tier, self._priority_refresh_interval_for_tier(tier))
                except Exception as e:
                    logging.error(f"[SCHEDULE:priority-check] failed: {e}", exc_info=True)

            # 鄰近門檻檢查：每 PRIORITY_REFRESH_CHECK_SECONDS(30s) 喚醒（細於最短基準 10 分，
            # 讓抖動忠實呈現、不被喚醒粒度侵蝕回固定節拍；內部依 tier 達目標間隔才觸發實際
            # refresh、且只讀快取+比對時間戳，30s 一輪成本極輕）。
            schedule.clear()
            schedule.every(PRIORITY_REFRESH_CHECK_SECONDS).seconds.do(
                dynamic_cl_checker).tag("priority-check", "30s")
            schedule.every(3).hours.do(
                lambda: run_named_job("refresh-all-3h", lambda: self.bg_executor.submit(self._trigger_refresh, False, DOCTORS))
            ).tag("refresh", "all-doctors", "3h")
            schedule.every(4).hours.do(
                lambda: run_named_job("duty-refresh-4h", lambda: self.bg_executor.submit(self._fetch_all_duty_info))
            ).tag("duty", "4h")
            # [GPT-5.6 批次三] 稽核帳本每日健康檢查(verify_generations + 遺失計數,
            # 異常寄信)。同步檔案 IO → 丟 bg_executor,不佔排程/UI 緒。07:20 在打卡
            # (07:31)與晨間查詢之前,異常當天一早就看得到。
            schedule.every().day.at("07:20").do(
                lambda: run_named_job("audit-health-daily",
                                      lambda: self.bg_executor.submit(audit_health_check))
            ).tag("audit", "daily")
            # [P1-03] 保留期清掃：07:15（稽核健康檢查之前，兩者都在打卡 07:31 之前
            # 跑完）。★不可只在啟動時掃★——跨夜長駐的機器可以好幾週不重開，
            # 那正是「宣告 30 天卻留了一年」的成因。
            schedule.every().day.at("07:15").do(
                lambda: run_named_job("retention-sweep-daily",
                                      lambda: self.bg_executor.submit(
                                          run_retention_sweep))
            ).tag("retention", "daily")
            
            # [2026-07-15 跨夜] 加 07:40:程式放跨夜時,打卡程式 07:31 自動打卡後原本要等
            # 08:00 才第一次查詢(每天重開程式的人啟動 +3.5s 就查,反而看得到)→ 07:40 查一次,
            # 早上到院即看到綠燈。08:00 保留(涵蓋 07:40-08:00 間的手動補打卡)。
            schedule.every().day.at("07:40").do(lambda: run_named_job("clock-status-0740", self.update_clock_status_from_web)).tag("clock", "daily")
            schedule.every().day.at("08:00").do(lambda: run_named_job("clock-status-0800", self.update_clock_status_from_web)).tag("clock", "daily")
            schedule.every().day.at("17:03").do(lambda: run_named_job("clock-status-1703", self.update_clock_status_from_web)).tag("clock", "daily")
            for update_time in AUTO_UPDATE_CHECK_TIMES:
                schedule.every().day.at(update_time).do(
                    lambda scheduled_at=update_time: run_named_job(
                        f"check-update-{scheduled_at.replace(':', '')}",
                        lambda: self._submit_update_check(False),
                    )
                ).tag("update-check", "daily-3x")

            _sched_last_date = date.today()   # [2026-06-26] 跨日偵測用
            while not stop_event_main.is_set():
                # [穩定性] run_pending 包 try/except：schedule 預設會把工作的例外往外拋，
                # 若任一工作(尤其直接註冊、未經 run_named_job 的 dynamic_cl_checker)拋例外，
                # 會中斷此常駐迴圈 → 當天所有定時刷新停擺。包起來保住心跳。
                try:
                    schedule.run_pending()
                except Exception:
                    logging.error("schedule.run_pending 例外（已忽略，保住排程迴圈）", exc_info=True)

                # [2026-06-26] 跨日強制刷新打卡狀態:程式開著跨過半夜時,主動觸發一次乾淨查詢(等於
                # 自動幫使用者「重開那一下」),不用等 08:00、也不用真的重開。00:00 一過幾秒內就更新成
                # 新的一天(尚未打卡前正常顯示未打卡,07:31 打卡後 08:00 排程那次會帶到)。
                try:
                    _today = date.today()
                    if _today != _sched_last_date:
                        _sched_last_date = _today
                        logging.info("[SCHEDULE] 偵測到跨日 → 強制刷新今日打卡狀態")
                        self.update_clock_status_from_web()
                except Exception:
                    logging.debug("跨日打卡刷新觸發失敗", exc_info=True)

                # [2026-05-25 v15 CPU 優化] 1s wait → 5s wait — master loop 是常駐
                # 背景 thread，1s 太密 (每分鐘醒 60 次但 schedule jobs 都是 2 分鐘
                # 以上精度)。改 5s 後 CPU 用量降 5x，shutdown 仍 ≤5s 內返回。
                if stop_event_main.wait(5.0):
                    break

        self._schedule_thread = threading.Thread(
            target=run_schedule,
            name="ScheduleLoop",
            daemon=True,
        )
        self._schedule_thread.start()
        self.run_hotkey_guardian()

    def _submit_update_check(self, is_manual=False):
        future = self.bg_executor.submit(self.check_and_update, is_manual)

        def _handle_update_submit_rejected(fut):
            try:
                rejected = fut.cancelled() or isinstance(fut.exception(), RejectedExecutionError)
            except Exception:
                rejected = False
            if not rejected:
                return
            logging.warning("更新檢查背景工作未啟動：背景佇列已滿")
            if is_manual:
                put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 背景忙碌，請稍後再檢查更新"))
                put_ui_message(self.ui_queue, UiAlertErrorMessage(
                    title="更新檢查忙碌",
                    msg="目前背景工作較多，請稍後再試。",
                ))

        future.add_done_callback(_handle_update_submit_rejected)
        return future

    def check_and_update(self, is_manual=False):
        with self._update_check_lock:
            if self._update_check_running:
                logging.info("更新檢查上一輪仍在執行，略過重複請求")
                if is_manual:
                    put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 更新檢查仍在執行中"))
                return False
            self._update_check_running = True

        try:
            return self._run_update_check(is_manual)
        finally:
            with self._update_check_lock:
                self._update_check_running = False

    def _run_update_check(self, is_manual=False):
        """檢查並更新所有相關程式（改寫自原 check_and_update）。

        【保留】平行下載、tuple 版本比較、原子寫入 + .bak 備份、失敗保留本地舊版。
        【改動】URL 從 4 個 Gist 改為單一 manifest.json @ GitHub raw。
        """
        if is_manual:
            put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 正在檢查所有程式更新..."))
        import logging
        logging.info("=== Starting Multi-File Update Check (Parallel via manifest.json) ===")

        try:
            result = _updater_mod.check_and_update()
            if result.errors:
                if is_manual:
                    put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 更新檢查失敗"))
                    put_ui_message(self.ui_queue, UiAlertErrorMessage(
                        title="更新錯誤",
                        msg="檢查更新時發生錯誤:\n" + "\n".join(result.errors),
                    ))
                return

            if _updater_mod.need_restart_after_update(result):
                msg_lines = [f"{fn} (v{ver})" for fn, ver in result.updated_files]
                if is_manual:
                    # [MG-02] 重啟改走閘門(熱鍵忙碌時會延後),用字改「將於目前操作結束後」以免與實際不符。
                    msg = ("以下程式已更新完成：\n\n" + "\n".join(msg_lines)
                           + "\n\n將於目前操作結束後自動重新啟動。")
                    put_ui_message(self.ui_queue, UiAlertInfoMessage(
                        title="更新完成", msg=msg, need_restart=True))
                else:
                    logging.info("Auto-update applied. Requesting restart on UI thread...")
                    put_ui_message(self.ui_queue, UiAlertInfoMessage(
                        title="自動更新完成", msg="已套用自動更新，將於目前操作結束後自動重新啟動。",
                        need_restart=True))
            elif result.is_frozen and result.has_update:
                # .exe 模式偵測到新版：跳通知請使用者去 GitHub release 下載
                put_ui_message(self.ui_queue, UiAlertInfoMessage(
                    title="有新版可下載",
                    msg=(f"偵測到新版 v{result.manifest_app_version}\n"
                         f"請至 {result.release_url} 下載新版執行檔。"),
                    need_restart=False,
                ))
            else:
                if is_manual:
                    put_ui_message(self.ui_queue, UiAlertInfoMessage(
                        title="檢查完成", msg="所有程式皆為最新版本。", need_restart=False))
                    put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 所有程式皆為最新"))
        except Exception as e:
            logging.error(f"Global update process failed: {e}")
            if is_manual:
                put_ui_message(self.ui_queue, UiStatusMessage(text="狀態: 更新檢查失敗"))
                put_ui_message(self.ui_queue, UiAlertErrorMessage(
                    title="更新錯誤", msg=f"檢查更新時發生錯誤: {e}"))

def single_instance_gate() -> str:
    """開機單例判定 → 三態;不確定時★問使用者★,取消就離開。

    ★[R3-P2-04] 「拿到了」與「查不出來」不是同一件事★:舊的
    `ensure_single_instance` 在 mutex API 壞掉時一律回 True,呼叫端因此把
    「不知道」當成「安全」—— 而雙開的後果是兩份 keyboard hook 搶同一組熱鍵、
    兩個 Chrome、log rotate 撞檔。

    處置沿用排班程式(`scheduler.py`)的作風:★不 fail-closed★
    (診間開不了程式的代價比雙開更大),而是明確告訴使用者現在無法確認,
    由人決定要不要繼續。主程式沒有自報 PID,所以沒有第二條路可查。
    """
    # [第九輪 §4] 由 restart_self 帶起來的子行程:先回報「即將搶 mutex」(PRE-READY),父行程
    # 看到才放 mutex;重試窗也放大(冷啟動仍 1.5s)。冷啟動沒有交握 → signal 是 no-op。
    restart_handshake_signal(HANDSHAKE_WAITING_MUTEX)
    state = acquire_single_instance(
        "Local\\CMUH_Skin_Main_SingleInstance_v1", retry_sec=mutex_retry_sec())
    if state == INSTANCE_ALREADY_RUNNING:
        # [外審 r10-2] ★交握起來的子行程要靜默退出★:它是重啟的接手候選,搶不到單例代表
        # 舊行程已經把服務收回去了(交棒沒成立)。跳一個要人工按掉的對話框只會讓使用者
        # 在診間收到莫名其妙的視窗,而且重啟會重試 → 對話框累積。使用者自己雙擊開的
        # (冷啟動、沒有交握)才需要被告知「已經開著了」。
        if restart_handshake_active():
            logging.info("[單例] 交棒未成立(舊行程已收回單例)→ 本行程靜默結束")
            sys.exit(0)
        ctypes.windll.user32.MessageBoxW(
            0, "主程式已在執行中。", "中國醫皮膚科主程式", 0x40 | 0x1000)
        sys.exit(0)
    if state == INSTANCE_UNKNOWN:
        logging.error("[單例] 無法確認是否已有另一個主程式在執行"
                      "（mutex 機制異常）")
        if ctypes.windll.user32.MessageBoxW(
                0,
                "無法確認是否已經有另一個主程式在執行（系統的單例機制異常）。"
                "\n\n若你確定沒有另一個視窗開著，可以按「確定」繼續；"
                "\n不確定的話請按「取消」，先關掉所有主程式視窗、重開機後再試。"
                "\n\n（兩份同時執行會搶同一組熱鍵，按鍵可能跑到錯的視窗。）",
                "中國醫皮膚科主程式", 0x30 | 0x1 | 0x1000) != 1:   # 1 = IDOK
            sys.exit(0)
    return state


# --- 主程式執行區 ---
if __name__ == "__main__":
    # [修正 1] 強制執行記憶體回收，清除 DependencyInstaller 留下的 Tkinter 變數
    # 避免在背景執行緒觸發 Variable.__del__ 導致崩潰
    import gc
    gc.collect()

    run_as_admin()
    _set_windows_dpi_awareness()
    _set_windows_app_user_model_id()

    # 【穩定性 2026.05.20】Mutex 單例 — 防雙開搶 keyboard hook / 兩個 Chrome / log rotate 撞檔
    single_instance_gate()
    import atexit as _atexit_mtx
    _atexit_mtx.register(release_single_instance)

    # 必須先建 main_root，splash 才能用 Toplevel（避免兩個 tk.Tk() 造成 ttk 樣式錯亂）
    main_root = tk.Tk()
    main_root.withdraw()  # 主視窗先隱藏，等初始化完成再顯示，避免閃爍

    # [背景啟動] 由「閒置自動重啟 / 自動更新重啟 / watchdog 重啟」帶 --background 旗標
    # 重啟時，全程靜默：不開 splash、視窗以最小化進工作列，不跳到最上層也不搶焦點，
    # 避免打斷使用者當下操作。使用者手動雙擊開啟（無旗標）維持原本正常最大化顯示。
    _start_background = ("--background" in sys.argv)

    # [O18] 啟動 splash：給使用者「程式正在開」的即時反饋（背景重啟時不顯示）
    _splash = None
    if not _start_background:
        try:
            from cmuh_common.splash import StartupSplash
            _splash = StartupSplash(main_root, "正在初始化…")
            _splash.show()
        except Exception:
            _splash = None
            logging.debug("splash 啟動失敗（忽略）", exc_info=True)

    # 綁定全域例外處理，避免背景執行緒崩潰導致閃退
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            main_root.quit()
            return
        logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))
    sys.excepthook = handle_exception

    if hasattr(threading, "excepthook"):
        def _thread_excepthook(args):
            logging.error(
                "Uncaught exception in thread %s",
                getattr(args.thread, "name", "?"),
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        threading.excepthook = _thread_excepthook

    # [穩定性] Tk callback (.after() / 事件 binding) 未捕獲例外處理：
    # Tk 預設只 print 到 stderr (pythonw 看不到)。override 後寫進 logging，
    # 任何 callback 拋例外都能在 automation_ui.log 看到完整 traceback。
    # [v18 2026-05-25] 抽到 cmuh_common.tk_exception 共用，讓 scheduler /
    # consult_query / autoclock 三支也用同一份 handler。
    try:
        from cmuh_common.tk_exception import install_tk_exception_handler
        # [2026-08-10 批次SA] handler 內部已改為節流實作(tk_stability)。
        install_tk_exception_handler(main_root, program="主程式")
    except Exception:
        logging.debug("Tk callback exception hook 失敗", exc_info=True)

    if _splash:
        _splash.update_text("載入主視窗…")

    try:
        app = AutomationApp(main_root, {})
    except Exception:
        # [stability] 主程式初始化若拋例外，原本 splash 會卡在畫面、process 靜默
        # 死掉只留 log，使用者一頭霧水(以為當機)。改為：關掉 splash、記完整
        # traceback、跳一個可見的錯誤框提示使用者去看 log，再乾淨退出。
        logging.exception("主程式初始化失敗 (AutomationApp 建構)")
        try:
            if _splash:
                _splash.close()
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(
                0, "主程式初始化失敗，請查看 automation_ui.log 後重新啟動。",
                "中國醫皮膚科主程式", 0x10)  # MB_ICONERROR
        except Exception:
            pass
        sys.exit(1)
    DOCTORS = app.doctors_list
    DOCTOR_NAMES = [d["name"] for d in DOCTORS]

    # [Phase 0 2026-08-26 使用者定案] 資源自我量測:跑主程式時自動量,不另開視窗。
    #   量整個家族(主程式/會診查詢/打卡/watchdog+子孫行程樹)與整機情境,
    #   每 5 分鐘一筆 → settings 目錄的 resource_meter_YYYYMM.csv。
    #   ★fail-open★:量測掛了絕不影響本業(啟動失敗只留 debug log)。
    try:
        from cmuh_common.resource_meter import ResourceMeter
        _resource_meter = ResourceMeter(
            os.path.dirname(get_conf_path("resource_meter_anchor")),
            "主程式", CURRENT_VERSION)
        _resource_meter.start()
    except Exception:
        logging.debug("資源量測啟動失敗(不影響本業)", exc_info=True)

    # [穩定性] health monitor — RAM/時鐘/硬碟 + 記憶體 leak 自動重啟 (A/E/F)
    # 主程式 + Chrome (status driver) 正常 ~200-400MB；warn 500、crit 900
    # 注意：主程式是有 GUI 的，os._exit 會把 UI 直接殺掉 → 但這是 RAM > 900MB
    # 持續 30 分鐘的極端情況，本來就該 restart。外層 watchdog 不會自動重啟主程式
    # (master_enabled 即使開了主程式也是 outer_only/disabled)，所以 os._exit 後
    # 使用者要手動重啟。寧可資料潛在掉一點也比 RAM 失控好。
    try:
        from cmuh_common.health import start_health_monitor
        # 主程式沒有外層 watchdog 會接手，所以給 restart_callback：RAM 連續爆表時
        # 要自己重啟,而不是只 os._exit 後就再也不回來。
        # ★[外審第五輪 R5-P2-01] 這條路以前【繞過】了重啟匯流點★
        #   舊寫法是 `restart_self(["--background"], hard_exit_code=1)`,
        #   於是 health 的監看緒可以在任何時刻直接結束 process —— 少了三件
        #   `_restart_app()` 會做的事:
        #     ① 熱鍵閒置閘門(可能腰斬進行中的 HIS 寫入 → 殘單/同意書半開,
        #        而且本地 state machine 還沒把結果分類完 = submitted-but-unverified);
        #     ② 完整收尾(舊版的 pre_exit_callback 只 flush 寄送帳本,
        #        ★漏了 `_flush_ledger_before_exit()`(HIS 稽核帳本)與
        #        `_retry_alert_pending_save()`★ → 剛入列的 HIS 動作紀錄隨 process
        #        消失,也就是「外部副作用可能已發生,本地補償證據卻不見了」);
        #     ③ 「新行程確認接手之後才拆解舊行程」的可用性保護。
        #   改成走同一個閘門:RAM 再高也不是腰斬 HIS 寫入的理由;熱鍵一閒置
        #   (只要 8 秒)就會重啟,收尾也由 `_restart_app` 統一做。
        #   pre_exit_callback 因此拿掉 —— 留著只會在每個 tick 做一次不完整的
        #   flush(而且此刻根本還沒要退出)。
        # [2026-06-16 觀測] warn_callback:自動重啟前一個 tick(~5 分鐘前)先跳通知,
        # 讓使用者有機會先存檔,不再無預警重啟消失。daemon 緒呼叫,只做輕量通知。
        def _ram_restart_warn(rss_mb, crit_mb, eta_min):
            try:
                # [IF-03] 此 callback 由 health monitor 監看緒 inline 呼叫;必須用【非阻塞】版,否則
                # 無人按掉「記憶體偏高」MessageBox → 監看緒卡死不再 tick → consecutive_critical_ram
                # 永遠到不了門檻 → RAM 失控自動重啟在最需要的無人場景失效(main 無外層 watchdog 接手)。
                show_windows_notification_async(
                    "記憶體偏高",
                    f"記憶體使用 {int(rss_mb)}MB(上限 {int(crit_mb)}MB),"
                    f"約 {eta_min} 分鐘後將自動重啟以釋放記憶體,請先存檔。")
            except Exception:
                logging.debug("RAM 重啟前通知失敗", exc_info=True)
        start_health_monitor("main",
                             ram_warn_mb=500, ram_crit_mb=900,
                              interval_sec=300, network_check=False,
                              auto_restart_on_crit=True,
                              crit_persistence_ticks=6,
                              restart_callback=app._restart_when_hotkey_idle,
                              warn_callback=_ram_restart_warn)
    except Exception:
        logging.debug("health monitor 啟動失敗", exc_info=True)

    # ─── 內層 watchdog (B)：daemon thread，每 30s 巡邏 ─────────────────
    # 目的：自動 kill+重啟 卡死的 consult_query / 被誤關的打卡
    # 配合 schtasks 每 2 分鐘觸發 watchdog_runner.py --once 為外層 C
    # B+C 之間用 settings/.watchdog_locks/ 互斥（同程式 90s 內不會被雙方
    # 同時 kill+restart）。即使 B 隨主程式 crash，C 在 2 分鐘內接手。
    def _inner_watchdog_loop():
        try:
            from cmuh_common import watchdog_core
        except Exception:
            logging.exception("[watchdog/inner] 載入 watchdog_core 失敗，停用")
            return
        logging.info("[watchdog/inner] 啟動 — 監看 consult_query/打卡")
        last_heartbeat = 0.0
        # 【穩定性 2026.05.20】用 stop_event_main.wait 取代 time.sleep — shutdown
        # 時立即返回，避免 daemon 在 sleep 中被 Python interpreter 腰斬留下殭屍 chromedriver。
        while not stop_event_main.is_set():
            try:
                cfg = watchdog_core.load_config()
                actions = watchdog_core.run_one_tick(mode="inner")
                heartbeat, interval = watchdog_core.get_loop_timing(cfg)
                now_monotonic = time.monotonic()
                if now_monotonic - last_heartbeat >= heartbeat:
                    logging.info("[watchdog/inner heartbeat] %s",
                                  " | ".join(actions) if actions else "-")
                    last_heartbeat = now_monotonic
            except Exception:
                logging.exception("[watchdog/inner] tick 例外")
                interval = 30
            if stop_event_main.wait(interval):
                break
        logging.info("[watchdog/inner] 收到 stop_event，退出")

    try:
        _wd_thread = threading.Thread(
            target=_inner_watchdog_loop,
            name="InnerWatchdog",
            daemon=True,
        )
        _wd_thread.start()
    except Exception:
        logging.exception("[watchdog/inner] thread 啟動失敗")

    # [O18] splash 關閉後再顯示主視窗（避免主視窗閃爍）
    if _splash:
        try:
            _splash.close()
        except Exception:
            pass
    try:
        # [2026-07-08 使用者需求] 一般啟動與背景重啟一致：直接從 withdrawn 進 iconify
        # （實測不會 map、不閃、不搶焦點），主程式開啟後就縮在工作列，不像一般程式疊加顯示
        # 在螢幕上。使用者第一次從工作列還原(<Map>, state=normal)時，才放到偏好螢幕
        # （現為【主螢幕】，見 choose_preferred_monitor）並最大化——兼顧「開啟不干擾」與
        # 「還原後仍是熟悉的最大化視窗」。原本一般啟動會 deiconify 疊加、且偏好副螢幕。
        main_root.attributes("-topmost", False)

        def _maximize_on_first_restore(event=None):
            if event is not None and getattr(event, "widget", None) is not main_root:
                return
            if main_root.state() != "normal":
                return
            try:
                main_root.unbind("<Map>", _first_map_bind_id)
            except Exception:
                pass
            try:
                place_tk_window_on_preferred_monitor(main_root)
            except Exception:
                logging.debug("還原後定位/最大化失敗", exc_info=True)

        _first_map_bind_id = main_root.bind(
            "<Map>", _maximize_on_first_restore, add="+")
        main_root.iconify()
    except Exception:
        pass

    main_root.mainloop()
    logging.info("--- Script Finished ---")
