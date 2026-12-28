"""自動重新開啟之前先看：畫面上有沒有做到一半、重開就會不見的東西。

更新、釋放記憶體都會自己重開程式。掛號視窗正在填證號、設定改了還沒存時重開，內容就沒了；
掛號已經送出、還在等院方回覆時重開，就不知道有沒有掛到，可能再掛一次。
"""
from __future__ import annotations

import logging
import tkinter as tk
from typing import Any

from main_window.page_dialog import PageDialog


def unfinished(app: Any) -> str:
    """做到一半的是什麼（寫給使用者看的名稱）；沒有就是空字串。"""
    try:
        for window in app.root.winfo_children():
            if isinstance(window, PageDialog) and window.in_use:
                return window.title()
        if getattr(app, "_settings_baseline", None) is not None and app._settings_values() != app._settings_baseline:
            return "設定"
        held = app.root.grab_current()          # 要先回答才能做別的事的小視窗，例如打卡帳號
        if held is not None:
            return str(held.winfo_toplevel().title())
    except (tk.TclError, AttributeError, KeyError):     # KeyError：下拉選單開著時，Tk 說不出是哪個元件
        logging.debug("[restart] 看不出有沒有做到一半的視窗", exc_info=True)
    return ""
