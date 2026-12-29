"""資料表 ↔ 程式檔裡的壓縮文字。

同一欄的內容放在一起壓。相鄰兩列的名稱大多只差幾個字，所以每一列只記「跟上一列前面幾個字相同、後面幾個字相同、中間是什麼」；
英文再把每個字換成編號（常用的字編號小）。比整段直接壓小約三成；內容逐字相同，打包時會解開核對一次。
"""
from __future__ import annotations

import array
import base64
import collections
import lzma
import sys
from collections.abc import Iterable, Sequence
from functools import lru_cache
from typing import Any

_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 0, "lp": 0, "lc": 4}]
_TEXT = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 0, "lp": 0, "lc": 4, "dict_size": 1 << 26}]
_PAIRS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "pb": 1, "lp": 1, "lc": 0, "dict_size": 1 << 26}]
#: `pack` 的 `kinds`：`packed.py` 和 `packed_more.py` 每張表的每一欄怎麼排
OFFICIAL, MORE = "pcdppp pc pcd wp", "wpp cpp ppp"
_GLUE = ((", ", " , "), ("(", "( "), (")", " )"))         # 標點自成一個字，「fracture,」和「fracture」才是同一個


def _apart(text: str) -> str:
    for a, b in _GLUE:
        text = text.replace(a, b)
    return text


def _together(text: str) -> str:
    for a, b in reversed(_GLUE):
        text = text.replace(b, a)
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


def expand(data: str) -> str:
    return lzma.decompress(base64.b85decode(data)).decode("utf-8")


@lru_cache(maxsize=1)
def reviewed() -> tuple[str, ...]:
    """逐條審過的說法，順序照 `tools/diagnosis_codes/pack_words.py` 的 `FILES`。"""
    from . import packed_words
    return tuple(expand(packed_words.DATA).split("\f"))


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


def unpack(data: str) -> list[list[list[str]]]:
    """每張表是一欄一欄的。"""
    kinds, rows, sizes, body = data.split("|", 3)
    raw, parts = base64.b85decode(body), []
    for size in map(int, sizes.split(",")):
        parts.append(lzma.decompress(raw[:size]))
        raw = raw[size:]
    plain, sames, vocabularies = iter(parts[0].decode().split("\f")), parts[1], iter(parts[2].decode().split("\f"))
    numbers = array.array("H", parts[3])
    if sys.byteorder == "big":
        numbers.byteswap()
    at = seen = 0
    tables = []
    for table_kinds, counts in zip(kinds.split(" "), rows.split(" "), strict=True):
        table = []
        for kind, count in zip(table_kinds, map(int, counts.split(",")), strict=True):
            if kind == "p":
                table.append(next(plain).split("\n"))
                continue
            joint = "" if kind == "c" else " "
            text = next(vocabularies)
            words = ["\n", *(text if kind == "c" else text.split("\n"))]
            if kind == "w":                                         # 整欄一次換回來
                end, left = at, count
                while left:
                    end = numbers.index(0, end) + 1
                    left -= 1
                table.append(_together(" ".join(map(words.__getitem__, numbers[at:end - 1])).replace(" \n ", "\n").replace(" \n", "\n")).split("\n"))
                at = end
                continue
            front, back = sames[seen:seen + count], sames[seen + count:seen + 2 * count]
            seen += 2 * count
            column: list[str] = []
            before: list[str] = []
            for same, tail in zip(front, back, strict=True):
                end = numbers.index(0, at)
                before = before[:same] + [words[n] for n in numbers[at:end]] + (before[-tail:] if tail else [])
                at = end + 1
                column.append(joint.join(before))
            table.append(column if kind == "c" else _together("\n".join(column)).split("\n"))
        tables.append(table)
    return tables
