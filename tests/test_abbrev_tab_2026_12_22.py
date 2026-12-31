# -*- coding: utf-8 -*-
"""縮寫頁(2026-12-22 從主程式搬到 cmuh_common/abbrev_tab.py)。

搬家前這一頁幾乎沒有測試:這裡真的把頁面建起來、按按鈕,並走過掛載與禮讓的每條路。
"""
import datetime as clock
import json
from tkinter import font as tkfont, ttk

import pytest

from cmuh_common import abbrev_engine as ae
from cmuh_common import abbrev_tab
from cmuh_common.abbrev_tab import AbbrevTabMixin
from cmuh_common.hotkey_modules import hotkey_modules


class _Engine:
    """只記錄被要求做什麼;不碰鍵盤。"""

    def __init__(self, external=None, closed=()):
        self.installed, self.uninstalled = [], 0
        self._external_expander, self._closed_expanders = external, list(closed)

    def install(self, cfg):
        self.installed.append(cfg)

    def uninstall(self):
        self.uninstalled += 1


class _Host(AbbrevTabMixin):
    def __init__(self, root):
        self.root, self.notices, self.heartbeats = root, [], 0

    def _install_hotkey_heartbeat(self):
        self.heartbeats += 1

    def _show_notice(self, title, message, **kwargs):
        self.notices.append(title)


class _Root:
    """after(0) 立刻執行,其餘只記下來。"""

    def __init__(self):
        self.later = []

    def after(self, delay, callback):
        if delay:
            self.later.append((delay, callback))
        else:
            callback()


class _Executor:
    def __init__(self, reject=False):
        self.reject, self.ran = reject, 0

    def submit(self, job):
        if self.reject:
            raise RuntimeError("佇列滿了")
        self.ran += 1
        job()


@pytest.fixture
def said(monkeypatch):
    """收下所有對話框;詢問一律回「是」,可由測試改。"""
    log = {"shown": [], "answer": True, "keep": None}
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(abbrev_tab.messagebox, name,
                            lambda title, text, _n=name, **k: log["shown"].append((_n, text)))
    monkeypatch.setattr(abbrev_tab.messagebox, "askyesno", lambda *a, **k: log["answer"])
    monkeypatch.setattr(abbrev_tab.messagebox, "askyesnocancel", lambda *a, **k: log["shown"].append(("asked", a[1])) or log["keep"])
    return log


@pytest.fixture
def page(tk_root, said):
    host = _Host(tk_root)
    frame = ttk.Frame(tk_root)
    frame.pack()
    host._create_abbrev_tab(frame)
    return host


def _saved(host):
    with open(host._abbrev_settings_path(), encoding="utf-8") as f:
        return {it["abbrev"]: it["expansion"] for it in json.load(f)["items"]}


def _rows(host):
    tree = host._abbrev_tree
    return {tree.item(i, "values")[0]: i for i in tree.get_children()}


def _add(host, abbrev, expansion):
    host._abbrev_new()
    _type(host, abbrev, expansion)
    host._abbrev_save_item()


def _type(host, abbrev, expansion):
    host.abbrev_var.set(abbrev)
    host.abbrev_text.delete("1.0", "end")
    host.abbrev_text.insert("1.0", expansion)
    host.root.update()


def _pick(host, *names):
    host._abbrev_tree.selection_set([_rows(host)[name] for name in names])
    host.root.update()


def _open(host):
    return host.abbrev_var.get(), host.abbrev_text.get("1.0", "end-1c")


# ─── 頁面 ─────────────────────────────────────────────────────────────────
def test_the_page_lists_the_defaults(page):
    assert len(_rows(page)) == len(ae.DEFAULT_ITEMS) > 0
    assert page._abbrev_count_label.cget("text") == f"{len(ae.DEFAULT_ITEMS)} 筆"


def test_adding_saves_to_disk_and_stays_on_the_new_one(page):
    _add(page, "zz9", "第一行\n第二行")
    assert _saved(page)["zz9"] == "第一行\n第二行"
    assert "zz9" in _rows(page)
    page.root.update()
    assert _open(page) == ("zz9", "第一行\n第二行") and page._abbrev_tree.selection() == (_rows(page)["zz9"],)
    page._abbrev_new()
    assert _open(page) == ("", "") and page._abbrev_tree.selection() == ()


@pytest.mark.parametrize("abbrev, expansion, why", [
    ("  ", "x", "不可為空"), ("a b", "x", "英數字"),
    ("a" * (ae.MAX_ABBREV_LENGTH + 1), "x", "不可超過"), ("zz9", "", "展開內文")])
