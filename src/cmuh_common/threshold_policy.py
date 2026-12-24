# -*- coding: utf-8 -*-
"""止掛提醒：提醒哪些醫師、哪一診、滿幾人。"""
from __future__ import annotations

import logging
import re
from typing import Any

# ★止掛提醒的對象由使用者在設定頁從醫師名單挑選★（2026-12-23 使用者）
#   存在 threshold_settings.json 的 `stop_alerts`：{醫師: {"2晚上": 100}}，數字是星期（0＝週一）。
#   名單裡有的醫師才提醒，沒填人數的診次不提醒；`alert_doctors()` 是唯一的讀法。
#   還沒有 `stop_alerts` 的舊設定檔，沿用以前四位醫師各自的開關和人數（下面三張表）。
#   這四位的人數也是「加入醫師」時先填好的值；沈冠宇只有週三晚上有（2026-08-05 使用者）。
ALERTS_KEY = "stop_alerts"
DEFAULT_THRESHOLDS = {
    "chen_mon_afternoon": 69,
    "chen_tue_night": 59,
    "chen_thu_morning": 54,
    "chen_thu_afternoon": 69,
    "shen_wed_night": 100,
    # [2026-08-06 使用者] 黃建仁:週三早 60。
    # [2026-08-26 使用者] 謝佳陵:新增週六早,且四個診次預設一律 70
    #   (原 2026-08-06 定的 75 作廢;舊檔存 75 的遷移見 app_settings)。
    # 兩位的提醒開關預設皆關(alert_huang/hsieh_enabled,見 settings_defaults)。
    "huang_wed_morning": 60,
    "hsieh_thu_morning": 70,
    "hsieh_thu_night": 70,
    "hsieh_fri_afternoon": 70,
    "hsieh_sat_morning": 70,
}

_OLD_SWITCHES = {"沈冠宇": "alert_shen_enabled", "陳駿升": "alert_chen_enabled",
                 "黃建仁": "alert_huang_enabled", "謝佳陵": "alert_hsieh_enabled"}
_DOCTOR_THRESHOLD_KEYS = {
    "陳駿升": (
        ((0, "下午"), "chen_mon_afternoon"),
        ((1, "晚上"), "chen_tue_night"),
        ((3, "上午"), "chen_thu_morning"),
        ((3, "下午"), "chen_thu_afternoon"),
    ),
    "沈冠宇": (
        ((0, "上午"), "shen_mon_morning"),      # 一早：無預設
        ((0, "下午"), "shen_mon_afternoon"),    # 一午：無預設
        ((2, "下午"), "shen_wed_afternoon"),    # 三午：無預設
        ((2, "晚上"), "shen_wed_night"),        # 三晚：預設 100
    ),
    "黃建仁": (
        ((2, "上午"), "huang_wed_morning"),     # 三早：預設 60
    ),
    "謝佳陵": (
        ((3, "上午"), "hsieh_thu_morning"),     # 四早：預設 70
        ((3, "晚上"), "hsieh_thu_night"),       # 四晚：預設 70
        ((4, "下午"), "hsieh_fri_afternoon"),   # 五午：預設 70
        ((5, "上午"), "hsieh_sat_morning"),     # 六早：預設 70(2026-08-26 新增)
    ),
}

_COUNT_DIGIT_RE = re.compile(r"(\d+)")

#: 一週裡的一診：(星期, 時段)，星期 0 是週一
Slot = tuple[int, str]


def slot_key(slot: Slot) -> str:
    return f"{slot[0]}{slot[1]}"


def slot_of(key: Any) -> Slot | None:
    found = re.fullmatch(r"([0-6])(上午|下午|晚上)", str(key))
    return (int(found[1]), found[2]) if found else None


def slot_words(slot: Slot) -> str:
    return f"週{'一二三四五六日'[slot[0]]}{slot[1]}"


def suggested_limits(doctor_name: str, threshold_settings: Any) -> dict[Slot, Any]:
    """加入這位醫師時先填好的人數：以前設定過或指定過的；其他醫師是空的。"""
    ts = threshold_settings if isinstance(threshold_settings, dict) else {}
    limits = {slot: ts.get(key, DEFAULT_THRESHOLDS.get(key, "")) for slot, key in _DOCTOR_THRESHOLD_KEYS.get(doctor_name, ())}
    return {slot: value for slot, value in limits.items() if str(value).strip()}


def _switched_on(value: Any) -> bool:
    """舊設定檔的開關；手改過的檔案可能是文字，"false" 和看不懂的都當成關。"""
    return value in (True, 1) or str(value).strip().lower() in ("true", "1", "yes", "on")


def alert_doctors(threshold_settings: Any) -> dict[str, dict[Slot, Any]]:
    """要提醒的醫師，和他每一診的人數（還沒驗證）。內容看不懂時當成沒有設定，不寄。"""
    ts = threshold_settings if isinstance(threshold_settings, dict) else {}
    if ALERTS_KEY not in ts:
        return {name: suggested_limits(name, ts) for name, switch in _OLD_SWITCHES.items() if _switched_on(ts.get(switch))}
    chosen = ts[ALERTS_KEY]
    if not isinstance(chosen, dict):
        return {}
    return {str(name): {slot: value for key, value in limits.items() if (slot := slot_of(key))}
            for name, limits in chosen.items() if isinstance(limits, dict)}


