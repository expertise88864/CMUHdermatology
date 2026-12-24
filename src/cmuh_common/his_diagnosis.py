"""HIS 門診主畫面的病歷三欄與診斷欄：讀出來、把診斷碼打進去。

畫面由上到下：身份／負擔／療程那一排，診斷那一排（六組，每組左格 ICD-10、右格 ICD-9），
六個綠色名稱框，再來是病史、徵候、處置三個一樣寬的大欄位。

原則和 `his_input.py` 相同，**不確定就不寫**：
  * 欄位靠相對位置認，不寫死座標；數目、排列或原本的內容有一點不像，就停下來；
  * 每打一格之前重看一次病歷和病人橫幅，換了病人或內容變了就停；
  * 打完要讀回來，而且旁邊的 ICD-9 要自己帶出來，才算成功；沒帶出來就不再打下一格。

病歷文字只在記憶體裡比對，不寫進任何紀錄。
"""
from __future__ import annotations

import ctypes
import logging
import re
import time
from collections.abc import Sequence
from ctypes import wintypes
from datetime import date
from typing import NamedTuple

from cmuh_common.action_ledger import OUTCOME_FAILED, OUTCOME_OK, SURFACE_HIS_FIELD
from cmuh_common.audit_events import Code, Reason
from cmuh_common.his_audit import _record_his_action
from cmuh_common.his_input import _find_hospital_main_window, _replace_edit_text
from cmuh_common.his_text import _send_message_timeout_ex, _wm_gettext_timeout_ex
from cmuh_common.his_window import (
    ensure_hospital_foreground,
    focus_control,
    foreground_focus,
    get_class_name_of,
    send_chars_to_window,
    send_enter_to_window,
    wait_field_focus,
    window_is_ancestor,
)
from cmuh_common.hotkey_modules import hotkey_modules
from cmuh_common.hotkey_state import _sleep_interruptible, check_stop
from cmuh_common.patient_locator import parse_banner
from cmuh_common.win32_safe import WIN_ENUM_TIMEOUT_SEC, call_with_timeout

PAIRS = 6                       # HIS 最多幾個診斷
_ICD10 = re.compile(r"[A-Z]\d[0-9A-Z](?:\.?[0-9A-Z]{1,4})?", re.I)
_ICD9 = re.compile(r"(?:\d{3}|V\d{2}|E\d{3})(?:\.?\d{1,2})?", re.I)
_FILLED_WITHIN = 2.5            # 打完之後，等 HIS 帶出另一格的秒數
_SHOWN_WITHIN = 0.6             # 字送過去之後，等那一格顯示出來的秒數
_LEFT_WITHIN = 0.1              # ICD-9 出來之後，等 HIS 把游標移走的秒數
_LOOK = 0.01                    # 等的時候多久看一次；一好就往下做，不固定等
_BANNER_WITHIN = 0.3            # 找病人橫幅最多花幾秒
_BANNER_WAIT_MS = 120
_NUMBER = "號碼"
_LONG_NUMBER = re.compile(r"(?<!\d)\d{6,10}(?!\d)")
_EM_SETSEL = 0x00B1


_WHY = {
    "send_failed": "第 {} 個診斷欄點不進去，{} 沒有輸入。請確認沒有別的視窗擋住。",
    "readback_mismatch": "第 {} 個診斷欄打完 {} 之後，讀回來的內容不一樣，所以停下來。請看一下那一格。",
    "no_readback": "第 {} 個診斷輸入 {} 之後，醫院系統沒有帶出對應的 ICD-9，所以停下來。請看一下那一格。",
}


_CHANGED = "病歷或診斷欄的內容剛剛變了，可能換了病人，所以停下來。"


class Stopped(Exception):
    """不能繼續；內容是給醫師看的說明，不含病歷文字。"""


class Control(NamedTuple):
    hwnd: int
    kind: str                   # 視窗類別名稱，小寫
    left: int
    top: int
    right: int
    bottom: int

    @property
    def middle(self) -> tuple[int, int]:
        return (self.left + self.right) // 2, (self.top + self.bottom) // 2

    def holds(self, other: Control) -> bool:
        x, y = other.middle
        return self.left <= x <= self.right and self.top <= y <= self.bottom


class Pair(NamedTuple):
    icd10: Control
    icd9: Control