def test_bad_input_is_refused_and_nothing_is_saved(page, said, abbrev, expansion, why):
    before = _saved(page)
    _add(page, abbrev, expansion)
    assert why in said["shown"][-1][1]
    assert _saved(page) == before


def test_duplicates_are_refused_regardless_of_case(page, said):
    _add(page, "zz9", "a")
    _add(page, "ZZ9", "b")
    assert "已存在" in said["shown"][-1][1]
    assert _saved(page)["zz9"] == "a" and _open(page) == ("ZZ9", "b")


def test_delete_asks_first(page, said):
    page._abbrev_delete_selected()
    assert "請先選擇" in said["shown"][-1][1]
    _add(page, "zz9", "a")
    page._abbrev_tree.selection_set(_rows(page)["zz9"])
    said["answer"] = False
    page._abbrev_delete_selected()
    assert "zz9" in _saved(page)
    said["answer"] = True
    page._abbrev_delete_selected()
    assert "zz9" not in _saved(page) and "zz9" not in _rows(page)


def test_a_picked_entry_is_changed_in_place(page, said):
    _add(page, "zz9", "a")
    _add(page, "zz8", "b")
    order = [it["abbrev"] for it in page._abbrev_config_cache.items]
    _pick(page, "zz9")
    assert _open(page) == ("zz9", "a") and page._abbrev_title.cget("text") == "zz9"
    save, discard = page._abbrev_buttons
    assert save.instate(["disabled"]) and discard.instate(["disabled"])
    _type(page, "zz8", "a")
    save.invoke()
    assert "已存在" in said["shown"][-1][1] and _saved(page)["zz9"] == "a"
    _type(page, "zz7", "a!")
    save.invoke()
    saved = _saved(page)
    assert saved["zz7"] == "a!" and "zz9" not in saved and len(saved) == len(order)
    assert page._abbrev_tree.selection() == (_rows(page)["zz7"],) and save.instate(["disabled"])
    _type(page, "zz7", "別的")
    discard.invoke()
    assert _open(page) == ("zz7", "a!") and _saved(page) == saved


@pytest.mark.parametrize("keep, left_open, saved_as", [(None, ("zz9", "a!"), "a"), (False, ("zz8", "b"), "a"), (True, ("zz8", "b"), "a!")])
def test_typing_is_not_lost_when_another_row_is_clicked(page, said, keep, left_open, saved_as):
    _add(page, "zz8", "b")
    _add(page, "zz9", "a")
    _type(page, "zz9", "a!")
    said["keep"] = keep
    _pick(page, "zz8")
    page.root.update()
    assert [kind for kind, _ in said["shown"]] == ["asked"] and "zz9" in said["shown"][0][1]
    assert _open(page) == left_open and _saved(page)["zz9"] == saved_as
    assert page._abbrev_tree.selection() == (_rows(page)[left_open[0]],)


def test_saving_that_fails_keeps_the_row_and_the_typing(page, said):
    """換一列時選「要儲存」，但縮寫重複：留在原來那一筆。"""
    _add(page, "zz8", "b")
    _add(page, "zz9", "a")
    _type(page, "zz8", "c")
    said["keep"] = True
    _pick(page, "zz8")
    page.root.update()
    assert "已存在" in said["shown"][-1][1] and _open(page) == ("zz8", "c") and page._abbrev_editing == "zz9"
    assert page._abbrev_tree.selection() == (_rows(page)["zz9"],)


def test_today_is_shown_while_typing(page, monkeypatch):
    class Stopped(clock.datetime):              # 剛好跨過一分鐘時，前後兩次算出來的時間會不一樣
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 31, 9, 59)
    monkeypatch.setattr(ae, "datetime", Stopped)
    today = ae.render_expansion("da")
    _type(page, "zz9", "於 da %|%拆線")
    assert page._abbrev_shown.cget("text") == f"於 {today} 拆線" and page._abbrev_shown_title.winfo_manager()
    _type(page, "zz9", "沒有日期")
    assert page._abbrev_shown.cget("text") == "" and not page._abbrev_shown_title.winfo_manager()
    _type(page, "zz9", "da+99999999999")              # 天數太大：照原樣，不出錯
    assert not page._abbrev_shown_title.winfo_manager()
    for token, label in page._abbrev_dates:
        assert label.cget("text") == ae.render_expansion(token) != token


