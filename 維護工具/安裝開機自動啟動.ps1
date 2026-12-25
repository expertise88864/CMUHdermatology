# -*- coding: utf-8 -*-
# 安裝開機自動啟動 — 三個程式可勾選哪些要在登入時自動啟動。
# 必須存成 UTF-8 with BOM。
#   -Enable main,clock,consult  不開視窗，直接啟用這幾個，其他的不動（安裝視窗用；已經是系統管理員）
#   -User 網域\帳號            要替誰啟用（用別的系統管理員帳號同意時，不能變成那個人）
param([string]$Enable = '', [string]$User = '')

$ErrorActionPreference = 'Stop'
chcp 65001 > $null
$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$scriptDir = Split-Path -Parent $PSCommandPath
# 2026-12-10 起這支在「維護工具」子資料夾:程式資料夾(.pyw 所在)是上一層;舊版放在一起
if (-not (Get-ChildItem -LiteralPath $scriptDir -Filter '*.pyw' -ErrorAction SilentlyContinue)) {
    $scriptDir = Split-Path -Parent $scriptDir
}
if (-not $User) { $User = "$env:USERDOMAIN\$env:USERNAME" }
$wanted = @($Enable -split ',' | Where-Object { $_ })

# === 三個目標程式定義 ===
# defaultChecked：主程式預設勾選（每台電腦都要）；打卡、會診查詢預設不勾
# （只需要在一台電腦執行）
$programs = @(
    [pscustomobject]@{
        Key='main';     TaskName='CMUH皮膚科主程式自動啟動';
        Pyw='中國醫皮膚科主程式.pyw';
        Display='中國醫皮膚科主程式';
        Hint='掛號監控／熱鍵自動化（每台電腦都建議勾）';
        DefaultChecked=$true },
    [pscustomobject]@{
        Key='clock';    TaskName='CMUH皮膚科打卡自動啟動';
        Pyw='中國醫皮膚科打卡程式.pyw';
        Display='中國醫皮膚科打卡程式';
        Hint='排班自動打卡（只需要一台電腦執行）';
        DefaultChecked=$false },
    [pscustomobject]@{
        Key='consult';  TaskName='CMUH皮膚科會診查詢自動啟動';
        Pyw='中國醫皮膚科會診查詢程式.pyw';
        Display='中國醫皮膚科會診查詢程式';
        Hint='每日 12:30 / 17:00 擷取會診單寄信（只需要一台電腦執行）';
        DefaultChecked=$false },
    [pscustomobject]@{
        Key='watchdog'; TaskName='CMUH皮膚科守護程式_每2分鐘';
        Pyw='中國醫皮膚科守護程式.pyw';
        Display='中國醫皮膚科守護程式 (外層備援) — 建議不勾';
        Hint='主程式內已有 thread 自動重啟卡死的 consult/打卡 (內層 B)；此為外層備援，目前測試中、建議先別勾';
        DefaultChecked=$false;
        Periodic=$true;
        ScriptRelPath='src\watchdog_runner.py';
        ScriptArgs='--once' }
)

# === 檢查 .pyw 存在 ===
foreach ($p in $programs) {
    $pywPath = Join-Path $scriptDir $p.Pyw
    if (-not (Test-Path -LiteralPath $pywPath)) {
        if ($wanted) { exit 1 }
        [System.Windows.Forms.MessageBox]::Show(
            "找不到主程式檔案：`n$pywPath`n`n請確認程式資料夾完整（.pyw 在程式資料夾，這支 .ps1 在程式資料夾或它的「維護工具」子資料夾）。",
            '錯誤', 'OK', 'Error') | Out-Null
        exit 1
    }
    $p | Add-Member -NotePropertyName PywPath -NotePropertyValue $pywPath
}

# === 找 pythonw.exe ===
# 先用安裝時記下的那一套(套件裝在那裡;settings\python_path.txt 由 scripts\setup_windows.ps1 寫),
# 再找 PATH(不要 Microsoft Store 的捷徑),最後才是舊的 python_embed
$pythonw = $null
$savedPython = Join-Path $scriptDir 'settings\python_path.txt'
if (Test-Path -LiteralPath $savedPython) {
    $exe = (Get-Content -LiteralPath $savedPython -Raw -Encoding UTF8).Trim()
    if ($exe) {
        $candidate = Join-Path (Split-Path -Parent $exe) 'pythonw.exe'
        if (Test-Path -LiteralPath $candidate) { $pythonw = $candidate }
    }
}
if (-not $pythonw) {
    $pythonw = @(Get-Command pythonw.exe -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source } |
        Where-Object { $_ -notmatch '\\Microsoft\\WindowsApps\\' })[0]
}
if (-not $pythonw) {
    $embed = Join-Path $scriptDir 'python_embed\pythonw.exe'
    if (Test-Path $embed) { $pythonw = $embed }
}
if (-not $pythonw) {
    if ($wanted) { exit 1 }
    [System.Windows.Forms.MessageBox]::Show(
        "找不到 pythonw.exe`n`n請先執行程式資料夾的 第一次執行先點我.bat。",
        '錯誤', 'OK', 'Error') | Out-Null
    exit 1
}

