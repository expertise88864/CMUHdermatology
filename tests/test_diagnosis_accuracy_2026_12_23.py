"""診斷碼對得準不準：醫師會寫的病名（英文、中文、縮寫、拼錯的）有沒有對到正確的代碼。

`data/diagnosis_terms.tsv` 一行一題：病名、可以接受的代碼開頭。題目是自己編的，沒有病人資料。
漏掉一個縮寫不會讓測試失敗，但整體不可以退步；改了俗名表或索引之後，看失敗訊息就知道是哪些。
"""
from datetime import date
from pathlib import Path

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader
from dxcodes.search import Search

DATA = Path(__file__).parent / "data"
TERMS = [(name, tuple(codes.split())) for name, codes in
         (line.split("\t") for line in (DATA / "diagnosis_terms.tsv").read_text(encoding="utf-8").splitlines())]
TODAY = date(2026, 12, 23)
PARTS = 4


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def test_the_note_reader_finds_the_right_code(reader):
    wrong = []
    asked = ("hepatitis B", "HBV", "HCV", "B型肝炎", "C型肝炎")              # 沒寫慢性：列出來、不勾（使用者定案 2026-12-26）
    for name in asked:
        reading = reader.sort_out("", f"A: {name}", today=TODAY)
        assert not reading.found and {one.code[:3] for one in reading.doubtful} == {"B18", "B19"}, name
    either = ("HIV", "HIV infection")                                      # 沒寫有沒有症狀：B20、Z21 都列（使用者定案 2026-12-28）
    for name in either:
        reading = reader.sort_out("", f"A: {name}", today=TODAY)
        assert not reading.found and {one.code for one in reading.doubtful} == {"B20", "Z21"}, name
    both = {"新冠肺炎": ["U07.1", "J12.82"], "septic shock": ["A41.9", "R65.21"]}                # 官方規定兩個代碼一起寫
    for name, pair in both.items():
        assert [one.code for one in reader.read("", f"A: {name}", today=TODAY)] == pair, name
    # 沒寫是剛受傷還是追蹤：第七碼 A、D 都列，不先勾
    broken = ("hip fracture", "distal radius fracture", "ACL tear", "meniscus tear", "compartment syndrome", "nondisplaced fracture of left patella")
    for name in broken:
        reading = reader.sort_out("", f"A: {name}", today=TODAY)
        assert not reading.found and [one.code[-1] for one in reading.doubtful] == ["A", "D"], name
    for name, codes in TERMS:
        if name in asked + either + tuple(both) + broken:
            continue
        found = [one.code for one in reader.read("", f"A: {name}", today=TODAY)]
        if len(found) != 1 or not found[0].startswith(codes):
            wrong.append((name, codes, found))
    assert len(wrong) <= len(TERMS) * 0.009, wrong


@pytest.mark.parametrize("part", range(PARTS))
def test_the_finder_puts_the_right_code_first(book, part):
    search, wrong, terms = Search(book), [], TERMS[part::PARTS]
    for name, codes in terms:
        first = search.find(name).items[:1]
        members = [book.codes[n] for n in book.members[first[0][1:]]] if first and first[0][0] == "@" else first
        if not any(code.startswith(codes) for code in members):
            wrong.append((name, codes, first))
    assert len(wrong) <= len(terms) * 0.03, wrong


def test_ordinary_sentences_are_not_diagnoses(reader):
    """外觀描述、藥物、檢查、衛教不可以變成診斷；寫在現在病史或徵候都一樣。"""
    for line in (DATA / "ordinary_notes.txt").read_text(encoding="utf-8").splitlines():
        assert reader.read(line, line, today=TODAY) == [], line


@pytest.mark.parametrize("note, code", [
    ("hemorrhagic stroke", "I61.9"), ("ischemic stroke", "I63.9"), ("thyroid storm", "E05.91"), ("NSTEMI", "I21.4"), ("old MI", "I25.2"),
    ("type 1 DM", "E10.9"), ("DM neuropathy", "E11.40"), ("慢性B型肝炎", "B18.1"), ("維生素D缺乏", "E55.9"), ("Sjögren syndrome", "M35.00"),
    ("C. difficile colitis", "A04.72"), ("psoriasis vulgairs", "L40.0"), ("cancer of the testis", "C62.90"),
])
def test_words_that_change_the_diagnosis_are_not_dropped(reader, note, code):
    assert [one.code for one in reader.read("", f"A: {note}", today=TODAY)] == [code]


def test_symptoms_and_ambiguous_abbreviations_need_a_diagnosis_label(reader):
    for word in ("hematuria", "AR", "MS", "HS", "TEN", "corn"):
        assert reader.read(f"{word} was mentioned", f"{word} noted", today=TODAY) == [], word
        assert len(reader.read("", f"A: {word}", today=TODAY)) == 1, word


def test_the_finder_understands_an_english_body_part(book):
    found = Search(book).find("cellulitis of left leg").items
    assert found and all(code.startswith("L03") for code in found) and "L03.116" in found
