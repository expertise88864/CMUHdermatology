"""會診信不重複寄、清單讀不到最多每小時寄一封（2027-01-02 程式碼審查）。全部是編的資料，不寄信、不連網。"""
from __future__ import annotations

from datetime import datetime

import pytest

import consult_query as cq
from cmuh_common import smtp_mail
from cmuh_common.consult_poll import EVERY, Unreadable, already_mailed
from cmuh_common.delivery_ledger import DeliveryLedger
from test_consult_decision_logic import _base_cfg, _JobHarness


def _it_is(monkeypatch, when: datetime) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(*when.timetuple()[:6])
    monkeypatch.setattr(cq, "datetime", Clock)


@pytest.fixture
def quiet(monkeypatch, tmp_path):
    monkeypatch.setattr(smtp_mail, "send_mail", lambda *a, **k: {})
    monkeypatch.setattr(cq, "_send_delivery_unknown_notice_async", lambda *a, **k: None)
    monkeypatch.setattr(cq, "_in_quiet_hours", lambda *a, **k: False)
    monkeypatch.setattr(cq, "get_settings_dir", lambda: str(tmp_path))
    monkeypatch.setattr(cq, "_ledger_obj", DeliveryLedger(str(tmp_path / "ledger.sqlite3")))


@pytest.mark.parametrize("how", ["ended before it was written down", "timed out, later confirmed", "timed out, confirmed the day after"])
def test_a_mail_that_arrived_is_not_sent_again_next_morning(monkeypatch, quiet, how):
    job = _JobHarness(monkeypatch, _base_cfg(), roster_texts=["測試甲B7(163)0900000013(測試乙)12/30(13:20)"])
    known, ended = {"0900000001|12/01|08:00"}, []
    monkeypatch.setattr(cq, "_baseline_initialized", lambda: True)
    monkeypatch.setattr(cq, "_load_notified", lambda: set(known))
    monkeypatch.setattr(cq, "_new_consult_ids", lambda ids: set(ids) - known)
    hand_over = cq.send_via_smtp

    def send(*a, **k):
        hand_over(*a, **k)
        if how.startswith("timed out") and len(job.sent) == 1:
            raise cq.DeliveryOutcomeUnknown("逾時")
        return {}

    def save(ids):
        if how.startswith("ended") and not ended:
            ended.append(True)
            raise RuntimeError("程式在這裡被結束")
        known.update(ids)
    monkeypatch.setattr(cq, "send_via_smtp", send)
    monkeypatch.setattr(cq, "_save_notified", save)

    _it_is(monkeypatch, datetime(2026, 12, 30, 13, 25))
    cq._do_full_job("poll")
    assert len(job.sent) == 1 and len(known) == 1
    looked = job.punch_calls
    if how.startswith("timed out"):
        cq._do_full_job("poll")                                     # 還不知道有沒有寄到：不寄，也不說已經通知過
        assert len(job.sent) == 1 and len(known) == 1
        if how.endswith("day after"):
            _it_is(monkeypatch, datetime(2026, 12, 31, 0, 5))
            cq._do_full_job("poll")                                 # 過了午夜，昨天那一封還沒有結果：一樣不寄（外審 PR #199）
            assert len(job.sent) == 1 and len(known) == 1
        for one in cq._get_ledger().unresolved():
            assert cq._get_ledger().resolve_unknown(one["delivery_id"], delivered=True)
    _it_is(monkeypatch, datetime(2026, 12, 31, 6, 1))
    cq._do_full_job("poll")
    assert len(job.sent) == 1 and len(known) == 2                   # 補記了
    assert job.punch_calls == looked                                # 不寄信的那幾輪不去登入打卡網頁


def test_a_mail_that_failed_is_tried_again(monkeypatch, quiet):
    job = _JobHarness(monkeypatch, _base_cfg(), roster_texts=["測試甲B7(163)0900000013(測試乙)12/30(13:20)"])
    monkeypatch.setattr(cq, "_baseline_initialized", lambda: True)
    monkeypatch.setattr(cq, "_load_notified", lambda: set())
    monkeypatch.setattr(cq, "_new_consult_ids", set)
    monkeypatch.setattr(cq, "_save_notified", lambda ids: None)
    hand_over, tries = cq.send_via_smtp, []

    def send(*a, **k):
        tries.append(True)
        if len(tries) == 1:
            raise ConnectionError("連不上")
        return hand_over(*a, **k) and {}
    monkeypatch.setattr(cq, "send_via_smtp", send)
    cq._do_full_job("poll")
    assert len(tries) == 2 and len(job.sent) == 1


def test_an_unreadable_list_is_told_at_once_then_once_an_hour(monkeypatch, quiet):
    job = _JobHarness(monkeypatch, _base_cfg(), roster_texts=None)
    clock, failures = [1_800_000_000.0], []
    monkeypatch.setattr(cq, "Unreadable", lambda path: Unreadable(path, lambda: clock[0]))
    monkeypatch.setattr(cq, "_note_job_failure", lambda _to, why: failures.append(why))
    told = []
    for _ in range(41):                                             # 每 3 分鐘一輪，兩個小時
        before = len(job.sent)
        cq._do_full_job("poll")
        if len(job.sent) > before:
            told.append((clock[0] - 1_800_000_000) / 60)
        clock[0] += 180
    assert told == [0, 60, 120]
    assert len(failures) == 38                                      # 其餘各輪算沒有成功，維護的人會收到告警


def test_unreadable_mail_that_was_not_sent_does_not_count(monkeypatch, quiet):
    job = _JobHarness(monkeypatch, _base_cfg(), roster_texts=None)
    monkeypatch.setattr(cq, "_note_job_failure", lambda *_a: None)
    hand_over = cq.send_via_smtp
    monkeypatch.setattr(cq, "send_via_smtp", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("連不上")))
    cq._do_full_job("poll")
    monkeypatch.setattr(cq, "send_via_smtp", hand_over)
    cq._do_full_job("poll")
    assert len(job.sent) == 1


def test_a_clock_that_was_set_back_does_not_silence_it(tmp_path):
    now = [5000.0]
    one = Unreadable(str(tmp_path / "told.json"), lambda: now[0])
    one.told()
    assert not one.due()
    now[0] = 4000.0
    assert one.due()
    now[0] = 5000.0 + EVERY
    assert one.due()


def test_a_ledger_that_cannot_be_read_does_not_stop_the_mail():
    class Broken:
        def occurrence_delivered(self, _keys):
            raise OSError("鎖住")
    assert already_mailed(Broken(), lambda day: ("k",), datetime(2027, 1, 2)) == ""
    assert already_mailed(None, lambda day: ("k",), datetime(2027, 1, 2)) == ""