def test_long_text_ends_with_dots_that_fit_the_column(page):
    page.root.geometry("1000x600+0+0")
    _add(page, "zz9", "很長的字 " * 60)
    page.root.update()
    tree = page._abbrev_tree
    shown, short = tree.set(_rows(page)["zz9"], "expansion"), tree.set(_rows(page)["cbt"], "expansion")
    font = tkfont.Font(tree, ttk.Style(tree).lookup("Treeview", "font"))
    assert shown.endswith("…") and font.measure(shown) <= tree.column("expansion", "width") and not short.endswith("…")
    assert _open(page)[1] == "很長的字 " * 60              # 右邊是完整的


def test_several_entries_can_be_deleted_together(page):
    for name in ("zz7", "zz8", "zz9"):
        _add(page, name, "a")
    _pick(page, "zz7", "zz9")
    assert page._abbrev_delete.cget("text") == "刪除選取的 2 筆"
    page._abbrev_delete.invoke()
    assert "zz8" in _saved(page) and not {"zz7", "zz9"} & set(_saved(page))
    assert _open(page) == ("", "") and not page._abbrev_delete.winfo_manager()


def test_reset_to_defaults_asks_first(page, said):
    _add(page, "zz9", "a")
    said["answer"] = False
    page._abbrev_reset_defaults()
    assert "zz9" in _saved(page)
    said["answer"] = True
    page._abbrev_reset_defaults()
    assert set(_saved(page)) == {it["abbrev"] for it in ae.DEFAULT_ITEMS}


def test_the_switch_saves_and_keeps_the_three_fixed_options_on(page):
    page.abbrev_enabled_var.set(True)
    page._abbrev_on_toggle()
    cfg = ae.load_config(page._abbrev_settings_path())
    assert (cfg.enabled, cfg.skip_when_ime_active, cfg.preserve_trailing_space,
            cfg.close_external_expander) == (True, True, True, True)


def test_a_failed_save_tells_the_user_and_does_not_reinstall(page, said, monkeypatch):
    def refuse(*_a):
        raise OSError("disk full")
    monkeypatch.setattr(abbrev_tab, "save_abbrev_config", refuse)
    monkeypatch.setattr(page, "_install_abbrev_listeners",
                        lambda: pytest.fail("沒存成功不可以重掛"))
    page._abbrev_save_and_reload()
    assert said["shown"][-1][0] == "showerror"


# ─── 匯出/匯入 ────────────────────────────────────────────────────────────
def test_export_then_import_brings_the_list_back(page, said, monkeypatch, tmp_path):
    target = str(tmp_path / "搬家.json")
    monkeypatch.setattr(abbrev_tab.filedialog, "asksaveasfilename", lambda **k: target)
    monkeypatch.setattr(abbrev_tab.filedialog, "askopenfilename", lambda **k: target)
    _add(page, "zz9", "a")
    page._abbrev_export_settings()
    page._abbrev_reset_defaults()
    said["answer"] = False
    page._abbrev_import_settings()
    assert "zz9" not in _saved(page)
    said["answer"] = True
    page._abbrev_import_settings()
    assert _saved(page)["zz9"] == "a" and "zz9" in _rows(page)


@pytest.mark.parametrize("content", ["{壞掉", "[]", "{}", '{"items": []}'])
def test_a_wrong_file_is_refused_and_the_list_stays(page, said, monkeypatch, tmp_path,
                                                    content):
    wrong = tmp_path / "other.json"
    wrong.write_text(content, encoding="utf-8")
    monkeypatch.setattr(abbrev_tab.filedialog, "askopenfilename", lambda **k: str(wrong))
    before = _saved(page)
    page._abbrev_import_settings()
    assert said["shown"][-1][0] == "showerror" and _saved(page) == before


def test_closing_the_file_dialogs_does_nothing(page, said, monkeypatch):
    monkeypatch.setattr(abbrev_tab.filedialog, "asksaveasfilename", lambda **k: "")
    monkeypatch.setattr(abbrev_tab.filedialog, "askopenfilename", lambda **k: "")
    page._abbrev_export_settings()
    page._abbrev_import_settings()
    assert said["shown"] == []


# ─── 掛載與禮讓 ───────────────────────────────────────────────────────────
@pytest.fixture
def ready(monkeypatch, said):
    """套件已載入、縮寫啟用、沒有其他展開軟體。"""
    monkeypatch.setattr(hotkey_modules, "keyboard", object())
    monkeypatch.setattr(ae, "detect_external_expander", lambda: None)
    host = _Host(_Root())
    host._heavy_modules_ready = True
    host.abbrev_engine = _Engine()
    host.bg_executor = _Executor()
    host._abbrev_config_cache = ae.AbbrevConfig(enabled=True)
    return host


