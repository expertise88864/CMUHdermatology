# -*- coding: utf-8 -*-
"""手動改班多出問題時的提醒：說得對、可以復原、換了不會多出新問題。"""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common import ui_theme as theme
from cmuh_common.roster import manual_check as check
from cmuh_common.roster.service import RosterService
from cmuh_common.roster.storage import RosterStorage
from cmuh_common.roster.ui import duty as duty_ui
from cmuh_common.roster.ui.edit_notice import EditNotice

YM = "2027-03"
DAYS = [date(2027, 3, 1) + timedelta(days=n) for n in range(31)]
COLOURS = {"2027-W09": "green", "2027-W10": "pink", "2027-W11": "pink", "2027-W12": "green", "2027-W13": "pink"}


@pytest.fixture
def service(tmp_path) -> RosterService:
    storage = RosterStorage(str(tmp_path / "roster"))
    storage.save_config({"r_members": [{"id": f"R{n}", "name": name, "level": f"R{n}"} for n, name in enumerate(("甲", "乙", "丙"), 1)],
                         "vs_members": [{"id": "V1", "name": "丁"}, {"id": "V2", "name": "戊"}], "points": {"weekday": 1, "weekend": 2, "national_holiday": 1}})
    return RosterService(storage)


def _fair() -> dict[date, str]:
    """一人一天輪流；週末六日同一人。"""
    who = {d: f"R{n % 3 + 1}" for n, d in enumerate(DAYS)}
    for d in DAYS:
        if d.weekday() == 6 and d - timedelta(days=1) in who:
            who[d] = who[d - timedelta(days=1)]
    return who


def _ctx(service, **more):
    ctx = service.build_context("r", YM)
    ctx.week_colors, ctx.past_cutoff, ctx.prev_last_weekend, ctx.prev_tail = dict(COLOURS), None, None, {}
    for m in ctx.members:
        m.fixed_weekday = None
    for name, value in more.items():
        setattr(ctx, name, value)
    return ctx


def _texts(ctx, **changes) -> list[str]:
    before = _fair()
    return check.new_problems(ctx, before, {**before, **{date(2027, 3, int(day[1:])): who for day, who in changes.items()}})


def test_a_day_off_is_told(service):
    assert _texts(_ctx(service, leaves={"R1": {date(2027, 3, 3)}}), d3="R1")[0] == "甲 3/3 請假"


def test_splitting_a_weekend_is_told(service):
    other = next(who for who in ("R1", "R2", "R3") if who != _fair()[date(2027, 3, 14)])
    assert "3/13–3/14 連休拆給不同人" in _texts(_ctx(service), d14=other)


def test_too_many_and_too_few_duties_are_told_once(service):
    ctx, before = _ctx(service), _fair()
    mine = [d for d in DAYS if before[d] != "R1" and d.weekday() < 5]
    after = {**before, **dict.fromkeys(mine[:4], "R1")}
    n = sum(who == "R1" for who in after.values())
    said = check.new_problems(ctx, before, after)
    assert any(text.startswith(f"甲 這個月 {n} 班，超過") for text in said)
    assert not any("甲 這個月" in text for text in check.new_problems(ctx, after, after))
    worse = {**after, mine[4]: "R1"}
    assert any(f"甲 這個月 {n + 1} 班" in text for text in check.new_problems(ctx, after, worse))
    assert not any("甲 這個月" in text for text in check.new_problems(ctx, worse, after))              # 變好了，不用說


def test_two_weekends_of_one_colour_are_told(service):
    ctx = _ctx(service)
    before = dict.fromkeys(DAYS, "")
    before.update({date(2027, 3, 13): "R1", date(2027, 3, 14): "R1"})
    after = {**before, date(2027, 3, 20): "R1", date(2027, 3, 21): "R1"}
    assert check.new_problems(ctx, before, after) == ["甲 連續兩個週末值班（3/20，兩週同色）"]
    after = {**before, date(2027, 3, 27): "R1", date(2027, 3, 28): "R1"}
    assert check.new_problems(ctx, before, after) == []


def test_four_days_in_a_row_are_told(service):
    ctx, before = _ctx(service), dict.fromkeys(DAYS, "")
    three = {**before, **{date(2027, 3, n): "R2" for n in (1, 2, 3)}}
    assert check.new_problems(ctx, before, three) == []
    assert check.new_problems(ctx, three, {**three, date(2027, 3, 4): "R2"}) == ["乙 連續值班 4 天（3/1–3/4）"]


