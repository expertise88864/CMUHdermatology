# -*- coding: utf-8 -*-
"""主視窗的門診月曆：總覽的本週與下週，以及用上方按鈕換看的未來週次。

  * 畫面本身在 `calendar_view.py`，這裡只準備資料；
  * `_update_grid_data` 把各醫師的掛號人數、休診、門檻狀態整理成每天的資料交給畫面；達到止掛門檻時，
    由它裡面的 `_notify_worker` 在背景執行緒跳通知、寄信；
  * `refresh_all_calendars` 重畫畫面，並順便檢查遠期診次要不要發止掛提醒。

人數只讀背景抓回來的快取，不在這裡查網頁；除了 `_notify_worker`，都只能在 Tk 主執行緒執行。
人數怎麼抓在 `cmuh_common/reg52_fetch.py`，門檻規則在 `cmuh_common/threshold_policy.py`。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from datetime import time as dt_time
from typing import TYPE_CHECKING, Any

from cmuh_common import ui_theme as theme
from cmuh_common.alert_mail import _send_alert_email_via_smtp, _warn_alert_has_no_recipients
from cmuh_common.appt_utils import (
    _appt_dict_ext_branch,
    _calendar_branch_sort_rank,
)
from cmuh_common.appt_utils import build_east_weekday_index as _build_east_weekday_index
from cmuh_common.appt_utils import east_index_has_other as _east_index_has_other
from cmuh_common.notifications import show_windows_notification, show_winotify_toast
from cmuh_common.reg52_fetch import transport_note
from cmuh_common.reg52_parse import _RE_COUNT_DIGIT
from cmuh_common.stop_signup_alerts import (
    _EXT_BRANCH_DISPLAY_SUFFIX,
    _stop_alerts_suspended_reason,
)
from main_window.calendar_view import SESSIONS, CalendarView, Day, Row
from main_window.doctor_panel import DoctorPanel, Visit
from main_window.today_sessions import TodaySessions
from main_window.week_choice import WeekChoice, first_week, titles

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


#: 不知道這一診關了沒有時（沒有監看、分院），過了幾點就當成已經結束
_SESSION_ENDS = {"上午": dt_time(12, 0), "下午": dt_time(17, 0), "晚上": dt_time(21, 0)}


BACK_AFTER_MIN = 15     # 停在未來週次多久沒動就回本週（使用者 2026-12-24）
WEEKS_AHEAD = 10        # 院方掛號表列到大約九週後

#: 總覽上方醫師姓名的順序（使用者 2026-12-23 指定）
_DOCTOR_ORDER = ("吳伯元", "黃建仁", "許致榮", "方心禹", "邵湘德", "張廖年峰", "陳駿升", "沈冠宇", "謝佳陵", "蔡李澄",
                 "李威儒", "張育瑞", "蔡明洋", "陳翊嘉")


def in_order(doctors: Iterable[dict[str, Any]]) -> list[str]:
    """醫師姓名。不在上面名單裡的排在後面，照代號：D 開頭的比較資深，排在純數字的前面，號碼小的在前。"""
    rank = {name: n for n, name in enumerate(_DOCTOR_ORDER)}

    def place(doctor: dict[str, Any]) -> tuple[int, bool, int]:
        code = str(doctor.get("doc_no", "")).strip().upper()
        number = code.removeprefix("D")
        return (rank.get(doctor["name"], len(rank)), not code.startswith("D"),
                int(number) if number.isdecimal() else 10 ** 9)            # 代號看不懂的放最後

    return [doctor["name"] for doctor in sorted(doctors, key=place)]


_BRANCHES = frozenset(name.strip("()") for name in _EXT_BRANCH_DISPLAY_SUFFIX.values())


def _overview_room_label(room: str) -> str:
    """總覽醫師列名字後的診間標示:本科主診間去 A 前綴,其餘照原字串。"""
    if room in _OVERVIEW_PRIMARY_ROOMS:
        return room[1:]
    return room


class CalendarGridMixin:
    """由主程式的 `AutomationApp` 繼承。"""

    if TYPE_CHECKING:        # 向主視窗借用的東西
        _alert_popup_active: Any
        _alert_state_lock: threading.Lock
        _live_count_samples: Any
        _master_schedule_by_weekday: Any
        _master_schedule_self_paid: dict
        _reg64_cache_lock: threading.Lock
        _reg64_last_good_total: dict
        _reg64_public_snapshot: dict
        _shell_fonts: Any
        _trigger_refresh: Any
        _today_sessions: TodaySessions
        alert_email_recipients: Any
        alert_frequency: Any
        all_doctors_data: dict
        doctors_list: Any
        my_name: str
        notebook: Any
        root: Any
        week_choice: WeekChoice
        show_external_clinics: Any
        status_text: Any
        ui_font_scale: float

        def _claim_alert_email(self, *args: Any, **kwargs: Any) -> Any: ...
        def _enabled_doctor_threshold_maps(self, *args: Any, **kwargs: Any) -> Any: ...
        def _has_alert_email_been_sent(self, *args: Any, **kwargs: Any) -> Any: ...
        def _is_notification_suppressed_now(self, *args: Any, **kwargs: Any) -> Any: ...
        def _mark_alert_email_pending(self, *args: Any, **kwargs: Any) -> Any: ...
        def _mark_alert_email_sent(self, *args: Any, **kwargs: Any) -> Any: ...
        def _release_alert_email_claim(self, *args: Any, **kwargs: Any) -> Any: ...
        def _data_seen_at(self, doctor: str) -> str: ...
        def _clinics_updated(self) -> None: ...
        def _fit_weeks(self) -> None: ...
        def _show_doctor_panel(self, shown: bool) -> None: ...
        def _stale_doctors(self) -> set[str]: ...
        def _scan_future_stop_signup_alerts(self, *args: Any, **kwargs: Any) -> Any: ...

    def _create_summary_tab_content(self, summary_tab):
        self.future_calendar = self._create_calendar_view(summary_tab)       # 未來週次；平常收著
        self.future_calendar.pack_forget()
        for event in ("<Motion>", "<Button-1>"):
            self.future_calendar.bind(event, self._touch_weeks, add="+")
        self.summary_calendar = self._create_calendar_view(summary_tab)
        self._weeks_job, self._weeks_touched = None, 0.0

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
                sn, _ext = CalendarGridMixin._appt_item_session_ext(item)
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

    def _reg64_total_for_calendar_cell(self, doc_name, session_name):
        """回傳 (掛號總數字串含「人」, tag)；無則 None。供今日逾時列優先顯示門診動態人數。"""
        if not doc_name:
            return None
        with self._reg64_cache_lock:
            snap = self._reg64_public_snapshot.get((doc_name, session_name))
            lastg = self._reg64_last_good_total.get((doc_name, session_name))
        now_ts = time.time()
        today = date.today()
        if snap and now_ts - snap.get("ts", 0) <= 3 * 3600 and date.fromtimestamp(snap["ts"]) == today:
            return f"{snap['total']}人", "session_past"
        if lastg is not None and lastg[0] == today:         # 程式開著過夜：昨天同一個時段的不算
            return f"{lastg[1]}人", "session_past"
        return None

    def _last_count_text(self, doctor, session, clinic, live):
        """院方額滿後不再給人數：回傳最後一次讀到的「61人」，從來沒讀到過就是空的。`live`：今天的診，先看門診動態。"""
        total = self._reg64_total_for_calendar_cell(doctor, session) if live else None
        last = clinic.get("last_count") if isinstance(clinic, dict) else None
        return total[0] if total else f"{last}人" if last else ""

    def _today_status(self, doctor, session, now, branch=None):
        """今天這一節的（文字, 樣式）；還沒到結束時間、也還沒關診時回 None，照一般的方式顯示。

        關診以門診動態為準：提早看完就寫結束，拖過中午還在看就繼續顯示。
        """
        ended = None if branch else self._today_sessions.ended(doctor, session)
        if not ended and now <= _SESSION_ENDS[session]:
            return None
        text = self._calendar_today_session_ended_text(doctor, session)
        if ended is None:
            return text, "session_past"
        text = text if text.endswith("人") else ""
        return (f"{text}結束看診", "session_past") if ended else (f"{text}看診中", "session_running")

    def _is_running(self, doctor, session, branch=None):
        """門診動態看到這一節已經開始叫號、還沒關診。沒有監看的診間不知道，照平常顯示。"""
        return not branch and self._today_sessions.ended(doctor, session) is False

    @staticmethod
    def _running_text(status_text, tag):
        """看診中的那一格：人數照舊，額滿、止掛接在後面。例：「95人看診中・已額滿」。"""
        number, note = Row("", "", status_text, tag).parts()
        return f"{number}人" * bool(number) + "看診中" + (f"・{note}" if note and tag in ("full", "alert") else "")

    def _calendar_today_session_ended_text(self, doc_name, session_name):
        """今日該診別已過顯示時段：優先門診動態總掛號，否則最近一次成功人數，再否則「逾時」。"""
        pair = self._reg64_total_for_calendar_cell(doc_name, session_name)
        if pair:
            return pair[0]
        return "逾時"

    def _show_weeks(self, start):
        """換成從第 `start` 週起的兩週；0 是本週（週日是下週）。本週的月曆一直都在更新（達門檻的提醒由它發出），這裡只換看哪一張。"""
        self.week_choice.choose(start)
        self._weeks_touched = time.monotonic()
        shown, hidden = (self.future_calendar, self.summary_calendar) if start else (self.summary_calendar, self.future_calendar)
        if start:
            self._fill_future_weeks()
        hidden.pack_forget()
        shown.pack(fill="both", expand=True)
        if start and self._weeks_job is None:
            self._weeks_job = self.root.after(BACK_AFTER_MIN * 60_000, self._weeks_left_alone)

    def _fill_future_weeks(self):
        start = self.week_choice.start
        monday, later = first_week(date.today())
        self._update_grid_data(monday + timedelta(weeks=start), self.future_calendar, titles(start, later), is_future=True)

    def _weeks_left_alone(self):
        """停在未來週次一段時間沒有動就回本週，免得把一個月後的人數看成今天的（使用者 2026-12-24）。"""
        self._weeks_job = None
        if getattr(self, "_shutting_down", False) or not self.week_choice.start:
            return
        left = BACK_AFTER_MIN * 60 - (time.monotonic() - self._weeks_touched)
        if left <= 0:
            self._show_weeks(0)
        else:
            self._weeks_job = self.root.after(int(left * 1000) + 1, self._weeks_left_alone)

    def _touch_weeks(self, _event=None):
        self._weeks_touched = time.monotonic()

    def _create_calendar_view(self, parent):
        view = CalendarView(parent, scale=self.ui_font_scale, on_pick=self._pick_doctor,
                            doctors=lambda: in_order(self.doctors_list), mine=lambda: self.my_name)
        view.pick(getattr(self, "_picked_doctor", ""))
        view.pack(fill="both", expand=True)
        return view

    # ── 點醫師看全部門診 ─────────────────────────────────────────────
    def _pick_doctor(self, doctor):
        """兩張月曆都標出這位醫師，右邊列出他的門診；空字串取消。"""
        self._picked_doctor = doctor
        for view in (self.summary_calendar, self.future_calendar):
            view.pick(doctor)
        if doctor:
            self._fill_doctor_panel()
        self._show_doctor_panel(bool(doctor))

    def _fill_doctor_panel(self):
        if not hasattr(self, "doctor_panel"):
            self.doctor_panel = DoctorPanel(self.notebook.master, self._shell_fonts, lambda: self._pick_doctor(""),
                                            self._open_booking)
        self.doctor_panel.show(self._picked_doctor, self._doctor_visits(self._picked_doctor),
                               self._data_seen_at(self._picked_doctor))

    def _open_booking(self, visit):
        """點面板上的一節門診：打開預約掛號。已經在打字的視窗不換掉。"""
        already = getattr(self, "_booking", None)
        if already is not None and already.winfo_exists():
            if already.in_use:
                already.lift()
                return
            already.destroy()
        doctor = next((d for d in self.doctors_list if d["name"] == self._picked_doctor), None)
        if doctor is None or visit.day is None:
            return
        from main_window.booking_dialog import BookingDialog, Clinic        # 要用才載入，開程式少 35 毫秒
        clinic = Clinic(doctor["name"], str(doctor["doc_no"]).strip(), visit.day, visit.session,
                        visit.row.place, visit.week)
        self._booking = BookingDialog(self.root, self._shell_fonts, clinic,
                                      lambda: self._trigger_refresh(False, [doctor]))

    def _doctor_visits(self, doctor):
        """現在起十週。`is_future=True`：只取資料，不發提醒；今天已經看完的在這裡去掉。"""
        class _Collect:
            def show(self, weeks):
                self.weeks = weeks

        collected, today, now = _Collect(), date.today(), datetime.now().time()
        monday = today - timedelta(days=today.weekday())
        self._update_grid_data(monday, collected, [""] * WEEKS_AHEAD, is_future=True, only={doctor})
        visits = []
        for week, (_title, days) in enumerate(collected.weeks):
            for column, day in enumerate(days):
                when = monday + timedelta(days=week * 7 + column)
                for session, rows in zip(SESSIONS, day.sessions, strict=True):
                    for row in rows:
                        if when < today:
                            continue
                        status = self._today_status(doctor, session, now, row.place in _BRANCHES) if when == today else None
                        if status is None or status[1] == "session_running":
                            visits.append(Visit(
                                f"{day.date_text} {day.weekday}", session, row, week, when, row.tone is not theme.OFF
                                and (row.place not in _BRANCHES or row.place.startswith("東區"))))
        return visits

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

    def _update_grid_data(self, start_date, view, week_titles, is_future=False, only=None):
        """從 `start_date`（週一）起，每個標題畫一週。達門檻的提醒也由這裡發出。`only`：只要這幾位醫師的。"""
        doctors = [d for d in self.doctors_list if only is None or d['name'] in only]
        today_date = date.today()
        now = datetime.now()
        now_time = now.time()

        # [2026-08-06 外審 P1-01] 只取【已啟用】的醫師門檻表(共用註冊表,與遠期
        # 背景掃描、優先刷新同一份來源)。舊版在這裡硬列四位、又在下面各寫一條
        # `elif doc_name == "X" and self.alert_x_enabled.get()`,新增醫師必漏。
        doctor_threshold_maps = self._enabled_doctor_threshold_maps()

        # [優化] 移出內層迴圈：每次 refresh 只建一次，而非每個格子(12次)都重建
        current_order = [d['name'] for d in doctors]
        order_map = {name: i for i, name in enumerate(current_order)}

        # [perf r5] 東區休診推論索引：每次 refresh 只全掃一次建索引(取代每格重掃整月，
        # 見 _build_east_weekday_index 上方說明)。只在顯示東區時才建。
        east_weekday_index = (
            _build_east_weekday_index({key: self.all_doctors_data[key] for d in doctors for key in (str(d['doc_no']), d['name'])
                                       if key in self.all_doctors_data}, self._appt_item_session_ext)
            if self.show_external_clinics.get() else {}
        )

        stale = self._stale_doctors()
        weeks = []
        for week, week_title in enumerate(week_titles):
            days: list[Day] = []
            weeks.append((week_title, days))
            for day_idx in range(6):
                current_date = start_date + timedelta(days=(week * 7) + day_idx)
                date_text = f"{current_date.month}/{current_date.day}"
                weekday_text = "週" + "一二三四五六"[day_idx]
                if not is_future and current_date < today_date:
                    days.append(Day(date_text, weekday_text, past=True))
                    continue

                display_data = {"上午": {}, "下午": {}, "晚上": {}}; weekday_idx = current_date.weekday()

                show_ext_clinics = self.show_external_clinics.get()
                for doc_info in doctors:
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
                                unsure         = bool(appt_item.get("unconfirmed"))
                                room           = appt_item.get('room', '')
                                is_stopped_signup = appt_item.get('is_stopped', False)
                                if raw_count == 0 and is_stopped_signup:
                                    raw_count = appt_item.get('last_count', 0)
                                status_text    = str(raw_count)
                                if isinstance(raw_count, int):
                                    status_text += "人"
                            else:
                                parts = appt_item.split('|')
                                status_part = parts[0]
                                ext_branch, unsure = None, False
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
                                is_timeout, short_of = False, 0
                                if not is_future and current_date == today_date:
                                    if today_status := self._today_status(doc_name, session_name, now_time, ext_branch):
                                        status_text, tag = today_status
                                        is_timeout = True

                                if not is_timeout:
                                    if "休診" in status_text or "停診" in status_text: tag = 'dayoff'
                                    elif "已額滿" in status_text or "截止" in status_text:
                                        tag = 'full' if "已額滿" in status_text else 'past_time'
                                        live = current_date == today_date and not ext_branch
                                        status_text = self._last_count_text(doc_name, session_name, appt_item, live) + status_text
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

                                                if full_threshold is not None and alert_threshold is not None and tag not in ('full', 'dayoff', 'no_clinic', 'session_past') and count >= alert_threshold:
                                                    tag, short_of = 'alert', full_threshold - count

                                                if tag == 'full' and not is_future and not is_stopped_signup and not unsure and doc_name not in stale:     # 剛開程式時是上次留下的人數，等查到再提醒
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

                                display_name = doc_name + ("*" if is_self_paid else "")
                                place = (_EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch or "", "").strip("()")
                                         or _overview_room_label(room).removesuffix("診"))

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

                                if not is_future and current_date == today_date and not is_timeout and self._is_running(doc_name, session_name, ext_branch):
                                    status_text, tag = self._running_text(status_text, tag), "session_running"
                                display_data[session_name][slot_key] = (display_name, place, status_text, tag, unsure, short_of, sort_key)

                for doc_name, session_name, is_self_paid in self._master_schedule_by_weekday.get(weekday_idx, ()):
                    key_main = (doc_name, None)
                    if doc_name in order_map and key_main not in display_data[session_name]:        # 剛換科別時，門診表可能還是上一科的
                        status_text = "休診"
                        tag = "no_clinic"
                        if not is_future and current_date == today_date:
                            if today_status := self._today_status(doc_name, session_name, now_time):
                                status_text, tag = today_status
                            elif self._is_running(doc_name, session_name):
                                status_text, tag = self._running_text("", ""), "session_running"

                        suffix = "*" if is_self_paid else ""
                        # 主院預設列無掛號資料＝休診：置底；區域視為本院其他診間
                        sort_key = (1, len(_OVERVIEW_PRIMARY_ROOMS), 0, order_map.get(doc_name, 99))
                        display_data[session_name][key_main] = (doc_name + suffix, "", status_text, tag, False, 0, sort_key)

                # 東區慣例推論：其他「同星期幾」曾出現東區同診別，當日卻無東區列時，補「休診」(與網頁未列東區休診之情形)
                if show_ext_clinics:
                    for doc_info in doctors:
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
                                doc_name, "東區分院",
                                "休診",
                                "dayoff",
                                False, 0,
                                (1, len(_OVERVIEW_PRIMARY_ROOMS) + 1, 0, order_map.get(doc_name, 99)),
                            )

                days.append(Day(
                    date_text, weekday_text, today=not is_future and current_date == today_date,
                    sessions=tuple(
                        tuple(Row(name, place, status, tag, old=unsure or name.removesuffix("*") in stale, short_of=short_of)
                              for name, place, status, tag, unsure, short_of, _order
                              in sorted(display_data[session_name].values(), key=lambda row: row[-1]))
                        for session_name in SESSIONS)))

        view.show([(title, tuple(days)) for title, days in weeks])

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

    def refresh_all_calendars(self):
        monday, later = first_week(date.today())
        self._update_grid_data(monday, self.summary_calendar, titles(0, later))
        if getattr(self, "_picked_doctor", ""):
            self._fill_doctor_panel()
        self._clinics_updated()
        self._fit_weeks()
        # [2026-07-17] 行事曆只涵蓋本週一+2 週且未來分頁不寄信 → 遠期掛滿的診次靠這支
        # 不依賴 UI 的掃描補上(純讀既有快取,不增加院方請求)。
        self._scan_future_stop_signup_alerts()
        if self.week_choice.start:
            self._fill_future_weeks()
