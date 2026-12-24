"""開一個乾淨的瀏覽器小視窗，把字填進院方網頁的空格。

用 Windows 的輔助功能介面（報讀軟體用的 IAccessible）直接設定空格的內容：不模擬鍵盤、不動滑鼠，視窗在不在最前面都一樣，
填完讀回來核對。網址和每一格的名稱都要對，差一項就整張不填。只填空格；「我不是機器人」和送出一律由使用者自己按。

瀏覽器用無痕模式和臨時的使用者資料夾，視窗關掉就刪。院方表單送出時會把證號放在網址，這樣才不會留在這台電腦的瀏覽紀錄。

主程式以系統管理員身分執行，瀏覽器會自己改回一般身分重開。所以臨時資料夾不可以用 `tempfile.mkdtemp`：它只准管理員進去，
瀏覽器一開就結束，沒有任何視窗（2026-12-24 診間實機，關掉 UAC 的電腦測不出來）。叫起來不算打開，看到視窗才算。
"""
from __future__ import annotations

import ctypes
import glob
import logging
import os
import secrets
import shutil
import subprocess
import tempfile
import time
import winreg
from collections.abc import Callable, Iterator, Sequence
from ctypes import wintypes
from typing import Any

import psutil
import pywintypes
import win32gui
import win32process

_BROWSERS = (("msedge.exe", "--inprivate"), ("chrome.exe", "--incognito"))
_FOLDER = "cmuh_form_"
_VT_I4, _VT_DISPATCH = 3, 9
_ROLE_PAGE, _ROLE_TEXT, _READ_ONLY, _CLIENT = 15, 42, 0x40, 0xFFFFFFFC
_HRESULT, _P = ctypes.c_long, ctypes.c_void_p


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Variant(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("_r", ctypes.c_ushort * 3), ("value", ctypes.c_longlong), ("_more", ctypes.c_longlong)]


_IACCESSIBLE = _Guid(0x618736E0, 0x3C3D, 0x11CF, (ctypes.c_ubyte * 8)(0x81, 0x0C, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71))
_SELF = _Variant(vt=_VT_I4)


def _dll(name: str) -> Any:
    return ctypes.WinDLL(name, use_last_error=True)


class _Node:
    """一個 IAccessible 物件；`release` 之後不能再用（Python 回收時也會放掉）。"""

    def __init__(self, pointer: int) -> None:
        self._pointer = pointer

    def __del__(self) -> None:
        pointer, self._pointer = self._pointer, 0
        if pointer:
            self._method(2, ctypes.c_ulong, pointer=pointer)()

    def _method(self, index: int, result: Any, *kinds: Any, pointer: int = 0) -> Callable[..., int]:
        this = pointer or self._pointer
        table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(_P)))[0]
        function = ctypes.WINFUNCTYPE(result, _P, *kinds)(table[index])
        return lambda *values: function(this, *values)

    def children(self) -> list[_Node]:
        count = ctypes.c_long()
        if self._method(8, _HRESULT, ctypes.POINTER(ctypes.c_long))(ctypes.byref(count)) or not 0 < count.value < 5000:
            return []
        found, got = (_Variant * count.value)(), ctypes.c_long()
        _dll("oleacc").AccessibleChildren(_P(self._pointer), ctypes.c_long(0), count, found, ctypes.byref(got))
        nodes = []
        for one in found[:got.value]:
            if one.vt == _VT_DISPATCH and one.value:
                item = _P()
                raw = _Node(one.value)
                if not raw._method(0, _HRESULT, _P, _P)(ctypes.byref(_IACCESSIBLE), ctypes.byref(item)) and item.value:
                    nodes.append(_Node(item.value))
        return nodes

    def _number(self, index: int) -> int:
        out = _Variant()
        failed = self._method(index, _HRESULT, _Variant, _P)(_SELF, ctypes.byref(out))
        return 0 if failed or out.vt != _VT_I4 else out.value & 0xFFFFFFFF

    def is_box(self) -> bool:
        """可以打字的空格。"""
        return self._number(13) == _ROLE_TEXT and not self._number(14) & _READ_ONLY

    def _words(self, index: int) -> str:
        out = _P()
        if self._method(index, _HRESULT, _Variant, _P)(_SELF, ctypes.byref(out)) or not out.value:
            return ""
        words = ctypes.wstring_at(out.value)
        _dll("oleaut32").SysFreeString(out)
        return words

    def name(self) -> str:
        """網頁上寫在這一格旁邊或裡面的說明。"""
        return self._words(10)

    def text(self) -> str:
        """這一格的內容；網頁本身的則是網址。"""
        return self._words(11)

    def write(self, words: str) -> bool:
        oleaut = _dll("oleaut32")
        oleaut.SysAllocString.restype = _P
        text = _P(oleaut.SysAllocString(ctypes.c_wchar_p(words)))
        try:
            return self._method(27, _HRESULT, _Variant, _P)(_SELF, text) == 0
        finally:
            oleaut.SysFreeString(text)

    def boxes(self, address: str, inside: bool = False, deep: int = 0) -> Iterator[_Node]:
        """`address` 這個網頁裡有名稱的空格，照網頁上的順序；網址列和別的網頁都不算。"""
        if inside and self.is_box() and self.name():
            yield self
        elif deep < 40:
            if self._number(13) == _ROLE_PAGE:
                inside = self.text().startswith(address)
            for child in self.children():
                yield from child.boxes(address, inside, deep + 1)


