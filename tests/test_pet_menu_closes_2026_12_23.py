"""寵物的右鍵選單：點別的地方、再按一次右鍵、按 Esc 都要收得起來（使用者 2026-12-23）。"""
import tkinter as tk

import pytest

from cmuh_common.desk_pet.menu_watch import MenuWatch

LEFT, RIGHT, ESC = 0x01, 0x02, 0x1B


class _Hands:
    """假的滑鼠：每看一次就換下一個狀態。"""

    def __init__(self, *steps, over_menu=False):
        self.steps, self._over, self.closed = list(steps), over_menu, None

    def pressed(self):
        return self.steps.pop(0) if self.steps else set()

    def over_menu(self):
        return self._over

    def close(self):
        self.closed.set(True)


def _show(root, hands, limit=400):
    """假的選單：`close()` 之前不會返回，和 Windows 的一樣。回傳是不是被收起來的。"""
    hands.closed = tk.BooleanVar(root, False)
    ended = tk.BooleanVar(root, False)
    watch = MenuWatch(root, lambda: hands)

    def popup():
        timer = root.after(limit, lambda: ended.set(True))
        hands.closed.trace_add("write", lambda *_: ended.set(True))
        assert not watch.ready                              # 開著時再按右鍵，不會疊第二個
        root.wait_variable(ended)
        root.after_cancel(timer)

    watch.show(popup)
    return hands.closed.get(), watch


@pytest.mark.parametrize("key", [LEFT, RIGHT, ESC])
def test_a_press_outside_closes_it(tk_root, key):
    closed, watch = _show(tk_root, _Hands({RIGHT}, {RIGHT}, set(), set(), {key}))
    assert closed
    assert not watch.ready                                  # 收起來的那一下右鍵不能又打開


def test_the_press_that_opened_it_does_not_close_it(tk_root):
    assert not _show(tk_root, _Hands(*[{RIGHT}] * 40))[0]


def test_choosing_something_in_the_menu_is_left_alone(tk_root):
    assert not _show(tk_root, _Hands(set(), {LEFT}, set(), {LEFT}, over_menu=True))[0]
    assert _show(tk_root, _Hands(set(), {ESC}, over_menu=True))[0]


def test_it_can_be_opened_again_a_moment_later(tk_root):
    now = [10.0]
    watch = MenuWatch(tk_root, _Hands, clock=lambda: now[0])
    shown = []
    assert watch.ready
    watch.show(lambda: shown.append(1))
    assert not watch.ready
    now[0] += 0.5
    assert watch.ready and shown == [1]


def test_without_windows_the_menu_still_opens(tk_root):
    def missing():
        raise AttributeError("WinDLL")
    shown = []
    MenuWatch(tk_root, missing).show(lambda: shown.append(1))
    assert shown == [1]
