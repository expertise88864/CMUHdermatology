# 程式地圖：想改什麼，去哪個檔案

給第一次接手的人。只列入口；每個檔案開頭的說明與 `tests/` 裡同名的測試才是細節。
改完要跑哪些回歸，見 [維護與交接手冊](maintenance_handoff.md) 的 A–F 組。

## 五支程式

根目錄的 `.pyw` 只是啟動器（處理更新與復原），真正的程式在 `src/`：

| 程式 | 進入點 | 主要工作 |
| --- | --- | --- |
| 主程式 | `src/main.py` | HIS 熱鍵、門診動態、掛號人數、止掛提醒 |
| 排班程式 | `src/scheduler.py` | 只開視窗；內容全在 `src/cmuh_common/roster/` |
| 會診查詢 | `src/consult_query.py` | 查會診清單、去識別、寄信；設定視窗的版面 `cmuh_common/consult_settings_view.py`；首頁 `consult_home.py`，要說什麼話在 `consult_glance.py` |
| 打卡程式 | `src/autoclock.py` | 時間到自動打卡、回讀官方紀錄；設定視窗的版面 `cmuh_common/clock_settings_view.py` |
| 守護程式 | `src/watchdog_runner.py` | 監看並重啟其他程式；邏輯在 `watchdog_core.py` |

另有一支只從主程式「小工具」開啟的查詢工具「診斷碼快查」：`src/diagnosis_codes.py`，自己一個行程，根目錄沒有啟動器。

共用模組都在 `src/cmuh_common/`，下面省略這段路徑。主視窗的分頁在 `src/main_window/`，
下面寫成 `main_window/檔名`；它們由 `main.py` 的 `AutomationApp` 繼承。

## 主程式

