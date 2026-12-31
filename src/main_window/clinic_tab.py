# -*- coding: utf-8 -*-
"""主視窗的「門診動態」與「小工具」分頁：抓診間燈號、顯示診間卡、估計看診速度與關診時間。

一輪更新的順序：
  1. `_update_clinic_lights_loop`：約每分鐘一輪，凌晨 0–7 點完全不查；
  2. `fetch_clinic_light_status`：抓院方 reg64 網頁並解析（在背景執行緒）；
  3. `_update_clinic_lights_loop_body`：判斷看診中、關診、停診，更新統計；
  4. `update_single_clinic_ui`：把結果畫到表格上（只在 Tk 主執行緒；表格在 `clinic_table.py`）。

查不到時保留上次的資料並標示是舊的，不可以當成即時資料顯示。
浮動小視窗在 `clinic_widget`；狀態判斷的規則在 `cmuh_common/clinic_state.py`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import glob
import logging
import os
import re
import sys
import threading
import time
import tkinter as tk
from datetime import date, datetime, timedelta
from functools import partial
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any, TypeGuard

from cmuh_common.atomic_io import atomic_write_json as _atomic_write_json, safe_load_json_ex
from cmuh_common.bounded_executor import RejectedExecutionError
from cmuh_common.clinic_history import (
    all_time_average_text,
    historical_duration_totals,
    last_closing_time as _history_last_closing_time,
    monthly_slot_metric_avgs as _history_monthly_slot_metric_avgs,
    prev_session_closing_clock as _history_prev_session_closing_clock,
    remove_doctor_history,
    restore_doctor_history,
    prune_history_rows as _prune_history_rows,
    upsert_session_stat,
)
from cmuh_common.clinic_state import (
    CLINIC_ROOM_COUNT,
    DEFAULT_CLINIC_ROOMS,
    apply_newly_completed,
    build_dynamic_state,
    clear_statistics,
    clinic_dynamic_state_key,
    clinic_dynamic_today_str,
    matching_state_keys,
    new_clinic_tracker,
    normalize_clinic_rooms,
    prune_states_for_today,
    restore_statistics,
    restore_tracker_from_state,
    state_matches,
)
from cmuh_common.clinic_store import (
    hist_avg_light as _cs_hist_avg_light,
    load_clinic_settings as _cs_load_clinic_settings,
    save_light_sample as _cs_save_light_sample,
)
from cmuh_common.fetch_resilience import (
    _cache_age,
    _cache_get,
    _cache_set,
    _source_backoff_allow,
    _source_backoff_fail,
    _source_backoff_success,
)
from cmuh_common.http_client import is_internal as _is_internal
from cmuh_common.http_session_registry import _register_reg_session
from cmuh_common.merged_json import merged
from cmuh_common.paths import get_conf_path
from cmuh_common.program_launcher import AUTOCLOCK, CONSULT_QUERY, DIAGNOSIS_MUTEX, SCHEDULER_MUTEX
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
    session_boundary_datetime as _session_boundary_datetime,
    _normalize_clinic_display_mode,
    resolve_clinic_reg64_time_code,
    _reg64_tc_to_session_cn,
)
from cmuh_common.single_instance import is_instance_open
from cmuh_common import ui_theme as theme
from cmuh_common.ui_layout import ScrollArea, hint, section
from cmuh_common.tk_stability import ThrottledExceptionLog as _ThrottledExceptionLog
from main_window.today_sessions import TodaySessions
from main_window.clinic_table import ClinicTable, RoomView, error_view, room_view, slot_name
from main_window.place_finder import PlaceFinder
from main_window.tool_row import ToolRow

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
#: 沒有診或已關診的診間，那一頁幾秒後才再問；一輪約一分鐘，所以大約每五分鐘問一次。要比上面那個短，連不上時才有舊的可用
REG64_QUIET_CACHE_SECONDS = 4 * 60
_SESSIONS_START, _AROUND_START = (8 * 60 + 30, 13 * 60 + 30, 18 * 60), 45        # 三個時段幾點開診（分鐘）、前後多久照常問

REG64_BACKOFF_BASE_SECONDS = 60
REG64_BACKOFF_MAX_SECONDS = 2 * 60       # 再久的話，網站好了還要多等好幾分鐘才看得到新的燈號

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


def _is_called(light) -> bool:
    """燈號上有號碼：已經開始叫號。還沒開診是「--」。"""
    return str(light or "").strip().isdigit() and int(light) > 0


def _has_begun(light, completed: int, had_activity: bool, past_end: bool, old: bool = False) -> bool:
    """這一診開始看了沒有。`old`：這一輪連不上，拿到的是幾分鐘前的舊資料，不能當成現在還在看。只有人報到、還沒叫過號不算；第一位一叫進去，等待和看完都是 0 也算。過了結束時間就不必分了。"""
    return not old and (_is_called(light) or bool(had_activity) and (completed > 0 or past_end))


def _saved_estimates(display):
    """上次存下來的推估值 → `update_single_clinic_ui` 的參數。"""
    return {"est": display.get("est_remain", ""), "hist": display.get("hist_light", ""),
            "prev": display.get("prev_close", "")}


# 這一次讀燈號：是不是幾秒前剛讀過的那一頁、拿舊的頂著時那一頁是幾點的。幾個診間同時查，所以每條執行緒各記各的。
_THIS_READ = threading.local()


def _nobody_is_seen(page: str, now: datetime) -> bool:
    """這一頁幾分鐘內不會變：關診了，或這個時段沒有診、還沒開診，而且不在開診前後。"""
    if _RE_CLINIC_CLOSED.search(page) or _RE_CLINIC_CLOSE_LINE.search(page):
        return True
    minute = now.hour * 60 + now.minute
    return ("查無此診間的資料" in page or "(未開診)" in page) and all(abs(minute - start) > _AROUND_START for start in _SESSIONS_START)


class ClinicTabMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主視窗借用的東西。"""

    #: 最近一次清除的統計，供復原；只記在記憶體裡
    _cleared_stats: tuple[dict[str, Any], ...] = ()         # 可以復原的清除，最近的在最後
    _lights_wanted_at = 0.0                                 # 使用者改了診間設定：比這更早的頁面都重問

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
        ui_font_scale: float
        _reg64_room_reachable: dict
        _today_sessions: TodaySessions
        _tracker_lock: threading.Lock
        bg_executor: Any
        clinic_widget_mode: Any
        f_sm: int
        floating_clinic_opacity: Any
        root: Any
        status_text: Any
        style: Any

        def _appointment_today_shows_dayoff(self, *args: Any, **kwargs: Any) -> Any: ...
        def _build_floating_status(self, *args: Any, **kwargs: Any) -> Any: ...
        def _capture_floating_status(self, *args: Any, **kwargs: Any) -> Any: ...
        def _floating_network_seems_up(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_autoclock_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_consult_query_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_diagnosis_codes(self, *args: Any, **kwargs: Any) -> Any: ...
        def _launch_scheduler_program(self, *args: Any, **kwargs: Any) -> Any: ...
        def _schedule_refresh(self, *args: Any, **kwargs: Any) -> Any: ...
        def _show_notice(self, *args: Any, **kwargs: Any) -> None: ...
        def _set_floating_clinic_opacity(self, *args: Any, **kwargs: Any) -> Any: ...
        def _normalize_widget_mode(self, *args: Any, **kwargs: Any) -> Any: ...
        def _toggle_floating_clinic(self, *args: Any, **kwargs: Any) -> Any: ...
        def _start_shorten_url(self, *args: Any, **kwargs: Any) -> Any: ...

    def _load_history_cache(self):
        file_path = get_conf_path('clinic_stats_history.json')
        try:
            self.history_cache = self._read_clinic_history(file_path)
        except OSError:
            logging.warning("統計紀錄暫時讀不到，平均時間先空著")
            self.history_cache = []
        self._avg_history_cache = {}  # [優化] 歷史資料更新，清除計算快取

    _lights_unread = False                      # 打開時檔案暫時讀不到
    _lights_cleared: "list[tuple]" = []         # 這段時間清掉的診間：接回來時也不要

    @staticmethod
    def _is_kept_lights(since: Any) -> TypeGuard[dict[str, Any]]:
        """是 `_finish_clinic_lights` 寫的樣子；不是的（壞掉、別的版本）不能讓程式打不開。"""
        return (isinstance(since, dict) and isinstance(since.get("states"), dict)
                and isinstance(since.get("cleared"), list) and all(isinstance(room, list) and len(room) == 3 for room in since["cleared"]))

    def _lights_of_today(self):
        """今天的燈號。上次一直讀不到、關閉時另外存的（`_finish_clinic_lights`）照順序接上去。讀不到丟 `OSError`。"""
        path, today = get_conf_path(CLINIC_DYNAMIC_STATE_FILENAME), clinic_dynamic_today_str()
        payload = merged(path, dict).read()
        states = dict(payload.get("states") or {}) if payload.get("date") == today else {}
        for each in sorted(glob.glob(glob.escape(path) + ".since-*")):
            since, status = safe_load_json_ex(each, default=None)
            if status == "error":
                raise OSError("暫時讀不到另外存的燈號")
            if not self._is_kept_lights(since) or since.get("date") != today or int("0" + re.sub(r"\D", "", each.rpartition(".since-")[2])) <= payload.get("at", 0):
                try:
                    os.unlink(each)             # 不是今天的、看不懂的，或原檔後來已經寫過（那時一定先接上了）
                except OSError:
                    logging.debug("另外存的燈號刪不掉", exc_info=True)
                continue
            for room in since["cleared"]:
                for key in matching_state_keys(states, *room):
                    states.pop(key, None)
            states.update(since["states"])
        return {"date": today, "states": states}

    def _load_clinic_dynamic_state_cache(self):
        try:
            payload = self._lights_of_today()
        except OSError:
            logging.warning("今天的看診燈號暫時讀不到，寫入以前再讀一次")
            if not self._lights_unread:
                self._lights_unread, self._lights_cleared = True, []
            return {}
        self._lights_unread = False
        if payload.get("date") != clinic_dynamic_today_str():
            return {}
        states = payload.get("states", {})
        return dict(states) if isinstance(states, dict) else {}

    def _write_clinic_dynamic_state_cache(self):
        if self._lights_unread:                 # 打開時沒讀到：先接回來再寫，不然會蓋掉今天稍早的紀錄
            earlier = self._load_clinic_dynamic_state_cache()
            if self._lights_unread:
                return                          # 還是讀不到：先留在記憶體，下一次更新再試
            for room in self._lights_cleared:
                for key in matching_state_keys(earlier, *room):
                    earlier.pop(key, None)
            self._clinic_dynamic_state_cache = {**earlier, **self._clinic_dynamic_state_cache}
        payload = {
            "date": clinic_dynamic_today_str(),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "at": time.time_ns(),
            "states": dict(self._clinic_dynamic_state_cache),
        }
        merged(get_conf_path(CLINIC_DYNAMIC_STATE_FILENAME), dict).put(payload)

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
                if self._lights_unread:
                    self._lights_cleared.append((room_code, time_code, doc_name))
                keys_to_delete = matching_state_keys(
                    self._clinic_dynamic_state_cache, room_code, time_code, doc_name)
                for key in keys_to_delete:
                    self._clinic_dynamic_state_cache.pop(key, None)
                if keys_to_delete or self._lights_unread:
                    self._write_clinic_dynamic_state_cache()
        except Exception as e:
            logging.warning(f"清除門診動態即時快取失敗: {e}")

    def _finish_clinic_lights(self):
        """關閉以前：打開時沒讀到的燈號再接一次；還是讀不到，就把這次開啟以後的另外存，下次接上去。"""
        if not self._lights_unread:
            return
        with self._clinic_dynamic_state_lock:
            self._write_clinic_dynamic_state_cache()
            if self._lights_unread and (self._lights_cleared or self._clinic_dynamic_state_cache):
                try:
                    _atomic_write_json(f"{get_conf_path(CLINIC_DYNAMIC_STATE_FILENAME)}.since-{time.time_ns()}",
                                       {"date": clinic_dynamic_today_str(), "cleared": self._lights_cleared, "states": self._clinic_dynamic_state_cache})
                except Exception:
                    logging.warning("關閉前的燈號沒有存到，下次開啟重新查", exc_info=True)

    def _prepaint_clinic_dynamic_state(self):
        now = datetime.now()
        for idx in range(len(self.clinic_rows)):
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
            result["saved_at"] = state.get("saved_at", "")
            self.update_single_clinic_ui(idx, result, tracker, **_saved_estimates(display))
            logging.info(f"[CACHE] restored clinic dynamic state: room={room_code}, session={session_cn}, doctor={tracker.get('doc_name', '')}")

    def _create_other_programs_tab(self, tools_tab):
        area = ScrollArea(tools_tab, 1760)
        area.pack(fill="both", expand=True)
        fonts = theme.Fonts(tools_tab, self.ui_font_scale)
        left, finder = tk.Frame(area.body, background=theme.SURFACE), PlaceFinder(area.body, fonts)
        left.grid(row=0, column=0, sticky="new")

        section(left, "開啟程式", first=True)
        tray = "要設定時，在螢幕右下角的圖示按右鍵。"
        for name, note, command, mutex, where in (
            ("診斷碼快查", "用病名、俗名或縮寫查 ICD-10、ICD-9。", self._launch_diagnosis_codes, DIAGNOSIS_MUTEX, ""),
            ("排班程式", "依規則排出每月值班與每日工作。", self._launch_scheduler_program, SCHEDULER_MUTEX, "已經開著，請從工作列叫出它的視窗。"),
            ("會診查詢", "定時查會診清單，寄信通知。", self._launch_consult_query_program, CONSULT_QUERY.single_instance_mutex, tray),
            ("打卡程式", "上下班自動打卡，也能預約值班。", self._launch_autoclock_program, AUTOCLOCK.single_instance_mutex, tray),
        ):
            ToolRow(left, fonts, name, note, command, partial(is_instance_open, mutex), where).pack(fill="x")

        section(left, "縮網址", "貼上後按 Enter，短網址會複製好。")
        form = ttk.Frame(left)
        form.pack(fill="x")
        form.columnconfigure(0, weight=1)
        self.url_input_var, self.url_output_var = tk.StringVar(form), tk.StringVar(form)
        self.url_entry = ttk.Entry(form, textvariable=self.url_input_var, width=12)
        self.url_entry.grid(row=0, column=0, sticky="ew")
        self.url_entry.bind('<Return>', lambda e: self._start_shorten_url())
        hint(self.url_entry, "貼上長網址", self.url_input_var)
        self.shorten_btn = ttk.Button(form, text="縮短並複製", command=self._start_shorten_url)
        self.shorten_btn.grid(row=0, column=1, padx=(fonts.px(8), 0))
        self.url_status_label = ttk.Label(form, style="Note.TLabel", padding=0)
        self.url_status_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(fonts.px(8), 0))
        self.url_output_entry = ttk.Entry(form, textvariable=self.url_output_var, state='readonly', width=12)

        def result(*_args) -> None:
            """有短網址了才出現這一格，沒有時不放一個不能打字的空框。"""
            if self.url_output_var.get():
                self.url_output_entry.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(fonts.px(6), 0))
            else:
                self.url_output_entry.grid_remove()

        self.url_output_var.trace_add("write", result)

        def arrange(wide: int) -> None:
            """夠寬就左邊開程式、右邊找地點；不夠寬（小視窗、放大 150%）時找地點放到下面。"""
            beside = wide >= fonts.px(900)
            area.body.columnconfigure(0, weight=2, uniform="half" if beside else "")
            area.body.columnconfigure(1, weight=3 * beside, uniform="half" if beside else "")
            finder.grid(row=int(not beside), column=int(beside), sticky="new", padx=(fonts.px(48) * beside, 0), pady=(0 if beside else fonts.px(32), 0))

        arrange(0)
        area.body.bind("<Configure>", lambda e: arrange(e.width), add="+")
        area.follow_wheel()

    def _create_clinic_tab(self, tab):
        """「門診動態」分頁：一間診間一列，下面是浮動視窗的開關。"""
        self._ensure_clinic_room_model_from_disk()
        fonts = theme.Fonts(tab, self.ui_font_scale)
        table = ClinicTable(tab, fonts)
        table.pack(fill="x")
        for i in range(CLINIC_ROOM_COUNT):
            table.add(self.clinic_room_vars[i], self.clinic_display_mode_vars[i],
                      on_change=self.force_refresh_clinic_lights,
                      on_reset=lambda idx=i: self.reset_clinic_stats(idx),
                      cleared=lambda: self._cleared_stats[-1]["doctor"] if self._cleared_stats else "",
                      on_restore=self.restore_clinic_stats).show(
                RoomView(slot=slot_name(resolve_clinic_reg64_time_code(self.clinic_display_mode_vars[i].get()))))
        self.clinic_rows = table.rows
        self._create_clinic_controls(tab, fonts)

        self._prepaint_clinic_dynamic_state()
        if getattr(self, "_clinic_lights_poll_armed", False):
            self.root.after(80, self._clinic_tab_first_paint_refresh)
        else:
            self._start_clinic_lights_polling_once()

    def _create_clinic_controls(self, tab, fonts):
        line = tk.Frame(tab, background=theme.SURFACE)
        line.pack(fill="x", padx=fonts.px(8), pady=fonts.px(12))
        shown = tk.BooleanVar(tab)

        def refresh(*_args):
            shown.set(self._normalize_widget_mode(self.clinic_widget_mode.get()) == "floating")

        # 浮動視窗自己的關閉鈕、F7 也會改這個變數，勾選要跟著變
        self.clinic_widget_mode.trace_add("write", refresh)
        refresh()
        ttk.Checkbutton(line, text="浮動門診動態視窗（F7）", variable=shown,
                        command=self._toggle_floating_clinic).pack(side="left")
        tk.Label(line, text="透明度", font=fonts.get(13), background=theme.SURFACE,
                 foreground=theme.MUTED).pack(side="left", padx=(fonts.px(18), fonts.px(6)))
        ttk.Scale(line, from_=0.25, to=0.95, variable=self.floating_clinic_opacity, orient="horizontal",
                  length=fonts.px(160), command=lambda _v: self._set_floating_clinic_opacity()).pack(side="left")
        theme.button(line, "立即更新", self.force_refresh_clinic_lights).pack(side="right")

    def _reset_clinic_display_modes_to_auto(self):
        """跨越預設時段切換點時，將每一列的顯示時段重設為依電腦時間。"""
        if not hasattr(self, "clinic_display_mode_vars"):
            return
        for idx, var in enumerate(self.clinic_display_mode_vars):
            var.set("auto")
            if idx < len(self.clinic_rows):
                self.clinic_rows[idx].mode_changed()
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
            self._reg64_last_good_total[(dn, sn)] = date.today(), tot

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
        """建立門診動態用的診間／時段變數（不依賴分頁是否已開過），供背景輪詢使用。"""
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
        if not hasattr(self, "clinic_rows"):
            self.clinic_rows = []

    def _start_clinic_lights_polling_once(self):
        if getattr(self, "_shutting_down", False):
            return
        self._ensure_clinic_room_model_from_disk()
        if getattr(self, "_clinic_lights_poll_armed", False):
            return
        self._clinic_lights_poll_armed = True
        self._update_clinic_lights_loop()

    def _clinic_tab_first_paint_refresh(self):
        """門診動態分頁首次建置後立刻拉一次資料，讓卡片有初值且不與背景排程打架。"""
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
        _THIS_READ.cache_hit, _THIS_READ.saved_at = False, ""
        ck = ("reg64_html", target_url)
        ttl_s = max(5, int(getattr(self, "_reg64_dynamic_ttl_seconds", REG64_MICRO_CACHE_SECONDS)))
        hit = _cache_get(ck, ttl_s, evict_expired=False)
        if hit is None:
            quiet = _cache_get(ck, REG64_QUIET_CACHE_SECONDS, evict_expired=False)
            if quiet is not None and _nobody_is_seen(quiet, datetime.now()) and _cache_age(ck) < time.monotonic() - self._lights_wanted_at:
                hit = quiet
        if hit is not None:
            _THIS_READ.cache_hit = True
            return hit
        ok, remain = _source_backoff_allow(REG64_CMUH_BACKOFF_KEY)
        if not ok:
            stale = _cache_get(ck, REG64_STALE_CACHE_SECONDS, evict_expired=False)
            if stale is not None:
                logging.debug(f"[BACKOFF] reg64 use stale cache, remaining={remain:.1f}s")
                self._use_old_lights(ck)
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
                self._use_old_lights(ck)
                return stale
            raise

    def _use_old_lights(self, cache_key) -> None:
        """這一輪連不上，拿剛才那一頁頂著。記下那一頁是幾點的：畫面要寫那個時間，不能寫現在。"""
        _THIS_READ.saved_at = (datetime.now() - timedelta(seconds=_cache_age(cache_key))).isoformat(timespec="seconds")

    def fetch_clinic_light_status(self, room_code, time_code=None):
        """一間診間此刻的燈號；拿舊的那一頁頂著時帶 `from_cache` 和那一頁的時間。"""
        _THIS_READ.cache_hit, _THIS_READ.saved_at = False, ""
        found = self._read_clinic_lights(room_code, time_code)
        saved_at = _THIS_READ.saved_at
        return {**found, "from_cache": True, "saved_at": saved_at} if saved_at else found

    def _read_clinic_lights(self, room_code, time_code=None):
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
                for table_row in rows:
                    cells = table_row.find_all('td')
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

    def _redraw_calendar_after_lights(self) -> None:
        """燈號更新後重畫月曆：今天的時段過了沒、結束時幾個人，都看這份資料。"""
        if getattr(self, "_shutting_down", False) or getattr(self, "summary_calendar", None) is None:
            return
        try:
            self._schedule_refresh()
        except Exception:
            logging.debug("月曆重繪排程失敗（門診動態後）", exc_info=True)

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
                cache_hit, backoff_skip = _THIS_READ.cache_hit, bool(data.get("from_cache"))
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
                        cached_result["saved_at"] = cached_state.get("saved_at", "")
                        display = cached_state.get("last_display") or {}

                        def update_cached_ui(
                            index=i,
                            result=cached_result,
                            track=tracker,
                            display_cache=display,
                        ):
                            self.update_single_clinic_ui(index, result, track, retrying=True,
                                                         **_saved_estimates(display_cache))

                        self.root.after(0, update_cached_ui)
                        source_timing["backoff_skip"] += 1
                        continue
                    abnormal_rooms.append(tracker_key)
                    logging.warning(f"[{room_code}] 資料抓取異常 ({status_check})，跳過本次計算以保護狀態。")
                    self.root.after(0, lambda idx=i, res=data: self.update_single_clinic_ui_error(idx, res))
                    continue

                # 新鮮成功時間戳已在上方 packed_rows 預掃時設好(在排任何隱藏判斷之前,避免 race)。
                data = self._refine_clinic_reg64_for_display(data, mode, now, tc_effective)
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
                        if not backoff_skip:         # 舊的那一頁不能再記成「剛剛查到」；上一次門診留下的人數（上面剛清掉）不能記成今天的
                            self._update_reg64_public_cache(room_code, data)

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
                            begun = _has_begun(data.get('light'), completed_count_ui, tracker.get('had_any_activity'), now >= boundary, old=backoff_skip)
                            if tracker['doc_name'] and (is_ended or begun or is_closed_page and not backoff_skip):
                                self._today_sessions.note(tracker['doc_name'], curr_session_i, ended=is_ended)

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
                if _is_active and _doc_for_hist and _light_val_raw and not backoff_skip:
                    try:
                        int(_light_val_raw)
                        self._save_clinic_light_sample(room_code, _doc_for_hist, sess_for_avg, _light_val_raw, now)
                    except (ValueError, TypeError):
                        pass
                hist_light_str = self._get_hist_avg_light(room_code, _doc_for_hist, sess_for_avg, now)

                if not backoff_skip:                 # 存檔的時間就是「幾點的資料」：舊的不能用現在的時間再存一次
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
                    est=estimated_remain_str,
                    track=track_copy,
                    psc=prev_sess_close_str,
                    hl=hist_light_str,
                    old=backoff_skip,
                ):
                    self.update_single_clinic_ui(index, result, track, est=est, hist=hl, prev=psc, retrying=old)

                self.root.after(0, update_ui)

            # ★[2026-09-02 使用者;外審第 1 輪 P2-1] 拖班診間「目前這一節」的額外查詢★
            #   ★必須排在主結果【處理並派送】完之後★,不是只排在抓取之後 ——
            #   我第一版放在 `packed_rows` 抓完、處理迴圈之前,於是一次慢的
            #   額外請求(最壞是 10 秒 HTTP 逾時 + 0.4 秒間隔)會讓★已經抓回來的
            #   五格主資料整整晚那麼久才上畫面★,正好違反我自己寫的
            #   「主資料優先、附加價值不可拖慢正事」。
            self._poll_overrun_current_sessions(overrun_rooms)

            # 門診動態快取更新後一併重繪總覽／未來週次月曆（逾時列、reg64 人數），與 _schedule_refresh 節流一致
            self.root.after(0, self._redraw_calendar_after_lights)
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
        rows: list[Any] = getattr(self, "clinic_rows", [])
        if index < len(rows):
            rows[index].show(error_view(result))

    def update_single_clinic_ui(self, index, result, tracker, *, est="", hist="", prev="", retrying=False):
        """把一間診間的結果交給浮動小窗和表格。

        小窗要排在前面：使用者可能從沒開過「門診動態」分頁，那時沒有表格可畫，小窗仍要有資料。
        """
        try:
            self._capture_floating_status(index, result, tracker)
        except Exception:
            logging.debug("[浮動門診] 狀態擷取失敗", exc_info=True)
        rows: list[Any] = getattr(self, "clinic_rows", [])
        if index < len(rows):
            rows[index].show(room_view(result, tracker, datetime.now(), est=est, hist=hist, prev=prev,
                                        retrying=retrying))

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
                    if rs.fetched and rs.doctor and not rs.stale and not data.get("from_cache"):           # 總覽這一節也要寫「看診中」；看完了也要改
                        if not rs.closed and _is_called(rs.light):
                            self._today_sessions.note(rs.doctor, rs.slot, ended=False)
                        elif rs.closed and self._today_sessions.ended(rs.doctor, rs.slot) is False:
                            self._today_sessions.note(rs.doctor, rs.slot, ended=True)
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
            try:
                history_data = self._read_clinic_history(file_path)
            except OSError as e:                     # 讀不到就寫回去會蓋掉所有紀錄；下一輪再存
                logging.warning("統計紀錄這次沒有存：%s", e)
                return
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
            if getattr(self, "_history_pruned_on", None) != today_str:      # 每天一次就夠：保留期是 730 天
                history_data = _prune_history_rows(history_data, today=date.today())
                self._history_pruned_on = today_str

            file = merged(file_path, list)
            file.put(history_data)
            self.history_cache = history_data
            self._avg_history_cache = {}
            if file.failing:
                logging.warning("統計紀錄寫不進硬碟，先留在記憶體，會再試")

    def reset_clinic_stats(self, room_index):
        """清除這位醫師的統計：這一診的平均時間與照光計數，以及近一個月的紀錄。關閉主程式前可以復原。"""
        try:
            room_code = self.clinic_room_vars[room_index].get().strip()
            time_code = resolve_clinic_reg64_time_code(self.clinic_display_mode_vars[room_index].get(), datetime.now())
            trackers = getattr(self, "clinic_trackers", {})
            keys = (f"{room_code}/{time_code}", room_code)
            doc_name = next((trackers[k].get("doc_name", "") for k in keys if room_code and k in trackers), "")
            if not doc_name:
                messagebox.showwarning("還沒有統計可以清除", "還不知道這一診是哪位醫師。請等這一列出現醫師姓名再清除。")
                return
            if not messagebox.askyesno(
                    "清除統計", f"要清除 [{doc_name}] 的時間統計嗎？\n\n"
                    "這一診的平均時間、照光計數，和近一個月的紀錄都會清除。\n關閉主程式之前都可以復原。"):
                return

            # 背景更新整輪都握著 _tracker_lock；不排隊的話它會把清掉的數字又寫回來。
            # 詢問視窗可能開了很久，所以在鎖裡重新拿一次 tracker。
            kept = None
            with self._tracker_lock:
                key = next((k for k in keys if k in self.clinic_trackers), "")
                if key and self.clinic_trackers[key].get("doc_name", "") == doc_name:
                    kept = clear_statistics(self.clinic_trackers[key], time.time())
            path = get_conf_path('clinic_stats_history.json')
            try:
                with self._history_lock:         # 與背景的存檔排隊，免得互相蓋掉
                    history = self._read_clinic_history(path)
                    removed = [row for row in history if isinstance(row, dict) and row.get("doctor") == doc_name]
                    self._write_clinic_history(path, remove_doctor_history(history, doc_name))
            except Exception:
                if kept is not None:             # 檔案沒有清成功，這一診的數字也放回去
                    with self._tracker_lock:
                        restore_statistics(self.clinic_trackers[key], kept)
                raise
            # 這裡用另一把鎖而且會寫檔，不可以放進上面的鎖裡
            self._clear_clinic_dynamic_state(room_code, time_code, doc_name)
            cleared = {"doctor": doc_name, "history": removed, "tracker": key, "kept": kept}
            self._cleared_stats += (cleared,)
            logging.info("[%s] 統計已清除（近一個月 %d 筆）", room_code, len(removed))
            self.force_refresh_clinic_lights()
            self._show_notice(f"已清除 {doc_name} 的統計", "從現在開始重新計算。", auto_close_ms=10_000,
                              action=("復原", lambda: self.restore_clinic_stats(cleared)))
        except Exception:
            logging.exception("清除統計失敗")
            messagebox.showerror("沒有清除", "請再試一次；還是不行的話請看「設定」的「系統日誌」。")

    @staticmethod
    def _read_clinic_history(path: str) -> list:
        """讀不到時丟出例外：當成空的寫回去，會把所有醫師的紀錄蓋掉。"""
        return merged(path, list).read()

    def restore_clinic_stats(self, cleared: dict[str, Any] | None = None) -> None:
        """復原 `cleared` 這一次的清除，沒有指定就是最近一次；清除之後新量到的會保留。"""
        cleared = cleared or (self._cleared_stats[-1] if self._cleared_stats else None)
        if not any(one is cleared for one in self._cleared_stats) or cleared is None:
            return                               # 已經復原過
        try:
            path = get_conf_path('clinic_stats_history.json')
            with self._history_lock:
                self._write_clinic_history(path, restore_doctor_history(self._read_clinic_history(path), cleared["history"]))
            self._cleared_stats = tuple(one for one in self._cleared_stats if one is not cleared)
            with self._tracker_lock:
                tracker = self.clinic_trackers.get(cleared["tracker"])
                if tracker is not None and cleared["kept"] is not None:
                    restore_statistics(tracker, cleared["kept"])
        except Exception:
            logging.exception("復原統計失敗")
            messagebox.showerror("沒有復原", "可以到「門診動態」的時段選單再試一次。")
            return
        logging.info("統計已復原（近一個月 %d 筆）", len(cleared["history"]))
        self.force_refresh_clinic_lights()
        self._show_notice(f"已復原 {cleared['doctor']} 的統計")

    def _write_clinic_history(self, path: str, history: list) -> None:
        """使用者按的，馬上寫；寫不進去會丟出例外。呼叫時要握著 `_history_lock`。"""
        merged(path, list).put(history, now=True)
        self.history_cache = history
        self._avg_history_cache = {}

    def force_refresh_clinic_lights(self, event=None):
        """偵測到輸入變更時，取消舊排程，自動存檔並執行更新"""
        logging.info("偵測到門診動態設定變更...")
        self._lights_wanted_at = time.monotonic()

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
