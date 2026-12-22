# 中國醫皮膚科常用程式

中國醫藥大學附設醫院皮膚部的 Windows 診間與行政工具。持續改善穩定性與開發交接，
並依使用者定案逐批開發新功能；架構整理本身不改變臨床或排班規則。

## 安裝與啟動

新電腦：在 GitHub 下載 ZIP、**整個解壓縮**，點兩下 `第一次執行先點我.bat`（不要用「以系統管理員身分執行」）。它依序放好程式檔、安裝 Python、安裝必要套件、建立桌面捷徑，這時就能用了；排班與匯出用的大型套件最後才裝。壞掉時再點一次就是修復，`settings/` 不會被刪除或覆蓋。只是缺套件就點 `安裝Python.bat`。

安裝問題先查 `settings/python_setup.log`、`settings/dependency_install.log`；開機啟動使用 `安裝開機自動啟動.cmd`。

平常雙擊根目錄 `.pyw` 啟動器或其捷徑。啟動器先處理更新復原，再依 `current.txt` 選擇完整版本；直接執行 `src/*.py` 會略過這些步驟，不適合作為正式啟動方法。

主資料夾只放要點的程式（使用者 2026-12-10 定案）：六支 `.pyw`、`第一次執行先點我.bat`、`安裝Python.bat`、
`安裝開機自動啟動.cmd`、`移除開機自動啟動.cmd`、`修正HIS熱鍵ID.cmd`。其他放在子資料夾：

| 資料夾 | 內容 |
| --- | --- |
| `維護工具/` | 清理重複打卡、清除所有排程、診斷打卡重複執行、HIS 熱鍵 ID 修正工具本體與使用說明、手動更新 `pull_update.bat`、開機自動啟動的 `.ps1` |
| `logs/` | 主程式／排班的 `automation_ui.log`、點座標、啟動失敗、更新復原、版本指標的 log（打卡、會診、守護程式、相依安裝的 log 照舊在 `settings/`） |
| `settings/`、`versions/` | 本機設定與更新後的版本（不要手動刪） |

`manifest.json`、`version_pointer.py`、`current.txt`、`requirements*.txt` 是線上更新與啟動器要找的檔，必須留在主資料夾。
開發用的檔也收進子資料夾：交付關卡 `tools/delivery/`、CI 基準 `tools/ci/`、gitleaks 設定 `security/gitleaks.toml`、
交付規則 `docs/REMOTE_CI_DELIVERY.md`；ruff 與 pyright 設定合併在 `pyproject.toml`（工具只在根目錄找它）。
根目錄另外只留 `README.md`、`AGENTS.md`、`CLAUDE.md` 與 `.git*` 設定。

| 啟動器 | 原始入口 | 用途 |
| --- | --- | --- |
| 中國醫皮膚科主程式.pyw | `src/main.py` | HIS 熱鍵、門診動態與通知；F7 浮動門診、F8 快速文字、F12 中止 |
| 中國醫皮膚科排班程式.pyw | `src/scheduler.py` | R／VS、PGY／Clerk／外訓／家醫排班、定案與匯出 |
| 中國醫皮膚科會診查詢程式.pyw | `src/consult_query.py` | 會診查詢、去識別化郵件與寄送核對 |
| 中國醫皮膚科打卡程式.pyw | `src/autoclock.py` | 排程打卡、官方紀錄確認與待確認保護 |
| 中國醫皮膚科守護程式.pyw | `src/watchdog_runner.py` | 監看與受保護的重啟 |
| 中國醫皮膚科點座標偵測程式.pyw | `src/coord_detector.py` | 座標／顏色校正；使用時避免與主程式熱鍵衝突 |

## 維護入口

- [程式地圖](docs/architecture_map.md)：想改什麼功能，去哪個檔案。
- [維護與交接手冊](docs/maintenance_handoff.md)：回歸指令、發佈、整包回退、匿名回報與人工處理。
- [院內驗收紀錄模板](docs/hospital_acceptance_template.md)：實機待填，自動測試不能代替實機結果。
- [維護風險與施工清單](docs/maintenance_risk_plan_2026-09-30.md)：指定 SHA 的盤點與批次範圍。
- [架構與責任邊界](docs/第一期架構與驗收_2026-09-23.md)、[可測試邊界](docs/第二期可測試邊界與排班量測_2026-09-24.md)、[排班效能與品質](docs/第三期排班效能與品質守門_2026-09-24.md)。
- [會診／打卡執行摘要](docs/runtime_diagnostics_2026-09-28.md)、[F1–F3 HIS 寫入流程](docs/第五期主程式HIS寫入流程與驗收_2026-09-25.md)。

## 修改與交付

以使用者最新定案、`AGENTS.md`、[REMOTE_CI_DELIVERY.md](docs/REMOTE_CI_DELIVERY.md) 及 `tools/delivery/_delivery_policy.json` 為準。隔離 `codex/*` 分支：相關本機回歸與快速檢查 → 完整 diff 的獨立 Codex／Claude review → 候選 exact-SHA 遠端 CI → **同一 SHA** 正常快轉進 main → 正式 exact-SHA CI 與適用假環境 smoke。文件與空 audit commit 也遵守此流程。

PR review／diff review／續審／補審與第二意見一律 Gemini 4 Neon／xhigh（Antigravity CLI 1.6.1 的 `gemini-4-neon-xhigh`；2026-12-19 定案，取代 2026-12-12 的 `gpt-6.3-astra`／`medium` 及更早的 `gpt-6.2-astra`、`gpt-6.1-sol`；經 `tools/pr_review.py`／`tools/gemini_review.py`，唯讀稽核並從本機對話紀錄驗證實際模型；第二意見用 `python tools/gemini_review.py ask <問題檔>`）；切換前帶 Claude pending 的補審仍用完整 ID `claude-opus-5-5`、effort `high`、唯讀工具，核對機器回傳 `modelUsage`。額度不足只代表 pending，不能當成核准或省略 CI；較早文件不取代最新使用者定案。

GitHub CI 包含 Windows／Python 3.13 完整 pytest、Ruff、Pyright、skip／coverage／type-debt、Security 及 Delivery contract。指令見手冊；測試數量以當次輸出為準。

`settings/`、病人資料、帳密、正式排班、寄送／打卡帳本及原始日誌不得提交或上傳。診斷匯出須人工檢查後才分享；manifest SHA256 校驗不代表院內驗收完成。
