# -*- coding: utf-8 -*-
"""[2026-07-28 使用者需求] 回讀不符告警要查得出是哪個病人。

使用者原話:「但是沒有紀錄該病人診間/診號/或是病歷號 這樣我沒辦法查詢是哪個病人有錯誤」。

實機資料來源(使用者提供截圖):HIS 主視窗**標題列只有版本號**
(`中國醫藥大學附設醫院…作業(海青灣)-- V.1150722.01`),病人資訊在上方一條獨立橫幅:

    1150101 早上 103診 113號 -測試甲(20000011)女 40歲0月 (0750101) #C0900012

本檔釘三件事:
  1. ★只擷取定位欄位★ 姓名/生日/性別年齡絕不可外流到任何回傳值、信件或檔案。
  2. 索引檔要在告警信【去重之前】寫 —— 否則同一天第二個病人完全查不到。
  3. 定位資訊【不可】進 hash-chain 稽核帳本(2026-07-17 明訂不存病人明文識別)。
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from cmuh_common import patient_locator as pl  # noqa: E402
from cmuh_common import his_audit  # noqa: E402

REAL = "1150101 早上 103診 113號 -測試甲(20000011)女 40歲0月 (0750101) #C0900012"


def _code_only(src: str) -> str:
    src = re.sub(r'("""|\'\'\')(?:.|\n)*?\1', "", src)
    return "\n".join(line.split("#")[0] for line in src.splitlines())


def _main_src():
    from _his_sources import his_text
    return his_text()


# ─── 解析(以實機字串為準)──────────────────────────────────────────────────
def test_parses_the_real_banner():
    loc = pl.parse_banner(REAL)
    assert loc == {"date_roc": "1150101", "session": "早上", "room": "103",
                   "seq": "113", "chart_no": "20000011", "visit_no": "C0900012"}


def test_never_leaks_name_or_birthday():
    """★核心隱私防線★ 拿得到 ≠ 該留。姓名、生日、性別年齡一律不得出現在
    回傳值或告警文字裡。"""
    loc = pl.parse_banner(REAL)
    blob = json.dumps(loc, ensure_ascii=False) + pl.format_for_alert(loc)
    for leak in ("測試甲", "測", "試甲", "0750101", "女", "40歲"):
        assert leak in REAL and leak not in blob, f"外流了:{leak}"


def test_birthday_is_not_mistaken_for_chart_no():
    """橫幅裡有兩組括號數字:(20000011)=病歷號、(0750101)=生日。
    必須取【診號之後緊接的第一組】,取錯就等於把生日當成病歷號寄出去。"""
    assert pl.parse_banner(REAL)["chart_no"] == "20000011"


# ─── 2026-12-30:HIS V.1151217.01 病歷號改成方括號(以下全是匿名範例)──────────
@pytest.mark.parametrize("dash", ["-", "－", "—", "–", ""])
@pytest.mark.parametrize("name", ["測甲", "測試甲", "TEST PATIENT A"])
@pytest.mark.parametrize("seq", ["5", "105"])
@pytest.mark.parametrize("age, birthday", [("38歲0月", "0771220"), ("8歲0月", "1071220"), ("0歲3月", "1150920")])
@pytest.mark.parametrize("left, right", ["[]", "()"])
def test_both_bracket_styles_give_the_chart_number(dash, name, seq, age, birthday, left, right):
    """姓名、診號、年齡的長短都不可以影響取到哪一組括號:原本正是長度剛好 20 字以內
    時,才會跨過方括號把生日當成病歷號。"""
    loc = pl.parse_banner(f"1151230 晚上 101診 {seq}號 {dash}{name}{left}20000011{right}男 {age} ({birthday}) #C0900012")
    assert loc == {"date_roc": "1151230", "session": "晚上", "room": "101",
                   "seq": seq, "chart_no": "20000011", "visit_no": "C0900012"}


@pytest.mark.parametrize("who", [
    "測甲男 8歲0月 (1071220)",            # 沒有病歷號
    "測甲 男 38歲0月 (0771220)",
    "測甲[]男 38歲0月 (0771220)",         # 括號是空的
    "測甲()男 38歲0月 (0771220)",
    "測甲[2000A011]男 38歲0月 (0771220)",  # 病歷號的樣子變了
    "測甲【20000011】男 38歲0月 (0771220)",  # 又換一種括號
    "測甲男 (0771220)",                   # 沒有年齡
    "測甲 (0771220)",                     # 性別、年齡都沒有
    "測甲男 8歲0月 [1071220]",            # 生日也換成方括號
    "(0771220)",
])
@pytest.mark.parametrize("dash", ["-", "–"])
def test_birthday_is_never_the_chart_no_when_the_chart_no_is_missing(who, dash):
    """★寧可缺,不可錯★ 認不出病歷號時就不回傳,絕不拿後面的生日頂替。"""
    loc = pl.parse_banner(f"1151230 晚上 101診 5號 {dash}{who} #C0900012")
    assert loc == {"date_roc": "1151230", "session": "晚上", "room": "101",
                   "seq": "5", "visit_no": "C0900012"}


