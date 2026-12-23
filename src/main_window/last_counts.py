# -*- coding: utf-8 -*-
"""每一診最後一次讀到的掛號人數。

院方網頁在額滿、截止或止掛之後可能不再給人數。這裡把之前讀到的記下來，
寫進那一筆的 `last_count`，總覽就能繼續顯示；人數快取存檔時會一起存，重開程式也還在。
只供顯示：止掛提醒只看院方當下給的人數，不看這裡。
"""
from __future__ import annotations

from datetime import date
from typing import Any

_NO_LONGER_COUNTED = ("已額滿", "截止")


class LastCounts:
    def __init__(self) -> None:
        self._seen: dict[tuple[str, date, str, str], int] = {}

    def fill(self, doctor: str, data: Any) -> None:
        """`data` 是一位醫師剛讀到的 {日期: [門診, …]}。記住有人數的，補上沒有人數的。"""
        if not isinstance(data, dict):
            return
        today = date.today()
        self._seen = {key: count for key, count in self._seen.items() if key[1] >= today}
        for day, clinics in data.items():
            if not isinstance(day, date) or day < today:
                continue
            for clinic in clinics:
                if not isinstance(clinic, dict):
                    continue
                key = (doctor, day, str(clinic.get("session", "")), str(clinic.get("ext_branch") or ""))
                count = clinic.get("count")
                if isinstance(count, int) and count > 0:
                    self._seen[key] = count
                elif count in _NO_LONGER_COUNTED or (count == 0 and clinic.get("is_stopped")):  # 止掛沒寫人數時解析成 0
                    last = self._seen.get(key) or clinic.get("last_count")
                    if isinstance(last, int) and last > 0:
                        clinic["last_count"] = self._seen[key] = last
