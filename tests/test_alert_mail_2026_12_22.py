# -*- coding: utf-8 -*-
"""通知信的寄送流程（`cmuh_common.alert_mail`）與止掛暫停閘門：實際執行，不寄信。"""
import logging

import pytest

from cmuh_common import alert_mail, delivery_reconcile, smtp_mail, stop_signup_alerts as ssa

TO = ["a@example.com", "b@example.com"]


class _Ledger:
    def __init__(self, claim="d1", broken=()):
        self.claim, self.broken = claim, set(broken)
        self.claims, self.calls = [], []

    def _maybe(self, name):
        if name in self.broken:
            raise OSError(f"{name} unavailable")

    def claim_initial_delivery(self, **kw):
        self._maybe("claim")
        self.claims.append(kw)
        return self.claim

    def mark_submitting(self, did):
        self._maybe("submitting")
        self.calls.append(("submitting", did))

    def record_refusals(self, did, refused):
        self._maybe("refusals")
        self.calls.append(("refusals", did, refused))

    def settle(self, did, **kw):
        self._maybe("settle")
        self.calls.append(("settle", did, kw))


@pytest.fixture
def world(monkeypatch):
    """`world(ledger, answer)`：answer 是 send_mail 的回傳值，或要丟出的例外。"""
    sent = []

    def setup(ledger, answer=None, refused_at_rcpt=None):
        def send_mail(**kw):
            sent.append(kw)
            if refused_at_rcpt is not None:
                kw["landed"] = kw["on_rcpt_result"]([], refused_at_rcpt)
            if isinstance(answer, Exception):
                raise answer
            return answer
        monkeypatch.setattr(smtp_mail, "send_mail", send_mail)
        monkeypatch.setattr(alert_mail, "_get_alert_ledger", lambda: ledger)
        return sent
    return setup


def _send(**kw):
    return alert_mail._send_alert_email_via_smtp("主旨", "內文", TO, **kw)


def test_a_sent_mail_is_registered_first_and_settled_after(world):
    ledger = _Ledger()
    sent = world(ledger)
    result = _send(business_key="alert:k", durable_body=True)
    assert bool(result) and not result.unknown
    claim = ledger.claims[0]
    assert (claim["business_key"], claim["body_text"], claim["occurrence_keys"]) == (
        "alert:k", "內文", ("alert:k",))
    assert claim["message_id"] and claim["message_id"] == sent[0]["message_id"], \
        "帳本與信要用同一個 Message-ID，之後才查得到"
    assert sent[0]["category"] == smtp_mail.CATEGORY_CLINICAL and sent[0]["max_retries"] == 0
    assert ledger.calls == [("submitting", "d1"), ("settle", "d1", {"refused": {}})]


def test_the_body_is_not_kept_unless_asked(world):
    ledger = _Ledger()
    world(ledger)
    _send(category="system")
    assert ledger.claims[0]["body_text"] == ""
    assert ledger.claims[0]["business_key"] == "alert:主旨"
    assert ledger.claims[0]["occurrence_keys"] == ()


def test_another_sender_already_has_it(world):
    sent = world(_Ledger(claim=""))
    assert not _send(business_key="alert:k") and not sent


@pytest.mark.parametrize("ledger", [None, _Ledger(broken=["claim"]), _Ledger(broken=["submitting"]),
                                    _Ledger(broken=["settle"])])
def test_a_broken_ledger_never_stops_the_mail(world, ledger):
    sent = world(ledger)
    assert _send(business_key="alert:k") and len(sent) == 1


def test_one_refused_recipient_is_named_but_not_resent(world, caplog):
    ledger, refused = _Ledger(), {"b@example.com": (550, b"no such user")}
    sent = world(ledger, answer=refused, refused_at_rcpt=refused)
    with caplog.at_level(logging.ERROR):
        assert _send(business_key="alert:k")
    assert "b@example.com" in caplog.text
    assert ("refusals", "d1", refused) in ledger.calls and sent[0]["landed"] is True


