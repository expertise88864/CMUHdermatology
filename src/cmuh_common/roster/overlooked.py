"""手動改班之後容易漏看的事：該有人的格子空著、同一人整天切片、排好之後才變成假日或拿掉的診。

全部只提醒，不擋存檔也不擋定案（使用者 2026-12-31）。本來就會空著的格子不提：
沒有 PGY 的月份、人不夠、一位 PGY 月的時段工作表、兩位 PGY 月只排照光的時段、週三下午的治療室。
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from .model import STUDENT_SESSIONS
from .notes import Note, note
from .session_leave import on_leave
from .solve_day import BIOPSY, PHOTO, REST, TREATMENT, TWO_PGY_PHOTO_ONLY, WED, pgy_solo_code, pgy_solo_task

_NOT_PROVEN = ("不可能更好", "尚未證明")


def _working(cells: Mapping[str, Any]) -> set[str]:
    return {str(p) for slot, people in cells.items() if slot != REST for p in people or ()}


def _should_be_open(inp: Any, d: date, session: str) -> tuple[str, ...]:
    """這個半天自動排班會排人的房間（照光先，人夠才有治療室）。"""
    if pgy_solo_code(inp) is not None:
        task = pgy_solo_task(inp, d, session)
        return (task,) if task else ()
    if d.weekday() == WED and session == "下午":
        return (PHOTO,)
    if len(set(inp.pgy_roster)) == 2 and (d.weekday(), session) in TWO_PGY_PHOTO_ONLY:
        return (PHOTO,)
    return (PHOTO, TREATMENT)


def _empty_rooms(inp: Any, d: date, session: str, cells: Mapping[str, Any]) -> list[Note]:
    rooms = _should_be_open(inp, d, session)
    here = [str(p) for p in inp.pgy_roster if not on_leave(inp, "pgy", p, d, session)]
    short = len(rooms) - len(here)                       # 人不夠時先顧照光，治療室空著是對的
    rooms = rooms[:len(rooms) - short] if short > 0 else rooms
    return [note(f"{d.isoformat()} {session}：{room}沒有排人", kind=f"{room}沒有排人", who=room, when=f"{d.month}/{d.day} {session}")
            for room in rooms if not cells.get(room)]


def _rooms_gone(inp: Any, d: date, session: str, cells: Mapping[str, Any], closed: Iterable[str]) -> list[Note]:
    """排好之後才從門診表拿掉的診；按「停診」的另外有提醒。"""
    known = {*(inp.grid.get(d) or {}).get(session, ()), *closed, PHOTO, TREATMENT, BIOPSY, REST}
    return [note(f"{d.isoformat()} {session}：門診表沒有 {room} 診，班表上還有 {'、'.join(map(str, people))}", kind="門診表沒有的診還排了人",
                 who=f"{room} 診", when=f"{d.month}/{d.day} {session}")
            for room, people in cells.items() if people and room not in known]


def overlooked(inp: Any, day_slots: Mapping[str, Any], closures: Mapping[str, Any] | None = None) -> list[Note]:
    out: list[Note] = []
    for iso in sorted(day_slots):
        try:
            d = date.fromisoformat(iso)
        except (ValueError, TypeError):
            continue
        day = {s: cells for s, cells in (day_slots[iso] or {}).items() if isinstance(cells, dict) and _working(cells)}
        if iso[:7] != inp.ym or not day or d.weekday() >= 5:
            continue
        if d in inp.holidays:
            who = sorted(set().union(*(_working(cells) for cells in day.values())))
            out.append(note(f"{iso} 是國定假日，班表上還有 {'、'.join(who)}", kind="國定假日還排了人", who="、".join(who), when=f"{d.month}/{d.day}"))
            continue
        for session in STUDENT_SESSIONS:
            if session in day:
                out.extend(_empty_rooms(inp, d, session, day[session]))
                out.extend(_rooms_gone(inp, d, session, day[session], ((closures or {}).get(iso) or {}).get(session) or ()))
        both = [{str(p) for p in (day.get(s) or {}).get(BIOPSY) or ()} for s in STUDENT_SESSIONS]
        out.extend(note(f"{iso} {p} 早上、下午都在切片室", kind="同一天早上、下午都排切片", who=p, when=f"{d.month}/{d.day}")
                   for p in sorted(set.intersection(*both)))
    return out


def how_sure(texts: Iterable[str]) -> str:
    """學員排班的次數是不是已經不可能更好；`texts` 是排班的紀錄和警告。"""
    if any(word in str(text) for text in texts for word in _NOT_PROVEN):
        return "時間到了先停，這是目前找到最好的一份。"
    return "跟診和切片的次數，已確認沒有更好的排法。"
