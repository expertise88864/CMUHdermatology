# 首次安裝／修復(2026-12-16 重寫)。由根目錄的「第一次執行先點我.bat」與「安裝Python.bat」呼叫。
#
#   -Mode Full    程式檔 → Python → 必要套件 → 捷徑 → (最後)排班、匯出用的大型套件
#   -Mode Python  只處理 Python 與套件(程式檔就在這個資料夾)
#   -Mode Update  只把這個資料夾的程式檔換成最新版(維護工具\pull_update.bat)
#   -Mode Open    開安裝視窗(「第一次執行先點我.bat」);視窗開不了就改在黑底視窗裡跑 Full
#   -Mode Window  安裝視窗本身:另外開一個 Full 來做事,這裡只顯示進度
#
# 原則:
#   * 不刪、不覆蓋 settings\;重裝永遠是「疊上去」,不清空資料夾。
#   * 不需要系統管理員;所有東西裝在目前登入的使用者底下。
#   * 每一步失敗都停下來講清楚原因與下一步,不假裝成功。
#   * 路徑用環境變數傳進來(資料,不是原始碼):CMUH_APP_DIR = .bat 所在資料夾。
# 這支要存成 UTF-8 with BOM(Windows PowerShell 5.1 才讀得懂中文)。
param(
    [ValidateSet('Full', 'Python', 'Update', 'Open', 'Window')][string]$Mode = 'Full',
    [string]$DefaultDir = (Join-Path $env:USERPROFILE 'CMUHdermatology'),
    [string]$DesktopDir = [Environment]::GetFolderPath('Desktop'),
    [switch]$SkipAssociation,
    [switch]$Unattended
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'      # 5.1 的進度列會讓下載慢好幾倍
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { }

$ZipUrl = 'https://github.com/expertise88864/CMUHdermatology/archive/refs/heads/main.zip'
$PyVersion = '3.13.11'                        # CI 測的是 3.13
$PyUrl = "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-amd64.exe"
# 換版本時一起改。來源:同網址加 .spdx.json(python.org),再用 winget show 核對。
# 不用數位簽章判斷:簽章憑證事後可能被撤銷(3.13.1 就是),正版也會變成「無效」。
$PySha256 = '30d4654b3eac7ddfdf2682db4c8dcb490f3055f4f33c6906d6b828f680152101'
$PyMin = [version]'3.11'                      # Pillow 13 的下限
$PyMax = [version]'3.13'                      # 更新的版本還沒有測過,另外裝一份 3.13(不動原本那套)
$Programs = '中國醫皮膚科主程式', '中國醫皮膚科排班程式', '中國醫皮膚科打卡程式', '中國醫皮膚科會診查詢程式'

function Stop-Setup([string]$Message) { throw "SETUP:$Message" }
function Write-Step([string]$Text) { Write-Host ''; Write-Host $Text -ForegroundColor Cyan }
function Write-Info([string]$Text) { Write-Host "      $Text" }
function Write-Mark([string]$Text) { if ($env:CMUH_SETUP_MARKS) { Write-Host "@$Text" } }    # 給安裝視窗看的

# ── 程式資料夾 ──
function Test-AppFolder([string]$Dir) {
    if (-not $Dir) { return $false }
    foreach ($f in '中國醫皮膚科主程式.pyw', 'src\main.py', 'requirements.txt', 'manifest.json', 'version_pointer.py') {
        if (-not (Test-Path -LiteralPath (Join-Path $Dir $f) -PathType Leaf)) { return $false }
    }
    return $true
}

function Test-Under([string]$Dir, [string]$Root) {
    if (-not $Dir -or -not $Root) { return $false }
    $a = [IO.Path]::GetFullPath($Dir).TrimEnd('\') + '\'
    $b = [IO.Path]::GetFullPath($Root).TrimEnd('\') + '\'
    return $a.StartsWith($b, [StringComparison]::OrdinalIgnoreCase)
}

function Get-InstallPlan([string]$Here, [string]$Default) {
    # 完整的程式資料夾 → 就地使用;但「下載」和暫存資料夾遲早被清掉,改放到固定位置。
    # 用過的資料夾(已經有 settings)一律就地,不會變成兩份。
    if (Test-AppFolder $Here) {
        $temporary = (Test-Under $Here $env:TEMP) -or (Test-Under $Here (Join-Path $env:USERPROFILE 'Downloads'))
        $used = Test-Path -LiteralPath (Join-Path $Here 'settings')
        if ($used -or -not $temporary) { return @{ Action = 'InPlace'; Source = $Here; Target = $Here } }
        return @{ Action = 'Copy'; Source = $Here; Target = $Default }
    }
    return @{ Action = 'Download'; Source = ''; Target = $Default }
}

function Assert-Writable([string]$Dir) {
    try {
        New-Item -ItemType Directory -Force -Path $Dir | Out-Null
        $probe = Join-Path $Dir ('.write_test_' + [guid]::NewGuid().ToString('N'))
        [IO.File]::WriteAllText($probe, 'x')
        Remove-Item -LiteralPath $probe -Force
    } catch {
        Stop-Setup "這個資料夾不能寫入：$Dir`n請把整個程式資料夾移到自己的資料夾（例如 $DefaultDir）再執行一次。"
    }
}

function Get-RunningPrograms {
    try {
        return @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe' OR Name='pyw.exe'" |
            Where-Object { $_.CommandLine -match '中國醫皮膚科.+\.pyw' })
    } catch { return @() }
}

function Wait-ProgramsClosed {
    while (@(Get-RunningPrograms).Count -gt 0) {
        if ($Unattended) { Stop-Setup '皮膚科程式還開著，請全部關閉（包含右下角的常駐程式）再執行一次。' }
        Write-Host '      皮膚科程式還開著。請全部關閉（包含右下角的常駐程式），再按 Enter 繼續；要取消請直接關掉這個視窗。' -ForegroundColor Yellow
        [void](Read-Host)
    }
}

function Get-Download([string]$Url, [string]$OutFile, [string]$What) {
    $last = ''
    foreach ($i in 1..3) {
        try {
            Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing -TimeoutSec 600
            if ((Get-Item -LiteralPath $OutFile).Length -gt 0) { return }
            $last = '下載到空檔案'
        } catch { $last = $_.Exception.Message }
        Remove-Item -LiteralPath $OutFile -Force -ErrorAction SilentlyContinue
        if ($i -lt 3) { Write-Info "第 $i 次沒有成功，5 秒後再試…"; Start-Sleep -Seconds 5 }
    }
    Stop-Setup "下載${What}失敗：$last`n多半是網路或醫院防火牆擋住。請確認這台電腦的瀏覽器打得開：`n$Url"
}

function Get-BadFiles([string]$Dir, [string]$ManifestDir) {
    # 對照 manifest 逐檔核對,回傳缺少或內容不同的檔名。雜湊算法和 sync_manifest.py 相同:CRLF 先換成 LF。
    $m = Join-Path $ManifestDir 'manifest.json'
    if (-not (Test-Path -LiteralPath $m -PathType Leaf)) { return @('manifest.json') }
    try { $files = @((Get-Content -LiteralPath $m -Raw -Encoding UTF8 | ConvertFrom-Json).files) } catch { $files = @() }
    if (-not $files.Count) { return @('manifest.json') }
    $latin = [Text.Encoding]::GetEncoding(28591)                   # 一個位元組對一個字元,可以安全地換行尾
    $sha = [Security.Cryptography.SHA256]::Create()
    $bad = @()
    foreach ($f in $files) {
        $p = Join-Path $Dir $f.local_filename
        $hash = ''
        try {
            $bytes = $latin.GetBytes($latin.GetString([IO.File]::ReadAllBytes($p)).Replace("`r`n", "`n"))
            $hash = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '')
        } catch { $hash = '' }
        if ($hash -ne $f.sha256) { $bad += $f.local_filename }
    }
    return $bad
}

function Copy-AppFiles([string]$Source, [string]$Target) {
    # 來源自己要先完整,才動目標:不然少的檔會被目標的舊檔補上,變成新舊混在一起
    $bad = @(Get-BadFiles $Source $Source)
    if ($bad.Count) { Stop-Setup "下載或解壓縮的程式不完整，少了或壞了 $($bad.Count) 個檔（例如 $($bad[0])）。可能被防毒軟體擋下，請重新下載再試一次。" }
    # 疊上去:settings、versions、logs 就算來源有也不帶,目標的原封不動。
    foreach ($item in @(Get-ChildItem -LiteralPath $Source -Force)) {
        if ($item.Name -in 'settings', 'versions', 'logs', 'current.txt', '.git') { continue }
        Copy-Item -LiteralPath $item.FullName -Destination $Target -Recurse -Force
    }
    # 逐檔核對內容;沒過就停,current.txt 還在,原本那一版照樣能開
    $bad = @(Get-BadFiles $Target $Source)
    if ($bad.Count) { Stop-Setup "有 $($bad.Count) 個程式檔沒有放好（例如 $($bad[0])）。可能被防毒軟體擋下或檔案正被使用，請關閉所有皮膚科程式後再執行一次。" }
    # 到這裡才換過去:剛放好的就是最新版,不再指向先前的版本目錄(舊版本留著沒刪),
    # 上次更新中斷留下的復原日誌也收起來,免得下次啟動把舊檔蓋回來。
    foreach ($name in '.updater_commit.journal', 'current.txt') {
        $p = Join-Path $Target $name
        if (Test-Path -LiteralPath $p) { Move-Item -LiteralPath $p -Destination "$p.old" -Force }
    }
}

function Install-Download([string]$Target) {
    $work = Join-Path $env:TEMP ('cmuh_setup_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null
    try {
        Write-Info '下載程式（約 3 MB）…'
        $zip = Join-Path $work 'src.zip'
        Get-Download $ZipUrl $zip '程式'
        try { Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $work 'x') -Force }
        catch { Stop-Setup "下載的檔案解不開（可能是防火牆的攔截頁）：$($_.Exception.Message)" }
        $root = @(Get-ChildItem -LiteralPath (Join-Path $work 'x') -Directory)[0]
        if (-not $root) { Stop-Setup '下載的內容是空的，請再執行一次。' }
        Copy-AppFiles $root.FullName $Target
    } finally { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
}

function Install-AppFiles([hashtable]$Plan) {
    $target = $Plan.Target
    Assert-Writable $target
    if ($Plan.Action -eq 'InPlace') {
        Write-Info "使用這個資料夾：$target"
        $bad = @(Get-BadFiles $target $target)
        $pinned = Test-Path -LiteralPath (Join-Path $target 'current.txt')
        if (-not $bad.Count -and -not $pinned) { return }
        if (Test-Path -LiteralPath (Join-Path $target '.git')) {
            if ($bad.Count) { Stop-Setup "這個資料夾由 git 管理，有 $($bad.Count) 個程式檔和版本紀錄不同（例如 $($bad[0])）。請改用「維護工具」裡的 pull_update.bat 修復。" }
            # 指到 versions\ 裡的某一版:那裡沒有檔案清單可以核對,不能說「沒問題」
            Stop-Setup '這個資料夾由 git 管理，而且正在使用自動更新的版本，這裡無法確認它是否完整。請先執行「維護工具」裡的 pull_update.bat 同步到最新版，再執行一次。'
        }
        # 有檔案少了或壞了,或已經自動更新過(實際在用的是 versions\ 裡的那一份)→ 重新放一份最新的
        if ($bad.Count) { Write-Info "有 $($bad.Count) 個程式檔缺少或不同（例如 $($bad[0])），重新下載修復。" }
        else { Write-Info '這裡已經裝過，重新放一份最新的程式檔；設定與資料都會保留。' }
        Wait-ProgramsClosed
        Install-Download $target
        return
    }
    Write-Info "安裝到：$target"
    if (Test-AppFolder $target) { Write-Info '這裡已經裝過：只更新程式檔，設定與資料都會保留。' }
    Wait-ProgramsClosed
    if ($Plan.Action -eq 'Copy') {
        if (-not @(Get-BadFiles $Plan.Source $Plan.Source).Count) {
            Write-Info '「下載」與暫存資料夾容易被清掉，複製到固定位置（不用重新下載）…'
            Copy-AppFiles $Plan.Source $target
            return
        }
        Write-Info '這個資料夾的檔案不完整（可能沒有全部解壓縮），改成重新下載。'
    }
    Install-Download $target
}

# ── Python ──
$ProbeCode = "import sys,struct;import tkinter;print('%d.%d|%d|%s'%(sys.version_info[0],sys.version_info[1],struct.calcsize('P')*8,sys.executable))"

function Invoke-Quiet([string]$Exe, [string[]]$Arguments) {
    # 5.1:原生程式寫 stderr 會被當成錯誤,這裡暫時放寬
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & $Exe @Arguments 2>$null; return @{ Code = $LASTEXITCODE; Out = (($out | Out-String).Trim()) } }
    catch { return @{ Code = -1; Out = '' } }
    finally { $ErrorActionPreference = $old }
}

function Test-Python([string]$Exe) {
    # 可用 = 64 位元、版本在範圍內、有視窗元件(tkinter)、旁邊有 pythonw.exe。Microsoft Store 的捷徑不算。
    if (-not $Exe -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $null }
    if ($Exe -match '\\Microsoft\\WindowsApps\\') { return $null }
    $r = Invoke-Quiet $Exe @('-X', 'utf8', '-c', $ProbeCode)
    if ($r.Code -ne 0 -or $r.Out -notmatch '^(\d+\.\d+)\|(\d+)\|(.+)$') { return $null }
    $version = [version]$Matches[1]; $bits = $Matches[2]; $real = $Matches[3].Trim()
    if ($bits -ne '64' -or $version -lt $PyMin -or $version -gt $PyMax) { return $null }
    if (-not (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $real) 'pythonw.exe'))) { return $null }
    return @{ Exe = $real; Version = $version }
}

