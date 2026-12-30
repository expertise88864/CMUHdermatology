# -*- coding: utf-8 -*-
r"""探測「醫師上次」清單的文字能不能直接從 HIS 記憶體讀出來(不截圖、不辨識)。

只讀:只要求「讀取」權限(PROCESS_VM_READ),不送按鍵、不點按鈕、不寫入 HIS 記憶體。唯一會
送的視窗訊息是詢問核取方塊有沒有打勾(BM_GETCHECK),不會改變它。單一檔案、只用標準函式庫,可以單獨複製到診間電腦執行。

用法:
  1. HIS 開好照光病人,DITTO → 醫師上次,讓清單開著
  2. 雙擊 tools\probe_ditto_memory.cmd(或 python scripts\probe_ditto_memory.py)
  3. 核對畫面上的日期／療程／卡號與 HIS 一致,把 _ditto_memory_probe.txt 傳給 Claude

加上 --no-open(tools\probe_ditto_no_open.cmd)則測「不開醫師上次能不能拿到資料」:先在自己
的記憶體裡留一份 HIS 記憶體(不寫檔),等清單打開、知道正確答案之後,回頭找那時候有沒有。

輸出不含姓名、病歷號、醫師、診號、診斷;別科只寫「別科」,而且不列卡號。讀不到時只輸出
結構線索(元件類別名稱、數量),不輸出內容。

卡號規則(使用者定案 2026-12-30,`decide`):
  * 只看皮膚科、不含今天,取日期最近一筆「療程 1」的卡號;
  * Excimer 是自費、沒有卡號 → 卡號空白的療程 1 略過;
  * 跨年沿用去年的卡號;距離第一次照光超過兩個月就不能再用;
  * 第 2～5 次 = F2(療程 2)、第 6 次 = F3(療程 3)、之後是新療程(F1)。
"""
from __future__ import annotations

import calendar
import collections
import ctypes
import re
import struct
import sys
import time
import traceback
from ctypes import wintypes
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple, Optional, Protocol

DITTO_CLASS = "TFOpdditto1"
MAIN_CLASS = "TFopdmain"
GRID_CLASS = "TStringAlignGrid"
OUTPUT_NAME = "_ditto_memory_probe.txt"
TOOL_VERSION = "第 4 版"
SEARCH_SECONDS = 20
WAIT_SECONDS = 180
SNAPSHOT_LIMIT = 900 << 20
VISIT_RE = re.compile(r"^(\d{2,3})(\d{2})(\d{2})-(\d)-")
CLASS_NAME_RE = re.compile(rb"^[A-Za-z_][A-Za-z0-9_]{1,62}$")
HEADERS = {"dept": "就診科別", "card": "卡號", "course": "療", "visit": "時段診號"}
# 橫幅:「1150101 早上 103診 113號 –姓名[病歷號]…」;號之後第一組括號才是病歷號,生日在後面
BANNER_RE = re.compile(r"^\s*1\d{6}\D.*?\d\s*診\s*\d+\s*號[^\[\]()]*[\[(](\d{5,12})[\])]")
LAST_VISIT_RE = re.compile(r"上次門診\s*[::]\s*(1\d{6})")
# 只有這些固定字樣可以寫進結果
CAPTIONS = {"相同醫師", "相同科別", "不含療程", "6個月", "1年", "2年", "全部",
            "處理", "取消", "預覽", "補印檢驗"}
SESSIONS = {"1": "上午", "2": "下午", "3": "晚上"}
_LINES: list[str] = []


def log(text: str = "") -> None:
    _LINES.append(text)
    try:
        print(text)
    except Exception:  # 主控台編碼印不出來也要繼續,檔案裡會有
        pass


# ───────────────────────── 規則(純函式)─────────────────────────

class Visit(NamedTuple):
    day: date
    session: str
    dept: str
    card: str
    course: str


class Advice(NamedTuple):
    card: str      # 空字串 = 不填
    key: str       # 這次應該按哪一鍵;不確定時空字串
    reason: str


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def decide(visits: list[Visit], today: date) -> Advice:
    """依使用者定案的規則決定卡號。只要有一處不合理就不填,並說明原因。"""
    rows = sorted((v for v in visits
                   if v.dept.startswith("皮膚科") and v.day < today),
                  key=lambda v: (v.day, v.session), reverse=True)
    later: list[Visit] = []
    first: Optional[Visit] = None
    for row in rows:
        if row.course == "1" and row.card:
            first = row
            break
        if row.course in ("2", "3"):
            later.append(row)
        # 其餘:一般門診(沒有療程)、Excimer(療程 1 但沒有卡號) → 略過
    if first is None:
        return Advice("", "", "皮膚科紀錄裡找不到有卡號的療程 1")
    if not re.fullmatch(r"\d{4}", first.card) or first.card == "0000":
        return Advice("", "", "最近一次療程 1 的卡號不是一般的 4 位數字")
    if any(row.card != first.card for row in later):
        return Advice("", "", "療程 1 之後的療程 2／3 卡號不一致")
    done = 1 + len(later)
    if done >= 6 or any(row.course == "3" for row in later):
        return Advice("", "F1", f"上一個療程已結束(照了 {done} 次),這次是新療程")
    if today > add_months(first.day, 2):
        return Advice("", "F1", "距離第一次照光已超過兩個月,不能再用舊卡號")
    return Advice(first.card, "F2" if done < 5 else "F3",
                  f"這個療程已照 {done} 次,這次是第 {done + 1} 次")


