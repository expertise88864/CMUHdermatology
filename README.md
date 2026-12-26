# CMUH Dermatology 臨床自動化工具

中國醫藥大學附設醫院皮膚部日常使用的 Windows 桌面系統，把醫院資訊系統（HIS）的重複操作、會診通知、門診監看、
排班與打卡自動化。HIS 沒有 API、院方系統也不能修改，所以只能從外部整合：Win32 視窗訊息、網頁與信箱。

最難的部分不是「自動按按鈕」，而是**對方隨時可能改版、逾時或只做了一半，程式仍要知道病歷到底寫進去了沒有**。
整個設計都圍繞這件事：寫前重讀、寫後讀回，結果不明就停下來交給人，不猜、不重試。

![主程式總覽：兩週門診的掛號人數](docs/images/overview.png)

<sub>主程式的總覽，姓名與人數都是假資料。</sub>

| 項目 | 內容 |
| --- | --- |
| 平台 | Windows 10／11、Python 3.13、Tkinter；單機執行，沒有伺服器 |
| 型態 | 五支獨立程式＋一支查詢工具，共用一個函式庫；每台診間電腦各自執行、自動更新 |
| 主要技術 | Win32（ctypes／pywin32）、OR-Tools CP-SAT、SQLite、Selenium、requests、SMTP／IMAP |
| 規模 | `src/` 約 13.9 萬行，其中 2.7 萬行是與臨床無關的休閒功能；測試約 8,500 個函式（2026-12-25） |
| 交付 | 候選分支 → 完整 CI＋獨立模型審查 → 同一個 SHA 快轉到 `main` → 各電腦核對雜湊後更新 |

**想直接看程式**，建議照這個順序，約半小時能掌握主要設計。每個檔案開頭都寫了它為什麼長這樣：

1. [`his_memo_port.py`](src/cmuh_common/his_memo_port.py)、[`main.py`](src/main.py) 的 `_update_uvb_dose_core`：一次病歷寫入從頭到尾。
2. [`test_main_his_write_transaction`](tests/test_main_his_write_transaction_2026_09_25.py)：同一段流程的競爭與讀回失敗，用假的 HIS 重現。
3. [`delivery_ledger.py`](src/cmuh_common/delivery_ledger.py)：「不知道有沒有寄到」怎麼存、怎麼收斂。
4. [`roster/service.py`](src/cmuh_common/roster/service.py) → [`solve_rvs.py`](src/cmuh_common/roster/solve_rvs.py)、[`solve_day.py`](src/cmuh_common/roster/solve_day.py)：排班從讀檔、求解到套用。
5. [`bootstrap_recovery.py`](src/bootstrap_recovery.py)、[`version_pointer.py`](version_pointer.py)：更新到一半斷電，下次怎麼開得起來。

## 功能

| 功能 | 做什麼 | 關鍵作法 |
| --- | --- | --- |
| HIS 熱鍵（F1–F4、F8–F12） | 照光劑量換算與寫回、勾選醫令一次輸入（F4）、同意書、結束看診；F12 隨時中止 | 規則式計算；寫前比對、寫後讀回 |
| 帶入診斷碼（F6） | 從病歷文字找出診斷，醫師勾選後把 ICD-10 填進診斷欄 | 詞彙比對加規則；沒有把握的附原文、不先勾；逐格讀回 |
| 診斷碼快查 | 用中英文、俗名、縮寫或代碼查全部科別的 ICD-10-CM 與對應的 ICD-9 | 離線比對七萬多個代碼；多義縮寫會提示確認 |
| 門診總覽 | 一次看兩週、最遠到第十週的掛號人數；標出看診中、額滿、止掛與快到門檻的診，達到門檻時寄信通知 | 背景輪詢、退避重試；舊資料明確標示；額滿後仍顯示最後一次讀到的人數 |
| 門診動態（F7） | 各診間目前看到幾號；可以縮成浮動小視窗 | 和總覽共用同一份看診狀態 |
| 掛號與取消掛號 | 掛號：填身分證或病歷號和生日，核對後送出一次；取消：填好院方查詢頁，由使用者自己勾「我不是機器人」並送出 | 不繞過驗證碼；沒收到回覆不重送；病人資料不存檔、不寫紀錄 |
| 換科別 | 設定裡選一科，帶入整科醫師，再自由增減；總覽跟著換 | 內建 758 位醫師、173 科的公開門診名單；每科改過的名單分開記住 |
| 會診通知 | 定時查住院會診，去識別後寄信；也能寄信觸發查詢 | 解析不出身分欄位就不輸出內容 |
| 排班 | 住院醫師／主治醫師值班，PGY／Clerk／外訓／家醫科每日排班；匯出 Excel、Word、PDF | CP-SAT 分層最佳化；無解時提出放寬建議；每格可查理由 |
| 自動打卡 | 依排程打卡並回讀官方紀錄；值班可另外預約一班的上下班次數 | 點擊前先記下待確認；結果不明先查證 |
| 院內資訊 | 護理站與診間在哪一棟哪一樓；八條院區接駁車的路線圖、時刻表和下一班倒數 | 院方公開資料整理後內建，不連網；車子位置是依時刻表推算，畫面上有註明 |
| 守護程式 | 監看會診與打卡程式，沒有回應時重啟；在設定頁開啟 | 主程式內與工作排程器兩層互相備援 |

