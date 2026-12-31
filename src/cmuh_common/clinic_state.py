# -*- coding: utf-8 -*-
"""Clinic dynamic-state helpers."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable


# [2026-06-29] 本科固定診間 5 間:101/102/103/104/105。
DEFAULT_CLINIC_ROOMS = ("101", "102", "103", "104", "105")
LEGACY_DEFAULT_CLINIC_ROOMS = ("181", "182")
# 歷次預設(每次改診間數就把舊預設加進來)。整組剛好等於其中之一 → 視為「沒自訂、用舊預設」→ 自動
# 升級成目前完整預設。沒有這條的話,先前 4 格 101/102/103/105 會被當自訂,盲目補滿成 …/105/105
# (重複 105、漏掉 104)。
_PRIOR_DEFAULT_ROOMS = (
    ("181", "182"),                         # 最舊(院方改號前)
    ("101", "102", "103"),                  # 3 診時期
    ("101", "102", "103", "105"),           # 4 診時期(當時誤以為跳號無 104)
)
# 門診動態卡片數 = 預設診間數（目前 5 格）。所有迴圈／補滿都以此為準,避免格數不一致。
CLINIC_ROOM_COUNT = len(DEFAULT_CLINIC_ROOMS)


def normalize_clinic_rooms(value: Any) -> tuple[list[str], bool]:
    """正規化診間清單為 CLINIC_ROOM_COUNT 格，並遷移歷史預設。

    - 非 list／壞值 → 回完整預設。
    - 整組等於歷次預設之一(181/182、101/102/103、101/102/103/105)→ 升級成目前完整預設
      (101/102/103/104/105);這樣每次改診間都能正確補位,不會把 105 重複或漏掉 104。
    - 其餘(視為自訂)且不足格數 → 保留既有格、用對應位置的預設補滿到 CLINIC_ROOM_COUNT。
    回傳 (rooms, changed)；changed=True 表示需寫回磁碟。
    """
    if not isinstance(value, list):
        return list(DEFAULT_CLINIC_ROOMS), True
    rooms = [str(room or "").strip() for room in value[:CLINIC_ROOM_COUNT]]
    # [CL-06 audit 2026-07-12] 整組空白(使用者不慎清空全部)→ 回完整預設,否則
    # clinic_dynamic_state_key 會產生「/時段」錯位鍵。保守只處理「全空」;部分留空屬罕見
    # 且語意不明(可能刻意少診),不動。(原 LEGACY_DEFAULT_CLINIC_ROOMS 分支經 _PRIOR
    # 先攔為不可達死碼,已移除。)
    if rooms and not any(r for r in rooms):
        return list(DEFAULT_CLINIC_ROOMS), True
    # 整組是歷次預設 → 升級成目前完整預設
    if tuple(rooms) in _PRIOR_DEFAULT_ROOMS:
        return list(DEFAULT_CLINIC_ROOMS), True
    # 自訂但不足格數（例：只填前幾格）→ 以對應位置的預設補滿
    while len(rooms) < CLINIC_ROOM_COUNT:
        rooms.append(DEFAULT_CLINIC_ROOMS[len(rooms)])
    return rooms, rooms != value


def clinic_dynamic_today_str() -> str:
    return date.today().strftime("%Y/%m/%d")


def clinic_dynamic_state_key(room_code: Any, time_code: Any) -> str:
    return f"{str(room_code).strip()}/{str(time_code).strip()}"


def new_clinic_tracker(curr_session_i: str, current_timestamp: float) -> dict:
    return {
        'date': None,   # 此 tracker 屬於哪一天(YYYY/MM/DD);跨日由主程式重置,清掉昨天的關診/活動殘留
        'last_completed_set': set(),
        'last_waiting_set': set(),
        'last_valid_completion_time': current_timestamp,
        'durations': [],
        'waiting_durations': [],
        'is_saved': False,
        'doc_name': '',
        'actual_closing_dt': None,
        'phototherapy_count': 0,
        'patient_checkin_times': {},
        'session_period': curr_session_i,
        'is_first_run': True,
        'first_valid_skipped': False,
        'had_any_activity': False,
        'is_ended': False,   # 本診次是否已關診(網頁已關診/dayoff/plateau);與 actual_closing_dt 一起持久化
        'stable_since_ts': None,
        'last_monitor_pair': None,
        'last_activity_ts': None,
    }


PHOTO_DWELL_MAX_SEC = 60          # 停留 < 60 秒視為照光/快速個案，不列入看診時長
PACE_SAMPLE_MAX_SEC = 3600        # 單次間隔 ≥ 1 小時視為休息/斷線，整批丟棄
WAITING_SAMPLE_MAX_SEC = 10800    # 候診 ≥ 3 小時視為異常，不列入候診時長


def apply_newly_completed(tracker: dict, newly_completed, current_timestamp: float) -> bool:
    """把「本輪新完成的病人」併入 tracker 統計。回傳是否有有效(非照光)完成。

    ★[2026-07-27 review] newly_completed 是【集合】,同一輪(輪詢間隔 60 秒)可能有
      多位病人一起被判定完成。原本逐筆計算
      `doctor_pace = now - last_valid_completion_time` 並在迴圈內就把
      last_valid_completion_time 更新成 now → 只有迴圈中【第一位】拿到完整間隔,
      同批其餘全部拿到 0。0 之後會被 duration_stats 的中位數帶裁掉,於是
      「兩人共用 300 秒」被記成一筆 300(而非兩筆 150)→ 平均看診時間、
      進而「預估剩餘」被系統性高估。改成整批平分同一段間隔。★

    ★同批共用同一個基準,所以「跳過第一筆」必須跳過【整批】——
      原本只跳過集合迭代到的第一位,其餘拿著無效基準算出的 0 照樣進樣本。★
    """
    valid_dwells: list[float] = []
    checkin = tracker.setdefault('patient_checkin_times', {})
    for pt_num in newly_completed:
        if pt_num not in checkin:
            # 從沒出現在候診名單 → 照光/快速個案
            tracker['phototherapy_count'] = tracker.get('phototherapy_count', 0) + 1
            continue
        dwell_time = current_timestamp - checkin.pop(pt_num)
        if dwell_time < PHOTO_DWELL_MAX_SEC:
            tracker['phototherapy_count'] = tracker.get('phototherapy_count', 0) + 1
            continue
        valid_dwells.append(dwell_time)

    if not valid_dwells:
        return False

    doctor_pace = current_timestamp - tracker['last_valid_completion_time']
    if not tracker.get('first_valid_skipped'):
        # 第一筆的「間隔」是從程式啟動/上次存檔算起的,不是醫師節奏 → 整批不取樣
        tracker['first_valid_skipped'] = True
    elif doctor_pace < PACE_SAMPLE_MAX_SEC:
        share = doctor_pace / len(valid_dwells)
        tracker['durations'].extend([share] * len(valid_dwells))

    for dwell_time in valid_dwells:
        if dwell_time < WAITING_SAMPLE_MAX_SEC:
            tracker['waiting_durations'].append(dwell_time)

    tracker['last_valid_completion_time'] = current_timestamp
    return True


def minutes_to_finish(opened: str, now: datetime, seen: int, waiting: int) -> float | None:
    """現場這些人大約再幾分鐘看完；開診不到 5 分鐘或不知道幾點開診時回 None。

    開診到現在的分鐘數除以看完的人，先當作另外看過六位、每位七分鐘（剛開診時才不會忽快忽慢），
    再打 85 折：還在看的時候，開頭等醫師的時間也算進去了，會偏慢。和網站的門診動態用同一條。
    2026-12-28～31 量了 55 科、約四百個診次：平均差 13 分鐘，原本用「這一診的平均 × 等待人數」差 23 分鐘；
    依科別分開算沒有比較準，所以全院同一條。
    """
    if len(opened) != 4 or not opened.isdigit() or int(opened[:2]) > 23 or int(opened[2:]) > 59:
        return None
    start = now.replace(hour=int(opened[:2]), minute=int(opened[2:]), second=0, microsecond=0)
    minutes = (now - start).total_seconds() / 60
    if opened >= "1700" and now.hour < 6:    # 晚診看過了半夜
        minutes += 1440
    if minutes < 5:
        return None
    return 0.85 * min(15.0, max(1.0, (42 + minutes) / (6 + max(0, seen)))) * max(0, waiting)


def int_set(value: Any) -> set[int]:
    out = set()
    for item in value or []:
        try:
            out.add(int(item))
        except (TypeError, ValueError):
            pass
    return out


def float_list(value: Any) -> list[float]:
    out = []
    for item in value or []:
        try:
            out.append(float(item))
        except (TypeError, ValueError):
            pass
    return out


def state_matches(state: Any, room_code: Any, time_code: Any, today_str: str,
                  canonical_session: Callable[[Any], str],
                  doc_name: Any = None, session_cn: Any = None) -> bool:
    if not isinstance(state, dict):
        return False
    if state.get("date") != today_str:
        return False
    if str(state.get("room", "")).strip() != str(room_code).strip():
        return False
    if str(state.get("time_code", "")).strip() != str(time_code).strip():
        return False
    if session_cn and canonical_session(state.get("session")) != canonical_session(session_cn):
        return False
    cached_doc = (state.get("doctor") or "").strip()
    if doc_name and cached_doc and cached_doc != str(doc_name).strip():
        return False
    return True


_STATISTICS = {
    "durations": list, "waiting_durations": list, "last_completed_set": set, "last_waiting_set": set,
    "patient_checkin_times": dict, "phototherapy_count": int, "first_valid_skipped": bool,
    "had_any_activity": bool, "stable_since_ts": None, "last_monitor_pair": None,
    # [2026-06-26 Codex] 活動時戳也要清，否則拖班門檻會沿用清除前的時間
    "last_activity_ts": None, "actual_closing_dt": None,
}
_SAME_CLINIC = ("date", "doc_name", "session_period")


def clear_statistics(tracker: dict, now: float) -> dict:
    """清掉這一診的統計，從下一輪重新開始量；回傳清掉的內容，給 `restore_statistics` 用。"""
    kept = {k: tracker.get(k) for k in (*_STATISTICS, *_SAME_CLINIC, "is_first_run", "last_valid_completion_time")}
    for name, empty in _STATISTICS.items():
        tracker[name] = empty() if empty is not None else None
    tracker["is_first_run"] = True
    tracker["last_valid_completion_time"] = now
    return kept


def restore_statistics(tracker: dict, kept: dict) -> bool:
    """放回清掉的統計，並保留清除之後新量到的。已經換了醫師、時段或日期時不放回，回 False。"""
    if any(tracker.get(k) != kept.get(k) for k in _SAME_CLINIC):
        return False
    if tracker.get("is_first_run"):              # 清除之後還沒有更新過
        tracker.update(kept)
        return True
    for name in ("durations", "waiting_durations", "phototherapy_count"):
        tracker[name] = (kept.get(name) or _STATISTICS[name]()) + tracker[name]
    waiting = tracker["last_waiting_set"]
    tracker["patient_checkin_times"].update(
        {number: since for number, since in (kept.get("patient_checkin_times") or {}).items() if number in waiting})
    for name in ("first_valid_skipped", "had_any_activity"):
        tracker[name] = bool(kept.get(name) or tracker[name])
    for name in ("last_activity_ts", "actual_closing_dt"):
        tracker[name] = tracker[name] or kept.get(name)
    return True


def restore_tracker_from_state(state: Any, curr_session_i: str,
                               current_timestamp: float,
                               canonical_session: Callable[[Any], str]) -> dict:
    tracker = new_clinic_tracker(curr_session_i, current_timestamp)
    if not isinstance(state, dict):
        return tracker
    # state 只會在「日期=今日」時被還原(load 端有日期守門),故帶入 date 避免主程式誤判跨日重置。
    tracker["date"] = state.get("date")
    tracker["doc_name"] = (state.get("doctor") or "").strip()
    tracker["session_period"] = canonical_session(state.get("session")) or curr_session_i
    tracker["last_completed_set"] = int_set(state.get("last_completed_set"))
    tracker["last_waiting_set"] = int_set(state.get("last_waiting_set"))
    tracker["durations"] = float_list(state.get("durations"))
    tracker["waiting_durations"] = float_list(state.get("waiting_durations"))
    try:
        tracker["phototherapy_count"] = int(state.get("phototherapy_count", 0))
    except (TypeError, ValueError):
        tracker["phototherapy_count"] = 0
    try:
        tracker["last_valid_completion_time"] = float(
            state.get("last_valid_completion_time", current_timestamp))
    except (TypeError, ValueError):
        tracker["last_valid_completion_time"] = current_timestamp
    tracker["is_saved"] = bool(state.get("is_saved", False))
    tracker["is_ended"] = bool(state.get("is_ended", False))
    tracker["first_valid_skipped"] = bool(
        state.get("first_valid_skipped", bool(tracker["durations"])))
    tracker["had_any_activity"] = bool(
        state.get("had_any_activity")
        or tracker["last_completed_set"]
        or tracker["last_waiting_set"]
        or tracker["durations"]
    )
    tracker["is_first_run"] = (
        bool(state.get("is_first_run", False)) and not tracker["had_any_activity"])

    patient_times = {}
    for key, value in (state.get("patient_checkin_times") or {}).items():
        try:
            patient_times[int(key)] = float(value)
        except (TypeError, ValueError):
            pass
    tracker["patient_checkin_times"] = patient_times

    # [2026-06-26] last_activity_ts 也持久化:拖班 plateau 門檻(30→60 分)靠它判定「最後進展是否
    # 在關診時間後」,跨重啟要保留,否則重啟後深度拖班診會短暫退回 30 分門檻而可能誤關。
    for key in ("stable_since_ts", "last_activity_ts"):
        try:
            tracker[key] = float(state[key]) if state.get(key) is not None else None
        except (TypeError, ValueError):
            tracker[key] = None

    pair = state.get("last_monitor_pair")
    if isinstance(pair, (list, tuple)) and len(pair) == 2:
        try:
            tracker["last_monitor_pair"] = (int(pair[0]), int(pair[1]))
        except (TypeError, ValueError):
            tracker["last_monitor_pair"] = None

    close_iso = state.get("actual_closing_dt") or ""
    if close_iso:
        try:
            tracker["actual_closing_dt"] = datetime.fromisoformat(close_iso)
        except (TypeError, ValueError):
            tracker["actual_closing_dt"] = None
    return tracker


def build_dynamic_state(today_str: str, saved_at: str, room_code: Any,
                        time_code: Any, session_cn: str, doc_name: str,
                        tracker: dict, result: dict, *,
                        current_timestamp: float,
                        curr_avg: str = "-", est_remain: str = "—",
                        hist_light: str = "—", prev_close: str = "—") -> dict:
    actual_dt = tracker.get("actual_closing_dt")
    if isinstance(actual_dt, datetime):
        actual_dt = actual_dt.isoformat(timespec="seconds")
    else:
        actual_dt = ""
    return {
        "date": today_str,
        "saved_at": saved_at,
        "room": str(room_code),
        "time_code": str(time_code),
        "session": session_cn,
        "doctor": doc_name,
        "last_completed_set": sorted(int(x) for x in tracker.get("last_completed_set", set())),
        "last_waiting_set": sorted(int(x) for x in tracker.get("last_waiting_set", set())),
        "last_valid_completion_time": float(
            tracker.get("last_valid_completion_time", current_timestamp)),
        "durations": [float(x) for x in tracker.get("durations", [])],
        "waiting_durations": [float(x) for x in tracker.get("waiting_durations", [])],
        "is_saved": bool(tracker.get("is_saved", False)),
        "is_ended": bool(tracker.get("is_ended", False)),
        "actual_closing_dt": actual_dt,
        "phototherapy_count": int(tracker.get("phototherapy_count", 0)),
        "patient_checkin_times": {
            str(int(k)): float(v)
            for k, v in (tracker.get("patient_checkin_times") or {}).items()
        },
        "session_period": session_cn,
        "is_first_run": bool(tracker.get("is_first_run", False)),
        "first_valid_skipped": bool(tracker.get("first_valid_skipped", False)),
        "had_any_activity": bool(tracker.get("had_any_activity", False)),
        "stable_since_ts": tracker.get("stable_since_ts"),
        "last_activity_ts": tracker.get("last_activity_ts"),
        "last_monitor_pair": (
            list(tracker.get("last_monitor_pair"))
            if tracker.get("last_monitor_pair") else None
        ),
        "last_result": {
            "doc_name": doc_name,
            "reg64_time_code": str(time_code),
            "light": result.get("light", "--"),
            "total": result.get("total", "-"),
            "waiting": result.get("waiting", "-"),
            "completed": result.get("completed", 0),
            "status": result.get("status", ""),
            "is_closed": bool(result.get("is_closed", False)),
            "is_stopped": bool(result.get("is_stopped", False)),
            "close_time": result.get("close_time", ""),
        },
        "last_display": {
            "curr_avg": curr_avg,
            "est_remain": est_remain if est_remain and est_remain != "-" else "—",
            "hist_light": hist_light,
            "prev_close": prev_close,
        },
    }


def prune_states_for_today(states: dict, today_str: str) -> dict:
    return {
        key: value for key, value in states.items()
        if isinstance(value, dict) and value.get("date") == today_str
    }


def matching_state_keys(states: dict, room_code: Any, time_code: Any = None,
                        doc_name: Any = None) -> list:
    keys = []
    for key, state in states.items():
        if not isinstance(state, dict):
            continue
        if str(state.get("room", "")) != str(room_code):
            continue
        if time_code is not None and str(state.get("time_code", "")) != str(time_code):
            continue
        if doc_name and state.get("doctor") != doc_name:
            continue
        keys.append(key)
    return keys