# ★門檻的合理範圍★(2026-08-05 外審第 5 輪 P2-09)
#   下限不是 1 而是 20:`is_near_alert_threshold` 的判準是 `count >= 門檻 - margin`,
#   margin 預設 10。門檻若 ≤ 10,第一位病人掛進來就「接近門檻」——「還沒真的滿」
#   與「快滿了」再也分不開,提醒等於恆真。門檻 0/負數更是直接恆真。
#   上限純粹是打字防呆(多按一個 0)。實際門檻歷來落在 54–129。
MIN_THRESHOLD = 20
MAX_THRESHOLD = 400


def validate_threshold_entry(cfg_key: str, raw: Any) -> tuple:
    """設定頁一格門檻 → (要存的值, 錯誤訊息)。錯誤訊息非空 = 呼叫端必須拒絕存檔。

    ★留空 = 這個診次【沒有門檻】,不是 0★
      門檻 0 會讓 `is_near_alert_threshold`(count >= 0 - margin)恆真 ——
      「還沒設定」會變成「每一診都提醒」,方向完全相反。這一格原本的寫法是
      `except: DEFAULT_THRESHOLDS.get(key, 0)`,對沈冠宇那三個【刻意沒有預設】
      的診次就會存下 0。故:空字串一律存 ""(build_doctor_threshold_map 會跳過)。

    ★[2026-08-05 外審第 5 輪 P2-09/P2-10] 不合法就報錯,不要替使用者猜★
      上一版對打錯字的處置是「沿用原廠預設,沒有預設就退成空」——兩種都是
      **靜默改掉使用者的設定**:
        * 原本自訂 88、手滑打成 `8O` → 存檔後悄悄變回原廠的 59
        * 原本自訂 100、打錯 → 悄悄變成「這個診次不提醒」
      使用者以為自己改了一個數字,實際上關掉了一個提醒。錯誤要當場說出來、
      保留原值,由使用者自己決定。
      同理,`0` / `-1` 這種「轉得成 int 但語意上是恆真」的輸入也必須擋下 ——
      只防空字串變成 0、卻放行直接輸入的 0,等於只堵了一半。
    """
    text = str(raw if raw is not None else "").strip()
    if not text:
        return "", ""                      # 留空 = 刻意不設門檻
    try:
        value = int(text)
    except (TypeError, ValueError):
        return None, f"「{text}」不是數字"
    if not MIN_THRESHOLD <= value <= MAX_THRESHOLD:
        return None, (f"{value} 不在合理範圍（{MIN_THRESHOLD}–{MAX_THRESHOLD}）"
                      f"；留空代表這個診次不提醒")
    return value, ""


def build_doctor_threshold_map(doctor_name: str, threshold_settings: dict | None) -> dict:
    """Build (weekday, session) -> alert threshold for one doctor."""
    ts = threshold_settings if isinstance(threshold_settings, dict) else {}
    limits = alert_doctors(ts).get(doctor_name, {}) if ALERTS_KEY in ts else suggested_limits(doctor_name, ts)
    out = {}
    for slot, raw in limits.items():
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        # ★[2026-08-05 外審第 6 輪 P2-04] 執行期也要驗範圍★
        #   設定頁的驗證只擋得住「現在存進去的」;舊版曾存下的 0、使用者手改
        #   JSON 的 -1、損壞檔案裡的異常值,都是從這裡直接生效 —— 而門檻 ≤
        #   margin(10) 會讓提醒恆真(count >= 門檻-10)。與 UI 用同一組界線,
        #   不合法的當成「這個診次沒有門檻」並記 log(不靜默改成別的數字)。
        if not MIN_THRESHOLD <= value <= MAX_THRESHOLD:
            logging.warning("[threshold] %s=%r 不在合理範圍(%d–%d) → 本診次視為未設門檻",
                            f"{doctor_name}{slot_words(slot)}", raw, MIN_THRESHOLD, MAX_THRESHOLD)
            continue
        out[slot] = value
    return out


def appt_item_session_and_count_text(appt_item: Any) -> tuple[str, str]:
    """Extract session and count/status text from cached appointment item."""
    if isinstance(appt_item, dict):
        session_name = str(appt_item.get("session", ""))
        raw_count = appt_item.get("count", 0)
        status_text = str(raw_count)
        if isinstance(raw_count, int):
            status_text += "人"
        return session_name, status_text

    text = str(appt_item)
    parts = text.split("|", 1)
    status_part = parts[0]
    if ":" not in status_part:
        return "", status_part.strip()
    session_name, status_text = status_part.split(":", 1)
    return session_name, status_text.strip()


def is_near_alert_threshold(
    sessions,
    weekday_idx,
    threshold_map,
    margin: int = 10,
) -> bool:
    """Return true when any session count is within margin of its threshold."""
    if not sessions or not threshold_map:
        return False
    try:
        normalized_weekday = int(weekday_idx)
    except (TypeError, ValueError):
        return False
    try:
        normalized_margin = int(margin)
    except (TypeError, ValueError):
        normalized_margin = 10

    for appt_item in sessions:
        # [CL-04 audit 2026-07-12] 已止掛(is_stopped:不會再增號)不應因既有數接近門檻而誤發「快滿」。
        if isinstance(appt_item, dict) and appt_item.get("is_stopped"):
            continue
        session_name, status_text = appt_item_session_and_count_text(appt_item)
        if "休診" in status_text or "停診" in status_text:
            continue
        match = _COUNT_DIGIT_RE.search(status_text)
        if not match:
            continue
        try:
            count = int(match.group(1))
        except ValueError:
            continue
        threshold = threshold_map.get((normalized_weekday, session_name))
        if isinstance(threshold, int) and count >= threshold - normalized_margin:
            return True
    return False
