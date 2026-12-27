"""讀不到、被占用、設定視窗開著：都不能讓設定不見，也不能把正在填的視窗關掉。"""
import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

import autoclock
import consult_query as cq
from cmuh_common import atomic_io, watchdog_core as wd

GOOD = {"username": "T00001", "password": "x", "recipients": ["a@example.invalid"], "poll_interval_minutes": 7}


# ── 會診設定檔 ──
@pytest.fixture
def config(monkeypatch, tmp_path):
    path = tmp_path / "consult_query_config.json"
    path.write_text(json.dumps(GOOD), encoding="utf-8")
    monkeypatch.setattr(cq, "CONFIG_FILE", path)
    monkeypatch.setattr(cq, "_good_config", {})
    monkeypatch.setattr(cq, "_config_status", ["missing"])
    monkeypatch.setattr(cq.time, "sleep", lambda _s: None)
    return path


@pytest.fixture
def held(monkeypatch):
    """設定檔正被別的程式占用：讀不到，但寫得進去（占用得很短時就是這樣）。"""
    real = open

    def busy(name, *args, **kwargs):
        if str(name).endswith("consult_query_config.json"):
            raise PermissionError(13, "in use")
        return real(name, *args, **kwargs)
    return lambda: monkeypatch.setattr(atomic_io, "open", busy, raising=False), lambda: monkeypatch.setattr(atomic_io, "open", real, raising=False)


def test_a_file_that_cannot_be_read_is_never_written(config, held):
    before = config.read_bytes()
    held[0]()
    cfg = cq.load_config()
    assert config.read_bytes() == before
    assert cq.config_unreadable() and not cq._has_his_credentials(cfg)
    assert cfg["require_authenticated_trigger"] is True


def test_the_last_good_settings_stay_in_use(config, held):
    first = cq.load_config()
    before = config.read_bytes()
    held[0]()
    assert cq.load_config() == first and first["username"] == "T00001" and first["poll_interval_minutes"] == 7
    assert config.read_bytes() == before
    held[1]()
    assert cq.load_config() == first and not cq.config_unreadable()


def test_what_a_caller_changes_does_not_reach_the_kept_settings(config, held):
    cq.load_config()["recipients"].append("b@example.invalid")
    held[0]()
    assert cq.load_config()["recipients"] == ["a@example.invalid"]


def test_a_damaged_file_does_not_stop_a_running_program(config):
    first = cq.load_config()
    config.write_text('{"username": "T0', encoding="utf-8")
    assert cq.load_config() == first and not config.exists()
    assert cq.load_config() == first                            # 壞檔已移到旁邊，之後是「沒有檔案」


def test_an_old_file_is_still_brought_up_to_date(config):
    config.write_text(json.dumps({**GOOD, "poll_interval_minutes": 15, "require_authenticated_trigger": False}), encoding="utf-8")
    cfg = cq.load_config()
    saved = json.loads(config.read_text(encoding="utf-8"))
    assert cfg["poll_interval_minutes"] == saved["poll_interval_minutes"] == 3
    assert saved["require_authenticated_trigger"] is True and saved["username"] == "T00001"


def test_waiting_for_a_busy_file(config, held, monkeypatch):
    held[0]()
    waits = []
    monkeypatch.setattr(cq.time, "sleep", lambda s: (waits.append(s), held[1]() if len(waits) == 3 else None))
    assert cq.load_config_patiently(30)["username"] == "T00001" and len(waits) == 3


def test_a_window_that_could_not_read_does_not_save(monkeypatch):
    said, saved = [], []
    monkeypatch.setattr(cq, "messagebox", SimpleNamespace(showerror=lambda title, text: said.append(title)))
    monkeypatch.setattr(cq, "save_config", lambda cfg: saved.append(cfg) or True)
    window = SimpleNamespace(_unreadable=True, _field_problem=lambda: "", _collect=lambda: {}, _filled=lambda: ((), ()), _changed=lambda: None)
    assert cq.ConfigApp._save(window) is False and said == ["沒有儲存"] and not saved
    window._unreadable = False
    assert cq.ConfigApp._save(window) is True and saved == [{}]


def test_missing_settings_are_said_once_a_day(monkeypatch):
    said = []
    monkeypatch.setattr(cq, "_notify", lambda title, text: said.append(text))
    monkeypatch.setattr(cq, "_not_running_said", [None])
    cq._say_not_running("沒有收件人")
    cq._say_not_running("沒有收件人")
    assert len(said) == 1 and "沒有收件人" in said[0]
    cq._not_running_said[0] = date(2026, 1, 1)
    cq._say_not_running("沒有 HIS 帳號或密碼")
    assert len(said) == 2


