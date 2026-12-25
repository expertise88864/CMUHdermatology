"""照光次數 1000 以上：先問「次數 N 是正確的嗎？」，說對才更新，說不對就完全不動（使用者 2026-12-25）。內容都是編的。"""
from datetime import date, timedelta

import pytest

import main
from cmuh_common import uvb_dose as uvb
from tests.test_main_his_write_transaction_2026_09_25 import FakeMemoPort, fake_his  # noqa: F401

TODAY = date(2026, 12, 25)
LINE = "UVB: 1200 mj/cm2 ({}) on  (2026/12/21), increased 50 mj/cm2 if no erythema, MAX: 1200 mj/cm2 ,  W5, 6 weeks appointment"


def test_the_question_names_the_number_and_yes_updates_as_usual():
    text = LINE.format(1048) + "\nmedication (2024/11/26) tapering"
    asked = uvb.update_uvb_in_text(text, TODAY)
    assert (asked.action, asked.count_to_confirm, asked.confirm_reason) == (uvb.UvbAction.CONFIRM_NEEDED, 1048, "次數 1048 是正確的嗎？")
    assert asked.new_text is None
    done = uvb.update_uvb_in_text(text, TODAY, confirmed_counts=frozenset({1048}))
    assert done.action == uvb.UvbAction.UPDATED and (done.new_dose, done.new_count) == (1200, 1049)
    assert done.new_text == text.replace("(1048)", "(1049)").replace("2026/12/21", "2026/12/25")


@pytest.mark.parametrize("count", [1, 104, 999])
def test_up_to_999_nothing_is_asked(count):
    done = uvb.update_uvb_in_text(LINE.format(count), TODAY)
    assert done.action == uvb.UvbAction.UPDATED and done.new_count == count + 1


@pytest.mark.parametrize("count", [0, 10000, 1234567])
def test_a_number_that_cannot_be_a_count_still_stops(count):
    assert uvb.update_uvb_in_text(LINE.format(count), TODAY, confirmed_counts=frozenset({count})).action == uvb.UvbAction.SANITY_FAIL


def test_too_close_comes_before_the_question():
    text = LINE.format(1048).replace("2026/12/21", "2026/12/24")
    assert uvb.update_uvb_in_text(text, TODAY).action == uvb.UvbAction.TOO_CLOSE


@pytest.mark.parametrize("text", [
    LINE.format(1048) + "\n" + LINE.format(1500),
    "UVB: 500 mj/cm2 (1048), increase 50, MAX: 800\nUVB: 600 mj/cm2 (1500), increase 50, MAX: 800",
    LINE.format(1048) + " / new for hand 1200 mj/cm2 (1500) on (2026/12/21)",
    LINE.format(1048) + "\nexcimer light 600 mj/cm2 (1500) on (2026/12/18), increase 50, MAX 900",
    "excimer light 600 mj/cm2 (1048) on (2026/12/21), increase 50, MAX 900\nexcimer light 500 mj/cm2 (1500) on (2026/12/21), increase 50, MAX 900",
])
def test_every_big_number_is_asked_on_its_own(text):
    seen = set()
    for _ in range(3):
        result = uvb.update_uvb_in_text(text, TODAY, confirmed_counts=frozenset(seen))
        if result.action != uvb.UvbAction.CONFIRM_NEEDED:
            break
        assert result.count_to_confirm not in seen
        seen.add(result.count_to_confirm)
    assert result.action == uvb.UvbAction.UPDATED and seen == {1048, 1500}
    assert "(1049)" in result.new_text and "(1501)" in result.new_text


def _port(count, days=4):
    day = (date.today() - timedelta(days=days)).strftime("%Y/%m/%d")
    return FakeMemoPort(LINE.format(count).replace("2026/12/21", day))


@pytest.mark.parametrize("yes", [True, False])
def test_the_hotkey_asks_once_and_no_leaves_the_record_alone(monkeypatch, fake_his, yes):  # noqa: F811
    port, asked = _port(1048), []
    before = port.text
    monkeypatch.setattr(main, "_photo_confirm_yesno", lambda _hwnd, title, intro, reason, **_k: asked.append((title, reason)) or yes)
    assert main._update_uvb_dose_core("F2", strict=True, memo_port=port) is yes
    assert asked == [("UVB 次數確認 - F2", "次數 1048 是正確的嗎？")]
    if yes:
        assert "(1049)" in port.text and date.today().strftime("%Y/%m/%d") in port.text
    else:
        assert port.writes == [] and port.text == before


def test_an_old_record_and_a_big_number_are_two_questions(monkeypatch, fake_his):  # noqa: F811
    port, asked = _port(1048, days=40), []
    monkeypatch.setattr(main, "_photo_confirm_yesno", lambda _hwnd, title, *_a, **_k: asked.append(title) or True)
    assert main._update_uvb_dose_core("F2", strict=True, memo_port=port) is True
    assert [title.split(" - ")[0] for title in asked] == ["UVB 距上次照光時間過長", "UVB 次數確認"]
    assert "(1049)" in port.text


def test_a_big_number_without_a_dose_in_front_is_left_alone():
    text = LINE.format(10) + " / order (1234) on (2026/12/21)"
    done = uvb.update_uvb_in_text(text, TODAY)
    assert done.action == uvb.UvbAction.UPDATED and done.new_text.endswith("(1234) on (2026/12/21)")


def _excimer(monkeypatch, days, answers):
    day = (date.today() - timedelta(days=days)).strftime("%Y/%m/%d")
    port, asked = FakeMemoPort(f"excimer light 600 mj/cm2 (1048) on ({day}), increase 50, MAX 900"), []
    port.kind = "pure_excimer"
    monkeypatch.setattr(main, "_excimer_identity_target_current", lambda _anchor, **_k: True)
    monkeypatch.setattr(main, "_photo_confirm_yesno", lambda _hwnd, title, *_a, **_k: asked.append(title.split(" - ")[0]) or answers.pop(0))
    before = port.text
    result = main._update_uvb_dose_core("F2", strict=True, memo_port=port)
    assert answers == []                                            # every question was asked
    return port, asked, result, port.text == before


@pytest.mark.parametrize(("days", "before"), [(4, []), (40, ["Excimer 距上次照光時間過長"])])
@pytest.mark.parametrize("yes", [True, False])
def test_excimer_asks_the_same_question(monkeypatch, fake_his, days, before, yes):  # noqa: F811
    port, asked, result, same = _excimer(monkeypatch, days, [True] * len(before) + [yes])
    assert asked == [*before, "Excimer 次數確認"]
    if yes:
        assert result == main._F23_PURE_EXCIMER and "(1049)" in port.text
    else:                                                           # nothing at all: no dose, no identity
        assert result is main._F23_PURE_EXCIMER_ABORTED and port.writes == [] and same
