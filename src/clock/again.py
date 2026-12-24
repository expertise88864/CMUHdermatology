# -*- coding: utf-8 -*-
"""固定打卡按下去之後一直沒有紀錄，要不要再按一次。

使用者定案（2026-12-23）：隔 10 分鐘、刷卡表讀得到而且確定沒有紀錄，就自動再按，一個時段最多按 3 次。
"""
from __future__ import annotations

import threading
from datetime import datetime, time, timedelta

REST = timedelta(minutes=10)
AT_MOST = 3
# 網頁記下的時間比電腦慢一分多鐘；按下前這麼久以內的紀錄都算是這一次打的
SLOW_CLOCK = timedelta(minutes=5)

Key = tuple[str, str]       # （時段, 帳號）


def not_recorded_lines(username: str, action: str, until: time, again: datetime | None, page_said: str,
                       early: time | None = None) -> list[str]:
    """按了卻看不到紀錄時的通知。`again`：什麼時候會自動再按，不會再按時是 None。

    `early`：有紀錄，但醫院的鐘比較慢，記在時段開始之前。"""
    if early:
        return [f"帳號 {username} 的{action}記在 {early:%H:%M}，比打卡時段早（醫院的鐘比較慢）。",
                f"程式不會再按了。請在 {until:%H:%M} 以前到打卡網頁確認算不算，不算就自己再打一次。"]
    what = (f"{again:%H:%M} 還是沒有的話，程式會自動再按一次。" if again else
            f"程式不會再按了。請在 {until:%H:%M} 以前到打卡網頁確認，沒有就自己打。")
    said = [f"網頁訊息：{page_said[:60]}"] if page_said else []
    return [f"帳號 {username} 已經按了{action}，網頁上還沒有紀錄。", what, *said]


class Clicks:
    """今天每個時段最後一次按下去的時間和次數。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clicks: dict[Key, tuple[datetime, int]] = {}

    def _today(self, key: Key, now: datetime) -> tuple[datetime, int] | None:
        found = self._clicks.get(key)
        return found if found and found[0].date() == now.date() else None

    def add(self, key: Key, now: datetime) -> None:
        with self._lock:
            before = self._today(key, now)
            self._clicks[key] = (now, before[1] + 1 if before else 1)

    def undo(self, key: Key) -> None:
        """這一次確定沒有按到，不算次數。"""
        with self._lock:
            at, count = self._clicks.pop(key, (None, 0))
            if at is not None and count > 1:
                self._clicks[key] = (at, count - 1)

    def pressed_at(self, key: Key, now: datetime) -> datetime | None:
        with self._lock:
            found = self._today(key, now)
        return found[0] if found else None

    def next_at(self, key: Key, now: datetime) -> datetime | None:
        """最早什麼時候可以再按；不知道何時按過、或已經按滿次數時是 None。"""
        with self._lock:
            found = self._today(key, now)
        return found[0] + REST if found and found[1] < AT_MOST else None

    def due(self, key: Key, now: datetime) -> time | None:
        """離上次按下滿 10 分鐘、次數也還沒用完時，回傳「從幾點起都沒有紀錄才可以再按」；否則 None。

        記下的時間比電腦慢，可能落在時段開始之前：那也是已經打到了，所以往前多看幾分鐘。
        """
        again = self.next_at(key, now)
        return self.earliest(key, now) if again and now >= again else None

    def earliest(self, key: Key, now: datetime) -> time | None:
        """按下去的那一張，網頁最早可能記在幾點。"""
        pressed = self.pressed_at(key, now)
        return (pressed - SLOW_CLOCK).time() if pressed else None

    def dump(self, now: datetime) -> list[list]:
        with self._lock:
            return [[*key, at.isoformat(timespec="seconds"), count]
                    for key, (at, count) in self._clicks.items() if at.date() == now.date()]

    def load(self, items: object, now: datetime) -> None:
        """壞掉的項目略過：沒有時間就不會再按。"""
        for item in items if isinstance(items, list) else []:
            try:
                name, user, at, count = item
                when, count = datetime.fromisoformat(at), int(count)
            except (TypeError, ValueError):
                continue
            if when.date() == now.date() and when <= now and count >= 1:
                with self._lock:
                    self._clicks[(str(name), str(user))] = (when, count)