# === 偵測現有排程，prefill 勾選狀態 ===
# 若某個排程已存在，預設勾選那一格；不存在則按 DefaultChecked
foreach ($p in $programs) {
    $existing = Get-ScheduledTask -TaskName $p.TaskName -ErrorAction SilentlyContinue
    $checked = if ($existing) { $true } else { $p.DefaultChecked }
    $p | Add-Member -NotePropertyName ExistingTask -NotePropertyValue ([bool]$existing)
    $p | Add-Member -NotePropertyName InitialChecked -NotePropertyValue ([bool]$checked)
}

if (-not $wanted) {
# === 建立 GUI ===
# 注意：之前 Size=560x420 在某些 DPI / Chinese font 下會把按鈕擠出可視範圍
# （bug 報告：2026-05-18 1280x1024 + admin cmd 視窗下，套用設定按鈕看不到）。
# 改用 AutoSize=false 但給足空間（580x560）+ 按鈕 anchor bottom-right，
# 並用 Padding 而不是手算 y 座標。
$form = New-Object System.Windows.Forms.Form
$form.Text = '中國醫皮膚科 — 開機自動啟動設定'
$form.ClientSize = New-Object System.Drawing.Size(740, 620)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)

$lblHeader = New-Object System.Windows.Forms.Label
$lblHeader.Text = "勾選要在此使用者登入時【自動啟動】的程式：`n（會以 admin 身份啟動，不跳 UAC）"
$lblHeader.Location = New-Object System.Drawing.Point(15, 12)
$lblHeader.Size = New-Object System.Drawing.Size(680, 40)
$lblHeader.ForeColor = [System.Drawing.Color]::DarkSlateGray
$form.Controls.Add($lblHeader)

$lblPython = New-Object System.Windows.Forms.Label
$lblPython.Text = "pythonw：$pythonw"
$lblPython.Location = New-Object System.Drawing.Point(15, 55)
$lblPython.Size = New-Object System.Drawing.Size(700, 18)
$lblPython.ForeColor = [System.Drawing.Color]::Gray
$lblPython.Font = New-Object System.Drawing.Font('Consolas', 8)
$form.Controls.Add($lblPython)

$lblUser = New-Object System.Windows.Forms.Label
$lblUser.Text = "使用者：$user"
$lblUser.Location = New-Object System.Drawing.Point(15, 73)
$lblUser.Size = New-Object System.Drawing.Size(700, 18)
$lblUser.ForeColor = [System.Drawing.Color]::Gray
$lblUser.Font = New-Object System.Drawing.Font('Consolas', 8)
$form.Controls.Add($lblUser)

# 勾選框
$checkboxes = @{}
$y = 100
foreach ($p in $programs) {
    $cb = New-Object System.Windows.Forms.CheckBox
    $cb.Text = $p.Display + $(if ($p.ExistingTask) { '  (目前已設定)' } else { '' })
    $cb.Location = New-Object System.Drawing.Point(25, $y)
    $cb.Size = New-Object System.Drawing.Size(680, 22)
    $cb.Checked = $p.InitialChecked
    $cb.Font = New-Object System.Drawing.Font('Segoe UI', 10, [System.Drawing.FontStyle]::Bold)
    $form.Controls.Add($cb)
    $checkboxes[$p.Key] = $cb

    $hint = New-Object System.Windows.Forms.Label
    $hint.Text = "    $($p.Hint)"
    $hint.Location = New-Object System.Drawing.Point(45, ($y + 22))
    $hint.Size = New-Object System.Drawing.Size(670, 18)
    $hint.ForeColor = [System.Drawing.Color]::DimGray
    $hint.Font = New-Object System.Drawing.Font('Microsoft JhengHei UI', 9)
    $form.Controls.Add($hint)

    $y += 60
}

# 說明區
$lblNote = New-Object System.Windows.Forms.Label
$lblNote.Text = (
    "備註：" +
    "`n  • 勾選 → 建立排程（登入時自動以 admin 啟動，不跳 UAC）" +
    "`n  • 取消勾選 → 移除排程（不再自動啟動）" +
    "`n  • 大部分電腦只需要勾【主程式】；打卡/會診查詢全皮膚科只需一台電腦執行")
$lblNote.Location = New-Object System.Drawing.Point(15, ($y + 5))
$lblNote.Size = New-Object System.Drawing.Size(700, 90)
$lblNote.ForeColor = [System.Drawing.Color]::DarkSlateGray
$form.Controls.Add($lblNote)

