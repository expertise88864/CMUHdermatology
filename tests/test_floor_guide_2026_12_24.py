"""小工具頁的院內地點查詢：打縮寫、診間號碼或名稱，列出在哪一棟、幾樓。"""
import importlib.util
import tkinter as tk
from pathlib import Path

import pytest

from cmuh_common import floor_guide, ui_theme as theme
from cmuh_common.floor_guide_data import PLACES
from main_window import floor_chart
from main_window.place_finder import PlaceFinder


def _where(query):
    return [f"{one.letter}{one.floor}" for one in floor_guide.find(query)]


@pytest.mark.parametrize("query, where", [
    ("RCC1", ["B10 樓"]), ("rcc2", ["G14 樓"]), ("ＲＣＣ１", ["B10 樓"]), (" rcc 1 ", ["B10 樓"]), ("RCC1護理站", ["B10 樓"]),
    ("MICU", ["G12 樓"]), ("RICU", ["G9 樓"]), ("CCU", ["G8 樓"]), ("SICU", ["C8 樓", "H2 樓"]), ("NSICU", ["H3 樓"]), ("NICU", ["B5 樓"]),
    ("272", ["E2 樓"]), ("272診", ["E2 樓"]), ("171", ["G1 樓"]), ("B98", ["C6 樓"]), ("J103", ["1 樓"]), ("011", ["H地下 1 樓"]), ("966", ["I9 樓"]),
    ("產房", ["C7 樓"]), ("安寧", ["E11 樓"]), ("急診", ["H1 樓"]), ("ER", ["H1 樓"]), ("dermatology", ["A1 樓"]), ("燒燙傷", ["G14 樓"]),
    ("C15", ["C14–18 樓"]), ("C棟15樓", ["C14–18 樓"]), ("精神科病房", ["E9–10 樓"]),
    ("", []), ("  ", []), ("zzz", []), ("999", []), ("(", []),
])
def test_where_things_are(query, where):
    assert _where(query) == where


def test_the_name_shows_the_short_form_people_know():
    assert [one.name for one in floor_guide.find("RCC1")] == ["第一亞急性呼吸照顧病房（RCC1）"]
    assert floor_guide.find("RCC1")[0].where == "B 棟 兒童醫院　10 樓"


def test_every_place_can_be_found_by_its_own_name_and_shows_no_english():
    for entry in floor_guide._entries():
        assert entry.place in floor_guide.find(entry.place.name.split("（")[0]), entry.place
        assert entry.place.name == "PRO-CARE" or not any(word in entry.place.name for word in ("ROOM", "RM.", "WARD", "CENTER", "CLINIC")), entry.place


def test_given_ward_codes_are_used(monkeypatch):
    monkeypatch.setattr(floor_guide, "WARDS", {"H07A": ("H", "7F", "護理站")})
    floor_guide._entries.cache_clear(); floor_guide.buildings.cache_clear()
    try:
        assert [(one.where, one.name) for one in floor_guide.find("h07a")] == [("H 棟 急重症中心　7 樓", "護理站（H07A）")]
    finally:
        monkeypatch.undo()
        floor_guide._entries.cache_clear(); floor_guide.buildings.cache_clear()


def test_the_ward_table_only_names_real_buildings():
    letters = {row[1] for row in PLACES}
    assert all(letter in letters and floor_guide._levels(floor) for letter, floor, _name in floor_guide.WARDS.values())


def test_the_page_is_read_floor_by_floor():
    path = Path(__file__).resolve().parent.parent / "tools/floor_guide/build.py"
    spec = importlib.util.spec_from_file_location("floor_guide_build", path)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    page = '''<div class="step_div_square" id="n01"><h3><i></i>甲大樓(A棟) First(A)</h3>
      <div class="step_subdiv"><div class="step_num"><h3>B1F</h3></div><div class="step_content"> 心功能室(超音波)<br> CARDIAC RM. <br><!-- 舊的 -->
      門診(1~2) CLINIC (1~2) 抹片室 PAP RM.</div></div></div> 商家資訊 SHOP'''
    assert build.places(page) == [("甲大樓", "A", "B1F", "心功能室(超音波) CARDIAC RM."), ("甲大樓", "A", "B1F", "門診(1~2) CLINIC (1~2)"),
                                  ("甲大樓", "A", "B1F", "抹片室 PAP RM.")]


def test_a_building_and_a_floor_can_be_asked():
    assert {one.letter for one in floor_guide.find("急重症中心")} == {"H"}
    for key, _label, known in floor_guide.buildings():
        for level in known:
            found = floor_guide.find(floor_guide.spot(key, level))
            assert found and all(one.key == key and level in one.levels for one in found), (key, level)


@pytest.fixture
def finder(tk_root):
    window = tk.Toplevel(tk_root)
    window.geometry("1100x300+0+0")
    made = PlaceFinder(window, theme.Fonts(tk_root))
    made.pack(fill="x")
    window.update()
    yield made
    window.destroy()


def _shown(finder):
    return [str(row.where.cget("text")) for row in finder.rows if str(row.where.cget("text")).strip()]


def _lit(finder, colour):
    return {spot for spot, cell in finder.chart._cells.items() if finder.chart.itemcget(cell, "fill") == colour}


def test_the_answer_follows_the_typing(finder):
    tall = finder.winfo_reqheight()
    finder.asked.set("RCC1")
    assert _shown(finder) == ["B 棟 10 樓"] and _lit(finder, theme.LINK) == {("B", 10)}
    finder.asked.set("SICU")
    assert _shown(finder) == ["C 棟 8 樓", "H 棟 2 樓"]
    assert _lit(finder, theme.LINK) == {("C", 8)} and _lit(finder, floor_chart._ALSO) == {("H", 2)}
    finder.asked.set("藥局")
    assert len(_shown(finder)) == 3 and str(finder.more.cget("text")).startswith("還有 ")
    finder.asked.set("沒有這裡")
    assert _shown(finder) == ["找不到"] and not _lit(finder, theme.LINK)
    finder.asked.set("")
    assert str(finder.more.cget("text")) == " "
    finder.update_idletasks()
    assert finder.winfo_reqheight() == tall


def test_pointing_at_a_result_lights_its_floor(finder):
    finder.asked.set("SICU")
    finder.rows[1].event_generate("<Enter>")
    assert _lit(finder, theme.LINK) == {("H", 2)}
    finder.rows[1].event_generate("<Leave>")
    assert _lit(finder, theme.LINK) == {("C", 8)}


def test_a_click_on_a_floor_asks_for_it(finder):
    left, top, right, bottom = finder.chart.coords(finder.chart._cells["G", 12])
    finder.chart.event_generate("<ButtonRelease-1>", x=int((left + right) / 2), y=int((top + bottom) / 2))
    assert finder.asked.get() == "G12"
    assert "內科加護病房（MICU）" in [one.name for one in floor_guide.find("G12")]
    finder.chart.event_generate("<ButtonRelease-1>", x=2, y=2)          # 空白處不動
    assert finder.asked.get() == "G12"
