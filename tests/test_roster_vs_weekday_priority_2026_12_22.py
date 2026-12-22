# -*- coding: utf-8 -*-
"""[2026-12-22 使用者] 三線平日優先順序可在設定頁自訂(週一～五、每天最多兩位);
主目標加下限後不再逾時,逾時也照樣做後面各層。匿名代號、暫存資料夾。"""
import itertools
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
pytest.importorskip("ortools", reason="ortools 未安裝（自動排班引擎）")

from cmuh_common.roster import vs_preferences as vp  # noqa: E402
from cmuh_common.roster.calendar_colors import week_colors_for_year  # noqa: E402
from cmuh_common.roster.fingerprint import input_fingerprint  # noqa: E402
from cmuh_common.roster.model import Member, SolveContext  # noqa: E402
from cmuh_common.roster.report import build_report  # noqa: E402
from cmuh_common.roster.service import RosterService  # noqa: E402
from cmuh_common.roster.solve_rvs import solve_duty  # noqa: E402
from cmuh_common.roster.storage import RosterStorage, StaleRosterDataError  # noqa: E402

IDS = list("DJRSLTFU")
DEFAULT = {0: ("T", "F"), 1: ("R",), 2: ("S",), 3: ("L", "U"), 4: ()}


def _svc(tmp_path, ids=IDS, **extra):
    st = RosterStorage(str(tmp_path))
    cfg = st.load_config()
    cfg["vs_members"] = [{"id": p, "name": f"醫師{p}"} for p in ids]
    cfg.update(extra)
    st.save_config(cfg)
    return RosterService(st)


def _ctx(priority=None, **kw):
    return SolveContext("vs", 2026, 12, members=[Member(p, p) for p in IDS],
                        week_colors=week_colors_for_year(2026),
                        weekday_priority=priority, **kw).prepare()


# ── 設定值 ────────────────────────────────────────────────────────────────
def test_defaults_are_todays_order():
    assert vp.priority_from_config({}) == DEFAULT


def test_a_day_can_be_left_unassigned_and_missing_days_use_the_default():
    order = vp.priority_from_config({vp.CONFIG_KEY: {"0": [], "4": ["D", "J"]}})
    assert order == DEFAULT | {0: (), 4: ("D", "J")}


@pytest.mark.parametrize("raw", [
    [], {"5": ["T"]}, {"0": "TF"}, {"0": ["T", "T"]}, {"0": ["T", "F", "R"]}, {"0": [""]}])
def test_broken_value_falls_back_to_the_default_and_says_so(tmp_path, raw):
    order, error = vp.read_priority({vp.CONFIG_KEY: raw})
    assert order == DEFAULT and error
    svc = _svc(tmp_path, **{vp.CONFIG_KEY: raw})
    assert svc.build_context("vs", "2026-12").weekday_priority == DEFAULT
    svc.set_vs_weekday_priority(DEFAULT, baseline=DEFAULT)       # 按儲存就修好
    assert vp.read_priority(svc.storage.load_config())[1] == ""


# ── 排班 ──────────────────────────────────────────────────────────────────
def test_the_chosen_order_drives_the_schedule():
    order = {0: ("D", "J"), 1: (), 2: ("U",), 3: (), 4: ("S", "R")}
    leaves = {"D": {date(2026, 12, 7)}}
    ctx = _ctx(order, leaves=leaves)
    res = solve_duty(ctx)
    assert res.status == "ok"
    a = res.assignments
    assert a[date(2026, 12, 7)] == "J"                           # D 請假 → 第二優先
    for wd, who in order.items():
        days = [d for d in ctx.days if d.weekday() == wd]
        if who:
            base = solve_duty(_ctx({}, leaves=leaves)).assignments
            assert (sum(a[d] in who for d in days)
                    > sum(base[d] in who for d in days)), wd
    monday = next(d for d in ctx.days if d.weekday() == 0 and a[d] in "DJ")
    assert res.reasons[monday] == "平日優先"
    text = build_report(ctx, res, "VS")
    assert "平日優先 週一（D＞J）" in text and "平日優先 週五（S＞R）" in text
    assert "平日優先 週二" not in text


def test_points_stay_as_good_whatever_the_order():
    def dev(res):
        return round(sum(abs(res.points_by_person[p] - res.targets[p]) for p in IDS), 6)
    assert dev(solve_duty(_ctx({}))) == dev(solve_duty(_ctx({0: ("D",), 4: ("D", "J")})))


def test_changing_the_order_expires_an_old_preview():
    a, b = _ctx(DEFAULT), _ctx(DEFAULT | {4: ("D",)})
    assert input_fingerprint(a) != input_fingerprint(b)


def test_people_off_the_list_and_holidays_are_ignored():
    ctx = _ctx({4: ("X", "D")}, holidays={date(2026, 12, 25)})
    assert vp.weekday_order(ctx, date(2026, 12, 18)) == ("D",)
    assert vp.weekday_order(ctx, date(2026, 12, 25)) == ()


# ── 求解速度與逾時 ────────────────────────────────────────────────────────
def test_point_floor_is_the_true_minimum():
    ledgers = [{}, {"A": -1.3, "B": 0.44, "C": 0.2}, {"A": 9.0}, {"A": 2.5, "B": 2.5}]
    for ledger in ledgers:
        ctx = SolveContext("vs", 2027, 2, members=[Member(p, p) for p in "ABC"],
                           ledger=ledger).prepare()
        total = ctx.total_points()
        targets = [round(100 * (total / 3 - ledger.get(p, 0.0))) for p in "ABC"]
        best = min(sum(abs(100 * k - t) for k, t in zip(ks, targets, strict=True))
                   for ks in itertools.product(range(total + 1), repeat=3)
                   if sum(ks) == total)
        assert vp.point_floor(ctx) == best


