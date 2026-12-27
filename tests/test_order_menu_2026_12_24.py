"""F4 醫令選單：清單、選單視窗，和一個接一個打進 HIS 時的保護。全部用假的醫院系統。"""
import threading
from types import SimpleNamespace

import pytest

from cmuh_common import his_input, his_orders, ui_theme as theme
from cmuh_common.his_diagnosis import Control, Stopped
from cmuh_common.his_orders import Order
from cmuh_common.hotkey_state import SubsystemInterrupted
from cmuh_common.settings_defaults import default_threshold_settings
from main_window import ask_doctor, order_menu

KOH, FREEZE, NITROGEN = Order("KOH examination", "13017"), Order("Cryotherapy-simple", "51021"), Order("Liquid nitrogen", "51017")


# ── 清單 ──
def test_the_menu_the_doctor_asked_for():
    rows = his_orders.load(default_threshold_settings())
    assert [row.code for row in rows] == ["13017", "51021", "51017", "51009", "48011", "48025", "51004"]
    assert rows[0].name == "KOH examination" and his_orders.load({}) == rows


@pytest.mark.parametrize("saved", ["x", [], [{"name": "A", "code": "13017"}, 3], [{"name": "A", "code": "13O17"}], [{"name": "", "code": "13017"}],
                                   [{"name": "A", "code": "13017"}, {"name": "B", "code": "13017"}]])
def test_a_damaged_list_is_not_offered(saved):
    assert len(his_orders.load({"order_menu": saved})) == 7


@pytest.mark.parametrize("rows, says", [
    ([], "至少"), ([Order("", "13017")], "名稱"), ([Order("A", "")], "4 到 8 位"), ([Order("A", "１３０１７")], "4 到 8 位"),
    ([Order("A", "123456789")], "4 到 8 位"), ([KOH, FREEZE, Order("B", "13017")], "第 1 項和第 3 項"), ([Order(str(n), str(10000 + n)) for n in range(21)], "最多"),
])
def test_what_cannot_be_saved(rows, says):
    assert says in his_orders.problem(rows)


def test_what_is_saved_comes_back():
    assert his_orders.load({"order_menu": his_orders.dump([FREEZE, KOH])}) == [FREEZE, KOH]


# ── 輸入 ──
class Hospital:
    """假的 HIS：醫令格線共用一個輸入框（視窗代號 50），打完按 Enter 換到下一列的空格。"""

    MAIN, NOTE, CELL = 7, 20, 50

    def __init__(self, monkeypatch):
        self.focus, self.cell = self.NOTE, ""
        self.where = {self.CELL: (300, 80), self.NOTE: (0, 1000), 60: (420, 40), 7: (0, 1920)}
        self.kind = {self.CELL: "TInplaceEdit", self.NOTE: "TMemo", 60: "TInplaceEdit"}
        self.text = {self.NOTE: "acne"}
        self.sent, self.enabled, self.main, self.alive = [], True, self.MAIN, True
        self.on_enter = self.on_menu = lambda: None

        def rect(hwnd, box):
            left, wide = self.where[hwnd]
            box._obj.left, box._obj.right, box._obj.top, box._obj.bottom = left, left + wide, 0, 1000
            return 1

        windll = SimpleNamespace(user32=SimpleNamespace(GetWindowRect=rect, IsWindowEnabled=lambda _h: self.enabled, IsWindow=lambda _h: self.alive))
        for module in (his_input, his_orders):
            monkeypatch.setattr(module, "ctypes", SimpleNamespace(windll=windll, byref=his_input.ctypes.byref))
        self.controls = [Control(self.NOTE, "tmemo", 0, 300, 1000, 500)]
        for module, names in {
            his_orders: {
                "_find_hospital_main_window": lambda: self.main, "controls_of": lambda _m: self.controls, "text_of": lambda c: self.text[c.hwnd],
                "ensure_hospital_foreground": lambda _h: None, "get_thread_focus": lambda _h: self.focus, "_FOCUS_BACK": 0.05, "_SETTLE": 0.0},
            his_input: {
                "_find_hospital_main_window": lambda: self.main, "_ensure_hospital_foreground": lambda _h: None, "_force_ime_english": lambda _h: None,
                "_get_thread_focus": lambda _h: self.focus, "_his_menu_id": lambda *_a: 221, "_send_yiling_menu_command": self.menu,
                "_get_class_name_of": lambda h: self.kind[h], "_wm_gettext_timeout_ex": lambda _h: (self.cell, True),
                "_send_chars_to_window": self.chars, "_send_enter_to_window": self.enter, "_record_his_action": lambda *_a, **_k: None,
                "_mark_hotkey_action_time": lambda: None},
        }.items():
            for name, stand_in in names.items():
                monkeypatch.setattr(module, name, stand_in)
        real = his_input._wait_for_next_code_cell
        monkeypatch.setattr(his_input, "_wait_for_next_code_cell", lambda main, before: real(main, before, timeout=0.06, poll=0.01))

    def menu(self, _main, _id):
        self.focus = self.CELL
        self.on_menu()
        return True

    def chars(self, hwnd, code):
        assert hwnd == self.CELL and self.cell == ""
        self.cell = code
        return True

    def enter(self, _hwnd):
        self.sent.append(self.cell)
        self.cell = ""
        self.on_enter()
        return True


