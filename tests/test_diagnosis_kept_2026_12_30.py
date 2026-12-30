"""F6 先勾好的診斷碼，醫師留下還是取消：只在這台電腦記代碼和次數。"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from tkinter import ttk

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cmuh_common import ui_theme as theme
from main_window import diagnosis_kept as kept
from main_window.diagnosis_fill import Option


def row(code: str, ticked: bool = True, place: int | None = None, text: str = "") -> Option:
    return Option(code, "名稱", text, place, ticked)


def test_only_what_was_ticked_beforehand_is_counted(tmp_path):
    path = str(tmp_path / "kept.json")
    offered = [row("L40.9", place=0), row("L30.9", text="病歷原文"), row("I10"), row("E11.9", ticked=False), row("L03.90")]
    answer = [row("L40.9", False, 0), row("L30.9"), row("I10", False), row("E11.9"), row("L03.115"), row("B35.1")]
    kept.record(path, offered, answer)
    kept.record(path, offered, offered)
    assert kept.load(path) == {"L30.9": (2, 0), "I10": (2, 1), "L03.90": (2, 1)}
    assert set(json.loads(Path(path).read_text(encoding="utf-8"))) == {"L30.9", "I10", "L03.90"}     # 只有代碼，沒有病歷的字


def test_cancelling_or_nothing_ticked_writes_nothing(tmp_path):
    path = tmp_path / "kept.json"
    kept.record(str(path), [row("L30.9")], [])
    kept.record(str(path), [row("L30.9", False)], [row("L30.9")])
    assert not path.exists()


def test_a_damaged_file_or_a_full_disk_never_stops_the_filling(tmp_path, monkeypatch):
    path = tmp_path / "kept.json"
    path.write_text('{"L30.9": [7, 2], "I10": "x", "B02.9": [1], "E11.9": null}', encoding="utf-8")
    assert kept.load(str(path)) == {"L30.9": (7, 2)}

    def full(*_a, **_k):
        raise OSError("disk")
    monkeypatch.setattr(kept, "atomic_write_json", full)
    kept.record(str(path), [row("L30.9")], [row("L30.9")])


def test_the_often_undone_come_first_and_rare_ones_are_hidden(tmp_path):
    path = tmp_path / "kept.json"
    path.write_text(json.dumps({"L30.9": [40, 2], "I10": [10, 6], "E11.9": [4, 4], "L40.9": [5, 0]}), encoding="utf-8")
    assert [one.code for one in kept.often_undone(str(path))] == ["I10", "L30.9", "L40.9"]


@pytest.mark.parametrize("counts", [{}, {f"L{n}.0": [5 + n, n % 5] for n in range(20, 40)}])
def test_the_window_opens_with_and_without_counts(tk_root, tmp_path, counts):
    path = tmp_path / "kept.json"
    path.write_text(json.dumps(counts), encoding="utf-8")
    window = kept.KeptDialog(tk_root, theme.Fonts(tk_root, 1.0), str(path), lambda codes: [f"病名{code}" for code in codes])
    try:
        words = [str(one.cget("text")) for one in _labels(window)]
        assert any(word.startswith("次數還不夠") for word in words) is not bool(counts)
        assert ("另外還有 8 個。" in words) is bool(counts)
    finally:
        window.destroy()


def _labels(parent) -> list[ttk.Label]:
    return [one for child in parent.winfo_children() for one in ([child] if isinstance(child, ttk.Label) else _labels(child))]
