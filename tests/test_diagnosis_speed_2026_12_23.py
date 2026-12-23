"""診斷碼快查：視窗先出現再讀資料；換成較快的寫法後，整理出來的內容要和原本一樣。"""
import re
import tkinter as tk
import unicodedata

import pytest

from dxcodes import words
from dxcodes.book import Book
from dxcodes.usage import Usage
from dxcodes.window import DiagnosisWindow


@pytest.fixture(scope="module")
def book():
    return Book()


def _latin(text):
    text = "\n".join(unicodedata.normalize("NFKD", line).replace("\u0301", "") for line in text.split("\n"))
    text = re.sub(r"[^a-z0-9\n|]+", " ", re.sub(r"['’]s\b", "", text.lower()))
    return re.sub(" +", " ", f" {text.replace('|', ' | ').replace(chr(10), ' ' + chr(10) + ' ')} ")


def test_english_is_tidied_as_before(book):
    for text in ("\n".join(f"|{name}|" for name in book.english), "Sjögren’s, café—au lait  (α-1)\n|ÅB|", ""):
        assert words.latin(text) == _latin(text)


def test_chinese_is_tidied_as_before(book):
    text = "\n".join(f"|{name}|" for name in book.chinese) + "\n|Ａ型 α（肝炎）Ⅱ、B-12|"
    assert words.chinese(text) == words._unified(re.sub(r"[^\u4e00-\u9fff\n|]+", "", text))


def test_codes_are_tidied_one_by_one(book):
    assert book.plain == [code.replace(".", "").lower() for code in book.codes]
    assert book.old_text == [" " + old.replace(".", "").replace("=", "").lower() for old in book._old]


def test_the_window_is_drawn_before_the_codes_are_read(tmp_path, book):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("沒有桌面")
    try:
        asked = []

        def load():
            asked.append(True)
            return book
        window = DiagnosisWindow(root, Usage(str(tmp_path / "usage.json")), lambda _s: True, load)
        assert not asked and window.book is None
        done = tk.BooleanVar(root)
        root.after(20_000, lambda: done.set(True))
        window.list.show = (lambda old: lambda *a, **k: (old(*a, **k), done.set(True))[0])(window.list.show)
        root.wait_variable(done)
        assert asked and window.book is book
    finally:
        root.destroy()
