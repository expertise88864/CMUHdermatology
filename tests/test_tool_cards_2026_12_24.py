"""「小工具」頁：每個程式一張卡片，整塊都可以點；開著的程式說明去哪裡找它。"""
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

import pytest

import diagnosis_codes
import scheduler
from cmuh_common import program_launcher, single_instance, ui_theme as theme
from cmuh_common.ui_layout import Columns
from main_window import tool_card
from main_window.clinic_tab import ClinicTabMixin
from main_window.tool_card import ToolCard

PROGRAMS = {"診斷碼快查": "_launch_diagnosis_codes", "排班程式": "_launch_scheduler_program", "會診查詢": "_launch_consult_query_program",
            "打卡程式": "_launch_autoclock_program"}
SRC = Path(__file__).resolve().parent.parent / "src"


def _cards(widget):
    for child in widget.winfo_children():
        if isinstance(child, ToolCard):
            yield child
        yield from _cards(child)


class Made:
    """一張卡片；`on` 是程式有沒有開著。"""

    def __init__(self, root, where=""):
        self.window = tk.Toplevel(root)
        self.window.geometry("520x140+0+0")
        self.opened, self.on = 0, False
        self.card = ToolCard(self.window, theme.Fonts(root), "打卡程式", "上下班時間到自動打卡，也能設定值班打卡。", self._open, lambda: self.on, where)
        self.card.pack(fill="both", expand=True)
        self.window.update()

    def _open(self):
        self.opened += 1

    def click(self, away=0):
        self.card._note.event_generate("<Button-1>", x=3, y=3)
        self.card._note.event_generate("<ButtonRelease-1>", x=3, y=3 + away)


@pytest.fixture
def make(tk_root):
    made = []

    def new(**more):
        made.append(Made(tk_root, **more))
        return made[-1]

    yield new
    for one in made:
        one.window.destroy()


def test_the_page_offers_every_program(tk_root, monkeypatch):
    monkeypatch.setattr("main_window.clinic_tab.is_instance_open", lambda _name: False)

    class Page(ClinicTabMixin):
        ui_font_scale = 1.0

        def _start_shorten_url(self):
            pass

    page, opened = Page(), []
    for name in PROGRAMS.values():
        setattr(page, name, lambda name=name: opened.append(name))
    frame = tk.Frame(tk_root)
    page._create_other_programs_tab(frame)
    cards = {one.title: one for one in _cards(frame)}
    assert set(cards) == set(PROGRAMS)
    for one in cards.values():
        one.button.invoke()
    assert opened == [PROGRAMS[title] for title in cards]
    frame.destroy()


def test_the_page_settles_at_every_width(tk_root):
    """說明文字剛好差一個像素換行時，欄寬和換行會互相影響；沒有防護的話整個視窗卡住。"""
    window = tk.Toplevel(tk_root)
    fonts = theme.Fonts(tk_root)
    columns = Columns(window, least=190, gap=16)
    columns.pack(fill="x")
    for title, note in zip(PROGRAMS, ("用病名、俗名或縮寫查 ICD-10、ICD-9。", "依規則自動排出每月值班與每日工作。", "定時查會診清單，寄信通知。",
                                      "上下班時間到自動打卡，也能設定值班打卡。"), strict=True):
        ToolCard(columns.add(), fonts, title, note, lambda: None, lambda: False).pack(fill="both", expand=True)
    for width in (*range(1108, 1128), *range(880, 900, 3)):
        window.geometry(f"{width}x300+0+0")
        steps = 0
        while tk_root.tk.dooneevent(tk._tkinter.DONT_WAIT):
            steps += 1
            assert steps < 3000, f"{width} 寬時停不下來"
    window.destroy()


def test_the_words_open_the_program_too(make):
    made = make()
    made.click(away=500)                    # 按住後移開再放
    assert made.opened == 0
    made.click()
    assert made.opened == 1


def test_a_second_click_while_it_is_starting_does_nothing(make, monkeypatch):
    monkeypatch.setattr(tool_card, "_OPENING_MS", 30)
    made = make()
    made.card.button.invoke()
    assert str(made.card.button.cget("text")) == "開啟中…" and made.card.button.instate(["disabled"])
    made.click()
    made.card.button.invoke()
    assert made.opened == 1
    made.window.after(60)
    made.window.update()
    assert str(made.card.button.cget("text")) == "開啟" and made.card.button.instate(["!disabled"])


