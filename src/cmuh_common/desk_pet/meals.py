# -*- coding: utf-8 -*-
"""「這一節真的有門診」的判斷 —— 餵食時段只跟著真的有開的門診（使用者定案 2026-12-04）。

資料來源是主程式本來就每 60 秒輪詢的診間燈號（浮動門診視窗用的同一份 RoomStatus）,
寵物不自己查網站、不增加醫院負載。

一節算「真的有門診」的證據：已查到資料、不是錯誤、不是上次的快取、有醫師姓名、
而且不是「未開診/休診」（開過診之後關診也算，因為那一節確實有看診）。
還沒開診前不開放餵食;過了開診時間還是沒開 → 那一節不算一餐、也不會算錯過。
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from ..reg64_utils import reg64_time_code_from_local_clock

SLOT_LABEL = {1: "早診", 2: "午診", 3: "夜診"}
_SLOT_BY_CN = {"早上": 1, "上午": 1, "早診": 1, "下午": 2, "午診": 2, "晚上": 3, "晚診": 3, "夜診": 3}


def clock_slot(now: datetime) -> int:
    """現在是第幾節（1 早 / 2 午 / 3 夜），與門診燈號輪詢的換節時間一致（13:00、17:30）。"""
    return int(reg64_time_code_from_local_clock(now))


def slot_of(label) -> int:
    return _SLOT_BY_CN.get(str(label or "").strip(), 0)


def real_clinic_slots(statuses: Iterable) -> set:
    """從各診間狀態挑出「確定有開診」的節次。statuses 是 floating_clinic.RoomStatus 類物件。"""
    out = set()
    for s in statuses or ():
        try:
            if not getattr(s, "fetched", False) or getattr(s, "error", False):
                continue
            if getattr(s, "stale", False) or getattr(s, "stopped", False):
                continue
            if not str(getattr(s, "doctor", "") or "").strip():
                continue
            slot = slot_of(getattr(s, "slot", ""))
            if slot:
                out.add(slot)
        except Exception:  # noqa: BLE001 — 一筆壞資料不影響其他診間
            continue
    return out
