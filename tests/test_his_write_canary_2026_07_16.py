# -*- coding: utf-8 -*-
"""HIS 寫入面契約金絲雀。

[2026-07-16] 初版:疑似院方改版時 fail-closed 停止自動寫入 + 跳警告視窗。
[2026-07-17 使用者定案] 改為【偵測 + 寄信通知一次、不擋、不跳窗】:實務上「誤擋 + 每按一次
  跳窗」比偶發改版更難用;改版風險由醫師現場判斷兜底(發現功能異常自行停用)。偵測集中在
  _sample_his_write_contract(找到主視窗時),寫入路徑不再有 gate。通知每個現況版本只寄一次,
  丟背景 daemon 緒寄(SMTP 逾時不可卡熱鍵)。校正基線 _HIS_CALIBRATED_VERSION=1150722
  (2026-07-28 HIS V.1150722.01、使用者實測【所有熱鍵功能皆正常】→ 選單 id 未位移,直接校正;
   前版 1150720 曾因改版把 同意書 669→670)。
採樣只用主視窗 title 版本號(選單多 owner-draw、動態文字讀不到 → 版本字串最可靠)。
"""
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest  # noqa: E402

import main  # noqa: E402
from _his_sources import patch_his  # noqa: E402
from cmuh_common import his_audit  # noqa: E402
from cmuh_common import his_contract as hc  # noqa: E402


def _title_of_calibrated() -> str:
    """組出「與現行校正版本相同」的主視窗標題。
    測試不該硬編碼版本號 —— 那會讓每次院方改版都要改一堆測試檔。"""
    return f"西醫門診醫師作業 V.{hc.CALIBRATED_VERSION}.01"
from cmuh_common import contract_canary as cc  # noqa: E402
from _main_sources import main_text  # noqa: E402


@pytest.fixture(autouse=True)
def _watchdog_enabled_by_default(monkeypatch, request):
    """本檔多數測試在驗「偵測到 HIS 改版後的寄信/去重」邏輯 → 送信面預設【本機啟用 watchdog】
    (2026-07-23 使用者:改版通知只由啟用 watchdog 的電腦寄)。直接測 helper 本身的
    test_watchdog_enabled_reads_master_enabled 除外(它自 patch watchdog_core.load_config);
    測 gate 行為的測試會在 body 內自行覆寫此預設。"""
    if request.node.name == "test_watchdog_enabled_reads_master_enabled":
        return
    monkeypatch.setattr(his_audit, "_watchdog_enabled_on_this_machine", lambda: True)
    monkeypatch.setattr(his_audit, "_his_drift_watchdog_gate_logged", False)


def _verdict(monkeypatch, title, baseline_fp=None):
    """以指定基線即時裁決(隔離基線檔),回 CanaryVerdict(純函式,不碰全域)。"""
    if baseline_fp is None:
        baseline_fp = {"title_version": his_audit._HIS_CALIBRATED_VERSION}
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp", lambda: baseline_fp)
    return his_audit._his_write_verdict_for(title)


# ── 採樣裁決(純函式 _his_write_verdict_for) ─────────────────────────────────
def test_verdict_ok_on_matching_version(monkeypatch):
    # 與校正版本相同 → OK。★版本字串由 his_contract 組出來,不再硬編碼★
    #  (2026-07-28 校正到 1150722 時,光是「改一個常數」就動到 4 支測試檔。)
    assert _verdict(monkeypatch, _title_of_calibrated()).status == cc.STATUS_OK


def test_verdict_drift_on_version_shift(monkeypatch):
    assert _verdict(monkeypatch, "西醫門診醫師作業 V.1150701.01").status == cc.STATUS_DRIFT


def test_verdict_unknown_when_no_version_string(monkeypatch):
    assert _verdict(monkeypatch, "西醫門診醫師作業").status == cc.STATUS_UNKNOWN


def test_verdict_uses_calibrated_baseline_from_file(monkeypatch):
    # 使用者校正過的基線(新版本)→ 該版本變 OK
    v = _verdict(monkeypatch, "西醫門診醫師作業 V.1150701.01",
                 baseline_fp={"title_version": "1150701"})
    assert v.status == cc.STATUS_OK


@pytest.mark.parametrize("title, expected", [
    ("西醫門診醫師作業 V.1151209.01", cc.STATUS_OK),
    ("西醫門診醫師作業 V.1151210.01", cc.STATUS_DRIFT),
])
def test_october_calibration_replaces_older_saved_baseline(monkeypatch, title, expected):
    """正式校正接手舊機器基線；已確認版本不誤報，下一版仍需通知。"""
    class _Baseline:
        def info(self, _surface):
            return {
                "fingerprint": {"title_version": "1150825",
                                "title_version_full": "1150825.01"},
                "calibrated_at": "2026-08-26T09:00:00",
            }

    monkeypatch.setattr(his_audit, "_contract_baseline", lambda: _Baseline())
    assert his_audit._his_write_baseline_fp() == {"title_version": "1151209"}
    assert his_audit._his_write_verdict_for(title).status == expected


