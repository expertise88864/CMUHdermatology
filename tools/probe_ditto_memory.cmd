@echo off
REM ASCII-only launcher: can the history grid be read straight from HIS memory?
REM Read-only: no clicks, no keys, no messages, nothing written to the HIS.
REM
REM Steps:
REM   1. In the HIS: open a phototherapy patient, DITTO -> the history list, leave it OPEN.
REM   2. Double-click this file.
REM   3. Compare the dates and card numbers with the HIS, then send Claude the
REM      result file named at the end (_ditto_memory_probe.txt).

chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "PROBE=%~dp0..\scripts\probe_ditto_memory.py"
if exist "%~dp0probe_ditto_memory.py" set "PROBE=%~dp0probe_ditto_memory.py"

where python >nul 2>nul
if not errorlevel 1 (
    set "PYEXE=python"
    goto :run
)
where py >nul 2>nul
if not errorlevel 1 (
    set "PYEXE=py -3"
    goto :run
)
echo [ERROR] Python not found on PATH.
echo.
pause
exit /b 1

:run
%PYEXE% "%PROBE%"
echo.
echo Press any key to close...
pause >nul
exit /b 0
