"""沒做成的時候畫面要說出來：熱鍵、掛號、縮寫、還原預設；捲頁面時不會改到設定。"""
import inspect
import json
import re
import threading
from tkinter import ttk

import pytest

import main
from cmuh_common import booking, settings_defaults as sd, ui_layout, ui_theme as theme, ui_widgets
from main_window import not_done
from main_window.booking_dialog import BookingDialog

from test_abbrev_tab_2026_12_22 import _add, _rows, _saved, page, said  # noqa: F401
from test_booking_2026_12_23 import CLINIC, desk  # noqa: F401


# ── F8、F9、F10 ──────────────────────────────────────────────────────
def test_each_step_has_its_own_words_and_every_step_exists():
    marked = re.findall(r'not_done\.at\("([^"]+)"\)', inspect.getsource(main))
    assert set(marked) == set(not_done._WORDS) and len(marked) == len(set(marked))
    not_done.at("送出")
    title, text = not_done.words("F9")
    assert title == "F9：不確定同意書有沒有送出" and "確定沒有送出再重做" in text
    not_done.at("F8:空白")
    assert not_done.words("F8")[0] == "F8 沒有輸入"
    not_done.at("")
    assert not_done.words("F9") is None


def test_another_hotkey_thread_never_sees_this_step():
    not_done.at("填寫")
    seen = []
    other = threading.Thread(target=lambda: seen.append(not_done.words("F1")))
    other.start()
    other.join()
    not_done.at("")
    assert seen == [None]


def test_f8_says_so_when_nothing_was_typed(monkeypatch):
    class _Keyboard:
        def write(self, _text):
            raise OSError
    recorded = []
    monkeypatch.setattr(main, "_record_his_action", lambda *_a, **k: recorded.append(k["outcome"]))
    monkeypatch.setattr(main, "_load_f8_quick_text", lambda: "abc")
    monkeypatch.setattr(main.hotkey_modules, "keyboard", None)
    assert main.script_F8_quick_text() is False and "鍵盤" in not_done.words("F8")[1]
    monkeypatch.setattr(main.hotkey_modules, "keyboard", _Keyboard())
    assert main.script_F8_quick_text() is False and "一部分" in not_done.words("F8")[1]
    assert recorded == [main._LEDGER_FAILED]
    monkeypatch.setattr(_Keyboard, "write", lambda self, _text: None)
    assert main.script_F8_quick_text() is True
    monkeypatch.setattr(main, "_load_f8_quick_text", lambda: "")
    assert main.script_F8_quick_text() is False and "空的" in not_done.words("F8")[1]


def test_consent_form_without_the_hospital_window(monkeypatch):
    monkeypatch.setattr(main, "_find_hospital_main_window", lambda: 0)
    assert main.script_F9_F10_consent_form_adaptive("MO04", label="F9") is False
    assert not_done.words("F9")[0] == "F9：同意書沒有開"


@pytest.mark.parametrize("ends", [False, RuntimeError("x")])
def test_the_notice_comes_with_the_result(monkeypatch, ends):
    from types import SimpleNamespace
    said_so, finished = [], threading.Event()
    monkeypatch.setattr(main, "put_ui_message", lambda _q, message: "閒置" in message.text and finished.set())
    monkeypatch.setattr(main.time, "sleep", lambda _s: None)
    app = SimpleNamespace(
        _subsystem_lock=threading.RLock(), _subsystem_running=False, _subsystem_token=0, _subsystem_thread=None,
        _subsystem_thread_ident=None, _subsystem_current_hotkey=None, _notice_stack=None, ui_queue=None,
        _show_notice=lambda *a, **k: said_so.append((a, k["level"])), _run_on_ui_thread=lambda f: f())

    def work():
        not_done.at("填寫")
        if isinstance(ends, Exception):
            raise ends
        return ends
    main.AutomationApp.run_subsystem_in_thread(app, work, "F10")
    assert finished.wait(20)
    assert [(a[0], level) for a, level in said_so] == [("F10：同意書還沒送出", "warn")]


# ── 掛號 ─────────────────────────────────────────────────────────────
def test_the_clinic_can_be_asked_again_and_what_was_typed_stays(tk_root):
    import time
    answers = [booking.Unreachable("連不上"), booking.Slot("1#1#D00001", "台中", False)]
    window = BookingDialog(tk_root, theme.Fonts(tk_root, 1.0), CLINIC, lambda: None, lambda *_a: _raise(answers.pop(0)))

    def until(words):
        end = time.monotonic() + 30
        while words not in window._status.get():
            assert time.monotonic() < end
            tk_root.update()
            time.sleep(0.01)
    until("還不知道")
    window._patient.set("A123456789")
    assert window._next.cget("text") == "再確認一次"
    window._next.invoke()
    until("可以掛")
    assert window._next.cget("text") == "下一步" and window._patient.get() == "A123456789" and not answers
    window.destroy()


def _raise(answer):
    if isinstance(answer, Exception):
        raise answer
    return answer


@pytest.mark.parametrize("answer", [booking.NotBooked("連不上院方，沒有送出。"), booking.Reply("掛號失敗 !! 錯誤原因:生日不符...", False)])
def test_a_refused_booking_can_be_corrected(desk, answer):  # noqa: F811
    one = desk(answer)
    one.type()
    one.press("下一步")
    one.press("確定掛號")
    one.until(lambda: "回去修改" in one.text() and "確定掛號" not in one.text())
    one.press("回去修改")
    assert one.window._patient.get() == "A123456789" and "下一步" in one.text() and len(one.sent) == 1


