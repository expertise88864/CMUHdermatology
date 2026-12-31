"""排班結果寫成表格、「盡量不動別人」重排（使用者 2026-12-28）。"""
from __future__ import annotations

import copy
import dataclasses
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common.roster import result_tables
from cmuh_common.roster.clinic_grid import month_grid
from cmuh_common.roster.day_explanation import DayCourseExplanation, WrongCount
from cmuh_common.roster.held import HELD_NEAR, moves, was_at
from cmuh_common.roster.model import ClerkBatch
from cmuh_common.roster.result_tables import Table, day_tables, duty_now, duty_tables
from cmuh_common.roster.rules import Precheck
from cmuh_common.roster.service import HeldSpec, RosterService
from cmuh_common.roster.solve_day import DaySolveInput, day_input_fingerprint, month_solve_day
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import day_tab
from cmuh_common.roster.ui import duty as duty_ui
from cmuh_common.roster.ui.result_window import ResultWindow

YM = "2027-02"


def _input(**changes) -> DaySolveInput:
    template = {str(n): {"上午": [{"room": "101"}, {"room": "102"}], "下午": [{"room": "101"}, {"room": "102"}]} for n in range(5)}
    batches = [ClerkBatch(f"B{n}", date(2027, 2, 1) + timedelta(days=14 * n), [f"C{n}{who}" for who in "abc"]) for n in range(2)]
    opened = {batch.id: {(batch.start_monday + timedelta(days=n)).isoformat(): {"上午": True} for n in (1, 3, 8, 10)} for batch in batches}
    made = DaySolveInput(ym=YM, grid=month_grid(YM, template, set()), pgy_roster=["P1", "P2", "P3"], clerk_batches=batches, biopsy_open=opened,
                         external_roster=["X1"])
    return dataclasses.replace(made, **changes)


def _places(slots) -> set:
    return {(iso, session, who, slot) for iso, halves in slots.items() for session, cells in halves.items()
            for slot, people in cells.items() for who in people}


def _moved(before, after) -> set:
    return {one[:3] for one in _places(before) ^ _places(after)}


@pytest.fixture(scope="module")
def solved():
    pytest.importorskip("ortools")
    return month_solve_day(_input(), found=lambda _made: None)[0]


def test_solving_again_near_the_present_roster_moves_nobody(solved):
    again = month_solve_day(_input(near=copy.deepcopy(solved)), found=lambda _made: None)[0]
    assert _places(again) == _places(solved)


def test_one_more_leave_moves_only_a_few_people(solved):
    day = date(2027, 2, 9)
    away = {"clerk": {"C0a": {day}}}
    near = month_solve_day(_input(leaves=copy.deepcopy(away), near=copy.deepcopy(solved)), found=lambda _made: None)[0]
    assert not any(iso == day.isoformat() and who == "C0a" and slot != "放假" for iso, _s, who, slot in _places(near))
    assert len(_moved(solved, near)) <= 12              # 整月重新排會動到幾十個


def test_near_is_part_of_what_the_result_was_made_from(solved):
    assert day_input_fingerprint(_input()) != day_input_fingerprint(_input(near=solved))
    monday = date(2027, 2, 1)
    inp = _input(near={"2027-02-01": {"上午": {"101": ["C0a"], "切片室": ["C0b"]}}})
    assert was_at(inp, monday, "上午", "C0a") == "101" and was_at(inp, monday, "上午", "C0b") == "切片室"
    assert was_at(inp, monday, "下午", "C0a") == "" and was_at(_input(), monday, "上午", "C0a") == ""


def test_moves_say_who_went_where():
    before = {"2027-02-01": {"上午": {"101": ["C1", "C2"], "照光": ["P1"]}}}
    after = {"2027-02-01": {"上午": {"101": ["C2"], "102": ["C1"], "照光": ["P1"]}, "下午": {"101": ["C1"]}}}
    assert moves(before, after) == [("2/1(一) 上午", "C1", "101", "102"), ("2/1(一) 下午", "C1", "", "101")]


def _wrong(who, problem="沒有切片", when="整個月"):
    return WrongCount(who, problem, "0 次", "1 次以上", when)


def test_people_with_the_same_trouble_share_a_row():
    told = DayCourseExplanation((), (), (), (_wrong("C1"), _wrong("C2"), _wrong("C1", "跟診太少")))
    said, tables = day_tables(told, [("2/1(一) 上午", "C1", "101", ""), ("2/1(一) 上午", "C2", "", "102")], ["1/13 上午沒有人"])
    assert said == "2 個人的跟診或切片次數不對，其他人沒有問題。和現在的班表比，動到 2 個人、1 個半天。"
    assert [table.title for table in tables] == ["要看一下", "次數不對的人", "和現在的班表不同的地方", "每個人這個月"]
    assert tables[1].rows == (("C1、C2", "沒有切片", "0 次", "1 次以上", "整個月"), ("C1", "跟診太少", "0 次", "1 次以上", "整個月"))
    assert tables[2].rows == (("2/1(一) 上午", "C1 101 → 沒有排、C2 沒有排 → 102"),)


