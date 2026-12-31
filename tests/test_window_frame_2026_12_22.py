"""主視窗外框：左側選單、熱鍵狀態、資料時間。"""
import time
import tkinter as tk
from types import SimpleNamespace

import pytest
from _main_sources import SRC

from cmuh_common import ui_theme as theme, ui_widgets
from main_window import hotkey_status, shell
from main_window.hotkey_status import HotkeyStatus
from main_window.shell import ShellMixin
from main_window.sidebar import PAGES, Sidebar


# ── 熱鍵狀態 ─────────────────────────────────────────────────────────
@pytest.fixture(autouse=True)
def _nothing_skipped(monkeypatch):
    monkeypatch.setattr(hotkey_status, "_last_skip", None)


def _describe(**changes):
    return hotkey_status.describe(**{"loading": False, "failed": "", "disabled": "", "running": ""} | changes)


def test_every_state_says_what_to_do_next():
    assert _describe() == ("ready", "熱鍵可用", "")
    assert _describe(running="F11") == ("busy", "F11 執行中", "按 F12 可以中止")
    assert _describe(loading=True).kind == "loading"
    assert _describe(failed="x").hint == "30 秒後自動重試"
    assert _describe(failed="x", retrying=False).hint == "請重新啟動主程式"
    assert "關閉院外模式" in _describe(disabled="院外模式").hint
    assert "解析度" in _describe(disabled="解析度不符").hint


@pytest.mark.parametrize("reason, advice", [
    ("前景=%r 不在 allow list %s", "請先點一下 HIS 門診畫面"),
    ("前景 #32770 不屬 HIS 行程", "請先點一下 HIS 門診畫面"),
    ("同時按著 Ctrl/Alt/Shift/Win", "請單獨按這個鍵"),
    ("讀不到前景視窗", "認不出目前的視窗，請點一下 HIS 再按"),
])
def test_a_key_that_did_nothing_is_explained_for_a_few_seconds(reason, advice):
    hotkey_status.remember_skip("F2", reason)
    assert _describe() == ("skipped", "F2 沒有執行", advice)
    assert _describe(now=time.monotonic() + hotkey_status.SKIP_SHOWN_SEC + 1).kind == "ready"


def test_a_running_key_or_a_broken_setup_is_more_important_than_an_old_skip():
    hotkey_status.remember_skip("F2", "讀不到前景視窗")
    assert _describe(running="F1").kind == "busy"
    assert _describe(failed="x").kind == "failed"


def test_the_main_program_reports_every_skip():
    import main
    main._log_hotkey_skip("F9", "前景 #32770 不屬 HIS 行程")
    assert _describe().title == "F9 沒有執行"


# ── 左側選單 ─────────────────────────────────────────────────────────
@pytest.fixture
def sidebar(tk_root):
    opened = []
    texts = [tk.StringVar(tk_root, t) for t in ("今日(12/22 週二) 值班:", "許若晴", "林書宇",
                                               "當週(12/26 週六) 值班:", "蔡明哲", "陳怡安")]
    bar = Sidebar(tk_root, theme.Fonts(tk_root), opened.append, (tuple(texts[:3]), tuple(texts[3:])),
                  tk.StringVar(tk_root, "v2026.12.22.23"))
    bar.pack(side="left", fill="y")
    tk_root.geometry("400x900")
    tk_root.update_idletasks()
    return SimpleNamespace(bar=bar, opened=opened, texts=texts)


def _all_text(widget):
    """看得到的字：文字標籤，和畫在畫布上的字。"""
    out = [str(widget.cget("text"))] if isinstance(widget, tk.Label) else []
    if isinstance(widget, tk.Canvas):
        out += [widget.itemcget(i, "text") for i in widget.find_all() if widget.type(i) == "text"]
    return out + [t for child in widget.winfo_children() for t in _all_text(child)]


def test_the_menu_lists_exactly_the_pages_of_the_window():
    import re
    source = (SRC / "main.py").read_text(encoding="utf-8")
    pages = re.findall(r'(?:_register_lazy_tab\(|summary_tab, text=)"([^"]+)"', source)
    assert pages == [page.title for page in PAGES]


@pytest.mark.parametrize("narrow", [False, True])
def test_clicking_opens_the_page_under_the_pointer(sidebar, narrow):
    sidebar.bar.arrange(narrow)
    nav = sidebar.bar.nav
    for top, _page in nav._tops:
        nav._clicked(SimpleNamespace(y=top + 5))
    assert sidebar.opened == [page.title for page in PAGES]


def test_the_menu_works_with_the_keyboard(sidebar):
    nav = sidebar.bar.nav
    nav._step(1)
    nav._step(-1)
    assert sidebar.opened == [PAGES[1].title, PAGES[-1].title]


