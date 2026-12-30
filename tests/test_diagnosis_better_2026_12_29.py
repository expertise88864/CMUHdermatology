"""「建議改成…」「建議加上…」：病歷寫得更清楚時提醒，醫師按了才換；別科的診斷放在左邊大欄。"""
from __future__ import annotations

import tkinter as tk
from datetime import date
from pathlib import Path

import pytest

from cmuh_common import doctor_directory
from cmuh_common import ui_theme as theme
from dxcodes import department
from dxcodes.better import Better
from dxcodes.book import Book
from dxcodes.finer import Finer
from dxcodes.notes import Reader
from dxcodes.usage import Usage
from main_window import diagnosis_fill as fill
from main_window.diagnosis_finer import Link

TODAY = date(2026, 12, 28)


@pytest.fixture(scope="module")
def book() -> Book:
    return Book()


@pytest.fixture(scope="module")
def reader(book: Book) -> Reader:
    return Reader(book)


def _found(reader: Reader, plan: str, *ticked: str, history: str = "") -> dict[str, object]:
    return {one.code: one for one in reader.sort_out(history, "", plan, today=TODAY, ticked=("通用", *ticked)).found}


# ── 讀病歷 ────────────────────────────────────────────────────────
@pytest.mark.parametrize("plan, code, better", [
    ("A: uncontrolled T2DM", "E11.9", "E11.65"), ("A: anemia, CKD stage 5", "D64.9", "D63.1"), ("A: RA, ILD", "M06.9", "M05.10"),
])
def test_a_clearer_code_is_only_suggested(reader: Reader, plan: str, code: str, better: str) -> None:
    one = _found(reader, plan, "皮膚科")[code]
    assert not one.spare and one.better.code == better and one.better.name


def test_another_complication_of_diabetes_is_added_and_never_replaces_the_first(reader: Reader) -> None:
    one = _found(reader, "A: type 2 DM, uncontrolled\nCKD stage 4", "腎臟泌尿")["E11.22"]
    assert one.better.code == "E11.22" and [code for code, _name in one.better.also] == ["E11.65"]


def test_the_suggestion_stands_beside_the_code_it_changes(reader: Reader) -> None:
    found = _found(reader, "A: Alzheimer's disease, moderate dementia", "神經")
    assert found["G30.9"].better is None and "F02.B0" in found and "F03.B0" not in found          # 阿茲海默造成的：官方規定用 F02


def test_diagnoses_of_this_visit_come_first_in_every_department(reader: Reader) -> None:
    rows = fill.options([("", "")] * 6, list(_found(reader, "2026/12/20 COPD", "胸腔", history="PH: BPH").values()), lambda _code: "")
    assert [(row.code, row.ticked, row.when) for row in rows] == [("J44.9", True, "最近一次　2026/12/20"), ("N40.0", False, "")]
    rows = fill.options([("", "")] * 6, list(_found(reader, "2026/12/20 eczema, COPD", "皮膚科").values()), lambda _code: "")
    assert [(row.code, row.group == fill.OTHERS) for row in rows] == [("L30.9", False), ("J44.9", True)]      # 皮膚科照舊


# ── 視窗 ──────────────────────────────────────────────────────────
def _window(root: tk.Tk, book: Book, *rows: fill.Option) -> fill.Chooser:
    return fill.Chooser(root, theme.Fonts(root), rows, finer=Finer(book))


def _link(window: fill.Chooser, start: str) -> Link:
    def every(widget: tk.Misc) -> list[tk.Misc]:
        return [widget, *(one for child in widget.winfo_children() for one in every(child))]

    shown = [one for one in every(window.window) if isinstance(one, Link) and str(one.cget("text")).startswith(start) and one.winfo_manager()]
    assert shown, start
    return shown[0]


def _answer(window: fill.Chooser) -> list[tuple[str, bool]]:
    window._accept()
    assert window.answer is not None
    return [(row.code, row.ticked) for row in window.answer]


ANEMIA = fill.Option("D64.9", "貧血", "anemia", None, True, fill.OTHERS, better=Better("D63.1", "慢性腎臟疾病導致的貧血", "anemia＋CKD"))
CKD = fill.Option("N18.5", "第五期慢性腎臟疾病", "CKD stage 5", None, True, fill.OTHERS)


