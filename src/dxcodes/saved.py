"""整理好的診斷碼存成本機檔案，下次直接讀回：原本每次要重新整理約 3 秒，讀回約 0.1 秒。

檔案分三段，用到才讀：判讀病歷的字典、整本代碼、搜尋用的表。內容完全由程式自己的資料算出來，
沒有病人資料。`_key` 是這個版本所有診斷碼程式檔的雜湊：程式一更新就作廢重做。
讀回時核對每一段的雜湊，而且只接受下面 `_KINDS` 的型別；有任何不對就當作沒有這個檔案。

重新整理交給另一支沒有視窗的程式（`_elsewhere`）：要好幾秒、三百多 MB，在主程式裡做會和畫面搶，做完也還不回去。
"""
from __future__ import annotations

import contextlib
import array
import hashlib
import io
import json
import logging
import os
import pickle
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path
from typing import Any

from . import compact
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
_MAGIC = b"CMUHDX3\n"
_KINDS = {(kind.__module__, kind.__qualname__): kind for kind in (Again, Sure, Sides, Spine, Closer, Narrower, More, _Entry, Member, Index, Postings)}
_KINDS |= {(kind.__module__, kind.__qualname__): kind for kind in compact.KINDS}
_KINDS |= {("array", "array"): array.array, ("array", "_array_reconstructor"): array._array_reconstructor}      # type: ignore[attr-defined]
#: 沒有檔案時只整理一次：判讀和選擇視窗會同時要，後來的等前面的整理好再讀檔
_MAKING = threading.Lock()
_READER, _BOOK, _SEARCH = "reader", "book", "search"
_HURRY = threading.Event()                      # 有人在等：另一支程式改用一般優先，讀檔也不停下來讓畫面
_LONGEST = 120                                  # 另一支程式最多等幾秒；再久就自己做


def hurry() -> None:
    """醫師按了 F6、打開快查：從現在起不必客氣。"""
    _HURRY.set()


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


def _parts(file: io.BufferedReader, key: str) -> dict[str, Any]:
    """每一段在檔案的哪裡；讀完停在第一段的開頭。"""
    if file.read(len(_MAGIC)) != _MAGIC:
        raise ValueError("格式不同")
    head = json.loads(file.readline())
    if head["key"] != key:
        raise ValueError("版本不同")
    return head["parts"]


def _part(path: str, name: str, key: str) -> dict[str, Any]:
    with open(path, "rb") as file:
        start, size, digest = _parts(file, key)[name]
        file.seek(start, io.SEEK_CUR)
        raw = file.read(size)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("內容不完整")
    loader = _Loader(io.BytesIO(zlib.decompress(raw)))
    part = {}
    for one in loader.load():                   # 一項一項讀：讀一項時別的執行緒都不能動，一次讀完畫面和鍵盤會停住
        start = time.perf_counter()
        part[one] = loader.load()
        if time.perf_counter() - start > 0.003 and not _HURRY.is_set():
            time.sleep(0.006)                   # 畫一次畫面要輪到好幾次，只在兩項之間讓一下不夠
    return part


def _pieces(part: dict[str, Any]) -> bytes:
    """先存有哪幾項，再一項一項存；用同一個 `Pickler`，好幾項共用的東西讀回來還是同一個。"""
    out = io.BytesIO()
    pickler = pickle.Pickler(out, 5)
    for one in (list(part), *part.values()):
        pickler.dump(one)
    return out.getvalue()


def _for_search(book: Book) -> dict[str, Any]:
    return {name: vars(book)[name] for name in Book.FOR_SEARCH}


def _save(path: str, key: str, reader: dict[str, Any], book: Book) -> None:
    whole = {name: value for name, value in vars(book).items() if name != "_terms"}          # 只是用來做 `terms` 的，做好就不用再存一份
    parts = {_READER: compact.reader(reader), _BOOK: {name: value for name, value in whole.items() if name not in Book.FOR_SEARCH},
             _SEARCH: _for_search(book)}
    packed = {name: zlib.compress(_pieces(part), 4) for name, part in parts.items()}       # 75 → 20 MB；讀回時解開不到 0.1 秒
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


def make(folder: str) -> None:
    """`_elsewhere` 開的那支程式做的事：整理好、存成檔案。"""
    _fresh(os.path.join(folder, NAME), _key())


def _elsewhere(folder: str) -> None:
    """另外開一支沒有視窗的程式整理。防毒擋住、找不到 Python、太久：什麼都不做，由呼叫的人照舊自己整理。"""
    job = "import sys; sys.path[0] = sys.argv[1]; from dxcodes import saved; saved.make(sys.argv[2])"
    try:
        helper = subprocess.Popen([sys.executable, "-c", job, str(Path(__file__).parent.parent), folder], cwd=folder,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    except OSError as reason:
        logging.info("[診斷碼] 沒有開成整理的程式（%s）", type(reason).__name__)
        return
    until, polite = time.monotonic() + _LONGEST, True
    while helper.poll() is None:
        if time.monotonic() > until:
            logging.info("[診斷碼] 整理的程式太久沒做完，改在這裡整理")
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):       # 正在結束時再關一次，Windows 會說沒有權限
                helper.kill()
                helper.wait(5)
            return
        elif polite and _HURRY.is_set():
            polite = False
            _normal_priority(helper.pid)
        else:
            time.sleep(0.05)


def _normal_priority(pid: int) -> None:
    try:
        import psutil
        psutil.Process(pid).nice(psutil.NORMAL_PRIORITY_CLASS)
    except Exception as reason:                 # 剛好做完、沒有權限：慢一點而已
        logging.info("[診斷碼] 整理的程式沒有調快（%s）", type(reason).__name__)


def _made(folder: str, name: str, key: str) -> dict[str, Any] | None:
    """沒有這一版的檔案時：可能別的執行緒剛做好；沒有就請另一支程式做，再讀。"""
    path = os.path.join(folder, NAME)
    if (state := _load(path, name, key)) is None and key:
        _elsewhere(folder)
        state = _load(path, name, key)
    return state


def make_ready(folder: str) -> None:
    """只把這一版的檔案準備好，不讀進來：這台電腦還沒有人按過 F6。"""
    key = _key()
    with _MAKING:
        try:
            with open(os.path.join(folder, NAME), "rb") as file:
                _parts(file, key)
        except (OSError, ValueError, KeyError):
            if key:
                _elsewhere(folder)


def reader(folder: str) -> Reader:
    """判讀病歷用的字典。`folder`：放檔案的資料夾。"""
    path, key = os.path.join(folder, NAME), _key()
    if (state := _load(path, _READER, key)) is None:
        with _MAKING:
            if (state := _made(folder, _READER, key)) is None:
                return _fresh(path, key)[0]
    made = Reader.__new__(Reader)
    vars(made).update(state)
    return made


def book(folder: str) -> Book:
    """整本代碼；搜尋用的表等第一次搜尋才讀。"""
    path, key = os.path.join(folder, NAME), _key()
    if (state := _load(path, _BOOK, key)) is None:
        with _MAKING:
            if (state := _made(folder, _BOOK, key)) is None:
                return _fresh(path, key)[1]
    made = Book.__new__(Book)
    vars(made).update(state)

    def later() -> dict[str, Any]:
        if (tables := _made(folder, _SEARCH, key)) is None:         # 這裡不能用 `_MAKING`：畫面和背景都會來，互相等就卡死
            return _for_search(_fresh(path, key)[1])
        return tables

    made.later = later
    return made