@pytest.mark.parametrize("narrow", [False, True])
def test_duty_names_are_readable_in_both_widths(sidebar, narrow, tk_root):
    sidebar.bar.arrange(narrow)
    tk_root.update_idletasks()
    texts = _all_text(sidebar.bar)
    for name in ("許若晴", "林書宇", "蔡明哲", "陳怡安"):
        assert name in texts
    card = sidebar.bar.duty
    assert card.bbox("all")[2] <= int(card["width"]) + 1
    sidebar.texts[1].set("新的人")
    tk_root.update_idletasks()
    assert "新的人" in _all_text(sidebar.bar)


@pytest.mark.parametrize("name", ["R3 歐陽大明", "查詢失敗", "R3 歐陽大明明明明"])
def test_a_long_name_stays_in_its_half_of_the_card(sidebar, name, tk_root):
    """先縮小字，還是放不下才省略；不可以壓到隔壁。"""
    for i in (1, 4):
        sidebar.texts[i].set(name)
        sidebar.texts[i + 1].set(name.removeprefix("R3 "))          # 主治醫師前面沒有 R
    tk_root.update_idletasks()
    card = sidebar.bar.duty
    middle = int(card["width"]) / 2
    for item in card.find_all():
        if card.type(item) == "text":
            left, _top, right, _bottom = card.bbox(item)
            assert right <= middle if left < middle else right <= int(card["width"]) - 8
    seen = _all_text(card)
    assert "…" not in "".join(seen) if len(name) < 9 else sum(t.endswith("…") for t in seen) == 4


def test_only_the_clock_lights_open_the_account_window(sidebar):
    """熱鍵的燈號另外一張，點了不會跳出打卡帳號設定。"""
    bar = sidebar.bar
    assert bar._hotkey is not bar.lights and str(bar.lights.cget("cursor")) == "hand2" and not str(bar._hotkey.cget("cursor"))


def test_a_problem_is_shown_in_words(sidebar):
    sidebar.bar.show_hotkeys(HotkeyStatus("skipped", "F2 沒有執行", "請先點一下 HIS 門診畫面"))
    assert {"F2 沒有執行", "請先點一下 HIS 門診畫面"} <= set(_all_text(sidebar.bar))
    sidebar.bar.show_hotkeys(HotkeyStatus("ready", "熱鍵可用"))
    assert not sidebar.bar._says.winfo_manager()                    # 可以用的時候只亮燈，不寫字


# ── 資料時間 ─────────────────────────────────────────────────────────
class _Window(ShellMixin):
    def __init__(self, **minutes_ago):
        self.doctors_list = [{"name": n, "doc_no": f"D{n}"} for n in "甲乙丙丁"]
        self._missing_places = {}
        self._live_data_times = {k: time.time() - v * 60 for k, v in minutes_ago.items()}
        self._data_time = SimpleNamespace(configure=lambda **kw: setattr(self, "said", kw))

    def _schedule_refresh(self):
        self.redrawn = True

    def _fit_weeks(self): ...


def _clock(minutes_ago):
    return time.strftime("%H:%M", time.localtime(time.time() - minutes_ago * 60))


def test_the_time_is_the_oldest_one_not_the_last_partial_update():
    window = _Window(D甲=100, 乙=5, D丙=60, D丁=60)
    window._after_refresh()
    assert window.said == {"text": f"{_clock(100)} 更新", "foreground": theme.MUTED} and window.redrawn
    assert window._data_seen_at("乙") == _clock(5)


def test_doctors_who_could_not_be_updated_are_named():
    window = _Window(D甲=10, D乙=shell.STALE_AFTER_SEC / 60 + 5, D丙=10)
    window._show_data_time()
    assert window._stale_doctors() == {"乙", "丁"} and window._data_seen_at("丁") == ""
    assert window.said["text"] == f"{_clock(10)} 更新　乙、丁還是舊資料"
    assert window.said["foreground"] == theme.NEAR.ink


def test_a_branch_that_did_not_answer_is_named_and_asked_again():
    """分院查不到時，不能看起來像那裡沒有診（2026-12-24）。"""
    window = _Window(D甲=10, D乙=10, D丙=10, D丁=10)
    window._refresh_misses, window.show_external_clinics = {}, SimpleNamespace(get=lambda: True)
    window._note_refresh("D乙", True, ("huisheng",))
    window._note_refresh("D乙", False)                              # 下一輪查到一半的資料不算
    window._show_data_time()
    assert window.said == {"text": f"{_clock(10)} 更新　惠盛醫院這次查不到", "foreground": theme.NEAR.ink}
    assert [d["name"] for d in window._doctors_to_retry()] == ["乙"]
    window.show_external_clinics = SimpleNamespace(get=lambda: False)   # 沒有要看分院
    window._show_data_time()
    assert window.said["text"] == f"{_clock(10)} 更新"
    window._note_refresh("D乙", True, ())
    assert not window._unanswered_places() and not window._doctors_to_retry()


