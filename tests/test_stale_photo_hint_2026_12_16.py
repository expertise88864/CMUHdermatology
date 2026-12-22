# -*- coding: utf-8 -*-
"""[2026-12-16 使用者實機] 照光日期超過 2 個月時,F1/F2/F3 要說明是日期太舊。

處置寫 'UVB: 550 mj/cm2(11) on (2025/12/12) …'(年份疑似打錯)→ 分流把整行當成已停的舊療程,
舊提示卻說「處置欄找不到含 UVB 的內容」。只改提示:F2/F3 仍然停止、F1 仍然照常輸入醫令,都不寫處置,劑量規則不變。
"""
from datetime import date, timedelta

import pytest

import main
from _his_sources import patch_his  # noqa: E402
from cmuh_common import uvb_dose as u

TODAY = date(2026, 12, 16)
LINE = ("UVB: 550 mj/cm2(11) on ({d})  W3n , add 30 each time, fixed at 800, "
        "\r\ncheck blood test\r\nAnti-TPO antibody:   63.8 * IU/mL (<35)")


@pytest.mark.parametrize("text, want", [
    (LINE.format(d="2025/12/12"), date(2025, 12, 12)),
    (LINE.format(d="2026/12/12"), None),                       # 近期 → 正常流程
    (LINE.format(d="2025/12/12") + "\r\nUVB 500 (3) on (2024/1/5) add 30, MAX 800",
     date(2025, 12, 12)),                                      # 多行舊紀錄 → 最近的一個
    ("UVB 550 mj/cm2 add 30 each time, MAX 800", None),        # 沒寫日期
    ("OMP on (2025/03/30)", None),                             # 不是照光
    ("excimer 700 mj/cm2 (5) on (2025/12/12) add 30 each, MAX 900 -> hold", None),  # 已寫暫停
    ("", None),
])
def test_latest_stale_photo_date(text, want):
    assert u.latest_stale_photo_date(text, TODAY) == want


def _run(monkeypatch, texts, label="F2", strict=True):
    warnings = []
    patch_his(monkeypatch, main, "_find_hospital_main_window", lambda: 10)
    patch_his(monkeypatch, main, "check_stop", lambda: None)
    monkeypatch.setattr(main, "_collect_phototherapy_memos",
                        lambda _hwnd: (list(enumerate(texts, 20)), True))
    patch_his(monkeypatch, main, "_write_tmemo_text",
                        lambda *_a: pytest.fail("不可寫入處置"))
    patch_his(monkeypatch, main, "_show_uvb_warning",
                        lambda _hwnd, title, msg: warnings.append((title, msg)))
    main._reset_photo_route_choice()
    return main._update_uvb_dose_core(label, strict=strict), warnings


@pytest.mark.parametrize("label", ["F2", "F3"])
def test_old_date_is_named_in_the_warning(monkeypatch, caplog, label):
    caplog.set_level("DEBUG")
    old = date.today() - timedelta(days=369)
    ok, warnings = _run(monkeypatch, [LINE.format(d=f"{old:%Y/%m/%d}")], label)
    assert ok is False and len(warnings) == 1
    title, msg = warnings[0]
    assert title == "照光日期太舊"
    assert f"{old:%Y/%m/%d}" in msg and "369 天" in msg and "年份" in msg and label in msg
    assert "找不到" not in msg
    # 日期與天數只給醫師看,不進記錄檔
    assert "超過 2 個月" in caplog.text
    for private in (f"{old:%Y/%m/%d}", f"{old:%Y-%m-%d}", "369"):
        assert private not in caplog.text


def test_no_photo_text_keeps_the_original_warning_and_forgets_the_last_patient(monkeypatch):
    old = date.today() - timedelta(days=369)
    _run(monkeypatch, [LINE.format(d=f"{old:%Y/%m/%d}")])
    ok, warnings = _run(monkeypatch, [])
    assert ok is False and "找不到含 UVB 的內容" in warnings[0][1]


def _run_f1(monkeypatch, texts):
    patch_his(monkeypatch, main, "_script_code_input_adaptive", lambda *_a, **_k: True)
    warnings = _run(monkeypatch, texts, "F1", False)[1]
    warnings.clear()
    return main.script_F1_adaptive(), warnings


def test_f1_still_enters_the_order_but_says_the_dose_was_not_updated(monkeypatch, caplog):
    caplog.set_level("DEBUG")
    old = date.today() - timedelta(days=369)
    ok, warnings = _run_f1(monkeypatch, [LINE.format(d=f"{old:%Y/%m/%d}")])
    assert ok is True and len(warnings) == 1
    title, msg = warnings[0]
    assert title == "照光日期太舊"
    assert f"{old:%Y/%m/%d}" in msg and "369 天" in msg and "年份" in msg
    assert "劑量沒有更新" in msg and "51019 醫令與療程 1 已在本次 F1 先行輸入完成" in msg
    assert f"{old:%Y/%m/%d}" not in caplog.text and "369" not in caplog.text


@pytest.mark.parametrize("texts", [[], ["OMP on (2025/03/30)"]])
def test_f1_stays_silent_for_a_new_patient(monkeypatch, texts):
    assert _run_f1(monkeypatch, texts) == (True, [])
