# -*- coding: utf-8 -*-
"""主資料夾整理(使用者 2026-12-10:主資料夾只留要點的程式,其餘搬進子資料夾或刪掉)。"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cmuh_common import root_tidy  # noqa: E402

TOOLS = "維護工具"
#: 主資料夾裡給人點的東西(加上更新／啟動一定要在根目錄的檔)
LAUNCHERS = {"中國醫皮膚科主程式.pyw", "中國醫皮膚科打卡程式.pyw", "中國醫皮膚科排班程式.pyw",
             "中國醫皮膚科會診查詢程式.pyw", "中國醫皮膚科點座標偵測程式.pyw", "中國醫皮膚科守護程式.pyw",
             "第一次執行先點我.bat", "安裝Python.bat", "安裝開機自動啟動.cmd", "移除開機自動啟動.cmd",
             "修正HIS熱鍵ID.cmd"}


def test_maintenance_tools_live_in_their_folder_and_root_keeps_the_entry_points():
    for name in root_tidy.RETIRED:
        assert (ROOT / TOOLS / name).is_file(), name
        assert not (ROOT / name).exists(), f"{name} 還在主資料夾"
    for name in LAUNCHERS:
        assert (ROOT / name).is_file(), name


def test_every_retired_file_ships_to_its_new_place():
    sm = (ROOT / "scripts" / "sync_manifest.py").read_text(encoding="utf-8")
    for name in root_tidy.RETIRED:
        assert f'"{TOOLS}/{name}"' in sm, name
        assert not re.search(rf'^\s*"{re.escape(name)}",', sm, re.M), f"{name} 還用舊路徑送"


def test_known_hashes_include_the_last_root_version():
    """表裡的雜湊要涵蓋搬家前最後一版(現在子資料夾那份是改過路徑的新版,不一定在表裡)。"""
    for name, known in root_tidy.RETIRED.items():
        assert known and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in known), name


def _app(tmp_path):
    app = tmp_path / "app"
    (app / TOOLS).mkdir(parents=True)
    return app


def _shipped(name: str) -> bytes:
    """表裡某一版的內容:從 git 歷史取不到時,用「把雜湊表換成這份內容」的方式測。"""
    return ("舊版 " + name + "\n第二行\n").encode("utf-8")


def test_only_unmodified_old_copies_are_removed(tmp_path, monkeypatch):
    app = _app(tmp_path)
    same, edited, no_new = "清理重複打卡程式.ps1", "清除所有皮膚科排程.ps1", "pull_update.bat"
    import hashlib
    table = {n: frozenset({hashlib.sha256(_shipped(n)).hexdigest()}) for n in (same, edited, no_new)}
    monkeypatch.setattr(root_tidy, "RETIRED", table)
    (app / same).write_bytes(_shipped(same).replace(b"\n", b"\r\n"))       # Windows 換行也認得
    (app / edited).write_bytes(_shipped(edited) + "使用者自己加的\n".encode("utf-8"))
    (app / no_new).write_bytes(_shipped(no_new))
    for n in (same, edited):
        (app / TOOLS / n).write_bytes(b"new")
    removed = root_tidy.remove_retired_files(str(app))
    assert removed == [same]
    assert not (app / same).exists()
    assert (app / edited).exists()                                         # 被改過:不動
    assert (app / no_new).exists()                                         # 新的那份還沒送到:不動


def test_root_logs_move_into_logs_folder(tmp_path):
    app = _app(tmp_path)
    (app / "automation_ui.log").write_text("old main", encoding="utf-8")
    (app / "automation_ui.log.1").write_text("older", encoding="utf-8")
    (app / "version_pointer.log").write_text("vp", encoding="utf-8")
    (app / "logs").mkdir()
    (app / "logs" / "version_pointer.log").write_text("new vp", encoding="utf-8")
    (app / "notes.log").write_text("not ours", encoding="utf-8")
    moved = root_tidy.move_root_logs(str(app))
    assert set(moved) == {"automation_ui.log", "automation_ui.log.1", "version_pointer.log"}
    assert (app / "logs" / "automation_ui.log").read_text(encoding="utf-8") == "old main"
    assert (app / "logs" / "version_pointer.log").read_text(encoding="utf-8") == "new vp"   # 新的不蓋掉
    assert (app / "logs" / "version_pointer.log.root-old").read_text(encoding="utf-8") == "vp"
    assert (app / "notes.log").exists()                                    # 不認得的不動
    assert root_tidy.move_root_logs(str(app)) == []                        # 再跑一次沒事


def test_tidy_runs_inside_background_cleanup(tmp_path, monkeypatch):
    from cmuh_common import cache_cleanup
    app = tmp_path / "app"
    (app / "settings").mkdir(parents=True)
    (app / "automation_ui.log").write_text("x", encoding="utf-8")
    monkeypatch.setattr(cache_cleanup, "get_app_dir", lambda: str(app))
    monkeypatch.setattr(cache_cleanup, "get_settings_dir", lambda: str(app / "settings"))
    stats = cache_cleanup.cleanup_old_files()
    assert stats["root_logs_moved"] == 1 and (app / "logs" / "automation_ui.log").exists()


def test_log_paths_point_into_logs(tmp_path, monkeypatch):
    from cmuh_common import paths
    monkeypatch.setenv(paths.APP_DIR_ENV, str(tmp_path))
    monkeypatch.setattr(paths, "get_app_dir", lambda: str(tmp_path))
    assert paths.get_log_path("coord_detector.log") == str(tmp_path / "logs" / "coord_detector.log")
    assert (tmp_path / "logs").is_dir()


def test_watchdog_config_follows_the_main_log(monkeypatch):
    from cmuh_common import watchdog_core
    cfg = watchdog_core._default_config_copy()
    cfg["schema_version"] = 7
    for p in cfg["programs"]:
        if p["name"] == "主程式":
            p["log_path"] = "automation_ui.log"
    out, changed = watchdog_core._migrate_config(cfg)
    assert changed and out["schema_version"] == watchdog_core.CONFIG_SCHEMA_VERSION == 8
    main = next(p for p in out["programs"] if p["name"] == "主程式")
    assert main["log_path"] == "logs/automation_ui.log"
    others = {p["name"]: p["log_path"] for p in out["programs"] if p["name"] != "主程式"}
    assert others == {"會診查詢": "settings/consult_query.log", "打卡": "settings/autoclock.log"}


@pytest.mark.parametrize("cmd", ["安裝開機自動啟動.cmd", "移除開機自動啟動.cmd"])
def test_root_wrappers_stay_ascii_and_find_the_script_one_level_down(cmd):
    text = (ROOT / cmd).read_text(encoding="utf-8")
    code = [ln for ln in text.splitlines() if not ln.lstrip().upper().startswith("REM")]
    assert all(ln.isascii() for ln in code), cmd
    assert 'for /d %%D in ("%~dp0*") do if exist "%%~fD\\%~n0.ps1" set "PS1=%%~fD\\%~n0.ps1"' in text
    assert '-File "%PS1%"' in text and '"%~dpn0.ps1"' in text                # 舊配置(放在一起)也能用


@pytest.mark.skipif(os.name != "nt", reason="要真的跑 cmd.exe")
def test_the_lookup_lines_really_work_in_cmd(tmp_path):
    """把 .cmd 找 .ps1 的那幾行拿出來實際跑(不跑提權那段):子資料夾的優先,沒有就用同一層。"""
    text = (ROOT / "安裝開機自動啟動.cmd").read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(text) if ln.strip() == 'set "PS1="')
    lookup = text[start:start + 3]
    app = tmp_path / "app"
    (app / "tools_zh").mkdir(parents=True)
    probe = app / "probe.cmd"
    probe.write_text("@echo off\r\n" + "\r\n".join(lookup) + "\r\necho [%PS1%]\r\n", encoding="utf-8")
    (app / "probe.ps1").write_text("", encoding="utf-8")
    run = lambda: subprocess.run(["cmd", "/c", str(probe)], capture_output=True, text=True,  # noqa: E731
                                 encoding="utf-8", errors="replace").stdout.strip()
    assert run() == f"[{app / 'probe.ps1'}]"                               # 舊配置
    (app / "tools_zh" / "probe.ps1").write_text("", encoding="utf-8")
    assert run() == f"[{app / 'tools_zh' / 'probe.ps1'}]"                  # 子資料夾的優先
    shutil.rmtree(app)