def test_right_after_starting_nothing_claims_to_be_current(tmp_path, monkeypatch):
    monkeypatch.setattr(shell, "get_conf_path", lambda name: str(tmp_path / name))
    window = _Window()
    window._show_data_time()
    assert window.said["text"] == "還是上次的人數，更新中"
    window = _Window(D甲=100, 乙=5, D丙=3000, D丁=60)
    window._after_refresh()                                         # 記下每一位幾點查到的
    shell.merged(str(tmp_path / shell._TIMES), dict).flush()
    window = _Window()                                              # 重新打開程式
    window._show_data_time()
    when = time.localtime(time.time() - 3000 * 60)
    assert window.said["text"] == f"{when.tm_mon}/{when.tm_mday} {time.strftime('%H:%M', when)} 的人數，更新中"
    assert len(window._stale_doctors()) == 4                        # 只是寫出時間，還是舊資料


def test_only_doctors_whose_update_failed_are_asked_again():
    window = _Window()
    window._refresh_misses = {}
    for name, complete in (("D甲", True), ("D乙", False), ("丙", False), ("D丙", False)):
        window._note_refresh(name, complete)
    window._note_refresh("D乙", True)                               # 後來補上了
    asked = [[d["name"] for d in window._doctors_to_retry()] for _ in range(8)]
    assert asked[:3] == [["丙"]] * 3 and asked[-1] == []            # 一直查不到就停，等下一輪全部更新


# ── 換頁 ─────────────────────────────────────────────────────────────
class _Frame(ShellMixin):
    """只有外框和空白的分頁。"""

    def __init__(self, root):
        self.root, self.ui_font_scale, self.lazy_tabs, self.doctors_list = root, 1.0, {}, []
        self.app_version_text, self.last_refresh_text = tk.StringVar(root), tk.StringVar(root)

    def _refresh_duty_summary_text(self): ...
    def open_clock_account_dialog(self, _event=None): ...
    def _schedule_refresh(self): ...
    def _trigger_refresh(self, is_manual=False, specific_doctors=None): ...


def test_every_page_has_the_links_and_keeps_its_size(tk_root):
    """不必先回總覽才點得到捷徑（使用者 2026-12-23）。頁面大小如果跟著變，每次換頁整頁會重畫三、四次。"""
    window = tk.Toplevel(tk_root)
    window.geometry("1100x700+0+0")
    app = _Frame(window)
    app._create_window_frame()
    for page in PAGES:
        app._register_lazy_tab(page.title, lambda frame: tk.Label(frame, text="內容").pack())
    window.update()
    sizes = []
    app.notebook.bind("<Configure>", lambda e: sizes.append((e.width, e.height)))
    before = (app.notebook.winfo_width(), app.notebook.winfo_height())
    for page in PAGES:
        app._open_page(page.title)
        window.update()
        assert app.links_frame.winfo_ismapped(), page.title
        assert app.notebook.winfo_y() + app.notebook.winfo_height() <= app.links_frame.winfo_y()      # 內容不會被捷徑蓋住
    assert before == (app.notebook.winfo_width(), app.notebook.winfo_height()) and not sizes
    window.destroy()


def test_the_links_are_tall_enough_to_hit(tk_root):
    """上下太窄不好點（使用者 2026-12-23）；兩列之間也不留點不到的空隙。"""
    window = tk.Toplevel(tk_root)
    window.geometry("1100x700+0+0")
    ui_widgets.install(window)
    app = _Frame(window)
    app._create_window_frame()
    window.update()
    links = []

    def look(widget):
        for child in widget.winfo_children():
            links.append(child) if child.winfo_class() == "TButton" else look(child)

    look(app.links_frame)
    lines = sorted({(b.winfo_rooty(), b.winfo_height()) for b in links})
    assert len(lines) == 2 and all(high >= app._shell_fonts.px(28) for _y, high in lines)
    assert lines[0][0] + lines[0][1] >= lines[1][0] - 1
    window.destroy()


