# -*- coding: utf-8 -*-
"""輕量化第一批（使用者 2026-12-31）：同一件事不重複做。只數「做了幾次」，不比秒數，慢的電腦也不會誤報。"""
import ast
import base64
import json
import logging
import lzma
import os
import queue
import re
import sys
import threading
from datetime import datetime, timedelta

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from cmuh_common import (  # noqa: E402
    clinic_store, floating_clinic, imap_reader, logging_setup, merged_json, platform_win, updater, watchdog_core, window_icon)
from cmuh_common.clinic_light_history import historical_light_average, record_light_sample, without_old_slots  # noqa: E402


# ── 檢查更新 ─────────────────────────────────────────────────────────────

def test_an_update_check_looks_for_the_installed_tree_once(tmp_path, monkeypatch):
    files = {f"src/m{n}.py": f"A = {n}\n" for n in range(60)}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    asked = []
    monkeypatch.setattr(updater, "_installed_src_dir", lambda app: asked.append(1) or str(tmp_path / "src"))
    monkeypatch.setattr(updater, "get_app_dir", lambda: str(tmp_path))
    monkeypatch.setattr(updater, "is_frozen", lambda: False)
    monkeypatch.setattr(updater, "get_auto_update_suspend_until", lambda: 0.0)
    monkeypatch.setattr(updater, "_keep_game_pictures", lambda: None)
    monkeypatch.setattr(updater, "_running_src_dir", lambda: str(tmp_path / "src"))
    monkeypatch.setattr(updater, "_download_verified", lambda *a: pytest.fail("都一樣，不必下載"))
    monkeypatch.setattr(updater, "_fetch_manifest", lambda *a, **k: {"app_version": updater.CURRENT_VERSION, "files": [
        {"key": k, "remote_path": k, "local_filename": k, "version": updater.CURRENT_VERSION,
         "sha256": updater._sha256_text(v)} for k, v in files.items()]})
    result = updater.check_and_update()
    assert not result.has_update and not result.errors
    assert len(asked) <= 3, "每個檔案都重找一次安裝位置，就是五百次走訪"


# ── 找程序 ───────────────────────────────────────────────────────────────

class _Proc:
    def __init__(self, pid, name, cmdline=(), denied=False):
        self.info, self._cmdline, self._denied = {"pid": pid, "name": name}, list(cmdline), denied

    def cmdline(self):
        import psutil
        assert "python" in self.info["name"], "命令列只能問 Python 的"
        if self._denied:
            raise psutil.AccessDenied(self.info["pid"])
        return self._cmdline


def test_the_watchdog_reads_only_python_command_lines(monkeypatch):
    import psutil
    monkeypatch.setattr(psutil, "process_iter", lambda _a=None: iter([
        _Proc(1, "chrome.exe"), _Proc(2, "pythonw.exe", ["pythonw.exe", "main.py"]), _Proc(3, "python.exe", denied=True)]))
    assert watchdog_core.list_python_processes() == [{"pid": 2, "cmdline": "pythonw.exe main.py"}, {"pid": 3, "cmdline": ""}]


# ── 燈號歷史 ─────────────────────────────────────────────────────────────

NOON = datetime(2026, 12, 31, 10, 0)


