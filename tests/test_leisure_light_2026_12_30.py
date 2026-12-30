"""休閒模式輕量化：放掉的圖叫回來要一樣、字先準備、沒變就不重讀（使用者 2026-12-30）。"""
import json
import os
import random
import time
import tkinter as tk
from collections import Counter

import pytest
from PIL import Image, ImageChops

from cmuh_common import cardart, game_art, game_launcher, game_saves, glyph_warmup, leisure_tab, paths


@pytest.fixture
def launcher(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    made = game_launcher.Launcher(tk_root)
    yield made
    for window in list(made._windows.values()):
        if window.exists():
            window.win.destroy()


def drawn(window):
    """畫布上有哪些東西、在哪裡；圖的名字每次不同，只看種類、位置和文字。"""
    cv = window.cv
    return Counter((cv.type(i), tuple(round(x) for x in cv.coords(i)), cv.itemcget(i, "text") if cv.type(i) == "text" else "",
                    bool(cv.itemcget(i, "image")) if cv.type(i) == "image" else "") for i in cv.find_all())


@pytest.mark.parametrize("game_id", ["bigtwo", "sevens", "colorcard", "mahjong", "bridge", "gomoku", "xiangqi", "checkers",
                                     "sudoku", "nonogram", "dinner", "deduction", "dicepoker", "slots"])
def test_a_game_put_away_for_long_comes_back_the_same(launcher, tk_root, game_id):
    random.seed(5)
    launcher.open(game_id)
    window = launcher._windows[game_id]
    window.pause_clock(True)                                    # 電腦對手不要剛好在比對時出牌
    if hasattr(window, "_cancel"):
        window._cancel()
    window.render()
    before, game = drawn(window), window.progress() if game_id != "slots" else None
    assert sum(before.values()) > 5
    window.win.withdraw()
    tk_root.update()
    launcher._let_go(game_id)
    assert not window.cv.find_all() and not getattr(window, "_card_photos", None) and not cardart._cache
    window.wake()
    assert drawn(window) == before
    assert game == (window.progress() if game_id != "slots" else None)


def _settle(tk_root, window):
    """等視窗大小定下來，也讓「大小變了才重畫」的計時跑完。"""
    end = time.monotonic() + .3
    while time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)
    if not window.win.winfo_ismapped():
        pytest.skip("這台機器不顯示視窗")


@pytest.mark.parametrize("asleep", [True, False], ids=["很久", "一下子"])
@pytest.mark.parametrize("back", ["休閒頁", "工作列"])
@pytest.mark.parametrize("game_id", ["bigtwo", "gomoku", "sudoku", "minesweeper"])
def test_a_resized_game_comes_back_at_its_own_size(launcher, tk_root, game_id, back, asleep):
    """放大過的視窗收起來再打開，要照現在的大小畫，不能縮在左上角（PR 193 審查）。"""
    launcher.open(game_id)
    window = launcher._windows[game_id]
    _settle(tk_root, window)
    window.pause_clock(True)
    width, height = window.win.winfo_width(), window.win.winfo_height()
    window.win.geometry(f"{width * 3 // 4}x{height * 3 // 4}")
    _settle(tk_root, window)
    def scale():
        return window.z if game_id == "minesweeper" else window.s

    size, before = (window.cv.winfo_width(), window.cv.winfo_height()), scale()
    if back == "休閒頁":
        window.win.withdraw()
    else:
        window.win.iconify()
    tk_root.update()
    if asleep:
        launcher._let_go(game_id)
    elif game_id == "minesweeper":
        window._fit()
    else:
        window.render()                                         # 收著的時候電腦對手走了一步
    if back == "休閒頁":
        launcher.open(game_id)
    else:
        window.win.deiconify()
    _settle(tk_root, window)
    assert (window.cv.winfo_width(), window.cv.winfo_height()) == size
    assert scale() == pytest.approx(before) and window.cv.find_all()


def test_nothing_is_dropped_while_the_game_is_on_the_screen(launcher, tk_root):
    launcher.open("gomoku")
    window = launcher._windows["gomoku"]
    window.win.update()
    if not window.win.winfo_ismapped():
        pytest.skip("這台機器不顯示視窗")
    launcher._let_go("gomoku")
    assert window.cv.find_all()


