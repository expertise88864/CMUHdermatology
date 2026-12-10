@echo off
REM ASCII-only wrapper for 移除開機自動啟動.ps1
REM 移除所有 3 個程式的自動啟動排程（主程式 / 打卡 / 會診查詢）。

net session >nul 2>nul
if not errorlevel 1 goto :elevated

powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b 0

:elevated
chcp 65001 >nul
REM The .ps1 lives in a subfolder (maintenance tools) since 2026-12-10; the
REM folder name is Chinese, so find it by the script's own base name instead
REM of typing it (this wrapper stays ASCII-only). Old layout: same folder.
set "PS1="
if exist "%~dpn0.ps1" set "PS1=%~dpn0.ps1"
for /d %%D in ("%~dp0*") do if exist "%%~fD\%~n0.ps1" set "PS1=%%~fD\%~n0.ps1"
if not defined PS1 (
    echo [ERROR] %~n0.ps1 not found. Restart any CMUH program to auto-update, then run this again.
    set "RC=1"
    goto :done
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
set "RC=%errorlevel%"
:done
echo.
echo Press any key to close...
pause >nul
exit /b %RC%
