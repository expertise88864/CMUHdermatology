# -*- coding: utf-8 -*-
"""F2：決定這次是療程 2 還是 3，並把療程 1 的卡號填進 HIS（使用者 2026-12-30）。

療程和卡號來自醫師打開過的「醫師上次」（`his_visit_history.py`）。判斷不出來就問醫師，
在改劑量【之前】問；選取消就什麼都不動。卡號只填在空白的欄位，寫完讀回來核對，最後仍由醫師確認。
"""
from __future__ import annotations

import ctypes
import logging
import threading
from ctypes import wintypes
from datetime import date

from cmuh_common import quiet_errors
from cmuh_common.action_ledger import (
    OUTCOME_MISMATCH as _LEDGER_MISMATCH,
    OUTCOME_OK as _LEDGER_OK,
    SURFACE_HIS_FIELD as _LEDGER_HIS_FIELD,
)
from cmuh_common.audit_events import Reason as _EvReason, Redacted as _EvRedacted
from cmuh_common.his_audit import _record_his_action
from cmuh_common.his_input import _find_療程_edit_hwnd
from cmuh_common.his_text import _wm_gettext_timeout_ex, _wm_settext_timeout
from cmuh_common.his_visit_history import HISTORY, Advice
from cmuh_common.hotkey_state import SubsystemInterrupted, _hotkey_awaiting_user_scope, check_stop

_told = threading.local()


def take_note() -> tuple[str, str, str] | None:
    """這個執行緒的熱鍵要在右下角說的話：（標題, 說明, 等級），拿過就清掉。"""
    note, _told.note = getattr(_told, "note", None), None
    return note


def _ask_course(main_hwnd: int, label: str, advice: Advice) -> int:
    """問醫師是療程 2 還是 3；取消、關掉、視窗出不來都回 0。預設鈕是【取消】。"""
    text = (f"{advice.reason}\n\n"
            + ("要開新療程：按「取消」，再按 F1。\n\n" if advice.course == 1 else "")
            + "這次要 key 療程幾？（卡號請自己輸入）\n\n"
              "按「是」＝療程 2（第 2～5 次）\n"
              "按「否」＝療程 3（第 6 次）\n"
              "按「取消」＝停止，處置和醫令都不動")
    try:
        import winsound
        winsound.MessageBeep(0x30)
    except Exception:
        pass
    # MB_ICONQUESTION(0x20)|MB_YESNOCANCEL(0x3)|MB_TOPMOST|MB_SETFOREGROUND|MB_DEFBUTTON3(0x200)
    try:
        with _hotkey_awaiting_user_scope():
            answer = ctypes.windll.user32.MessageBoxW(
                main_hwnd, text, f"不確定是療程 2 還是 3 - {label}", 0x20 | 0x3 | 0x40000 | 0x10000 | 0x200)
    except Exception:
        logging.exception("[%s][療程] 詢問視窗失敗", label)
        return 0
    return {6: 2, 7: 3}.get(answer, 0)


def _find_療程卡號_edit_hwnd(main_hwnd: int) -> int:
    """找頂部 header「卡號」輸入欄 hwnd = 與「療程」同一列、緊鄰其左邊的一般寬度欄。

    用 production 驗證過的 _find_療程_edit_hwnd 定位療程欄(它若定位錯,療程輸入
    早就壞了),再取「同一列 (top 接近療程)、在療程左邊、寬度像卡號欄 (60-115)」中
    left 最大(最靠近療程)的那個。比自行重算窄欄更穩,也避免抓到別列的欄位。
    snapshot:卡號 rel_left≈509 w≈85(內容為 4 位療程卡號如 0009/0033)。"""
    liao_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not liao_hwnd:
        logging.warning("[卡號] 定位不到療程欄,無法推算卡號欄")
        return 0
    main_r = wintypes.RECT()
    liao_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0
    if not ctypes.windll.user32.GetWindowRect(liao_hwnd, ctypes.byref(liao_r)):
        return 0
    liao_left, liao_top = liao_r.left, liao_r.top
    edits = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, buf, 64)
            if buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            w = r.right - r.left
            if (abs(r.top - liao_top) <= 8 and r.left < liao_left
                    and 60 <= w <= 115):
                edits.append((child, r.left, w))
        except Exception:
            quiet_errors.note("找輸入欄")
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    if not uniq:
        logging.warning("[卡號] 找不到療程左邊同列的卡號欄")
        return 0
    card = max(uniq, key=lambda e: e[1])  # 最靠近療程(left 最大)
    logging.info("[卡號] 卡號欄 hwnd=%s rel_left=%s w=%s (療程 hwnd=%s)",
                 card[0], card[1] - main_r.left, card[2], liao_hwnd)
    return card[0]


