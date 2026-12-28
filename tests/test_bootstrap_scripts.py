# -*- coding: utf-8 -*-
"""首次安裝流程(2026-12-16 重寫):兩支 .bat 只負責呼叫 scripts/setup_windows.ps1。"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "scripts" / "setup_windows.ps1"
BATS = {"第一次執行先點我.bat": "Open", "安裝Python.bat": "Python"}
windows = pytest.mark.skipif(os.name != "nt", reason="要真的跑 cmd.exe／PowerShell")


# ── 檔案本身 ──
@pytest.mark.parametrize("name, mode", BATS.items())
def test_wrappers_are_ascii_and_only_call_the_script(name, mode):
    raw = (ROOT / name).read_bytes()
    text = raw.decode("ascii")                                     # cp950 的 cmd.exe 會把其他字元解析錯
    assert f'-File "%CMUH_SETUP%" -Mode {mode}' in text
    assert 'set "CMUH_APP_DIR=%~dp0"' in text
    for old in ("rmdir", "git clone", "python_embed", "ythonw"):
        assert old not in text


def test_setup_script_is_readable_by_powershell_5_and_never_wipes_the_folder():
    raw = PS1.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")                         # 沒有 BOM,5.1 會把中文讀成亂碼
    text = raw.decode("utf-8-sig")
    removes = [ln for ln in text.splitlines() if "Remove-Item" in ln]
    assert removes and all(any(v in ln for v in ("$probe", "$OutFile", "$work", "$exe", "$f")) for ln in removes)
    assert "embed" not in text                                     # 精簡版 Python 沒有 tkinter,六支程式都開不了
    body = text[text.index("function Install-Python"):]
    assert body.index("Get-Download $PyUrl") < body.index("Assert-Sha256 $exe $PySha256") < body.index("Start-Process -FilePath $exe")


def test_setup_files_ship_to_clinics_and_tkinter_is_verified():
    sm = (ROOT / "scripts" / "sync_manifest.py").read_text(encoding="utf-8")
    for name in (*BATS, "scripts/verify_dependencies.py", "scripts/setup_windows.ps1", "scripts/locked_pip.py"):
        assert f'"{name}"' in sm
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import verify_dependencies
    finally:
        sys.path.pop(0)
    assert verify_dependencies.REQUIRED_IMPORTS[0] == "tkinter"


def test_github_zip_is_small_and_has_everything_setup_needs(tmp_path):
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("不是 git 工作副本")
    out = tmp_path / "a.zip"
    subprocess.run(["git", "archive", "--worktree-attributes", "--format=zip", "-o", str(out), "HEAD"], cwd=ROOT, check=True)
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        shipped = {e["remote_path"] for e in json.loads(z.read("manifest.json"))["files"]}
    tops = {n.split("/")[0] for n in names}
    assert not tops & {"tests", "tools", "deploy", "security", ".github", ".githooks", "AGENTS.md", "CLAUDE.md"}
    assert set(BATS) <= names and "requirements-lazy.txt" in names
    assert shipped <= names
    assert out.stat().st_size < 8_000_000


# ── 真的跑 ──
def _ps(code, tmp_path, **env):
    """只載入函式(不安裝),再跑 code;回傳 stdout 的最後一行 JSON。"""
    run = tmp_path / "run.ps1"
    run.write_text(f". '{PS1}'\n{code}\n", encoding="utf-8-sig")
    p = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       env={**os.environ, "CMUH_SETUP_LOAD_ONLY": "1", **env})
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def _manifest(d, files):
    entries = [{"local_filename": f, "sha256": hashlib.sha256((d / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()} for f in files]
    (d / "manifest.json").write_text(json.dumps({"files": entries}), encoding="utf-8")


def _try(call, tmp_path, **env):
    """跑一個函式;回傳 "ok" 或給使用者看的錯誤。"""
    return _ps(f"try {{ {call} | Out-Null; $m='ok' }} catch {{ $m=$_.Exception.Message }}; ConvertTo-Json ([string]$m) -Compress",
               tmp_path, **env)


def _app(d, files=("src/main.py", "src/a.py"), **extra):
    """一個最小但完整的程式資料夾。"""
    for rel in ("中國醫皮膚科主程式.pyw", "requirements.txt", "version_pointer.py", *files):
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("new", encoding="utf-8")
    _manifest(d, files)
    for rel, text in extra.items():
        p = d / rel.replace("__", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return d


@windows
def test_where_to_install(tmp_path):
    """完整資料夾就地用;在「下載」或暫存區的複製到固定位置;用過的一律就地;不完整才下載。"""
    home = tmp_path / "home"
    plain, dl = _app(home / "桌面" / "程式"), _app(home / "Downloads" / "CMUHdermatology-main")
    used = _app(home / "Downloads" / "used", settings__x="1")
    code = "; ".join(f"$r{i} = (Get-InstallPlan '{d}' 'C:\\fixed').Action" for i, d in enumerate((plain, dl, used, home)))
    (tmp_path / "t").mkdir()
    got = _ps(code + "; ConvertTo-Json @($r0,$r1,$r2,$r3) -Compress", tmp_path, USERPROFILE=str(home), TEMP=str(tmp_path / "t"))
    assert got == ["InPlace", "Copy", "InPlace", "Download"]


@windows
def test_reinstall_keeps_settings_and_stops_using_the_old_version(tmp_path):
    src = _app(tmp_path / "來源", settings__roster="NOT MINE")
    dst = _app(tmp_path / "安裝 位置", settings__roster="MINE", versions__v1__src__x="old", logs__a="log")
    (dst / "current.txt").write_text("v1", encoding="utf-8")
    (dst / "src" / "a.py").write_text("broken", encoding="utf-8")
    _ps(f"Copy-AppFiles '{src}' '{dst}'; ConvertTo-Json $true", tmp_path)
    assert (dst / "src" / "a.py").read_text(encoding="utf-8") == "new"
    assert (dst / "settings" / "roster").read_text(encoding="utf-8") == "MINE"
    assert (dst / "versions" / "v1" / "src" / "x").exists() and (dst / "logs" / "a").exists()
    assert not (dst / "current.txt").exists() and (dst / "current.txt.old").exists()


@windows
def test_incomplete_files_are_reported_not_installed_silently(tmp_path):
    src = _app(tmp_path / "s")
    (src / "src" / "a.py").unlink()
    dst = _app(tmp_path / "d")                                     # 已經裝過,舊的 a.py 還在
    (dst / "src" / "main.py").write_text("old", encoding="utf-8")
    (dst / "current.txt").write_text("v1", encoding="utf-8")
    got = _try(f"Copy-AppFiles '{src}' '{dst}'", tmp_path)
    assert got.startswith("SETUP:") and "1 個檔" in got and "src/a.py" in got
    assert (dst / "current.txt").exists()                          # 外審第 1 輪:不能變成新舊混在一起又切過去
    assert (dst / "src" / "main.py").read_text(encoding="utf-8") == "old"


@windows
def test_a_file_that_did_not_land_keeps_the_working_version(tmp_path):
    """放到一半被防毒刪掉或被佔用:報錯,而且不切換。"""
    src, dst = _app(tmp_path / "s"), _app(tmp_path / "d")
    (dst / "current.txt").write_text("v1", encoding="utf-8")
    got = _try("function Copy-Item { param($LiteralPath,$Destination,[switch]$Recurse,[switch]$Force) }; "
               f"Set-Content '{dst}\\src\\a.py' 'old'; Copy-AppFiles '{src}' '{dst}'", tmp_path)
    assert got.startswith("SETUP:") and "src/a.py" in got and (dst / "current.txt").exists()


@windows
@pytest.mark.parametrize("state, expected", [("good", "ok"), ("crlf", "ok"), ("missing", "DOWNLOAD"), ("changed", "DOWNLOAD"),
                                             ("updated", "DOWNLOAD"), ("git", "pull_update.bat"),
                                             ("git good", "ok"), ("git updated", "pull_update.bat")])
def test_in_place_setup_repairs_or_says_so(tmp_path, state, expected):
    """外審第 1 輪:就地使用也要核對;少一支排班程式不能說「安裝完成」。"""
    app = _app(tmp_path / "app", files=("src/main.py", "src/scheduler.py"))
    f = app / "src" / "scheduler.py"
    if state == "crlf":
        f.write_bytes(b"a\nb\n")
        _manifest(app, ("src/main.py", "src/scheduler.py"))
        f.write_bytes(b"a\r\nb\r\n")
    elif state in ("missing", "git"):
        f.unlink()
    elif state == "changed":
        f.write_text("broken", encoding="utf-8")
    elif state in ("updated", "git updated"):
        (app / "current.txt").write_text("v1", encoding="utf-8")
    if state.startswith("git"):
        (app / ".git").mkdir()
    got = _try("function Wait-ProgramsClosed {}; function Install-Download($t) { throw \"DOWNLOAD $t\" }; "
               f"Install-AppFiles @{{Action='InPlace';Source='{app}';Target='{app}'}}", tmp_path)
    assert expected in got


@pytest.mark.parametrize("versioned", [False, True])
def test_setup_and_the_programs_share_one_package_lock(tmp_path, versioned):
    """外審第 1 輪:裝大型套件時使用者可能已經開了排班程式,兩個 pip 不能同時跑。"""
    from cmuh_common import deps_lock, deps_runtime
    assert deps_runtime._REPAIR_LOCK_FILENAME == ".deps_repair.lock"
    assert "locked_pip.py" in PS1.read_text(encoding="utf-8-sig") and "-m pip install" not in PS1.read_text(encoding="utf-8-sig")
    (tmp_path / "settings").mkdir()
    shutil.copyfile(ROOT / "version_pointer.py", tmp_path / "version_pointer.py")
    (tmp_path / "src" / "cmuh_common").mkdir(parents=True)
    src = tmp_path / "src"
    if versioned:                                                  # 外審第 2 輪:只有更新後的那一版有這個檔
        src = tmp_path / "versions" / "2026.12.16.1" / "src"
        (src / "cmuh_common").mkdir(parents=True)
        (src.parent / ".complete").write_text("ok", encoding="utf-8")
        (tmp_path / "current.txt").write_text("2026.12.16.1\n", encoding="utf-8")
    shutil.copyfile(deps_lock.__file__, src / "cmuh_common" / "deps_lock.py")
    path = str(tmp_path / "settings" / ".deps_repair.lock")
    held = deps_lock.acquire(path)
    cmd = [sys.executable, str(ROOT / "scripts" / "locked_pip.py"), str(tmp_path), "--version"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"})
    try:
        first = p.stdout.readline()                                # 電腦忙時開得慢,所以等它自己說在等,不數秒
        with pytest.raises(subprocess.TimeoutExpired):
            p.wait(timeout=2)                                      # 鎖在別人手上:等
        os.close(held)
        out, _ = p.communicate(timeout=180)
    finally:
        if p.poll() is None:
            p.kill()
    text = out.decode("utf-8", "replace")
    assert p.returncode == 0 and "等它完成" in first.decode("utf-8", "replace") and "pip " in text
    again = deps_lock.acquire(path)                                # 跑完就放掉
    assert again is not None
    os.close(again)


@windows
def test_only_a_suitable_python_is_accepted(tmp_path):
    """版本、位元數、tkinter、pythonw 都要符合;不存在的、Store 捷徑不算。"""
    fake = tmp_path / "Microsoft" / "WindowsApps"
    fake.mkdir(parents=True)
    (fake / "python.exe").write_bytes(b"")
    real = sys._base_executable
    got = _ps(f"$a=Test-Python '{real}'; $b=Test-Python '{fake / 'python.exe'}'; $c=Test-Python 'C:\\no\\python.exe'; "
              f"$PyMax=[version]'3.5'; $d=Test-Python '{real}'; $PyMax=[version]'9.0'; "
              f"$ProbeCode='import no_such_tkinter'; $e=Test-Python '{real}'; "
              "ConvertTo-Json @([bool]$a,[bool]$b,[bool]$c,[bool]$d,[bool]$e) -Compress", tmp_path)
    ok = (3, 11) <= sys.version_info[:2] <= (3, 13) and sys.maxsize > 2 ** 32
    assert got == [ok, False, False, False, False]


@windows
def test_a_python_installer_that_differs_from_the_published_one_is_not_run(tmp_path):
    f = tmp_path / "py.exe"
    f.write_bytes(b"blocked by the firewall")
    good = hashlib.sha256(f.read_bytes()).hexdigest()
    got = _ps(f"function T($h) {{ try {{ Assert-Sha256 '{f}' $h; 'ok' }} catch {{ $_.Exception.Message }} }}; "
              f"ConvertTo-Json @((T '{good}'), (T $PySha256), $PySha256.Length) -Compress", tmp_path)
    assert got[0] == "ok" and got[1].startswith("SETUP:") and got[2] == 64


@windows
def test_saved_python_comes_first(tmp_path):
    app = _app(tmp_path / "app")
    (app / "settings").mkdir()
    (app / "settings" / "python_path.txt").write_text("C:\\my\\python.exe\n", encoding="utf-8")
    assert _ps(f"ConvertTo-Json @(Get-PythonCandidates '{app}')[0] -Compress", tmp_path) == "C:\\my\\python.exe"


@windows
def test_shortcuts_point_to_pythonw_and_failure_is_visible(tmp_path):
    """真正的四個中文程式名,任何系統語系都要建得起來(CI 是英文版 Windows)。"""
    app = _app(tmp_path / "程式 資料夾")
    names = ["中國醫皮膚科主程式", "中國醫皮膚科排班程式", "中國醫皮膚科打卡程式", "中國醫皮膚科會診查詢程式"]
    for n in names:
        (app / f"{n}.pyw").write_text("x", encoding="utf-8")
    desk = tmp_path / "OneDrive" / "桌面"
    desk.mkdir(parents=True)
    got = _ps("[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false; "
              f"$m=@(New-Shortcuts '{app}' 'C:\\Py\\pythonw.exe' '{desk}'); $n=@(New-Shortcuts '{app}' 'x' '{tmp_path / 'none'}'); "
              f"$l=@($m | ForEach-Object {{ ,@([CmuhSetup.Link]::Read((Join-Path '{desk}' \"$_.lnk\"))) }}); "
              "ConvertTo-Json @{made=$m;none=$n.Count;links=$l} -Depth 4 -Compress", tmp_path)
    assert got["made"] == names and got["none"] == 0
    assert sorted(p.stem for p in desk.glob("*.lnk")) == sorted(names)
    assert got["links"] == [["C:\\Py\\pythonw.exe", f'"{app / (n + ".pyw")}"', str(app)] for n in names]


@windows
@pytest.mark.parametrize("line, word", [("SSLError(CERTIFICATE_VERIFY_FAILED)", "憑證"), ("NewConnectionError: getaddrinfo", "連不到"),
                                        ("OSError: [Errno 28] No space left", "空間"), ("PermissionError: [WinError 5]", "防毒")])
def test_pip_failures_are_explained(tmp_path, line, word):
    log = tmp_path / "setup.log"
    log.write_text("x\n" + line + "\n", encoding="utf-8")
    assert word in _ps(f"ConvertTo-Json (Get-PipHint '{log}') -Compress", tmp_path)


@windows
@pytest.mark.parametrize("name, mode", BATS.items())
def test_wrapper_passes_the_folder_as_data_and_keeps_the_exit_code(tmp_path, name, mode):
    app = tmp_path / "a & b '(1)'"
    (app / "scripts").mkdir(parents=True)
    shutil.copyfile(ROOT / name, app / name)
    (app / "scripts" / "setup_windows.ps1").write_text(
        "param($Mode) [IO.File]::WriteAllText(\"$env:CMUH_APP_DIR\\seen.txt\", \"$Mode|$env:CMUH_APP_DIR\"); exit 7\n", encoding="utf-8-sig")
    p = subprocess.run([str(app / name)], stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    assert p.returncode == 1                                       # 失敗要看得出來
    assert (app / "seen.txt").read_text(encoding="utf-8") == f"{mode}|{app}\\"


# ── 安裝視窗 ──
def _window(tmp_path, steps, code, exit_code=0, **env):
    """真的開視窗程式（放在螢幕外）、真的跑一個子程式，但那個子程式只印出假的進度，不安裝任何東西。"""
    text = PS1.read_text(encoding="utf-8-sig")
    real = "try {\n    Invoke-Setup\n"
    text = text.replace("\r\n", "\n")
    assert text.count(real) == 1
    said = "; ".join(f"Write-Host '{line}'" for line in steps)
    fake = tmp_path / "setup_windows.ps1"
    fake.write_text(text.replace(real, f"try {{\n    {said}; exit {exit_code}\n"), encoding="utf-8-sig")
    run = tmp_path / "run.ps1"
    run.write_text(f"""$env:CMUH_SETUP_LOAD_ONLY = '1'
