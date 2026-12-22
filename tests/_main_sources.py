# -*- coding: utf-8 -*-
"""主程式的原始碼分在 `main` 與 `main_window/`；檢查原始碼的測試用這裡讀，才看得到全部。

只讀 `main` 的話，「不可以出現某寫法」那類測試在程式搬走之後永遠會過，等於沒檢查。
"""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def main_files() -> list:
    return [SRC / "main.py", *sorted((SRC / "main_window").glob("*.py"))]


def main_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in main_files())
