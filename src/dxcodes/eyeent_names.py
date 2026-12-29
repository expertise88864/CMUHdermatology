"""眼科、耳鼻喉、牙科病歷常寫的病名；左右、分期由 `eyeent.py` 換成細的那一個。原文在 `tools/diagnosis_codes/words/eyeent.txt`、`eyeent_many.txt`。

逐條對過健保署碼表和官方索引；一個說法有兩種以上可能的（`many`）讀到時列成「不確定」，不勾。
"""
from __future__ import annotations

from . import tables


def rows() -> list[tuple[str, list[str]]]:
    """（代碼, 說法）"""
    return [(code, names.split("; ")) for code, names in (line.split(" ", 1) for line in tables.reviewed()[2].split("\n"))]


def many() -> list[tuple[str, str]]:
    """（說法, 可能的代碼）"""
    return [(name, codes) for codes, name in (line.split(": ", 1) for line in tables.reviewed()[3].split("\n"))]