def test_no_mutable_verdict_globals():
    # [codex P2] 不再保留可變全域裁決/指紋(自足採樣,免競態)
    assert not hasattr(main, "_his_write_verdict")
    assert not hasattr(main, "_his_current_fp")


def test_his_canary_policy_is_notify_only_and_routed():
    # [P2-04] HIS 寫入面政策 = NOTIFY_ONLY,且【單一可見宣告】;偵測走 policy_action 決策,
    # 不是散在各處直接判 is_drift 再私接行為。
    assert his_audit._HIS_CANARY_POLICY == cc.POLICY_NOTIFY_ONLY
    src = inspect.getsource(his_audit._sample_his_write_contract)
    assert "_canary_policy_action(v.status, _HIS_CANARY_POLICY)" in src, \
        "偵測應由政策 × 裁決映射決定動作(政策與裁決分離)"


# ── 改版偵測 = 通知不擋(_sample_his_write_contract → _notify_his_drift) ──────────
class _SyncThread:
    """把 threading.Thread 換成同步執行,讓寄信在測試內即時發生、可斷言(不等背景緒)。"""
    def __init__(self, target=None, daemon=None, name=None, **kw):
        self._t = target

    def start(self):
        if self._t:
            self._t()


def _notify_env(monkeypatch, baseline_fp=None):
    """隔離通知狀態:重置去重集合/一次性 log 旗標,寄信同步化並改記錄器。
    持久化隔離:seed 標記為已載(不讀檔)、persist 改 no-op(P2-03 持久化另有專門測試)。
    回 sent list。"""
    if baseline_fp is None:
        baseline_fp = {"title_version": his_audit._HIS_CALIBRATED_VERSION}
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp", lambda: baseline_fp)
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", True)   # 跳過 seed 的檔案 IO
    monkeypatch.setattr(his_audit, "_persist_his_drift_notified", lambda k: True)
    monkeypatch.setattr(his_audit, "_his_canary_warned", False)
    # 送信面「本機啟用 watchdog」由 autouse fixture _watchdog_enabled_by_default 預設。
    monkeypatch.setattr(main.threading, "Thread", _SyncThread)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: ["dev@example.com"])
    sent = []
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda subject, body, recipients, **k:
                        sent.append((subject, recipients)) or True)
    return sent


def test_drift_notifies_once_per_version_and_does_not_return_block(monkeypatch):
    # 偵測到改版 → 寄一次信;同版本再採樣不重寄(不洗版);不同新版本才再寄一次。
    sent = _notify_env(monkeypatch)
    assert his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01") is None  # 不擋、無回值
    assert len(sent) == 1 and "1150701" in sent[0][0]
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 同版本
    assert len(sent) == 1, "同一版本只寄一次(避免洗版)"
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150702.01")   # 另一新版本
    assert len(sent) == 2, "偵測到不同新版本才再寄一次"


def test_ok_and_unknown_do_not_notify(monkeypatch):
    sent = _notify_env(monkeypatch)
    his_audit._sample_his_write_contract(_title_of_calibrated())   # OK(=校正版本)
    his_audit._sample_his_write_contract("西醫門診醫師作業")               # 無版本→UNKNOWN
    assert sent == [], "契約一致/採不到版本都不寄信"


def test_notify_skips_when_no_recipients(monkeypatch):
    # 無收件人 → 不寄、不報錯(仍不擋)
    sent = _notify_env(monkeypatch)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: [])
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert sent == []


def test_notify_retries_until_send_succeeds(monkeypatch):
    # [codex] 「已通知」只在寄信成功後才記:寄失敗 → 下次找視窗仍會重試,不會因一次暫時性
    # SMTP 失敗就整個 process 再也不通知。
    sent = _notify_env(monkeypatch)
    outcome = {"ok": False}
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda s, b, r, **k: sent.append(s) or outcome["ok"])
    _k = f"1150701@{hc.CALIBRATED_VERSION}"              # 去重 key = 現況@基線
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 寄失敗(False)
    assert len(sent) == 1
    assert _k not in his_audit._his_drift_notified_versions, "寄失敗不得標記已通知"
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 重試
    assert len(sent) == 2, "上次寄失敗 → 應重試"
    outcome["ok"] = True
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 這次成功
    assert len(sent) == 3 and _k in his_audit._his_drift_notified_versions
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 成功後不再寄
    assert len(sent) == 3, "寄成功後同版本不再寄"