def parse_visits(cells: dict[int, dict[int, str]]) -> tuple[list[Visit], str]:
    """格線文字 → 就診紀錄。表頭或任何一列看不懂就回錯誤說明,不猜。"""
    header = cells.get(0, {})
    columns: dict[str, int] = {}
    for key, title in HEADERS.items():
        found = [c for c, text in header.items() if text.strip() == title]
        if len(found) != 1:
            return [], f"表頭找不到唯一的「{title}」欄"
        columns[key] = found[0]
    visits: list[Visit] = []
    for index in sorted(cells):
        if index == 0:
            continue
        row = {k: cells[index].get(c, "").strip() for k, c in columns.items()}
        if not any(row.values()):
            continue
        match = VISIT_RE.match(row["visit"])
        if not match:
            return [], f"第 {index} 列的時段診號格式不對"
        year, month, day = (int(x) for x in match.groups()[:3])
        try:
            when = date(year + 1911, month, day)
        except ValueError:
            return [], f"第 {index} 列的日期不存在"
        visits.append(Visit(when, match.group(4), row["dept"], row["card"], row["course"]))
    return visits, ""


class Trace(NamedTuple):
    form: str       # 日期的寫法
    dates: int      # 找到幾個不同的日期
    paired: int     # 其中幾個日期附近有同一筆的卡號
    aligned: int    # 日期到卡號的距離相同的筆數(資料表的特徵)


def date_forms(day: date) -> dict[str, bytes]:
    roc = f"{day.year - 1911}{day:%m%d}"
    return {"民國7碼": roc.encode(), "民國7碼(Unicode)": roc.encode("utf-16-le"),
            "民國斜線": f"{day.year - 1911}/{day:%m/%d}".encode(),
            "西元8碼": f"{day:%Y%m%d}".encode(), "西元斜線": f"{day:%Y/%m/%d}".encode(),
            "日期數值": struct.pack("<d", (day - date(1899, 12, 30)).days)}


def find_traces(blocks: Iterable[tuple[int, bytes]], visits: list[Visit]) -> list[Trace]:
    """已知正確答案,看這份記憶體裡有沒有同一批就診紀錄(日期旁邊有同一筆的卡號)。"""
    found: dict[str, dict[date, set[int]]] = collections.defaultdict(dict)
    for _, data in blocks:
        for visit in visits:
            for form, needle in date_forms(visit.day).items():
                card = visit.card.encode("utf-16-le" if "Unicode" in form else "ascii")
                at = data.find(needle)
                while at >= 0:
                    gaps = found[form].setdefault(visit.day, set())
                    start = max(0, at - 400)
                    near = data[start:at + 400]
                    hit = near.find(card)
                    while hit >= 0:
                        gaps.add(start + hit - at)
                        hit = near.find(card, hit + 1)
                    at = data.find(needle, at + 1)
    traces = []
    for form, days in found.items():
        spread = collections.Counter(gap for gaps in days.values() for gap in gaps)
        traces.append(Trace(form, len(days), sum(bool(g) for g in days.values()),
                            max(spread.values(), default=0)))
    return sorted(traces, key=lambda t: (-t.aligned, -t.dates))


# ───────────────────────── Delphi 物件(純讀取)─────────────────────────

class Memory(Protocol):
    ptr: int                                     # 對方程式的指標大小(4 或 8)

    def read(self, address: int, size: int) -> Optional[bytes]: ...


@dataclass(frozen=True)
class Layout:
    """由格線自己的類別名稱推出來的版本差異,不預設 Delphi 版本。"""
    name_offset: int       # 類別表(VMT)裡「類別名稱」相對位置
    unicode: bool          # Delphi 2009 起字串改成 Unicode


