"""「再選細一點」：籠統的代碼底下有哪些更細的，一步一步選。

不列表，照官方分類的層次走：J45.909 氣喘 → J45.4 中度持續性 → J45.41 併急性發作。
原來的代碼已經知道的（右側、基底細胞癌、初次就診）不再問；只剩一個的那一層直接跳過。
"""
from __future__ import annotations

import os
import re
from collections.abc import Sequence
from typing import NamedTuple

from .book import Book, visit
from .quick import rule

_VAGUE = rule(r"\bunspecified\b|\bNOS\b|\bwithout (?:mention of )?complications?\b|\buncomplicated\b", re.I)
_UNSPECIFIED = rule(r"(?<!other and )\bunspecified\b", re.I)
#: 原來的代碼寫了這些，往下選的時候也要一樣
_KNOWN = tuple(rule(rf"\b{word}\b", re.I) for word in ("right", "left", "bilateral", "basal cell", "squamous cell", "type 1", "type 2"))
_CARE = rule(r"之?(?:初期|後續)照護$|之?後遺症$|(?:皮膚)?之其他及未明示惡性腫瘤$")
_LUMP = rule(r"^Other and unspecified malignant neoplasm of skin\b")
_VISIT = rule(r",? (?:initial encounter|subsequent encounter|sequela)\b.*$", re.I)


class Choice(NamedTuple):
    """`code` 是可以申報的代碼；還要再選一步的是分類代碼，`more` 是底下有幾個。"""
    code: str
    name: str
    more: int
    vague: bool             # 「未明示」的：排在最後
    english: str


class Finer:
    def __init__(self, book: Book) -> None:
        self._book = book
        self._names: dict[str, tuple[str, str]] = {}

    def _heading(self, code: str) -> tuple[str, str]:
        """分類代碼的（英文, 中文）名稱。"""
        if not self._names:
            self._names = {code: (english, chinese) for code, english, chinese in self._book.heading_names()}
        return self._names.get(code, ("", ""))

    def english(self, code: str) -> str:
        """代碼的英文名稱，不含「initial encounter」那一段；沒有這個代碼是空的。"""
        return _VISIT.sub("", self._book.english[self._book.row[code]]) if code in self._book.row else ""

    def start(self, code: str) -> str:
        """從哪一層開始選；這個代碼已經夠細就是空的。"""
        book = self._book
        if code not in book.row or not _VAGUE.search(book.english[book.row[code]]):
            return ""
        prefix = code[:7].rstrip("X").rstrip(".") if visit(code) else code
        prefix = prefix[:-1].rstrip(".")
        while len(prefix) > 3 and ("nspecified" in self._heading(prefix)[0] or not self._heading(prefix)[0]):
            prefix = prefix[:-1].rstrip(".")
        return prefix if len(self.choices(code, prefix)) > 1 else self._up(code, prefix)

    def _up(self, code: str, prefix: str) -> str:
        while len(prefix) > 3:
            prefix = prefix[:-1].rstrip(".")
            if len(self.choices(code, prefix)) > 1:
                return prefix
        return ""

    def choices(self, code: str, prefix: str) -> list[Choice]:
        """`prefix` 底下的下一層；不含原來那個代碼。"""
        book, when = self._book, visit(code)
        rows = [n for n in book.under(prefix) if visit(book.codes[n]) == when and (not when or book.codes[n][7] == code[7]) and not book.codes[n].startswith("~")]
        said = book.english[book.row[code]]
        for known in _KNOWN:
            if known.search(said):
                rows = [n for n in rows if known.search(book.english[n])] or rows
        while True:
            groups: dict[str, list[int]] = {}
            for n in rows:
                groups.setdefault(self._next(book.codes[n], prefix), []).append(n)
            if len(groups) != 1 or len(rows) == 1:
                break
            prefix = next(iter(groups))
        found = [self._choice(key, some) for key, some in groups.items() if [book.codes[n] for n in some] != [code]]
        return sorted(found, key=lambda one: one.vague)

    @staticmethod
    def _next(code: str, prefix: str) -> str:
        """往下一層的代碼：J45 → J45.4；J45.4 → J45.40。"""
        size = len(prefix) + (2 if len(prefix) == 3 else 1)
        return code[:size]

    def _choice(self, key: str, some: Sequence[int]) -> Choice:
        book = self._book
        if len(some) == 1:
            english, chinese, code, more = book.english[some[0]], book.chinese[some[0]], book.codes[some[0]], 0
        else:
            (english, chinese), code, more = self._heading(key), key, len(some)
            if not chinese:
                english, chinese = book.english[some[0]], book.chinese[some[0]]
        return Choice(code, _CARE.sub("", chinese) or chinese, more, bool(_UNSPECIFIED.search(english)), _VISIT.sub("", _LUMP.sub("Skin", english)) or english)


def shorter(names: Sequence[str]) -> tuple[str, list[str]]:
    """同一層的名稱開頭都一樣的部分只寫一次：（共同的開頭, 各自不同的部分）。"""
    if len(names) < 2:
        return "", list(names)
    same = os.path.commonprefix(list(names))
    while same and len(same) < 6 and same[-1] not in "，,、 之" and not same.endswith("伴有"):
        same = same[:-1]
    if len(same) < 4 or any(not name[len(same):].strip() for name in names):
        return "", list(names)
    return same.rstrip("，,、 之"), [name[len(same):].lstrip("，,、 ") for name in names]


def shorter_english(names: Sequence[str]) -> tuple[str, list[str]]:
    """英文的 `shorter`：只在逗號、of、with 後面切，讀起來才通順；剩下的不能只有一個數字。"""
    same = os.path.commonprefix(list(names)) if len(names) > 1 else ""
    while same and (not same.endswith((", ", " of ", " with ", " without ")) or any(len(name) - len(same) < 4 for name in names)):
        same = same[:-1]
    if len(same) < 12:
        return "", list(names)
    return same.rstrip(", "), [name[len(same):] for name in names]