. '{fake}'
$env:CMUH_SETUP_LOAD_ONLY = ''
function Start-Process {{ $script:asked += ,($args -join ' ') }}
$script:asked = @()
function Set-AutoStart([string]$AppDir, [string[]]$Keys) {{ $script:asked += "auto:$($Keys -join ',')"; return $script:allow }}
$script:allow = $true
$w = New-SetupWindow
$w.Form.StartPosition = 'Manual'; $w.Form.Location = New-Object Drawing.Point 20000, 0; $w.Form.ShowInTaskbar = $false
$w.Form.Show()
function Wait-End {{ foreach ($i in 1..600) {{ & $w.Tick; [Windows.Forms.Application]::DoEvents(); if (-not $w.View.Child) {{ return }}; Start-Sleep -Milliseconds 50 }}; throw 'timeout' }}
{code}
""", encoding="utf-8-sig")
    p = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-File", str(run)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env={**os.environ, **env})
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


@windows
def test_the_setup_window_follows_the_installer_and_opens_the_program(tmp_path):
    app = tmp_path / "程式 (1)"
    (app / "settings").mkdir(parents=True)
    (app / "settings" / "python_path.txt").write_text("C:\\Py\\python.exe", encoding="utf-8")
    got = _window(tmp_path, ["[1/5] 程式檔", f"@app {app}", "[4/5] 桌面捷徑", "@ready", "[5/5] 大型套件", "      完成。"], """