class Delphi:
    def __init__(self, memory: Memory, grid: int):
        self.memory, self.ptr, self.grid = memory, memory.ptr, grid
        self._names: dict[int, str] = {}
        layout = self._detect_layout(grid)
        if layout is None:
            raise ValueError("這個位址不是格線物件")
        self.layout = layout

    def pointers(self, address: int, count: int) -> tuple[int, ...]:
        data = self.memory.read(address, count * self.ptr)
        if data is None:
            return ()
        return struct.unpack(f"<{count}{'I' if self.ptr == 4 else 'Q'}", data)

    def pointer(self, address: int) -> int:
        got = self.pointers(address, 1)
        return got[0] if got else 0

    def _short_string(self, address: int) -> str:
        head = self.memory.read(address, 1)
        if not head or not 2 <= head[0] <= 63:
            return ""
        body = self.memory.read(address + 1, head[0])
        return body.decode("ascii") if body and CLASS_NAME_RE.match(body) else ""

    def _detect_layout(self, obj: int) -> Optional[Layout]:
        table = self.pointer(obj)
        if table < 0x10000:
            return None
        for offset in range(-self.ptr, -200, -self.ptr):
            if self._short_string(self.pointer(table + offset)) == GRID_CLASS:
                # Delphi 3～2007 = -44;2009 起多三個虛擬方法 = -56;64 位元一律 Unicode
                return Layout(offset, self.ptr == 8 or offset <= -56)
        return None

    def class_name(self, obj: int) -> str:
        """obj 是 Delphi 物件 → 類別名稱;不是 → 空字串。"""
        if obj < 0x10000 or obj % 4:
            return ""
        table = self.pointer(obj)
        if table < 0x10000:
            return ""
        if table not in self._names:
            self._names[table] = self._short_string(
                self.pointer(table + self.layout.name_offset))
        return self._names[table]

    def fields(self, obj: int) -> tuple[int, ...]:
        """物件內部所有對齊的值(大小由類別表得知)。"""
        size_at = self.pointer(obj) + self.layout.name_offset + self.ptr
        raw = self.memory.read(size_at, 4)
        size = struct.unpack("<I", raw)[0] if raw else 0
        return self.pointers(obj, size // self.ptr) if 0 < size <= 0x40000 else ()

    def children(self, obj: int, wanted: str) -> list[int]:
        return [p for p in dict.fromkeys(self.fields(obj)) if self.class_name(p) == wanted]

    def ancestry(self) -> list[str]:
        """格線類別的祖先,例如 TStringAlignGrid → TStringGrid → TDrawGrid…"""
        names, table = [], self.pointer(self.grid)
        while table and len(names) < 12:
            name = self._short_string(self.pointer(table + self.layout.name_offset))
            if not name:
                break
            names.append(name)
            table = self.pointer(self.pointer(table + self.layout.name_offset + 2 * self.ptr))
        return names

    def text(self, address: int) -> str:
        """Delphi 長字串(長度存在內容前 4 bytes)。空指標 = 空字串。"""
        if not address:
            return ""
        raw = self.memory.read(address - 4, 4)
        length = struct.unpack("<i", raw)[0] if raw else -1
        if not 0 < length <= 2000:
            raise ValueError("字串長度不合理")
        width = 2 if self.layout.unicode else 1
        data = self.memory.read(address, (length + 1) * width)
        if data is None or data[-width:] != b"\0" * width:
            raise ValueError("字串沒有正常結尾")
        return data[:-width].decode("utf-16-le" if width == 2 else "cp950", "replace")

    def caption(self, address: int) -> str:
        """元件標題。長字串前面記的是字數;標籤用 StrNew 配置,前面記的是總大小。都不合 → 空字串。"""
        width = 2 if self.layout.unicode else 1
        head = self.memory.read(address - 4, 4)
        size = struct.unpack("<I", head)[0] if head else 0
        if not 0 < size <= 2000:
            return ""
        for total in ((size + 1) * width, size - 4):
            data = self.memory.read(address, total) if total > width else None
            if data is None or total % width:
                continue
            units = [data[i:i + width] for i in range(0, total, width)]
            if b"\0" * width not in units[:-1] and units[-1] == b"\0" * width:
                return data[:-width].decode("utf-16-le" if width == 2 else "cp950", "replace")
        return ""

    def texts_under(self, form: int) -> Iterator[tuple[str, str]]:
        """視窗物件底下各元件存的文字:(元件類別, 文字)。TLabel 沒有視窗代碼,只能這樣讀。"""
        for child in dict.fromkeys(self.fields(form)):
            name = self.class_name(child)
            if not name:
                continue
            for value in dict.fromkeys(self.fields(child)):
                text = self.caption(value) if value >= 0x10000 else ""
                if text:
                    yield name, text

    def sparse_items(self, sparse_list: int) -> Iterator[tuple[int, int]]:
        """TSparseList 的 (索引, 指標)。內部是兩層表;遮罩與位移要互相吻合才採用。"""
        for array in self.children(sparse_list, "TSparsePointerArray"):
            raw = self.memory.read(array + 2 * self.ptr, 8)
            directory = self.pointer(array + self.ptr)
            if raw is None or not directory:
                return
            for slots, mask, shift in (struct.unpack_from("<HHH", raw),
                                       struct.unpack_from("<IHH", raw)):
                if 3 <= shift <= 12 and mask + 1 == 1 << shift and slots <= 4096:
                    break
            else:
                raise ValueError("稀疏表的大小欄位不吻合")
            for slot, section in enumerate(self.pointers(directory, slots)):
                if section:
                    for i, item in enumerate(self.pointers(section, mask + 1)):
                        if item:
                            yield (slot << shift) + i, item
            return

    def cells(self) -> dict[int, dict[int, str]]:
        """整個格線:{列: {欄: 文字}}。找不到標準結構回空 dict。"""
        for rows in self.children(self.grid, "TSparseList"):
            table: dict[int, dict[int, str]] = {}
            for r, row in self.sparse_items(rows):
                if self.class_name(row) != "TStringSparseList":
                    break                       # 這一份是 Rows/Cols 的快取,不是資料
                for inner in self.children(row, "TSparseList"):
                    table[r] = {c: self.text(self.pointer(item + self.ptr))
                                for c, item in self.sparse_items(inner)}
            else:
                if table:
                    return table
        return {}

    def clues(self) -> list[str]:
        """讀不到時的結構線索:格線底下有哪些類別的物件。只有類別名稱,沒有內容。"""
        out = []
        for index, value in enumerate(self.fields(self.grid)):
            name = self.class_name(value)
            if name:
                out.append(f"+0x{index * self.ptr:X} {name}")
        return out


# ───────────────────────── Windows ─────────────────────────

class _MemoryInfo(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wintypes.DWORD),
                # 64 位元才有 PartitionId;多放或少放,後面的欄位都會錯位
                *([("PartitionId", wintypes.WORD)] if ctypes.sizeof(ctypes.c_void_p) == 8 else []),
                ("RegionSize", ctypes.c_size_t), ("State", wintypes.DWORD),
                ("Protect", wintypes.DWORD), ("Type", wintypes.DWORD)]


