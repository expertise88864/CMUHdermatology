# -*- coding: utf-8 -*-
"""把資料送進 HIS：找主視窗、打醫令代碼、改療程與身份欄。F1–F4、F11 共用。

三個原則，改這裡的程式時不可以放鬆：
  * **不確定就不寫**：找不到焦點、讀不到原值、原值不像療程，一律停下來請醫師手動；
  * **字沒送完整就不按 Enter**，免得送出半截醫令；
  * 直接對視窗送訊息，不靠座標。只有 `_replace_edit_text` 會真的點滑鼠和打字，
    點之前確認欄位沒有被別的視窗蓋住，打字前確認焦點真的在那一欄。

[2026-12-22] 從主程式原樣搬出（使用者定案：主程式拆小），行為不變。
"""
from __future__ import annotations

import ctypes
import logging
import re
import time
from ctypes import wintypes
from typing import Callable, NamedTuple

from cmuh_common.action_ledger import (
    OUTCOME_FAILED as _LEDGER_FAILED,
    OUTCOME_MISMATCH as _LEDGER_MISMATCH,
    OUTCOME_OK as _LEDGER_OK,
    OUTCOME_SKIPPED as _LEDGER_SKIPPED,
    OUTCOME_SUBMITTED_UNVERIFIED as _LEDGER_SUBMITTED,
    SURFACE_HIS_FIELD as _LEDGER_HIS_FIELD,
    SURFACE_HIS_MENU as _LEDGER_HIS_MENU,
)
from cmuh_common.audit_events import (
    Code as _EvCode,
    Reason as _EvReason,
    Transition as _EvTransition,
)
from cmuh_common.his_audit import _his_menu_id, _record_his_action, _sample_his_write_contract
from cmuh_common.his_text import (
    _wm_gettext_timeout,
    _wm_gettext_timeout_ex,
    _wm_settext_timeout,
)
from cmuh_common.his_window import (
    get_class_name_of as _get_class_name_of,
    screen_point_in_window as _screen_point_in_window,
    send_yiling_menu_command as _send_yiling_menu_command,
    ensure_hospital_foreground as _ensure_hospital_foreground,
    find_window_by_class_title as _find_window_by_class_title,
    send_enter_to_window as _send_enter_to_window,
    send_chars_to_window as _send_chars_to_window,
    force_ime_english as _force_ime_english,
    get_thread_focus as _get_thread_focus,
    wait_field_focus as _wait_field_focus,
)
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.hotkey_state import (
    check_stop,
    _hotkey_awaiting_user_scope,
    _sleep_interruptible,
    SubsystemInterrupted,
    _mark_hotkey_action_time,
)
from cmuh_common.win32_safe import call_with_timeout, WIN_ENUM_TIMEOUT_SEC

# =============================================================================
# 解析度無關熱鍵 (adaptive) — 不依賴座標，直接 Win32 SendMessage 觸發選單
# =============================================================================
# 設計：主程式 (TFopdmain) 在任何解析度／DPI 下，「醫令」選單第三段的 menu
# command ID 是連續 ID。透過 SendMessage(WM_COMMAND, 代碼輸入 id) 就能觸發代碼輸入，焦點
# 自動跳到醫令代碼欄；之後用 pyautogui 模擬鍵盤打代碼 + Enter。
# [2026-06-29] HIS 改版 V.1150629.01 → 整批選單 id +1 位移(user 跑 test_yiling_menu_id.py 實測:
#   代碼輸入 218→219、同意書 668→669)。同段的 類別字首/代碼字首/名稱輸入(目前未被使用)一併 +1。
#
# 設計演化 (僅歷史說明 — 舊 script 已 2026-05-19 移除)：
#   舊版 = pyautogui.click(x, y) 點選單 + 點代碼輸入 — 三個解析度三份 code
#   adaptive = Win32 SendMessage — 一份 code 跨所有解析度
#
# 需要本程式以 admin 執行（UIPI 限制：非 admin 無法對 admin TFopdmain 送
# WM_COMMAND）。主程式本來就 admin，所以 OK。

_HOSPITAL_WIN_CLASS = "TFopdmain"
_HOSPITAL_WIN_TITLE_KW = "西醫門診醫師作業"


def _find_hospital_main_window() -> int:
    """找主程式視窗 (class=TFopdmain, title 含「西醫門診醫師作業」)。
    回傳 hwnd；找不到回 0。

    [W2 2026-07-03] callback 內用 raw GetWindowTextW(送 WM_GETTEXT),HIS GUI 執行緒
    凍結時會【無限期阻塞】。此函式是每支熱鍵最先呼叫的入口 → 一卡整個熱鍵子系統死。
    故整個列舉丟到 daemon thread + 逾時,逾時回 0(當作沒找到),讓熱鍵乾淨中止而非卡死。"""
    def _enum() -> int:
        found = [0]

        EnumWindowsProc = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @EnumWindowsProc
        def cb(hwnd, lparam):
            try:
                if not ctypes.windll.user32.IsWindowVisible(hwnd):
                    return True
                cls_buf = ctypes.create_unicode_buffer(64)
                ctypes.windll.user32.GetClassNameW(hwnd, cls_buf, 64)
                if cls_buf.value != _HOSPITAL_WIN_CLASS:
                    return True
                n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if n > 0:
                    t_buf = ctypes.create_unicode_buffer(n + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, t_buf, n + 1)
                    if _HOSPITAL_WIN_TITLE_KW in t_buf.value:
                        found[0] = hwnd
                        # [金絲雀] 採樣 HIS 寫入契約(版本)並裁決,供危險寫入 gate 讀
                        _sample_his_write_contract(t_buf.value)
                        return False  # 停止枚舉
            except Exception:
                pass
            return True

        ctypes.windll.user32.EnumWindows(cb, 0)
        return found[0]

    # [金絲雀] cb 內呼叫 _sample_his_write_contract 只做「開機/找視窗時 DRIFT 一次性警告
    # log」,【不存任何全域】。安全關鍵路徑(寫入 gate、重新校正)與設定頁顯示都自足即時採樣
    # (用自己拿到的 hwnd 取 title 現算,見 _his_write_verdict_for),故無跨緒覆寫/清空競態。
    return call_with_timeout(_enum, WIN_ENUM_TIMEOUT_SEC, default=0,
                             name="find_hospital_main_window")