def test_runs_on_other_days_are_not_mixed_up(service):
    ctx, blank = _ctx(service), dict.fromkeys(DAYS, "")

    def days(*some):
        return {date(2027, 3, n): "R2" for a, b in some for n in range(a, b + 1)}

    def said(before, after):
        return [text for text in check.new_problems(ctx, {**blank, **before}, {**blank, **after}) if "連續值班" in text]
    assert said(days((1, 5)), days((1, 5), (17, 20))) == ["乙 連續值班 4 天（3/17–3/20）"]            # 月初本來就有一串，不相干
    assert said(days((1, 4), (15, 20)), days((1, 4), (15, 19))) == []                               # 六天變五天，是變好
    assert said(days((1, 4), (6, 9)), days((1, 9))) == ["乙 連續值班 9 天（3/1–3/9）"]
    assert said(days((1, 9)), days((1, 4), (6, 9))) == []


def test_a_fixed_weekday_is_told(service):
    ctx = _ctx(service)
    ctx.members[0].fixed_weekday = 2
    before = {**dict.fromkeys(DAYS, ""), date(2027, 3, 3): "R1"}
    assert check.new_problems(ctx, before, {**before, date(2027, 3, 3): "R2"}) == ["3/3 是 甲 固定值班的星期三"]


def test_every_offered_swap_really_adds_no_problem(service):
    ctx, before = _ctx(service, leaves={"R2": {date(2027, 3, 9)}}), _fair()
    offered = 0
    for day in DAYS:
        for one in check.swaps(ctx, before, day, "R2"):
            after = {**before, **one.changes}
            offered += 1
            assert check.new_problems(ctx, before, after) == []
            assert one.person != before[day] and after[day] == one.person and all(after[d] == before[day] for d in one.give)
    assert offered > 20


def test_nothing_is_offered_for_an_empty_or_past_day(service):
    ctx = _ctx(service, past_cutoff=date(2027, 3, 10))
    assert check.swaps(ctx, _fair(), date(2027, 3, 9)) == []
    assert check.swaps(ctx, {}, date(2027, 3, 20)) == []
    assert all(d > date(2027, 3, 10) for one in check.swaps(ctx, _fair(), date(2027, 3, 16)) for d in one.changes)


def _duty(service, scope="r") -> dict:
    return {iso: (cell["person"], cell["locked"]) for iso, cell in service.storage.load_month(YM)[f"{scope}_duty"].items()}


def test_several_days_are_written_together_or_not_at_all(service):
    service.set_cells("r", YM, {date(2027, 3, 2): "R1", date(2027, 3, 3): "R2"})
    service.set_lock("r", YM, date(2027, 3, 3), True)
    before = _duty(service)
    with pytest.raises(RuntimeError, match="3/3"):
        service.set_cells("r", YM, {date(2027, 3, 2): "R3", date(2027, 3, 3): "R3"}, expected={date(2027, 3, 2): "R1", date(2027, 3, 3): "R1"})
    assert _duty(service) == before == {"2027-03-02": ("R1", False), "2027-03-03": ("R2", True)}
    service.set_cells("r", YM, {date(2027, 3, 2): "R2", date(2027, 3, 3): None}, expected={date(2027, 3, 3): "R2"})
    assert _duty(service) == {"2027-03-02": ("R2", False)}
    service.set_cells("r", YM, {date(2027, 3, 3): "R2"}, locked={date(2027, 3, 3): True})
    assert _duty(service)["2027-03-03"] == ("R2", True)


@pytest.fixture
def tab(tk_root, service, monkeypatch):
    monkeypatch.setattr(duty_ui, "guard_write", lambda work, **_more: work())
    monkeypatch.setattr(check, "today", lambda: date(2027, 2, 20))
    for d, who in _fair().items():
        service.set_cell("r", YM, d, who)
    tk_root.geometry("1200x800+0+0")
    view = duty_ui.CalendarDutyTab(tk_root, service, SimpleNamespace(ym=YM))
    view.pack(fill="both", expand=True)
    tk_root.update()
    yield view
    view.destroy()


def _buttons(widget) -> dict:
    found = {str(widget.cget("text")): widget} if widget.winfo_class() in ("TButton", "Label") else {}
    for child in widget.winfo_children():
        found.update(_buttons(child))
    return found


def test_the_card_offers_undo_and_the_month_is_as_before(tab, service):
    before = _duty(service)
    sunday = date(2027, 3, 14)
    other = next(who for who in ("R1", "R2", "R3") if who != before[sunday.isoformat()][0])
    tab._set_cell_and_refresh(sunday, other, "r")
    assert isinstance(tab._notice, EditNotice) and _duty(service) != before
    third = next(who for who in ("R1", "R2", "R3") if who not in (other, before[sunday.isoformat()][0]))
    tab._set_cell_and_refresh(sunday, third, "r")                                # 同一格連點兩下，復原要回到最前面
    _buttons(tab._notice)["復原"].invoke()
    assert _duty(service) == before and tab._notice is None


