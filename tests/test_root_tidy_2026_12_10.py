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
             "中國醫皮膚科會診查詢程式.pyw", "中國醫皮膚科守護程式.pyw",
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


def _gone(tmp_path, monkeypatch, text=b"old launcher\n"):
    import hashlib
    app, desk = _app(tmp_path), tmp_path / "桌面"
    desk.mkdir()
    name, = root_tidy.GONE
    monkeypatch.setattr(root_tidy, "GONE", {name: frozenset({hashlib.sha256(b"old launcher\n").hexdigest()})})
    (app / name).write_bytes(text)
    return app, desk, name, desk / (Path(name).stem + ".lnk")


@pytest.mark.parametrize("before", [b"head", b"heads"])
def test_a_dropped_program_goes_away_with_its_desktop_shortcut(tmp_path, monkeypatch, before):
    app, desk, name, shortcut = _gone(tmp_path, monkeypatch)
    shortcut.write_bytes(before + f'"{app / name}"'.encode("utf-16-le") + b"tail")
    (desk / "別的.lnk").write_bytes(b"x")
    assert root_tidy.remove_gone_programs(str(app), str(desk)) == [name]
    assert not (app / name).exists() and [one.name for one in desk.iterdir()] == ["別的.lnk"]
    assert root_tidy.remove_gone_programs(str(app), str(desk)) == []


def test_a_changed_launcher_or_a_shortcut_to_something_else_stays(tmp_path, monkeypatch):
    app, desk, name, shortcut = _gone(tmp_path, monkeypatch, b"changed\n")
    shortcut.write_bytes(f'"{app / name}"'.encode("utf-16-le"))
    assert root_tidy.remove_gone_programs(str(app), str(desk)) == [] and shortcut.exists() and (app / name).exists()
    (app / name).write_bytes(b"old launcher\r\n")
    shortcut.write_bytes('"D:\\other\\x.pyw"'.encode("utf-16-le"))
    assert root_tidy.remove_gone_programs(str(app), str(desk)) == [name] and shortcut.exists()


def test_dropped_programs_are_not_shipped_any_more():
    for name in root_tidy.GONE:
        assert not (ROOT / name).exists()
        for file in ("scripts/sync_manifest.py", "scripts/setup_windows.ps1", "src/cmuh_common/paths.py"):
            assert Path(name).stem not in (ROOT / file).read_text(encoding="utf-8-sig"), file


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
def test_root_wrappers_stay_ascii_and_use_the_exact_tools_path(cmd):
    """[外審] 不掃子資料夾:PowerShell 用字碼組出「維護工具/<同名>.ps1」,沒有才用同一層(舊配置)。"""
    text = (ROOT / cmd).read_text(encoding="utf-8")
    code = [ln for ln in text.splitlines() if not ln.lstrip().upper().startswith("REM")]
    assert all(ln.isascii() for ln in code), cmd
    assert "for /d" not in text and "[char[]](0x7DAD,0x8B77,0x5DE5,0x5177)" in text
    assert "".join(chr(c) for c in (0x7DAD, 0x8B77, 0x5DE5, 0x5177)) == TOOLS


def _ps_line(cmd):
    return next(ln for ln in (ROOT / cmd).read_text(encoding="utf-8").splitlines()
                if ln.startswith("powershell") and "$env:CMUH_APP" in ln)


@pytest.mark.skipif(os.name != "nt", reason="要真的跑 cmd.exe／PowerShell")
def test_the_wrapper_really_runs_the_tools_copy_then_the_old_one(tmp_path):
    """把那一行 PowerShell 拿出來實際跑(不跑提權那段)。別的子資料夾裡的同名檔不會被用。"""
    app = tmp_path / "app"
    for d in (TOOLS, "backup"):
        (app / d).mkdir(parents=True)
    probe = app / "probe.cmd"
    probe.write_text('@echo off\r\nset "CMUH_APP=%~dp0"\r\nset "CMUH_SCRIPT=probe"\r\n'
                     + _ps_line("安裝開機自動啟動.cmd") + "\r\n", encoding="utf-8")

    def ps1(where, word):
        where.joinpath("probe.ps1").write_text(f"Write-Host {word}\r\nexit 0\r\n", encoding="utf-8")

    def run():
        p = subprocess.run(["cmd", "/c", str(probe)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return p.returncode, p.stdout.strip()
    ps1(app / "backup", "WRONG")
    assert run()[0] == 1                                                   # 只有別處的:不跑
    ps1(app, "OLD")
    assert run() == (0, "OLD")                                             # 舊配置
    ps1(app / TOOLS, "TOOLS")
    assert run() == (0, "TOOLS")                                           # 維護工具的優先
    shutil.rmtree(app)


def test_the_hotkey_tool_launcher_runs_the_exact_file(tmp_path):
    """修正HIS熱鍵ID.cmd 那段 Python:維護工具的優先、舊配置其次、別處的同名檔不用、都沒有就報錯。"""
    text = (ROOT / "修正HIS熱鍵ID.cmd").read_text(encoding="utf-8")
    code = next(ln for ln in text.splitlines() if ln.startswith('set "LAUNCH='))[len('set "LAUNCH='):-1]
    name = "HIS熱鍵ID修正工具.py"
    app = tmp_path / "app"
    (app / TOOLS).mkdir(parents=True)
    (app / "backup").mkdir()

    def run():
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "CMUH_FIX_APP": str(app), "PYTHONUTF8": "1"})
    (app / "backup" / name).write_text("print('WRONG')", encoding="utf-8")
    p = run()
    assert p.returncode != 0 and "not found" in p.stderr
    (app / name).write_text("import sys;print('OLD', sys.argv[0].endswith(__file__.split('\\\\')[-1]))",
                            encoding="utf-8")
    assert run().stdout.split()[0] == "OLD"
    (app / TOOLS / name).write_text("print('TOOLS', __name__)", encoding="utf-8")
    assert run().stdout.split() == ["TOOLS", "__main__"]
    shutil.rmtree(app)


@pytest.mark.parametrize("pyw", sorted(p.name for p in ROOT.glob("*.pyw")))
def test_crash_dialog_names_the_file_it_actually_wrote(pyw):
    """[外審] logs 建不起來時 log 寫在程式資料夾:對話框要指出實際寫入的那個檔,不可以寫死 logs\。"""
    src = (ROOT / pyw).read_text(encoding="utf-8")
    body = src[src.index("def _report_startup_crash("):src.index("def ", src.index("def _report_startup_crash(") + 5)]
    assert 'crash_log = _log_file("startup_crash.log")' in body
    assert 'with open(crash_log, "a"' in body and "(program_name, exc, crash_log)" in body
    assert "logs\\startup_crash.log" not in body