def _enter(hospital, *orders):
    done = []
    page = his_orders.look()
    try:
        his_orders.enter(page, orders, done)
    except Stopped as reason:
        return done, str(reason)
    return done, ""


def test_several_orders_go_in_one_after_another(monkeypatch):
    hospital = Hospital(monkeypatch)
    assert _enter(hospital, KOH, FREEZE, NITROGEN) == ([KOH, FREEZE, NITROGEN], "")
    assert hospital.sent == ["13017", "51021", "51017"]


@pytest.mark.parametrize("change", ["cell in another column", "cell not empty", "a note"])
def test_the_second_one_only_goes_into_an_empty_cell_of_the_same_column(monkeypatch, change):
    hospital = Hospital(monkeypatch)

    def after_the_first():
        if hospital.sent and change == "cell in another column":
            hospital.focus = 60
        elif hospital.sent and change == "cell not empty":
            hospital.cell = "51017"
        elif hospital.sent:
            hospital.focus = hospital.NOTE

    hospital.on_menu = after_the_first
    done, why = _enter(hospital, KOH, FREEZE, NITROGEN)
    assert done == [KOH] and hospital.sent == ["13017"] and "Cryotherapy-simple" in why


@pytest.mark.parametrize("what", ["note", "window"])
def test_another_chart_while_choosing_stops_everything(monkeypatch, what):
    hospital = Hospital(monkeypatch)
    page = his_orders.look()
    if what == "window":
        hospital.main = 8
    else:
        hospital.text[hospital.NOTE] = "psoriasis"
    with pytest.raises(Stopped, match="換了病人"):
        his_orders.enter(page, [KOH], [])
    assert hospital.sent == []


def test_another_window_between_two_orders_stops_the_rest(monkeypatch):
    hospital = Hospital(monkeypatch)
    hospital.on_enter = lambda: setattr(hospital, "main", 8)
    done, why = _enter(hospital, KOH, FREEZE)
    assert done == [KOH] and hospital.sent == ["13017"] and "換了病人" in why


@pytest.mark.parametrize("controls", [[], [Control(20, "tmemo", 0, 300, 200, 500)]])
def test_no_menu_when_the_chart_cannot_be_read(monkeypatch, controls):
    hospital = Hospital(monkeypatch)
    hospital.controls = controls
    with pytest.raises(Stopped, match="沒有打開選單"):
        his_orders.look()


def test_a_window_that_was_not_compared_gets_nothing(monkeypatch):
    """比對完到送出之間換了一個主視窗。"""
    hospital = Hospital(monkeypatch)
    monkeypatch.setattr(his_orders, "_focus_is_back", lambda _page: setattr(hospital, "main", 8) or True)
    done, why = _enter(hospital, KOH)
    assert done == [] and hospital.sent == [] and "沒有輸入" in why


def test_closing_the_hospital_window_ends_the_wait(monkeypatch):
    hospital = Hospital(monkeypatch)

    def gone():
        hospital.enabled = hospital.alive = False

    hospital.on_enter = gone
    done, why = _enter(hospital, KOH, FREEZE)
    assert done == [KOH] and "關掉了" in why


def test_the_hospital_may_write_the_order_into_the_chart(monkeypatch):
    hospital = Hospital(monkeypatch)
    hospital.on_enter = lambda: hospital.text.update({hospital.NOTE: "acne\nKOH"})
    assert _enter(hospital, KOH, FREEZE)[1] == ""


