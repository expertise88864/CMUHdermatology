"""共用排版：卡片的一行、開關、可捲動的內容區。"""
import tkinter as tk
from tkinter import ttk

import pytest

from cmuh_common import ui_layout, ui_theme, ui_widgets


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
    from main_window.sidebar import duty_day
    assert duty_day("今日(12/22 週二) 值班:") == ("今天", "12/22")
    assert duty_day("當週(12/26 週六) 值班:") == ("週六", "12/26")
    assert duty_day("今日 值班:") == ("今日", "")


# ── 各種螢幕大小 ─────────────────────────────────────────────────────
@pytest.mark.parametrize("width, height, dpi, scale", [
    (1920, 1080, 1.25, 0.9),                                # 使用者看過、指定 0.9 倍的那台
    (1024, 768, 1, 1), (1280, 1024, 1, 1), (1366, 768, 1, 1), (1366, 768, 1.25, 0.9),
    (1920, 1080, 1, 1.125), (2560, 1440, 1, 1.4), (3840, 2160, 2, 1.125), (3840, 2160, 1.5, 1.4)])
def test_text_size_follows_the_screen_but_never_gets_too_small(width, height, dpi, scale):
    assert ui_theme.screen_scale(width, height, dpi) == scale


def test_the_screen_is_fitted_once_and_small_fixed_windows_are_left_alone(monkeypatch):
    """浮動門診、桌寵的框寫死成像素，字跟著放大就會超出框。"""
    monkeypatch.setattr(ui_theme, "_windows_scaling", None)

    class _Root:
        scaling = 96 / 72

        def __init__(self):
            self.tk = self

        def call(self, *words):
            if len(words) == 3:
                self.scaling = words[2]
            return self.scaling

        def winfo_fpixels(self, _inch):
            return self.scaling * 72

        def winfo_screenwidth(self):
            return 1920

        def winfo_screenheight(self):
            return 1080

        def nametowidget(self, _name):
            return self

    root = _Root()
    before = ui_theme.plain_points(root, 10)
    ui_theme.fit_screen(root)
    ui_theme.fit_screen(root)
    assert root.scaling == pytest.approx(96 / 72 * 1.125)
    assert ui_theme.plain_points(root, 10) == before == -13

    opened_again = _Root()                  # 換算比例由所有視窗共用，關掉也不還原
    opened_again.scaling = root.scaling
    ui_theme.fit_screen(opened_again)
    assert opened_again.scaling == pytest.approx(96 / 72 * 1.125)
    assert ui_theme.plain_points(opened_again, 10) == -13


def test_columns_are_equally_wide_and_stack_when_narrow(stage):
    columns = ui_layout.Columns(stage, least=300)
    columns.pack(fill="x")
    boxes = [columns.add() for _ in range(3)]
    for box in boxes:
        ttk.Label(box, text="內容").pack()

    def places(width):
        stage.place_configure(width=width)
        for _ in range(4):
            stage.update()
        return [(b.winfo_x(), b.winfo_y(), b.winfo_width()) for b in boxes]

    wide = places(1100)
    assert len({y for _x, y, _w in wide}) == 1 and max(w for *_, w in wide) - min(w for *_, w in wide) <= 1
    assert wide[0][0] == 0 and abs(wide[2][0] + wide[2][2] - 1100) <= 1
    narrow = places(700)
    assert len({y for _x, y, _w in narrow}) == 3 and {(x, w) for x, _y, w in narrow} == {(0, 700)}


def test_a_page_with_one_block_is_centered(stage):
    area = ui_layout.ScrollArea(stage, 600, centered=True)
    area.pack(fill="both", expand=True)
    ttk.Label(area.body, text="內容").pack(fill="x")
    stage.place_configure(width=1000, height=300)
    for _ in range(4):
        stage.update()
    left = area.body.winfo_rootx() - stage.winfo_rootx()
    right = stage.winfo_rootx() + 1000 - area.body.winfo_rootx() - area.body.winfo_width()
    assert area.body.winfo_width() == 600 and abs(left - right) <= 20       # 右邊有捲軸


def test_content_added_after_the_page_has_its_size_still_shows(stage):
    """2026-12-23 設定頁一度整頁空白：分頁先有大小，之後才放內容。"""
    stage.place_configure(width=1000, height=300)
    stage.update()
    block = ui_layout.centered(stage, 600)
    stage.update()
    assert (block.winfo_x(), block.winfo_width(), block.winfo_height()) == (200, 600, 300)
    stage.place_configure(width=500)
    for _ in range(3):
        stage.update()
    assert (block.winfo_x(), block.winfo_width()) == (0, 500)


def test_buttons_wrap_instead_of_being_cut_off(stage):
    row = ui_layout.Flow(stage)
    row.pack(fill="x")
    buttons = [row.add(ttk.Button(row, text=f"第 {n} 個按鈕")) for n in range(8)]

    def lines(width):
        stage.place_configure(width=width)
        for _ in range(4):
            stage.update()
        assert all(b.winfo_x() + b.winfo_width() <= width and b.winfo_y() + b.winfo_height() <= row.winfo_height()
                   for b in buttons)
        return len({b.winfo_y() for b in buttons})

    assert lines(1100) == 1
    assert lines(400) > 1
    assert lines(1100) == 1


def test_a_window_is_never_larger_than_the_screen(tk_root, monkeypatch):
    window = tk.Toplevel(tk_root)
    monkeypatch.setattr(window, "winfo_screenwidth", lambda: 800, raising=False)
    monkeypatch.setattr(window, "winfo_screenheight", lambda: 600, raising=False)
    ui_layout.open_window(window, 5000, 5000, least=(5000, 100))
    window.update()
    assert window.winfo_width() <= 800 and window.winfo_height() <= 600 and window.minsize()[0] <= 800
    window.destroy()


@pytest.mark.parametrize("text, width, rows", [
    ("請先看 HIS 裡的同意書", 7, ["請先看 HIS 裡", "的同意書"]),              # 英文前後的空白不會提早換行
    ("看游標所在的欄位，再決定", 8, ["看游標所在的欄", "位，再決定"]),           # 標點不放在開頭
    ("做完還可以按「復原」。", 7, ["做完還可以按", "「復原」。"]),
    ("第一行\n第二行", 9, ["第一行", "第二行"])])
def test_lines_break_where_a_reader_expects(text, width, rows):
    class _Font:
        def measure(self, words):
            return sum(0.5 if c.isascii() else 1 for c in words)
    assert ui_layout.broken_up(text, _Font(), width) == "\n".join(rows)