def test_putting_away_starts_the_clock_and_coming_back_stops_it(launcher, tk_root, monkeypatch):
    monkeypatch.setattr(game_launcher, "_SPARE_MS", 30)
    launcher.open("gomoku")
    window = launcher._windows["gomoku"]
    window.win.update()
    gone = []
    monkeypatch.setattr(type(window), "let_go", lambda _self: gone.append(1))
    window.hide()
    launcher.open("gomoku")                                     # 馬上叫回來：不能放掉
    end = time.monotonic() + .3
    while time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)
    assert not gone and not launcher._spare
    window.hide()
    end = time.monotonic() + 20
    while not gone and time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)
    assert gone == [1] and not launcher._spare


def test_a_closed_game_is_not_kept(launcher, tk_root):
    launcher.open("sudoku")
    launcher._windows["sudoku"].win.destroy()
    assert "sudoku" not in launcher._windows and not launcher._spare
    launcher.open("sudoku")                                     # 再打開是新的視窗
    assert launcher._windows["sudoku"].exists()


def test_the_letters_of_games_are_remembered_without_saying_which_game(launcher, tk_root, tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(glyph_warmup, "start", lambda letters, home, first, rest=0: asked.append(letters.wanted(home, first)))
    launcher.get_ready()
    launcher.get_ready()
    assert asked == [[]]                                        # 一次就好；還沒玩過，沒有要準備的
    for game_id in ("gomoku", "sudoku"):
        launcher.open(game_id)
        launcher._learn(launcher._windows[game_id])
    path, end = tmp_path / game_launcher.GLYPHS, time.monotonic() + 20
    while time.monotonic() < end and not (path.exists() and set(json.loads(path.read_text(encoding="utf-8"))) == {"games"}):
        time.sleep(.02)
    text = path.read_text(encoding="utf-8")
    assert set(json.loads(text)) == {"games"} and "gomoku" not in text and "sudoku" not in text
    assert launcher._letters.wanted("", False)


def test_windows_of_the_same_size_share_the_table(tk_root):
    class Win:
        def __init__(self):
            self.cv, self.ox, self.oy, self.s = tk.Canvas(tk_root), 0, 0, 1
    one, two = Win(), Win()
    assert cardart.draw_felt(one, 420, 300, "#476a5a") and cardart.draw_felt(two, 420, 300, "#476a5a")
    assert one.cv.itemcget(one.cv.find_all()[0], "image") == two.cv.itemcget(two.cv.find_all()[0], "image")


@pytest.mark.parametrize("w,h", [(97, 40), (400, 60), (640, 400), (900, 120)])
def test_a_wide_panel_looks_like_the_one_drawn_whole(monkeypatch, w, h):
    colours = "#fbf5e6", "#f1e6cd", "#c9b48a"
    seen = []
    for ends in (game_art._ENDS, 9999):
        monkeypatch.setattr(game_art, "_ENDS", ends)
        cardart._cache.clear()
        panel = game_art.panel(w, h, *colours)
        ground = Image.new("RGBA", panel.size, "#5a3d2b")
        ground.alpha_composite(panel)
        seen.append(ground.convert("RGB"))
    cardart._cache.clear()
    assert seen[0].size == seen[1].size
    assert max(high for _low, high in ImageChops.difference(*seen).getextrema()) <= 8       # 圓角邊上縮圖的進位，看不出來


def test_the_page_reads_the_files_again_only_when_something_changed(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(leisure_tab, "datetime", type("Fixed", (leisure_tab.datetime,), {"now": classmethod(lambda cls, tz=None: cls(2026, 12, 30, 12, 30))}))
    top = tk.Toplevel(tk_root)
    try:
        page = leisure_tab.build_leisure_tab(top)
        page._look()
        read = []
        monkeypatch.setattr(page, "_show", lambda: read.append(1))
        page._look()
        assert not read
        file = tmp_path / game_saves.FILE
        file.write_text("{}", encoding="utf-8")
        page._look()
        page._look()
        assert len(read) == 1
        os.utime(file, (1, 1))
        page._look()
        assert len(read) == 2
        page._changed()                                         # 遊戲收起時一定重看
        assert len(read) == 3
    finally:
        top.destroy()
