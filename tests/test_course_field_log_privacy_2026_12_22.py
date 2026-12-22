# -*- coding: utf-8 -*-
"""療程欄定位錯時,讀到的內容可能是姓名/病歷號 → 一般 log 只記長度。"""
import logging

import pytest

import main

WRONG_FIELD = "王小明1234567"


@pytest.fixture
def course_field(monkeypatch):
    monkeypatch.setattr(main, "_find_療程_edit_hwnd", lambda _h: 11)
    monkeypatch.setattr(main, "_show_uvb_warning", lambda *_a, **_k: None)
    monkeypatch.setattr(main, "_record_his_action", lambda *_a, **_k: None)


def test_original_value_is_logged_as_length_only(course_field, monkeypatch, caplog):
    monkeypatch.setattr(main, "_wm_gettext_timeout_ex", lambda _h: (WRONG_FIELD, True))
    monkeypatch.setattr(main, "_wm_settext_timeout",
                        lambda *_a: pytest.fail("原值不像療程時不可寫入"))
    with caplog.at_level(logging.DEBUG):
        assert main._set_療程_only(1, 2, label="F1") is False
    assert WRONG_FIELD not in caplog.text
    assert f"長度={len(WRONG_FIELD)}" in caplog.text


def test_read_back_value_is_logged_as_length_only(course_field, monkeypatch, caplog):
    monkeypatch.setattr(main, "_wm_gettext_timeout_ex", lambda _h: ("1", True))
    monkeypatch.setattr(main, "_wm_settext_timeout", lambda *_a: 1)
    monkeypatch.setattr(main, "_read_tmemo_text", lambda _h: WRONG_FIELD)
    with caplog.at_level(logging.DEBUG):
        assert main._set_療程_only(1, 2, label="F1") is False
    assert WRONG_FIELD not in caplog.text
    assert f"長度={len(WRONG_FIELD)}" in caplog.text
