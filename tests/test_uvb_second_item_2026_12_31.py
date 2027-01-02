# -*- coding: utf-8 -*-
"""照光第二個部位也要重算劑量（使用者 2027-01-02）。

以前只有第一行照間隔重算；中間夾了別的日期、或第二個部位寫在同一行時，
第二個部位的次數和日期改成今天，劑量卻還是上次的。內容全部是編的。"""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.uvb_dose import UvbAction, update_uvb_in_text  # noqa: E402

T = date(2027, 1, 1)


def line(where, dose, count, day, rule="increase 30 mj/cm2 each time", top=900):
    return f"UVB {where}: {dose} mj/cm2 ({count}) on ({day}), {rule}, MAX: {top} mj/cm2"


def run(text, **more):
    result = update_uvb_in_text(text, today=T, **more)
    return result, (result.new_text or "").split("\n")


@pytest.mark.parametrize("day, face, trunk", [
    ("2026/12/29", 630, 670),                # 3 天：各加各的
    ("2026/12/25", 600, 640),                # 7 天：維持
    ("2026/12/20", 450, 480),                # 12 天：×0.75
    ("2026/12/14", 300, 320),                # 18 天：×0.5
    ("2026/12/05", 250, 250),                # 27 天：250
])
@pytest.mark.parametrize("between", [
    line("hand", 700, 9, "2026/12/02"), "UVB hand: see picture", "", "OMP W2 on (2026/12/20)"])
def test_a_line_between_does_not_stop_the_next_one(day, face, trunk, between):
    result, lines = run("\n".join([line("face", 600, 5, day), between, line("trunk", 640, 7, day)]))
    assert result.action == UvbAction.UPDATED
    assert lines[0].startswith(f"UVB face: {face} mj/cm2 (6) on (2027/01/01)")
    assert lines[1] == between
    assert lines[2].startswith(f"UVB trunk: {trunk} mj/cm2 (8) on (2027/01/01)")
    assert result.left_alone == []


@pytest.mark.parametrize("day, first, second", [
    ("2026/12/29", 1500, 1500), ("2026/12/25", 1500, 1500),
    ("2026/12/20", 1120, 1120), ("2026/12/12", 750, 750), ("2026/12/05", 250, 250)])
def test_second_part_of_the_same_line_at_its_limit(day, first, second):
    result, lines = run(f"UVB: 1500 mj/cm2 (136) on ({day}) / new for back 1500mj/cm2 (44) on ({day}) "
                        "add 50 each time, fixed at 1500, W2")
    assert lines == [f"UVB: {first} mj/cm2 (137) on (2027/01/01) / new for back {second}mj/cm2 (45) "
                     "on (2027/01/01) add 50 each time, fixed at 1500, W2"]
    assert not result.uncertain_other_triplets


def test_each_part_of_a_line_uses_its_own_rule():
    day = "2026/12/29"
    _result, lines = run(line("face", 600, 5, day) + f" / trunk 640mj/cm2 (7) on ({day}) add 20 each time MAX 650"
                         + f" / leg 400 mj/cm (9) on ({day}), add 50 each time, MAX 1000")
    assert "630 mj/cm2 (6)" in lines[0] and "trunk 650mj/cm2 (8)" in lines[0] and "leg 450 mj/cm (10)" in lines[0]


def test_no_rule_of_its_own_means_no_increase_but_still_less_after_a_gap():
    for day, want in (("2026/12/29", 640), ("2026/12/20", 480)):
        _result, lines = run(line("face", 600, 5, day) + f" / trunk 640mj/cm2 (7) on ({day})")
        assert f"trunk {want}mj/cm2 (8) on (2027/01/01)" in lines[0]


@pytest.mark.parametrize("second", [
    "UVB trunk: 640 mj/cm2 (7) on (2026/12/20), keep, MAX: 900 mj/cm2",
    "UVB trunk: 640 (7) on (2026/12/20), keep, MAX: 900",
    "UVB trunk: 640 mj/cm2 (7) on (2026/12/20), increase 30 each time",
    "trunk: 640 mj/cm2 (7) on (2026/12/20), increase 30 each time, MAX 900",
    "UVB trunk 640 mj/cm2 for 2 shots (7) on (2026/12/20), increase 30, MAX 900",
])
def test_other_ways_to_write_the_second_line(second):
    result, lines = run(line("face", 600, 5, "2026/12/20") + "\n" + second)
    assert lines[1] == second.replace("640", "480").replace("(7)", "(8)").replace("2026/12/20", "2027/01/01")
    assert result.left_alone == []


@pytest.mark.parametrize("day", ["2026/12/29", "2026/12/20"])
@pytest.mark.parametrize("second", [
    "UVB trunk: 640 mj/cm2 (7) on ({}), decrease 50 each time, MAX: 900",
    "UVB trunk: 640 mj/cm2 (7) on ({}), reduce dose to 300",
    "UVB trunk: 900 mj/cm2 (7) on ({}), decrease 50 each time, MAX: 900",
    "UVB trunk: 640 mj/cm2 (7) on ({}), 每次減 50, 上限 900",
    "UVB trunk: 640 mj/cm2 on {}, decrease 50 each time, MAX: 900",
    "UVB trunk: 30 mj/cm2 (7) on ({}), increase 30, MAX: 900",
])
def test_what_cannot_be_worked_out_stays_and_is_reported(day, second):
    second = second.format(day)
    result, lines = run(line("face", 600, 5, day) + "\n" + second)
    assert result.action == UvbAction.UPDATED and "(6) on (2027/01/01)" in lines[0]
    assert lines[1] == second
    assert result.left_alone == [second]
    assert not result.uncertain_other_triplets          # 已經決定不動，不可再問「要不要也改成今天」


