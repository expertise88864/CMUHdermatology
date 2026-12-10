@echo off
REM ASCII-only wrapper for 移除開機自動啟動.ps1
REM 移除所有 3 個程式的自動啟動排程（主程式 / 打卡 / 會診查詢）。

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
