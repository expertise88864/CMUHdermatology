# -*- coding: utf-8 -*-
"""第一次打開休閒頁和接駁車頁：小圖存起來重用、接駁車先畫左邊。"""
import pytest

from cmuh_common import paths, picture_store
from cmuh_common import ui_theme as theme
from main_window.shuttle_page import ShuttlePage


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_assets_dir", lambda: str(tmp_path))
    return tmp_path / "tiles"


def test_a_picture_is_drawn_once_and_looks_the_same_later(folder):
    from cmuh_common.game_pictures import picture
    drawn = picture_store.picture("sudoku", 0.94, picture)
    again = picture_store.picture("sudoku", 0.94, lambda *_a: pytest.fail("不該再畫一次"))
    assert again.mode == drawn.mode and again.tobytes() == drawn.tobytes()
    asked = []
    picture_store.picture("sudoku", 1.5, lambda *a: asked.append(a) or drawn)           # 換螢幕縮放要重畫
    assert asked == [("sudoku", 1.5)]


def test_a_new_program_version_draws_again_and_cleans_up(folder, monkeypatch):
    from PIL import Image
    make = lambda *_a: Image.new("RGBA", (4, 4))                    # noqa: E731
    picture_store.picture("slots", 1.0, make)
    (folder / "bridge-1000-0.png").write_bytes(b"other")
    monkeypatch.setattr(picture_store, "_drawn_by", lambda: "0badcafe")
    picture_store.picture("slots", 1.0, make)
    assert sorted(p.name for p in folder.iterdir()) == ["bridge-1000-0.png", "slots-1000-0badcafe.png"]


def test_a_broken_file_or_a_folder_that_cannot_be_written_still_gives_a_picture(folder, monkeypatch):
    from PIL import Image
    make = lambda *_a: Image.new("RGBA", (4, 4))                    # noqa: E731
    picture_store.picture("slots", 1.0, make)
    next(folder.iterdir()).write_bytes(b"broken")
    assert picture_store.picture("slots", 1.0, make).size == (4, 4)
    monkeypatch.setattr(paths, "get_assets_dir", lambda: str(next(folder.iterdir())))       # 是檔案，不是資料夾
    assert picture_store.picture("slots", 1.0, make).size == (4, 4)


def test_every_file_that_draws_the_pictures_is_counted():
    assert all((picture_store._HERE / name).is_file() for name in picture_store._DRAWN_BY)


def test_the_shuttle_page_shows_the_countdown_first_then_the_map(tk_root):
    tk_root.geometry("1300x900+0+0")
    page = ShuttlePage(tk_root, theme.Fonts(tk_root))
    try:
        page.pack(fill="both", expand=True)
        tk_root.update()
        order = []
        for name in ("_draw_left", "_draw_right"):
            real = getattr(page, name)
            setattr(page, name, lambda real=real, name=name: (order.append(name), real())[1])
        page._minute = ""
        page.show()
        assert order == ["_draw_left"] and page._rest
        page.show()                                                 # 等的時候使用者換了路線：不會再多畫一次
        assert order == ["_draw_left", "_draw_left", "_draw_right"] and not page._rest
        page._draw_now()
        assert order[3:] == ["_draw_left", "_draw_right"]
    finally:
        page.destroy()
