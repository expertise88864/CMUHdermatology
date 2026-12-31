# -*- coding: utf-8 -*-
"""輕量化第二批：診斷碼字典省記憶體的存法、另開一支程式整理、沒用過 F6 的電腦先不載入（使用者 2026-12-31）。"""
from __future__ import annotations

import io
import os
import pickle
import random
import subprocess
import sys
import threading
import time
from array import array
from datetime import date
from pathlib import Path
from typing import Any

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from dxcodes import compact, saved  # noqa: E402
from dxcodes.book import Book  # noqa: E402
from dxcodes.notes import _MADE_UP, Reader  # noqa: E402
from main_window import diagnosis_fill as fill, diagnosis_kept  # noqa: E402

LETTERS = "abc def蕁麻疹\ud800-/é"


def _words(count: int, seed: int = 1) -> list[str]:
    rng = random.Random(seed)
    return list({"", *("".join(rng.choices(LETTERS, k=rng.randint(1, 9))) for _ in range(count))})


def _again(x: Any) -> Any:
    return saved._Loader(io.BytesIO(pickle.dumps(x, 5))).load()


# ── 存法：答案和一般的字典、清單一樣 ──
@pytest.mark.parametrize("count", [0, 1, 30, 3000])
def test_a_packed_table_answers_like_a_dictionary(count: int) -> None:
    keys = _words(count)[:count]
    plain = {key: (f"L{n % 7}", n % 3 == 0) for n, key in enumerate(keys)}
    names = {key: key[::-1] for key in keys}
    lists = {key: keys[n:n + n % 5] for n, key in enumerate(keys)}
    table, said, some, there = _again((compact.Table(plain), compact.Names(names), compact.Lists(lists), compact.Packed((key, "") for key in keys)))
    assert len(table) == len(said) == len(some) == len(there) == len(keys)
    for key in [*keys, *_words(400, seed=2), "a\tb", "a\n", "\n", *(key + "x" for key in keys[:50]), *(key[1:] for key in keys[:50])]:
        assert (key in table, table.get(key), key in there) == (key in plain, plain.get(key), key in plain), repr(key)
        assert said.get(key, "?") == names.get(key, "?") and some.get(key, ()) == lists.get(key, ())
    with pytest.raises(KeyError):
        table["沒有這個"]
    with pytest.raises(KeyError):
        said["沒有這個"]


def test_text_that_cannot_be_packed_is_refused() -> None:
    for pair in (("a\tb", ""), ("a\n", ""), ("a", "b\nc")):
        with pytest.raises(ValueError):
            compact.Packed([pair])


def test_a_column_is_like_a_list() -> None:
    plain = _words(200)
    lines = _again(compact.Lines(plain))
    assert list(lines) == plain and len(lines) == len(plain) and lines[3:9] == plain[3:9] and lines[::-7] == plain[::-7]
    assert [lines[n] for n in range(-len(plain), len(plain))] == [plain[n] for n in range(-len(plain), len(plain))]
    for n in (len(plain), -len(plain) - 1):
        with pytest.raises(IndexError):
            lines[n]


def test_names_added_while_reading_win() -> None:
    names, plain = compact.Names({"L40": "乾癬", "L20": "皮膚炎"}), {"L40": "乾癬", "L20": "皮膚炎"}
    for one in (names, plain):
        one["L20"], one["L30"] = "異位性皮膚炎", "濕疹"
        one.update({"L50": "蕁麻疹"})
        one |= {"L51": "多形紅斑"}
        assert one.setdefault("L40", "別的") == "乾癬" and one.setdefault("L52", "結節性紅斑") == "結節性紅斑"
    assert {code: names[code] for code in plain} == plain and all(code in names for code in plain)


def test_long_texts_and_the_last_few_ready_ones() -> None:
    texts = _again(compact.Texts({"L40": ("一\n二", "", "three"), "L41": ("",)}))
    assert texts["L40"] == ("一\n二", "", "three") and texts.get("L41") == ("",) and texts.get("L42", ()) == () and "L42" not in texts
    ready = compact.Recent()
    for n in range(1000):
        ready[n] = n
    assert list(ready) == list(range(1000 - compact.Recent.KEEP, 1000)) and ready[999] == 999


# ── 整本 ──
@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> str:
    """真的開一支程式整理。"""
    where = str(tmp_path_factory.mktemp("codes"))
    saved.make_ready(where)
    return where


@pytest.fixture()
def no_making(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object) -> None:
        raise AssertionError("不該再整理一次")
    monkeypatch.setattr(saved, "_fresh", refuse)
    monkeypatch.setattr(saved, "_elsewhere", refuse)


def test_another_program_makes_the_file_and_notes_read_the_same(folder: str, no_making: None) -> None:
    packed, plain = saved.reader(folder), Reader(Book())
    assert isinstance(vars(packed)["_bags"], compact.Table) and isinstance(vars(plain)["_bags"], dict)
    today = date(2026, 12, 28)
    for note in _MADE_UP:
        for ticked in (("通用", "皮膚科"), ("通用",), ("通用", "骨科與復健", "心臟血管", "血液與腫瘤")):
            assert packed.sort_out(*note, today=today, ticked=ticked) == plain.sort_out(*note, today=today, ticked=ticked), note


def test_the_helpers_still_share_one_table(folder: str, no_making: None) -> None:
    """判讀時補上的名稱要大家都看得到：讀回來不能變成好幾份。"""
    reader: Any = saved.reader(folder)
    assert reader._closer._names is reader._names and reader._closer._narrow is reader._narrow and reader._sure._again is reader._again
    assert isinstance(reader._corpus_starts, array)