def test_dedup_uses_full_version_after_recalibration(monkeypatch):
    # [codex] 基線帶尾碼(實機重新校正後)時,同主版本的點版(.01/.02)是【不同】通知,
    # 不可因主版本相同而被去重吃掉。
    sent = _notify_env(monkeypatch,
                       baseline_fp={"title_version": "1150713",
                                    "title_version_full": "1150713.02"})
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150714.01")
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150714.02")   # 同主版本、不同點版
    assert len(sent) == 2, "同主版本的不同點版應各通知一次"


# ── 開發者 email:改版/維護訊息只寄開發者本人(使用者定案 2026-07-20) ──────────
def test_canary_drift_goes_to_developer_email_only(monkeypatch):
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", True)
    monkeypatch.setattr(his_audit, "_persist_his_drift_notified", lambda k: True)
    monkeypatch.setattr(main.threading, "Thread", _SyncThread)
    # (原本這裡 monkeypatch 一支叫 _load_alert_recipients 的模組級函式當 tripwire;
    #  它 2026-08-02 已因無呼叫端而刪除。真正的守衛是下面那句 sent 斷言,以及
    #  test_dev_notifications_use_developer_email_not_clinical 的原始碼檢查。)
    sent = []
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda s, b, r, **k: sent.append(list(r)) or True)
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    from cmuh_common import mail_contacts
    assert sent == [mail_contacts.builtin("developer")], \
        "改版訊息只寄開發者,不寄臨床止掛收件人"


def test_dev_notifications_use_developer_email_not_clinical():
    # 金絲雀/稽核維護訊息 → 開發者;止掛提醒(臨床)→ 仍用臨床收件人,不得改成開發者
    for fn in (his_audit._notify_his_drift, his_audit.audit_health_check,
               his_audit._notify_audit_mismatch):
        assert "_developer_alert_recipients()" in inspect.getsource(fn), \
            f"{fn.__name__} 應寄開發者 email"
    assert "_developer_alert_recipients" not in \
        inspect.getsource(main.AutomationApp._dispatch_future_stop_alert_inner), \
        "止掛提醒是臨床通知,不得改寄開發者"


# ── 2026-07-23:改版通知只由本機啟用 watchdog 的電腦寄(避免多台灌信) ─────────────
def test_his_drift_notification_gated_to_watchdog_machine(monkeypatch):
    # HIS 改版是全域事件,每台診間機都會各自偵測到 → 只有【本機啟用 watchdog】的電腦才寄
    # 改版通知,避免 N 台各寄一封灌爆開發者信箱。
    sent = _notify_env(monkeypatch)
    # 本機未啟用 watchdog → 偵測到改版但不寄(仍不擋、不報錯)
    monkeypatch.setattr(his_audit, "_watchdog_enabled_on_this_machine", lambda: False)
    assert his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01") is None
    assert sent == [], "非 watchdog 主機不得寄改版通知"
    # 同一台改成啟用 watchdog → 才會寄(其餘寄信邏輯不變)
    monkeypatch.setattr(his_audit, "_watchdog_enabled_on_this_machine", lambda: True)
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert len(sent) == 1 and "1150701" in sent[0][0], "watchdog 主機應寄改版通知"


def test_watchdog_enabled_reads_master_enabled(monkeypatch):
    # helper 直接反映 watchdog_config 的 master_enabled;缺欄位/讀取例外一律保守回 False
    # (寧可不寄,也不要因讀取例外讓每台機器都改回亂寄)。
    import cmuh_common.watchdog_core as wc
    monkeypatch.setattr(wc, "load_config", lambda: {"master_enabled": True})
    assert his_audit._watchdog_enabled_on_this_machine() is True
    monkeypatch.setattr(wc, "load_config", lambda: {"master_enabled": False})
    assert his_audit._watchdog_enabled_on_this_machine() is False
    monkeypatch.setattr(wc, "load_config", lambda: {})            # 缺欄位 → 預設 False
    assert his_audit._watchdog_enabled_on_this_machine() is False

    def _boom():
        raise RuntimeError("config unreadable")
    monkeypatch.setattr(wc, "load_config", _boom)
    assert his_audit._watchdog_enabled_on_this_machine() is False, "讀取例外一律視為未啟用"