def _browsers() -> list[tuple[str, str]]:
    """裝了的瀏覽器：(執行檔, 無痕模式的參數)。先用 Edge，每台 Windows 都有。

    以系統管理員身分執行時，只認整台電腦共用的登記：使用者自己的那一份，一般程式就能改成別的執行檔。
    """
    everyone, found = winreg.HKEY_LOCAL_MACHINE, []
    places = (everyone,) if ctypes.windll.shell32.IsUserAnAdmin() else (winreg.HKEY_CURRENT_USER, everyone)
    for name, private in _BROWSERS:
        for root in places:
            try:
                path = winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}")
            except OSError:
                continue
            if path and os.path.isfile(path.strip('"')):
                found.append((path.strip('"'), private))
                break
    return found


def _using(folder: str) -> list[psutil.Process]:
    """用這個臨時資料夾的瀏覽器程序；使用者自己開的瀏覽器不會算進來。

    先看名稱、只對瀏覽器問命令列：每個程序都問的話，一次要兩秒（2026-12-24 量）。
    """
    found = []
    for one in psutil.process_iter(["name"]):
        if (one.info["name"] or "").lower() in ("msedge.exe", "chrome.exe"):
            try:
                if any(folder in part for part in one.cmdline()):
                    found.append(one)
            except psutil.Error:
                pass
    return found


def _browser_windows() -> list[int]:
    found: list[int] = []

    def look(window: int, _more: Any) -> bool:
        if win32gui.IsWindowVisible(window) and win32gui.GetClassName(window) == "Chrome_WidgetWin_1" and win32gui.GetWindowText(window):
            found.append(window)
        return True

    win32gui.EnumWindows(look, None)
    return found


def sweep() -> None:
    """主程式先關掉時沒刪到的臨時資料夾；還開著的不動。"""
    for folder in glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), f"{_FOLDER}*")):
        if not _using(os.path.basename(folder)):
            shutil.rmtree(folder, ignore_errors=True)


