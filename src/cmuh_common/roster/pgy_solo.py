# -*- coding: utf-8 -*-
"""[2026-12-03 使用者] 一位 PGY 月的時段工作表:排完之後的最後一道核對。

日填充器已經照表排(見 `solve_day.pgy_solo_code`),但之後的課程調整
(Clerk 每日分散、家醫/外訓配置、診間平衡)會把 PGY 的跟診座位讓出來、
改成放假。這裡把結果拉回使用者的設定:

* 有勾的時段 → 這位 PGY 一定在勾的那一格(照光或治療室)。
* 沒勾的時段 → 他若被改成放假,而照光(其次治療室)還空著,就去做那一項;
  跟診不在這裡增加,每週跟診上限因此不會被這一步推高。
* 請假、鎖定、人員固定的時段一律不動。
"""
from __future__ import annotations

from datetime import date

from .held import is_held
from .model import STUDENT_SESSIONS
from .session_leave import on_leave
from .solve_day import PHOTO, REST, TREATMENT, WED, pgy_solo_code, pgy_solo_task


def _drop(cells: dict, person: str) -> None:
    for room in list(cells):
        if person in (cells[room] or []):
            cells[room] = [q for q in cells[room] if q != person]
            if not cells[room]:
                del cells[room]


def enforce_pgy_solo(inp, slots: dict, warnings: list) -> None:
    person = pgy_solo_code(inp)
    if person is None:
        return
    for d in sorted(inp.grid):
        iso = d.isoformat()
        if iso[:7] != inp.ym or d.weekday() >= 5:
            continue
        for s in STUDENT_SESSIONS:
            cells = (slots.get(iso) or {}).get(s)
            if (not isinstance(cells, dict) or s in (inp.locked.get(iso) or {})
                    or is_held(inp, iso, s, person)
                    or on_leave(inp, "pgy", person, d, s)):
                continue
            task = pgy_solo_task(inp, d, s)
            where = [r for r, ps in cells.items() if person in (ps or [])]
            if task is not None:
                if where == [task]:
                    continue
                if any(q != person for q in cells.get(task) or []):
                    warnings.append(f"{d.month}/{d.day} {s} PGY 時段工作表要 {person} "
                                    f"{task}，但那一格已有其他人")
                    continue
                _drop(cells, person)
                cells[task] = [person]
                continue
            if any(r != REST for r in where):
                continue                        # 已經在工作(跟診/照光/治療室)
            wed_pm = d.weekday() == WED and s == "下午"
            target = (PHOTO if not cells.get(PHOTO) else
                      TREATMENT if not wed_pm and not cells.get(TREATMENT) else None)
            if target is None:
                continue
            _drop(cells, person)
            cells[target] = [person]


def solo_session_locked(inp, d: date, s: str, t: str, person: str) -> bool:
    """跨上下午搬動跟診時:一位 PGY 月只允許在兩個【都沒勾】的時段之間搬。"""
    if pgy_solo_code(inp) != person:
        return False
    return pgy_solo_task(inp, d, s) is not None or pgy_solo_task(inp, d, t) is not None


SOLO_TASK_KEYS = tuple(f"{wd}-{s}" for wd in range(5) for s in STUDENT_SESSIONS)


def parse_pgy_solo_tasks(raw) -> "dict | None":
    """月檔的 `pgy_solo_tasks` → {"週幾-時段": 照光|治療室};沒設定 → None。

    寬鬆讀取:不認得的鍵/值略過,週三下午的治療室(休診)略過。"""
    if not isinstance(raw, dict):
        return None
    out = {}
    for key, task in raw.items():
        if key not in SOLO_TASK_KEYS or task not in (PHOTO, TREATMENT):
            continue
        if task == TREATMENT and key == f"{WED}-下午":
            continue
        out[key] = task
    return out