@pytest.fixture
def history(tmp_path, monkeypatch):
    monkeypatch.setattr(clinic_store, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(clinic_store, "_light_swept", {})
    puts, real = [], merged_json.MergedJson.put
    monkeypatch.setattr(merged_json.MergedJson, "put", lambda self, data, **k: (puts.append(1), real(self, data, **k))[1])

    def save(light, when, doctor="王小明"):
        return clinic_store.save_light_sample("101", doctor, "上午", light, now=when, history_days=30)
    return save, puts, lambda: merged_json.merged(str(tmp_path / clinic_store.LIGHT_HISTORY_FILENAME), dict).read()


def test_the_same_light_is_written_once(history):
    save, puts, read = history
    assert all(save(12, NOON + timedelta(minutes=m)) for m in (0, 1, 2)) and len(puts) == 1
    assert save(13, NOON + timedelta(minutes=2)) and len(puts) == 2, "變了就要記"
    assert save(13, NOON + timedelta(minutes=3)) and len(puts) == 3, "下一個三分鐘是新的一格"
    assert save(13, NOON + timedelta(days=7, minutes=3)) and len(puts) == 4, "別天的同一格也要記"
    assert sorted([row["light"] for row in rows] for rows in read().values()) == [[13], [13, 13]]


def test_old_slots_go_away_and_the_averages_stay(history):
    data = {}
    for day in range(200):
        when = NOON - timedelta(days=day)
        for doctor in ("王小明", f"代診{day // 40}"):
            data, _ = record_light_sample(data, room_code="101", doc_name=doctor, session_key="上午", light_val=day % 40 + 1,
                                          when=when, retain_days=400)
    data["看不懂的"] = "留著"
    slim = without_old_slots(data, when=NOON, retain_days=60)
    assert set(data) - set(slim) == {key for key in data if key.startswith(("代診2", "代診3", "代診4"))}

    def average(source, doctor):
        return historical_light_average(source, room_code="101", doc_name=doctor, session_key="上午", when=NOON,
                                        history_days=30, window_minutes=6)
    assert all(average(data, d) == average(slim, d) for d in ("王小明", "代診0", "代診1", "代診4"))


# ── 收信、紀錄 ───────────────────────────────────────────────────────────

def test_the_certificates_are_read_once_and_again_after_some_hours(monkeypatch):
    made, now = [], [1000.0]
    monkeypatch.setattr(imap_reader, "_tls_kept", None)
    monkeypatch.setattr(imap_reader.ssl, "create_default_context", lambda: made.append(object()) or made[-1])
    monkeypatch.setattr(imap_reader.time, "monotonic", lambda: now[0])
    assert imap_reader._tls() is imap_reader._tls() and len(made) == 1
    now[0] += imap_reader._TLS_HOURS * 3600 + 1
    assert imap_reader._tls() is made[1]


def test_the_kept_certificates_still_check_the_mail_server(monkeypatch):
    monkeypatch.setattr(imap_reader, "_tls_kept", None)
    context = imap_reader._tls()
    assert context.check_hostname and context.verify_mode == imap_reader.ssl.CERT_REQUIRED


def test_the_log_window_queue_keeps_words_not_the_whole_page(tmp_path):
    waiting: queue.Queue = queue.Queue()
    logger, target = logging.Logger("輕量"), tmp_path / "x.log"
    to_file = logging.FileHandler(target, encoding="utf-8")
    logger.addHandler(logging_setup.QueueHandler(waiting))      # 先進佇列，再寫檔：寫檔的仍要拿到完整的錯誤
    logger.addHandler(to_file)
    try:
        raise ValueError("網頁讀不懂")
    except ValueError:
        logger.exception("失敗了")
    to_file.close()
    record = waiting.get_nowait()
    assert record.exc_info is None and "ValueError: 網頁讀不懂" in logging.Formatter().format(record)
    assert "Traceback" in target.read_text(encoding="utf-8")


# ── 視窗 ─────────────────────────────────────────────────────────────────

def test_the_main_window_keeps_its_icon_after_many_dialogs(monkeypatch):
    open_windows, gone = {1}, []
    monkeypatch.setattr(window_icon, "_owned_icons", {})
    monkeypatch.setattr(window_icon, "_still_open", lambda hwnd: hwnd in open_windows)
    monkeypatch.setattr(window_icon, "_destroy_icons", lambda *handles: gone.extend(h for h in handles if h))
    window_icon._remember_owned(1, 10, 11)
    for hwnd in range(100, 100 + 3 * window_icon._OWNED_ICONS_MAX):
        window_icon._remember_owned(hwnd, hwnd * 10, hwnd * 10 + 1)
    assert 1 in window_icon._owned_icons and not {10, 11} & set(gone)
    assert len(window_icon._owned_icons) <= window_icon._OWNED_ICONS_MAX and len(gone) == len(set(gone)) > 200


@pytest.fixture
def floating(tk_root, monkeypatch):
    monkeypatch.setattr(floating_clinic, "should_show_room", lambda _s: True)
    clock = [1000.0]
    monkeypatch.setattr(floating_clinic.time, "monotonic", lambda: clock[0])
    window = floating_clinic.ClinicFloatingWindow(tk_root)
    built, real = [], window._build_card
    monkeypatch.setattr(window, "_build_card", lambda *a: (built.append(1), real(*a))[1])
    yield window, built, clock
    window.destroy()


def _room(**changed):
    return floating_clinic.RoomStatus(**{"room": "101", "slot": "上午", "doctor": "王小明", "light": "12", "waiting": 5,
                                         "seen": datetime.now(), **changed})


def test_the_floating_window_is_rebuilt_only_when_something_changed(floating, monkeypatch):
    window, built, clock = floating
    window.update_rooms([_room()])
    assert len(built) == 1
    raised = []
    monkeypatch.setattr(window, "lift_to_top", lambda: raised.append(1))
    window.update_rooms([_room()])
    assert len(built) == 1 and raised, "一樣就不重畫，但還是要在最上層"
    for n, different in enumerate(({"light": "13"}, {"waiting": 4}, {"doctor": "李小華"}, {"room": "102"}, {"slot": "下午"},
                                   {"closed": True}, {"seen": datetime.now() - timedelta(hours=1)}), start=2):
        window.update_rooms([_room(**different)])
        assert len(built) == n, different
    window.update_rooms([_room()])
    before = len(built)
    clock[0] += floating_clinic._REDRAW_SEC
    window.update_rooms([_room()])
    assert len(built) == before + 1, "隔一陣子還是整個重畫，換過螢幕才會自己恢復"


def test_a_picture_that_failed_is_drawn_again(floating, monkeypatch):
    window, built, _clock = floating
    monkeypatch.setattr(window, "_apply_round_regions", lambda _h: 1 / 0)
    window.update_rooms([_room()])
    window.update_rooms([_room()])
    assert len(built) == 2


# ── 排班 ─────────────────────────────────────────────────────────────────

@pytest.fixture
def priority(monkeypatch):
    level = [platform_win._NORMAL_PRIORITY]

    def change(to=0):
        level[0] = to or level[0]
        return level[0]
    monkeypatch.setattr(platform_win, "_priority", change)
    return level


def test_solving_gives_way_and_always_comes_back(priority):
    with platform_win.giving_way():
        assert priority[0] == platform_win._BELOW_NORMAL_PRIORITY
        with platform_win.giving_way():                          # 試排比較和排班可能同時
            pass
        assert priority[0] == platform_win._BELOW_NORMAL_PRIORITY
    assert priority[0] == platform_win._NORMAL_PRIORITY
    with pytest.raises(RuntimeError), platform_win.giving_way():
        raise RuntimeError("取消")
    assert priority[0] == platform_win._NORMAL_PRIORITY


def test_a_lower_priority_set_by_someone_else_is_left_alone(priority):
    priority[0] = 0x40
    with platform_win.giving_way():
        assert priority[0] == 0x40
    assert priority[0] == 0x40


def test_the_real_priority_can_be_asked_from_another_thread():
    seen = []

    def work():
        before = platform_win._priority()
        with platform_win.giving_way():
            seen.append((before, platform_win._priority()))
        seen.append(platform_win._priority())
    worker = threading.Thread(target=work)
    worker.start()
    worker.join(20)
    (before, during), after = seen
    assert before == after != 0 and during == (platform_win._BELOW_NORMAL_PRIORITY if before == platform_win._NORMAL_PRIORITY else before)


def test_the_scheduler_limits_the_library_before_loading_anything_big():
    tree = ast.parse(open(os.path.join(ROOT, "src", "scheduler.py"), encoding="utf-8").read())
    lines = [ast.unparse(node) for node in tree.body]
    at = next(n for n, line in enumerate(lines) if "OPENBLAS_NUM_THREADS" in line)
    assert set(lines[1:at]) == {"import os", "import sys"}


# ── 壓縮的名單 ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", ["doctor_directory_data.py", "floor_guide_data.py"])
def test_the_packed_lists_need_little_memory_to_open(name):
    text = open(os.path.join(ROOT, "src", "cmuh_common", name), encoding="utf-8").read()
    body = re.search(r"_DATA = \(\n(.*?)\)\n", text, re.S)
    assert body
    packed = base64.b85decode("".join(re.findall(r'"([^"]*)"', body[1])))
    assert lzma.decompress(packed, memlimit=2 << 20), "用預設字典的話，解開要先登記 64 MB"


def test_files_without_layout_are_the_same_as_before(tmp_path):
    from cmuh_common.atomic_io import atomic_write_json
    data = {"王": [1, 2.5, None, True, {"b": "é\"\n"}], "1": []}
    atomic_write_json(str(tmp_path / "a.json"), data, indent=None, separators=(",", ":"))
    assert (tmp_path / "a.json").read_text(encoding="utf-8") == json.dumps(data, ensure_ascii=False, separators=(",", ":"))