def test_startup_seed_only_when_watchdog_enabled(monkeypatch):
    # [codex R1] 開機預載去重狀態(_seed_his_drift_notified_if_watchdog,由 startup 排程呼叫)
    # 也只在啟用 watchdog 時做 → 非 watchdog 機完全不碰 his_drift_notified.json(不 seed、
    # 不會因壞檔被 safe_load_json_ex 改名 .corrupt),與寄件 gate 契約一致。
    calls = []
    monkeypatch.setattr(his_audit, "_seed_his_drift_notified_once",
                        lambda: calls.append(1))
    monkeypatch.setattr(his_audit, "_watchdog_enabled_on_this_machine", lambda: False)
    his_audit._seed_his_drift_notified_if_watchdog()
    assert calls == [], "非 watchdog 機開機不得載回改版去重狀態(不碰持久化檔)"
    monkeypatch.setattr(his_audit, "_watchdog_enabled_on_this_machine", lambda: True)
    his_audit._seed_his_drift_notified_if_watchdog()
    assert calls == [1], "watchdog 機開機才載回去重狀態"


# ── P2-03:改版通知去重持久化 + 無收件人不起緒 ───────────────────────────────
def test_notify_key_includes_baseline():
    # 同一現況版本、不同基線 → 不同 key(重新校正後真改版不被舊記錄永久壓住)
    v1 = cc.compare_fingerprint("his_menu", {"title_version": "1150713"},
                                {"title_version": "1150701"})
    v2 = cc.compare_fingerprint("his_menu", {"title_version": "1150800"},
                                {"title_version": "1150701"})
    assert his_audit._his_drift_notify_key(v1) == "1150701@1150713"
    assert his_audit._his_drift_notify_key(v2) == "1150701@1150800"


def test_notified_versions_persist_across_restart(monkeypatch, tmp_path):
    # [P2-03] 重啟後同一改版版本【不再重寄】:寄成功寫進磁碟,seed 從磁碟載回。
    import json
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", False)
    monkeypatch.setattr(main.threading, "Thread", _SyncThread)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: ["dev@example.com"])
    sent = []
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda s, b, r, **k: sent.append(s) or True)

    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert len(sent) == 1
    saved = json.loads((tmp_path / his_audit.HIS_DRIFT_NOTIFIED_FILENAME)
                       .read_text(encoding="utf-8"))
    assert "1150701@1150713" in saved, "寄成功應寫進持久化檔"

    # 模擬重啟:清空記憶體集合、重設 seed 旗標(檔案保留)
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", False)
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert len(sent) == 1, "重啟後同一改版版本不得重寄(已持久化)"


def test_no_recipient_does_not_spawn_thread(monkeypatch):
    # [P2-03] 無收件人時【不起緒】—— 否則沒設收件人時每次找視窗都堆一條立即結束的背景緒
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", True)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: [])
    threads = []

    class _CountThread:
        def __init__(self, *a, **k):
            threads.append(1)

        def start(self):
            pass

    monkeypatch.setattr(main.threading, "Thread", _CountThread)
    for _ in range(5):
        his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert threads == [], "無收件人時不得起任何寄信緒"


def test_seed_loads_persisted_notified(monkeypatch, tmp_path):
    # seed 把磁碟記錄載入記憶體集合(冪等)
    # ★時間戳要用今天★:寫死日期的話,過了保留天數(HIS_DRIFT_NOTIFIED_RETAIN_DAYS)
    #   這筆會被當成過期剪掉 —— 2026-07-19 + 120 天 = 2026-11-16,當天起測試就失敗。
    import json
    from datetime import datetime
    (tmp_path / his_audit.HIS_DRIFT_NOTIFIED_FILENAME).write_text(
        json.dumps({"1150701@1150713": datetime.now().isoformat(timespec="seconds")}),
        encoding="utf-8")
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", False)
    his_audit._seed_his_drift_notified_once()
    assert "1150701@1150713" in his_audit._his_drift_notified_versions


def test_persist_prunes_old_entries(monkeypatch, tmp_path):
    # 超過保留天數的舊項讀取時剪掉(改版罕見,避免無限膨脹)
    import json
    old = "2000-01-01T00:00:00"
    (tmp_path / his_audit.HIS_DRIFT_NOTIFIED_FILENAME).write_text(
        json.dumps({"old@x": old}), encoding="utf-8")
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    d, transient = his_audit._load_his_drift_notified()
    assert d == {} and transient is False, "超過保留天數的舊項應被剪掉"


def test_seed_transient_read_error_does_not_mark_loaded(monkeypatch):
    # [codex P2] 暫時性讀取失敗(檔案被鎖)不得標記 seed 完成 —— 否則把「暫時讀不到」當成
    # 「沒有任何已通知記錄」,先前已通知的版本會重寄。下次呼叫會再試。
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", False)
    monkeypatch.setattr(his_audit, "_safe_load_json_ex", lambda *a, **k: ({}, "error"))
    his_audit._seed_his_drift_notified_once()
    assert his_audit._his_drift_persist_loaded is False
    assert his_audit._his_drift_notified_versions == set()


