# 維護與交接手冊

適用於既有六支 Windows 程式。功能以目前程式及使用者定案為準；本手冊不授權操作真實 HIS、寄信、打卡或變更臨床規則。基準見 [風險清單](maintenance_risk_plan_2026-09-30.md)。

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
不需要複製正式 settings，不開啟 `.pyw` 或直接執行六支來源入口作 smoke。

### 發佈工具契約

`push.bat` 與 `scripts/push_helper.py` 共用契約：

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
& $devPython _delivery.py verify $candidateSha --phase candidate --wait 2700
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

## 休閒模式分頁（2026-12-04）

使用者定案：主程式「設定」前面多一個「休閒模式」分頁（`leisure_tab.py`、`_create_leisure_tab`），
放寵物模式開關與小遊戲（踩地雷、五子棋、戀愛遊戲）。

### 踩地雷

程式在 `src/cmuh_common/minesweeper/`；紀錄與上次的選擇存在各電腦 `settings/minesweeper_stats.json`。

- 大小：初級 9×9／10、中級 16×16／40、高級 30×16／99（同 Windows 經典版），自訂寬 5–40、高 5–24。
- 玩法：經典、六角形（6 個鄰居）、雙雷格（一格最多 2 顆，右鍵 1 支→2 支→拔掉）、騎士（數字算日字形
  8 格）、無邊界（上下左右相連）、每日挑戰（當天每台電腦同一盤中級、保證不用猜，第一次完成的時間列入紀錄）。
- 操作：第一下一定安全；左鍵開、右鍵插旗、在已開的數字上按左／右／中鍵展開周圍；F2 或點小蟎臉新局。
- 保證不用猜：`solver.no_guess_layout` 在背景執行緒產生（不卡主程式），只用人推得出的規則
  （剩 0 顆、剛好滿、子集合相減、全盤剩餘數）模擬開完整盤；5 秒內找不到就給最接近的盤面並明說可能要猜
  （雙雷格高級較常發生）。「提示」用同一個推理器，該局不列入紀錄。
- 驗證：`tests/test_minesweeper_2026_12_04.py`（各玩法規則、推理器不推錯、不用猜盤面可解、紀錄、視窗、分頁）。

### 棋盤大小、全螢幕與「我的戰績」（使用者 2026-12-08）

- 五子棋、踩地雷的棋盤預設比原本大約 1.3 倍，並乘上螢幕縮放（主程式是 DPI 感知，畫布座標是實際像素，
  不乘的話在高解析螢幕會很小）。視窗可以拉大、也可以按「全螢幕」或 F11（Esc 離開）；棋盤依畫布實際大小
  重算格寬並置中（`_fit`），點擊座標用同一套換算。開新局時沒有拉大或全螢幕，視窗回到預設大小。
- 「我的戰績」（`cmuh_common/game_records.py`）：休閒模式分頁的按鈕，每次打開都重新讀檔。踩地雷、五子棋
  照舊讀各自的紀錄檔（五子棋依難度分列、兩種規則加總；兩人對下只記盤數），戀愛遊戲顯示結局收集數。
  之後新增的遊戲在 `GENERIC_GAMES` 登記後用 `record()` 記到 `settings/game_records.json`（目前有大老二、
  撿紅點、牌七、換色接龍、骰子撲克、拉霸、數獨、數織、推理晚宴、捉迷藏、象棋、麻將、橋牌）。只存在本機。

### 撲克：大老二、撿紅點、牌七（使用者 2026-12-08）

程式在 `src/cmuh_common/cards/`：`deck.py`（一副牌）、`bigtwo.py`／`pickred.py`／`sevens.py`（規則引擎與電腦，
純邏輯）、`ui.py`（三種共用的牌桌視窗）。你坐下方，電腦坐右家、對家、左家，出牌順序逆時針；電腦每一步間隔
0.7 秒。牌桌依視窗大小等比例縮放，可以全螢幕（F11）。每局結束記一次「我的戰績」（`game_records.record`）。

- 大老二：3 < … < A < 2，花色梅花 < 方塊 < 紅心 < 黑桃；梅花 3 先出且第一手要包含它；牌型單張、對子、
  五張（順子 < 葫蘆 < 鐵支 < 同花順），只能用同張數壓；順子不能繞（JQKA2 不算），比最大那張（2 最大）；
  不算同花、沒有炸彈。三家 pass 後最後出牌的人自由出。電腦：自由出時一次丟越多越好、同張數先丟小的；
  壓牌時先不用 2，除非有人剩 2 張以下或自己剩 4 張以下。
- 撿紅點：4 人各 6 張、桌上 4 張、牌堆 24 張。A–9 加起來 10 配對，10/J/Q/K 同點數配對；出一張再翻一張。
  只算紅色牌：A 20、2–9 照點數、10–K 各 10，共 208 分。分數最高的人贏（同分算平手）。
- 牌七：黑桃 7 先出；各花色從 7 往兩邊接；能出一定要出，不能出才蓋牌；蓋牌點數（A=1…K=13）最少的人贏。
  蓋了幾張在牌桌上看得到，點數要結束才公布。
- 規則都寫在各引擎的 docstring，牌桌的「規則」按鈕顯示同一份；台灣各地玩法不同，改規則要使用者定案。

### 換色接龍、骰子撲克、拉霸（使用者 2026-12-08）

程式在 `src/cmuh_common/tablegames/`（規則引擎純邏輯，`*_ui.py` 是視窗），三個視窗都繼承
`cmuh_common/game_window.py` 的 `ScaledGameWindow`：用 960×640 基準座標畫，依畫布實際大小等比例放大置中，
點擊換回基準座標；全螢幕（F11）；一局結束 `record()` 記一次戰績。之後新增的小遊戲也用這個底座。

- 換色接龍：UNO 式的規則，但不用它的名字與牌面（商標）。108 張；禁、轉、+2、換色、換色+4；
  沒牌出就抽一張，抽到能出可以馬上出。沒有「喊一張」的懲罰，只在畫面提示剩一張。
- 骰子撲克：你和電腦各填 13 格（一點到六點、三條、四條、葫蘆、小順、大順、五同、機會），上半部 63 分以上
  加 35 分；總分高的人贏。電腦平均約 190 分。名稱用通稱，不用 Yahtzee 等商標。
- 拉霸：只用虛擬代幣，不能買、不能換任何東西。代幣存在 `settings/slots.json`，不夠押最小注時每天補一次
  到 500 枚。賠率表在 `slots.TRIPLE` 與 `payout`，`slots.rtp()` 算長期回本率（目前約 94%，測試要求介於
  90%–100%）。戰績每轉一次記一筆，有中獎算勝。

### 數獨、數織、推理晚宴（使用者 2026-12-08）

程式也在 `src/cmuh_common/tablegames/`，視窗同樣用 `ScaledGameWindow`。

- 數獨：產生完整解後一格一格挖空，每挖一格就用回溯法確認仍只有一個解；簡單約 40、普通約 32、困難約 26 個提示。
- 數織：隨機塗格子，直到「一行一行推理」（`line_solve`）就能解完為止，保證唯一解且不用猜；10×10、15×15。
- 每日一題用日期當種子（`sudoku.daily`／`nonogram.daily`），每台電腦同一天同一題。完成時間與各模式最佳時間存在
  `settings/puzzles.json`（`puzzle_store.py`）；用了提示的那一盤不列入最佳時間，但「我的戰績」照樣算完成一盤。
- 推理晚宴：主題是「誰偷吃了生日蛋糕」（不用任何現成桌遊的名字、角色與道具，也不寫暴力情節）。6 嫌疑人、6 餐具、
  9 房間，你跟 3 位電腦玩家輪流推測、給牌；電腦用推理表（每張牌在誰手上、誰給過三張中的哪一張）推出答案才指認，
  測試確認推理表從不推錯。你手上有牌要給電腦看時，自動先給已經給那個人看過的那張。指認猜錯就出局。

### 象棋、麻將、橋牌（使用者 2026-12-08）

程式也在 `src/cmuh_common/tablegames/`，視窗用 `ScaledGameWindow`。

- 象棋（`xiangqi.py`）：完整規則（九宮、塞象眼、蹩馬腿、炮架、過河兵、王不照面）；將死或沒有合法步就輸。
  電腦：簡單＝隨機（六成先吃子）、普通＝alpha-beta 2 層、困難＝3 層，評估是子力加位置（過河兵、中路）。
  電腦在背景執行緒想棋，每次有編號，悔棋或新局會作廢；開局困難最多約 1 秒。超過 300 手算和棋；
  用了提示的那一局不列入戰績。執黑時棋盤轉 180 度、你在下方。
- 麻將（`mahjong.py`）：台灣十六張，144 張含花。吃（只能吃上家）、碰、明槓／暗槓／加槓（從牌尾補）、
  胡（自摸或放槍），胡優先於碰槓、碰槓優先於吃；牌牆剩 16 張流局。台數採常見算法（規則按鈕列全表），
  底 10 分、每台 5 分。電腦用向聽數挑要打的牌、判斷吃碰（字牌與自己門風、三元牌優先碰），能胡就胡、能槓就槓。
  戰績以一局計：你胡算勝，你放槍或別人自摸算負，其他（流局、別家之間）算和。累計分數只在視窗開著的期間累加；
  莊家沒胡就換下一家當莊，流局連莊，每 4 局換一次圈風。
