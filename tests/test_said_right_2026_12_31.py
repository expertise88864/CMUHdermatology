"""診斷碼：勾錯的說法、快查找不到或列錯的說法（使用者 2026-12-31 同意的第一批）。"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dxcodes.book import Book  # noqa: E402
from dxcodes.notes import Reader  # noqa: E402
from dxcodes.search import Search  # noqa: E402

ALL = ("通用", "皮膚科", "內分泌與代謝", "心臟血管", "胸腔", "腸胃肝膽", "腎臟泌尿", "神經", "精神", "骨科與復健", "風濕免疫", "眼科",
       "耳鼻喉", "婦產", "血液與腫瘤", "感染", "家醫與老年", "兒科與先天", "急診")


@pytest.fixture(scope="module")
def book() -> Book:
    return Book()


@pytest.fixture(scope="module")
def reader(book: Book) -> Reader:
    return Reader(book)


@pytest.fixture(scope="module")
def search(book: Book, reader: Reader) -> Search:
    return Search(book, reader=lambda: reader)


def _read(reader: Reader, text: str) -> tuple[list[str], list[str]]:
    """（先勾的, 只列出的）。"""
    out = reader.sort_out("", "", "Dx: " + text, today=date(2026, 12, 28), ticked=ALL)
    return [one.code for one in out.found if not one.spare], [one.code for one in out.found if one.spare] + [one.code for one in out.doubtful]


@pytest.mark.parametrize("text, code", [
    ("psoriasis arthritis", "L40.50"), ("psoriasis arthropathy", "L40.50"),
    ("偏頭痛重積狀態", "G43.901"), ("偏頭痛持續狀態", "G43.901"), ("migraine with status migrainosus", "G43.901"),
    ("chronic migraine with status migrainosus", "G43.701"), ("intractable migraine with status migrainosus", "G43.911"),
    ("DM with hypoglycemic coma", "E11.641"), ("T1DM with hypoglycemic coma", "E10.641"), ("第一型糖尿病併低血糖昏迷", "E10.641"),
    ("narcolepsy with cataplexy", "G47.411"), ("猝睡症併猝倒", "G47.411"),
    ("足廯", "B35.3"), ("乾廯", "L40.9"), ("荨麻疹", "L50.9"),
])
def test_the_right_code_is_ticked(reader: Reader, text: str, code: str) -> None:
    assert _read(reader, text)[0] == [code]


@pytest.mark.parametrize("text, code", [
    ("頑固性偏頭痛重積狀態", "G43.911"), ("慢性偏頭痛持續狀態", "G43.701"), ("偏頭痛重積狀態，有預兆", "G43.101"),
    ("chronic migraine with status migrainosus, intractable", "G43.711"), ("migraine with aura, intractable", "G43.119"), ("慢性偏頭痛", "G43.709"),
])
def test_a_migraine_that_goes_on_stays_so(reader: Reader, text: str, code: str) -> None:
    """神經內科會依旁邊的字換成更細的代碼；病名自己寫的「重積」「頑固」不能弄丟。"""
    found = reader.sort_out("", "", f"Dx: {text}", today=date(2026, 12, 28), ticked=("通用", "神經")).found
    assert [one.code for one in found] == [code]


@pytest.mark.parametrize("text, codes", [
    ("糖尿病昏迷", {"E11.01", "E11.11", "E11.641"}), ("diabetic coma", {"E11.01", "E11.11", "E11.641"}),
    ("糖尿病合併昏迷", {"E11.01", "E11.11", "E11.641"}), ("第一型糖尿病昏迷", {"E10.11", "E10.641"}),
    ("第一型糖尿病合併昏迷", {"E10.11", "E10.641"}), ("Type 1 DM with coma", {"E10.11", "E10.641"}), ("T1DM with coma", {"E10.11", "E10.641"}),
    ("type 1 diabetic coma", {"E10.11", "E10.641"}), ("T2DM with coma", {"E11.01", "E11.11", "E11.641"}), ("病患第二型糖尿病合併昏迷", {"E11.01", "E11.11", "E11.641"}),

    ("cataplexy", {"G47.411"}), ("蜂螫傷", {"T63.441A", "T63.451A", "T63.461A"}), ("貓咬傷", {"T14.8XXA"}),
])
def test_what_is_not_certain_is_only_listed(reader: Reader, text: str, codes: set[str]) -> None:
    ticked, listed = _read(reader, text)
    assert ticked == [] and set(listed) == codes


@pytest.mark.parametrize("head", ["", "A: ", "Dx: ", "Imp: ", "Impression: ", "診斷："])
@pytest.mark.parametrize("text, code", [("蜂螫傷", "T63.441A"), ("snake bite", "T63.001A"), ("dog bite", "T14.8XXA")])
def test_a_bite_or_sting_is_listed_under_any_heading(reader: Reader, head: str, text: str, code: str) -> None:
    out = reader.sort_out("", "", head + text, today=date(2026, 12, 28), ticked=ALL)
    assert not [one for one in out.found if not one.spare] and code in [one.code for one in out.doubtful]


@pytest.mark.parametrize("text, code", [
    ("左側乳癌", "C50.912"), ("左側肺癌", "C34.92"), ("右側腎癌", "C64.1"), ("左側足癬", "B35.3"), ("足廯", "B35.3"), ("頭廯", "B35.0"),
    ("左肩旋轉肌腱撕裂", "M75.102"), ("右腳大拇趾甲溝炎", "L03.031"), ("左腳大拇趾甲溝炎", "L03.032"), ("右小腿蜂窩性組織炎", "L03.115"),
    ("膝痛", "M25.569"), ("右膝疼痛", "M25.561"), ("左膝痛", "M25.562"), ("肩痛", "M25.519"), ("暈眩", "R42"), ("乾咳", "R05.9"),
    ("嬰兒腹絞痛", "R10.83"), ("白班", "L80"), ("荨麻疹", "L50.9"), ("蜂螫", "T63.441A"), ("狗咬傷", "T14.8XXA"),
])
def test_the_search_box_finds_it_first(search: Search, text: str, code: str) -> None:
    assert search.find(text).items[0] == code


@pytest.mark.parametrize("text, code", [
    ("鉛中毒", "T56.0X1A"), ("砷中毒", "T57.0X1A"), ("汞中毒", "T56.1X1A"), ("水銀中毒", "T56.1X1A"), ("魚中毒", "T61.91XA"),
    ("snake bite", "T63.001A"), ("一氧化碳中毒", "T58.91XA"), ("carbon monoxide poisoning", "T58.91XA"), ("tobacco poisoning", "T65.211A"),
])
def test_a_poisoning_is_an_accident_unless_it_says_otherwise(search: Search, text: str, code: str) -> None:
    assert search.find(text).items[0] == code


def test_no_everyday_word_leads_to_an_assault(book: Book) -> None:
    """說法裡沒有寫是被人害的，就不可以對到「他人加害」（X 後面的 3）。"""
    names = dict(zip(book.codes, book.english, strict=True))
    wrong = [text for text in ("lead poisoning", "mercury poisoning", "arsenic poisoning", "fish poisoning", "seafood poisoning", "alcohol poisoning")
             for one in Search(book).find(text).items[:1] if "assault" in names[one].lower()]
    assert wrong == []