def test_notify_deferred_when_dedup_state_cannot_load(monkeypatch):
    # [codex P2] 去重狀態暫時載不進(檔案被鎖)→ 本次【不寄】,避免把已通知版本重寄;
    # 檔案鎖解除後(load 正常)才寄。
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", False)
    monkeypatch.setattr(his_audit, "_persist_his_drift_notified", lambda k: True)
    monkeypatch.setattr(main.threading, "Thread", _SyncThread)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: ["dev@example.com"])
    sent = []
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda s, b, r, **k: sent.append(s) or True)
    # 暫時性讀取失敗 → seed 載不進 → 不寄
    monkeypatch.setattr(his_audit, "_safe_load_json_ex", lambda *a, **k: ({}, "error"))
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert sent == [], "去重狀態載不進時不得寄(避免重寄已通知版本)"
    # 鎖解除 → seed 載到(空)→ 正常寄
    monkeypatch.setattr(his_audit, "_safe_load_json_ex", lambda *a, **k: ({}, "missing"))
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")
    assert len(sent) == 1


def test_pending_persist_retry_runs_in_background(monkeypatch):
    # [codex P2] 補寫是檔案 IO,不可在找視窗/熱鍵路徑同步做 → 必須丟背景緒
    src = inspect.getsource(his_audit._retry_pending_his_drift_persist)
    assert "threading.Thread(" in src and "_persist_his_drift_notified" in src, \
        "pending 補寫應在背景緒做,不可同步阻塞熱鍵路徑"
    assert "_his_drift_persist_retry_inflight" in src, "應有 in-flight 擋並發(避免堆緒)"


def test_persist_transient_error_does_not_overwrite(monkeypatch, tmp_path):
    # [codex P2] 讀到暫時性錯誤 → 不可用只含新 key 的 dict 覆寫,清掉既有記錄
    import json
    p = tmp_path / his_audit.HIS_DRIFT_NOTIFIED_FILENAME
    p.write_text(json.dumps({"A@x": "2026-07-19T10:00:00"}), encoding="utf-8")
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(his_audit, "_safe_load_json_ex", lambda *a, **k: ({}, "error"))
    assert his_audit._persist_his_drift_notified("B@y") is False, "暫時性錯誤應回 False"
    assert "A@x" in json.loads(p.read_text(encoding="utf-8")), "原檔不得被覆寫清空"


def test_failed_persist_stays_pending_no_resend_then_retries(monkeypatch):
    # [codex P2] 寄成功但持久化失敗 → 本 process 不重寄(記憶體已記),留 pending;下次偵測
    # 補寫(不重寄);寫成功清 pending → 重啟後不重寄。
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    monkeypatch.setattr(his_audit, "_his_drift_notified_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_inflight_versions", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_pending", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_retry_inflight", set())
    monkeypatch.setattr(his_audit, "_his_drift_no_recipient_logged", set())
    monkeypatch.setattr(his_audit, "_his_drift_persist_loaded", True)
    monkeypatch.setattr(main.threading, "Thread", _SyncThread)
    monkeypatch.setattr(his_audit, "_developer_alert_recipients", lambda: ["dev@example.com"])
    sent = []
    monkeypatch.setattr(his_audit, "_send_alert_email_via_smtp",
                        lambda s, b, r, **k: sent.append(s) or True)
    persist_ok = {"v": False}
    persist_calls = []
    monkeypatch.setattr(his_audit, "_persist_his_drift_notified",
                        lambda k: persist_calls.append(k) or persist_ok["v"])
    k = "1150701@1150713"
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 寄成功、持久化失敗
    assert len(sent) == 1
    assert k in his_audit._his_drift_notified_versions      # 記憶體已記 → 本 process 不重寄
    assert k in his_audit._his_drift_persist_pending        # 但留 pending 待補寫
    persist_ok["v"] = True
    his_audit._sample_his_write_contract("西醫門診醫師作業 V.1150701.01")   # 補寫(不重寄)
    assert len(sent) == 1, "不得重寄"
    assert len(persist_calls) == 2 and k not in his_audit._his_drift_persist_pending


def test_drift_seed_wired_into_startup():
    src = main_text()
    # [codex R1] 開機背景載入已通知改版記錄(避免檔案 IO 落在熱鍵路徑),但走 _if_watchdog
    # 版:非 watchdog 機不 seed、不碰 his_drift_notified.json。
    assert '"canary-drift-seed", _seed_his_drift_notified_if_watchdog' in src, \
        "開機應背景載入已通知改版記錄,且受 watchdog gate 保護"


