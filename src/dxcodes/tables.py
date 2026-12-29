"""資料表 ↔ 程式檔裡的壓縮文字。同一欄的內容放在一起壓，比一列一列壓小得多。"""
from __future__ import annotations

import base64
import lzma
from collections.abc import Iterable, Sequence
from functools import lru_cache

_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 0, "lp": 0, "lc": 4}]


def pack(tables: Iterable[Iterable[Sequence[str]]]) -> str:
    text = "\f".join("\t".join("\n".join(column) for column in zip(*rows, strict=True)) for rows in tables)
    return squeeze(text)


def squeeze(text: str) -> str:
    return base64.b85encode(lzma.compress(text.encode("utf-8"), filters=_FILTERS)).decode("ascii")


def expand(data: str) -> str:
    return lzma.decompress(base64.b85decode(data)).decode("utf-8")


@lru_cache(maxsize=1)
def reviewed() -> tuple[str, ...]:
    """逐條審過的說法，順序照 `tools/diagnosis_codes/pack_words.py` 的 `FILES`。"""
    from . import packed_words
    return tuple(expand(packed_words.DATA).split("\f"))


def unpack(data: str) -> list[list[list[str]]]:
    """每張表是一欄一欄的。"""
    text = expand(data)
    return [[column.split("\n") for column in table.split("\t")] for table in text.split("\f")]