- 台灣各地麻將規則差很多（例如連莊台數、搶槓、八仙過海），目前沒做的要使用者定案再加。
- 橋牌（`bridge.py`）：你坐南、同伴北家，東西也是電腦。簡化叫牌：沒有加倍／再加倍與約定叫，電腦依大牌點
  （A4 K3 Q2 J1）與牌型叫（12 點以上開叫最長花色、15–17 點平均牌型開 1NT、同伴有支持就加叫到估計的層級）；
  四家都 pass 重發。合約由先叫出那個花色的人當莊家，首攻後夢家攤牌，你是莊家時夢家也由你點。打牌照正式規則
  （要跟花色、王牌最大）。計分採常見算法但沒有身價：你們這一隊這副得分比對方多就算勝。電腦出牌：第二家出小、
  第三家出最小能贏的、同伴已經贏就墊小、首攻打最長花色。

### 牌面與牌桌的高畫質繪圖（使用者 2026-12-09：牌面、桌面要更細緻）

- `cmuh_common/cardart.py` 用 Pillow 以 4 倍超取樣畫，再 LANCZOS 縮成實際像素（依視窗縮放 `s`）：
  - 撲克牌（大老二、撿紅點、牌七、橋牌）：圓角、紙張漸層、陰影；牌角索引上下對稱；2–10 照傳統點位、
    下半部倒著畫；A 大花色（黑桃 A 加金圈）；J／Q／K 是原創的框格圖樣（星章／后冠／皇冠＋大字母），
    不是任何既有牌組的圖；牌背是藍色斜格紋。花色用向量畫，不靠字型；牌寬不到 34 像素時只畫大索引。
  - 換色接龍：只畫牌身（色塊漸層、斜的白橢圓、萬用牌四色、光澤），牌面中文字仍由 Tk 疊上去。
  - 麻將（`cardart.mahjong(t, w, h)`，使用者 2026-12-09 追加「麻將牌面也再細緻」）：牌身有綠色厚度與
    陰影，牌面在上面 9 成，42 種牌面全部畫進圖裡——萬子（墨色數字＋紅「萬」，標楷體 `kaiu.ttf`，沒有就
    微軟正黑體）、筒子（傳統點位、三色同心圓，一筒是多層大圓）、條子（有竹節的竹子，一條是原創的簡化
    孔雀）、東南西北、紅中、綠發、白板藍框、花牌（字＋角落編號＋小花飾）。畫不出來才退回原本的 Tk 文字。
  - 象棋（使用者 2026-12-09 追加）：`ScaledGameWindow.FELT = "wood"` 鋪深色木頭桌面；`xiangqi_board`
    畫木紋棋盤（外框、格線、九宮、炮兵十字角標、楷書楚河漢界），格距用小數，交叉點跟 Tk 座標對齊；四周
    留 `BOARD_M = 34` 讓邊上的子不超出棋盤；`xiangqi_piece` 是有厚度、陰影、刻線圈與楷書的木頭棋子；
    選取／上一步／提示改成外圈發亮。右側選項放在米色面板上。失敗就退回原本的 Tk 棋盤。
  - 牌桌：絨布色＋細雜訊紋理＋中央打光＋四角壓暗＋木頭桌緣。`ScaledGameWindow.FELT = True` 的視窗
    （橋牌、換色接龍、麻將）與撲克牌桌會鋪；數獨等其他遊戲不變。
- 每張圖四周有 `pad(w)` 像素透明邊放陰影／金色光暈，`draw_image` 會把位置往左上移回來；圖在基準座標
  建立，跟著最後的 `cv.scale`／`cv.move` 走（只移位置，圖本身已是實際像素）。點擊範圍仍是原本的基準座標。
- 依（牌、大小、發亮）快取（上限 600 張）；Tk 的 PhotoImage 由各視窗的 `PhotoCache` 保留參照。
  任何一步失敗（含沒有 Pillow）就回到原本的 Tk 畫法，原因記在 `cardart.last_error`。
- 測試：`tests/test_cardart_2026_12_09.py`（52 張牌各不相同、紅黑顏色、透明邊、色牌／麻將／牌桌、
  失敗回傳 None、四種牌桌都貼圖、失敗時退回 Tk 且手牌照樣點得到）。

### 勝負演出（使用者 2026-12-09：勝利與失敗的特效／畫面要顯眼、夠特殊，體驗要好）

`cmuh_common/game_fx.py` 的 `ResultFx`，所有小遊戲共用：`ScaledGameWindow` 的桌遊（`record()` 之後自動播）、
撲克牌桌、五子棋、踩地雷（各自在結算處呼叫）。桌面寵物的捉迷藏、戀愛遊戲不用。

- 勝利：畫面壓暗、金色光芒慢轉、大字彈出、彩帶與煙火；失敗：冷色、大字震一下再裂開、細雨、打氣的話；
  和局：紅藍光點飄向中間。動畫約三秒就停；不發聲音（診間）。沒有 Pillow 時退回 Tk 文字版。
- 手感：結束後延遲約半秒才出現（先看清最後一步）；「再來一局／再挑戰」（Enter）、「看看盤面」（Esc 或點空白處）
  收成頂端小橫幅，橫幅點一下也開新局。換局（F2、新局按鈕、悔棋）會收掉演出，含還沒出現的。
- 各遊戲的大字：`FX_TITLES` 或 `fx_title()`（象棋「絕殺！／被將死了」、麻將「自摸！／胡了！／放槍了／流局」、
  橋牌「這副贏了！」、數獨／數織「完成！」等）；副標取遊戲寫在狀態列的結果文字（去掉 F2 說明，「新紀錄」變徽章）。
  「再來一局」用 `FX_AGAIN_METHOD`（麻將 `next_hand`、橋牌 `new_deal`；數獨／數織的每日題做完換成隨機題）。
- 拉霸每轉都記戰績，所以 `FX = False`，轉輪停下且中獎時才播：小獎 `compact`（只爆一下、不擋操作），
  贏到押注 10 倍以上才整頁「大獎！」。用了提示不記戰績的局一樣有演出，加「提示局・不列入戰績」徽章。
- 連勝：`game_records.record` 多記 `streak`／`best_streak`（和局不中斷、輸了歸零），演出顯示「連勝 ×N」，
  「我的戰績」備註「最多 N 連勝」。測試 `tests/test_game_fx_2026_12_09.py`。

### 五子棋

程式在 `src/cmuh_common/gomoku/`；戰績與上次的選擇存在各電腦 `settings/gomoku_stats.json`。
視窗由 `leisure_tab._gomoku_opener` 開（主程式不用另外接回呼；已經開著就叫到前面）。

- 對手：電腦．簡單／普通／困難，或兩人輪流下；對電腦可執黑（先下）或執白。棋盤 15×15 或 19×19。
- 規則：自由（五子以上都算贏）、標準（剛好五子，六子以上不算）。沒有做連珠的黑棋禁手。
- 電腦（`ai.py`）：每個空點看四個方向、左右各 5 格的棋型（成五、活四、衝四、活三、眠三、活二），
  查表快取；簡單＝防守打折、前四名隨機，普通＝進攻＋防守最高分，困難＝先找連續衝四必勝（VCF），
  再依分數挑「下了之後對手沒有連續衝四必勝」的點。電腦在背景執行緒算，每次有編號，新局／悔棋即作廢。
- 戰績只記對電腦下完的局（勝／敗／和、連勝）；用了「提示」的不列入，中途新局或關視窗不算輸；
  已記入戰績的那一局不能悔棋。兩人對下只記盤數。
- 驗證：`tests/test_gomoku_2026_12_04.py`（勝負與長連、棋型、電腦會贏會擋、VCF 照走必勝、
  困難勝簡單、戰績、視窗思考中悔棋／新局、分頁只開一個視窗）。

### 戀愛遊戲《白袍之下：皮膚科心動處方》

使用者 2026-12-04 定案；程式在 `src/cmuh_common/romance/`，進度與看過的結局存在各電腦
`settings/romance_save.json`。視窗由 `leisure_tab._romance_opener` 開（已經開著或被 Esc 收起就叫回來）。

- 定位：視覺小說＋輕度養成，先做一條線（顧言澈／顧言汐）七章、八種結局。人物、醫院、公司全部虛構，
  純愛、不含露骨內容。
- **對方的身分是「沒有考核權的客座顧問兼企業執行長」**（使用者定案），台詞明講不排班、不評分、
  不是主角的主管，感情線不涉及職場上下級。
- 開新遊戲時選名字、自己的性別、對方的性別（顧言澈／顧言汐）；劇本用代稱字串
  （`engine.Profile.tokens`），四種組合的每一句都由測試確認沒有漏換。