def test_an_increase_without_a_limit_is_reported():
    second = "UVB trunk: 640 mj/cm2 (7) on (2026/12/29), increase 30 each time"
    result, lines = run(line("face", 600, 5, "2026/12/29") + "\n" + second)
    assert lines[1] == second and result.left_alone == [second]


@pytest.mark.parametrize("second", [
    "hand 550 mj/cm2 -> 600 mj/cm2 (8) (2026/12/29)",                   # 前後兩個劑量
    "hand increase 30 mj/cm2 600 mj/cm2 (8) (2026/12/29)",              # 加量寫在劑量前面
    "hand, increase 30 mj/cm2, 600 mj/cm2 (8) (2026/12/29)",
    "hand MAX 900 mj/cm2 600 mj/cm2 (8) (2026/12/29), increase 30",     # 上限寫在劑量前面
    "hand MAX 900 mj/cm2 (8) (2026/12/29), increase 30",                # 只有上限，沒有劑量
])
@pytest.mark.parametrize("join", ["\n", " / "])
def test_a_dose_that_is_not_clear_keeps_its_date_and_is_reported(second, join):
    """日期推進、劑量卻沒重算又不說，是最糟的（外審 PR #199 第 1 輪）。"""
    if join == " / " and "hand, " in second:
        pytest.skip("同一行時，前面的加量是前一個部位的")
    result, lines = run(line("face", 600, 5, "2026/12/29") + join + second)
    assert lines[-1].endswith(second) and len(result.left_alone) == 1


@pytest.mark.parametrize("second", ["hand MAX 900 mj/cm2 600 mj/cm2 (8) (2026/12/29)", "hand fixed at 1500 mj/cm2 (8) (2026/12/29)"])
def test_a_dose_that_stays_is_still_counted(second):
    result, lines = run(line("face", 600, 5, "2026/12/29") + "\n" + second)
    assert lines[1] == second.replace("(8) (2026/12/29)", "(9) (2027/01/01)") and not result.left_alone


def test_a_medicine_on_the_same_line_is_not_a_phototherapy_count():
    result, lines = run(line("face", 600, 5, "2026/12/29") + ", MTX (3) tab since (2026/12/29)")
    assert lines[0].endswith("MTX (3) tab since (2026/12/29)") and "630 mj/cm2 (6)" in lines[0]
    assert result.left_alone == [] and not result.uncertain_other_triplets


def test_over_its_own_limit_asks_first():
    text = line("face", 600, 5, "2026/12/29") + " / trunk 900mj/cm2 (7) on (2026/12/29) add 30, MAX 800"
    asked, _ = run(text)
    assert asked.action == UvbAction.CONFIRM_NEEDED and "800" in (asked.confirm_reason or "")
    _result, lines = run(text, skip_dose_sanity=True)
    assert "trunk 800mj/cm2 (8) on (2027/01/01)" in lines[0]


def test_an_old_line_of_another_day_is_left_without_a_report():
    old = line("hand", 700, 9, "2026/11/06")
    result, lines = run(line("face", 600, 5, "2026/12/29") + "\n" + old)
    assert lines[1] == old and result.left_alone == []


@pytest.mark.parametrize("text", [
    "UVB: 1500 mj/cm2 (136) on (2026/12/29), decrease 50 each time, MAX 1500",
    "UVB: 1500 mj/cm2 (136) on (2026/12/29), maintain dose, decrease 50 each time, MAX 1500",
    "UVB: 1500 mj/cm2 (136) on (2026/12/29), MAX 1500, decrease to 1200",
    "UVB: 1500 mj/cm2 (136), decrease 50 each time, MAX 1500",
])
def test_at_the_limit_with_a_decrease_order_stops(text):
    result, _ = run(text)
    assert result.action == UvbAction.PARSE_FAIL and result.new_text is None


@pytest.mark.parametrize("tail", [
    "reduced to 1500 due to mild pain, MAX 1500",       # 已經減到現在的劑量
    "fixed at 1500, decrease 50 if erythema",            # 有條件
    "fixed at 1500; MTX 6# QW taper to 3#",              # 藥
])
def test_words_about_less_that_are_not_an_order_for_today(tail):
    result, lines = run(f"UVB: 1500 mj/cm2 (136) on (2026/12/29), {tail}")
    assert result.action == UvbAction.UPDATED and "1500 mj/cm2 (137) on (2027/01/01)" in lines[0]


def test_windows_line_ends_and_leading_zeros_stay():
    text = line("face", 600, 5, "2026/12/20") + "\r\nkeep this\r\n" + line("trunk", 640, "07", "2026-12-20")
    result = update_uvb_in_text(text, today=T)
    assert result.new_text == (line("face", 450, 6, "2027/01/01") + "\r\nkeep this\r\n"
                               + line("trunk", 480, "08", "2027-01-01"))
