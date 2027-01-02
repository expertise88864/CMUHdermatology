# 維護與交接手冊

適用於既有五支 Windows 程式。功能以目前程式及使用者定案為準；本手冊不授權操作真實 HIS、寄信、打卡或變更臨床規則。基準見 [風險清單](maintenance_risk_plan_2026-09-30.md)。

想改某個功能、不知道該看哪個檔案時，先看 [程式地圖](architecture_map.md)。

## 安全開發與候選發佈（2026-10-07）

本節是開發操作入口；下方日期章節保留歷史證據。每次接手重新 fetch、記錄完整 SHA、
版本及工作樹，不把本文中的歷史 SHA 當永遠有效的最新版。審查／交付完成狀態以
實際模型證據、精確 trailer／audit 與 exact-SHA CI 為準，本節不能替代批准。

### 建立開發環境

保留既有 Desktop 副本；新任務從最新 main 建立另一個完整副本，再切本批候選分支。
下例不複製 settings，也不修改全域 Git 設定；分支名稱須換成本批唯一名稱：

```powershell
$devClone = Join-Path $env:TEMP ('cmuh-dev-' + [guid]::NewGuid().ToString('N'))
git clone --branch main --single-branch https://github.com/expertise88864/CMUHdermatology.git $devClone
if ($LASTEXITCODE -ne 0) { throw '無法取得新的開發副本' }
Set-Location $devClone
git switch -c codex/your-development-batch
if ($LASTEXITCODE -ne 0) { throw '候選分支未建立' }
git config --local core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) { throw '專案 hook 未設定' }
git rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw '無法確認來源 SHA' }
git status --short
if ($LASTEXITCODE -ne 0) { throw '無法確認來源狀態' }
```

在完整、隔離的 Windows 開發 checkout 使用 Python 3.13（與正式 CI 對照）。
`tools/dev-env-setup.py` 無參數或 `check` 只讀取環境中繼資料、hook 與 CLI 是否存在，
不匯入應用程式、不安裝、不修改全域設定。`--auth` 才額外查詢登入狀態，只輸出判定，
不顯示帳戶、token 或供應商原始訊息。CLI 找到與模型額度可用是不同條件。
`not_checked`／`manual` 不能當已驗證；任何 failed 都是非零退出碼。

```powershell
python -X utf8 tools/dev-env-setup.py check
# 初次沒有 venv 預期非零；先查看缺口，再明確建立：
python -X utf8 tools/dev-env-setup.py apply --venv .venv
if ($LASTEXITCODE -ne 0) { throw '開發環境未完成；依列出的 failed 項目處理' }
$devPython = (Resolve-Path '.venv/Scripts/python.exe').Path
& $devPython -X utf8 tools/dev-env-setup.py check --auth
if ($LASTEXITCODE -ne 0) { throw '開發環境或登入狀態尚未確認' }
```

apply 沿用兩份 requirements 與既有 runtime constraints，開發工具另裝，僅寫入新建立的
`.venv` 或 `.venv-名稱`。現有環境只檢查，不原地修復；失敗保留未完成環境，
使用新的 `.venv-rebuild` 等名稱重建，再把 `$devPython` 指向該環境。這讓舊環境可繼續使用。
新目錄以互斥建立保留名稱；同名建立競爭會停止，不覆寫另一個程序的環境。
唯讀套件查詢明確停用 bytecode 寫入，不靠會被隔離模式忽略的環境變數。
不自動安裝全域 npm／pip、不改模型、effort、MCP、全域 CLAUDE.md 或帳戶設定。
缺少 CLI／登入或 hook 時按當前官方工具與既有 hook 安裝流程處理，不能繞過檢查。
不要用此工具搬遷院內正式環境；正式機器的狀態／設定搬遷另依下方整包回退與院內驗收程序。

測試沿用 `tests/` 的匿名 fixtures，自建暫存 settings／SQLite／時鐘與假 HIS；
不需要複製正式 settings，不開啟 `.pyw` 或直接執行五支來源入口作 smoke。

### 發佈工具契約

`scripts/push_helper.py` 的契約（根目錄的 `push.bat` 已於 2026-12-10 刪除）：

- 無參數／`--help`：顯示說明；不存取 Git、不生成版本。
- `check`：唯讀核對安全及同一 HEAD 的版本／manifest 雜湊；列出尚待候選驗證的暫存變更。它不是 lint、完整 CI 或 review。
- `publish`：必須指定提交訊息及精確來源範圍，才準備候選並推送 `codex/*`。
- 未知參數、錯字、裸提交訊息、缺漏或互斥參數直接拒絕；舊 `--sanity-only` 不支援。

publish 使用 HEAD 為基底，`--path` 可重複，每項是一般檔案的精確 repo 相對路徑，
不接受目錄、glob、忽略檔、符號連結、路徑越界或手動指定的版本／manifest。
預設 `--source index`，只取指定檔案已暫存的內容，包括部分暫存；
明確指定 `--source worktree` 才取指定檔案的完整現況，包含指定的新檔／刪除。
每個 `--path` 都須有精確對應的來源變更；拼錯、大小寫不符或未改動的指定檔案，
以及 index 模式尚未暫存的指定檔案，會在建立候選／紀錄前拒絕，不能因其他檔案有變更就忽略它。
`--committed` 則只使用 HEAD，不能和 `--path`／`--source` 混用。
HEAD 已有的提交都在候選祖先範圍內，也必須納入任務與 review 的核對。

候選在 repo 外的新本機副本生成版本、manifest、提交並驗證；原工作樹的檔案、index、
分支與本機 refs 保留，無關 staged／unstaged／untracked 不會加入候選。
候選套用選定內容後會再次核對 settings 與 `.gitignore`，來源通過不代表候選已通過。
來源 HEAD／分支／指定內容在驗證期間改變會停止推送。
套用 patch 保留選定內容的空白，並在生成前核對完整選定 index 的路徑、模式與 blob；
任何額外路徑或內容漂移都停止，不以各副本的函式標題或文字／binary 顯示差異判斷內容。
生成後暫存及推送前也以原來源 SHA 再核對完整 delta，只允許版本／manifest 的生成變更；
Git 換行正規化若改到未選定內容，同樣停止並保留候選。
來源的 fetch URL 與全部有效 push URL 都沿用，不忽略另設的停用／不同推送位置；
複製後重新核對有效 URL，若 Git URL 改寫使目的地不同即停止，保留候選供核對。
工具會保留候選與 `release.json`（階段、SHA、選定路徑及 patch 雜湊）；
失敗／中止不自動 reset 或清理原修改，依 failed_at 核對已完成的步驟。
不可因發生錯誤就盲目重跑 publish：若已建立候選 commit，先在保留副本修正／重新驗證，
沿用下方分步交付規則；若推送回應不明，先核對遠端 exact SHA。

```powershell
& $devPython -X utf8 scripts/push_helper.py check
if ($LASTEXITCODE -ne 0) { throw 'HEAD metadata 或安全檢查失敗；先確認基底' }
# 暫存的 runtime 修改此時不用手動 sync_manifest；只在候選生成後核對 index 雜湊。
# 先完成相關回歸、快速檢查與完整 review，message.txt 含實際 review trailers。
# 下例只發佈明確暫存的 helper 與相關測試，檔案清單須換成本批實際範圍。
$releaseDir = Join-Path $env:TEMP ('cmuh-release-' + [guid]::NewGuid().ToString('N'))
& $devPython -X utf8 scripts/push_helper.py publish --path scripts/push_helper.py --path tests/test_push_cli_contract_2026_10_07.py --message-file message.txt --output $releaseDir
if ($LASTEXITCODE -ne 0) { throw '候選未完成；查看保留副本與 release.json' }
$candidateReceipt = Get-Content -LiteralPath (Join-Path $releaseDir 'release.json') -Raw | ConvertFrom-Json
$candidateSha = $candidateReceipt.sha
Set-Location (Join-Path $releaseDir 'candidate')
& $devPython tools/delivery/_delivery.py verify $candidateSha --phase candidate --wait 2700
if ($LASTEXITCODE -ne 0) { throw '候選 CI 未通過；停止正式發佈' }
# 後續依本手冊「發佈與補審」：重新 fetch、核對祖先與乾淨狀態、同 SHA 快轉 main。
```

原來源分支仍指向原 HEAD；從保留候選副本完成本次交付，下一批用最新已驗證 main 建立
新的工作副本，勿 force push 舊來源分支蓋掉遠端候選。候選推送成功不代表 main 已交付。
副本保留 hook、版本／manifest／index／來源指紋及 final-SHA 守門，仍須正式 CI 與匿名 smoke。
本輪只修改開發工具與文件，未修改 runtime／manifest 涵蓋檔案時可保留程式版本，記錄理由。
manifest 子程序明確使用 UTF-8 輸出，避免英文 Windows 的 cp1252 在印中文時中斷生成。
這項設定只套用該子程序，不改父程序、全域環境或 CI pytest 子程序的既有 Python 模式。

相關回歸：

```powershell
& $devPython -m pytest -q -p no:cacheprovider tests/test_push_cli_contract_2026_10_07.py tests/test_dev_setup_contract_2026_10_07.py tests/test_push_policy_2026_09_06.py tests/test_push_helper_antirevert.py tests/test_push_gate_failclosed_2026_07_31.py tests/test_delivery_review_2026_09_05.py
if ($LASTEXITCODE -ne 0) { throw '開發工具回歸失敗' }
```

回退開發工具需一起核對 helper、BAT／CMD、測試與交接說明，以新提交走相同候選／正式流程；
不能把舊版危險的參數用法當作新的操作入口。院內實機驗收仍未由這組匿名測試證明。

## R 年度週末與排班年度週期（2026-10-19）

使用者定案；程式在 `roster/cycle.py`、`roster/weekend_share.py`、`rules.WeekendRangeRule`、
`solve_rvs._refine_weekend_share`。

- **週期**：8 月～隔年 7 月。每年 8 月起 R/VS 點數帳本、週六切片次數、VS 週末計數、
  R 年度週末全部重新計算；上月最後週末銜接、月初連值、色塊連週等銜接規則照常跨月。
  帳本檔不改寫，「本週期餘額／次數」＝累計 − 週期之外的分錄 − 被修剪掉的舊分錄（`trimmed`，新版修剪時記總和）；直接改 ledger.json/biopsy.json 的修正保留。舊版修剪過又無 `trimmed` 記錄的檔，求解時會明講並停下（確認後在檔內加 `"trimmed": {}`）。
- **每人每月 1–2 個週末**（硬規則）：一個週末塊算 1 次、以週六所在月份計（10/31 六算 10 月），
  連假塊也只算 1 次；年度假日表勾「不計入年度週末」（春節）的週末塊不算；整月沒有可值
  週末的人不套用「至少 1 個」。
- **不自動放寬**：9–11 班、每月 1–2 個週末、色塊連週排不出來時，求解器找出最少要放寬的
  組合，跳窗由使用者按確認才重排（`need_confirm_relax`；只有色塊時沿用 `need_confirm_color`）。
- **年度週末比例**：預設 R1:R2:R3＝3.6:3.3:3.1（設定頁可改）。嚴格版第二段：第一段目標值
  固定為上限，只在一樣好的排法之間挑累計次數最接近目標者；不犧牲任何既有規則或點數。
  人數變動時按當時名單重新分配。歷史次數直接從程式存的 `months/*.json` 實際班表計算。
- 驗證：`tests/test_roster_weekend_year_2026_10_19.py`；跨週期帳本見
  `tests/test_roster_premonth_ledger_2026_08_20.py::TestTheYearlyCycleResetsTheLedger`。

## 首次安裝（使用者 2026-12-16 要求重寫）

- 兩支 `.bat` 只寫 ASCII、只負責呼叫 `scripts/setup_windows.ps1`（UTF-8 with BOM，PowerShell 5.1 才讀得懂中文）；
  `-Mode Full`＝第一次執行，`-Mode Python`＝只裝 Python 與套件。腳本不在旁邊時，第一次執行那支會從 GitHub 抓。
- 第一次執行用 `-Mode Open` 開安裝視窗（`-Mode Window`，隱藏的 PowerShell）；30 秒沒看到視窗或中途壞掉，就在原本的黑色視窗裡裝完。視窗自己不裝東西：它執行 `-Mode Full -Unattended`，讀輸出裡的 `@app`、`@ready` 和步驟文字更新畫面。
- 視窗勾選的開機自動啟動，在按「開啟主程式」時才呼叫 `安裝開機自動啟動.ps1 -Enable main,clock,consult -User 網域\帳號`（只問一次權限）；拒絕也能開啟程式。
- 順序：程式檔 → Python → 必要套件（驗證匯入，含 tkinter）→ 捷徑（此時已可使用）→ 大型延後套件（失敗不影響其他功能）。
- 程式檔：資料夾完整就地使用；在「下載」或暫存區且沒用過的，複製到 `%USERPROFILE%\CMUHdermatology`；不完整才下載。
  來源與放好後的檔都照 manifest 的 SHA256 逐檔核對；就地使用時有檔案缺少、不同，或已自動更新過，就重新下載一份放上去
  （git 工作副本不動；有檔案不同或正在用 `versions/` 的版本時停下，請使用者用 `pull_update.bat`）。一律疊上去，不清空資料夾，不碰 `settings/`、`versions/`、`logs/`；
  核對都過了才把 `current.txt`、`.updater_commit.journal` 改名為 `.old`，中途失敗時原本的版本照樣能開。
- `pull_update.bat` 沒有 `.git` 時改呼叫同一支腳本的 `-Mode Update`。
- pip 一律經 `scripts/locked_pip.py`，和程式共用 `settings/.deps_repair.lock`（使用者會在裝大型套件時打開排班程式）。
- Python：64 位元 3.11–3.13、有 tkinter、旁邊有 `pythonw.exe` 才用；沒有就裝官方完整版到使用者目錄
  （不再用沒有 tkinter 的精簡版）。安裝檔以寫死的 SHA256 把關，換版本時 `$PyVersion` 與 `$PySha256` 一起改。
  選定的那一套記在 `settings/python_path.txt`，開機自動啟動也用它。
- GitHub 的 ZIP 用 `.gitattributes` 的 `export-ignore` 排除開發檔與遊戲圖，約 3 MB；manifest 列的檔必須都在（有測試）。
- 測試：`tests/test_bootstrap_scripts.py`。2026-12-16 在暫存資料夾用虛擬 Python 從 ZIP 跑完整流程成功；
  「電腦上完全沒有 Python」時執行官方安裝檔那一步尚未在乾淨電腦上驗收。

## 主資料夾整理（使用者 2026-12-10）

使用者定案：主資料夾只留要點的程式，其餘搬進子資料夾或刪掉。

- 主資料夾：五支 `.pyw`、`第一次執行先點我.bat`、`安裝Python.bat`、`安裝開機自動啟動.cmd`、`移除開機自動啟動.cmd`、
  `修正HIS熱鍵ID.cmd`；另有線上更新與啟動器一定要在根目錄找的 `manifest.json`、`version_pointer.py`、`current.txt`、
  `requirements*.txt`（舊版診間電腦從 GitHub 根目錄抓 manifest，啟動器用固定路徑讀 resolver，不能搬）。
- `維護工具/`：清理重複打卡、清除所有皮膚科排程、診斷打卡重複執行（`.cmd`＋`.ps1`）、開機自動啟動的兩支 `.ps1`、
  `HIS熱鍵ID修正工具.py`＋使用說明、`pull_update.bat`。`sync_manifest.py` 的 extras 改成新路徑。
  根目錄三支 `.cmd` 維持「只寫 ASCII」，而且只用**確切路徑**（外審：不可以掃子資料夾、拿別處的同名檔去提權執行）：
  開機自動啟動兩支交給 PowerShell 用字碼組出「維護工具\<同名>.ps1」，沒有才用同一層（舊配置）；
  `修正HIS熱鍵ID.cmd` 交給 Python（`-c`，字碼組路徑、`runpy` 執行）跑「維護工具\HIS熱鍵ID修正工具.py」，
  沒有才用同一層。路徑都經環境變數（`CMUH_APP`、`CMUH_FIX_APP`）傳入，是資料不是原始碼。搬走的腳本自己判斷程式資料夾：
  `安裝開機自動啟動.ps1` 同一層沒有 `.pyw` 就用上一層；熱鍵工具同一層沒有 `src/` 就用上一層；`pull_update.bat`
  同一層沒有 `.pyw` 就 `cd ..`。
