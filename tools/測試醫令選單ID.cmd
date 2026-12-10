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
REM 2026-12-10: the tool moved into the maintenance-tools subfolder; Python builds
REM that exact path from code points (no wildcard search across folders).
set "CMUH_FIX_APP=%CD%"
python -c "import os,runpy,sys;a=os.environ['CMUH_FIX_APP'];n='HIS\u71b1\u9375ID\u4fee\u6b63\u5de5\u5177.py';c=[os.path.join(a,'\u7dad\u8b77\u5de5\u5177',n),os.path.join(a,n)];t=next((p for p in c if os.path.isfile(p)),None);t or sys.exit('[ERROR] HIS hotkey ID fix tool not found. Restart any CMUH program to auto-update, then run this again.');sys.argv=[t];runpy.run_path(t,run_name='__main__')"
echo.
echo Press any key to close...
pause >nul
exit /b %errorlevel%
