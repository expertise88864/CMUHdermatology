# -*- coding: utf-8 -*-
"""照光日期寫成 20261223、1151223（沒有斜線），或寫在關鍵字和劑量之間（使用者 2026-12-25 實機）。

以前有兩種錯：日期緊跟在關鍵字後面時被當成劑量（停下，訊息看不懂）；日期在後面時被當成
「沒寫日期」，不看間隔幾天就直接加量。醫囑都是編的。
"""
from datetime import date

import pytest

from cmuh_common import uvb_dose as uvb

TODAY = date(2026, 12, 25)
ORDER = "add 100 each time, upper limit: 1100mj"


def _run(text):
    return uvb.update_uvb_in_text(text, TODAY)


@pytest.mark.parametrize("before, after", [
    ("局部Phototherapy 20261223 Start phototherpapy 900mj", "局部Phototherapy 20261225 Start phototherpapy 1000mj"),
    ("Phototherapy 2026/12/23 Start phototherapy 900mj", "Phototherapy 2026/12/25 Start phototherapy 1000mj"),
    ("Phototherapy (2026/12/23) Start 900mj", "Phototherapy (2026/12/25) Start 1000mj"),
    ("Phototherapy 20261223 900mj", "Phototherapy 20261225 1000mj"),
    ("(20261223) Start phototherapy 900mj", "(20261225) Start phototherapy 1000mj"),
    ("UVB 900mj on 20261223", "UVB 1000mj on 20261225"),
    ("UVB 900mj (5) on 1151223", "UVB 1000mj (6) on 1151225"),
    ("UVB 900mj (5) on (1151223)", "UVB 1000mj (6) on (1151225)"),
    ("excimer light 700 mj/cm2 (5) on 20261223", "excimer light 800 mj/cm2 (6) on 20261225")])
def test_a_date_without_slashes_is_a_date_and_is_written_back_the_same_way(before, after):
    result = _run(f"{before}, {ORDER}\r\nmedication and follow up")
    assert (result.action, result.new_text) == (uvb.UvbAction.UPDATED, f"{after}, {ORDER}\r\nmedication and follow up")
    if "excimer" not in before:
        assert uvb.uvb_written_back_ok(result.new_text, result.new_dose, result.new_count, TODAY)
        assert result.last_date == date(2026, 12, 23)


@pytest.mark.parametrize("day, dose", [("20261224", None), ("20261225", None), ("20261218", 900), ("20261215", 670), ("20261208", 450)])
def test_the_interval_counts_for_such_a_date_too(day, dose):
    """隔天重照要擋，間隔久了要降量；不可以像沒寫日期那樣直接加量。"""
    for text in (f"UVB 900mj on {day}, {ORDER}", f"Phototherapy {day} Start phototherapy 900mj, {ORDER}"):
        result = _run(text)
        assert result.new_dose == dose
        assert result.action == (uvb.UvbAction.TOO_CLOSE if dose is None else uvb.UvbAction.UPDATED)


@pytest.mark.parametrize("text", [
    f"UVB 900mj on 20261323, {ORDER}",                  # 沒有 13 月
    f"UVB 900mj on 20260230, {ORDER}",                  # 沒有 2 月 30 日
    f"UVB 20001399 900mj, {ORDER}",                     # 像病歷號的八位數
    f"Phototherapy 20261223, {ORDER}",                  # 只有日期，沒有劑量
    f"Phototherapy 2026/12/23, {ORDER}"])
def test_what_cannot_be_read_is_left_to_the_physician(text):
    result = _run(text)
    assert result.new_text is None and result.action != uvb.UvbAction.UPDATED


@pytest.mark.parametrize("text, dose", [("UVB 1200 mj/cm2 (5) on (2026/12/23), add 50, MAX 1400", 1250),
                                        ("UVB 1150 (5) on (2026/12/23), add 50, MAX 1400", 1200),
                                        ("Phototherapy, start 400mj, add 100 each time, upper limit: 1200mj", 500)])
def test_ordinary_orders_are_read_as_before(text, dose):
    assert _run(text).new_dose == dose


@pytest.mark.parametrize("before, after", [
    ("MAX: 1000 mj/cm2 (2026/12/22)", "MAX: 1000 mj/cm2 (2026/12/25)"),
    ("MAX: 1000 mj/cm2 (5) on (2026/12/22)", "MAX: 1000 mj/cm2 (6) on (2026/12/25)"),
    ("MAX: 1000 on 20261222", "MAX: 1000 on 20261225"),
    ("upper limit: 1000mj, last time 2026/12/22", "upper limit: 1000mj, last time 2026/12/25"),
    ("MAX: 1000 mj/cm2 (115/12/22) face", "MAX: 1000 mj/cm2 (115/12/25) face")])
@pytest.mark.parametrize("kind", ["UVB", "excimer light"])
def test_a_date_after_the_maximum_counts_and_is_written_back(kind, before, after):
    """使用者 2026-12-25 實機：日期寫在最後面，以前沒看到，直接加量，日期也沒改。"""
    result = _run(f"{kind}: 330 mj/cm2, add 30 mj/cm2 each time, {before}\r\nReduce diet")
    assert result.new_text == f"{kind}: 360 mj/cm2, add 30 mj/cm2 each time, {after}\r\nReduce diet"
    for day in ("2026/12/24", "20261224", "115/12/24"):
        for old in ("2026/12/22", "20261222", "115/12/22"):
            if old in before and len(old) == len(day):
                assert _run(f"{kind}: 330 mj/cm2, add 30 each time, {before.replace(old, day)}").action == uvb.UvbAction.TOO_CLOSE


def test_every_line_with_its_date_at_the_end_is_updated():
    line = "UVB: {} mj/cm2, add 30 each time, MAX: 1000 mj/cm2 ({})\n"
    result = _run(line.format(330, "2026/12/22") + line.format(400, "2026/12/22"))
    assert result.new_text == line.format(360, "2026/12/25") + line.format(430, "2026/12/25")


@pytest.mark.parametrize("tail, action", [
    ("(2026/13/22)", "parse_fail"), ("2026.12.22", "parse_fail"),               # 看不懂的日期
    (", biopsy 2026/12/22", "parse_fail"),                                      # 不知道是不是照光日
    (", RTC 2027/01/05", "updated"), ("", "updated")])                          # 回診日；真的沒寫日期
def test_a_line_is_undated_only_when_no_past_date_follows(tail, action):
    result = _run(f"UVB: 330 mj/cm2, add 30 each time, MAX: 1000 mj/cm2 {tail}")
    assert result.action == action and (result.new_dose == 360) == (action == "updated")


def test_the_date_next_to_the_dose_still_comes_first():
    result = _run("UVB: 330 mj/cm2 (5) on (2026/12/22), add 30, MAX: 1000 mj/cm2 (2026/12/01)")
    assert result.new_text == "UVB: 360 mj/cm2 (6) on (2026/12/25), add 30, MAX: 1000 mj/cm2 (2026/12/01)"