def test_new_banner_keeps_personal_data_out_of_mail_and_index(tmp_path):
    banner = "1151230 晚上 101診 5號 –測甲[20000011]男 38歲0月 (0771220) #C0900012"
    loc = pl.parse_banner(banner)
    p = tmp_path / "idx.jsonl"
    assert pl.append_index(str(p), ts="2026-12-30T19:00:00", action="a", detail="",
                           locator=loc, now=datetime(2026, 12, 30, 19, 0, 0))
    for blob in (pl.format_for_alert(loc), p.read_text(encoding="utf-8")):
        assert "20000011" in blob
        for leak in ("測甲", "0771220", "男", "38歲"):
            assert leak in banner and leak not in blob, f"外流了:{leak}"


def test_allowed_fields_is_the_mechanical_guard():
    """新增欄位一定要先進 ALLOWED_FIELDS —— 這是防止哪天有人順手把姓名塞進來
    的機械性防線,不是靠記性。"""
    assert set(pl.parse_banner(REAL)) <= set(pl.ALLOWED_FIELDS)
    assert "name" not in pl.ALLOWED_FIELDS
    assert "birthday" not in pl.ALLOWED_FIELDS


def test_rejects_non_banner_controls():
    """畫面上到處都是數字,識別條件必須同時要求 民國日期 + N診 + N號。"""
    for text in ("", "病人資料", "1150101 早上", "總共 113號", "V.1150722.01",
                 "103診", "1150101 103診", "x" * 500):
        assert pl.parse_banner(text) is None, f"不該把 {text[:20]!r} 當成橫幅"


def test_tolerates_missing_optional_parts():
    """沒有就診序號/病歷號時仍要回傳診間診號,不可整個放棄。"""
    loc = pl.parse_banner("1150101 下午 105診 7號 -某人")
    assert loc["room"] == "105" and loc["seq"] == "7"
    assert "chart_no" not in loc


def test_format_is_honest_when_unavailable():
    """★訊息只能陳述程式確知的事★ 抓不到時要說抓不到,不可留空白讓人以為沒事。"""
    text = pl.format_for_alert(None)
    assert "無法取得" in text and "橫幅" in text


# ─── 索引檔 ────────────────────────────────────────────────────────────────
def test_index_appends_and_keeps_only_whitelist(tmp_path):
    p = str(tmp_path / "idx.jsonl")
    assert pl.append_index(p, ts="2026-07-28T09:15:00", action="F1 UVB 劑量",
                           detail="回讀 dose=800 count=21",
                           locator=pl.parse_banner(REAL))
    rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    assert len(rows) == 1
    assert rows[0]["room"] == "103" and rows[0]["chart_no"] == "20000011"
    assert "測試甲" not in open(p, encoding="utf-8").read()


def test_index_records_every_mismatch_not_just_the_first(tmp_path):
    """★這是使用者痛點的核心★ 告警信同功能同日只寄一次,所以第二個病人
    只能靠索引查得到。索引不可有任何去重。"""
    p = str(tmp_path / "idx.jsonl")
    # ★`now` 要釘住★(2026-08-27):原本寫死 2026-07-28 的 ts 卻讓 `append_index`
    #   去讀真實時鐘 —— 保留期一到(30 天),前兩筆在後續 append 時被修剪掉,
    #   這條測試就在 2026-08-27 當天無預警轉紅。它要驗的是「索引不去重」,
    #   與今天幾號無關;隔壁的 `test_index_prunes_old_rows` 本來就有傳 `now=`。
    now = datetime(2026, 7, 28, 9, 30, 0)
    for seq in ("113", "114", "115"):
        pl.append_index(p, ts="2026-07-28T09:15:00", action="F1 UVB 劑量",
                        detail="d", locator={"room": "103", "seq": seq},
                        now=now)
    rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    assert [r["seq"] for r in rows] == ["113", "114", "115"]


def test_index_prunes_old_rows(tmp_path):
    p = str(tmp_path / "idx.jsonl")
    now = datetime(2026, 7, 28, 9, 0, 0)
    old = (now - timedelta(days=40)).isoformat(timespec="seconds")
    keep = (now - timedelta(days=5)).isoformat(timespec="seconds")
    pl.append_index(p, ts=old, action="a", detail="", locator=None, now=now)
    pl.append_index(p, ts=keep, action="b", detail="", locator=None, now=now)
    pl.append_index(p, ts=now.isoformat(timespec="seconds"), action="c",
                    detail="", locator=None, now=now)
    rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    assert [r["action"] for r in rows] == ["b", "c"], "40 天前那筆要被修剪掉"