class _GuiThreadInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                ("rcCaret", wintypes.RECT)]


class Windows:
    """用到的 Windows 函式。自己的 DLL 實例,不動主程式共用的簽章。"""

    def __init__(self) -> None:
        self.user = user = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel = kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user.EnumWindows.argtypes = [self.callback, wintypes.LPARAM]
        user.EnumChildWindows.argtypes = [wintypes.HWND, self.callback, wintypes.LPARAM]
        user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user.IsWindowVisible.argtypes = [wintypes.HWND]
        user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user.GetWindowThreadProcessId.restype = wintypes.DWORD
        user.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
        user.GetPropW.restype = ctypes.c_void_p
        user.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(_GuiThreadInfo)]
        user.InternalGetWindowText.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.long_ptr = getattr(user, "GetWindowLongPtrW", user.GetWindowLongW)
        self.long_ptr.argtypes = [wintypes.HWND, ctypes.c_int]
        self.long_ptr.restype = ctypes.c_ssize_t
        user.SendMessageTimeoutW.argtypes = [
            wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t, wintypes.UINT,
            wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.IsWow64Process.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
        kernel.ReadProcessMemory.argtypes = [
            wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t)]
        kernel.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                          ctypes.POINTER(_MemoryInfo), ctypes.c_size_t]
        kernel.VirtualQueryEx.restype = ctypes.c_size_t

    def class_of(self, hwnd: int) -> str:
        buffer = ctypes.create_unicode_buffer(256)
        self.user.GetClassNameW(hwnd, buffer, 256)
        return buffer.value

    def text_of(self, hwnd: int) -> str:
        """視窗文字;用不送訊息的版本,HIS 忙碌時也不會卡住。"""
        buffer = ctypes.create_unicode_buffer(400)
        self.user.InternalGetWindowText(hwnd, buffer, 400)
        return buffer.value

    def checked(self, hwnd: int) -> str:
        bm_getcheck, abort_if_hung, answer = 0x00F0, 0x0002, ctypes.c_size_t()
        if not self.user.SendMessageTimeoutW(hwnd, bm_getcheck, 0, 0, abort_if_hung, 500,
                                             ctypes.byref(answer)):
            return "沒有回應"
        return {0: "沒勾", 1: "有勾"}.get(answer.value, f"回應 {answer.value}")

    def pid_of(self, hwnd: int) -> int:
        pid = wintypes.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def find(self, class_name: str, parent: int = 0) -> list[int]:
        """class_name 空字串 = 全部。"""
        found: list[int] = []

        @self.callback
        def visit(hwnd, _):
            if not class_name or self.class_of(hwnd) == class_name:
                found.append(hwnd)
            return True

        if parent:
            self.user.EnumChildWindows(parent, visit, 0)
        else:
            self.user.EnumWindows(visit, 0)
        return found