def test_a_question_from_the_hospital_is_waited_for(monkeypatch):
    hospital = Hospital(monkeypatch)
    waited = []

    def ask():
        hospital.enabled = len(hospital.sent) != 1

    def sleep(_seconds):
        if not hospital.enabled:
            waited.append(list(hospital.sent))
            hospital.enabled = len(waited) > 3

    hospital.on_enter = ask
    monkeypatch.setattr(his_orders, "_sleep_interruptible", sleep)
    assert _enter(hospital, KOH, FREEZE)[1] == "" and hospital.sent == ["13017", "51021"]
    assert waited and all(sent == ["13017"] for sent in waited)


def test_a_field_that_gets_the_cursor_back_late_is_not_taken_for_the_code_cell(monkeypatch):
    """選單關掉後游標還沒回到原來那一格，選單命令又沒有作用：不可以打進剛拿回游標的那一格。"""
    hospital = Hospital(monkeypatch)
    hospital.kind[30], hospital.where[30] = "TEdit", (10, 60)
    hospital.focus = 30
    page = his_orders.look()
    hospital.focus = hospital.MAIN
    hospital.on_menu = lambda: setattr(hospital, "focus", 30)
    with pytest.raises(Stopped, match="等不到代碼輸入欄"):
        his_orders.enter(page, [KOH], [])
    assert hospital.sent == []


def test_a_half_typed_code_is_never_submitted(monkeypatch):
    hospital = Hospital(monkeypatch)
    monkeypatch.setattr(his_input, "_send_chars_to_window", lambda *_a: False)
    done, why = _enter(hospital, KOH, FREEZE)
    assert done == [] and hospital.sent == [] and "打到一半" in why


def test_no_hospital_window(monkeypatch):
    monkeypatch.setattr(his_orders, "_find_hospital_main_window", lambda: 0)
    with pytest.raises(Stopped, match="找不到"):
        his_orders.look()


# ── 選單 ──
@pytest.fixture
def chooser(tk_root):
    window = order_menu.OrderChooser(tk_root, theme.Fonts(tk_root), his_orders.load({}))
    yield window
    window.close()


def _key(window, char):
    window._typed(SimpleNamespace(char=char))


def test_nothing_is_ticked_and_nothing_can_be_entered_at_first(chooser):
    assert chooser._enter.instate(["disabled"])
    chooser._accept()
    assert not chooser.closed.is_set() and chooser.answer == []


def test_number_keys_tick_and_the_order_is_the_list_order(chooser):
    for char in "3", "1", "2", "2", "9", "0", "a", "１":
        _key(chooser, char)
    chooser._accept()
    assert chooser.answer == [KOH, NITROGEN] and chooser.closed.is_set()


@pytest.mark.parametrize("on, entered", [("取消", []), ("帶入", [KOH]), (None, [KOH])])
def test_enter_on_cancel_cancels(chooser, monkeypatch, on, entered):
    """Tab 移到「取消」再按 Enter：以前照樣帶入。"""
    buttons = {b.cget("text"): b for b in chooser._enter.master.winfo_children() if b.winfo_class() == "TButton"}
    monkeypatch.setattr(chooser.window, "focus_get", lambda: buttons.get(on, chooser.window))
    assert chooser.window.bind("<Return>")
    _key(chooser, "1")
    chooser._entered()
    assert chooser.answer == entered and chooser.closed.is_set()


def test_closing_enters_nothing(chooser):
    _key(chooser, "1")
    chooser.close()
    assert chooser.answer == []


# ── 按下 F4 ──
class App(order_menu.OrderMenuMixin):
    def __init__(self, answer):
        self.threshold_settings, self.answer, self.notices = {}, answer, []

    def _ask_orders(self, orders):
        assert len(orders) == 7
        return self.answer

    def _show_notice(self, title, message="", level="info", auto_close_ms=4000):
        self.notices.append((title, message, level))


def test_cancelling_says_nothing(monkeypatch):
    hospital, app = Hospital(monkeypatch), App([])
    assert app._order_menu_now() is True and app.notices == [] and hospital.sent == []


def test_no_notice_when_everything_went_in(monkeypatch):
    hospital = Hospital(monkeypatch)
    app = App([KOH, NITROGEN])
    assert app._order_menu_now() is True and app.notices == [] and hospital.sent == ["13017", "51017"]


