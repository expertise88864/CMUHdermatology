"""「increase 50 each time, maintain dose」沒寫 MAX（使用者 2026-12-23 實機）：維持劑量不會加量，不必有上限。"""
from datetime import date, timedelta

import pytest

from cmuh_common.uvb_dose import UvbAction, update_uvb_in_text

TODAY = date(2026, 12, 26)


def _line(tail, days=3, dose=1200):
    return f"已打折 局部 UVB : {dose} mj/cm2 (39) on ({TODAY - timedelta(days=days):%Y/%m/%d}), {tail}"


@pytest.mark.parametrize("days, expected", [(2, 1200), (3, 1200), (7, 1200), (8, 900), (14, 900), (15, 600), (22, 250)])
def test_it_never_goes_up_but_still_comes_down(days, expected):
    text = _line("increase 50  each time,  maintain dose", days) + "\nsynthetic medication history -> 4# w7 on  (2026/12/2)"
    result = update_uvb_in_text(text, today=TODAY)
    assert result.action == UvbAction.UPDATED and (result.new_dose, result.new_count) == (expected, 40)
    assert result.new_text == text.replace("1200", str(expected)).replace("(39)", "(40)").replace(
        f"{TODAY - timedelta(days=days):%Y/%m/%d}", "2026/12/26")


@pytest.mark.parametrize("days", [0, 1])
def test_the_same_or_next_day_is_still_stopped(days):
    result = update_uvb_in_text(_line("increase 50 each time, maintain dose", days), today=TODAY)
    assert result.action == UvbAction.TOO_CLOSE and result.new_text is None


@pytest.mark.parametrize("tail", ["maintain dose", "maintain the dose, W2", "increase 50 mj/cm2 if no erythema, maintain dose.",
                                  "add 50, maintain dose, sun-screen usage"])
def test_other_plain_ways_to_write_it(tail):
    result = update_uvb_in_text(_line(tail), today=TODAY)
    assert result.action == UvbAction.UPDATED and result.new_dose == 1200 and result.new_text.endswith(tail)


@pytest.mark.parametrize("tail", [
    "increase 50 each time to 1500 then maintain dose",       # 還要往上加
    "increase 50 each time, up to 1500, maintain dose",
    "increase 50 each time, maintain dose if erythema",       # 有條件
    "increase 50 each time, if erythema maintain dose",
    "increase 50 each time, maintain dose, if itch",
    "increase 50 each time, maintain dose after 1500",
    "decrease 50 each time, maintain dose",                   # 要減量
    "maintain dose, decrease 50 each time",                   # 後面又要減量（使用者定案 2026-12-24）
    "increase 50 each time, maintain dose, then reduce 100",
    "maintain dose, 每次減 50",
    "maintain dose, 減 50",
    "maintain dose, 調降 50",
    "maintain dose, 調降劑量",
    "increase 50 each time, do not maintain dose",
    "increase 50 each time, maintain dose for 2 weeks",
    "increase 50 each time",                                  # 沒寫維持，也沒寫上限
])
def test_anything_less_plain_is_left_to_the_physician(tail):
    result = update_uvb_in_text(_line(tail), today=TODAY)
    assert result.action == UvbAction.PARSE_FAIL and result.new_text is None


def test_a_written_limit_still_wins():
    result = update_uvb_in_text(_line("maintain dose, MAX: 1000", dose=900), today=TODAY)
    assert result.action == UvbAction.UPDATED and result.new_dose == 900 and result.parsed.max_dose == 1000


def test_the_limit_of_another_line_is_not_borrowed():
    text = _line("increase 50 each time, maintain dose") + "\nExcimer light: 700 mj/cm2 (5) on (2026/12/23), add 50 each time, MAX: 800"
    result = update_uvb_in_text(text, today=TODAY)
    assert result.parsed.max_dose == 1200 and result.new_dose == 1200


def test_two_sites_on_the_same_day_are_both_updated():
    line = _line("increase 50 each time, maintain dose")
    result = update_uvb_in_text(line + "\n" + line.replace("局部", "手部").replace("1200", "800"), today=TODAY)
    assert result.action == UvbAction.UPDATED
    assert result.new_text.count("(40) on (2026/12/26)") == 2 and "800 mj/cm2 (40)" in result.new_text
