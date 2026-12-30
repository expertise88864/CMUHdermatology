"""值班定時打卡的時間規則（使用者 2026-12-23）。只有計算，不碰網頁和檔案。

  * 週一到週五 18:00、週六週日 08:00 開始，都到隔天早上 07:00；
  * 紀錄上，下班要離上班滿 6 分鐘、上班要離上次下班滿 30 分鐘。不抓剛好（使用者 2026-12-23），
    各多留 1 分鐘：7 分鐘、31 分鐘；
  * 時間一律以打卡網頁記錄的為準，下一次從網頁上的時間往後算，不從電腦時間算；
  * 上班和下班是一組。電腦關機或網站連不上而晚了，恢復後補打，時間就是補打當時的時間；
  * 每週固定的自動打卡優先，和這裡分開算：快到它的時間就先讓它打，不影響它；
  * 寫進紀錄的時間比電腦慢 1 分鐘多，也比網頁上顯示的時間慢（2026-12-23 實機：電腦 18:30:00 按，
    網頁顯示 18:29:13，記成 18:28），所以電腦要晚 1 分半才按：18:00 的卡，電腦 18:01:30 按；
  * 一班可以分成好幾段（使用者 2026-12-30），每段自己填幾組。後面的段從「上一段最後一次下班」過多久開始，
    或指定幾點；上一段晚打完，前者跟著往後，後者時間到了、離上次下班也滿 31 分鐘才打；
  * 相隔的時間從網頁上「實際記錄的時間」算，電腦卡住而晚打，下一張就跟著往後（使用者 2026-12-26）。
    另外也不會早於上一張按下去的時刻加上同樣的間隔；量不到網頁的時間時，從看到紀錄的那一刻起算。
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

IN, OUT = "上班", "下班"
SHIFT_END = time(7, 0)                      # 隔天早上
LEAST_WORK, LEAST_REST = timedelta(minutes=6), timedelta(minutes=30)
WORK, REST = timedelta(minutes=7), LEAST_REST + timedelta(minutes=1)      # 規定是 6 和 30，各多留 1 分鐘
LEAD = timedelta(seconds=90)                # 電腦時間晚多久才按
RECORD_BEHIND = timedelta(seconds=45)       # 紀錄的時間比網頁上顯示的再慢多少，取寬一點
_TIMES = {"start", "end", "last_in", "last_out", "clicked", "expected", "pressed", "earliest", "newer_in", "seen"}


@dataclass(frozen=True)
class Regular:
    """今天還沒打的一張固定打卡。"""
    kind: str
    start: datetime
    end: datetime
    mine: bool                              # 和值班打卡同一個帳號


def must_wait(kind: str, at: datetime, regulars: list[Regular]) -> bool:
    """網頁時間 `at` 打這張卡，會不會妨礙固定打卡。"""
    soon = timedelta(minutes=2)
    for r in regulars:
        if at > r.end:
            continue
        reach = at + (WORK if kind == IN and r.mine else timedelta(0))      # 要打上班，就連它的下班一起看
        if reach >= r.start - soon or (r.mine and r.kind == IN and reach + LEAST_REST > r.start):
            return True                     # 固定的上班卡之前 30 分鐘內也不能有下班紀錄
    return False


@dataclass(frozen=True)
class Part:
    """一段：打幾組。第二段以後要寫什麼時候開始：上一段打完過多久，或指定的時間。"""
    count: int
    after: timedelta | None = None
    at: datetime | None = None

    def opens(self, last_out: datetime) -> datetime:
        """上一段 `last_out` 打完，這一段的第一張上班什麼時候打。"""
        return max(last_out + REST, self.at or last_out + (self.after or REST))


@dataclass
class Duty:
    """一個班的值班打卡，做到哪裡都記在這裡；會存檔，重開程式後接著做。"""
    username: str
    start: datetime
    end: datetime                           # 這一班結束，07:00
    count: int
    done: int = 0                           # 上下班都打完的次數
    last_in: datetime | None = None         # 以下兩個是網頁上記錄的時間
    last_out: datetime | None = None
    earliest: datetime | None = None        # 網頁上另有比較晚的紀錄，要等到這個時間才能打這一張
    clicked: datetime | None = None         # 按了、但還沒在網頁上看到紀錄（電腦時間）
    expected: datetime | None = None        # 那一張在網頁上應該是什麼時間
    tries: int = 0                          # 這一張按過幾次都沒有紀錄
    before: list[str] = field(default_factory=list)     # 按之前網頁上已經有的同類紀錄
    pressed: datetime | None = None         # 上一次成功的是什麼時候按的（電腦時間）
    cards: list[list[str]] = field(default_factory=list)    # 每一張：[網頁記錄的時間, 自己打的才有 "hand"]
    seen: datetime | None = None            # 什麼時候在網頁上看到上一張的紀錄（電腦時間）
    newer_in: datetime | None = None        # 還沒打下班，網頁上就有了別的班的上班：不能再打下班
    parts: list[Part] = field(default_factory=list)     # 分段；空的就是整班一段

    @property
    def waiting_out(self) -> bool:
        return self.last_in is not None and (self.last_out is None or self.last_out < self.last_in)

    def next(self) -> tuple[str, datetime]:
        """下一張卡：(上班或下班, 網頁上的時間)。"""
        if self.last_in is not None and self.waiting_out:
            return OUT, max(self.last_in + WORK, self.earliest or self.last_in)
        due = self.start if self.last_out is None else self.opens(self.done, self.last_out)
        return IN, max(due, self.earliest or due)

    def opens(self, done: int, last_out: datetime) -> datetime:
        """打完 `done` 組、最後一次下班是 `last_out`，下一組的上班什麼時候打。"""
        for part in self.parts:
            if done == 0:
                return part.opens(last_out)
            done -= part.count
        return last_out + REST

    def place(self, n: int) -> tuple[int, int]:
        """第 `n` 組（從 0 算）是第幾段的第幾組（都從 1 算）。"""
        for number, part in enumerate(self.parts, 1):
            if n < part.count:
                return number, n + 1
            n -= part.count
        return max(1, len(self.parts)), n + 1

    def press_at(self, web_ahead: timedelta | None) -> datetime:
        """電腦時間幾點按。`web_ahead`：網頁比電腦快多少（慢是負的）；還不知道時是 None。"""
        kind, due = self.next()
        times = [due + LEAD]
        if web_ahead is not None:
            times.append(due + RECORD_BEHIND - web_ahead)
        elif self.seen is not None:                         # 看到的時候，網頁的時間一定已經過了那一分鐘
            times.append(self.seen + (REST if kind == IN else WORK))
        if self.pressed is not None:
            times.append(self.pressed + (REST if kind == IN else WORK))
        return max(times)

    def to_dict(self) -> dict[str, Any]:
        data = {k: v.isoformat() if isinstance(v, datetime) else v for k, v in asdict(self).items()}
        data["parts"] = [{"count": p.count, "after": None if p.after is None else p.after.total_seconds(),
                          "at": p.at and p.at.isoformat()} for p in self.parts]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Duty:
        values: dict[str, Any] = {k: datetime.fromisoformat(v) if k in _TIMES and v else v for k, v in data.items()}
        values["parts"] = [Part(int(p["count"]), None if p["after"] is None else timedelta(seconds=p["after"]),
                                datetime.fromisoformat(p["at"]) if p["at"] else None) for p in data.get("parts") or []]
        return cls(**values)


def shift_start(day: date) -> datetime:
    """`day` 這天的班幾點開始。"""
    return datetime.combine(day, time(18, 0) if day.weekday() < 5 else time(8, 0))


def shift_end(start: datetime) -> datetime:
    """`start` 開始打卡的話，那一班幾點結束；07:00 以前是前一天的班。"""
    return datetime.combine(start.date() + timedelta(days=int(start.time() >= SHIFT_END)), SHIFT_END)


def clock_time(text: str) -> time:
    """18:00 或 1800。"""
    found = re.fullmatch(r"\s*(\d{1,2})\s*[:：]?\s*(\d{2})\s*", text)
    if not found or int(found[1]) > 23 or int(found[2]) > 59:
        raise ValueError("開始時間請填成 18:00 這樣。")
    return time(int(found[1]), int(found[2]))


def start_on(day: date, text: str, now: datetime) -> datetime:
    """使用者選的日期和填的時間（18:00 或 1800），就是真正開始的時間。

    不能用時 ValueError 的內容直接給使用者看。
    """
    start = datetime.combine(day, clock_time(text))
    if SHIFT_END <= start.time() and start < shift_start(day):
        raise ValueError(f"{day_text(day)} 可以打卡的時間是 07:00 以前，或 {shift_start(day):%H:%M} 以後。")
    if start + LEAD < now:
        raise ValueError(f"{day_text(start)} {start:%H:%M} 已經過了，請改晚一點。")
    return start


def most_rounds(start: datetime) -> int:
    """從 `start` 開始，到這一班結束最多可以打幾次。"""
    return max(0, (shift_end(start) - start - WORK) // (WORK + REST) + 1)


def new_duty(username: str, start: datetime, count: int) -> Duty:
    most = most_rounds(start)
    if most == 0:
        raise ValueError("這個時間到 07:00 不夠打一次上下班。")
    if not 1 <= count <= most:
        raise ValueError(f"從 {start:%H:%M} 開始，到 07:00 最多 {most} 組。")
    return Duty(username, start, shift_end(start), count)


def part_at(start: datetime, text: str) -> datetime:
    """`start` 開始的那一班裡，填的時間是哪一天的幾點；早於開始時間的就是隔天凌晨。"""
    at = datetime.combine(start.date(), clock_time(text))
    at += timedelta(days=int(at < start))
    if at + WORK > shift_end(start):
        raise ValueError(f"{at:%H:%M} 已經超過這一班（到 07:00 為止）。")
    return at


def in_parts(username: str, start: datetime, parts: list[Part]) -> Duty:
    """分好幾段的一班。排不下的時候 ValueError 的內容直接給使用者看。"""
    if len(parts) == 1:
        return new_duty(username, start, parts[0].count)
    if any(part.count < 1 for part in parts):
        raise ValueError("每一段至少要打 1 組。")
    duty = Duty(username, start, shift_end(start), sum(part.count for part in parts), parts=list(parts))
    before = None
    for n, (at, off) in enumerate(planned(duty)):
        number, nth = duty.place(n)
        part = parts[number - 1]
        if nth == 1 and before and part.at and at > part.at:
            raise ValueError(f"第 {number} 段最早要 {at:%H:%M}：第 {number - 1} 段預計 {before:%H:%M} 才打完，要隔滿 31 分鐘。")
        if off > duty.end:
            raise ValueError(f"第 {number} 段到 07:00 只來得及打 {nth - 1} 組。" if nth > 1 else f"第 {number} 段在 07:00 以前來不及打。")
        before = off
    return duty


def planned(duty: Duty) -> list[tuple[datetime, datetime]]:
    """預計的每一次（上班, 下班）。"""
    rounds: list[tuple[datetime, datetime]] = []
    for n in range(duty.count):
        at = duty.opens(n, rounds[-1][1]) if rounds else duty.start
        rounds.append((at, at + WORK))
    return rounds


def card_texts(duty: Duty, ended: bool = False) -> list[tuple[str, str]]:
    """每一組的（上班, 下班）現在是什麼情況。`ended`：已經結束，後面不會再打。"""
    texts = [f"{datetime.fromisoformat(at):%H:%M} " + ("自己打的" if hand else "已記錄") for at, hand in duty.cards]
    texts = ["已記錄"] * (duty.done * 2 + duty.waiting_out - len(texts)) + texts     # 更新程式之前打的，沒有記時間
    kind, due = duty.next()
    left = duty.count * 2 - len(texts)
    if left and duty.clicked:
        texts.append(f"{duty.clicked:%H:%M} 已按，" + ("沒有看到紀錄" if ended else "等網頁紀錄"))
    elif left and not ended:
        texts.append(f"{due:%H:%M} 下一張")
    while len(texts) < duty.count * 2:
        due = due + WORK if kind == IN else duty.opens(len(texts) // 2, due)
        kind = OUT if kind == IN else IN
        late = due + (WORK if kind == IN else timedelta(0)) > duty.end
        texts.append("沒有打" if ended else "來不及打" if late else f"約 {due:%H:%M}")
    return list(zip(texts[::2], texts[1::2], strict=True))


def tail(username: str) -> str:
    """通知和存下來的結果只寫帳號末兩碼，分得出是誰的就好。"""
    return username if username.startswith("…") else f"…{username[-2:]}" if len(username) > 4 else ""


def day_text(when: date) -> str:
    return f"{when.month}/{when.day} 週{'一二三四五六日'[when.weekday()]}"