def test_index_survives_a_corrupt_line(tmp_path):
    """一列壞掉不可毀掉整份索引(它是事後查病人的唯一依據)。"""
    p = str(tmp_path / "idx.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        f.write('{"ts":"2026-07-28T08:00:00","action":"good"}\n')
        f.write("這不是 JSON\n")
    assert pl.append_index(p, ts="2026-07-28T09:00:00", action="new",
                           detail="", locator=None,
                           now=datetime(2026, 7, 28))
    rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    assert [r["action"] for r in rows] == ["good", "new"]


def test_index_never_raises(tmp_path):
    """寫索引失敗不可弄壞臨床流程(與稽核帳本同一原則)。"""
    assert pl.append_index(str(tmp_path / "no" / "such" / "dir" / "x.jsonl"),
                           ts="t", action="a", detail="", locator=None) is False


# ─── 與主程式的接線 ────────────────────────────────────────────────────────
def test_locator_is_sampled_at_action_time_not_in_the_background():
    """★時機★ 背景緒稍後才採樣可能已經換病人了 —— 必須在動作當下(入列時)採。"""
    code = _code_only(_main_src())
    i = code.index("def _record_his_action(")
    body = code[i:i + 2500]
    assert "_sample_patient_locator(main_hwnd)" in body
    assert 'if str(fields.get("outcome", "")) == _LEDGER_MISMATCH:' in body


def test_locator_must_not_enter_the_ledger_fields():
    """★2026-07-17 定案不動★ fields 會落進 hash-chain 稽核帳本,定位資訊只能走
    佇列的獨立欄位。"""
    code = _code_only(_main_src())
    i = code.index("def _record_his_action(")
    body = code[i:i + 2500]
    assert 'fields["locator"]' not in body
    assert 'fields.setdefault("locator"' not in body
    assert "dict(fields), ts, locator)" in body, "要走獨立欄位,不可塞進 fields"


def test_index_is_written_before_the_dedup_gate():
    """★去重擋掉的是信,不是紀錄★ 索引寫入必須在去重之前。
    (2026-07-28 去重改用共用的 AlertDeduper.claim,順序要求不變。)"""
    code = _code_only(_main_src())
    i = code.index("def _notify_audit_mismatch(")
    body = code[i:i + 2500]
    i_idx = body.index("_append_locator_index(")
    i_dedup = body.index("_MISMATCH_ALERTS.claim(")
    assert i_idx < i_dedup, "索引寫在去重之後 → 同一天第二個病人查不到"


def test_alert_email_includes_the_locator():
    code = _code_only(_main_src())
    i = code.index("def _notify_audit_mismatch(")
    body = code[i:i + 3500]
    assert "病人定位:{_loc_text}" in body
    assert "_LOCATOR_INDEX_FILENAME" in body, "信裡要告訴使用者去哪查後續病人"


def test_writer_loop_tolerates_the_old_four_field_item():
    """關機排空時佇列裡可能還有改版前入列的 4 元素項目 —— 不可 unpack 炸掉。"""
    code = _code_only(_main_src())
    i = code.index("def _ledger_writer_loop(")
    body = code[i:i + 1500]
    assert "if len(item) >= 5:" in body
    assert "locator = None" in body


def test_alert_includes_what_it_meant_to_write():
    """[2026-07-28] 原本只印回讀值,看不出「本來要寫什麼」——
    少了預期值就分不出是「寫錯」還是「讀錯/根本沒寫進去」。
    (實機案例:信上只有『回讀 dose=800 count=21』,無從判斷。)"""
    code = _code_only(_main_src())
    i = code.index("def _notify_audit_mismatch(")
    body = code[i:i + 3500]
    assert "預期寫入:{expected" in body
    assert "實際回讀:{detail}" in body


def test_expected_value_comes_from_the_ledger_value_field():
    """告警信的「預期寫入」要取自帳本的 value 欄位 —— 不可改抓別的欄位。

    ★[2026-08-01 外審 P2] 而且要走【和帳本同一條】正規化★
    原本這裡釘的是 `expected=str(fields.get("value", ""))`，理由是
    「value 依契約必為非 PII」。但那個契約在呼叫端【漏改】時不成立：
    傳進來的若是一段自由文字，帳本會記成 violation（內容不落地），
    而 `str()` 卻把原文送進 log／定位索引／告警信 —— 帳本守住了、旁邊三個出口全漏。
    現在改成先過 `to_field_payload()` 再 `render()`。
    """
    code = _code_only(_main_src())
    i = code.index("def _ledger_writer_loop(")
    body = code[i:i + 2500]
    assert '_ev_to_field_payload(\n' in body or '_ev_to_field_payload(' in body
    assert '"value", fields.get("value", "")' in body
    assert '"detail", fields.get("detail", "")' in body
    assert 'expected=str(fields.get("value", ""))' not in body, \
        "不可以再對原始物件直接 str()（那會繞過正規化）"


def test_his_calibrated_version_matches_user_confirmed_build():
    """[2026-10-01 使用者實測] V.1151001.01 全部熱鍵正常 → 校正版本必須跟上,
    否則每台沒有自訂基線的機器都會一直收到「疑似改版」通知。
    [2026-10-21] V.1151020.01 重新校正(代碼輸入 220、同意書 672,完成不印正常)。
    [2026-11-05] V.1151103 使用者確認 F1-F12 正常,選單 id 未動。"""
    from cmuh_common import his_contract as hc
    assert hc.CALIBRATED_VERSION == "1151217"
    # main 的別名要真的指向單一宣告處(不可又有一份自己的字面值)
    assert his_audit._HIS_CALIBRATED_VERSION == hc.CALIBRATED_VERSION