def test_a_file_of_this_version_is_not_made_again(folder: str, no_making: None) -> None:
    saved.make_ready(folder)


@pytest.mark.parametrize("bad", ["missing", "older", "nonsense"])
def test_only_the_file_is_made_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    asked: list[str] = []
    monkeypatch.setattr(saved, "_elsewhere", asked.append)
    monkeypatch.setattr(saved, "_load", lambda *_a: pytest.fail("不必讀進來"))
    if bad == "older":
        (tmp_path / saved.NAME).write_bytes(saved._MAGIC + b'{"key": "old", "parts": {}}\n')
    elif bad == "nonsense":
        (tmp_path / saved.NAME).write_bytes(saved._MAGIC + b"\xff\xfe")
    saved.make_ready(str(tmp_path))
    assert asked == [str(tmp_path)]


class _Helper:
    """假的另一支程式：問幾次以後才做完。"""
    def __init__(self, polls: int) -> None:
        self.pid, self.polls, self.killed = 4321, polls, False

    def poll(self) -> int | None:
        self.polls -= 1
        return None if self.polls > 0 else 0            # 叫它結束以後，Windows 還要一下子

    def kill(self) -> None:
        if self.killed:
            raise PermissionError("正在結束")
        self.killed = True

    def wait(self, timeout: float) -> int:
        raise subprocess.TimeoutExpired("helper", timeout)


@pytest.fixture()
def helper(monkeypatch: pytest.MonkeyPatch) -> tuple[_Helper, list[Any], list[int]]:
    one, started, raised = _Helper(5), [], []
    monkeypatch.setattr(saved.subprocess, "Popen", lambda *a, **k: started.append((a, k)) or one)
    monkeypatch.setattr(saved, "_normal_priority", raised.append)
    monkeypatch.setattr(saved, "_HURRY", threading.Event())
    monkeypatch.setattr(saved.time, "sleep", lambda _s: None)
    return one, started, raised


def test_the_helper_is_quiet_and_only_hurries_when_somebody_waits(tmp_path: Path, helper: Any) -> None:
    one, started, raised = helper
    saved._elsewhere(str(tmp_path))
    (command,), options = started[0]
    assert options["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    assert command[0] == sys.executable and [os.path.normpath(p) for p in command[-2:]] == [os.path.normpath(SRC), str(tmp_path)] and not raised
    one.polls = 5
    saved.hurry()
    saved._elsewhere(str(tmp_path))
    assert raised == [4321] and not one.killed


def test_a_helper_that_never_ends_is_stopped(tmp_path: Path, helper: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    helper[0].polls = 10 ** 9
    now = iter(range(0, 10 ** 6, 50))
    monkeypatch.setattr(saved.time, "monotonic", lambda: next(now))
    saved._elsewhere(str(tmp_path))                     # 關不掉也要回來，由呼叫的人自己整理
    assert helper[0].killed and next(now) < 1000


def test_without_a_helper_it_is_made_here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_a: object, **_k: object) -> None:
        raise PermissionError("防毒軟體")
    monkeypatch.setattr(saved.subprocess, "Popen", blocked)
    monkeypatch.setattr(saved, "_fresh", lambda *_a: ("自己做的", None))
    assert saved.reader(str(tmp_path)) == "自己做的"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 的優先等級")
def test_the_real_helper_can_be_hurried() -> None:
    import psutil
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    try:
        saved._normal_priority(child.pid)
        assert psutil.Process(child.pid).nice() == psutil.NORMAL_PRIORITY_CLASS
    finally:
        child.communicate(b"\n", timeout=20)
    saved._normal_priority(child.pid)                       # 已經結束了：不出錯


# ── 沒用過 F6 的電腦 ──
@pytest.fixture()
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[str]]:
    did: list[str] = []
    monkeypatch.setattr(fill, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(fill, "get_settings_dir", lambda: str(tmp_path))
    monkeypatch.setattr(saved, "make_ready", lambda _folder: did.append("只準備檔案"))
    monkeypatch.setattr(saved, "reader", lambda _folder: did.append("讀進來") or type("R", (), {"warm_up": lambda *_a: did.append("暖身")})())
    return type("_App", (fill.DiagnosisFillMixin,), {})(), did


def _wait_for(did: list[str], count: int) -> None:
    until = time.monotonic() + 20
    while len(did) < count and time.monotonic() < until:
        time.sleep(0.01)


def test_a_computer_that_never_used_it_only_keeps_the_file_ready(app: Any) -> None:
    window, did = app
    window._prepare_diagnoses()
    _wait_for(did, 1)
    assert did == ["只準備檔案"] and window._note_reader is None


def test_after_the_first_press_it_is_read_early(app: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    window, did = app
    monkeypatch.setattr(saved, "_HURRY", threading.Event())
    monkeypatch.setattr(fill.his_diagnosis, "read_chart", lambda: (_ for _ in ()).throw(fill.Stopped("沒有開病歷")))
    window._whole_book = lambda: None
    window._show_notice = lambda *_a, **_k: None
    window._fill_diagnoses_now()
    assert os.path.exists(tmp_path / window.KEPT_FILE) and saved._HURRY.is_set() and diagnosis_kept.load(str(tmp_path / window.KEPT_FILE)) == {}
    window._prepare_diagnoses()
    _wait_for(did, 2)
    assert did == ["讀進來", "暖身"]


def test_the_counts_of_before_are_not_emptied(tmp_path: Path) -> None:
    path = str(tmp_path / "kept.json")
    diagnosis_kept._save(path, {"L40.9": (6, 2)})
    diagnosis_kept.begin(path)
    assert diagnosis_kept.load(path) == {"L40.9": (6, 2)}
