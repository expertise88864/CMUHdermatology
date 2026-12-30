# -*- coding: utf-8 -*-
"""開程式時先在背景請 Windows 把畫面會用到的中文字畫好，之後打開每一頁就不必等。

微軟正黑體每個「字 × 字級」第一次出現，Windows 要約 1.7 毫秒才算得出字形，而且是在介面那條執行緒裡等；
一頁有 50–200 個新字，第一次打開就停 0.1–0.4 秒。算好的字形 Windows 自己記著，所以先畫一次（畫在記憶體裡，看不到）。

要畫哪些字：每一頁打開過之後，把那一頁用到的字型和字記下來（`Letters`），下次開程式照著畫。螢幕縮放、
醫師名單、文字改了，下次自然跟著變。檔案裡只有排好順序、不重複的單字，看不出原本寫什麼；使用者打的字不記。

只是準備：沒有檔案、字型不同、任何一步失敗，都只是和以前一樣慢，畫面不會不同。
"""
from __future__ import annotations

import ctypes
import json
import logging
import os
import threading
import time
import tkinter as tk
from collections.abc import Collection, Iterable
from ctypes import wintypes
from tkinter import ttk
from typing import NamedTuple

from cmuh_common.atomic_io import atomic_write_json

FILE = "cache_glyphs.json"
_AT_ONCE = 4                # 一次畫幾個字；少一點，介面要用同一個字型時不會等太久
_MOST = 4000                # 一頁最多記幾個字，檔案壞了也不會畫個沒完
_kept: list[tuple[int, int, int]] = []        # 留著，Windows 才不會把字形丟掉


class Font(NamedTuple):
    family: str
    height: int             # 像素
    bold: bool


# ── 畫 ──────────────────────────────────────────────────────────────
def _api() -> tuple[ctypes.WinDLL, ctypes.WinDLL]:
    gdi, user = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
    handle, number = ctypes.c_void_p, ctypes.c_int
    for name, result, takes in (
            ("CreateCompatibleDC", handle, [handle]), ("SelectObject", handle, [handle, handle]),
            ("CreateFontW", handle, [number] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR]),
            ("CreateCompatibleBitmap", handle, [handle, number, number]),
            ("TextOutW", wintypes.BOOL, [handle, number, number, wintypes.LPCWSTR, number]),
            ("GdiFlush", wintypes.BOOL, [])):
        call = getattr(gdi, name)
        call.restype, call.argtypes = result, takes
    user.GetDC.restype, user.GetDC.argtypes = handle, [handle]
    user.ReleaseDC.argtypes = [handle, handle]
    return gdi, user


def warm(wanted: Iterable[tuple[Font, str]], rest: float = 0.0) -> int:
    """每種字型各畫一次這些字；回傳畫了幾個。"""
    gdi, user = _api()
    screen, done = user.GetDC(None), 0
    try:
        for font, text in wanted:
            dc = gdi.CreateCompatibleDC(screen)
            sheet = gdi.CreateCompatibleBitmap(screen, font.height * (_AT_ONCE + 1), font.height * 2)
            # 參數要和 Tk 建字型時相同（tkWinFont.c），Windows 才認得是同一個
            made = gdi.CreateFontW(-font.height, 0, 0, 0, 700 if font.bold else 400, 0, 0, 0, 1, 4, 0, 0, 2, font.family)
            if not (dc and sheet and made):
                break
            gdi.SelectObject(dc, sheet)
            gdi.SelectObject(dc, made)
            _kept.append((dc, sheet, made))
            for at in range(0, len(text), _AT_ONCE):
                part = text[at:at + _AT_ONCE]
                gdi.TextOutW(dc, 0, 0, part, len(part))
                gdi.GdiFlush()
                done += len(part)
                if rest:
                    time.sleep(rest)         # 讓介面先用
    finally:
        user.ReleaseDC(None, screen)
    return done


# ── 記得上次用到哪些字 ──────────────────────────────────────────────
Page = dict[Font, str]


def _page(rows: object) -> Page:
    """檔案裡的一頁；不合規格的整頁不要。"""
    page: Page = {}
    if isinstance(rows, list):
        for row in rows:
            family, height, bold, text = row
            if not (isinstance(family, str) and 0 < len(family) < 32 and type(height) is int and 0 < height < 200 and type(bold) is bool and isinstance(text, str)):
                raise ValueError("不認得的字型")
            page[Font(family, height, bold)] = text[:_MOST]
    return page


