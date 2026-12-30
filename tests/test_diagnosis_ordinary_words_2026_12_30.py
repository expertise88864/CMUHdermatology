"""四種讀錯（使用者 2026-12-30 同意先修）：答「沒有」時吃到下一行、平常的字當成病、MRSA 的代碼、「非／無」開頭的病名。

例子都是自己寫的，沒有病人資料。
"""
from __future__ import annotations

from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader

TODAY = date(2026, 12, 28)
SKIN = ("通用", "皮膚科")
MANY = ("通用", "皮膚科", "內分泌與代謝", "心臟血管", "腸胃肝膽", "腎臟泌尿", "骨科與復健", "風濕免疫", "婦產", "血液與腫瘤", "感染")


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _read(reader: Reader, plan: str, history: str = "", signs: str = "", ticked: tuple[str, ...] = SKIN) -> tuple[list[str], list[str], list[str]]:
    reading = reader.sort_out(history, signs, plan, (), today=TODAY, ticked=ticked)
    ticks = [one.code for one in reading.found if not one.unsure and not one.spare]
    return ticks, [one.code for one in reading.found if one.unsure or one.spare] + [one.code for one in reading.doubtful], [one.code for one in reading.denied]


@pytest.mark.parametrize(("plan", "ticks"), [
    ("DM: no\npsoriasis", ["L40.9"]), ("DM no\npsoriasis", ["L40.9"]), ("Drug allergy: denied\npsoriasis", ["L40.9"]), ("藥物過敏：沒有\n乾癬", ["L40.9"]),
    ("HTN - nil\neczema", ["L30.9"]), ("DM: no HTN: no psoriasis: yes", ["L40.9"]), ("HTN no", []),
    ("He has no\npsoriasis", []), ("no evidence of\npsoriasis", []), ("eczema, no\nimpetigo", ["L30.9"]),
])
def test_an_answer_of_no_belongs_to_its_own_line(reader: Reader, plan: str, ticks: list[str]) -> None:
    assert _read(reader, plan)[0] == ticks


def test_a_negative_result_does_not_deny_the_next_line(reader: Reader) -> None:
    assert "L43.9" not in _read(reader, "biopsy", signs="KOH (-)\nlichen planus on both wrists")[2]
    assert "I61.9" in _read(reader, "headache", signs="CT: no ICH. CTA: no LVO", ticked=MANY)[2], "「CT」不是被問的病，後面的 no 管的是 ICH"
    assert "L30.9" in _read(reader, "Imp: no eczema、PH: gout")[2]


@pytest.mark.parametrize("said", [
    "good candidate for surgery", "selected site for biopsy", "CKD-EPI 65", "RAI 30 mCi", "GLP-1 RA started", "TPO-RA started", "MPA 360 mg bid", "PAC 12.5 ng/dL", "bipolar cautery done", "s/p bipolar TURP",
    "2 pads/day", "IDC removal", "PSA level normal", "LP done last week", "UC: no growth", "SCC 0.8 ng/mL", "CAP 280", "PSS score 12", "ED -> ward", "NS 500 ml", "等待腎臟移植", "kidney transplant candidate",
    "hospital anxiety and depression scale 5", "keloid fibroblasts culture", "麻疹腮腺炎德國麻疹疫苗",
])
def test_everyday_words_are_not_diseases(reader: Reader, said: str) -> None:
    assert _read(reader, said)[0] == []


@pytest.mark.parametrize(("said", "ticks"), [
    ("CAP", ["J18.9"]), ("SCC, 0.8 cm, left cheek", ["C44.329"]), ("PSA on MTX", ["L40.50"]), ("PSA, 5 joints involved", ["L40.50"]), ("LP under control", ["L43.9"]), ("LP, oral", ["L43.9"]), ("PAD", ["I73.9"]),
    ("MCI", ["G31.84"]), ("keloid, chest", ["L91.0"]), ("IDC, left breast", ["C50.912"]), ("HTN/DM", ["I10", "E11.9"]), ("PM/DM", ["M33.90"]), ("anti-GBM disease", ["M31.0"]), ("s/p kidney transplant", ["Z94.0"]),
    ("psoriasis, scale(+)", ["L40.9"]), ("urticaria after COVID-19 vaccine", ["L50.9"]),
])
def test_the_same_letters_still_mean_the_disease(reader: Reader, said: str, ticks: list[str]) -> None:
    assert _read(reader, said)[0] == ticks


def test_a_misspelled_name_is_still_corrected_beside_its_other_half(reader: Reader) -> None:
    """「associates」「lived」自己是平常的字；整個病名打錯一個字母時還是要認得。"""
    assert _read(reader, "incontinence associates dermatitis")[0] == ["L24.A2"]
    assert _read(reader, "lived vasculopathy")[0] == ["L95.0"]


