# -*- coding: utf-8 -*-
"""F 鍵 HIS 自動化中低風險 M1-M6 / L1 / L5 修正回歸（2026-07-09）。

main 可 headless import → 純邏輯項(M1 版本解析、M2 焦點嚴格判準)做行為測試;Win32-heavy
項(M3/M4/M5/L1/L5)以 inspect 原始碼守門鎖住修正。findings 出處:
docs/未審review_findings_主程式F鍵HIS自動化_2026-07-09.md。
"""
import inspect
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import main  # noqa: E402
from _his_sources import patch_his  # noqa: E402
from cmuh_common import his_input  # noqa: E402
from cmuh_common import his_audit  # noqa: E402


# ══ M1：HIS 版本守門(偵測+警示,不硬停)══════════════════════════════════════════
def test_m1_his_title_version_parse():
    assert his_audit._his_title_version("西醫門診醫師作業 V.1150629.01") == "1150629"
    assert his_audit._his_title_version("... V1150701 ...") == "1150701"
    assert his_audit._his_title_version("西醫門診醫師作業") is None   # 無版本 → None
    assert his_audit._his_title_version("") is None


def test_m1_upgraded_to_canary_verdict(monkeypatch, caplog):
    # [金絲雀 2026-07-16] M1 版本守門升級為金絲雀:_maybe_warn_his_version 已移除;
    # 裁決由純函式 _his_write_verdict_for(現況 vs 基線)提供,gate 自足採樣。
    import logging
    from cmuh_common import contract_canary as cc
    assert not hasattr(main, "_maybe_warn_his_version"), "舊版本守門應已被金絲雀取代"
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": his_audit._HIS_CALIBRATED_VERSION})

    # 版本不同 → DRIFT(裁決本身仍判漂移;是否擋是上層策略,見金絲雀測試)
    v = his_audit._his_write_verdict_for("西醫門診醫師作業 V.1150630.01")
    assert v.status == cc.STATUS_DRIFT
    # 版本相同 → OK(版本字串由 his_contract 組出,不硬編碼)
    from cmuh_common import his_contract as hc
    _t = f"西醫門診醫師作業 V.{hc.CALIBRATED_VERSION}.01"
    assert his_audit._his_write_verdict_for(_t).status == cc.STATUS_OK
    # 無版本字串 → UNKNOWN(不假警報)
    assert his_audit._his_write_verdict_for("西醫門診醫師作業").status == cc.STATUS_UNKNOWN

    # 找視窗時的一次性 DRIFT 警告 log(_sample_his_write_contract)
    his_audit._his_canary_warned = False
    with caplog.at_level(logging.WARNING):
        his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150630.01")
    assert any("金絲雀" in r.message for r in caplog.records), "版本不同應警示一次"


# ══ M2：代碼輸入 focus 嚴格判準(previous_focus 未知時排除病歷 memo/rich)══════════
def _patch_focus(monkeypatch, focus_hwnd, cls_name):
    patch_his(monkeypatch, main, "_get_thread_focus", lambda h: focus_hwnd)
    patch_his(monkeypatch, main, "_get_class_name_of", lambda h: cls_name)
    patch_his(monkeypatch, main, "_sleep_interruptible", lambda *a, **k: None)


def test_m2_unknown_focus_rejects_freetext_memo(monkeypatch):
    _patch_focus(monkeypatch, 500, "TMemo")   # 病歷內文區
    # previous_focus=0(讀不到)→ 嚴格:memo 不可當代碼輸入目標 → 逾時回 0
    assert his_input._wait_for_code_input_focus(100, previous_focus=0, timeout=0.02) == 0


def test_m2_unknown_focus_rejects_richedit(monkeypatch):
    _patch_focus(monkeypatch, 500, "TRichEdit")
    assert his_input._wait_for_code_input_focus(100, previous_focus=0, timeout=0.02) == 0


def test_m2_unknown_focus_rejects_generic_tedit(monkeypatch):
    # [codex] 一般 TEdit(可能是病人其他欄位)在 previous_focus 未知時也【不可】接受
    _patch_focus(monkeypatch, 500, "TEdit")
    assert his_input._wait_for_code_input_focus(100, previous_focus=0, timeout=0.02) == 0


