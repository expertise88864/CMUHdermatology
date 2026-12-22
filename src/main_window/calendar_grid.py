# -*- coding: utf-8 -*-
"""主視窗的門診月曆：總覽（本週與下週）與「未來週次查詢」分頁。

  * `_create_calendar_grid` 一次建好所有格子；之後只改文字和顏色，不重建元件；
  * `_update_grid_data` 把各醫師的掛號人數、休診、門檻顏色填進格子；達到止掛門檻時，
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
import tkinter as tk
from datetime import date, datetime, timedelta, time as dt_time
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from cmuh_common.alert_mail import _send_alert_email_via_smtp, _warn_alert_has_no_recipients
from cmuh_common.appt_utils import (
    build_east_weekday_index as _build_east_weekday_index,
    east_index_has_other as _east_index_has_other,
    _appt_dict_ext_branch,
    _calendar_branch_sort_rank,
)
from cmuh_common.notifications import show_windows_notification, show_winotify_toast
from cmuh_common.reg52_fetch import transport_note
from cmuh_common.reg52_parse import _RE_COUNT_DIGIT
from cmuh_common.stop_signup_alerts import (
    _EXT_BRANCH_DISPLAY_SUFFIX,
    _stop_alerts_suspended_reason,
)
from cmuh_common.tk_widgets import apply_calendar_slot_state as _apply_calendar_slot_state_to
from cmuh_common.ui_utils import format_vertical_text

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
        alert_email_recipients: Any
        alert_frequency: Any
        all_doctors_data: dict
        doctors_list: Any
        f_sm: int
        notebook: Any
        root: Any
        screen_height: Any
        show_external_clinics: Any
        status_text: Any

        def _claim_alert_email(self, *args: Any, **kwargs: Any) -> Any: ...
        def _enabled_doctor_threshold_maps(self, *args: Any, **kwargs: Any) -> Any: ...
        def _has_alert_email_been_sent(self, *args: Any, **kwargs: Any) -> Any: ...
        def _is_notification_suppressed_now(self, *args: Any, **kwargs: Any) -> Any: ...
        def _mark_alert_email_pending(self, *args: Any, **kwargs: Any) -> Any: ...
        def _mark_alert_email_sent(self, *args: Any, **kwargs: Any) -> Any: ...
        def _release_alert_email_claim(self, *args: Any, **kwargs: Any) -> Any: ...
        def _scan_future_stop_signup_alerts(self, *args: Any, **kwargs: Any) -> Any: ...

    def _create_summary_tab_content(self, summary_tab):
        # 值班資訊改置於底部「院內系統捷徑」網頁列最右側，總覽僅保留月曆以加大門診區
        summary_tab.rowconfigure(0, weight=1)
        summary_tab.columnconfigure(0, weight=1)

        calendar_frame = ttk.Frame(summary_tab)
        calendar_frame.grid(row=0, column=0, sticky='nsew', pady=0)

        calendar_frame.rowconfigure(0, weight=1)
        calendar_frame.columnconfigure(0, weight=1)

        self.summary_calendar_widgets = self._create_calendar_grid(calendar_frame)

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
                    header_text, header_fg = session_styles[session_name]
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
                                _suf = _EXT_BRANCH_DISPLAY_SUFFIX.get(ext_branch or "")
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