def test_vaccines_given_today_are_kept(reader: Reader) -> None:
    for said in ("flu + COVID vaccine today", "hepatitis B vaccine", "帶狀疱疹疫苗", "麻疹腮腺炎德國麻疹疫苗"):
        assert _read(reader, said, ticked=("通用", "家醫與老年"))[0] == ["Z23"], said


def test_a_prostate_note_never_becomes_psoriatic_arthritis(reader: Reader) -> None:
    ticks, _listed, _denied = _read(reader, "PSA controlled\nbone metastases", history="prostate ca, Gleason 4+5", signs="PSA 0.08", ticked=MANY)
    assert "L40.50" not in ticks


@pytest.mark.parametrize("ticked", [SKIN, ("通用", "骨科與復健"), ("通用", "感染")])
@pytest.mark.parametrize(("plan", "ticks"), [
    ("MRSA abscess", ["L02.91", "B95.62"]), ("cellulitis, right leg, MRSA", ["L03.115", "B95.62"]), ("1. Abscess, left thigh\n2. MRSA", ["L02.416", "B95.62"]), ("impetigo, culture MRSA(+)", ["L01.00", "B95.62"]),
    ("背部膿瘍，培養出 MRSA", ["L02.212", "B95.62"]), ("methicillin-resistant Staphylococcus aureus abscess", ["L02.91", "B95.62"]), ("MRSA carrier", ["Z22.322"]), ("MRSA nasal colonization", ["Z22.322"]), ("MRSA 帶原", ["Z22.322"]),
    ("cellulitis; MRSA nasal carrier", ["L03.90", "Z22.322"]), ("MRSA infection", ["A49.02"]), ("no MRSA", []), ("hx of MRSA infection", []), ("furuncle, MRSA culture pending", ["L02.92"]),
])
def test_mrsa_is_the_germ_behind_the_infection(reader: Reader, plan: str, ticks: list[str], ticked: tuple[str, ...]) -> None:
    assert _read(reader, plan, ticked=ticked)[0] == ticks


@pytest.mark.parametrize(("plan", "code"), [("Furuncle, culture: MSSA", "B95.61"), ("abscess, back; pus culture: Pseudomonas aeruginosa", "B96.5"), ("cellulitis, culture: E. coli", "B96.20"), ("paronychia, culture GAS", "B95.0")])
def test_other_germs_are_only_listed(reader: Reader, plan: str, code: str) -> None:
    ticks, listed, _denied = _read(reader, plan)
    assert code in listed and code not in ticks


@pytest.mark.parametrize("plan", ["abscess, cover MRSA", "impetigo, r/o MRSA", "eczema, S. aureus colonization", "folliculitis, no S. aureus", "cellulitis, r/o MRSA, pseudomonas"])
def test_a_germ_nobody_found_is_not_added(reader: Reader, plan: str) -> None:
    ticks, listed, _denied = _read(reader, plan)
    assert not [code for code in (*ticks, *listed) if code[:3] in ("B95", "B96")]


def test_an_old_culture_is_not_the_germ_of_today(reader: Reader) -> None:
    ticks, _listed, _denied = _read(reader, "cellulitis, left leg", history="2025/01/01 MRSA infection")
    assert ticks == ["L03.116"]


@pytest.mark.parametrize(("plan", "code"), [
    ("無肌病變皮肌炎", "M33.13"), ("非節段型白斑", "L80"), ("非瘢痕性脫髮", "L65.9"), ("非黑色素瘤的皮膚癌", "C44.90"), ("非ST段抬高型心肌梗塞", "I21.4"), ("非霍奇金淋巴瘤", "C85.90"), ("非胰島素依賴型糖尿病", "E11.9"),
    ("無症狀高尿酸血症", "E79.0"), ("無菌性膿尿", "R82.81"), ("無色素性母斑", "L81.6"), ("非結石性膽囊炎", "K81.9"), ("非過敏性蕁麻疹", "L50.1"),
])
def test_names_that_begin_with_not_are_names(reader: Reader, plan: str, code: str) -> None:
    ticks, _listed, denied = _read(reader, plan, ticked=MANY)
    assert ticks == [code] and not denied


def test_another_kind_of_the_disease_is_asked(reader: Reader) -> None:
    ticks, listed, denied = _read(reader, "非感染性葡萄膜炎", ticked=MANY)
    assert (ticks, listed, denied) == ([], ["H20.9"], [])


@pytest.mark.parametrize("plan", ["無糖尿病", "非痛風", "並非類風濕性關節炎", "無痛風", "無痛經", "無甲狀腺結節", "非紅斑性狼瘡", "無黑色素瘤", "無聲音沙啞", "無色素沉著", "非過敏性皮膚炎", "non-diabetic"])
def test_not_having_it_is_still_not_having_it(reader: Reader, plan: str) -> None:
    ticks, listed, _denied = _read(reader, plan, ticked=MANY)
    assert not ticks and not listed