class Plan:
    """一次 F2 的決定。`choose` 在改劑量之前呼叫；`fill_card`、`finish` 在醫令前後。"""

    def __init__(self, label: str):
        self.label, self.course, self.card = label, 0, ""
        self._chart = self._reason = self._trouble = ""
        self._main = self._field = 0

    def choose(self, main_hwnd: int) -> bool:
        """決定療程 2 或 3；醫師取消就回 False。"""
        self._main = main_hwnd
        advice, chart = HISTORY.advice(main_hwnd, date.today())
        if advice.course in (2, 3):
            self.course, self.card, self._chart, self._reason = advice.course, advice.card, chart, advice.reason
            logging.info("[%s][療程] 依紀錄判斷為療程 %d", self.label, self.course)
        else:
            self.course = _ask_course(main_hwnd, self.label, advice)
            self._trouble = advice.reason
            logging.info("[%s][療程] %s → 醫師選擇：%s", self.label, advice.reason, self.course or "取消")
            check_stop()                        # F12 會在視窗還開著時放掉熱鍵；之後的回答不算數
        return self.course != 0

    def fill_card(self) -> None:
        """卡號欄空白才填。填不成只記下原因，不影響醫令；F12 照常往外傳。"""
        if not self.card:
            return
        try:
            self._trouble = self._write(self._main)
        except SubsystemInterrupted:
            raise
        except Exception:
            quiet_errors.note("填卡號")
            self._trouble = "填的時候發生錯誤。"

    def _write(self, main_hwnd: int) -> str:
        """回空字串 = 填好了；否則是沒填好的原因。"""
        field = _find_療程卡號_edit_hwnd(main_hwnd)
        if not field:
            return "找不到卡號欄。"
        before, read = _wm_gettext_timeout_ex(field)
        if not read:
            return "讀不到卡號欄現在的內容。"
        if before.strip():
            if before.strip() == self.card:
                self._field = field
                return ""
            return "卡號欄已經有別的內容，沒有更動。"
        if HISTORY.chart_on(main_hwnd) != self._chart:
            return "主畫面已經換了病人。"
        check_stop()
        _wm_settext_timeout(field, self.card)
        after, read = _wm_gettext_timeout_ex(field)
        good = read and after.strip() == self.card
        # 卡號屬計費資料：紀錄只寫讀回來對不對，不寫號碼
        _record_his_action(_LEDGER_HIS_FIELD, f"{self.label} 卡號自動帶入", main_hwnd=main_hwnd,
                           target="field:卡號", value=_EvRedacted("卡號"),
                           outcome=_LEDGER_OK if good else _LEDGER_MISMATCH,
                           detail="" if good else _EvReason("readback_mismatch"))
        if not good:
            return "寫進去之後讀回來不一樣。"
        self._field = field
        return ""

    def finish(self, done: bool) -> None:
        """輸入醫令和療程之後：再看一次卡號還在不在，並準備右下角要說的話。`done`＝醫令和療程都確認了。"""
        if self._field:
            now, read = _wm_gettext_timeout_ex(self._field)
            if not read or now.strip() != self.card:
                self._trouble = "輸入醫令之後，卡號欄的內容變了。"
        if self._trouble:
            known = f"紀錄上的卡號是 {self.card}。" if self.card else ""
            _told.note = (f"{self.label}：請自己輸入卡號", f"{self._trouble}{known}", "warn")
        else:
            _told.note = (f"{self.label}：療程 {self.course}，卡號已填" if done else f"{self.label}：卡號已填",
                          f"卡號 {self.card}。{self._reason}請核對。", "info")
