# -*- coding: utf-8 -*-
"""醫師打開「醫師上次」時，順手記住這位病人的照光卡號與療程進度，給 F2 用。

清單的文字直接從 HIS 的記憶體讀（`ReadProcessMemory`，只要求讀取權限，不寫入、不送按鍵、不點按鈕）。
唯一會送給 HIS 的訊息是詢問「相同醫師」「不含療程」有沒有勾、院所選哪一個，都有逾時，不會改變它們。
2026-12-30 診間實測：清單打開之前 HIS 裡沒有卡號，關閉之後也讀不到，所以只能在開著的時候讀；讀一次約 20 毫秒。

只留最後一位病人的皮膚科紀錄，放在記憶體裡、最多一小時，不寫檔案；紀錄檔也不寫病歷號和卡號。
任何一處看不懂（HIS 改版、欄位換了、清單被過濾）都不猜，改由醫師自己選。

卡號規則（使用者定案 2026-12-30，`decide`）：
  * 只看皮膚科、不含今天，取日期最近一筆「療程 1」的卡號；
  * Excimer 是自費、沒有卡號 → 卡號空白的療程 1 略過；
  * 跨年沿用去年的卡號；距離第一次照光超過兩個月就不能再用；
  * 第 2～5 次是療程 2、第 6 次是療程 3，之後要開新療程（F1）。
"""
from __future__ import annotations

import calendar
import ctypes
import logging
import re
import struct
import threading
import time
from ctypes import wintypes
from datetime import date
from typing import Any, Iterator, NamedTuple, Optional, Protocol

LIST_CLASS = "TFOpdditto1"
MAIN_CLASS = "TFopdmain"
GRID_CLASS = "TStringAlignGrid"
HEADERS = {"dept": "就診科別", "card": "卡號", "course": "療", "visit": "時段診號"}
FILTERS = ("相同醫師", "不含療程")          # 勾了會藏掉照光紀錄；「相同科別」不影響
VISIT_RE = re.compile(r"^(\d{2,3})(\d{2})(\d{2})-(\d)-")
# 「1150101 早上 103診 113號 –姓名[病歷號]…(生日)」：號之後第一組括號才是病歷號
BANNER_RE = re.compile(r"^\s*1\d{6}\D.*?\d\s*診\s*\d+\s*號[^\[\]()]*[\[(](\d{5,12})[\])]")
# 像橫幅、但格式和上面不同（只拿來數有幾個，HIS 改版時看紀錄就知道）
LOOSE_RE = re.compile(r"號[^\[\]()]*[\[(]\s*\w*\d{5,}\w*\s*[\])]")
CLASS_NAME_RE = re.compile(rb"^[A-Za-z_][A-Za-z0-9_]{1,62}$")


# ───────────────────────── 規則（純函式）─────────────────────────

class Visit(NamedTuple):
    day: date
    session: str
    dept: str
    card: str
    course: str


class Advice(NamedTuple):
    course: int     # 2、3；1 = 該開新療程（F1）；0 = 不確定
    card: str       # 空字串 = 不填
    reason: str


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def decide(visits: list[Visit], today: date) -> Advice:
    """依使用者定案的規則決定療程與卡號。只要有一處不合理就不決定，並說明原因。"""
    rows = sorted((v for v in visits if v.dept.startswith("皮膚科") and v.day < today),
                  key=lambda v: (v.day, v.session), reverse=True)
    later: list[Visit] = []
    first: Optional[Visit] = None
    for row in rows:
        if row.course == "1" and row.card:
            first = row
            break
        if row.course in ("2", "3"):
            later.append(row)
        # 其餘：一般門診（沒有療程）、Excimer（療程 1 但沒有卡號）→ 略過
    if first is None:
        return Advice(0, "", "皮膚科紀錄裡找不到有卡號的療程 1。")
    if not re.fullmatch(r"\d{4}", first.card) or first.card == "0000":
        return Advice(0, "", "最近一次療程 1 的卡號不是一般的 4 位數字。")
    if any(row.card != first.card for row in later):
        return Advice(0, "", "療程 1 之後的療程 2／3 卡號不一致。")
    done = 1 + len(later)
    if done >= 6 or any(row.course == "3" for row in later):
        return Advice(1, "", f"上一個療程已經結束（照了 {done} 次），這次應該開新療程。")
    if today > add_months(first.day, 2):
        return Advice(1, "", "距離這個療程第一次照光已超過兩個月，卡號不能再用，應該開新療程。")
    return Advice(2 if done < 5 else 3, first.card,
                  f"這個療程已照 {done} 次，這次是第 {done + 1} 次。")


