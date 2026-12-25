@echo off
REM =============================================================================
REM First-time setup. Double-click this once on a new PC; run it again to repair.
REM No admin rights needed. Works in three situations:
REM   - inside a complete program folder (GitHub ZIP or copied folder): used as is
REM   - that folder is in Downloads or a temp folder: copied to a permanent place
REM   - only this file was downloaded: the program is downloaded first
REM settings\ is never deleted or overwritten.
REM
REM The work is done by scripts\setup_windows.ps1 (Chinese messages, UTF-8 BOM). It opens
REM a setup window; if that is not possible it installs right here in this console.
REM This wrapper must stay pure ASCII: cmd.exe under cp950 mis-parses other text.
REM Paths are handed over as environment variables (data, not source).
REM =============================================================================
setlocal
set "CMUH_APP_DIR=%~dp0"
set "CMUH_SETUP=%~dp0scripts\setup_windows.ps1"
if exist "%CMUH_SETUP%" goto :run

REM Only this .bat is here (or it was opened inside the ZIP): fetch the setup script.
set "CMUH_SETUP=%TEMP%\cmuh_setup_windows.ps1"
echo Downloading the setup script from GitHub ...
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/expertise88864/CMUHdermatology/main/scripts/setup_windows.ps1' -OutFile $env:CMUH_SETUP"
if not errorlevel 1 goto :run
echo.
echo [ERROR] Cannot download from GitHub. Check the network or the hospital firewall.
echo         Or extract the WHOLE ZIP first, then run this file in the extracted folder.
echo.
echo Press any key to close...
pause >nul
exit /b 1

:run
echo Opening the setup window ...
REM One line on purpose: a repair may replace this very file while it runs, and cmd
REM reads a batch file line by line.
powershell -NoProfile -ExecutionPolicy Bypass -File "%CMUH_SETUP%" -Mode Open & if errorlevel 1 (echo. & echo Press any key to close... & pause >nul & exit /b 1) else exit /b 0
