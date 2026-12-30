"""「再選細一點」：選項照官方分類走，選了才換，原有診斷改寫同一格。"""
from __future__ import annotations

import itertools
import tkinter as tk

import pytest

from cmuh_common import ui_theme as theme
from dxcodes.book import Book, visit
from dxcodes.finer import Finer, shorter, shorter_english
from dxcodes.search import Search
from main_window import diagnosis_fill as fill
from main_window.diagnosis_finer import Link


@pytest.fixture(scope="module")
def book() -> Book:
    return Book()


@pytest.fixture(scope="module")
def finer(book: Book) -> Finer:
    return Finer(book)


def _reachable(finer: Finer, code: str) -> set[str]:
    found: set[str] = set()
    steps = [finer.start(code)]
    while steps:
        for one in finer.choices(code, steps.pop()):
            steps.append(one.code) if one.more else found.add(one.code)
    return found


@pytest.mark.parametrize("code, wanted", [
    ("J45.909", {"J45.20", "J45.41", "J45.52"}), ("L30.9", {"L30.0", "L30.1", "L30.4"}), ("N18.9", {"N18.1", "N18.31", "N18.6"}), ("B02.9", {"B02.29", "B02.31", "B02.7"}),
    ("E11.9", {"E11.21", "E11.40", "E11.621"}), ("L40.9", {"L40.0", "L40.4", "L40.50"}), ("M10.9", {"M10.071", "M10.062"}),
])
def test_a_vague_code_leads_to_the_finer_ones(finer: Finer, code: str, wanted: set[str]) -> None:
    assert wanted <= _reachable(finer, code)


def test_what_the_code_already_says_is_kept(finer: Finer, book: Book) -> None:
    assert all("basal cell" in book.english[book.row[code]].lower() for code in _reachable(finer, "C44.91"))
    assert all("right" in book.english[book.row[code]].lower() for code in _reachable(finer, "L97.519"))
    assert all(code.endswith("A") for code in _reachable(finer, "S52.501A"))


@pytest.mark.parametrize("code", ["L70.0", "I10", "B35.3", "N18.6", "L40.0", "", "NOTACODE"])
def test_an_exact_code_has_nothing_to_choose(finer: Finer, code: str) -> None:
    assert finer.start(code) == ""


def test_every_step_offers_real_codes_and_never_the_same_one(finer: Finer, book: Book) -> None:
    for code in itertools.islice((code for n, code in enumerate(book.codes) if code[0] != "~" and "unspecified" in book.english[n]), 0, None, 41):
        start = finer.start(code)
        if start:
            found = _reachable(finer, code)
            assert found and found <= set(book.codes) and code not in found and all(visit(one) == visit(code) for one in found), code


def test_the_same_beginning_is_written_once() -> None:
    assert shorter(["第二型糖尿病，伴有腎臟併發症", "第二型糖尿病，伴有眼部併發症"]) == ("第二型糖尿病，伴有", ["腎臟併發症", "眼部併發症"])
    assert shorter(["尋常性痤瘡", "團聚性痤瘡"]) == ("", ["尋常性痤瘡", "團聚性痤瘡"])


def test_the_english_names_share_their_beginning_only_at_a_natural_place() -> None:
    """使用者 2026-12-30：「再選細一點要有英文，英文為主（中文為輔）」。"""
    assert shorter_english(["Idiopathic gout, right knee", "Idiopathic gout, left knee"]) == ("Idiopathic gout", ["right knee", "left knee"])
    assert shorter_english(["Type 2 diabetes mellitus with hyperosmolarity", "Type 2 diabetes mellitus with ketoacidosis"]) == (
        "Type 2 diabetes mellitus with", ["hyperosmolarity", "ketoacidosis"])
    assert shorter_english(["Pressure ulcer of right heel, stage 1", "Pressure ulcer of right heel, stage 2"]) == ("Pressure ulcer of right heel", ["stage 1", "stage 2"])
    for alone in (["Mild intermittent asthma, uncomplicated", "Mild intermittent asthma with status asthmaticus"], ["Psoriasis vulgaris", "Guttate psoriasis"], ["Skin of right upper eyelid", "Skin of right lower eyelid"], ["Nummular dermatitis"], []):
        assert shorter_english(alone) == ("", alone)