def _wait_for_code_input_focus(target_hwnd: int, *,
                               previous_focus: int = 0,
                               timeout: float = 0.6,
                               poll: float = 0.03) -> int:
    """等代碼輸入 menu 讓焦點移到可輸入控件，避免固定 sleep 抓到舊焦點。

    [M2 2026-07-09 + codex] previous_focus 讀不到(=0)時【不可】只憑「有 edit 就通過」——若選單命令
    沒生效(如 HIS 改版 menu id 漂移),焦點可能仍停在醫師的病歷 TMemo/TRichEdit,或病人其他一般
    TEdit 欄位 → 代碼(51019 等)會被打進錯的欄位。改嚴格:previous_focus 未知時必須【正面辨識】
    為格線內嵌代碼輸入器(class 含 inplace / grid),不接受一般 edit/memo/rich;寧可 return 0
    (caller 放棄自動化,交人工)也不把代碼 key 到不確定的欄位。有 previous_focus 時維持原本行為。"""
    end_t = time.time() + timeout
    # 代碼輸入欄是 Delphi 格線的內嵌編輯器(TInplaceEdit / TStringGrid…),用這個正面辨識。
    _GRID_CODE_EDITOR = ("inplace", "grid")
    while time.time() < end_t:
        focus = _get_thread_focus(target_hwnd)
        if focus and focus != target_hwnd:
            cls = _get_class_name_of(focus).lower()
            if previous_focus:
                # 有前焦點:input-like 且焦點確實已從舊焦點移開(維持原本行為)。
                # [2026-07-26 審查 ★病歷污染★] memo / rich 一律拒絕。
                # 本函式存在的理由就是「選單命令沒生效時,焦點可能仍停在醫師的病歷
                # TMemo/TRichEdit」;焦點從甲 memo 移到乙 memo 一樣通過
                # `focus != previous_focus` → 接著就是 WM_CHAR 打入 51019 等代碼 + Enter,
                # 直接寫進病歷內文。事後 log 只留證據,擋不住污染。
                # 這是【窄的否定規則】,不需要假設合法輸入器一定含 inplace/grid ——
                # 其餘 edit/grid 的相容行為完全不動,所以不會因為猜錯而誤擋 F1-F5;
                # 而嚴格分支(前焦點未知)本來就拒絕 memo/rich,兩邊假設終於一致。
                # ★不可用白名單擋★ "TRichEdit"/"TDBRichEdit" 的 class 名裡就含 "edit",
                # 只把 memo/rich 從白名單拿掉【擋不住】它們(測試抓到過)。必須明確排除。
                is_memo_like = any(s in cls for s in ("memo", "rich"))
                is_input_like = (not is_memo_like
                                 and any(s in cls for s in ("edit", "grid")))
                if is_memo_like and focus != previous_focus:
                    logging.warning(
                        "[代碼輸入] 焦點跑到 class=%r(病歷內文類控件)→ 不輸入代碼,"
                        "交人工。多半是代碼輸入選單命令沒生效(HIS 改版 menu id 漂移?)", cls)
                if is_input_like and focus != previous_focus:
                    if not any(s in cls for s in _GRID_CODE_EDITOR):
                        # 收下了,但不是正面辨識出的格線內嵌編輯器 → 留證據。
                        # 要把這分支也收成「正面辨識」需要實機日誌佐證合法 class 長怎樣,
                        # 沒有證據就收緊等於拿假設去擋 F1-F5,誤擋的代價是診間停擺。
                        logging.warning(
                            "[代碼輸入] 焦點控件 class=%r 不是格線內嵌代碼編輯器,"
                            "僅因「input-like 且焦點已移動」而接受。若代碼曾被打錯欄位,"
                            "請把這行提供給開發者(用於收緊此判斷)。", cls)
                    return focus
            else:
                # 前焦點未知:嚴格 —— 只收正面辨識為格線內嵌代碼輸入器者,其餘(一般 edit/memo/
                # rich/病人其他欄位)一律不收,回 0 交人工,避免把代碼 key 錯地方。
                if any(s in cls for s in _GRID_CODE_EDITOR):
                    return focus
        _sleep_interruptible(poll)
    return 0


class CodeCell(NamedTuple):
    """打過代碼的那一格：種類、左邊界和寬度（同一欄的每一列都一樣）。"""
    kind: str
    left: int
    wide: int


def _code_cell(hwnd: int) -> CodeCell:
    box = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(box))
    return CodeCell(_get_class_name_of(hwnd).lower(), box.left, box.right - box.left)


def _wait_for_next_code_cell(target_hwnd: int, before: CodeCell, timeout: float = 1.5, poll: float = 0.03) -> int:
    """接著打下一個代碼時，等游標到同一欄的空格。

    Delphi 的格線整張共用一個輸入框，視窗代號不會變，不能像第一個那樣看「焦點有沒有移開」；
    改看位置和內容：和上一個代碼同一欄，而且是空的。等不到回 0。"""
    deadline = time.monotonic() + timeout
    cell, long = None, -1
    while time.monotonic() < deadline:
        focus = _get_thread_focus(target_hwnd)
        if focus and focus != target_hwnd:
            cell = _code_cell(focus)
            if cell.kind == before.kind and abs(cell.left - before.left) <= 3 and abs(cell.wide - before.wide) <= 3:
                text, ok = _wm_gettext_timeout_ex(focus)
                if ok and not text.strip():
                    return focus
                long = len(text) if ok else -1
        _sleep_interruptible(poll)
    logging.warning("[代碼輸入] 等不到同一欄的空格：上一個 %s，現在 %s，內容長度 %d", before, cell, long)      # 不記內容
    return 0


