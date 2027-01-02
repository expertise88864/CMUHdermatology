# -*- coding: utf-8 -*-
"""[2026-07-27 未審檔案 review] clinic_history 完成人數的保存與統計

★根因(外審 P2 指出)★ `upsert_session_stat` 原本把 completed_count 寫在
`if has_dur:` 裡 —— 完成人數明明是【頁面實測值】,卻因為「這一輪沒有新的看診時長
樣本」被整個丟掉。main.py:12133-12145 在「已關診、有關診時間但 durations 是空的」
時仍然會把實測的 completed_count_ui 傳進來(例如程式在診次進行到一半才開啟,
沒觀察到任何完成轉換),結果實測到 15 人被存成 0。

於是磁碟上「completed_count=0 且無樣本」同時代表「真的 0 人」與「沒記到」,
下游的平均怎麼猜都是錯的(我第一版就是在下游猜掛號數)。
修法:源頭一律保存實測值 + completion_observed 標記;下游只排除舊格式的模糊列。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.clinic_history import (  # noqa: E402
    upsert_session_stat,
)


def _upsert(hist, comp, durations=(), closing="12:30", reg=30):
    return upsert_session_stat(
        hist, today_str="2026/07/22", week_str="三", room_code="101",
        doc_name="陳醫師", completed_count=comp, durations=list(durations),
        session="上午", closing_time=closing, total_reg=reg,
        allow_empty_sample=True)


def test_observed_completion_is_persisted_without_duration_samples():
    """★核心(外審 P2 根因)★ 已關診、有實測完成人數、但完全沒有時長樣本
    (程式在診次中途才開啟)→ 實測的 15 人必須被存下來,不可歸零。"""
    hist, changed = _upsert([], 15)
    assert changed
    assert hist[0]["completed_count"] == 15, "實測值不可被 has_dur 閘門丟掉"
    assert hist[0]["completion_observed"] is True
    assert hist[0]["valid_sample_count"] == 0, "沒有樣本就是沒有樣本,不可假造"


def test_observed_completion_updates_existing_row_monotonically():
    """後續輪詢沒有新樣本但完成數上升 → 更新;頁面暫時解析成 0 → 不可蓋掉。"""
    hist, _ = _upsert([], 15)
    hist, _ = _upsert(hist, 24, closing="12:40")
    assert hist[0]["completed_count"] == 24
    hist, _ = _upsert(hist, 0, closing="12:45")
    assert hist[0]["completed_count"] == 24, "單次讀取異常不可把 24 蓋成 0"


def test_duration_samples_still_take_precedence():
    """有時長樣本時仍走原本的完整寫入路徑(平均/樣本數一起更新)。"""
    hist, _ = _upsert([], 20, durations=[600.0] * 20)
    assert hist[0]["completed_count"] == 20
    assert hist[0]["valid_sample_count"] == 20
    assert hist[0]["avg_time_min"] == 10.0
