"""右下角的提示訊息（main_window/notices.py）。"""
import threading
import tkinter as tk
from types import SimpleNamespace

import pytest

import main
from cmuh_common import ui_theme as theme
from main_window import notices
from main_window.notices import NoticesMixin, NoticeStack

AREA = (0, 0, 1366, 728)


@pytest.fixture
def stack(tk_root, monkeypatch):
    monkeypatch.setattr(notices, "work_area", lambda _w: AREA)
    state = SimpleNamespace(busy=False)
    stack = NoticeStack(tk_root, theme.Fonts(tk_root), lambda: state.busy)
    stack.state = state
    yield stack
    for notice in list(stack.notices):
        notice.close()


def _boxes(stack):
    stack.root.update()
    return [(n.window.winfo_x(), n.window.winfo_y(), n.window.winfo_x() + n.window.winfo_width(),
             n.window.winfo_y() + n.window.winfo_height()) for n in stack.notices]


def _shown(stack):
    return [n.title for n in stack.notices if n.window.state() == "normal"]


def _texts(widget):
    own = [str(widget.cget("text"))] if isinstance(widget, tk.Label) else []
    return own + [t for child in widget.winfo_children() for t in _texts(child)]


def test_long_messages_are_not_cut_off(stack):
    """以前固定 400×110，字多就被切掉。"""
    stack.show("短的", "一行")
    stack.show("長的", "這是一段很長的說明。" * 12, close_ms=None)
    short, long = stack.notices
    assert long.height > short.height * 2
    stack.root.update()

    def lowest(widget):
        return max([widget.winfo_rooty() + widget.winfo_height()] + [lowest(c) for c in widget.winfo_children()])

    assert lowest(long.window) <= long.window.winfo_rooty() + long.window.winfo_height()


def test_notices_never_cover_each_other_and_stay_on_the_screen(stack):
    for title in ("一", "二", "三"):
        stack.show(title, "說明\n" * 3, close_ms=None)
    boxes = _boxes(stack)
    assert all(b[2] <= AREA[2] and b[3] <= AREA[3] and b[0] >= 0 and b[1] >= 0 for b in boxes)
    assert all(upper[3] <= lower[1] for lower, upper in zip(boxes, boxes[1:], strict=False))


def test_closing_one_moves_the_others_down_every_time(stack):
    """以前按「關閉」會留下位置，幾次之後新的提示跑到螢幕外面。"""
    stack.show("留著", "x", close_ms=None)
    home = _boxes(stack)[0]
    for _ in range(12):
        stack.show("下一則", "x")
        stack.notices[0].close()
        stack.notices[-1].title = "留著"
    assert _boxes(stack) == [home]


def test_a_full_screen_drops_the_ones_that_would_close_by_themselves(stack):
    stack.show("要處理的", "x", close_ms=None)
    for i in range(30):
        stack.show(f"第 {i} 則", "x")
    titles = [n.title for n in stack.notices]
    assert titles[0] == "要處理的" and titles[-1] == "第 29 則" and len(titles) < 30
    assert min(b[1] for b in _boxes(stack)) >= 0


def test_the_same_event_is_shown_once(stack):
    stack.show("F2 沒有執行", "第一次")
    stack.show("F2 沒有執行", "第二次")
    assert [n.title for n in stack.notices] == ["F2 沒有執行"] and "第二次" in _texts(stack.notices[0].window)


def test_nothing_covers_his_while_a_hotkey_is_working(stack):
    stack.show("先來的", "x")
    stack.state.busy = True
    stack.refresh()
    assert _shown(stack) == []
    stack.show("執行中來的", "x")
    assert _shown(stack) == []
    stack.state.busy = False
    stack.refresh()
    assert _shown(stack) == ["先來的", "執行中來的"]


def _run_ms(root, ms):
    root.after(ms, root.quit)
    root.mainloop()


def test_time_only_runs_while_it_can_be_read(stack, monkeypatch):
    monkeypatch.setattr(notices, "reading_ms", lambda *_a: 60)
    stack.state.busy = True
    stack.show("等熱鍵", "x")
    _run_ms(stack.root, 160)
    assert stack.notices                        # 還沒顯示過，不可以就這樣消失
    stack.state.busy = False
    stack.refresh()
    stack.notices[0].window.event_generate("<Enter>")
    _run_ms(stack.root, 160)
    assert stack.notices                        # 滑鼠停在上面
    stack.notices[0].window.event_generate("<Leave>")
    _run_ms(stack.root, 160)
    assert not stack.notices


