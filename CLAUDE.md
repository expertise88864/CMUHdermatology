# Project agreements

## Claude Code 接手入口

先讀 [AGENTS.md](AGENTS.md)、[交付規則](docs/REMOTE_CI_DELIVERY.md) 與
[維護手冊的開發入口](docs/maintenance_handoff.md#安全開發與候選發佈2026-10-07)。
較早文件中的裸提交訊息、全域環境搬家腳本及直接推 main 指令是歷史流程，
不能代替目前命令。未完成審查依完整 SHA 與後續 audit 核對，不以單一 passed 推定全部結清。

使用新的隔離 `codex/*` 工作副本，先查看 `git status --short`、`git rev-parse HEAD`、
`git rev-parse origin/main` 及 `git config --get core.hooksPath`；保留其他工作副本與使用者修改。
開發測試使用匿名 fixtures，不複製正式 `settings/`，也不啟動六支正式程式作 smoke。
開發環境工具預設只檢查；需建立環境時明確使用 `apply`，不修改全域模型／MCP／規則。

| 修改方向 | 來源入口 | 相關驗證入口 |
| --- | --- | --- |
| HIS 熱鍵、門診刷新 | `src/main.py`、`src/cmuh_common/his_memo_port.py`、`uvb_dose.py` | 手冊 A 組與照光日期換行回歸 |
| 排班 | `src/scheduler.py`、`src/cmuh_common/roster/` | 手冊 B 組與既有品質 benchmark |
| 會診與郵件 | `src/consult_query.py`、`delivery_ledger.py` | 手冊 C 組 |
| 打卡 | `src/autoclock.py`、`src/cmuh_common/action_ledger.py` | 手冊 D 組 |
| 啟動／復原／守護 | 根目錄六支 `.pyw`、`version_pointer.py`、`src/bootstrap_recovery.py`、`watchdog_runner.py` | 手冊 E 組與新程序復原回歸 |
| 開發交付 | `scripts/push_helper.py`、`tools/dev-env-setup.py`、`tools/delivery/_delivery.py` | 手冊安全開發入口與 Delivery contract |

詳細模組責任、已定案行為、整包回退及院內待驗收項目留在
[維護與交接手冊](docs/maintenance_handoff.md)；新增功能可以另立明確範圍，
臨床／排班規則的語意變更仍需使用者定案。

## 最新使用者定案：所有 review 與第二意見一律 Gemini 4 Neon／high（2026-12-23；2026-12-19 起原為 xhigh，因太花額度改 high）

本節優先於下方所有關於審查模型與 effort 的敘述（下方 gpt-6.3-astra／gpt-6.2-astra／gpt-6.1-sol 一律讀成 Gemini 4 Neon／high）；每個 PR 審一次、read-only、逐條驗證 finding、`--resume` 到 APPROVE、一次 `--rebuttal`、quota-pending、CI、資料保護與醫療內容核可等要求不變。
- diff review、PR review、續審、反駁續審、quota-pending 補審，以及諮詢第二意見，一律 Antigravity CLI（`agy`）的 `gemini-4-neon-high`，經 `tools/pr_review.py` → `tools/gemini_review.py`；第二意見用 `python tools/gemini_review.py ask <問題檔>`。不得 fallback 到其他模型或 effort，不再使用 `codex exec`／`tools/codex_review.sh`（舊 wrapper 與 `codex_review_identity.py` 暫留不用，刪除需使用者同意）。
- commit status 改為 `gemini-review/gemini-4-neon-high`；推 main 的 pre-push hook（`tools/delivery/_delivery.py`）只認這個 context。`gemini-review/gemini-4-neon-xhigh` 與所有 `codex-review/gpt-*` context 的 APPROVE 只代表切換前已審（已合併者不再列待審），不再能放行 main；它們的 quota-pending 以新模型補審；舊 Codex session 不能續審，要重開第一輪。
- `agy` 沒有唯讀沙箱，wrapper 自己 fail closed：唯讀代理 `ro-reviewer`（只有讀檔與執行指令，無網路搜尋／瀏覽器／子代理／MCP，定義檔逐字比對）、`tools/gemini_review_settings.json`（拒絕寫檔與 URL，只允許純 git 唯讀子指令）、跑完稽核每個工具步驟與 HEAD／工作樹不變，並從本機對話紀錄證明每次生成都是 `gemini-4-neon` + high 代碼；證明不了就不算一輪（exit 6）。
- wrapper 只審「checkout 出來的 HEAD」：補審歷史 PR 時在目前 main 的 checkout 執行 `git worktree add --detach <路徑> <PR head>`，再 `python tools/pr_review.py --pr <號碼> --worktree <路徑>`（審查工具與模型用目前版本；不可直接 checkout 舊 head 再跑，那會退回舊工具與舊模型）。
- 只認 Antigravity CLI 1.6.1（winget `Google.AntigravityCLI`，2026-12-19 安裝並登入 Google AI Pro）；升級前須重新核對模型代碼，否則 fail closed。

## 舊定案：所有 review 與第二意見一律 gpt-6.3-astra／medium（2026-12-12，已由上方 2026-12-19 取代）

本節優先於下方所有關於審查模型與 effort 的較舊敘述（下方 2026-11-18 的 gpt-6.2-astra 一節已由本節取代）；每個 PR 一次、CI、資料保護與醫療內容核可要求不變。
- PR review、diff review、`--resume` 續審、反駁續審與 pending 補審，以及「諮詢第二意見」的 `codex exec`，一律由 `gpt-6.3-astra`、reasoning effort `medium` 執行；review 經 `tools/pr_review.py`／`tools/codex_review.sh`（唯讀、`--ignore-user-config`、無 web search／apps），以 session 紀錄驗證實際模型，證明不了就不算一輪；不得 fallback 到其他模型或其他 effort。
- PR commit status 改為 `codex-review/gpt-6.3-astra`；推 main 的 pre-push hook 只承認這個 context，舊 `codex-review/gpt-6.2-astra` 與 `codex-review/gpt-6.1-sol` status 不再算核准（只用來找補審範圍）；gpt-6.2-astra 開的 session 不能續審。
- CLI：gpt-6.3-astra 需要 Codex CLI 0.177.3 以上（2026-12-12 實測 0.169.1 被拒）；wrapper 只用原生 `codex.exe`、挑本機版本最高者。不可用時先問使用者，不得默默降級。

## 已由 2026-12-12 定案取代：所有 code review 一律 gpt-6.2-astra／medium（2026-11-18）

本節優先於下方所有關於審查模型與 effort 的較舊敘述（含 2026-10-14 的 gpt-6.1-sol／xhigh）；每個 PR 一次、CI、資料保護與醫療內容核可要求不變。
- PR review、diff review、`--resume` 續審與 pending 補審一律由 `gpt-6.2-astra`、reasoning effort `medium` 執行，經 `tools/pr_review.py`／`tools/codex_review.sh`（Codex CLI、唯讀、`--ignore-user-config`、無 web search／apps）；所有模式（diff／targeted／deep／resume）同為 medium，模式只差範圍。
- 不得 fallback 到其他模型或其他 effort；wrapper 以 Codex session rollout 的 `turn_context` 驗證實際模型／effort／唯讀沙箱，證明不了就不算一輪。gpt-6.1-sol、xhigh 或 high 的 session 一律視為非指定審查者。
- PR commit status 改為 `codex-review/gpt-6.2-astra`；推 main 的 pre-push hook 只承認這個 context，舊 `codex-review/gpt-6.1-sol` status 不再算核准。
- CLI：wrapper 挑本機版本最高的可執行 Codex CLI（2026-11-18 實測 npm 全域 0.169.1 可跑 gpt-6.2-astra；Codex 桌面版內附 0.163 alpha 會拒絕）。不可用時先問使用者，不得默默降級。
- CLI 只用原生 `codex.exe`：npm 的 `codex.cmd`／`.ps1` 等批次 shim 會把多行 prompt 截在第一行（PR #25 兩輪審查因此只收到第一行，已作廢並由完整審查取代），wrapper 一律換成同套件內的原生 exe、拒絕 shim，並由 `codex_review_identity.py` 比對 session 實際收到的 prompt 與送出的完全一致，不一致就不算一輪。

## 最新使用者定案：每個 PR review 一次（2026-10-15）

本節優先於下方及舊文件中所有「逐 commit review」「review trailer」「audit commit」規則；模型、CI、資料保護與醫療內容核可要求不變。
- 不再逐 commit review，也不用 pre-commit／commit-msg hook 審查；commit 不需要 review trailer。
- 分支推上 `codex/*` 後執行 `python tools/pr_review.py`：開（或找到）指向 main 的 PR，以 `gpt-6.3-astra`／`medium`（2026-12-12 起；2026-11-18 起為 gpt-6.2-astra）唯讀審查 `merge-base(main, head)..head` 整段 diff，結論與 findings 寫成 PR comment，並在 exact head SHA 設 `codex-review/gpt-6.3-astra` commit status。
- findings 逐條驗證（CONFIRMED／REJECTED／UNCERTAIN），只修 CONFIRMED；修正後 push，再跑 `python tools/pr_review.py --resume`（同一 session）直到 APPROVE。head 一變，舊 APPROVE 即作廢。
- 有 finding 經驗證為 REJECTED、程式不該改時：把證據寫成反駁檔（不可含 diff），執行 `python tools/pr_review.py --resume --rebuttal 反駁檔`，在同一 session 請審查者重新查證；同一 head 只能反駁一次，審查者不接受就維持 REQUEST_CHANGES（使用者定案 2026-10-15）。
- 推 main 時 pre-push hook（`tools/delivery/_delivery.py`）除候選 CI 外，還要求 exact head 有本人建立的 APPROVE status，且審查範圍涵蓋所有要進 main 的 commit。額度不足時 status 為 quota-pending：可照常發佈但不是通過；額度恢復後用 `python tools/pr_review.py --pending` 找出並補審，結果寫在同一 PR。
- 不再產生 audit commit；「空 audit commit 也走候選流程」已刪除。純文件變更仍走候選分支、CI 與 PR review。
- 切換前帶 `Claude-Opus-5-Review: pending` 的舊 commit 仍以 `claude-opus-5-5`／high 補審，結果記在 PR comment 或 issue，不再寫 audit commit。

## 歷史定案：diff review 一律 gpt-6.1-sol／xhigh（2026-10-14；模型與 effort 已由 2026-11-18 定案取代為 gpt-6.2-astra／medium）

- 之後任何 diff review 一律由 `gpt-6.1-sol`、effort `xhigh`（extrahigh）執行，經 `tools/codex_review.sh`（Codex CLI、唯讀、`--ignore-user-config`、無 web search／apps）；不得 fallback 到其他模型或較低 effort，wrapper 以 session 紀錄驗證實際模型，證明不了就不算一輪。
- 額度不足時標記 pending、照常 commit + push，額度恢復後補審；pending 不是通過。遠端 CI 規則不變。
- 切換前已帶 `Claude-Opus-5-Review: pending` 的 commit 仍以 `claude-opus-5-5`／high 補審；Opus 5 或任何 Claude 審過即算已審。下方 2026-09-23 節只適用於這類補審。

## 最新使用者定案：全域 diff review 模型（2026-09-23）

- 新 diff review 與未完成補審固定使用完整模型 ID `claude-opus-5-5`、effort `high`、唯讀工具，核對實際 `modelUsage`；不得以 alias、舊 Opus 5 或其他模型代替。
- 本節取代較早規則中的 `claude-opus-5` 模型指定；完整 diff、獨立審查、CI 與資料保護門檻不變。
- 沿用既有 `Claude-Opus-5-Review`、`Claude-Opus-5-Review-Effort`、`Claude-Opus-5-Reviewed-Commit` trailer 名稱；實際模型以 `modelUsage` 為證。

## 最新使用者定案：遠端 CI 候選驗證與正式發佈（2026-09-06）
本節取代下方／舊任務／舊排程中「每次候選 push 前完整本機 CI」及「直接推 main 再修」的規則；不變更醫療內容核可、獨立 Codex/Claude review 或資料保護要求。
- 四個專案採本機快速檢查與相關回歸測試 → codex/* 候選分支 → 完整遠端 CI → 已驗證同一 SHA 才正常快轉進 main；候選 push 不要求先有完整本機 CI。
- 使用 tools/delivery/_delivery.py 與 tools/delivery/_delivery_policy.json；正式 push 的 pre-push hook 必須驗證 exact SHA 的候選 push workflows/jobs/steps 成功，並確認最新 main 是候選祖先。新的修改、生成、整合或 rebase 使旧證據失效。
- 網站還須 same-repository PR、exact-SHA Vercel Preview 與瀏覽器檢查；Vercel 正式建置前另驗證候選 CI，未驗證版本不可上線。部署成功不等於 CI 通過。
- HsiaoEye 視覺基準只能由 Ubuntu 產生並人工確認，不自動接受差異；保留 CMS 新修改，衝突停止，不 force-push。CMS 存檔不等於正式發佈完成。
- 晨報候選 CI 不得寄信、寫回正式 state 或觸發正式排程；變更產報/LLM/外部資料關鍵路徑時另做不寄信 dry-run。既有正式寄信排程不得因候選驗證中斷。
- CI 失敗持續診斷並修正可確認缺陷，修正後重跑完整遠端驗證；取消、逾時、缺失、讀不到及應跑卻跳過皆不通過。禁止 skip-ci、降門檻或繞 hook 製造全綠。
- 審查方式見上方 2026-10-15 與 2026-12-12 定案（每個 PR 一次，gpt-6.3-astra／medium／read-only）；quota pending 只延後模型審查，不豁免正式發佈的遠端 CI。
- main 發佈後還要驗證 exact-SHA 正式 CI／部署及適用 smoke checks，才可宣告交付；純文件變更也走候選流程。
- 詳細入口、範圍與限制見 docs/REMOTE_CI_DELIVERY.md。不得把本機快速檢查說成完整 CI，也不得把候選 CI 綠燈當作正式部署成功。