- 數值：好感、信任、醫術、魅力。每章有 2–4 個關鍵選擇，有些要數值或旗標才會出現；每章最後選這一週
  怎麼過（養成）。結局依 `script.ENDINGS` 由上往下第一個符合的決定：真結局「處方：一生」、
  隱藏「小蟎牽線」、遠距處方、蜂蜜熱可可、自己的光、並肩的人、好朋友、錯過的季節。
- **皮膚科小問答只有 3 題**（蠕形蟎住在毛囊與皮脂腺、異位性皮膚炎保濕、SPF 主要反映 UVB），
  內容在 `script.QUIZZES`；答錯只看解說、不扣分。**使用者核可前 `QUIZZES_APPROVED = False`，
  問答節點直接跳過**（劇情照走、數值平衡不靠問答，真結局一樣拿得到）；核可後改成 True。
  新增或修改題目要重新核可。
- 畫面用 Canvas 畫（場景、對話框）。角色立繪在 `romance/portrait.py`：使用者 2026-12-04 要
  BL／乙女向霸總遊戲那種帥、漂亮的畫風，程式畫的是動漫風半身像（尖下巴、帶反光的大眼睛、
  一束一束的瀏海與天使光環、挺肩西裝／白袍／刷手服）；`romance/art/` 放了 PNG 就自動改用圖檔
  （檔名、規格與授權要求見 `romance/art/README.md`），壞掉的圖退回程式畫的版本。主程式是 DPI 感知，
  字型會跟著螢幕縮放，所以畫面座標一律乘 `k = tk scaling / (96/72)`（`RomanceWindow._fit`）。
- 操作：點畫面／空白鍵／Enter 下一句，1–4 選選項；**Esc 立刻收起**（老闆鍵，進度已存；
  在對話紀錄等子視窗上按也一樣，子視窗一起關），
  再按分頁上的按鈕就回來。每一步自動存檔；開新遊戲會覆蓋進度，看過的結局保留。
- 加章節：在 `script.py` 加節點即可，不用改引擎；`tests/test_romance_2026_12_04.py` 會檢查
  label、場景、角色、條件與四種性別組合，並用隨機遊玩確認八個結局都走得到。

#### 第二版：BL 線、後日談、場景重畫（使用者 2026-12-08）

使用者要求優化畫風、整個故事與後續銜接，並新增一條「真正臉紅心跳」的 BL 線。內容仍是純愛、
不含露骨描寫（醫院電腦），測試會掃描露骨字詞。

- **兩條路線**：`engine.ROUTES = {"gu": script, "lu": script_bl}`；開新遊戲時選路線。
  `Profile.route` 存在存檔裡，不認得的路線退回 `gu`；舊存檔沒有這欄就是顧言澈／顧言汐篇。
- **陸星野篇（BL）**：`romance/script_bl.py`。對象陸星野是整形外科 R2，跟主角同屆、互為宿敵，
  **彼此是同儕，沒有任何考核或上下級關係**。BL 線固定兩人都是男性（`Profile` 強制 `me = li = "m"`，
  新遊戲視窗選這條線時性別選項會停用）。七章：宿敵同期、同一個病人、雨、研討會之夜、流言、
  手術室外、處方箋；六種結局（真結局「雙人處方」要 confessed／kiss／forehead 三個旗標加好感 45）。
  陸星野這個角色是 Claude 依使用者要求自行設計的，使用者若想換對象可再定案。
- **後日談（後續銜接）**：兩條線的好結局（`script.AFTER`、`script_bl.AFTER`）掛在
  `ending["after"]`，結局畫面多一顆「看後日談」；看完回到結局畫面。後日談只在結局畫面當下播放，看過一次按鈕就收起（不另外存檔）。
  `engine.ALL_ENDINGS`、`ALL_ENDING_COUNT` 合併兩線結局，結局收集與「我的戰績」依路線分組。
- **顧言澈線加強**：第 2 章幫忙別好識別證、第 4 章晚會的舞、第 6 章披外套、第 7 章回答「好」之後的擁抱場景。
  存檔多了 `"rev": 2`；沒有 `rev` 也沒有 `profile.route` 的第一版存檔讀進來時用 `script.LEGACY_SHIFTS`／`legacy_pos` 把位置換算到
  插入新橋段後的同一個節點（不然會停到選項上重播）。**之後再在既有章節中間插節點，要把 `SAVE_REV` 加一，
  並為上一版補一份換算表。**
- **場景**：`romance/scenes.py` 用 820×520 基準座標畫漸層、透視地板、窗外城市、夕陽光束、星空、雨、
  水晶燈、舞台燈，另有 BL 線用的「醫院門口・大雨」與「飯店房間・夜」。Windows 的 Tk 橢圓不吃
  `stipple`，半透明光暈一律用 `_glow` 多邊形畫。陸星野立繪在 `portrait.STYLES["lu"]`（側分瀏海、
  白袍配深藍刷手服）。
- 測試同一支 `tests/test_romance_2026_12_04.py`：每條線的完整性檢查、所有結局走得到、BL 性別固定、
  存檔往返、後日談播放與回到結局畫面。

#### 第十三版：補圖清單挑選接上、每人自己的家、害羞照（使用者 2026-12-10 下午）

- 使用者把補圖清單的圖放在 `docs/romance/事件圖|背景圖|表情圖/`（檔名就是代號），另交桌面「新劇情候選圖」4 張。
  `romance_cg_pack.py` 新增 `SAME_NAME_DIRS`（這三個資料夾直接用檔名）、`KEEP_LIVE`（白芷、祝映禾、廖予青、方知遙的
  `kiss` 保留上午的橫幅原圖）、`NOT_IN_GAME`，並接受 WebP；夠小的 WebP 原檔直接打包、不再壓一次。
- **使用者定案：不用放太多過度親密的，只要臉紅心動。** 答應留下來以後（關燈、解釦、進房間）的 9 張不打包
  （`NOT_IN_GAME`），新劇情候選圖的「關燈之前」「踮腳回吻」也不接。過夜段落只保留上午已上線的白芷「撞到桌角的笑」。
- 接上的 36 張依台詞對位（`tests/test_romance_s2_date_cg_2026_12_10.py` 的 `FROM_LIST` 列出每張從哪一句開始）。
- 背景：`scenes.SCENES` 新增 `home_<人>` 13 個（列入 `DARK`）。`_night` 的「慢慢來」那段多了自己的場景
  （`out=`，外審第 1 輪：慢慢來是出門約會，不能顯示對方的家）；書店、漫畫店沒有畫好的背景，林煦、夏予安照舊 `home_night`。
- 存檔：最後一章多了 15 個節點，`SCRIPT_REV = 4`、`OLD_CHAPTER_LENGTHS[3]`；第 3 版存檔心動值與路線照舊，
  回到所在章開頭，這一章的約會決定重選。
- 害羞照：`photos.photo_name` 遇到 `blush` 且有 `ph_<人>_blush` 就用它（舊線顧言澈是同一人，也會用到）。

#### 第十二版：第二季約會事件圖 12 張（使用者 2026-12-10）

- 使用者交付兩批約會事件圖（第二批用「自然光修訂」版），檔名就是 `script_s2_dates.py` 的 label；
  `romance_cg_pack.py` 的 `FILES` 以「批次資料夾/label」對到 `s2_<人>_<關鍵字>`：
  白芷 `pocket`（bai2a）、`kiss`（bai3k）、`night`（bai4y）；林煦 `shoulder`（lin2a）；祝映禾 `kiss`（zhu3k）、
  `slow`（zhu3s）；蘇以寧 `hug`（su3h）；廖予青 `kiss`（liao3k）；陶安 `slow`（tao3s）；麥心瑜 `slow`（mai3s）；
  方知遙 `kiss`（fang3k）；何映秋 `hug`（he3h）。只在選到的那個分支出現，分支內的下一段或換章／結局就收起。
- 打包時只把新批次的資料夾複製到暫存區再跑，避免重壓舊圖。`cg_pack` 新增約 1.2 MB。
- 補圖清單、故事大綱與細節圖需求原本放在使用者桌面，依使用者要求（不要存東西在桌面）改放 `docs/romance/`。

#### 第十一版：認識期不直接問感不感興趣，從回應推估心意（使用者 2026-12-10）

- 使用者回饋：直接問「感興趣／保持同事距離」很怪；要依回答是比較有好感、一般還是沒興趣，推估玩家喜好與後續故事線。
- 第 1–9 章每個人有**兩次自然對話**（出場一次、下一章再碰面一次；何映秋的第二次在第 9 章開頭），每次三個回應：
  心動（`WARM` = +3）、一般（`PLAIN` = +1）、冷淡（0），選項上不標示，心動的回應位置每次不同。
  第二次碰面時，上次讓你心動過（心動值 ≥ `WARM`）的人開口就記得那件事（`_recall`）。