def parse_visits(cells: dict[int, dict[int, str]]) -> list[Visit]:
    """格線文字 → 就診紀錄。表頭或任何一列看不懂就丟 ValueError，不猜。"""
    header = cells.get(0, {})
    columns: dict[str, int] = {}
    for key, title in HEADERS.items():
        found = [c for c, text in header.items() if text.strip() == title]
        if len(found) != 1:
            raise ValueError(f"表頭找不到唯一的「{title}」欄")
        columns[key] = found[0]
    visits: list[Visit] = []
    for index in sorted(cells):
        row = {k: cells[index].get(c, "").strip() for k, c in columns.items()}
        if index == 0 or not any(row.values()):
            continue
        match = VISIT_RE.match(row["visit"])
        if not match:
            raise ValueError(f"第 {index} 列的時段診號格式不對")
        year, month, day = (int(x) for x in match.groups()[:3])
        try:
            when = date(year + 1911, month, day)
        except ValueError:
            raise ValueError(f"第 {index} 列的日期不存在") from None
        visits.append(Visit(when, match.group(4), row["dept"], row["card"], row["course"]))
    return visits


# ───────────────────────── Delphi 物件（只讀）─────────────────────────

class Memory(Protocol):
    def read(self, address: int, size: int) -> Optional[bytes]: ...


