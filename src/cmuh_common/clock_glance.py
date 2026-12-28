# -*- coding: utf-8 -*-
"""打卡程式首頁要說的話：今天每個帳號的每個時段打了沒、下一次是什麼時候。

只看設定和 `clock_state.json`（背景程式確認過官方紀錄才寫「完成」）。沒有把握的不說成「已打」。
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, time, timedelta
from typing import Any, NamedTuple

from .consult_glance import Said

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat")
#: 時段、名稱、程式幾點起會打；依時間排
SLOTS = (("am_in", "上午上班", time(7, 31)), ("midday_out", "中午下班", time(12, 0)), ("midday_in", "下午上班", time(12, 31)),
         ("pm_out", "傍晚下班", time(17, 1)), ("eve_out", "晚上下班", time(21, 1)))
_WEEK = "一二三四五六日"


class Row(NamedTuple):
    """一個帳號今天的每個時段；沒有排的是 None。"""
    username: str
    cells: tuple[Said | None, ...]


class Today(NamedTuple):
    head: Said
    rows: tuple[Row, ...]


def _pairs(state: Mapping[str, Any], name: str) -> set[tuple[str, str]]:
    found = state.get(name)
    return {(str(one[0]), str(one[1])) for one in found if isinstance(one, (list, tuple)) and len(one) == 2} if isinstance(found, list) else set()


def _pressed(state: Mapping[str, Any]) -> dict[tuple[str, str], str]:
    """程式按下去的時間。"""
    out = {}
    clicks = state.get("clicks")
    for one in clicks if isinstance(clicks, list) else []:
        try:
            out[str(one[0]), str(one[1])] = f"{datetime.fromisoformat(one[2]):%H:%M}"
        except (IndexError, KeyError, TypeError, ValueError):
            continue
    return out


def _next(accounts: Sequence[Mapping[str, Any]], done: set[tuple[str, str]], now: datetime) -> tuple[datetime, str] | None:
    """接下來最早要打的時段（七天內）。"""
    for ahead in range(8):
        day = now.date() + timedelta(days=ahead)
        if day.weekday() > 5:
            continue
        for slot, name, start in SLOTS:
            key, at = f"{DAYS[day.weekday()]}_{slot}", datetime.combine(day, start)
            if at > now and any((one.get("schedule") or {}).get(key) and (ahead or (key, str(one.get("username"))) not in done) for one in accounts):
                return at, name
    return None


def today(accounts: Sequence[Mapping[str, Any]], state: Any, now: datetime, ends: Mapping[str, time], paused: bool = False) -> Today:
    """`state`：`clock_state.json` 的內容；讀不到是 None。`ends`：每個時段幾點結束。`paused`：設定視窗開著，不會打卡。"""
    if not accounts:
        return Today(Said("wait", "還沒有設定帳號", "到「帳號與時間」填員工編號和密碼，勾選要自動打卡的時段。"), ())
    same_day = isinstance(state, dict) and state.get("date") == now.date().isoformat()
    kept: Mapping[str, Any] = state if same_day else {}
    done, waiting, refused, pressed = _pairs(kept, "clock_done"), _pairs(kept, "click_pending"), _pairs(kept, "auth_failed"), _pressed(kept)

    def cell(user: str, slot: str, start: time) -> Said:
        key = f"{DAYS[now.weekday()]}_{slot}", user
        if key in done:
            return Said("good", f"已打 {pressed[key]}" if key in pressed else "已打")
        if key in refused:
            return Said("bad", "登入不了")
        if key in waiting:
            return Said("wait", "還沒看到紀錄")
        if now.time() > ends[slot]:
            return Said("bad", "沒有確認到")
        return Said("quiet", f"{start:%H:%M} 起")

    rows = []
    for one in accounts:
        user, plan = str(one.get("username") or ""), one.get("schedule") or {}
        rows.append(Row(user, tuple(cell(user, slot, start) if now.weekday() < 6 and plan.get(f"{DAYS[now.weekday()]}_{slot}") else None
                                    for slot, _name, start in SLOTS)))
    said = [one for row in rows for one in row.cells if one]
    after = _next(accounts, done, now)
    day = "" if after is None else "今天" if after[0].date() == now.date() else "明天" if after[0].date() == now.date() + timedelta(days=1) else f"週{_WEEK[after[0].weekday()]}"
    ahead = f"下一次是{day} {after[0]:%H:%M} {after[1]}。" if after else "沒有勾選任何時段，不會自動打卡。"
    closed = "這個視窗開著時不會打卡，看完請關閉。" if paused else ""
    if any(one.text == "登入不了" for one in said):
        head = Said("bad", "有帳號登入不了", "請到「帳號與時間」確認密碼。今天不會再試，免得帳號被鎖。" + (closed if after else ""))
    elif any(one.tone == "bad" for one in said):
        head = Said("bad", "有一次沒有確認到打卡", "請到打卡網頁看有沒有紀錄，沒有就要補打。" + ahead + (closed if after else ""))
    elif any(one.tone == "wait" for one in said):
        head = Said("wait", "有一次還沒看到紀錄", "已經按了打卡，還沒讀到官方紀錄。請到打卡網頁確認。" + (closed if after else ""))
    elif after is None:
        head = Said("wait", "沒有要打的卡", ahead)
    elif not said:
        head = Said("quiet", "今天沒有排打卡", ahead + closed)
    elif all(one.tone == "good" for one in said):
        head = Said("good", "今天都打完了", ahead + closed)
    else:
        head = Said("wait", "關閉視窗才會開始打卡", "這個視窗開著時不會打卡。" + ahead) if paused else Said("good", "目前都正常", ahead)
    return Today(head, tuple(rows))