def _script_code_input_adaptive(code: str, label: str = "",
                                  set_療程=None,
                                  warn_on_silent_failure: bool = True,
                                  trust_focus: bool = True,
                                  cells: list[CodeCell] | None = None,
                                  main_hwnd: int = 0) -> bool:
    """共通流程：找視窗 → SendMessage 觸發代碼輸入 → 等焦點 → 打代碼 → Enter。
    可選 set_療程：完成代碼輸入後動態找頂部「療程」欄並改成該值。

    code="" 時跳過 typewrite + Enter（只開啟代碼輸入 dialog，由使用者手動
    輸入代碼+Enter）。

    warn_on_silent_failure：「什麼都沒發生」時要不要在這裡跳警告視窗。
    [2026-07-26 外審] F1/F2/F3 的呼叫端已有 `_show_light_code_incomplete_warning`,
    那則訊息更重要(會說明 UVB 劑量已經被改、處於半套狀態、該怎麼收拾)。這裡再跳一個
    通用視窗只會擋在前面、延後真正該看的訊息,程式若在第一個視窗開著時結束更會讓它
    完全不出現。故 F1-F3 傳 False;F4 選單會自己說明哪幾個沒打,也傳 False。

    trust_focus=False：焦點剛被別的視窗搶走、還沒確定回到原位,只收正面辨識出的格線輸入器。
    cells：連續打好幾個代碼時傳同一個 list；第一個打在哪一欄會記在裡面,之後的只能打在同一欄的空格。

    main_hwnd：只能打進這個主視窗（F4 比對過病歷的那一個）；現在找到的不是它就什麼都不送。

    set_療程=None 表示不改 療程（F4 用）。
    set_療程=1/2/3 用於 F1/F2/F3 照光不同療程次數。

    回傳 True 表示代碼輸入與可選療程修改皆確認完成；False 表示任一步驟失敗。"""
    hwnd = _find_hospital_main_window()
    if not hwnd:
        logging.warning("[%s adaptive] 找不到主程式視窗 (class=%s, title 含 %s)",
                        label or "code-input", _HOSPITAL_WIN_CLASS,
                        _HOSPITAL_WIN_TITLE_KW)
        return False
    if main_hwnd and hwnd != main_hwnd:
        logging.warning("[%s adaptive] 主視窗和比對過的不是同一個，沒有送出", label or "code-input")
        return False
    workflow_ok = True
    _ensure_hospital_foreground(hwnd)
    time.sleep(0.03)
    # 雖然我們用 WM_CHAR 不經 IME，但 _force_ime_english 留著保險（萬一某
    # 控制項對 IME 狀態敏感）
    _force_ime_english(hwnd)
    previous_focus = _get_thread_focus(hwnd) if trust_focus else 0
    menu_id = _his_menu_id("MENU_ID_代碼輸入", hwnd)
    if not menu_id or not _send_yiling_menu_command(hwnd, menu_id):    # 0 = 版本讀不到、不敢送
        logging.warning("[%s] 代碼輸入 menu command 送出失敗", label)
        # [2026-07-26 審查] 同上:連選單命令都送不出去時,醫師更需要知道「什麼都沒發生」。
        if warn_on_silent_failure:
            _show_uvb_warning(
                hwnd, f"{label or '代碼輸入'} 未送出",
                f"無法開啟「醫令→代碼輸入」(選單命令送出失敗)。\n"
                f"請醫師手動操作{('並輸入 ' + str(code)) if code else ''}。")
        _mark_hotkey_action_time()
        return False
    # 等焦點移到醫令代碼欄；快時立即通過，慢時最多等 0.6 秒。
    focused = (_wait_for_next_code_cell(hwnd, cells[0]) if cells
               else _wait_for_code_input_focus(hwnd, previous_focus=previous_focus))
    if focused and cells is not None and not cells:
        cells.append(_code_cell(focused))
    _force_ime_english(hwnd)
    check_stop()
    # code 非空才打字 + Enter
    if code:
        # 代碼輸入觸發後，焦點應在 grid 內的 inplace edit。
        if focused:
            logging.info("[%s] 焦點 hwnd=%s (cls=%s)，用 WM_CHAR 送 %r",
                          label, focused, _get_class_name_of(focused), code)
            chars_ok = _send_chars_to_window(focused, code)
            time.sleep(0.05)
            check_stop()
            # [codex P1] 字元沒送完整就【絕不可按 Enter】—— Enter 會把欄位裡的半截代碼
            # (如 51019 只送到 510)真的提交進 HIS。字元不完整 → 跳過 Enter,交醫師手動
            # 清掉殘碼(下方警告路徑);這比「送出錯的醫令」安全得多。
            enter_ok = _send_enter_to_window(focused) if chars_ok else False
            if not (chars_ok and enter_ok):
                logging.warning("[%s] 代碼輸入訊息送出不完整 chars=%s enter=%s%s",
                                label, chars_ok, enter_ok,
                                "(字元不完整,已跳過 Enter 避免送出半截醫令,"
                                "請手動清掉輸入欄殘碼)" if not chars_ok else "")
                workflow_ok = False
            # [稽核 2026-07-17] 醫令代碼是後果最高的寫入,且【無回讀】(只確認訊息送出,
            # 不確認代碼真的落進欄位)。改版不擋之後,至少要留下「幾點、哪支熱鍵、送了什麼
            # 代碼、當時 HIS 版本/金絲雀裁決」的紀錄,事後查得出寫錯了什麼。
            # [GPT-5.6 第三輪] 無回讀 → 最多只能記 submitted_unverified,不可記 ok:
            # 「PostMessage 被 Windows 接受」≠「HIS 真的處理了醫令」,記 ok 會讓帳本
            # 產生錯誤安全感。
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label or '代碼輸入'} 醫令代碼", main_hwnd=hwnd,
                target=f"menu:{menu_id}", value=_EvCode("醫令代碼", code),
                outcome=_LEDGER_SUBMITTED if (chars_ok and enter_ok)
                        else _LEDGER_FAILED,
                detail=_EvReason("no_readback") if (chars_ok and enter_ok)
                       else _EvReason("send_failed", chars_ok=bool(chars_ok),
                                      enter_ok=bool(enter_ok)))
        else:
            logging.warning("[%s] 等不到可信的代碼輸入焦點，停止送出 %r",
                            label, code)
            workflow_ok = False
            # 焦點沒落在代碼輸入欄 → 沒有真的送出(選單 id 位移時就是走這條)
            # [外審] 稽核【必須排在阻塞對話框之前】:_show_uvb_warning 是同步 MessageBoxW,
            # 排在它後面會讓紀錄時間變成「醫師關掉視窗的時間」;而且對話框開著時若程式被
            # 關閉/強制重啟,這筆紀錄根本不會產生 —— 帳本契約是「動作發生的當下」。
            _record_his_action(
                _LEDGER_HIS_MENU, f"{label or '代碼輸入'} 醫令代碼", main_hwnd=hwnd,
                target=f"menu:{menu_id}", value=_EvCode("醫令代碼", code),
                outcome=_LEDGER_SKIPPED, detail=_EvReason("no_focus"))
            # [2026-07-26 審查] 醫師按了 F1-F5 卻【完全沒有東西發生】——舊版只寫 log,
            # 醫師會以為醫令已下(這條路徑正是 HIS 改版把選單 id 位移時會走到的)。
            # 熱鍵的價值就在「按了就會下」,靜默失敗比跳一個窗糟糕得多。
            if warn_on_silent_failure:
                _show_uvb_warning(
                    hwnd, f"{label or '代碼輸入'} 未送出",
                    f"代碼 {code} 沒有送出 —— 等不到代碼輸入欄位取得焦點。\n"
                    f"常見原因是醫院系統改版讓「醫令→代碼輸入」選單位置改變。\n\n"
                    f"請醫師手動輸入 {code},並把這個訊息告知開發者。")
    if code and not workflow_ok:
        logging.warning("[%s] 代碼輸入未完成，跳過療程欄位修改", label)
        _mark_hotkey_action_time()
        return False
    # 可選：改 療程 欄位 — 用 WM_SETTEXT 直接設值（繞 IME、不動滑鼠）
    if set_療程 is not None:
        time.sleep(0.08)  # 從 0.15s 降到 0.08s
        check_stop()
        if not _set_療程_only(hwnd, set_療程, label=label):
            workflow_ok = False
    _mark_hotkey_action_time()
    return workflow_ok


