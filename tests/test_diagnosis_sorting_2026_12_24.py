"""「帶入診斷碼」把病歷裡的診斷分成三種：確定有、不確定、病歷寫沒有；縮寫照勾選的科別認。病歷都是自己編的。"""
import re
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import ttk

import pytest

from cmuh_common import ui_theme as theme
from dxcodes import catalog, general, specialty, words
from dxcodes.book import Book
from dxcodes.notes import FAMILY, Reader
from dxcodes.usage import Usage
from main_window import diagnosis_fill as fill

TODAY = date(2026, 12, 23)
DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def _sorted(reader, text, **more):
    return [[one.code[:3] for one in some] for some in reader.sort_out(text, today=TODAY, **more)]


# ── 有、沒有、看不出來 ─────────────────────────────────────────────
@pytest.mark.parametrize("text, found, doubtful, denied", [
    ("no Dm HBV/HCV", "", "", "E11 B18 B18"),
    ("no DM, HBV/HCV", "", "", "E11 B18 B18"),
    ("No DM/HTN/HBV/HCV", "", "", "E11 I10 B18 B18"),
    ("denied DM, HTN, HBV, HCV", "", "", "E11 I10 B18 B18"),
    ("DM(-) HTN(-) HBV(-)", "", "", "E11 I10 B18"),
    ("DM/HTN/HBV: -/+/-", "I10", "", "E11 B18"),
    ("DM -, HTN +", "I10", "", "E11"),
    ("HBV/HCV: negative", "", "", "B18 B18"),
    ("無糖尿病、高血壓", "", "", "E11 I10"),
    ("neither DM nor HTN", "", "", "E11 I10"),
    ("no DM but HTN", "I10", "", "E11"),
    ("no DM, HTN for 10 years", "I10", "", "E11"),
    ("no DM. HTN under control", "I10", "", "E11"),
    ("無高血壓，糖尿病十年", "E11", "", "I10"),
    ("PH: no DM, HBV carrier", "B18", "", "E11"),
    ("no DM, HTN, psoriasis", "", "L40", "E11 I10"),            # 皮膚科診斷多半是真的有：問醫師
    ("no DM, HTN, on aspirin", "", "I10", "E11"),
    ("no DM, no CKD, HTN", "", "I10", "E11 N18"),
    ("denied DM, HTN under control", "", "I10", "E11"),
    ("no fever, HTN", "I10", "", ""),
    ("no itching, psoriasis for years", "L40", "", ""),
    ("BCC of the nose(-)", "", "", "C44"),
    ("avoid psoriasis flare", "", "", ""),
    ("HBV vaccine done", "", "", ""),
    ("不排除乾癬", "L40", "", ""),
    ("已排除乾癬", "", "", "L40"),
])
def test_what_the_note_says_is_there_and_not_there(reader, text, found, doubtful, denied):
    assert _sorted(reader, text) == [found.split(), doubtful.split(), denied.split()]


def test_a_relative_has_it_not_the_patient(reader):
    reading = reader.sort_out("mother has psoriasis", today=TODAY)
    assert not reading.found and not reading.doubtful and [(one.code, one.doubt) for one in reading.denied] == [("L40.9", FAMILY)]


def test_doubtful_ones_carry_the_words_of_the_note(reader):
    one, = reader.sort_out("PH: no DM, HTN, on aspirin", today=TODAY).doubtful
    assert one.quote == "PH: no DM, HTN, on aspirin"


def test_what_is_already_entered_or_found_elsewhere_is_not_doubted(reader):
    assert _sorted(reader, "no DM, HTN, on aspirin", have=["I10"]) == [[], [], ["E11"]]
    assert _sorted(reader, "no DM\nDM for 10 years") == [["E11"], [], []]