def test_no_blocking_write_gate_anywhere():
    # [使用者定案] 舊的 fail-closed 寫入閘門已整支移除;寫入路徑不得再引用它。
    assert not hasattr(main, "_his_write_contract_ok"), "阻擋式寫入 gate 應已移除"
    for fn in (main._script_code_input_adaptive, main._update_uvb_dose_core,
               main._f11_快速完成_main, main.script_F9_F10_consent_form_adaptive):
        assert "_his_write_contract_ok" not in inspect.getsource(fn), \
            f"{fn.__name__} 不應再有阻擋式 gate(改為偵測+通知不擋)"


def test_sampling_wired_into_find_window():
    src = inspect.getsource(main._find_hospital_main_window)
    assert "_sample_his_write_contract" in src, "找到主視窗時應採樣 HIS 寫入契約(偵測+通知)"


# ── 版本尾碼(.01/.02):安全 opt-in DRIFT ─────────────────────────────────────
def test_suffix_ignored_when_baseline_has_no_suffix(monkeypatch):
    # 隱性硬編碼基線只有主版本(無尾碼)→ 尾碼【不】比對(不會一開機把功能全判成改版)。
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    assert his_audit._his_write_verdict_for("西醫門診醫師作業 V.1150713.99").status == cc.STATUS_OK
    assert his_audit._his_write_verdict_for("西醫門診醫師作業 V.1150713").status == cc.STATUS_OK


def test_suffix_drift_after_recalibration(monkeypatch):
    # 使用者實機重新校正後,基線帶尾碼(title_version_full)→ 此後尾碼變動(.01→.02)才判 DRIFT。
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713",
                                 "title_version_full": "1150713.02"})
    assert his_audit._his_write_verdict_for("西醫門診醫師作業 V.1150713.02").status == cc.STATUS_OK
    assert his_audit._his_write_verdict_for("西醫門診醫師作業 V.1150713.03").status == cc.STATUS_DRIFT


def test_sample_fp_includes_full_version():
    # 採樣現況指紋同時含主版本與含尾碼的完整版本(供實機校正後尾碼比對)
    fp = his_audit.sample_his_current_fp("西醫門診醫師作業 V.1150713.02")
    assert fp == {"title_version": "1150713", "title_version_full": "1150713.02"}
    assert his_audit.sample_his_current_fp("西醫門診醫師作業") is None   # 無版本 → None


# ── 重新校正 UI(設定頁)─────────────────────────────────────────────────────
def _recal_env(monkeypatch, tmp_path_or_file, title, hwnd=123):
    monkeypatch.setattr(his_audit, "_contract_baseline_singleton", None)
    patch_his(monkeypatch, main, "_find_hospital_main_window", lambda: hwnd)
    monkeypatch.setattr(his_audit, "_his_title_of", lambda h: title)
    patch_his(monkeypatch, main, "_his_title_of", lambda h: title)


def test_recalibrate_self_sufficient_no_global():
    # [codex P1] 重新校正自足即時採樣,不得讀已移除的全域 _his_current_fp。
    recal_src = inspect.getsource(main.AutomationApp._recalibrate_his_canary)
    assert "sample_his_current_fp(_his_title_of(" in recal_src, "重新校正應自足採樣"
    assert "fp = _his_current_fp" not in recal_src, "重新校正不得讀全域 _his_current_fp"


def test_recalibrate_writes_current_version_as_baseline(monkeypatch, tmp_path):
    # 現況版本 1150701 → 校正後基線=1150701(含尾碼 full)
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    _recal_env(monkeypatch, tmp_path, "西醫門診醫師作業 V.1150701.01")
    monkeypatch.setattr(main.messagebox, "askyesno", lambda *a, **k: True)
    monkeypatch.setattr(main.messagebox, "showinfo", lambda *a, **k: None)

    app = main.AutomationApp.__new__(main.AutomationApp)
    main.AutomationApp._recalibrate_his_canary(app)

    # 基線檔已記錄現況版本(含尾碼 full;實機重新校正後尾碼才納入 DRIFT 判定)
    assert his_audit._contract_baseline().get("his_menu") == {
        "title_version": "1150701", "title_version_full": "1150701.01"}
    # 校正後同版本 → 不再判改版(OK)
    assert his_audit._his_write_verdict_for(
        "西醫門診醫師作業 V.1150701.01").status == cc.STATUS_OK


def test_recalibrate_aborts_when_no_version(monkeypatch, tmp_path):
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(tmp_path / name))
    _recal_env(monkeypatch, tmp_path, "西醫門診醫師作業")     # 找到視窗但無版本號
    warned = {"w": False}
    monkeypatch.setattr(main.messagebox, "showwarning",
                        lambda *a, **k: warned.update(w=True))
    yes = {"asked": False}
    monkeypatch.setattr(main.messagebox, "askyesno",
                        lambda *a, **k: yes.update(asked=True) or True)
    app = main.AutomationApp.__new__(main.AutomationApp)
    main.AutomationApp._recalibrate_his_canary(app)
    assert warned["w"] is True and yes["asked"] is False   # 無版本 → 警告、不寫基線