另有與臨床功能分開的「休閒模式」（小遊戲、桌面寵物），見[說明](docs/maintenance_games.md)。

## 系統架構

```mermaid
flowchart TB
  GH["GitHub main"] -->|"manifest＋SHA-256"| L
  subgraph PC["每台診間電腦"]
    L["*.pyw 啟動器<br/>復原、選版本"]
    L --> M["主程式<br/>＋診斷碼快查"]
    L --> C["會診通知"]
    L --> A["打卡"]
    L --> S["排班"]
    W["守護程式"] -.->|"重啟"| C & A
  end
  M --> REG["掛號網頁<br/>HTTP"]
  M <--> HIS["HIS<br/>視窗訊息"]
  C <--> HIS
  C <--> MAIL["信箱<br/>SMTP／IMAP"]
  A <--> CLK["打卡網頁<br/>Selenium"]
  S <--> GR["班表儲存庫<br/>私有 Git"]
```

### 行程

| 程式 | 進入點 | 何時動作 | 自己保存的狀態 |
| --- | --- | --- | --- |
| 主程式 | `src/main.py`、`src/main_window/` | 熱鍵；背景輪詢 | 設定、快取、操作稽核帳本 |
| 會診通知 | `src/consult_query.py` | 排程；收到觸發信 | 寄送帳本（SQLite）、已通知紀錄 |
| 打卡 | `src/autoclock.py`、`src/clock/` | 排程；系統列選單 | 待確認的打卡、跨行程宣告 |
| 排班 | `src/scheduler.py` → `cmuh_common/roster/` | 使用者操作 | 每月一個 JSON，用 Git 同步 |
| 守護 | `src/watchdog_runner.py` | 工作排程器每 2 分鐘；主程式開著時另有一層每分鐘檢查 | 重啟紀錄 |
| 診斷碼快查 | `src/diagnosis_codes.py`、`src/dxcodes/` | 從主程式開啟 | 常用代碼（沒有病人資料） |

- 一支當掉不影響其他支。行程之間沒有本機伺服器，只靠 `settings/` 的檔案與跨行程鎖協調；守護程式以紀錄檔的更新時間判斷死活。
- **執行緒**：Tk 只在主執行緒操作。抓網頁、求解、寄信在背景執行，結果放進佇列，由主執行緒取出後更新畫面。
- **熱鍵**：在背景執行緒跑，同一時間只有一支；每一步都檢查 F12 取消旗標。

### 分層與相依方向

```mermaid
flowchart TB
  E["進入點與畫面<br/>main、main_window、consult_query、autoclock、scheduler"]
  D["領域邏輯：不碰畫面、Win32、網路<br/>uvb_dose、threshold_policy、clinic_state、reg52_parse、roster、dxcodes"]
  X["外部系統介面<br/>his_window、his_text、his_diagnosis、reg52_fetch、smtp_mail、imap_reader"]
  F["共用機制<br/>atomic_io、action_ledger、delivery_ledger、updater、ui_theme"]
  E --> D & X & F
  X --> F
```

函式庫不匯入進入點，領域邏輯不匯入 Tkinter、Win32 或網路套件，兩條都由 [`test_layering`](tests/test_layering_2026_12_23.py) 擋住
（`roster/ui/` 和診斷碼快查的視窗是畫面，不在此限）。所以劑量、排班、診斷碼比對都能用假資料直接測，不需要 HIS。