def test_what_did_not_go_in_is_listed_too(monkeypatch):
    hospital, app = Hospital(monkeypatch), App([KOH, FREEZE, NITROGEN])
    hospital.on_menu = lambda: hospital.sent and setattr(hospital, "focus", 60)
    assert app._order_menu_now() is False
    title, message, level = app.notices[0]
    sent, left = message.split("還沒輸入")
    assert title == "醫令沒有全部輸入" and level == "warn" and "13017" in sent and "51021" in left and "51017" in left


def test_f12_says_how_far_it_got(monkeypatch):
    hospital, app = Hospital(monkeypatch), App([KOH, FREEZE])

    def stop():
        raise SubsystemInterrupted("F12")

    hospital.on_enter = stop
    with pytest.raises(SubsystemInterrupted):
        app._order_menu_now()
    assert app.notices[0][0] == "已中止輸入醫令"


def test_a_window_that_cannot_open_enters_nothing():
    def broken():
        raise RuntimeError("no window")

    with pytest.raises(Stopped, match="開不起來"):
        ask_doctor.ask(lambda call: call() or True, broken)
    assert ask_doctor.ask(lambda _call: False, broken) is None


def test_the_answer_is_waited_for():
    class Window:
        def __init__(self):
            self.closed = threading.Event()

        def show(self):
            threading.Timer(0.03, self.closed.set).start()

        def close(self):
            self.closed.set()

    assert ask_doctor.ask(lambda call: call() or True, Window).closed.is_set()


# ── 等醫師勾選的時候，寵物先出來（使用者 2026-12-25：用熱鍵時寵物會消失）──

class Screen:
    """假的 Windows：一個寵物視窗；`stuck` 時藏不起來。"""

    def __init__(self):
        self.visible, self.stuck = True, False

    def IsWindow(self, _hwnd):
        return True

    def IsWindowVisible(self, _hwnd):
        return self.visible

    def ShowWindowAsync(self, _hwnd, _how):
        self.visible = self.visible and self.stuck

    def ShowWindow(self, _hwnd, _how):
        self.visible = True


@pytest.fixture
def pet(monkeypatch):
    from cmuh_common.desk_pet import overlay
    screen, guard = Screen(), overlay.OverlayGuard()
    guard.register(1)
    monkeypatch.setattr(overlay, "_user32", lambda: screen)
    monkeypatch.setattr(overlay, "HIDE_WAIT_S", .05)
    monkeypatch.setattr(ask_doctor, "GUARD", guard)
    return SimpleNamespace(screen=screen, guard=guard)


def _later(job):
    """主執行緒：過一下才輪到。"""
    threading.Timer(.05, job).start()
    return True


def _window(pet, seen):
    closed = threading.Event()

    def show():
        pet.guard.restore_pending()                 # 主執行緒的寵物動畫
        seen.append(pet.screen.visible)
        closed.set()
    return SimpleNamespace(closed=closed, show=show, close=closed.set)


def test_the_pet_is_there_while_choosing_and_hidden_again_before_typing(pet):
    seen = []
    with pet.guard.hidden() as ok:
        assert ok and not pet.screen.visible
        assert ask_doctor.ask(_later, lambda: _window(pet, seen)) is not None
        assert seen == [True] and not pet.screen.visible and pet.guard.suspended
    pet.guard.restore_pending()
    assert pet.screen.visible and not pet.guard.suspended


def test_nothing_is_typed_when_the_pet_cannot_hide_again(pet):
    def window():
        made = _window(pet, [])
        pet.screen.stuck = True
        return made
    with pet.guard.hidden():
        pet.screen.stuck = False
        with pytest.raises(Stopped, match="寵物"):
            ask_doctor.ask(_later, window)
        assert pet.guard.suspended
    assert not pet.guard.suspended


def test_the_pet_is_hidden_again_after_f12(pet, monkeypatch):
    def stop():
        raise SubsystemInterrupted("F12")
    monkeypatch.setattr(ask_doctor, "check_stop", stop)
    open_window = SimpleNamespace(closed=threading.Event(), show=lambda: pet.guard.restore_pending(), close=lambda: None)
    with pet.guard.hidden():
        with pytest.raises(SubsystemInterrupted):
            ask_doctor.ask(_later, lambda: open_window)
        assert pet.guard.suspended and not pet.screen.visible
    assert not pet.guard.suspended