def test_reading_time_grows_with_the_text_but_has_a_limit():
    assert notices.reading_ms("短", 4000) == 4000
    assert 4000 < notices.reading_ms("字" * 60, 4000) < notices.reading_ms("字" * 120, 4000) <= 20_000
    assert notices.reading_ms("字" * 9999, 4000) == 20_000


def test_the_button_does_its_work_once_and_closes(stack):
    done = []
    stack.show("已清除", "x", action=("復原", lambda: done.append(1)))
    stack.notices[0].button.invoke()
    assert done == [1] and not stack.notices


@pytest.mark.parametrize("level", ["info", "warn", "error"])
def test_it_never_takes_the_keyboard(stack, level):
    import ctypes
    import sys
    if sys.platform != "win32":
        pytest.skip("Windows 的視窗屬性")
    from cmuh_common.platform_win import toplevel_hwnd
    stack.show("標題", "x", level)
    style = ctypes.windll.user32.GetWindowLongW(toplevel_hwnd(stack.notices[0].window), -20)
    assert style & 0x08000000 and style & 0x8, "要有 WS_EX_NOACTIVATE 和置頂"


class _Window(NoticesMixin):
    def __init__(self, root):
        self.root, self._shell_fonts, self._subsystem_running = root, theme.Fonts(root), False

    def _run_on_ui_thread(self, callback):
        if threading.current_thread() is threading.main_thread():
            callback()
        else:
            self.root.after(0, callback)
        return True


def test_it_is_visible_while_the_main_window_is_minimised(tk_root, monkeypatch):
    """平常用 HIS 時主視窗縮在工作列；以前這時候提示根本不會出現。"""
    monkeypatch.setattr(notices, "work_area", lambda _w: AREA)
    window = _Window(tk_root)
    tk_root.update()
    before = tk_root.state()
    tk_root.iconify()
    try:
        tk_root.update()
        window._show_notice("F2 沒有執行", "x")
        tk_root.update()
        assert window._notice_stack.notices[0].window.winfo_viewable()
    finally:
        for notice in list(window._notice_stack.notices):
            notice.close()
        tk_root.state(before)


def test_a_notice_that_fails_does_not_break_the_caller(tk_root, monkeypatch, caplog):
    def boom(*_a, **_k):
        raise tk.TclError("壞了")
    monkeypatch.setattr(notices, "Notice", boom)
    _Window(tk_root)._show_notice("標題", "x")
    assert "標題" in caplog.text


@pytest.mark.parametrize("errors, reason, more", [
    ([], False, False), (["連不上"], True, False), (["連不上\n第二行", "還有"], True, True), (["長" * 500], True, False)])
def test_a_failed_update_says_what_to_do_and_stays_short(errors, reason, more):
    text = main._update_failed_text(errors)
    assert "版本與更新" in text and ("原因：" in text) is reason and ("系統日誌" in text) is more
    assert len(text) < 220


# ── 2026-12-24 補審 ──────────────────────────────────────────────────
@pytest.mark.parametrize("answers", [True, False])
def test_a_hotkey_starts_only_after_the_notices_are_gone(monkeypatch, answers):
    """熱鍵在另一條執行緒；要等主視窗真的把提示收好才能動 HIS。主視窗一直沒有回應時也不會卡住。"""
    import queue
    import threading

    import main
    app, order, waiting, done = main.AutomationApp.__new__(main.AutomationApp), [], [], threading.Event()
    app._subsystem_lock, app._subsystem_running, app._subsystem_token = threading.Lock(), False, 0
    app._shutting_down, app.ui_queue, app._notice_stack = False, queue.Queue(), object()
    app._run_on_ui_thread = waiting.append
    app._refresh_notices = lambda: order.append("hidden")
    monkeypatch.setattr(main.time, "sleep", lambda _s: None)
    app.run_subsystem_in_thread(lambda: (order.append("hotkey"), done.set()), "F2")
    if answers:
        assert not done.wait(0.2) and order == []
        waiting.pop()()
    assert done.wait(5) and order == (["hidden", "hotkey"] if answers else ["hotkey"])