def test_the_doctor_panel_moves_when_the_window_changes_size(tk_root):
    """寬的視窗放在月曆旁邊，窄的蓋在上面；開著的時候改視窗大小也要跟著換。"""
    from main_window.doctor_panel import DoctorPanel
    window = tk.Toplevel(tk_root)
    app = _Frame(window)
    app._create_window_frame()
    app._window_opened, app._abbrev_config_cache = True, object()
    app.doctor_panel = DoctorPanel(app.notebook.master, app._shell_fonts, lambda: None)
    wide = app._shell_fonts.px(shell.PANEL_BESIDE)

    def at(width):
        app._on_window_resized(SimpleNamespace(widget=window, width=width, height=900))
        return app.doctor_panel.winfo_manager()

    window.winfo_width = lambda: size[0]
    size = [wide + 50]
    assert at(size[0]) == ""                          # 沒打開就不會自己跑出來
    app._show_doctor_panel(True)
    assert at(size[0]) == "grid"
    size[0] = wide - 50
    assert at(size[0]) == "place"
    size[0] = wide + 50
    assert at(size[0]) == "grid"
    window.destroy()


def _with_pages(tk_root, build):
    app = _Frame(tk.Toplevel(tk_root))
    app._create_window_frame()
    app._window_opened, app._abbrev_config_cache = True, object()
    waits = []
    app.root.after = lambda ms, call: waits.append(ms)              # 不等計時器，由測試一次一次呼叫
    for page in PAGES:
        app._register_lazy_tab(page.title, lambda frame, title=page.title: build(title))
    return app, waits


def test_slow_pages_are_built_one_by_one_while_nobody_uses_the_computer(tk_root, monkeypatch):
    built, idle = [], [0.0]
    monkeypatch.setattr(shell, "get_idle_duration", lambda: idle[0])
    app, waits = _with_pages(tk_root, built.append)
    app._prepare_pages()
    assert not built and waits                                      # 有人在用：等下一次
    idle[0], app._subsystem_running = 60.0, True
    app._prepare_pages()
    assert not built                                                # 熱鍵在跑：也等
    app._subsystem_running, app._window_opened = False, False
    app._prepare_pages()
    assert not built                                                # 還縮在工作列：先建也沒有用
    app._window_opened, app._abbrev_config_cache = True, object()
    app._open_page(shell.PREPARED_PAGES[0])
    app._on_tab_changed(None)
    assert built == [shell.PREPARED_PAGES[0]]                       # 使用者自己先打開的，不會再建一次
    for _ in range(5):
        app._prepare_pages()
    assert built == list(shell.PREPARED_PAGES)
    waits.clear()
    app._prepare_pages()
    assert not waits                                                # 都建好就不再看


def test_a_page_that_could_not_be_prepared_is_built_again_when_opened(tk_root, monkeypatch):
    tries = []

    def build(title):
        tries.append(title)
        if len(tries) == 1:
            raise OSError("讀不到")

    monkeypatch.setattr(shell, "get_idle_duration", lambda: 60.0)
    app, waits = _with_pages(tk_root, build)
    app._prepare_pages()
    assert not waits and app._ensure_lazy_tab_initialized(shell.PREPARED_PAGES[0]) and len(tries) == 2


def test_pages_that_ask_the_hospital_or_read_settings_are_never_built_early():
    assert not {"門診動態", "設定", "診斷書"} & set(shell.PREPARED_PAGES)
    assert set(shell.PREPARED_PAGES) <= {page.title for page in PAGES}


def test_the_letters_of_a_page_are_looked_up_once_and_only_while_it_is_shown(tk_root, monkeypatch):
    """一直換頁也不會越積越多；還沒看到內容就換走的，下次打開再記。"""
    looked, kept = [], []
    monkeypatch.setattr(shell.glyph_warmup, "seen", lambda page, *_, **__: looked.append(page) or {})
    page = tk.Frame(tk_root)
    app = SimpleNamespace(root=tk_root, _letters_kept=set(), _letters=SimpleNamespace(keep=lambda name, _page: kept.append(name)))
    app.notebook = SimpleNamespace(tabs=lambda: ())
    waits = []
    # 前面的測試可能還有計時器（寵物）在同一個視窗上跑：只數這一段自己的
    monkeypatch.setattr(tk_root, "after", lambda _ms, call=None, *_: waits.append(call) if getattr(call, "__module__", "") == shell.__name__ else "after#0")
    ShellMixin._remember_letters(app, "小工具", page, True)
    assert looked == [page]                                          # 剛建好：先看一次範本
    waits.pop()()
    assert not kept and "小工具" not in app._letters_kept              # 沒有顯示著：不記，下次再來
    page.pack()
    tk_root.deiconify()
    tk_root.update()
    for _ in range(5):
        ShellMixin._remember_letters(app, "小工具", page, False)
    assert len(waits) == 1
    waits.pop()()
    assert kept == ["小工具"]
    page.destroy()