@pytest.mark.parametrize("text", ["eczema", "Subacute eczema", "Generalized eczema", "subacute generalized eczema", "eczema, subacute", "Chronic eczema over trunk", "全身性濕疹"])
def test_the_usual_ways_to_write_eczema(reader, text):
    """使用者 2026-12-23：這些都帶「皮膚炎」。"""
    for note in (text, f"Imp: {text}"):
        found, = reader.sort_out(note, today=TODAY).found
        assert found.code == "L30.9"
    row, = fill.options([("", "")] * 6, reader.sort_out(text, today=TODAY).found, lambda _code: "皮膚炎")
    assert row.ticked


# ── 拼錯的字 ───────────────────────────────────────────────────────
@pytest.mark.parametrize("text, doubtful", [("tinniitus", "H93"), ("osteoarthrtiis of hip", "M16"), ("gasttroparesis", "K31")])
def test_a_misspelled_disease_of_another_specialty_is_offered_not_ticked(reader, text, doubtful):
    assert _sorted(reader, f"Imp: {text}")[:2] == [[], [doubtful]]


def test_a_misspelled_word_does_not_become_another_disease(reader):
    assert "E03" not in _sorted(reader, "Imp: hyperthyyroidism")[0]
    assert _sorted(reader, "Imp: diabtic neuropathy")[0] == []      # 只認得 neuropathy，不可以當成確定


# ── 同一個病的各種寫法 ───────────────────────────────────────────────
WAYS = ("r/o {}", "favor {}", "{}?", "{} for years", "{} under control", "{}(+)", "known {}", "{}/HTN", "DM, {}", "{} s/p treatment")
NOT_WAYS = ("no {}", "denied {}", "no DM/HTN/{}", "mother has {}", "without {}")


def test_ways_of_writing_do_not_change_the_diagnosis(reader):
    names = [line.split("\t")[0] for line in (DATA / "diagnosis_terms.tsv").read_text(encoding="utf-8").splitlines()][::4]
    wrong, asked = [], 0
    for name in names:
        plain = set(_sorted(reader, f"Imp: {name}")[0])
        for way in WAYS:
            asked += 1
            if not plain <= set(_sorted(reader, "Imp: " + way.format(name))[0]):
                wrong.append(way.format(name))
        for way in NOT_WAYS:
            asked += 1
            if plain & set(_sorted(reader, way.format(name))[0]):
                wrong.append(way.format(name))
    assert len(wrong) <= asked * 0.002, wrong


# ── 縮寫與科別 ─────────────────────────────────────────────────────
def _codes(some):
    return [one.code for one in some]


def test_every_meaning_of_an_abbreviation_is_listed_skin_first_and_never_ticked(reader):
    assert _codes(reader.sort_out("CAD s/p PCI", today=TODAY).found) == ["I25.10"]                 # 後面寫了放支架，只剩一種意思
    reading = reader.sort_out("CAD under aspirin", today=TODAY)
    assert reading.found == [] and _codes(reading.doubtful) == ["L57.1", "I25.10"]
    rows = fill.aside(reading)
    assert not any(row.ticked for row in rows) and {row.group for row in rows} == {fill.UNSURE}


def test_abbreviations_follow_the_ticked_specialties(reader):
    text = "PH: LQT"
    assert reader.sort_out(text, today=TODAY).doubtful == []
    assert _codes(reader.sort_out(text, today=TODAY, ticked=("通用", "皮膚科", "心臟血管")).doubtful) == ["I45.81"]
    assert _codes(reader.sort_out("HTN, Wolff-Parkinson-White syndrome", today=TODAY, ticked=()).found) == ["I45.6"]       # 完整的病名不受影響
    assert _codes(reader.sort_out("HTN, CKD, psoriasis", today=TODAY, ticked=("皮膚科",)).found) == ["L40.9"]


def test_tests_units_and_orders_are_not_abbreviations_of_diseases(reader):
    everything = tuple(specialty.NAMES)
    text = "CRP 3.2, LE edema, MM 5, PTT 30, prednisolone 5mg BD, OCP, CT, PE: DC"
    assert not any(set(_codes(some)) & {"L83", "L93.0", "M35.2", "L72.11", "L12.1"} for some in reader.sort_out(text, today=TODAY, ticked=everything))