| 想改 | 看這裡 |
| --- | --- |
| F1–F3 照光劑量的計算 | `uvb_dose.py`；日期怎麼讀、怎麼寫回在 `uvb_dates.py`（都不碰畫面，有測試） |
| F1–F3 照光的讀寫流程 | `main.py` 的 `_update_uvb_dose_core`；備註欄讀寫 `his_memo_port.py` |
| F2／F3 的療程 2／3 與卡號：規則、讀「醫師上次」清單（`his_visit_history.py`）；詢問醫師、填卡號（`photo_course.py`） | `his_visit_history.py` |
| F9／F10 每一步的確認（選項選到了沒、片語帶回了沒） | `his_consent.py` |
| 熱鍵做到一半要醫師勾選時開視窗、等答案（F4、F6 共用） | `main_window/ask_doctor.py` |
| F9／F10 同意書 | `main.py` 的 `script_F9_F10_consent_form_adaptive`、`_f9_f10_round*` |
| F11 | `main.py` 的 `_f11_*`；療程欄讀值 `course_value.py` |
| F8 快速文字的預設內容 | `settings_defaults.py` |
| 打醫令代碼、改療程與身份欄（F1–F4、F11 共用）、找 HIS 主視窗 | `his_input.py` |
| F4 醫令選單：清單、內容比對、連續輸入（`his_orders.py`）；選單視窗與設定頁的清單（`main_window/order_menu.py`） | `his_orders.py` |
| 熱鍵在背景跑時不搶走醫師的視窗 | `foreground_guard.py` |
| 找子視窗、點按鈕、送按鍵 | `his_window.py` |
| 讀寫 HIS 欄位文字（帶逾時、分辨「空白」和「沒讀到」） | `his_text.py` |
| F12 中止、等醫師回答時不解鎖 | `hotkey_state.py` |
| 院方改版後的選單代碼、版本 | `his_contract.py`；比對規則 `contract_canary.py` |
| HIS 改版通知、熱鍵操作紀錄與健康檢查 | `his_audit.py`；紀錄檔 `action_ledger.py` |
| 熱鍵註冊與失效自救 | `main.py` 的 `setup_hotkeys`；`hotkey_guardian.py` |
| 門診動態分頁：抓燈號、更新迴圈 | `main_window/clinic_tab.py`；看診／關診判斷 `clinic_state.py`、歷史統計 `clinic_history.py`、存檔 `clinic_store.py` |
| 門診月曆（總覽，含上方的週次按鈕 `week_choice.py`）的資料與止掛提醒 | `main_window/calendar_grid.py` |
| 門診動態的表格 | `main_window/clinic_table.py` |
| 小工具頁：程式清單、院內地點查詢 | `main_window/tool_row.py`、`place_finder.py`、`floor_chart.py`（各棟樓層圖）；查詢與護理站縮寫在 `floor_guide.py`（`WARDS` 是人工補的位置，`UNPLACED` 是還不知道位置的），樓層資料由 `tools/floor_guide/build.py` 從醫院網頁產生 |
| 接駁車頁與左側欄的下一班 | 畫面 `main_window/shuttle_page.py`、路線圖 `shuttle_map.py`、圖片 `shuttle_art.py`；時刻表與推算 `shuttle.py` |
| 門診月曆的畫面與滑鼠指到就亮起來 | `main_window/calendar_view.py` |
| 點醫師後列出十週門診 | `main_window/doctor_panel.py` |
| 點一節門診預約掛號 | `main_window/booking_dialog.py`、`cmuh_common/booking.py` |
| 查詢或取消掛號 | `main_window/records_dialog.py`；一次一頁的小視窗 `page_dialog.py`（和預約共用） |
| 設定頁找醫師、帶入整科 | `main_window/doctor_finder.py`；全院名單 `doctor_directory.py`，資料 `doctor_directory_data.py` |
| 今天哪一診還在看、哪一診看完了（總覽用） | `main_window/today_sessions.py`；由 `clinic_tab.py` 記錄 |
| 額滿後仍顯示最後一次讀到的人數 | `main_window/last_counts.py` |
| 主視窗外框：頁首、分頁切換、捷徑、資料時間 | `main_window/shell.py` |
| 左側選單、值班、打卡燈號 | `main_window/sidebar.py`；選單圖示和標誌在 `page_art.py`（自己畫，不用系統圖示字型） |
| 左下角的熱鍵狀態文字 | `main_window/hotkey_status.py` |
| 共用的顏色、字型、依螢幕大小放大（改畫面先看這裡；預覽工具在 `tools/ui_preview/`） | `cmuh_common/ui_theme.py` |
| 共用的按鈕、輸入框、開關、捲軸樣式 | `cmuh_common/ui_widgets.py` |
| 共用的排版：標題、卡片、一行一項、捲動區、中英文換行、自動換行的按鈕列、視窗大小 | `cmuh_common/ui_layout.py` |
| 右下角的提示訊息（不搶焦點、熱鍵執行中不顯示） | `main_window/notices.py` |
| F8–F10 沒做成時，提示要寫的話（停在哪一步、接下來怎麼辦） | `main_window/not_done.py`；`main.py` 只記下做到哪一步 |
| 記住視窗大小、位置與頁面 | `main_window/window_memory.py` |
| 更新後說改了什麼 | `main_window/whats_new.py` 的 `NEWS`，最新的寫在最上面 |
| 自動重開之前先看有沒有做到一半的東西 | `main_window/unfinished.py` |
| 這一塊畫面是不是整個被蓋住（蓋住時動畫先停） | `window_cover.py` |
| 資源用量紀錄 | `resource_meter.py` |
| 開程式時先畫好中文字 | `cmuh_common/glyph_warmup.py` |
| 略過的錯誤留一行紀錄（種類、第幾次，不記內容） | `cmuh_common/quiet_errors.py` |
| 設定分頁：分類、欄位、未儲存提示 | `main_window/settings_page.py` |
| 設定分頁：存檔、還原預設、醫師名單 | `main_window/settings_tab.py`；讀檔 `app_settings.py`、預設值 `settings_defaults.py` |
| 診間浮動小視窗 | 顯示哪些診間 `main_window/clinic_widget.py`；畫面 `floating_clinic.py` |
| 「帶入診斷碼」（F6、F7 上的按鈕） | 流程與勾選視窗 `main_window/diagnosis_fill.py`，右邊的六格 `diagnosis_cells.py`，視窗裡的搜尋 `diagnosis_search.py`，「再選細一點」`diagnosis_finer.py`，先勾的有沒有被留下 `diagnosis_kept.py`（只記代碼和次數）；從病歷找診斷 `dxcodes/notes.py`；讀寫 HIS 診斷欄 `his_diagnosis.py` |
| 掛號人數：抓網頁／解析／分院規則 | `reg52_fetch.py`／`reg52_parse.py`／`reg52_branch_policy.py` |
| 止掛人數門檻 | `threshold_policy.py` |
| 設定頁「止掛提醒」：加入醫師、各診人數、收件人 | `main_window/alert_settings.py`；規則和舊設定的沿用在 `threshold_policy.py` 的 `alert_doctors` |
| 止掛提醒：提醒誰、寄過沒有、未來四週檢查 | `stop_signup_alerts.py`；紀錄檔 `alert_state.py`；近期診次的彈窗在 `main.py` 的 `_update_grid_data` |
| 止掛與維護通知的寄送、回查 | `alert_mail.py` |
| 縮寫展開 | 鍵盤攔截與展開 `abbrev_engine.py`；頁面與掛載 `abbrev_tab.py` |
| 值班定時打卡（系統列右鍵；上班後 7 分鐘下班、隔 31 分鐘再上班；規定是 6 和 30） | 時間規則 `clock/duty_plan.py`、流程與存檔 `duty_clock.py`、好幾個帳號 `duty_group.py`、網頁操作 `duty_portal.py`、啟動視窗、進度視窗與選單 `duty_dialog.py`／`duty_status.py`／`duty_menu.py`、失敗原因 `trouble.py` |
| 固定打卡按了一直沒有紀錄，要不要再按一次；設定檔壞掉、設定視窗忘了關 | `clock/again.py`、`bad_config.py`、`forgotten.py` |
| 打卡狀態燈號（只查詢，不打卡）、點燈號設定查詢帳號 | `clock_status.py` |
| 值班醫師兩行（今天、本週六） | `duty_query.py`；文字排法 `duty_summary.py` |
| 全黑螢幕 | `screen_blackout.py` |

