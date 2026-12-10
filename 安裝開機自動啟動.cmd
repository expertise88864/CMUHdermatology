@echo off
REM ============================================================================
REM ASCII-only wrapper. Calls the .ps1 of the same base name (handles Unicode).
REM Self-elevates via UAC because schtasks /Create /RL HIGHEST needs admin.
REM
REM 用途：勾選哪些程式要在登入時自動啟動（主程式 / 打卡 / 會診查詢）
REM 每個被勾選的程式 → 建立 schtasks ONLOGON + Highest 排程（不跳 UAC）
REM 沒勾的程式 → 移除對應排程（之前如有勾過）
REM ============================================================================

net session >nul 2>nul
if not errorlevel 1 goto :elevated

powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b 0

:elevated
chcp 65001 >nul
REM The .ps1 lives in the maintenance-tools subfolder since 2026-12-10. Its name is
REM Chinese, so PowerShell builds that exact path from code points (this wrapper stays
REM ASCII-only); only that folder or, for the old layout, this folder is used. Paths
REM are passed as environment variables (data, not source).
set "CMUH_APP=%~dp0"
set "CMUH_SCRIPT=%~n0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[string]::new([char[]](0x7DAD,0x8B77,0x5DE5,0x5177)); $p=Join-Path (Join-Path $env:CMUH_APP $t) ($env:CMUH_SCRIPT+'.ps1'); if(-not(Test-Path -LiteralPath $p)){$p=Join-Path $env:CMUH_APP ($env:CMUH_SCRIPT+'.ps1')}; if(-not(Test-Path -LiteralPath $p)){Write-Host ('[ERROR] '+$env:CMUH_SCRIPT+'.ps1 not found. Restart any CMUH program to auto-update, then run this again.'); exit 1}; & $p; exit $LASTEXITCODE"
set "RC=%errorlevel%"
echo.
echo Press any key to close...
pause >nul
exit /b %RC%
