# -*- coding: utf-8 -*-
"""手動改班之後，和排班規則比一比：多了哪些問題、可以改和誰換。

規則的定義都在 `rules.py`，這裡只是拿實際排好的班去對照；不寫檔、不擋儲存。
每個問題有一個 `key`：改之前就有的不再提醒，只說這次多出來的。
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from typing import NamedTuple

from cmuh_common.roster.model import SolveContext, day_point
from cmuh_common.roster.rules import (
    ColorRule, DutyRangeRule, FixedWeekdayRule, Precheck, WeekendRangeRule, collect_directives, split_block_runs,
)

Duty = Mapping[date, str]
LONG_RUN = 4                    # 連值幾天開始提醒（和自動排班「盡量不排連 4 天」一致）


class Problem(NamedTuple):
    key: tuple
    text: str


class Swap(NamedTuple):
    """`changes`：換過去要改的每一天。`give`：原本值這天的人改去值哪幾天。"""
    person: str
    give: tuple[date, ...]
    changes: dict[date, str]
    same_points: bool


def today() -> date:
    return date.today()


def _on(day: date) -> str:
    return f"{day.month}/{day.day}"


def _span(days: list[date]) -> str:
    return _on(days[0]) + (f"–{_on(days[-1])}" if len(days) > 1 else "")


def _name(ctx: SolveContext, who: str) -> str:
    return next((m.name for m in ctx.members if m.id == who and m.name), who)


def empty(days: Iterable[date], duty: Mapping[date, object]) -> list[str]:
    """哪幾天沒有人值班，連著的寫在一起：「3/8-10」。"""
    spans: list[list[date]] = []
    for d in days:
        if duty.get(d):
            continue
        if spans and (d - spans[-1][-1]).days == 1:
            spans[-1].append(d)
        else:
            spans.append([d])
    return [_on(span[0]) + (f"-{span[-1].day}" if len(span) > 1 else "") for span in spans]


def problems(ctx: SolveContext, duty: Duty) -> list[Problem]:
    """這樣排違反了哪些規則。"""
    found: list[Problem] = []
    directives, _ = collect_directives(ctx)
    members = {m.id: m for m in ctx.members}
    days = [d for d in ctx.days if duty.get(d) in members]
    for d in days:
        who = duty[d]
        if ctx.on_leave(who, d):
            found.append(Problem(("leave", d, who), f"{_name(ctx, who)} {_on(d)} 請假"))
        if d in directives and directives[d][0] != who:
            right, why = directives[d][0], directives[d][1]
            found.append(Problem(("told", d, who), f"{_on(d)} 和上個月底是同一段連休，要同一個人：{_name(ctx, right)}" if why == "跨月銜接"
                                 else f"{_on(d)} 是{why}：{_name(ctx, right)}"))
    runs = [run for block in ctx.blocks
            for run in split_block_runs(block.days, {d: directives[d][0] for d in block.days if d in directives})]
    for run in runs:
        people = {duty[d] for d in run if duty.get(d)}
        if len(people) > 1:
            found.append(Problem(("split", run[0]), f"{_span(run)} 連休拆給不同人"))
        elif people and any(not duty.get(d) for d in run):
            found.append(Problem(("hole", run[0]), f"{_span(run)} 連休有一天沒有人"))
    if len(members) > 1:
        found += _same_colour(ctx, duty)
        if ctx.scope == "r":
            found += _fixed(ctx, duty, directives)
            found += _counts(ctx, duty, directives)
    found += _long_runs(ctx, duty)
    return found


def shape(ctx: SolveContext, duty: Duty) -> list[Precheck]:
    """排好之後仍然存在的：班數太多太少、連值太多天、連兩個週末、不是固定值班的人。其他幾種 `quick_validate` 本來就會說。"""
    kinds = ("many", "few", "weekends", "no weekend", "run", "colour", "fixed")
    return [Precheck("warn", "manual_check", one.text) for one in (problems(ctx, duty) if any(duty.values()) else []) if one.key[0] in kinds]


def _same_colour(ctx: SolveContext, duty: Duty) -> list[Problem]:
    found = []
    for before, a, b, same, unknown in ColorRule()._pairs(ctx):
        first = before if a is None else duty.get(a.color_anchor())
        if same and first and first == duty.get(b.color_anchor()):
            why = "週色沒有設定，先當作同色" if unknown else "兩週同色"
            found.append(Problem(("colour", b.color_anchor(), first), f"{_name(ctx, first)} 連續兩個週末值班（{_on(b.color_anchor())}，{why}）"))
    return found


def _fixed(ctx: SolveContext, duty: Duty, directives: dict) -> list[Problem]:
    rule = FixedWeekdayRule()
    return [Problem(("fixed", d, m.id), f"{_on(d)} 是 {m.name or m.id} 固定值班的星期{'一二三四五'[d.weekday()]}")
            for m in ctx.members for d in ctx.days
            if duty.get(d) and duty[d] != m.id and rule._applicable(ctx, m, d, directives)]


def _counts(ctx: SolveContext, duty: Duty, directives: dict) -> list[Problem]:
    """班數、週末數。還有日子沒排時，只看太多，不看太少。"""
    found = []
    full = all(duty.get(d) for d in ctx.days)
    blocks = WeekendRangeRule._blocks(ctx)
    for m in ctx.members:
        n, most, least = sum(duty.get(d) == m.id for d in ctx.days), DutyRangeRule._max(ctx, m), ctx.params.duty_min
        if n > most:
            found.append(Problem(("many", m.id, n), f"{m.name or m.id} 這個月 {n} 班，超過 {most} 班"))
        elif full and n < least:
            found.append(Problem(("few", m.id, n), f"{m.name or m.id} 這個月 {n} 班，不到 {least} 班"))
        weekends = sum(duty.get(b.saturday) == m.id for b in blocks)
        if weekends > WeekendRangeRule.WEEKEND_MAX:
            found.append(Problem(("weekends", m.id, weekends), f"{m.name or m.id} 這個月 {weekends} 個週末，超過 {WeekendRangeRule.WEEKEND_MAX} 個"))
        elif full and not weekends and any(WeekendRangeRule.can_take(ctx, m.id, b, directives) for b in blocks):
            found.append(Problem(("no weekend", m.id), f"{m.name or m.id} 這個月沒有值到週末"))
    return found


def _long_runs(ctx: SolveContext, duty: Duty) -> list[Problem]:
    found: list[Problem] = []
    whole = {**ctx.prev_tail, **{d: who for d, who in duty.items() if who}}
    for d in ctx.days:
        who = whole.get(d)
        if not who or whole.get(d + timedelta(days=1)) == who and d != ctx.days[-1]:
            continue                                        # 只在每一串的最後一天算
        first = d
        while whole.get(first - timedelta(days=1)) == who:
            first -= timedelta(days=1)
        n = (d - first).days + 1
        if n >= LONG_RUN:
            found.append(Problem(("run", who, d, n), f"{_name(ctx, who)} 連續值班 {n} 天（{_on(first)}–{_on(d)}）"))
    return found


def _worse(old: Problem, new: Problem) -> bool:
    """13 班變 14 班是變多了；14 班變 13 班雖然還是太多，但比較好，不用提醒。"""
    return {"many": lambda: new.key[2] > old.key[2], "weekends": lambda: new.key[2] > old.key[2], "few": lambda: new.key[2] < old.key[2],
            }.get(str(new.key[0]), lambda: False)()


def _longer_run(old: list[Problem], new: Problem) -> bool:
    """連續值班：和改之前重疊的那幾串比，變長了才算；別的日子本來就有的一串不相干。"""
    _kind, who, last, n = new.key
    first = last - timedelta(days=n - 1)
    return all(n > other.key[3] for other in old
               if other.key[:2] == ("run", who) and other.key[2] >= first and other.key[2] - timedelta(days=other.key[3] - 1) <= last)


def new_problems(ctx: SolveContext, before: Duty, after: Duty) -> list[str]:
    """這次改動多出來的問題，用一般的話說。"""
    old = problems(ctx, before)
    keys = {one.key for one in old}
    out = []
    for one in problems(ctx, after):
        if one.key[0] == "run":
            if _longer_run(old, one):
                out.append(one.text)
            continue
        same = [other for other in old if other.key[:2] == one.key[:2]] if one.key[0] in ("many", "weekends", "few") else []
        if one.key not in keys and (not same or any(_worse(other, one) for other in same)):
            out.append(one.text)
    return out


def unit(ctx: SolveContext, d: date) -> tuple[date, ...]:
    """一起換的日子：週末連休整段，平日就是那一天。"""
    directives, _ = collect_directives(ctx)
    for block in ctx.blocks:
        for run in split_block_runs(block.days, {x: directives[x][0] for x in block.days if x in directives}):
            if d in run:
                return tuple(run)
    return (d,)


def same_hands(ctx: SolveContext, duty: Duty, day: date) -> tuple[date, ...]:
    """這一天和一起換的日子；連休已經拆給不同人、有幾天已經過去、或別的日子鎖定了，就只有這一天。"""
    whole = unit(ctx, day)
    cut = max(today() - timedelta(days=1), ctx.past_cutoff or date.min)
    return whole if len({duty.get(x) for x in whole}) == 1 and not any(x <= cut or x != day and x in ctx.locks for x in whole) else (day,)


class Candidate(NamedTuple):
    """這幾天改給 `person` 會怎樣。`before`、`after`：他這個月幾班。`gap`：和他最近的一班隔幾天，沒有別的班是 0。"""
    person: str
    problems: tuple[str, ...]
    before: int
    after: int
    gap: int


def people(ctx: SolveContext, before: Duty, days: tuple[date, ...]) -> list[Candidate]:
    """這幾天可以改給誰：不會多出問題的在前面，其次看點數少的、離別的班遠的。"""
    owner = {before.get(d) for d in days}
    found = []
    for m in ctx.members:
        if owner == {m.id}:
            continue
        after = {**before, **dict.fromkeys(days, m.id)}
        near = [abs((x - d).days) for x, who in {**ctx.prev_tail, **before}.items() if who == m.id and x not in days for d in days]
        points = sum(day_point(d, ctx.holidays, ctx.params) for d in ctx.days if after.get(d) == m.id)
        found.append((points, Candidate(m.id, tuple(new_problems(ctx, before, after)), sum(before.get(d) == m.id for d in ctx.days),
                                        sum(after.get(d) == m.id for d in ctx.days), min(near, default=0))))
    found.sort(key=lambda one: (len(one[1].problems), one[0], -(one[1].gap or 99)))
    return [one for _points, one in found]


def swaps(ctx: SolveContext, before: Duty, day: date, person: str = "") -> list[Swap]:
    """原本值 `day` 的人可以和誰換哪一天，換完不會多出任何問題；已經過去、鎖定的日子不換。`person`：想換成的那個人，排在最前面。"""
    owner = before.get(day)
    cut = max(today() - timedelta(days=1), ctx.past_cutoff or date.min)

    def held(d: date) -> tuple[date, ...]:
        """這個人連著值的日子；連休本來就拆給不同人、或有幾天鎖定時，只換那一天。"""
        whole = unit(ctx, d)
        return whole if len({before.get(x) for x in whole}) == 1 and not any(x in ctx.locks for x in whole) else (d,)

    mine = held(day)
    if not owner or any(d <= cut or d in ctx.locks for d in mine):
        return []

    def points(days: tuple[date, ...]) -> float:
        return sum(day_point(d, ctx.holidays, ctx.params) for d in days)

    found, seen = [], set()
    for d in ctx.days:
        other = before.get(d)
        theirs = held(d)
        if theirs in seen or not other or other == owner or other not in ctx.member_ids():
            continue
        seen.add(theirs)
        if any(x <= cut or x in ctx.locks for x in theirs):
            continue
        changes = {**dict.fromkeys(mine, other), **dict.fromkeys(theirs, owner)}
        if not new_problems(ctx, before, {**before, **changes}):
            found.append(Swap(other, theirs, changes, points(mine) == points(theirs)))
    return sorted(found, key=lambda one: (one.person != person, not one.same_points, abs((one.give[0] - day).days)))