def test_recalibrate_shows_error_not_success_when_refused(monkeypatch, tmp_path):
    # [codex] 基線檔為較新版本 schema → set 被拒 → 顯示錯誤、不可誤報「已校正」
    import json
    p = tmp_path / "contract_baseline.json"
    p.write_text(json.dumps({"schema_version": 999, "surfaces": {}}),
                 encoding="utf-8")
    monkeypatch.setattr(his_audit, "get_conf_path", lambda name: str(p))
    _recal_env(monkeypatch, p, "西醫門診醫師作業 V.1150701.01")
    monkeypatch.setattr(main.messagebox, "askyesno", lambda *a, **k: True)
    calls = {"error": False, "info": False}
    monkeypatch.setattr(main.messagebox, "showerror",
                        lambda *a, **k: calls.update(error=True))
    monkeypatch.setattr(main.messagebox, "showinfo",
                        lambda *a, **k: calls.update(info=True))
    app = main.AutomationApp.__new__(main.AutomationApp)
    main.AutomationApp._recalibrate_his_canary(app)
    assert calls["error"] is True and calls["info"] is False, \
        "被拒時應顯示錯誤、不得顯示成功"
    assert json.loads(p.read_text(encoding="utf-8"))["schema_version"] == 999


def test_canary_settings_wired_into_settings_tab():
    src = inspect.getsource(main.AutomationApp._create_settings_tab)
    assert "_build_canary_settings(left_column)" in src


def test_canary_settings_copy_says_notify_not_block():
    # [使用者定案 2026-07-17] 文案須與行為一致:改版=寄信通知、【不擋不影響操作】;
    # 不得再宣稱會「停止自動寫入」或「未納入契約閘門」,也不得把 F11 誤標成「轉診」。
    src = inspect.getsource(main.AutomationApp._build_canary_settings)
    assert "寄信通知" in src, "應說明改版時寄信通知"
    assert "不會擋住自動寫入" in src, "應明說不擋自動寫入"
    assert "停止自動寫入" not in src, "已不再擋,不可宣稱停止自動寫入"
    assert "未納入契約閘門" not in src
    assert "F11 轉診" not in src, "F11 是快速完成,非轉診"


def test_canary_status_text_now_reflects_live_sample(monkeypatch):
    app = main.AutomationApp.__new__(main.AutomationApp)
    # 找不到視窗 → 尚未偵測(誠實,不 stale)
    patch_his(monkeypatch, main, "_find_hospital_main_window", lambda: 0)
    assert "尚未偵測" in main.AutomationApp._canary_status_text_now(app)
    # 找到視窗 + DRIFT title → 顯示疑似改版
    patch_his(monkeypatch, main, "_find_hospital_main_window", lambda: 123)
    monkeypatch.setattr(his_audit, "_his_title_of", lambda h: "西醫門診醫師作業 V.1150701.01")
    patch_his(monkeypatch, main, "_his_title_of", lambda h: "西醫門診醫師作業 V.1150701.01")
    monkeypatch.setattr(his_audit, "_his_write_baseline_fp",
                        lambda: {"title_version": "1150713"})
    assert "改版" in main.AutomationApp._canary_status_text_now(app)


