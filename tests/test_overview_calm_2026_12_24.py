"""總覽的新樣子（使用者 2026-12-24）：顏色少、止掛與達門檻用標籤、熱鍵說明在左邊。"""
import tkinter as tk

import pytest
from test_calendar_view_2026_12_22 import _draw

from cmuh_common import ui_theme as theme
from main_window import hotkey_status
from main_window.calendar_view import CalendarView, Day, Row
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


@pytest.mark.parametrize("row", [
    Row("張廖年峰", "老人醫院", "58人", "full"), Row("張廖年峰", "101", "108人(止掛)", "full"), Row("王小明", "101", "58人", "full"),
    Row("王小明*", "東區分院", "61人已額滿", "full"), Row("王小明", "101", "55人", "alert", short_of=3), Row("張廖年峰", "", "休診", "dayoff"),
    Row("張廖年峰*", "101", "108人", "full")])
@pytest.mark.parametrize("scale, width, height", [(1.0, 530, 300), (1.0, 530, 760), (2.0, 530, 300), (1.0, 700, 760), (1.0, 900, 760)])
def test_one_clinic_is_readable_in_a_narrow_window(tk_root, row, scale, width, height):
    """最窄的視窗：標籤放不下時人數自己變成標籤，不可以壓到姓名。"""
    window = tk.Toplevel(tk_root)
    window.maxsize(3000, 3000)
    fonts = theme.Fonts(window, scale)
    window.geometry(f"{fonts.px(width)}x{fonts.px(height)}+0+0")
    view = CalendarView(window, scale=scale)
    view.pack(fill="both", expand=True)
    window.update()
    view.show([("本週", [Day("12/25", "週五", sessions=((row,), (), ()))] * 6)] * 2)
    window.update()
    items = [i for i in view.find_withtag("day0_3_0_0") if view.type(i) == "rectangle" or view.type(i) == "text" and view.itemcget(i, "text")]
    boxes = [view.bbox(i) for i in items if view.type(i) == "text"]
    labels = [view.bbox(i) for i in items if view.type(i) == "rectangle"]
    name = next(view.bbox(i) for i in items if view.type(i) == "text" and view.itemcget(i, "text") == row.name)
    assert len(boxes) >= 2 and all(name[2] <= label[0] + 1 for label in labels), (name, labels)      # 標籤的底色也不能蓋到
    for n, a in enumerate(boxes):
        assert not [b for b in boxes[n + 1:] if a[0] < b[2] - 1 and b[0] < a[2] - 1], boxes
    fills = {view.itemcget(i, "fill") for i in view.find_withtag("day0_3_0_0")}
    if row.kind in ("limit", "full"):
        assert (theme.LIMIT_TAG if row.kind == "limit" else theme.FULL_TAG).fill in fills            # 還是看得出來
    window.destroy()


@pytest.mark.parametrize("rows, said", [
    ((Row("甲", "", "31人", "normal"), Row("乙", "", "60人", "full"), Row("丙", "", "60人(止掛)", "full"),
      Row("丁", "", "休診", "dayoff")), "2 診可掛"),
    ((Row("甲", "", "60人(止掛)", "full"), Row("乙", "", "已額滿", "full")), "都滿了"),
    ((Row("甲", "", "31人", "normal"), Row("乙", "", "60人(止掛)", "full", old=True)), "至少 1 診可掛"),
    ((Row("甲", "", "31人", "normal"), Row("乙", "", "20人", "normal", old=True)), "至少 1 診可掛"),
    ((Row("乙", "", "20人", "normal", old=True),), ""),
    ((Row("甲", "", "暫無資料", "normal"),), ""), ((Row("甲", "", "休診", "dayoff"),), ""), ((), "")])
def test_the_day_counts_only_the_clinics_it_is_sure_of(rows, said):
    assert Day("12/25", "週五", sessions=(rows, (), ())).summary() == said


@pytest.mark.parametrize("others_old, marked", [(False, True), (True, False)])
def test_an_old_count_among_new_ones_is_marked(tk_root, others_old, marked):
    """剛開程式時全部都是上次的，上面已經寫了，不逐位再寫一次。"""
    window = tk.Toplevel(tk_root)
    window.geometry("1700x900")
    view = CalendarView(window)
    view.place(x=0, y=0, width=1700, height=900)
    window.update_idletasks()
    rows = (Row("甲甲甲", "101", "31人", "normal", old=others_old), Row("乙乙乙", "102", "20人", "normal", old=True))
    view.show([("本週", tuple(Day(f"12/{21 + n}", f"週{'一二三四五六'[n]}", sessions=(rows, (), ())) for n in range(6)))])
    view._draw(everything=True)
    assert ("上次" in [view.itemcget(i, "text") for i in view.find_all() if view.type(i) == "text"]) is marked
    window.destroy()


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
    assert side._keys.winfo_reqwidth() <= side._fonts.px(side.WIDE - 2 * 18) + 6
    assert side.shuttle.winfo_y() >= side.nav.winfo_y() + side.nav.winfo_height()       # 沒有擠到別的東西