啟動器、`version_pointer.py` 與 `bootstrap_recovery.py` 在最外層，只用標準庫：它們要修的可能正是上面任何一個模組。

要改某個功能時去哪個檔案，見[程式地圖](docs/architecture_map.md)。

## 不能破壞的保證

改程式時先看這張表。每一條都有對應的測試。

| 保證 | 實作 | 測試（`tests/`） |
| --- | --- | --- |
| 讀完到寫入之間病歷變了，就不寫；寫後讀回不一致，警告而不重寫 | `his_memo_port.py`、`main.py` | `test_main_his_write_transaction_*` |
| 診斷碼一格確認完才打下一格，中途不符就停 | `his_diagnosis.py` | `test_diagnosis_fill_*` |
| 寄信前「正在寄」已寫入磁碟；結果不明的信不當成失敗重寄 | `delivery_ledger.py` | `test_delivery_*` |
| 兩個行程不會同時打同一次卡；擁有者當掉後可以接手 | `cross_process_claim.py` | `test_cross_process_claim_*` |
| 一次寫多個設定檔，中途斷電會還原成同一個版本 | `atomic_io.py` | `test_settings_multifile_commit_*`、`test_recovery_process_chain_*` |
| 更新中斷後，在載入任何共用模組之前先還原 | `bootstrap_recovery.py` | `test_launcher_recovery_order_*` |
| 求解期間有人改過資料，舊的班表不能套用 | `roster/fingerprint.py` | `test_roster_authoritative_inputs_*` |
| 稽核帳本只收代碼、數值與長度，刪改或截尾查得出來 | `audit_events.py`、`action_ledger.py` | `test_audit_events_*`、`test_action_ledger_*` |

帳本存在本機，擋不住能同時改寫帳本與錨點檔的人；它防的是意外與事後爭議，不是惡意攻擊。

## 關鍵流程

### 寫入 HIS（以 F1–F3 照光為例）

```mermaid
flowchart TB
  A["定位欄位、讀全文、解析"] --> C["規則判斷：可以寫嗎？"]
  C -->|"可寫"| D["重讀一次：內容變了嗎？"]
  C -->|"間隔太短／有歧義"| X["停止，請醫師判斷"]
  D -->|"變了"| X
  D -->|"沒變"| F["寫入一次、讀回：一致嗎？"]
  F -->|"是"| G["繼續開醫令"]
  F -->|"否／逾時"| Y["警告：可能已寫入，<br/>請人工核對"]
```

重複寫入病歷比沒寫入更難發現，所以寫入不自動重試。劑量規則是固定程式碼（`uvb_dose.py`），沒有模型參與。
病人身分由醫師在按熱鍵前確認，程式不做比對。

### 診斷碼：從病歷文字到 ICD-10

門診病歷是自由文字，中英文、縮寫、俗名和 `r/o` 混著寫；診斷欄要的是可以申報的官方代碼。
這一段全部在本機以查表和規則完成，不使用語言模型；病歷文字不離開這台電腦，也不寫進紀錄。

```mermaid
flowchart TB
  A["病史、徵候、處置<br/>斷句、日期、比對病名"] --> D{"是這個病人現在的診斷？"}
  D -->|"是"| E["選到最細的代碼、<br/>合併碼、去重複<br/>（先勾）"]
  D -->|"不確定"| U["列出、附病歷原文<br/>（不勾）"]
  D -->|"病歷寫沒有"| X["收在最下面<br/>（不勾）"]
  E & U & X --> G["醫師勾選"]
  G --> H["逐格輸入、讀回，<br/>等 HIS 帶出 ICD-9"]
```

- **資料**：代碼與中文名稱以健保署公布的為準。官方索引、Disease Ontology、Mondo、Orphanet、NCI Thesaurus、Wikidata、
  國家教育研究院學術名詞等只補「同一個病的別種說法」，不能新增或改掉代碼（有測試）。
  由 [`tools/diagnosis_codes/`](tools/diagnosis_codes/) 產生，更新年度版本只要重跑；來源與授權寫在產生的檔案開頭。