function Get-PythonCandidates([string]$AppDir) {
    $list = New-Object System.Collections.Generic.List[string]
    $saved = Join-Path $AppDir 'settings\python_path.txt'          # 上次選的那一套,優先
    if (Test-Path -LiteralPath $saved) { $list.Add((Get-Content -LiteralPath $saved -Raw -Encoding UTF8).Trim()) }
    foreach ($v in '313', '312', '311') { $list.Add((Join-Path $env:LOCALAPPDATA "Programs\Python\Python$v\python.exe")) }
    foreach ($c in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) { $list.Add($c.Source) }
    foreach ($hive in 'HKCU:\Software\Python\PythonCore', 'HKLM:\Software\Python\PythonCore') {
        foreach ($k in @(Get-ChildItem -Path $hive -ErrorAction SilentlyContinue)) {
            $p = Get-ItemProperty -Path (Join-Path $k.PSPath 'InstallPath') -ErrorAction SilentlyContinue
            if ($p -and $p.'(default)') { $list.Add((Join-Path $p.'(default)' 'python.exe')) }
        }
    }
    return @($list | Where-Object { $_ } | Select-Object -Unique)
}

function Find-Python([string]$AppDir) {
    foreach ($c in @(Get-PythonCandidates $AppDir)) { $p = Test-Python $c; if ($p) { return $p } }
    return $null
}