class ProcessMemory:
    """對方程式的記憶體,只讀。"""

    def __init__(self, windows: Windows, pid: int):
        self._w = windows
        vm_read, query = 0x0010, 0x0400
        self._handle = windows.kernel.OpenProcess(vm_read | query, False, pid)
        if not self._handle:
            raise PermissionError(ctypes.get_last_error())
        wow = wintypes.BOOL()
        windows.kernel.IsWow64Process(self._handle, ctypes.byref(wow))
        self.ptr = 4 if wow.value or ctypes.sizeof(ctypes.c_void_p) == 4 else 8

    def close(self) -> None:
        self._w.kernel.CloseHandle(self._handle)

    def read(self, address: int, size: int) -> Optional[bytes]:
        if address <= 0 or size <= 0 or address + size >= 1 << (8 * self.ptr):
            return None
        buffer, got = ctypes.create_string_buffer(size), ctypes.c_size_t()
        ok = self._w.kernel.ReadProcessMemory(self._handle, address, buffer, size,
                                              ctypes.byref(got))
        return buffer.raw if ok and got.value == size else None

    def blocks(self) -> Iterator[tuple[int, bytes]]:
        """程式自己配置、可讀寫的記憶體(物件和字串都在這裡)。"""
        info, address, top = _MemoryInfo(), 0x10000, 1 << (32 if self.ptr == 4 else 47)
        while address < top and self._w.kernel.VirtualQueryEx(
                self._handle, address, ctypes.byref(info), ctypes.sizeof(info)):
            base, size = info.BaseAddress or 0, info.RegionSize
            committed, private, writable = 0x1000, 0x20000, 0x04
            if (info.State == committed and info.Type == private
                    and info.Protect == writable and size <= 256 << 20):
                data = self.read(base, size)
                if data:
                    yield base, data
            address = base + size


def marked_objects(windows: Windows, memory: ProcessMemory, hwnd: int, pid: int,
                   tid: int) -> Iterator[tuple[str, int]]:
    """Delphi 在自己的視窗上掛的標記,值就是物件位址。"""
    module = windows.long_ptr(hwnd, -6) & 0xFFFFFFFF
    for kind, name in (("Delphi", f"Delphi{pid:08X}"),
                       ("ControlOfs", f"ControlOfs{module:08X}{tid:08X}")):
        address = (windows.user.GetPropW(hwnd, name) or 0) & ((1 << (8 * memory.ptr)) - 1)
        if address:
            yield kind, address


def inspect_form(windows: Windows, memory: ProcessMemory, delphi: Delphi, title: str,
                 hwnd: int, last: Optional[date]) -> str:
    """列出能不能核對病人、清單有沒有被過濾。回病歷號(只用來比對,不輸出)。"""
    pid = wintypes.DWORD()
    tid = windows.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    started = time.perf_counter()
    form = next((a for _, a in marked_objects(windows, memory, hwnd, pid.value, tid)
                 if delphi.class_name(a)), 0)
    texts = list(delphi.texts_under(form)) if form else []
    windowed = [(windows.class_of(h), windows.text_of(h), h) for h in windows.find("", hwnd)]
    log(f"[{title}] 元件文字 {len(texts)} 個、子視窗 {len(windowed)} 個,"
        f"耗時 {(time.perf_counter() - started) * 1000:.0f} 毫秒")
    charts = {}
    for where, name, text in ([("元件", n, t) for n, t in texts]
                              + [("子視窗", n, t) for n, t, _ in windowed]):
        match = BANNER_RE.match(text)
        if match:
            charts[f"{where} {name}"] = match.group(1)
        seen = LAST_VISIT_RE.search(text)
        if seen and last:
            same = seen.group(1) == f"{last.year - 1911}{last:%m%d}"
            log(f"  上次門診({where} {name}):與清單最新一筆{'相同' if same else '不同'}")
    log("  病人橫幅:" + ("、".join(charts) or "找不到")
        + ("(內容不一致)" if len(set(charts.values())) > 1 else ""))
    if last:
        for name, text, h in windowed:
            caption = re.sub(r"\s", "", text)
            if caption in CAPTIONS:
                log(f"  子視窗 {name}「{caption}」:{windows.checked(h)}")
        for name, text in texts:
            caption = re.sub(r"\s", "", text)
            if caption in CAPTIONS:
                log(f"  元件 {name}「{caption}」")
    return next(iter(charts.values()), "") if len(set(charts.values())) == 1 else ""