def test_the_stage_written_against_the_letters(reader: Reader) -> None:
    assert _read(reader, "DM, CKD3")[0] == ["E11.22", "N18.30"]
    assert _read(reader, "DM, CKD5, on HD")[0] == ["E11.22", "N18.6"]


@pytest.mark.parametrize(("plan", "denied"), [
    ("Imp: no\npsoriasis", "L40.9"), ("Biopsy: no\nmelanoma", "C43.9"), ("S: denies\npsoriasis", "L40.9"), ("切片：沒有\n乾癬", "L40.9"), ("Patient with psoriasis denies\npsoriatic arthritis", "L40.50"), ("Known DM no\nretinopathy", "H35.00"),
])
def test_a_wrapped_denial_is_not_an_answer(reader: Reader, plan: str, denied: str) -> None:
    """標題後面的 no、句子中間的 denies，管的是被斷到下一行的病。"""
    ticks, listed, refused = _read(reader, plan, ticked=MANY)
    assert denied in refused and denied not in (*ticks, *listed)
    if plan.startswith("Patient"):
        assert ticks == ["L40.9"]
    if plan.startswith("Known"):
        assert ticks == ["E11.9"]


@pytest.mark.parametrize("ticked", [SKIN, ("通用", "感染"), ("通用", "骨科與復健")])
@pytest.mark.parametrize(("history", "plan"), [
    ("", "abscess, MRSA ruled out"), ("", "cellulitis, MRSA excluded"), ("", "abscess, unlikely MRSA"), ("", "cellulitis, susp. MRSA"), ("", "cellulitis, ddx MRSA"), ("", "abscess, cover MRSA"), ("", "cellulitis, consider MRSA"),
    ("PMH: MRSA infection", "cellulitis, left leg"), ("hx of DM, MRSA", "cellulitis, left leg"), ("FHx: MRSA", "cellulitis, left leg"), ("wife has MRSA", "cellulitis, left leg"), ("以前 MRSA 感染過", "cellulitis, left leg"),
])
def test_mrsa_that_is_not_there_now(reader: Reader, history: str, plan: str, ticked: tuple[str, ...]) -> None:
    ticks, listed, _denied = _read(reader, plan, history, ticked=ticked)
    assert "B95.62" not in (*ticks, *listed) and "A49.02" not in ticks
    assert ticks and ticks[0][:3] in ("L02", "L03")


def test_mrsa_in_the_history_of_this_visit(reader: Reader) -> None:
    assert _read(reader, "cellulitis", "left leg cellulitis, pus culture: MRSA")[0] == ["L03.116", "B95.62"]


@pytest.mark.parametrize("ticked", [SKIN, ("通用", "感染")])
def test_a_germ_already_in_the_cells_is_not_offered_again(reader: Reader, ticked: tuple[str, ...]) -> None:
    reading = reader.sort_out("", "", "cellulitis, right leg, MRSA", ("B95.62",), today=TODAY, ticked=ticked)
    assert not [one.code for one in (*reading.found, *reading.doubtful) if one.code in ("B95.62", "A49.02")]


@pytest.mark.parametrize("ticked", [SKIN, ("通用", "感染"), ("通用", "骨科與復健")])
def test_mssa_written_as_an_infection_is_only_listed(reader: Reader, ticked: tuple[str, ...]) -> None:
    ticks, listed, _denied = _read(reader, "abscess; MSSA infection", ticked=ticked)
    assert ticks == ["L02.91"] and "B95.61" in listed and "A49.01" not in listed


def test_letters_with_two_meanings_need_their_neighbours(reader: Reader) -> None:
    assert "L40.50" in _read(reader, "Psoriasis, PSA f/u")[0] and "L40.50" in _read(reader, "PSA follow-up on MTX")[0]
    for said in ("anti-GBM (0.5 U/mL)", "anti-GBM (pending)", "PSA f/u, prostate cancer screening"):
        ticks, listed, _denied = _read(reader, said)
        assert not {"M31.0", "L40.50"} & {*ticks, *listed}, said


def test_a_no_at_the_very_end_answers_what_is_before_it(reader: Reader) -> None:
    for said, code in (("right greater trochanter pressure sore no", "L89.219"), ("acute secondary cellulitis no", "L03.90")):
        ticks, listed, refused = _read(reader, said, ticked=MANY)
        assert code in refused and code not in (*ticks, *listed), said


def test_the_germ_of_an_infection_written_in_the_history(reader: Reader) -> None:
    assert _read(reader, "", "L TKA PJI, MRSA, s/p DAIR 11/20, IV dapto 4 wks", ticked=("通用", "骨科與復健"))[0] == ["T84.54XA", "B95.62"]