def _set_療程_only(main_hwnd: int, value, label: str = "") -> bool:
    """只設頂部「療程」欄=value(WM_SETTEXT→失敗 fallback click→寫回後 read-verify),
    不經代碼輸入。供 F1/F2/F3 的 set_療程,以及 F1 純 Excimer(填療程但不 key 51019)
    共用 —— 單一實作避免分歧。任一步失敗或驗證不符回 False。"""
    liaocheng_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not liaocheng_hwnd:
        logging.warning("[%s] 找不到 療程 欄位（請手動填）", label)
        return False
    # [UD-05 audit 2026-07-12] 寫入前正向把關(比照 _set_身份_自費):療程欄合法原值=空白或個位
    # 數字(1/2/3)。定位到的欄原值若「非空且非個位數」→ 疑似版面漂移抓錯窄欄 → 不寫,交醫師手動,
    # 避免把 1/2/3 寫進別欄(且身份欄以療程為錨、連帶錯)。
    # [2026-07-26 審查] 舊版把「讀不到」與「欄位是空的」都當成空字串放行 —— 但
    # _wm_gettext_timeout 對【逾時/視窗凍住】也回 ""。HIS 卡住時等於整個原值把關被繞過:
    # 抓錯欄位也照寫。改用帶狀態的讀取,讀取本身失敗就不寫(這道把關存在的理由就是
    # 「不確定就不要寫」,而讀不到正是最不確定的情況)。
    try:
        _療程_raw, _read_ok = _wm_gettext_timeout_ex(liaocheng_hwnd)
        _療程_before = (_療程_raw or "").strip()
    except Exception:
        _療程_before, _read_ok = "", False
    if not _read_ok:
        logging.warning("[%s] 療程欄原值讀取失敗(逾時/視窗無回應)→ 不寫,交醫師手動", label)
        _show_uvb_warning(main_hwnd, "療程未自動設定",
                          f"讀不到療程欄目前的內容(醫院程式無回應),\n"
                          f"為避免寫錯欄位,療程沒有自動設定。\n"
                          f"請醫師手動把療程改成 {value}。")
        return False
    if _療程_before and not re.fullmatch(r"\d", _療程_before):
        # 抓錯欄位時原值可能是姓名/病歷號 → log 只記長度
        logging.warning("[%s] 療程欄原值長度=%d 不像療程(非空且非個位數)→ 疑似定位錯欄,不寫",
                        label, len(_療程_before))
        _show_uvb_warning(main_hwnd, "療程未自動設定",
                          f"自動定位到的療程欄內容看起來不對(原值:{_療程_before!r})。\n"
                          f"請醫師手動把療程改成 {value}。")
        # [codex P1] 【不可】把 _療程_before 原文寫進帳本:這條分支正是「疑似抓錯欄位」時
        # 觸發的,那個欄位的內容可能是姓名/病歷號/卡號等識別資料。只記固定原因 + 長度。
        _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 療程", main_hwnd=main_hwnd,
                           target="field:療程", value=_EvCode("療程", value),
                           outcome=_LEDGER_SKIPPED,
                           detail=_EvReason("field_value_unexpected",
                                            before_len=len(_療程_before)))
        return False
    ok = True
    try:
        ret = _wm_settext_timeout(liaocheng_hwnd, str(value))
        logging.info("[%s] 療程欄位 (hwnd=%s) WM_SETTEXT='%s'",
                     label, liaocheng_hwnd, value)
        if not ret:
            logging.warning("[%s] WM_SETTEXT 療程 回傳失敗，fallback click", label)
            if not _replace_edit_text(liaocheng_hwnd, str(value), main_hwnd=main_hwnd):
                ok = False
    except SubsystemInterrupted:
        # [外審 2026-12-04 第 2 輪] F12 中斷不是「WM_SETTEXT 失敗」:不可再補點一次欄位。
        raise
    except Exception:
        logging.warning("[%s] WM_SETTEXT 療程 失敗，fallback click", label,
                        exc_info=True)
        if not _replace_edit_text(liaocheng_hwnd, str(value), main_hwnd=main_hwnd):
            ok = False
    actual_療程 = None
    try:
        actual_療程 = _read_tmemo_text(liaocheng_hwnd).strip()
        if actual_療程 != str(value):
            logging.warning("[%s] 療程欄位驗證失敗，預期=%s 實際長度=%d",
                            label, value, len(actual_療程))
            ok = False
    except Exception:
        logging.debug("[%s] 療程欄位驗證例外", label, exc_info=True)
    # [稽核 2026-07-17] 記錄「寫了什麼 + 回讀對不對」。回讀不符(mismatch)正是改版寫錯欄
    # 位時最關鍵的事後線索。
    # [codex P1] 回讀原文同樣可能是誤抓到的識別資料 → 只記長度,不記內容。
    _record_his_action(
        _LEDGER_HIS_FIELD, f"{label or 'F'} 療程", main_hwnd=main_hwnd,
        target="field:療程", value=_EvCode("療程", value),
        outcome=_LEDGER_OK if ok else _LEDGER_MISMATCH,
        detail="" if ok else
               _EvReason("readback_mismatch",
                         readback_len=len(actual_療程 or "")))
    return ok


