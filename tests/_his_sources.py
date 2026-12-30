# -*- coding: utf-8 -*-
"""HIS 熱鍵的程式分在幾個檔；測試用這裡找原始碼、裝替身，才不會漏掉搬走的那一半。

[2026-12-22] 每搬一批熱鍵程式出主程式，就把新模組加進 `MODULES`。
"""
import ast
import importlib
from pathlib import Path

from _main_sources import main_files

SRC = Path(__file__).resolve().parents[1] / "src"
MODULES = ("hotkey_state", "his_text", "his_audit", "his_input", "foreground_guard", "photo_course")
FILES = (SRC / "main.py", *(SRC / "cmuh_common" / f"{name}.py" for name in MODULES))


def his_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in FILES)


def his_tree() -> ast.Module:
    return ast.parse(his_text())


def patch_his(monkeypatch, main, name, value) -> None:
    """把主程式與各熱鍵模組裡的 `name` 一起換成 `value`。

    同一個函式會被好幾個模組各自匯入；只換主程式那一份，另一個模組仍會呼叫真的，
    測試就可能真的去找視窗、送按鍵。一個模組都沒有這個名字時直接失敗。
    """
    owners = [main] + [importlib.import_module(f"cmuh_common.{m}") for m in MODULES]
    owners += [importlib.import_module(f"main_window.{p.stem}") for p in main_files() if p.stem not in ("main", "__init__")]
    found = [module for module in owners if hasattr(module, name)]
    assert found, f"主程式和熱鍵模組都沒有 {name}"
    for module in found:
        monkeypatch.setattr(module, name, value)
