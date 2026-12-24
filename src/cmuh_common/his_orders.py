"""F4 醫令選單：清單的格式，以及把勾選的醫令一個接一個打進 HIS。

使用者定案（2026-12-24）：F4 改成選單，可以勾好幾個；原本的 F5（KOH）併進來。清單在設定頁可以改。

輸入走的是和以前 F4 一樣的「醫令 → 代碼輸入」（`his_input._script_code_input_adaptive`）。多出來的保護：
  * 選單開著的時候病人可能換了：開之前記下病歷的內容和游標，按「帶入」後再比對一次；讀不到病歷就不開選單；
  * 第二個之後，只認和第一個同一欄、而且是空的那一格，不會打進次數或別的欄位；
  * HIS 跳出訊息時等醫師回答，答完先確認還是同一個視窗再繼續，視窗關掉了就停；
  * 有一個沒打成就停，不接著打後面的。
"""
from __future__ import annotations

import ctypes
import re
import time
from collections.abc import Sequence
from ctypes import wintypes
from typing import NamedTuple

from cmuh_common.his_diagnosis import Control, Stopped, controls_of, text_of
from cmuh_common.his_input import CodeCell, _find_hospital_main_window, _script_code_input_adaptive
from cmuh_common.his_window import ensure_hospital_foreground, get_thread_focus
from cmuh_common.hotkey_state import _hotkey_awaiting_user_scope, _sleep_interruptible, check_stop
from cmuh_common.settings_defaults import ORDER_MENU_DEFAULT

KEY = "order_menu"                  # 在 threshold_settings.json 裡的名稱
MOST = 20
_CODE = re.compile(r"[0-9]{4,8}")   # 稽核帳本也只收 8 位以內的數字
_NAME_LONG = 40
_FOCUS_BACK = 0.6                   # 選單關掉後，等游標回到原來那一格的秒數
_SETTLE = 0.15                      # 按完 Enter，給 HIS 跳出訊息的時間
_CHANGED = "病歷的內容和按 F4 時不一樣，可能換了病人，所以停下來。"


class Order(NamedTuple):
    name: str
    code: str


# ── 清單 ───────────────────────────────────────────────────────────
def problem(rows: Sequence[Order]) -> str:
    """設定頁存檔前檢查；沒問題回空字串。"""
    if not rows:
        return "至少要有一項醫令。"
    if len(rows) > MOST:
        return f"最多 {MOST} 項。"
    seen: dict[str, int] = {}
    for n, row in enumerate(rows, 1):
        if not row.name:
            return f"第 {n} 項沒有填名稱。"
        if len(row.name) > _NAME_LONG:
            return f"第 {n} 項的名稱太長，最多 {_NAME_LONG} 個字。"
        if not _CODE.fullmatch(row.code):
            return f"第 {n} 項「{row.name}」的代碼要填 4 到 8 位數字。"
        if row.code in seen:
            return f"第 {seen[row.code]} 項和第 {n} 項的代碼一樣（{row.code}）。"
        seen[row.code] = n
    return ""


def load(settings: dict) -> list[Order]:
    """設定檔裡的清單。看不懂時整份用預設的，不拿一半的清單給醫師選。"""
    saved = settings.get(KEY)
    if isinstance(saved, list) and all(isinstance(one, dict) for one in saved):
        rows = [Order(str(one.get("name", "")).strip(), str(one.get("code", "")).strip()) for one in saved]
        if not problem(rows):
            return rows
    return [Order(one["name"], one["code"]) for one in ORDER_MENU_DEFAULT]


def dump(rows: Sequence[Order]) -> list[dict[str, str]]:
    return [{"name": row.name, "code": row.code} for row in rows]


# ── 輸入 ───────────────────────────────────────────────────────────
class Page(NamedTuple):
    """按下 F4 時的畫面，只用來比對內容有沒有變；是哪一位病人由醫師自己看（使用者 2026-12-24）。內容不寫進任何紀錄。"""
    main: int
    focus: int
    notes: tuple[tuple[Control, str], ...]


def look() -> Page:
    main = _find_hospital_main_window()
    if not main:
        raise Stopped("找不到西醫門診醫師作業的視窗。請先開啟醫院系統並選好病人。")
    focus = get_thread_focus(main)
    box = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(main, ctypes.byref(box))
    memos = [c for c in controls_of(main) if ("memo" in c.kind or "rich" in c.kind) and c.right - c.left >= (box.right - box.left) * 0.45]
    if not memos:                       # 沒有東西可以比對，就看不出選的時候病歷有沒有換
        raise Stopped("讀不到病史、徵候和處置欄，所以沒有打開選單。請確認畫面停在「基本」頁，再按一次 F4。")
    return Page(main, focus, tuple((c, text_of(c)) for c in memos))


def _same_page(page: Page, notes: bool = True) -> None:
    """`notes`：也比對病歷三欄。開始輸入之後不比，HIS 收到醫令可能會自己改處置欄。"""
    check_stop()
    if _find_hospital_main_window() != page.main or notes and any(text_of(memo) != before for memo, before in page.notes):
        raise Stopped(_CHANGED)


def _wait_for_answer(main: int) -> None:
    """HIS 跳出訊息（主視窗會被鎖住）：等醫師回答。按 F12 會中止。"""
    _sleep_interruptible(_SETTLE)
    if ctypes.windll.user32.IsWindowEnabled(main):
        return
    with _hotkey_awaiting_user_scope():
        while not ctypes.windll.user32.IsWindowEnabled(main):
            if not ctypes.windll.user32.IsWindow(main):     # 視窗已經關掉，等不到回答
                raise Stopped("醫院系統的視窗關掉了，所以停下來。")
            _sleep_interruptible(0.05)


def _focus_is_back(page: Page) -> bool:
    """選單關掉後游標有沒有回到原來那一格。還在路上就開始，會把剛回來的那一格誤認成代碼輸入欄。"""
    deadline = time.monotonic() + _FOCUS_BACK
    while get_thread_focus(page.main) != page.focus:
        if time.monotonic() > deadline:
            return False
        _sleep_interruptible(0.02)
    return page.focus != 0


def enter(page: Page, orders: Sequence[Order], done: list[Order]) -> None:
    """照順序輸入；送出去的加進 `done`。停下來時丟 `Stopped`。"""
    _same_page(page)
    ensure_hospital_foreground(page.main)
    known = _focus_is_back(page)
    cells: list[CodeCell] = []
    for order in orders:
        if done:
            _wait_for_answer(page.main)
            _same_page(page, notes=False)
        if not _script_code_input_adaptive(order.code, label="F4", warn_on_silent_failure=False, trust_focus=known, cells=cells,
                                           main_hwnd=page.main):
            raise Stopped(f"「{order.name}」（{order.code}）沒有輸入：等不到代碼輸入欄。請看一下輸入欄有沒有打到一半的代碼，再手動輸入。")
        done.append(order)
