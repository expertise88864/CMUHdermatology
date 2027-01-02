# -*- coding: utf-8 -*-
"""自製「全黑螢幕保護」覆蓋層 —— 只由設定頁的按鈕手動觸發（2026-07-31 使用者定案）。

兩層自動關螢幕都已移除，別再加回來：powercfg monitor-timeout 15 分鐘；閒置 15 分鐘的 watchdog（SC_MONITORPOWER）。

自己畫黑視窗的理由：SC_MONITORPOWER 送出後，只要有 wake lock 螢幕就立刻被點回來，而且不可回讀；
黑視窗可以回讀（`winfo_ismapped()`），能誠實說出到底黑了沒有。它只是蓋一層黑，背光仍然亮著。

安全設計（診間機，覆蓋全螢幕的東西必須永遠能退場）：
* 狀態是【算出來的】，不用布林旗標：例外路徑把旗標留在 True 的話，F1-F12 會全部失效。
* 兩個查詢入口：`active`（Tk 主緒專用）、`active_from_any_thread()`（純 Win32）。熱鍵閘門在 hook 緒上跑，
  一定要用後者，從別的緒呼叫 tkinter 會拋例外而讓閘門從不生效。
* 自動化執行中一律不黑屏：會擋住熱鍵正在操作的 HIS 畫面。跨行程的自動化不受影響。
* 三條退場路徑，任一條都夠：Tk 事件；每 250ms 輪詢 `GetLastInputInfo`；自動化開始跑。
  使用者定案：不分滑鼠鍵盤、不問移了幾 px，任何行為都馬上收。
* 會搶焦點（`focus_force`），讓喚醒的那一下按鍵打在黑幕上而不是病歷；收起時還給原本的前景視窗。
  喚醒鍵也被熱鍵閘門吃掉，否則會在醫師看不見畫面時就對 HIS 寫入。
"""
from __future__ import annotations

import ctypes
import dataclasses
import logging
import os
import threading
import time
from ctypes import wintypes

# GetSystemMetrics 索引:整個虛擬桌面（含所有螢幕）。單用 -fullscreen 只蓋一個螢幕,
# 診間有雙螢幕機器 → 另一台仍亮著顯示病歷。
_SM_XVIRTUALSCREEN = 76
_SM_YVIRTUALSCREEN = 77
_SM_CXVIRTUALSCREEN = 78
_SM_CYVIRTUALSCREEN = 79

POLL_MS = 250                 # 失效保險輪詢間隔
INPUT_FRESH_SEC = 2.0         # 閒置低於這個秒數 → 判定「剛剛有人碰了」

# 待命（arming）—— 開啟黑幕的那一下操作不算「有人回來了」：按鈕是用滑鼠按的，當下閒置時間是 0，
# 沒有待命的話黑幕會在出現的同一瞬間被收掉。
# 這不是「輸入門檻」：「任何行為都要馬上收」只是改成從使用者放手之後開始算，
# 待命之後仍然不分滑鼠鍵盤、不問移了幾 px。
# 門檻【必須】等於 INPUT_FRESH_SEC：收的條件是 `idle < INPUT_FRESH_SEC`，比它小的話待命的那一瞬間就被收掉。
ARM_IDLE_SEC = INPUT_FRESH_SEC
ARM_MAX_SEC = 4.0             # 硬上限 一直有輸入也最多等這麼久就待命,
                              #   否則「手一直在動」會變成收不掉的全螢幕黑窗。
                              #   （待命的同時 idle 還很新 → 那一輪就收掉，這是對的：
                              #     手一直在動代表人就在電腦前。）

# 喚醒 token 的失效保險期限
#   熱鍵回呼（`keyboard` hook 緒）與 Tk 的 <Key> 處理是【並行】的：同一下按鍵，
#   Tk 可能先把黑幕拆掉、HWND 清掉，熱鍵回呼才去問閘門 → 看到「沒黑幕」而把
#   F1/F9 打進已經回到前景的 HIS。因此閘門除了看「現在黑著嗎」，還要看
#   「剛剛才黑過嗎」。
#   那是一張【一次性 token】，不是時間窗 —— 時間窗會把 1.5 秒內的
#   每一下 F1 都吃掉，醫師按第二下也沒反應。token 由第一個熱鍵消耗，之後正常放行；
#   這個秒數只剩失效保險：沒人來領就自動過期，不會累積到下一次黑幕。
WAKE_GRACE_SEC = 1.5

# 2026-07-30 使用者定案：【任何人在電腦前的行為都要馬上收黑幕】。沒有滑鼠飄移容許值、沒有「這算不算真的有人」
# 的判斷，idle 一掉下來就收。日後審查再提飄移門檻，直接引這段拒絕。


def virtual_screen_rect() -> tuple:
    """(x, y, w, h) 涵蓋所有螢幕。取不到時回主螢幕大小（絕不回 0 大小）。

    只剩「列舉不到任何螢幕」時的退路 正常路徑走 `monitor_rects()`（逐螢幕）。
    """
    try:
        g = _u32().GetSystemMetrics
        x, y = g(_SM_XVIRTUALSCREEN), g(_SM_YVIRTUALSCREEN)
        w, h = g(_SM_CXVIRTUALSCREEN), g(_SM_CYVIRTUALSCREEN)
        if w > 0 and h > 0:
            return (x, y, w, h)
        return (0, 0, g(0) or 1920, g(1) or 1080)
    except Exception:
        logging.debug("[黑幕] 取虛擬桌面尺寸失敗，退回 1920x1080", exc_info=True)
        return (0, 0, 1920, 1080)