def test_every_choice_has_its_english_name_without_the_visit(finer: Finer) -> None:
    assert [(one.english, one.name) for one in finer.choices("L40.9", "L40")][0] == ("Psoriasis vulgaris", "尋常性乾癬")
    assert all(one.english and "encounter" not in one.english for one in finer.choices("S52.501A", finer.start("S52.501A")))
    assert not any("unspecified malignant" in one.english for one in finer.choices("C44.91", "C44"))            # 已經知道是基底細胞癌
    assert finer.english("S52.501A").endswith("radius") and finer.english("NOTACODE") == ""


def test_the_panel_shows_english_first_and_chinese_beside_it(tk_root: tk.Tk, finer: Finer) -> None:
    window, links = _window(tk_root, finer, fill.Option("L40.9", "乾癬", "", 0, True, fill.EXISTING))
    links[0].invoke()

    def texts(widget: tk.Misc) -> list[str]:
        return [*([str(widget.cget("text"))] if isinstance(widget, tk.Label) else []), *(text for child in widget.winfo_children() for text in texts(child))]

    said = texts(window._aside)
    assert "第 1 格　Psoriasis, unspecified" in said
    at = said.index("Psoriasis vulgaris")
    assert said[at + 1:at + 3] == ["尋常性乾癬", "L40.0"]
    window.close()


def _window(root: tk.Tk, finer: Finer, *rows: fill.Option) -> tuple[fill.Chooser, list[Link]]:
    window = fill.Chooser(root, theme.Fonts(root), rows, finer=finer)

    def every(widget: tk.Misc) -> list[tk.Misc]:
        return [widget, *(one for child in widget.winfo_children() for one in every(child))]

    return window, [one for one in every(window.window) if isinstance(one, Link) and one not in [cell.press for cell in window._six.cells]]


ECZEMA = fill.Option("L30.9", "皮膚炎", "eczema", None, False, "問題 1", "2026/12/20")
ASTHMA = fill.Option("J45.909", "氣喘，無併發症", "", 0, True, fill.EXISTING)
CODES = [("J45.909", ""), *[("", "")] * 5]


def test_choosing_replaces_the_code_ticks_it_and_can_be_undone(tk_root: tk.Tk, finer: Finer) -> None:
    window, links = _window(tk_root, finer, ECZEMA)
    links[0].invoke()
    assert window._rows[0].code == "L30.9" and window._panel
    window._panel[1].choose(1)
    assert (window._rows[0].code, window._ticks[0].get(), window._panel) == ("L30.0", True, None)
    links[0].invoke()
    assert window._rows[0] == ECZEMA
    window.close()


def test_an_existing_diagnosis_is_rewritten_in_its_own_place(tk_root: tk.Tk, finer: Finer) -> None:
    window, links = _window(tk_root, finer, ASTHMA)
    links[0].invoke()
    assert window._panel
    window._panel[1].choose(3)
    assert window._panel
    window._panel[1].choose(2)
    window._accept()
    assert window.answer and fill.plan(CODES, window.answer) == [(0, "J45.41")]


def test_nothing_is_written_when_no_finer_code_was_chosen(tk_root: tk.Tk, finer: Finer) -> None:
    window, links = _window(tk_root, finer, ASTHMA)
    links[0].invoke()
    window._close_panel()
    window._accept()
    assert window.answer is None and fill.plan(CODES, [ASTHMA]) == []
    window.close()