- 第 9 章的 `("lean", LEAN_AT, LEAN_MAX)` 節點（`engine.Story._lean`）：心動值最高、且至少一次心動的人標
  `lean_<人>`，**由他/她主動傳訊息約你**；同分最多 `LEAN_MAX` = 3 位一起傳（較晚認識的優先，選項放得下）；
  沒人到門檻標 `lean_none`，手機很安靜，只能走友誼線。其他心動過的人收在「其他對話框」→ 四組 → 個人，
  也能由你先開口。每一頁最多 5 個選項。約會線（第 10–13 章）與 31 個結局不變。
- 存檔：`SCRIPT_REV = 3`，`OLD_CHAPTER_LENGTHS[2]` 是第十版的章長。第十版存檔的 `int_<人>`、第九版的
  `inv_/date_<人>` 都換成心動值（`WARM`，第二次碰面也已經過去的再加 `PLAIN`）；回到的這一章（含）以後才出場的人
  歸零；已經在約會線的第十版存檔照舊約會，只回到這次約會的開頭。

#### 第十版：第二季改成「先認識全部人、再選定一人約會」（使用者 2026-12-09 晚上）

- 使用者回饋：故事線對每個人都很好但不夠細緻——只對某人有興趣時，還是被迫對每個人做很多選擇；選定之後
  （例如夏予安）沒有後續約會、不夠成人向。定案：先認識全部人再選；選定後 4 次約會。
- 結構（`script_s2.py` 第 1–9 章、`script_s2_dates.py` 第 10–13 章）：
  - 第 1–8 章認識：每個人只有一個選擇——「感興趣」（`int_<人>`）或「保持同事距離」，長椅線索照走。
  - 第 9 章長椅之夜：白芷說出紙條的真相、林煦的祕密，然後只從「感興趣」的人裡選定一位（`route_<人>`）；
    都不選走友誼線。選人選單分四組，每組最多 4 人＋「再想想」。
  - 第 10–13 章只演選定那個人：第一次約會 → 心動試探 → 第一個吻 → 今晚不回家。每次約會 2–3 個選擇（大膽的
    累積 +1）；第一個吻可以選「慢慢來」（`slow_<人>`），之後不再問要不要過夜；第四次約會對方明確問、你明確
    說要（`close_<人>`）才是真結局，夜晚在第 13 章關鍵處淡出，後日談是隔天早上。
- 結局 id 不變（31 個），已收集的結局照算。舊版第二季存檔：`to_dict` 多存 `srev`（劇本版本），
  `engine.Story.from_dict` 遇到較舊的版本交給 `script_s2.migrate`（回到所在章開頭、第 9 章以後回到第 9 章、
  答應過的邀約算成感興趣）；較新的版本不往回改，當作讀不懂（存檔槽保留原檔）。

#### 第九版：第二季《下班以後，叫我的名字》、雙存檔槽、寫實人物照（使用者 2026-12-09 晚上）

- 使用者交付《白袍之下_連續章節與寫實人物交接》（劇本提案、雙存檔規格、約 200 張圖），並定案：
  **新遊戲改成一路玩下去的連續十二章，開場只選名字與性別，不選路線**；主線在皮膚科門診、切片室、照光室，
  復健科與整形外科為輔；**不論主角男女，十五位（女性八位、男性七位）都能追**；親密尺度比照第八版成熟向；
  **周主任改名吳主任**（全部路線）。舊的八條線收進主畫面的「舊版故事」。故事大綱在使用者桌面
  《白袍之下_第二季故事大綱.md》。
- 劇本：`script_s2.py`（第 1–10 章、`CHAPTER_NAMES`、`MEMORIES`）＋ `script_s2_end.py`（第 11 章回覆一則邀約、
  第 12 章依 `date_<人>` 只演出答應的那一場、31 個結局、15 段後日談）。數值是每人各自的累積（`START_STATS`
  以人為鍵，`STAT_NAMES = {}` 所以不浮分數）。**真結局要接受過私人邀約（`inv_<人>`）、累積到 `TRUE_NEED`、
  且在第 12 章雙方明確說要（`close_<人>`）**；問出口之後仍可退回「慢慢來」。誰都不約是友誼結局。
  吳主任（有考核權）與梁董（投資方）不是心動對象。新角色加在 `script.CAST`（`gu_m` 是第二季固定的顧言澈）。
- 存檔：`slots.py`。主畫面兩張存檔卡（玩家一、玩家二），每槽 `settings/romance_slot<n>.json` 加最近一次有效
  備份 `.bak`；`seq` 每存加一，磁碟上比較新（另一個視窗存過）就不覆寫，畫面右上角提示重新讀取；
  寫不進去時原檔不動、提示重試。主檔壞了先讀備份；讀得到但看不懂（例如較新版本）覆寫前另存 `.unreadable`；
  暫時讀不到（被鎖）不准開始。重新開始一槽要再確認並寫明是哪一槽。結局收集與設定仍在
  `romance_save.json`（兩槽與舊版故事共用），**舊版故事的進度（`"save"`）不會被槽覆蓋**，存檔槽的結局也保留在槽裡供回顧。
  舊存檔沒有匯入新章，直接在「舊版故事」用原節點續玩。
- 圖：`romance_cg_pack.py` 的對照表改成可用「子資料夾/檔名」。寫實人物照 `ph_<人>_<work|off|close>`
  （顧是 `ph_gu_<m|f>_…`）由 `photos.py` 依表情與場景挑一張，`ui._photo_card` 做成相片卡片取代插畫立繪；
  舊線的男性角色、顧言汐、白芷也一併換成照片，喬映、寧夏沒有照片仍用插畫。白芷、映禾的情境特寫用在第 1、2、
  9、10、12 章，顧言汐的四張放進舊顧線第 1、2 章（只有女版，顧言澈線等於收起）。16 張章節背景（`s2_*` 場景）
  ＋ 16 張既有場景的手繪版取代程式畫的背景。概念畫、插畫表情、替代造型是前期備選，沒有打包。
  `cg_pack` 現在約 22 MB。
- 測試 `tests/test_romance_s2_2026_12_09.py`：十二章與十五人、每人男女主角都走得到真結局與慢慢來、
  沒有邀約看不到親密選項、存檔槽獨立／備份／衝突／壞檔／寫入失敗、主畫面兩張卡、重新開始、舊版進度不受影響、
  相片卡片。

#### 第八版：成熟向改寫（使用者 2026-12-09：改成更大膽、但仍以臉紅心跳為目的）

- 使用者先選「成熟向直接取代」（不加開關），之後要求更露骨；界線定為：慾望可以直接說出口、吻與肢體張力寫深、
  有過夜場景，但**寫到關鍵處淡出、不寫性行為本身**（遊戲會經自動更新裝到科裡共用的工作電腦）。
  測試的禁用詞（`做愛`、`裸`、`床上`、`上床`、`脫掉`）維持，作為這條界線的檢查。
- 最後一章的吻戲**原地改寫文字**（節點數不變，存檔位置不受影響）；八條真結局的後日談各接上一段「夜晚 →
  隔天早上」（後日談播放位置不存檔，可以自由加長）。新場景 `home_night`「夜・家裡」、`home_morning`
  「早上・窗邊」。標題畫面只留「本作人物、醫院、公司皆為虛構。」（使用者不要另外標示）。
- 給美術的細節圖需求清單另外交給使用者（桌面的「戀愛遊戲_成熟向細節圖需求.md」）。同日交付「成熟向劇情圖集」
  54 張（每人吻戲、夜晚、早上三組，各情境＋特寫）＋ 2 張 820×520 手繪背景，已照該資料夾的「分支與場面」接上：
  - 最後一章的吻戲有幾條線只有一句可以放圖，在 `("set", {"flag": "kiss"})` 前多加一句給特寫用；這一句後面只剩
    label 與 `ending`，存檔的位置不受影響（停得下來的節點都在插入點前面）。
  - 後日談的節點也可以帶 `{"cg": id}`；`engine.CG_IDS` 一併收後日談的 id。
  - 手繪背景打包成 `cg_pack/bg_<場景>`，`paint.scene_image` 有就用（填滿裁邊），沒有或壞掉就用程式畫的。
  - `romance_cg_pack.py` 改成連子資料夾一起找。`cg_pack` 現在 111 張、約 13 MB（加上立繪共約 20 MB 文字檔）。

#### 第七版：劇情演出圖與白芷、程遠立繪（使用者 2026-12-09 下午交付）

- 交付資料夾 `戀愛遊戲_劇情演出圖_八線`（`art/` 16 張 + `events/` 32 張 + 說明）。白芷、程遠的 300×340 立繪
  用 `scripts/romance_art_pack.py` 打包進 `art_pack`（現在 104 張，取代兩人的程式立繪）。
- 演出圖（CG）用 `scripts/romance_cg_pack.py` 打包成 `romance/cg_pack/<id>.py`（WebP 品質 88、長邊 ≤ 900，
  共約 4.3 MB）；中文檔名 → id 的對照在該腳本的 `FILES`。顧言澈／顧言汐兩版打包成 `<id>_m`／`<id>_f`，
  `cg_pack.resolve(id, 對象性別)` 挑對的那張。
