"""整理好的診斷碼存檔後讀回：結果要和重新整理的完全一樣，檔案有任何不對就重做。"""
from __future__ import annotations

import gc
import pickle
import time
from datetime import date
from pathlib import Path

import pytest

from dxcodes import saved
from dxcodes.book import Book
from dxcodes.finer import Finer
from dxcodes.notes import Reader
from dxcodes.search import Search
from main_window import diagnosis_fill as fill

NOTES = ("PH: DM nephropathy, HTN, HBV carrier\n(2026/12/20) A: psoriasis, r/o tinea pedis, IH over left cheek", "A: atopic dermatis, 帶狀疱疹, SK, BCC over nose",
         "P: HTN control", "L/W over right hand 3cm", "左膝擦傷、右足蜂窩性組織炎", "eczema craquele; r/o CTCL; AD; LP", "tinea curis, onychomycosis, 汗皰疹")
WORDS = ("濕疹", "皮膚炎", "psoriasis", "seborr", "L40", "6961", "bcc nose", "糖尿病 腎", "left knee abrasion", "pemphigoid", "氣喘", "骨折")


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> str:
    where = str(tmp_path_factory.mktemp("codes"))
    saved.reader(where)
    assert (Path(where) / saved.NAME).stat().st_size > 1_000_000
    return where


@pytest.fixture()
def no_work(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object) -> None:
        raise AssertionError("又重新整理了一次")
    monkeypatch.setattr(saved, "_fresh", refuse)


@pytest.fixture(scope="module")
def fresh() -> tuple[Book, Reader]:
    book = Book()
    return book, Reader(book)


def test_everything_read_back_is_the_same(folder: str, fresh: tuple[Book, Reader], no_work: None) -> None:
    book, reader = saved.book(folder), saved.reader(folder)
    assert vars(reader).keys() == vars(fresh[1]).keys()
    fresh[0].prepare()
    for name in ("codes", "chinese", "english", "groups", "sites", "row", "members", *Book.FOR_SEARCH):
        assert getattr(book, name) == getattr(fresh[0], name), name
    assert book.edition == fresh[0].edition and book.old(100) == fresh[0].old(100) and book.by_more == fresh[0].by_more


def test_notes_are_read_the_same_way(folder: str, fresh: tuple[Book, Reader], no_work: None) -> None:
    reader = saved.reader(folder)
    for note in NOTES:
        for texts in ((note, "", ""), ("", note, ""), ("", "", note)):
            assert reader.sort_out(*texts, today=date(2026, 12, 27)) == fresh[1].sort_out(*texts, today=date(2026, 12, 27)), texts


def test_searches_find_the_same(folder: str, fresh: tuple[Book, Reader], no_work: None) -> None:
    book, reader = saved.book(folder), saved.reader(folder)
    assert "chinese_text" not in vars(book)                             # 還沒搜尋：搜尋用的表還沒讀
    new, old = Search(book, reader=lambda: reader), Search(fresh[0], reader=lambda: fresh[1])
    for query in WORDS:
        assert new.find(query) == old.find(query), query
    assert "chinese_text" in vars(book)
    assert Finer(book).choices("E11.9", "E11") == Finer(fresh[0]).choices("E11.9", "E11")


@pytest.mark.parametrize("how", ["cut", "changed", "older", "other kind", "missing"])
def test_a_bad_file_is_made_again(tmp_path: Path, folder: str, fresh: tuple[Book, Reader], monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    made: list[str] = []
    monkeypatch.setattr(saved, "_elsewhere", lambda where: made.append(where))               # 另一支程式也沒有做成
    monkeypatch.setattr(saved, "_fresh", lambda path, _key: made.append(path) or fresh[::-1])
    raw = bytearray((Path(folder) / saved.NAME).read_bytes())
    if how == "cut":
        raw = raw[:1_000_000]
    elif how == "changed":
        raw[len(raw) // 60] ^= 1
    elif how == "older":
        monkeypatch.setattr(saved, "_key", lambda: "another version")
    elif how == "other kind":
        monkeypatch.setattr(saved, "_KINDS", {})
    if how != "missing":
        (tmp_path / saved.NAME).write_bytes(raw)
    assert saved.reader(str(tmp_path)) is fresh[1] and made == [str(tmp_path), str(tmp_path / saved.NAME)]


def test_only_our_own_kinds_are_accepted(tmp_path: Path) -> None:
    import io
    with pytest.raises(pickle.UnpicklingError):
        saved._Loader(io.BytesIO(pickle.dumps(Path(tmp_path)))).load()


def test_not_being_able_to_save_still_gives_a_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fresh: tuple[Book, Reader]) -> None:
    def full(*_args: object) -> None:
        raise OSError("磁碟滿了")
    monkeypatch.setattr(saved.os, "replace", full)
    monkeypatch.setattr(saved, "Book", lambda: fresh[0])
    monkeypatch.setattr(saved, "Reader", lambda _book: fresh[1])
    assert saved._fresh(str(tmp_path / saved.NAME), "key") == fresh[::-1]
    assert not list(tmp_path.glob("*.tmp")) and not (tmp_path / saved.NAME).exists()


def test_the_book_is_put_away_when_not_used(folder: str, no_work: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fill, "get_settings_dir", lambda: folder)
    window = type("_App", (fill.DiagnosisFillMixin,), {"KEEP_BOOK": 2.0})()
    assert window._whole_book() is window._whole_book()
    until = time.monotonic() + 20
    while window._code_book is not None and time.monotonic() < until:
        time.sleep(0.05)
    assert window._code_book is None
    assert window._whole_book().row["L40.9"]
    gc.collect()
