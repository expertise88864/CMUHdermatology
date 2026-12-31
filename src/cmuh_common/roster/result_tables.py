"""排班結果寫成幾張表格：和現在不同的地方、次數不對的人、每個人這個月。只整理資料，不碰畫面。"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from typing import Any, NamedTuple

from cmuh_common.roster.day_explanation import DayCourseExplanation
from cmuh_common.roster.model import day_point, is_weekend

WEEKDAYS = "一二三四五六日"


class Table(NamedTuple):
    """`right`：靠右的欄（數字）。`most`：先列幾列，其他的按一下再展開。"""
    title: str
    heads: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    right: tuple[int, ...] = ()
    most: int = 99


def _together(rows: Sequence[tuple[str, ...]]) -> tuple[tuple[str, ...], ...]:
    """後面幾欄都一樣的人寫在同一列。"""
    same: dict[tuple[str, ...], list[str]] = {}
    for who, *rest in rows:
        same.setdefault(tuple(rest), []).append(who)
    return tuple(("、".join(dict.fromkeys(people)), *rest) for rest, people in same.items())


def look_at(lines: Sequence[str]) -> Table:
    return Table("要看一下", ("",), tuple((line,) for line in lines), most=8)


def day_moves(moves: Sequence[tuple[str, str, str, str]]) -> Table:
    """同一個半天的寫在一列。"""
    halves: dict[str, list[str]] = {}
    for label, who, was, now in moves:
        halves.setdefault(label, []).append(f"{who} {was or '沒有排'} → {now or '沒有排'}")
    return Table("和現在的班表不同的地方", ("時間", "誰從哪裡換到哪裡"), tuple((label, "、".join(some)) for label, some in halves.items()), most=8)


def day_tables(told: DayCourseExplanation, moves: Sequence[tuple[str, str, str, str]] | None, warnings: Sequence[str] = ()) -> tuple[str, list[Table]]:
    """學員排班：（一句話的結論, 表格）。`warnings`：其他要看一下的，一則一句。"""
    wrong = _together([(one.who, one.problem, one.now, one.should, one.when) for one in told.wrong])
    people = len({one.who for one in told.wrong})
    said = f"{people} 個人的跟診或切片次數不對，其他人沒有問題。" if people else "每個人的跟診和切片次數都在範圍內。"
    if moves is not None:
        said += (f"和現在的班表比，動到 {len({who for _, who, _, _ in moves})} 個人、{len({label for label, *_ in moves})} 個半天。" if moves
                 else "和現在的班表一樣。")
    tables = [look_at(warnings)] if warnings else []
    if wrong:
        tables.append(Table("次數不對的人", ("人員", "問題", "現在", "應該", "什麼時候"), wrong))
    if moves:
        tables.append(day_moves(moves))
    rows = [(row.code, str(row.photo), str(row.treatment), str(row.follow), f"每週 {row.weekly_band[1]}", "—", str(row.total), f"{float(row.difference):+.1f}")
            for row in told.pgy]
    rows += [(row.code, "—", "—", str(row.follow), str(row.target), str(row.biopsy), str(row.follow + row.biopsy), "—") for row in told.training]
    tables.append(Table("每個人這個月", ("人員", "照光", "治療室", "跟診", "跟診目標", "切片", "合計", "和平均差"), tuple(rows), right=tuple(range(1, 8))))
    return said, tables


def tally(people: Mapping[date, str], holidays: Collection[date], params: Any) -> dict[str, dict[str, int]]:
    """每個人平日（wd）、假日（we）幾班和幾點（pt）。平日的國定假日算假日班。"""
    counts: dict[str, dict[str, int]] = {}
    for d, who in people.items():
        one = counts.setdefault(who, {"wd": 0, "we": 0, "pt": 0})
        one["we" if is_weekend(d) or d in holidays else "wd"] += 1
        one["pt"] += day_point(d, set(holidays), params)
    return counts


def duty_now(names: Mapping[str, str], tally: Mapping[str, Mapping[str, int]], ledger: Mapping[str, float]) -> Table:
    """值班：現在的班表每個人幾班、幾點。"""
    return Table("每個人這個月", ("人員", "平日", "假日", "總班數", "點數", "累計差"), tuple(
        (names.get(who, who), str(n["wd"]), str(n["we"]), str(n["wd"] + n["we"]), str(n["pt"]), f"{float(ledger[who]):+.1f}" if who in ledger else "—")
        for who, n in tally.items()), right=tuple(range(1, 6)))


def duty_tables(result: Any, names: Mapping[str, str], before: Mapping[date, Mapping[str, Any]], balances: Mapping[str, float],
                was: Mapping[str, Mapping[str, int]] | None = None) -> tuple[str, list[Table]]:
    """值班：`before` 是現在的格子（person、source），`balances` 是排完之後的累計差。`was`：現在每個人幾班；和排完不同的寫「5 → 6」。"""
    def name(who: Any) -> str:
        return names.get(str(who), str(who)) if who else "沒有人"

    rows, by_hand = [], 0
    for d, who in sorted(result.assignments.items()):
        cell = before.get(d) or {}
        if before and cell.get("person") != who:
            hand = bool(cell.get("person")) and cell.get("source") not in ("auto", None)
            by_hand += hand
            rows.append((f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）", name(cell.get("person")), name(who), "手動改過的" if hand else ""))
    said = f"{len(result.assignments)} 天都排好了。" if not before else f"和現在的班表比，有 {len(rows)} 天換人。" if rows else "和現在的班表一樣。"
    if by_hand:
        said += f"其中 {by_hand} 天是手動改過、沒有鎖定的。"
    if result.level_used:
        said += f"規則排不滿，放寬到「{result.level_name}」。"
    if result.proven is not None:
        said += "照現在的規則，已確認沒有更好的排法。" if result.proven else "時間到了先停，這是目前找到最好的一份。"
    was = was or {}

    def turned(who: str, key: str, now: int) -> str:
        old = was.get(who, {}).get(key, 0)
        return str(now) if not was or old == now else f"{old} → {now}"

    if rows and was:
        more = [(who, result.duty_counts.get(who, 0) - was.get(who, {}).get("wd", 0) - was.get(who, {}).get("we", 0)) for who in {**was, **result.points_by_person}]
        if any(n for _who, n in more):
            said += "、".join(f"{name(who)}{'多' if n > 0 else '少'} {abs(n)} 班" for who, n in sorted(more, key=lambda one: -one[1]) if n) + "。"
        elif all(was.get(who, {}).get("pt", 0) == points for who, points in result.points_by_person.items()):
            said += "每個人的班數和點數都不變。"
    look = [check.msg for check in result.prechecks if check.severity in ("stop", "error", "warn")] + list(result.diagnosis)
    tables = [look_at(look)] if look else []
    if rows:
        tables.append(Table("換人的日子", ("日期", "現在", "改成", ""), tuple(rows), most=12))
    tables.append(Table("每個人這個月", ("人員", "平日", "假日", "總班數", "點數", "目標", "累計差"), tuple(
        (name(who), turned(who, "wd", result.weekday_counts.get(who, 0)), turned(who, "we", result.weekend_counts.get(who, 0)),
         str(result.duty_counts.get(who, 0)), turned(who, "pt", points),
         f"{result.targets.get(who, 0):.1f}", f"{balances.get(who, 0):+.1f}") for who, points in result.points_by_person.items()), right=tuple(range(1, 7))))
    return said, tables