## 診斷碼快查（`src/dxcodes/`）

| 想改 | 看這裡 |
| --- | --- |
| 某個病名對到的代碼不對 | 先改 `tools/diagnosis_codes/words/names.txt`（一行一個代碼、逐條審過的說法，優先於其他所有來源），再跑 `tools/diagnosis_codes/pack_words.py`；有好幾種意思的放 `names_many.txt`，讀到時只列出來不勾 |
| 皮膚科的俗名、縮寫、分類、第一頁的常用清單、哪些診斷要選部位 | `catalog.py`（代碼打錯測試會擋） |
| 左邊可以收合的分類、左下角的縮寫科別 | `side.py`；哪些代碼屬於哪一科 `specialty.py` |
| 各科常用縮寫（一科一行，照快查左下角勾選的科別認） | `shorthand.py`（代碼打錯測試會擋） |
| 其他科的俗名、縮寫，以及同一種病最常用的代碼 | `general.py`（`MEANS`：整個詞就是這個意思時，讀病歷和搜尋都優先用這個代碼） |
| 健保署出新版代碼、英文同義詞索引 | 重跑 `tools/diagnosis_codes/build.py` 產生 `packed.py`；用法寫在檔案開頭 |
| 公開資料的同義詞、中文說法、縮寫 | 重跑 `tools/diagnosis_codes/synonyms.py` 產生 `packed_more.py`；來源、授權和挑選原則寫在檔案開頭。讀病歷只用可靠的那一部分 |
| 規則什麼時候編譯、同一份病歷不重複算 | `quick.py` |
| 整理好的字典存在本機、更新後重新整理 | `saved.py`；省記憶體的存法 `compact.py`（改了要拿新舊兩版跑同一批病歷，逐字比對） |
| 公開資料的同義詞對錯代碼 | `tools/diagnosis_codes/words/corrections.txt`，再跑 `correct_more.py` |
| 從病歷讀診斷 | 流程與字典 `notes.py`；平常的字、檢查值、藥名、量表先換掉 `everyday.py`；「全名（縮寫）」整份照那個意思讀 `defined.py`；一般病名前有看不懂的字 `fronts.py`；年齡、性別、官方不並列 `by_book.py`；各種寫法先統一 `same_way.py`，句型與異體字 `wordings.py`，脊椎節段、牙位、傷口縮寫 `levels.py`；整份讀完後補細、判斷夠不夠確定 `sure.py`；「沒有」「不確定」「以前有」「家人有」怎麼看 `phrases.py`；日期 `dates.py` |
| 其他科整句的寫法（「s/p polypectomy」「trigger finger, Rt 4th」），和同一個縮寫在別科的意思 | `stated.py` |
| 牙科：牙位、蛀牙的面和深度、牙周、假牙、矯正（牙科病歷才會進來） | `teeth.py` |
| 開完刀回診、拆線、洗腎、治療結束的癌症要勾哪一個 | `aftercare.py`；第幾次來（第七碼 A／D）`fractures.py` 的 `Story` |
| 要看別的欄位才知道的：今天打化療、中風滿四週的後遺症、哪一眼、哪一指 | `whole_note.py`（沒勾皮膚科時） |
| 腫瘤；外科與血液；內科；婦產、兒科、泌尿；眼科、耳鼻喉、牙科；骨科、復健；外傷、急診 | `tumours.py`；`surgical.py`；`inner.py`；`clinics.py`、`clinic_words.py`；`eyeent.py`、`eyeent_names.py`；`bones.py`、`closer.py`；`fractures.py`、`injuries.py`、`emergency.py` |
| 培養出來的細菌（MRSA 接在感染後面，其他只列出來） | `germs.py` |
| 病名旁邊寫的種類、嚴重度、緩解 | `kinds.py` |
| 「建議改成…」「建議加上…」，和官方規定要合併或排前面的代碼 | `better.py`、`partners.py` |
| 哪一科照主程式的科別認縮寫、哪一科可以先勾 | `department.py`（`OPEN`：通過考題的科別） |
| 左右、部位、第幾期 | `narrow.py`；代碼本身就分部位的病（潰瘍、癬、蜂窩性組織炎、皮膚癌）`places.py`；糖尿病、高血壓和腎病、心衰竭的合併碼在 `notes.py` 的 `_together` |
| 對得準不準 | `tests/data/diagnosis_terms.tsv` 約 1,690 題，規則的測試在 `tests/test_diagnosis_meanings_2026_12_25.py`；發現對錯的詞就加一題，再改 `words/names.txt` |
| 搜尋與排序、打錯字時怎麼放寬 | `search.py`（打的是整個病名時，用 `notes.Reader.name` 的同一套規則解讀）；異體字與寫法統一 `words.py` |
| 從官方名稱判斷部位與左右 | `sites.py`；人體圖 `body_map.py` |
| 視窗、清單、右邊的詳細資料 | `window.py`、`result_list.py`、`details.py` |
| 常用與釘選（`settings/diagnosis_codes.json`，只有代碼，沒有病人資料） | `usage.py` |

