"""手動改班之後容易漏看的事會提醒、本來就該空著的不提醒，而且都不擋定案。"""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cmuh_common.roster.overlooked import how_sure, overlooked  # noqa: E402
from cmuh_common.roster.service import RosterService  # noqa: E402
from cmuh_common.roster.solve_day import BIOPSY, PHOTO, REST, TREATMENT  # noqa: E402
from cmuh_common.roster.storage import RosterStorage  # noqa: E402

YM = "2026-08"
MON, TUE, WED = "2026-08-03", "2026-08-04", "2026-08-05"


def _svc(tmp_path, day_slots=None, pgy=("P1", "P2", "P3"), month=None):
    st = RosterStorage(str(tmp_path))
    st.save_config({"pgy_members": [{"id": p} for p in pgy], "r_members": [], "vs_members": [], "room_capacity": 2})
    st.save_clinic_template({"template": {str(w): {"上午": [{"room": "101"}, {"room": "102"}], "下午": [{"room": "101"}]} for w in range(5)}})
    st.save_clerk_batches([{"id": "b1", "start_monday": MON, "members": ["C1", "C2"],
                            "biopsy_open": {MON: {"上午": True, "下午": True}}}])
    st.save_month(YM, dict(month or {}, day_slots=day_slots or {}))
    return RosterService(st)


def _kinds(svc):
    month = svc.storage.load_month(YM)
    return [(n.kind, n.when) for n in overlooked(svc.build_day_input(YM), month.get("day_slots") or {}, svc.clinic_closures(YM))]


FULL = {PHOTO: ["P1"], TREATMENT: ["P2"], "101": ["P3", "C1"]}


@pytest.mark.parametrize("room", [PHOTO, TREATMENT])
@pytest.mark.parametrize("gone", [True, False])
def test_a_room_emptied_by_hand_is_told_but_blocks_nothing(tmp_path, room, gone):
    cells = {k: v for k, v in FULL.items() if k != room} if gone else {**FULL, room: []}
    svc = _svc(tmp_path, {MON: {"上午": cells}})
    assert _kinds(svc) == [(f"{room}沒有排人", "8/3 上午")]
    told = [n for n in svc.quick_validate_day(YM) if getattr(n, "kind", "") == f"{room}沒有排人"]
    assert [n.level for n in told] == ["warn"]
    assert svc.validate_day_structure(YM) == []


def test_a_full_half_day_says_nothing(tmp_path):
    assert _kinds(_svc(tmp_path, {MON: {"上午": FULL}})) == []


@pytest.mark.parametrize("pgy, iso, session, cells", [
    ((), MON, "上午", {"101": ["C1"]}),                                     # 沒有 PGY 的月份
    (("P1",), MON, "上午", {PHOTO: ["P1"]}),                                # 只有一位：照光優先
    (("P1", "P2"), TUE, "上午", {PHOTO: ["P1"], "101": ["P2"]}),            # 兩位 PGY 的二早只排照光
    (("P1", "P2", "P3"), WED, "下午", {PHOTO: ["P1"], REST: ["P2", "P3"]}),  # 週三下午治療室休診
    (("P1", "P2", "P3"), MON, "上午", {REST: ["P1", "P2", "P3"]}),          # 整格沒有人上班：還沒排
])
def test_rooms_that_are_meant_to_be_empty_are_not_told(tmp_path, pgy, iso, session, cells):
    assert _kinds(_svc(tmp_path, {iso: {session: cells}}, pgy)) == []


def test_people_on_leave_are_not_counted_on(tmp_path):
    away = {"leaves": {"pgy": {"P2": [MON], "P3": [MON]}}}
    assert _kinds(_svc(tmp_path, {MON: {"上午": {PHOTO: ["P1"]}}}, month=away)) == []


def test_the_task_sheet_of_a_single_pgy_is_followed(tmp_path):
    sheet = {"pgy_solo_tasks": {"0-上午": TREATMENT}}
    assert _kinds(_svc(tmp_path, {MON: {"上午": {"101": ["P1"]}, "下午": {"101": ["P1"]}}}, ("P1",), sheet)) == [(f"{TREATMENT}沒有排人", "8/3 上午")]


def test_the_same_person_in_biopsy_all_day(tmp_path):
    day = {"上午": {**FULL, BIOPSY: ["C2"]}, "下午": {PHOTO: ["P1"], TREATMENT: ["P2"], BIOPSY: ["C2"]}}
    assert _kinds(_svc(tmp_path, {MON: day})) == [("同一天早上、下午都排切片", "8/3")]
    day["下午"][BIOPSY] = ["C1"]
    assert _kinds(_svc(tmp_path / "b", {MON: day})) == []