@pytest.mark.parametrize("found, ending", [(None, "都在範圍內。"), ([], "和現在的班表一樣。")])
def test_nothing_wrong_and_nothing_moved(found, ending):
    said, tables = day_tables(DayCourseExplanation((), (), ()), found)
    assert said.endswith(ending) and [table.title for table in tables] == ["每個人這個月"]


def test_duty_preview_names_the_days_changed_by_hand():
    days = [date(2027, 2, n) for n in (1, 2, 3)]
    result = SimpleNamespace(assignments=dict(zip(days, ("R1", "R2", "R1"), strict=True)), level_used=0, level_name="", prechecks=[
        Precheck("info", "X", "只是告訴你"), Precheck("warn", "Y", "請看一下")], diagnosis=[], points_by_person={"R1": 2, "R2": 1},
        weekday_counts={"R1": 2, "R2": 1}, weekend_counts={}, duty_counts={"R1": 2, "R2": 1}, proven=None, targets={"R1": 1.5, "R2": 1.5})
    before = {days[0]: {"person": "R2", "source": "manual"}, days[1]: {"person": "R1", "source": "auto"}, days[2]: {"person": "R1", "source": "manual"}}
    said, tables = duty_tables(result, {"R1": "甲", "R2": "乙"}, before, {"R1": .5, "R2": -.5})
    assert said == "和現在的班表比，有 2 天換人。其中 1 天是手動改過、沒有鎖定的。"
    assert [table.title for table in tables] == ["要看一下", "換人的日子", "每個人這個月"]
    assert tables[0].rows == (("請看一下",),)
    assert tables[1].rows == (("2/1（一）", "乙", "甲", "手動改過的"), ("2/2（二）", "甲", "乙", ""))
    assert tables[2].rows[0] == ("甲", "2", "0", "2", "2", "1.5", "+0.5")
    assert duty_tables(result, {}, {}, {})[0] == "3 天都排好了。"
    assert duty_now({"R1": "甲"}, {"R1": {"wd": 2, "we": 1, "pt": 4}, "R9": {"wd": 1, "we": 0, "pt": 1}}, {"R1": 1}).rows == (
        ("甲", "2", "1", "3", "4", "+1.0"), ("R9", "1", "0", "1", "1", "—"))


def _texts(widget) -> list[str]:
    found = [str(widget.cget("text"))] if widget.winfo_class() in ("TButton", "Label") else []
    return [*found, *(text for child in widget.winfo_children() for text in _texts(child))]


def _press(window, text) -> None:
    label = next(one for one in _all(window) if one.winfo_class() == "Label" and str(one.cget("text")).endswith(text))
    label.event_generate("<Button-1>")
    window.update()


def _all(widget) -> list:
    return [widget, *(one for child in widget.winfo_children() for one in _all(child))]


def test_window_shows_tables_first_and_the_whole_text_on_request(tk_root):
    done = []
    long = Table("換人的日子", ("日期", "改成"), tuple((f"第 {n} 天", "甲") for n in range(20)), most=12)
    window = ResultWindow(tk_root, "排好了", "有 20 天換人。", [long], "整份文字", done.append)
    window.update()
    assert "換人的日子" in _texts(window) and "第 11 天" in _texts(window) and "第 12 天" not in _texts(window)
    _press(window, "全部顯示")
    assert "第 19 天" in _texts(window) and not any("全部顯示" in text for text in _texts(window))
    _press(window, "看完整的計算過程")
    assert window.whole.winfo_ismapped() and not window.area.winfo_ismapped() and window.whole.get("1.0", "end").strip() == "整份文字"
    _press(window, "回到表格")
    assert window.area.winfo_ismapped() and not window.whole.winfo_ismapped()
    next(one for one in _all(window) if one.winfo_class() == "TButton" and one.cget("text") == "套用").invoke()
    assert done == [window]
    window.destroy()


def test_window_without_tables_is_just_the_text(tk_root):
    window = ResultWindow(tk_root, "沒有排出來", "", (), "為什麼")
    window.update()
    assert window.whole.winfo_ismapped() and "關閉" in _texts(window) and "套用" not in _texts(window)
    window.destroy()