function Assert-Sha256([string]$File, [string]$Expected) {
    # 不用 Get-FileHash:從 PowerShell 7 的視窗啟動時,5.1 會找不到它(2026-12-16 CI)
    $got = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($File))).Replace('-', '')
    if ($got -ne $Expected) {
        Stop-Setup '下載的 Python 安裝檔和官方公布的內容不一樣（可能沒下載完整，或被防火牆換掉），為了安全不執行。請換個網路再試。'
    }
}

function Install-Python {
    $exe = Join-Path $env:TEMP ('cmuh_python_' + [guid]::NewGuid().ToString('N') + '.exe')
    try {
        Write-Info "下載 Python $PyVersion（約 30 MB）…"
        Get-Download $PyUrl $exe ' Python '
        Assert-Sha256 $exe $PySha256
        Write-Info '安裝 Python（約 1 分鐘，不需要系統管理員）…'
        $p = Start-Process -FilePath $exe -PassThru -Wait -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'AssociateFiles=1',
            'Include_test=0', 'Include_doc=0', 'Include_launcher=1', 'InstallLauncherAllUsers=0', 'Include_pip=1', 'Include_tcltk=1'
        if ($p.ExitCode -notin 0, 3010) {
            Stop-Setup "Python 安裝程式回報失敗（代碼 $($p.ExitCode)）。常見原因：防毒軟體擋下、電腦等待重新開機。請重新開機後再執行一次。"
        }
    } finally { Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue }
}

# ── 套件 ──
function Invoke-Logged([string]$Exe, [string]$Arguments, [string]$Log) {
    # 輸出寫進 log,畫面只顯示經過時間(讓人知道沒有當掉)
    $out = "$Log.out"; $err = "$Log.err"
    $p = Start-Process -FilePath $Exe -ArgumentList $Arguments -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle                                              # 不先取 Handle,5.1 讀不到 ExitCode
    $t = [Diagnostics.Stopwatch]::StartNew()
    while (-not $p.WaitForExit(15000)) { Write-Info ("安裝中，已經 {0} 秒…" -f [int]$t.Elapsed.TotalSeconds) }
    $p.WaitForExit()
    foreach ($f in $out, $err) {
        if (Test-Path -LiteralPath $f) {
            Get-Content -LiteralPath $f -Encoding UTF8 | Add-Content -LiteralPath $Log -Encoding UTF8
            Remove-Item -LiteralPath $f -Force
        }
    }
    return $p.ExitCode
}

function Get-PipHint([string]$Log) {
    $t = (Get-Content -LiteralPath $Log -Tail 60 -Encoding UTF8 -ErrorAction SilentlyContinue) -join "`n"
    if ($t -match 'CERTIFICATE_VERIFY_FAILED|SSLError') { return '醫院網路會檢查加密連線，pip 不信任它的憑證。請換成手機熱點，或請資訊室放行 pypi.org、files.pythonhosted.org。' }
    if ($t -match 'ConnectionError|NewConnectionError|ReadTimeout|ConnectTimeout|getaddrinfo|ProxyError|Could not fetch URL') { return '連不到套件網站。請確認網路，或請資訊室放行 pypi.org、files.pythonhosted.org。' }
    if ($t -match 'No space left|Errno 28') { return '磁碟空間不足。' }
    if ($t -match 'WinError 5\b|WinError 32|Access is denied|PermissionError') { return '有檔案正被使用或被防毒軟體鎖住。請關閉所有皮膚科程式後再試一次。' }
    if ($t -match 'No matching distribution|Could not find a version') { return '找不到適合這套 Python 的套件版本。' }
    return '請把紀錄檔傳給維護的人。'
}