& $w.Start; $busy = $w.Go.Enabled; Wait-End
$text = $w.Go.Text; $w.Go.PerformClick()
ConvertTo-Json @{ percent = $w.View.Percent; busy = $busy; step = $w.State.Step; result = $w.State.Result; app = $w.State.App; text = $text; asked = @($script:asked); closed = $w.Form.IsDisposed } -Compress""")
    assert (got["busy"], got["step"], got["result"], got["app"], got["text"]) == (False, 5, "ok", str(app), "開啟主程式")
    assert got["asked"][0] == "auto:main" and "pythonw.exe" in got["asked"][1] and "中國醫皮膚科主程式.pyw" in got["asked"][1]
    assert got["closed"] and got["percent"] == 100


@windows
def test_the_bar_only_moves_forward_and_nothing_covers_the_words(tmp_path):
    got = _window(tmp_path, [], """
$n = 1..5 | ForEach-Object { $s = $_; foreach ($t in 0, 5, 30, 300, 9000) { Get-SetupPercent $s $t '' } }
ConvertTo-Json @{ percents = @($n); before = (Get-SetupPercent 0 9 ''); done = (Get-SetupPercent 5 1 'ok'); above = $w.Steps.Bottom; note = $w.Note.Top; under = $w.Note.Bottom; go = $w.Go.Top } -Compress""")
    percents = got["percents"]
    assert percents == sorted(percents) and percents[0] == got["before"] == 0 and percents[-1] < 100 == got["done"]
    assert got["above"] <= got["note"] and got["under"] <= got["go"]                 # 外審：先加的會蓋住後加的


@windows
def test_a_failed_setup_says_why_and_can_be_tried_again(tmp_path):
    got = _window(tmp_path, ["[3/5] 必要套件", "[沒有完成] 套件安裝失敗。連不到套件網站。", "紀錄檔：C:\\x\\python_setup.log"], """
