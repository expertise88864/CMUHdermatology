# -*- coding: utf-8 -*-
"""熱鍵在背景操作 HIS 時，不搶走醫師正在看的視窗（F9、F10、F11 共用）。

醫師留在 HIS 就不動作；醫師切到別的程式（例如瀏覽器）之後，HIS 再跳到最前面，
就把焦點還給醫師的視窗。要「視窗種類」和「行程」都對才算是 HIS；認不出來就不保護，
絕不亂搶。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import ctypes
import logging
import threading
import time

from cmuh_common.his_input import _find_hospital_main_window
from cmuh_common.his_window import (
    get_window_pid as _get_window_pid,
    get_class_name_of as _get_class_name_of,
)

# =============================================================================
# Smart Foreground Protector — F9/F10 背景執行時保護使用者焦點
# =============================================================================
# 設計：背景 thread 監看 foreground。
#   - 預設不動：使用者在醫院視窗，新 popup 開了就讓它開（正常前景）
#   - 偵測到使用者切到「非醫院視窗」(Chrome / Notepad / ...) → 記住該視窗
#   - 此後若有醫院視窗搶 foreground → 立刻 SetForegroundWindow 回到使用者視窗
#
# 這樣 UX：
#   - 「不切走」= 使用者看著流程跑（popup 正常顯示，可監視）
#   - 「切走」= popup 全在背景，使用者不受打擾
# 比硬 HWND_BOTTOM 好太多（後者把 popup 推到底層使用者看不到、且每次都搶
# 一下 focus 跳回主視窗）

HOSPITAL_WINDOW_CLASSES = {
    "TFopdmain",         # 主程式 (西醫門診醫師作業)
    "TOrMain",           # 同意書開立作業
    "Tfm_agree",         # 列印同意/說明書 popup
    "TfrmOrrSentence",   # 請選擇片語 popup
    "#32770",            # Windows 標準警告對話框
    "TFOpdselpt",        # 門診診間選擇病人 (F11 結束、回到病患列表)
}


class _ForegroundProtector:
    """背景 thread 保護使用者非醫院視窗的 focus。"""

    def __init__(self):
        self._stop = threading.Event()
        self._thread = None
        self.tracked_user_hwnd = 0
        self._tracked_identity = None   # (pid, class) —— 見 _tracked_still_valid
        self._restore_count = 0
        self._his_pid = 0

    @staticmethod
    def _window_identity(hwnd: int):
        """視窗身分 = (PID, class, title)。用來偵測 HWND 被回收後換了個視窗。
        取不到 PID(視窗已消失)回 None。

        [外審 R4] 只用 (PID, class) 擋不住「同一個程式關掉一個視窗、又開一個同 class
        的新視窗」剛好拿到同一個 HWND(例:瀏覽器關一個視窗再開一個)。加上標題後,
        這種情況幾乎必然被偵測到(不同分頁/文件標題不同)。
        三者【全都相同】時仍會被當成同一個視窗 —— 那代表同程式、同類型、同標題,
        把焦點還回去本來就無害,不值得為它引入 SetWinEventHook 這種重機制。
        代價方向也對:標題合法變動導致誤判失效,後果只是「暫時不保護」,
        使用者下次點回該視窗就會重新追蹤。"""
        pid = _get_window_pid(hwnd)
        if not pid:
            return None
        try:
            n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(max(0, n) + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, max(0, n) + 1)
            title = buf.value
        except Exception:
            title = ""
        return (pid, _get_class_name_of(hwnd), title)

    def _track(self, hwnd: int, ident=None) -> None:
        self.tracked_user_hwnd = hwnd
        self._tracked_identity = ident or self._window_identity(hwnd)

    def _tracked_still_valid(self) -> bool:
        """[2026-07-26 外審 R2] 只檢查 IsWindow 不夠:視窗在兩次輪詢(300ms)之間關閉、
        HWND 又被【回收】給另一個視窗時,IsWindow 仍為真 → SetForegroundWindow 會把
        焦點搶去那個毫不相干的新視窗。故連 (PID, class) 身分一起比對。"""
        if not self.tracked_user_hwnd:
            return False
        if not ctypes.windll.user32.IsWindow(self.tracked_user_hwnd):
            return False
        if self._tracked_identity is None:
            return False
        return self._window_identity(self.tracked_user_hwnd) == self._tracked_identity

    def _is_hospital_window(self, hwnd: int, cls: str) -> bool:
        """[2026-07-26 審查] 醫院視窗要【class + 行程】兩者都對。

        只比 class 的話,別的 Delphi 程式(class 名稱本來就容易撞)一取得前景就會被
        當成「醫院搶焦點」→ 保護器把使用者正在用的視窗搶回去,反而是它在搶焦點。
        取不到 HIS PID 時一律回 False(= 不做保護)—— 見下方說明。"""
        if cls not in HOSPITAL_WINDOW_CLASSES:
            return False
        if not self._his_pid:
            # [外審 R3] 不可退回「只比 class」:HOSPITAL_WINDOW_CLASSES 裡有 #32770
            # (Windows 標準對話框,任何程式都在用)→ 別的程式一跳存檔/警告框就會被當成
            # 「醫院搶焦點」,保護器反而把使用者正在用的視窗搶走。
            # 認不出 HIS 就【不做保護】(頂多焦點被 HIS 搶走=困擾),絕不亂搶。
            return False
        # [外審] HIS PID 已知時,候選視窗的 PID 取不到【不可】當成醫院視窗 ——
        # 那正是「class 撞名的別程式視窗」最可能發生的情況,放行等於這個修正沒做。
        # 退回只比 class 的後備只適用於「連 HIS PID 都拿不到」。
        return _get_window_pid(hwnd) == self._his_pid

    def start(self):
        # HIS 行程 PID:用來把「醫院視窗」與「剛好同 class 的別程式視窗」分開。
        try:
            his_main = _find_hospital_main_window()
            self._his_pid = _get_window_pid(his_main) if his_main else 0
        except Exception:
            self._his_pid = 0
        # 初始：若 foreground 是非醫院視窗，先記下來（保護它）
        cur = ctypes.windll.user32.GetForegroundWindow()
        if cur and not self._is_hospital_window(cur, _get_class_name_of(cur)):
            self._track(cur)
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="F9_F10_ForegroundProtector", daemon=True)
        self._thread.start()
        logging.info("ForegroundProtector started, tracked=%s",
                     self.tracked_user_hwnd)

    def stop(self):
        self._stop.set()
        logging.info("ForegroundProtector stopped (restored %d times)",
                     self._restore_count)

    def _run(self):
        # [2026-05-25 v15 CPU 優化] 0.1s → 0.3s polling — F11 期間 (10-60s) 跑
        # GetForegroundWindow + GetClassName 每 100ms 沒必要；300ms 仍體感即時
        # 且 restore foreground 不需秒級精度，CPU 用量降 3x。
        POLL_SEC = 0.3
        while not self._stop.is_set():
            try:
                cur = ctypes.windll.user32.GetForegroundWindow()
                if not cur:
                    time.sleep(POLL_SEC)
                    continue
                cur_cls = _get_class_name_of(cur)
                is_hospital = self._is_hospital_window(cur, cur_cls)
                # [2026-07-26 審查] 追蹤的視窗關掉後要【清掉】。舊版只在 restore 前
                # 檢查 IsWindow 卻不清空 —— Windows 會回收 HWND 值,同一個數字之後可能
                # 屬於【別的視窗(甚至 HIS 自己的)】,那時 SetForegroundWindow 就把焦點
                # 拉到一個使用者根本沒在用的視窗。
                if self.tracked_user_hwnd and not self._tracked_still_valid():
                    logging.debug(
                        "ForegroundProtector 追蹤視窗 %s 已關閉或 HWND 被回收 → 清除追蹤",
                        self.tracked_user_hwnd)
                    self.tracked_user_hwnd = 0
                    self._tracked_identity = None
                if is_hospital:
                    # 醫院視窗成為 foreground。如果使用者有追蹤的非醫院視窗，
                    # 就 restore 它。否則 (使用者本來就在醫院視窗) 不動。
                    if self.tracked_user_hwnd:
                        ctypes.windll.user32.SetForegroundWindow(self.tracked_user_hwnd)
                        self._restore_count += 1
                else:
                    # 非醫院視窗 = 使用者「真的」想用的視窗，記下來
                    ident = self._window_identity(cur)
                    if cur != self.tracked_user_hwnd or ident != self._tracked_identity:
                        self._track(cur, ident)
                        logging.debug("ForegroundProtector tracked=%s (%s)",
                                       cur, cur_cls)
            except Exception:
                pass
            time.sleep(POLL_SEC)


def _run_with_foreground_protector(fn, *args, **kwargs):
    """跑 fn 時啟動 ForegroundProtector 保護使用者非醫院視窗 focus。"""
    protector = _ForegroundProtector()
    protector.start()
    try:
        return fn(*args, **kwargs)
    finally:
        protector.stop()
