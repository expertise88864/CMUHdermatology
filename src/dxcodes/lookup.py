"""搜尋用的索引：一個字出現在哪幾列。

以前每打一個詞就把七萬多列文字從頭看一遍；先整理成「字 → 哪幾列」就只看有這個字的。
答案和逐列看完全相同（`tests/test_diagnosis_lookup_2026_12_28.py`）。
"""
from __future__ import annotations

from array import array
from bisect import bisect_left
from collections.abc import Iterable, Iterator, Sequence
from typing import NamedTuple


class Postings(NamedTuple):
    """排好順序的字，和每個字的列號（全部接成一長串，`starts` 是每個字從哪裡開始）。"""
    keys: list[str]
    starts: array[int]
    rows: array[int]

    def of(self, key: str) -> array[int]:
        n = bisect_left(self.keys, key)
        return self.rows[self.starts[n]:self.starts[n + 1]] if n < len(self.keys) and self.keys[n] == key else array("I")

    def beginning(self, start: str) -> Iterator[tuple[str, array[int]]]:
        """開頭是 `start` 的每一個字。"""
        for n in range(*between(self.keys, start)):
            yield self.keys[n], self.rows[self.starts[n]:self.starts[n + 1]]


class Index(NamedTuple):
    words: Postings         # 英文名稱和俗名裡的字
    terms: Postings         # 整個寫法只有一個字的
    characters: Postings    # 中文名稱和俗名裡的字
    olds: Postings          # ICD-9
    masks: dict[int, array[int]]        # 部位


def between(keys: Sequence[str], start: str) -> tuple[int, int]:
    """排好順序的字裡，開頭是 `start` 的是第幾個到第幾個。"""
    return bisect_left(keys, start), bisect_left(keys, start + "\uffff")


def _postings(rows: Iterable[Iterable[str]]) -> Postings:
    found: dict[str, array[int]] = {}
    for n, keys in enumerate(rows):
        for key in keys:
            found.setdefault(key, array("I")).append(n)
    keys = sorted(found)
    starts, together = array("I", [0]), array("I")
    for key in keys:
        together.extend(found[key])
        starts.append(len(together))
    return Postings(keys, starts, together)


def index(latin_text: Sequence[str], chinese_text: Sequence[str], old_text: Sequence[str], sites: Sequence[int]) -> Index:
    masks: dict[int, array[int]] = {}
    for n, mask in enumerate(sites):
        masks.setdefault(mask, array("I")).append(n)
    return Index(_postings(set(text.split()) - {"|"} for text in latin_text),
                 _postings({one for part in text.split("|") if (one := part.strip()) and " " not in one} for text in latin_text),
                 _postings(set(text) - {"|"} for text in chinese_text),
                 _postings(set(text.split()) for text in old_text), masks)
