# -*- coding: utf-8 -*-
"""延遲載入的 pyautogui／keyboard。

這兩個套件載入慢，由主程式啟動後在背景載入（`AutomationApp.load_heavy_modules`）
並填進 `hotkey_modules`；載入完成之前都是 None，使用前要先檢查。
"""
from __future__ import annotations

from typing import Any


class HotkeyModules:
    __slots__ = ("pyautogui", "keyboard")

    def __init__(self) -> None:
        self.pyautogui: Any = None
        self.keyboard: Any = None


hotkey_modules = HotkeyModules()