def test_m2_unknown_focus_accepts_grid_inplace_edit(monkeypatch):
    _patch_focus(monkeypatch, 500, "TInplaceEdit")   # grid 內嵌編輯=代碼輸入欄(正面辨識)
    assert his_input._wait_for_code_input_focus(100, previous_focus=0, timeout=0.2) == 500


def test_m2_unknown_focus_accepts_stringgrid(monkeypatch):
    _patch_focus(monkeypatch, 500, "TStringGrid")
    assert his_input._wait_for_code_input_focus(100, previous_focus=0, timeout=0.2) == 500


def test_m2_known_focus_stays_lenient_for_edit_controls(monkeypatch):
    # previous_focus 已知且焦點已改變 → 維持原本寬鬆(一般 edit 也收,不要求 inplace/grid)
    _patch_focus(monkeypatch, 500, "TEdit")
    assert his_input._wait_for_code_input_focus(100, previous_focus=999, timeout=0.2) == 500


@pytest.mark.parametrize("cls", ["TMemo", "TRichEdit", "TDBRichEdit"])
def test_m2_known_focus_rejects_chart_text_controls(monkeypatch, cls):
    """[2026-07-26 審查修訂] 原本這裡釘的是「含 memo 也照收」。改掉的理由:
    焦點從甲 memo 移到乙 memo 一樣通過 `focus != previous_focus` → 接著就是
    WM_CHAR 打入 51019 + Enter 寫進病歷內文(污染病歷)。拒絕 memo/rich 是【窄的
    否定規則】,其餘 edit/grid 相容行為不動,不會誤擋 F1-F5;而嚴格分支本來就拒絕
    memo/rich,兩個分支的假設終於一致。"""
    _patch_focus(monkeypatch, 500, cls)
    assert his_input._wait_for_code_input_focus(100, previous_focus=999, timeout=0.2) == 0


# ══ M3/M4/M5 + L1/L5 原始碼守門 ════════════════════════════════════════════════
def test_m3_popup_watcher_keys_by_hwnd_and_class_and_prunes():
    src = inspect.getsource(main._f11_popup_watcher)
    assert "key = (hwnd, cls_name)" in src, "M3: 應以 (hwnd, class) 為 key"
    assert "IsWindow(k[0])" in src, "M3: 應定期清掉已回收 hwnd 的項"
    # [codex] 同 hwnd+class 但視窗身分不同(內容變了=新實例)→ 重新處理,不沿用舊 handled
    assert "_popup_identity(" in src and "handled.get(key) != ident" in src, \
        "M3: 應以視窗身分偵測 hwnd 重用、避免同 class 新 popup 被跳過"


def test_m3_popup_identity_safe_on_invalid_hwnd():
    # 無效 hwnd 不得炸,回穩定 tuple(供 handled 比對)
    assert main._popup_identity(0) == ("", 0)


def test_m4_replace_edit_verifies_foreground_and_point():
    src = inspect.getsource(his_input._replace_edit_text)
    assert "_ensure_hospital_foreground(" in src, "M4: 點擊前應確保 HIS 前景"
    assert "_screen_point_in_window(" in src, "M4: 應驗證點擊點屬於目標欄位"
    # 驗證必須在實體 click 之前
    assert src.index("_screen_point_in_window(") < src.index(".click("), \
        "M4: 遮擋驗證必須在 pyautogui.click 之前"


def test_m5_precheck_normalizes_fullwidth():
    src = inspect.getsource(main._f11_precheck_card_for_phototherapy)
    assert "_f11_normalize_course_value(" in src, "M5: 療程判斷前應做全形正規化"


def test_l1_age_dialog_not_blindly_clicking_first_button():
    src = inspect.getsource(main.script_F9_F10_consent_form_adaptive)
    assert "len(buttons) == 1" in src, "L1: 單顆才直接點"
    assert 'bt in ("yes", "ok", "確定", "是")' in src, "L1: 多顆時只點 Yes/確定"


def test_l5_hotkey_guard_checks_32770_process():
    text = main.__file__  # 讀原始碼檔(guard 是巢狀函式,inspect 取不到)
    with open(text, encoding="utf-8") as f:
        content = f.read()
    assert "前景 #32770 不屬 HIS 行程" in content, \
        "L5: #32770 前景應額外驗證屬於 HIS 行程"