def banner_owners(memory: ProcessMemory, delphi: Delphi) -> None:
    """元件裡找不到橫幅時的線索:記憶體裡有沒有橫幅文字、被哪一種元件指著。不輸出內容。"""
    pattern = re.compile(rb"1\d{6} [^\0]{2,8}\d{1,4}\xb6\x45 ?\d{1,4}\xb8\xb9[^\0]{1,40}[\[(](\d{5,12})[\])]")
    deadline = time.monotonic() + SEARCH_SECONDS
    places, charts = [], set()
    for base, data in memory.blocks():
        for match in pattern.finditer(data):
            charts.add(match.group(1))
            places.append(base + match.start())
    log(f"  線索:記憶體裡有 {len(places)} 份橫幅文字、{len(charts)} 個不同的病歷號")
    owners: collections.Counter[str] = collections.Counter()
    needles = [struct.pack("<I" if memory.ptr == 4 else "<Q", a) for a in places[:12]]
    for base, data in memory.blocks():
        for needle in needles:
            at = data.find(needle)
            while at >= 0 and time.monotonic() < deadline:
                for start in range(at - at % 4, max(-1, at - 0x600), -4):
                    name = delphi.class_name(base + start) if at % 4 == 0 else ""
                    if name:
                        owners[f"{name}+0x{at - start:X}"] += 1
                        break
                at = data.find(needle, at + 1)
    log("  指著它的元件:" + ("、".join(f"{k}×{n}" for k, n in owners.most_common(8)) or "(無)"))


def locate_grid(windows: Windows, memory: ProcessMemory, hwnd: int, pid: int,
                tid: int, search: bool = True) -> tuple[Optional[Delphi], str]:
    """視窗代碼 → 格線物件。先查 Delphi 掛在視窗上的標記,沒有再搜尋記憶體。"""
    for mark, address in marked_objects(windows, memory, hwnd, pid, tid):
        try:
            return Delphi(memory, address), "視窗標記 " + mark
        except ValueError:
            pass
    if not search:
        return None, ""
    kind, deadline = ("<I" if memory.ptr == 4 else "<Q"), time.monotonic() + SEARCH_SECONDS
    needle = struct.pack(kind, hwnd & 0xFFFFFFFF)
    rejected: set[int] = set()     # 物件開頭一定指向類別表;同一個值只查一次
    for base, data in memory.blocks():
        at = data.find(needle)
        while at >= 0:             # 視窗代碼存在物件裡 → 往前找物件開頭
            if time.monotonic() > deadline:
                log(f"搜尋記憶體超過 {SEARCH_SECONDS} 秒,停止")
                return None, ""
            for start in range(at - memory.ptr, max(-1, at - 0x600), -memory.ptr):
                if at % 4:
                    break
                table = struct.unpack_from(kind, data, start)[0]
                if table < 0x10000 or table in rejected:
                    continue
                try:
                    return Delphi(memory, base + start), "搜尋記憶體"
                except ValueError:
                    rejected.add(table)
            at = data.find(needle, at + 1)
    return None, ""


def count_visit_texts(memory: ProcessMemory) -> tuple[int, int]:
    """記憶體裡有幾個「時段診號」字串(ANSI, Unicode)。只數數量。"""
    ansi = re.compile(rb"1\d{6}-\d-\d{2,4}-\d{1,4}\0")
    wide = re.compile(rb"1\0(?:\d\0){6}-\0\d\0-\0(?:\d\0){2,4}-\0(?:\d\0){1,4}\0\0")
    a = w = 0
    for _, data in memory.blocks():
        a += len(ansi.findall(data))
        w += len(wide.findall(data))
    return a, w


def report(cells: dict[int, dict[int, str]], today: date) -> bool:
    visits, problem = parse_visits(cells)
    if problem:
        log(f"結果:讀到 {len(cells)} 列文字,但{problem} → 不能用")
        return False
    log(f"結果:★ 直接讀取成功 ★ 共 {len(visits)} 筆")
    log("")
    log("日期         時段  科別    療程  卡號")
    for v in visits[:40]:
        derm = v.dept.startswith("皮膚科")
        log(f"{v.day.year - 1911}/{v.day:%m/%d}    {SESSIONS.get(v.session, '？')}  "
            f"{'皮膚科' if derm else '別科　'}  {(v.course if derm else '') or '-':<4}  "
            f"{(v.card or '(空白)') if derm else '(不列出)'}")
    advice = decide(visits, today)
    log("")
    log(f"依規則:{'會填卡號 ' + advice.card if advice.card else '不填卡號'}"
        f"{',應按 ' + advice.key if advice.key else ''}({advice.reason})")
    return True