def test_a_code_already_in_the_list_is_ticked_there(tk_root: tk.Tk, finer: Finer) -> None:
    other = fill.Option("L30.0", "錢幣狀皮膚炎", "nummular eczema", None, False, "問題 2", "2026/12/20")
    window, links = _window(tk_root, finer, ECZEMA, other)
    links[0].invoke()
    assert window._panel
    window._panel[1].choose(1)
    assert [tick.get() for tick in window._ticks] == [False, True] and window._rows[0].code == "L30.9"
    window.close()


def test_going_back_never_leaves_the_same_code_twice(tk_root: tk.Tk, finer: Finer) -> None:
    for row in (ECZEMA, fill.Option("L30.9", "皮膚炎", "", 0, True, fill.EXISTING)):
        window, links = _window(tk_root, finer, row)
        links[0].invoke()
        assert window._panel
        window._panel[1].choose(1)
        window._add("L30.9", "皮膚炎")
        links[0].invoke()
        window._accept()
        after = ["L30.9" if row.place == 0 else "", *[""] * 5]
        for place, code in fill.plan([(code, "") for code in after], window.answer or [row]):
            after[place] = code
        assert [code for code in after if code] == ["L30.9"]


def test_a_code_without_its_dot_is_the_same_code() -> None:
    row = fill.options([("L309", "")], [], lambda code: {"L30.9": "皮膚炎"}.get(code, "?"))[0]
    assert (row.code, row.name) == ("L30.9", "皮膚炎")


def test_codes_without_dots_reach_the_chooser(book: Book) -> None:
    from types import SimpleNamespace

    from dxcodes.notes import Reader, Reading
    from cmuh_common.his_diagnosis import dotted
    shown: list[fill.Option] = []
    reader = Reader(book)
    program = SimpleNamespace(_note_reader=reader, _whole_book=lambda: book, _ask_which=lambda rows, *_more: shown.extend(rows))
    chart = SimpleNamespace(codes=[("L309", ""), ("L40.0", ""), ("", "6929"), ("Z99", ""), ("", ""), ("", "")], texts=("eczema", "", ""))
    reading = Reading([], [], [])
    assert fill.DiagnosisFillMixin._decide(program, chart, reading, ("", ""), False) == []
    assert [(row.code, bool(row.name)) for row in shown] == [("L30.9", True), ("L40.0", True), ("6929", False), ("Z99", False)]
    assert dotted("Z99") == "Z99"
    title, _words = fill.DiagnosisFillMixin._nothing_new(chart, reader)
    assert title == "病歷裡的診斷都已經輸入了"


def test_an_existing_diagnosis_that_has_room_is_never_unticked(tk_root: tk.Tk, finer: Finer) -> None:
    """原有兩個、只有三列：選細了剛好是另一個原有的，兩個都要留著。"""
    first, second = fill.Option("L30.9", "皮膚炎", "", 0, True, fill.EXISTING), fill.Option("L30.0", "錢幣狀皮膚炎", "", 1, True, fill.EXISTING)
    new = fill.Option("L40.0", "尋常性乾癬", "psoriasis", None, True, "問題 1")
    window, links = _window(tk_root, finer, first, second, new)
    links[0].invoke()
    assert window._panel
    window._panel[1].choose(1)
    assert [tick.get() for tick in window._ticks] == [True, True, True] and "會留著" in window._total.cget("text")
    window._accept()
    assert window.answer and fill.plan([("L30.9", ""), ("L30.0", ""), *[("", "")] * 4], window.answer) == [(2, "L40.0")]


def test_choosing_a_code_that_is_already_ticked_frees_a_place(tk_root: tk.Tk, finer: Finer) -> None:
    others = [fill.Option(code, code, "", None, True, "問題 2") for code in ("L30.0", "L40.0", "L70.0", "B35.1", "L82.1")]
    window, links = _window(tk_root, finer, ECZEMA._replace(ticked=True), *others, fill.Option("L63.9", "圓禿", "", None, False, "問題 3"))
    assert window._boxes[6].instate(["disabled"])                                # 滿六個了
    links[0].invoke()
    assert window._panel
    window._panel[1].choose(1)
    assert [tick.get() for tick in window._ticks] == [False, True, True, True, True, True, False]
    assert window._boxes[6].instate(["!disabled"])
    window.close()


