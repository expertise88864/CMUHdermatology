@echo off
REM ASCII-only wrapper. Self-elevates via UAC.
REM
REM Why admin required:
REM   Windows UIPI blocks non-admin processes from sending WM_COMMAND to
REM   admin process windows. The hospital app runs as admin (TFopdmain).
REM   This test script must also run as admin to poke it.

net session >nul 2>nul
if not errorlevel 1 goto :elevated

powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b 0

:elevated
cd /d "%~dp0.."

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] python.exe not found in PATH.
    pause
    exit /b 1
)

chcp 65001 >nul
set PYTHONIOENCODING=utf-8

REM The tool lives in the app folder; its name is Chinese, so match it by an
REM ASCII wildcard (HIS*ID*.py) instead of spelling it in the batch source.
REM 2026-12-10: the tool moved into the maintenance-tools subfolder (one level down).
for /d %%D in ("*") do for %%F in ("%%~fD\HIS*ID*.py") do python "%%~fF"
echo.
echo Press any key to close...
pause >nul
exit /b %errorlevel%
