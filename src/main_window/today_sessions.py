# -*- coding: utf-8 -*-
"""今天每位醫師的每一節看完了沒有：門診動態抓到燈號時記下來，總覽拿來顯示。

門診動態在背景執行緒寫，總覽在主執行緒讀。每次都整筆換掉，所以不需要鎖；
也因此總覽不必等門診動態那一輪更新做完。
"""
from __future__ import annotations

import time
from datetime import date
from typing import Any

from cmuh_common.reg64_utils import canonical_clinic_session_str

#: 「還在看」超過多久沒有再確認就不算數（例如網路斷了）。已經關診的不會過期
_STILL_RUNNING_SEC = 30 * 60


def _key(doctor: Any, session: Any) -> tuple[str, str]:
    # 門診動態寫「早上」，月曆寫「上午」
    return str(doctor or "").strip(), canonical_clinic_session_str(session)


class TodaySessions:
    def __init__(self, states: dict | None = None) -> None:
        """`states`：上次存檔的門診動態狀態。重開程式後，早上已經關診的不會再查一次，只能從這裡知道。"""
        self._seen: dict[tuple[str, str], tuple[date, bool, float]] = {}
        for state in (states or {}).values():
            if not isinstance(state, dict) or not (state.get("is_ended") or state.get("actual_closing_dt")):
                continue
            said = str((state.get("last_result") or {}).get("status", ""))
            if "停診" not in said and "休診" not in said:             # 停診也記成 is_ended，但沒有看診
                self.note(state.get("doctor"), state.get("session"), ended=True)

    def note(self, doctor: Any, session: Any, *, ended: bool) -> None:
        self._seen[_key(doctor, session)] = (date.today(), ended, time.time())

    def ended(self, doctor: str, session: str) -> bool | None:
        """關診了是 True，還在看是 False；不知道（沒有監看這一診、資料太舊）是 None。"""
        day, ended, seen_at = self._seen.get(_key(doctor, session), (None, False, 0.0))
        if day != date.today():
            return None
        return ended if ended or time.time() - seen_at <= _STILL_RUNNING_SEC else None