# ── 打卡設定視窗 ──
@pytest.fixture
def start(monkeypatch):
    """跑 `autoclock.main()`，記下順序；視窗、紀錄檔和健康檢查都是假的。"""
    did: list[str] = []
    for name in ("_setup_clock_logging", "set_dpi_awareness"):
        monkeypatch.setattr(autoclock, name, lambda: None)
    monkeypatch.setattr(autoclock, "single_instance_gate", lambda: "free")
    monkeypatch.setattr(autoclock, "report_single_instance_state", lambda _s: None)
    monkeypatch.setattr(autoclock, "load_config", lambda: [])
    monkeypatch.setattr(autoclock, "accounts_data", [])
    monkeypatch.setattr(autoclock, "_config_load_failed", False)
    monkeypatch.setattr(autoclock, "_config_restart_requested", True)
    monkeypatch.setattr(autoclock, "ClockApp", lambda _a: did.append("window") or SimpleNamespace(
        mainloop=lambda: did.append("closed"), after=lambda ms, _again: did.append(f"alive {ms}")))
    monkeypatch.setattr(autoclock, "_run_test_ui", lambda: did.append("test"))
    monkeypatch.setattr(autoclock, "restart_handshake_active", lambda: True)
    monkeypatch.setattr(autoclock, "restart_handshake_signal", lambda state: did.append(state) or True)
    monkeypatch.setattr("cmuh_common.pidfile.write_pid_file", lambda name: did.append(f"pid {name}"))
    monkeypatch.setattr("cmuh_common.retention.start_background_sweeper", lambda *_a, **_k: None)
    monkeypatch.setattr("cmuh_common.health.start_health_monitor", lambda *_a, **_k: None)
    hooks = sys.excepthook, autoclock.threading.excepthook

    def run(*flags):
        monkeypatch.setattr(sys, "argv", ["autoclock.py", *flags])
        did.clear()
        autoclock.main()
        return list(did)
    yield run
    sys.excepthook, autoclock.threading.excepthook = hooks


@pytest.mark.parametrize("flags, order", [
    (["--configure"], ["window", "ready", "closed"]),
    (["--configure-if-empty", "--configure"], ["window", "ready", "closed"]),
    (["--test-login"], ["ready", "test"]),
    (["--configure-if-empty"], ["pid autoclock", "window", "alive 60000", "ready", "closed"]),
])
def test_a_settings_window_says_it_is_ready(start, flags, order):
    assert start(*flags) == order


def test_a_first_setup_window_keeps_telling_the_watchdog_it_is_open(caplog):
    """命令列跟背景模式一樣的設定視窗：紀錄一直有更新，填多久都不會被當成卡住。"""
    from cmuh_common.pidfile import window_alive
    later = []
    window = SimpleNamespace(after=lambda ms, again: later.append((ms, again)))
    with caplog.at_level("INFO"):
        window_alive(window)
        for _ in range(6):                                      # 六分鐘
            later.pop()[1]()
    assert len(caplog.records) == 7 and later[0][0] == 60_000 and 60 < min(p["max_stale_sec"] or 999 for p in wd.DEFAULT_CONFIG["programs"])


def test_the_consult_window_opened_without_an_account_does_the_same():
    src = Path(cq.__file__).read_text(encoding="utf-8")
    first = src[src.index("首次啟動或尚未設定 HIS 帳號/密碼，先開啟設定視窗"):][:260]
    assert first.index("window = ConfigApp()") < first.index("window_alive(window)") < first.index("window.mainloop()")


# ── 守護程式 ──
CLOCK = "中國醫皮膚科打卡程式"


@pytest.mark.parametrize("line, window", [
    (f'"C:\\py\\pythonw.exe" "C:\\a b\\{CLOCK}.pyw" --configure', True), (f"pythonw.exe {CLOCK}.pyw --test-login", True),
    (f"pythonw.exe {CLOCK}.pyw --configure-if-empty --configure", True),
    (f"pythonw.exe {CLOCK}.pyw --configure-if-empty", False), (f"pythonw.exe {CLOCK}.pyw", False), ("", False),
])
def test_which_ones_are_settings_windows(line, window):
    assert wd.is_settings_window(line) is window
    assert wd.find_matching_pids([{"pid": 5, "cmdline": line}], CLOCK) == ([5] if CLOCK in line and not window else [])


def test_the_other_way_of_finding_programs_skips_them_too(monkeypatch):
    monkeypatch.setattr(wd, "_read_wmic_python_process_csv", lambda **_k: f"Node,CommandLine,ProcessId\nPC,pythonw.exe {CLOCK}.pyw --configure,41\nPC,pythonw.exe {CLOCK}.pyw,42\n")
    assert wd._wmic_find_pids(CLOCK) == [42]


@pytest.mark.parametrize("background", [False, True])
def test_a_window_being_filled_in_is_never_closed(monkeypatch, tmp_path, background):
    """紀錄 310 秒沒更新：只有設定視窗時只觀察；背景的那一個卡住時，只關背景的。"""
    (tmp_path / "clock.pyw").write_text("")
    (tmp_path / "clock.log").write_text("")
    killed = []
    monkeypatch.setattr(wd, "_ROOT", tmp_path)
    for name, value in {"current_session_id": 1, "log_status": (True, 310.0, wd.LOG_OK), "claim_action_lock": True, "_wmic_find_pids": [],
                        "_authorize_restart": wd.RESTART_AUTH_OK, "_find_pids_holding_mutex": [], "start_program": 99}.items():
        monkeypatch.setattr(wd, name, lambda *_a, value=value, **_k: value)
    monkeypatch.setattr(wd, "kill_pids_verified", lambda pids, *_a: killed.extend(pids) or list(pids))
    monkeypatch.setattr(wd.time, "sleep", lambda _s: None)
    monkeypatch.setattr("cmuh_common.single_instance.is_instance_running", lambda _n: True)
    prog = {"name": "打卡", "pyw": "clock.pyw", "log_path": "clock.log", "process_match": CLOCK, "mutex_name": "x", "max_stale_sec": 300}
    procs = [{"pid": 41, "cmdline": f"pythonw.exe {CLOCK}.pyw --configure"}] + [{"pid": 42, "cmdline": f"pythonw.exe {CLOCK}.pyw"}] * background
    said = wd.ensure_program(prog, "pythonw.exe", procs, 1, "inner", {})
    assert killed == ([42] if background else []) and ("只觀察" in said) is not background