# ══ [2026-08-27 使用者定案] 程式碼的校正比機器那次校正更晚 → 以程式碼為準 ══
class TestTheCodeCalibrationSupersedesAnOlderMachineBaseline:
    """★每台機器各按一次按鈕才算數,是這個機制的實際成本★:每次院方改版,
    所有曾按過「重新校正」的機器都會用自己那份舊基線蓋掉程式碼的新校正,
    於是團隊已實測、寫進 `CALIBRATION_HISTORY`(帶憑據)的校正對它們不算數。

    ★判準是【哪一次驗證比較新】,不是版本號大小★ —— 見
    `_code_calibration_supersedes` 的說明(版本號比較會讓「重新校正」在
    HIS 落後的機器上變成謊報成功的空操作)。
    """

    @staticmethod
    def _resolve(monkeypatch, *, code_day, machine_at, fp,
                 code_ver="1150825"):
        monkeypatch.setattr(his_audit, "_HIS_CALIBRATED_VERSION", code_ver)

        class _Cal:
            date = code_day

        class _Contract:
            CALIBRATION_HISTORY = (_Cal(),)
        monkeypatch.setattr(his_audit, "_HIS_CONTRACT", _Contract())

        class _B:
            def info(self, _surface):
                if fp is None:
                    return None
                return {"fingerprint": fp, "calibrated_at": machine_at}
        monkeypatch.setattr(his_audit, "_contract_baseline", lambda: _B())
        return his_audit._his_write_baseline_fp()

    def test_a_later_code_calibration_takes_over(self, monkeypatch):
        """信裡那台:機器 2026-07-13 校正在 1150713.02,程式碼 08-26 校正到 1150825。"""
        got = self._resolve(
            monkeypatch, code_day="2026-08-26",
            machine_at="2026-07-13T09:12:00",
            fp={"title_version": "1150713",
                "title_version_full": "1150713.02"})
        assert got == {"title_version": "1150825"}

    def test_a_later_machine_calibration_is_kept(self, monkeypatch):
        """★「重新校正」按鈕必須真的有效★:使用者今天在該機實測後校正,
        即使那台的 HIS 版本比程式碼的校正版本【舊】,也要以機器為準 ——
        否則按鈕顯示「已記錄為新基線」卻立刻又報改版。
        ★反例只靠時間先後分勝負★(與上一條只差 calibrated_at)。"""
        fp = {"title_version": "1150701", "title_version_full": "1150701.01"}
        assert self._resolve(monkeypatch, code_day="2026-08-26",
                             machine_at="2026-08-27T10:00:00",
                             fp=dict(fp)) == fp

    def test_the_same_day_keeps_the_machine_baseline(self, monkeypatch):
        """同一天:保留機器那份 —— 它多帶了 `title_version_full`,是使用者
        刻意校正出來的尾碼敏感度,接手會把它降級成不比對尾碼。"""
        fp = {"title_version": "1150825", "title_version_full": "1150825.01"}
        assert self._resolve(monkeypatch, code_day="2026-08-26",
                             machine_at="2026-08-26T08:00:00",
                             fp=dict(fp)) == fp

    def test_an_unparseable_timestamp_is_never_overridden(self, monkeypatch):
        """★比不出來就保留機器基線★:缺 `calibrated_at`(舊 schema 寫的檔)
        或格式怪,都不可以讓使用者親手按過的校正被無聲蓋掉。"""
        fp = {"title_version": "1150713"}
        # ★含一個「長度剛好 10 卻不是日期」的值★(外審 2026-08-27):
        #   只看長度的話 `0000-00-00` 會通過形狀檢查,而字典序又必然小於任何
        #   真日期 → 程式碼反而無條件接手,正好與 fail-safe 方向相反。
        #   ★反例只靠「有沒有真的解析」分勝負★:其餘壞值都被長度擋掉,
        #   量不到這條規則。
        for bad in (None, "", "壞掉的值", "26/07/13", "0000-00-00",
                    "2026-13-45", "2026-08-3X"):
            assert self._resolve(monkeypatch, code_day="2026-08-26",
                                 machine_at=bad, fp=dict(fp)) == fp

    def test_a_broken_calibration_history_keeps_the_machine_baseline(
            self, monkeypatch):
        """★會拋的那條路也要保留機器基線★:`CALIBRATION_HISTORY` 被清空/改壞
        時 `[0].date` 會 IndexError —— 那時候絕不可以接手,使用者親手按過的
        校正不能因為程式碼這邊壞掉而失效。
        (★反例要真的走到 except★:上一條的壞字串都被長度檢查先擋下,
        量不到這個分支 —— 突變驗證抓到過。)"""
        fp = {"title_version": "1150713"}
        monkeypatch.setattr(his_audit, "_HIS_CALIBRATED_VERSION", "1150825")

        class _Empty:
            CALIBRATION_HISTORY = ()
        monkeypatch.setattr(his_audit, "_HIS_CONTRACT", _Empty())

        class _B:
            def info(self, _surface):
                return {"fingerprint": fp, "calibrated_at": "2026-07-13T09:00:00"}
        monkeypatch.setattr(his_audit, "_contract_baseline", lambda: _B())
        assert his_audit._his_write_baseline_fp() == fp

    def test_no_baseline_file_still_falls_back_to_code(self, monkeypatch):
        assert self._resolve(monkeypatch, code_day="2026-08-26",
                             machine_at=None, fp=None) == {
            "title_version": "1150825"}

    def test_the_stale_machine_now_gets_warned(self, monkeypatch):
        """★落後的機器【應該】被通知★:選單 id 只有一組(對應程式碼的校正)。
        HIS 仍停在舊版的那台,原本因為「基線=現況」而靜悄悄地拿新版 id 去按
        舊版選單;接手之後它會被判為改版 —— 這是修正,不是誤報。"""
        v = _verdict(monkeypatch, "西醫門診醫師作業 V.1150713.02",
                     baseline_fp={"title_version": "1150825"})
        assert v.status == cc.STATUS_DRIFT