def test_every_choice_has_a_name(finer: Finer, book: Book) -> None:
    for code in book.codes:
        if code[:3] in ("C43", "C44", "C49", "D04", "D48", "L30", "E11") and (start := finer.start(code)):
            assert all(one.name.strip() for one in finer.choices(code, start)), code


def test_enter_on_cancel_cancels(tk_root: tk.Tk, finer: Finer, monkeypatch: pytest.MonkeyPatch) -> None:
    for word, answered in (("取消", False), ("帶入", True)):
        window, _links = _window(tk_root, finer, ECZEMA._replace(ticked=True))
        buttons = {str(one.cget("text"))[:2]: one for one in window._enter.master.winfo_children()}
        monkeypatch.setattr(window.window, "focus_get", lambda at=buttons[word]: at)
        window._entered(buttons["取消"])
        assert window.closed.is_set() and (window.answer is not None) is answered


def test_one_digit_too_many_does_not_tick_something_else(tk_root: tk.Tk, finer: Finer, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [100.0]
    monkeypatch.setattr(fill.time, "monotonic", lambda: clock[0])
    window, links = _window(tk_root, finer, ECZEMA, fill.Option("B07.9", "病毒疣", "wart", None, False, "問題 2", "2026/12/20"))

    def press(digit: str) -> None:
        event = tk.Event()
        event.char, event.state, event.widget = digit, 0, window.window
        window._typed(event)

    links[0].invoke()
    press("1")
    assert window._rows[0].code == "L30.0" and not window._panel
    clock[0] += 0.2
    press("2")
    clock[0] += 0.7
    press("2")
    assert [tick.get() for tick in window._ticks] == [True, False]
    clock[0] += 1
    press("2")
    assert [tick.get() for tick in window._ticks] == [True, True]
    window.close()


@pytest.mark.parametrize("many", [1, 7, 14])
def test_the_buttons_stay_on_a_small_screen(tk_root: tk.Tk, finer: Finer, monkeypatch: pytest.MonkeyPatch, many: int) -> None:
    monkeypatch.setattr(tk.Misc, "winfo_screenheight", lambda _self: 768)
    rows = [ECZEMA._replace(text=f"eczema {n}", when=f"2026/12/{n + 1:02}") for n in range(many)]
    window, links = _window(tk_root, finer, *rows)
    window.show()
    for link in (links[0], links[-1]):
        link.invoke()
        window.window.update()
        assert window._panel and window.window.winfo_y() + window.window.winfo_reqheight() <= 768
        assert window.window.winfo_reqheight() >= window._enter.winfo_y() + window._enter.winfo_height()
        window._close_panel()
    window.close()


def test_names_are_english_first_everywhere(tk_root: tk.Tk, book: Book) -> None:
    """2026-12-30：右邊六格、左邊清單、搜尋結果都是英文在前、中文在後；沒有英文的只寫中文。"""
    rows = [fill.Option("L40.9", "乾癬", "", 0, True, fill.EXISTING), fill.Option("999.9", "舊碼", "", 1, True, fill.EXISTING),
            fill.Option("E11.9", "第二型糖尿病", "DM", None, True, "問題 1")]
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows, Search(book), finer=Finer(book))
    shown = [(cell.name.main.cget("text"), cell.name.small.cget("text"), cell.name.small.winfo_manager()) for cell in window._six.cells[:3]]
    assert shown == [("Psoriasis, unspecified", "乾癬", "pack"), ("舊碼", "舊碼", ""), ("Type 2 diabetes mellitus without complications", "第二型糖尿病", "pack")]
    assert window._search is not None
    assert window._search._words("L40.9") == ("Psoriasis, unspecified", book.chinese[book.row["L40.9"]], "L40.9")
    window.close()