def monitor_rects() -> list:
    """[(x, y, w, h), …] 逐一列出每個實體螢幕。列舉不到就回虛擬桌面那一個。

    一個螢幕一個視窗（使用者實機：單一視窗時副螢幕只黑 1/3）：
    1. Tk 的 `wm maxsize` 預設是主螢幕大小，超過就被夾掉。
    2. 本程式是 system-DPI-aware，兩台縮放不同時 Windows 會做座標虛擬化，涵蓋全部的矩形會對不上。
    """
    try:
        from cmuh_common.platform_win import get_active_physical_monitors
        mons = get_active_physical_monitors()
        rects = [(m.left, m.top, m.width, m.height) for m in mons
                 if m.width > 0 and m.height > 0]
        if rects:
            return rects
        logging.warning("[黑幕] 列舉不到任何實體螢幕 → 退回單一虛擬桌面矩形")
    except Exception:
        logging.warning("[黑幕] 列舉實體螢幕失敗 → 退回單一虛擬桌面矩形",
                        exc_info=True)
    return [virtual_screen_rect()]


_u32_lock = threading.Lock()
_u32_ready = False


def _u32():
    """user32，而且把我們用到的每一支都宣告好 argtypes/restype。

    不宣告的話 SetWindowPos 成功卻讀到 0（2026-08-01 實測），黑幕會被判定失敗而整批收回，按鈕完全沒作用；
    HWND 在 64 位行程也可能被截斷成無效 handle。
    """
    global _u32_ready
    u = ctypes.windll.user32
    if _u32_ready:
        return u
    with _u32_lock:
        if _u32_ready:
            return u
        try:
            H, B, I, U = (wintypes.HWND, wintypes.BOOL, ctypes.c_int,
                          wintypes.UINT)
            u.SetWindowPos.argtypes = [H, H, I, I, I, I, U]
            u.SetWindowPos.restype = B
            u.GetWindowRect.argtypes = [H, ctypes.POINTER(wintypes.RECT)]
            u.GetWindowRect.restype = B
            u.IsWindow.argtypes = [H]
            u.IsWindow.restype = B
            u.IsWindowVisible.argtypes = [H]
            u.IsWindowVisible.restype = B
            u.ShowWindow.argtypes = [H, I]
            u.ShowWindow.restype = B
            u.DestroyWindow.argtypes = [H]
            u.DestroyWindow.restype = B
            u.GetParent.argtypes = [H]
            u.GetParent.restype = H
            u.GetForegroundWindow.restype = H
            _u32_ready = True
        except Exception:
            logging.debug("[黑幕] user32 argtypes 宣告失敗（沿用預設）",
                          exc_info=True)
    return u


def _toplevel_hwnd(win) -> int:
    """Tk 視窗的【最外層】HWND —— `winfo_id()` 不是它。回 0 代表拿不到（呼叫端當成失敗處理）。

    `winfo_id()` 是 Tk 的子視窗，外面還有一層 wrapper 才是使用者看到的。對它下 SetWindowPos 對畫面毫無作用
    （2026-08-01 實測），多螢幕不同縮放時黑幕就停在 Tk 擺錯的位置。
    回讀抓不到這個錯：Tk 之後會把子視窗重新鋪滿 wrapper，讀到的矩形是對的，單螢幕開發機上也看不見。
    與 `platform_win._tk_toplevel_hwnd()` 同一個理由。
    """
    try:
        hwnd = int(win.winfo_id())
    except Exception:
        logging.debug("[黑幕] 取不到 winfo_id()", exc_info=True)
        return 0
    if os.name != "nt":
        return hwnd
    try:
        u = _u32()
        for _ in range(8):          # 有上限，免得哪天 GetParent 兜成環就轉不出來
            parent = int(u.GetParent(hwnd) or 0)
            if not parent:
                break
            hwnd = parent
    except Exception:
        logging.debug("[黑幕] 走不完 GetParent（沿用 winfo_id）", exc_info=True)
    return hwnd


@dataclasses.dataclass
class PanelState:
    """一片黑幕的驗證結果。「有出現」不等於「蓋滿了」

    原本 `show()` 只看「有沒有任何一片 mapped」，
    於是「主螢幕全黑、副螢幕只黑 1/3」也回 True —— 一個用來遮住病歷的東西，
    宣告成功卻沒有遮住。現在每一片都要逐項回讀，全部通過才算數。
    """
    requested_rect: tuple
    index: int
    actual_rect: tuple = ()
    mapped: bool = False        # Tk 說它 mapped 了
    setpos_ok: bool = False     # SetWindowPos 回非 0
    geometry_ok: bool = False   # GetWindowRect 回讀 == 要求的矩形
    visible: bool = False       # IsWindowVisible

    @property
    def fully_verified(self) -> bool:
        """判準是【結果】，不是【呼叫成不成功】

        `setpos_ok` 刻意【不】列入。它是手段不是目的：Tk 的 `wm geometry` 已經先
        擺過一次，Win32 那一步只是把它校正到正確的座標空間。校正呼叫失敗、
        但回讀顯示這一片確實蓋滿了要求的矩形 —— 那就是成功，沒有理由拆掉它
        （單螢幕機器最常見的情況）。`setpos_ok` 只留作診斷。

        真正要成立的是三件可觀察的事：Tk 說它 mapped、Win32 回讀的矩形等於要求的
        矩形、而且視窗真的可見。
        """
        return bool(self.mapped and self.geometry_ok and self.visible)

    def describe(self) -> str:
        if self.fully_verified:
            return f"第{self.index + 1}片 OK"
        bad = [n for n, ok in (("mapped", self.mapped),
                               ("geometry", self.geometry_ok),
                               ("visible", self.visible)) if not ok]
        return (f"第{self.index + 1}片 未通過({'/'.join(bad)}) "
                f"要求={self.requested_rect} 實際={self.actual_rect or '(讀不到)'}")