@pytest.mark.parametrize("height, narrow, mark", [(900, False, True), (550, False, True), (550, True, False), (720, True, True), (400, True, False)])
def test_the_mark_gives_way_before_the_duty_does(bar, height, narrow, mark):
    """小螢幕又放大 150% 時大約只剩 550 高：標誌收起來，值班和接駁車才放得下。"""
    side = bar(height, narrow)
    assert bool(side.brand.winfo_manager()) is mark
    if mark:
        assert side.brand.winfo_y() < side.nav.winfo_y() and side.duty.winfo_height() == side.duty.winfo_reqheight()
    if height == 550:
        assert side.shuttle.winfo_height() == side.shuttle.winfo_reqheight() and side.duty.winfo_height() > side._fonts.px(38)


@pytest.mark.parametrize("height, narrow", [(480, False), (700, True)])
def test_the_keys_appear_when_pointed_at_when_there_is_no_room(bar, height, narrow):
    side = bar(height, narrow)
    assert not side._keys.winfo_ismapped() and side._keys_popup is None
    side._hotkey.event_generate("<Enter>", x=5, y=5)
    side.update()
    popup = side._keys_popup
    assert popup.pairs == side._keys.pairs and popup.winfo_x() >= 0
    assert popup.winfo_y() >= 0 and popup.winfo_rooty() + popup.winfo_height() <= side._hotkey.winfo_rooty() + 1
    side._hotkey.event_generate("<Leave>", x=5, y=-3)
    assert side._keys_popup is None


def test_a_message_does_not_push_the_duty_names_around(bar):
    side = bar(700)
    before = side.duty.winfo_y()
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用", "內容已複製到剪貼簿！"))
    side.update()
    assert side._hint.winfo_ismapped() and side.duty.winfo_y() == before
    assert side._keys.winfo_ismapped() and side._says.winfo_height() == side._fonts.px(49)     # 只蓋住第一排，F12 還看得到
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))
    side.update()
    assert not side._hint.winfo_ismapped()


@pytest.mark.parametrize("text, said", [
    ("狀態: 閒置（最新更新: 10:00:00）", ""), ("狀態: 整理人數 3/20 (甲)", ""), ("狀態: F2 - 執行中...", ""),
    ("狀態: 熱鍵註冊成功 (1920x1080)，等待指令...", ""), ("狀態: 內容已複製到剪貼簿！", "內容已複製到剪貼簿！"),
    ("狀態: F2 - 操作未完成，請檢查畫面", "F2 - 操作未完成，請檢查畫面")])
def test_only_news_is_repeated_beside_the_hotkeys(text, said):
    assert hotkey_status.message(text) == said


def _state(**given):
    base = {"loading": False, "failed": "", "disabled": "", "running": "", "said": ("已複製", 100.0), "now": 101.0}
    return hotkey_status.describe(**base | given)


def test_a_problem_matters_more_than_a_message(monkeypatch):
    monkeypatch.setattr(hotkey_status, "_last_skip", None)
    assert _state().hint == "已複製" and _state(disabled="院外模式").hint == "已複製"
    assert "已複製" not in _state(failed="x").hint + _state(running="F2").hint + _state(loading=True).hint
    assert _state(disabled="院外模式", now=109.0).hint.endswith("F7 可用") and _state(now=109.0).hint == ""


@pytest.mark.parametrize("skipped, title", [(98.0, "熱鍵可用"), (100.5, "F2 沒有執行")])
def test_the_result_of_the_second_try_replaces_the_first_one(monkeypatch, skipped, title):
    """先在別的視窗按了 F2（沒有執行），再按一次卻沒做完：要看到的是「請檢查畫面」。"""
    monkeypatch.setattr(hotkey_status, "_last_skip", ("F2", "不屬 HIS", skipped))
    state = _state(said=("F2 - 操作未完成，請檢查畫面", 100.0))
    assert state.title == title and ("請檢查畫面" in state.hint) is (title == "熱鍵可用")
    later = _state(said=("F2 - 操作未完成，請檢查畫面", 100.0), now=109.0)          # 訊息收起來以後，舊的提示也不可以再冒出來
    assert later.title == title


def test_the_whole_reason_is_visible_when_only_f7_works(bar):
    side = bar(700)
    side.show_keys("F7 門診動態　HIS 熱鍵已停用 (院外模式)")
    side.show_hotkeys(_state(disabled="院外模式", said=("", 0.0)))
    side.update()
    assert side._hint.winfo_ismapped() and side._hint.winfo_height() >= side._hint.winfo_reqheight()
    assert side._hint.winfo_rooty() + side._hint.winfo_height() <= side._version.winfo_rooty()
    side.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))
    side.update()
    assert side._keys.winfo_ismapped() and not side._hint.winfo_ismapped()