- **不確定的情況**：「no DM, HTN, on aspirin」看不出有沒有高血壓；CAD 可能是冠狀動脈疾病或慢性光化性皮膚炎。這些都交給醫師決定，不替醫師猜。
- **縮寫分科別**：AS 在心臟科是主動脈瓣狹窄，在風濕科是僵直性脊椎炎，所以由使用者勾選要認哪幾科。
- **編碼規則**：糖尿病、高血壓合併腎病或心衰竭時改用合併碼；同一類代碼不重複列，但清楚寫了兩個不同的病或不同部位時兩個都勾。
- **輸入**：直接對欄位送字，不移動滑鼠；HIS 帶出 ICD-9 才輸入下一格，不用固定延遲。
- **準確度**：約 1,690 題的詞彙題庫是 CI 的門檻。整份病歷另外用自編考題檢查：出題者沒看過程式，先依官方索引寫好答案並封存，再讓程式作答。
  最近四份各 520 題，第一次作答時答對 91%、88%、86% 和 90%，勾錯代碼 1.9%、2.5%、2.5% 和 2.9%，其餘是漏掉、不夠細或多問。
  外傷另外由 `injuries.py` 依傷別、部位、左右和指別組出代碼；同樣方式出的 302 題外傷考題，第一次作答答對 85%、勾錯 1.7%，修正後再用沒跑過的 61 題檢查，答對 57 題、勾錯 2 題。
  考題不是真實病歷，實際使用可能不同；罕見病的說法收錄也比較少（前一版用美國國家醫學圖書館的病名清單取樣 2,400 題，代碼完全相同的約 45%）。因此輸出一律當成建議，由醫師勾選。

### 排班

1. **前置檢查**：名單、請假、指定值班互相矛盾時，先用文字說明，不進求解器。
2. **求解**：值班用 CP-SAT。每日排班先以固定順序填入必要工作（照光、治療室、切片室），再由 CP-SAT 依優先順序分層平衡；
   後面的層不能讓前面的層變差。
3. **無解**：找出最少要放寬哪幾條規則，由使用者確認後才重算。
4. **套用**：核對輸入指紋與資料版本，不一致就不覆蓋。

固定亂數種子、單執行緒、鎖定求解器版本；在時限內解完時，同樣的輸入得到同樣的班表。值班上限 20 秒，每日排班 180 秒且可取消。
改動求解邏輯時，用同一批合成案例成對比較速度與品質，品質變差就不採用（[量測方法](docs/第三期排班效能與品質守門_2026-09-24.md)）。

### 更新與復原

各電腦依 `manifest.json` 下載，逐檔核對 SHA-256，全部成功才寫入 `versions/<版本>/`，再以一次改名切換 `current.txt`。
指標指到不完整的版本時，退回安裝目錄裡的版本並留下紀錄。根目錄的啟動器不能分版本，用復原日誌保護：
換到一半斷電，下次啟動先還原再載入程式。

## 設計取捨

| 問題 | 選擇 | 代價 |
| --- | --- | --- |
| HIS 沒有 API | 直接對視窗控制項讀寫；少數讀不到文字的欄位用 Windows 內建 OCR，沒有把握就留給人填 | 院方改版可能失效，所以另外比對版本與畫面特徵（`contract_canary.py`） |
| 偵測到 HIS 改版 | 通知維護者，不全面停用熱鍵；選單代碼無法確定時不送出 | 最後一道判斷在醫師，因此每次動作都留稽核紀錄 |
| 外部動作結果不明 | 記成第三種狀態，先查證再決定 | 需要人工處理少數待確認項目 |
| 多台電腦共用班表 | JSON＋私有 Git 儲存庫；同一個檔案衝突時交給人處理 | 沒有即時協作，換來離線可用、完整歷史、免伺服器 |
| 沒有伺服器與專職維運 | 單機安裝、自動更新、守護行程 | 每台電腦的環境差異要由安裝與修復程式吸收 |
| 診斷判讀不用語言模型 | 查表加規則 | 沒收錄的說法認不得；換來離線、可重現、每個結果都能追到規則 |

**隱私**：`settings/`、帳密與班表不進版本庫；會診信件移除姓名與病歷號，不附截圖。
執行時不呼叫任何大型語言模型，病人資料不送往 AI 服務。

## 測試與交付

| 關卡 | 內容 |
| --- | --- |
| 測試 | pytest，Windows／Python 3.13；HIS、郵件與網頁都用假物件，每個測試有自己的設定目錄 |
| 覆蓋率下限 | 共用函式庫 73.8%、各程式進入點 22.9%、整體 51.0%，低於就擋下 |
| 靜態檢查 | Ruff、Pyright；既有型別問題列為基準，新增就擋下；大檔有行數上限；跳過的測試要事先宣告 |
| 安全 | CodeQL、gitleaks、pip-audit |
| 審查 | 程式由醫師與 Claude 共同開發；每個 PR 再由另一家公司的模型（Gemini）唯讀審查，意見逐條查證後才修改 |
| 發佈 | pre-push hook 核對同一個 SHA 的 CI 與審查狀態；發佈後在 `main` 再驗一次 |

