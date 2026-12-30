# -*- coding: utf-8 -*-
"""F2／F3 自動帶入療程與卡號（使用者 2026-12-30）。用假的 HIS 欄位，資料全是匿名假資料。"""
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main  # noqa: E402
from _his_sources import patch_his  # noqa: E402
from cmuh_common import hotkey_state, photo_course  # noqa: E402
from cmuh_common.his_visit_history import NOT_SEEN, Advice  # noqa: E402

CHART = "20000011"
PRIOR = date.today() - timedelta(days=3)
MEMO = f"UVB: 800 mj/cm2 (35) on ({PRIOR:%Y/%m/%d}) add 50 mj/cm2, MAX: 1500 mj/cm2"


class Clinic:
    """處置欄、卡號欄、醫令；`steps` 記下照什麼順序動到 HIS。"""

    def __init__(self):
        self.memo, self.card, self.chart = MEMO, "", CHART
        self.advice = Advice(2, "0012", "這個療程已照 1 次，這次是第 2 次。")
        self.answer = 0
        self.steps, self.asked, self.warned = [], [], []
        self.kind, self.order_ok, self.writable = "uvb", True, True

    def write_card(self, _hwnd, value):
        self.steps.append("card")
        if self.writable:
            self.card = value
        return 1

    def write_memo(self, _hwnd, text):
        self.steps.append("memo")
        self.memo = text
        return True

    def order(self, code, *, label, set_療程, warn_on_silent_failure):
        self.steps.append((code, set_療程))
        return self.order_ok

    def ask(self, _hwnd, label, advice):
        self.asked.append(advice.reason)
        return self.answer


@pytest.fixture
def clinic(monkeypatch):
    his = Clinic()
    patch_his(monkeypatch, main, "check_stop", lambda: None)
    patch_his(monkeypatch, main, "_show_uvb_warning", lambda _h, title, msg: his.warned.append(title + msg))
    patch_his(monkeypatch, main, "_record_his_action", lambda *a, **k: None)
    patch_his(monkeypatch, main, "_find_hospital_main_window", lambda: 10)
    patch_his(monkeypatch, main, "_read_tmemo_text", lambda _hwnd: his.memo)
    patch_his(monkeypatch, main, "_write_tmemo_text", his.write_memo)
    patch_his(monkeypatch, main, "_script_code_input_adaptive", his.order)
    monkeypatch.setattr(main, "_resolve_phototherapy_disposition", lambda _hwnd: (20, his.kind))
    patch_his(monkeypatch, main, "_find_療程卡號_edit_hwnd", lambda _hwnd: 40)
    monkeypatch.setattr(photo_course, "_wm_gettext_timeout_ex", lambda _hwnd: (his.card, True))
    monkeypatch.setattr(photo_course, "_wm_settext_timeout", his.write_card)
    monkeypatch.setattr(photo_course, "_ask_course", his.ask)
    monkeypatch.setattr(photo_course.HISTORY, "advice", lambda _hwnd, _today: (his.advice, CHART))
    monkeypatch.setattr(photo_course.HISTORY, "chart_on", lambda _hwnd: his.chart)
    photo_course.take_note()
    return his


@pytest.mark.parametrize("key", [main.script_F2_adaptive, main.script_F3_adaptive])
@pytest.mark.parametrize("course", [2, 3])
def test_either_key_uses_the_course_from_the_record(clinic, key, course):
    clinic.advice = Advice(course, "0012", "這個療程已照 5 次。")
    assert key() is True
    assert clinic.steps == ["memo", "card", ("51019", course)]
    assert clinic.card == "0012" and not clinic.asked and "850" in clinic.memo
    title, text, level = photo_course.take_note()
    assert f"療程 {course}" in title and "0012" in text and level == "info"
    assert "0012" not in title                       # 標題會寫進紀錄檔
    assert photo_course.take_note() is None


@pytest.mark.parametrize("answer", [2, 3])
@pytest.mark.parametrize("advice", [Advice(0, "", NOT_SEEN), Advice(1, "", "上一個療程已經結束（照了 6 次）。")])
def test_when_unsure_the_doctor_chooses_and_types_the_card(clinic, advice, answer):
    clinic.advice, clinic.answer = advice, answer
    assert main.script_F2_adaptive() is True
    assert clinic.steps == ["memo", ("51019", answer)] and clinic.card == ""
    assert clinic.asked == [advice.reason]
    title, text, level = photo_course.take_note()
    assert "自己輸入卡號" in title and advice.reason in text and level == "warn"


def test_cancel_changes_nothing(clinic):
    clinic.advice = Advice(0, "", NOT_SEEN)
    assert main.script_F2_adaptive() is False
    assert clinic.steps == [] and clinic.memo == MEMO and photo_course.take_note() is None


