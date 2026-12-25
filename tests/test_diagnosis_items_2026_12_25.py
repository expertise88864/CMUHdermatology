"""編號接續的下一項沒寫日期時，不算在上一項的舊日期裡（使用者 2026-12-25）。"""
from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import HISTORY, SIGNS, Reader

TODAY = date(2026, 12, 25)


@pytest.fixture(scope="module")
def reader():
    return Reader(Book())


def _read(reader, text, field=SIGNS):
    found = reader.sort_out(text if field == HISTORY else "", text if field == SIGNS else "", "", (), TODAY).found
    return [(one.code, one.when, not one.spare) for one in found]


OLD = "1. acne\n(2026/12/7) better\n2. some rash on legs\n(2025/8/21) now on the arm\n"


@pytest.mark.parametrize("line", ["3. r/o nevus sebaceous, scalp", "3. r/o nevus sebeceous, scalp", "3) nevus sebaceous", " 3、nevus sebaceous"])
def test_the_next_item_is_not_as_old_as_the_note_above_it(reader, line):
    assert ("Q82.5", "沒有寫日期", False) in _read(reader, OLD + line)


def test_items_after_a_recent_note_stay_as_they_were(reader):
    assert _read(reader, "1. some rash\n(2026/12/7) better\n2. scabies") == [("B86", "最近一次　2026/12/07", True)]


def test_a_list_that_belongs_to_an_old_visit_stays_old(reader):
    old = [("L70.9", "2025/03/01　超過三個月", False), ("B86", "2025/03/01　超過三個月", False)]
    assert sorted(_read(reader, "(2025/3/1)\n1. acne\n2. scabies")) == sorted(old)
    assert sorted(_read(reader, "1. some rash\n(2025/3/1)\n1. acne\n2. scabies")) == sorted(old)


@pytest.mark.parametrize("text", ["(2025/3/1) A: 1. acne\n2. scabies", "(2025/3/1)\n2. scabies", "(2025/3/1) 2. scabies"])
def test_a_list_of_an_old_visit_that_does_not_start_on_its_own_line(reader, text):
    assert ("B86", "2025/03/01　超過三個月", False) in _read(reader, text)


@pytest.mark.parametrize("date_text", ["(2025/8/21)", "2025/8/21"])
def test_a_date_on_the_same_line_belongs_to_the_item(reader, date_text):
    found = _read(reader, f"1. acne\n{date_text} 2. scabies\n3. nevus sebaceous")
    assert ("B86", "2025/08/21　超過三個月", False) in found and ("Q82.5", "沒有寫日期", False) in found


@pytest.mark.parametrize("text", ["seen at 14:30. scabies", "ratio 1:2. scabies", "A: 2. scabies", "arm\nA: 2. scabies"])
def test_a_time_or_a_label_is_not_a_new_item(reader, text):
    assert ("B86", "2025/08/21　超過三個月", False) in _read(reader, "1. acne\n(2025/8/21) " + text)


def test_the_item_after_a_time_is_still_the_next_one(reader):
    assert ("Q82.5", "沒有寫日期", False) in _read(reader, "1. acne\n(2025/8/21) seen at 14:30.\n2. nevus sebaceous")


def test_a_label_stays_with_its_list(reader):
    text = "1. acne\n(2025/8/21) arm\n2. nevus sebaceous\nDx: 1. scabies"
    found = _read(reader, text)
    assert ("Q82.5", "沒有寫日期", False) in found and ("B86", "2025/08/21　超過三個月", False) in found


def test_a_list_that_starts_after_a_colon_without_a_date(reader):
    text = "Dx: 1. acne\n(2026/12/7) better\n2. some rash\n(2025/8/21) arm\n3. nevus sebaceous"
    assert ("Q82.5", "沒有寫日期", False) in _read(reader, text)


def test_an_old_note_inside_the_item_is_still_old(reader):
    text = OLD + "3. some lump\n(2025/9/1) scabies"
    assert _read(reader, text)[-1] == ("B86", "2025/09/01　超過三個月", False)


def test_numbers_that_are_not_items(reader):
    assert ("B86", "2025/08/21　超過三個月", False) in _read(reader, OLD + "3.5 mg for scabies")


def test_nothing_recent_does_not_tick_the_item(reader):
    assert _read(reader, "1. some rash\n(2025/8/21) arm\n2. scabies", HISTORY) == [("B86", "沒有寫日期", False)]