# OK / Cancel 按鈕（anchor 到右下角，無論 form 多高都看得到）
$formH = $form.ClientSize.Height
$formW = $form.ClientSize.Width

$btnOk = New-Object System.Windows.Forms.Button
$btnOk.Text = '套用設定'
$btnOk.Location = New-Object System.Drawing.Point(($formW - 230), ($formH - 50))
$btnOk.Size = New-Object System.Drawing.Size(105, 36)
$btnOk.Anchor = [System.Windows.Forms.AnchorStyles]::Bottom -bor [System.Windows.Forms.AnchorStyles]::Right
$btnOk.DialogResult = [System.Windows.Forms.DialogResult]::OK
$btnOk.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnOk.ForeColor = [System.Drawing.Color]::White
$btnOk.FlatStyle = 'Flat'
$form.Controls.Add($btnOk)
$form.AcceptButton = $btnOk

$btnCancel = New-Object System.Windows.Forms.Button
$btnCancel.Text = '取消'
$btnCancel.Location = New-Object System.Drawing.Point(($formW - 120), ($formH - 50))
$btnCancel.Size = New-Object System.Drawing.Size(105, 36)
$btnCancel.Anchor = [System.Windows.Forms.AnchorStyles]::Bottom -bor [System.Windows.Forms.AnchorStyles]::Right
$btnCancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
$form.Controls.Add($btnCancel)
$form.CancelButton = $btnCancel

$result = $form.ShowDialog()
if ($result -ne [System.Windows.Forms.DialogResult]::OK) {
    Write-Host '使用者取消，未做任何變更。' -ForegroundColor Yellow
    exit 0
}
}

# === 套用設定 ===
Write-Host ''
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host '  套用開機自動啟動設定' -ForegroundColor Cyan
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host ''

