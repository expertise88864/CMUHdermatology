# -*- coding: utf-8 -*-
"""會診程式首頁要說的話：背景有沒有在跑、上次查詢、今天幾筆新會診、信寄出去沒有。

只讀執行紀錄和寄送帳本裡的代碼、時間與人數，不會有病人資料。沒把握的一律說「不確定」，不說成功。
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Any, NamedTuple

from .runtime_diagnostics import event_not_after, event_order, latest_run
from .runtime_summary import _REASON_LABELS, reconcile_failure, untracked_letters, untracked_refusals

#: 查詢開始後這麼久還沒有結果，就不再說「正在查詢」（秒）
_STILL_RUNNING = 600
#: 不需要人處理的原因
_NOTHING_TO_DO = {"none", "routine_skip", "flow_busy"}
_WENT_WRONG = {"failed", "refused", "pending", "read_failed", "roster_unknown"}


class Said(NamedTuple):
    """一句話和它的語氣：good 正常、wait 還不確定、bad 要處理、quiet 只是說明。"""
    tone: str
    text: str
    note: str = ""


class Glance(NamedTuple):
    head: Said
    query: Said
    fresh: Said
    mail: Said
    letters: tuple[tuple[str, Said], ...] = ()


class Setup(NamedTuple):
    """目前的設定與背景程式的狀態。"""
    running: bool
    enabled: bool
    resting: bool               # 半夜休息的時段
    interval: int               # 幾分鐘查一次
    wakes: int = 6              # 休息到幾點


def add_new(today: dict[str, Any] | None, count: int, day: date) -> dict[str, Any]:
    """今天的新會診累計。換日重新算。"""
    before = today.get("new", 0) if today and today.get("date") == day.isoformat() else 0
    return {"date": day.isoformat(), "new": int(before) + count}


def clock(value: float, now: float) -> str:
    """「今天」不寫日期，其他寫幾月幾日。"""
    then, today = datetime.fromtimestamp(value), datetime.fromtimestamp(now)
    return f"{then:%H:%M}" if then.date() == today.date() else f"{then.month}/{then.day} {then:%H:%M}"


def ago(value: float, now: float) -> str:
    minutes = int((now - value) // 60)
    if minutes < -1:
        return "時間不對，請看電腦的時鐘"
    if minutes < 1:
        return "剛剛"
    return f"{minutes} 分鐘前" if minutes < 120 else f"{minutes // 60} 小時前" if minutes < 48 * 60 else f"{minutes // 1440} 天前"


def _read_list(asked: dict[str, Any], events: Sequence[dict[str, Any]]) -> bool:
    """這次查詢有拿到清單，而且看得懂。"""
    return asked["outcome"] == "ok" and not any(
        e["stage"] == "roster" and e["outcome"] == "roster_unknown" and e["run_id"] == asked["run_id"] and event_not_after(asked, e)
        for e in events)


def _query(events: Sequence[dict[str, Any]], now: float) -> tuple[Said, float | None]:
    """上次查詢，以及最後一次讀到名單的時間。"""
    trial = {e["run_id"] for e in events if e["outcome"] == "dry_run"}
    floor = getattr(events, "current_run_floor", 0)         # 更新的紀錄不見了：比它舊的不能當成目前狀況
    asked = sorted((e for e in events if e["stage"] == "query" and e["run_id"] not in trial
                    and e.get("run_order", e["run_started_at"]) >= floor), key=event_order)
    ended = [e for e in asked if e["outcome"] in ("ok", "read_failed")]
    read = next((e["observed_at"] for e in reversed(ended) if _read_list(e, events)), None)
    if asked and asked[-1]["outcome"] == "started" and 0 <= now - asked[-1]["observed_at"] < _STILL_RUNNING:
        return Said("wait", "查詢中", f"上一次是 {clock(ended[-1]['observed_at'], now)}" if ended else "通常一兩分鐘內完成"), read
    if not ended:
        return Said("quiet", "—", "還沒有查過"), read
    last = ended[-1]
    when, passed = clock(last["observed_at"], now), ago(last["observed_at"], now)
    if last["outcome"] == "read_failed":
        return Said("bad", when, f"{passed}，沒有讀到清單"), read
    return Said("good", when, f"{passed}，有讀到清單") if _read_list(last, events) else Said("bad", when, f"{passed}，清單看不懂"), read


def _fresh(notified: Any, now: float) -> Said:
    today = notified.get("today") if isinstance(notified, dict) else None
    listed = notified.get("ids") if isinstance(notified, dict) else None
    note = f"清單上共 {len(listed)} 筆還沒回覆" if isinstance(listed, list) else ""
    if not isinstance(today, dict) or not isinstance(today.get("new"), int):
        return Said("quiet", "—", note or "還沒有紀錄")
    count = today["new"] if today.get("date") == datetime.fromtimestamp(now).date().isoformat() else 0
    return Said("good" if count else "quiet", f"{count} 筆", note)


def _letter(sent: dict[str, Any]) -> Said:
    """一封信的結果。"""
    state, counts = sent["state"], sent["counts"]
    if state == "confirmed":
        return Said("good", "已寄出", f"{counts['confirmed']} 位收件人")
    if state == "partial":
        return Said("bad", "有人沒收到", f"寄到 {counts['confirmed']} 位，{sum(counts.values()) - counts['confirmed']} 位沒有")
    if state == "failed":
        return Said("bad", "沒有寄出", "請看「執行狀況」")
    return Said("wait", "不確定", "請先看寄件備份，不要直接重寄")


def _mail(events: Sequence[dict[str, Any]], delivery: dict[str, Any] | None, now: float) -> Said:
    """最近一封信；其他還沒有著落的信也要說出來，包括寄送帳本沒有記到的。"""
    if not delivery:
        said = Said("quiet", "—", "還沒有寄過信")
    elif delivery.get("retry_later") or delivery.get("unreadable"):
        said = Said("wait", "—", "寄信紀錄暫時讀不到")
    else:
        result = _letter(delivery)
        said = Said(result.tone, clock(delivery["observed_at"], now), f"{result.text}，{result.note}")
    rows = list(events)
    refused, unsure = untracked_refusals(rows), untracked_letters(rows)
    if (failed := reconcile_failure(rows)) is not None:
        unsure = [*unsure, failed]
    if refused and said.tone != "bad":
        tone, words, at = "bad", "有收件人被退回", max(refused, key=event_order)
    elif unsure and said.tone not in ("bad", "wait"):
        tone, words, at = "wait", "有信不確定有沒有寄到", max(unsure, key=event_order)
    elif said.tone == "good" and delivery and any((delivery.get("other_attention") or {}).values()):
        return Said("wait", said.text, said.note + "；更早還有信沒確認")
    else:
        return said
    return Said(tone, said.text, f"{said.note}；另{words}") if delivery else Said(tone, clock(at["observed_at"], now), words)


def _head(events: Sequence[dict[str, Any]], setup: Setup, query: Said, mail: Said, read: float | None, now: float) -> Said:
    """先說要處理的，再說不確定的；都確認過才說正常。"""
    if not setup.running:
        return Said("bad", "會診程式沒有在執行", "現在不會自動查詢，也不會寄信。請從主程式的「小工具」開啟。")
    if mail.tone == "bad":
        return Said("bad", "有信沒有寄成功", mail.note + "。")
    last = latest_run(events, now=now)                      # type: ignore[arg-type]
    late = max(20, 4 * setup.interval) * 60                 # 這麼久沒讀到清單就是不正常
    recent = read is not None and now - read <= late
    missed = last is not None and (last["stage"], last["outcome"]) == ("query", "read_failed")
    reason = last["reason"] if last else "none"
    if setup.enabled and not (missed and recent):
        if reason not in _NOTHING_TO_DO:
            return Said("bad", "需要你看一下", _REASON_LABELS.get(reason, "請看「執行狀況」") + "。")
        if query.tone == "bad" or last and last["outcome"] in _WENT_WRONG:
            return Said("bad", "上次查詢沒有成功", "會自動再查；一直這樣的話，請直接看 HIS 的會診清單。")
        if read is not None and not recent and not setup.resting:
            return Said("bad", f"最後一次讀到清單是 {ago(read, now)}", "比平常久，請直接看 HIS 的會診清單，或按「立刻查一次」。")

    if mail.tone == "wait":
        return Said("wait", "有信還不確定有沒有寄到", mail.note + "。")
    if getattr(events, "unavailable", False) or getattr(events, "retry_later", False):
        return Said("wait", "暫時讀不到執行紀錄", "一直這樣的話，請到「執行狀況」看原因。")
    if getattr(events, "clock_anomaly", False):
        return Said("wait", "電腦的時間變動過", "先後順序可能不準，請核對電腦的時鐘。")
    if getattr(events, "ordering_uncertain", False):
        return Said("wait", "執行紀錄不完整", "請直接看 HIS 的會診清單，或按「立刻查一次」。")
    if not setup.enabled:
        return Said("wait", "自動查詢已關閉", "要自動查詢，請到「查詢時間」打開。")
    if missed:
        return Said("wait", "上次查詢沒有成功", f"會自動再查。最後一次讀到清單是 {ago(read or now, now)}。")
    if setup.resting:
        return Said("quiet", "半夜休息中", f"{setup.wakes} 點以後恢復自動查詢。")
    if query.text == "—":
        return Said("quiet", "還沒有查過", "程式開啟後會自動查第一次；也可以按「立刻查一次」。")
    if read is None:
        return Said("wait", "正在查詢", "還沒有讀到清單，通常一兩分鐘內完成。")
    return Said("good", "正常執行中", f"每 {setup.interval} 分鐘查一次，有新會診才寄信。")


def glance(events: Sequence[dict[str, Any]], delivery: dict[str, Any] | None, letters: Sequence[dict[str, Any]], notified: Any,
           setup: Setup, now: float) -> Glance:
    query, read = _query(events, now)
    mail = _mail(events, delivery, now)
    return Glance(_head(events, setup, query, mail, read, now), query, _fresh(notified, now), mail,
                  tuple((clock(one["created_at"], now), _letter(one)) for one in letters))
