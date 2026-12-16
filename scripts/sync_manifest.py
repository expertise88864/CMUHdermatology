# -*- coding: utf-8 -*-
"""
sync_manifest.py — 自動掃描 src/ 下所有 .py 並寫入 manifest.json
   - app_version 與所有 entry version 同步
   - 每個 entry 計算 sha256（防下載中斷/MITM）
   - entry 路徑保留 src/ 前綴，方便 updater 直接拼 raw URL
用法: python sync_manifest.py <new_version>
"""
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
MANIFEST = REPO_ROOT / "manifest.json"
GITHUB = "https://github.com/expertise88864/CMUHdermatology"

def sha256_of(p: Path) -> str:
    """計算檔案 SHA256（LF normalize）。

    【重要】Windows git 預設 autocrlf=true，本機磁碟上是 CRLF，但 git 儲存與
    GitHub raw 服務的都是 LF。若直接 hash 磁碟 bytes，會與 updater 從 GitHub
    下載的 bytes 不符，導致 SHA256 校驗永遠失敗。
    解法：讀 binary 後 normalize CRLF→LF 再 hash，與 GitHub raw 一致。

    【註】2026-05-18：取消 binary 檔（.ico/.png）的 manifest 涵蓋。圖示等
    binary 資源很少改、且 updater 走純 text 路徑（resp.text）會 UTF-8
    decode 失敗。要更新圖示請手動 git pull。
    """
    with p.open("rb") as f:
        content = f.read()
    content = content.replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()

# 入口檔的 key 對應（其餘子模組以路徑當 key）
ENTRY_KEYS = {
    "src/main.py": "main",
    "src/scheduler.py": "scheduler",
    "src/autoclock.py": "autoclock",
    "src/coord_detector.py": "coord",
}