$summary = @()
foreach ($p in $programs) {
    if ($wanted -and $p.Key -notin $wanted) { continue }
    $shouldEnable = if ($wanted) { $true } else { $checkboxes[$p.Key].Checked }
    if ($shouldEnable) {
        try {
            # Periodic 程式 (watchdog 外層 C) 用 schtasks.exe /SC MINUTE 改最穩
            # （PS 5.1 的 New-ScheduledTaskTrigger -Once -At 回傳 trigger 物件的
            # .Repetition 是 $null，直接設 .Repetition.Interval 會炸 — 已實測過。
            # 而傳 -RepetitionInterval/-RepetitionDuration 給 cmdlet 在某些版本不
            # 會真的寫進註冊的 task。所以對 Periodic 走 schtasks.exe CLI；
            # ONLOGON 維持原本 PowerShell cmdlet 即可。）
            if ($p.PSObject.Properties.Name -contains 'Periodic' -and $p.Periodic) {
                # ★[2026-08-09 外審 P1-01] 排程也要走固定的 .pyw 啟動器★
                #   以前這裡用 ScriptRelPath 直接跑 src\watchdog_runner.py ——
                #   那條路【不經過 launcher】,所以 current.txt 切版之後,
                #   其他五支跑新版、watchdog 每兩分鐘永遠跑 <app>\src 的舊版,
                #   而且 CMUH_APP_DIR / CMUH_LAUNCHER 根本沒被設過。
                #   最後一道復原防線自己停在舊版,還沒有任何地方會說出來。
                $scriptFullPath = $pywPath
                $tr = '"' + $pythonw + '" "' + $scriptFullPath + '" ' + $p.ScriptArgs
                # 先清掉同名舊 task (允許 trigger 類型整個換新)
                $existing = Get-ScheduledTask -TaskName $p.TaskName -ErrorAction SilentlyContinue
                if ($existing) {
                    Unregister-ScheduledTask -TaskName $p.TaskName -Confirm:$false -ErrorAction SilentlyContinue
                }
                # schtasks /SC MINUTE /MO 2 = 每 2 分鐘
                # /RL HIGHEST = admin (繼承當前 admin token，不跳 UAC)
                # /RU = 跑在哪個帳號 (預設當前帳號；指定避免歧義)
                # /IT = 【必要】只在該使用者登入時跑，且跑在他的互動 session。
                #   沒有 /IT 的 task 會跑在 session 0（非互動）：watchdog 從那裡啟動的
                #   程式使用者看不到、Chrome 自動化沒有互動桌面，而且各程式的單例 mutex
                #   都是 Local\（per-session）擋不住跨 session 的第二份 → 打卡程式同時
                #   跑兩份、重複打卡。（watchdog_core.start_program 另有 session 0 的
                #   執行期兜底，給已經裝過舊排程的機器用。）
                # /F = 強制覆寫同名 task
                $schtasksOut = & schtasks.exe /Create /F `
                    /TN $p.TaskName `
                    /TR $tr `
                    /SC MINUTE /MO 2 `
                    /RL HIGHEST `
                    /IT `
                    /RU $user 2>&1
                if ($LASTEXITCODE -ne 0) {
                    throw "schtasks /Create 失敗 (exit=$LASTEXITCODE): $schtasksOut"
                }
                try {
                    $periodicTask = Get-ScheduledTask -TaskName $p.TaskName -ErrorAction Stop
                    $periodicSettings = New-ScheduledTaskSettingsSet `
                        -AllowStartIfOnBatteries `
                        -DontStopIfGoingOnBatteries `
                        -StartWhenAvailable `
                        -MultipleInstances IgnoreNew `
                        -ExecutionTimeLimit ([TimeSpan]::FromMinutes(5))
                    Set-ScheduledTask -InputObject $periodicTask -Settings $periodicSettings | Out-Null
                } catch {
                    Write-Host "    ⚠ 無法套用防重複設定：$_" -ForegroundColor Yellow
                }
                Write-Host "  ✓ 已啟用：$($p.Display)" -ForegroundColor Green
                Write-Host "    排程名稱：$($p.TaskName)  (每 2 分鐘觸發跑 --once)"
                $summary += [pscustomobject]@{Program=$p.Display; Action='啟用 (Periodic)'; Status='OK'}
            } else {
                # ONLOGON 常駐：保留原本 PowerShell cmdlet (這個情境穩定)
                $principal = New-ScheduledTaskPrincipal `
                    -UserId $user `
                    -LogonType Interactive `
                    -RunLevel Highest
                $action = New-ScheduledTaskAction `
                    -Execute $pythonw `
                    -Argument ('"' + $p.PywPath + '"') `
                    -WorkingDirectory $scriptDir
                $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
                $settings = New-ScheduledTaskSettingsSet `
                    -AllowStartIfOnBatteries `
                    -DontStopIfGoingOnBatteries `
                    -StartWhenAvailable `
                    -MultipleInstances IgnoreNew `
                    -ExecutionTimeLimit ([TimeSpan]::Zero)
                Register-ScheduledTask `
                    -TaskName $p.TaskName `
                    -Action $action `
                    -Trigger $trigger `
                    -Principal $principal `
                    -Settings $settings `
                    -Force | Out-Null
                Write-Host "  ✓ 已啟用：$($p.Display)" -ForegroundColor Green
                Write-Host "    排程名稱：$($p.TaskName)"
                $summary += [pscustomobject]@{Program=$p.Display; Action='啟用'; Status='OK'}
            }
        } catch {
            Write-Host "  ✗ 啟用失敗：$($p.Display) → $_" -ForegroundColor Red
            $summary += [pscustomobject]@{Program=$p.Display; Action='啟用'; Status="失敗 $_"}
        }
    } else {
        # 沒勾 → 如果排程存在則移除
        if ($p.ExistingTask) {
            try {
                Unregister-ScheduledTask -TaskName $p.TaskName -Confirm:$false
                Write-Host "  ✓ 已移除：$($p.Display)" -ForegroundColor Yellow
                Write-Host "    （原本有排程，現在不再自動啟動）"
                $summary += [pscustomobject]@{Program=$p.Display; Action='移除'; Status='OK'}
            } catch {
                Write-Host "  ✗ 移除失敗：$($p.Display) → $_" -ForegroundColor Red
                $summary += [pscustomobject]@{Program=$p.Display; Action='移除'; Status="失敗 $_"}
            }
        } else {
            Write-Host "  ─ 略過：$($p.Display)（沒勾且原本就沒設）" -ForegroundColor Gray
            $summary += [pscustomobject]@{Program=$p.Display; Action='未啟用'; Status='-'}
        }
    }
}

Write-Host ''
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host '驗證：' -ForegroundColor DarkGray
foreach ($p in $programs) {
    $t = Get-ScheduledTask -TaskName $p.TaskName -ErrorAction SilentlyContinue
    if ($t) {
        Write-Host ("  [{0}] {1}  RunLevel={2}  State={3}" -f $p.Display, $t.TaskName, $t.Principal.RunLevel, $t.State)
    } else {
        Write-Host "  [$($p.Display)] (未設定排程)" -ForegroundColor Gray
    }
}
Write-Host ''
Write-Host '完成！下次登入時，被勾選的程式會自動以 admin 啟動（不跳 UAC）。' -ForegroundColor Green
Write-Host '要修改：重跑這個安裝器。'
Write-Host '要全部移除：執行 移除開機自動啟動.cmd'
Write-Host '============================================================' -ForegroundColor Cyan
if (@($summary | Where-Object { $_.Status -like '失敗*' }).Count) { exit 1 }
exit 0