審查額度用完時標記待補審，可以先上線但不算通過；CI 沒有這種例外。規則全文見[交付規則](docs/REMOTE_CI_DELIVERY.md)。

## 已知限制與技術債

- `main.py`（約 9,700 行）與 `consult_query.py`（約 11,400 行）仍然過大。主視窗已拆到 `src/main_window/`，但用 mixin 組合，
  狀態仍在同一個物件上。CI 有行數上限，不能再變大；下一步見[熱鍵拆分計畫](docs/HIS熱鍵拆分計畫_2026-12-22.md)。
- 進入點的覆蓋率低：這些程式碼直接操作視窗與院內系統，靠[院內驗收](docs/hospital_acceptance_template.md)補足，沒有自動化的端對端測試。
- 只針對本院皮膚部的 HIS 畫面與排班規則設計，換院區需要重新校正。

## 開發環境

需要 Windows 與 Python 3.13。開發工具預設只檢查，不修改環境：

```powershell
python -X utf8 tools/dev-env-setup.py check
python -X utf8 tools/dev-env-setup.py apply --venv .venv
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m pytest -q tests/test_roster_core.py
```

測試只用假資料。不要直接執行 `src/*.py` 或啟動正式的 `.pyw` 當作測試：前者會略過版本選擇與復原，後者會連上真實系統。
畫面修改可用 [`tools/ui_preview/`](tools/ui_preview/README.md) 以假資料產生各種解析度的截圖。

```text
*.pyw               五支程式的啟動器
src/                應用程式；main_window/ 是主視窗，cmuh_common/ 是共用函式庫，其中 roster/ 是排班引擎
tests/              自動測試
tools/  scripts/    開發、量測與發佈工具；CI 基準在 tools/ci/
docs/               設計、量測、驗收與維護文件
維護工具/            診間電腦上的修復與診斷腳本
settings/ logs/ versions/   各電腦的本機資料，不進版本庫
```

`manifest.json`、`version_pointer.py`、`current.txt`、`requirements*.txt` 由啟動器與更新程式依固定路徑讀取，不能移動。

## 文件

1. [程式地圖](docs/architecture_map.md)：功能對應到檔案。
2. [維護與交接手冊](docs/maintenance_handoff.md)：開發環境、各功能的回歸測試、發佈與回退。
3. [交付規則](docs/REMOTE_CI_DELIVERY.md)、`AGENTS.md`：分支、審查與上線條件。

深入主題：[架構與責任邊界](docs/第一期架構與驗收_2026-09-23.md)、
[HIS 寫入流程](docs/第五期主程式HIS寫入流程與驗收_2026-09-25.md)、
[版本切換設計](docs/批次L_版本化目錄與原子切換_設計_2026-08-03.md)、
[會診與打卡執行摘要](docs/runtime_diagnostics_2026-09-28.md)、
[操作效能量測](docs/操作效能量測_2026-10-09.md)。

## 安裝（診間電腦）

1. 只要 `第一次執行先點我.bat` 這一個檔案，用隨身碟帶過去或從 GitHub 下載都可以，不必先下載整個程式。
2. 點兩下它，在安裝視窗按「開始安裝」。它會下載程式、安裝 Python 與套件、建立桌面捷徑，中途不用再按。
   需要自動打卡或寄會診單的那一台，先勾起來再按（全科各一台就好）。不需要系統管理員身分；
   有勾「開機後自動開啟」時，最後 Windows 會問一次是否允許。
3. 按「開啟主程式」就能用，之後會自動更新。要顯示打卡狀態的電腦，點主程式的「打卡」燈號輸入查詢帳號，只存在這台電腦。

壞掉時再點一次同一個檔案就是修復，`settings/` 不會被動到；視窗開不起來時會改在黑色視窗裡照樣裝完。只缺套件時點 `安裝Python.bat`，
開機自動啟動用 `安裝開機自動啟動.cmd`。安裝問題先看 `settings/python_setup.log` 與 `settings/dependency_install.log`。
