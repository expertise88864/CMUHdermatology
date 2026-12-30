"""「小工具」頁：每個程式一列，整列都可以點；開著的程式說明去哪裡找它。"""
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

import pytest

import diagnosis_codes
import scheduler
from cmuh_common import program_launcher, single_instance, ui_theme as theme
from main_window.place_finder import PlaceFinder
from main_window import page_art, sidebar, tool_row
from main_window.clinic_tab import ClinicTabMixin
from main_window.tool_row import ToolRow

PROGRAMS = {"診斷碼快查": "_launch_diagnosis_codes", "排班程式": "_launch_scheduler_program", "會診查詢": "_launch_consult_query_program",
            "打卡程式": "_launch_autoclock_program"}
SRC = Path(__file__).resolve().parent.parent / "src"


def _cards(widget):
    for child in widget.winfo_children():
        if isinstance(child, ToolRow):
            yield child
        yield from _cards(child)


class Made:
    """一張卡片；`on` 是程式有沒有開著。"""

    def __init__(self, root, where=""):
        self.window = tk.Toplevel(root)
        self.window.geometry("520x140+0+0")
        self.opened, self.on = 0, False
        self.card = ToolRow(self.window, theme.Fonts(root), "打卡程式", "上下班時間到自動打卡，也能設定值班打卡。", self._open, lambda: self.on, where)
        self.card.pack(fill="both", expand=True)
        self.window.update()

    def _open(self):
        self.opened += 1

    def click(self, away=0):
        self.card._note.event_generate("<Button-1>", x=3, y=3)
        self.card._note.event_generate("<ButtonRelease-1>", x=3, y=3 + away)


def _state(made):
    return str(made.card.state_text.cget("text"))


@pytest.fixture
def make(tk_root):
    made = []

    def new(**more):
        made.append(Made(tk_root, **more))
        return made[-1]

    yield new
    for one in made:
        one.window.destroy()


class Page(ClinicTabMixin):
    ui_font_scale = 1.0

    def _start_shorten_url(self):
        pass

    def __getattr__(self, name):
        if name.startswith("_launch_"):
            return lambda: None
        raise AttributeError(name)


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_nothing_is_cut_off_at_the_right_edge(tk_root, monkeypatch, scale):
    """視窗小或 Windows 放大時，「找護理站、診間」放到下面，不會被切掉。"""
    monkeypatch.setattr("main_window.clinic_tab.is_instance_open", lambda _name: False)
    page, outside = Page(), tk.Toplevel(tk_root)
    window = tk.Frame(outside)              # 視窗不能比螢幕大（GitHub 的測試機只有 1024 寬），裡面的框可以
    page.ui_font_scale = scale
    page._create_other_programs_tab(window)
    fonts, places = theme.Fonts(tk_root, scale), set()
    for wide in (1200, 1000, 800, 780, 700, 520, 780, 1200):
        window.place(x=0, y=0, width=fonts.px(wide), height=900)
        window.update()
        assert window.winfo_width() == fonts.px(wide)
        finder = next(one for one in _under(window) if isinstance(one, PlaceFinder))
        for part in (page.shorten_btn, finder.chart, finder.entry):
            assert part.winfo_rootx() + part.winfo_reqwidth() <= window.winfo_rootx() + window.winfo_width(), (wide, part)
        places.add((wide, finder.winfo_rooty() > page.shorten_btn.winfo_rooty()))
    assert {below for wide, below in places if wide == 1200} == {False} and {below for wide, below in places if wide == 520} == {True}
    outside.destroy()


def _under(widget):
    return [widget] + [one for child in widget.winfo_children() for one in _under(child)]


def test_the_short_address_appears_only_when_there_is_one(tk_root, monkeypatch):
    monkeypatch.setattr("main_window.clinic_tab.is_instance_open", lambda _name: False)
    page, frame = Page(), tk.Frame(tk_root)
    page._create_other_programs_tab(frame)
    hints = [one for one in page.url_entry.winfo_children() if one.winfo_class() == "Label"]
    assert not page.url_output_entry.winfo_manager() and [one.winfo_manager() for one in hints] == ["place"]
    page.url_input_var.set("https://example.com/a")
    page.url_output_var.set("https://example.com/b")
    assert page.url_output_entry.winfo_manager() and not hints[0].winfo_manager()
    page.url_output_var.set("")
    assert not page.url_output_entry.winfo_manager()
    frame.destroy()