def collect_entries(version: str) -> list:
    entries = []
    for py in sorted(SRC_DIR.rglob("*.py")):
        rel = py.relative_to(REPO_ROOT).as_posix()
        key = ENTRY_KEYS.get(rel) or rel.replace("src/", "").replace("/", ".").replace(".py", "")
        entries.append({
            "key": key,
            "remote_path": rel,
            "local_filename": rel,
            "version": version,
            "sha256": sha256_of(py),
        })
    # 自動同步到所有電腦的 extras：
    # - .pyw 啟動 shim（萬一啟動邏輯改了，舊版會壞）
    # - 開機自動啟動相關腳本
    # - requirements.txt（pip 依賴清單）
    # - assets 圖示（binary，updater 會自動走 binary 路徑）
    # - hotkey_overrides.json（[O34] 多台電腦同步熱鍵覆寫）
    # 只列「純文字」可被 updater 處理的檔案。binary 圖示 (.ico/.png) 不放這
    # 裡（updater 走 text 路徑會 UTF-8 decode 失敗）。
    extra_files = [
        # ★[批次L L1] 版本指標解析器★ 六支 .pyw 會用 spec_from_file_location
        #   直接讀它。★沒放進 extras 的話它永遠不會送到診間★ —— stub 每一次
        #   都走 fallback，功能等於不存在（而且沒有任何地方會說出來）。
        "version_pointer.py",
        # 啟動 shim（6 個 .pyw — 含守護程式）
        "中國醫皮膚科主程式.pyw",
        "中國醫皮膚科打卡程式.pyw",
        "中國醫皮膚科排班程式.pyw",
        "中國醫皮膚科會診查詢程式.pyw",
        "中國醫皮膚科點座標偵測程式.pyw",
        "中國醫皮膚科守護程式.pyw",
        # 自動啟動排程相關(2026-12-10 起 .ps1 與維護工具放在「維護工具」子資料夾,
    # 主資料夾只留要點的 .cmd;根目錄的舊檔由 cmuh_common/root_tidy 確認沒被改過後刪掉)
        "安裝開機自動啟動.cmd",
        "維護工具/安裝開機自動啟動.ps1",
        "移除開機自動啟動.cmd",
        "維護工具/移除開機自動啟動.ps1",
        # 一鍵清除全部皮膚科排程 (含舊版命名 / 殘留 task)
        "維護工具/清除所有皮膚科排程.cmd",
        "維護工具/清除所有皮膚科排程.ps1",
        "維護工具/診斷打卡重複執行.cmd",
        "維護工具/診斷打卡重複執行.ps1",
        "維護工具/清理重複打卡程式.cmd",
        "維護工具/清理重複打卡程式.ps1",
        # Python / dependency bootstrap
        "安裝Python.bat",
        "第一次執行先點我.bat",  # [2026-06-30] 原 deploy/installer.bat,改名移到根目錄
        "scripts/verify_dependencies.py",
        "scripts/setup_windows.ps1",  # [2026-12-16] 上面兩支 .bat 真正做事的腳本
        "scripts/locked_pip.py",      # 安裝套件時和程式共用同一把鎖
        # [2026-08-26] HIS 選單 id 探測+本機快速修正工具:院方改版位移 id 時的
        # 急救入口。★沒放 extras 的話診間電腦拿到新的 his_contract 載入器,
        # 卻拿不到會寫 override 檔的工具 —— 急救流程等於不存在★(codex R1 P1)。
        # [2026-10-21] 由 scripts/test_yiling_menu_id.py 改寫成步驟式精靈並移到
        # 程式資料夾(不會程式的人也找得到),附中文使用說明。
        # ★根目錄刻意用 .py 不用 .pyw★:根目錄 *.pyw 會被當成六支啟動器檢查。
        "維護工具/HIS熱鍵ID修正工具.py",
        "維護工具/HIS熱鍵ID修正工具_使用說明.txt",
        # 上面那支的雙擊入口(自我提權;probe 沒 admin 時 UIPI 會讓按鈕看起來
        # 沒反應)。使用者急救動線:雙擊 → 實測 id → 寫入快速修正 → 重啟主程式。
        "修正HIS熱鍵ID.cmd",
        # 手動更新腳本本身也要納入線上更新 —— 否則卡在舊版/壞掉的 pull_update.bat
        # 的電腦永遠收不到修正(catch-22),手動 git pull 也一直失敗。純文字 .bat,
        # updater 走 text 路徑可處理(同 安裝Python.bat / installer.bat)。
        "維護工具/pull_update.bat",
        # 設定/資源檔
        "hotkey_overrides.json",
        "requirements.txt",
        "requirements-lazy.txt",  # deps_manifest 的第二份 runtime 版本規格也要下發
        # 注意：settings/watchdog_config.json 不放這（settings/ 被 gitignore，
        # GitHub 沒檔；watchdog_runner.py 第一次啟動會自動寫 default）
    ]
    for fn in extra_files:
        p = REPO_ROOT / fn
        if p.is_file():
            # key：dot/slash 改底線，特殊副檔名加後綴避免衝突
            key = (fn.replace("/", "_")
                     .replace(".json", "")
                     .replace(".cmd", "_cmd")
                     .replace(".ps1", "_ps1")
                     .replace(".pyw", "_pyw")
                     .replace(".txt", "_txt")
                     .replace(".", "_"))
            entries.append({
                "key": key,
                "remote_path": fn,
                "local_filename": fn,
                "version": version,
                "sha256": sha256_of(p),
            })
    return entries

def main() -> int:
    if len(sys.argv) < 2:
        print("用法: sync_manifest.py <new_version>", file=sys.stderr)
        return 1
    new_version = sys.argv[1]
    if not SRC_DIR.exists():
        print(f"[錯誤] 找不到 {SRC_DIR}", file=sys.stderr)
        return 1

    data = {
        "manifest_version": 2,
        "app_version": new_version,
        "min_supported_local_version": "2026.04.01.0",
        "release_url": f"{GITHUB}/releases/latest",
        "files": collect_entries(new_version),
    }
    MANIFEST.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print(f"[manifest] 已寫入 {len(data['files'])} 個檔案，app_version={new_version}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
