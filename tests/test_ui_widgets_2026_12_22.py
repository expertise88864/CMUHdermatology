"""共用元件外觀：換了樣子之後，滑鼠和鍵盤的操作必須照舊。"""
import tkinter as tk
from tkinter import ttk

import pytest

from cmuh_common import ui_theme as theme, ui_widgets


@pytest.fixture
def window(tk_root):
    before = ttk.Style(tk_root).theme_use()
    ui_widgets.install(tk_root)
    tk_root.geometry("500x400+0+0")
    frame = ttk.Frame(tk_root)
    frame.place(x=0, y=0, width=500, height=400)
    yield frame
    frame.destroy()
    ttk.Style(tk_root).theme_use(before)


def _put(widget, width, height):
    widget.place(x=20, y=20, width=width, height=height)
    widget.update()
    return widget


def _click(widget, x, y):
    widget.event_generate("<Enter>", x=x, y=y)
    widget.event_generate("<Button-1>", x=x, y=y)
    widget.event_generate("<ButtonRelease-1>", x=x, y=y)
    widget.update()


def _where(widget, part):
    """這個部位的中央。"""
    spots = [(x, y) for x in range(0, widget.winfo_width(), 2) for y in range(0, widget.winfo_height(), 2)
             if str(widget.identify(x, y)).endswith(part)]
    assert spots, f"找不到 {part}"
    return spots[len(spots) // 2]


def test_installing_twice_changes_nothing(window):
    style = ui_widgets.install(window.winfo_toplevel())
    assert style.theme_use() == ui_widgets.THEME
    assert ui_widgets.install(window.winfo_toplevel()).theme_use() == ui_widgets.THEME


@pytest.mark.parametrize("name", ["TButton", "Primary.TButton", "Link.TButton"])
def test_buttons_can_be_pressed_and_disabled(window, name):
    pressed = []
    button = _put(ttk.Button(window, text="儲存", style=name, command=lambda: pressed.append(1)), 120, 32)
    _click(button, 60, 16)
    button.state(["disabled"])
    _click(button, 60, 16)
    assert pressed == [1]


def test_checkbox_and_radio_change_their_value(window):
    ticked, choice = tk.BooleanVar(window, False), tk.StringVar(window, "a")
    _click(_put(ttk.Checkbutton(window, text="開啟", variable=ticked), 120, 28), 8, 14)
    _click(_put(ttk.Radiobutton(window, text="乙", value="b", variable=choice), 120, 28), 8, 14)
    assert ticked.get() is True and choice.get() == "b"


def test_the_slider_shows_and_changes_the_value(window):
    value = tk.DoubleVar(window, 0.3)
    scale = _put(ttk.Scale(window, from_=0.3, to=1.0, variable=value), 200, 24)
    left = _where(scale, "slider")[0]
    value.set(1.0)
    scale.update()
    x, y = _where(scale, "slider")
    assert x > left + 100
    scale.event_generate("<Button-1>", x=x, y=y)
    scale.event_generate("<B1-Motion>", x=100, y=y)
    scale.event_generate("<ButtonRelease-1>", x=100, y=y)
    assert 0.5 < value.get() < 0.8


def test_the_scrollbar_can_be_dragged_and_hides_when_everything_fits(window):
    box = tk.Listbox(window, height=5)
    bar = _put(ttk.Scrollbar(window, orient="vertical", command=box.yview), 14, 200)
    box.configure(yscrollcommand=bar.set)
    box.place(x=60, y=20, width=100, height=100)
    window.update()
    assert bar.instate(["disabled"])            # 沒有東西可捲
    box.insert("end", *range(100))
    window.update()
    assert not bar.instate(["disabled"])
    x, y = _where(bar, "thumb")
    bar.event_generate("<Button-1>", x=x, y=y)
    bar.event_generate("<B1-Motion>", x=x, y=y + 80)
    bar.event_generate("<ButtonRelease-1>", x=x, y=y + 80)
    window.update()
    assert box.yview()[0] > 0.2


def test_the_little_arrows_step_the_number(window):
    value = tk.StringVar(window, "1.00")
    spin = _put(ttk.Spinbox(window, from_=0.85, to=1.45, increment=0.05, format="%.2f", textvariable=value), 100, 32)
    _click(spin, *_where(spin, "uparrow"))
    assert value.get() == "1.05"
    _click(spin, *_where(spin, "downarrow"))
    assert value.get() == "1.00"


def test_typing_still_works(window):
    entry = _put(ttk.Entry(window), 160, 32)
    entry.insert(0, "D0001")
    assert entry.get() == "D0001"
    entry.state(["disabled"])
    entry.insert(0, "X")
    assert entry.get() == "D0001"


def test_the_text_box_is_laid_out_with_its_scrollbar(window):
    text = ui_widgets.scrolled_text(window, height=3, wrap="word")
    text.grid(row=0, column=0)
    text.insert("1.0", "內容")
    window.update()
    assert text.get("1.0", "end-1c") == "內容" and text.winfo_ismapped()
    text.grid_remove()
    window.update()
    assert not text.winfo_ismapped()


def test_button_words_are_readable():
    assert theme.contrast(theme.SURFACE, theme.LINK) >= 4.5
    assert theme.contrast(theme.SURFACE, ui_widgets._PRIMARY_HOVER) >= 4.5
    assert theme.contrast(ui_widgets._CHECK_EDGE, theme.SURFACE) >= 3       # 勾選框的框（WCAG 1.4.11）
