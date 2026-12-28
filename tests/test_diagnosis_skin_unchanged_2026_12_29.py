"""其他科的規則不能改變皮膚科的讀法：這幾句以前都讀對，開發時被別科的規則弄錯過。例句都是自己編的。"""
from __future__ import annotations

from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _ticked(reader: Reader, history: str, signs: str, plan: str, part: str = "皮膚科") -> tuple[set[str], set[str]]:
    seen = reader.sort_out(history, signs, plan, today=date(2026, 12, 28), ticked=("通用", part))
    return {one.code for one in seen.found if not one.spare and not one.unsure}, {one.code for one in (*seen.found, *seen.doubtful)}


@pytest.mark.parametrize("history, signs, plan, codes", [
    ("", "", "eczema - avoid hot water", {"L30.9"}),
    ("", "", "psoriasis - avoid beta blocker", {"L40.9"}),
    ("", "wheals", "urticaria. 若喘或嘴唇腫立即掛急診", {"L50.9"}),
    ("", "", "psoriasis, tinea excluded", {"L40.9"}),
    ("", "", "xanthelasma\n建議內科評估高血脂", {"H02.60"}),
    ("", "", "SCC of tongue\n轉口腔癌團隊會議", {"C02.9"}),
    ("", "", "laceration, right cheek\n三個月後看疤痕情況", {"S01.411A"}),
    ("", "", "cat bite, right hand\nAugmentin, tetanus", {"S61.451A"}),
    ("", "", "Pressure ulcer, sacrum, stage 4 and left heel, stage 3", {"L89.154", "L89.623"}),
    ("", "", "1. Pressure injury, left heel, stage 3 - improving\n2. Pressure injury, right hip, stage 2", {"L89.623", "L89.212"}),
    ("", "", "tetanus", {"A35"}),
    ("", "", "venous stasis ulcer, left ankle + stasis dermatitis", {"I83.023", "I87.2"}),
    ("", "", "雙側上眼瞼黃斑瘤", {"H02.61", "H02.64"}),
    ("", "", "xanthelasma, both upper lids", {"H02.61", "H02.64"}),
    ("", "", "varicose veins, BL", {"I83.93"}),
    ("", "", "leprosy, BL type", {"A30.9"}),
    ("", "", "mass, left forearm", set()),
    ("", "", "laceration, forehead, POD 7\n拆線\n防曬,一個月後看疤痕", {"S01.81XD"}),
    ("", "", "soft tissue mass, L forearm", set()),
    ("", "", "varicose veins of left leg with ankle ulcer", {"I83.023"}),
    ("", "", "alopecia areata, totalis", {"L63.0"}),
    ("", "", "AA, universalis type", {"L63.1"}),
    ("", "", "alopecia areata, r/o totalis", {"L63.9"}),
    ("", "", "cellulitis\nwatch necrotizing fasciitis", {"L03.90"}),
    ("", "", "herpetic gingivostomatitis\n留意脫水", {"B00.2"}),
    ("facial laceration in May", "", "facial scar, right cheek", {"L90.5"}),
    ("", "", "well-differentiated SCC, left cheek", {"C44.329"}),
    ("", "", "EAC, KOH(-)", {"L53.1"}),
    ("", "", "SLE, lupus nephritis", {"M32.14"}),
    ("", "", "microcystic adnexal carcinoma, lip", {"C44.09"}),
    ("", "", "sebaceous carcinoma, upper lip", {"C44.09"}),
    ("", "", "Merkel cell carcinoma, lip", {"C4A.0"}),
    ("R hip fracture s/p ORIF", "", "eczema", {"L30.9"}),
    ("病人要拿備用藥", "", "Xyzal 1# hs prn, may cause drowsiness, dry mouth", set()),
    ("", "", "zoster vaccine, s/e: fever, fatigue", set()),
])
def test_skin_notes_are_read_as_before(reader, history, signs, plan, codes):
    assert _ticked(reader, history, signs, plan)[0] == codes


def test_old_kidney_transplant_and_hiv_with_kaposi_are_still_offered(reader):
    assert "Z94.0" in _ticked(reader, "kidney transplant recipient 2015", "", "eczema")[1]
    assert "B20" in _ticked(reader, "HIV (+)", "violaceous plaques on legs, bx: Kaposi sarcoma", "start ART")[1]


@pytest.mark.parametrize("part, plan, code", [
    ("心臟血管", "HTN - avoid salty food", "I10"),
    ("心臟血管", "HTN. 胸痛立即掛急診", "I10"),
    ("內分泌與代謝", "T2DM, 若冒冷汗請回急診", "E11.9"),
])
def test_advice_after_the_diagnosis_does_not_deny_it(reader, part, plan, code):
    assert _ticked(reader, "", "", plan, part)[0] == {code}
