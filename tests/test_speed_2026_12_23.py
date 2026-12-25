"""開程式和換頁的速度：不量時間（每台電腦不同），只看會拖慢的做法有沒有回來。"""
import subprocess
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path

from cmuh_common import ui_theme as theme, ui_widgets
from main_window import shuttle_page

SRC = str(Path(__file__).resolve().parents[1] / "src")


def test_the_updater_loads_the_network_library_only_when_it_connects():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from cmuh_common import updater; assert 'requests' not in sys.modules;"
            "import requests; assert updater.requests is requests; assert not hasattr(updater, 'nothing')")
    subprocess.run([sys.executable, "-c", code, SRC], check=True, timeout=60)


def test_a_whole_page_card_is_not_tiled_from_a_button_sized_picture(tk_root):
    ui_widgets.install(tk.Toplevel(tk_root))             # 從哪個視窗裝上都一樣
    pictures = tk_root._ui_widget_images.kept
    large = [p for p in pictures if p.width() >= 400 and p.height() >= 300]
    assert len(large) == 3                              # 卡片、可以點的卡片（平常、滑鼠指到）
    assert sum(p.width() * p.height() for p in pictures) < 1_500_000


def test_the_shuttle_page_is_drawn_once_after_the_sizes_settle(tk_root, monkeypatch):
    page = shuttle_page.ShuttlePage(tk_root, theme.Fonts(tk_root, 1.0), lambda: datetime(2026, 12, 23, 10, 0))
    tk_root.update_idletasks()
    drawn = []
    monkeypatch.setattr(page, "show", lambda: drawn.append(1))
    page._soon()
    tk_root.update_idletasks()
    assert drawn == []                                  # 還沒打開，也不知道會多大：不畫
    page._ahead = 1200, 800                             # 閒置時先準備好的頁
    for _ in range(4):
        page._soon()
    tk_root.update_idletasks()
    assert drawn == [1]
    page._soon()
    page.destroy()                                      # 等著要畫的那一次也要取消
    tk_root.update_idletasks()
    assert drawn == [1]