def _read_tmemo_text(hwnd: int) -> str:
    """讀 TMemo 全文。[stability] 走帶逾時的 WM_GETTEXT(SMTO_ABORTIFHUNG)，避免
    被凍住的醫院 app 同步阻塞 hotkey 工作緒（原裸 SendMessageW 會無限期卡住）。"""
    return _wm_gettext_timeout(hwnd)


def _write_tmemo_text(hwnd: int, new_text: str) -> bool:
    """寫 TMemo 全文。[stability] 走帶逾時的 WM_SETTEXT(SMTO_ABORTIFHUNG)，避免
    被凍住的醫院 app 同步阻塞 hotkey 工作緒。"""
    return bool(_wm_settext_timeout(hwnd, new_text))


def _show_uvb_warning(main_hwnd: int, title: str, msg: str) -> None:
    """[v20.5 2026-05-26] 統一的 UVB 警告 MessageBox — 三管齊下強制曝光:
      1. owner = 醫院程式 main_hwnd → modal 到醫院程式之上
      2. flags: MB_ICONWARNING + MB_TOPMOST + MB_SETFOREGROUND
      3. winsound beep + FlashWindowEx 醫院視窗 5 次
    """
    try:
        import winsound
        winsound.MessageBeep(0x30)  # MB_ICONWARNING beep
    except Exception:
        pass
    if main_hwnd:
        try:
            class FLASHWINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", ctypes.c_uint),
                    ("hwnd", wintypes.HWND),
                    ("dwFlags", ctypes.c_uint),
                    ("uCount", ctypes.c_uint),
                    ("dwTimeout", ctypes.c_uint),
                ]
            fi = FLASHWINFO(
                cbSize=ctypes.sizeof(FLASHWINFO),
                hwnd=main_hwnd,
                dwFlags=0x03,  # FLASHW_ALL (caption + taskbar)
                uCount=5,
                dwTimeout=0,
            )
            ctypes.windll.user32.FlashWindowEx(ctypes.byref(fi))
        except Exception:
            logging.debug("FlashWindowEx 例外", exc_info=True)
    try:
        # MB_ICONWARNING(0x30) | MB_TOPMOST(0x40000) | MB_SETFOREGROUND(0x10000)
        flags = 0x30 | 0x40000 | 0x10000
        # HIS may have closed between the failed write/read and this warning.
        # An invalid owner makes MessageBoxW fail without displaying the alert.
        owner = (main_hwnd if main_hwnd and ctypes.windll.user32.IsWindow(main_hwnd)
                 else 0)
        # [UD-13 2026-07-12] 阻塞對話框期間標記「等待使用者」,watchdog 不誤報 keep_stuck
        # (比照 _photo_confirm_yesno)。
        with _hotkey_awaiting_user_scope():
            shown = ctypes.windll.user32.MessageBoxW(owner, msg, title, flags)
            if not shown and owner:
                shown = ctypes.windll.user32.MessageBoxW(0, msg, title, flags)
            if not shown:
                logging.warning("UVB warning dialog could not be shown: %s", title)
    except Exception:
        logging.debug("MessageBox 例外", exc_info=True)