def test_nothing_changes_until_the_suggestion_is_pressed(tk_root: tk.Tk, book: Book) -> None:
    window = _window(tk_root, book, ANEMIA, CKD)
    assert str(_link(window, "建議改成").cget("text")) == "建議改成 D63.1　Anemia in chronic kidney disease　慢性腎臟疾病導致的貧血"
    assert _answer(window) == [("D64.9", True), ("N18.5", True)]


def test_pressing_the_suggestion_changes_the_code_and_can_be_undone(tk_root: tk.Tk, book: Book) -> None:
    window = _window(tk_root, book, ANEMIA._replace(ticked=False), CKD)
    _link(window, "建議改成").invoke()
    assert [row.code for row in window._rows] == ["D63.1", "N18.5"] and window._ticks[0].get()
    with pytest.raises(AssertionError):
        _link(window, "建議改成")
    _link(window, "改回 D64.9").invoke()
    assert window._rows[0].code == "D64.9" and _link(window, "建議改成")
    window.close()


def test_a_type_that_is_written_out_is_used_at_once_and_can_be_undone(tk_root: tk.Tk, book: Book, reader: Reader) -> None:
    rows = fill.options([("", "")] * 6, list(_found(reader, "Major depressive disorder, single episode, moderate", "精神").values()), lambda _code: "")
    assert [(row.code, row.ticked) for row in rows] == [("F32.1", True)]
    window = _window(tk_root, book, *rows)
    with pytest.raises(AssertionError):
        _link(window, "建議改成")
    _link(window, "改回 F32.9").invoke()
    assert window._rows[0].code == "F32.9" and window._ticks[0].get()
    _link(window, "建議改成 F32.1").invoke()
    assert _link(window, "改回 F32.9") and _answer(window) == [("F32.1", True)]


def test_skin_still_waits_for_the_click(reader: Reader) -> None:
    one = _found(reader, "MDD, single episode, moderate", "皮膚科")["F32.9"]
    assert one.plain is None and one.better.code == "F32.1"


def test_a_code_that_is_no_longer_needed_is_unticked_and_comes_back(tk_root: tk.Tk, book: Book) -> None:
    window = _window(tk_root, book, ANEMIA._replace(better=ANEMIA.better._replace(drops=("N18.5",))), CKD)
    _link(window, "建議改成").invoke()
    assert [tick.get() for tick in window._ticks] == [True, False]
    _link(window, "改回").invoke()
    assert _answer(window) == [("D64.9", True), ("N18.5", True)]


def test_a_second_code_is_added_and_the_first_stays(tk_root: tk.Tk, book: Book) -> None:
    advice = Better("E11.22", "第二型糖尿病，糖尿病的慢性腎臟疾病", "uncontrolled", (), (("E11.65", "第二型糖尿病，伴有高血糖"),))
    window = _window(tk_root, book, fill.Option("E11.22", advice.name, "DM", None, True, fill.OTHERS, better=advice), CKD)
    _link(window, "建議加上 E11.65").invoke()
    with pytest.raises(AssertionError):
        _link(window, "建議加上")
    assert _answer(window) == [("E11.22", True), ("N18.5", True), ("E11.65", True)]


def test_no_room_for_a_second_code_says_so_and_keeps_the_suggestion(tk_root: tk.Tk, book: Book) -> None:
    advice = Better("E11.22", "", "uncontrolled", (), (("E11.65", ""),))
    full = [fill.Option(code, code, code, None, True, fill.OTHERS) for code in ("I10", "N18.5", "J44.9", "M10.9", "K21.9")]
    window = _window(tk_root, book, fill.Option("E11.22", "", "DM", None, True, fill.OTHERS, better=advice), *full)
    _link(window, "建議加上").invoke()
    assert "先取消一個" in str(window._total.cget("text")) and _link(window, "建議加上")
    window.close()


def test_what_the_note_says_against_a_code_is_shown(tk_root: tk.Tk, book: Book) -> None:
    window = _window(tk_root, book, CKD._replace(ticked=False, against="CKD stage 3"), ANEMIA)

    def words(widget: tk.Misc) -> list[str]:
        return [str(widget.cget("text")) if isinstance(widget, tk.Label) else "", *(one for child in widget.winfo_children() for one in words(child))]

    assert "病歷寫了「CKD stage 3」，和這個代碼不合" in words(window.window)
    window.close()