class Chart(NamedTuple):
    main: int
    memos: tuple[Control, ...]                      # 病史、徵候、處置
    texts: tuple[str, ...]
    pairs: tuple[Pair, ...]
    codes: tuple[tuple[str, str], ...]              # 每一組現在的 ICD-10、ICD-9
    banner: int = 0                                 # 寫著診間、診號的那一條；找不到是 0
    patient: tuple[tuple[str, str], ...] = ()       # 那一條的診間、診號、病歷號，只用來比對有沒有換病人


# ── 認欄位 ──────────────────────────────────────────────────────────
def find_memos(controls: Sequence[Control], window_width: int) -> tuple[Control, ...]:
    """三個左邊對齊、一樣寬、上下相鄰的大欄位；不是剛好這樣就回空的。"""
    wide = sorted((c for c in controls if ("memo" in c.kind or "rich" in c.kind) and c.right - c.left >= window_width * 0.45),
                  key=lambda c: c.top)
    groups = [three for three in zip(wide, wide[1:], wide[2:], strict=False)
              if all(abs(c.left - three[0].left) <= 6 and abs(c.right - three[0].right) <= 24 for c in three)
              and all(-4 <= below.top - above.bottom <= 24 for above, below in zip(three, three[1:], strict=False))]
    return groups[0] if len(groups) == 1 and len(wide) == 3 else ()


def find_pairs(controls: Sequence[Control], memos: Sequence[Control]) -> tuple[Pair, ...]:
    """病史上面、最靠近病史的那一排輸入格：剛好 12 格，兩兩一組，組與組之間隔著 R/O 的勾選框。"""
    fields = [c for c in controls if ("edit" in c.kind or "combo" in c.kind) and "memo" not in c.kind and "rich" not in c.kind
              and c.bottom <= memos[0].top and 8 <= c.bottom - c.top <= 48 and c.right > c.left]
    # 下拉格是一個大格包著（或蓋著）真正打字的小格，只留小的
    fields = [c for c in fields if not any(other.hwnd != c.hwnd and c.holds(other) and
                                           (other.right - other.left, other.hwnd) < (c.right - c.left, c.hwnd) for other in fields)]
    rows: list[list[Control]] = []
    for field in sorted(fields, key=lambda c: c.middle[1]):
        if rows and abs(field.middle[1] - rows[-1][0].middle[1]) <= 8:
            rows[-1].append(field)
        else:
            rows.append([field])
    full = [row for row in rows if len(row) == 2 * PAIRS]
    if len(full) != 1:
        return ()
    row = sorted(full[0], key=lambda c: c.left)
    pairs = tuple(Pair(row[n], row[n + 1]) for n in range(0, 2 * PAIRS, 2))
    inside = [pair.icd9.left - pair.icd10.right for pair in pairs]
    between = [after.icd10.left - before.icd9.right for before, after in zip(pairs, pairs[1:], strict=False)]
    return pairs if max(inside[1:]) < min(between) and min(inside) > -8 else ()


def _controls(main: int) -> list[Control]:
    """主視窗裡看得見的控制項。"""
    def collect() -> list[Control]:
        found: dict[int, Control] = {}

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(hwnd, _param):
            box = wintypes.RECT()
            if ctypes.windll.user32.IsWindowVisible(hwnd) and ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(box)):
                found[hwnd] = Control(hwnd, get_class_name_of(hwnd).lower(), box.left, box.top, box.right, box.bottom)
            return True

        ctypes.windll.user32.EnumChildWindows(main, each, 0)
        return list(found.values())

    return call_with_timeout(collect, WIN_ENUM_TIMEOUT_SEC, default=[], name="his_diagnosis_controls")


def _text(control: Control) -> str:
    text, ok = _wm_gettext_timeout_ex(control.hwnd)
    if not ok:
        raise Stopped("醫院系統沒有回應，讀不到畫面上的內容。請稍後再按一次。")
    return text


def _patient(hwnd: int) -> tuple[tuple[str, str], ...]:
    """這個控制項寫的是哪一位病人；不是病人橫幅就回空的。不含姓名、生日。

    橫幅的寫法改了、認不出來時，用上面的長號碼（病歷號之類）代替；只在記憶體裡比對，不寫進任何紀錄。"""
    text, ok = _wm_gettext_timeout_ex(hwnd, timeout_ms=_BANNER_WAIT_MS)
    if not ok:
        return ()
    if known := parse_banner(text):
        return tuple(sorted(known.items()))
    today = date.today()
    dates = {f"{today:%Y%m%d}", f"{today.year - 1911}{today:%m%d}"}         # 每位病人都一樣，不能拿來分辨
    return tuple((_NUMBER, number) for number in _LONG_NUMBER.findall(text) if number not in dates)


