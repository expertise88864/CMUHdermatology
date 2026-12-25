# Reads the public timetables of both hospitals once a month (collect.py, then collect_child.py).
#   powershell -ExecutionPolicy Bypass -File tools\doctor_directory\monthly.ps1 -Install   registers it: day 1, 18:00
#   ... -Remove   takes it away again;   without a switch it reads now.
# It only leaves pages\, pages_child\ and monthly.log beside this file. build.py turns them into the list.
param([switch]$Install, [switch]$Remove, [string]$Python = "")
$ErrorActionPreference = "Stop"
$name = "CMUH doctor list"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Python) { $Python = (Get-Command python).Source }
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Output "Removed: $name"
    exit 0
}
if ($Install) {
    $run = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\monthly.ps1`" -Python `"$Python`""
    schtasks.exe /Create /F /TN $name /SC MONTHLY /D 1 /ST 18:00 /TR "powershell.exe -NoProfile" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "The task could not be created." }
    # schtasks cannot say "run later when the PC was off", and limits the length of the command
    Set-ScheduledTask -TaskName $name -Action (New-ScheduledTaskAction -Execute "powershell.exe" -Argument $run) `
        -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)) | Out-Null
    Write-Output "Next run: $((Get-ScheduledTaskInfo -TaskName $name).NextRunTime)"
    exit 0
}
$log = Join-Path $here "monthly.log"
$env:PYTHONUTF8 = "1"
$failed = 0
"start $(Get-Date -Format s)" | Out-File $log -Encoding utf8
foreach ($script in "collect.py", "collect_child.py") {
    $run = Start-Process -FilePath $Python -ArgumentList "`"$here\$script`"" -WorkingDirectory $here -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
    Get-Content "$log.out", "$log.err" -Encoding utf8 | Out-File $log -Append -Encoding utf8
    Remove-Item "$log.out", "$log.err"
    if ($run.ExitCode -ne 0) { $failed = 1 }
}
"done $failed $(Get-Date -Format s)" | Out-File $log -Append -Encoding utf8
exit $failed