def test_f12_while_the_question_is_open_changes_nothing(clinic, monkeypatch):
    clinic.advice, clinic.answer = Advice(0, "", NOT_SEEN), 2

    def stop():
        if clinic.asked:
            raise hotkey_state.SubsystemInterrupted("F12")

    patch_his(monkeypatch, main, "check_stop", stop)
    with pytest.raises(hotkey_state.SubsystemInterrupted):
        main.script_F2_adaptive()
    assert clinic.steps == []


def test_no_question_when_the_dose_stops_anyway(clinic):
    clinic.advice = Advice(0, "", NOT_SEEN)
    clinic.memo = MEMO.replace(f"{PRIOR:%Y/%m/%d}", f"{date.today() - timedelta(days=1):%Y/%m/%d}")
    assert main.script_F2_adaptive() is False
    assert not clinic.asked and clinic.warned


def test_excimer_gets_no_card_and_no_course(clinic, monkeypatch):
    clinic.kind = "pure_excimer"
    clinic.memo = MEMO.replace("UVB", "Excimer")
    identity = []
    patch_his(monkeypatch, main, "_set_身份_自費", lambda value, **_k: identity.append(value) or True)
    assert main.script_F2_adaptive() is True
    assert identity == ["01"] and clinic.steps == ["memo"] and clinic.card == ""
    assert not clinic.asked and photo_course.take_note() is None


def _filled(clinic, word):
    assert main.script_F2_adaptive() is True         # 卡號沒填成不影響醫令
    assert clinic.steps[-1] == ("51019", 2)
    title, text, level = photo_course.take_note()
    assert "自己輸入卡號" in title and word in text and "0012" in text and level == "warn"


def test_a_card_already_there_is_never_overwritten(clinic):
    clinic.card = "0033"
    _filled(clinic, "已經有別的內容")
    assert clinic.card == "0033" and "card" not in clinic.steps


def test_the_same_card_already_there_is_fine(clinic):
    clinic.card = " 0012 "
    assert main.script_F2_adaptive() is True
    assert "card" not in clinic.steps and photo_course.take_note()[2] == "info"


def test_patient_changed_meanwhile(clinic):
    clinic.chart = "20000012"
    _filled(clinic, "換了病人")
    assert clinic.card == ""


def test_card_that_does_not_stick(clinic):
    clinic.writable = False
    _filled(clinic, "讀回來不一樣")


def test_field_missing_or_silent(clinic, monkeypatch):
    monkeypatch.setattr(photo_course, "_wm_gettext_timeout_ex", lambda _hwnd: ("", False))
    _filled(clinic, "讀不到")
    clinic.memo = MEMO
    patch_his(monkeypatch, main, "_find_療程卡號_edit_hwnd", lambda _hwnd: 0)
    _filled(clinic, "找不到卡號欄")


def test_card_wiped_by_the_order_is_noticed(clinic, monkeypatch):
    def order(*_a, **_k):
        clinic.steps.append(("51019", 2))
        clinic.card = ""
        return True

    patch_his(monkeypatch, main, "_script_code_input_adaptive", order)
    _filled(clinic, "內容變了")


def test_failure_while_filling_does_not_stop_the_order_but_f12_does(clinic, monkeypatch):
    def broken(_hwnd):
        raise OSError("20000011")

    monkeypatch.setattr(photo_course.HISTORY, "chart_on", broken)
    _filled(clinic, "發生錯誤")

    def stopped(_hwnd):
        raise hotkey_state.SubsystemInterrupted("F12")

    clinic.memo, clinic.steps = MEMO, []
    monkeypatch.setattr(photo_course.HISTORY, "chart_on", stopped)
    with pytest.raises(hotkey_state.SubsystemInterrupted):
        main.script_F2_adaptive()
    assert clinic.steps == ["memo"]


def test_failed_order_does_not_claim_the_course(clinic):
    clinic.order_ok = False
    assert main.script_F2_adaptive() is False
    assert any("沒有】確認完成" in text for text in clinic.warned)
    assert "療程" not in photo_course.take_note()[0]


def test_no_card_or_chart_in_the_log(clinic, caplog):
    with caplog.at_level(logging.DEBUG):
        main.script_F2_adaptive()
    assert "0012" not in caplog.text and CHART not in caplog.text


def test_question_defaults_to_cancel(monkeypatch):
    shown = []

    class User32:
        def MessageBoxW(self, _owner, text, _title, flags):
            shown.append((text, flags))
            return replies.pop(0)

    monkeypatch.setattr(photo_course.ctypes, "windll", type("Dll", (), {"user32": User32()}), raising=False)
    replies = [6, 7, 2, 0]
    assert [photo_course._ask_course(1, "F2", Advice(0, "", NOT_SEEN)) for _ in range(4)] == [2, 3, 0, 0]
    assert all(flags & 0x200 for _, flags in shown) and "F1" not in shown[0][0]
    replies = [2]
    photo_course._ask_course(1, "F2", Advice(1, "", "上一個療程已經結束。"))
    assert "再按 F1" in shown[-1][0]