class Letters:
    """每一頁用到哪些字，存在 `path`。"""

    def __init__(self, path: str) -> None:
        self._path, self._lock = path, threading.Lock()
        self.pages: dict[str, Page] = {}
        try:
            with open(path, encoding="utf-8") as file:
                self.pages = {str(title): _page(rows) for title, rows in json.load(file).items()}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, AttributeError):
            logging.info("[字形] 上次的紀錄不能用，重新記", exc_info=True)

    def wanted(self, home: str, first: bool) -> list[tuple[Font, str]]:
        """`first`：總覽要用的；不然是其他頁還多用到的。"""
        page = self.pages.get(home, {})
        if first:
            return list(page.items())
        done, more = {font: set(text) for font, text in page.items()}, []
        for title, other in self.pages.items():
            for font, text in other.items() if title != home else ():
                known = done.setdefault(font, set())
                if new := "".join(one for one in text if one not in known):
                    known.update(new)
                    more.append((font, new))
        return more

    def keep(self, title: str, page: Page) -> bool:
        """這一頁現在用到的；和上次一樣就不寫檔。寫檔在另一條執行緒。"""
        with self._lock:
            if not page or self.pages.get(title) == page:
                return False
            self.pages = {**self.pages, title: page}
        threading.Thread(target=self._save, name="GlyphList", daemon=True).start()
        return True

    def _save(self) -> None:
        with self._lock:
            rows = {title: [[*font, text] for font, text in page.items()] for title, page in self.pages.items()}
            try:
                atomic_write_json(self._path, rows, indent=None)
            except Exception:  # noqa: BLE001 — 下次再存
                logging.debug("[字形] 沒有存成", exc_info=True)


def seen(window: tk.Misc, skip: Collection[tk.Misc] = (), ready_made: bool = False) -> Page:
    """這個元件底下看得到的字，照字型分開。`skip`：這幾個元件底下不看。

    `ready_made`：文字框裡的也算。只能在剛建好、還沒有人能打字的時候用，那時只有程式放的範本。"""
    call, scaling = window.tk.call, float(window.tk.call("tk", "scaling"))
    fonts: dict[str, Font] = {}
    found: dict[Font, set[str]] = {}

    def font_of(name: str) -> Font:
        if name not in fonts:
            size, options = 0, window.tk.splitlist(call("font", "actual", name))
            told = dict(zip(map(str, options[::2]), options[1::2], strict=False))
            try:
                asked = window.tk.splitlist(call("font", "configure", name))
                size = int(dict(zip(map(str, asked[::2]), asked[1::2], strict=False))["-size"])
            except tk.TclError:                 # 直接寫「字型 大小」的
                size = int(window.tk.splitlist(name)[1])
            fonts[name] = Font(str(told["-family"]), -size if size < 0 else round(size * scaling), str(told["-weight"]) == "bold")
        return fonts[name]

    def add(name: object, text: object) -> None:
        if str(name) and text:
            found.setdefault(font_of(str(name)), set()).update(one for one in str(text) if one.isprintable())

    def look(widget: tk.Misc) -> None:
        if any(widget is one for one in skip):
            return
        try:
            if isinstance(widget, tk.Canvas):
                for item in widget.find_all():
                    if widget.type(item) == "text":
                        add(widget.itemcget(item, "font"), widget.itemcget(item, "text"))
            elif isinstance(widget, tk.Text):
                if ready_made:
                    add(widget.cget("font"), widget.get("1.0", "end"))
            elif isinstance(widget, (ttk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.LabelFrame)):
                own = str(widget.cget("font")) if isinstance(widget, ttk.Label) else ""
                style = str(widget.cget("style")) or widget.winfo_class()
                add(own or call("ttk::style", "lookup", f"{style}.Label" if isinstance(widget, ttk.LabelFrame) else style, "-font") or "TkDefaultFont", widget.cget("text"))
            elif isinstance(widget, (tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton, tk.Menubutton)):
                add(widget.cget("font"), widget.cget("text"))
        except (tk.TclError, ValueError, IndexError, KeyError):
            pass                                # 少記一個元件沒關係
        for child in widget.winfo_children():
            if not isinstance(child, tk.Toplevel):
                look(child)

    look(window)
    return {font: "".join(sorted(text))[:_MOST] for font, text in found.items() if 0 < font.height < 200}


def together(one: Page, other: Page) -> Page:
    return {font: "".join(sorted(set(one.get(font, "")) | set(other.get(font, "")))) for font in {**one, **other}}


# ── 開程式時 ─────────────────────────────────────────────────────────
def start(letters: Letters, home: str, first: bool, rest: float = 0.0) -> threading.Thread | None:
    """`first`：總覽的字，載入程式的同時先畫，那時沒有人在等字型；其他頁的等視窗打開以後才慢慢畫。

    全部一開始就畫反而更慢：Windows 一次只替一個人算字形，介面要排在後面（量過，視窗晚 0.8 秒）。
    呼叫之前要先設好螢幕縮放（`set_dpi_awareness`）：這裡一碰到螢幕，Windows 就不准再改。"""
    def work() -> None:
        try:
            warm(letters.wanted(home, first), rest)
        except Exception:  # noqa: BLE001 — 只是準備，失敗就照舊
            logging.debug("[字形] 先準備失敗", exc_info=True)

    if os.name != "nt":
        return None
    thread = threading.Thread(target=work, name="GlyphWarmup", daemon=True)
    thread.start()
    return thread
