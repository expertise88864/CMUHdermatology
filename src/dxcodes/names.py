"""逐條審過的病名：代碼和病歷會寫的說法。原文在 `tools/diagnosis_codes/words/names.txt`、`names_many.txt`，改完跑 `pack_words.py`。

這裡的優先於官方索引、公開資料和 `catalog`／`general` 的俗名表；皮膚科要看部位的代碼會自動換成那一組。
`names_many.txt` 是一個說法有兩種以上可能、或還要醫師確認的：讀到時列成「不確定」，不勾。
"""
from __future__ import annotations

from . import tables


def rows() -> list[tuple[str, list[str]]]:
    """（代碼, 說法）；`many` 的不在這裡。"""
    return [(code, names.split("; ")) for code, names in (line.split(" ", 1) for line in tables.reviewed()[0].split("\n"))]


def many() -> dict[str, str]:
    """說法 → 可能的代碼（空白隔開，最可能的在前面）。"""
    return {name: codes for codes, name in (line.split(": ", 1) for line in tables.reviewed()[1].split("\n"))}
