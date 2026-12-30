# -*- coding: utf-8 -*-
"""主程式上方的「值班」兩行：今天與本週六的值班住院醫師、主治醫師。

資料來自院內值班查詢網頁（forward01），一次查四筆：
  * `fetch_*`：各查一筆，結果放進 UI 佇列；回傳有沒有查成功；
  * `DutyQueryMixin`：四筆同時查、同一時間只查一輪，全部成功才算今天查過了。
    失敗時保留「還沒查過」，下一次排程會再查。

`requests`、`bs4` 只在函式內載入：本檔在自動安裝套件之前就會被載入，
寫在檔案開頭的話，缺套件的電腦會連修復都來不及執行。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from cmuh_common.config_io import load_json_dict
from cmuh_common.duty_summary import build_duty_summary_parts
from cmuh_common.fetch_resilience import _cache_get, _cache_set
from cmuh_common.http_client import is_internal as _is_internal
from cmuh_common.http_session_registry import (
    _session_http_guard,
    register_session as _register_reg_session,
)
from cmuh_common.paths import get_conf_path
from cmuh_common.ui_messages import (
    UiDutyDoctorMessage,
    UiSaturdayDutyDoctorMessage,
    UiSaturdayVsMessage,
    UiTodayVsMessage,
    put_ui_message,
)

if TYPE_CHECKING:
    import tkinter as tk
    from queue import Queue

    from requests import Session as _RequestsSession

    from cmuh_common.ui_messages import UiMessage

DUTY_CACHE_TTL_SECONDS = 3600
_duty_tls = threading.local()


def _get_thread_local_duty_session():
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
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


# 【效能 2026.05.20】duty timeout 從 40 降為 (connect=3, read=8)。內網應該快，
# 慢就是壞掉 — 等 40 秒只會把首屏拖垮。
_DUTY_HTTP_TIMEOUT = (3, 8)

def _is_query_page(soup) -> bool:
    """院方的查詢頁一定有這些欄位；維護公告或別的網頁沒有。"""
    return any(str(tag.get("name", "")).startswith(("__VIEWSTATE", "Tb_")) for tag in soup.find_all("input"))


def _perform_duty_query(session, roc_date_str):
    """forward01 值班查詢（GET 表單 + POST）。專用 session + 重試，避免與掛號搶鎖或單次逾時即失敗。"""
    import requests
    from bs4 import BeautifulSoup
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

                if not _is_query_page(soup_get):
                    raise requests.exceptions.RequestException("值班查詢網頁不是平常的樣子，可能在維護")

                form_data = {}
                for input_tag in soup_get.find_all('input'):
                    input_type = str(input_tag.get('type', '')).lower()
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
                answer = BeautifulSoup(response_post.text, 'lxml')
                if not _is_query_page(answer) and not any(cell.get_text(strip=True) == roc_date_str for cell in answer.find_all("td")):
                    raise requests.exceptions.RequestException("值班查詢沒有回查詢結果，可能在維護")      # 不能當成「查過了，沒有人」記一整天
                _cache_set(cache_key, response_post.text)
                return answer
        except requests.exceptions.RequestException as e:
            last_exc = e
            logging.warning(f"DutyQuery ({roc_date_str}) attempt {attempt + 1}/3 failed: {e}")
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise RuntimeError("DutyQuery failed")

def fetch_duty_doctor(ui_queue: "Queue[UiMessage]", session: "_RequestsSession", r_doctor_map: dict[str, Any]):
    import requests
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

                        if matched_r_key and matched_r_info:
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
    import requests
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
    import requests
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


class DutyQueryMixin:
    """由主程式的 `AutomationApp` 繼承；下面列的是它向主程式借用的東西。"""

    if TYPE_CHECKING:
        ui_queue: Any
        val_out_of_hospital: bool
        r_doctor_map: dict[str, Any]
        _duty_fetch_lock: threading.Lock
        _duty_fetch_worker_running: bool
        _duty_last_fetch_date: str | None
        duty_doctor_var: tk.StringVar
        duty_vs_var: tk.StringVar
        saturday_duty_doctor_var: tk.StringVar
        saturday_duty_vs_var: tk.StringVar
        duty_row1_prefix_var: tk.StringVar
        duty_row1_name_var: tk.StringVar
        duty_row1_vs_lbl_var: tk.StringVar
        duty_row1_vs_name_var: tk.StringVar
        duty_row2_prefix_var: tk.StringVar
        duty_row2_name_var: tk.StringVar
        duty_row2_vs_lbl_var: tk.StringVar
        duty_row2_vs_name_var: tk.StringVar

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

    def _duty_cache_mem_ensure(self) -> dict[str, Any]:
        """值班資訊 UI 用記憶體快取（啟動時自檔案載入一次）。"""
        if not hasattr(self, "_duty_cache_mem"):
            self._duty_cache_mem = load_json_dict(
                get_conf_path("cache_duty_info.json"), {}, merge_defaults=False)
        return self._duty_cache_mem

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
