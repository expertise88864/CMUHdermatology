"""2026-12-28：搜尋改用索引，答案要和逐列看完全相同；整理資料只做一次；手寫的代碼都在官方清單裡。"""
import importlib.util
import threading
import time
from pathlib import Path

import pytest

from dxcodes import saved, sites
from dxcodes.book import Book
from dxcodes.lookup import between
from dxcodes.notes import Reader
from dxcodes.search import Search
from main_window import diagnosis_fill as fill

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def book():
    return Book()


# ── 逐列看的寫法：當作標準答案 ──
def _codes(book, token):
    plain = token.replace(".", "")
    found = {n: int(code != plain) for n, code in enumerate(book.plain) if code.startswith(plain)} if token[0].isalpha() else {}
    if token[0].isdigit():
        for n, text in enumerate(book.old_text):
            if f" {plain}" in text:
                found.setdefault(n, 0 if f" {plain} " in text + " " else 1)
    return found


def _latin(book, token):
    found = {n: 0 if f"| {token} |" in text else 1 if f" {token} " in text else 2 for n, text in enumerate(book.latin_text) if f" {token}" in text}
    return {n: far for n, far in found.items() if far < 2} if len(token) < 4 and 0 in found.values() else found


def _chinese(book, token):
    found = {}
    for n, text in enumerate(book.chinese_text):
        if token in text:
            own = text[:text.index("||")] + "|"
            found[n] = 0 if f"|{token}|" in own else 1 if token in own else 4
    return found


def _site(book, token, wanted, main):
    found = {}
    for n, (mask, text) in enumerate(zip(book.sites, book.chinese_text, strict=True)):
        if mask & wanted:
            found[n] = 2 if not mask & main else 0 if token in text else 1
        elif not mask and token in text:
            found[n] = 1
    return found


@pytest.mark.parametrize("token", ["l40", "l40.0", "c44.3", "s61", "z99"])
def test_codes_are_found_like_before(book, token):
    assert Search(book)._codes(token) == _codes(book, token) != {}


@pytest.mark.parametrize("token", ["696", "696.1", "250.0", "998"])
def test_old_codes_are_found_like_before(book, token):
    assert Search(book)._codes(token) == _codes(book, token)


@pytest.mark.parametrize("token", ["psoriasis", "psor", "ad", "ak", "of", "derm", "7", "zzzz", "carcinoma"])
def test_english_words_are_found_like_before(book, token):
    assert Search(book)._latin(token) == _latin(book, token)


@pytest.mark.parametrize("token", ["癬", "乾癬", "皮膚炎", "糖尿病", "濕疹", "龘", "未明示"])
def test_chinese_words_are_found_like_before(book, token):
    assert Search(book)._chinese(token) == _chinese(book, token)


@pytest.mark.parametrize("token", ["右手", "左足", "臉", "鼻子", "背", "足趾", "左腿"])
def test_places_are_found_like_before(book, token):
    wanted, main = sites.from_word(token)
    assert wanted and Search(book)._site(token, wanted, main) == _site(book, token, wanted, main)


def test_the_codes_are_in_order(book):
    """`between` 用二分法找，順序錯了就會漏。"""
    assert book.plain == sorted(book.plain) and book.plain[slice(*between(book.plain, "l40"))] == [one for one in book.plain if one.startswith("l40")]


def test_remembering_words_does_not_change_the_answer(book):
    search = Search(book)
    first = [search.find(query) for query in ("psoriasis scalp", "psoriasis", "右腳 蜂窩組織炎", "蜂窩組織炎")]
    assert first == [search.find(query) for query in ("psoriasis scalp", "psoriasis", "右腳 蜂窩組織炎", "蜂窩組織炎")] == [Search(book).find(query) for query in ("psoriasis scalp", "psoriasis", "右腳 蜂窩組織炎", "蜂窩組織炎")]


# ── 整理一次就好 ──
def test_two_askers_make_the_file_only_once(tmp_path, monkeypatch, book):
    made, reader = [], Reader(book)
    book.prepare()

    def slow(path, key):
        made.append(1)
        time.sleep(0.3)
        saved._save(path, key, vars(reader), book)
        return reader, book
    monkeypatch.setattr(saved, "_elsewhere", lambda folder: None)
    monkeypatch.setattr(saved, "_fresh", slow)
    got = []
    both = [threading.Thread(target=lambda ask=ask: got.append(ask(str(tmp_path)))) for ask in (saved.reader, saved.book)]
    for one in both:
        one.start()
    for one in both:
        one.join(30)
    assert len(got) == 2 and made == [1]


def test_the_search_in_the_window_is_kept_with_the_book(tmp_path, monkeypatch, book):
    monkeypatch.setattr(fill, "get_conf_path", lambda name: str(tmp_path / name))
    window = type("_App", (fill.DiagnosisFillMixin,), {"threshold_settings": {}, "_whole_book": lambda self: self.book})()
    window.book = book
    first = window._code_search()
    assert window._code_search() is first
    window.book = Book()
    assert window._code_search() is not first


# ── 換年度清單 ──
@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("diagnosis_check", ROOT / "tools/diagnosis_codes/check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_code_written_by_hand_is_official(book, check):
    assert check.missing(book.codes) == []


def test_all_the_codes_that_are_gone_are_listed_at_once(book, check):
    gone = {"L40.0", "L20.9", "B35.3"}
    said = check.missing([code for code in book.codes if code not in gone])
    assert all(any(code in line for line in said) for code in gone)
    split = check.missing([*(code for code in book.codes if code != "L40.0"), "L40.01"])
    assert any("L40.0 已經分得更細" in line for line in split)


def test_no_new_disagreement_between_the_tables(check):
    """同一個病名在兩張表寫了對不上的代碼：確認是故意的，再執行 `check.py --agree`。"""
    assert set(check.disagreeing()) <= set(check.AGREED.read_text(encoding="utf-8").splitlines())
    assert check.useless() == []


def test_the_packed_words_are_the_reviewed_texts() -> None:
    from pathlib import Path

    from dxcodes import tables
    folder = Path(__file__).resolve().parents[1] / "tools" / "diagnosis_codes" / "words"
    written = [(folder / f"{name}.txt").read_text(encoding="utf-8").strip() for name in ("names", "names_many", "eyeent", "eyeent_many", "clinics")]
    assert list(tables.reviewed()) == written, "改了 words/ 之後要跑 tools/diagnosis_codes/pack_words.py"
