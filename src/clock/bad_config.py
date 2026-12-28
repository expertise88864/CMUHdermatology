# -*- coding: utf-8 -*-
"""打卡設定檔讀不到或壞掉時，要主動說：這時沒有帳號，不會打卡，也不會有補卡提醒。"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date

PATIENCE = 5            # 每分鐘讀一次；防毒軟體常鎖住一下，連續這麼多次才說


class ConfigWatch:
    """每讀一次設定檔就報一次結果；每天每種情況只通知一次。"""

    def __init__(self, tell: Callable[[str, list[str]], object], today: Callable[[], date] = date.today) -> None:
        self._tell, self._today = tell, today
        self._errors, self._told = 0, ("", date.min)

    def read(self, status: str) -> None:
        """`status`：`safe_load_json_ex` 的結果。"""
        self._errors = self._errors + 1 if status == "error" else 0
        now = (status, self._today())
        if now == self._told or status != "corrupt" and self._errors < PATIENCE:
            return
        self._told = now
        what = "打卡設定檔壞了，帳號和時間要重新填。" if status == "corrupt" else "一直讀不到打卡設定檔。"
        logging.error("[autoclock] %s", what)
        self._tell("現在不會自動打卡", [what, "請打開打卡程式的「帳號與時間」。在那之前請自己打卡。"])