@pytest.fixture
def service(tmp_path) -> RosterService:
    storage = RosterStorage(str(tmp_path / "roster"))
    storage.save_config({"r_members": [{"id": f"R{n}", "name": name, "level": f"R{n}"} for n, name in enumerate("甲乙丙", 1)],
                         "vs_members": [{"id": "V1", "name": "丁"}], "pgy_members": [{"id": "P1"}, {"id": "P2"}],
                         "points": {"weekday": 1, "weekend": 2, "national_holiday": 1}})
    storage.save_clinic_template({"template": {str(n): {"上午": [{"room": "101"}], "下午": [{"room": "101"}]} for n in range(5)}})
    return RosterService(storage)


@pytest.fixture
def teaching(tk_root, service, monkeypatch):
    told = []
    monkeypatch.setattr(day_tab, "_verify_day_solver_dependency", lambda: None)
    monkeypatch.setattr(day_tab.messagebox, "showinfo", lambda _title, text, **_k: told.append(text))
    view = day_tab.DayScheduleTab(tk_root, service, SimpleNamespace(ym=YM))
    view.pack(fill="both", expand=True)
    tk_root.update()
    view.told = told
    yield view
    view.destroy()


def test_near_button_needs_a_roster_and_then_keeps_the_present_one(teaching, service, monkeypatch):
    asked = []
    monkeypatch.setattr(teaching, "_solve_day_async", lambda held=None: asked.append(held))
    teaching._near_btn.invoke() if hasattr(teaching._near_btn, "invoke") else teaching._on_near()
    assert not asked and "還沒有排過班" in teaching.told[0]
    service.set_day_slot(YM, date(2027, 2, 1), "上午", "101", ["P1"])
    teaching._on_near()
    assert asked == [HeldSpec(HELD_NEAR, ())]
    assert service.build_day_input(YM, held=asked[0]).near["2027-02-01"]["上午"]["101"] == ["P1"]
    assert not service.build_day_input(YM).near


def test_teaching_preview_and_report_use_the_window(teaching, service, monkeypatch):
    pytest.importorskip("ortools")
    service.set_day_slot(YM, date(2027, 2, 1), "上午", "101", ["P1"])
    shown = []
    monkeypatch.setattr(day_tab, "ResultWindow", lambda _parent, *what: shown.append(what) or SimpleNamespace(grab_set=lambda: None, destroy=lambda: None))
    today = date.today()
    result = service.run_day_solve(YM, today=today)
    teaching._preview_and_accept(result)
    title, said, tables, whole, accept = shown[0]
    assert title == "2 月學員排班排好了，還沒有套用" and said.endswith("「盡量不動別人」。")
    assert "【實際班表統計與公平性】" in whole and tables[-1].title == "每個人這個月"
    accept(SimpleNamespace(destroy=lambda: None))
    month = service.storage.load_month(YM)
    assert month["day_report"] == whole and month["day_slots"]
    teaching._on_report()
    assert shown[1][0] == "2 月學員排班的結果" and "和現在的班表" not in shown[1][1] and shown[1][2][-1].title == "每個人這個月"
    near = service.run_day_solve(YM, today=today, held=HeldSpec(HELD_NEAR, ()))
    teaching._preview_and_accept(near)
    assert "和現在的班表一樣。" in shown[2][1] and near.day_slots == month["day_slots"]


def test_duty_preview_and_report_use_the_window(tk_root, service, monkeypatch):
    shown = []
    monkeypatch.setattr(duty_ui, "ResultWindow", lambda _parent, *what: shown.append(what) or SimpleNamespace(grab_set=lambda: None))
    view = duty_ui.CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    try:
        service.set_cell("r", YM, date(2027, 2, 1), "R1")
        view._on_report("r")
        assert shown[0][0] == "2 月 R 排班的結果" and shown[0][1] == "排了 1 天。"
        assert shown[0][2][-1].rows[0][:5] == ("甲", "1", "0", "1", "1")
        view._show_report_text("為什麼", "沒有排出來")
        assert shown[1] == ("沒有排出來", "", (), "為什麼")
    finally:
        view.destroy()


def test_new_ledger_in_the_table_matches_the_written_report(service):
    pytest.importorskip("ortools")
    result = service.run_solve("r", YM, today=date(2027, 1, 20), allow_relax=())
    if result.status != "ok":
        pytest.skip(f"這個虛構月份排不出來：{result.status}")
    _said, tables = service.duty_result_tables("r", YM, result)
    written = service.render_report("r", YM, result)
    for row in tables[-1].rows:
        line = next(text for text in written.splitlines() if text.strip().startswith(row[0]) and len(text.split()) == 7)
        assert [*line.split()[1:5]] == [*row[1:5]] and abs(float(line.split()[6]) - float(row[6])) < .06


def test_look_at_has_no_heading():
    assert result_tables.look_at(["一句"]) == Table("要看一下", ("",), (("一句",),), most=8)