def test_saved_specialties_are_cleaned():
    assert specialty.clean(None) == specialty.clean("壞掉") == specialty.DEFAULT
    assert specialty.clean(["皮膚科", "不存在", "通用"]) == ("通用", "皮膚科") and specialty.clean([]) == ()


# ── 健保署公布的優先 ─────────────────────────────────────────────────
def test_other_databases_never_change_an_official_name(book):
    """使用者 2026-12-23：最終都以健保署公布的為準，其他都只是補充。"""
    assert {code for one in (*book.more_english, *book.more_chinese, *book.more_short) for code in one.codes} <= set(book.codes)
    index = dict(book.by_term)
    wrong = [one for one in book.more_english if index.get(words.bag(one.name), one.codes[0]) != one.codes[0]]
    named = {words.bag(re.sub(r",? unspecified$", "", english)): code for code, english in zip(book.codes, book.english, strict=True)}
    wrong += [one for one in book.more_english if named.get(words.bag(one.name), one.codes[0])[:3] != one.codes[0][:3]]
    official = {words.clean(name): code for code, name in zip(book.codes, book.chinese, strict=True)}
    wrong += [one for one in book.more_chinese if official.get(words.clean(one.name), one.codes[0])[:3] != one.codes[0][:3]]
    assert wrong == []


def test_our_own_lists_only_use_official_codes(book):
    assert {code for codes in catalog.SHORT.values() for code in codes} | set(catalog.SURE.values()) <= set(book.codes)
    assert all(specialty.of(code) for code in general.COMMON)


# ── 視窗 ───────────────────────────────────────────────────────────
def _every(widget):
    for child in widget.winfo_children():
        yield child
        yield from _every(child)


def test_the_window_keeps_the_denied_ones_behind_one_button(tk_root, reader):
    reading = reader.sort_out("no DM, HBV/HCV\nCAD under aspirin\npsoriasis", today=TODAY)
    rows = [*fill.options([("", "")] * 6, reading.found, lambda _code: ""), *fill.aside(reading)]
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows)
    texts = [str(one.cget("text")) for one in _every(window.window) if isinstance(one, (tk.Label, ttk.Label))]
    assert sum("有 2 種意思" in text for text in texts) == 1 and texts.count("CAD") == 1
    button, = [one for one in _every(window.window) if one.winfo_class() == "TButton" and str(one.cget("text")) == "病歷寫沒有（3）"]
    tk_root.update_idletasks()
    denied = [n for n, row in enumerate(rows) if row.group == fill.REFUSED]
    before = window.window.winfo_reqheight()
    button.invoke()
    tk_root.update_idletasks()
    assert window.window.winfo_reqheight() > before and [rows[n].ticked for n in denied] == [False] * 3
    window._boxes[denied[0]].invoke()                       # 真的要也可以勾
    window._accept()
    assert window.answer[denied[0]].ticked


# ── 科別存在哪裡 ───────────────────────────────────────────────────
def test_f7_reads_what_was_ticked_in_the_finder_every_time(tmp_path, monkeypatch):
    path = tmp_path / "diagnosis_codes.json"
    monkeypatch.setattr(fill, "get_conf_path", lambda name: str(tmp_path / name))
    app = fill.DiagnosisFillMixin()
    app.threshold_settings = {}
    assert app._specialties() == specialty.DEFAULT
    app.threshold_settings = {"diagnosis_specialties": ["眼科"]}            # 以前在主程式的設定頁選的
    assert app._specialties() == ("眼科",)
    Usage(str(path)).set_specialties(("皮膚科", "神經"))
    assert app._specialties() == ("皮膚科", "神經")
    path.write_text("壞掉", encoding="utf-8")
    assert app._specialties() == ("眼科",) and path.exists()                # 快查的檔案由快查自己處理
