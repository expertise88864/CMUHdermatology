# 首次安裝／修復(2026-12-16 重寫)。由根目錄的「第一次執行先點我.bat」與「安裝Python.bat」呼叫。
#
#   -Mode Full    程式檔 → Python → 必要套件 → 捷徑 → (最後)排班、匯出用的大型套件
#   -Mode Python  只處理 Python 與套件(程式檔就在這個資料夾)
#
# 原則:
#   * 不刪、不覆蓋 settings\;重裝永遠是「疊上去」,不清空資料夾。
#   * 不需要系統管理員;所有東西裝在目前登入的使用者底下。
#   * 每一步失敗都停下來講清楚原因與下一步,不假裝成功。
#   * 路徑用環境變數傳進來(資料,不是原始碼):CMUH_APP_DIR = .bat 所在資料夾。
# 這支要存成 UTF-8 with BOM(Windows PowerShell 5.1 才讀得懂中文)。
param(
    [ValidateSet('Full', 'Python')][string]$Mode = 'Full',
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
$Programs = '中國醫皮膚科主程式', '中國醫皮膚科排班程式', '中國醫皮膚科打卡程式', '中國醫皮膚科會診查詢程式', '中國醫皮膚科點座標偵測程式'

function Stop-Setup([string]$Message) { throw "SETUP:$Message" }
function Write-Step([string]$Text) { Write-Host ''; Write-Host $Text -ForegroundColor Cyan }
function Write-Info([string]$Text) { Write-Host "      $Text" }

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

function Copy-AppFiles([string]$Source, [string]$Target) {
    # 疊上去:settings、versions、logs 就算來源有也不帶,目標的原封不動。
    foreach ($item in @(Get-ChildItem -LiteralPath $Source -Force)) {
        if ($item.Name -in 'settings', 'versions', 'logs', 'current.txt', '.git') { continue }
        Copy-Item -LiteralPath $item.FullName -Destination $Target -Recurse -Force
    }
    if (-not (Test-AppFolder $Target)) { Stop-Setup "程式檔沒有複製完整：$Target" }
    $files = (Get-Content -LiteralPath (Join-Path $Target 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json).files
    $lost = @($files | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Target $_.local_filename) -PathType Leaf) })
    if ($lost.Count) { Stop-Setup "程式檔少了 $($lost.Count) 個（例如 $($lost[0].local_filename)）。可能被防毒軟體擋下，請重新下載再試一次。" }
    # 重裝:剛放進來的就是最新版,不再指向先前(可能壞掉)的版本目錄。舊版本留著沒刪。
    $pointer = Join-Path $Target 'current.txt'
    if (Test-Path -LiteralPath $pointer) { Move-Item -LiteralPath $pointer -Destination "$pointer.old" -Force }
}

function Install-AppFiles([hashtable]$Plan) {
    if ($Plan.Action -eq 'InPlace') { Assert-Writable $Plan.Target; Write-Info "使用這個資料夾：$($Plan.Target)"; return }
    Write-Info "安裝到：$($Plan.Target)"
    if (Test-AppFolder $Plan.Target) { Write-Info '這裡已經裝過：只更新程式檔，設定與資料都會保留。' }
    Assert-Writable $Plan.Target
    Wait-ProgramsClosed
    if ($Plan.Action -eq 'Copy') {
        Write-Info '「下載」與暫存資料夾容易被清掉，複製到固定位置（不用重新下載）…'
        Copy-AppFiles $Plan.Source $Plan.Target
        return
    }
    $work = Join-Path $env:TEMP ('cmuh_setup_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null
    try {
        Write-Info '下載程式（約 3 MB）…'
        $zip = Join-Path $work 'src.zip'
        Get-Download $ZipUrl $zip '程式'
        try { Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $work 'x') -Force }
        catch { Stop-Setup "下載的檔案解不開（可能是防火牆的攔截頁）：$($_.Exception.Message)" }
        $root = @(Get-ChildItem -LiteralPath (Join-Path $work 'x') -Directory)[0]
        if (-not $root -or -not (Test-AppFolder $root.FullName)) { Stop-Setup '下載的內容不完整，請再執行一次。' }
        Copy-AppFiles $root.FullName $Plan.Target
    } finally { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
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
    $got = (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash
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
    $pipArgs = "-X utf8 -m pip install --upgrade --no-input --disable-pip-version-check --prefer-binary --no-warn-script-location --retries 5 --timeout 30 -r `"$req`""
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

function New-Shortcuts([string]$AppDir, [string]$Pythonw, [string]$Desktop) {
    $made = @()
    if (-not $Desktop -or -not (Test-Path -LiteralPath $Desktop -PathType Container)) { return $made }
    $shell = New-Object -ComObject WScript.Shell
    foreach ($name in $Programs) {
        $pyw = Join-Path $AppDir "$name.pyw"
        $lnk = Join-Path $Desktop "$name.lnk"
        if (-not (Test-Path -LiteralPath $pyw)) { continue }
        try {
            $s = $shell.CreateShortcut($lnk)
            $s.TargetPath = $Pythonw
            $s.Arguments = "`"$pyw`""
            $s.WorkingDirectory = $AppDir
            $s.IconLocation = Join-Path $AppDir 'assets\cmuh_app.ico'
            $s.Save()
            if (Test-Path -LiteralPath $lnk) { $made += $name }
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

function Invoke-Setup {
    $here = if ($env:CMUH_APP_DIR) { $env:CMUH_APP_DIR.TrimEnd('\') } else { Split-Path -Parent (Split-Path -Parent $PSCommandPath) }
    Write-Host '============================================================'
    Write-Host '  中國醫皮膚科常用程式　安裝'
    Write-Host '============================================================'
    Assert-Computer
    $total = if ($Mode -eq 'Full') { 5 } else { 3 }

    Write-Step "[1/$total] 程式檔"
    if ($Mode -eq 'Full') { $plan = Get-InstallPlan $here $DefaultDir }
    elseif (Test-AppFolder $here) { $plan = @{ Action = 'InPlace'; Source = $here; Target = $here } }
    else { Stop-Setup '這個資料夾裡沒有完整的程式。第一次安裝請改點「第一次執行先點我.bat」。' }
    Install-AppFiles $plan
    $app = $plan.Target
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
    if ($Mode -ne 'Full') { Write-Host ''; Write-Host '完成。可以直接點兩下資料夾裡的程式。' -ForegroundColor Green; return }

    Write-Step "[4/$total] 桌面捷徑"
    [void](Invoke-Quiet $py.Exe @('-m', 'compileall', '-q', '-j', '0', (Join-Path $app 'src')))    # 第一次開比較快
    $made = @(New-Shortcuts $app $pythonw $DesktopDir)
    if ($made.Count) { Write-Info "建立了 $($made.Count) 個：$($made -join '、')" }
    else { Write-Host "      桌面捷徑沒有建立成功。請直接到 $app 點兩下程式。" -ForegroundColor Yellow }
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

if ($env:CMUH_SETUP_LOAD_ONLY) { return }       # 測試用:只載入函式
try { Invoke-Setup; exit 0 }
catch {
    $m = $_.Exception.Message
    Write-Host ''
    if ($m.StartsWith('SETUP:')) { Write-Host "[沒有完成] $($m.Substring(6))" -ForegroundColor Red }
    else { Write-Host "[沒有完成] 沒預料到的錯誤：$m" -ForegroundColor Red; Write-Host $_.ScriptStackTrace }
    exit 1
}
