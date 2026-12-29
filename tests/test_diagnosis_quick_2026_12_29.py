"""診斷碼的速度：只改「什麼時候做」，不改結果；背景準備時不可以和畫面互相等。"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import tkinter as tk
import types
from datetime import date
from pathlib import Path

import pytest

from dxcodes import quick, saved
from dxcodes.book import Book
from dxcodes.notes import Reader
from dxcodes.search import Search

SRC = Path(__file__).resolve().parents[1] / "src"


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def test_a_rule_is_the_same_as_a_compiled_pattern() -> None:
    lazy, real = quick.rule(r"(?P<side>left|right) (knee)", re.I), re.compile(r"(?P<side>left|right) (knee)", re.I)
    assert (lazy.pattern, lazy.flags & re.I) == (real.pattern, re.I)
    text = "Left knee, right knee"
    assert [m.span() for m in lazy.finditer(text)] == [m.span() for m in real.finditer(text)] and lazy.sub("x", text) == real.sub("x", text)
    assert lazy.groups == real.groups and dict(lazy.groupindex) == dict(real.groupindex) and lazy.findall(text) == real.findall(text)
    with pytest.raises(AttributeError):
        _ = lazy.nothing        # type: ignore[attr-defined]


def test_a_rule_waits_until_it_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[str] = []
    real = re.compile
    monkeypatch.setattr(quick.re, "compile", lambda pattern, flags=0: made.append(pattern) or real(pattern, flags))
    lazy = quick.rule("a+")
    assert not made
    assert lazy.search("baa") and lazy.match("a") and made == ["a+"]


def test_nothing_of_the_note_is_kept(reader: Reader) -> None:
    reader.sort_out("PH: DM, HTN", "left knee swelling", "psoriasis\ntinea pedis", today=date(2026, 12, 28))
    assert not quick._TOLD


def test_nothing_is_kept_when_reading_fails(reader: Reader, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object) -> None:
        quick._TOLD["x",] = 1
        raise RuntimeError
    monkeypatch.setattr(Reader, "_read", broken)
    with pytest.raises(RuntimeError):
        reader.sort_out("", "", "psoriasis")
    assert not quick._TOLD


def test_getting_ready_stops_when_the_button_was_pressed(reader: Reader, monkeypatch: pytest.MonkeyPatch) -> None:
    read: list[tuple[str, ...]] = []
    monkeypatch.setattr(Reader, "sort_out", lambda _self, *note, **_kw: read.append(note))
    reader.warm_up(lambda: len(read) >= 2)
    assert len(read) == 2


def test_misspelled_words_find_the_same_every_time() -> None:
    say = "import sys; sys.path.insert(0, sys.argv[1]); from dxcodes.book import Book; from dxcodes.search import Search; print(Search(Book()).find('varicose veni').items[:5])"
    found = [subprocess.run([sys.executable, "-c", say, str(SRC)], env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, timeout=120, check=True).stdout for seed in ("1", "2")]
    assert found[0] == found[1] and "I83.90" in found[0]


#: 背景讀表時，剛好輪到它收掉舊視窗的東西（tkinter 的變數要主執行緒幫忙才放得掉），主執行緒同時在搜尋。
#: 中間有鎖的話兩邊互相等，程式就卡死（2026-12-29 試做時發生過）
_BOTH = """
import gc, sys, threading, time, tkinter as tk
sys.path.insert(0, sys.argv[1])
from dxcodes import saved
from dxcodes.search import Search
saved.reader(sys.argv[2]); root = tk.Tk(); root.withdraw(); root.update()
book = saved.book(sys.argv[2]); search = Search(book); load = book.later; started = threading.Event()
class Old: pass
box = [tk.StringVar(root, "x")]
def later():
    if threading.current_thread() is not threading.main_thread():
        started.set(); time.sleep(.05); old = Old(); old.me = old; old.var = box.pop(); del old; gc.collect()
    return load()
book.later = later
behind = threading.Thread(target=search.prepare, daemon=True)
def press():
    behind.start(); started.wait(); print(search.find("eczema").items[0], flush=True); root.after(1, wait)
def wait():
    root.after(5, wait) if behind.is_alive() else root.quit()
root.after(1, press); root.mainloop(); print("done", flush=True)
"""


def test_the_screen_and_the_background_never_wait_for_each_other(tmp_path: Path) -> None:
    ran = subprocess.run([sys.executable, "-c", _BOTH, str(SRC), str(tmp_path)], capture_output=True, text=True, timeout=120, check=False)
    if "TclError" in ran.stderr and "done" not in ran.stdout and "display" in ran.stderr:
        pytest.skip("這台沒有畫面")
    assert ran.stdout.split()[-1:] == ["done"], ran.stderr[-600:]


@pytest.mark.parametrize("name", ["terms", "by_term", "_more", "lookup"])
def test_a_table_that_arrived_a_moment_ago_is_used(tmp_path: Path, name: str) -> None:
    """畫面正要自己算的那一刻，背景剛好讀完：用讀好的，不重算也不出錯。"""
    saved.reader(str(tmp_path))
    book = saved.book(str(tmp_path))
    assert book.later is not None
    book.prepare()
    assert vars(Book)[name].func(book) is vars(book)[name]


def test_closing_the_window_stops_a_waiting_search(tk_root: tk.Tk) -> None:
    from cmuh_common import ui_theme as theme
    from main_window.diagnosis_search import SearchBox
    window, go, asked = tk.Toplevel(tk_root), threading.Event(), []
    engine = types.SimpleNamespace(_book=None, prepare=go.wait, find=lambda *a, **k: asked.append(a))
    box = SearchBox(tk.Frame(window), theme.Fonts(tk_root, 1.0), engine, lambda *_picked: None, lambda _busy: None)  # type: ignore[arg-type]
    failed: list[object] = []
    tk_root.report_callback_exception = lambda *bad: failed.append(bad)  # type: ignore[method-assign]
    box._ready()
    box.text.set("eczema")
    timer = box._timer
    assert timer in tk_root.tk.call("after", "info")
    window.destroy()
    assert timer not in tk_root.tk.call("after", "info") and not box._timer
    go.set()
    tk_root.update()
    assert not asked and not failed


def test_search_is_the_same_whether_prepared_before_or_not() -> None:
    before, after = Search(Book()), Search(Book())
    before.prepare()
    for word in ("eczema", "濕疹", "L40", "seborr", "bcc nose"):
        assert before.find(word) == after.find(word)