- `logs/`：`paths.get_logs_dir()`／`get_log_path()`；主程式、排班的 `automation_ui.log`、`app.log`，
  以及啟動器（`_log_file`，五支逐字相同、在測試擷取的區塊內）、`version_pointer.py`、`bootstrap_recovery` 寫的
  `startup_crash.log`、`version_pointer.log`、`update_recovery.log`。建不起 `logs/` 時退回根目錄。
  啟動失敗的對話框顯示實際寫入的路徑（`crash_log`），不寫死 `logs\`。
  守護程式設定 schema 8：主程式的 `log_path` 改 `logs/automation_ui.log`（主程式的 log 新鮮度檢查本來就是 0）。
- 診間電腦的舊檔：線上更新不會刪檔。`cmuh_common/root_tidy.py` 在主程式背景清理（`cache_cleanup`，持有更新寫入鎖、
  沒有未完成交易）時：根目錄的舊工具檔只有在「維護工具」已有新的一份、且內容（CRLF 統一成 LF）等於 git 歷史裡
  某一版（`RETIRED` 雜湊表）才刪；被改過的保留。根目錄的舊 log 搬進 `logs/`（同名已存在就改名 `.root-old`，
  正被寫入搬不動就下次再試）。之後再搬檔要把舊路徑的歷史雜湊加進 `RETIRED`。

### 第二部分：開發用的檔（使用者 2026-12-10 選「能搬的都搬」）

- `tools/delivery/`：`_delivery.py`、`_delivery_policy.json`、`_test_delivery.py`。`ROOT` 改成 repo 根目錄
  （`parents[2]`）；讀 base／main 的政策用 `policy_at()`：先找新位置，沒有就讀舊的根目錄位置（搬家那一次 main 還是舊位置）。
  pre-push hook 執行 `tools/delivery/_delivery.py`；自我測試 `python -m unittest discover -s tools/delivery -t tools/delivery -p _test_delivery.py`
  （`delivery.yml` 用 `working-directory: tools/delivery`）。
- `tools/ci/`：`coverage_floors.json`、`skip_expectations.json`、`type_debt_baseline.json`（`scripts/check_coverage.py`、
  `check_skips.py`、`type_debt.py` 讀這裡）。CI 步驟名稱跟著改，`_delivery_policy.json` 的必要步驟同步。
- `pyproject.toml`：`ruff.toml` 與 `pyrightconfig.json` 合併成 `[tool.ruff]`、`[tool.pyright]`（內容逐項相同）；
  `type_debt.py` 用 `tomllib` 讀 `[tool.pyright]` 組暫存設定。noqa 理由改寫「見 pyproject.toml」。
- `security/gitleaks.toml`（`security.yml` 的 `GITLEAKS_CONFIG`）、`docs/REMOTE_CI_DELIVERY.md`。
- 刪除：`push.bat`（一律 `python scripts/push_helper.py`）、`migrate.bat`（寫死舊路徑的一次性搬家腳本）。

## 休閒模式與桌面寵物

小遊戲、戀愛遊戲與桌面寵物小蟎的說明另放 [休閒模式與桌面寵物維護說明](maintenance_games.md)（2026-12-22 拆出）。

## CI pytest 四核平行（2026-10-16）

CI 的 `Pytest (全測試 + 覆蓋率)` 改用 pytest-xdist（版本固定 `pytest-xdist==3.8.0`，與
`tools/dev-env-setup.py` 的開發套件同一個 pin）：`-n 4 --dist loadfile --max-worker-restart 0`。
其餘參數、`timeout-minutes`、skip 宣告、分層覆蓋率門檻與型別債棘輪都沒有改。
2026-12-29 起「型別債棘輪」是同一個 workflow 裡自己的 job（`type-debt`），和測試同時跑：排在 35 分鐘的測試後面時，檢查全過
也會撞到 45 分鐘上限而被取消。檢查內容不變，`_delivery_policy.json` 一樣要求它成功才能發佈。

- `loadfile`：同一個測試檔整檔交給同一個 worker，檔內順序與 module 級 fixture 不變；Tk root、
  conftest 的設定目錄導向、`tmp_path` 都是每個 worker 行程各自一份。沒有需要另外綁在同一
  worker 的序列測試群組（未使用 `xdist_group`）。
- `--max-worker-restart 0`：worker 崩潰本來就讓整輪失敗（序列時整個 pytest 直接結束）；
  xdist 3.8 在 loadfile 下補上替代 worker 後會一直等到 job 逾時，故改為立即結束並保留紅燈。
- 覆蓋率：pytest-cov 合併各 worker 的資料後才產生 `cov.json`；`check_coverage.py` 照舊讀合併結果。
  JUnit 由 controller 寫出，skip 守衛照舊讀它。

evidence 規則（`scripts/run_ci_pytest.py --check`）在序列與平行下同樣嚴格，並比以前多驗身分：
`selected == finished == test_finished 事件數`、每個完成的測試身分（nodeid 雜湊）只出現一次，
且完成集合的摘要必須等於收集時選中集合的摘要。平行時 `events.jsonl` 是 controller 依 worker
回傳的報告寫成的完成紀錄；每個 worker 另有 `events.<gwN>.jsonl`，記錄它實際的收集與各階段開始。
原本「單一串流 seq 連續」改為「每個行程自己的串流 seq 連續」——跨行程本來就沒有全域順序可驗；
另外要求 worker 串流一個不少、一個不多、各自正常結束（exit 0、無診斷錯誤、收集摘要與 controller
相同），且各 worker 完成的測試互不重疊、合起來恰好等於 controller 的完成集合。worker 的 stdout
不是 job log，console 的 `[cmuh-pytest] setup/call/teardown …` 改由 controller 依回傳報告印出。

平行執行暴露一個測試隔離缺陷：`test_reboot_and_cooldown_2026_08_11.py` 清除最後一個重開原因時會
設起 `consult_query` 模組層的 `_bde_reboot_cancel`，殘留到同一行程後面的
`test_bde_reboot_countdown_cancel_2026_08_04.py`，使「仍閒置 → 立即重開」那一支依檔案順序失敗
（序列下把兩檔依此順序執行也能重現）。修法只在測試端：前者的 autouse fixture 每支測試給新的
Event，後者那一支自行建立「沒有人取消」的前提；斷言與程式行為不變。

第一輪平行 CI 另外紅了 `test_three_real_processes_racing_cannot_over_allocate`（31 > 30）。
同一 runner 上這支測試的子行程慢了 5–15 倍；多出的一筆符合 `mail_quota` 既定的降級路徑
（等鎖超過 8 秒或新檔建表時 `SQLITE_BUSY` → 單行程配額 → 事後補寫），舊測試分不出
「序列化失效」與「子行程降級」。測試端改為：父行程先建好 DB、子行程等鎖上限放寬到
120 秒，並新增斷言要求三支子行程都沒有降級；`== 30` 與資料列數斷言不變，`src/` 未改。
新檔建表若真的遇到多支程式同時第一次啟動，仍會依設計降級一次——這是正式程式的既有
行為，本輪不改，列為待使用者決定的觀察。

平行時 SQLite／fsync 密集的測試（runtime diagnostics、consult decision、action ledger、
mail quota）在 runner 上比序列慢 4–10 倍，因 4 個 worker 同時排隊寫 OS 磁碟（C:）。pytest
step 因此把 `TEMP`／`TMP` 設成 `${{ runner.temp }}`（checkout 所在的 D: 暫存磁碟）；
這只改暫存檔位置，不改任何測試或門檻。

本機（12 核開發機，非 CI 基準）全套：4 workers 約 700 秒，各 worker 收集約 93 秒；6 workers
重新分配檔案後全綠。正式耗時以 exact-SHA 候選／正式 CI 的 step 時間為準。

```powershell
python -X utf8 scripts/run_ci_pytest.py --output $ciEvidenceDir -- -q -p no:cacheprovider -n 4 --dist loadfile --max-worker-restart 0 --junitxml=junit.xml --cov=src --cov-report=json:cov.json --cov-report=term:skip-covered
python -m pytest -q -p no:cacheprovider tests/test_ci_pytest_xdist_2026_10_16.py tests/test_ci_progress_2026_10_04.py
```

開發機路徑含非 ASCII 字元時，Git Bash 啟動 xdist worker 可能因 execnet 開機字串編碼失敗；
請由 PowerShell 執行。本輪以 `--system-site-packages` venv 試跑時，pidfile、restart handshake、
checkpoint 清理三類檢查行程身分／子行程的測試失敗（pidfile 記錄的是 venv 轉址器路徑、實際行程是
基底 python.exe）；改用基底直譯器加上 xdist 後全數通過，與平行無關。

## 歷史 CI 階段定位與驗證成本（2026-10-04）

本輪基準為 `6855a37bd2941e36a9efcef9d9305cc342d65fa5`，修改開發驗證工具、CI 與相關測試／文件。啟動器、requirements 及臨床／排班來源保持不變；發佈 helper 已將版本中繼資料升為 `2026.10.04.1` 並同步 manifest，164 個配套檔案中只有 `src/cmuh_common/version.py` 的內容雜湊改變。最新狀態仍須按精確 SHA 核對。舊 pending 沿原排程，不用本輪 review 代替舊完整範圍。

候選 `e2e6f5ad68f0e918b0b6684b4f5dc1e1b94c0b67` 因誤將不存在的 `--sanity-only` 當成檢查參數而由 helper 建立並推送，提交訊息缺少 review trailers；其完整 diff **仍為 pending，沒有審查批准**。保留已發佈歷史，由後續提交補記本項缺口；最終補審及 audit 必須另列這個完整 SHA，不能只掃既有 pending trailers 而漏掉。此紀錄不表示已推 main 或 CI 通過。helper 主入口會升版、暫存與推送，不可用猜測的參數作檢查；純 sanity 應使用既有 `python scripts/sanity_check.py`。CLI 防誤操作另列後續範圍，不在本輪擴大修正。

`c5ed246` 的正式 CI attempt 1 曾在 73% 後逾時取消，當時只有百分比，JUnit／coverage 未產生；同 SHA attempt 2 完成。這是定位證據缺口，不能說已找到或修復卡住的根因。最新基準候選／正式 pytest 各為 1335／1462 秒，逐條型別債各為 153／203 秒；只是不同 runner 的單次樣本。

CI 沿用同一組完整 pytest／coverage 參數，透過 `scripts/run_ci_pytest.py` 啟動一次新 pytest 子程序，明確載入 `ci_pytest_progress`；一般 `python -m pytest` 不載入這個工具。每個收集器與 setup／call／teardown 開始時，安全代號寫入逐行 flush 的 JSONL 及 job console；完成階段另記 outcome、耗時，終端紀錄有 selected／finished 及 pytest 退出碼。參數值與例外內容不進進度紀錄；絕對／上層路徑以代號代替。環境僅記 Python、OS、程式 SHA、dirty 與 run／attempt。

2026-10-06 補審重現 wrapper 強制 UTF-8 造成的測試環境差異，已改為保留同環境 plain Python 子程序的編碼模式，不傳入 `-X utf8` 或 `-u`；wrapper 自身的 UTF-8 輸出不影響子程序旗標。加入 progress plugin 所需的 scripts 路徑，但原 PYTHONPATH 為空時不再加空項目。證據負向案例先確認完整匿名基準可通過，再分別破壞 dirty、狀態、退出碼、診斷錯誤、終端事件、零案例及報告雜湊；報告雜湊案例先還原前項偽造計數，避免被其他檢查提前擋住。這是原驗證能力修正，沒有降低 CI 門檻或宣稱加速。

wrapper 要求新的 evidence 目錄，拒絕重用；先移除隔離 checkout 的舊 `junit.xml`／`cov.json`。pytest 的失敗退出碼原樣保留；收尾診斷失敗不改成成功。`result.json` 的 `finished` 只表示 pytest 正常結束，**不表示通過**，仍須核對 exit code。子程序被終止、少了 sessionfinish、進度截斷或收尾未完成，都不是完整證據。`Validate pytest evidence` 另外核對完整 SHA、乾淨來源、run／attempt、終端與完成計數及報告雜湊；它不能取代 skip／coverage／型別／安全或 `tools/delivery/_delivery.py`。

`Preserve pytest evidence` 在正常或失敗後嘗試上傳，artifact 名稱包含 SHA、run ID、attempt，保留 14 天。GitHub 強制終止或 runner 消失可能來不及上傳；console 的最後開始階段提供有限線索，不能保證任何中止都會留下完整 artifact。`running` 狀態或單獨檔案不能證明程序仍活著，須查實際 handle／GitHub run。

artifact 同時保留原始 `junit.xml`（含失敗 traceback 及參數識別）與 `cov.json`；逐行 progress 的遮罩不會遮罩這些原始報告。測試與保存的 artifact 仍須遵守既有匿名資料規則，不得包含患者、帳密或正式設定。

獨立審查找到中止測試的 PID checkpoint 競態：父程序可在 PID 檔建立後、寫完前讀到空內容，清理時只終止 wrapper 而留下 pytest 子程序。受控暫停該寫入後重現逾時及存活子程序；改成先完整寫暫存 PID 檔，再 `os.replace` 原子發布。相關回歸另重現 Windows checkpoint 短暫讀取拒絕。父程序在原有 15 秒期限內只重試 FileNotFoundError／PermissionError，損壞 PID 仍失敗；例外清理在結束 wrapper 前只終止其直接子程序中 cwd 為該匿名暫存目錄且 argv 為 pytest 的程序，避免遺留繼承的 pipe。新增一次讀取拒絕及損壞 PID 清理的匿名整合案例。這是測試同步與清理修正，沒有改正式程序的終止規則。

在**隔離開發 checkout**（必要依賴已安裝）重跑：

```powershell
$ciEvidenceDir = Join-Path $env:TEMP ("cmuh-pytest-" + [guid]::NewGuid().ToString("N"))
$ciSourceSha = git rev-parse HEAD
python -X utf8 scripts/run_ci_pytest.py --output $ciEvidenceDir -- -q -p no:cacheprovider --junitxml=junit.xml --cov=src --cov-report=json:cov.json --cov-report=term:skip-covered
$ciPytestExit = $LASTEXITCODE
python -X utf8 scripts/run_ci_pytest.py --check --output $ciEvidenceDir --sha $ciSourceSha
# 只有 pytest 退出碼、evidence 檢查及原有所有守門都成功才算完整本機驗證。
Get-Content -LiteralPath (Join-Path $ciEvidenceDir "result.json")
Get-Content -LiteralPath (Join-Path $ciEvidenceDir "events.jsonl") -Tail 3
# 匿名正常／斷言失敗／collection error／四階段中止及完整性負向案例
python -m pytest -q -p no:cacheprovider tests/test_ci_progress_2026_10_04.py tests/test_ci_annotations_2026_08_09.py tests/test_ci_gates_2026_07_30.py tests/test_delivery_review_2026_09_05.py
```

fixture 快取候選未採納：249 案例的 cProfile 指出共用 fixture 約 4 秒累積時間，SQLite 實際交易／連線占較多；profiling 自身有成本。僅試快取絕對模組路徑正規化，保留每次模組／屬性／帳本掃描。113 原案例三組交錯新程序，基準 10.887／10.134／10.639 秒，候選 9.865／9.532／10.625 秒，全部案例與結果一致。雖達到預先設定的中位數門檻，第三組僅差 0.014 秒，候選波動大於中位数收益，因此恢復原 fixture。不修改 SQLite 測試以替身繞過真正保留／順序守門，也不以 `type_debt --fast` 代替逐條檢查。

診斷工具本身也有成本。同一組 113 原案例、六個新程序、未開 coverage 的交錯量測，plain 為 11.206／10.160／10.172 秒，diagnostic 為 10.626／11.208／10.847 秒；兩邊中位數為 10.172／10.847 秒，差約 0.675 秒，全部案例及結果相同。樣本有明顯波動，只記錄本機小組的額外成本，不推算整輪 CI 或院內效能，不宣稱加速或 p95。

重跑此成本案例時保持 Python／套件、來源及案例不變，交錯 plain→diagnostic、diagnostic→plain、plain→diagnostic；每次用外層 monotonic 計時記錄完整新程序及退出碼，保存各次 JUnit 並比較 testcase 身分、結果及 skip，不能只比較總數。固定案例為 `test_config_io.py`、`test_paths.py`、`test_task_gate.py`、`test_config_loss_guards_2026_07_25.py`、`test_main_launch_guards.py`（皆在 `tests/`）。plain 用 `python -m pytest -q -p no:cacheprovider --junitxml=junit.xml` 加上述案例；diagnostic 使用前述 wrapper 加相同 pytest 參數與案例、每次新的 evidence 目錄。此量測刻意沒有 coverage，不執行要求完整 coverage 的 evidence 通過檢查，也不是完整 CI。fixture profiling 另以 `python -m cProfile -o .pytest_cache/ci-fixture.prof -m pytest` 執行，將上述第四檔換成 `tests/test_runtime_diagnostics_2026_09_28.py`；profile 時間不當成正常耗時。

分開成本時，GitHub job step 的起迄時間提供依賴安裝及正式逐條型別債耗時；已驗證 artifact 的 `collection_finished.duration_s` 與終端 `phase_seconds` 分別提供收集、setup、call、teardown 時間。setup／teardown 包含 fixture 與 pytest hooks，不能直接稱為某一個 fixture 的時間，也不能把 report.duration 加總當成整個 job 耗時。coverage 的追蹤成本混在測試階段，報告成本另以原工具定位：

```powershell
python -X utf8 -m cProfile -o .pytest_cache/ci-coverage-report-cost.prof -m pytest -q -p no:cacheprovider tests/test_config_io.py tests/test_paths.py tests/test_task_gate.py tests/test_config_loss_guards_2026_07_25.py tests/test_main_launch_guards.py --junitxml=.pytest_cache/ci-coverage-profile.xml --cov=src --cov-report=json:.pytest_cache/ci-coverage-profile.json --cov-report=term:skip-covered
python -X utf8 -c "import pstats; pstats.Stats('.pytest_cache/ci-coverage-report-cost.prof').strip_dirs().sort_stats('cumulative').print_stats('summary|finish|start')"
```

該本機 113 案例 profile 通過，總 profile 時間 31.94 秒；pytest-cov 的 coverage 啟動、finish、summary 累積時間各約 0.34、0.09、16.83 秒。這些是含 profiling 成本的函式定位資料，互有包含關係，不能直接相加，也不是純 coverage 額外成本、正常 CI 基準或加速成果。沒有據此改 coverage 設定、增加 skip 或降低正式門檻。

回退本輪開發工具須配套還原 workflow、delivery policy、兩支 scripts 及相關測試／文件，再走正常候選／正式 CI；不能只還原 wrapper 留下不一致 workflow。正式執行程式僅變更版本中繼資料；若回退已發佈套件，仍遵守下方整包回退及保留最新業務狀態的方法。本輪沒有執行院內實機驗收，不宣稱診斷解決了歷史逾時或縮短了整輪 CI。

## 接手先核對

1. 讀取最新使用者定案、`AGENTS.md`、`docs/REMOTE_CI_DELIVERY.md`、`tools/delivery/_delivery_policy.json`；較早文件作歷史證據。
2. `git fetch origin` 後記錄完整 main SHA；查看 `git status --short`、版本、manifest、工作樹及未完成 review。保留他人修改，勿用 `git add -A` 混入交付。
3. pending 只有在後續 audit 列出**該完整 SHA**且附真正審查證據才結清；不能只查最近一次 passed。
4. 使用隔離 `codex/*` 分支。先有匿名重現及會失敗的回歸，再最小修正；無確認缺陷就停止改碼。

版本核對 `src/cmuh_common/version.py`、`manifest.json`。院內另記錄 `current.txt` 指向的版本及畫面版本；根目錄 `src/` 未必是本次啟動來源。HIS 版本是另一欄，不能當成程式版本。

## 可重跑的風險回歸

- 例子一律編造：案例寫「案例07」，姓名用「測試甲」「王小明」，號碼用不存在的。版本庫是公開的；`tests/test_no_patient_details_2026_12_27.py` 會擋常見的寫法，但不能代替自己看過（2026-12-27）。
在隔離開發工作樹根目錄，用已安裝 `requirements.txt`、`requirements-lazy.txt` 的開發 Python 執行。不要在醫院正式資料夾測試或啟動六支程式作 smoke。現有 pytest 暫存／假物件隔離不代替人工核對新測試是否呼叫真實外部系統。

| 組別 | 應守住的行為 | 實機仍需確認 |
| --- | --- | --- |
| A 主程式 | 熱鍵註冊復原；F1–F3 目標、讀回、取消與部分完成；病人由醫師確認 | 權限、焦點、座標、HIS 控制項 |
| B 排班 | 照光／治療室硬限制、請假／鎖定、負荷、course 分散與不同醫師；保存不蓋新版本 | 真正月份可行性與人工核對 |
| C 會診 | 姓名／病歷號去識別化、寄送結果、重觸發與帳本去重 | HIS、郵件系統與收件情況 |
| D 打卡 | 點擊前檢查、已點擊未確認不重複、跨日與多帳號 | 官方網站、權限及網路 |
| E 啟動／更新 | 復原順序、版本指標、更新鎖失敗保守處理、守護競態 | 防毒、捷徑、排程與重啟 |
| F 診斷 | 舊失敗不被新摘要蓋掉；帳本、時間及存取異常保留處理指引 | 摘要與實際狀態一致 |

以下 PowerShell 命令可逐組重跑，每條完成後檢查 `$LASTEXITCODE`；非零就停止該批交付。清單是相關回歸，**不是完整 CI**；後續改檔名需同步維護。

```powershell
# A
python -m pytest -q -p no:cacheprovider tests/test_hotkey_registration_transaction_2026_09_03.py tests/test_hotkey_guardian.py tests/test_main_his_write_transaction_2026_09_25.py tests/test_main_his_memo_port_2026_09_24.py
# B
python -m pytest -q -p no:cacheprovider tests/test_pgy_workload_2026_09_22.py tests/test_pgy_category_fairness_2026_09_23.py tests/test_training_bands_2026_09_21.py tests/test_roster_course_spread_2026_09_08.py tests/test_roster_family_2026_09_07.py tests/test_roster_external_course_2026_09_07.py tests/test_roster_doctor_diversity_2026_09_08.py tests/test_roster_stale_overwrite_2026_08_19.py tests/test_roster_solve_day.py tests/test_roster_two_pgy_mode_2026_08_21.py tests/test_roster_two_pgy_week_rotation_2026_08_27.py
# C
python -m pytest -q -p no:cacheprovider tests/test_consult_privacy_2026_09_21.py tests/test_consult_typed_delivery_2026_09_24.py tests/test_consult_retrigger.py tests/test_delivery_ledger_2026_08_07.py tests/test_baseline_loss_2026_08_04.py
# D
python -m pytest -q -p no:cacheprovider tests/test_clock_action_state_2026_09_24.py tests/test_clock_click_confirmation_2026_09_23.py tests/test_autoclock_clock_safety.py
# E
python -m pytest -q -p no:cacheprovider tests/test_launcher_recovery_order_2026_08_12.py tests/test_version_pointer_l1_2026_08_09.py tests/test_updater_lock_failclosed_2026_07_30.py tests/test_watchdog_action_claim_race_2026_09_06.py
# F
python -m pytest -q -p no:cacheprovider tests/test_runtime_diagnostics_2026_09_28.py tests/test_debug_privacy_2026_07_30.py
```

本機快速交付檢查：

```powershell
python -m ruff check src scripts tests
python scripts/sanity_check.py
python -m unittest discover -s tools/delivery -t tools/delivery -p _test_delivery.py
# 來源只核對 HEAD 基底；不能拿未生成的暫存 runtime 內容比對舊 manifest。
python -X utf8 scripts/push_helper.py check
# 最終 index 雜湊由 publish 在候選生成版本／manifest 後核對，不能省略。
```

必要時完整本機檢查，以 `.github/workflows/ci.yml` 當前命令為準。先執行上方「歷史 CI 階段定位與驗證成本（2026-10-04）」的完整 wrapper 與 evidence 檢查命令（含 coverage），兩者退出碼皆須為 0，再執行下列原有守門；plain pytest 或只有部分報告不能代替完整 evidence 檢查：

```powershell
python -m pyright
python scripts/check_skips.py junit.xml
python scripts/check_coverage.py cov.json
python scripts/type_debt.py
```

恰兩位 PGY 月維持既有特殊模式：週二上午、週四下午、週五上午不排治療室，並保留週別輪替；逐時段初排由 Clerk 先入座，再用剩餘診位安排釋出的 PGY。完整月份還會執行 course 平衡：在必要工作、請假、鎖定與容量允許時，PGY 每週至少一次跟診與 Clerk／家醫／外訓最低需求共同受保護，之後才依 Clerk > 家醫 > 外訓 > PGY 追求目標次數。不能因 Clerk 尚未達目標就移除可行的 PGY 最低跟診；既有回歸為 `test_clerk_extra_clinics_never_displace_feasible_pgy_minimums`。判準是該月名單，不是請假後當日剩兩人。一般月仍先滿足照光＋治療室，週三下午僅照光。不要把特殊模式誤判為漏班，也不要沿用早期註解中的 PGY 優先於 Clerk；現行管線及回歸測試已採較新定案。

恰一位 PGY 月可設定「PGY 時段工作」（2026-12-03 使用者定案，PGY 分頁按鈕，月檔 `pgy_solo_tasks`，`pgy_solo.py`）：星期一～五 × 上午／下午各勾照光或治療室（擇一，PGY 不去切片室，週三下午沒有治療室）。勾的時段就做那一項；沒勾的時段先排跟診（每週跟診上限照舊），沒診可跟才依序照光、治療室，都不需要才放假；請假一定不排。沒勾時段初排的照光／治療室只是暫排：課程分配（`prepare_priority`）會連同跟診、放假一起重新分配，所以每週跟診落在哪幾個沒勾的時段由課程分配決定（不固定從週一排起；使用者 2026-12-03 知悉並接受），之後由 `enforce_pgy_solo` 最後核對（勾的拉回、沒勾又被改成放假時補照光／治療室），跨上下午搬動跟診只在兩個都沒勾的時段之間。沒設定或名單不是一位時行為不變。沒有 PGY 的月份照光／治療室留空，只提示一次「本月沒有 PGY」。回歸為 `tests/test_pgy_solo_tasks_2026_12_03.py`。

VS 三線排班順序（2026-11-28 使用者定案，`vs_preferences.refine_vs`）：主目標解完後逐層挑——連值 4、5 天不變差 → 年度週末累計最接近「在輪期間的平均份」→ 本月週末最平均 → 點數最平（為了週末，點數偏差總和最多比原本多 2 點，`POINT_SLACK`，差額進帳本）→ 班數平均、連值 3 天 → 平日偏好。週末只算週六＋週日段（國定假日落在週六日照算，春節等不計入的週末段不算）。值班頁年度週末表新增「至今」欄（到今天為止實際值過的週末），原「已值」改名「含本月」；VS 表改成跟「在輪期間的平均份」比（開始、至今、含本月、應值、差額、全年，`weekend_share.vs_fair_share`）；開始、應值、差額與「含本月」同一段算到本月底（含本月班表，使用者 2026-11-28 要求），12 月才加入的人看 12 月班表就看得到自己的份，次數少但差額仍近 0。匯出的 Excel（「三線週末」工作表）與 Word 也附同一張表（開始輪值、已值（含本月）、應值、差額）。回歸為 `tests/test_roster_vs_weekend_priority_2026_11_28.py`。

三線平日優先順序（2026-12-22 使用者要求，設定頁「三線平日優先順序」）：週一～週五每天可選第一、第二優先或不指定，存 config.json 的 `vs_weekday_priority`（`{"0": ["T", "F"], …, "4": []}`，0＝週一）；沒有這個鍵或缺某一天時用 `vs_preferences.PREFERRED` 預設（一 T＞F、二 R、三 S、四 L＞U、五不指定）。仍是上一段的最後一層，不影響請假、指定、週末、點數、班數與連值；國定假日不套用。不在三線名單的代號忽略；改代號會一起改；設定值壞掉時暫用預設並在設定頁提示，按儲存即修復。順序是求解輸入，改了之後舊預覽不能套用。決策報告列出每天可排幾天、實際排到幾天。同時替主目標加上點數偏差的數學下限（`point_floor`，不刪掉任何排法），並讓「其餘原目標」只算還沒固定的項；主目標逾時時後面各層照做，但點數不得比手上的解更差。回歸為 `tests/test_roster_vs_weekday_priority_2026_12_22.py`。

R 複選值班星期（2026-11-26 使用者選 (A)，`rules.PreferredWeekdaysRule.day_weight`）：兩天以上的值班星期優先於點數平衡，先排滿指定星期，點數差額照常進帳本、之後的月份再還；硬規則（請假、指定、班數 9–12、每月 1–2 個週末、週末色塊）與週末上限照舊優先。回歸為 `tests/test_roster_multi_weekday_2026_11_24.py`。

「指定多跟醫師」（2026-11-26 使用者定案，`roster/doctor_prefs.py`、`clinic_diversity.balance_clinics`）：月檔 `doctor_prefs` 記某人多跟某位醫師，目標次數可空白（盡量多）。只在同一個半天換診間或同一天上下午互換，不改日子與次數；它排在「平均跟診醫師」之前，各類別依 Clerk > 家醫 > 外訓 > PGY 比較離目標的平方和。有填目標且已達標者，任何調整（含優先順序較高者）都不會把它換到目標以下；被指定者原本有跟其他醫師則至少留一次，被換走的人不可少跟一位不同醫師；固定人員、鎖定格、Apply 本科 101 診不動。Clerk 設定跟著梯次，本月月檔沒有該梯的鍵就沿用上個月（空清單＝已清除）。回歸為 `tests/test_roster_doctor_prefs_2026_11_26.py`。

保存平台、Python／依賴版本及 exit codes，不修改門檻製造全綠。性能改動先按 [第三期量測](第三期排班效能與品質守門_2026-09-24.md) 與 `scripts/compare_day_roster.py` 對照基準／候選；記錄 SHA、環境、樣本與品質。沒有可量化收益，或硬限制／品質退步，就不採用重構。

## 發佈與補審

`scripts/push_helper.py publish` 依上方明確範圍在隔離副本生成版本、manifest、commit 並推候選，
不代替完整 review。手動分步提交仍須相同生成及一致性守門，不繞 hook。

1. 相關回歸、Ruff、sanity、delivery unit tests 成功；程式改動生成版本與 manifest，再核對最終 index。純文件未改 manifest 涵蓋檔案可保持版本不變，但記錄理由。
2. （2026-10-15 起）不逐 commit review、不加 review trailer。候選推上後以 `python tools/pr_review.py` 對整個 PR（`merge-base(main, head)..head`）做一次 `gpt-6.2-astra`／`medium`（2026-11-18 起，取代 `gpt-6.1-sol`／`xhigh`）唯讀審查，結果寫在 PR comment 與 exact head 的 `codex-review/gpt-6.2-astra` status；修 CONFIRMED findings 後 push 再 `--resume`，直到 APPROVE。
3. 只有確定的供應商額度限制可記 quota-pending；它可發佈但不是通過，額度恢復後以 `python tools/pr_review.py --pending` 補審，結果寫回同一 PR。其他審查失敗不能當額度豁免。
4. `git config --get core.hooksPath` 應為本專案已追蹤 `.githooks`；使用既有安裝機制，不關閉 hook。
5. 固定完整 SHA 推候選，完整候選 CI 成功才發佈同一 SHA。下列每一步失敗停止；分支示例需換成本批分支。

```powershell
$candidateSha = git rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw '無法取得完整候選 SHA' }
git push origin "${candidateSha}:refs/heads/codex/your-maintenance-batch"
if ($LASTEXITCODE -ne 0) { throw '候選推送未確認；先查遠端 SHA，勿盲目重推' }
python tools/delivery/_delivery.py verify $candidateSha --phase candidate --wait 2700
if ($LASTEXITCODE -ne 0) { throw '候選尚未通過完整 CI；停止後續正式發佈' }
git fetch origin
if ($LASTEXITCODE -ne 0) { throw '無法取得最新 main' }
git merge-base --is-ancestor origin/main $candidateSha
if ($LASTEXITCODE -ne 0) { throw 'main 不在候選祖先範圍；先整合並驗證新 SHA' }
# 上一步 exit code 必須為 0；main 前進則先整合並驗證新的 SHA。
$candidateStatus = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $candidateStatus) { throw '候選工作樹不乾淨或狀態不可讀' }
$actualHead = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actualHead -ne $candidateSha) { throw '候選 HEAD 已改變' }
# 工作樹須乾淨且 HEAD 仍是 candidateSha，才能執行下一步。
git push origin "${candidateSha}:refs/heads/main"
if ($LASTEXITCODE -ne 0) { throw '正式推送未確認；先查遠端 SHA' }
python tools/delivery/_delivery.py verify $candidateSha --phase main --wait 2700
if ($LASTEXITCODE -ne 0) { throw '正式 CI 尚未通過；不能宣告交付' }
```

`tools/delivery/_delivery.py` 核對 policy 的 workflows、jobs、steps；不能以一個綠勾替代。缺失、應跑卻跳過、取消、逾時、讀不到都不通過。main 驗證後跑適用假環境 smoke，附證據才宣告交付；等待可分次查看，不更改門檻。

`--wait 2700` 是本機最多觀察 45 分鐘，不會修改 GitHub 工作流程的逾時限制。觀察期結束且回報 `in_progress` 時，該步仍未通過，停止後續發佈；先在 GitHub 核對原 run ID／完整 SHA 是否仍在執行，再對同一 SHA、同一 phase 重跑上面的 `verify` 命令繼續觀察。此命令只查證據，不會重啟 CI。不要只因本機等待結束就取消或重啟原工作流程。若 GitHub 已回報 failure、cancelled 或 timed_out，按真正失敗診斷；API 讀不到也不能推定仍在執行或已通過。

2026-10-15 起不再產生 audit commit。切換前遺留的 `Claude-Opus-5-Review: pending` commit 補審後，把每個精確 SHA 與審查證據記在 PR comment 或 issue，不重寫既有歷史。

每批保存：重現與風險、行為變化、SHA／版本、review／pending、本機結果、候選／正式 CI links、fake smoke、整包回退來源與實機待辦。合成測試不能寫成院內成功。

## 整包回退

更新切換 `versions/<版本>/src`、`current.txt`，也更新根目錄啟動器、`version_pointer.py` 等 extras。**只改指標、刪指標、只還原單檔或舊 src 都不是整包回退。** 操作狀態也不能倒退，否則可能重複寄信／打卡。

1. 維護者安排停機窗口，記錄版本及待確認寄送、打卡、HIS 操作；停止本專案五支程式、守護與其自動啟動／排程。確認已停止，勿終止其他專案的 Python／瀏覽器。
2. 在院內受控位置備份當下完整資料夾，以及最新設定、排班、帳本、待確認狀態；私有備份不進 Git 或診斷回報。保留權限及原安裝路徑。
3. 取得已驗證、資料格式相容的整包快照，包含程式、manifest、五支啟動器、版本解析器、版本目錄、指標與 extras。無配套快照／相容證據時，由維護者準備向前修正版，不臨時拼裝。
4. 暫時阻止更新立即換回新版，再還原配套程式；**保留最新設定、帳本、排班與待確認狀態**，不由舊快照覆蓋。核對捷徑／排程路徑。現有更新抑制在 `cmuh_common/update_policy.py`，是 `settings/.auto_update_suspended_until` 保存的絕對到期時間，並非永久停用。自 `2026.10.03.1` 起，透過 `suspend_auto_updates()` 寫入會取得獨立、最多等待兩秒的跨程序鎖，只延長有效期限；watchdog 的一小時請求不會縮短較長維護期限。讀不到既有旗標或拿不到鎖會回報失敗，不以較短期限覆蓋。直接手動改檔未參與此鎖；設定期限時須先停止所有寫入者並核對內容。過期後 updater 仍可能重新拉回 main 的較高問題版本，防降版不會阻止。維護者先於隔離副本驗證：修復版尚未在 main 驗證完成前，保持 watchdog 及其自動啟動／排程停止，或在受控維護期間持續核對並延長有效期限，確保涵蓋整個修復窗口；無法維持這項保護就不恢復會觸發更新的工作／排程。不可只設定一次旗標便假設回退會永久維持，也不任意刪狀態。
5. 隔離副本跑相容性及上述回歸；院內以根目錄啟動器核對版本／畫面，依 [模板](hospital_acceptance_template.md) 驗收再恢復工作及排程。
6. 由醫師／院方核對停機與「可能已執行」操作。回退不撤回醫囑、郵件、官方打卡，勿為測試恢復而重做；記錄處理者、恢復時間及待辦。

遠端修復用新的較高版本交付完整相容程式，不倒推 main、不 force push、不降安全門檻。恢復更新前核對修復版；防降版設計使「把遠端 manifest 改低」不能作為回退方法。

## 匿名回報與人工處理

記錄版本／入口、平台、合成重現、錯誤分類及是否可人工工作。優先安全診斷匯出，分享前打開檢查；不傳病人姓名、病歷號、帳號、內文、帳密、token、原始畫面／log 或整個 settings。真實處理紀錄留在院內。

| 異常 | 人工處理 |
| --- | --- |
| F1–F3 目標不明、讀回不符或中止 | 醫師核對病人／醫囑，不盲目重按。依 2026-10-01 使用者決策，熱鍵不再辨識病人資訊列；病人由醫師確認。純 Excimer 的 F2／F3：原 HIS 主視窗／處置目標無法確認時不改身分 01；目標可確認但劑量不明，保留 01 嘗試並回報未完整完成。相同視窗與文字不能證明病人未切換。F1 不改身分 01。 |
| 排班無解／次數不一 | 匿名保留輸入／診斷，核對請假、鎖定、容量及硬限制；不移除必要照光／治療室人力湊公平。手動照光負調整代表總負荷真的減少。 |
| 會診查詢／名單未知 | 人工核對 HIS，不能當成確定空名單。 |
| 寄送待確認／部分失敗 | 核對寄件備份、帳本及拒收分類；寄送端接受不等於收件匣送達，不直接重寄。 |
| 值班定時打卡停止或沒打到 | 先看圖示右鍵的「值班打卡進度」或「上次值班打卡的結果」（每一張的情況與失敗原因；上一班的結果存在 `settings/duty_last*.json`，不含完整帳號），再看通知與 `settings/autoclock.log` 的 `[值班打卡]`（圖示右鍵「開啟執行紀錄」；按下去之後網頁回的訊息也在裡面），並核對官方紀錄。自己先補打的上班會被認得，接著算下班。間隔一律從打卡網頁實際記錄的時間往後算（下班等 7 分鐘、上班等 31 分鐘，規定是 6 和 30），按之前再量一次網頁的時間，電腦晚打時下一張跟著往後；紀錄上還是不到 6 或 30 分鐘就通知（使用者 2026-12-26）。進度在 `settings/duty_clock.json`（密碼以 DPAPI 加密，做完或關閉就刪除）；一個帳號一次只有一班；晚了會補打，時間是補打當時的時間。固定打卡優先。 |
| 打卡讀取不明／點擊待確認 | 核對官方紀錄，保留持久化保護，不刪狀態解鎖。固定打卡按下滿 10 分鐘、刷卡表讀得到而且沒有紀錄時會自動再按，一個時段最多 3 次（`src/clock/again.py`，使用者 2026-12-23）。 |
| 預約掛號顯示「不確定有沒有掛到」 | 先查這位病人的掛號紀錄，確定沒有才重掛；程式不會自動重送。 |
| 摘要時間異常／資料庫鎖定、損壞 | 核對時鐘／儲存並保留資料；診斷不取代寄送帳本／官方紀錄。 |

詳細定義見 [執行摘要](runtime_diagnostics_2026-09-28.md)。院內驗收由使用者安排；CI 不代替醫療或出勤確認。

## 離線穩定性與效能量測（2026-10-01）

這組工具供開發副本使用，須先安裝既有開發依賴；不要在院內正式程式資料夾執行。工具先隔離暫存設定，再匯入程式；禁止網路與外部程序，使用匿名資料，不啟動 HIS／寄信／打卡。結果 JSON 保留原始樣本及來源雜湊。工具失敗或遭到外部操作攔截時不能當通過；比較前先核對 `status: completed` 及空的錯誤清單。

2026-10-02 補正量測工具的重啟隔離：三支工具均在任何應用程式匯入前，清除繼承的 `CMUH_RESTART_HANDSHAKE`、`CMUH_RESTART_READY_EVENT`、`CMUH_RESTART_PARENT_CAPS`。禁止網路／外部程序仍不足以阻止依賴檢查經環境指定路徑改寫交握檔或存取 READY event。既有 launcher 隔離回歸增加兩支工具實際入口與 `boot`／`repair-only` 能力組合，使用匿名暫存 sentinel 與替身 event；原版四案失敗、補正後通過。較早沒有這組繼承環境的量測，不代表已驗證此保護；重跑時核對工具本身的雜湊。此補正不改正式重啟流程、業務狀態或臨床規則。

```powershell
# 真 Tk 畫面建構、重開、Windows GUI 物件與合成設定／匯出操作
python -X utf8 scripts/benchmark_runtime_offline.py --cycles 100 --operations --output "$env:TEMP/cmuh-runtime.json"
# 圖示檔遺失：不得為開視窗發出 HTTP 請求
python -X utf8 scripts/benchmark_runtime_offline.py --cycles 2 --missing-icon --output "$env:TEMP/cmuh-no-icon.json"
# 真正受限 executor，既有假 UI／來源；每四輪各測一種故障／恢復
python -X utf8 scripts/soak_outpatient_refresh.py --cycles 100 --output "$env:TEMP/cmuh-refresh-soak.json"
# 沿用既有排班案例，保留品質、警告與硬限制資料
python scripts/benchmark_day_roster.py --samples 3 --warmups 1 --case pgy4_clerk5_mix1 --case pgy2 --output "$env:TEMP/cmuh-roster.json"
```

兩支新工具皆可用 `--root <另一份完整開發 checkout>` 指向舊版；比較時使用相同工具、依賴、案例及電腦，交錯執行至少三組。新 process 的畫面時間須每組另啟動工具，不能拿同一 process 重建視窗冒充冷啟動。100 輪用來觀察趨勢，不代表連續運行一整天。資源先暖機，檢查最後數段是否仍上升；Python RSS 不必每輪精確歸零。GUI 物件須看 `gdi`／`user_objects`，一般 `handles` 與 RSS 平穩不能證明它們沒有累積；`null` 表示未知。

`benchmark_runtime_offline.py` 的主視窗保持隱藏，停用 deferred 業務啟動、熱鍵掛鉤、螢幕配置與正式程序清理。`first_idle_s` 是建構至處理首輪 Tk 事件，`probe_process_to_first_idle_s` 另包含量測工具匯入與隔離成本；都不是正式啟動器、依賴首次安裝、OS 冷磁碟快取或院內完整啟動時間。圖示與本地設定讀取是實作路徑，匯出是既有匿名小案例，300 筆門診訊息使用假 widget，不含真表格重畫。

程式關閉流程之後仍可能保留即將隨 process 結束的 timer。JSON 分開列出 `callbacks_after_app_cleanup_before_probe_cleanup` 與工具取消 timer／destroy 後的值，後者為零不代表程式本身取消了所有 timer。`soak_outpatient_refresh.py` 保留真正的外層 bounded executor 和內層 batch workers，但沿用假 root；假 root 的 callback 記錄數不能當成 Tk 洩漏量測。

圖示修正從版本 `2026.10.01.1` 起：Tk 只套用版本符合的本機 `assets/cmuh_app.ico`；圖示遺失、過舊或不可讀時保留預設圖示，畫面不再等候下載，也不增加背景排程。恢復配套安裝包的圖示與版本檔後重開即可。Windows 只使用既有大小圖示的 `WM_SETICON` 與兩次延遲重套，移除重複的 Tk ICO 載入；大小圖示用途見 [Microsoft WM_SETICON](https://learn.microsoft.com/zh-tw/windows/win32/winmsg/wm-seticon)。非 Tk 明確產製入口仍保留原下載行為，因此這不是「全專案不會下載圖示」的承諾。

本輪只採納測試成本與圖示兩項程式改善，量測工具／交接為第三批；不改排班求解、熱鍵、醫囑、寄送帳本、打卡 pending 或資料格式。具體數值、未採納方向及剩餘驗收見 [風險清單的 10 月補充](maintenance_risk_plan_2026-09-30.md#2026-10-01-後續穩定性與效能批次)。回退仍走上方整包流程，保留最新業務狀態；不能只取舊圖示程式碼覆蓋新 manifest。

## 啟動器離線基準補充（2026-10-01）

原有建構工具不能單獨證明根目錄啟動器的時間。第三批量測／交接補上 `scripts/benchmark_launcher_offline.py`：將啟動器、resolver、src、圖示複製到自建暫存目錄，實際執行復原、版本解析及 main 的 `__main__` 區段，直到真 Tk callback 能讀取 notebook。每筆是新的 Python process，依賴須已安裝；首筆無 `.deps_cache`，後兩筆保留同一隔離副本的快取及設定。

```powershell
python -X utf8 scripts/benchmark_launcher_offline.py --output "$env:TEMP/cmuh-launcher.json"
```

工具禁止網路、郵件、外部程序、熱鍵注入與程序終止；worker 必須是自建暫存副本。管理員提升、正式單例 mutex、監控／watchdog、螢幕配置及 deferred 業務啟動使用隔離替身，主視窗保持隱藏。`root_launcher_to_first_dispatch_seconds` 是啟動器入口至首輪有效 Tk callback；`worker_start_to_first_dispatch_seconds` 另含隔離 guard 匯入。這不是院內可見畫面、門診資料取得或熱鍵全部就緒的時間。`process_start_to_clean_exit_seconds` 包含收尾，不能當首屏時間。初次安裝依賴未量測、未混入基準；三筆樣本不報 p95，不用冷／暖差異宣稱本輪加速。成功須同時有 exit 0、`status: completed`、空錯誤清單與來源雜湊相符，不能沿用失敗前的舊 JSON。

以 `5451009`／v2026.10.01.5 的隔離副本測得：首筆約 3.12 秒、保留依賴快取後兩個新 process 約 1.80／1.72 秒（啟動器入口計）。100 次真 Tk 重建最後 20 筆固定 RSS 96,141,312 bytes、handles 392、GDI 411、USER 147、Python thread 1、child process 0；100 次真 executor 情境含 50 次確實發生的 OLD 晚回傳，未蓋掉新狀態。這是版本時點的離線樣本，不是全天運作或院內驗收。本輪仍只有測試成本、圖示修正、量測／交接三類批次。

HIS 基線、會診顯示與 maintain 降量是使用者後續另行指定的修正。照光日期可以寫成 2026/12/23、20261223、115/12/23（要括號）或 1151223，也可以寫在 UVB／phototherapy 和劑量之間，或 MAX 的後面；寫回時照原本的寫法，月日不對的一律停下（2026-12-25）。沒寫 MAX、只寫 maintain dose 的照光行以現在的劑量為上限（只維持或降量）；有條件的寫法仍停下來交醫師。較新的醫師定案移除照光病人 banner 自動識別，改由醫師確認病人；原視窗／處置欄／文字與 F12 檢查保留。不要用舊 goal 文字恢復已被取代的病人檢查。剩餘 pending 以精確 SHA／audit 核對，CI、離線量測與空 modelUsage 不代表 Opus 批准。

## 更新復原與環境重建（2026-10-03）

- 新版本目錄以【指標指著的那一版】為底，再疊上這次下載的檔；寫 `.complete` 之前依清單核對整棵樹的 SHA256，不符就整個丟掉、指標不動（2026-12-27，`updater._install_versioned_src`）。以前用「正在跑的那一版」為底，幾支程式各跑不同版時會裝出新舊混合的版本。更新由舊的更新器執行，所以這一項從【下一次】更新才生效。
- 每支程式檢查更新時，在自己的版本目錄放一個一直開著的 `.in-use-<PID>`；清舊版時刪得掉的是已經結束的程式留下的，刪不掉就跳過那一版。
本輪基準為 `74d58cde6be0293d9fded50ccc7f4e9574131e19`。修正更新抑制期限及非寫入啟動器的復原失敗漏記，另補流程證據及開發工具；正式依賴、更新來源、資料格式及臨床／排班規則不變。無限大、NaN 等旗標內容視為損壞，下一次寫入修成有限期限；不藉此永久停用更新。兩秒鎖等待只在要求寫入抑制旗標時發生，不增加背景輪詢。

使用者已定案：復原未完成時保留**排班與守護程式**的非寫入工具例外。它們仍可啟動並記錄復原失敗，必要時 resolver 退回根目錄 `src`；這不代表版本一致或復原成功。臨床主程式、會診、打卡仍依各自既有守門，不放寬 HIS 寫入。先核對 `logs/update_recovery.log`、`logs/version_pointer.log`（2026-12-10 前的版本寫在根目錄）、實際啟動來源與版本；檔案占用解除後再以根目錄啟動器重試。不要為消除錯誤而刪 journal／備份，或直接執行版本樹源碼。

停機備份／程式回退須區分：

| 類型 | 保存及還原方式 |
| --- | --- |
| 配套程式 | 完整 `src`、`versions`、`current.txt`、manifest、啟動器、resolver 及 manifest 列出的 extras 配套還原；置換整棵程式樹，避免留下新版專有模組。舊樹先保留於院內受控位置，確認路徑後再操作。 |
| 最新業務狀態 | 保留整個當下 `settings`，包含設定／校正、排班保存／定案、`clock_state.json`、會診 baseline／notified／trigger／receipts 等；不得拿快照中的舊狀態覆蓋。帳密與臨床資料留在院內。 |
| SQLite | `delivery_ledger.sqlite3` 及診斷資料庫在 WAL 模式下可能另有 `-wal`、`-shm`；先停止所有 writer、關閉連線後備份完整狀態，不能在持續寫入時只複製主檔。無法確認停機一致性時先保留整組原檔，不自行拼接。 |
| 稽核鏈 | `action_ledger.jsonl`、anchor 及輪替代檔成組保存；單獨留最新 JSONL 不能證明完整鏈。 |
| 復原證據 | `.updater_commit.journal`、相應 `.bak`／交易備份、`.multiwrite.manifest.json` 與其備份一起保留，交由正式復原；不任意清除。 |
| 總覽的科別與各科名單 | 目前顯示的名單仍是 `settings/doctors.json`；`settings/doctor_lists.json` 記選了哪一科，以及其他科改過的名單。內建名單在 `src/cmuh_common/doctor_directory_data.py`，由 `tools/doctor_directory/` 產生（更新方式見 `build.py` 開頭），不要手改。每月 1 號由使用者電腦的 Windows 工作排程器執行 `monthly.ps1` 下載門診表（院方網站不讓 AI 的程式讀取），之後 Claude 排程只讀下載好的檔案來更新；和上次一樣就不發佈，一次少太多會停下來。診間不存，隨人數即時查。 |
| 我是哪一位 | 設定→醫師名單；存在 `settings/doctor_lists.json` 的 `mine`。總覽在這位醫師的名字下面畫一條線（`calendar_view._draw_row`），被收進「還有 N 位」時改成優先露出來；預設「不標」 |
| 診斷碼快查的常用、釘選與縮寫科別 | `settings/diagnosis_codes.json`，只有代碼、次數、日期與科別；刪掉只會回到預設的常用清單和科別。只有快查會寫這個檔，主程式只讀。官方代碼的更新方式見 `tools/diagnosis_codes/build.py` 開頭。 |
| F6 先勾好的診斷碼，醫師留下或取消幾次 | `settings/diagnosis_kept.json`，只有代碼和兩個次數；不上傳，也不影響勾選。在「設定 → 系統檢查」看（`src/main_window/diagnosis_kept.py`）；刪掉就重新計算 |
| 可重建快取 | `.deps_cache`（各程式的「套件已核對過」紀錄，見 `src/cmuh_common/deps_record.py`；刪掉只會讓下次啟動重新核對）、Python bytecode 可重新建立；不是寄送／打卡去重紀錄。抑制旗標與鎖檔不是業務去重解鎖工具，不以刪檔作為恢復手段。 |

新增整合回歸用同步 checkpoint 終止自建程序，透過新程序的真啟動器／resolver／復原及讀取端驗證四類情境：更新提交中斷、設定多檔交易中斷、程式回退保留較新狀態、真檔案鎖定後重試。省略更新 journal 或設定復原的負向案例會違反一致性斷言。回退比較配套程式雜湊，保留合成狀態全部位元組、真 SQLite 已寄／unknown 去重及 JSONL 鏈；打卡 pending、排班定案的測試資料只證明未被覆蓋，其業務語意沿用現有狀態機回歸。非寫入例外用替代入口驗證，不執行真正排班／HIS／寄信／打卡。這不是斷電、磁碟損壞或院內驗收。

```powershell
python -m pytest -q -p no:cacheprovider tests/test_update_policy.py tests/test_recovery_process_chain_2026_10_03.py tests/test_updater_safety_batch1.py tests/test_update_atomicity_2026_08_01.py tests/test_launcher_recovery_order_2026_08_12.py tests/test_settings_recovery_contract_2026_08_30.py tests/test_watchdog_restart_lock_2026_09_03.py
```

上述歷史測試檔名以目前 `tests` 為準；若命令回報不存在或非零，先修正清單／診斷，不把部分執行當通過。新九個流程案例預期通過，受鎖的臨床入口預期 exit 3，非寫入例外預期 exit 0 且失敗紀錄仍在；鎖解除後 journal 應由復原移除，啟動來源、版本、指標及 manifest 雜湊一致。三支非寫入工具在根目錄復原模組缺失／載入失敗時，也以標準庫嘗試追加 `unknown（復原未完成）`、程式名稱及例外類型，保留 journal 並繼續啟動；紀錄檔也不可寫時不阻擋啟動，因此沒有紀錄不代表復原成功。

開發環境基線 `docs/dependency_baseline_2026-10-03.txt` 是 Windows 11 `10.0.26200`／AMD64、CPython `3.13.1`、Tcl `8.6.15`／Tk ABI `8.6` 的 **54 個必要 runtime 套件**。已在乾淨 venv 重建相同組合，`pip check`、14 個必要匯入、三個新程序離線 launcher 樣本及 107 個相關匿名回歸通過；初次安裝另計，沒有宣稱加速或 p95。這不是院內環境或開發工具鏈的完整凍結：pip、pytest、Ruff、Pyright 不在 runtime constraints 內。

```powershell
# 完整開發 checkout，先選定與基線相同的 Python；不要在正式資料夾操作。
python -m venv .pytest_cache/rebuild-venv
$rebuildPython = '.pytest_cache/rebuild-venv/Scripts/python.exe'
& $rebuildPython -m pip install -r requirements.txt -r requirements-lazy.txt -c docs/dependency_baseline_2026-10-03.txt
& $rebuildPython -m pip check
& $rebuildPython scripts/verify_dependencies.py
& $rebuildPython -X utf8 scripts/dependency_baseline.py --output .pytest_cache/rebuilt-environment.json --constraints .pytest_cache/rebuilt-environment.txt
& $rebuildPython -X utf8 scripts/benchmark_launcher_offline.py --output .pytest_cache/rebuilt-launcher.json
# pytest 是驗證工具，另外安裝，不納入 runtime 套件基線。
& $rebuildPython -m pip install pytest -c docs/dependency_baseline_2026-10-03.txt
& $rebuildPython -m pytest -q -p no:cacheprovider tests/test_deps_runtime.py tests/test_deps_installer.py tests/test_bootstrap_scripts.py tests/test_bootstrap_delivery_2026_09_06.py tests/test_roster_export.py tests/test_update_policy.py tests/test_dependency_baseline_2026_10_03.py tests/test_recovery_process_chain_2026_10_03.py
```

每步核對 exit code，失敗停止，不沿用舊 JSON。環境紀錄只包含 source SHA／dirty 布林、兩份 requirements 雜湊、Python／OS／Tcl／Tk ABI 與必要套件名稱／版本；不讀取 pip 設定、帳號、環境變數值或私有下載來源。比較 baseline 與 rebuilt 的 `packages`、manifest 雜湊並核對來源；dirty 紀錄不是精確提交驗證。CI 使用原安裝宣告及完整既有門檻，另上傳同 SHA／attempt 的 `runtime-environment` artifact，供核對實際 Windows runner／Python patch 與套件；不能拿本機版本推定 CI 版本。

本機 dry-run 的現行安裝宣告有 20 個套件版本不同，沒有確認相容性缺陷，不因差異更改 requirements 或正式延遲安裝。安全掃描仍依現行 CI；日後重建發生解析、wheel／Python ABI 或掃描失敗時保存匿名錯誤，按原流程修正並重新驗證，不放寬門檻或宣稱舊基線永久安全。院內仍需核對 Python／Windows／Tk、檔案權限、防毒鎖定、捷徑／排程、受控停機及人工待確認動作；不在本輪測試正式系統。

## 設定頁「止掛提醒」（2026-12-23）

使用者定案：預設沒有醫師；從醫師名單加入，加入後馬上查他每週的診次，每一診各填人數，沒填就不提醒。

- 存在 `threshold_settings.json` 的 `stop_alerts`：`{醫師: {"2晚上": 100}}`，數字是星期（0＝週一）。月曆、遠期掃描、優先更新都只透過 `_enabled_doctor_threshold_maps` 讀。
- 還沒有 `stop_alerts` 的舊設定檔，沿用以前四位醫師的開關和人數；按過一次「儲存」就只看新的。舊的欄位留在檔案裡，退回舊版本仍可使用，所以不要刪。`stop_alerts` 也不可以放進原廠預設，否則舊設定會被當成「沒有醫師」。
- 人數只接受 20–400；填錯時整頁不存。
- 系統日誌是設定的一個分類，沒有儲存列；設定頁靠左，分類緊接主選單。

## F7「帶入診斷碼」（2026-12-23）

在醫院系統主畫面按 F6（或按 F7 視窗標題列的按鈕）後，讀病史、徵候、處置三欄，列出找到的診斷；醫師勾選並按「帶入」後，把 ICD-10 打進診斷欄，由 HIS 自己帶出 ICD-9。

使用者定案的規則：

- 一律先開視窗讓醫師勾選，不直接輸入（同一天稍早的定案是直接輸入，已改）。先幫忙勾到合計 5 個，最多可勾 6 個。
- 帶入後診斷欄就是勾選的那幾個（2026-12-25）：放得下 6 格時原有的都留著、只填空格；放不下時，勾新的就從最後面的原有診斷開始讓位，也可以自己改成換掉別的。打完再讀一次核對。
- 右邊六格是「帶入後的診斷欄」（使用者 2026-12-29 選「六格在右」，`src/main_window/diagnosis_cells.py`）：會變的那格底色是白的，寫「新增」或「取代 …」，按「換這格」「留原來的」或 Ctrl+1–6 改換哪一格。內容由 `plan()` 算出，和真正輸入的是同一份。不做「設為主診斷」。
- 過去病史（高血壓、ESRD 等）不管哪一天寫的都列出；這一次的診斷、處置有寫到，或和這一次的診斷合成一個代碼（DM＋足部潰瘍）才先勾，整份病歷只有這些時也先勾（使用者 2026-12-27，依健保署門診編碼指引）；「這一次」只看最近日期，以前那幾次的診斷欄不算；全身性紅斑狼瘡、皮肌炎這類寫在最近日期的病史裡也算這一次。皮膚科診斷全部列出：最近日期確定的先勾；每一個 r/o、疑似的和較早日期的列出但不勾，左邊一行一個，先寫病歷上的字，再寫中文名稱和代碼；依日期分段，同一個問題的鑑別診斷排在一起；左邊超過 6 個時，較早的先收起來。原有診斷和其他病史在右邊。優先帶三個月內的；寫了日期而且超過三個月的收在「超過三個月的診斷（n）」按鈕裡，預設收合、不先勾；近三個月完全沒有皮膚科診斷時直接展開，一樣不先勾（使用者 2026-12-25），沒寫日期的當成三個月內；編號接續的下一項（「8. r/o …」）沒寫日期時，不算在上一項的舊日期裡，列為「沒有寫日期」、不先勾；高血壓、ESRD 這類過去病史不受三個月限制。「skin lesions」是描述，不當成診斷 L98.9。較早日期的感冒之類不列。
- 皮膚科診斷排在前面，其他病史排在後面；病人原有的診斷不移動。
- HIS 每組旁邊的 R/O 勾選框不勾。
- F6 直接開勾選視窗，不必先開 F7、不必用滑鼠。數字鍵 1–9 勾選，Enter 帶入，Esc 關閉；直接打英文就搜尋其他診斷（`src/main_window/diagnosis_search.py`，和快查同一套排序），選了加進清單並勾好，仍然最多六個。要打中文先點搜尋欄：注音開著時數字鍵會變成注音，所以視窗平常關掉自己的輸入法。
- 病歷裡沒有新的診斷時也開視窗，標題說明原因，可以直接搜尋。
- 分三種列（`notes.Reading`）：確定有的照上面的規則先勾；不確定的列出但不勾，下面一行附病歷原文；病歷寫沒有的（否認、no、(-)、已排除、家人的）收在最下面一行「病歷寫沒有（n）」，點開才看得到，也不勾。已經有同一類（前三碼相同）的不再加。例外（使用者定案 2026-12-25）：最近一次的診斷欄清楚寫了兩個不同的病或兩個不同的部位（足癬＋灰指甲、右前臂痣＋左大腿痣），同一類也兩個都勾（`_another_one`）；其中一個只是寫得比較籠統時，仍然只留明確的那一個。皮膚癌、痣、脂肪瘤、膿瘍寫成「BCC, nose and back」時兩處都給（`_TWO_PLACES`）。切除之後的病理報告是別的腫瘤時，切除前的臨床診斷改成列出來不勾（`proofs`）。
- 外傷（咬傷、蟲咬、螫傷、撕裂傷、擦挫傷、穿刺傷、燙傷、壓砸傷、扭傷等）不從病名表比對，由 `injuries.py` 依「哪一種傷、哪個部位、哪一側、第幾指」組出代碼；部位的歸類照官方英文索引（使用者 2026-12-26：外傷全部補齊）。寫在診斷欄、或病史一開頭就寫，而且有部位的先勾，兩處、兩側都勾；徵候欄只有描述時不算。要問的：沒寫部位、「傷口」「血腫」「外傷」這種籠統的說法、蛇咬和只寫「蜂螫」的、已經縫合的（第七碼可能不是 A）。疤、色素沉著、蟲咬反應、角膜與內臟的傷、「避免抓傷」都不算。不加外因碼（W、X、Y）。同一天使用者也定案：單寫「紅斑性狼瘡」列出 L93.0 和 M32.9 不勾；單寫 DM 先勾 E11.9；AD、AA、PR、LS、MF 照皮膚科的意思勾；B 肝、C 肝沒寫慢性時列出不勾。
- 縮寫照診斷碼快查左下角勾選的科別認（`specialty.py`，存在 `diagnosis_codes.json` 的 `specialties`；沒選過時讀舊的 `threshold_settings.json` 的 `diagnosis_specialties`），預設通用和皮膚科，每次按 F7 都重讀。快查本身每一科的意思都列，勾選的科別排前面。有好幾種意思時全部列出、不先勾，皮膚科的在前面。完整的病名不分科別都認。
- 代碼與名稱最終都以健保署公布的為準，其他公開資料只補「別種說法」（`synonyms.py` 的 `_named`、`_official`）。
- 公開同義詞裡對錯代碼的，逐條核對官方索引後寫在 `tools/diagnosis_codes/words/corrections.txt`；重跑 `synonyms.py` 或改了它之後跑 `correct_more.py`。
- 同一個病的不同寫法（B/L、chr.、右側、後面才寫的「?」、被系統斷行的長句、標題的部位）先由 `same_way.py` 整理成一種；只是提到的（轉別科看、警告、疫苗、「DM diet」）也在那裡判斷。
- 看起來像病名、其實是平常的字（candidate、RAI 30 mCi、bipolar cautery、量表名稱）加在 `everyday.py`：單獨一個字放 `WORDS`（只擋「猜拼字」，和別的字合起來是病名時照樣認），有上下文的放 `_ROWS`。
- 使用者 2026-12-30 定案的判讀規則：「清潔劑皮膚炎」這種一般病名緊接在看不懂的字後面 → 只列出（`fronts.py`，無害的字加在那裡）；英文打錯一個字母、只看懂一半（heta stroke）→ 只列出（`notes._misspelt_part`）；未滿 1 歲用嬰兒的代碼、男女分開的代碼照病史寫的性別、官方不並列的只先勾一個（`by_book.py`，要加新的一組就加在 `_ONE_OF_TWO`）；只有懷疑的診斷時，把病史說的症狀列出來、不先勾（`emergency.heard`）；「PH:」那一行裡會好的病，這次另有診斷時只列出（`by_book.long_over`）。
- 各科寫法的病名都在 `tools/diagnosis_codes/words/names.txt`（先勾）與 `names_many.txt`（只列出）；改完跑 `pack_words.py` 和 `check.py`。
- 細菌（使用者 2026-12-30 定案）：旁邊勾了感染時，MRSA 用 B95.62 勾起來、排在感染後面，其他細菌只列出來；帶菌是 Z22.322，不算感染；沒寫哪裡感染的才是 A49.02（`germs.py`）。
- 「非」「無」開頭的病名（非節段型白斑、無肌病變皮肌炎）放進 `names.txt` 就不會被當成「沒有」；「非感染性葡萄膜炎」這種說哪一種的，列出來問（`phrases._another_kind`）。
- 民眾、期刊、病歷常見的句型（「1.濕疹2.香港腳」「-DM」「不是乾癬是濕疹」「dermatitis, contact」）、異體字和「以前、家人、還沒做」的說法在 `wordings.py`；旁邊真的寫了節段、牙位或部位才成立的縮寫（「PIVD L4/5」「#36 PN」「LW forehead」）在 `levels.py`。規則只換成已經認得的寫法，不直接決定代碼。
- 從文獻與網路整理的 450 個代表寫法在 `tests/data/diagnosis_written_terms.tsv`，長得像、但不是在說病的句子在 `tests/test_diagnosis_wordings_2026_12_29.py`；增加名稱後兩邊都要過，中文只有兩個字的名稱特別容易誤認，加之前先找更長的詞。
- 整份病歷讀完後，`sure.py` 再看一次：整行就是官方名稱的直接用那個代碼；別處寫明型別、左右的補細；不夠確定的改成只列出（`LIMIT` = 0.5，使用者 2026-12-29 定案；急診和皮膚科不用）。
- 改了病名對照，`tests/test_diagnosis_ways_of_writing_2026_12_29.py` 會拿 2,040 個常見名稱和 3,241 行醫囑檢查；要多允許一個時，先確認是官方索引的意思。

程式自己的選擇，要改時看這裡：

- 感冒、腸胃炎這類短期的病也只看最近日期（`notes.py` 的 `_SHORT`）。
- 皮膚科和別科都在用的縮寫放 `catalog.py` 的 `SHORT`：快查先列皮膚科的意思並提示確認，讀病歷列成「不確定」；整張表只有一種意思、而且寫在診斷的位置（A:、Imp、r/o）時才算確定。只有一個意思的放 `SURE`，兩邊都直接用。
- 逗號後面有沒有被否認（`_refused`）：「no DM, HBV/HCV」後面全是病名，算整串都沒有；後面接著別的話（on aspirin）就算不確定；自己有說明的（HTN for 10 years）算有；皮膚科診斷一律算不確定。
- 其他科的病名拼錯一個字母時列成不確定；像兩個不同的字時兩個都列（`_respelled`）。皮膚科的照舊直接改正。
- 其他科的縮寫加在 `shorthand.py`，一科一行；勾選的科別裡只有一種意思、又寫在診斷的位置才先勾，正式名稱表也認得同一個縮寫時兩種都列。兩個字母的只在診斷的位置認。
- 鱗狀細胞癌寫在肺、喉、食道這類器官時用那個器官的癌症代碼（`notes._ORGANS`），不當成皮膚癌。
- 其他公開資料整理出來的縮寫一律不先勾；檢查、單位、部位、醫囑的縮寫（CRP、LE、BD…）在 `specialty.NOT_IN_NOTES`，不當成病。
- 日期（`dates.py`，2026-12-25）：認「2026/12/18」「115/12/18」「12/18」「115年12月18日」「1151218」「12/18/2026」「Dec 18, 2026」「2026/12」。沒寫年份的很像分數、血壓，只認一行開頭的和同一行接著寫的；「1/2 tab」、NRS 5/10、預約日不算。病史有日期、徵候或處置欄沒有時，那兩欄算這一次寫的。
- 最近一次換了診斷，更早的皮膚科診斷就只列出來，即使新的診斷不是皮膚科代碼（皮肌炎、蕁麻疹性血管炎）、還沒確定，或只寫「已經好了」。
- 只是提到的病不算（`phrases._NOT_THE_PATIENT`）：注意、禁忌、同意書、健保條件、誘因、監測、驗什麼、別人或寵物的、貼錯的病歷。
- 縮寫旁邊寫了全名時照全名認：「RA (retinoic acid)」不是類風濕（`phrases.spelled_out`）。
- 受傷（S、T 開頭）：割傷、擦傷、挫傷、動物咬傷目前不從病歷讀，要用搜尋加；蟲咬要寫部位、燙傷要寫第幾度才讀。
- 病名後面的 IGA、PASI、IgE 數值不影響診斷；「HSV IgM」這種感染後面的才當成檢查（`phrases._ANTIBODY`）。
- 「refer RA」「consult DM」說的是科別；「approved for」「also used in」後面是藥的適應症；家人後面直接接病名（「father asthma」）算家人的。
- 「clinically SK, path = BCC」以病理為準，臨床的印象只列出來。「fever subsided」好了的是症狀，不是前面那個病。
- 診斷沒寫部位（`notes._seen_there`）：這一天只有一個皮膚科診斷，徵候欄（沒寫就看病史）又只寫了一處，才用那一處的代碼；寫了兩處、「四肢」「generalized」都不猜。
- 只寫「pruritus」而且沒有別的皮膚科診斷時帶 L29.9。
- 「s/p RT」「RT 25 fx」的 RT 是放射治療，不是右邊；「s/p RT knee surgery」才是右邊（`notes._RADIATION`）。
- G6PD 缺乏症、蠶豆症沒寫貧血時是 D75.A；寫了貧血才是 D55.0。
- 太容易和一般字混淆的縮寫不認（`_NEVER`）；病歷寫法和診斷碼快查的意思不同時用 `_IN_NOTES`（例如 DM 是糖尿病，不是皮肌炎）。

寫入的保護：三個大欄位和 12 格診斷欄的排列完全符合才會寫；每打一格前重看病歷有沒有變；要讀回來而且 ICD-9 有帶出來才打下一格；F12 可中止。認不出欄位時，紀錄檔會有一行「[診斷碼] 認不出欄位」，列出欄位種類與位置（不含內容），HIS 改版時照它調整 `find_memos`、`find_pairs`。

輸入時不動滑鼠：把游標放進那一格、全選、直接送字（`his_diagnosis._type`）；放不進去或讀回來不對，才改成點那一格再打。

院內已確認（2026-12-23）：認得出欄位，打完按 Enter 後 ICD-9 會自己出現。**還要在院內確認**：不動滑鼠的新寫法；若紀錄檔出現「不能直接輸入，改成點那一格」，表示 HIS 不接受，仍會照舊完成。

## 點一節門診預約掛號（2026-12-23）

- 入口：總覽（本週或上方選的未來週次）點醫師，右邊清單再點一節。畫面在 `src/main_window/booking_dialog.py`，連線在 `src/cmuh_common/booking.py`。
- 使用者定案：在程式裡輸入身分證或病歷號和生日（月、日），核對後由程式送出。核對頁按 Enter 不會送出。院方明白回覆沒掛到（或根本沒送出）時，可以按「回去修改」再送；不確定有沒有掛到時不能再送，免得掛兩次（2026-12-30）。
- 打開視窗時會重新讀院方網頁（`reg52.cgi`）確認這一節還能掛；欄位和送出網址照院方表單（總院 `reg02.cgi`、東區 `fh1/reg02.cgi`）。其他院區和視訊診要到院方網頁掛。
- 只有院方回覆「預約掛號成功」，而且日期、時段、醫師代號都和送出的那一節相同、也有掛號號碼時，才顯示「掛號成功」（`booking.ticket`；2026-12-23 使用者第一次實際掛號時的格式）。差一項就照原文顯示，由使用者判斷。院方回「掛號失敗 !! 錯誤原因:重複掛號...」時顯示原因（`booking.refusal`）。
- 額滿、止掛的診在打開視窗時就說明，不讓使用者填資料。連不上院方時（`booking.Unreachable`）留在同一頁，「下一步」變成「再確認一次」，打好的資料不清掉。
- 查詢或取消掛號（2026-12-24 使用者定案）：在程式裡輸入證號和完整生日，程式打開院方網頁、把四格填好；「我不是機器人」、送出查詢、選哪一筆取消，都由使用者在院方網頁按。**不可以由程式直接送 `reg22.cgi` 或代按驗證，那等於跳過驗證。**
  - 畫面在 `src/main_window/records_dialog.py`，填表在 `src/cmuh_common/browser_form.py`（輔助功能介面，不模擬鍵盤）。網址和四格的名稱都要對才填；院方改版時會顯示「這次沒有自動填好」，改 `records_dialog._check` 裡的名稱。
  - 瀏覽器用無痕模式和 `%TEMP%\cmuh_form_*` 臨時資料夾，關掉就刪；主程式先關掉的，下次使用時清掉。
  - 院方的備用簡易網頁 `service_main_b7.htm` 不能用：它的檢查程式檔是 404，按「確定送出」沒有反應（2026-12-24 查）。
- 額滿那一節的實際人數：院方網頁（`reg52.cgi`）只寫「已額滿」，原始碼裡也沒有數字（2026-12-24 查 14 位醫師）。所以顯示的是額滿前最後讀到的人數（`last_counts.py`），看診當天改用門診動態。
- 病人資料不存檔、不寫紀錄。院方表單本來就用網址帶資料，所以不可改用會記錄網址的連線元件，也不可關閉憑證驗證。

## 總覽的「看診中」（2026-12-24）

- 門診動態有設定的診間一叫號（`clinic_tab._is_called`），總覽那一列就用深藍字寫「看診中」；額滿、止掛、將滿、達門檻接在後面。以前要過了該時段的結束時間才會寫。
- 沒有在門診動態設定的診間不知道有沒有開始，照舊只寫人數。格子太窄時先拿掉「・」後面的字。

## 總覽的樣子（使用者定案 2026-12-24）

- 週日打開就從下一週開始（使用者 2026-12-27）：標題寫「下週」「2 週後」，按鈕和未來週次跟著往後一週（`week_choice.first_week`）；過了半夜變回「本週」。醫師面板仍從今天算起。
- 顏色很少：紅色只給止掛、額滿、達門檻（標籤和人數），深黃是「差 N 人」（離門檻 10 人以內），深藍是今天和看診中。還掛得進去的是黑色粗體，掛不進去、休診、已結束的姓名退成灰色。沒有醫師色條、整列底色和直線；標籤「達門檻」是深紅底白字，因為院方還沒停掛、可能要處理。
- 只有在設定開了止掛提醒的醫師才有「差 N 人」和「達門檻」。
- 日期右邊的「N 診可掛」：那一天有一診的人數不是最近查到的、或沒有數字，就不寫，不猜。
- 試過在月曆上方加一行「要留意」（列出快滿和達門檻的診），使用者看過後決定不要（2026-12-24）。
- 視窗最下面的狀態列拿掉了：熱鍵說明在左邊「熱鍵可用」下面，高度不夠或選單縮窄時收起來，滑鼠移上去才顯示；`status_text` 的訊息在同一個位置顯示 8 秒（`hotkey_status.message` 決定哪些不必寫）。

## 接駁車資訊頁（2026-12-23）

- 畫面在 `src/main_window/shuttle_page.py`，時刻表和推算在 `src/cmuh_common/shuttle.py`；左側值班上面的一行是 `sidebar.ShuttleLine`。只照時刻表推算，沒有車子的實際位置，也不連網。
- 使用者定案：先顯示總院出發；剩 5 分鐘變黃、3 分鐘變紅；資訊以院方公告為準；不做開車提醒和走路時間。
- 「整天發車時間」照電腦的日期選平日、週六或週日（使用者 2026-12-23）；每次打開這一頁、換路線或過了半夜都回到今天。今天的車都開走後整張變淡。
- 院方改時刻時：改 `shuttle.LINES`，再更新 `CHECKED`。來源是官網「院區分區接駁」、市立醫院「總院線班次」圖、培德醫院「交通資訊」。
- 總院 ↔ 急重症中心，官網只寫首末班和每 10–25 分一班；逐班時間照兩端站牌（使用者 2026 年 6、8 月拍的照片），頁面上有註明。站牌換新時改班次和 `Line.note`。
- 國定假日也照星期幾的班次，不另外處理：國定假日照常開診（使用者定案 2026-12-25，取代原本的「假日請確認」）。
- 版面（使用者定案 2026-12-24）：時間看板在左上角、用深藍色，下面是停靠站和整天時刻；路線圖和全部路線在右邊，1920×1080 滿版（`_WIDEST`）。每一塊的高度跟著視窗分配（`ShuttlePage._share`），1920×1080、1366×768、1280×1024 都不用捲動，最後一列不會被切掉；小工具和休閒模式仍維持較窄的寬度。
- 路線圖的底圖、路線、牌子和圓點由 `shuttle_art.py` 用 Pillow 畫成圖片，線條才平滑；同樣的圖只畫一次（`Pictures`）。使用者定案 2026-12-24：不要大樓圖示；圓點不看 Windows 的「動畫效果」設定，院內電腦多半關掉，但圓點仍要走。
- 路線圖（`shuttle_map.py`）是示意圖：院區各棟的位置在 `_CAMPUS`、各院牌子在 `_PLACES`，院區裡怎麼走在 `_INSIDE`、
  從哪一棟出去在 `_EXITS`。停靠站改了、出現新的相鄰兩棟時要補 `_INSIDE`／`_EXITS`；測試會檢查每條路線畫得出來、不壓到樓名、牌子不重疊。

## 開程式與換頁的速度（2026-12-23）

- `ttk` 的圖片外框是用小圖一塊塊鋪滿的。整頁大的卡片用按鈕大小的底圖，每畫一次要 20 毫秒；改用 480×320 的底圖後約 1 毫秒，畫面逐點相同（`ui_widgets.card`）。新的大面積外框也要用大底圖。
- `updater` 等真的連線才載入 `requests`：設定頁和排班程式只用到它的幾個函式。
- 使用者 2026-12-24：看板右邊是「路線鐘」，外圈的圓點就是秒針，顏色固定，不跟著倒數變紅；「接著」那一排只寫時間。停靠站的圓點是剛開走那一班大約的位置（`shuttle.on_the_way`、`ShuttlePage._go`）：院方有公布各站時間的照公布的，其他照 `Way.ride` 推估的車程慢慢走，沒有車在路上時不顯示、不動。使用者說車程不用很精確，覺得不對就改 `ride`。路線圖上的圓點只是好看，照舊一直跑。
- 接駁車頁排版時會連續改大小，等排好再畫一次（`ShuttlePage._soon`、`_drawn`）；閒置時先照打開後的大小畫好（`_next_size`），打開時直接用。
- 試過但沒有採用：改啟動檔省下 `main.py` 約 0.13 秒的編譯（啟動檔關係到每台電腦能不能開程式，不值得冒險）。
- 量測：`tools/ui_preview/perf.py`，新舊兩份副本交錯執行再比。

- 接駁車頁第一次打開時先畫左邊（倒數、停靠站、整天時刻），右邊的地圖和清單緊接著畫；畫一次要載入十幾種中文字級，一口氣畫會卡住 0.3 秒（2026-12-26）。試過先把字型都載入、或少量幾種字級，都沒有變快，不要再試。
- 休閒頁的小圖畫一次就存在 `assets/tiles`（`picture_store.py`）；檔名帶著畫圖程式的內容代碼，改了畫法會自己重畫。整個資料夾刪掉也沒關係。

## 更新人數與診斷碼快查的速度（2026-12-23）

- **連線逾時以前沒有生效。** `urllib3` 用位置參數把 `timeout` 傳給 `create_connection`，`main._create_ipv4_connection` 只從關鍵字找，所以連不上的主機每次等作業系統的 21 秒，換姓名寫法再試一次就是 42 秒（執行紀錄裡東區、惠盛的中位數正是 42 秒）。現在照設定的 2 秒放棄，`socket_options` 也一併套用；連不上時不再換寫法重試（`reg52_fetch._unreachable`）。
- 用紀錄裡的時間模擬 14 位以上醫師、三位遇到連不上的分院：一輪由約 132 秒降到約 15 秒。把分批改成連續排隊只再省約 3 秒，沒有採用；同時對院方的連線數不變。
- **沒有開診不是查詢失敗。** 所有來源都有回答、又真的沒有任何診時，算是查到了，不再標成舊資料，也不再每輪重查三遍。有來源沒回答，或上次還看得到今天以後的診，仍照舊當成沒查到並保留原來的人數。
- 更新時右上角寫「更新中 8/14」，結束換回更新時間。
- 診斷碼快查先畫好視窗才開始讀代碼。以前兩件事同時做會互相搶，視窗要晚將近一秒才出現。整理代碼改用整串取代，內容逐字相同（`tests/test_diagnosis_speed_2026_12_23.py`）；第一次搜尋要用的表在背景先算好。
- 閒置時主程式約用一個核心的 0.3%，不需要再調整。

## 同一件事不重複做（2026-12-31）

使用者要整個專案更輕、更快，功能不減。這一批都是「做一次就夠」；`tests/test_lighter_2026_12_31.py` 只數次數，不比秒數。

- 檢查更新：裝好的那一棵一輪只找一次（`_installed_src`）；拿到寫入鎖以後重新找，不沿用下載前的答案。
- 找程序：先看名字，再問父程式或命令列。psutil 每問一次父程式就重列整台電腦，幾百個程式要好幾秒。
- 資源紀錄：直接問 Windows（Toolhelp），不開 PowerShell；命令列只讀 Python 的。
- 打卡狀態：查完就關隱形 Chrome。先從共用位置拿走、再公布結果、最後才關，馬上再查不會拿到正在關的。真正打卡的 Chrome 沒有改。
- 燈號歷史：同一格、同一天、同一個號碼不再寫；整格都過期的每天清一次。
- 收信的憑證設定留著用，6 小時重讀一次；伺服器憑證照樣檢查。
- 會診與打卡給設定視窗看的紀錄只留文字、最多 500 行；檔案紀錄不變。
- 浮動視窗：樣子沒變就不重建，每 5 分鐘仍整個重畫一次。
- 自動排班時這支程式的優先等級低一級（`platform_win.giving_way`），做完、取消、出錯都會恢復。
- `OPENBLAS_NUM_THREADS=1` 和名單的壓縮字典：省的是向 Windows 登記的量，實際用到的記憶體沒有差。

## 診斷碼字典省記憶體，看不到時停下動畫（2026-12-31）

- `dxcodes/compact.py`：存檔時把 `Reader` 的大字典接成整塊文字，讀回來直接用；規則和答案不變。`Reader` 多了新的大表時，在 `compact.reader` 加一行就好，不加也能用，只是比較占記憶體。
  改這裡一定要拿新舊兩版跑同一批病歷，逐字比對。
- 更新後重新整理交給另一支沒有視窗、低優先的程式（`saved._elsewhere`），做完就結束；有人按 F6 或打開快查時（`saved.hurry`）改回一般優先。
  開不成、太久、做壞了，都照舊在主程式裡整理。`book.later` 會在畫面執行緒跑，裡面不可以拿 `_MAKING`，會和背景互相等。
- 沒有人按過 F6 的電腦（沒有 `diagnosis_kept.json`）只把檔案準備好，不讀進來；第一次按 F6 就放一個空的，下次開程式會先讀。
- `window_cover.covered`：上面有「一個」實心視窗把整塊完全遮住才算蓋住；半透明、裁過形狀、Windows 藏起來的、問不出來的都當作看得到。
  不要改成 `WindowFromPoint`：顯示卡軟體有看不見的全螢幕浮層，會誤判成一直被蓋住。
  位置一律在 `_true_pixels()` 裡問：兩個螢幕縮放比例不同時，Tk 給的數字和視窗外框不是同一種點，混著比會把看得到的當成蓋住。
- 接駁車的圓點和鐘面被蓋住時停下，每半秒看一次；整分的倒數照樣更新。小蟎只在 30 分鐘沒有人用電腦、每一隻都睡著時，才改成半秒看一次。
- 「縮寫速寫」頁先在空檔建好，條件是清單已經確實讀到；沒讀到時先建，會把預設清單當成使用者的。

## Excimer 舊病史日期換行辨識（2026-10-06）

近期 UVB 與過久的 Excimer 同時存在時，Excimer 的 `on` 與日期若被 HIS 實際換行分開，舊的逐行辨識會把它當成無日期的 Excimer，觸發跨欄位歧義。日期同行的原案例已能正確辨識；本次另修正日期續行，僅在分流副本接回明確相鄰的 `on`／日期，不改病歷的換行與內容。

沿用既有「超過兩個日曆月」的舊照光分流條件；近期、未標日期、無效日期、空行、其他照光項目及不確定的後續治療仍保留原本保護。正常 UVB 劑量與次數更新規則不變，過久 Excimer 與其他病史保持原文。匿名回歸涵蓋日期同行／換行、LF／CRLF／CR、同欄／不同欄及 F1–F3 寫入核心；並驗證近期或未確認的 Excimer 不會被當成過久病史。這不是院內實機驗收。

照光次數 1000 以上（使用者 2026-12-25）：先跳出「次數 N 是正確的嗎？」，按「是」才照平常的規則更新，按「否」處置一個字都不改；同一次有兩個不同的大次數就各問一次。五位數以上不是次數，直接停下。門檻是 `uvb_dose.MAX_COUNT`，回歸為 `tests/test_uvb_big_count_2026_12_25.py`。

照光卡號與療程（使用者 2026-12-30）：F2 自動填卡號並決定療程 2 或 3，F3 和 F2 完全一樣。資料來自醫師自己打開的「醫師上次」：
主程式每 0.25 秒看一次那個視窗在不在，開著才直接讀 HIS 記憶體裡的清單（`his_visit_history.py`，只讀），記住最後一位病人的皮膚科紀錄，
最多一小時、不寫檔。規則在 `decide`：取最近一筆療程 1 的卡號；跨年沿用去年的；距離第一次照光超過兩個月就不能再用；
Excimer 自費、沒有卡號，不算第一次；第 2～5 次是療程 2，第 6 次是療程 3。
按 F2 時（`photo_course.py`）病歷號要和主畫面相同才採用；沒開過清單、清單被「相同醫師」「不含療程」過濾、該開新療程或看不懂時，
在改劑量之前問醫師療程 2 還是 3，卡號留給醫師填，按取消就什麼都不動。卡號欄已有內容不覆蓋，寫完和輸入醫令後各讀回一次。
2026-12-30 診間實測：清單打開之前 HIS 記憶體裡沒有卡號，關閉後也讀不到；開著時內容與畫面一致。
主畫面可能同時有好幾個標籤寫著不同病人（2026-12-30 診間第一版因此認不出人）：清單一打開就記住主畫面哪幾個標籤寫著這位病人，
按 F2 時這些標籤每一個都還寫著他才算同一位，少一個（改了、不見了、讀不到）就改問醫師。沒看到清單打開那一刻、
同一個清單換了病人、或讀完清單時主畫面和剛打開時不同，就要主畫面只有一位病人才算。
HIS 改版後若每次都跳出詢問，看 `automation_ui.log` 裡「[卡號]」開頭的原因（只有標籤數量，沒有病歷號）。舊的截圖辨識已移除。

F9／F10 同意書的速度（使用者 2026-12-30）：209 次紀錄裡每次約 1.8 秒是程式固定停頓，改成 `his_consent.py` 的確認：HIS 做完手上的事
就往下走；選項讀回來確認、片語欄位要有字。沒有確認到選對項目、分頁被換掉、欄位清不掉、片語是空的、HIS 逾時沒有回應，都停下、不送出。
HIS 改版後若每次都停在「選項目」，看紀錄檔有沒有「讀不到選項有沒有選到」。跳過片語視窗、直接填文字的做法沒有採用：只再省約 0.3 秒，內容卻可能和 HIS 帶入的不同。

補審重現並修正兩項邊界：已完整辨識為 OMP 的後續病史日期不再決定 Excimer 新舊；只使用相鄰 Excimer 日期續行判斷。分行邊界與原辨識一致，僅 CR／LF；其他控制字元不能當成空行而隱藏未知續行醫令。回歸也核對 F1 分流及原文保存。未知病史格式仍保守保留歧義，不猜測治療是否重啟。

可重跑：

```powershell
python -m pytest -q tests/test_phototherapy_wrapped_history_2026_10_06.py tests/test_uvb_dose.py tests/test_uvb_golden.py tests/test_uvb_dose_safety_2026_07_25.py tests/test_uvb_excimer_multi.py tests/test_uvb_undated_multiline_2026_09_09.py tests/test_main_his_write_transaction_2026_09_25.py tests/test_main_his_memo_port_2026_09_24.py
```

院內仍須核對實際欄位內容、顯示版本及更新後劑量／次數；遇到真正同時有效的 UVB 與 Excimer，歧義保護仍適用。此修正的獨立 Opus 審查／精確 SHA 交付狀態以提交 trailer、後續 audit 與 CI 證據為準，不由本文宣稱審查結清。回退沿用本文件的整包回退流程，保留最新設定及操作帳本。

## 分院查不到時的處理（2026-12-24）

- 東區（`fh1`）與惠盛（`hs1`）改向 `https://appointment.cmuh.org.tw` 查詢。原本寫的是同一台主機的 80 埠，
  院方已不開放，每次都逾時；東區靠主院網頁補得回來，惠盛的診則從來沒有出現過。
- 分院頁面的週表在、但一節都沒有，是「目前沒有開診」，不是查詢失敗（`reg52_contract._has_blank_week`）。
  以前會算成失敗，三次後同一分院的其他醫師也跟著暫停查詢。
- 分院真的沒有回答時，`appt_utils.keep_last_known` 留著上次查到的診並標成 `unconfirmed`：總覽用淡色顯示人數，
  右上角寫「某分院這次查不到」，10 分鐘後再查。有這個標記的人數不會寄止掛提醒；本院的提醒不受影響。
- 分院的診間寫成「(303 診)」，中間有空白；`_RE_ROOM` 現在讀得到，止掛提醒信會寫出診間。

## 2026-12-24 補審後改掉的行為

2026-12-22 至 24 之間因審查額度不足而先上線的 PR，這次補審後逐條查證，屬實的一起修正。會影響使用者看到的部分：

- **照光**：`maintain dose` 後面又寫減量（decrease、reduce、減到…）時停下來，不再照原劑量推進日期和次數（使用者 2026-12-24）。
- **診斷碼**：家族史即使寫 (+) 也不先勾；縮寫不分大小寫都照勾選的科別；
  F6 不辨識病人，由醫師自己看（使用者 2026-12-24）；只比對病歷三欄和診斷欄的內容有沒有變。全部帶入之後不再跳右下角的提示，沒有全部打成時才跳（使用者 2026-12-24）。
- **值班打卡**：最後一張打完就結束，當掉重開也不再多打；登入太久、07:00 前打不完一組時不按；
  同一晚已經有別的班的上班紀錄時不補下班，請使用者用補登處理；自己打的上班滿 30 分鐘就認得，下班離上班不到 6 分鐘會通知。
- **固定打卡**：醫院的鐘比較慢、紀錄落在時段之前時，通知會寫明不會再按，請使用者自己確認。
- **帳號與名單**：打卡帳號存檔失敗時清單會還原，不會在之後存別的帳號時一起寫進去；醫師名單刪光時不能存檔。
- **門診動態**：每一則「已清除」提示只復原它自己那位醫師；統計檔讀不到時不寫回，免得蓋掉別人的紀錄；
  前一節還沒看完時，時段欄寫的是前一節；開診前的舊人數會標成舊資料；程式開著過夜，不會拿昨天的人數當今天的。
- **熱鍵**：右下角的提示先收好（最多等 1 秒）才開始操作 HIS。
- **紀錄檔**：照光那一行只留劑量用得到的字，其他病情換成 □；只留看得出是日期、劑量、次數的數字，其他每一位換成 #（`debug_privacy.phototherapy_lines`）。
- **小遊戲**：大老二、撿紅點接回來時用自己的規則；存檔失敗下次會再試；麻將、橋牌換下一局後關掉，累計分數還在。

沒有照改的：F8 不再檢查舊的「點座標偵測」視窗，因為那支程式已依使用者決定整個移除；止掛提醒仍用姓名對應醫師，
院方名單裡目前沒有同名的醫師；F6 的「最近一次」只看認得出診斷的日期，否則回診只寫 improved 的病人會少勾診斷。

## F4 醫令選單（2026-12-24）

- 按 F4 跳出清單，可以勾好幾個（數字鍵 1–9 或滑鼠），按「帶入」才開始輸入，照清單由上到下一個一個打。原本 F5 的 KOH 併進來，F5 不再使用。
- 清單在「設定 › F4 醫令」，存在 `threshold_settings.json` 的 `order_menu`；看不懂或空的時候用 `settings_defaults.ORDER_MENU_DEFAULT`。KOH 的代碼是 13017（使用者確認）。
- 輸入仍然走「醫令 → 代碼輸入」（`his_input._script_code_input_adaptive`）。多出來的保護在 `his_orders.py`：
  F4 不辨識病人，由醫師自己看；選單開著的時候病歷三欄的內容變了就不輸入；第二個之後只打進和第一個同一欄的空格；HIS 跳訊息時等醫師回答；有一個沒打成就停，並列出哪些已送出、哪些還沒。讀不到病歷三欄（例如不在「基本」頁）就不開選單；送碼時只認比對過的那個主視窗；等醫師回答時 HIS 被關掉就停。
- 沒有回讀，也不跳完成的提示（和 F6 一樣）；醫師存檔前要看一眼。沒有全部打成時才跳提示。
- 院內要驗收的：連續輸入兩個以上時，HIS 按完 Enter 之後游標停在哪裡。停下來的話，系統日誌的
  `[代碼輸入] 等不到同一欄的空格` 那一行有兩格的位置與寬度（不含內容），照它調整。

## 排班的顏色與按鈕（2026-12-26）

- 人名不用顏色。一線是深藍牌子、三線是淺藍牌子；滑鼠指到上面的人名，月曆才亮出他的每一班。紅色只給假日和錯誤。
- 不常用的「報告」「清除未鎖定」「重算累計差」收在「更多」。日排班的「取消排班」只在排班中出現，「鎖定/解鎖選取」只在列表出現。
- 警告裡的日期是藍字，點了會捲到那一天並框起來，框線留到點月曆或別的警告為止。月曆日期旁的圓點是那天有警告（`common.alarms`）；寫一整週的不標，不然那週每天都有。

## 值班定時打卡：分段與多個帳號（2026-12-30）

- 一班可以分好幾段（`duty_plan.Part`）：第二段起從「上一段最後一次下班」過多久開始，或指定幾點。前者照網頁上實際的紀錄算，上一段晚了就跟著往後；兩種都不會早於上次下班後 31 分鐘。
- 一個帳號一個 `DutyClock`，由 `duty_group.DutyClocks` 管，最多 12 個。進度檔第一個是 `duty_clock.json`，其他是 `duty_clock-2.json`…；結果是 `duty_last*.json`，帳號只留末兩碼。
- 瀏覽器只有一個，值班打卡自己先排隊（`_in_turn`），所以平常的自動打卡最多只等一個帳號；輪到時會再看一次是不是快到固定打卡的時間。
- 上次分幾段存在 `duty_parts.json`，不含帳號密碼。

## 會診程式的首頁（2026-12-26）

- `consult_glance.glance` 只看執行紀錄、寄送帳本和 `consult_notified.json`，都沒有病人資料。沒把握的一律說「不確定」。
- 「今天新會診」是 `consult_notified.json` 的 `today`，每次更新基準時累加；剛安裝時清單上原有的不算。舊檔沒有這一欄時寫「—」，不寫 0。
- 偶爾一次沒讀到清單、但不久前才成功過，只用黃色提醒；太久沒讀到或清單看不懂才是紅色。
- 「立刻查一次」只通知背景程式，不存設定；背景程式沒開時會直接說。

## 手動改班的提醒（2026-12-27）

- 手動改班先存進去，再比對這次多出來的問題；原本就有的不說。有問題才跳出卡片：照改、復原、週末或連假時「整個連休都給他」、「看可以跟誰換」。
- 規則在 `roster/manual_check.py`，只讀資料、不改班表：`new_problems` 比對改之前和改之後，`swaps` 找一對一換班後不會多出問題的人。
- 復原、連休和換班都走 `RosterService.set_cells`：全部寫成功或全部不寫；格子在這段時間被別人改過就不寫，請使用者重新看一次。
- 教學排班改完一格或排完時，`roster/overlooked.py` 另外提醒漏看的事（2026-12-31）：照光或治療室沒有排人、同一人早上下午都排切片、
  國定假日還排了人、門診表沒有的診還排了人。一律只提醒，不擋存檔和定稿。人手不夠時照原本的規則先排照光，不當成漏排。
- 週末切片若是使用者自己指定的（`_biopsy_overrides`），不再說「和值班的人不一致」。
- 排完會寫「已確認沒有更好的排法」或「時間到了先停」：值班看 `SolveResult.proven`（第二輪調整沒跑完就算沒有確認），教學看 `overlooked.how_sure`。

## 三個視窗共用的儲存列與打卡首頁（2026-12-27）

- 主程式設定、會診、打卡共用 `ui_layout.SaveBar`：有修改才出現「儲存」「捨棄修改」；只能看的分類不顯示，但別處有修改還沒儲存時每一頁都看得到。
  會診的「儲存」不再關掉視窗，背景程式會自己讀新的設定。
- 「院外模式」「監看」撥了就生效並存起來，只寫自己那一項；設定檔讀不到時不寫，會說下次啟動會變回原來的。
- 打卡首頁的內容由 `clock_glance.today` 決定，只看 `clock_state.json`：有確認紀錄才寫「已打」，其他一律寫「還沒看到紀錄」或「沒有確認到」。
- 打卡的設定視窗開著時背景不會打卡，所以忘了關時會自己關：5 分鐘沒動作，有勾的時段已經到了就縮短為 1 分鐘。有修改還沒儲存時不關，只通知一次。

## 再選細一點，和診斷碼的本機快取（2026-12-27）

- F6 和 F7 的視窗裡，還可以更細的那一列有「再選細一點」，照官方分類一層一層選；選了才換，可以改回來，不會自己換。選項由 `dxcodes/finer.py` 從代碼本算出來，病名裡已經知道的（左右、第幾型）不再問。
  F6 整個視窗都是英文為主、中文為輔（使用者 2026-12-30）：六格和清單是英文在上、中文小一號在下（`diagnosis_cells.Name`），搜尋結果和「再選細一點」是中文放旁邊；沒有英文的只寫中文。「取代…」只寫中文，因為位置窄。共同的開頭只寫一次（`finer.shorter_english`，只在逗號、of、with 後面切），不寫「initial encounter」那一段。
- 螢幕大小（使用者 2026-12-30）：診間和治療室都是 1920×1080；只有照光專用的電腦比較小（1280×1024 或 1024×768，待確認），改版面時兩種都要看。小螢幕：總覽的大視窗每個時段一樣高、最多四列；放不下的小視窗照那一週人最多的那一天分配（`calendar_view.share`），診間號碼放不下時字縮小一級。
  門診動態的診間那一欄至少放得下輸入框（從兩個大數字的欄位借），休閒頁小蟎的六顆按鈕排不下就分兩排。
- 整理好的診斷碼存在 `settings/cache_dxcodes.bin`（壓縮後約 15 MB，沒有病人資料），用到哪一段才讀。準備時間由 3 秒多降到約 0.1 秒，閒置記憶體由約 174 MB 降到 50–70 MB。
- 檔案的鍵是所有診斷碼程式檔的雜湊：程式一更新就自動重做。讀回時核對每一段的雜湊和允許的型別，有任何不對就照原本的方式重新整理，不會用壞掉的檔案。要排除問題時直接刪掉這個檔案即可。
- 判讀的規則寫 `quick.rule(...)`，不要寫 `re.compile(...)`：用法相同，第一次用到才編譯。開程式一陣子後 `Reader.warm_up` 在背景讀幾句編的病歷，把常用的先準備好。
- `quick.once` 讓同一份病歷裡同樣的字只算一次，讀完由 `sort_out` 清掉；只能用在答案只看那幾個字的函式。
- 搜尋用的表由游標進到搜尋欄時開始在背景讀，讀好之前畫面照常可以用。**`Book.prepare` 不可以加鎖**：背景收垃圾時可能要主執行緒放掉視窗的東西，兩邊會互相等而卡死（`tests/test_diagnosis_quick_2026_12_29.py` 會抓）。
- 糖尿病是第幾型只由 `notes._diabetes_type` 決定；病歷和 F6 結果不一致時先看這裡。

## 出問題時照實說（2026-12-28）

- 門診燈號：連不上時最多拿 5 分鐘內的舊頁頂著，畫面寫那一頁的時間和「連不上」，不能寫成現在；舊的不存檔、不學看診速度、不算「看診中」。
  每間診間各記各的（`clinic_tab._THIS_READ` 是每條執行緒一份），不可改回掛在主視窗上。退避最久 2 分鐘。
- 總覽：本院沒回答的醫師先試 3 次，之後每三輪（約半小時）再查一次，不等三小時的全部更新（`shell._doctors_to_retry`）。
- 自動重新開啟（更新、釋放記憶體）前先問 `main_window/unfinished.py`：掛號視窗在用、設定還沒存、有小視窗等人回答時就等，並說一次在等什麼。
  新的對話框會收使用者打的字時，要覆寫 `PageDialog.in_use`。
- 排班：有人可排、卻還有日子空著的那一線不能定案（`service._empty_days`；使用者定案）；沒有設定三線人員時不檢查三線。清空一格會跳出「復原」。
  還沒定案的匯出，標題有「（未定案）」。測別的定案規則、月份沒有排滿的測試檔用 `sparse_months` fixture。
- F6：選好更細的代碼後游標要離開那段字，否則再按 Enter 會改回去；細選還開著時 Enter 不帶入；視窗出現 0.3 秒內的 Enter 不算；
  連著打數字再打小數點（ICD-9）會進搜尋欄，並還原剛才誤勾的。視窗關掉要拿掉搜尋字的 trace，不然整本代碼留在記憶體。
- 診斷碼搜尋：前面的 r/o、susp 先拿掉；`l leg`、`rt arm` 是左右；「燙傷」先問幾度。常見錯字放在 `dxcodes/words.py`，讀病歷也用同一份。
- 值班：院方回的不是查詢頁（維護公告、空白頁）算查詢失敗，會再查；只有真的查詢結果才記一小時（`duty_query._is_query_page`）。
- 門診燈號：早上看板還是上一次門診的樣子時，那個人數不記成今天的（`_update_reg64_public_cache` 要放在「早晨殘留盤面」的判斷後面）。
- 排班同步：連得上、只是另一台先存了，狀態是 `behind`（「另一台也改過，下次存檔時合併」），不說成連不上；兩台改同一份才是 `diverged`。
- 打卡：設定視窗開著時首頁是黃的「關閉視窗才會開始打卡」；設定檔壞了馬上通知，連續 5 次讀不到也通知，每天一次（`clock/bad_config.py`）。

## 排班：改班、看警告、看結果（2026-12-28）

- [2026-12-30 使用者] 月曆的樣子不改，只修細節：已經開始排的月份空著寫紅字「沒有人」，當天請假、鎖定用字寫在名字後面；
  學員頁的照光、治療、切片各一個淡色（`common.OVR_STYLE`）；梯次用開始的日期稱呼；自動排班的結果寫「5 → 6」和誰多誰少。
- 值班月曆是 `ui/duty_board.py`（沒有色塊；一線、三線、切片的字每週只在最左邊寫一次）。學員那一頁照舊用 `month_board.py`。
- 點一天會列出可以換誰（`ui/pick_card.py`，名單由 `manual_check.people` 算）：可以直接換、兩個人對換、換了會多出問題。週末整塊一起換；要只換一天，按「只換 M/D」。
  先點人名再點日期的做法還在。
- 警告分三組（`ui/warning_list.py`）：一定要改（不改不能定案）、請看一下、只是告訴你（先收著）。每一句的分組和同類寫在 `notes.Note`；`Note` 就是文字，存檔、報告、比對都和以前一樣。
  某一天沒有人值班屬於「一定要改」，不能定案。
- 結果和預覽先給表格（`result_tables.py` 整理、`ui/result_window.py` 畫），原本的整份文字按「看完整的計算過程」才出來。存進月檔和 PDF 的仍然是整份文字。
- 「重排 → 盡量不動別人」（`DaySolveInput.near`）：前面每一關的目標和順序都沒有改，只把最後一關從「平均分散」換成「和現在的班表差最少」，並且不再另外平均診間和日子。
  所以每個人的次數一樣排到最好；多一個人請假時，虛構月份大約動 4–22 個人次（整月重排是 73–240 個）。
- 改一格不再等 git：檔案當場寫好，git 記錄在背景做（`GitSyncStorage(commit_behind=True)`），關程式、同步、匯出前一定先補完。

## 打開得更快、排班先給一份（2026-12-28）

- 第一次打開主視窗：還縮在工作列時就照上次的大小把月曆排好（`window_memory._lay_out_hidden`），打開時不必排兩次。大小存在 `main_window.json` 的 `inside`。
  打開後的畫面必須和以前一樣，改這裡要新舊各拍一張比對。
- 自己點圖示會直接打開視窗；Windows 開機自動啟動（上一層是工作排程）和背景重啟照舊縮著。要求系統管理員權限時會換一個程序，所以先把 `--by-task` 記在參數裡。
  程式已經開著時再點一次圖示，會把原本的視窗叫出來（`platform_win.bring_up_window`）。
- 先建好接駁車、小工具、休閒三頁：要等視窗打開過才做，縮著時建了沒有用。
- 按鈕、勾選框的小圖存在 `settings/cache_widget_pictures.json`（`ui_widgets._Drawn`）。程式改過、螢幕縮放不同、內容對不起來都會重算，刪掉也沒關係。
- 常常更新的小檔案（看診紀錄、小工具設定）合併著寫（`merged_json.py`）：最多晚 5 秒，關程式和重啟前一定寫完。人數寫進資料庫改在背景（`sqlite_cache.save_soon`）。
- 查打卡用的隱形 Chrome 十分鐘沒用就關掉，每 5 分鐘看一次（`clock_status.close_idle_status_driver`）。
- 總覽還是舊資料時，標題列寫資料的時間和「更新中」。
- 紀錄檔的「[速度]」：打開程式到準備好、第一次打開視窗、第一次打開每一頁各花多久。有人說慢時先看這幾行。
- 中文字先畫好（`glyph_warmup.py`，2026-12-29）：每頁用到的字記在 `settings/cache_glyphs.json`（排班程式是 `cache_glyphs_scheduler.json`），
  只有不重複的單字；下次開程式時先在背景請 Windows 畫過。總覽的字在載入程式時畫，其他頁的等視窗打開後慢慢畫——一次全畫反而更慢。
  `set_dpi_awareness()` 一定要在它前面，否則 125 % 以上的螢幕會模糊。使用者打的字、表格和另開的視窗（可能有病人資料）都不記。
- 連線套件（requests、bs4）在視窗打開後才由另一條執行緒載入，載好才開始查人數和打卡（`deferred_initialization`）。
- 關診、沒有診、還沒開診的診間約五分鐘問一次；開診前後 45 分鐘和看診中照舊每分鐘（`clinic_tab._nobody_is_seen`）。改診間設定會馬上重問。
- 每台電腦檢查更新的時間固定晚 0–20 分鐘（`update_policy.check_times`），不會全院同時下載。啟動檔寫的三個紀錄檔超過 1 MB 只留最後一半（`root_tidy.cap_logs`）。
- 教學排班（`roster/day_search.py`）：依序用三種找法，第一份幾秒內出來，之後在背景找更平均的；分數照原本的優先順序比，只會換成更好的。
  按「就用這一份」拿目前最好的；按「取消排班」什麼都不留；時間到了留最好的一份。最後一種找法和以前完全相同，不可改它的參數。

## 診斷碼：會勾錯的先修（2026-12-28）

- 原則：勾錯比沒勾糟。兩種讀法都說得通時兩個都列、都不先勾（治療過的癌症列 C 碼和 Z85；只寫 HIV 列 B20 和 Z21；只寫化膿不勾，有寫 I&D 才勾）。
- r/o 後面的字不參與判斷前一個病的部位（`notes._RULE_OUT`）。中文的部位說法放 `sites.py`，英文別名放 `places._ALSO_CALLED`。
- 「切片不支持」「未證實」是病歷寫沒有；「尚未證實」是還不確定。改 `phrases.py` 的否定字時，「not well controlled」「未見改善」「未確診前」不能變成否定。
- 「SCC of lung」這類是器官的癌症，由 `places.inner_organ` 決定，再補左右和肺葉。
- 搜尋猜中文錯字只改一個字，而且高低、左右、器官這些字（`search._FIXED`）不能改：「血糖過低」不可以猜成「血小板過低」。
  只給搜尋用、寫在病歷裡不當成診斷的說法放 `search._SAID`。

## 診斷碼：速度，和換年度清單（2026-12-28）

- 搜尋用 `dxcodes/lookup.py` 的索引（字 → 哪幾列），存在 `cache_dxcodes.bin` 的搜尋那一段。改索引或 `Search._codes`、`_latin`、`_chinese`、`_site` 時，
  答案要和逐列看完全相同（`test_diagnosis_lookup_2026_12_28.py` 裡有逐列看的寫法）。`_one` 回傳的內容會被記住，不可以改。
- 沒有快取檔時，判讀和選擇視窗會同時要資料：`saved._MAKING` 讓它只整理一次，後來的等檔案好了再讀。
- 開程式 25 秒後先把判讀的字典準備好（`_prepare_diagnoses`），平常多占約 50 MB（使用者定案）。整本代碼照舊 10 分鐘沒用就放掉，視窗裡的搜尋也一起放。
- F6 遇到沒料到的錯誤會跳提示。紀錄只寫錯誤種類和行號，不寫訊息，因為訊息可能有病歷的字。
- **換官方年度清單、或加病名之後**：執行 `python tools/diagnosis_codes/check.py`，一次列出官方已經沒有（或分得更細）的代碼，和兩張表對不上的病名。
  測試不過就不能發佈。確認是故意的不一致，用 `--agree` 記進 `agreed.txt`；裡面原有的 67 個還沒逐條確認，不要當成都對。

## 診斷碼：其他科別（2026-12-29）

- 沒勾皮膚科時才用的規則都寫 `specialty.SKIN not in ticked`。皮膚科的結果不能因為別科的規則改變：改完一定要跑 `test_diagnosis_meanings_2026_12_25.py` 和 `test_diagnosis_accuracy_2026_12_23.py`。
- 左右、上下眼瞼直接用病歷寫的那一個代碼；類型、嚴重度、合併某某在皮膚科只出現「建議改成…」，醫師按了才換（`better.py`）。
- 其他科：同一句診斷寫明的型別、輕重（「MDD, moderate」）直接換成那個代碼，視窗有「改回…」（`better.DIRECT`、`Finding.plain`）；和別的病合成的仍然只建議，糖尿病、外傷、皮膚科不受影響。使用者 2026-12-29 定案。
- 已經切掉的病（膽結石切除後、換過關節）列出來不勾，改勾回診的理由；預定要開的刀不算開過（`aftercare._CURES`）。
- 同一類的兩個病各自寫成診斷欄的一項，兩個都勾；一項裡寫兩種說法，照舊只勾第一個。
- 新增一種寫法：先查官方英文索引，把索引條目寫在 `stated._ROWS` 那一行後面，再在 `tests/test_diagnosis_departments_2026_12_29.py` 加一句自己編的例句。例句不能用真的病歷。
- 牙科的句子由 `teeth.py` 先換成正式說法（`DENTAL` 認得出是牙科的行才動），再由 `teeth.settle` 看整份病歷決定蛀牙的面和深度。牙科目前歸在「耳鼻喉」，整形外科歸在「骨科與復健」（`department.py`）。
- 一科要先考過才放進 `department.OPEN`：考題由沒看過程式的人出，勾錯不超過 3%。考題看過就不能再當成績，要重出。

## 畫面的共同規則（2026-12-30）

使用者 2026-12-30 定案：風格維持現在的，以下幾條全部程式一致。

- 只有一種深藍（`ui_theme.TODAY`，`LINK` 同色）。一個視窗只有一個主要按鈕：`theme.button(…, main=True)` 或 `Primary.TButton`，深藍色，放在「取消」左邊；按鍵不變。
- 一段的標題一律 `ui_layout.section(標題, 說明)`：說明放得下就接在標題後面，放不下自己換到下一行。
- 要填什麼用 `ui_layout.hint` 寫在框裡，一打字就不見；不要另外放一行說明。
- 字級：12、13、15、18、24、34；圓角 6。
- 啟動畫面只有標誌、名稱和一行字。視窗大小要在外框上指定：裡面用 `place` 置中，不會把視窗撐開（少了它，畫面只剩一個點）。
- 小工具頁：夠寬時左邊開程式、縮網址，右邊找護理站；不夠寬時右邊那一塊放到下面。短網址有了才出現那一格。
- 止掛提醒：一張週曆，上面星期、左邊時段；沒有診的時段不列，沒有人週日看診就沒有週日。到了人數那一格的「N 人」變紅。
- 縮寫頁：點左邊一列，右邊直接改；換列時改過還沒存會先問，按「取消」留在原來那一筆。內文裡的日期代號要用小寫（`_TOKEN_RE` 分大小寫）。

### 門診動態的號碼（2026-12-30）

- 號碼一定要跟著「幾點查到的」。`RoomView.at` 記那個時間；超過 `refresh_policy.clinic_old_after_seconds` 沒有新的一輪，表格由自己的計時器把號碼變淡並寫時間，不等查詢那一端通知。改查詢間隔時，這個秒數要一起看。
- 關診、停診、連不上時不留大字；「看診中／不是最新／連不上」用實心圓、空心圓、叉，不只靠顏色。
- 總覽有幾診的人數不是剛查到的，就只數確定的，寫「至少 N 診可掛」。

### 更新後說改了什麼（2026-12-30）

有看得到的改變時，在 `src/main_window/whats_new.py` 的 `NEWS` 最上面加一句（45 個字以內、寫使用者看到什麼，不寫程式內部的事）。開程式後右下角說一次，之後在「設定 → 版本與更新」還看得到。

## 2027-01-02 程式碼審查後改掉的行為

七位唯讀審查者各看一塊，逐條重現後才修。標「使用者 2027-01-02」的是使用者定案。

- **照光**：同一次處置寫了兩個部位時，第二個部位（同一行或下一行）和第一個用同一套間隔規則重算，日期一起推進；沒寫增加量的部位在 7 天內維持原劑量，
  超過 7 天照比例減（使用者 2027-01-02）。算不出來的部位（例如前後寫了兩個劑量、加量寫在劑量前面）原封不動，右下角寫「有照光部位沒有更新」。已經到上限、後面又寫減量的也停下來。
- **診斷碼**：病名後面寫「r/o」「(ruled out)」「：無」也認得；「HTN, DM: denied」整串都算沒有，但皮膚科的病名仍列出來不勾；
  標題自己一行（「家族史：」「DDx:」）管到空行或下一個標題為止（使用者 2027-01-02）；還沒到的回診日期不算一次看診；「r/o」的 r 不當成右側。
- **會診名單讀不到**：第一次馬上寄，之後最多一小時一封（使用者 2027-01-02），時間記在 `settings/consult_unreadable.json`（`consult_poll.Unreadable`）。
  上一輪已經寄到的名單，重開程式後不再寄一次（`consult_poll.already_mailed`）。
- **打卡**：時段的截止以開始那一天為準，跨過午夜不會多按；`duty_clock.json` 一時讀不到時重試 6 次，還是不行就通知並留著檔案；自己先補打的下班也認得；
  寄送用的鎖檔留 2 天就清（`retention.claim_lock_rule`）。
- **更新**：這次沒有要就地換的檔就不寫 `.updater_commit.journal`；空的日誌會被當成壞的，那台電腦從此不能更新。
- **守護程式**：15 分鐘內重開超過 5 次就暫停（原本 10 分鐘，重開之間至少隔 90 秒，永遠數不到）；常駐時登記自己用的版本資料夾；
  設定檔讀不到時，設定頁的「監看」開關不寫入。
- **排班**：月底最後一天是週五假日、1 日是週六時，那個週末由同一個人接著值；他請假或不在名單就改排別人，並在排班前的檢查提醒
  （使用者 2027-01-02，`weekend_share.from_last_holiday`）。已經指定給別人的不動。切片右鍵選單的次數和旁邊的表同一個算法；Clerk 的半天假在選人時也會標出來。
- **休閒**：小蟎睡前會走到午睡搭檔旁邊；麻將沒有牌可以補時不能暗槓、加槓。
- **沒有人用的程式碼**：清掉 63 項，另外 6 項只有測試在用的也移走；資料表的壓縮搬到 `tools/diagnosis_codes/packing.py`，不再放進更新檔。