- 劇本標記：台詞或旁白最後加 `{"cg": id}` 表示從這一句開始顯示；`{"cg": ""}` 從這一句起收起。另外遇到選項、
  標題卡、問答、換背景、換章、結局、後日談都會自動收起。**標記加在既有節點的最後，不插新節點**，所以存檔
  位置不用換算、不升 `SAVE_REV`；存檔多存一個 `cg`（只接受劇本裡出現過的 id，`engine.CG_IDS`）。
- 只在說明指定的分支出現的圖照說明放在該分支：白芷手機光 `b4_light`、借十秒 `b4_close`、額頭便利貼 `b5_note`；
  程遠靠近 `c3_close`、遞卡 `c5_confess`；顧氏收吊飾 `c3_gift`；陸星野撥髮 `l7_confess`；寧夏暗房 `n4_close`。
- 畫面（`ui._draw_cg`）：整個畫面一張圖、對話框疊在上面，顯示時不畫立繪；比例接近畫面（裁掉 < 15%）就填滿，
  接近正方形的圖整張放進來、兩側用同一張圖的模糊放大壓暗當底，不裁掉人物。換新的一張淡入；Esc 或叫回對話框
  時淡入直接完成（`_settle_cg`）。圖讀不到就照常畫立繪，劇情照走。H／右鍵隱藏對話框可以看整張圖。
- 同日再交付「入戲細節集」（13 組，每組情境＋特寫＋雙聯）：照該資料夾的說明放在指定分支，先出情境、下一句換
  特寫（例如顧線二章扶正識別證、陸線 `l2_share` 的沙發、沈線 `s2_hair`、喬線 `q3_wind`、寧線 `n3_strap`）。
  打包 23 張（雙聯圖、梁董情境、夏予安與周主任特寫沒用到），對照同樣在 `romance_cg_pack.py` 的 `FILES`；
  `cg_pack` 共 55 張、約 7.9 MB。
- 測試：`tests/test_romance_cg_2026_12_09.py`（每張都有被劇本用到、能解碼、會進 manifest；起訖規則；存讀檔；
  結局不帶圖；視窗實際顯示與收起、立繪回來、顧言汐版、壞圖退回立繪）。

#### 第六版：介面與手感（使用者 2026-12-09：優化整個戀愛故事的介面、互動體驗與手感）

- `romance/uiart.py` 用 Pillow 畫介面元件（半透明圓角對話框、名牌膠囊、一般／發亮兩種按鈕、數值提示膠囊、
  換場景用的黑色遮罩），依像素大小快取；Pillow 不能用就退回原本的 Tk 方塊。
- 打字機效果：字一個一個出現；第一下點擊（空白、Enter、滾輪往下）先整句顯示，第二下才下一句。速度在
  「設定」選慢／普通／快／瞬間，存在 `romance_save.json` 的 `settings`（`engine.load_file` 只留認得的值）。
- 自動（A 或對話框左下「自動」；點畫面就停）、快進（按住 Ctrl，或「快進」切換；停在選項）、隱藏對話框
  （右鍵或 H；再點一下叫回來，不會順便跳一句）、滾輪往上開對話紀錄。▼ 在一句顯示完才出現並閃爍。
- 換場景從黑色淡入；換人時立繪淡入，同一人換表情輕輕彈一下；動畫被下一次點擊打斷時，立繪直接回到完整、
  原位（`_settle_portrait`）。選項滑鼠移上去發亮、游標變手指；選完浮出「♥ 好感 +3」提示往上飄走。
  標題畫面的花瓣會慢慢飄。老闆鍵（Esc）會停掉自動、快進與所有動畫。
- 所有動畫都用 `self._jobs`（重畫時全部取消；跑完的 id 會自己移掉，標題花瓣一直跑也不會累積）；數值提示用
  自己的 `_toast_jobs`（跨重畫）。打字速度用小數累積（慢 22、普通 45、快 95 字／秒真的不同）。存檔裡壞掉的
  `settings.speed`（例如 `[]`）直接丟掉，不影響進度。隱藏對話框時按「回標題」會恢復顯示。
- 測試：`tests/test_romance_ux_2026_12_09.py`（打字機兩段點擊、自己打完、瞬間速度、快進停在選項、自動往下、
  隱藏與叫回、按鈕發亮、數值提示出現並消失、設定存取、老闆鍵停動畫、動畫被打斷時立繪歸位）。

#### 第五版：六條新路線（使用者 2026-12-09：依立繪做更多故事線，要真正臉紅心跳）

- 創意先請 gpt-6.2-astra（Codex CLI 唯讀、非審查）與 Fable 5.2 各給一份企劃與心跳設計原則，Claude 整合改寫：
  慢燒要有刻度（每章只前進一格）、暗號回收三次、最心跳的一步由玩家選、接吻只寫前一秒與後一句。
- 新路線（四條依立繪，兩條依使用者追加）各 5 章、4 結局（真結局靠關鍵旗標＋好感）、真結局與第二好的結局有後日談：
  - `script_shen.py` 沈岸篇〈一扇窗的距離〉：照光中心的建築師（外部廠商）。小物：捲尺、圖上的兩張椅子。
  - `script_qiao.py` 喬映篇〈還有十一分鐘〉：急診 R3（不同科）。小物：手背上的原子筆字、販賣機前的十一分鐘。
  - `script_wen.py` 溫弦篇〈休止符之後〉：大廳音樂會的大提琴手；他的皮膚炎由林煦看，主角不是他的醫師。
  - `script_ning.py` 寧夏篇〈第三十六格〉：院慶特展的攝影師；主角負責病人拍攝同意。
  - `script_bai.py` 白芷篇〈便利貼〉：皮膚科門診資深護理師。小物：便利貼、護手霜、換藥室的十秒。
  - `script_cheng.py` 程遠篇〈下次回診〉：生物製劑個管師。小物：回診提醒卡、行事曆最下面那一列空格。
    （使用者同日追加「門診護理師、個管師」；立繪在同日下午交付，見第七版。）
  六人對主角都沒有考核權。主角性別玩家自選（`FIXED_ME = None`），對象性別依立繪固定（`FIXED_LI`）。
- 引擎：路線模組可設 `ROUTE_NAME`、`LEAD`（左上角顯示誰的好感）、`FIXED_ME`／`FIXED_LI`、`NOTE`（新遊戲視窗
  的說明）；`engine.ROUTES` 加模組即可，新遊戲視窗的路線按鈕、結局收集與戰績分組都自動跟上。陸星野篇改用
  同一套設定（兩個都固定男生）。
- 新場景：`site_dusk` 施工中的照光中心・黃昏、`vending_night` 急診後門・凌晨、`darkroom` 暗房、
  `concert_hall` 空的演奏廳。
- 測試：`tests/test_romance_routes_2026_12_09.py`（章數與結局數、玩家性別自選＋對象固定、每個結局都玩得到、
  主角色台詞夠多且用到心動表情、不出現露骨字詞與「BL」、只選退一步的選項到不了真結局、新場景、新遊戲視窗）。
- 既有兩線的追加心跳場景（顧線：晚會小抄背面「散場後可以請你跳一支舞嗎」；陸線：刷手時用手肘替你勾回口罩帶）
  尚未加入：在既有章節中間插節點要依上面的規則升 `SAVE_REV` 並補換算表。

#### 第四版：交付的立繪圖檔（使用者 2026-12-09）

- 使用者用 gpt-6.2-astra 生成原創立繪後交付 88 張 300×340 透明 PNG（gu_m、gu_f、lu、lin、xia、boss、inv，
  以及新增的 shen 沈岸、qiao 喬映、wen 溫弦、ning 寧夏 × normal／smile／blush／sad／smirk／cold／surprised／
  tender）。
- **外審第 1 輪抓到：診間的更新器（`updater._download_verified`）只走文字路徑、`sync_manifest` 只收 `*.py` 與文字
  extras，PNG 永遠送不到診間。** 不改更新器，改成 `scripts/romance_art_pack.py` 把 PNG 轉成 WebP（品質 95、
  alpha 無損）再 base64，寫成 `romance/art_pack/<名字>.py`（共約 5.7 MB），跟程式碼一起更新；PNG 不進版本庫。
- 讀圖順序（`portrait.art_image`）：`romance/art/` 的 PNG（開發機試圖用）→ `art_pack` → Pillow 程式立繪 →
  Tk 向量。用 Pillow LANCZOS 依螢幕縮放。新增表情 `tender`（程式立繪借用 smile）。
- 新角色在 `script.CAST` 登記名字、`ui.FIXED_GENDER` 固定性別；`_draw_portrait` 接受「沒有程式造型、但有圖檔」
  的角色，沒圖就不畫（不拿別人的臉代替）。**新角色還沒寫進劇情**：要不要加支線、怎麼登場由使用者決定。
- 測試：`tests/test_romance_art_2026_12_09.py`（88 張齊全且規格一致、視窗實際顯示新舊角色、站在對話框上緣、
  tender 的向量退回）。

#### 第三版：高畫質畫風（使用者 2026-12-09 選「A：全程式繪圖改用 Pillow」）