def test_a_program_that_is_already_open_says_where_to_find_it(make):
    made = make(where="在右下角")
    made.on = True
    made.card._look()
    assert not made.card.button.winfo_ismapped() or not made.card.button.grid_info()
    assert (str(made.card._state.cget("text")), str(made.card._note.cget("text"))) == ("● 執行中", "在右下角")
    made.click()
    assert made.opened == 0
    made.on = False
    made.card._look()
    assert made.card.button.grid_info() and str(made.card._state.cget("text")) == ""


def test_a_program_without_a_place_can_be_opened_again(make):
    made = make()                           # 診斷碼快查：再按一次會把視窗叫到前面
    made.on = True
    made.card._look()
    made.click()
    assert made.opened == 1 and str(made.card._state.cget("text")) == "● 執行中"


def test_a_hidden_page_keeps_the_timer_but_does_not_ask(make):
    made = make()
    made.on = True
    made.card.pack_forget()
    made.window.update()
    made.card._look()
    assert not made.card._already and "look" in made.card._timers


def test_the_words_stay_inside_and_clear_of_the_button(make):
    made = make(where="")
    for width in (400, 520):
        made.window.geometry(f"{width}x170")
        made.window.update()
        made.window.update()
        card = made.card
        assert card._note.winfo_x() + card._note.winfo_reqwidth() <= card.winfo_width() and card._note.winfo_y() + card._note.winfo_reqheight() <= card.button.winfo_y()


def test_looking_never_creates_the_lock():
    """查詢時不可以建立同名的鎖，否則剛好在啟動的程式會以為已經有一個在跑。"""
    name = "Local\\CMUH_Test_ToolCards_v1"
    assert not single_instance.is_instance_open(name)
    code = ("import sys; from cmuh_common import single_instance as s; s.acquire_single_instance(sys.argv[1]); print('ready', flush=True); input()")
    other = subprocess.Popen([sys.executable, "-c", code, name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=SRC)
    try:
        assert other.stdout.readline().strip() == "ready"
        assert single_instance.is_instance_open(name)
    finally:
        other.communicate("\n", timeout=20)
    assert not single_instance.is_instance_open(name)


def test_the_names_match_the_programs_themselves():
    assert (program_launcher.SCHEDULER_MUTEX, program_launcher.DIAGNOSIS_MUTEX) == (scheduler.SINGLE_INSTANCE_MUTEX, diagnosis_codes.MUTEX)
    for program, file in ((program_launcher.AUTOCLOCK, "autoclock.py"), (program_launcher.CONSULT_QUERY, "consult_query.py")):
        assert program.single_instance_mutex.rsplit("\\")[-1] in (SRC / file).read_text(encoding="utf-8")


@pytest.mark.parametrize("hide, back", [("withdraw", "deiconify"), ("iconify", "deiconify")])
def test_closing_the_program_is_noticed_after_the_window_was_away(make, monkeypatch, hide, back):
    """使用者 2026-12-25：從右下角關掉打卡程式，這一頁還一直寫執行中，換頁再回來才能按開啟。"""
    monkeypatch.setattr(tool_card, "_LOOK_EVERY_MS", 30)
    made = make(where="在右下角")
    made.on = True
    _pump(made.window, .2)
    assert made.card._already
    getattr(made.window, hide)()                    # 主視窗縮小或收起來：卡片自己不會收到「重新出現」
    _pump(made.window, .2)
    getattr(made.window, back)()
    _pump(made.window, .2)
    made.on = False
    _pump(made.window, .3)
    assert not made.card._already and made.card.button.winfo_ismapped()
    made.click()
    assert made.opened == 1


def test_pointing_at_the_card_looks_at_once(make, monkeypatch):
    monkeypatch.setattr(tool_card, "_LOOK_EVERY_MS", 60_000)
    made = make(where="在右下角")
    made.on = True
    made.card._look()
    assert made.card._already
    made.on = False
    made.card.event_generate("<Enter>", x=5, y=5)
    assert not made.card._already and made.card.button.winfo_manager()


def _pump(window, secs):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        window.update()
        time.sleep(.005)
