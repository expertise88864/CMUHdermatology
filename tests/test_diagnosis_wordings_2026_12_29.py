"""文獻、期刊、民眾怎麼寫這些病：縮寫、俗名、句型、脊椎節段、牙位；以及長得像、但不是在說病的句子。例句都是自己編的。"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dxcodes import levels, wordings
from dxcodes.book import Book
from dxcodes.notes import Reader

TODAY = date(2026, 12, 28)
SKIN = "皮膚科"


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _read(reader: Reader, department: str, plan: str, history: str = "") -> tuple[set[str], set[str], set[str]]:
    """（先勾的、只列出的、病歷寫沒有的）"""
    seen = reader.sort_out(history, "", plan, today=TODAY, ticked=("通用", *department.split("+")))
    ticked = {one.code for one in seen.found if not one.spare and not one.unsure}
    return ticked, {one.code for one in (*seen.found, *seen.doubtful)} - ticked, {one.code for one in seen.denied}


def test_names_from_books_and_everyday_speech_are_read(reader: Reader) -> None:
    lines = (Path(__file__).parent / "data" / "diagnosis_written_terms.tsv").read_text(encoding="utf-8").splitlines()
    wrong = [(term, codes) for term, department, codes in (line.split("\t") for line in lines) if not set(codes.split(",")) & _read(reader, department, f"A: {term}")[0]]
    assert len(lines) > 400 and not wrong


@pytest.mark.parametrize("plan, ticked", [
    ("1.濕疹2.香港腳", {"L30.9", "B35.3"}), ("①Eczema ②Xerosis", {"L30.9", "L85.3"}), ("+DM -HTN", {"E11.9"}), ("-DM, -HTN", set()), ("不是乾癬是濕疹", {"L30.9"}),
    ("eczema initially, now psoriasis", {"L40.9"}), ("帶狀孢疹", {"B02.9"}), ("dermatitis, contact", {"L25.9"}), ("藥物疹(麻疹型)", {"L27.0"}), ("SCARs, carbamazepine", {"L27.0"}),
    ("acne scars", {"L90.5"}), ("癤子", {"L02.92"}), ("RLE cellulitis", {"L03.115"}), ("genital herpes", {"A60.00"}), ("DMⅡ", {"E11.9"}),
])
def test_ways_a_sentence_is_written(reader: Reader, plan: str, ticked: set[str]) -> None:
    assert _read(reader, SKIN, plan)[0] == ticked


@pytest.mark.parametrize("department, plan, code", [
    (SKIN, "疑似濕疹 vs 乾癬", "L30.9"), ("婦產", "previous missed AB", "O02.1"), ("婦產", "前胎肩難產", "O66.0"), ("婦產", "曾宮外孕兩次", "O00.90"),
    ("精神", "history of suicide attempt 2019", "T14.91XA"), ("神經", "舊的小洞性腦梗塞", "I63.81"), ("家醫與老年", "已簽預立安寧緩和醫療意願書", "Z51.5"),
])
def test_what_is_over_or_only_thought_of_is_listed_not_ticked(reader: Reader, department: str, plan: str, code: str) -> None:
    ticked, listed, _denied = _read(reader, department, plan)
    assert code not in ticked and code in listed


@pytest.mark.parametrize("department, plan", [
    ("血液與腫瘤+婦產+內分泌與代謝", "卵巢CA-125 正常"), ("血液與腫瘤+婦產+內分泌與代謝", "甲狀腺Ca 偏低"), ("心臟血管", "房顫動篩檢陰性"), (SKIN, "愛滋病匿篩"), (SKIN, "香港手術返台"), (SKIN, "長大人痘痘變多"),
    ("感染", "AFP追蹤"), ("感染", "RPR追蹤"), ("血液與腫瘤", "LDH追蹤"), (SKIN, "MMF治療"), ("風濕免疫", "ADA續用"), ("腸胃肝膽", "SBP 148"),
])
def test_tests_drugs_and_look_alikes_are_not_diseases(reader: Reader, department: str, plan: str) -> None:
    assert not {code for code in _read(reader, department, plan)[0] if code != "I10"}


@pytest.mark.parametrize("department, plan, ticked", [
    ("急診", "Rt hip intertrochanteric fx", {"S72.141A"}), ("骨科與復健", "Capsular contracture, left, Baker III", {"T85.44XA"}), ("骨科與復健", "Spinal stenosis with neurogenic claudication", {"M48.062"}),
    ("感染", "Syphilis, early latent", {"A51.5"}), ("風濕免疫", "PMR\nGCA 症狀衛教", {"M35.3"}), ("內分泌與代謝", "T2DM with CKD, diabetic polyneuropathy", {"E11.22", "E11.42"}),
])
def test_other_departments(reader: Reader, department: str, plan: str, ticked: set[str]) -> None:
    assert _read(reader, department, plan)[0] == ticked


def test_mastitis_while_nursing(reader: Reader) -> None:
    assert "O91.22" in _read(reader, "婦產", "acute mastitis, right, lactational", "postpartum 3 wks")[0]


def test_a_word_known_to_both_tables_needs_no_question(reader: Reader) -> None:
    """「HSP」在一般病名表和科別縮寫表說的是同一個病：前面寫了別的不舒服，也不用問。"""
    for plan in ("頭痛, HSP", "HSP", "abdominal pain, HSP"):
        assert "D69.0" in _read(reader, SKIN, plan)[0]


@pytest.mark.parametrize("weeks, code", [("GA 12 wks", "O20.9"), ("GA 24 wks", "O46.92")])
def test_bleeding_in_pregnancy_follows_the_week(reader: Reader, weeks: str, code: str) -> None:
    ticked, listed, _denied = _read(reader, "婦產", f"{weeks}, vaginal bleeding")
    assert code in ticked | listed


@pytest.mark.parametrize("written, meant", [
    ("PIVD L4/5", "HIVD L4/5"), ("L5-S1 disc protrusion", "L5-S1 HIVD"), ("C-spine stenosis", "cervical stenosis"), ("DDD, L4-5", "lumbar DDD, L4-5"), ("L4 on L5 slip", "L4-5 spondylolisthesis"),
    ("aortic stenosis, L4/5 HIVD", "aortic stenosis, L4/5 HIVD"), ("#36 PN/AAP", "#36 pulp necrosis, #36 apical periodontitis"), ("DC: 16 26", "dental caries, tooth 16 26"),
    ("LW forehead", "L/W forehead"), ("AW at left knee", "A/W at left knee"), ("NS 2+ OU", "nuclear sclerotic cataract OU"), ("ET 30 PD", "esotropia 30 PD"), ("LDH 300, PN on legs", "LDH 300, PN on legs"),
])
def test_levels_teeth_and_wounds(written: str, meant: str) -> None:
    assert levels.plain(written) == meant


def test_ordinary_text_is_left_alone() -> None:
    for line in ("", "eczema improved, keep topical steroid", "病人自述最近比較忙", "BP 130/80, HR 72"):
        assert wordings.plain(line, lambda _text: []) == line


@pytest.mark.parametrize("plan, ticked, denied", [
    ("□ DM □ HTN ☑ Asthma □ CKD", {"J45.909"}, {"E11.9", "I10", "N18.9"}), ("□ DM, □ HTN, ☑ Asthma", {"J45.909"}, {"E11.9", "I10"}), ("☑ DM □ HTN ☑ Asthma", {"E11.9", "J45.909"}, {"I10"}),
    ("☐ 濕疹 ☑ 乾癬", {"L40.9"}, {"L30.9"}), ("[ ] eczema [v] psoriasis", {"L40.9"}, {"L30.9"}), ("[x] eczema [ ] psoriasis", {"L30.9"}, {"L40.9"}), ("□濕疹\n□乾癬", {"L30.9", "L40.9"}, set()),
])
def test_an_empty_box_does_not_reach_the_ticked_one_behind_it(reader: Reader, plan: str, ticked: set[str], denied: set[str]) -> None:
    seen = _read(reader, "家醫與老年", plan)
    assert (seen[0], seen[2]) == (ticked, denied)


@pytest.mark.parametrize("department, plan, ticked", [
    ("眼科", "OD: no cataract, glaucoma", set()), ("眼科", "Left eye: r/o glaucoma, uveitis", set()), ("骨科與復健", "Left knee: r/o ACL tear, meniscus tear", set()), ("骨科與復健", "Right knee: no fracture, sprain", set()),
    ("眼科", "OS: cataract, glaucoma", {"H26.9", "H40.9"}), (SKIN, "Face: acne, rosacea", {"L70.9", "L71.9"}),
])
def test_doubt_under_a_site_heading_covers_the_whole_list(reader: Reader, department: str, plan: str, ticked: set[str]) -> None:
    assert _read(reader, department, plan)[0] == ticked


@pytest.mark.parametrize("department, history, signs, plan, code", [
    ("腸胃肝膽", "", "", "1. Gastritis\n2. Hemorrhoids with bleeding", "K29.70"), ("腸胃肝膽", "Vaginal bleeding for 2 days", "", "Gastritis", "K29.70"), ("腸胃肝膽", "", "", "1. Diverticulosis\n2. Hemorrhoids with bleeding", "K57.90"),
    ("腸胃肝膽", "", "", "Chronic gastritis with bleeding", "K29.51"),
    ("腸胃肝膽", "Vaginal bleeding for 2 days", "", "Gastric ulcer", "K25.9"), ("腸胃肝膽", "", "", "1. Duodenal ulcer\n2. Hemorrhoids with bleeding", "K26.9"), ("家醫與老年", "Vaginal bleeding for 2 days", "", "Peptic ulcer", "K27.9"),
    ("腸胃肝膽", "", "", "Gastric ulcer with bleeding", "K25.4"),
    ("血液與腫瘤", "", "", "Breast cancer undergoing RT", "C50.919"), ("血液與腫瘤", "", "", "Rt breast cancer", "C50.911"),
    ("耳鼻喉", "", "Total bil 1.1", "Otitis media", "H66.90"), ("耳鼻喉", "", "bil. TM injected", "Otitis media", "H66.93"),
])
def test_only_words_about_this_disease_make_its_code_finer(reader: Reader, department: str, history: str, signs: str, plan: str, code: str) -> None:
    seen = reader.sort_out(history, signs, plan, today=TODAY, ticked=("通用", department))
    assert code in {one.code for one in seen.found if not one.spare and not one.unsure}


@pytest.mark.parametrize("plan, code, where", [
    ("蕁麻疹未消退", "L50.9", 0), ("蜂窩性組織炎還沒消退", "L03.90", 0), ("下肢潰瘍不癒", "L97.909", 0), ("蕁麻疹逐漸消退", "L50.9", 0), ("蕁麻疹沒有完全消退", "L50.9", 0), ("蕁麻疹已消退", "L50.9", 1), ("蕁麻疹 已完全消退", "L50.9", 1),
    ("不大像濕疹", "L30.9", 2), ("不怎麼像乾癬", "L40.9", 2), ("不太像疥瘡", "B86", 2), ("有點像濕疹", "L30.9", 1),
])
def test_not_gone_yet_and_not_much_like_it(reader: Reader, plan: str, code: str, where: int) -> None:
    assert [code in part for part in _read(reader, SKIN, plan)] == [n == where for n in range(3)]


@pytest.mark.parametrize("department", ["血液與腫瘤", "耳鼻喉", SKIN])
@pytest.mark.parametrize("plan", ["HNSCC, TPF", "HNSCC s/p TPF", "lymphadenopathy, left SCF"])
def test_a_drug_plan_or_a_neck_site_is_not_a_fracture(reader: Reader, department: str, plan: str) -> None:
    assert not any(code.startswith("S") for part in _read(reader, department, plan) for code in part)


@pytest.mark.parametrize("written, meant", [("left TPF s/p ORIF", "left tibial plateau fracture s/p ORIF"), ("Rt PHF", "Rt fracture of proximal humerus"), ("SCF, left elbow", "supracondylar fracture, left elbow"), ("left SCF", "left SCF"), ("TPF", "TPF")])
def test_broken_bones_need_a_clue(written: str, meant: str) -> None:
    assert levels.plain(written) == meant
