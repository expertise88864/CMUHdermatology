"""整理好的診斷碼存成本機檔案，下次直接讀回：原本每次要重新整理約 3 秒，讀回約 0.1 秒。

檔案分三段，用到才讀：判讀病歷的字典、整本代碼、搜尋用的表。內容完全由程式自己的資料算出來，
沒有病人資料。`_key` 是這個版本所有診斷碼程式檔的雜湊：程式一更新就作廢重做。
讀回時核對每一段的雜湊，而且只接受下面 `_KINDS` 的型別；有任何不對就當作沒有這個檔案。
"""
from __future__ import annotations

import array
import hashlib
import io
import json
import logging
import os
import pickle
import sys
import tempfile
import threading
import zlib
from pathlib import Path
from typing import Any

from .better import Again
from .bones import Spine
from .book import Book, More
from .closer import Closer
from .eyeent import Sides
from .lookup import Index, Postings
from .narrow import Narrower
from .notes import Reader, _Entry
from .places import Member
from .sure import Sure
from .words import root

NAME = "cache_dxcodes.bin"
_MAGIC = b"CMUHDX2\n"
_KINDS = {(kind.__module__, kind.__qualname__): kind for kind in (Again, Sure, Sides, Spine, Closer, Narrower, More, _Entry, Member, Index, Postings)}
_KINDS |= {("array", "array"): array.array, ("array", "_array_reconstructor"): array._array_reconstructor}      # type: ignore[attr-defined]
#: 沒有檔案時只整理一次：判讀和選擇視窗會同時要，後來的等前面的整理好再讀檔
_MAKING = threading.Lock()
_READER, _BOOK, _SEARCH = "reader", "book", "search"


class _Loader(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> Any:
        if kind := _KINDS.get((module, name)):
            return kind
        raise pickle.UnpicklingError(f"{module}.{name}")


def _load(path: str, name: str, key: str) -> dict[str, Any] | None:
    """檔案裡的這一段；沒有檔案、版本不同或內容不對時是 None。"""
    try:
        return _part(path, name, key)
    except Exception as reason:
        logging.info("[診斷碼] 不能用存好的資料（%s）", type(reason).__name__)
        return None


def _key() -> str:
    """這一版的雜湊；讀不到程式檔時是空的（不存也不讀）。"""
    files = sorted(Path(__file__).parent.glob("*.py"))
    whole = hashlib.sha256(sys.version.encode())
    for file in files:
        whole.update(file.name.encode() + b"\0" + file.read_bytes())
    return whole.hexdigest() if files else ""


def _part(path: str, name: str, key: str) -> dict[str, Any]:
    with open(path, "rb") as file:
        if file.read(len(_MAGIC)) != _MAGIC:
            raise ValueError("格式不同")
        head = json.loads(file.readline())
        if head["key"] != key:
            raise ValueError("版本不同")
        start, size, digest = head["parts"][name]
        file.seek(start, io.SEEK_CUR)
        raw = file.read(size)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("內容不完整")
    return _Loader(io.BytesIO(zlib.decompress(raw))).load()


def _for_search(book: Book) -> dict[str, Any]:
    return {name: vars(book)[name] for name in Book.FOR_SEARCH}


def _save(path: str, key: str, reader: dict[str, Any], book: Book) -> None:
    whole = {name: value for name, value in vars(book).items() if name != "_terms"}          # 只是用來做 `terms` 的，做好就不用再存一份
    parts = {_READER: reader, _BOOK: {name: value for name, value in whole.items() if name not in Book.FOR_SEARCH},
             _SEARCH: _for_search(book)}
    packed = {name: zlib.compress(pickle.dumps(part, 5), 1) for name, part in parts.items()}       # 74 → 15 MB，讀回多不到 0.05 秒
    where, start = {}, 0
    for name, raw in packed.items():
        where[name] = (start, len(raw), hashlib.sha256(raw).hexdigest())
        start += len(raw)
    handle, temporary = tempfile.mkstemp(prefix=f".{NAME}.", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(_MAGIC + json.dumps({"key": key, "parts": where}).encode() + b"\n")
            for raw in packed.values():
                file.write(raw)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def _fresh(path: str, key: str) -> tuple[Reader, Book]:
    book = Book()
    reader = Reader(book)
    book.prepare()
    if key:
        try:
            _save(path, key, vars(reader), book)
        except Exception:                       # 磁碟滿了、沒有權限、另一支程式正在用：下次再存
            logging.warning("[診斷碼] 整理好的資料沒有存成檔案", exc_info=True)
    root.cache_clear()                          # 整理時記住的十幾萬個字，之後用不到這麼多
    return reader, book


def reader(folder: str) -> Reader:
    """判讀病歷用的字典。`folder`：放檔案的資料夾。"""
    path, key = os.path.join(folder, NAME), _key()
    if (state := _load(path, _READER, key)) is None:
        with _MAKING:
            if (state := _load(path, _READER, key)) is None:
                return _fresh(path, key)[0]
    made = Reader.__new__(Reader)
    vars(made).update(state)
    return made


def book(folder: str) -> Book:
    """整本代碼；搜尋用的表等第一次搜尋才讀。"""
    path, key = os.path.join(folder, NAME), _key()
    if (state := _load(path, _BOOK, key)) is None:
        with _MAKING:
            if (state := _load(path, _BOOK, key)) is None:
                return _fresh(path, key)[1]
    made = Book.__new__(Book)
    vars(made).update(state)

    def later() -> dict[str, Any]:
        if (tables := _load(path, _SEARCH, key)) is None:
            return _for_search(_fresh(path, key)[1])
        return tables

    made.later = later
    return made