def probe_window(windows: Windows, window: int, today: date) -> bool:
    pid = wintypes.DWORD()
    tid = windows.user.GetWindowThreadProcessId(window, ctypes.byref(pid))
    info = _GuiThreadInfo(cbSize=ctypes.sizeof(_GuiThreadInfo))
    if windows.user.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndFocus:
        log(f"目前焦點元件:{windows.class_of(info.hwndFocus)}")
    grids = windows.find(GRID_CLASS, window)
    log(f"視窗可見:{'是' if windows.user.IsWindowVisible(window) else '否'}　格線數:{len(grids)}")
    try:
        memory = ProcessMemory(windows, pid.value)
    except PermissionError as error:
        log(f"結果:HIS 不允許讀取(錯誤 {error})。若 HIS 是用系統管理員開的,請在 "
            "probe_ditto_memory.cmd 按右鍵 →「以系統管理員身分執行」再試一次。")
        return False
    success = False
    try:
        log(f"HIS 是 {memory.ptr * 8} 位元程式")
        for grid in grids:
            started = time.perf_counter()
            delphi, how = locate_grid(windows, memory, grid, pid.value, tid)
            if delphi is None:
                log("結果:找不到格線物件")
                continue
            log(f"格線物件:用「{how}」找到;"
                f"{'Unicode' if delphi.layout.unicode else 'ANSI(Big5)'} 字串;"
                f"類別 {' → '.join(delphi.ancestry())}")
            try:
                cells = delphi.cells()
            except ValueError as error:
                log(f"讀取格線時停下:{error}")
                cells = {}
            log(f"耗時 {(time.perf_counter() - started) * 1000:.0f} 毫秒")
            if cells:
                success = report(cells, today) or success
                log("")
                visits, _ = parse_visits(cells)
                newest = max((v.day for v in visits), default=today)
                mine = inspect_form(windows, memory, delphi, "醫師上次", window, newest)
                for main_window in windows.find(MAIN_CLASS):
                    if not mine:
                        banner_owners(memory, delphi)
                        mine = " "           # 線索只印一次
                    if windows.pid_of(main_window) == pid.value and windows.user.IsWindowVisible(main_window):
                        other = inspect_form(windows, memory, delphi, "主畫面", main_window, None)
                        log("病人比對:" + ("無法比對" if not mine.strip() or not other else
                                         "同一位" if mine == other else "★不是同一位★"))
            else:
                log("結果:格線裡找不到標準的文字結構")
            if not success:
                log("結構線索:" + ("、".join(delphi.clues()) or "(無)"))
        if not success:
            ansi, wide = count_visit_texts(memory)
            log(f"記憶體裡的時段診號字串:ANSI {ansi} 個、Unicode {wide} 個")
    finally:
        memory.close()
    return success


def read_visits(windows: Windows, window: int) -> list[Visit]:
    """讀一個清單視窗;讀不到或看不懂回空清單。"""
    pid = wintypes.DWORD()
    tid = windows.user.GetWindowThreadProcessId(window, ctypes.byref(pid))
    try:
        memory = ProcessMemory(windows, pid.value)
    except PermissionError:
        return []
    try:
        for grid in windows.find(GRID_CLASS, window):
            delphi, _ = locate_grid(windows, memory, grid, pid.value, tid, search=False)
            if delphi is not None:
                visits, problem = parse_visits(delphi.cells())
                if visits and not problem:
                    return visits
    except ValueError:
        pass
    finally:
        memory.close()
    return []


def list_state(windows: Windows, pid: int, known: list[Visit]) -> str:
    own = [w for w in windows.find(DITTO_CLASS) if windows.pid_of(w) == pid]
    if not own:
        return "清單視窗不存在"
    seen = "看得到" if any(windows.user.IsWindowVisible(w) for w in own) else "藏在背景"
    visits = next(filter(None, (read_visits(windows, w) for w in own)), [])
    if not visits:
        return f"清單視窗{seen},裡面沒有可讀的紀錄"
    same = "(與剛才同一份)" if visits == known else ""
    return f"清單視窗{seen},裡面讀得到 {len(visits)} 筆{same}"


def log_traces(title: str, traces: list[Trace], total: int) -> bool:
    log(title)
    for t in traces[:4]:
        log(f"  {t.form}:日期 {t.dates}/{total},旁邊有卡號 {t.paired}/{total},距離相同 {t.aligned}")
    if not traces:
        log("  完全沒有")
    return any(t.aligned >= max(3, total * 0.7) for t in traces)


