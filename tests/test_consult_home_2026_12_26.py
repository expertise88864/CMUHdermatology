# -*- coding: utf-8 -*-
"""會診程式首頁：上次查詢、今天幾筆新會診、信寄出去沒有。沒把握的不可以說成功。"""
import json
import sqlite3
from datetime import date, datetime
from types import SimpleNamespace

import pytest

import consult_query as cq
from cmuh_common import consult_glance as cg
from cmuh_common.consult_home import ConsultHome
from cmuh_common.runtime_diagnostics import DiagnosticEvents
from cmuh_common.runtime_summary import recent_consult_letters

NOW = datetime(2026, 12, 26, 14, 40).timestamp()
FINE = cg.Setup(running=True, enabled=True, resting=False, interval=3)


def _event(run, stage, outcome, minutes, seq, reason="none", error="none"):
    at = NOW - minutes * 60
    return {"run_id": run, "stage": stage, "outcome": outcome, "observed_at": at, "run_started_at": at, "seq": seq, "run_order": seq,
            "reason": reason, "error": error}


def _letter(minutes, state="confirmed", confirmed=3, refused=0, unknown=0):
    at = NOW - minutes * 60
    return {"state": state, "observed_at": at, "created_at": at,
            "counts": {"confirmed": confirmed, "transient_refused": 0, "permanent_refused": refused, "unknown": unknown}}


GOOD = [_event("a", "query", "ok", 3, 1), _event("a", "roster", "ok", 3, 2), _event("a", "done", "no_new", 3, 3)]
LISTED = {"ids": ["1", "2"], "today": {"date": "2026-12-26", "new": 4}}


def _see(events=GOOD, letter=None, notified=LISTED, setup=FINE):
    return cg.glance(events, letter, [letter] if letter else [], notified, setup, NOW)


def test_a_normal_day():
    seen = _see(letter=_letter(68))
    assert seen.head.tone == "good" and "3 分鐘" in seen.head.note
    assert (seen.query.text, seen.fresh.text, seen.mail.text) == ("14:37", "4 筆", "13:32")
    assert "2 筆" in seen.fresh.note and "已寄出，3 位" in seen.mail.note


@pytest.mark.parametrize(("setup", "words"), [
    (FINE._replace(running=False), "沒有在執行"), (FINE._replace(enabled=False), "已關閉"), (FINE._replace(resting=True), "休息")])
def test_the_background_program_is_not_asking(setup, words):
    head = _see(setup=setup).head
    assert words in head.text and head.tone != "good"


@pytest.mark.parametrize("events", [
    [_event("a", "query", "ok", 40, 1), _event("b", "query", "read_failed", 1, 5, "verify_his", "timeout")],
    [_event("b", "query", "read_failed", 1, 5, "verify_his", "timeout")],
    [_event("b", "query", "ok", 1, 1), _event("b", "roster", "roster_unknown", 1, 2, error="parse")],
    [_event("a", "query", "ok", 90, 1), _event("a", "done", "no_new", 90, 2)],
    [*GOOD, _event("b", "done", "failed", 1, 4, reason="check_storage", error="storage")]])
def test_a_query_that_did_not_work_is_never_called_normal(events):
    assert _see(events).head.tone == "bad"


def test_one_miss_shortly_after_a_good_query_is_only_a_reminder():
    seen = _see([*GOOD, _event("b", "query", "read_failed", 1, 5, "verify_his", "timeout")])
    assert seen.head.tone == "wait" and "3 分鐘前" in seen.head.note and seen.query.tone == "bad"


def test_a_query_in_progress_and_nothing_yet():
    assert _see([*GOOD, _event("b", "query", "started", 0, 4)]).query.text == "查詢中"
    assert _see([*GOOD, _event("b", "query", "started", 30, 4)]).query.text == "14:37"      # 早就該有結果了
    empty = _see([], notified=None)
    assert (empty.query.text, empty.fresh.text, empty.mail.text) == ("—", "—", "—") and empty.head.tone == "quiet"


@pytest.mark.parametrize(("letter", "tone", "words"), [
    (_letter(5, "partial", 2, refused=1), "bad", "1 位沒有"), (_letter(5, "failed", 0), "bad", "沒有寄出"),
    (_letter(5, "dispatch_unknown", 0, unknown=3), "wait", "不確定"), (_letter(5, "sending", 0), "wait", "不確定"),
    (_letter(5) | {"other_attention": {"unknown": 1}}, "wait", "沒確認"), ({"retry_later": True}, "wait", "讀不到")])
def test_a_letter_that_may_not_have_arrived(letter, tone, words):
    seen = cg.glance(GOOD, letter, [], LISTED, FINE, NOW)
    assert seen.mail.tone == tone and words in seen.mail.note and seen.head.tone == tone


@pytest.mark.parametrize(("event", "tone"), [
    (_event("0", "send", "pending", 30, 0, "verify_delivery", "transport"), "wait"),
    (_event("0", "send", "pending", 30, 0, "verify_delivery", "ledger"), "wait"),
    (_event("0", "send", "refused", 30, 0, "fix_recipient", "ledger"), "bad"),
    (_event("0", "reconcile", "failed", 30, 0, "verify_delivery", "ledger"), "wait")])
@pytest.mark.parametrize("letter", [None, _letter(68)])
def test_a_letter_the_ledger_does_not_know_about_is_still_told(event, tone, letter):
    seen = _see([event, *GOOD], letter=letter)
    assert seen.head.tone == seen.mail.tone == tone
    resolved = _event("0", "send", "accepted", 29, 0.5)
    if tone == "bad":
        assert _see([event, resolved, *GOOD], letter=letter).head.tone == "good"         # 後來補寄成功