def test_a_day_that_became_a_holiday_afterwards(tmp_path):
    svc = _svc(tmp_path, {MON: {"上午": FULL, "下午": {REST: ["P1"]}}, TUE: {"上午": {REST: ["P1"]}}})
    svc.update_holiday_duty(lambda table: [table["r"].update({date.fromisoformat(i): "R1"}) for i in (MON, TUE)])
    assert _kinds(svc) == [("國定假日還排了人", "8/3")]


def test_a_clinic_taken_out_of_the_weekly_table(tmp_path):
    svc = _svc(tmp_path, {MON: {"上午": {**FULL, "103": ["C2"]}}})
    assert _kinds(svc) == [("門診表沒有的診還排了人", "8/3 上午")]


@pytest.mark.parametrize("pgy", [(), ("P1",), ("P1", "P2"), ("P1", "P2", "P3"), ("P1", "P2", "P3", "P4")])
def test_what_the_program_plans_itself_is_never_told(tmp_path, pgy):
    """自動排出來的班表不可以一打開就有這些提醒。"""
    svc = _svc(tmp_path, pgy=pgy, month={"leaves": {"pgy": {p: [WED] for p in pgy[:1]}}})
    made = svc.run_day_solve(YM, today=date(2026, 7, 31))
    assert overlooked(svc.build_day_input(YM), made.day_slots) == []


def test_the_line_about_how_good_it_is():
    assert "已確認沒有更好" in how_sure(["C1 跟診 8 次"])
    assert "時間到了" in how_sure(["有些關卡在時間內沒有證明「不可能更好」，這是目前找到最好的一份"])
    assert "時間到了" in how_sure(["PGY 次數平衡尚未證明最佳，保留已知最佳可行班表"])


SAT = date(2026, 8, 8)


def _saturday(tmp_path, chosen):
    st = RosterStorage(str(tmp_path))
    st.save_config({"r_members": [{"id": f"r{n}", "level": f"R{n}"} for n in (1, 2, 3)]})
    st.save_month(YM, {"r_duty": {SAT.isoformat(): {"person": "r2", "locked": False, "source": "test"}}})
    svc = RosterService(st)
    if chosen is not None:
        svc.set_biopsy_person(YM, SAT, chosen)
    return svc


def _biopsy_told(svc):
    return [c.msg for c in svc._biopsy_checks(svc.build_context("r", YM), YM) if "值班連動" in c.msg]


@pytest.mark.parametrize("chosen", ["r3", "r2", ""])
def test_a_saturday_biopsy_you_gave_to_the_other_one_is_no_mistake(tmp_path, chosen):
    svc = _saturday(tmp_path, chosen)
    assert _biopsy_told(svc) == []


def test_a_saturday_biopsy_changed_from_outside_is_still_told(tmp_path):
    svc = _saturday(tmp_path, "r3")
    month = svc.storage.load_month(YM)
    assert month["saturday_biopsy"][SAT.isoformat()]["person"] == "r3"
    del month["biopsy_override"]
    svc.storage.save_month(YM, month)
    assert len(_biopsy_told(svc)) == 1


@pytest.mark.parametrize("scope", ["r", "vs"])
def test_the_duty_result_says_whether_it_can_get_better(tmp_path, monkeypatch, scope):
    from cmuh_common.roster import solve_rvs
    st = RosterStorage(str(tmp_path))
    st.save_config({f"{scope}_members": [{"id": f"m{n}", "level": "R1"} for n in range(1, 5)]})
    svc = RosterService(st)
    ctx = svc.build_context(scope, YM, for_solve=True)
    sure = solve_rvs.solve_duty(ctx, allow_relax=solve_rvs.RELAX_ORDER)
    assert (sure.status, sure.proven) == ("ok", True)
    assert "已確認沒有更好的排法" in svc.duty_result_tables(scope, YM, sure)[0]
    real = solve_rvs._build_and_solve
    monkeypatch.setattr(solve_rvs, "_build_and_solve", lambda *a: ("FEASIBLE", real(*a)[1]))
    cut = solve_rvs.solve_duty(ctx, allow_relax=solve_rvs.RELAX_ORDER)
    assert "時間到了先停" in svc.duty_result_tables(scope, YM, cut)[0]