def probe_without_opening(windows: Windows) -> int:
    print("\n請選一位【有照光紀錄、這次開 HIS 之後還沒開過他的醫師上次】的病人,"
          "\n把他帶進主畫面,【先不要】開醫師上次,再回來這裡按 Enter。")
    input()
    mains = [w for w in windows.find(MAIN_CLASS) if windows.user.IsWindowVisible(w)]
    if not mains:
        log("結果:找不到 HIS 門診主畫面")
        return 1
    pid = windows.pid_of(mains[0])
    log(f"1. 開清單之前:{list_state(windows, pid, [])}")
    try:
        memory = ProcessMemory(windows, pid)
    except PermissionError as error:
        log(f"結果:HIS 不允許讀取(錯誤 {error}),請用系統管理員身分再試")
        return 1
    try:
        print("正在記下目前的狀態,請稍等幾秒…")
        before, size = [], 0
        for block in memory.blocks():
            size += len(block[1])
            if size > SNAPSHOT_LIMIT:
                log("(HIS 記憶體太大,只記下前面一部分)")
                break
            before.append(block)
        log(f"   記下 {size >> 20} MB(只放在這個程式裡,不寫檔)")

        print("\n>>> 現在請打開「醫師上次」,停在清單上不要關。")
        visits: list[Visit] = []
        until = time.monotonic() + WAIT_SECONDS
        while not visits and time.monotonic() < until:
            time.sleep(0.3)
            for window in windows.find(DITTO_CLASS):
                if windows.pid_of(window) == pid and windows.user.IsWindowVisible(window):
                    visits = read_visits(windows, window)
        if not visits:
            log("結果:等了 3 分鐘沒有讀到清單,停止")
            return 1
        log(f"2. 清單打開:讀到 {len(visits)} 筆")
        # 同一天看兩次會重複算,每個日期只留一筆
        wanted = list({v.day: v for v in visits if v.card and v.course in "123"}.values())[:12]
        if len(wanted) < 3:
            log("結果:這位病人有卡號的療程紀錄太少,請換一位")
            return 1
        print("分析中,約需十幾秒,清單請先開著…")
        preloaded = log_traces(f"3. 開清單【之前】的記憶體(比對 {len(wanted)} 筆):",
                               find_traces(before, wanted), len(wanted))
        before.clear()
        log_traces("   對照:開清單【之後】的記憶體:",
                   find_traces(memory.blocks(), wanted), len(wanted))

        print("\n>>> 現在請按「取消」關閉醫師上次。")
        until = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < until and any(
                windows.user.IsWindowVisible(w) for w in windows.find(DITTO_CLASS)
                if windows.pid_of(w) == pid):
            time.sleep(0.3)
        until = time.monotonic() + 6       # 視窗消失會慢個幾秒,太早看會誤以為還藏在背景
        while time.monotonic() < until and any(
                windows.pid_of(w) == pid for w in windows.find(DITTO_CLASS)):
            time.sleep(0.3)
        log(f"4. 關閉清單之後:{list_state(windows, pid, visits)}")
        log("")
        log("結論:" + ("★ HIS 在開清單之前就有這些紀錄,有機會完全不開 ★" if preloaded else
                       "開清單之前記憶體裡沒有整批紀錄 → 資料是打開清單時才查的"))
    finally:
        memory.close()
    return 0


def main() -> int:
    log("===== 醫師上次 直接讀取探測(只讀)=====")
    log(f"工具{TOOL_VERSION};Python {sys.version.split()[0]} {8 * struct.calcsize('P')} 位元")
    windows = Windows()
    if "--no-open" in sys.argv[1:]:
        return probe_without_opening(windows)
    found = windows.find(DITTO_CLASS)
    # 看得到的優先;關閉後仍留在背景的視窗也試,能讀到就代表不必每次開視窗
    found.sort(key=lambda h: not windows.user.IsWindowVisible(h))
    if not found:
        log("結果:沒有開著的「醫師上次」視窗。請先在 HIS 按 DITTO → 醫師上次,再執行一次。")
        return 1
    results = []
    for number, window in enumerate(found, 1):
        log("")
        log(f"--- 視窗 {number}/{len(found)} ---")
        results.append(probe_window(windows, window, date.today()))
    return 0 if any(results) else 1


def save() -> None:
    here = Path(__file__).resolve().parent
    settings = here.parent / "settings"
    in_repo = here.name == "scripts"      # settings/ 不進 git;單獨複製出去時存在旁邊
    target = (settings if in_repo else here) / OUTPUT_NAME
    try:
        target.parent.mkdir(exist_ok=True)
        target.write_text("\n".join(_LINES) + "\n", encoding="utf-8")
        print(f"\n>>> 結果已存到:{target}\n>>> 核對無誤後,把這個檔傳給 Claude。")
    except OSError as error:
        print(f"\n[寫檔失敗] {error}\n請直接複製上面的內容。")


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except Exception:
        log(traceback.format_exc())
    save()
    sys.exit(code)
