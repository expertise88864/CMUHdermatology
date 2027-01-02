"""把資料表壓成程式檔裡的文字；怎麼排、怎麼解開見 `src/dxcodes/tables.py`。"""
from __future__ import annotations

import array
import base64
import collections
import lzma
import sys
from collections.abc import Iterable, Sequence
from typing import Any

from dxcodes.tables import _GLUE, unpack

_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 0, "lp": 0, "lc": 4}]
_TEXT = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 0, "lp": 0, "lc": 4, "dict_size": 1 << 26}]
_PAIRS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 1, "lp": 1, "lc": 0, "dict_size": 1 << 26}]
#: `pack` 的 `kinds`：`packed.py` 和 `packed_more.py` 每張表的每一欄怎麼排
OFFICIAL, MORE = "pcdppp pc pcd wp", "wpp cpp ppp"


def _apart(text: str) -> str:
    for a, b in _GLUE:
        text = text.replace(a, b)
    return text


def _split(column: list[str], kind: str) -> list[Any]:
    return list(column) if kind == "c" else [line.split(" ") for line in _apart("\n".join(column)).split("\n")]


def _differences(rows: list[Any], on: bool) -> tuple[bytes, bytes, list[Any]]:
    front, back = bytearray(), bytearray()
    middle: list[Any] = []
    before = rows[0][:0]
    for row in rows:
        same = tail = 0
        if on:
            limit = min(len(row), len(before), 255)
            while same < limit and row[same] == before[same]:
                same += 1
            limit = min(len(row), len(before)) - same
            while tail < min(limit, 255) and row[-1 - tail] == before[-1 - tail]:
                tail += 1
        front.append(same)
        back.append(tail)
        middle.append(row[same:len(row) - tail])
        before = row
    return bytes(front), bytes(back), middle


def _numbered(middles: list[Any]) -> tuple[list[str], array.array[int]]:
    count = collections.Counter(word for middle in middles for word in middle)
    words = [word for word, n in count.most_common() if n > 2] + sorted(word for word, n in count.items() if n <= 2)
    number = {word: n + 1 for n, word in enumerate(words)}
    out = array.array("H")
    for middle in middles:
        out.extend([number[word] for word in middle])
        out.append(0)
    return words, out


def squeeze(text: str) -> str:
    return base64.b85encode(lzma.compress(text.encode("utf-8"), filters=_FILTERS)).decode("ascii")


def pack(some: Iterable[Iterable[Sequence[str]]], kinds: str) -> str:
    """`some`：每張表是一列一列的。`kinds`：每一欄一個字母，表和表之間空一格。
    p 照舊；w 英文的字編號；d 英文，另外和上一列比；c 中文，和上一列比。"""
    tables = [[list(column) for column in zip(*rows, strict=True)] for rows in some]
    plain: list[str] = []
    sames: list[bytes] = []
    vocabularies: list[str] = []
    numbers = array.array("H")
    for table, table_kinds in zip(tables, kinds.split(), strict=True):
        for column, kind in zip(table, table_kinds, strict=True):
            if kind == "p":
                plain.append("\n".join(column))
                continue
            front, back, middles = _differences(_split(column, kind), kind != "w")
            words, ids = _numbered(middles)
            if kind != "w":
                sames += [front, back]
            vocabularies.append(("" if kind == "c" else "\n").join(words))
            numbers += ids
    if sys.byteorder == "big":
        numbers.byteswap()
    parts = [lzma.compress("\f".join(plain).encode(), filters=_TEXT), lzma.compress(b"".join(sames), filters=_TEXT),
             lzma.compress("\f".join(vocabularies).encode(), filters=_TEXT), lzma.compress(numbers.tobytes(), filters=_PAIRS)]
    size = ",".join(str(len(part)) for part in parts)
    rows = " ".join(",".join(str(len(column)) for column in table) for table in tables)
    data = f"{kinds}|{rows}|{size}|" + base64.b85encode(b"".join(parts)).decode("ascii")
    if unpack(data) != tables:
        raise ValueError("解開後和原來不同")
    return data
