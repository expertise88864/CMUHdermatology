# -*- coding: utf-8 -*-
"""[2026-12-03 使用者] 只有一位 PGY 的月份:星期一～五 × 上午/下午的時段工作表
(勾照光/治療室 = 那個時段的工作;沒勾 = 先跟診,每週上限照舊,沒診可跟才照光、
治療室;請假一定不排)。沒有 PGY 的月份照光/治療室留空、只提示一次。匿名代號。"""
from collections import Counter
from datetime import date

import pytest

from cmuh_common.roster.pgy_solo import enforce_pgy_solo, parse_pgy_solo_tasks
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.solve_day import (
    PHOTO, REST, TREATMENT, DaySolveInput, day_input_fingerprint, is_follow_slot,
    month_solve_day,
)
from cmuh_common.roster.storage import RosterStorage

DAYS = [date(2027, 1, n) for n in range(4, 30) if date(2027, 1, n).weekday() < 5]
TASKS = {"0-上午": PHOTO, "1-下午": TREATMENT, "3-上午": PHOTO}
LEAVE = date(2027, 1, 7)


def _grid():
    return {d: {"上午": ["101", "102"], "下午": [] if d.weekday() == 2 else ["101"]}
            for d in DAYS}


def _solo(tasks=TASKS, roster=("P1",)):
    inp = DaySolveInput("2027-01", _grid(), list(roster))
    inp.pgy_solo_tasks = dict(tasks) if tasks is not None else None
    inp.leaves = {"pgy": {"P1": {LEAVE}}}
    return inp


def _where(slots, d, s, p="P1"):
    return [r for r, ps in slots[d.isoformat()][s].items() if p in ps]


def test_checked_slots_unchecked_follow_and_leave():
    slots, _log, warnings = month_solve_day(_solo())
    weekly = Counter()
    for d in DAYS:
        for s in ("上午", "下午"):
            where = _where(slots, d, s)
            weekly[d.isocalendar()[:2]] += sum(is_follow_slot(r) for r in where)
            if d == LEAVE:
                assert where == []                                   # 請假一定不排
                continue
            task = TASKS.get(f"{d.weekday()}-{s}")
            if task:
                assert where == [task]                               # 勾的就是那一項
            else:
                assert len(where) == 1 and where[0] != REST          # 沒勾:跟診或照光/治療室
    # 每週跟診上限照舊,而且沒勾的時段有診可跟 → 每週都跟滿上限(落在哪幾格由課程分配決定)
    assert set(weekly.values()) == {2}
    # 沒勾的時段照光可以空著,不再逐格示警
    assert not any("無 PGY 可排" in w for w in warnings)


def test_template_is_ignored_unless_exactly_one_pgy():
    slots, _log, _w = month_solve_day(_solo(roster=("P1", "P2")))
    d = date(2027, 1, 5)                                             # 週二下午勾了治療室
    assert slots[d.isoformat()]["下午"].get(PHOTO)                   # 一般排法:照光照排
    inp = _solo(tasks=None)
    slots, _log, _w = month_solve_day(inp)
    assert all(slots[d.isoformat()][s].get(PHOTO) == ["P1"]
               for d in DAYS if d != LEAVE for s in ("上午", "下午"))  # 沒設定 = 原行為


def test_month_without_pgy_warns_once():
    slots, _log, warnings = month_solve_day(DaySolveInput("2027-02", _grid(), []))
    assert warnings.count("本月沒有 PGY：照光、治療室留空") == 1
    assert not any("無 PGY 可排" in w for w in warnings)
    assert not any(c.get(PHOTO) or c.get(TREATMENT)
                   for ss in slots.values() for c in ss.values())


def test_final_pass_restores_the_settings():
    inp = _solo()
    mon, tue = date(2027, 1, 11), date(2027, 1, 12)
    slots = {mon.isoformat(): {"上午": {"101": ["P1"]}, "下午": {REST: ["P1"]}},
             tue.isoformat(): {"上午": {REST: ["P1"]}, "下午": {"101": ["P1"]}}}
    enforce_pgy_solo(inp, slots, [])
    assert slots[mon.isoformat()]["上午"] == {PHOTO: ["P1"]}        # 勾照光 → 拉回照光
    assert slots[mon.isoformat()]["下午"] == {PHOTO: ["P1"]}        # 沒勾又放假 → 照光
    assert slots[tue.isoformat()]["下午"] == {TREATMENT: ["P1"]}    # 勾治療室


