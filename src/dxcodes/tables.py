"""資料表 ↔ 程式檔裡的壓縮文字。

同一欄的內容放在一起壓。相鄰兩列的名稱大多只差幾個字，所以每一列只記「跟上一列前面幾個字相同、後面幾個字相同、中間是什麼」；
英文再把每個字換成編號（常用的字編號小）。比整段直接壓小約三成；內容逐字相同，打包時會解開核對一次。
"""
from __future__ import annotations

import array
import base64
import lzma
import sys
from functools import lru_cache

_GLUE = ((", ", " , "), ("(", "( "), (")", " )"))         # 標點自成一個字，「fracture,」和「fracture」才是同一個


def _together(text: str) -> str:
    for a, b in reversed(_GLUE):
        text = text.replace(b, a)
    return text


def expand(data: str) -> str:
    return lzma.decompress(base64.b85decode(data)).decode("utf-8")


@lru_cache(maxsize=1)
def reviewed() -> tuple[str, ...]:
    """逐條審過的說法，順序照 `tools/diagnosis_codes/pack_words.py` 的 `FILES`。"""
    from . import packed_words
    return tuple(expand(packed_words.DATA).split("\f"))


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
