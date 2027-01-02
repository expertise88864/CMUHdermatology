"""「沒有」「要排除」寫在病名後面、標題自己一行、沒寫年份的日期（2027-01-02 程式碼審查）。全部是編的。"""
from __future__ import annotations

import builtins
import json
from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader
from dxcodes.usage import Usage
from main_window import diagnosis_kept

TODAY = date(2027, 1, 1)
reader = Reader(Book())


def read(plan: str, today: date = TODAY) -> tuple[list[str], list[str], list[str]]:
    """（先勾的, 列出來問的, 寫沒有的），各取代碼前三碼。"""
    got = reader.sort_out("", "", plan, today=today)
    asked = [one for one in got.found if one.unsure or one.spare]
    return ([one.code[:3] for one in got.found if one not in asked], sorted(one.code[:3] for one in (*asked, *got.doubtful)),
            sorted(one.code[:3] for one in got.denied))


@pytest.mark.parametrize(("said", "ticked", "asked", "denied"), [
    ("scabies (-) eczema", ["L30"], [], ["B86"]),
    ("melanoma (-) SK (+)", ["L82"], [], ["C43"]),
    ("DM (-) HTN (-)", [], [], ["E11", "I10"]),
    ("疥瘡 (-) 濕疹 (+)", ["L30"], [], ["B86"]),
    ("HTN: (-) DM: (-) eczema", ["L30"], [], ["E11", "I10"]),
    ("(-) DM (-) HTN (+) eczema", ["L30"], [], ["E11", "I10"]),
    ("(-) psoriasis", [], [], ["L40"]),
    ("PH: (-) DM (-) HTN", [], [], ["E11", "I10"]),
    ("eczema, (-) scabies", ["L30"], [], ["B86"]),
])
def test_a_minus_belongs_to_the_word_it_stands_behind(said, ticked, asked, denied):
    assert read(said) == (ticked, asked, denied)


@pytest.mark.parametrize("said", ["melanoma (ruled out)", "melanoma (excluded)", "melanoma -> ruled out", "melanoma (排除)"])
def test_ruled_out_behind_a_name_is_a_no(said):
    assert read(said) == ([], [], ["C43"])


@pytest.mark.parametrize("said", ["melanoma (r/o)", "melanoma (suspect)", "melanoma: r/o", "melanoma r/o"])
def test_rule_out_behind_a_name_is_only_listed(said):
    assert read(said) == ([], ["C43"], [])


def test_rule_out_says_only_the_name_before_it():
    assert read("scabies r/o; eczema") == (["L30"], ["B86"], [])
    assert read("eczema r/o 1. scabies 2. tinea corporis") == (["L30"], ["B35", "B86"], [])
    assert read("eczema, r/o\n1. scabies\n2. tinea corporis") == (["L30"], ["B35", "B86"], [])


@pytest.mark.parametrize(("said", "ticked", "asked", "denied"), [
    ("FHx:\nmelanoma", [], [], ["C43"]),
    ("Family Hx:\nDM(+), HTN(+)\nDx: eczema", ["L30"], [], ["E11", "I10"]),
    ("家族史：\n糖尿病\n高血壓\n診斷：濕疹", ["L30"], [], ["E11", "I10"]),
    ("FHx:\n1. psoriasis\n2. melanoma\n\neczema", ["L30"], [], ["C43", "L40"]),
    ("FHx:\nnil\neczema", ["L30"], [], []),
    ("DDx:\nmelanoma\nBCC\nImp: nevus", ["D22"], ["C43", "C44"], []),
    ("r/o:\nmelanoma\nBCC\n\npsoriasis", ["L40"], ["C43", "C44"], []),
    ("Denied:\nDM\nHTN\n\neczema", ["L30"], [], ["E11", "I10"]),
])
def test_a_title_alone_reaches_to_an_empty_line_or_the_next_title(said, ticked, asked, denied):
    """使用者定案 2027-01-02。"""
    assert read(said) == (ticked, asked, denied)


def test_one_no_at_the_end_is_for_the_whole_list():
    assert read("PMH: DM, HTN, asthma: denied") == ([], [], ["E11", "I10", "J45"])
    assert read("DM(+), HTN: denied") == (["E11"], [], ["I10"])
    assert read("eczema. HTN: denied") == (["L30"], [], ["I10"])
    assert read("psoriasis and urticaria denied") == ([], ["L40"], ["L50"])           # 皮膚病看不出來：列出來問


def test_no_reaches_over_a_symptom_to_the_or_at_the_end():
    assert read("no fever, melanoma, or BCC") == ([], [], ["C43", "C44"])
    assert read("no fever, HTN")[2] == []                       # 只有逗號：後面的照常算有


def test_month_and_day_alone_begin_a_visit_when_the_note_is_written_that_way():
    assert read("12/20 psoriasis\n9/10 tinea pedis") == (["L40"], ["B35"], [])
    assert read("12/20 psoriasis\n3/4 better") == (["L40"], [], [])


def test_an_appointment_is_not_an_old_visit():
    assert read("12/28 BCC nose excision, 1/6 拆線, psoriasis flare", date(2026, 12, 30))[1] == []
    assert read("7/28 eczema\n8/6 回診\ntinea pedis", date(2026, 7, 30)) == (["L30", "B35"], [], [])


def _lock(monkeypatch, path) -> list[bool]:
    locked, real = [True], builtins.open

    def deny(name, *rest, **more):
        if locked[0] and str(name) == str(path):
            raise PermissionError(13, "in use")
        return real(name, *rest, **more)
    monkeypatch.setattr(builtins, "open", deny)
    return locked


def test_pins_survive_a_file_that_is_locked_for_a_moment(tmp_path, monkeypatch):
    path = tmp_path / "used.json"
    path.write_text(json.dumps({"pinned": ["L30.9"], "used": {}}), encoding="utf-8")
    locked = _lock(monkeypatch, path)
    usage = Usage(str(path))
    usage.add("L40.9")
    assert not usage.set_specialties(("皮膚科",))
    locked[0] = False
    assert json.loads(path.read_text(encoding="utf-8"))["pinned"] == ["L30.9"]
    usage.add("L40.9")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["pinned"] == usage.pinned == ["L30.9"] and "L40.9" in saved["used"]


def test_counts_survive_a_file_that_is_locked_for_a_moment(tmp_path, monkeypatch):
    from types import SimpleNamespace
    path = tmp_path / "kept.json"
    path.write_text('{"L30.9": [7, 1]}', encoding="utf-8")
    row = SimpleNamespace(place=None, ticked=True, code="L30.9")
    locked = _lock(monkeypatch, path)
    diagnosis_kept.record(str(path), [row], [row])
    locked[0] = False
    assert diagnosis_kept.load(str(path)) == {"L30.9": (7, 1)}
    diagnosis_kept.record(str(path), [row], [row])
    assert diagnosis_kept.load(str(path)) == {"L30.9": (8, 1)}


def test_the_r_of_rule_out_is_not_the_right_side():
    def code(said: str) -> set[str]:
        got = reader.sort_out(said, "", "", today=TODAY, ticked=("通用", "神經"))
        return {one.code for one in (*got.found, *got.doubtful) if one.code.startswith("G81")}
    assert code("hemiplegia r/o") == code("hemiplegia, r/o stroke") == {"G81.90"}
    assert code("R hemiplegia, r/o stroke") == code("right hemiplegia r/o") == {"G81.91"}
    assert code("left hemiplegia r/o") == {"G81.94"}