def _find_療程_edit_hwnd(main_hwnd: int) -> int:
    """動態找頂部 header「療程」輸入欄的 hwnd。

    策略 (2026-05-19 修)：用 width 過濾。療程跟類別在所有解析度上都是
    窄數字欄位 (width 35-50)，比其他長文字欄位 (width 60+) 明顯小。
    依 left 排序後第一個窄欄位 = 療程，第二個 = 類別。

    probe 觀察：
      1280x1024: 7 個 TEditExt，療程=(554,104,40)、類別=(666,104,38)
      1920x1080: 19 個 TEditExt (多了 ICD 等欄位)，療程=(557,?,40)、
                  類別=(669,?,38) — 寬度依舊 40/38

    舊版用「第 5 個」算法在 1280x1024 work，但 1920x1080 上多了 5 個欄位
    所以 idx=4 變成錯的欄位 (log 2026-05-19 08:53 證實)。"""
    main_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0

    edits = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            if cls_buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            rel_y = r.top - main_r.top
            # 頂部 row：相對 y 80-135
            if 80 <= rel_y <= 135:
                edits.append((child, r.left, r.top, r.right - r.left))
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    # 去重
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    uniq.sort(key=lambda e: e[1])  # by left
    logging.info("頂部 row TEditExt 從左至右 (%d 個): %s",
                  len(uniq), [(e[0], e[1] - main_r.left, e[3]) for e in uniq])

    # 找 width 在 35-50 之間的（療程跟類別都在這範圍）
    narrow = [e for e in uniq if 35 <= e[3] <= 50]
    logging.info("窄欄位 (w 35-50): %d 個 → %s", len(narrow),
                  [(e[0], e[1] - main_r.left, e[3]) for e in narrow])
    if not narrow:
        logging.warning("頂部 row 找不到窄欄位 (療程)，回 0")
        return 0
    # [2026-07-26 審查 ★寫錯欄位★] 原本直接取 narrow[0] —— 沒有任何結構驗證。
    # 上面的 rel_y 80-135 是【寬頻帶】,在非最大化視窗可能同時框到「療程排」與
    # 「診斷排」(_find_身份_edit_hwnd 的註解就記著這個定位脆弱點)。兩排混在一起再
    # 依 left 排序,最左的窄欄位未必是療程 → 療程次數被寫進別的欄位,而且【寫回不回讀】。
    # 正面辨識:療程與類別是【同一排的兩個相鄰窄欄位】(probe 在 1280x1024 與 1920x1080
    # 都是這個結構)。先依 top 分排,取「該排至少有兩個窄欄位」的那一排;找不到或有多排
    # 都符合(無法區分)→ 回 0 交人工,不猜。
    rows: list = []          # [(top, [窄欄位…])]
    for e in sorted(narrow, key=lambda x: (x[2], x[1])):
        for row in rows:
            if abs(e[2] - row[0]) <= 8:
                row[1].append(e)
                break
        else:
            rows.append((e[2], [e]))
    candidate_rows = [row for row in rows if len(row[1]) >= 2]
    if len(candidate_rows) != 1:
        logging.warning(
            "療程定位放棄:窄欄位分成 %d 排、其中有兩個以上窄欄位的排有 %d 排"
            "(需要剛好 1 排 = 療程+類別)。各排:%s",
            len(rows), len(candidate_rows),
            [(row[0] - main_r.top, [(e[0], e[1] - main_r.left, e[3])
                                    for e in row[1]]) for row in rows])
        return 0
    row_fields = sorted(candidate_rows[0][1], key=lambda e: e[1])
    # 左到右第一個窄欄位 = 療程 (第二個 = 類別)
    療程_hwnd = row_fields[0][0]
    logging.info("療程 hwnd=%s (療程排 rel_y=%s 的第 1 個窄欄位,同排共 %d 個)",
                 療程_hwnd, candidate_rows[0][0] - main_r.top, len(row_fields))
    return 療程_hwnd


def _find_身份_edit_hwnd(main_hwnd: int) -> int:
    """動態找頂部 header「身份」輸入欄(原顯示 40/01 等代碼)的 hwnd。

    身份欄與療程在【同一排】(probe:皆 top≈110),身份是該排最左的 TEditExt。
    定位策略:先用已驗證、且有寬度過濾的 _find_療程_edit_hwnd 取得「療程」當錨點,
    再找與療程【同一 y(±8px)】的 TEditExt 取最左 = 身份。
    這樣可避開「診斷排」(top≈136,最左欄 left 與身份相同=81 會撞)—— 之前單用
    rel_y 80-135 的寬頻帶在非最大化視窗可能同時框到兩排、靠 z-order 決勝而誤抓
    (工作流審查抓到的定位脆弱點)。
    probe(2026-06-18 張廖年峰機):身份 rel_left≈84、w≈89;其右為(空白)、負擔(A12)、
    卡號、療程、類別、體重。"""
    療程_hwnd = _find_療程_edit_hwnd(main_hwnd)
    if not 療程_hwnd:
        logging.warning("[身份] 找不到療程錨點 → 無法定位身份欄,回 0")
        return 0
    main_r = wintypes.RECT()
    療程_r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(main_hwnd, ctypes.byref(main_r)):
        return 0
    if not ctypes.windll.user32.GetWindowRect(療程_hwnd, ctypes.byref(療程_r)):
        return 0
    療程_top = 療程_r.top

    edits = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @EnumWindowsProc
    def cb(child, lparam):
        try:
            cls_buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.user32.GetClassNameW(child, cls_buf, 64)
            if cls_buf.value != "TEditExt":
                return True
            r = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(child, ctypes.byref(r)):
                return True
            # 只收與療程【同一排】的欄位(±8px),排除診斷排等其他排
            if abs(r.top - 療程_top) <= 8:
                edits.append((child, r.left, r.top, r.right - r.left))
        except Exception:
            pass
        return True

    ctypes.windll.user32.EnumChildWindows(main_hwnd, cb, 0)
    seen = set()
    uniq = [e for e in edits if not (e[0] in seen or seen.add(e[0]))]
    if not uniq:
        logging.warning("[身份] 療程同排找不到 TEditExt,回 0")
        return 0
    uniq.sort(key=lambda e: e[1])  # by left
    logging.info("[身份] 療程同排(top≈%d) TEditExt 從左至右 (%d): %s",
                 療程_top - main_r.top, len(uniq),
                 [(e[0], e[1] - main_r.left, e[3]) for e in uniq])
    身份_hwnd, 身份_left, _t, 身份_w = uniq[0]  # 最左 = 身份
    logging.info("[身份] 身份 hwnd=%s rel_left=%d w=%d (療程同排最左)",
                 身份_hwnd, 身份_left - main_r.left, 身份_w)
    return 身份_hwnd


