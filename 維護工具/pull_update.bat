@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
REM =============================================================================
REM pull_update.bat — 手動拉取最新版（給其他電腦使用）
REM
REM 為何不用普通 git pull：執行中的程式有「線上自動更新」，會把追蹤檔(src/*.py…)
REM 內容覆寫成新版、但 git HEAD 仍停在舊 commit → git 把這些新內容當成「本地未提交
REM 的修改」→ git pull(merge)被擋「local changes would be overwritten」→ 永遠拉不
REM 下來。故改為「強制對齊遠端、放棄本地改動」(= 既定慣例)。
REM settings\ 等被 .gitignore 的檔不受影響，帳密保留。
REM =============================================================================
cd /d "%~dp0"
REM 2026-12-10 起這支在「維護工具」子資料夾:程式資料夾是上一層(舊版放在一起)
if not exist "*.pyw" if exist "..\*.pyw" cd ..

set GITHUB_OWNER=expertise88864
set GITHUB_REPO=CMUHdermatology
set GITHUB_BRANCH=main

echo === 手動拉取最新版 ===
echo 建議先「完全關閉皮膚科程式」再更新，避免和自動更新搶寫檔案。
echo.

if not exist ".git" goto zipmode

REM ---------- git 模式：強制同步遠端 ----------
where git >nul 2>nul || ( echo [錯誤] 找不到 git & pause & exit /b 1 )
echo 從 GitHub 取得最新版...
git fetch origin %GITHUB_BRANCH%
if errorlevel 1 goto neterr
git reset --hard origin/%GITHUB_BRANCH%
if errorlevel 1 goto reseterr
REM reset --hard 已把檔案對齊最新；checkout -B 只是把分支切回 main(非必要)。
REM 失敗不算更新失敗(內容已最新),但要明講、不可悄悄當成功。
git checkout -B %GITHUB_BRANCH% origin/%GITHUB_BRANCH%
if errorlevel 1 echo [提醒] 檔案已是最新，但切回 %GITHUB_BRANCH% 分支失敗(不影響使用，下次更新仍會強制對齊)。
for /f "delims=" %%v in ('git rev-parse --short HEAD') do echo 已同步到遠端 commit %%v
goto done

:zipmode
REM 2026-12-16: 交給安裝腳本:下載、逐檔核對、疊上去;任何一步失敗都保留原本的版本。
REM 寫成同一行:這支自己也會被換成新版,cmd 是一行一行讀的。
set "CMUH_APP_DIR=%CD%"
set "CMUH_SETUP=%CD%\scripts\setup_windows.ps1"
if not exist "%CMUH_SETUP%" (
    echo [錯誤] 找不到 scripts\setup_windows.ps1。請改點程式資料夾的「第一次執行先點我.bat」。
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%CMUH_SETUP%" -Mode Update & if errorlevel 1 (pause & exit /b 1) else (pause & exit /b 0)

:neterr
echo.
echo [錯誤] 連不到 GitHub。多半是網路或醫院防火牆擋了 github.com。
echo        先用瀏覽器確認這台能開：https://github.com/%GITHUB_OWNER%/%GITHUB_REPO%
pause
exit /b 1

:reseterr
echo.
echo [錯誤] 強制同步失敗。請先「完全關閉皮膚科程式」（含背景打卡/常駐）再重跑本檔。
pause
exit /b 1

:done
REM 只有 git 同步成功才會到這裡。新檔在 src\;current.txt 還指著先前的版本目錄的話,剛拉下來的不會生效
if exist current.txt move /y current.txt current.txt.old >nul
if exist current.txt (
    echo [錯誤] current.txt 正被使用,新版還沒生效。請完全關閉皮膚科程式再重跑本檔。
    pause
    exit /b 1
)
echo.
echo ============================================================
echo   拉取完成！下次啟動程式即會使用新版
echo ============================================================
pause
endlocal
