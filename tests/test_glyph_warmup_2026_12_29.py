"""開程式先把中文字的字形準備好（使用者 2026-12-29「開程式和第一次打開各頁更快」）。"""
import json
import subprocess
import sys
import tkinter as tk
from tkinter import ttk

import pytest

from _main_sources import SRC
from cmuh_common import glyph_warmup
from cmuh_common.glyph_warmup import Font, Letters

SMALL, BIG = Font("Microsoft JhengHei UI", 17, False), Font("Microsoft JhengHei UI", 27, True)


def _saved(letters: Letters) -> None:
    letters._save()


def test_letters_come_back_and_nothing_can_be_read_from_the_file(tmp_path):
    path = tmp_path / "letters.json"
    letters = Letters(str(path))
    assert letters.pages == {} and letters.wanted("總覽", True) == []
    letters.pages = {"總覽": {SMALL: "一上午"}, "小工具": {SMALL: "上具午小", BIG: "工"}, "設定": {SMALL: "具定"}}
    _saved(letters)
    again = Letters(str(path))
    assert again.wanted("總覽", True) == [(SMALL, "一上午")]
    assert again.wanted("總覽", False) == [(SMALL, "具小"), (BIG, "工"), (SMALL, "定")]      # 已經畫過的不再畫


@pytest.mark.parametrize("text", ["", "{", "[]", "3", '{"總覽": [["字型", 17, false]]}', '{"總覽": [["字型", -3, false, "字"]]}',
                                  '{"總覽": [["字型", 99999, false, "字"]]}', '{"總覽": [[1, 17, false, "字"]]}', '{"總覽": 5}'])
def test_a_broken_file_is_ignored(tmp_path, text):
    path = tmp_path / "letters.json"
    path.write_text(text, encoding="utf-8")
    assert all(not page for page in Letters(str(path)).pages.values())


def test_the_same_page_is_not_written_again(tmp_path):
    letters = Letters(str(tmp_path / "letters.json"))
    assert letters.keep("總覽", {SMALL: "上午"}) is True
    assert letters.keep("總覽", {SMALL: "上午"}) is False
    assert letters.keep("總覽", {}) is False                    # 什麼都沒看到不算
    assert letters.keep("總覽", {SMALL: "下午"}) is True


def test_only_what_the_program_shows_is_remembered(tk_root):
    frame = ttk.Frame(tk_root)
    ttk.Label(frame, text="門診門診", font=("Microsoft JhengHei UI", 12)).pack()
    tk.Label(frame, text="標題", font=("Microsoft JhengHei UI", -27, "bold")).pack()
    canvas = tk.Canvas(frame)
    canvas.create_text(5, 5, text="畫布", font=("Microsoft JhengHei UI", -20))
    typed = ttk.Entry(frame)
    typed.insert(0, "病")
    note = tk.Text(frame, font=("Microsoft JhengHei UI", -19))
    note.insert("1.0", "範本")
    table = ttk.Treeview(frame)
    table.insert("", "end", text="歷")
    window = tk.Toplevel(frame)
    window.withdraw()
    tk.Label(window, text="另窗").pack()
    left_out = ttk.Frame(frame)
    ttk.Label(left_out, text="別頁").pack()
    try:
        page = glyph_warmup.seen(frame, [left_out])
        assert set("".join(page.values())) == set("門診標題畫布")
        assert page[Font("Microsoft JhengHei UI", 27, True)] == "".join(sorted("標題"))
        assert page[Font("Microsoft JhengHei UI", round(12 * float(tk_root.tk.call("tk", "scaling"))), False)] == "".join(sorted("門診"))
        assert set("".join(glyph_warmup.seen(frame, [left_out], ready_made=True).values())) == set("門診標題畫布範本")
    finally:
        frame.destroy()


def test_together_joins_the_letters_of_each_font():
    assert glyph_warmup.together({SMALL: "上"}, {SMALL: "上午", BIG: "大"}) == {SMALL: "上午", BIG: "大"}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 的字形")
def test_the_letters_are_drawn_and_a_failure_changes_nothing(monkeypatch, tmp_path):
    assert glyph_warmup.warm([(SMALL, "一二三四五"), (BIG, "六")]) == 6
    letters = Letters(str(tmp_path / "letters.json"))
    letters.pages = {"總覽": {SMALL: "一"}}
    monkeypatch.setattr(glyph_warmup, "warm", lambda *_: 1 / 0)
    thread = glyph_warmup.start(letters, "總覽", first=True)
    assert thread is not None
    thread.join(30)
    assert not thread.is_alive()


def test_the_screen_is_set_up_before_the_first_letter_is_drawn():
    """碰過螢幕以後 Windows 就不准再改縮放，125 % 以上的螢幕會整個模糊。"""
    text = (SRC / "main.py").read_text(encoding="utf-8")
    assert text.index("    _set_dpi_first()") < text.index("_glyph_warmup.start(")
    before = text[:text.index("    _set_dpi_first()")]
    assert "tk.Tk(" not in before and "GetDC" not in before


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 的視窗")
def test_drawing_letters_keeps_the_screen_setting():
    code = ("import ctypes, sys, json; sys.path.insert(0, sys.argv[1])\n"
            "from cmuh_common import glyph_warmup, platform_win\n"
            "u = ctypes.windll.user32; u.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p\n"
            "u.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]\n"
            "how = lambda: u.GetAwarenessFromDpiAwarenessContext(u.GetThreadDpiAwarenessContext())\n"
            "platform_win.set_dpi_awareness(); first = how()\n"
            "glyph_warmup.warm([(glyph_warmup.Font('Microsoft JhengHei UI', 17, False), '一')])\n"
            "platform_win.set_dpi_awareness(); print(json.dumps([first, how()]))\n")
    out = subprocess.run([sys.executable, "-c", code, str(SRC)], capture_output=True, text=True, timeout=120, check=True)
    first, after = json.loads(out.stdout.splitlines()[-1])
    assert first == after and first > 0


def test_the_first_picture_needs_no_network_packages():
    """連線套件和掛號視窗都等視窗打開以後才載入，開程式才快。"""
    code = ("import sys; sys.path.insert(0, sys.argv[1])\n"
            "from cmuh_common import deps_runtime; deps_runtime.ensure_dependencies = lambda *_, **__: None\n"          # 缺件檢查有紀錄時不會載入套件
            "import main\n"
            "print([name for name in ('requests', 'urllib3', 'bs4', 'selenium', 'main_window.booking_dialog') if name in sys.modules])\n")
    out = subprocess.run([sys.executable, "-c", code, str(SRC)], capture_output=True, text=True, timeout=120)
    assert out.stdout.splitlines()[-1:] == ["[]"], out.stderr[-2000:]
