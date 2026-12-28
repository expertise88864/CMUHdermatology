"""各科常用縮寫（`dxcodes/shorthand.py`）：勾了哪一科就認哪一科的意思；好幾種意思全部列出。"""
from datetime import date

import pytest

from dxcodes import notes, search, shorthand, specialty
from dxcodes.book import Book


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return notes.Reader(book)


@pytest.fixture(scope="module")
def find(book):
    return search.Search(book).find


def _sorted(reader, text, *more):
    read = reader.sort_out(f"2026/12/20 {text}", today=date(2026, 12, 23), ticked=(*specialty.DEFAULT, *more))
    return [one.code for one in read.found], [one.code for one in read.doubtful]


def test_every_code_is_official_and_every_specialty_is_on_the_settings_page(book):
    assert shorthand.codes() <= set(book.codes)
    assert set(shorthand.BY_SPECIALTY) | {specialty.EMERGENCY} == set(specialty.NAMES)       # 急診沒有自己的縮寫，只管外傷算第幾次來
    assert sum(map(len, shorthand.BY_SPECIALTY.values())) > 350


@pytest.mark.parametrize("text, more, sure, maybe", [
    ("Diagnosis: AS", (), ["M45.9"], []), ("Diagnosis: AS", ("心臟血管",), [], ["M45.9", "I35.0"]),
    ("Diagnosis: AD", (), ["L20.9"], []), ("Diagnosis: AD", ("神經",), [], ["L20.9", "G30.9"]),
    ("Diagnosis: ERM", ("眼科",), ["H35.379"], []), ("Diagnosis: PPROM", ("婦產",), ["O42.919"], []), ("Diagnosis: ONFH", ("骨科與復健",), ["M87.059"], []),
    ("Diagnosis: SjS", (), ["M35.00"], []), ("Diagnosis: SJS", (), ["L51.1"], []),
    ("Diagnosis: ACD", (), ["L25.9"], []),                              # 皮膚科的意思不受影響
    ("ERM noted", ("眼科",), [], ["H35.379"]),                          # 沒寫明是診斷：列出來但不勾
    ("Diagnosis: no ERM", ("眼科",), [], []),
])
def test_the_ticked_specialties_decide_the_meaning(reader, text, more, sure, maybe):
    found = _sorted(reader, text, *more)
    if text.endswith("ACD"):
        assert found[0] and found[0][0][:3] in ("L23", "L25") and not found[1]
    else:
        assert found == (sure, maybe)


@pytest.mark.parametrize("text", ["PE: clear breathing sound", "MS intact, HE was well", "TR 20 mg", "on CP 3 days", "PR 80"])
def test_two_letters_count_only_where_a_diagnosis_is_stated(reader, text):
    assert _sorted(reader, text, *specialty.NAMES[2:]) == ([], [])


@pytest.mark.parametrize("typed, code, place", [("tfcc", "S63.599A", 0), ("erm", "H35.379", 0), ("ad", "L20.9", 0), ("ad", "G30.9", 5), ("as", "I35.0", 2), ("asd", "F84.0", 2),
                                                ("ns", "N04.9", 1), ("cin3", "D06.9", 0), ("nash", "K75.81", 0), ("crao", "H34.10", 0), ("ckd5", "N18.5", 0)])
def test_the_finder_lists_every_specialty(find, typed, code, place):
    assert code in find(typed).items[:place + 1]


@pytest.mark.parametrize("text, code", [
    ("oral squamous cell carcinoma", "C06.9"), ("esophageal squamous cell carcinoma", "C15.9"), ("SCC, lung", "C34.90"), ("SCC of the larynx", "C32.9"), ("SCC of tonsil", "C09.9"),
    ("CIN III", "D06.9"), ("CIN II", "N87.1"), ("total knee arthroplasty", "Z96.659"), ("acute liver failure", "K72.00"), ("subclinical hypothyroidism", "E02"),
    ("BRVO", "H34.8392"), ("CRAO", "H34.10"), ("NASH", "K75.81"), ("valvular heart disease", "I38"),
])
def test_names_that_used_to_become_another_disease(reader, text, code):
    assert _sorted(reader, f"Diagnosis: {text}") == ([code], [])


@pytest.mark.parametrize("text", ["SCC over right cheek", "SCC of the neck", "SCC of the lip", "SCC with lung metastasis"])
def test_squamous_cell_carcinoma_of_the_skin_stays_skin(reader, text):
    assert _sorted(reader, f"Diagnosis: {text}")[0][0].startswith("C44")
