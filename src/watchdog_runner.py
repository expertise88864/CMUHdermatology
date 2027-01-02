# -*- coding: utf-8 -*-
"""中國醫皮膚科守護程式（watchdog daemon）— thin wrapper over cmuh_common.watchdog_core.

兩種模式：
  - 預設（無參數）：daemon loop，每 30s 呼叫 watchdog_core.run_one_tick("outer")
  - --once：給 schtasks 觸發；跑一輪 outer tick 即 exit

【重構 2026-05-21】所有 schema / config 載入 / 程式判定邏輯全在
cmuh_common.watchdog_core，這裡只負責 daemon loop。早期版本 runner 自帶舊 schema
（v1）的 DEFAULT_CONFIG 和 _load_config 會覆蓋掉 core 的 v5 schema migration，
互相打架。砍 ~260 行重複碼後問題消失。

啟動方式：
  雙擊「中國醫皮膚科守護程式.pyw」啟動；或加進「安裝開機自動啟動」勾選 → 登入時自動跑。
  [EH-02 2026-07-12] 註：本程式與 .pyw 皆【不會自動提權】。非 admin 執行時,對 admin 權限
  行程的 kill/重啟會 AccessDenied（救不了半死的 admin 行程）。要完整守護請用「安裝開機自動
  啟動」的 schtasks /RL HIGHEST 路徑,或以系統管理員身分啟動。
"""
from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path

# ─── 路徑 + sys.path（讓 import cmuh_common 起作用） ──────────────────────
_HERE = Path(__file__).resolve().parent
# ★[批次L L1 外審第 2 輪 P1] 同上：版本化之後 `__file__` 推不出根目錄★
#   這一段跑在 `cmuh_common` 可以 import 之前（下面才 sys.path.insert），
#   所以直接讀環境變數。★字串必須與 `paths.APP_DIR_ENV` 一致★（有測試釘住）。
_PINNED_ROOT = os.environ.get("CMUH_APP_DIR", "").strip()
_ROOT = (Path(os.path.abspath(_PINNED_ROOT))
         if _PINNED_ROOT and os.path.isdir(_PINNED_ROOT) else _HERE.parent)
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

# 依賴自動安裝（核心需要 psutil）
try:
    from cmuh_common.deps_runtime import ensure_dependencies
    ensure_dependencies([("psutil", "psutil")], bootstrap=True)
except Exception:
    pass

try:
    from cmuh_common.version import CURRENT_VERSION  # noqa: E402
except Exception:
    CURRENT_VERSION = "?.?.?.?"

from cmuh_common.single_instance import (  # noqa: E402
    INSTANCE_ALREADY_RUNNING,
    INSTANCE_UNKNOWN,
    release_single_instance,
    startup_instance_state,
)

# ─── Logging ─────────────────────────────────────────────────────────────
SETTINGS_DIR = _ROOT / "settings"
LOG_PATH = SETTINGS_DIR / "watchdog.log"
WATCHDOG_DAEMON_MUTEX_NAME = "Local\\CMUH_Skin_Watchdog_Daemon_v1"


def _setup_logging(log_path: Path = LOG_PATH) -> None:
    # [EH-09 2026-07-12] handler 建構失敗(權限/防毒鎖檔)不可讓守護整個死掉 → 退化 basicConfig
    # 續跑 tick(唯讀 fail-open);否則 schtasks 每 2 分重複同結局、外層守護靜默失效。
    try:
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s"
        ))
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        for h in list(root.handlers):
            root.removeHandler(h)
        root.addHandler(handler)
    except Exception:
        try:
            logging.basicConfig(level=logging.INFO)
        except Exception:
            pass
        return
    # console handler（從工作管理員開時看得到；pythonw 模式無 console 也無影響）
    try:
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s"))
        root.addHandler(ch)
    except Exception:
        pass


# ─── Entry points ────────────────────────────────────────────────────────
def _recover_incomplete_update() -> None:
    """復原上一批沒走完的更新。★--once 與 daemon 兩條路都要走這裡★

    放在 watchdog 是刻意的：它是【獨立的行程】，被更新弄壞的那支程式啟動不了時，
    應用程式自己的復原路徑就跑不到，而 watchdog 還活著。這是目前涵蓋面最大的
    復原點（仍然涵蓋不到「連 watchdog 自己的相依也被換到一半」）。

    失敗只記 log，絕不擋住 watchdog 本身 —— watchdog 停掉的代價比復原失敗大。
    """
    try:
        from cmuh_common.updater import recover_incomplete_update
        restored = recover_incomplete_update()
        if restored:
            logging.warning("守護程式啟動時回滾了 %d 個未完成的更新檔",
                            len(restored))
    except Exception:
        logging.debug("復原未完成更新失敗（不影響守護程式）", exc_info=True)


def _migrate_scheduled_task_if_legacy() -> str:
    """[2026-08-09 外審 P1-01] 把舊的排程改寫成走固定 `.pyw` 啟動器。

    ★改 installer 不夠★ 已部署的電腦不會再跑一次安裝腳本,舊 task 會一直
    指著 `src/watchdog_runner.py` —— 那條路不經 launcher,切版之後
    **watchdog 永遠跑舊版**。所以每一輪 `--once` 都順手檢查一次。

    ★這裡不可以擋住本輪的 watchdog 工作★ 改寫失敗就記 log 繼續跑;
    但**不可以安靜**:失敗代表這台機器的 watchdog 之後仍是舊版。
    """
    try:
        from cmuh_common import watchdog_task
        result = watchdog_task.migrate_if_legacy(str(_ROOT))
    except Exception:  # noqa: BLE001  遷移失敗不可以擋住 watchdog 本身
        logging.warning("[watchdog-task] 排程遷移檢查失敗", exc_info=True)
        return "error"
    if result == watchdog_task.FAILED:
        logging.error("[watchdog-task] ★排程仍指向 src/watchdog_runner.py★ "
                      "→ 切版之後這台機器的 watchdog 會跑舊版")
    elif result == watchdog_task.UNREADABLE:
        logging.warning("[watchdog-task] 查不到排程現況 —— ★這不等於「已經是"
                        "對的」★,下一輪再試")
    return result