def test_parse_is_lenient():
    assert parse_pgy_solo_tasks(None) is None
    assert parse_pgy_solo_tasks({}) == {}
    assert parse_pgy_solo_tasks({"2-下午": TREATMENT, "5-上午": PHOTO,
                                 "0-上午": "切片室", "1-上午": PHOTO}) == {"1-上午": PHOTO}


def test_service_saves_and_feeds_the_solver(tmp_path):
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"pgy_members": [{"id": "P1"}], "r_members": [], "vs_members": []})
    service = RosterService(storage)
    before = day_input_fingerprint(service.build_day_input("2027-01"))
    service.set_pgy_solo_tasks("2027-01", TASKS, baseline=None)
    inp = service.build_day_input("2027-01")
    assert inp.pgy_solo_tasks == TASKS and day_input_fingerprint(inp) != before
    # 別台同時改了另一格 → 合併;同一格改成不一樣 → 拒絕
    service.set_pgy_solo_tasks("2027-01", {**TASKS, "4-下午": PHOTO}, baseline=TASKS)
    service.set_pgy_solo_tasks("2027-01", {**TASKS, "2-上午": TREATMENT}, baseline=TASKS)
    both = {**TASKS, "4-下午": PHOTO, "2-上午": TREATMENT}
    assert service.build_day_input("2027-01").pgy_solo_tasks == both
    with pytest.raises(ValueError, match="其他電腦"):
        service.set_pgy_solo_tasks("2027-01", {**TASKS, "4-下午": TREATMENT}, baseline=TASKS)
    with pytest.raises(ValueError, match="其他電腦"):
        service.set_pgy_solo_tasks("2027-01", None, baseline=TASKS)  # 停用也看基準
    with pytest.raises(ValueError, match="格式"):
        service.set_pgy_solo_tasks("2027-01", {"2-下午": TREATMENT}, baseline=both)
    service.set_pgy_solo_tasks("2027-01", None, baseline=both)       # 停用
    assert service.build_day_input("2027-01").pgy_solo_tasks is None


def test_a_stale_save_does_not_reenable_a_disabled_table(tmp_path):
    """[外審 R1] 兩個視窗都開著啟用的表:一個停用,另一個沒改就存 → 不可以默默再啟用。"""
    storage = RosterStorage(str(tmp_path))
    storage.save_config({"pgy_members": [{"id": "P1"}], "r_members": [], "vs_members": []})
    service = RosterService(storage)
    service.set_pgy_solo_tasks("2027-01", TASKS, baseline=None)
    service.set_pgy_solo_tasks("2027-01", None, baseline=TASKS)
    with pytest.raises(ValueError, match="其他電腦"):
        service.set_pgy_solo_tasks("2027-01", TASKS, baseline=TASKS)
    assert service.build_day_input("2027-01").pgy_solo_tasks is None


def test_unticked_fallback_duty_is_reallocated_with_follow():
    """[外審 R1] 沒勾時段初排的照光只是暫排:課程分配時跟放假一樣拿出來重排,
    讓出座位後他還能去別的時段跟診;勾了的照光不動。"""
    from cmuh_common.roster.follow_priority import prepare_priority
    inp = _solo()
    mon, wed = date(2027, 1, 11), date(2027, 1, 13)
    slots = {mon.isoformat(): {"上午": {PHOTO: ["P1"]}, "下午": {"101": ["P1"]}},
             wed.isoformat(): {"上午": {PHOTO: ["P1"]}, "下午": {PHOTO: ["P1"]}}}
    prepare_priority(inp, slots)
    assert slots[mon.isoformat()]["上午"] == {PHOTO: ["P1"]}        # 週一上午勾照光
    assert slots[wed.isoformat()]["上午"] == {}                     # 沒勾 → 可重排
    assert slots[wed.isoformat()]["下午"] == {}


def test_the_dialog_saves_to_the_month_it_opened():
    import inspect
    from cmuh_common.roster.ui import day_tab
    src = inspect.getsource(day_tab.DayScheduleTab._edit_solo_tasks)
    assert "set_pgy_solo_tasks(ym," in src and "self.app.ym, tasks" not in src