def _set_身份_自費(value: str = "01", label: str = "", *,
                prewrite_check: Callable[[], bool] | None = None) -> bool:
    """純自費 Excimer:把左上角「身份」欄(原本 40 等)改成 value(預設 01)。

    比照療程/卡號:WM_SETTEXT(逾時版)→ 失敗 fallback click → 寫回後 read-verify。
    身份屬計費敏感欄位,任何一步失敗或驗證不符都【警告醫師手動確認】而不靜默放過。
    依使用者拍板:不管原值(空白/40/其他)一律寫成 value。
    F2/F3 純 Excimer 傳入 prewrite_check，核對原 HIS 主視窗及處置目標後才能寫。"""
    # [UD-02 2026-07-10] 身份=01 是計費敏感寫入。放在 try 之前 check_stop(不會被下方 except 吞掉):
    # 醫師若在前一步(確認框等)按 F12,到此已被取消 → 不可再寫身份欄。
    check_stop()
    write_attempted = False
    main_hwnd = 0
    try:
        main_hwnd = _find_hospital_main_window()
        if not main_hwnd:
            logging.warning("[%s][身份] 找不到主視窗 → 無法設身份=%s", label, value)
            _show_uvb_warning(
                0, "身份未自動設定",
                f"找不到西醫門診主視窗,無法把身份改成 {value}。\n\n"
                f"請手動把左上角身份改成 {value} 再送出。")
            return False
        身份_hwnd = _find_身份_edit_hwnd(main_hwnd)
        if not 身份_hwnd:
            logging.warning("[%s][身份] 找不到身份欄 → 無法設 %s", label, value)
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                f"找不到左上角身份欄,無法自動改成 {value}。\n\n"
                f"請手動把身份改成 {value} 再送出。")
            return False
        before = (_read_tmemo_text(身份_hwnd) or "").strip()
        # 安全把關(正向辨識):身份別是「空白或 1-3 位純數字代碼」(40/01/10…)。
        # 若原值非空且不符這個樣式(例如抓到負擔 'A12'、卡號 'IC49'、姓名或其他長
        # 文字欄)→ 極可能定位錯欄位 → 不寫、警告。寫入前先正向確認這格「像身份欄」,
        # 補上「寫回後讀同一 hwnd 的驗證會自我參照、寫錯欄仍會 pass」的破口
        # (工作流審查抓到的中心風險)。
        if before and not re.fullmatch(r"\d{1,3}", before):
            logging.warning(
                "[%s][身份] 定位到的欄位原值長度=%d 不像身份代碼"
                " → 疑似定位錯欄位,不寫入", label, len(before))
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                f"自動定位到的身份欄內容看起來不對(原值:{before!r})。\n\n"
                f"為安全起見未自動修改,請手動把身份改成 {value} 再送出。")
            # [codex P1] 原值可能是誤抓到的識別資料 → 帳本只記長度,不記內容
            # (跳警告視窗給醫師看無妨,那是他自己的螢幕;落地成檔案才是外洩風險)。
            _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                               main_hwnd=main_hwnd, target="field:身份",
                               value=_EvCode("身份", value),
                               outcome=_LEDGER_SKIPPED,
                               detail=_EvReason("field_value_unexpected",
                                                before_len=len(before)))
            return False

        def target_still_safe(*, write_attempted: bool = False) -> bool:
            check_stop()
            if prewrite_check is None:
                return True
            try:
                if prewrite_check():
                    return True
            except SubsystemInterrupted:
                raise
            except Exception:
                logging.exception("[%s][身份] 寫前病人／目標核對例外", label)
            logging.warning("[%s][身份] 原 HIS 主視窗或 Excimer 處置目標無法確認 → 不寫身份", label)
            _show_uvb_warning(
                main_hwnd, "身份未自動設定",
                "無法確認目前仍是本次純 Excimer 的 HIS 主視窗與處置欄。\n"
                + ("身份 01 的寫入已嘗試，結果無法確認；"
                   if write_attempted else "身份 01 未自動設定；")
                + "劑量處置可能已有部分寫入。\n"
                "請醫師人工核對目前病人、處置與身份後補正，勿直接重按熱鍵。")
            _record_his_action(
                _LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                main_hwnd=main_hwnd, target="field:身份",
                value=_EvCode("身份", value),
                outcome=(_LEDGER_SUBMITTED if write_attempted else _LEDGER_SKIPPED),
                detail=_EvReason("patient_or_target_unverified"))
            return False

        if not target_still_safe():
            return False
        write_attempted = True
        ret = _wm_settext_timeout(身份_hwnd, value)
        if not ret:
            logging.warning("[%s][身份] WM_SETTEXT 回傳失敗 → fallback click", label)
            if not target_still_safe(write_attempted=True):
                return False
            _replace_edit_text(身份_hwnd, value, main_hwnd=main_hwnd)
        time.sleep(0.05)
        after = (_read_tmemo_text(身份_hwnd) or "").strip()
        if after != value:
            # 再試一次 fallback click(WM_SETTEXT 對某些 Delphi 自訂欄位無效)
            if not target_still_safe(write_attempted=True):
                return False
            _replace_edit_text(身份_hwnd, value, main_hwnd=main_hwnd)
            time.sleep(0.05)
            after = (_read_tmemo_text(身份_hwnd) or "").strip()
        if after == value:
            if not target_still_safe(write_attempted=True):
                return False
            logging.info("[%s][身份] 已設身份 %r→%r(自費 Excimer)",
                         label, before, value)
            _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                               main_hwnd=main_hwnd, target="field:身份",
                               value=_EvTransition(_EvCode("身份", before),
                                                   _EvCode("身份", value)),
                               outcome=_LEDGER_OK)
            return True
        logging.warning("[%s][身份] 設身份失敗 期望=%r 實際長度=%d → 警告醫師",
                        label, value, len(after))
        _show_uvb_warning(
            main_hwnd, "身份設定驗證失敗",
            f"自動把身份改成 {value} 後讀回驗證不符(實際:{after!r})。\n\n"
            f"請手動確認左上角身份是否為 {value} 再送出。")
        # [codex P1] 回讀原文可能是誤抓到的識別資料 → 只記長度,不記內容。
        _record_his_action(_LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                           main_hwnd=main_hwnd, target="field:身份",
                           value=_EvCode("身份", value),
                           outcome=_LEDGER_MISMATCH,
                           detail=_EvReason("readback_mismatch",
                                            readback_len=len(after or "")))
        return False
    except SubsystemInterrupted:
        if write_attempted:
            _record_his_action(
                _LEDGER_HIS_FIELD, f"{label or 'F'} 身份",
                main_hwnd=main_hwnd, target="field:身份",
                value=_EvCode("身份", value), outcome=_LEDGER_SUBMITTED,
                detail=_EvReason("f12_after_identity_write"))
            _show_uvb_warning(
                main_hwnd, "身份寫入中 F12 中止",
                "身份 01 的寫入要求可能已生效，但尚未確認結果。\n"
                "請醫師核對目前病人、處置與身份，勿直接重按熱鍵。")
        raise
    except Exception:
        # 例外路徑也要【警告醫師】—— caller(F1/F2/F3)已跳過 51019/療程,若這裡靜默
        # 失敗會變成「沒 key 51019 又沒設身份」且無提示(Codex 審查抓到的破口)。
        logging.exception("[%s][身份] 設身份例外 → 警告醫師手動確認", label)
        try:
            _show_uvb_warning(
                0, "身份未自動設定",
                f"自動設定身份時發生例外,可能未改成 {value}。\n\n"
                f"請手動確認左上角身份是否為 {value} 再送出。")
        except Exception:
            logging.debug("[%s][身份] 例外警告顯示也失敗", label, exc_info=True)
        return False


