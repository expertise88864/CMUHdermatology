"""診斷碼：左右與分期、合併碼、同義詞資料、寧可不列也不要給別的病。"""
from datetime import date

import pytest

from dxcodes import catalog
from dxcodes.book import Book
from dxcodes.notes import Reader
from dxcodes.search import Search


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def read(book):
    reader = Reader(book)
    return lambda text, have=(): [one.code for one in reader.read("", text, have=have, today=date(2026, 12, 23))]


@pytest.fixture(scope="module")
def find(book):
    return Search(book).find


@pytest.mark.parametrize("note, code", [
    ("A: right carpal tunnel syndrome", "G56.01"), ("A: knee OA, bilateral", "M17.0"), ("A: 右膝退化性關節炎", "M17.11"), ("A: pressure ulcer sacral stage 3", "L89.153"),
    ("A: stage 2 pressure sore on right heel", "L89.612"), ("A: right breast cancer", "C50.911"), ("A: malignant melanoma, left foot", "C43.72"),
    ("A: chronic leg ulcer, left", "L97.929"), ("A: heel ulcer, right", "L97.419"), ("A: foot ulcer", "L97.509"), ("A: chronic ulcer", "L98.499"),
    ("A: skin ulcer over back", "L98.429"), ("A: dermoid cyst, scalp", "D23.4"), ("A: papilloma, neck", "D23.4"),
])
def test_side_place_and_stage_are_used_when_written(read, note, code):
    assert read(note) == [code]


def test_a_side_that_belongs_to_another_diagnosis_is_not_borrowed(read):
    assert read("A: CTS and right knee OA") == ["G56.00", "M17.11"]


@pytest.mark.parametrize("note, codes", [
    ("DM, CKD stage 3", ["E11.22", "N18.30"]), ("HTN, ESRD", ["I12.0", "N18.6"]), ("HTN, CHF", ["I11.0", "I50.9"]), ("HTN, DM", ["I10", "E11.9"]),
    ("HTN, r/o CKD", ["I10", "N18.9"]),
])
def test_kidney_and_heart_disease_are_combined_with_their_cause(read, note, codes):
    assert sorted(read(note)) == sorted(codes)


def test_codes_already_there_are_not_rewritten(read):
    assert read("HTN, CKD", have=["I10"]) == ["N18.9"]


@pytest.mark.parametrize("note", [
    "A: HIV exposure", "CVA tenderness", "CVA knocking pain", "bad breath", "abdominal gas", "A: heat stroke", "A: chance fracture",
    "A: hypertension in pregnancy", "s/p hip fracture 2015", "A: 接觸疥瘡", "DM education", "HIV 衛教", "exposure to scabies", "A: laryngeal abscess",
])
def test_nothing_is_listed_rather_than_another_disease(read, note):
    codes = read(note)
    assert codes in ([], ["T67.01XA"])


@pytest.mark.parametrize("note, code", [
    ("A: gestational DM", "O24.419"), ("A: steroid induced DM", "E09.9"), ("A: paroxysmal afib", "I48.0"), ("PMH: afib", "I48.91"), ("A: PNH", "D59.5"),
    ("A: Still's disease", "M06.1"), ("A: Wilson's disease", "E83.01"), ("A: Hodgkin's lymphoma", "C81.90"), ("A: hairy cell leukemia", "C91.40"), ("A: gouty tophi", "M1A.9XX1"),
    ("A: penile warts", "A63.0"), ("A: L't hip fracture after fall today, admit", "S72.002A"), ("TB contact", "Z20.1"), ("A: 3rd nerve palsy", "H49.00"), ("A: type II diabetes mellitus", "E11.9"),
    ("A: larynx abscess", "J38.7"), ("A: scleredema", "M34.89"),
])
def test_spellings_and_wrong_diseases_that_were_corrected(read, note, code):
    assert read(note) == [code]


def test_only_dependable_additions_are_used_for_notes(book):
    dependable = {one.name for one in book.more_short if one.sure}
    assert len(book.more_english) > 25000 and len(book.more_chinese) > 1500 and len(book.more_short) > 2500
    assert dependable < {one.name for one in book.more_short} and len(dependable) < 80 and not dependable & {"MS", "PE", "PV", "AD", "OM", "RA", "BP"}
    assert all(code in book.row for part in (book.more_english, book.more_chinese, book.more_short) for one in part for code in one.codes)
    assert not any(one.sure and one.codes[0][0] == "C" for one in book.more_chinese if one.name.endswith("腫瘤") and "惡性" not in one.name)      # 卵巢腫瘤不是卵巢癌


def test_the_finder_takes_several_diagnoses_at_once(find):
    found = find("psoriasis with psoriatic arthritis")
    assert found.items[:2] == ["L40.9", "L40.50"] and "分開找" in found.note
    assert find("HTN, DM").items[:2] == ["I10", "E11.9"] and find("lichen planus and vitiligo").items[:2] == ["L43.9", "L80"]


def test_the_finder_says_when_a_code_has_no_place(find):
    found = find("AK on forehead")
    assert found.items[0] == "L57.0" and "不分部位" in found.note and find("epidermal cyst of the scalp").items[0] == "L72.0"


def test_skin_meanings_come_first_for_abbreviations(find):
    assert [find(short).items[0] for short in ("PV", "AA", "AD", "EM", "TEN")] == ["L10.0", "L63.9", "L20.9", "L51.9", "L51.2"]
    assert "好幾種意思" in find("PV").note and "D45" in find("PV").items


def test_synonyms_from_the_public_lists_are_found(find, read):
    assert find("adiposis dolorosa").items[0] == "E88.2" and read("A: 蜘蛛膜囊腫") == ["G93.0"]


# ── 皮膚科的縮寫 ────────────────────────────────────────────
@pytest.mark.parametrize("text, codes", [
    ("A: PsO", ["L40.9"]), ("A: PSO", []), ("A: SCCIS", ["D04.9"]), ("A: CCCA", ["L66.8"]), ("A: ISK", ["L82.0"]), ("A: DFU", ["E11.621"]), ("A: IgAV", ["D69.0"]),
    ("A: infantile hemangioma", ["D18.01"]), ("A: intrahepatic cholestasis of pregnancy", ["O26.619"]),
    ("A: NF", []), ("A: DN", []), ("A: HLD", []), ("A: CAD", []), ("A: BD", []), ("A: DCM", []),       # 有好幾種意思的不自動猜
])
def test_only_abbreviations_with_one_meaning_are_read(read, text, codes):
    assert read(text) == codes


@pytest.mark.parametrize("short, code", [(short, codes[0]) for short, codes in catalog.SHORT.items()])
def test_the_skin_meaning_of_an_abbreviation_comes_first_with_a_warning(book, find, short, code):
    found = find(short)
    assert found.items[0] in (code, "@" + book.groups[book.row[code]])
    assert len(found.items) == 1 or found.note
