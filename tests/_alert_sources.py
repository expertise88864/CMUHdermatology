# -*- coding: utf-8 -*-
"""寄出通知信的程式分在這幾個檔；檢查「每一條路徑都有…」的測試要一起看。

[2026-12-22] 寄信與止掛判斷從主程式搬出去之後，只掃主程式的守門會漏掉搬走的
那一半，而且照樣是綠的。
"""
import ast
from pathlib import Path

from _main_sources import main_files

SRC = Path(__file__).resolve().parents[1] / "src"
FILES = (*main_files(), SRC / "cmuh_common" / "alert_mail.py",
         SRC / "cmuh_common" / "stop_signup_alerts.py", SRC / "cmuh_common" / "his_audit.py")


def alert_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in FILES)


def alert_tree() -> ast.Module:
    """這些檔合成一棵語法樹（行號只在各檔內有意義，不要拿來跨檔比較）。"""
    return ast.Module(body=[node for path in FILES
                            for node in ast.parse(path.read_text(encoding="utf-8")).body],
                      type_ignores=[])
