"""總覽的新樣子（使用者 2026-12-24）：顏色少、止掛與達門檻用標籤、熱鍵說明在左邊。"""
import tkinter as tk

import pytest
from test_calendar_view_2026_12_22 import _draw

from cmuh_common import ui_theme as theme
from main_window import hotkey_status
from main_window.calendar_view import Day, Row
from main_window.hotkey_status import HotkeyStatus
from main_window.sidebar import Sidebar

KEYS = "F1–F3 照光　F4 醫令　F6 診斷碼　F7 門診動態　F8 輸入　F9 腫瘤　F10 切片　F11 完成　F12 中止"


def _texts(view, tag="all"):
    return {view.itemcget(i, "text"): i for i in view.find_withtag(tag) if view.type(i) == "text"}


# ── 每一列的輕重 ─────────────────────────────────────────────────────
def test_only_full_clinics_get_a_label_and_what_can_be_booked_is_black(tk_root):
    rows = (Row("甲", "101", "31人", "normal"), Row("乙", "102", "55人", "alert", short_of=3),
            Row("丙", "103", "60人", "full"), Row("丁", "104", "60人(止掛)", "full"))
    view = _draw(tk_root, rows, 1600, 1400)
    ink = {text: view.itemcget(item, "fill") for text, item in _texts(view, "day0_3").items()}
    assert (ink["甲"], ink["乙"], ink["丙"], ink["丁"]) == (theme.INK, theme.INK, theme.INK, theme.QUIET)
    assert ink["差 3 人"] == ink["55"] == theme.NEAR.ink
    fills = [view.itemcget(i, "fill") for i in view.find_withtag("day0_3") if view.type(i) == "rectangle"]
    assert fills.count(theme.LIMIT_TAG.fill) == fills.count(theme.FULL_TAG.fill) == 1
    assert ink["達門檻"] == theme.LIMIT_TAG.ink and ink["止掛"] == theme.FULL_TAG.ink


@pytest.mark.parametrize("rows, said", [
    ((Row("甲", "", "31人", "normal"), Row("乙", "", "60人", "full"), Row("丙", "", "60人(止掛)", "full"),
      Row("丁", "", "休診", "dayoff")), "2 診可掛"),
    ((Row("甲", "", "60人(止掛)", "full"), Row("乙", "", "已額滿", "full")), "都滿了"),
    ((Row("甲", "", "31人", "normal"), Row("乙", "", "60人(止掛)", "full", old=True)), ""),
    ((Row("甲", "", "暫無資料", "normal"),), ""), ((Row("甲", "", "休診", "dayoff"),), ""), ((), "")])
def test_the_day_counts_open_clinics_only_when_it_is_sure(rows, said):
    assert Day("12/25", "週五", sessions=(rows, (), ())).summary() == said


# ── 熱鍵說明和訊息在左邊 ─────────────────────────────────────────────
@pytest.fixture
def bar(tk_root):
    window = tk.Toplevel(tk_root)
    window.maxsize(3000, 3000)                      # 測試機的螢幕只有 1024×768
    fonts = theme.Fonts(window)
    texts = tuple(tk.StringVar(window, t) for t in ("今日(12/22 週二) 值班:", "許若晴", "林書宇"))
    side = Sidebar(window, fonts, lambda _t: None, (texts, texts), tk.StringVar(window, "v2026.12.24.1"))
    side.pack(side="left", fill="y")
    side.show_keys(KEYS)
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))

    def at(height, narrow=False):
        window.geometry(f"{fonts.px(400)}x{fonts.px(height)}+0+0")
        side.arrange(narrow)
        window.update()
        return side

    yield at
    window.destroy()


def test_the_keys_are_listed_when_there_is_room(bar):
    side = bar(700)
    assert side._keys.winfo_ismapped() and len(side._keys.pairs) == 9
    assert side._keys.bbox("all")[2] <= side._fonts.px(side.WIDE - 20) + 6
    assert side.shuttle.winfo_y() >= side.nav.winfo_y() + side.nav.winfo_height()       # 沒有擠到別的東西


@pytest.mark.parametrize("height, narrow", [(480, False), (700, True)])
def test_the_keys_appear_when_pointed_at_when_there_is_no_room(bar, height, narrow):
    side = bar(height, narrow)
    assert not side._keys.winfo_ismapped() and side._keys_popup is None
    side._hotkey.event_generate("<Enter>", x=5, y=5)
    side.update()
    popup = side._keys_popup
    assert popup.pairs == side._keys.pairs and popup.winfo_x() >= 0
    assert popup.winfo_y() >= 0 and popup.winfo_y() + popup.winfo_height() <= side._hotkey.winfo_y() + 1
    side._hotkey.event_generate("<Leave>", x=5, y=5)                 # 只是移到「熱鍵可用」那幾個字上
    assert side._keys_popup is popup
    side._hotkey.event_generate("<Leave>", x=5, y=-3)
    assert side._keys_popup is None


def test_a_message_does_not_push_the_duty_names_around(bar):
    side = bar(700)
    before = side._duty_box.winfo_y()
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用", "內容已複製到剪貼簿！"))
    side.update()
    assert side._hint.winfo_ismapped() and side._duty_box.winfo_y() == before
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))
    side.update()
    assert not side._hint.winfo_ismapped()


@pytest.mark.parametrize("text, said", [
    ("狀態: 閒置（最新更新: 10:00:00）", ""), ("狀態: 整理人數 3/20 (甲)", ""), ("狀態: F2 - 執行中...", ""),
    ("狀態: 熱鍵註冊成功 (1920x1080)，等待指令...", ""), ("狀態: 內容已複製到剪貼簿！", "內容已複製到剪貼簿！"),
    ("狀態: F2 - 操作未完成，請檢查畫面", "F2 - 操作未完成，請檢查畫面")])
def test_only_news_is_repeated_beside_the_hotkeys(text, said):
    assert hotkey_status.message(text) == said


def test_a_problem_matters_more_than_a_message(monkeypatch):
    monkeypatch.setattr(hotkey_status, "_last_skip", None)

    def shown(**given):
        return hotkey_status.describe(**{"loading": False, "failed": "", "disabled": "", "running": "", "said": "已複製"} | given)

    assert shown().hint == "已複製" and shown(disabled="院外模式").hint == "已複製"
    assert "已複製" not in shown(failed="x").hint + shown(running="F2").hint + shown(loading=True).hint
    assert shown(disabled="院外模式", said="").hint.endswith("F7 可用")