def test_choosing_finer_does_not_cover_the_next_row(tk_root: tk.Tk, book: Book) -> None:
    same = {"group": "問題 1", "when": "最近一次"}
    rows = [fill.Option(code, code, code, None, False, **same) for code in ("L30.9", "B35.3")]
    window = _window(tk_root, book, *rows)
    _link(window, "再選細一點").invoke()
    window.window.update_idletasks()
    panel, below = window._panel[1], window._boxes[1]
    assert panel.winfo_y() + panel.winfo_height() <= below.winfo_y()
    window.close()


# ── 科別 ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("name, ticked", [
    ("皮膚科", ("通用", "皮膚科")), ("胸腔科", ("通用", "胸腔")), ("骨科部", ("通用", "骨科與復健")), ("兒童神經科", ("通用", "神經", "兒科與先天")), ("泌尿腫瘤", ("通用", "腎臟泌尿", "血液與腫瘤")),
    ("一般外科", ("通用", "腸胃肝膽", "血液與腫瘤")), ("口腔顎面外科", ("通用", "耳鼻喉")), ("臨床營養科", ("通用",)), ("中醫婦科：產後腰痠骨盆矯正特別門診", ("通用", "婦產")),
])
def test_the_abbreviations_follow_the_department_of_the_program(name: str, ticked: tuple[str, ...]) -> None:
    assert department.follow(name) == ticked


def test_every_western_department_of_the_hospital_is_known() -> None:
    unknown = [name for group, names in doctor_directory.GROUPS if group not in ("中醫", "其他") for name in names if department.follow(name) == ("通用",)]
    assert unknown == ["疼痛中心"]


def test_what_the_physician_chose_wins_over_the_department(tmp_path: Path) -> None:
    path = str(tmp_path / "codes.json")
    assert Usage(path).specialties == Usage(path, place="皮膚科").specialties == ("通用", "皮膚科")
    usage = Usage(path, place="眼科")
    assert usage.specialties == ("通用", "眼科")
    usage.add("H25.9")                                              # 只是用過：不算選過，換科時跟著換
    assert Usage(path, place="胸腔科").specialties == ("通用", "胸腔")
    usage.set_specialties(("通用", "皮膚科"))                       # 自己選了和預設一樣的，也算選過
    assert Usage(path, place="胸腔科").specialties == ("通用", "皮膚科")
    assert Usage(path, older=["神經"], place="胸腔科").specialties == ("通用", "皮膚科")


def test_an_old_file_with_the_default_follows_and_another_choice_stays() -> None:
    assert department.chosen({"specialties": ["通用", "皮膚科"]}, None, "腎臟科") == ("通用", "腎臟泌尿")
    assert department.chosen({"specialties": ["通用", "眼科"]}, None, "腎臟科") == ("通用", "眼科")
    assert department.chosen(None, ["神經"], "腎臟科") == ("神經",) and department.chosen([], None, "") == ("通用", "皮膚科")


def test_a_department_that_has_not_passed_yet_only_lists(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(department, "OPEN", frozenset({"通用", "胸腔"}))
    assert department.may_tick(("通用", "胸腔")) and department.may_tick(("通用", "皮膚科", "眼科")) and not department.may_tick(("通用", "眼科"))


def test_every_western_department_is_open() -> None:
    for name in ("牙科", "口腔顎面外科", "整形外科", "骨科部", "眼科", "皮膚科", "兒童神經科"):
        assert department.may_tick(department.follow(name))


def test_everything_entered_already_is_said_for_every_department(reader: Reader) -> None:
    from types import SimpleNamespace
    chart = SimpleNamespace(texts=("", "", "1. Chest pain"), codes=[("R07.9", "")])
    title, _words = fill.DiagnosisFillMixin._nothing_new(chart, reader, ticked=("通用", "急診"))
    assert title == "病歷裡的診斷都已經輸入了"
    title, words = fill.DiagnosisFillMixin._nothing_new(SimpleNamespace(texts=("", "", "."), codes=[]), reader, ticked=("通用", "急診"))
    assert title == "病歷裡沒有找到診斷" and "皮膚科" not in words
