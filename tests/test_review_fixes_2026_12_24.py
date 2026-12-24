"""2026-12-24 補審找到的診斷碼問題：換病人、F12、家族史、縮寫科別、合併代碼。病歷都是編的。"""
from __future__ import annotations

import threading
from datetime import date

import pytest
from test_diagnosis_fill_2026_12_23 import App, Hospital, _rows

from cmuh_common import his_diagnosis as his
from cmuh_common import ui_theme as theme
from cmuh_common.his_diagnosis import Control, Stopped
from cmuh_common.hotkey_state import SubsystemInterrupted
from dxcodes.book import Book
from dxcodes.notes import Reader, _three_months_before
from dxcodes.search import Search
from main_window import diagnosis_fill as fill

TODAY = date(2026, 12, 24)


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def _found(reader, text, have=(), **more):
    return [one.code for one in reader.sort_out(text, "", "", have, TODAY, **more).found]


# ── 讀病歷 ──
@pytest.mark.parametrize("text", ["FHx: psoriasis (+)", "FHx: DM/HTN: +/-", "Family history: psoriasis: positive"])
def test_a_positive_family_history_is_still_the_family(reader, text):
    reading = reader.sort_out(text, today=TODAY)
    assert not reading.found and {one.doubt for one in reading.denied} == {"家人"}


@pytest.mark.parametrize("text, codes", [("A: SCC, lung exam normal", ["C44.92"]), ("A: SCC, lung", ["C34.90"]), ("SCC of lung s/p OP", ["C34.90"]),
                                         ("SCC, lung cancer", ["C34.90"]), ("肺SCC", ["C34.90"])])
def test_an_organ_mentioned_for_another_reason_is_not_where_the_cancer_is(reader, text, codes):
    assert _found(reader, text) == codes


@pytest.mark.parametrize("text", ["htn, dm", "HTN, DM", "Htn"])
def test_an_unticked_specialty_is_left_out_in_any_case(reader, text):
    assert _found(reader, text, ticked=("皮膚科",)) == []


def test_kidney_stage_and_high_blood_pressure_agree(reader):
    assert _found(reader, "HTN, CKD, ESRD") == ["I12.0", "N18.6"]
    assert _found(reader, "HTN, CKD, ESRD, heart failure")[0] == "I13.2"
    assert _found(reader, "HTN", have=["N186"]) == _found(reader, "HTN", have=["N18.5"]) == ["I12.0"]
    assert _found(reader, "HTN, CKD") == ["I12.9", "N18.9"]


@pytest.mark.parametrize("text", ["B型肝炎表面抗體陽性", "B肝表面抗原陽性", "hepatitis B surface antibody (+)"])
def test_a_hepatitis_blood_test_is_not_a_diagnosis(reader, text):
    assert _found(reader, text) == []
    assert _found(reader, "B型肝炎") == ["B18.1"]


def test_dates_without_brackets_start_a_new_visit(reader):
    found = reader.sort_out("2026/12/01 A: scabies\n2026/12/20 A: acne", today=TODAY).found
    assert [(one.code, one.spare) for one in found] == [("L70.9", False), ("B86", True)]


def test_three_months_ends_on_the_last_day_of_a_short_month():
    assert _three_months_before(date(2026, 12, 31)) == date(2026, 9, 30)
    assert _three_months_before(date(2028, 5, 31)) == date(2028, 2, 29)


# ── 查診斷碼 ──
def test_the_ticked_specialty_comes_before_our_skin_meaning(book):
    assert Search(book, ticked=lambda: ["精神"]).find("BD").items[0] == "F31.9"
    assert Search(book).find("BD").items[0] == "M35.2"


def test_opening_a_group_keeps_what_was_searched_for(book):
    found = Search(book).find("corrosion of second degree")
    assert found.only and all(name in found.items for name in found.only)
    for name, rows in found.only.items():
        assert rows < set(book.members[name[1:]]) and all("second degree" in book.english[n].lower() for n in rows)
    assert not Search(book).find("bcc").only


# ── 打進醫院系統 ──
def _banner(room="101", seq="7", chart="12345678"):
    return f"1151224 上午 {room}診 {seq}號 {chart}"


def _with_banner(monkeypatch, text, **more):
    hospital = Hospital(monkeypatch, **more)
    bar = Control(9000, "tpanel", 0, 0, 900, 24)
    hospital.controls = [bar, *hospital.controls]
    hospital.text[9000] = text
    monkeypatch.setattr(his, "_wm_gettext_timeout_ex", lambda hwnd, timeout_ms=2500: (hospital.text[hwnd], True))
    return hospital


def test_two_blank_charts_are_told_apart_by_the_patient_line(monkeypatch):
    assert his.parse_banner(_banner()), "範例橫幅要像真的"
    hospital = _with_banner(monkeypatch, _banner())
    chart = his.read_chart()
    assert chart.banner == 9000 and chart.patient
    hospital.text[9000] = _banner(seq="8", chart="87654321")
    with pytest.raises(Stopped, match="換了病人"):
        his.write_codes(chart, [(0, "I10")], [])
    assert hospital.typed == []