- 先請 gpt-6.2-astra 看目前截圖給美術方向意見（非 code review）；使用者選擇不靠外部素材、由程式畫。
- `romance/paint.py` 的 `PilCanvas` 實作 scenes／portrait 用到的 Tk Canvas 子集合，以 `SS = 3` 倍
  超取樣再 LANCZOS 縮小（抗鋸齒）；`stipple` 變成真正的 alpha。繪圖函式用 `getattr(cv, "hifi", False)`
  判斷，只在高畫質時加：漸層虹膜與下半部反光、眼白上的眼瞼影、柔邊瀏海影與頸部影、淡腮紅、髮束與頭頂
  漸層、斷開的柔光髮環、西裝受光面／白袍灰藍陰面與垂褶、角色投影；背景加真漸層、玻璃反光帶、
  失焦（0.9）、暗場景 bloom、白天窗光／傍晚夕照、四角壓暗。後製在縮小後的圖上做（速度）。
- 共用的造型修正（Tk 向量圖也一起變）：脖子加寬並往下微張、肩線改成斜方肌斜線與圓肩頭、眼睛加大一號；
  陸星野改成新的 `part` 髮型（側分露出右額、兩側短髮外翹），跟顧言澈的斜瀏海一眼分得出來。
- UI：`scene_image`／`portrait_image` 依 (場景或角色、表情、性別、螢幕縮放) 快取（上限 24 張），
  用 `ImageTk` 貼到 Canvas、參照存在 `self._photos`；場景名稱等文字仍由 Tk 畫。任何一步失敗都記在
  `paint.last_error` 並退回原本的 Tk 向量圖；`romance/art/` 有圖檔時仍優先用圖檔，圖檔改用 Pillow
  任意倍率平滑縮放（原本 Tk 整數倍 `zoom/subsample` 留作沒有 Pillow 時的備援，順帶修掉 200% 縮放測試
  偶發的 `TclError('')`）。
- 首次畫一個場景約 0.3–0.5 秒（150%），立繪約 0.1 秒，之後走快取。
- 測試 `tests/test_romance_art_2026_12_09.py`：Tk 式平滑曲線、所有場景與角色都畫得出來（透明背景、
  有場景名稱）、表情與兩位男主外觀不同、失敗退回向量圖、視窗實際貼上 Pillow 圖。

## 桌面寵物小蟎（2026-12-04）

使用者定案；程式在 `src/cmuh_common/desk_pet/`，主程式只有「休閒模式」分頁的「寵物模式」勾選框、
`_apply_desk_pet` 與結束時的 `shutdown`。狀態存在各電腦 `settings/desk_pet_state.json`。

- **預設關閉**：只有勾選的電腦才會出現；勾選與否也存在同一個檔，不會影響別台。
- **不搶焦點**：寵物視窗無邊框、置頂、色鍵透明，一律 `WS_EX_NOACTIVATE`；右鍵選單關掉後把焦點還給
  原本的視窗（開衣櫃／圖鑑對話框除外）。F8 快速輸入打進「目前有焦點的視窗」，這條不能拿掉。
- **熱鍵期間藏起來**（外審 2026-12-04 P1）：F 鍵動作執行時（`run_if_still_enabled`），寵物、食物、
  小毛孔與寵物對話框都用 `desk_pet/overlay.GUARD` 先藏好再做，做完放回；期間動畫暫停。
  原因是熱鍵裡有「確認點 → 實體點擊 → Ctrl+A 打字」與螢幕取樣（轉診預掛表格、照光卡號 OCR），
  寵物爬過去會接走點擊或被當成畫面內容。
  - 最多等 0.5 秒確認全部看不見；確認不了（主程式畫面卡住）就**整個中止這次熱鍵**並跳提示請醫師再按，
    不冒險點擊或取樣（第 2 輪）。
  - **F8 例外**：它只對當下焦點打字、不點擊不取樣；藏掉正在用的寵物對話框會讓焦點跳到 HIS（第 2 輪）。
  - **放回由主執行緒做**（第 3 輪）：熱鍵做完只記「待放回」，寵物動畫 tick 在鎖內同步 `ShowWindow`；
    不從背景執行緒非同步放回，免得下一個熱鍵剛好在「放回」生效前開始、看到藏著就放行。
  - Win32 函式一律綁在自己的 `ctypes.WinDLL("user32")` 上，**不可**改 `ctypes.windll.user32`
    共用函式的 `argtypes`：片語展開也用 `GetGUIThreadInfo`，改了它換欄位清緩衝的保護就失效。
  - `_replace_edit_text` 點擊後用 `wait_field_focus` 確認**前景**鍵盤焦點（`GetGUIThreadInfo(0)`，
    不是 HIS 執行緒自己記得的焦點）真的在目標欄位，接著再看一次 F12，才全選打字；否則中止走既有警示。
    F12 中斷會往上丟，療程的 fallback 不會因此再補點一次。
- **三餐**：用浮動門診同一份診間燈號（`_collect_widget_room_status`），每 30 秒看一次，不另外查網站。
  一節要有醫師、已開診（或看完關診）、不是錯誤或快取才算「真的有門診」；換節時間與燈號輪詢相同
  （13:00、17:30）。開診後才能餵（右鍵選單一律顯示「餵食（…）」，不能餵時灰掉並寫原因；
  這台電腦總覽沒填任何診間時寫「總覽要先填診間」）；真的有開卻沒餵 → 肚子餓（變扁、走慢），下一餐恢復，永遠不會死。
  程式沒開或查不到燈號的時段一律不算錯過。
- **長大**：卵 2、幼蟲 4、前若蟲 5、若蟲 6，共 17 餐。互動不加速，只決定品種（草莓／條紋／夜貓／
  早起／金閃，規則在 `model.decide_adult`）。成蟲每 8 餐生一顆蛋；畫面最多 3 隻，滿了送進毛囊家族，
  可在圖鑑交換。
- **收集**：22 品種、28 件服裝、10 種食物，共 60 項（點心「小餅乾」不列入圖鑑）。農曆節日日期是 `festivals._LUNAR` 對照表，
  涵蓋到 2036 年；之後的年份要補表，否則只有國曆節日。
- **節日期間**：每個節日從前一週開始算到節日最後一天（`festivals.LEAD_DAYS`），這段期間自動穿節日服裝、
  吃節日食物、解鎖節日服裝；這段期間生的蛋有一半機率是節日蛋（春節紅包、元宵燈籠、情人節愛心、
  端午粽葉、中秋玉兔、萬聖節幽靈、聖誕雪人），長大後一直保持節日造型。期間重疊時取比較快到的節日。