def _run_once_via_core() -> int:
    """schtasks 每 2 分鐘呼叫 `python watchdog_runner.py --once`。
    委派給 watchdog_core 跑一輪 outer tick 即 exit。
    RAM 佔用 ≈ 0（只在執行那 1-3 秒）。"""
    # [EH-05 2026-07-12] --once 用獨立 log 檔,避免與 daemon 的 watchdog.log 跨行程 RotatingFileHandler
    # 輪替競態(掉 log/超 1MB)。
    _setup_logging(LOG_PATH.with_name("watchdog_once.log"))
    logging.info("=== watchdog --once v%s ===", CURRENT_VERSION)
    # ★[2026-08-01 外審 P1] 復原必須在【匯入 watchdog_core 之前】★
    #   --once 才是排程真正在跑的模式（schtasks 每 2 分鐘一次）；daemon 是選用的。
    #   復原原本只放在 daemon 分支，於是「沒開 daemon 的機器」——也就是最需要靠
    #   排程把自己救回來的那些——根本走不到復原。而且要在 import watchdog_core
    #   之前做：那個模組正是可能被換到一半的東西。
    _recover_incomplete_update()
    _migrate_scheduled_task_if_legacy()
    try:
        from cmuh_common import watchdog_core
        actions = watchdog_core.run_one_tick(mode="outer")
        logging.info("[outer once] %s",
                     " | ".join(actions) if actions else "-")
        return 0
    except Exception:
        logging.exception("[outer once] 例外")
        return 1


def single_instance_gate() -> str:
    """開機單例判定 → 三態,並把「查不出來」記成一筆看得出來的 ERROR。

    ★[R3-P2-04] 「查不出來」不是「拿到了」★。守護程式沒有自報 PID
    (`write_pid_file` 只有打卡/會診在用),所以這裡沒有第二條路可走 ——
    ★仍然照常啟動(fail-open)★:守護程式的存在理由就是「別的程式死了要有人
    救」,因為 mutex API 壞掉就整個不啟動,等於在最需要它的那台機器上把安全網
    拿掉,而這個狀態不會自己解除(2026-07-27 就發生過半死的程式整早沒人救)。
    多一份守護程式的後果是可能重複重啟一次;沒有守護程式的後果是整天沒人救。

    (這支的 logging 在 mutex 之前就設好了,所以可以直接記。)
    """
    state = startup_instance_state(WATCHDOG_DAEMON_MUTEX_NAME)
    if state == INSTANCE_UNKNOWN:
        logging.error(
            "[單例] 無法確認是否已有另一個守護程式在執行(mutex 機制異常)"
            "—— 仍照常啟動(沒有守護程式的代價更大)。若看到同一個程式被"
            "重複重啟,請關掉所有守護程式視窗後重開機")
    return state


def main() -> int:
    """daemon loop — 每 30s 呼叫 watchdog_core.run_one_tick('outer')."""
    if "--once" in sys.argv:
        return _run_once_via_core()

    _setup_logging()
    # [P1-08 2026-08-01] 復原上一批沒走完的更新（--once 也走同一支，見上）
    _recover_incomplete_update()
    # [EH-02 2026-07-12] 非 admin daemon 對 admin 權限行程 kill 會 AccessDenied → 只警告(不自動
    # 提權,避免無人在場反覆彈 UAC);schtasks /RL HIGHEST 路徑不受影響。
    try:
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            logging.warning(
                "守護程式非以系統管理員啟動 → 對 admin 權限行程的重啟/kill 可能失敗;"
                "完整守護請用開機自動啟動(schtasks /RL HIGHEST)或以管理員身分啟動")
    except Exception:
        pass
    _inst_state = single_instance_gate()
    if _inst_state == INSTANCE_ALREADY_RUNNING:
        logging.info("watchdog daemon already running; exit this duplicate")
        return 0

    logging.info("=" * 60)
    logging.info("=== 守護程式啟動 v%s (daemon mode) ===", CURRENT_VERSION)

    try:
        from cmuh_common import watchdog_core
    except Exception:
        logging.exception("載入 watchdog_core 失敗，無法啟動 daemon")
        return 1
    try:
        from cmuh_common import updater
        updater._hold_running_version()     # 更新幾次之後清舊版時，不要刪掉正在跑的這一份
    except Exception:
        logging.warning("登記使用中的版本失敗（監看照常）", exc_info=True)

    try:
        last_heartbeat = 0.0
        while True:
            try:
                cfg = watchdog_core.load_config()
                actions = watchdog_core.run_one_tick(mode="outer")
                heartbeat, interval = watchdog_core.get_loop_timing(cfg)
                now_monotonic = time.monotonic()
                if now_monotonic - last_heartbeat >= heartbeat:
                    logging.info("[daemon heartbeat] %s",
                                 " | ".join(actions) if actions else "-")
                    last_heartbeat = now_monotonic
            except Exception:
                logging.exception("[daemon] tick 例外")
                interval = 30
            time.sleep(interval)
    finally:
        release_single_instance()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        logging.info("收到 Ctrl-C，離開")
        sys.exit(0)
