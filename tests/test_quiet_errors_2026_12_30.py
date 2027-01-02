# -*- coding: utf-8 -*-
"""略過的錯誤留一行紀錄：種類和第幾次，不記內容。"""
import ast
import logging
from pathlib import Path

import pytest

from cmuh_common import quiet_errors

SRC = Path(__file__).resolve().parents[1] / "src"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, caplog):
    monkeypatch.setattr(quiet_errors, "_seen", {})
    caplog.set_level(logging.INFO)


def _fail(error, times=1, where="讀視窗文字"):
    for _ in range(times):
        try:
            raise error
        except Exception:
            quiet_errors.note(where)


def test_the_kind_is_written_and_the_content_is_not(caplog):
    _fail(ValueError("王小明 A123 的病歷"))
    _fail(PermissionError(13, "Permission denied", "C:/病人/王小明.txt"))
    assert [one.getMessage() for one in caplog.records] == ["[略過] 讀視窗文字：ValueError（第 1 次）", "[略過] 讀視窗文字：PermissionError 13（第 1 次）"]
    assert not any(one.exc_info for one in caplog.records)


def test_the_same_error_does_not_fill_the_log(caplog):
    _fail(OSError("x"), 1234)
    assert [one.args[-1] for one in caplog.records] == [1, 10, 100, 1000]


def test_noting_never_makes_a_new_error(monkeypatch):
    monkeypatch.setattr(quiet_errors, "logging", None)
    _fail(OSError("x"))


def test_nothing_is_set_up_when_the_program_has_no_log_yet(monkeypatch):
    """第二個會診程式只留一張紙條就結束，不能因為這一行就開始寫紀錄檔。"""
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    _fail(OSError("x"))
    assert root.handlers == []


@pytest.mark.parametrize("name, least", [          # 找卡號欄搬到 photo_course.py，它的那一處跟著過去
    ("main.py", 14), ("cmuh_common/photo_course.py", 2), ("consult_query.py", 16)])
def test_the_place_is_always_a_fixed_text(name, least):
    calls = [node for node in ast.walk(ast.parse((SRC / name).read_text(encoding="utf-8"))) if isinstance(node, ast.Call)
             and ast.unparse(node.func) == "quiet_errors.note"]
    assert len(calls) >= least
    assert all(len(one.args) == 1 and isinstance(one.args[0], ast.Constant) and not one.keywords for one in calls)