class FormWindow:
    """一個瀏覽器小視窗。用法：`open` → `fill` → 使用者自己操作 → `wait_and_clean`。都要在背景執行緒做。"""

    def __init__(self) -> None:
        self._folder = ""
        self.unwanted = False                   # 使用者先關掉對話框了：還沒填的就不填
        self._before: set[int] = set()          # 不用臨時資料夾時，開之前就有的瀏覽器視窗

    def open(self, address: str, size: tuple[int, int], place: tuple[int, int]) -> bool:
        """看到視窗才回 True。先用臨時資料夾開；每種瀏覽器都開不成，才用平常的瀏覽器開無痕視窗。"""
        sweep()
        browsers = _browsers()
        for program, private in browsers:
            if self.unwanted:
                return False
            self._folder = os.path.join(tempfile.gettempdir(), _FOLDER + secrets.token_hex(8))
            os.mkdir(self._folder)              # 權限照上一層資料夾，瀏覽器改回一般身分也進得去
            if self._start([program, f"--user-data-dir={self._folder}", private, "--no-first-run", "--no-default-browser-check",
                            "--force-renderer-accessibility", f"--window-size={size[0]},{size[1]}",
                            f"--window-position={place[0]},{place[1]}", f"--app={address}"]):
                return True
            self.close()
        for program, private in browsers:
            if self.unwanted:
                return False
            self._before = set(_browser_windows())
            if self._start([program, private, "--new-window", address]):
                return True
        return False

    def _start(self, command: list[str]) -> bool:
        name, own = os.path.basename(command[0]), "臨時資料夾" if self._folder else "平常的瀏覽器"
        try:
            started = subprocess.Popen(command, close_fds=True)
        except OSError as error:
            logging.warning("[院方網頁] %s（%s）叫不起來：%s", name, own, type(error).__name__)
            return False
        if self._appeared():
            logging.info("[院方網頁] %s（%s）視窗已出現", name, own)
            return True
        logging.warning("[院方網頁] %s（%s）沒有出現視窗，結束碼 %s，程序 %d 個", name, own, started.poll(), len(self._processes()))
        return False

    def _appeared(self, seconds: float = 15, gone: float = 5) -> bool:
        """等視窗出現並放到最前面。瀏覽器會自己結束再重開，所以 `gone` 秒之後還沒有程序才算開不成。"""
        begin = time.monotonic()
        while (waited := time.monotonic() - begin) < seconds and not self.unwanted:
            if windows := self._windows():
                try:
                    win32gui.SetForegroundWindow(windows[0])
                except pywintypes.error:
                    pass                        # 別的程式正在最前面；視窗還是開著
                return True
            if self._folder and waited > gone and not self._processes():
                return False
            time.sleep(0.2)
        return False

    def _processes(self) -> list[psutil.Process]:
        return _using(self._folder) if self._folder else []

    def _windows(self) -> list[int]:
        if not self._folder:
            return [one for one in _browser_windows() if one not in self._before]
        mine = {one.pid for one in self._processes()}
        return [one for one in _browser_windows() if win32process.GetWindowThreadProcessId(one)[1] in mine]

    def _boxes(self, address: str) -> list[_Node]:
        for window in self._windows():
            pointer = _P()
            if not _dll("oleacc").AccessibleObjectFromWindow(wintypes.HWND(window), wintypes.DWORD(_CLIENT), ctypes.byref(_IACCESSIBLE),
                                                            ctypes.byref(pointer)) and pointer.value:
                if found := list(_Node(pointer.value).boxes(address)):
                    return found
        return []

    def fill(self, address: str, words: Sequence[tuple[str, str]], seconds: float = 25) -> bool:
        """`words` 是（這一格名稱裡要有的字, 要填的字）。等空格出現，數目和名稱都對才填，再讀回來核對。

        只填用臨時資料夾開的視窗。平常的瀏覽器分不出哪個視窗是這裡開的，可能填到使用者自己開的另一張，所以不填。
        """
        if not self._folder:
            return False
        ole = ctypes.OleDLL("ole32")
        ole.CoInitializeEx(None, 0)
        try:
            end = time.monotonic() + seconds
            while time.monotonic() < end and not self.unwanted:
                done = self._try(address, words)
                if done is not None:
                    return done and not self.unwanted       # 填到一半才關掉對話框的，也算沒填，網頁會一起關掉
                time.sleep(0.3)
            return False
        finally:
            ole.CoUninitialize()

    def _try(self, address: str, words: Sequence[tuple[str, str]]) -> bool | None:
        boxes = self._boxes(address)
        if len(boxes) != len(words) or not all(label in box.name() for box, (label, _word) in zip(boxes, words, strict=True)):
            return None
        done = all([not self.unwanted and box.write(word) for box, (_label, word) in zip(boxes, words, strict=True)])
        time.sleep(0.3)
        return done and all(box.text() == word for box, (_label, word) in zip(boxes, words, strict=True))

    def wait_and_clean(self) -> None:
        while self._processes():
            time.sleep(2)
        self.clean()

    def close(self) -> None:
        for one in self._processes():
            try:
                one.kill()
            except psutil.Error:
                pass
        time.sleep(0.5)
        self.clean()

    def clean(self) -> None:
        folder, self._folder = self._folder, ""
        for _again in range(5):
            if not folder or not os.path.isdir(folder):
                return
            shutil.rmtree(folder, ignore_errors=True)
            time.sleep(0.4)
        logging.warning("[院方網頁] 臨時資料夾沒有刪乾淨")
