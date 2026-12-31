"""讀病歷的大字典換成省記憶體的樣子（使用者 2026-12-31）：答案和原來的字典、清單一模一樣，只是存法不同。

一般的字典一筆就是好幾個小東西，幾萬筆加起來，空殼比文字還大。這裡把文字接成一整塊，另外記每一小段從哪裡開始，
查的時候只在那一小段裡找。規則都不在這裡；`saved.py` 存檔時換一次，讀回來直接用。
"""
from __future__ import annotations

import copy
import zlib
from array import array
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

_EACH = 12                  # 平均一小段放幾筆：少一點查得快，多一點省


def _raw(text: str) -> bytes:
    return text.encode("utf-8", "surrogatepass")


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogatepass")


class _Kept:
    """存檔和讀回：照 `__slots__` 一欄一欄來。"""
    __slots__: tuple[str, ...] = ()

    def _fields(self) -> list[str]:
        return [name for kind in type(self).__mro__ for name in getattr(kind, "__slots__", ())]

    def __getstate__(self) -> Any:
        return tuple(getattr(self, name) for name in self._fields())

    def __setstate__(self, state: Any) -> None:
        for name, value in zip(self._fields(), state, strict=True):
            setattr(self, name, value)


class Packed(_Kept):
    """文字 → 文字，也能當集合用。只能查，不能改。"""
    __slots__ = ("blob", "starts", "count")

    def __init__(self, items: Iterable[tuple[str, str]]) -> None:
        pairs = [(_raw(key), _raw(value)) for key, value in items]
        if any(b"\n" in key or b"\t" in key or b"\n" in value for key, value in pairs):
            raise ValueError("文字裡有換行或定位字元，不能接成一塊")
        rows: list[list[bytes]] = [[] for _ in range(max(1, len(pairs) // _EACH))]
        for key, value in pairs:
            rows[zlib.crc32(key) % len(rows)].append(b"\n" + key + b"\t" + value)
        whole, self.starts = bytearray(), array("I")
        for row in rows:
            self.starts.append(len(whole))
            whole += b"".join(row)
        self.starts.append(len(whole))
        whole += b"\n"
        self.blob, self.count = bytes(whole), len(pairs)

    def __len__(self) -> int:
        return self.count

    def find(self, key: str) -> bytes | None:
        raw, starts = _raw(key), self.starts
        row = zlib.crc32(raw) % (len(starts) - 1)
        at = self.blob.find(b"\n" + raw + b"\t", starts[row], starts[row + 1])
        if at < 0 or b"\n" in raw or b"\t" in raw:
            return None
        at += len(raw) + 2
        return self.blob[at:self.blob.index(b"\n", at)]

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and self.find(key) is not None


class Table(Packed):
    """文字 → 任何東西；一樣的東西只留一份。"""
    __slots__ = ("values",)

    def __init__(self, table: Mapping[str, Any]) -> None:
        number: dict[Any, int] = {}
        super().__init__([(key, str(number.setdefault(value, len(number)))) for key, value in table.items()])
        self.values = list(number)

    def get(self, key: str, default: Any = None) -> Any:
        found = self.find(key)
        return default if found is None else self.values[int(found)]

    def __getitem__(self, key: str) -> Any:
        if (found := self.find(key)) is None:
            raise KeyError(key)
        return self.values[int(found)]


class Lines(_Kept):
    """一整欄文字接成一塊：第 n 列、切一段、逐列看、長度，都和清單一樣。"""
    __slots__ = ("blob", "starts")

    def __init__(self, column: Iterable[str]) -> None:
        parts = [_raw(text) for text in column]
        self.starts, at = array("I", [0]), 0
        for part in parts:
            at += len(part)
            self.starts.append(at)
        self.blob = b"".join(parts)

    def __len__(self) -> int:
        return len(self.starts) - 1

    def __getitem__(self, n: Any) -> Any:
        if isinstance(n, slice):
            return [self[at] for at in range(*n.indices(len(self)))]
        at = n + len(self) if n < 0 else n
        if not 0 <= at < len(self):
            raise IndexError(n)
        return _text(self.blob[self.starts[at]:self.starts[at + 1]])

    def __iter__(self) -> Iterator[str]:
        return (self[n] for n in range(len(self)))


class Lists(Packed):
    """文字 → 幾個文字；同樣的文字會出現很多次，所以只記第幾個。"""
    __slots__ = ("lines", "rows")

    def __init__(self, table: Mapping[str, Iterable[str]]) -> None:
        number: dict[str, int] = {}
        self.rows, places = array("I"), []
        for key, some in table.items():
            at = len(self.rows)
            self.rows.extend([number.setdefault(one, len(number)) for one in some])
            places.append((key, f"{at} {len(self.rows)}"))
        super().__init__(places)
        self.lines = Lines(number)

    def get(self, key: str, default: Any = None) -> Any:
        if (found := self.find(key)) is None:
            return default
        start, end = map(int, found.split())
        return [self.lines[n] for n in self.rows[start:end]]


class Names(Packed):
    """代碼 → 名稱。判讀時會補上幾個，補的另外放。"""
    __slots__ = ("added",)

    def __init__(self, table: Mapping[str, str]) -> None:
        super().__init__(table.items())
        self.added: dict[str, str] = {}

    def get(self, key: str, default: Any = None) -> Any:
        if key in self.added:
            return self.added[key]
        found = self.find(key)
        return default if found is None else _text(found)

    def __contains__(self, key: object) -> bool:
        return key in self.added or super().__contains__(key)

    def __getitem__(self, key: str) -> str:
        if (found := self.get(key)) is None:
            raise KeyError(key)
        return found

    def __setitem__(self, key: str, name: str) -> None:
        if self.get(key) != name:
            self.added[key] = name

    def setdefault(self, key: str, name: str) -> str:
        if key not in self:
            self.added[key] = name
        return self[key]

    def update(self, more: Mapping[str, str]) -> None:
        for key, name in more.items():
            self[key] = name

    def __ior__(self, more: Mapping[str, str]) -> Names:
        self.update(more)
        return self


class Texts(_Kept):
    """分類 → 幾段長文字：壓起來放，用到才解開。"""
    __slots__ = ("packed",)

    def __init__(self, table: Mapping[str, Iterable[str]]) -> None:
        self.packed = {key: zlib.compress(_raw("\f".join(parts)), 6) for key, parts in table.items()}

    def __contains__(self, key: object) -> bool:
        return key in self.packed

    def __getitem__(self, key: str) -> tuple[str, ...]:
        return tuple(_text(zlib.decompress(self.packed[key])).split("\f"))

    def get(self, key: str, default: Any = None) -> Any:
        return self[key] if key in self.packed else default


class Recent(dict[Any, Any]):
    """只留最近整理好的幾類；其他的下次用到再整理。"""
    KEEP = 200

    def __setitem__(self, key: Any, value: Any) -> None:
        super().__setitem__(key, value)
        for old in list(self)[:-self.KEEP]:
            self.pop(old, None)


KINDS = (Packed, Table, Lines, Lists, Names, Texts, Recent)


def one_copy(whole: Any) -> Any:
    """一樣的文字只留一份。"""
    kept: dict[str, str] = {}

    def look(x: Any) -> Any:
        kind = type(x)
        if kind is str:
            return kept.setdefault(x, x)
        if kind is dict:
            return {look(key): look(value) for key, value in x.items()}
        if kind in (list, tuple, set, frozenset):
            return kind(look(one) for one in x)
        return x
    return look(whole)


def reader(state: Mapping[str, Any]) -> dict[str, Any]:
    """`Reader` 的全部內容 → 省記憶體的樣子。幾個小幫手共用同一張表，換了以後還是要共用。"""
    new = dict(state)
    for name in ("_bags", "_words", "_maybe"):
        new[name] = Table(state[name])
    new["_names_with"] = Lists(state["_names_with"])
    for name in ("_parts_of_names", "_vocabulary", "_reviewed", "_letters"):
        if name in state:                       # 有的要用到才整理
            new[name] = Packed((one, "") for one in state[name])
    new["_corpus_codes"], new["_corpus_starts"] = Lines(state["_corpus_codes"]), array("I", state["_corpus_starts"])
    names = new["_names"] = Names(state["_names"])
    narrow, again, sure, closer = (copy.copy(state[name]) for name in ("_narrow", "_again", "_sure", "_closer"))
    narrow._rows, narrow._ready = Texts(narrow._rows), Recent()
    again._texts, again._ready = Texts(again._texts), Recent()
    sure._again = again
    closer._names, closer._narrow = names, narrow
    new |= {"_narrow": narrow, "_again": again, "_sure": sure, "_closer": closer}
    done = {id(names), id(narrow), id(again), id(sure), id(closer)}
    return {key: value if id(value) in done or isinstance(value, KINDS) else one_copy(value) for key, value in new.items()}