def _replace_edit_text(field_hwnd: int, new_text: str,
                       main_hwnd: int = 0) -> bool:
    """把 field_hwnd 那個 Edit 的內容換成 new_text。

    策略：click 該欄位中心 → 全選 (Ctrl+A) → typewrite 新值。比 SendMessage
    WM_SETTEXT 更可靠（後者可能不會觸發 Delphi onChange 事件，server 端
    submit 時拿到舊值）。

    位置是 runtime 從 GetWindowRect 抓的，跟解析度無關。"""
    try:
        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(field_hwnd, ctypes.byref(r)):
            return False
        cx = (r.left + r.right) // 2
        cy = (r.top + r.bottom) // 2

        # [M4 2026-07-09] 這是【螢幕座標實體點擊+typewrite】—— HIS 被別視窗(Chrome 等)蓋住時,
        # click 會落在覆蓋視窗上、把值(身份 01/療程)打進別的應用程式。動作前:(1)把 HIS 拉到前景;
        # (2)用 WindowFromPoint 驗點擊中心【確實屬於目標欄位】,被遮/不在最上層就中止不亂打,
        # 交由 caller(F1/F2/F3 設身份/療程)走既有的失敗警示路徑,由醫師手動確認。
        _ensure_hospital_foreground(main_hwnd or field_hwnd)
        time.sleep(0.05)   # 等前景切換 + 重繪
        if not _screen_point_in_window(field_hwnd, cx, cy):
            logging.warning(
                "_replace_edit_text: 目標欄位被遮住/不在最上層 → 中止,不把值打到別的視窗")
            return False

        # 暫存滑鼠位置 (操作完還原)
        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        saved_x, saved_y = pt.x, pt.y

        # 切英文 IME
        if main_hwnd:
            _force_ime_english(main_hwnd)
        else:
            _force_ime_english(field_hwnd)

        # Click 進欄位 → 全選 → 換值
        hotkey_modules.pyautogui.click(cx, cy)
        time.sleep(0.05)
        if main_hwnd:
            _force_ime_english(main_hwnd)
        # [外審 2026-12-04 P1] 點擊可能被別的置頂小窗接走(不搶焦點的小窗 → 焦點仍在 HIS 上一個
        # 欄位),或別的程式剛好跳到前景。緊接在送鍵之前確認【前景】鍵盤焦點真的在目標欄位,
        # 否則中止,交由 caller 走既有的失敗警示。
        if not _wait_field_focus(field_hwnd):
            logging.warning(
                "_replace_edit_text: 點擊後焦點不在目標欄位 → 中止,不把值打到別的欄位")
            try:
                ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
            except Exception:
                pass
            return False
        # [外審 2026-12-04 第 2 輪] 等焦點那段時間醫師可能按了 F12 → 送鍵前再看一次,
        # 中斷要往上丟(下面的 except SubsystemInterrupted),不能被當成一般失敗吞掉。
        try:
            check_stop()
        except SubsystemInterrupted:
            try:
                ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
            except Exception:
                pass
            raise
        hotkey_modules.pyautogui.hotkey("ctrl", "a")
        time.sleep(0.02)
        hotkey_modules.pyautogui.typewrite(new_text, interval=0.02)

        # 還原滑鼠
        try:
            ctypes.windll.user32.SetCursorPos(saved_x, saved_y)
        except Exception:
            pass
        return True
    except SubsystemInterrupted:
        raise
    except Exception:
        logging.error("_replace_edit_text 失敗", exc_info=True)
        return False


def _wait_for_window(class_name: str, title_kw: str = "",
                       timeout: float = 10.0,
                       exclude_hwnd: int = 0,
                       poll_sec: float = 0.03,
                       require_pid: int = 0,
                       exclude_hwnds: tuple = ()) -> int:
    """每 poll_sec 找一次，最多等 timeout 秒。回傳 hwnd 或 0。
    poll_sec 預設 30ms (比早期 100ms 快 — 對 F9/F10 警告 dialog 反應更即時)。
    [H1] require_pid 非 0 時只等【該 HIS 行程】的視窗(不會被別程式的同 class 對話框攔截)。
    [2026-07-26 審查] exclude_hwnds:呼叫前【已存在】的同 class 視窗。不排除的話,
    上一次流程留下沒關的視窗會讓本函式【立刻回傳那個舊視窗】,後續全部操作都打在
    舊視窗上(而且看起來完全正常)。"""
    end = time.time() + timeout
    while time.time() < end:
        hwnd = _find_window_by_class_title(class_name, title_kw, exclude_hwnd,
                                           require_pid=require_pid,
                                           exclude_hwnds=exclude_hwnds)
        if hwnd:
            return hwnd
        _sleep_interruptible(min(poll_sec, max(0.0, end - time.time())))
    return 0