def test_the_page_offers_every_program(tk_root, monkeypatch):
    monkeypatch.setattr("main_window.clinic_tab.is_instance_open", lambda _name: False)
    page, opened = Page(), []
    for name in PROGRAMS.values():
        setattr(page, name, lambda name=name: opened.append(name))
    frame = tk.Frame(tk_root)
    page._create_other_programs_tab(frame)
    cards = {one.title: one for one in _cards(frame)}
    assert set(cards) == set(PROGRAMS)
    for one in cards.values():
        one.open()
    assert opened == [PROGRAMS[title] for title in cards]
    frame.destroy()


def test_the_page_settles_at_every_width(tk_root):
    """說明文字剛好差一個像素換行時，欄寬和換行會互相影響；沒有防護的話整個視窗卡住。"""
    window = tk.Toplevel(tk_root)
    fonts = theme.Fonts(tk_root)
    for title, note in zip(PROGRAMS, ("用病名、俗名或縮寫查 ICD-10、ICD-9。", "依規則自動排出每月值班與每日工作。", "定時查會診清單，寄信通知。",
                                      "上下班時間到自動打卡，也能設定值班打卡。"), strict=True):
        ToolRow(window, fonts, title, note, lambda: None, lambda: False).pack(fill="x")
    for width in (*range(420, 440), *range(560, 620, 3)):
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
    monkeypatch.setattr(tool_row, "_OPENING_MS", 30)
    made = make()
    made.card.open()
    assert _state(made) == "開啟中…"
    made.click()
    made.card.open()
    assert made.opened == 1
    made.window.after(60)
    made.window.update()
    assert _state(made) == "開啟"
    made.click()
    assert made.opened == 2


def test_a_program_that_is_already_open_says_where_to_find_it(make):
    made = make(where="在右下角")
    made.on = True
    made.card._look()
    assert (_state(made), str(made.card._note.cget("text"))) == ("執行中", "在右下角")
    made.click()
    assert made.opened == 0
    made.on = False
    made.card._look()
    assert _state(made) == "開啟"


def test_a_program_without_a_place_can_be_opened_again(make):
    made = make()                           # 診斷碼快查：再按一次會把視窗叫到前面
    made.on = True
    made.card._look()
    assert _state(made) == "執行中"
    made.click()
    assert made.opened == 1 and _state(made) == "開啟中…"


def test_a_hidden_page_keeps_the_timer_but_does_not_ask(make):
    made = make()
    made.on = True
    made.card.pack_forget()
    made.window.update()
    made.card._look()
    assert not made.card._already and "look" in made.card._timers


def test_the_words_stay_clear_of_the_state_at_the_right(make):
    made = make(where="")
    for width in (400, 520):
        made.window.geometry(f"{width}x170")
        made.window.update()
        made.window.update()
        card = made.card
        assert card._note.winfo_x() + card._note.winfo_reqwidth() <= card.state_text.winfo_x()
        assert card.state_text.winfo_x() + card.state_text.winfo_reqwidth() <= card.winfo_width() and card._note.winfo_reqheight() <= card.winfo_height()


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
    monkeypatch.setattr(tool_row, "_LOOK_EVERY_MS", 30)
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
    assert not made.card._already and _state(made) == "開啟"
    made.click()
    assert made.opened == 1


def test_pointing_at_the_card_looks_at_once(make, monkeypatch):
    monkeypatch.setattr(tool_row, "_LOOK_EVERY_MS", 60_000)
    made = make(where="在右下角")
    made.on = True
    made.card._look()
    assert made.card._already
    made.on = False
    made.card.event_generate("<Enter>", x=5, y=5)
    assert not made.card._already and _state(made) == "開啟"


def _pump(window, secs):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        window.update()
        time.sleep(.005)


def test_enter_and_space_open_it_too(make):
    made = make()
    made.card.focus_force()
    made.window.update()
    made.card.event_generate("<Return>")
    assert made.opened == 1 and str(made.card.cget("takefocus")) in ("1", "True")


def test_every_page_has_its_own_solid_picture(tk_root):
    """圖示自己畫：每一頁都要有，彼此不同，選到的那一頁換顏色。"""
    assert set(page_art.DRAWN) == {page.title for page in sidebar.PAGES}
    art, seen = page_art.PageArt(tk_root), set()
    for name in page_art.DRAWN:
        pen = page_art._Pen(4)
        page_art.DRAWN[name](pen)
        filled = sum(pen.mask.histogram()[128:]) / (96 * 96)
        assert .18 < filled < .8, name                      # 實心的，不是細線
        seen.add(pen.mask.tobytes())
        assert art.icon(name, 18, "#111111") is art.icon(name, 18, "#111111") is not art.icon(name, 18, "#222222")
    assert len(seen) == len(page_art.DRAWN) and art.mark(26).width() == 26
