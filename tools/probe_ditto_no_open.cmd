@echo off
REM ASCII-only launcher: is the visit history in HIS memory BEFORE the list is opened?
REM Read-only: no clicks, no keys, no messages, nothing written to the HIS.
REM
REM Double-click this file and follow the steps on the screen (about one minute).
REM Then send Claude the result file named at the end (_ditto_memory_probe.txt).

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
%PYEXE% "%PROBE%" --no-open
echo.
echo Press any key to close...
pause >nul
exit /b 0