@pytest.mark.parametrize("stashed", [True, False, OSError("disk")])
def test_refusals_are_stashed_when_the_ledger_is_down(world, monkeypatch, caplog, stashed):
    seen = []

    def stash(did, refused):
        seen.append((did, refused))
        if isinstance(stashed, Exception):
            raise stashed
        return stashed
    monkeypatch.setattr(delivery_reconcile, "stash_refusal", stash)
    refused = {"b@example.com": (550, b"no")}
    sent = world(_Ledger(broken=["refusals"]), answer=refused, refused_at_rcpt=refused)
    with caplog.at_level(logging.ERROR):
        assert _send(business_key="alert:k"), "證據存不下來也照寄"
    assert seen == [("d1", refused)]
    assert sent[0]["landed"] is (stashed is True)
    assert ("沒有 durable 的逐位證據" in caplog.text) is (stashed is not True)


@pytest.mark.parametrize("error", [smtp_mail.SmtpNotConfiguredError("no account"), OSError("down")])
def test_a_failed_mail_can_be_tried_again(world, error):
    ledger = _Ledger()
    world(ledger, answer=error)
    result = _send(business_key="alert:k")
    assert not result and not result.unknown
    assert ledger.calls[-1] == ("settle", "d1", {"failed": True})


def test_an_unknown_outcome_carries_what_the_later_check_needs(world):
    ledger = _Ledger()
    sent = world(ledger, answer=smtp_mail.DeliveryOutcomeUnknown("timeout"))
    result = _send(business_key="alert:k")
    assert bool(result) and result.unknown
    assert (result.delivery_id, result.business_key) == ("d1", "alert:k")
    assert result.message_id == sent[0]["message_id"]
    assert ledger.calls[-1] == ("settle", "d1", {"unknown": True})


@pytest.mark.parametrize("broken", [False, True])
def test_closing_flushes_the_ledger_only_if_it_was_used(monkeypatch, broken):
    flushed = []

    class _Used:
        def flush(self):
            flushed.append(1)
            if broken:
                raise OSError("locked")
    monkeypatch.setattr(alert_mail, "_alert_ledger_obj", None)
    alert_mail._flush_delivery_ledger_before_exit()
    assert flushed == []
    monkeypatch.setattr(alert_mail, "_alert_ledger_obj", _Used())
    alert_mail._flush_delivery_ledger_before_exit()
    assert flushed == [1]


# ── 設定檔無法證明是哪一版 → 暫停止掛提醒 ─────────────────────────────────

def test_alerts_stop_while_the_settings_cannot_be_trusted(monkeypatch, caplog):
    bad = ["threshold_settings.json"]
    monkeypatch.setattr(ssa, "_unprovable_alert_logged", False)
    monkeypatch.setattr(ssa, "_settings_unprovable", lambda: bad)
    with caplog.at_level(logging.ERROR):
        assert "threshold_settings.json" in ssa._stop_alerts_suspended_reason()
        ssa._stop_alerts_suspended_reason()
    assert len(caplog.records) == 1, "同一個狀態只記一次"
    bad.clear()
    assert ssa._stop_alerts_suspended_reason() is None and not ssa._unprovable_alert_logged


def test_the_pause_can_be_switched_off_and_never_breaks_alerts(monkeypatch):
    def broken():
        raise OSError("disk")
    monkeypatch.setattr(ssa, "_settings_unprovable", broken)
    assert ssa._stop_alerts_suspended_reason() is None
    monkeypatch.setattr(ssa, "_settings_unprovable", lambda: ["x.json"])
    monkeypatch.setattr(ssa, "_SUSPEND_STOP_ALERTS_ON_UNPROVABLE_SETTINGS", False)
    assert ssa._stop_alerts_suspended_reason() is None


# ── 開關快照 ────────────────────────────────────────────────────────────────

class _Flag:
    def __init__(self, value):
        self.value = value

    def get(self):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


def test_only_doctors_switched_on_with_a_threshold_are_watched():
    names = list(ssa.ALERT_DOCTORS)

    class _App(ssa.StopSignupAlertsMixin):
        def _get_doctor_threshold_map(self, doctor_name):
            return {} if doctor_name == names[1] else {(0, "上午"): 60}
    app = _App()
    for name, value in zip(names, (True, True, False, RuntimeError("closed")), strict=True):
        setattr(app, ssa.ALERT_DOCTORS[name], _Flag(value))
    assert app._is_doctor_alert_enabled(names[0]) is True       # 快照建立前直接讀開關
    assert app._is_doctor_alert_enabled(names[3]) is False
    app._sync_alert_enabled_snapshot()
    assert app._alert_enabled == dict(zip(names, (True, True, False, False), strict=True))
    assert list(app._enabled_doctor_threshold_maps()) == [names[0]]
    assert app._is_doctor_alert_enabled("不在名單的醫師") is False
