"""婦產、兒科、泌尿病歷常寫、官方名稱和索引查不到（或查到的不合用）的寫法。`clinics.wordings` 整理成表，只有勾選那一科時才認。

原文在 `tools/diagnosis_codes/words/clinics.txt`，改完跑 `pack_words.py`：「# 科別」下面一個代碼一行；代碼有空格的是好幾種意思，只列出來讓醫師選。
"""
from __future__ import annotations

from . import tables


def _read() -> dict[str, dict[str, str]]:
    words: dict[str, dict[str, str]] = {}
    for line in tables.reviewed()[4].split("\n"):
        if line.startswith("# "):
            words[line[2:]] = {}
        else:
            codes, said = line.split(": ", 1)
            words[list(words)[-1]][codes] = said
    return words


WORDS = _read()
