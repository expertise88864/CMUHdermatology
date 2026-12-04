# -*- coding: utf-8 -*-
"""下班倒數與門診進度(2026-12-04 使用者定案)。

每台電腦自己設下班時間(右鍵選單「下班倒數與門診進度」:12:00 / 17:00 預設 / 21:00,可關閉)。只在「今天真的有門診」
的日子倒數(用跟餵食同一份門診燈號判斷,所以週日、休診日不會吵)。
離下班 60/30/10/5/1 分鐘時小蟎提醒一次;時間到全部的小蟎一起跳舞、放煙火。

串聯門診即時進度(使用者 2026-12-04):資料是主程式本來就在輪詢、這台電腦設定追蹤的那幾個
診間(浮動門診同一份 RoomStatus:燈號、待診人數、已關診)。
- 待診降到 10/5/1/0 位各提醒一次;某一節的診間全部關診 →「早診看完了」。
- 下班時間到了門診還沒看完 → 先說「還有 N 位,再撐一下」,等真的關診才放煙火。
純函式,可單元測試。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Iterable, List, Optional, Tuple

from .meals import SLOT_LABEL, slot_of

DEFAULT = "17:00"
PRESETS = ("12:00", "17:00", "21:00")          # 使用者 2026-12-04 定案:先這三個(另可關閉)
MILESTONES = (60, 30, 10, 5, 1)
CELEBRATE_WINDOW_MIN = 15.0          # 超過下班時間 15 分鐘才開程式,就不補放煙火了

_LINES = {
    60: "再一小時就下班囉！",
    30: "離下班還有 30 分鐘～",
    10: "剩 10 分鐘，準備收尾囉！",
    5: "倒數 5 分鐘！",
    1: "最後 1 分鐘！",
}


def parse(hhmm) -> Optional[time]:
    """"17:30" → time(17, 30);空字串或格式不對 → None(= 關閉)。"""
    try:
        h, m = str(hhmm).split(":")
        t = time(int(h), int(m))
    except (TypeError, ValueError):
        return None
    return t


def normalize(hhmm) -> str:
    t = parse(hhmm)
    return f"{t.hour:02d}:{t.minute:02d}" if t else ""


def minutes_left(now: datetime, hhmm: str) -> Optional[float]:
    t = parse(hhmm)
    if t is None:
        return None
    target = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    return (target - now).total_seconds() / 60.0


def line(m: int) -> str:
    return _LINES[m]


def due(now: datetime, hhmm: str, announced: set, celebrated_day: str) -> List[Tuple[str, int]]:
    """這一次檢查該說什麼:[("left", 分鐘)] 或 [("done", 0)]。

    檢查每 30 秒一次,所以每個提醒點給 1.5 分鐘的窗;已經說過的(announced)不重說,
    開程式時早就過了的提醒點也不補說。"""
    left = minutes_left(now, hhmm)
    if left is None:
        return []
    today = now.date().isoformat()
    if left <= 0:
        if celebrated_day != today and left > -CELEBRATE_WINDOW_MIN:
            return [("done", 0)]
        return []
    for m in MILESTONES:
        if m not in announced and m - 1.5 < left <= m:
            return [("left", m)]
    return []


# ── 門診即時進度 ──
WAIT_MARKS = (10, 5, 1, 0)
CARRY_MIN = 10.0          # 看診中的診間這一輪查不到時,沿用上一筆最多 10 分鐘(查不到 ≠ 看完了)


@dataclass(frozen=True)
class RoomProgress:
    room: str
    slot: int                 # 1 早 / 2 午 / 3 夜
    light: str                # 目前燈號
    waiting: Optional[int]    # 待診人數(None = 不知道)
    running: bool             # 看診中(已開診、還沒關診)
    closed: bool              # 已關診


# 跟浮動門診 should_show_room 一致:這些燈號是佔位字,不是真的看診號
_PLACEHOLDER_LIGHT = {"--", "—", "休", "0", ""}


def _has_activity(s) -> bool:
    """這一筆有「這個診有在看」的跡象:有醫師姓名,或有有效的看診號(浮動門診同一條規則)。
    [外審 第 2 批第 6 輪] 醫師欄空白但燈號有效的診間也算,不能當成沒在看。"""
    if str(getattr(s, "doctor", "") or "").strip():
        return True
    return str(getattr(s, "light", "") or "").strip() not in _PLACEHOLDER_LIGHT


def clinic_progress(statuses: Iterable) -> List[RoomProgress]:
    """只採用可信的資料:查到了、不是錯誤、不是上次的快取、有看診跡象、認得出是哪一節。"""
    out = []
    for s in statuses or ():
        try:
            if not getattr(s, "fetched", False) or getattr(s, "error", False) or getattr(s, "stale", False):
                continue
            # 明確的「已關診」本身就是證據:關診時看診號常清成「--」、醫師欄也可能空白,
            # 不能因為沒有看診跡象就丟掉,否則永遠等不到這一節的關診(外審 第 2 批第 7 輪)
            if not _has_activity(s) and not getattr(s, "closed", False):
                continue
            slot = slot_of(getattr(s, "slot", ""))
            if not slot:
                continue
            closed = bool(getattr(s, "closed", False))
            stopped = bool(getattr(s, "stopped", False))
            w = getattr(s, "waiting", None)
            waiting = max(0, int(w)) if isinstance(w, int) and not isinstance(w, bool) else None
            out.append(RoomProgress(str(getattr(s, "room", "")), slot, str(getattr(s, "light", "") or ""),
                                    waiting, not closed and not stopped, closed))
        except Exception:  # noqa: BLE001 — 一筆壞資料不影響其他診間
            continue
    return out


def unknown_rooms(statuses: Iterable) -> set:
    """這一輪「資料不可靠、不知道看完沒」的診間:{(診間, 節次)},節次 0 = 不知道哪一節。

    [外審 第 2 批第 5 輪] clinic_progress 只採用可信資料,但「不可信」不等於「沒在看」:
    - 主程式還沒查到(fetched=False,例如剛開程式);
    - 查詢錯誤;
    - 只拿到上次的快取,而快取顯示還在看診(沒關診、不是未開診,有醫師或有效看診號)。
    這些診間在下班煙火與待診合計上一律當「不知道」——寧可晚放,也不要在還在看診時放。"""
    out = set()
    for s in statuses or ():
        try:
            room = str(getattr(s, "room", ""))
            slot = slot_of(getattr(s, "slot", ""))
            if not getattr(s, "fetched", False) or getattr(s, "error", False):
                out.add((room, slot))
            elif getattr(s, "stale", False) and not getattr(s, "closed", False) \
                    and not getattr(s, "stopped", False) and _has_activity(s):
                out.add((room, slot))
        except Exception:  # noqa: BLE001
            continue
    return out


def carry_over(fresh: List[RoomProgress], memory: dict, now: datetime,
               unresolved: Optional[set] = None) -> List[RoomProgress]:
    """把這一輪的進度跟上一輪合併。[外審 第 2 批 P2]

    看診中的診間這一輪查不到(查詢失敗、變成快取、沒醫師)時,沿用上一筆最多 CARRY_MIN 分鐘,
    不要當成「看完了」;沿用的那一筆待診人數當「不知道」(舊的人數不能拿來報「最後一位」)。

    unresolved:沿用期滿仍查不到的 (診間, 節次)——「不知道看完沒」。只有【同一個診間、同一節】
    自己的新鮮資料才能解除;還有沒確認的,呼叫端就不可以放下班煙火,那一節的待診合計也當不知道。
    [外審 第 2 批第 3 輪] 同一個診間後面節次的資料【不算】:拖班時主程式同時輪詢兩節
    (下午還在看、晚上「未開診」),後面那節出現不代表前面那節看完了。
    memory 是呼叫端每天一份的 dict:{(診間, 節次): (RoomProgress, 最後看到的時間)}。"""
    import dataclasses
    unresolved = unresolved if unresolved is not None else set()
    merged = list(fresh)
    keys = {(p.room, p.slot) for p in fresh}
    for p in fresh:
        memory[(p.room, p.slot)] = (p, now)
    unresolved.difference_update(keys)
    for key, (p, seen_at) in list(memory.items()):
        if key in keys:
            continue
        if not p.running:
            del memory[key]
            continue
        if (now - seen_at).total_seconds() > CARRY_MIN * 60:
            del memory[key]
            unresolved.add(key)        # 一直查不到:不再當成看診中,但也不算看完
            continue
        merged.append(dataclasses.replace(p, waiting=None))
    return merged


def running_slots(progress: List[RoomProgress]) -> set:
    return {p.slot for p in progress if p.running}


def finished_slots(progress: List[RoomProgress]) -> set:
    """有診間關診、而且同一節已經沒有還在看的診間。"""
    return {p.slot for p in progress if p.closed} - running_slots(progress)


def waiting_total(progress: List[RoomProgress]) -> Optional[int]:
    """看診中診間的待診人數合計;沒有看診中的、或任何一間看診中的人數不知道 → None。

    [外審 第 2 批 P2] 不可只加總知道的:一間 0、一間讀不到時合計會變成 0,誤報「最後一位」。"""
    vals = [p.waiting for p in progress if p.running]
    if not vals or any(v is None for v in vals):
        return None
    return sum(v for v in vals if v is not None)


def wait_due(waiting: Optional[int], said: set) -> Optional[int]:
    """待診人數降到 10/5/1/0 時該不該說(每個門檻一節只說一次);要說就回傳人數。"""
    if waiting is None:
        return None
    hits = [m for m in WAIT_MARKS if waiting <= m and m not in said]
    if not hits:
        return None
    said.update(m for m in WAIT_MARKS if waiting <= m)
    return waiting


def wait_line(waiting: int) -> str:
    if waiting <= 0:
        return "最後一位看診中，快好了！"
    if waiting == 1:
        return "只剩 1 位在等了！"
    return f"還剩 {waiting} 位，加油！"


def session_done_line(slot: int, owner: str) -> str:
    return f"{SLOT_LABEL.get(slot, '門診')}看完了，{owner or '醫師'}辛苦了！"


def progress_lines(progress: List[RoomProgress]) -> List[str]:
    """右鍵選單上的門診進度(只列這台電腦追蹤的診間)。"""
    lines = []
    for p in progress:
        name = f"{p.room} {SLOT_LABEL.get(p.slot, '')}"
        if p.running:
            light = f"看到 {p.light} 號" if p.light.strip() not in ("", "--", "0") else "看診中"
            wait = f"・待診 {p.waiting} 位" if p.waiting is not None else ""
            lines.append(f"{name}：{light}{wait}")
        elif p.closed:
            lines.append(f"{name}：已看完")
    return lines


def label(now: datetime, hhmm: str) -> str:
    """右鍵選單上顯示的剩餘時間。"""
    left = minutes_left(now, hhmm)
    if left is None:
        return "下班倒數：關閉"
    if left <= 0:
        return f"下班時間 {normalize(hhmm)}：已經下班囉"
    mins = int(left + .999)
    h, m = divmod(mins, 60)
    rest = f"{h} 小時 {m} 分" if h else f"{m} 分鐘"
    return f"距離下班（{normalize(hhmm)}）還有 {rest}"