def _find_patient(controls: Sequence[Control], pairs: Sequence[Pair]) -> tuple[int, tuple[tuple[str, str], ...]]:
    """診斷欄上面找病人橫幅。兩位病人的病歷都空白，或套同一個範本時，只有這裡看得出換了人。"""
    deadline, spare = time.monotonic() + _BANNER_WITHIN, None
    for control in sorted((c for c in controls if c.bottom <= pairs[0].icd10.top + 4), key=lambda c: c.top):
        if time.monotonic() > deadline:
            break
        if patient := _patient(control.hwnd):
            if patient[0][0] != _NUMBER:
                return control.hwnd, patient
            spare = spare or (control.hwnd, patient)
    if spare:
        logging.info("[診斷碼] 認不出病人橫幅，改用病歷上方的號碼比對")
        return spare
    logging.info("[診斷碼] 找不到病人橫幅，只比對病歷內容")
    return 0, ()


def _log_layout(controls: Sequence[Control], main_box: wintypes.RECT) -> None:
    """認不出欄位時，記下各欄位的種類與位置（不記內容），之後才有辦法調整。"""
    logging.warning("[診斷碼] 認不出欄位：%s", [
        (c.kind, c.left - main_box.left, c.top - main_box.top, c.right - c.left, c.bottom - c.top)
        for c in sorted(controls, key=lambda c: (c.top, c.left)) if any(word in c.kind for word in ("edit", "combo", "memo", "rich"))][:60])


def read_chart() -> Chart:
    """讀目前這位病人的病歷三欄與診斷欄。"""
    main = _find_hospital_main_window()
    if not main:
        raise Stopped("找不到西醫門診醫師作業的視窗。請先開啟醫院系統並選好病人。")
    box = wintypes.RECT()
    if ctypes.windll.user32.IsIconic(main) or not ctypes.windll.user32.GetWindowRect(main, ctypes.byref(box)):
        raise Stopped("醫院系統的視窗縮小了。請先把它打開再按一次。")
    controls = _controls(main)
    memos = find_memos(controls, box.right - box.left)
    pairs = find_pairs(controls, memos) if memos else ()
    if not pairs:
        _log_layout(controls, box)
        raise Stopped("認不出病史、徵候、處置或診斷欄的位置，所以沒有輸入。請確認畫面停在「基本」頁。")
    codes = tuple((_text(pair.icd10).strip().upper(), _text(pair.icd9).strip().upper()) for pair in pairs)
    if not all((not ten or _ICD10.fullmatch(ten)) and (not nine or _ICD9.fullmatch(nine)) for ten, nine in codes):
        _log_layout(controls, box)
        _record_his_action(SURFACE_HIS_FIELD, "帶入診斷碼", main_hwnd=main, target="field:診斷", outcome=OUTCOME_FAILED,
                           detail=Reason("field_value_unexpected"))
        raise Stopped("診斷欄裡有不像診斷碼的內容，為了避免打錯欄位，沒有輸入。")
    banner, patient = _find_patient(controls, pairs)
    return Chart(main, memos, tuple(_text(memo) for memo in memos), pairs, codes, banner, patient)


# ── 輸入 ───────────────────────────────────────────────────────────
def targets(codes: Sequence[tuple[str, str]], drop: Sequence[int] = ()) -> list[int]:
    """新的診斷依序放哪幾組：先用空的，不夠才取代 `drop`（醫師沒有勾選的原有診斷）。"""
    return [n for n, pair in enumerate(codes) if not any(pair)] + list(drop)


def _same(one: str, other: str) -> bool:
    return one.replace(".", "").strip().upper() == other.replace(".", "").strip().upper()


def _same_patient(chart: Chart) -> None:
    check_stop()
    if (_find_hospital_main_window() != chart.main or tuple(_text(memo) for memo in chart.memos) != chart.texts
            or chart.banner and _patient(chart.banner) != chart.patient):
        raise Stopped(_CHANGED)


def _still_same(chart: Chart, number: int) -> None:
    _same_patient(chart)
    pair = chart.pairs[number]
    if (_text(pair.icd10).strip().upper(), _text(pair.icd9).strip().upper()) != chart.codes[number]:
        raise Stopped(_CHANGED)


