# -*- coding: utf-8 -*-
"""診間燈號歷史／診間設定的**存取層**（誰負責讀寫哪個 JSON 檔）。
（P2-06 分層第五刀(a) 2026-08-01，從 `AutomationApp` 搬出）

【和 `clinic_light_history` 的分工】
`clinic_light_history` 是**純函式**：給它一份 dict，它算平均、加樣本，不碰磁碟。
這裡是它的**存取層**：知道檔案叫 `clinic_light_history.json`、怎麼原子寫回、
保留幾天。原本這兩件事一起塞在 `AutomationApp` 的 method 裡，於是
「檔名對不對、寫回失敗會不會炸掉診間流程」這一半永遠沒被測到。

【★寫回失敗不可以打斷臨床流程★】
燈號歷史只是統計用的輔助資料。寫不出去（磁碟滿、權限、防毒鎖檔）時只能吞掉，
**絕不能**讓看診中的畫面更新整條掛掉。內容平常在記憶體，幾秒合併寫一次（`merged_json`）；
暫時讀不到時這一次不記，不可以當成空的寫回去。
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime

from cmuh_common.atomic_io import atomic_write_json
from cmuh_common.clinic_light_history import (
    has_light_sample,
    historical_light_average,
    record_light_sample,
    without_old_slots,
)
from cmuh_common.config_io import load_json_dict
from cmuh_common.merged_json import merged
from cmuh_common.reg64_utils import canonical_clinic_session_str
from cmuh_common.paths import get_conf_path

LIGHT_HISTORY_FILENAME = "clinic_light_history.json"
CLINIC_SETTINGS_FILENAME = "clinic_settings.json"
_light_swept: dict[str, str] = {}      # 哪個檔案哪一天已經清過過期的格子
_light_lock = threading.Lock()        # 幾間診間同時記，一筆一筆來才不會互相蓋掉


def save_light_sample(room_code, doc_name, session_cn, light_val, *,
                      now: datetime | None = None,
                      history_days: int) -> bool:
    """將目前燈號記錄到歷史檔案（每3分鐘一個時間桶）。→ 有沒有記下來，而且最近一次寫檔成功。"""
    now = now or datetime.now()
    file = merged(get_conf_path(LIGHT_HISTORY_FILENAME), dict)
    with _light_lock:
        try:
            before = file.read()
        except OSError:
            logging.debug("[診間燈號] 歷史暫時讀不到，這一筆不記", exc_info=True)
            return False
        session_key = canonical_clinic_session_str(session_cn)
        if has_light_sample(before, room_code=room_code, doc_name=doc_name, session_key=session_key,
                            light_val=light_val, when=now):
            return not file.failing
        today, retain_days = now.strftime("%Y/%m/%d"), max(60, history_days + 7)
        if _light_swept.get(file.path) != today:
            before = without_old_slots(before, when=now, retain_days=retain_days)
        data, changed = record_light_sample(
            before,
            room_code=room_code,
            doc_name=doc_name,
            session_key=session_key,
            light_val=light_val,
            when=now,
            retain_days=retain_days,
        )
        if not changed:
            return False
        file.put(data)
        _light_swept[file.path] = today
    return not file.failing


def hist_avg_light(room_code, doc_name, session_cn, *,
                   now: datetime | None = None,
                   history_days: int, window_minutes: int):
    """回傳近月同時刻門診進度均值；優先取同星期幾，樣本不足時退回全月。

    ★沒有可用資料時回的是 em dash `"—"`★ 那個字元會直接顯示在門診動態表格上，
    換成別的破折號（`－`／`-`）就是改了畫面。搬家不可以動它。
    """
    if not room_code or not doc_name:
        return "—"
    now = now or datetime.now()
    try:
        data = merged(get_conf_path(LIGHT_HISTORY_FILENAME), dict).read()
    except OSError:
        return "—"
    return historical_light_average(
        data,
        room_code=room_code,
        doc_name=doc_name,
        session_key=canonical_clinic_session_str(session_cn),
        when=now,
        history_days=history_days,
        window_minutes=window_minutes,
    )


def load_clinic_settings(default_rooms, room_count: int,
                         normalize_rooms) -> dict:
    """讀診間設定；診間代碼被正規化過就順手寫回去。

    `normalize_rooms` 由呼叫端注入，避免這一層反過來相依 UI 那邊的規則。
    """
    default_settings = {"rooms": list(default_rooms),
                        "time_modes": ["auto"] * room_count}
    file_path = get_conf_path(CLINIC_SETTINGS_FILENAME)
    settings = load_json_dict(file_path, default_settings)
    rooms, changed = normalize_rooms(settings.get("rooms"))
    settings["rooms"] = rooms
    if changed:
        try:
            atomic_write_json(file_path, settings)
            logging.info("門診動態診間設定已遷移為: %s", rooms)
        except Exception:
            logging.warning("門診動態診間設定遷移寫回失敗", exc_info=True)
    return settings
