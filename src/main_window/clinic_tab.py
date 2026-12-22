# -*- coding: utf-8 -*-
"""主視窗的「門診動態」分頁：抓診間燈號、顯示兩張診間卡、估計看診速度與關診時間。

一輪更新的順序：
  1. `_update_clinic_lights_loop`：約每分鐘一輪，凌晨 0–7 點完全不查；
  2. `fetch_clinic_light_status`：抓院方 reg64 網頁並解析（在背景執行緒）；
  3. `_update_clinic_lights_loop_body`：判斷看診中、關診、停診，更新統計；
  4. `update_single_clinic_ui`：把結果畫到卡片上（只在 Tk 主執行緒）。

查不到時保留上次的資料並標示是舊的，不可以當成即時資料顯示。
浮動小視窗在 `clinic_widget`；狀態判斷的規則在 `cmuh_common/clinic_state.py`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import re
import sys
import threading
import time
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json
from cmuh_common.bounded_executor import RejectedExecutionError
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
from cmuh_common.clinic_store import (
    hist_avg_light as _cs_hist_avg_light,
    load_clinic_settings as _cs_load_clinic_settings,
    save_light_sample as _cs_save_light_sample,
)
from cmuh_common.config_io import load_json_dict, load_json_list
from cmuh_common.fetch_resilience import (
    _cache_get,
    _cache_set,
    _source_backoff_allow,
    _source_backoff_fail,
    _source_backoff_success,
)
from cmuh_common.http_client import is_internal as _is_internal
from cmuh_common.http_session_registry import _register_reg_session
from cmuh_common.paths import get_conf_path
from cmuh_common.refresh_policy import (
    clinic_refresh_seconds as _clinic_refresh_seconds,
    reg64_micro_ttl_seconds as _reg64_micro_ttl_seconds,
)
from cmuh_common.reg64_utils import (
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
    _reg64_tc_to_session_cn,
)
from cmuh_common.tk_stability import ThrottledExceptionLog as _ThrottledExceptionLog

_RE_CLINIC_DOCTOR        = re.compile(r"醫師[：:]\s*(\S+)")
_RE_CLINIC_CLOSED        = re.compile(r"\(已關診\)|（已關診）")
_RE_CLINIC_CLOSE_LINE    = re.compile(r"診間目前燈號\s*[：:]\s*\d+[^\n\r]*已關診")
_RE_CLINIC_END_TIME      = re.compile(r"應診時間[：:]\s*[\d]+\s*~\s*(\d{4})")
_RE_CLINIC_LIGHT_NUM     = re.compile(r"診間目前燈號\s*[：:]\s*(\d+)")
_RE_DIGITS_ONLY          = re.compile(r"\D")

_reg64_tls = threading.local()


def _get_thread_local_reg64_session():
    from urllib3.util.retry import Retry
    from requests.adapters import HTTPAdapter
    import requests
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


# [2026-08-10 穩定性] 診間燈號迴圈例外的節流器(5 秒重排=不節流會洗版)
_CLINIC_LOOP_THROTTLE = _ThrottledExceptionLog()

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

REG64_MICRO_CACHE_SECONDS = 8
REG64_STALE_CACHE_SECONDS = 5 * 60

REG64_BACKOFF_BASE_SECONDS = 60
REG64_BACKOFF_MAX_SECONDS = 5 * 60

CLINIC_CLOSE_PLATEAU_SECONDS = 30 * 60
# [2026-06-26] 拖班診(最後一次看診進展 last_activity_ts 發生在「過關診時間之後」)久久沒變更,可能是
# 醫師在看一個很久的病人/中間有空檔,而非真的關診。對這種「確認拖班」的診把 plateau 門檻拉長為 60 分,
# 避免把還在看的診誤判關診、從浮動視窗消失(實機:早診拖到下午 14:42 還在看卻不見了)。在關診時間前就停
# (last_activity_ts < boundary)的診維持 30 分正常偵測,不受影響。
# [Codex] 用 last_activity_ts(絕對時戳)判定 → 不必處理「過關診 > N 小時」太晚套門檻、或「剛好在 boundary
# 前後之間才進展」的漏判;且前一節/前一天的活動時戳必早於本節 boundary,跨日/跨節不會誤判。
CLINIC_CLOSE_PLATEAU_SECONDS_OVERRUN = 60 * 60  # 確認拖班(最後進展在關診時間後)的 plateau 門檻 = 60 分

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


class ClinicTabMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主視窗借用的東西。"""

    if TYPE_CHECKING:
        _clinic_duplicate_rooms_notice: Any
        _clinic_dynamic_state_lock: threading.Lock
        _clinic_reg64_auto_segment: Any
        _clinic_stat_pending_keys: set
        _clinic_stat_pending_lock: threading.Lock
        _floating_error_streak: dict
        _history_lock: threading.Lock
        _reg64_abnormal_log_ts: Any
        _reg64_cache_lock: threading.Lock
        _reg64_dynamic_ttl_seconds: Any
        _reg64_last_good_total: dict
        _reg64_public_snapshot: dict
        _reg64_room_reachable: dict
        _tracker_lock: threading.Lock
        bg_executor: Any
        clinic_widget_mode: Any
        f_sm: int
        floating_clinic_opacity: Any
        root: Any
        status_text: Any
        style: Any

        def _apply_clinic_widget_mode(self, *args: Any, **kwargs: Any) -> Any: ...
        def _appointment_today_shows_dayoff(self, *args: Any, **kwargs: Any) -> Any: ...
        def _build_floating_status(self, *args: Any, **kwargs: Any) -> Any: ...
        def _capture_floating_status(self, *args: Any, **kwargs: Any) -> Any: ...
        def _floating_network_seems_up(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_autoclock_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_consult_query_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_coordinate_detector_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_scheduler_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _schedule_refresh(self, *args: Any, **kwargs: Any) -> Any: ...
        def _set_floating_clinic_opacity(self, *args: Any, **kwargs: Any) -> Any: ...
        def _smart_widget_config(self, *args: Any, **kwargs: Any) -> Any: ...
        def _start_shorten_url(self, *args: Any, **kwargs: Any) -> Any: ...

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

    # --- [新增] 抓取門診燈號與人數邏輯 ---
    def _reg64_get_html(self, target_url: str) -> str:
        """reg64.cgi 為公開讀取；同一院區主機共用退避，減少雙診間並行打爆連線。"""
        import requests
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
        from bs4 import BeautifulSoup
        import requests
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

                        bg_color = str(cells[1].get('bgcolor', '')).upper()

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