def test_point_floor_holds_when_the_past_is_fixed():
    cut = date(2026, 12, 10)
    past = {date(2026, 12, n): "D" for n in range(1, 9)}         # 9、10 號空著
    ctx = _ctx(None, past_cutoff=cut, past_duty=past)
    res = solve_duty(ctx)
    assert res.status == "ok"
    dev = sum(abs(res.points_by_person[p] - res.targets[p]) for p in IDS)
    assert dev * 100 >= vp.point_floor(ctx) - len(IDS)


def test_a_timed_out_main_goal_still_gets_the_later_steps(monkeypatch):
    """以前主目標逾時就整段跳過 → 週末平均與平日優先都沒做。"""
    from ortools.sat.python import cp_model
    real = cp_model.CpSolver.Solve
    calls = []

    def solve(self, model, *a):
        status = real(self, model, *a)
        calls.append(status)
        return cp_model.FEASIBLE if len(calls) == 1 else status
    plain = solve_duty(_ctx(DEFAULT))
    monkeypatch.setattr(cp_model.CpSolver, "Solve", solve)
    res = solve_duty(_ctx(DEFAULT))
    assert len(calls) > 1 and res.status == "ok"
    assert res.reasons and "平日優先" in res.reasons.values()

    def dev(r):
        return sum(abs(r.points_by_person[p] - r.targets[p]) for p in IDS)
    assert dev(res) <= dev(plain) + 1e-9


# ── 儲存、改代號 ──────────────────────────────────────────────────────────
def test_save_only_touches_the_days_that_changed(tmp_path):
    svc = _svc(tmp_path)
    svc.set_vs_weekday_priority(DEFAULT | {4: ("D",)}, baseline=DEFAULT)   # 他機先存週五
    svc.set_vs_weekday_priority(DEFAULT | {0: ("J",)}, baseline=DEFAULT)
    assert svc.build_context("vs", "2026-12").weekday_priority == (
        DEFAULT | {0: ("J",), 4: ("D",)})
    with pytest.raises(StaleRosterDataError):
        svc.set_vs_weekday_priority(DEFAULT | {0: ("S",)}, baseline=DEFAULT)
    with pytest.raises(ValueError, match="不在三線名單"):
        svc.set_vs_weekday_priority(DEFAULT | {1: ("X",)}, baseline=DEFAULT)
    assert svc.build_context("r", "2026-12").weekday_priority is None


def test_renaming_a_doctor_keeps_the_priority(tmp_path):
    svc = _svc(tmp_path)
    svc.rename_member("vs", "T", "T2")
    assert vp.priority_from_config(svc.storage.load_config())[0] == ("T2", "F")


def test_a_reused_default_code_does_not_inherit_the_priority(tmp_path):
    svc = _svc(tmp_path, ids=list("DJRSLT"))                      # 名單上沒有 F
    svc.rename_member("vs", "D", "F")
    assert vp.priority_from_config(svc.storage.load_config())[0] == ("T",)


# ── 設定頁 ────────────────────────────────────────────────────────────────
def _panel(tk_root, svc):
    from cmuh_common.roster.ui.settings import SettingsTab
    tab = SettingsTab(tk_root, svc)
    return tab, tab._vs_weekday


def _pick(panel, wd, rank, label):
    panel.boxes[wd, rank].set(label)
    panel._edited()


def test_settings_page_shows_defaults_and_saves(tk_root, tmp_path):
    svc = _svc(tmp_path)
    tab, panel = _panel(tk_root, svc)
    assert panel.boxes[0, 0].get() == "T 醫師T" and panel.boxes[0, 1].get() == "F 醫師F"
    assert panel.boxes[4, 0].get() == "（不指定）"
    _pick(panel, 4, 1, "D 醫師D")                                 # 只選第二 → 當第一
    _pick(panel, 0, 0, "（不指定）")
    panel.save()
    order = vp.priority_from_config(svc.storage.load_config())
    assert order[4] == ("D",) and order[0] == ("F",)
    assert panel.boxes[4, 0].get() == "D 醫師D" and not panel.dirty()
    panel.defaults()
    panel.save()
    assert vp.priority_from_config(svc.storage.load_config()) == DEFAULT
    tab.destroy()


def test_the_same_doctor_twice_is_refused(tk_root, tmp_path, monkeypatch):
    from cmuh_common.roster.ui import vs_weekday_settings as ui
    shown = []
    monkeypatch.setattr(ui.messagebox, "showwarning", lambda *a, **k: shown.append(a))
    svc = _svc(tmp_path)
    tab, panel = _panel(tk_root, svc)
    _pick(panel, 0, 1, "T 醫師T")
    panel.save()
    assert shown and vp.CONFIG_KEY not in svc.storage.load_config()
    tab.destroy()


def test_unsaved_choice_survives_a_refresh_and_new_doctors_appear(tk_root, tmp_path):
    svc = _svc(tmp_path)
    tab, panel = _panel(tk_root, svc)
    _pick(panel, 4, 0, "D 醫師D")
    svc.update_config(lambda c: c["vs_members"].append({"id": "N", "name": "新人"}))
    tab.on_shown()
    assert panel.boxes[4, 0].get() == "D 醫師D" and panel.dirty()
    assert "N 新人" in panel.boxes[4, 0]["values"]
    tab.destroy()


def test_a_doctor_who_left_is_marked(tk_root, tmp_path):
    tab, panel = _panel(tk_root, _svc(tmp_path, ids=list("DJRSLT")))
    assert panel.boxes[0, 1].get() == "F（不在名單）" and not panel.dirty()
    tab.destroy()
