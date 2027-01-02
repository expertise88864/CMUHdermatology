# -*- coding: utf-8 -*-
"""F9／F10 不固定停頓，改成確認 HIS 好了就走（使用者 2026-12-30）；沒確認到就不送出。"""
import inspect
import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import main  # noqa: E402
from cmuh_common import his_consent as consent, hotkey_state  # noqa: E402


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(consent.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(consent.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    monkeypatch.setattr(consent, "check_stop", lambda: None)
    return now


def test_ready_at_once_costs_nothing(clock):
    assert consent.wait_until(lambda: True, 3)
    assert clock[0] == 100.0


def test_it_goes_on_as_soon_as_it_is_ready_and_gives_up_in_time(clock):
    assert consent.wait_until(lambda: clock[0] >= 100.5, 3)
    assert clock[0] < 100.55
    assert not consent.wait_until(lambda: False, 1)
    assert clock[0] < 101.6


def test_f12_stops_the_wait(monkeypatch):
    def stop():
        raise hotkey_state.SubsystemInterrupted("F12")

    monkeypatch.setattr(consent, "check_stop", stop)
    with pytest.raises(hotkey_state.SubsystemInterrupted):
        consent.wait_until(lambda: True, 1)


def test_settle_waits_for_his_to_answer(clock, monkeypatch, caplog):
    asked = []

    def ask(hwnd, message, *_a, **_k):
        asked.append((hwnd, message))
        return len(asked) >= 3, 0

    monkeypatch.setattr(consent, "send_message_timeout_ex", ask)
    assert consent.settle(7, "F9")
    assert asked == [(7, 0)] * 3
    monkeypatch.setattr(consent, "send_message_timeout_ex", lambda *_a, **_k: (False, 0))
    with caplog.at_level(logging.WARNING):
        assert not consent.settle(7, "F9", 1)
    assert "沒有回應" in caplog.text


def _radios(monkeypatch, state):
    """state(hwnd) → 1／0；None = HIS 沒回應。"""
    def ask(hwnd, message, *_a, **_k):
        assert message == 0x00F0
        value = state(hwnd)
        return value is not None, value or 0

    monkeypatch.setattr(consent, "send_message_timeout_ex", ask)


def test_the_chosen_item_is_read_back(clock, monkeypatch):
    _radios(monkeypatch, lambda hwnd: int(hwnd == (2 if clock[0] > 100.9 else 1)))
    assert consent.radio_chosen(2, [1, 2, 3], "F9")      # HIS 慢一點才選到


def test_another_item_chosen_is_refused(clock, monkeypatch):
    _radios(monkeypatch, lambda hwnd: int(hwnd == 1))
    assert not consent.radio_chosen(2, [1, 2, 3], "F9")


@pytest.mark.parametrize("silent", [0, None])
def test_a_choice_that_cannot_be_read_is_not_a_confirmed_one(clock, monkeypatch, caplog, silent):
    _radios(monkeypatch, lambda _hwnd: silent)
    with caplog.at_level(logging.WARNING):
        assert not consent.radio_chosen(2, [1, 2, 3], "F9")
    assert "讀不到選項有沒有選到" in caplog.text


def test_no_item_is_never_a_confirmed_one(clock, monkeypatch):
    _radios(monkeypatch, lambda _hwnd: 1)
    assert not consent.radio_chosen(0, [], "F9")


def _field(monkeypatch, first, stuck=False):
    text = [first]
    monkeypatch.setattr(consent, "_wm_gettext_timeout_ex", lambda _hwnd: (text[0] or "", text[0] is not None))
    monkeypatch.setattr(consent, "_wm_settext_timeout", lambda _hwnd, new: stuck or text.__setitem__(0, new))
    return text


def test_a_field_is_emptied_again_when_his_filled_it_late(clock, monkeypatch, caplog):
    text = _field(monkeypatch, "舊內容")
    with caplog.at_level(logging.DEBUG):
        assert consent.emptied(5, "F9")
        assert text == [""]
        for first, stuck in (("舊內容", True), (None, False)):       # 清不掉；讀不到
            _field(monkeypatch, first, stuck)
            assert not consent.emptied(5, "F9")
    assert "舊內容" not in caplog.text


@pytest.mark.parametrize("pages, front", [([3, 7], True), ([7, 3], False), ([], False)])
def test_only_the_page_in_front_counts(monkeypatch, pages, front):
    monkeypatch.setattr(consent.ctypes, "windll", type("Dll", (), {"user32": type(
        "User32", (), {"GetParent": staticmethod(lambda _hwnd: 8)})})(), raising=False)
    monkeypatch.setattr(consent, "enum_direct_children", lambda parent, _cls: pages if parent == 8 else [])
    assert consent.page_in_front(3, "F9") is front


def test_phrase_must_arrive_and_is_not_logged(clock, monkeypatch, caplog):
    monkeypatch.setattr(consent, "_wm_gettext_timeout_ex",
                        lambda _hwnd: ("測試內容" if clock[0] > 100.3 else "", True))
    with caplog.at_level(logging.DEBUG):
        assert consent.came_back(5, "F9")
        for reply in (("  ", True), ("", False)):
            monkeypatch.setattr(consent, "_wm_gettext_timeout_ex", lambda _hwnd, reply=reply: reply)
            assert not consent.came_back(5, "F9")
    assert "測試內容" not in caplog.text


# ── 整支流程 ────────────────────────────────────────────────────────────────
@pytest.fixture
def his(monkeypatch):
    """主畫面 1、同意書視窗 2、分頁 3（選項 41、42）、填寫視窗 4（欄位 51～53）。"""
    steps, field = [], {51: "舊", 52: "名稱", 53: ""}

    class User32:
        IsWindowVisible = staticmethod(lambda _hwnd: 1)
        GetParent = staticmethod(lambda _hwnd: 3)

    monkeypatch.setattr(main.ctypes, "windll", type("Dll", (), {"user32": User32})())
    fakes = {
        "_find_hospital_main_window": lambda: 1,
        "_get_window_pid": lambda _hwnd: 9,
        "_collect_windows_by_class": lambda *_a, **_k: (),
        "_his_menu_id": lambda *_a: 673,
        "_send_yiling_menu_command": lambda *_a: True,
        "_wait_for_window": lambda *_a, **_k: 2,
        "_record_his_action": lambda *_a, **_k: None,
        "_find_page_control_by_tab_set": lambda *_a: 8,
        "_switch_tab_by_text": lambda *_a: (True, 3),
        "_click_radio_by_text": lambda _scope, code: steps.append(code) or True,
        "_find_descendant_by_class_text": lambda _scope, _cls, code: 41 if code == "MO04" else 42,
        "_enum_class_in_window": lambda _hwnd, cls: ([(41, 0, 0), (42, 1, 0)] if cls == "TGroupButton"
                                                     else [(51, 0, 0), (52, 1, 0), (53, 2, 0)]),
        "_click_button_by_text": lambda _hwnd, text: steps.append(text) or True,
        "_find_window_by_class_title": lambda cls, *_a, **k: 4 if cls == "Tfm_agree" and k.get("require_pid") else 0,
        "_get_window_text": lambda _hwnd: "x",
        "_find_descendants_by_exact_text": lambda *_a: [(61, 0, 0), (62, 1, 0), (63, 2, 0)],
        "_f9_f10_round2_popup_actions": lambda *_a, **_k: True,
        "_select_phrase_and_return": lambda button, row, label: (
            steps.append((button, row)) or field.update({button - 10: "x"}) or True),
        "_f9_f10_round4_submit_and_confirm": lambda *_a, **_k: steps.append("送出") or True,
        "_sleep_interruptible": lambda _s: None,
        "check_stop": lambda: None,
    }
    for name, fake in fakes.items():
        monkeypatch.setattr(main, name, fake)
    monkeypatch.setattr(consent, "check_stop", lambda: None)
    monkeypatch.setattr(consent, "settle", lambda *_a, **_k: True)
    monkeypatch.setattr(consent, "_on", lambda radio: radio == 41)
    monkeypatch.setattr(consent, "enum_direct_children", lambda *_a: [3, 7])
    monkeypatch.setattr(consent, "_wm_gettext_timeout_ex", lambda hwnd: (field[hwnd], True))
    monkeypatch.setattr(consent, "_wm_settext_timeout", lambda hwnd, text: field.update({hwnd: text}))
    monkeypatch.setattr(main, "_run_with_foreground_protector", lambda fn, *a, **k: fn(*a, **k))
    return steps


def test_f9_does_every_step_in_order(his):
    assert main.script_F9_adaptive() is True
    assert his == ["MO04", "開立電子", (61, 3), (63, 0), "送出"]


def test_f10_does_every_step_in_order(his, monkeypatch):
    monkeypatch.setattr(consent, "_on", lambda radio: radio == 42)
    assert main.script_F10_adaptive() is True
    assert his == ["MU02", "開立電子", (61, 0), (63, 1), "送出"]


def test_the_wrong_form_is_never_opened(his, clock):
    assert main.script_F10_adaptive() is False           # 選到的還是 41
    assert his == ["MU02"]


@pytest.mark.parametrize("empty, done", [(51, [(61, 3)]), (53, [(61, 3), (63, 0)])])
def test_an_empty_phrase_is_never_sent(his, clock, monkeypatch, empty, done):
    read = consent._wm_gettext_timeout_ex
    monkeypatch.setattr(consent, "_wm_gettext_timeout_ex",
                        lambda hwnd: ("" if hwnd == empty else read(hwnd)[0], True))
    assert main.script_F9_adaptive() is False
    assert his == ["MO04", "開立電子", *done]


def test_old_text_that_stays_is_not_a_phrase(his, clock, monkeypatch):
    monkeypatch.setattr(consent, "_wm_settext_timeout", lambda *_a: None)    # 清不掉
    assert main.script_F9_adaptive() is False
    assert his == ["MO04", "開立電子"]


def test_another_page_in_front_opens_nothing(his, monkeypatch):
    monkeypatch.setattr(consent, "enum_direct_children", lambda *_a: [7, 3])
    assert main.script_F9_adaptive() is False
    assert his == ["MO04"]


def test_an_item_that_is_only_on_another_page_opens_nothing(his, monkeypatch):
    monkeypatch.setattr(main, "_click_radio_by_text", lambda scope, code: scope == 2 and his.append(code) is None)
    assert main.script_F9_adaptive() is False
    assert his == []


@pytest.mark.parametrize("silent, done", [(1, []), (2, []), (4, ["MO04", "開立電子", (61, 3), (63, 0)])])
def test_his_that_does_not_answer_is_left_to_the_doctor(his, monkeypatch, silent, done):
    """第 1、2 次問的是同意書視窗（開窗後、切分頁後）；4 是送出前問的填寫視窗。"""
    asked = []
    monkeypatch.setattr(consent, "settle", lambda hwnd, _label: asked.append(hwnd) or (
        len(asked) != silent if silent < 4 else hwnd != 4))
    assert main.script_F9_adaptive() is False
    assert his == done


def test_a_window_without_its_pages_goes_no_further(his, clock, monkeypatch):
    monkeypatch.setattr(main, "_find_page_control_by_tab_set", lambda *_a: 0)
    assert main.script_F9_adaptive() is False
    assert his == []


def test_an_item_that_cannot_be_seen_is_not_clicked(his, clock, monkeypatch):
    monkeypatch.setattr(main.ctypes.windll.user32, "IsWindowVisible", staticmethod(lambda _hwnd: 0), raising=False)
    assert main.script_F9_adaptive() is False
    assert his == []


def test_a_phrase_list_that_does_not_answer_gets_no_keys(monkeypatch):
    sent = []
    for name, fake in {
        "_get_window_pid": lambda _hwnd: 9, "_collect_windows_by_class": lambda *_a, **_k: (),
        "_post_click_to_control": lambda *_a, **_k: True, "_wait_for_window": lambda *_a, **_k: 70,
        "_enum_class_in_window": lambda *_a: [(71, 0, 0)], "check_stop": lambda: None,
        "_send_key_to_window": lambda *_a, **_k: sent.append("key"),
        "_click_button_by_text": lambda *_a: sent.append("帶回"),
    }.items():
        monkeypatch.setattr(main, name, fake)
    monkeypatch.setattr(consent, "settle", lambda hwnd, _label: hwnd != 70)
    assert main._select_phrase_and_return(61, 3, "F9") is False
    assert sent == []


@pytest.fixture
def form(clock, monkeypatch):
    """填寫視窗 4 的第二輪：欄位 51、53，麻醉方式 81～83（最右邊是局麻）。"""
    field, clicked = {51: "舊", 52: "名稱", 53: "舊"}, []

    class User32:
        GetWindowRect = staticmethod(lambda *_a: 1)

    monkeypatch.setattr(main.ctypes, "windll", type("Dll", (), {"user32": User32})())
    monkeypatch.setattr(main, "_enum_class_in_window", lambda _hwnd, cls: (
        [(81, 500, 1), (82, 500, 2), (83, 500, 3)] if cls == "TGroupButton" else [(51, 0, 0), (52, 1, 0), (53, 2, 0)]))
    monkeypatch.setattr(main, "_wm_settext_timeout", lambda hwnd, text: field.update({hwnd: text}))
    monkeypatch.setattr(consent, "_wm_settext_timeout", lambda hwnd, text: field.update({hwnd: text}))
    monkeypatch.setattr(consent, "_wm_gettext_timeout_ex", lambda hwnd: (field[hwnd], True))
    monkeypatch.setattr(main, "_send_message_timeout", lambda hwnd, *_a, **_k: clicked.append(hwnd))
    monkeypatch.setattr(main, "_post_click_to_control", lambda *_a, **_k: True)
    monkeypatch.setattr(consent, "_on", lambda radio: radio == 83)
    return field, clicked


def test_both_fields_are_empty_and_local_anaesthesia_is_chosen(form, clock, monkeypatch):
    field, clicked = form
    monkeypatch.setattr(consent, "_on", lambda radio: radio == 83 and clock[0] > 102.0)     # HIS 停頓 2 秒
    assert main._f9_f10_round2_popup_actions(4, "F9") is True
    assert field == {51: "", 52: "名稱", 53: ""} and clicked == [83]


@pytest.mark.parametrize("stuck", [51, 53])
def test_a_field_that_stays_full_stops_the_form(form, monkeypatch, stuck):
    field, clicked = form
    for module in (main, consent):
        monkeypatch.setattr(module, "_wm_settext_timeout",
                            lambda hwnd, text: None if hwnd == stuck else field.update({hwnd: text}))
    assert main._f9_f10_round2_popup_actions(4, "F9") is False
    assert clicked == []


def test_another_anaesthesia_stops_the_form(form, monkeypatch):
    monkeypatch.setattr(consent, "_on", lambda radio: radio == 81)
    assert main._f9_f10_round2_popup_actions(4, "F9") is False


def test_no_fixed_pause_is_left_between_the_steps():
    for name in ("script_F9_F10_consent_form_adaptive", "_f9_f10_round3_phrases"):
        source = inspect.getsource(getattr(main, name))
        assert "time.sleep(0.1" not in source and "time.sleep(0.08)" not in source, name
        assert "_sleep_interruptible(0.5)" not in source and "_sleep_interruptible(0.2)" not in source, name
