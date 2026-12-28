"""記住主視窗的大小和位置；打開程式一律先看總覽的本週（使用者 2026-12-25）。"""
import json
import sys
from types import SimpleNamespace

import pytest

from cmuh_common.platform_win import MonitorRect
from main_window import window_memory
from main_window.window_memory import WindowMemoryMixin, smallest_size, usable_place

MAIN = MonitorRect(0, 0, 1920, 1080, True)
LEFT = MonitorRect(-1280, 0, 1280, 1024)


@pytest.mark.parametrize("place, monitors, ok", [
    ((100, 80, 1300, 900), [MAIN], True),
    ((-1200, 50, -100, 900), [MAIN, LEFT], True),
    ((-1200, 50, -100, 900), [MAIN], False),             # 副螢幕拔掉了
    ((-8, -8, 1928, 1048), [MAIN], True),
    ((100, 1050, 1300, 1900), [MAIN], False),            # 標題列在畫面外，拉不回來
    ((100, 80, 1700, 1000), [MonitorRect(0, 0, 1024, 768, True)], False),     # 換了小螢幕
    ((100, 80, 200, 160), [MAIN], False),
    ((100, 80, 1300, 900), [], False),
])
def test_a_place_is_used_only_if_the_window_can_be_reached(place, monitors, ok):
    assert (usable_place({"place": list(place)}, monitors) == place) is ok


@pytest.mark.parametrize("saved", [{}, {"place": None}, {"place": [1, 2]}, {"place": ["a", 1, 2, 3]}, {"place": "文字"}])
def test_a_damaged_file_is_ignored(saved):
    assert usable_place(saved, [MAIN]) is None


@pytest.mark.parametrize("factor, monitors, size", [
    (1.0, [MAIN], (640, 400)),
    (2.0, [MonitorRect(0, 0, 3840, 2160, True)], (1280, 800)),
    (2.0, [MonitorRect(0, 0, 3840, 2160, True), MonitorRect(3840, 0, 1600, 900)], (1280, 756)),    # 副螢幕比較小
    (1.96, [MonitorRect(0, 0, 1366, 768, True)], (1229, 645)),
])
def test_the_smallest_window_fits_every_screen(factor, monitors, size):
    assert smallest_size(factor, monitors) == size


class _Window(WindowMemoryMixin):
    def __init__(self):
        self.root, self.opened = SimpleNamespace(
            minsize=lambda *size: setattr(self, "smallest", size), after_idle=lambda call: None,
            winfo_screenwidth=lambda: 1366, winfo_screenheight=lambda: 768), []
        self._shell_fonts = SimpleNamespace(factor=2.0)

    def _open_page(self, title):
        self.opened.append(title)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    desk = SimpleNamespace(place=((100, 80, 1300, 900), True), put=[], default=0, file=tmp_path / "main_window.json")
    monkeypatch.setattr(window_memory, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(window_memory, "get_active_physical_monitors", lambda: [MAIN])
    monkeypatch.setattr(window_memory, "read_window_place", lambda _w: desk.place)
    monkeypatch.setattr(window_memory, "set_window_place", lambda _w, p, m: desk.put.append((p, m)) or True)
    monkeypatch.setattr(window_memory, "place_tk_window_on_preferred_monitor",
                        lambda _w: setattr(desk, "default", desk.default + 1))
    return desk


def test_the_window_has_a_smallest_size_even_when_the_screens_are_unknown(desk, monkeypatch):
    window = _Window()
    window._restore_window()
    assert window.smallest == (1280, 800)
    monkeypatch.setattr(window_memory, "get_active_physical_monitors", list)
    window._restore_window()
    assert window.smallest == (1229, 645) and desk.default


def _open_and_close():
    window = _Window()
    window._restore_window()
    window._remember_window()


def test_the_next_start_has_the_same_place_and_opens_the_overview(desk):
    _open_and_close()
    assert desk.default == 1                    # 第一次用：主螢幕、最大化
    assert json.loads(desk.file.read_text(encoding="utf-8")) == {"place": [100, 80, 1300, 900], "maximised": True}
    desk.file.write_text('{"place": [100, 80, 1300, 900], "maximised": true, "page": "設定"}', encoding="utf-8")      # 舊版記下的頁不再用
    window = _Window()
    window._restore_window()
    assert desk.put == [((100, 80, 1300, 900), True)] and window.opened == ["總覽"] and desk.default == 1


def test_the_page_is_laid_out_at_the_last_size_before_the_window_opens(tk_root, desk):
    """第一次點開時不用現排；打開以後回到平常的排法，跟著視窗變大變小（使用者 2026-12-28）。"""
    import tkinter as tk
    window = _Window()
    window._shell_fonts.px = lambda size: size
    outside = tk.Toplevel(tk_root)
    outside.withdraw()
    window.sidebar, content = tk.Frame(outside, width=200), tk.Canvas(outside)
    window.notebook, sizes = tk.Frame(content), []
    content.bind("<Configure>", lambda e: sizes.append((e.width, e.height)))
    window.sidebar.grid(row=0, column=0, sticky="ns")
    content.grid(row=0, column=1, sticky="nsew", padx=(0, 6), pady=6)
    where = content.grid_info()
    window._lay_out_hidden()
    assert not window._hidden_layout                                # 第一次用，不知道多大：照舊
    desk.file.write_text('{"inside": [1500, 900]}', encoding="utf-8")
    window._lay_out_hidden()
    tk_root.update()
    assert sizes[-1] == (1500 - 200 - 6, 900 - 12)
    window._restore_window()
    assert content.grid_info() == where and window.sidebar.winfo_manager() == "grid" and not window._hidden_layout
    window._lay_out_hidden()
    assert not window._hidden_layout                                # 打開過就不再做
    window._inside = 1600, 880
    window._remember_window()
    assert json.loads(desk.file.read_text(encoding="utf-8"))["inside"] == [1600, 880]


def test_a_window_that_was_never_opened_keeps_what_was_saved(desk):
    """主程式開啟後先縮在工作列；沒打開就關掉（例如自動更新重啟）不可以蓋掉上次的位置。"""
    _open_and_close()
    before = desk.file.read_bytes()
    desk.place = ((0, 0, 700, 500), False)
    _Window()._remember_window()
    assert desk.file.read_bytes() == before


def test_a_damaged_or_locked_file_never_stops_the_program(desk, monkeypatch):
    desk.file.write_text('{"page": "以前的頁", "place": [1]}', encoding="utf-8")
    window = _Window()
    window._restore_window()
    assert window.opened == ["總覽"] and desk.default == 1

    def locked(*_a):
        raise PermissionError("被鎖住")
    monkeypatch.setattr(window_memory, "atomic_write_json", locked)
    window._remember_window()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 的視窗位置")
def test_real_windows_go_back_to_the_same_place(tk_root):
    import tkinter as tk

    from cmuh_common.platform_win import read_window_place, set_window_place
    window = tk.Toplevel(tk_root)
    window.update()
    for maximised in (False, True):
        assert set_window_place(window, (60, 40, 860, 540), maximised)
        window.update()
        assert read_window_place(window) == ((60, 40, 860, 540), maximised)
        assert window.state() == ("zoomed" if maximised else "normal")
        window.iconify()
        window.update()
        assert read_window_place(window) == ((60, 40, 860, 540), maximised)       # 縮小時記的是縮小前的樣子
        window.deiconify()
        window.update()
    window.destroy()