- **互動**（使用者 2026-12-04 選定 A 組）：
  - 親密度（`model.add_bond`）：吃飯 +3、摸摸 +1（每天最多算 8 次）、跳舞 +2（每天最多 5 次）。
    Lv1–5，等級越高閒聊越多（`talk.py`，只有打招呼、喝水伸展之類，不含醫療內容）；Lv3 起會叫使用者
    設定的稱呼（衣櫃對話框「牠叫你」，預設「醫師」）。開診時說加油、換節時說辛苦了。
  - 寵物之間：靠近時打招呼、貼貼或追逐；成蟲會去摸摸蛋；孵化時其他隻走過來歡迎。
  - 拖曳後放手會飛出去（`fling_velocity`：滑鼠速度 × `FLING_SCALE` 0.45、最快 900 px/s，
    使用者 2026-12-04 嫌原本太快），撞牆反彈、落地彈一下再滑行；雙擊轉圈。
  - 閒置才爬（使用者 2026-12-04）：鍵盤滑鼠 15 秒沒動（`GetLastInputInfo`，自己的 WinDLL 綁定）
    才開始慢慢爬（約平常走路的 4 成速度）；一有輸入馬上停下，只原地轉頭。寵物之間走過去互動、孵化時走過去歡迎也一樣
    等閒置，走到一半有輸入就取消（不跑抵達後的動作）。閒置超過 30 分鐘（人不在）就停下省電；查不到閒置時間時當作有人在用、不爬。
  - 逗牠玩：滑鼠在牠旁邊晃，牠會追幾秒（右鍵選單可關，存在 `tease`）。
  - 互動加強（使用者 2026-12-04 選 1、2、4、5、6、7、8）：
    - **點心**（`model.snack_status`／`give_snack`）：這一節沒有門診（在家、沒填診間、休診、還沒開診）
      時右鍵多一行「給點心」，每節一份，只加親密度 +1，不算一餐、不會長大、不影響肚子餓；那一節
      有門診就只顯示正餐。存在 `meals["snack"]`，跟三餐一起每天重來。
    - **打瞌睡／歡迎回來**（`_track_away`）：閒置 30 分鐘睡著冒 Z；離開 10 分鐘以上回來時伸懶腰、
      說「歡迎回來～離開了 N 分鐘」。使用者自己按「睡覺」的不會被叫醒。
    - **摸不同部位**（`PetView.zone_at`、`pat`）：點面向那一側的前段是摸頭（瞇眼、不跳），其他是
      摸身體（怕癢跳一下）；6 秒內點 5 下會鬧脾氣跳開，8 秒內再點只說「哼」、不加親密度。
    - **丟球**（`Ball`）：右鍵「丟球給牠玩」，球會彈、滾，站在地上的小蟎追過去，抓到頂在頭上
      （親密度 +1，每天最多 5 次）；抓起球甩出去或點一下踢出去可以一直玩。沒人理 40 秒、或頂在頭上
      30 秒就收起來；收回毛囊、關掉寵物時一起收。這是使用者主動叫牠玩，不受「有人在用就不爬」限制。
    - **陪牠玩（使用者 2026-12-08）**：右鍵「陪牠玩」子選單，球與飛盤同時只有一個。
      - 飛盤：`Ball(kind="frisbee")`，重力只有球的 22%、往下掉時再減速（滑翔），落地不彈；從頭上
        `JUMP_REACH` 以內飛過時，站在地上的小蟎跳起來（`JUMP_VY`）在空中接住，接住後落地前不算掉。
      - 吹泡泡：`SoapBubble` 一次 6 顆（畫面上最多 14 顆），慢慢往上飄、左右晃，14 秒或飄到頂就消失；
        小蟎追過去、跳起來用頭碰破（冒愛心、親密度 +1，每天上限同丟球），你點一下也會破。
      - 逗貓棒：`TeaserWand` 跟著滑鼠 20 秒，羽毛在游標右上方、不擋點擊；小蟎追過去、跳起來撲，撲到算一次玩耍。
      - 捉迷藏：一隻小蟎躲到地面某處、只露出頭頂（`hide_depth`），30 秒內點到牠算贏、時間到算輸，
        記在「我的戰績」的「捉迷藏（小蟎）」；收回毛囊或關掉寵物時中途結束，不記。
      - 這些都是你主動叫牠玩的，不受「有人在用就不爬」限制；收回毛囊、關掉寵物時全部收掉。
    - **小遊戲連動**（`cmuh_common/fun_events.py`）：踩地雷過關、五子棋贏電腦時小蟎跳舞冒星星，
      破紀錄或 3 連勝放煙火；親密度 +1（每天最多 3 次）。沒用提示的過關（不管有沒有進前 5 名）解鎖「勝利頭帶」，
      沒用提示贏普通或困難的電腦解鎖「棋子襪」。寵物沒開時遊戲照常、不記任何東西。
    - **探頭**（`peek_side`、`_step_peek`）：閒置時偶爾爬到螢幕左右邊，退到只露出頭，待 6–12 秒再
      爬回來；一動鍵盤滑鼠就「被發現了」跳回原位。只在旁邊沒有接別的螢幕的那一邊（`free_edges`
      比對虛擬桌面），同時只一隻、只有站在地上的會探。
    - **門診心情**：看診中的診間合計待診 15 位以上 → 偶爾冒汗，每節說一次加油（剛開程式不說）；
      一節看完跳完舞後癱平 8 秒（點一下就起來）。慶祝跳舞不會打斷正在吃東西、進化、拖曳或飛著的那隻；
      探頭被任何其他動作打斷都會先回到螢幕內；打瞌睡每一隻各自判斷，手上的動作做完再睡。只用人數，不顯示任何病人資料；
      「待診很多時快步走」沒有做，因為跟「有人在用就不爬」衝突。
  - 餵食改成食物先出現在頭上：拖到哪一隻嘴邊就那隻直接吃，其他隻照常掉食物；點一下或放著 25 秒
    也會自動餵，不會因為沒拖而少一餐。
- **流暢度**：有東西在動時約 30 fps、都在發呆時 10 fps；拖曳每個滑鼠事件就直接用 `SetWindowPos`
  （不啟用、維持置頂）搬視窗，不等下一格。
- **今日運勢**（使用者 2026-12-04 選定）：早診、午診各自動跳一次籤（早上和下午上班的人不同，
  下午的人也抽得到）；夜診只在真的有夜診時才跳（免得 17:30 跟下班煙火擠在一起）。籤出現在小蟎頭上
  （`fortune.py`、`FortuneCard`），點一下或 25 秒後收起；右鍵「再抽一支籤」隨時可以再抽、每次都是新的。
  自動跳的那支同一台電腦同一天同一節固定（`fortune_salt` 是每台電腦自己的種子、`fortune_seen` 記哪一節
  跳過），節日當天必定大吉。籤只有大吉～末吉、輕鬆打氣與小叮嚀，不含醫療內容。
  籤卡跟寵物一樣不搶焦點，熱鍵期間由 `GUARD` 一起藏。
- **下班倒數與門診進度**（使用者 2026-12-04 選定）：右鍵「下班倒數與門診進度」選下班時間（使用者定案先做
  12:00／17:00 預設／21:00，另可關閉，存在 `offwork`），並列出這台電腦追蹤的診間進度（燈號、待診人數、
  已看完）。只在今天真的有門診的日子倒數（跟三餐同一份門診燈號）。
  - 時間：離下班 60／30／10／5／1 分鐘各提醒一次，還在看診就附上「還有 N 位」。
  - 進度（`offwork.clinic_progress`，只採用已查到、非錯誤、非快取、有醫師的資料）：待診降到 10／5／1／0 位
    各說一次（每節分開算；剛開程式時只記下不說）；某一節診間全部關診 →「午診看完了」並跳一下，
    取代時鐘換節的「辛苦了」（拖班時時鐘換節也不會先說）。
  - 下班時間到：已經沒有在看的診間 → 全部小蟎跳舞、放煙火；還在看 → 先說「還有 N 位，再撐一下」，
    等那一節真的關診才放煙火（拖班多久都等）。
  - 查不到≠看完了（外審第 2 批）：看診中的診間某一輪查不到（失敗、快取、沒醫師）時沿用上一筆最多 10 分鐘
    （`offwork.carry_over`），沿用那筆的待診人數當「不知道」；10 分鐘後還查不到就記成「沒確認」
    （`unresolved`），要等那個診間同一節自己回報（任何狀態）才解除；別間的關診、同一間後面節次的資料都不算
    （拖班時主程式同時輪詢兩節，晚上「未開診」不代表下午看完了）。還有沒確認的診間時，待診合計當不知道。
    重新打開寵物模式時門診進度記憶歸零、從頭觀察（關著的期間主程式可能已改查下一節，舊的「看診中」
    會永遠等不到回報）；代價同重開程式：等關診期間關掉再開，超過下班 15 分鐘就不補放煙火。
    沒有記憶時（剛開程式、剛打開寵物）靠 `offwork.unknown_rooms` 擋：這一輪主程式還沒查到、查詢錯誤、
    或只有快取而快取顯示還在看診的診間，一律當「不知道」，不放煙火、不報待診合計，等它有新鮮資料。
    「有在看」的跡象跟浮動門診 `should_show_room` 一致：有醫師姓名，或有有效看診號（醫師欄空白也算）。
    （副作用：設定了永遠查詢錯誤的診間，那台電腦就不會放下班煙火。）
    下班煙火一定要這一輪有新鮮資料（真的關診，或確定沒有在看的診間）而且沒有「沒確認」的診間；
    查詢失敗那一輪只會說「再撐一下」。任何一間看診中的待診人數不明，合計就當不知道，不報「最後一位」。
  - 籤卡與食物這種「自己冒出來」的新視窗，建立時持 `GUARD.admit()` 的鎖；熱鍵進行中就不建立
    （自動籤下一輪再跳），所以不會在熱鍵點擊／擷取畫面途中冒出來。煙火一天一次（`offwork_done`），不算跳舞次數與親密度；
    超過 15 分鐘才開程式就不補放。改時間後當天可以重新倒數。
- **出錯**：tick 連續失敗 30 次就自己關掉寵物，熱鍵與門診刷新不受影響；狀態檔暫時讀不到時不存檔，
  以免用預設值蓋掉使用者養的寵物。
- 驗證：`tests/test_desk_pet_2026_12_04.py`（純邏輯、像素圖、Tk 控制器與對話框、不搶焦點樣式）、
  `tests/test_desk_pet_fun_2026_12_04.py`（籤每節固定且都是好籤、再抽每次不同、倒數提醒不重說不補說、
  待診門檻與「看完了」、拖班時等關診才放煙火、一天放一次、沒門診的日子不倒數、籤卡不搶焦點並登記到
  GUARD、右鍵選單項目）。
  實際桌面上的外觀、拖曳、右鍵選單後焦點回到 HIS，需在院內電腦勾選後實機確認。

## CI pytest 四核平行（2026-10-16）

CI 的 `Pytest (全測試 + 覆蓋率)` 改用 pytest-xdist（版本固定 `pytest-xdist==3.8.0`，與
`tools/dev-env-setup.py` 的開發套件同一個 pin）：`-n 4 --dist loadfile --max-worker-restart 0`。
其餘參數、`timeout-minutes`、skip 宣告、分層覆蓋率門檻與型別債棘輪都沒有改。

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