class Delphi:
    """HIS 是 32 位元、2007 年以前的 Delphi：指標 4 bytes、字串是 Big5。不是這樣就認不出類別，等於讀不到。"""

    NAME = -44                                  # 類別表裡「類別名稱」的相對位置；下一格是物件大小
    MOST = 100000                               # 一個視窗最多看幾個位址

    def __init__(self, memory: Memory):
        self.memory = memory
        self._names: dict[int, str] = {}
        self._captions: dict[int, str] = {}

    def pointers(self, address: int, count: int) -> tuple[int, ...]:
        data = self.memory.read(address, count * 4)
        return struct.unpack(f"<{count}I", data) if data else ()

    def pointer(self, address: int) -> int:
        return (self.pointers(address, 1) or (0,))[0]

    def _sure(self, address: int, count: int) -> tuple[int, ...]:
        """格線裡的指標：讀不到就丟 ValueError。當成空白的話，會少算次數或拿到更早的卡號。"""
        found = self.pointers(address, count)
        if len(found) != count:
            raise ValueError("格線有一部分讀不到")
        return found

    def _lists(self, obj: int, wanted: str) -> list[int]:
        """`children`，但一定要有。"""
        found = self.children(obj, wanted)
        if not found:
            raise ValueError("格線有一部分讀不到")
        return found

    def class_name(self, obj: int) -> str:
        """obj 是 Delphi 物件 → 類別名稱；不是 → 空字串。"""
        table = self.pointer(obj) if obj >= 0x10000 and obj % 4 == 0 else 0
        if table < 0x10000:
            return ""
        if table not in self._names:
            at = self.pointer(table + self.NAME)
            head = self.memory.read(at, 1)
            body = self.memory.read(at + 1, head[0]) if head and head[0] else None
            self._names[table] = body.decode("ascii") if body and CLASS_NAME_RE.match(body) else ""
        return self._names[table]

    def layout(self, obj: int) -> tuple[int, ...]:
        """物件內部所有對齊的值，照位置排（大小由類別表得知）。"""
        size = self.pointer(self.pointer(obj) + self.NAME + 4)
        return self.pointers(obj, size // 4) if 0 < size <= 0x40000 else ()

    def fields(self, obj: int) -> tuple[int, ...]:
        """`layout`，但不重複。"""
        return tuple(dict.fromkeys(self.layout(obj)))

    def children(self, obj: int, wanted: str) -> list[int]:
        return [p for p in self.fields(obj) if self.class_name(p) == wanted]

    def text(self, address: int) -> str:
        """長字串（字數存在內容前 4 bytes）。空指標 = 空字串。"""
        if not address:
            return ""
        length = self.pointer(address - 4)
        data = self.memory.read(address, length + 1) if 0 < length <= 2000 else None
        if data is None or data[-1:] != b"\0":
            raise ValueError("字串的長度或結尾不對")
        return data[:-1].decode("cp950", "replace")

    def caption(self, address: int) -> str:
        """元件標題：長字串前面記的是字數，標籤用 `StrNew` 配置、前面記的是總大小。都不合 → 空字串。

        每個位址只讀一次：主人、字型這些值幾乎每個元件都有。
        """
        if address not in self._captions:
            self._captions[address] = self._caption(address)
        return self._captions[address]

    def _caption(self, address: int) -> str:
        size = self.pointer(address - 4) if address >= 0x10000 else 0
        for total in (size + 1, size - 4):
            data = self.memory.read(address, total) if 1 < total <= 2001 else None
            if data and data.find(b"\0") == total - 1:
                return data[:-1].decode("cp950", "replace")
        return ""

    def captions(self, form: int) -> Iterator[str]:
        """視窗物件底下各元件的標題。標籤沒有自己的視窗，只能這樣讀。"""
        for child in self.fields(form):
            if self.class_name(child):
                yield from filter(None, map(self.caption, self.fields(child)))

    def owned(self, obj: int) -> tuple[int, ...]:
        """`TComponent` 名下的元件：程式執行中才建立的、放在框架裡的，不一定是視窗物件的欄位。"""
        listed = self.pointer(obj + 0x10)
        if self.class_name(listed) != "TList":
            return ()
        items, count = self.pointers(listed + 4, 2) or (0, 0)
        return self.pointers(items, count) if 0 < count <= 20000 else ()

    def parts(self, form: int) -> Iterator[int]:
        """視窗物件底下所有的元件，包括元件名下的元件，不重複。多到不合理就丟 ValueError，不可以只看一部分。

        只往下找主人（`TComponent.Owner`）在這個視窗裡的：不然會經由整個程式找到別的視窗，那裡可能是別位病人。
        """
        seen, inside, waiting = {form}, {form}, [*self.fields(form), *self.owned(form)]
        while waiting:
            part = waiting.pop()
            if part in seen:
                continue
            seen.add(part)
            if len(seen) > self.MOST:
                raise ValueError("主畫面的元件太多")
            if self.class_name(part):
                yield part
                if self.pointer(part + 4) in inside:
                    inside.add(part)
                    waiting.extend(self.owned(part))

    def _items(self, sparse_list: int) -> Iterator[tuple[int, int]]:
        """`TSparseList` 的（索引, 指標）。內部是兩層表；遮罩與位移要互相吻合才採用。"""
        array = self._lists(sparse_list, "TSparsePointerArray")[0]
        directory, *sizes = self._sure(array + 4, 3)
        if not directory:
            return                              # 還沒放過東西
        raw = struct.pack("<2I", *sizes)
        for slots, mask, shift in (struct.unpack_from("<HHH", raw), struct.unpack_from("<IHH", raw)):
            if 3 <= shift <= 12 and mask + 1 == 1 << shift and slots <= 4096:
                break
        else:
            raise ValueError("格線內部的大小欄位不吻合")
        for slot, section in enumerate(self._sure(directory, slots)):
            for i, item in enumerate(self._sure(section, mask + 1) if section else ()):
                if item:
                    yield (slot << shift) + i, item

    def cells(self, grid: int) -> dict[int, dict[int, str]]:
        """整個格線：{列: {欄: 文字}}。"""
        for rows in self.children(grid, "TSparseList"):
            table: dict[int, dict[int, str]] = {}
            for r, row in self._items(rows):
                if self.class_name(row) != "TStringSparseList":
                    break                       # 這一份是 Rows/Cols 的快取，不是資料
                for inner in self._lists(row, "TSparseList"):
                    table[r] = {c: self.text(*self._sure(item + 4, 1)) for c, item in self._items(inner)}
            else:
                if table:
                    return table
        raise ValueError("格線的內部結構和以前不同")


# ───────────────────────── Windows ─────────────────────────

class _Process:
    """HIS 的記憶體，只讀。"""

    def __init__(self, kernel: Any, pid: int):
        vm_read, query = 0x0010, 0x0400
        self._kernel, self._handle = kernel, kernel.OpenProcess(vm_read | query, False, pid)
        if not self._handle:
            raise PermissionError("沒有權限讀 HIS")

    def __enter__(self) -> _Process:
        return self

    def __exit__(self, *_: object) -> None:
        self._kernel.CloseHandle(self._handle)

    def read(self, address: int, size: int) -> Optional[bytes]:
        if address <= 0 or size <= 0 or address + size >= 1 << 32:
            return None
        buffer, got = ctypes.create_string_buffer(size), ctypes.c_size_t()
        done = self._kernel.ReadProcessMemory(self._handle, address, buffer, size, ctypes.byref(got))
        return buffer.raw if done and got.value == size else None


class Screen:
    """用到的 Windows 函式。自己的 DLL 實例，不動主程式共用的簽章。"""

    def __init__(self) -> None:
        self.user = user = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel = kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
        user.FindWindowExW.restype = wintypes.HWND
        user.IsWindowVisible.argtypes = [wintypes.HWND]
        user.EnumChildWindows.argtypes = [wintypes.HWND, self._callback, wintypes.LPARAM]
        user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user.InternalGetWindowText.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
        user.GetPropW.restype = ctypes.c_void_p
        user.SendMessageTimeoutW.argtypes = [
            wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_void_p, wintypes.UINT,
            wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                             ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]

    def open_list(self) -> int:
        """開著的「醫師上次」；沒有、或同時開兩個（分不出是誰的）回 0。"""
        found, hwnd = [], self.user.FindWindowExW(None, None, LIST_CLASS, None)
        while hwnd and len(found) < 8:
            if self.user.IsWindowVisible(hwnd):
                found.append(hwnd)
            hwnd = self.user.FindWindowExW(None, hwnd, LIST_CLASS, None)
        return found[0] if len(found) == 1 else 0

    def main_of(self, window: int) -> int:
        """和這個視窗同一個程式的主畫面；沒有、或不只一個就回 0。"""
        mine, pid = wintypes.DWORD(), wintypes.DWORD()
        self.user.GetWindowThreadProcessId(window, ctypes.byref(mine))
        found, hwnd = [], self.user.FindWindowExW(None, None, MAIN_CLASS, None)
        while hwnd and len(found) < 8:
            self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == mine.value and self.user.IsWindowVisible(hwnd):
                found.append(hwnd)
            hwnd = self.user.FindWindowExW(None, hwnd, MAIN_CLASS, None)
        return found[0] if len(found) == 1 else 0

    def children(self, parent: int) -> list[tuple[str, str, int]]:
        """（類別, 文字, 視窗代碼）。讀文字不送訊息，HIS 忙碌時也不會卡住。"""
        found: list[tuple[str, str, int]] = []
        buffer = ctypes.create_unicode_buffer(256)

        @self._callback
        def visit(hwnd, _):
            self.user.GetClassNameW(hwnd, buffer, 256)
            name = buffer.value
            buffer.value = ""
            self.user.InternalGetWindowText(hwnd, buffer, 256)
            found.append((name, buffer.value, hwnd))
            return True

        self.user.EnumChildWindows(parent, visit, 0)
        return found

    def ask(self, hwnd: int, message: int, size: int = 0, buffer: Any = None) -> int:
        """只用來「問」的訊息；HIS 沒回應就丟 ValueError。"""
        abort_if_hung, answer = 0x0002, ctypes.c_size_t()
        if not self.user.SendMessageTimeoutW(hwnd, message, size, buffer, abort_if_hung, 300, ctypes.byref(answer)):
            raise ValueError("HIS 沒有回應")
        return answer.value

    def ticked(self, hwnd: int) -> bool:
        return self.ask(hwnd, 0x00F0) != 0                                  # BM_GETCHECK

    def chosen(self, hwnd: int) -> str:
        buffer = ctypes.create_unicode_buffer(128)
        self.ask(hwnd, 0x000D, 128, ctypes.cast(buffer, ctypes.c_void_p))    # WM_GETTEXT
        return buffer.value

    def process(self, hwnd: int) -> tuple[_Process, int]:
        """（那個視窗的程式, 程式編號）。"""
        pid = wintypes.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return _Process(self.kernel, pid.value), pid.value

    def object_of(self, hwnd: int, pid: int) -> int:
        """Delphi 在自己的視窗上掛的標記，值就是物件位址。"""
        return (self.user.GetPropW(hwnd, f"Delphi{pid:08X}") or 0) & 0xFFFFFFFF


def _chart(captions: Iterator[str]) -> str:
    """橫幅裡的病歷號；沒有、或有兩個不同的就回空字串。"""
    charts = {match.group(1) for text in captions if (match := BANNER_RE.match(text))}
    return charts.pop() if len(charts) == 1 else ""


Place = tuple[int, int]             # （標籤的位址, 第幾格）；自己有視窗的標籤是（視窗代碼, -1）
Labels = tuple[int, dict[Place, str]]       # （哪一個主畫面, 上面的病人標籤）


class Marks(NamedTuple):
    """主畫面上寫著病人的標籤。"""
    charts: dict[Place, str]        # {文字放在哪裡: 病歷號}
    odd: int                        # 像橫幅但格式不同的有幾個


def read_marks(screen: Any, window: int) -> Marks:
    """主畫面上每一個寫著病人的標籤。約 0.15 秒。"""
    charts: dict[Place, str] = {}
    odd = 0

    def note(where: Place, text: str) -> None:
        nonlocal odd
        match = BANNER_RE.match(text)
        if match:
            charts[where] = match.group(1)
        elif LOOSE_RE.search(text):
            odd += 1

    process, pid = screen.process(window)
    with process:
        delphi = Delphi(process)
        for part in delphi.parts(screen.object_of(window, pid)):
            for slot, text in enumerate(map(delphi.caption, delphi.layout(part))):
                note((part, slot), text)        # 一個標籤可能有兩段文字（標題、提示），寫著不同病人
    for _, text, hwnd in screen.children(window):
        note((hwnd, -1), text)
    return Marks(charts, odd)


class Reading(NamedTuple):
    chart: str
    visits: tuple[Visit, ...]       # 只留皮膚科
    problem: str                    # 不能用的原因；空字串 = 可以用
    place: tuple[str, ...]          # 院所選了哪一個


def read_list(screen: Any, window: int) -> Reading:
    """讀一次開著的清單。看不懂就丟 ValueError。"""
    children = screen.children(window)
    grids = [hwnd for name, _, hwnd in children if name == GRID_CLASS]
    if len(grids) != 1:
        raise ValueError(f"清單裡有 {len(grids)} 個格線")
    boxes = {re.sub(r"\s", "", text): hwnd for name, text, hwnd in children if name == "TCheckBox"}
    if any(name not in boxes for name in FILTERS):
        raise ValueError("找不到「相同醫師」或「不含療程」")
    ticked = [name for name in FILTERS if screen.ticked(boxes[name])]
    place = tuple(screen.chosen(hwnd) for name, _, hwnd in children if "combo" in name.lower())
    process, pid = screen.process(window)
    with process:
        delphi = Delphi(process)
        chart = _chart(delphi.captions(screen.object_of(window, pid)))
        if not chart:
            raise ValueError("看不出清單是哪一位病人的")
        grid = screen.object_of(grids[0], pid)
        if delphi.class_name(grid) != GRID_CLASS:
            raise ValueError("找不到格線的內容")
        visits = parse_visits(delphi.cells(grid))
    return Reading(chart, tuple(v for v in visits if v.dept.startswith("皮膚科")),
                   f"「醫師上次」勾了「{'、'.join(ticked)}」，紀錄不完整。" if ticked else "", place)


NOT_SEEN = "沒有這位病人的「醫師上次」紀錄（還沒打開過，或打開時沒讀到）。"


class VisitHistory:
    """留意「醫師上次」有沒有打開；開著就讀，記住最後一位病人。"""

    LOOK, AGAIN, KEEP = 0.25, 1.0, 3600.0       # 多久看一次、同一個清單隔多久再讀、記住多久（秒）

    def __init__(self, screen: Any = None):
        self._screen = screen
        self._lock = threading.Lock()
        self._kept: Optional[tuple[Reading, float]] = None
        self._window, self._read_at = -1, 0.0   # 正在看的清單（-1 = 還沒看過）、上次讀它的時間
        self._opened: Labels = 0, {}            # 清單剛打開時的主畫面
        self._first = ""                        # 這個清單第一次讀到的是哪一位
        self._marks: Labels = 0, {}             # 記住的那位病人的清單剛打開時的主畫面
        self._place: Optional[tuple[str, ...]] = None
        self._said = ""

    def _windows(self) -> Any:
        if self._screen is None:
            self._screen = Screen()
        return self._screen

    def run(self, stop: threading.Event) -> None:
        while not stop.wait(self.LOOK):
            try:
                self.look()
            except Exception as error:          # 只記種類，內容可能帶著病人資料
                self._say(f"讀取失敗：{type(error).__name__}")

    def _say(self, text: str) -> None:
        if text != self._said:
            self._said = text
            logging.info("[卡號] 醫師上次：%s", text)

    def look(self) -> None:
        now = time.monotonic()
        with self._lock:
            if self._kept and now - self._kept[1] > self.KEEP:
                self._kept = None
        window = self._windows().open_list()
        if window != self._window:
            just_opened = window != 0 and self._window == 0
            self._window, self._read_at, self._place, self._said = window, 0.0, None, ""
            self._first, self._opened = "", self._look_at_main(window) if just_opened else (0, {})
        if not window or (self._read_at and now - self._read_at < self.AGAIN):
            return
        try:
            reading = read_list(self._screen, window)
            time.sleep(0.06)                    # 清單可能還在填：前後兩次一樣才算數
            if read_list(self._screen, window) != reading:
                return
        except (ValueError, PermissionError) as error:
            self._say(str(error))               # 這些訊息都是本檔寫的，沒有 HIS 的內容
            self._read_at = now
            return
        self._read_at = now
        self._place = reading.place if self._place is None else self._place
        if reading.place != self._place:
            return self._say("改看別的院所，不採用")
        if not self._first:                     # 主畫面和打開時一模一樣，中間才沒有換過病人、也沒有漏讀
            self._first = reading.chart
            if self._opened[0] and self._look_at_main(window) != self._opened:
                self._opened = 0, {}
        elif reading.chart != self._first:      # 同一個清單換了病人：打開時記住的標籤不能用在他身上
            self._opened = 0, {}
        with self._lock:
            known = self._kept[0] if self._kept else None
            if reading.problem and known and known.chart == reading.chart and not known.problem:
                return                          # 看過完整的，之後才勾選過濾
            self._kept, self._marks = (reading, now), self._opened
        self._say(reading.problem or f"讀到皮膚科 {len(reading.visits)} 筆")

    def _look_at_main(self, window: int) -> Labels:
        """清單剛打開的這一刻，主畫面一定還是同一位病人：記住哪幾個標籤寫著誰。"""
        try:
            main = self._screen.main_of(window)
            return main, read_marks(self._screen, main).charts if main else {}
        except Exception as error:
            logging.info("[卡號] 打開清單時讀不到主畫面：%s", type(error).__name__)
            return 0, {}

    def chart_on(self, main_window: int) -> str:
        """主畫面現在是哪一位（病歷號）；看不出來回空字串。約 0.15 秒。

        主畫面可能同時留著別位病人的標籤（例如上一位），所以看清單剛打開時寫著這位病人的標籤：現在
        每一個都還寫著他，才是同一位；少一個（改了、不見了、讀不到）就不算。換了病人，現在這位的標籤一定會變。
        清單打開的那一刻沒看到（例如主程式剛開），就要整個主畫面只有一位病人，而且連看兩次都一樣。
        """
        chart, his = self._known_labels(main_window)
        try:
            marks = read_marks(self._windows(), main_window)
            again = marks if his else read_marks(self._windows(), main_window)
        except Exception as error:
            logging.info("[卡號] 主畫面讀不到是哪一位病人：%s", type(error).__name__)
            return ""
        charts = set(marks.charts.values())
        still = sum(marks.charts.get(where) == chart for where in his)
        if his:
            same = still == len(his)
        else:
            same, chart = len(charts) == 1 and again == marks, min(charts, default="")
        # 只寫數量，不寫病歷號：看得出是沒有標籤、格式變了，還是同時有好幾位
        logging.info("[卡號] 主畫面有 %d 個病人標籤、%d 位病人，另有 %d 個格式不同；打開清單時這位有 %d 個、現在還在 %d 個 → %s",
                     len(marks.charts), len(charts), marks.odd, len(his), still, "認得出" if same else "認不出")
        return chart if same else ""

    def _known_labels(self, main_window: int) -> tuple[str, list[Place]]:
        """（記住的病人, 他的清單剛打開時主畫面上寫著他的標籤）。"""
        with self._lock:
            chart = self._kept[0].chart if self._kept else ""
            main, before = self._marks
        return chart, [where for where, whose in before.items() if whose == chart] if main == main_window else []

    def advice(self, main_window: int, today: date) -> tuple[Advice, str]:
        """（這次的療程與卡號, 病歷號）。病歷號只用來在寫入前再核對一次，不可以寫進紀錄檔。"""
        with self._lock:                        # 電腦剛從睡眠醒來時，`look` 可能還沒清掉過期的
            fresh = self._kept and time.monotonic() - self._kept[1] <= self.KEEP
            reading = self._kept[0] if self._kept and fresh else None
        if reading is None:
            return Advice(0, "", NOT_SEEN), ""
        chart = self.chart_on(main_window)
        if not chart:
            return Advice(0, "", "看不出主畫面是哪一位病人。"), ""
        if chart != reading.chart:
            return Advice(0, "", NOT_SEEN), ""
        if reading.problem:
            return Advice(0, "", reading.problem), ""
        return decide(list(reading.visits), today), chart


HISTORY = VisitHistory()


def start(stop: threading.Event) -> None:
    threading.Thread(target=HISTORY.run, args=(stop,), name="visit-history", daemon=True).start()