function Install-Packages([string]$Python, [string]$AppDir, [string]$File, [string]$Log) {
    $req = Join-Path $AppDir $File
    $pipArgs = "-X utf8 `"$(Join-Path $AppDir 'scripts\locked_pip.py')`" `"$AppDir`" install --upgrade --no-input --disable-pip-version-check --prefer-binary --no-warn-script-location --retries 5 --timeout 30 -r `"$req`""
    foreach ($i in 1..2) {
        Add-Content -LiteralPath $Log -Encoding UTF8 -Value "`n[setup] $(Get-Date -Format s) $File 第 $i 次 interpreter=$Python"
        if ((Invoke-Logged $Python $pipArgs $Log) -eq 0) { return $true }
        if ($i -eq 1) { Write-Info '沒有成功，再試一次…' }
    }
    return $false
}

function Initialize-Packages([string]$Python, [string]$AppDir, [string]$Log) {
    if ((Invoke-Quiet $Python @('-m', 'pip', '--version')).Code -ne 0) {
        Write-Info '這套 Python 沒有 pip，補裝…'
        if ((Invoke-Quiet $Python @('-m', 'ensurepip', '--upgrade', '--default-pip')).Code -ne 0) { Stop-Setup "這套 Python 裝不了 pip：$Python" }
    }
    if (-not (Install-Packages $Python $AppDir 'requirements.txt' $Log)) {
        Stop-Setup "套件安裝失敗。$(Get-PipHint $Log)`n紀錄檔：$Log"
    }
    $check = Invoke-Quiet $Python @('-X', 'utf8', (Join-Path $AppDir 'scripts\verify_dependencies.py'))
    Add-Content -LiteralPath $Log -Encoding UTF8 -Value $check.Out
    if ($check.Code -ne 0) { Write-Host $check.Out; Stop-Setup "套件裝好了，但有些不能用（見上面）。紀錄檔：$Log" }
}

# ── 收尾 ──
function Set-PywAssociation([string]$Pythonw) {
    # 點兩下 .pyw 就用剛才裝好套件的那一套 Python 開
    $base = 'HKCU:\Software\Classes'
    New-Item -Path "$base\.pyw" -Force | Out-Null
    Set-Item -Path "$base\.pyw" -Value 'Python.NoConFile'
    New-Item -Path "$base\Python.NoConFile\shell\open\command" -Force | Out-Null
    Set-Item -Path "$base\Python.NoConFile\shell\open\command" -Value "`"$Pythonw`" `"%L`" %*"
}

# WScript.Shell 只認系統語系的字元,非繁中的 Windows 建不了中文檔名的捷徑;直接用 Unicode 介面(IShellLinkW)。
$LinkCode = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
namespace CmuhSetup {
    [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder file, int max, IntPtr data, uint flags);
        void GetIDList(out IntPtr idl);
        void SetIDList(IntPtr idl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder text, int max);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string text);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder dir, int max);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string dir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder args, int max);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string args);
        void GetHotkey(out short key);
        void SetHotkey(short key);
        void GetShowCmd(out int cmd);
        void SetShowCmd(int cmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int max, out int index);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string path, int index);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string path, uint reserved);
        void Resolve(IntPtr hwnd, uint flags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string file);
    }
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class ShellLink { }
    public static class Link {
        public static void Save(string lnk, string target, string args, string dir, string icon) {
            IShellLinkW l = (IShellLinkW)new ShellLink();
            l.SetPath(target); l.SetArguments(args); l.SetWorkingDirectory(dir); l.SetIconLocation(icon, 0);
            ((IPersistFile)l).Save(lnk, true);
        }
        public static string[] Read(string lnk) {
            IShellLinkW l = (IShellLinkW)new ShellLink();
            ((IPersistFile)l).Load(lnk, 0);
            StringBuilder t = new StringBuilder(1024), a = new StringBuilder(1024), d = new StringBuilder(1024);
            l.GetPath(t, t.Capacity, IntPtr.Zero, 4); l.GetArguments(a, a.Capacity); l.GetWorkingDirectory(d, d.Capacity);
            return new string[] { t.ToString(), a.ToString(), d.ToString() };
        }
    }
}
'@