def _type(chart: Chart, field: int, code: str) -> bool:
    """游標放進那一格，全選後把字直接交給它，不動滑鼠。放不進去或字不對，才改成點那一格再打。"""
    if focus_control(field) and wait_field_focus(field, poll=_LOOK):
        check_stop()
        if _send_message_timeout_ex(field, _EM_SETSEL, 0, -1)[0]:
            check_stop()                                    # 醫院系統可能過一會兒才回應，這段時間按了 F12 就不打
            if send_chars_to_window(field, code, pause=0) and _shows(field, code):
                if wait_field_focus(field, timeout=0):      # 打字時游標被移走：HIS 可能已經拿半截代碼去查，重打一次
                    return True
    _same_patient(chart)                                    # 前面可能等了一會兒，重打之前再看一次是不是同一位病人
    logging.info("[診斷碼] 不能直接輸入，改成點那一格")
    return _replace_edit_text(field, code, main_hwnd=chart.main)


def _shows(field: int, code: str) -> bool:
    deadline = time.monotonic() + _SHOWN_WITHIN
    while not _same(_wm_gettext_timeout_ex(field)[0], code):
        check_stop()
        if time.monotonic() >= deadline:
            return False
        _sleep_interruptible(_LOOK)
    return True


def _settle(field: int) -> None:
    """HIS 帶出 ICD-9 之後會把游標移到別格；等它移完再打下一格，免得兩邊搶游標。"""
    deadline = time.monotonic() + _LEFT_WITHIN
    while foreground_focus() == field and time.monotonic() < deadline:
        check_stop()
        _sleep_interruptible(_LOOK)


def _moved_on(chart: Chart, field: int) -> bool:
    """游標離開那一格，而且還在醫院系統的主視窗裡。別的程式或跳出的訊息搶走游標，不算 HIS 查過了。"""
    focus = foreground_focus()
    return focus != field and window_is_ancestor(chart.main, focus)


def _brought_out(chart: Chart, number: int, code: str, left: bool = True) -> bool:
    """等 HIS 帶出旁邊那一格 ICD-9。

    取代原有診斷時，新舊的 ICD-9 可能剛好一樣；沒有變的話，要看到 HIS 自己把游標移到別格（`left`）才算查過了，
    不然可能還是舊診斷的 ICD-9。
    """
    pair, before = chart.pairs[number], chart.codes[number][1]
    deadline = time.monotonic() + _FILLED_WITHIN
    while True:
        check_stop()
        nine = _text(pair.icd9).strip()
        late = time.monotonic() >= deadline
        if nine and _ICD9.fullmatch(nine) and _same(_text(pair.icd10), code) and (
                not _same(nine, before) or late and left and _moved_on(chart, pair.icd10.hwnd)):
            return True
        if late:
            return False
        _sleep_interruptible(_LOOK)


def write_codes(chart: Chart, plan: Sequence[tuple[int, str]], done: list[str]) -> None:
    """`plan`：第幾組、打什麼 ICD-10。打好的放進 `done`；中途停下來時丟出 `Stopped`。"""
    ensure_hospital_foreground(chart.main)          # 有沒有真的到前面，打每一格之前會確認
    for number, code in plan:
        started = time.monotonic()
        _still_same(chart, number)
        field = chart.pairs[number].icd10.hwnd
        reason = "send_failed"
        typed = started
        if _type(chart, field, code):
            reason = "readback_mismatch"
            if _shows(field, code):
                typed = time.monotonic()
                check_stop()
                reason = "send_failed"
                if send_enter_to_window(field):
                    reason = "no_readback"
                    if _brought_out(chart, number, code) or _leave(chart, number, code):
                        reason = ""
        _record_his_action(SURFACE_HIS_FIELD, "帶入診斷碼", main_hwnd=chart.main, target=f"field:診斷{number + 1}",
                           value=Code("ICD-10", code), outcome=OUTCOME_FAILED if reason else OUTCOME_OK,
                           **({"detail": Reason(reason)} if reason else {}))
        if reason:
            raise Stopped(_WHY[reason].format(number + 1, code))
        done.append(code)
        logging.info("[診斷碼] 第 %d 格：打字 %.2f 秒，等醫院系統帶出 ICD-9 %.2f 秒", number + 1, typed - started, time.monotonic() - typed)
        _settle(field)


def _leave(chart: Chart, number: int, code: str) -> bool:
    """按 Enter 沒有反應時，改按 Tab 離開那一格再等一次；游標已經不在那一格就不按。"""
    if foreground_focus() != chart.pairs[number].icd10.hwnd:
        return False
    check_stop()
    hotkey_modules.pyautogui.press("tab")
    return _brought_out(chart, number, code, left=False)            # 游標是我們移走的，不能當成 HIS 查過了
