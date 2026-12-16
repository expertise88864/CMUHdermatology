@echo off
REM =============================================================================
REM Python and packages only, for the program folder this file is in.
REM Use it when a program says packages are missing. First-time setup is the other
REM .bat (it also places the program files and desktop shortcuts).
REM
REM The work is done by scripts\setup_windows.ps1 (Chinese messages, UTF-8 BOM).
REM This wrapper must stay pure ASCII: cmd.exe under cp950 mis-parses other text.
REM Paths are handed over as environment variables (data, not source).
REM =============================================================================
setlocal
set "CMUH_APP_DIR=%~dp0"
set "CMUH_SETUP=%~dp0scripts\setup_windows.ps1"
if exist "%CMUH_SETUP%" goto :run
echo [ERROR] scripts\setup_windows.ps1 is missing. Extract the WHOLE ZIP first,
echo         or run the first-time setup .bat in this folder.
set "RC=1"
goto :done

:run
powershell -NoProfile -ExecutionPolicy Bypass -File "%CMUH_SETUP%" -Mode Python
set "RC=%errorlevel%"

:done
echo.
echo Press any key to close...
pause >nul
exit /b %RC%
