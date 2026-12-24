# -*- coding: utf-8 -*-
"""熱鍵現在能不能用，用一句話說清楚；不能用時寫原因和下一步。

只讀主程式已有的狀態，不參與熱鍵執行。按了沒反應的原因由主程式的
`_log_hotkey_skip` 記下來（`remember_skip`），畫面顯示幾秒後自動消失。
"""
from __future__ import annotations

import time
from typing import NamedTuple

SKIP_SHOWN_SEC = 12.0
MESSAGE_SHOWN_SEC = 8.0
#: 畫面別處已經看得到的狀態（熱鍵那一行、右上角的更新時間），不再寫一次
_SHOWN_ELSEWHERE = ("閒置", "整理人數", "手動整理中", "自動更新中", "熱鍵註冊", "熱鍵模組", "啟動中", "初始化中")
_last_skip: tuple[str, str, float] | None = None


def message(text: str) -> str:
    """主程式的「狀態: …」要不要寫在熱鍵那一行下面；不必寫時是空的。"""
    text = text.removeprefix("狀態:").strip()
    return "" if text.startswith(_SHOWN_ELSEWHERE) or text.endswith("執行中...") else text


class HotkeyStatus(NamedTuple):
    kind: str           # ready / busy / skipped / off / loading / failed
    title: str
    hint: str = ""


def remember_skip(key: str, reason: str) -> None:
    """記住剛才那一次沒有執行的按鍵（鍵盤執行緒呼叫，只做一次指派）。"""
    global _last_skip
    _last_skip = (key, reason, time.monotonic())


def _advice(reason: str) -> str:
    if "Ctrl" in reason:
        return "請單獨按這個鍵"
    if "不在 allow list" in reason or "不屬 HIS" in reason:
        return "請先點一下 HIS 門診畫面"
    return "認不出目前的視窗，請點一下 HIS 再按"


def describe(*, loading: bool, failed: str, disabled: str, running: str, retrying: bool = True,
             said: tuple[str, float] = ("", 0.0), now: float | None = None) -> HotkeyStatus:
    """`failed`、`disabled`：註冊失敗、停用的原因；`running`：正在執行的熱鍵。空字串表示沒有。

    `said`：剛才的訊息和時間。它和「沒有執行」只顯示比較新的那一個：先按錯、再按一次時，看到的要是這一次的結果。"""
    if running:
        return HotkeyStatus("busy", f"{running} 執行中", "按 F12 可以中止")
    if failed:
        return HotkeyStatus("failed", "熱鍵不能用", "30 秒後自動重試" if retrying else "請重新啟動主程式")
    if loading:
        return HotkeyStatus("loading", "熱鍵載入中", "完成前請先不要按")
    skip, now = _last_skip, time.monotonic() if now is None else now
    words = said[0] if 0 <= now - said[1] < MESSAGE_SHOWN_SEC else ""
    if skip is not None and not (words and said[1] > skip[2]) and 0 <= now - skip[2] < SKIP_SHOWN_SEC:
        return HotkeyStatus("skipped", f"{skip[0]} 沒有執行", _advice(skip[1]))
    if disabled:
        hint = "可到「設定」關閉院外模式" if disabled == "院外模式" else "這台的螢幕解析度不支援"
        return HotkeyStatus("off", "HIS 熱鍵停用", words or f"{hint}；F7 可用")
    return HotkeyStatus("ready", "熱鍵可用", words)
