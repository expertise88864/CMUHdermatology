# -*- coding: utf-8 -*-
"""F12 中止與「正在等醫師回答」：所有 HIS 熱鍵共用的執行狀態。

  * F12：`stop_event_automation` 或個別熱鍵執行緒的取消名單。熱鍵流程在每個動作前後
    呼叫 `check_stop`，等待一律用 `_sleep_interruptible`，才能隨時停下來；
  * 等醫師回答對話框時用 `_hotkey_awaiting_user_scope` 標記，看門狗才不會把「等人」
    當成卡住而放第二支熱鍵進來。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import contextlib
import threading
import time

# --- 4. 全域執行緒控制事件 ---
stop_event_automation = threading.Event()


class SubsystemInterrupted(Exception): pass


def check_stop():
    if stop_event_automation.is_set():
        raise SubsystemInterrupted("by F12 key press")
    with _hotkey_cancelled_threads_lock:
        if threading.get_ident() in _hotkey_cancelled_threads:
            raise SubsystemInterrupted("by F12 key press")


def _sleep_interruptible(seconds: float, *,
                         max_slice: float = 0.05) -> None:
    """Sleep in short slices so F12 can stop hotkey automation promptly."""
    try:
        remaining = max(0.0, float(seconds))
        slice_s = max(0.01, float(max_slice))
    except (TypeError, ValueError):
        remaining = 0.0
        slice_s = 0.05
    end_t = time.monotonic() + remaining
    while True:
        check_stop()
        left = end_t - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(slice_s, left))


# [stability r4] F2/F3 UVB 會用阻塞式 MessageBoxW 同步等醫師按 Yes/No(劑量異常確認、
# uncertain 行確認)。期間熱鍵工作緒「阻塞但不是卡死」，若醫師離開讓對話框開著超過
# HOTKEY_HARD_TIMEOUT_SEC(180s)，run_subsystem_in_thread 的硬上限看門狗會把它誤判成卡死
# 強制解除 _subsystem_running → 醫師回應前第二支熱鍵(F9/F10/F11 lenient)可重入、與仍卡在
# 對話框的第一流程並行操作同一 HIS 視窗 → 醫令重複 / 療程欄被覆寫。下面的 module 級旗標讓
# 看門狗辨識「正在等使用者」狀態而不強制解鎖(同一時間只有一個熱鍵流程在跑，旗標無並發歧義)。
# 讀寫單一 bool 在 CPython GIL 下為原子，看門狗只讀、context manager 以 try/finally 保證還原。
_hotkey_awaiting_user = False
_hotkey_cancelled_threads = set()
_hotkey_cancelled_threads_lock = threading.Lock()


def _hotkey_watchdog_action(still_ours: bool, alive: bool, awaiting: bool) -> str:
    """[W1 2026-07-03] 硬逾時看門狗的純決策(可測試):
      'gone'         → 流程已正常結束/被後續熱鍵取代,看門狗可退出。
      'clear_dead'   → 旗標殘留但 worker thread 已死(finally 沒清到)→ 清旗標(安全)。
      'keep_awaiting'→ 正卡在「等醫師回應對話框」→ 維持鎖定、再等一個週期。
      'keep_stuck'   → 卡住且 thread 仍活著 → 【維持鎖定】+警告,絕不解鎖。

    關鍵安全變更:舊版在 'keep_stuck' 情況會強制清 _subsystem_running(解鎖),但卡住的
    worker 仍活著、可能正卡在 HIS 半寫入狀態 → 放第二支熱鍵進來並行寫同一病歷/醫令
    會造成 billing 錯亂。改為『thread 還活著就絕不解鎖』;真的卡死請 F12/重啟(卡住的
    worker 一旦結束或 HIS 恢復,其 finally 會自行清旗標、熱鍵自動恢復)。"""
    if not still_ours:
        return "gone"
    if not alive:
        return "clear_dead"
    if awaiting:
        return "keep_awaiting"
    return "keep_stuck"


@contextlib.contextmanager
def _hotkey_awaiting_user_scope():
    """標記目前熱鍵流程正阻塞等待使用者回應(MessageBoxW)。離開時還原為先前狀態
    (支援巢狀)，即使對話框呼叫拋例外也保證清除，不會讓旗標永久卡 True。"""
    global _hotkey_awaiting_user
    prev = _hotkey_awaiting_user
    _hotkey_awaiting_user = True
    try:
        yield
    finally:
        _hotkey_awaiting_user = prev


# =============================================================================
# --- [重構] 統一的熱鍵執行器 (HotkeyRunner) ---
# 現行 F1-F12 走 Win32 SendMessage（解析度無關），HotkeyRunner 僅保留
# _runner_1280.last_action_time 作為熱鍵自動化節流計時。
# =============================================================================
class HotkeyRunner:
    """熱鍵自動化節流計時用的輕量執行器（last_action_time）。"""

    def __init__(self, name: str):
        self.name = name
        self.last_action_time: float = 0.0


# 熱鍵自動化節流計時用的執行器實例（僅 _runner_1280 供 last_action_time 節流用）
_runner_1280 = HotkeyRunner("1280x1024")


def _mark_hotkey_action_time() -> None:
    """更新熱鍵自動化節流時間；集中處理避免失敗路徑漏更新。"""
    if hasattr(_runner_1280, "last_action_time"):
        _runner_1280.last_action_time = time.time()