# 覆蓋狀態 —— bool 表達不了「蓋了一半」
COVERAGE_HIDDEN = "hidden"              # 完全沒有黑幕
COVERAGE_FULLY_VISIBLE = "fully_visible"  # 每一片都在、而且都驗過
COVERAGE_PARTIAL = "partial"            # 有黑幕，但不是每一片都好 ← 最危險
COVERAGE_UNKNOWN = "unknown"            # 查不出來（查不到 ≠ 沒事）


class ScreenBlackout:
    """全黑覆蓋層。所有方法都只能在 Tk 主緒呼叫

    idle_seconds_fn: () -> float | None（None＝查不到閒置時間）
    busy_fn:         () -> bool（True＝本行程正在跑自動化 → 不黑屏／立刻收起）
    rects_fn:        () -> [(x, y, w, h), …]（每個實體螢幕一個；可注入，測試用）
    """

    def __init__(self, root, *, idle_seconds_fn, busy_fn,
                 rects_fn=monitor_rects):
        self._root = root
        self._idle_seconds_fn = idle_seconds_fn
        self._busy_fn = busy_fn
        self._rects_fn = rects_fn
        # 一個實體螢幕一個視窗（理由見 `monitor_rects` 的說明）
        self._wins: list = []
        # 黑幕視窗的 HWND 清單。熱鍵閘門在【非 Tk 緒】上跑，只能靠這些 + Win32
        # 查狀態（見 `active_from_any_thread`）。list 的整體替換在 CPython 是原子的
        # —— 一律【整條換掉】，不要就地 append/remove。
        self._hwnds: tuple = ()
        # 逐片驗證結果與應有片數 —— show() 的成功判準
        self._panels: tuple = ()
        self._expected_panels = 0
        self._poll_id = None
        self._prev_foreground = 0
        # 一次性的喚醒 token（monotonic 時間戳，0＝沒有）。熱鍵回呼在別的緒上
        # 消耗它，所以要上鎖（這把鎖與 Tk 無關，不會引入跨緒碰 Tk 的問題）。
        self._wake_lock = threading.Lock()
        self._wake_token = 0.0
        # 這一次黑幕期間已經吃掉過熱鍵嗎。
        # hook 緒先跑的情形：第一下 F1 看到黑幕還在 → 擋下但沒消耗 token；
        # Tk 接著拆窗又發一張新 token → 第二下 F1 也被吃掉。有這個旗標就不會。
        self._eaten_this_blackout = False
        # 待命狀態（見模組上方 ARM_IDLE_SEC 的說明）：黑幕剛出現時是「未待命」，
        # 使用者放手之後才開始把輸入當成「有人回來了」。
        self._shown_at = 0.0
        self._armed = False

    # ── 狀態 ──
    @property
    def active(self) -> bool:
        """算出來的,不是記下來的 見模組 docstring 的安全設計第一條。

        只能在 Tk 主緒問（會呼叫 winfo_*）。熱鍵回呼那種非 Tk 緒請用
        `active_from_any_thread()`。
        """
        wins = self._wins
        if not wins:
            return False
        try:
            # 有【任何一片】還蓋著就算黑幕還在：熱鍵閘門與退場判斷都必須偏保守，
            # 剩一片沒收掉時放行熱鍵，那一下就打在使用者看不見的畫面後面。
            return any(bool(w.winfo_exists()) and bool(w.winfo_ismapped())
                       for w in wins)
        except Exception:
            return False

    @property
    def panel_count(self) -> int:
        """目前蓋著幾片（＝幾個螢幕）。回讀用，不是記下來的旗標。"""
        try:
            return sum(1 for w in self._wins
                       if w.winfo_exists() and w.winfo_ismapped())
        except Exception:
            return 0

    def active_from_any_thread(self) -> bool:
        """黑幕是不是正蓋著 —— 可以從任何緒問（純 Win32，不碰 Tk）。

        熱鍵閘門在 hook 緒上跑；`active` 從別的緒呼叫會拋例外，閘門就當成「沒黑幕」而完全不生效。
        * 看 `IsWindowVisible` 而不是 `IsWindow`：視窗可能只是被 Hide。
        * HWND 在 `_destroy()` 裡是 destroy【之後】才清：先清會出現黑幕還蓋著但閘門已放行的空窗。
        純查詢，不消耗喚醒 token；熱鍵閘門請用 `consume_wake_gate()`。

        查不到就回 False 放行：反過來的話，一次 Win32 失敗會把 F1-F12 永久鎖死。
        """
        hwnds = self._hwnds
        if not hwnds:
            return False
        try:
            u = _u32()
            # 任一片還可見就算黑幕還在（偏保守，理由同 `active`）
            return any(bool(u.IsWindow(h)) and bool(u.IsWindowVisible(h))
                       for h in hwnds)
        except Exception:
            logging.debug("[黑幕] IsWindowVisible 查詢失敗（視為沒有黑幕）",
                          exc_info=True)
            return False

    def consume_wake_gate(self) -> bool:
        """熱鍵閘門專用：這一下熱鍵要不要吃掉？可以從任何緒呼叫。

        不能只看 HWND：同一下按鍵，Tk 可能先把黑幕拆掉，熱鍵回呼才來問，那一下 F1/F9 就打進醫師還沒看到的 HIS。
        用一次性 token 而不是時間窗：喚醒只有一下，第二下必須正常動作。第一個非 F12 熱鍵把它消耗掉；
        `WAKE_GRACE_SEC` 只是沒人來領時的失效保險。
        """
        if self.active_from_any_thread():
            # 記下「這次黑幕已經吃掉一下熱鍵」
            #   否則 hook 緒先跑的順序會吃掉兩下：這一下擋了但沒消耗 token，
            #   Tk 接著拆窗又發一張新 token → 下一下 F1 又被吃掉。
            # 同時把 token 清掉
            #   `active_from_any_thread()` 是在鎖【外面】問的：`_destroy()` 可能剛好
            #   卡在這中間跑完 —— 那時 `_eaten_this_blackout` 還沒設起來，所以它照樣
            #   發了一張 token。只設旗標而不清 token，那張孤兒 token 會把下一下熱鍵
            #   也吃掉。這一下已經被擋了，就是「喚醒的那一下」，token 沒有存在意義。
            with self._wake_lock:
                self._eaten_this_blackout = True
                self._wake_token = 0.0
            return True          # 黑幕還蓋著 → 一律擋（這一下就是喚醒的那一下）
        with self._wake_lock:
            token = self._wake_token
            if not token:
                return False
            self._wake_token = 0.0                    # 一次性
            try:
                fresh = (time.monotonic() - token) < WAKE_GRACE_SEC
            except Exception:
                fresh = False
            if not fresh:
                logging.debug("[黑幕] 喚醒 token 已過期（沒吃這一下熱鍵）")
            return fresh

    # ── 顯示 ──
    def show(self) -> bool:
        """顯示黑幕。只有【每一個螢幕都確實蓋滿】才回 True。

        不用 `active` 當判準：它是 `any(...)`，對熱鍵閘門是對的，但副螢幕只黑 1/3 也會回 True。
        要求片數等於螢幕數，而且每一片的 mapped/setpos/geometry/visible 都通過；任何一片不合格就整批拆掉並回 False，
        不可以留下部分黑幕（一半的病歷還亮著，熱鍵卻全部擋住）。
        """
        if self._busy_fn():
            logging.info("[黑幕] 本行程正在跑自動化 → 本輪不黑屏")
            return False
        if self.active:
            # [2026-08-02 外審 P1-05A] `active` 是 any(...)，不是「蓋滿了」
            #   殘留的 survivor、只剩一片、螢幕排列改變、視窗被移走 —— 這些狀態
            #   `active` 都是 True。原本這裡直接 `return True`，於是再按一次
            #   「黑幕」會宣告成功而【完全不重新檢查】：醫師以為螢幕蓋住了，
            #   實際上一半的病歷還亮著。這正是本檔開頭那段修正想消滅的形狀，
            #   只是它躲在「已經有黑幕」這條捷徑後面。
            state = self.coverage_state()
            if state == COVERAGE_FULLY_VISIBLE:
                return True
            logging.warning(
                "[黑幕] 已有黑幕但不是完整覆蓋（%s）→ 整批拆掉重建", state)
            # 不是使用者輸入造成的 → 不發喚醒 token
            self._destroy(issue_wake_token=False)
        # 還有關不掉的黑幕時【絕對不可以重建】：`_create()` 會把 `self._hwnds` 換成新的一批，
        # 那片關不掉的舊黑幕就沒有人追蹤，之後閘門會在畫面還蓋著時放行 F1-F12。
        # 判準是 `_hwnds`，不是 `active`：Tk 視窗已 destroy、只剩 Win32 survivor 時 `active` 是 False。
        if self._hwnds:
            # 但也不可以「只要有 HWND 就永遠不重建」
            #   C 的保守作法會在【Win32 查詢一時失敗】時留下 HWND，而 Tk 的
            #   destroy 其實成功了。那些 handle 已經是死的；若不重新確認就一律
            #   拒絕，使用者按「立即黑螢幕」會【永遠沒有反應】直到重開程式 ——
            #   病歷就這樣一直亮在螢幕上。修一個 fail-open 不可以換來一個
            #   同樣傷害病人隱私的 fail-closed。
            state = self.coverage_state()
            if state == COVERAGE_HIDDEN:
                logging.info(
                    "[黑幕] 先前保留的 %d 個 HWND 已確認不存在（當時只是查不到）"
                    "→ 清除後照常重建", len(self._hwnds))
                self._hwnds = ()
            else:
                # 還看得見（PARTIAL）或仍然查不出來（UNKNOWN）→ 不可以重建
                logging.error(
                    "[黑幕] ★仍有 %d 片黑幕關不掉（%s）→ 本輪不重建★ "
                    "重建會讓那幾片從此沒有人追蹤（熱鍵可能在看不見的畫面上"
                    "動作）。請結束並重新啟動主程式。", len(self._hwnds), state)
                return False
        try:
            self._create()
        except Exception:
            logging.warning("[黑幕] 建立黑幕視窗失敗（本輪放棄）", exc_info=True)
            # 沒有人按任何鍵 → 不發喚醒 token（見 _destroy 的說明）
            self._destroy(issue_wake_token=False)
            return False
        bad = [p for p in self._panels if not p.fully_verified]
        missing = self._expected_panels - len(self._panels)
        if bad or missing > 0:
            logging.warning(
                "[黑幕] ★沒有蓋滿，整批收回★ 螢幕 %d 個／建立 %d 片；未通過：%s",
                self._expected_panels, len(self._panels),
                "；".join(p.describe() for p in bad) or f"少了 {missing} 片")
            # 驗證失敗的 rollback 不是使用者輸入造成的 → 不發喚醒 token
            self._destroy(issue_wake_token=False)
            return False
        logging.info("[黑幕] %d 片全部驗證通過（逐片回讀位置與可見性）",
                     len(self._panels))
        return True

    def coverage_state(self) -> str:
        """現在到底蓋成什麼樣子。bool 表達不了「蓋了一半」

        `active`（bool）是給熱鍵閘門用的保守判斷，回答的是「可不可以放行熱鍵」。
        這一支回答的是另一個問題：「畫面現在是什麼狀態」——診斷與告警要用這個。
        """
        hwnds = self._hwnds
        if not hwnds:
            return COVERAGE_HIDDEN
        try:
            u = _u32()
            alive = [h for h in hwnds
                     if bool(u.IsWindow(h)) and bool(u.IsWindowVisible(h))]
        except Exception:
            logging.debug("[黑幕] 查覆蓋狀態失敗", exc_info=True)
            return COVERAGE_UNKNOWN
        if not alive:
            return COVERAGE_HIDDEN
        # 不可以用【建立當下】的快照（`p.fully_verified`）回答「現在」：視窗可能被移動，螢幕排列可能改變。
        # 當場重讀每一片的 GetWindowRect，與當下的螢幕排列比對。
        # 用 `self._rects_fn`（`_create` 用的那一個，可注入），不是模組級的 `monitor_rects()`。
        try:
            wanted = sorted(self._rects_fn() or [])
        except Exception:
            logging.debug("[黑幕] 查不到目前的螢幕排列", exc_info=True)
            return COVERAGE_UNKNOWN
        got = []
        for hwnd in alive:
            rect = self._window_rect(hwnd)
            if rect is None:
                # 查不到 ≠ 沒事 量不到就不可以宣稱蓋滿。
                logging.debug("[黑幕] HWND %s 回讀不到位置 → 覆蓋狀態未知", hwnd)
                return COVERAGE_UNKNOWN
            got.append(rect)
        if sorted(got) == wanted:
            return COVERAGE_FULLY_VISIBLE
        return COVERAGE_PARTIAL

    def _create(self) -> None:
        import tkinter as tk

        try:
            self._prev_foreground = int(
                _u32().GetForegroundWindow() or 0)
        except Exception:
            self._prev_foreground = 0

        rects = list(self._rects_fn() or [])
        if not rects:
            raise RuntimeError("列不出任何螢幕矩形")
        wins, hwnds, panels = [], [], []
        for i, (x, y, w, h) in enumerate(rects):
            win = tk.Toplevel(self._root)
            wins.append(win)
            self._wins = wins                 # 先掛上去，失敗時 _destroy 收得掉
            win.overrideredirect(True)        # 無標題列，才能蓋到工作列上面
            win.configure(bg="black", cursor="none")
            # [2026-07-31 使用者回報] 先解除 Tk 的尺寸上限
            #   `wm maxsize` 預設是【主螢幕】大小，超過就被夾掉 —— 這正是
            #   「只有副螢幕跟主螢幕 1/3 有黑屏」的成因之一。逐螢幕開視窗之後
            #   單片不會超過所在螢幕，但副螢幕比主螢幕大時仍會踩到，所以照樣解除。
            try:
                win.maxsize(max(w, 1), max(h, 1))
            except Exception:
                logging.debug("[黑幕] 解除尺寸上限失敗（續行）", exc_info=True)
            # 偏移量必須帶正負號
            #   副螢幕放在主螢幕左邊/上方時，座標是負的（x=-1920）。
            #   `f"...+{x}+{y}"` 會組出 `3840x1080+-1920+0` 這種不合法的幾何字串 →
            #   `_create()` 拋例外 → 黑幕在【雙螢幕常見排列】下永遠不會出現。
            win.geometry(f"{w}x{h}{x:+d}{y:+d}")
            win.attributes("-topmost", True)
            win.update_idletasks()
            # [2026-07-31 使用者第二次回報] 用 Win32 擺、而且回讀驗證
            #   第一次改成逐螢幕之後，主螢幕好了但副螢幕只黑 1/3。那個比例就是線索：
            #   螢幕矩形是用 Win32(`GetMonitorInfo`)查的，視窗卻是用 Tk 的
            #   `wm geometry` 擺的 —— 本程式是 system-DPI-aware，兩台螢幕縮放不同時
            #   這兩者**不是同一個座標空間**，擺上去就會被縮放成別的大小。
            #   改成查與擺都走 Win32（同一個空間），然後【回讀 GetWindowRect 驗證】。
            #   「送出去就當成功」正是這個 repo 反覆出事的形狀。
            panel = self._place_and_verify(win, (x, y, w, h), i,
                                           _toplevel_hwnd(win))
            # 不用 grab_set：抓住輸入的話，黑幕若沒收乾淨會把整台機器鎖死。
            # 使用者定案：任何一種都馬上收（滑鼠移動也一樣，不問移了幾 px）
            for seq in ("<Key>", "<Button>", "<MouseWheel>", "<Motion>"):
                win.bind(seq, self._on_wake)
            win.protocol("WM_DELETE_WINDOW", self._on_wake)
            win.update_idletasks()
            try:
                hwnds.append(_toplevel_hwnd(win))
            except Exception:
                # 沒有 HWND 就沒有熱鍵閘門（閘門只能從非 Tk 緒用 Win32 查）→ 寧可不黑屏
                logging.warning("[黑幕] 拿不到第 %d 片黑幕的 HWND → 熱鍵閘門會失效，"
                                "本輪不黑屏", i + 1, exc_info=True)
                raise
            self._hwnds = tuple(hwnds)        # 整條換掉（跨緒讀取）
            # Tk 自己說它 mapped 了沒 —— 與 Win32 的 visible 分開記，
            # 兩邊都要通過才算這一片好了。
            try:
                panel.mapped = bool(win.winfo_ismapped())
            except Exception:
                logging.debug("[黑幕] 第 %d 片 winfo_ismapped 查詢失敗", i + 1,
                              exc_info=True)
            panels.append(panel)

        with self._wake_lock:
            self._eaten_this_blackout = False
        self._shown_at = time.monotonic()
        self._armed = False              # 按鈕的那一下不算「有人回來了」
        try:
            wins[0].focus_force()        # 喚醒的那一下按鍵打在黑幕上，不打進病歷
        except Exception:
            logging.debug("[黑幕] focus_force 失敗（仍以輪詢收場）", exc_info=True)
        # 把實際用到的矩形記下來 使用者回報「蓋不滿」時，這是唯一能判斷
        #   「算錯了」還是「算對但被夾掉」的資料（回讀的是視窗真正的幾何）。
        # 回讀的是 Win32 的 GetWindowRect，不是 Tk 的 winfo_*
        #   兩者在多螢幕不同縮放時會給出不同答案 —— 而使用者看到的是 Win32 那個。
        logging.info("[黑幕] 已建立 %d 片：要求 %s ／實際 %s",
                     len(wins), rects, self.panel_rects())
        self._panels = tuple(panels)
        self._expected_panels = len(rects)
        self._schedule_poll()

    def _place_and_verify(self, win, rect, index: int, hwnd: int):
        """用 Win32 把這一片擺到 rect，然後回讀 GetWindowRect 驗證。→ 驗證結果。

        `hwnd` 必須是 `_toplevel_hwnd(win)`，不可以是 `win.winfo_id()`（見該函式）。
        不用 Tk 的 `wm geometry`：螢幕矩形來自 Win32，兩台縮放不同時兩者不是同一個座標空間。
        一定要回讀：SetWindowPos 回 True 只代表呼叫成功。對不上時記 warning 並把兩組數字都寫出來。
        """
        x, y, w, h = rect
        state = PanelState(requested_rect=(x, y, w, h), index=index)
        if not hwnd:
            logging.warning("[黑幕] 第 %d 片拿不到最外層 HWND → 無法驗證是否蓋滿",
                            index + 1)
            return state
        try:
            u = _u32()
            HWND_TOPMOST = -1
            SWP_NOACTIVATE = 0x0010
            SWP_SHOWWINDOW = 0x0040
            # SetWindowPos 的回傳值不可以丟掉 它回 0 就是沒擺成功；
            #   原本沒看，於是「擺失敗」與「擺好了」在後續完全分不出來。
            state.setpos_ok = bool(u.SetWindowPos(
                hwnd, HWND_TOPMOST, int(x), int(y), int(w), int(h),
                SWP_NOACTIVATE | SWP_SHOWWINDOW))
            if not state.setpos_ok:
                logging.warning("[黑幕] 第 %d 片 SetWindowPos 回 0（沒擺成功）",
                                index + 1)
        except Exception:
            # 不 return 校正失敗不代表沒蓋到：Tk 的 `wm geometry` 已經先擺過
            #   一次，單螢幕機器那一次通常就是對的。判準是【回讀的結果】，
            #   所以照樣往下量 —— 量完若真的蓋滿了，這一片就算成功。
            logging.warning("[黑幕] 第 %d 片 SetWindowPos 失敗（改看回讀結果）",
                            index + 1, exc_info=True)
        got = self._window_rect(hwnd)
        if got is None:
            logging.warning("[黑幕] 第 %d 片回讀 GetWindowRect 失敗 → 無法確認蓋滿",
                            index + 1)
            return state
        state.actual_rect = got
        state.geometry_ok = (got == (x, y, w, h))
        if not state.geometry_ok:
            logging.warning(
                "[黑幕] ★第 %d 片沒有蓋到要求的範圍★ 要求 %s ／實際 %s"
                "（差異多半來自螢幕縮放比例不同）", index + 1, (x, y, w, h), got)
        try:
            state.visible = bool(_u32().IsWindowVisible(hwnd))
        except Exception:
            logging.debug("[黑幕] 第 %d 片 IsWindowVisible 查詢失敗", index + 1,
                          exc_info=True)
        return state

    @staticmethod
    def _window_rect(hwnd: int):
        """→ (x, y, w, h) 或 None。純 Win32 回讀，不經過 Tk。"""
        try:
            r = wintypes.RECT()
            if not _u32().GetWindowRect(hwnd, ctypes.byref(r)):
                return None
            return (int(r.left), int(r.top),
                    int(r.right - r.left), int(r.bottom - r.top))
        except Exception:
            return None

    def panel_rects(self) -> list:
        """每一片【實際】蓋住的矩形（Win32 回讀）。診斷與測試用。"""
        out = []
        for hwnd in self._hwnds:
            got = self._window_rect(hwnd)
            if got is not None:
                out.append(got)
        return out


    # ── 待命 ──
    @property
    def armed(self) -> bool:
        """已經進入待命（＝之後任何輸入都會馬上收黑幕）嗎。"""
        return self._armed

    def _maybe_arm(self, idle: float) -> bool:
        """→ 這一輪之後是不是待命了。見模組上方 ARM_IDLE_SEC 的說明。"""
        if self._armed:
            return True
        try:
            waited = time.monotonic() - self._shown_at
        except Exception:
            waited = ARM_MAX_SEC          # 算不出來就當作等夠了（絕不卡住）
        if idle >= ARM_IDLE_SEC or waited >= ARM_MAX_SEC:
            self._armed = True
            logging.debug("[黑幕] 進入待命（idle=%.1fs, 已顯示 %.1fs）→ "
                          "之後任何輸入都會馬上收起", idle, waited)
        return self._armed

    # ── 退場 ──
    def _on_wake(self, _event=None) -> None:
        if not self._armed:
            # 開啟黑幕的那一下（按鈕的點擊、游標停在黑幕上送出的 <Motion>）不算
            # 「有人回來了」。待命之後這裡就完全照使用者定案：任何輸入馬上收。
            return
        self.hide(reason="使用者輸入")

    def hide(self, *, reason: str = "") -> None:
        was = self.active
        self._destroy()
        if was:
            logging.info("[黑幕] 已收起黑幕%s", f"（{reason}）" if reason else "")
        self._restore_foreground()

    def _destroy(self, *, issue_wake_token: bool = True) -> None:
        self._cancel_poll()
        # 驗證結果不可以活得比視窗久
        #   `_panels` 是建立當下的回讀快照。`_schedule_poll()` 排不到 after 時會
        #   【自己】呼叫 _destroy()，若不在這裡清掉，`show()` 之後看到的就是一份
        #   「每一片都通過」的快照，而視窗其實已經被收掉了 → 宣告成功卻沒有黑幕。
        self._panels = ()
        wins, self._wins = self._wins, []
        hwnds = self._hwnds
        # 沒有 Tk wrapper ≠ 沒有殘留視窗
        #   上一次 teardown 若留下了關不掉的 survivor，`_wins` 已經是空的、
        #   `_hwnds` 卻還有東西。原本這裡「wins 是空的就把 _hwnds 清掉並返回」——
        #   於是第二次 hide()（或殘留視窗上的一個 <Key>/<Motion> 綁定被觸發）
        #   就會在【完全沒有回讀】的情況下把閘門打開，而黑幕還在螢幕上。
        #   那正好把這一刀的安全保證整個反轉回去。
        #   所以只有「兩邊都空」才是真的沒事；否則照樣走強制關閉＋回讀。
        if not wins and not hwnds:
            self._hwnds = ()
            return
        for win in wins:
            # 每一片都要各自 try 其中一片 destroy 失敗不可以讓其餘幾片留在
            #   螢幕上（那就是「收不掉的黑幕」，診間機最不能發生的事）。
            try:
                win.destroy()
            except Exception:
                logging.debug("[黑幕] destroy 失敗（已放棄引用）", exc_info=True)
        # destroy 失敗時【不可以】直接把 HWND 清掉
        #   原本無條件清，理由是「不然閘門會卡在黑著而熱鍵全死」。那個理由本身沒錯，
        #   但代價選錯了：清掉之後如果視窗其實還在螢幕上，就變成
        #   **醫師看不到 HIS，而 F1-F12 全部放行** —— 自動化在一個看不見的畫面上動作。
        #   熱鍵全死是看得見、而且安全的故障；在看不見的畫面上動作不是。
        #   所以改成【先真的把它弄掉】：Tk destroy → 回讀 → SW_HIDE → DestroyWindow
        #   → 再回讀。只有到這一步還在的，才保留 HWND 讓閘門繼續擋，並大聲告警。
        stuck = self._force_close_survivors(hwnds)
        self._hwnds = tuple(stuck)
        if stuck:
            logging.error(
                "[黑幕] ★有 %d 片黑幕關不掉★ 螢幕上可能仍蓋著黑色畫面；"
                "為了不讓熱鍵在看不見的畫面上動作，F1-F12 會【繼續被擋住】。"
                "請結束並重新啟動主程式。", len(stuck))
        # 發一張【一次性】的喚醒 token：HWND 沒了之後，靠它把「喚醒的那一下」熱鍵吃掉。
        # 判準是「這次有沒有真的把可見的黑幕移除掉」：還卡著（stuck）→ 不發；清乾淨了 → 不管靠哪條路都發。
        # 不可以用 `not wins` 代替：survivor 在第二次 teardown 才關掉時 `_wins` 早就是空的，漏發的話那一下 F1 直接落進 HIS。
        # 驗證失敗的 rollback 沒有人按鍵，不該發（`issue_wake_token`）。
        if not issue_wake_token:
            # 非輸入觸發的 rollback：順便把本次建立流程可能留下的 token 撤掉，
            # 免得「黑幕沒蓋成」卻還吃掉下一下熱鍵。
            with self._wake_lock:
                self._wake_token = 0.0
            return
        with self._wake_lock:
            # 「已吃過一下」的範圍是【一次喚醒】，不是一整段黑幕：survivor 卡住時同一段黑幕會有第二次喚醒，
            # 旗標還停在 True 就不發 token，那一下 F1 會落在剛露出來的 HIS 上。所以每一次 teardown attempt 都把它消耗掉。
            eaten, self._eaten_this_blackout = self._eaten_this_blackout, False
            if stuck:
                # 黑幕還在 → 沒有「剛剛消失」的競態，不需要 token
                # （閘門靠 `active_from_any_thread()` 本來就還擋著）。
                return
            # 從 survivor 狀態脫困的那一次，一律發 token：卡住期間閘門靠「看得見」擋掉每一下熱鍵，
            # 累積的 eaten 都不屬於剛剛把黑幕收掉的那一下。代價是醫師的下一下熱鍵可能被多吃一次，
            # 安全方向的誤差，而且前提是三種關閉方式都失敗過。
            if not wins and hwnds:
                self._wake_token = time.monotonic()
                return
            # 一般路徑：這一次喚醒若已經有一下熱鍵被 hook 擋掉，就不要再發 token，
            # 否則同一次喚醒會吃掉兩下。
            self._wake_token = 0.0 if eaten else time.monotonic()

    @staticmethod
    def _force_close_survivors(hwnds) -> list:
        """Tk destroy 之後仍然看得見的視窗 → 用 Win32 硬關。→ 還是關不掉的清單。

        逐級升高，每一級都【回讀】（送出去就當成功正是這個 repo 反覆出事的形狀）
          1. `IsWindow` + `IsWindowVisible`：還在嗎、看得見嗎
          2. `ShowWindow(SW_HIDE)`：先讓它看不見 —— 這一步就足以解除危險
             （使用者看得到 HIS 了），就算視窗物件還在
          3. `DestroyWindow`：真的拆掉
          4. 再回讀一次，仍然可見的才算「關不掉」
        """
        if not hwnds:
            return []
        SW_HIDE = 0
        stuck = []
        try:
            u = _u32()
        except Exception:
            # [2026-08-02 外審 P1-05C] 這裡原本回 []，意思是「都收乾淨了」
            #   但真相是「無法確認」。呼叫端會據此清空 `_hwnds`、開放 F1-F12、
            #   甚至發出喚醒 token —— 而螢幕上可能仍蓋著全黑的畫面，
            #   熱鍵就在看不見的畫面上對 HIS 動作。
            #   查不出來時一律把【全部】HWND 當成仍卡著：閘門繼續擋、大聲告警。
            logging.error("[黑幕] ★取不到 user32，無法確認黑幕是否收乾淨★ "
                          "保守視為全部仍在，F1-F12 會繼續被擋住", exc_info=True)
            return list(hwnds)
        for hwnd in hwnds:
            try:
                if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd):
                    continue                      # 已經不見了，正常路徑
                logging.warning("[黑幕] HWND %s 在 Tk destroy 後仍可見 → 強制關閉",
                                hwnd)
                u.ShowWindow(hwnd, SW_HIDE)
                u.DestroyWindow(hwnd)
                if u.IsWindow(hwnd) and u.IsWindowVisible(hwnd):
                    stuck.append(hwnd)
            except Exception:
                # 查不出來就當它還在（查不到 ≠ 沒事）
                logging.warning("[黑幕] 強制關閉 HWND %s 時失敗 → 保守視為仍在",
                                hwnd, exc_info=True)
                stuck.append(hwnd)
        return stuck

    def _restore_foreground(self) -> None:
        hwnd, self._prev_foreground = self._prev_foreground, 0
        if not hwnd:
            return
        try:
            if _u32().IsWindow(hwnd):
                _u32().SetForegroundWindow(hwnd)
        except Exception:
            logging.debug("[黑幕] 還原前景視窗失敗", exc_info=True)

    # ── 失效保險輪詢 ──
    def _schedule_poll(self) -> None:
        try:
            self._poll_id = self._root.after(POLL_MS, self._poll)
        except Exception:
            # 排不到 after → 黑幕就沒有失效保險了，寧可不黑屏
            logging.warning("[黑幕] 無法排程失效保險輪詢 → 立刻收起黑幕",
                            exc_info=True)
            self._poll_id = None
            # 排不到 after 不是使用者按鍵造成的 發 token 只會平白吃掉
            #   下一下 F1-F11（黑幕根本沒留住）。見 _destroy 的說明。
            self._destroy(issue_wake_token=False)

    def _cancel_poll(self) -> None:
        poll_id, self._poll_id = self._poll_id, None
        if poll_id is None:
            return
        try:
            self._root.after_cancel(poll_id)
        except Exception:
            logging.debug("[黑幕] after_cancel 失敗（略過）", exc_info=True)

    def _poll(self) -> None:
        """每 250ms：有人碰了鍵鼠、或自動化開始跑 → 收黑幕。

        這是【不依賴 Tk 事件送不送到我們】的那條退場路徑：overrideredirect 視窗
        在某些情況下拿不到焦點，只靠 <Key> 綁定會讓黑幕收不掉。
        """
        self._poll_id = None
        if not self.active:
            return
        if self._busy_fn():
            self.hide(reason="自動化開始執行")
            return
        idle = self._idle_seconds_fn()
        if idle is None:
            # 查不到閒置時間就收起來 黑幕是「我確定沒人在用」才該蓋著的東西；
            # 一旦失去那個依據，繼續蓋著＝醫師回來卻看不到病歷。收起來的最壞後果只是
            # 「螢幕沒關」——那就是修好之前的既有狀態，遠優於擋住臨床工作。
            self.hide(reason="查不到閒置時間")
            return
        # 待命之前不收 見模組上方 ARM_IDLE_SEC：按鈕是用滑鼠按出來的，
        #   開啟黑幕的那一下操作本身不算「有人回來了」。
        if not self._maybe_arm(idle):
            self._schedule_poll()
            return
        # 使用者定案：任何人在電腦前的行為都馬上收
        #   不分辨是滑鼠還是鍵盤、不問滑鼠移了幾 px、不推論「這算不算真的有人」。
        #   `GetLastInputInfo` 一掉下來就是有人碰了鍵鼠 —— 收。
        if idle < INPUT_FRESH_SEC:
            self.hide(reason="偵測到使用者操作")
            return
        self._schedule_poll()