@pytest.mark.parametrize("later", [
    _event("c", "query", "read_failed", 1, 9, "verify_his", "read"), _event("c", "query", "started", 1, 9)])
def test_a_list_nobody_could_read_is_not_a_good_query(later):
    unknown = [_event("b", "query", "ok", 3, 1), _event("b", "roster", "roster_unknown", 3, 2, "verify_his", "parse")]
    head = _see([*unknown, later]).head
    assert head.tone in ("bad", "wait") and "3 分鐘前" not in head.note


@pytest.mark.parametrize("flag", ["unavailable", "retry_later", "clock_anomaly", "ordering_uncertain"])
def test_records_with_holes_are_never_called_normal(flag):
    assert _see(DiagnosticEvents(GOOD, **{flag: True})).head.tone == "wait"


def test_a_run_older_than_a_lost_one_is_not_the_present():
    seen = _see(DiagnosticEvents(GOOD, ordering_uncertain=True, current_run_floor=10))
    assert seen.query.text == "—" and seen.head.tone == "wait"


@pytest.mark.parametrize(("events", "setup"), [
    ([*GOOD, _event("b", "query", "read_failed", 1, 5, "verify_his", "read")], FINE), (GOOD, FINE._replace(enabled=False)),
    (GOOD, FINE._replace(resting=True)), ([], FINE)])
def test_a_letter_in_trouble_comes_first(events, setup):
    assert _see(events, letter=_letter(5, "failed", 0), setup=setup).head.tone == "bad"
    unsure = _see(events, letter=_letter(5, "dispatch_unknown", 0, unknown=3), setup=setup).head
    assert unsure.tone == "wait" and "寄到" in unsure.text


def test_yesterdays_count_is_not_todays():
    assert _see(notified={"ids": [], "today": {"date": "2026-12-25", "new": 9}}).fresh.text == "0 筆"
    assert _see(notified={"ids": ["1"]}).fresh.text == "—"              # 舊版沒有記，不可以說 0
    assert cg.add_new({"date": "2026-12-26", "new": 2}, 3, date(2026, 12, 26)) == {"date": "2026-12-26", "new": 5}
    assert cg.add_new({"date": "2026-12-25", "new": 2}, 3, date(2026, 12, 26))["new"] == 3


def test_new_consults_are_counted_once(tmp_path, monkeypatch):
    kept = tmp_path / "consult_notified.json"
    monkeypatch.setattr(cq, "_NOTIFIED_FILE", kept)
    for name, value in (("_notified_memory", None), ("_notified_initialized", False), ("_notified_today", None)):
        monkeypatch.setattr(cq, name, value)

    def count():
        return json.loads(kept.read_text(encoding="utf-8"))["today"]["new"]

    first, second, third = (f"{n}111111|12/26|09:30" for n in (1, 2, 3))
    cq._save_notified({first})
    assert count() == 0                                             # 第一次：本來就在清單上的
    cq._save_notified({first, second, third})
    assert count() == 2
    cq._save_notified({third})                                      # 回覆後離開清單
    assert count() == 2
    for name, value in (("_notified_memory", None), ("_notified_initialized", False), ("_notified_today", None)):
        monkeypatch.setattr(cq, name, value)
    cq._load_notified()                                             # 重開程式
    cq._save_notified({third, first})
    assert count() == 3


def test_recent_letters_come_from_the_ledger_without_changing_it(tmp_path):
    path = tmp_path / "ledger.db"
    assert recent_consult_letters(path) == [] and not path.exists()
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE deliveries (category, parent_id, state, updated_at, recipients, created_at, superseded_by)")
        for n in range(7):
            db.execute("INSERT INTO deliveries VALUES ('consult', '', 'confirmed', ?, ?, ?, '')", (NOW + n, json.dumps({"x": "confirmed"}), NOW + n))
        db.execute("INSERT INTO deliveries VALUES ('system', '', 'confirmed', ?, '{}', ?, '')", (NOW, NOW))
    db.close()
    letters = recent_consult_letters(path)
    assert len(letters) == 5 and letters[0]["created_at"] > letters[-1]["created_at"]
    path.write_bytes(b"not a database")
    assert recent_consult_letters(path) == []


def test_the_page_shows_it_and_forgets_old_rows(tk_root):
    page = ConsultHome(tk_root)
    try:
        page.pack(fill="both", expand=True)
        letters = [_letter(n) for n in range(1, 6)]
        page.show(cg.glance(GOOD, letters[0], letters, LISTED, FINE, NOW))
        tk_root.update()
        assert page.cells["fresh"][0].cget("text") == "4 筆" and all(row[0].winfo_ismapped() for row in page.rows)
        page.show(_see([], notified=None))
        tk_root.update()
        assert not any(row[0].winfo_ismapped() for row in page.rows) and page._none.winfo_ismapped()
    finally:
        page.destroy()


def test_ask_now_only_signals_a_running_program(tmp_path, monkeypatch):
    said = []
    window = SimpleNamespace(note=SimpleNamespace(configure=lambda text: said.append(text)))
    flag = tmp_path / "now.flag"
    monkeypatch.setattr(cq, "RUNNOW_FLAG", flag)
    monkeypatch.setattr(cq, "is_instance_open", lambda _name: False)
    cq.ConfigApp._run_now(window)
    assert "沒有在執行" in said[-1] and not flag.exists()
    monkeypatch.setattr(cq, "is_instance_open", lambda _name: True)
    cq.ConfigApp._run_now(window)
    assert flag.exists() and "已通知" in said[-1]