def test_an_unfamiliar_patient_line_is_compared_by_its_number(monkeypatch):
    """橫幅的寫法認不出來時，兩份空白病歷仍然要分得出來；今天的日期不算。"""
    today = date.today()
    line = f"{today.year - 1911}{today:%m%d} 病歷號 {{}} 複診"
    hospital = _with_banner(monkeypatch, line.format("12345678"))
    assert not his.parse_banner(hospital.text[9000])
    chart = his.read_chart()
    assert chart.banner == 9000 and [number for _name, number in chart.patient] == ["12345678"]
    hospital.text[9000] = line.format("87654321")
    with pytest.raises(Stopped, match="換了病人"):
        his.write_codes(chart, [(0, "I10")], [])
    hospital.text[9000] = line.format("")
    assert his.read_chart().banner == 0


def test_the_same_patient_is_not_stopped(monkeypatch):
    hospital, done = _with_banner(monkeypatch, _banner()), []
    his.write_codes(his.read_chart(), [(0, "I10"), (1, "E11.9")], done)
    assert done == ["I10", "E11.9"] and hospital.shown[:2] == ["I10", "E11.9"]


def test_the_patient_is_checked_again_before_typing_with_the_mouse(monkeypatch):
    hospital = Hospital(monkeypatch, texts=("HTN", "", ""))
    chart = his.read_chart()

    def lost(*_a, **_k):
        hospital.text[hospital.memos[0].hwnd] = "gout"
        return False, 0

    monkeypatch.setattr(his, "_send_message_timeout_ex", lost)
    with pytest.raises(Stopped, match="換了病人"):
        his.write_codes(chart, [(0, "I10")], [])
    assert hospital.typed == [] and hospital.clicked == []


def test_f12_while_the_hospital_is_slow_stops_before_typing(monkeypatch):
    hospital, pressed = Hospital(monkeypatch), []
    chart = his.read_chart()
    monkeypatch.setattr(his, "_send_message_timeout_ex", lambda *_a: pressed.append(1) or (True, 0))

    def check():
        if pressed:
            raise SubsystemInterrupted("F12")

    monkeypatch.setattr(his, "check_stop", check)
    with pytest.raises(SubsystemInterrupted):
        his.write_codes(chart, [(0, "I10")], [])
    assert hospital.typed == []


@pytest.mark.parametrize("moved, fine", [(1, True), (0, False), (10001, False)])          # 移到下一格、沒有動、別的程式搶走
def test_an_unchanged_icd9_needs_proof_that_the_hospital_looked_it_up(monkeypatch, moved, fine):
    hospital, done = Hospital(monkeypatch, codes=[("L20.9", "691.8")]), []
    field = hospital.pairs[0].icd10.hwnd
    hospital.focus = field
    hospital.enter_works = lambda: setattr(hospital, "focus", moved) if moved else False        # 回 None：ICD-9 沒有變
    monkeypatch.setattr(his.hotkey_modules, "pyautogui", type("P", (), {"press": staticmethod(lambda _k: setattr(hospital, "focus", moved or 1))}), raising=False)
    if fine:
        his.write_codes(his.read_chart(), [(0, "L30.9")], done)
    else:
        with pytest.raises(Stopped, match="沒有帶出"):
            his.write_codes(his.read_chart(), [(0, "L30.9")], done)
    assert bool(done) is fine


# ── 勾選視窗 ──
def test_a_full_row_of_existing_codes_can_still_be_replaced(tk_root, book):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(6, ticked=6, existing=6), Search(book), ("", ""))
    window._add("L30.9", "皮膚炎")
    assert "先取消一個原有的" in window._total.cget("text") and window._boxes[6].instate(["disabled"])
    window._boxes[2].invoke()
    window._boxes[6].invoke()
    window._accept()
    assert fill.plan([(f"L{n}0", "1") for n in range(6)], window.answer) == [(2, "L30.9")]


def test_twelve_diagnoses_of_twelve_days_scroll(tk_root):
    fonts = theme.Fonts(tk_root)
    rows = [fill.Option(f"L{n}0", "測試診斷", "acne", None, n < 5, f"問題 {n}", f"2026/11/{n + 1:02d}") for n in range(12)]
    window = fill.Chooser(tk_root, fonts, rows)
    tk_root.update_idletasks()
    assert window.window.winfo_reqheight() < fonts.px(34) * window.SHOWN + fonts.px(180)
    window.close()


def test_f12_before_the_window_opens_leaves_nothing_behind(monkeypatch, reader):
    app, later, opened = App(reader), [], []
    monkeypatch.setattr(app, "_code_search", lambda: None)
    app.root = app._shell_fonts = None
    app._run_on_ui_thread = lambda call: later.append(call) or True
    monkeypatch.setattr(fill, "Chooser", lambda *_a: opened.append(1))

    def stop():
        raise SubsystemInterrupted("F12")

    monkeypatch.setattr(fill, "check_stop", stop)
    with pytest.raises(SubsystemInterrupted):
        fill.DiagnosisFillMixin._ask_which(app, _rows(3), ("", ""))
    for call in later:
        call()
    assert opened == [] and threading.active_count()
