"""2026-12-27：同一個診斷換個寫法，代碼不能變；r/o 和這一次沒寫到的過去病史列出、不先勾。內容都是編的。"""
from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader
from main_window import diagnosis_fill as fill

TODAY = date(2026, 12, 27)


@pytest.fixture(scope="module")
def reader():
    return Reader(Book())


def _ticked(reader, plan, history="", have=()):
    return {one.code for one in reader.sort_out(history, "", plan, have, today=TODAY).found if not one.spare}


def _listed(reader, plan, history="", have=()):
    return {one.code for one in reader.sort_out(history, "", plan, have, today=TODAY).found if one.spare}


@pytest.mark.parametrize("number", ["", "1. ", "1) ", "2.", "#1 ", "# 1 ", "(1) ", "1、", "1）", "A: 1. ", "A: 1、", "Imp: #2 "])
@pytest.mark.parametrize("said, code", [("DM type 2", "E11.9"), ("CKD stage 4", "N18.4"), ("CKD 5", "N18.5"), ("psoriasis", "L40.9"), ("CIN 3", "D06.9")])
def test_an_item_number_is_not_a_type_or_a_stage(reader, number, said, code):
    assert _ticked(reader, number + said) == {code}


@pytest.mark.parametrize("plan, codes", [
    ("1. DM type 2 2. CKD stage 4", "E11.22 N18.4"), ("1、DM type 2 2、CKD stage 4", "E11.22 N18.4"), ("DM type 1. HTN", "E10.9 I10"), ("CKD 3、HTN", "N18.30 I12.9"), ("CKD stage 3. HTN", "N18.30 I12.9"),
    ("1. psoriasis 2. tinea pedis 3. CKD stage 4", "L40.9 B35.3 N18.4"),
])
def test_numbers_that_belong_to_the_diagnosis_stay_with_it(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


@pytest.mark.parametrize("plan, codes", [
    ("尋麻疹", "L50.9"), ("麻疹", "B05.9"), ("異味皮膚炎", "L20.9"), ("天泡瘡", "L10.9"), ("皮蛇後神經痛", "B02.29"), ("乾燥性濕疹", "L30.8"), ("herpes zoster, disseminated", "B02.7"),
])
def test_common_misspellings_and_everyday_names(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


@pytest.mark.parametrize("plan, codes", [
    ("DM foot ulcer, right heel", "E11.621 L97.419"), ("DM foot ulcer, left midfoot", "E11.621 L97.429"), ("糖尿病足潰瘍 右足跟", "E11.621 L97.419"), ("DM foot ulcer, left big toe", "E11.621 L97.529"), ("DM foot ulcer", "E11.621"),
    ("foot ulcer, right heel", "L97.419"), ("足潰瘍 右足跟", "L97.419"), ("foot ulcer, right", "L97.519"), ("toe ulcer, left", "L97.529"),
])
def test_the_heel_has_its_own_ulcer_code(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


def test_a_denial_ends_where_the_patient_does_have_something(reader):
    assert _ticked(reader, "", "否認糖尿病，有高血壓") == {"I10"} and "E11.9" in {one.code for one in reader.sort_out("否認糖尿病，有高血壓", today=TODAY).denied}
    assert _ticked(reader, "", "denies DM, has HTN") == {"I10"}
    assert not _ticked(reader, "", "denies DM, HTN")


# ── 使用者 2026-12-27：r/o 和無關的過去病史，列出但不先勾 ──
@pytest.mark.parametrize("plan, code", [("r/o scabies", "B86"), ("r/o melanoma, right sole", "C43.71"), ("suspected syphilis", "A53.9")])
def test_a_suspected_diagnosis_is_listed_and_not_ticked(reader, plan, code):
    assert not _ticked(reader, plan) and _listed(reader, plan) == {code}


@pytest.mark.parametrize("history, plan, ticked, listed", [
    ("PH: DM, HTN", "eczema", "L30.9", "E11.9 I10"), ("PH: lung cancer", "paronychia", "L03.019", "C34.90"), ("PH: DM, HTN", "r/o scabies", "", "B86 E11.9 I10"),
    ("PH: DM", "foot ulcer, right heel", "E11.621 L97.419", ""),                                          # 和這一次的診斷合成一個代碼：有關
    ("PH: CKD stage 3", "HTN", "I12.9 N18.30", ""), ("HTN, DM", "1. HTN 2. DM", "I10 E11.9", ""),       # 這一次的診斷寫到了
    ("DM, HTN f/u", "", "E11.9 I10", ""), ("DM, HTN f/u", "P: amlodipine", "E11.9 I10", ""),           # 整份只有這些：就是來看這個的
])
def test_history_is_ticked_only_when_it_belongs_to_this_visit(reader, history, plan, ticked, listed):
    assert _ticked(reader, plan, history) == set(ticked.split()) and _listed(reader, plan, history) == set(listed.split())


def test_what_is_already_in_the_row_stays_ticked(reader):
    rows = fill.options([("I10", "401.9")] + [("", "")] * 5, reader.sort_out("PH: HTN, DM", "", "eczema", ("I10",), today=TODAY).found, lambda _code: "")
    assert [(row.code, row.ticked) for row in rows] == [("I10", True), ("L30.9", True), ("E11.9", False)]
