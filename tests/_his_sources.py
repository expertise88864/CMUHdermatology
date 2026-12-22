# -*- coding: utf-8 -*-
"""HIS 熱鍵的程式分在幾個檔；比對原始碼的測試用這裡，才不會漏掉搬走的那一半。

[2026-12-22] 每搬一批熱鍵程式出主程式，就把新檔加進 `FILES`。
"""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
FILES = (SRC / "main.py", SRC / "cmuh_common" / "hotkey_state.py",
         SRC / "cmuh_common" / "his_text.py", SRC / "cmuh_common" / "his_audit.py")


def his_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in FILES)