def test_a_locked_day_is_compared_with_who_it_was_locked_to(tab, service):
    saturday, sunday = date(2027, 3, 13), date(2027, 3, 14)
    owner = _duty(service)[sunday.isoformat()][0]
    other = next(who for who in ("R1", "R2", "R3") if who != owner)
    name = {"R1": "甲", "R2": "乙", "R3": "丙"}[owner]
    for d in (saturday, sunday):
        service.set_lock("r", YM, d, True)
    tab._set_cell_and_refresh(sunday, other, "r")
    said = " ".join(_buttons(tab._notice)).replace("\xa0", " ")
    assert f"3/14 是鎖定：{name}" in said and "3/13–3/14 連休拆給不同人" in said
    _buttons(tab._notice)["復原"].invoke()
    assert _duty(service)[sunday.isoformat()] == (owner, True)


def test_a_locked_weekday_still_offers_swaps(tab, service):
    before = _duty(service)
    day = next(d for d in DAYS if d.weekday() < 4 and check.swaps(service.build_context("r", YM), {date.fromisoformat(i): w for i, (w, _l) in before.items()}, d))
    other = next(who for who in ("R1", "R2", "R3") if who != before[day.isoformat()][0])
    service.set_lock("r", YM, day, True)
    tab._set_cell_and_refresh(day, other, "r")
    tab._notice.show_swaps()
    assert any(text.startswith("和 ") for text in _buttons(tab._notice))


def test_a_whole_weekend_can_be_given_at_once(tab, service):
    sunday = date(2027, 3, 14)
    now = _duty(service)[sunday.isoformat()][0]
    other = next(who for who in ("R1", "R2", "R3") if who != now)
    tab._set_cell_and_refresh(sunday, other, "r")
    _buttons(tab._notice)["整個連休都給他"].invoke()
    assert {_duty(service)[f"2027-03-{n}"][0] for n in (13, 14)} == {other}


def test_choosing_a_swap_changes_both_days(tab, service):
    sunday = date(2027, 3, 14)
    before = _duty(service)
    other = next(who for who in ("R1", "R2", "R3") if who != before[sunday.isoformat()][0])
    tab._set_cell_and_refresh(sunday, other, "r")
    ctx = service.build_context("r", YM)
    wanted = check.swaps(ctx, {date.fromisoformat(iso): who for iso, (who, _l) in before.items()}, sunday, other)
    tab._notice.show_swaps()
    offered = [label for text, label in _buttons(tab._notice).items() if text.startswith("和 ")]
    assert len(offered) == min(len(wanted), 6)
    if offered:
        offered[0].event_generate("<Button-1>")
        after = _duty(service)
        assert {iso for iso in before if after[iso][0] != before[iso][0]} == {d.isoformat() for d in wanted[0].changes}


def test_days_already_worked_are_not_offered(tab, service, monkeypatch):
    monkeypatch.setattr(check, "today", lambda: date(2027, 3, 14))
    before = {date.fromisoformat(iso): who for iso, (who, _l) in _duty(service).items()}
    ctx = service.build_context("r", YM)
    offered = [one for d in before for one in check.swaps(ctx, before, d)]
    assert offered and all(min(one.changes) >= date(2027, 3, 14) for one in offered)


@pytest.mark.parametrize("filled", [True, False])
def test_the_last_day_is_compared_with_the_next_month(tk_root, service, monkeypatch, filled):
    monkeypatch.setattr(duty_ui, "guard_write", lambda work, **_more: work())
    monkeypatch.setattr(check, "today", lambda: date(2027, 6, 1))
    service.set_cell("r", "2027-07", date(2027, 7, 31), "R1")                    # 7/31 星期六、8/1 星期日
    if filled:
        service.set_cell("r", "2027-08", date(2027, 8, 1), "R1")
    view = duty_ui.CalendarDutyTab(tk_root, service, SimpleNamespace(ym="2027-07"))
    view.pack(fill="both", expand=True)
    tk_root.update()
    view._set_cell_and_refresh(date(2027, 7, 31), "R2", "r")
    said = " ".join(_buttons(view._notice)).replace("\xa0", " ") if view._notice else ""
    assert ("8/1 和上個月底是同一段連休，要同一個人：乙" in said) is filled
    view.destroy()


def test_an_ordinary_change_shows_nothing(tab, service, monkeypatch):
    monkeypatch.setattr(check, "problems", lambda *_a: [])
    tab._set_cell_and_refresh(date(2027, 3, 16), "R1", "r")
    assert tab._notice is None
    tab._set_cell_and_refresh(date(2027, 3, 16), None, "r")
    assert tab._notice is None


def test_a_failed_check_never_stops_the_change(tab, service, monkeypatch):
    def broken(*_args):
        raise ValueError
    monkeypatch.setattr(check, "new_problems", broken)
    tab._set_cell_and_refresh(date(2027, 3, 16), "R3", "r")
    assert _duty(service)["2027-03-16"][0] == "R3" and tab._notice is None
    assert theme.NEAR.ink
