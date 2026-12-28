"""2026-12-28：會勾錯的診斷碼。寧可列出來問，不能給錯的代碼。內容都是編的。"""
from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader
from dxcodes.search import Search

TODAY = date(2026, 12, 28)


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def _read(reader, plan):
    """（先勾的, 列出來問的, 病歷寫沒有的）。"""
    got = reader.sort_out("", "", plan, (), today=TODAY)
    asked = {one.code for one in got.found if one.spare or one.unsure} | {one.code for one in got.doubtful}
    return {one.code for one in got.found if not one.spare and not one.unsure}, asked, {one.code for one in got.denied}


@pytest.mark.parametrize("plan, codes", [
    ("BCC, ear, r/o SCC", "C44.211"), ("BCC, 右耳前", "C44.319"), ("BCC, 法令紋", "C44.319"), ("BCC, 眉心", "C44.319"), ("BCC, shoulder", "C44.611"), ("right shoulder BCC", "C44.612"),
    ("SCC, left helix", "C44.229"), ("abscess, left popliteal fossa", "L02.416"), ("nevus, 腳小指", "D22.70"), ("melanoma, right pretibial area", "C43.71"),
    ("pressure ulcer, upper back, stage 3", "L89.103"), ("pressure ulcer, right upper back, stage 3", "L89.113"), ("pressure ulcer, sacrum, stage 3", "L89.153"),
    ("pressure ulcer, dorsum of right foot, stage 2", "L89.892"), ("pressure ulcer, right heel, stage 2", "L89.612"),
])
def test_the_place_is_the_one_that_was_written(reader, plan, codes):
    assert _read(reader, plan)[0] == set(codes.split())


@pytest.mark.parametrize("plan, code", [
    ("SCC of R't lung", "C34.91"), ("SCC, lung, RUL", "C34.11"), ("SCC, lung with cough", "C34.90"), ("SCC of L't buccal mucosa", "C06.0"), ("SCC, L't lower gingiva", "C03.1"),
    ("SCC, R't upper lip", "C44.02"), ("SCC, left lower leg", "C44.729"), ("male breast cancer, left", "C50.922"), ("breast cancer, left", "C50.912"),
])
def test_cancer_of_an_organ_is_not_skin_cancer(reader, plan, code):
    assert code in _read(reader, plan)[0] and len([one for one in _read(reader, plan)[0] if one[0] == "C"]) == 1


@pytest.mark.parametrize("plan, codes", [
    ("DM with CKD stage 4, HTN", "E11.22 N18.4 I12.9"), ("diabetic CKD stage 5, HTN", "E11.22 N18.5 I12.0"), ("DM, HTN, CKD", "E11.22 N18.9 I12.9"), ("DM CKD stage 3b", "E11.22 N18.32"),
    ("old ICH with left hemiplegia", "I69.154"), ("old stroke with right hemiplegia", "I69.351"),
])
def test_illnesses_that_belong_together(reader, plan, codes):
    assert _read(reader, plan)[0] == set(codes.split())


@pytest.mark.parametrize("plan, code", [
    ("psoriasis, 切片不支持", "L40.9"), ("SCC, 切片未證實", "C44.92"), ("切片不支持 mycosis fungoides", "C84.00"), ("mycosis fungoides not supported by biopsy", "C84.00"),
    ("melanoma was not confirmed", "C43.9"), ("biopsy failed to confirm melanoma", "C43.9"),
])
def test_what_the_biopsy_did_not_show(reader, plan, code):
    ticked, asked, denied = _read(reader, plan)
    assert not ticked and code not in asked and denied == {code}


@pytest.mark.parametrize("plan, code", [
    ("psoriasis, not well controlled", "L40.9"), ("eczema 未確診前先擦藥", "L30.9"), ("psoriasis not improved", "L40.9"), ("疥瘡, 未見新病灶", "B86"), ("切片證實 BCC, nose", "C44.311"), ("tinea pedis, KOH not done", "B35.3"),
])
def test_other_negative_words_do_not_deny_it(reader, plan, code):
    assert _read(reader, plan) == ({code}, set(), set())


def test_not_confirmed_yet_is_a_question(reader):
    assert _read(reader, "psoriasis, 尚未確診") == (set(), {"L40.9"}, set())


@pytest.mark.parametrize("plan, codes", [
    ("BCC s/p excision, NED", "Z85.828 C44.91"), ("Hx of Bowen's disease", "Z86.007 D04.9"), ("Hx of MIS, L't cheek", "Z86.006 D03.39"), ("melanoma, NED", "Z85.820 C43.9"), ("Hx of Merkel cell carcinoma", "Z85.821 C4A.9"),
    ("HIV", "B20 Z21"), ("皮膚化膿", "L02.91"),
])
def test_two_ways_to_read_it_are_both_listed_and_not_ticked(reader, plan, codes):
    ticked, asked, denied = _read(reader, plan)
    assert (ticked, asked, denied) == (set(), set(codes.split()), set())


@pytest.mark.parametrize("plan, codes", [
    ("HIV infection, asymptomatic", "Z21"), ("HIV, AIDS", "B20"), ("paronychia with 化膿, s/p I&D", "L03.019 L02.91"), ("DF, NS1(+)", "A90"), ("DF left leg", "D23.72"), ("LC, child A", "K74.60"),
    ("lung cancer, no evidence of disease progression", None),
])
def test_the_words_beside_it_decide(reader, plan, codes):
    ticked, asked, _denied = _read(reader, plan)
    assert ticked == set(codes.split()) if codes else "C34.90" in ticked | asked


@pytest.mark.parametrize("plan", ["Refer GS for LC", "primary lesion: 2cm erythematous plaque", "secondary lesion: scale and crust", "contact bleeding"])
def test_not_a_diagnosis_at_all(reader, plan):
    assert _read(reader, plan) == (set(), set(), set())


@pytest.mark.parametrize("plan, never", [("GB stones, arrange LC", "K74.60"), ("GERD, LC s/p", "K74.60"), ("自費 PRP #2, AGA", "L44.0"), ("自費 PRP #2, AGA", "L41.0")])
def test_an_abbreviation_of_something_else(reader, plan, never):
    assert not any(never in part for part in _read(reader, plan))


@pytest.mark.parametrize("plan, code", [("Clinical impression: SK. Pathology: BCC, nose", "C44.311"), ("Pre-op dx: nevus; pathology: melanoma, left sole", "C43.72")])
def test_the_pathology_counts_not_the_first_impression(reader, plan, code):
    assert _read(reader, plan)[0] == {code}


@pytest.mark.parametrize("typed, code", [
    ("血糖過低", "E16.2"), ("血糖過高", "R73.9"), ("血鈉過低", "E87.1"), ("血鈉過高", "E87.0"), ("血鉀過低", "E87.6"), ("血鉀過高", "E87.5"), ("血壓過低", "I95.9"), ("血小板過高", "D75.839"), ("腳水腫", "R60.0"),
    ("蕁麻診", "L50.9"), ("接觸姓皮膚炎", "L25.9"), ("psoriasiss", "L40.9"), ("remove stitches", "Z48.02"), ("尿酸過高", "E79.0"),
])
def test_searching_finds_what_was_meant(book, reader, typed, code):
    assert Search(book, reader=lambda: reader).find(typed).items[0] == code


@pytest.mark.parametrize("typed, never", [("血脂過低", "D69.6"), ("臉水腫", "N13.30"), ("hypernatrema", "E87.1"), ("大脖子", "M54.2")])
def test_searching_does_not_guess_another_disease(book, reader, typed, never):
    assert never not in Search(book, reader=lambda: reader).find(typed).items