# ── 縮寫 ─────────────────────────────────────────────────────────────
@pytest.fixture
def cannot_save(monkeypatch):
    from cmuh_common import abbrev_tab

    def fail(*_args):
        raise PermissionError
    return lambda: monkeypatch.setattr(abbrev_tab, "save_abbrev_config", fail)


def test_an_abbreviation_that_was_not_saved_is_not_shown(page, said, cannot_save):  # noqa: F811
    _add(page, "zz8", "a")
    before = _saved(page)
    cannot_save()
    _add(page, "zz9", "打了很久的字")
    assert "zz9" not in _rows(page) and "沒有存好" in said["shown"][-1][1]
    assert page.abbrev_text.get("1.0", "end-1c") == "打了很久的字" and page.abbrev_var.get() == "zz9"
    said["keep"] = False
    page._abbrev_tree.selection_set(_rows(page)["zz8"])
    page.root.update()
    page._abbrev_delete_selected()
    page._abbrev_reset_defaults()
    assert "zz8" in _rows(page) and _saved(page) == before


def test_the_switch_goes_back_when_it_was_not_saved(page, cannot_save):  # noqa: F811
    was = page._abbrev_config_cache.enabled
    cannot_save()
    page.abbrev_enabled_var.set(not was)
    page._abbrev_on_toggle()
    assert page._abbrev_config_cache.enabled is was and page.abbrev_enabled_var.get() is was


# ── 設定頁 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("kind", [ttk.Combobox, ttk.Spinbox])
def test_scrolling_over_a_field_never_changes_it(tk_root, kind):
    ui_widgets.install(tk_root)
    area = ui_layout.ScrollArea(tk_root)
    area.place(x=0, y=0, width=300, height=100)
    field = kind(area.body, values=("甲", "乙", "丙"))
    field.set("乙")
    field.pack()
    ttk.Frame(area.body, height=900, width=20).pack()
    area.follow_wheel()
    tk_root.update()
    field.event_generate("<MouseWheel>", delta=-120)
    tk_root.update()
    moved = area._canvas.yview()[0]
    area.destroy()
    assert field.winfo_exists() == 0 and moved > 0


def test_the_field_keeps_its_value(tk_root):
    area = ui_layout.ScrollArea(tk_root)
    field = ttk.Combobox(area.body, values=("甲", "乙", "丙"))
    field.set("乙")
    field.pack()
    area.pack()
    area.follow_wheel()
    tk_root.update()
    field.event_generate("<MouseWheel>", delta=-120)
    tk_root.update()
    kept = field.get()
    area.destroy()
    assert kept == "乙"


def test_the_summary_shows_no_names_addresses_or_text():
    words = " ".join(sd.describe(group.key) for group in sd.SETTINGS_GROUPS)
    private = [*sd.default_threshold_settings()["alert_email_recipients"], sd.F8_QUICK_TEXT_DEFAULT,
               *(one["name"] for one in sd.default_for("doctors")), *(one["name"] for one in sd.default_for("r_doctor").values())]
    assert not [n for n, one in enumerate(private) if one and one in words] and "@" not in words


def test_nothing_is_ticked_at_first_and_only_the_ticked_group_goes(tk_root, monkeypatch):
    from main_window import settings_tab
    from main_window.page_dialog import PageDialog

    class _App(settings_tab.SettingsTabMixin):
        root, _shell_fonts = tk_root, theme.Fonts(tk_root, 1.0)
        asked: list = []

        def _restore_settings_defaults(self, keys):
            self.asked.append(keys)
    app = _App()
    app.open_restore_defaults_dialog()
    window = next(w for w in tk_root.winfo_children() if isinstance(w, PageDialog))

    def walk(top):
        for one in top.winfo_children():
            yield one
            yield from walk(one)
    ticks = [w for w in walk(window) if isinstance(w, ttk.Checkbutton)]
    go = next(w for w in walk(window) if isinstance(w, ttk.Button) and str(w.cget("text")).startswith("還原"))
    assert len(ticks) == len(sd.SETTINGS_GROUPS) and not any(t.instate(["selected"]) for t in ticks) and go.instate(["disabled"])
    ticks[1].invoke()
    assert go.cget("text") == "還原 1 組" and go.instate(["!disabled"])
    go.invoke()
    assert app.asked == [[sd.SETTINGS_GROUPS[1].key]] and not window.winfo_exists()


def test_restoring_can_be_undone_unless_it_was_changed_again(tmp_path):
    def path(name):
        return str(tmp_path / name)
    (tmp_path / "doctors.json").write_text('[{"name": "吳承翰", "doc_no": "D1"}]', encoding="utf-8")
    (tmp_path / "auto_reboot_settings.json").write_text('{"enabled": true, "time": "01:00"}', encoding="utf-8")
    report = sd.restore_defaults(["doctors", "auto_reboot"], conf_path=path)
    (tmp_path / "auto_reboot_settings.json").write_text('{"enabled": true, "time": "02:00"}', encoding="utf-8")
    failures = sd.undo_restore(report, conf_path=path)
    assert [key for key, _why in failures] == ["auto_reboot"] and "又改過" in failures[0][1]
    assert json.loads((tmp_path / "doctors.json").read_text(encoding="utf-8"))[0]["name"] == "吳承翰"
    assert json.loads((tmp_path / "auto_reboot_settings.json").read_text(encoding="utf-8"))["time"] == "02:00"
    assert not list(tmp_path.glob("*.undo"))


# ── 顏色 ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("ink, fill", [(theme.QUIET, theme.PICKED.fill), (theme.FADED, theme.KEY), (theme.FADED, theme.SURFACE), (theme.DONE.ink, theme.PICKED.fill)])
def test_quiet_text_can_still_be_read(ink, fill):
    assert theme.contrast(ink, fill) >= 4.5