function New-Shortcuts([string]$AppDir, [string]$Pythonw, [string]$Desktop) {
    $made = @()
    if (-not $Desktop -or -not (Test-Path -LiteralPath $Desktop -PathType Container)) { return $made }
    foreach ($name in $Programs) {
        $pyw = Join-Path $AppDir "$name.pyw"
        $lnk = Join-Path $Desktop "$name.lnk"
        if (-not (Test-Path -LiteralPath $pyw)) { continue }
        try {
            if (-not ('CmuhSetup.Link' -as [type])) { Add-Type -TypeDefinition $LinkCode }
            [CmuhSetup.Link]::Save($lnk, $Pythonw, "`"$pyw`"", $AppDir, (Join-Path $AppDir 'assets\cmuh_app.ico'))
            # 讀回來核對,內容對才算建好
            if ([CmuhSetup.Link]::Read($lnk)[1] -eq "`"$pyw`"") { $made += $name }
        } catch { Write-Info "捷徑「$name」沒有建立：$($_.Exception.Message)" }
    }
    return $made
}

function Assert-Computer {
    if (-not [Environment]::Is64BitOperatingSystem) { Stop-Setup '這台是 32 位元的 Windows，套件不支援。請換一台 64 位元的電腦。' }
    $me = [Environment]::UserName
    $loggedOn = ''
    try { $loggedOn = ((Get-CimInstance Win32_ComputerSystem).UserName -split '\\')[-1] } catch { $loggedOn = '' }
    if ($loggedOn -and $loggedOn -ne $me) {
        Stop-Setup "目前是用「$me」的身分執行，但登入這台電腦的是「$loggedOn」。`n請不要用「以系統管理員身分執行」，直接點兩下即可；否則會裝到別人的帳號底下。"
    }
}

function Get-SetupFolder {
    if ($env:CMUH_APP_DIR) { return $env:CMUH_APP_DIR.TrimEnd('\') }
    return Split-Path -Parent (Split-Path -Parent $PSCommandPath)
}

function Invoke-Setup {
    $here = Get-SetupFolder
    Write-Host '============================================================'
    Write-Host '  中國醫皮膚科常用程式　安裝'
    Write-Host '============================================================'
    Assert-Computer
    if ($Mode -eq 'Update') {
        if (-not (Test-Path -LiteralPath (Join-Path $here '中國醫皮膚科主程式.pyw'))) { Stop-Setup "這裡不是程式資料夾：$here" }
        Write-Step '更新程式檔'
        Install-AppFiles @{ Action = 'Download'; Source = ''; Target = $here }
        Write-Host ''; Write-Host '更新完成。下次開啟程式就是新版。' -ForegroundColor Green
        return
    }
    $total = if ($Mode -eq 'Full') { 5 } else { 3 }

    Write-Step "[1/$total] 程式檔"
    if ($Mode -eq 'Full') { $plan = Get-InstallPlan $here $DefaultDir }
    elseif (Test-AppFolder $here) { $plan = @{ Action = 'InPlace'; Source = $here; Target = $here } }
    else { Stop-Setup '這個資料夾裡沒有完整的程式。第一次安裝請改點「第一次執行先點我.bat」。' }
    $app = $plan.Target
    Write-Mark "app $app"
    if ($Mode -eq 'Full') { Install-AppFiles $plan }
    else {
        # 只裝套件:不動程式檔,但檔案少了要講,不能說「完成」。更新過的(有 current.txt)用的是 versions\,不看這裡。
        Assert-Writable $app
        $pinned = Test-Path -LiteralPath (Join-Path $app 'current.txt')
        $gone = @(Get-BadFiles $app $app | Where-Object { -not (Test-Path -LiteralPath (Join-Path $app $_) -PathType Leaf) })
        if ($gone.Count -and -not $pinned) {
            Stop-Setup "這個資料夾少了 $($gone.Count) 個程式檔（例如 $($gone[0])）。請改點「第一次執行先點我.bat」修復。"
        }
        Write-Info "使用這個資料夾：$app"
    }
    $settings = Join-Path $app 'settings'
    New-Item -ItemType Directory -Force -Path $settings | Out-Null
    $log = Join-Path $settings 'python_setup.log'
    Set-Content -LiteralPath $log -Encoding UTF8 -Value "[setup] $(Get-Date -Format s) mode=$Mode action=$($plan.Action)"

    Write-Step "[2/$total] Python"
    $py = Find-Python $app
    if (-not $py) {
        Write-Info "沒有找到可用的 Python（需要 64 位元的 $PyMin 到 $PyMax）。"
        Install-Python
        $py = Find-Python $app
        if (-not $py) { Stop-Setup 'Python 裝好了但找不到。請重新開機後再執行一次。' }
    }
    $pythonw = Join-Path (Split-Path -Parent $py.Exe) 'pythonw.exe'
    Write-Info "使用 Python $($py.Version)：$($py.Exe)"

    Write-Step "[3/$total] 必要套件（第一次約 1 到 3 分鐘）"
    Initialize-Packages $py.Exe $app $log
    [IO.File]::WriteAllText((Join-Path $settings 'python_path.txt'), $py.Exe, (New-Object Text.UTF8Encoding $false))
    if (-not $SkipAssociation) { Set-PywAssociation $pythonw }
    Write-Info '套件都可以用。'
    if ($Mode -ne 'Full') {
        Write-Host ''
        Write-Host 'Python 與套件完成。可以直接點兩下資料夾裡的程式。' -ForegroundColor Green
        if ($pinned) { Write-Host '（這裡只處理套件，沒有檢查程式檔。程式還是打不開時，請點「第一次執行先點我.bat」修復。）' }
        return
    }

    Write-Step "[4/$total] 桌面捷徑"
    [void](Invoke-Quiet $py.Exe @('-m', 'compileall', '-q', '-j', '0', (Join-Path $app 'src')))    # 第一次開比較快
    $made = @(New-Shortcuts $app $pythonw $DesktopDir)
    if ($made.Count) { Write-Info "建立了 $($made.Count) 個：$($made -join '、')" }
    else { Write-Host "      桌面捷徑沒有建立成功。請直接到 $app 點兩下程式。" -ForegroundColor Yellow }
    Write-Mark 'ready'
    Write-Host '      現在就可以開始用了。下面最後一步只影響排班與匯出，可以放著讓它跑。' -ForegroundColor Green

    Write-Step "[5/$total] 排班與匯出用的大型套件（約 100 MB）"
    if (Install-Packages $py.Exe $app 'requirements-lazy.txt' $log) { Write-Info '完成。' }
    else { Write-Host "      沒有裝成功，不影響其他功能；第一次用到排班求解或匯出時會自動再裝。$(Get-PipHint $log)" -ForegroundColor Yellow }

    Write-Host ''
    Write-Host '============================================================'
    Write-Host '  安裝完成' -ForegroundColor Green
    Write-Host "  程式位置：$app"
    Write-Host '  之後每次開啟會自動更新。遊戲的圖片會在電腦閒置時才下載。'
    Write-Host '  要開機自動啟動：到程式資料夾點「安裝開機自動啟動.cmd」。'
    Write-Host '============================================================'
}

# ── 安裝視窗 ──
# 真正做事的是另外一個 -Mode Full 的程式;這裡把它印出來的進度畫成一列一列的步驟。
$StepNames = '程式檔', 'Python', '必要套件', '桌面捷徑', '排班與匯出用的大型套件'
$AutoStart = @(
    @{ Key = 'main'; Text = '開機後自動開啟主程式'; On = $true },
    @{ Key = 'clock'; Text = '這台電腦負責自動打卡（全科一台就好）'; On = $false },
    @{ Key = 'consult'; Text = '這台電腦負責寄會診單（全科一台就好）'; On = $false })

function New-SetupState { return @{ Step = 0; Detail = ''; App = ''; Ready = $false; Result = ''; Message = @() } }

function Read-SetupLine([hashtable]$State, [string]$Line) {
    $text = $Line.Trim()
    if ($text -match '^\[(\d)/\d\]') { $State.Step = [int]$Matches[1]; $State.Detail = ''; return }
    if ($text -match '^@app (.+)$') { $State.App = $Matches[1]; return }
    if ($text -eq '@ready') { $State.Ready = $true; return }
    if ($text.StartsWith('[沒有完成]')) { $State.Message = @($text.Substring(6).Trim()); return }
    if (-not $text -or $text.StartsWith('====')) { return }
    if ($State.Message.Count) { $State.Message += $text } elseif ($State.Step) { $State.Detail = $text }
}

function Get-SetupPercent([int]$Step, [double]$Seconds, [string]$Result) {
    # 進度條:五步各占一段(依平常花的時間),在一段裡越走越慢、不會先走完;pip 不會說還剩多少,所以是估計
    if ($Result -eq 'ok') { return 100 }
    $share = 10, 20, 32, 3, 35; $usual = 15, 40, 60, 5, 90
    if ($Step -lt 1) { return 0 }
    $before = 0; for ($i = 0; $i -lt $Step - 1; $i++) { $before += $share[$i] }
    return [int][Math]::Floor($before + $share[$Step - 1] * 0.95 * (1 - [Math]::Exp(-$Seconds / $usual[$Step - 1])))
}

function Open-SetupWindow {
    # 用看不見的主控台開視窗;過半分鐘還沒出現就回報失敗,由呼叫的人改用黑底視窗安裝
    try {
        $p = Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -STA -File `"$PSCommandPath`" -Mode Window"
        $null = $p.Handle
        foreach ($i in 1..120) {
            Start-Sleep -Milliseconds 250
            $p.Refresh()
            if ($p.HasExited) { return $p.ExitCode -eq 0 }
            if ($p.MainWindowHandle -ne [IntPtr]::Zero) { return $true }
        }
        $p.Kill()
    } catch { }
    return $false
}

function New-SetupWindow {
    # 回傳 @{ Form; State; Start; Tick };分開是為了不按按鈕也能測
    if (-not ('CmuhSetup.Screen' -as [type])) {
        Add-Type -Namespace CmuhSetup -Name Screen -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
    }
    [void][CmuhSetup.Screen]::SetProcessDPIAware()
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $k = [Drawing.Graphics]::FromHwnd([IntPtr]::Zero).DpiX / 96
    $color = @{}
    foreach ($c in @{ Navy = '#234E75'; Ink = '#1F2A33'; Muted = '#5F6B75'; Line = '#C9D1D8'; Good = '#2E7D4F'; Bad = '#B3261E'; Soft = '#D5E1EC' }.GetEnumerator()) {
        $color[$c.Key] = [Drawing.ColorTranslator]::FromHtml($c.Value)
    }
    $font = { param($size, $style = 'Regular') New-Object Drawing.Font('Microsoft JhengHei UI', $size, [Drawing.FontStyle]$style) }
    $big, $normal, $bold, $small = (& $font 17 'Bold'), (& $font 11), (& $font 11 'Bold'), (& $font 9.5)
    $px = { param($n) [int]($n * $k) }.GetNewClosure()

    $form = New-Object Windows.Forms.Form
    $form.Text = '中國醫皮膚科常用程式　安裝'
    $form.ClientSize = New-Object Drawing.Size((& $px 600), (& $px 560))
    $form.StartPosition = 'CenterScreen'; $form.FormBorderStyle = 'FixedSingle'; $form.MaximizeBox = $false
    $form.BackColor = [Drawing.Color]::White; $form.ForeColor = $color.Ink; $form.Font = $normal
    $icon = Join-Path (Split-Path -Parent (Split-Path -Parent $PSCommandPath)) 'assets\cmuh_app.ico'
    if (Test-Path -LiteralPath $icon) { try { $form.Icon = New-Object Drawing.Icon $icon } catch { } }

    $add = {
        param($control, $x, $y, $w, $h, $parent = $form)
        $control.SetBounds((& $px $x), (& $px $y), (& $px $w), (& $px $h)); $parent.Controls.Add($control); return $control
    }.GetNewClosure()
    $label = { param($text, $f, $c) $l = New-Object Windows.Forms.Label; $l.Text = $text; $l.Font = $f; $l.ForeColor = $c; $l.BackColor = [Drawing.Color]::Transparent; return $l }
    $button = {
        param($text, $primary)
        $b = New-Object Windows.Forms.Button; $b.Text = $text; $b.FlatStyle = 'Flat'; $b.Font = $bold; $b.Cursor = 'Hand'
        $b.FlatAppearance.BorderColor = if ($primary) { $color.Navy } else { $color.Line }
        $b.BackColor = if ($primary) { $color.Navy } else { [Drawing.Color]::White }
        $b.ForeColor = if ($primary) { [Drawing.Color]::White } else { $color.Ink }
        return $b
    }.GetNewClosure()

    $band = New-Object Windows.Forms.Panel; $band.BackColor = $color.Navy
    [void](& $add $band 0 0 600 92)
    [void](& $add (& $label '中國醫皮膚科常用程式' $big ([Drawing.Color]::White)) 30 18 540 36 $band)
    $sub = & $add (& $label '安裝到這台電腦' $normal $color.Soft) 32 54 540 26 $band

    # 開始前:一句說明和三個勾選
    $before = New-Object Windows.Forms.Panel
    [void](& $add $before 0 92 600 380)
    [void](& $add (& $label '按「開始安裝」就好，其他的會自己完成。' $bold $color.Ink) 30 28 540 28 $before)
    [void](& $add (& $label "約 3 到 5 分鐘，需要網路，不需要系統管理員。`n以前裝過也可以再按一次：會修好缺少的檔案，設定都會留著。" $normal $color.Muted) 30 60 540 56 $before)
    [void](& $add (& $label '這台電腦要做的事' $bold $color.Ink) 30 144 540 28 $before)
    $checks = @{}; $y = 176
    foreach ($a in $AutoStart) {
        $c = New-Object Windows.Forms.CheckBox; $c.Text = $a.Text; $c.Checked = $a.On; $c.Cursor = 'Hand'
        $checks[$a.Key] = & $add $c 34 $y 530 30 $before; $y += 34
    }
    [void](& $add (& $label '有勾的話，裝完按「開啟主程式」時 Windows 會問一次，請按「是」。之後可以改。' $small $color.Muted) 34 ($y + 4) 540 24 $before)

    # 進行中:五個步驟
    $state = New-SetupState
    $view = @{ Angle = 0; Child = $null; Read = $null; Opened = $false; Asked = $false; Step = 0; Since = 0.0; Percent = 0; Warn = ''; Watch = (New-Object Diagnostics.Stopwatch) }
    $steps = New-Object Windows.Forms.PictureBox; $steps.Visible = $false         # PictureBox 本來就不會閃
    [void](& $add $steps 0 92 600 304)                                     # 說明文字在它下面,不能重疊:先加的會蓋住後加的
    $steps.Add_Paint({
        param($unused, $e)
        $g = $e.Graphics; $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'ClearTypeGridFit'
        for ($i = 1; $i -le $StepNames.Count; $i++) {
            $top = (& $px (22 + 50 * ($i - 1))); $d = & $px 24; $x = & $px 32
            $done = $i -lt $state.Step -or $state.Result -eq 'ok'
            $now = $i -eq $state.Step -and -not $done
            $bad = $now -and $state.Result -eq 'bad'
            $ink = if ($done -or $now) { $color.Ink } else { $color.Muted }
            if ($done -or $bad) {
                $fill = New-Object Drawing.SolidBrush $(if ($bad) { $color.Bad } else { $color.Navy })
                $g.FillEllipse($fill, $x, $top, $d, $d); $fill.Dispose()
                $pen = New-Object Drawing.Pen ([Drawing.Color]::White), (2.4 * $k); $pen.StartCap = $pen.EndCap = 'Round'
                if ($bad) { $g.DrawLine($pen, $x + $d * .34, $top + $d * .34, $x + $d * .66, $top + $d * .66); $g.DrawLine($pen, $x + $d * .66, $top + $d * .34, $x + $d * .34, $top + $d * .66) }
                else { $g.DrawLines($pen, [Drawing.PointF[]]@((New-Object Drawing.PointF ($x + $d * .28), ($top + $d * .52)), (New-Object Drawing.PointF ($x + $d * .44), ($top + $d * .67)), (New-Object Drawing.PointF ($x + $d * .72), ($top + $d * .36)))) }
                $pen.Dispose()
            } else {
                $pen = New-Object Drawing.Pen $color.Line, (2.4 * $k); $g.DrawEllipse($pen, $x + 1, $top + 1, $d - 2, $d - 2); $pen.Dispose()
                if ($now) { $pen = New-Object Drawing.Pen $color.Navy, (2.8 * $k); $g.DrawArc($pen, $x + 1, $top + 1, $d - 2, $d - 2, $view.Angle, 100); $pen.Dispose() }
            }
            $brush = New-Object Drawing.SolidBrush $ink
            $g.DrawString($StepNames[$i - 1], $(if ($now) { $bold } else { $normal }), $brush, (& $px 70), $top); $brush.Dispose()
            if ($now -and -not $bad -and $state.Detail) {
                $brush = New-Object Drawing.SolidBrush $color.Muted
                $area = New-Object Drawing.RectangleF (& $px 71), ($top + (& $px 25)), (& $px 500), (& $px 22)
                $one = New-Object Drawing.StringFormat 'NoWrap'; $one.Trimming = 'EllipsisCharacter'
                $g.DrawString($state.Detail, $small, $brush, $area, $one); $one.Dispose(); $brush.Dispose()
            }
        }
        $x = & $px 32; $top = & $px 290; $wide = & $px 480; $high = & $px 8             # 進度條
        $brush = New-Object Drawing.SolidBrush $color.Soft; $g.FillRectangle($brush, $x, $top, $wide, $high); $brush.Dispose()
        $brush = New-Object Drawing.SolidBrush $(if ($state.Result -eq 'bad') { $color.Bad } else { $color.Navy })
        $g.FillRectangle($brush, $x, $top, [int]($wide * $view.Percent / 100), $high); $brush.Dispose()
        $brush = New-Object Drawing.SolidBrush $color.Ink
        $g.DrawString("$($view.Percent)%", $bold, $brush, ($x + $wide + (& $px 10)), ($top - (& $px 8))); $brush.Dispose()
    }.GetNewClosure())

    $note = & $add (& $label '' $normal $color.Ink) 30 402 540 84
    $note.Visible = $false
    $go = & $add (& $button '開始安裝' $true) 430 496 140 42
    $go.Add_EnabledChanged({ $go.BackColor = if ($go.Enabled) { $color.Navy } else { $color.Soft } }.GetNewClosure())
    $log = & $add (& $button '打開紀錄' $false) 300 496 118 42
    $log.Visible = $false
    $target = (Get-InstallPlan (Get-SetupFolder) $DefaultDir).Target
    $place = & $add (& $label "安裝位置：$target" $small $color.Muted) 30 508 390 24
    $place.AutoEllipsis = $true

    $start = {
        $state.Step = 0; $state.Detail = ''; $state.Ready = $false; $state.Result = ''; $state.Message = @()
        $before.Visible = $false; $steps.Visible = $true; $note.Visible = $true; $note.ForeColor = $color.Muted
        $go.Text = '安裝中…'; $go.Enabled = $false; $log.Visible = $false; $place.Visible = $true; $sub.Text = '安裝中，可以先做別的事'
        $view.Step = 0; $view.Since = 0.0; $view.Percent = 0
        $view.Watch.Restart()
        $info = New-Object Diagnostics.ProcessStartInfo
        $info.FileName = 'powershell'; $info.UseShellExecute = $false; $info.CreateNoWindow = $true
        $info.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Mode Full -Unattended"
        $info.RedirectStandardOutput = $true; $info.StandardOutputEncoding = New-Object Text.UTF8Encoding $false
        $info.EnvironmentVariables['CMUH_SETUP_MARKS'] = '1'
        $view.Child = [Diagnostics.Process]::Start($info)
        $view.Read = $view.Child.StandardOutput.ReadLineAsync()
    }.GetNewClosure()

    $finish = {
        param([int]$code)
        $view.Child = $null; $view.Watch.Stop(); $go.Enabled = $true
        if ($code -eq 0) {
            $state.Result = 'ok'; $view.Percent = 100; $sub.Text = '安裝完成'; $go.Text = '開啟主程式'; $go.Tag = 'open'
            $note.ForeColor = $color.Good
            $note.Text = '裝好了。桌面上有四個程式的捷徑，以後會自動更新。' + $(if ($view.Warn) { "`n" + $view.Warn })
            if ($view.Opened) { $go.Text = '完成' }
        } else {
            $state.Result = 'bad'; $sub.Text = '沒有完成'; $go.Text = '再試一次'; $go.Tag = ''
            $note.ForeColor = $color.Bad
            $note.Text = if ($state.Message.Count) { $state.Message -join "`n" } else { '沒有完成，原因寫在紀錄裡。請再試一次。' }
            $log.Visible = [bool]$state.App -and (Test-Path -LiteralPath (Join-Path $state.App 'settings\python_setup.log'))
            $place.Visible = -not $log.Visible
        }
        $steps.Invalidate()
    }.GetNewClosure()

    $tick = {
        if (-not $view.Child) { return }
        while ($view.Read -and $view.Read.IsCompleted) {
            $line = $view.Read.Result
            if ($null -eq $line) { $view.Read = $null; break }
            Read-SetupLine $state $line
            $view.Read = $view.Child.StandardOutput.ReadLineAsync()
        }
        if ($state.App) { $place.Text = "安裝位置：$($state.App)" }
        $view.Angle = ($view.Angle + 24) % 360
        $all = $view.Watch.Elapsed.TotalSeconds
        if ($state.Step -ne $view.Step) { $view.Step = $state.Step; $view.Since = $all }
        $view.Percent = [Math]::Max($view.Percent, (Get-SetupPercent $state.Step ($all - $view.Since) $state.Result))
        $gone = [int][Math]::Floor($all)
        $note.Text = if ($view.Warn) { $view.Warn } elseif ($state.Ready) { '已經可以開始用了。最後一步只影響排班與匯出，會在背景裝完。' } else { '已經過了 {0}:{1:00}' -f [int][Math]::Floor($gone / 60), ($gone % 60) }
        if ($state.Ready -and -not $view.Opened -and -not $go.Enabled) { $go.Text = '開啟主程式'; $go.Tag = 'open'; $go.Enabled = $true }
        $steps.Invalidate()
        if (-not $view.Read -and $view.Child.WaitForExit(50)) { & $finish $view.Child.ExitCode }
    }.GetNewClosure()

    $go.Add_Click({
        if ($go.Tag -ne 'open') { & $start; return }
        if ($view.Opened) { $form.Close(); return }
        # 這時人就在電腦前面,Windows 的同意視窗不會沒人按
        $keys = @($AutoStart | Where-Object { $checks[$_.Key].Checked } | ForEach-Object { $_.Key })
        if ($keys.Count -and -not $view.Asked) {
            $view.Asked = $true
            if (-not (Set-AutoStart $state.App $keys)) {
                $view.Warn = "開機自動開啟沒有設定好，其他都可以用。`n需要時點程式資料夾裡的「安裝開機自動啟動.cmd」。"
                $note.ForeColor = $color.Ink; $note.Text = $view.Warn
                if (-not $view.Child) { return }                # 留在畫面上讓人看到;再按一次就開程式
            }
        }
        Start-Process -FilePath (Get-PythonwFor $state.App) -ArgumentList "`"$(Join-Path $state.App '中國醫皮膚科主程式.pyw')`"" -WorkingDirectory $state.App
        if ($view.Child) { $view.Opened = $true; $go.Enabled = $false; $go.Text = '已開啟' } else { $form.Close() }
    }.GetNewClosure())
    $log.Add_Click({ Start-Process notepad "`"$(Join-Path $state.App 'settings\python_setup.log')`"" }.GetNewClosure())
    $form.Add_FormClosing({
        param($unused, $e)
        if (-not $view.Child) { return }
        $answer = [Windows.Forms.MessageBox]::Show($form, "還沒裝完。要停止安裝嗎？`n之後再執行一次就會接著裝好。", '安裝', 'YesNo', 'Question')
        if ($answer -ne 'Yes') { $e.Cancel = $true; return }
        try { Start-Process taskkill -ArgumentList "/PID $($view.Child.Id) /T /F" -WindowStyle Hidden -Wait } catch { }
    }.GetNewClosure())
    return @{ Form = $form; State = $state; View = $view; Start = $start; Tick = $tick; Finish = $finish; Checks = $checks; Go = $go; Note = $note; Steps = $steps }
}

function Get-PythonwFor([string]$AppDir) {
    $exe = (Get-Content -LiteralPath (Join-Path $AppDir 'settings\python_path.txt') -Raw -Encoding UTF8).Trim()
    return Join-Path (Split-Path -Parent $exe) 'pythonw.exe'
}

function Set-AutoStart([string]$AppDir, [string[]]$Keys) {
    # 建立工作排程要系統管理員:Windows 會問一次。按「否」不算安裝失敗。
    $script = Join-Path $AppDir '維護工具\安裝開機自動啟動.ps1'
    try {
        $p = Start-Process powershell -Verb RunAs -WindowStyle Hidden -PassThru -Wait -ArgumentList (
            "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -Enable $($Keys -join ',') -User `"$env:USERDOMAIN\$env:USERNAME`"")
        return $p.ExitCode -eq 0
    } catch { return $false }
}

function Show-SetupWindow {
    $w = New-SetupWindow
    $timer = New-Object Windows.Forms.Timer; $timer.Interval = 90
    $timer.Add_Tick($w.Tick); $timer.Start()
    [void]$w.Form.ShowDialog()
    $timer.Dispose()
}

if ($env:CMUH_SETUP_LOAD_ONLY) { return }       # 測試用:只載入函式
if ($Mode -eq 'Window') { Show-SetupWindow; exit 0 }
$wait = $false
if ($Mode -eq 'Open') {
    if (Open-SetupWindow) { exit 0 }
    $Mode = 'Full'; $wait = $true                # 視窗開不了:在這個黑底視窗裡裝,裝好了先別關
}
try {
    Invoke-Setup
    if ($wait) { [void](Read-Host '按 Enter 關閉') }
    exit 0
}
catch {
    $m = $_.Exception.Message
    Write-Host ''
    if ($m.StartsWith('SETUP:')) { Write-Host "[沒有完成] $($m.Substring(6))" -ForegroundColor Red }
    else { Write-Host "[沒有完成] 沒預料到的錯誤：$m" -ForegroundColor Red; Write-Host $_.ScriptStackTrace }
    exit 1
}