def test_nothing_happens_before_the_keyboard_package_is_loaded(monkeypatch):
    host = _Host(_Root())
    host._install_abbrev_listeners()
    host._heavy_modules_ready = True
    monkeypatch.setattr(hotkey_modules, "keyboard", None)
    host._install_abbrev_listeners()
    assert host.heartbeats == 0 and not hasattr(host, "abbrev_engine")


def test_the_engine_is_created_once_and_starts_one_monitor(ready):
    del ready.abbrev_engine
    first = ready._ensure_abbrev_engine()
    assert isinstance(first, ae.AbbrevEngine) and ready._ensure_abbrev_engine() is first
    assert [delay for delay, _ in ready.root.later] == [180000]


def test_install_also_restores_the_heartbeat(ready):
    ready._install_abbrev_listeners()
    assert ready.heartbeats == 1
    assert ready.abbrev_engine.installed == [ready._abbrev_config_cache]


def test_a_config_that_could_not_be_read_is_not_kept(ready, monkeypatch):
    ready._abbrev_config_cache = None
    broken = ae.AbbrevConfig()
    broken.load_failed = True
    monkeypatch.setattr(abbrev_tab, "load_abbrev_config", lambda _p: broken)
    ready._install_abbrev_listeners()
    assert ready._abbrev_config_cache is None, "留著它,下次存檔會蓋掉使用者的好檔"


def test_a_recovered_config_is_announced(ready, monkeypatch):
    ready._abbrev_config_cache = None
    recovered = ae.AbbrevConfig()
    recovered.recovered_from_corrupt = True
    monkeypatch.setattr(abbrev_tab, "load_abbrev_config", lambda _p: recovered)
    ready._install_abbrev_listeners()
    assert ready.notices == ["縮寫清單換回預設內容"] and ready._abbrev_config_cache is recovered


@pytest.mark.parametrize("reject", [False, True])
def test_another_expander_is_closed_in_the_background(ready, monkeypatch, reject):
    monkeypatch.setattr(ae, "detect_external_expander", lambda: "phraseexpress.exe")
    monkeypatch.setattr(ae, "is_auto_closable", lambda _n: True)
    monkeypatch.setattr(ae, "close_auto_closable_expanders", lambda: ["phraseexpress.exe"])
    ready.bg_executor = _Executor(reject=reject)
    ready._install_abbrev_listeners()
    assert len(ready.abbrev_engine.installed) == 1, "背景做不了也要照樣掛上"
    assert ready._abbrev_bg_close_running is False
    assert ready.notices == ([] if reject else ["已切換為本程式縮寫"])


def test_an_expander_we_may_not_close_pauses_us_with_one_warning(ready, said):
    ready.abbrev_engine = _Engine(external="autohotkey.exe")
    ready._install_abbrev_listeners()
    ready._install_abbrev_listeners()
    assert [n for n, _ in said["shown"]] == ["showwarning"]
    assert ready._abbrev_last_external == "autohotkey.exe"


def test_the_monitor_reacts_to_changes_only_and_keeps_running(ready, monkeypatch):
    ready._abbrev_last_external = None
    ready._abbrev_monitor_external()
    assert ready.abbrev_engine.installed == []
    ready._abbrev_last_external = "autohotkey.exe"      # 對方已經關掉
    ready._abbrev_monitor_external()
    assert len(ready.abbrev_engine.installed) == 1
    monkeypatch.setattr(ae, "detect_external_expander",
                        lambda: (_ for _ in ()).throw(OSError("denied")))
    ready._abbrev_monitor_external()
    assert len(ready.root.later) == 3, "出錯也要排下一次"
    ready._shutting_down = True
    ready._abbrev_monitor_external()
    assert len(ready.root.later) == 3


def test_uninstall(ready):
    ready._uninstall_abbrev_listeners()
    assert ready.abbrev_engine.uninstalled == 1
    del ready.abbrev_engine
    ready._uninstall_abbrev_listeners()


def test_the_main_program_uses_this_page_and_the_same_keyboard_holder():
    import main
    assert issubclass(main.AutomationApp, AbbrevTabMixin)
    assert main.hotkey_modules is hotkey_modules
    overridden = {n for n in vars(AbbrevTabMixin) if "abbrev" in n} & set(
        vars(main.AutomationApp))
    assert not overridden