## 排班（`roster/`）

| 想改 | 看這裡 |
| --- | --- |
| R／VS 值班的硬規則 | `rules.py` |
| R／VS 求解與放寬順序 | `solve_rvs.py`；VS 的先後取捨 `vs_preferences.py` |
| PGY／Clerk 日排班 | `solve_day.py` |
| 讀檔、存檔、多台電腦同步 | `storage.py`、`gitsync_storage.py` |
| 畫面按下去之後做什麼 | `service.py` |
| 畫面本身 | `ui/`（`duty.py`、`day_tab.py`、`settings.py`；兩頁共用的月曆 `month_board.py`） |
| 匯出 Excel／Word／PDF | `export_xlsx.py`、`export_docx.py`、`export_pdf.py` |

## 共用

| 想改 | 看這裡 |
| --- | --- |
| 設定檔的原廠預設值 | `settings_defaults.py`；載入 `app_settings.py` |
| 安全寫檔 | `atomic_io.py`（不要自己開檔覆寫設定） |
| 啟動時檢查、安裝套件 | `deps_runtime.py`；哪支程式何時核對過 `deps_record.py`；安裝視窗 `deps_installer.py` |
| 寄信、收信 | `smtp_mail.py`、`imap_reader.py` |
| 通知信寄給誰（預設名單） | 各電腦的 `settings/mail_contacts.json`；程式在 `mail_contacts.py` |
| 信有沒有寄到、要不要重寄 | `delivery_ledger.py`、`delivery_reconcile.py` |
| 線上更新 | `updater.py`；更新失敗的復原 `src/bootstrap_recovery.py` |
| 紀錄裡不能出現的個資 | `debug_privacy.py`、`audit_events.py` |

小遊戲與桌面寵物見 [休閒模式與桌面寵物維護說明](maintenance_games.md)。

## 新程式要放哪裡

- **不要再加進 `main.py`。** CI 會檢查大檔的行數（`tools/ci/size_ceilings.json`），超過上限就不通過。
- 先找已經負責那件事的模組；沒有才在 `cmuh_common/` 開新檔，檔案開頭寫清楚它負責什麼。
- 能不碰畫面、HIS 與網路的計算就寫成純函式，直接用假資料測。
- 從 `main.py` 搬出程式時只搬家、不改行為，做法見
  [主程式分層計畫](P2-06_main分層施工計畫_2026-07-31.md)；搬完把上限調低。