& $w.Start; Wait-End; $first = $w.Note.Text; $text = $w.Go.Text
$w.Go.PerformClick(); $again = [bool]$w.View.Child; Wait-End
ConvertTo-Json @{ first = $first; text = $text; again = $again; result = $w.State.Result; asked = @($script:asked) } -Compress""", exit_code=1)
    assert "連不到套件網站" in got["first"] and "python_setup.log" in got["first"]
    assert got["text"] == "再試一次" and got["again"] and got["result"] == "bad" and got["asked"] == []


@windows
def test_refusing_the_windows_question_still_lets_the_program_open(tmp_path):
    (tmp_path / "settings").mkdir()
    (tmp_path / "settings" / "python_path.txt").write_text("C:\\Py\\python.exe", encoding="utf-8")
    got = _window(tmp_path, ["[1/5] 程式檔", f"@app {tmp_path}", "@ready"], """
$script:allow = $false; $w.Checks['clock'].Checked = $true
& $w.Start; Wait-End; $w.Go.PerformClick(); $stays = -not $w.Form.IsDisposed; $said = $w.Note.Text; $w.Go.PerformClick()
ConvertTo-Json @{ said = $said; stays = $stays; closed = $w.Form.IsDisposed; asked = @($script:asked) } -Compress""")
    assert got["stays"] and got["closed"] and "安裝開機自動啟動.cmd" in got["said"]
    assert got["asked"][0] == "auto:main,clock" and len(got["asked"]) == 2          # 只問一次


@windows
@pytest.mark.parametrize("window, opened", [("[void]$w.Form.ShowDialog()", True), ("exit 5", False)])
def test_opening_reports_whether_the_window_came_up(tmp_path, window, opened):
    text = PS1.read_text(encoding="utf-8-sig")
    call = "if ($Mode -eq 'Window') { Show-SetupWindow; exit 0 }"
    assert text.count(call) == 1
    shown = ("if ($Mode -eq 'Window') { $w = New-SetupWindow; $w.Form.StartPosition = 'Manual'; $w.Form.Location = New-Object Drawing.Point 20000, 0; "
             "$t = New-Object Windows.Forms.Timer; $t.Interval = 3000; $t.Add_Tick({ $w.Form.Close() }); $t.Start(); " + window + "; exit 0 }")
    fake = tmp_path / "setup_windows.ps1"
    fake.write_text(text.replace(call, shown).replace("if (Open-SetupWindow) { exit 0 }", "Write-Host \"opened=$(Open-SetupWindow)\"; exit 0"),
                    encoding="utf-8-sig")
    p = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(fake), "-Mode", "Open"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert f"opened={opened}" in p.stdout, p.stdout + p.stderr


def test_without_a_window_the_console_installs_instead():
    text = PS1.read_text(encoding="utf-8-sig")
    tail = text[text.index("if ($env:CMUH_SETUP_LOAD_ONLY)"):]
    assert tail.index("Show-SetupWindow") < tail.index("if (Open-SetupWindow) { exit 0 }") < tail.index("$Mode = 'Full'") < tail.index("Invoke-Setup")


def test_autostart_can_be_turned_on_by_the_setup_window_without_touching_the_others():
    text = (ROOT / "維護工具" / "安裝開機自動啟動.ps1").read_text(encoding="utf-8-sig")
    apply = text[text.index("# === 套用設定 ==="):]
    assert "if ($wanted -and $p.Key -notin $wanted) { continue }" in apply
    assert text.index("if (-not $wanted) {") < text.index("New-Object System.Windows.Forms.Form") < text.index("# === 套用設定 ===")
    assert "-UserId $user" in apply and "[string]$User = ''" in text                 # 替登入的人設定，不是替同意的管理員


def test_autostart_uses_the_python_the_packages_went_into():
    text = (ROOT / "維護工具" / "安裝開機自動啟動.ps1").read_text(encoding="utf-8-sig")
    assert text.index("python_path.txt") < text.index("Get-Command pythonw.exe") < text.index("python_embed\\pythonw.exe")


def test_manual_update_takes_effect_even_when_pinned_to_an_old_version():
    text = (ROOT / "維護工具" / "pull_update.bat").read_text(encoding="utf-8")
    assert "move /y current.txt current.txt.old" in text[text.index(":done"):]


@windows
@pytest.mark.parametrize("ok", [True, False])
def test_manual_update_without_git_hands_over_and_keeps_the_version_on_failure(tmp_path, ok):
    """外審第 1 輪:解壓縮或複製失敗時,不可以把能用的版本停掉。"""
    app = _app(tmp_path / "app")
    (app / "維護工具").mkdir()
    (app / "scripts").mkdir()
    shutil.copyfile(ROOT / "維護工具" / "pull_update.bat", app / "維護工具" / "pull_update.bat")
    (app / "current.txt").write_text("v1", encoding="utf-8")
    (app / "scripts" / "setup_windows.ps1").write_text(
        f"param($Mode) [IO.File]::WriteAllText(\"$env:CMUH_APP_DIR\\seen.txt\", $Mode); exit {0 if ok else 1}\n", encoding="utf-8-sig")
    p = subprocess.run([str(app / "維護工具" / "pull_update.bat")], stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    assert p.returncode == (0 if ok else 1)
    assert (app / "seen.txt").read_text(encoding="utf-8") == "Update" and (app / "current.txt").exists()