wrapper 要求新的 evidence 目錄，拒絕重用；先移除隔離 checkout 的舊 `junit.xml`／`cov.json`。pytest 的失敗退出碼原樣保留；收尾診斷失敗不改成成功。`result.json` 的 `finished` 只表示 pytest 正常結束，**不表示通過**，仍須核對 exit code。子程序被終止、少了 sessionfinish、進度截斷或收尾未完成，都不是完整證據。`Validate pytest evidence` 另外核對完整 SHA、乾淨來源、run／attempt、終端與完成計數及報告雜湊；它不能取代 skip／coverage／型別／安全或 `_delivery.py`。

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

1. 讀取最新使用者定案、`AGENTS.md`、`REMOTE_CI_DELIVERY.md`、`_delivery_policy.json`；較早文件作歷史證據。
2. `git fetch origin` 後記錄完整 main SHA；查看 `git status --short`、版本、manifest、工作樹及未完成 review。保留他人修改，勿用 `git add -A` 混入交付。
3. pending 只有在後續 audit 列出**該完整 SHA**且附真正審查證據才結清；不能只查最近一次 passed。
4. 使用隔離 `codex/*` 分支。先有匿名重現及會失敗的回歸，再最小修正；無確認缺陷就停止改碼。

版本核對 `src/cmuh_common/version.py`、`manifest.json`。院內另記錄 `current.txt` 指向的版本及畫面版本；根目錄 `src/` 未必是本次啟動來源。HIS 版本是另一欄，不能當成程式版本。

## 可重跑的風險回歸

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
python -m unittest _test_delivery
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
python _delivery.py verify $candidateSha --phase candidate --wait 2700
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
python _delivery.py verify $candidateSha --phase main --wait 2700
if ($LASTEXITCODE -ne 0) { throw '正式 CI 尚未通過；不能宣告交付' }
```

`_delivery.py` 核對 policy 的 workflows、jobs、steps；不能以一個綠勾替代。缺失、應跑卻跳過、取消、逾時、讀不到都不通過。main 驗證後跑適用假環境 smoke，附證據才宣告交付；等待可分次查看，不更改門檻。

`--wait 2700` 是本機最多觀察 45 分鐘，不會修改 GitHub 工作流程的逾時限制。觀察期結束且回報 `in_progress` 時，該步仍未通過，停止後續發佈；先在 GitHub 核對原 run ID／完整 SHA 是否仍在執行，再對同一 SHA、同一 phase 重跑上面的 `verify` 命令繼續觀察。此命令只查證據，不會重啟 CI。不要只因本機等待結束就取消或重啟原工作流程。若 GitHub 已回報 failure、cancelled 或 timed_out，按真正失敗診斷；API 讀不到也不能推定仍在執行或已通過。

2026-10-15 起不再產生 audit commit。切換前遺留的 `Claude-Opus-5-Review: pending` commit 補審後，把每個精確 SHA 與審查證據記在 PR comment 或 issue，不重寫既有歷史。

每批保存：重現與風險、行為變化、SHA／版本、review／pending、本機結果、候選／正式 CI links、fake smoke、整包回退來源與實機待辦。合成測試不能寫成院內成功。

## 整包回退

更新切換 `versions/<版本>/src`、`current.txt`，也更新根目錄啟動器、`version_pointer.py` 等 extras。**只改指標、刪指標、只還原單檔或舊 src 都不是整包回退。** 操作狀態也不能倒退，否則可能重複寄信／打卡。

1. 維護者安排停機窗口，記錄版本及待確認寄送、打卡、HIS 操作；停止本專案六支程式、守護與其自動啟動／排程。確認已停止，勿終止其他專案的 Python／瀏覽器。
2. 在院內受控位置備份當下完整資料夾，以及最新設定、排班、帳本、待確認狀態；私有備份不進 Git 或診斷回報。保留權限及原安裝路徑。
3. 取得已驗證、資料格式相容的整包快照，包含程式、manifest、六支啟動器、版本解析器、版本目錄、指標與 extras。無配套快照／相容證據時，由維護者準備向前修正版，不臨時拼裝。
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
| 打卡讀取不明／點擊待確認 | 核對官方紀錄，保留持久化保護，不重複點擊／刪狀態解鎖。 |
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

HIS 基線、會診顯示與 maintain 降量是使用者後續另行指定的修正。較新的醫師定案移除照光病人 banner 自動識別，改由醫師確認病人；原視窗／處置欄／文字與 F12 檢查保留。不要用舊 goal 文字恢復已被取代的病人檢查。剩餘 pending 以精確 SHA／audit 核對，CI、離線量測與空 modelUsage 不代表 Opus 批准。

## 更新復原與環境重建（2026-10-03）

本輪基準為 `74d58cde6be0293d9fded50ccc7f4e9574131e19`。修正更新抑制期限及非寫入啟動器的復原失敗漏記，另補流程證據及開發工具；正式依賴、更新來源、資料格式及臨床／排班規則不變。無限大、NaN 等旗標內容視為損壞，下一次寫入修成有限期限；不藉此永久停用更新。兩秒鎖等待只在要求寫入抑制旗標時發生，不增加背景輪詢。

使用者已定案：復原未完成時保留**排班、點座標與守護程式**的非寫入工具例外。它們仍可啟動並記錄復原失敗，必要時 resolver 退回根目錄 `src`；這不代表版本一致或復原成功。臨床主程式、會診、打卡仍依各自既有守門，不放寬 HIS 寫入。先核對 `update_recovery.log`、`version_pointer.log`、實際啟動來源與版本；檔案占用解除後再以根目錄啟動器重試。不要為消除錯誤而刪 journal／備份，或直接執行版本樹源碼。

停機備份／程式回退須區分：

| 類型 | 保存及還原方式 |
| --- | --- |
| 配套程式 | 完整 `src`、`versions`、`current.txt`、manifest、啟動器、resolver 及 manifest 列出的 extras 配套還原；置換整棵程式樹，避免留下新版專有模組。舊樹先保留於院內受控位置，確認路徑後再操作。 |
| 最新業務狀態 | 保留整個當下 `settings`，包含設定／校正、排班保存／定案、`clock_state.json`、會診 baseline／notified／trigger／receipts 等；不得拿快照中的舊狀態覆蓋。帳密與臨床資料留在院內。 |
| SQLite | `delivery_ledger.sqlite3` 及診斷資料庫在 WAL 模式下可能另有 `-wal`、`-shm`；先停止所有 writer、關閉連線後備份完整狀態，不能在持續寫入時只複製主檔。無法確認停機一致性時先保留整組原檔，不自行拼接。 |
| 稽核鏈 | `action_ledger.jsonl`、anchor 及輪替代檔成組保存；單獨留最新 JSONL 不能證明完整鏈。 |
| 復原證據 | `.updater_commit.journal`、相應 `.bak`／交易備份、`.multiwrite.manifest.json` 與其備份一起保留，交由正式復原；不任意清除。 |
| 可重建快取 | `.deps_cache`、Python bytecode 可重新建立；不是寄送／打卡去重紀錄。抑制旗標與鎖檔不是業務去重解鎖工具，不以刪檔作為恢復手段。 |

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

## Excimer 舊病史日期換行辨識（2026-10-06）

近期 UVB 與過久的 Excimer 同時存在時，Excimer 的 `on` 與日期若被 HIS 實際換行分開，舊的逐行辨識會把它當成無日期的 Excimer，觸發跨欄位歧義。日期同行的原案例已能正確辨識；本次另修正日期續行，僅在分流副本接回明確相鄰的 `on`／日期，不改病歷的換行與內容。

沿用既有「超過兩個日曆月」的舊照光分流條件；近期、未標日期、無效日期、空行、其他照光項目及不確定的後續治療仍保留原本保護。正常 UVB 劑量與次數更新規則不變，過久 Excimer 與其他病史保持原文。匿名回歸涵蓋日期同行／換行、LF／CRLF／CR、同欄／不同欄及 F1–F3 寫入核心；並驗證近期或未確認的 Excimer 不會被當成過久病史。這不是院內實機驗收。

補審重現並修正兩項邊界：已完整辨識為 OMP 的後續病史日期不再決定 Excimer 新舊；只使用相鄰 Excimer 日期續行判斷。分行邊界與原辨識一致，僅 CR／LF；其他控制字元不能當成空行而隱藏未知續行醫令。回歸也核對 F1 分流及原文保存。未知病史格式仍保守保留歧義，不猜測治療是否重啟。

可重跑：

```powershell
python -m pytest -q tests/test_phototherapy_wrapped_history_2026_10_06.py tests/test_uvb_dose.py tests/test_uvb_golden.py tests/test_uvb_dose_safety_2026_07_25.py tests/test_uvb_excimer_multi.py tests/test_uvb_undated_multiline_2026_09_09.py tests/test_main_his_write_transaction_2026_09_25.py tests/test_main_his_memo_port_2026_09_24.py
```

院內仍須核對實際欄位內容、顯示版本及更新後劑量／次數；遇到真正同時有效的 UVB 與 Excimer，歧義保護仍適用。此修正的獨立 Opus 審查／精確 SHA 交付狀態以提交 trailer、後續 audit 與 CI 證據為準，不由本文宣稱審查結清。回退沿用本文件的整包回退流程，保留最新設定及操作帳本。
