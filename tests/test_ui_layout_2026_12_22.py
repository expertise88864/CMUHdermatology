"""共用排版：卡片的一行、開關、可捲動的內容區。"""
import tkinter as tk
from tkinter import ttk

import pytest

from cmuh_common import ui_layout, ui_widgets


@pytest.fixture
def stage(tk_root):
    ui_widgets.install(tk_root)
    tk_root.geometry("1200x500+0+0")
    frame = ttk.Frame(tk_root)
    frame.place(x=0, y=0, width=1100, height=300)
    yield frame
    frame.destroy()


def test_rows_share_one_left_line_and_one_right_line(stage):
    box = ui_layout.card(stage)
    sides = [ui_layout.row(box, "名稱"), ui_layout.row(box, "很長很長的名稱", "說明文字")]
    for side in sides:
        ttk.Button(side, text="開啟").pack()
    stage.update()
    assert len({s.winfo_rootx() + s.winfo_width() for s in sides}) == 1
    assert len({s.master.winfo_children()[0].winfo_rootx() for s in sides}) == 1


def test_a_note_held_by_a_variable_can_change(stage):
    note = tk.StringVar(stage, "查詢中")
    side = ui_layout.row(ui_layout.card(stage), "狀態", note)
    note.set("一切正常")
    stage.update()
    words = side.master.winfo_children()[0].winfo_children()
    assert stage.getvar(str(words[1].cget("textvariable"))) == "一切正常"


def test_the_switch_turns_its_variable_on_and_off(stage):
    on = tk.BooleanVar(stage, False)
    switch = ttk.Checkbutton(stage, style="Switch.TCheckbutton", variable=on)
    switch.pack()
    stage.update()
    for expected in (True, False):
        x, y = switch.winfo_width() // 2, switch.winfo_height() // 2
        switch.event_generate("<Enter>", x=x, y=y)
        switch.event_generate("<ButtonPress-1>", x=x, y=y)
        switch.event_generate("<ButtonRelease-1>", x=x, y=y)
        stage.update()
        assert on.get() is expected


def test_the_content_stops_growing_on_a_wide_screen(stage):
    area = ui_layout.ScrollArea(stage, 300)
    area.pack(fill="both", expand=True)
    ttk.Label(area.body, text="內容").pack(fill="x")
    stage.update()
    assert area.body.winfo_width() == ui_layout.px(stage, 300)


@pytest.mark.parametrize("lines, moves", [(2, False), (60, True)])
def test_the_wheel_scrolls_only_when_there_is_more_below(stage, lines, moves):
    area = ui_layout.ScrollArea(stage)
    area.pack(fill="both", expand=True)
    for i in range(lines):
        ttk.Label(area.body, text=f"第 {i} 行").pack()
    area.follow_wheel()
    stage.update()
    area.body.winfo_children()[0].event_generate("<MouseWheel>", delta=-120)
    stage.update()
    assert (area._canvas.yview()[0] > 0) is moves
    area.to_top()
    assert area._canvas.yview()[0] == 0


def test_the_duty_heading_is_readable_and_unknown_text_is_kept():
    from main_window.sidebar import duty_title
    assert duty_title("今日(12/22 週二) 值班:") == "今日值班　12/22 週二"
    assert duty_title("今日值班: ...") == "今日值班: ..."
