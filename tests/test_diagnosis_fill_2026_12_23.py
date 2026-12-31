"""F7「帶入診斷碼」：從病歷找診斷、認 HIS 欄位、勾選、輸入。病歷都是編的。"""
from __future__ import annotations

import random
import time
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common import his_diagnosis as his
from cmuh_common import ui_theme as theme
from cmuh_common.audit_events import Code
from cmuh_common.floating_clinic import ClinicFloatingWindow
from cmuh_common.his_diagnosis import Control, Stopped
from cmuh_common.hotkey_state import SubsystemInterrupted
from cmuh_common.paths import get_conf_path
from dxcodes import general, sites
from dxcodes.book import Book
from dxcodes.finer import Finer
from dxcodes.notes import Reader
from dxcodes.search import Search
from main_window import diagnosis_fill as fill, diagnosis_kept

TODAY = date(2026, 12, 23)


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


@pytest.fixture
def codes(reader):
    return lambda *notes, have=(): [one.code for one in reader.read(*notes, have=have, today=TODAY) if not one.spare]


@pytest.fixture
def listed(reader):
    """列出來、沒有先勾的。"""
    return lambda *notes, have=(): [one.code for one in reader.read(*notes, have=have, today=TODAY) if one.spare]


# ── 從病歷找診斷 ─────────────────────────────────────────────────────
def test_rule_outs_are_listed_and_never_ticked_for_the_physician(codes, listed):
    """使用者 2026-12-27：r/o 列出、不先勾；最近日期的第一個照樣排最前面。"""
    signs = "(2026/1/2) A: r/o tinea, r/o eczema (2026/12/20) plaque on right foot, r/o granuloma annulare, r/o tinea pedis, r/o psoriasis"
    assert codes("", signs) == [] and listed("", signs)[:3] == ["L92.0", "B35.3", "L40.9"]


LAST = "最近一次　2026/12/20"


def _groups(reader, *notes, have=()):
    rows = fill.options([("", "")] * 6, reader.read(*notes, have=have, today=TODAY), lambda _code: "")
    return [(row.group, row.when, row.code, row.ticked) for row in rows]


def test_each_problem_is_a_group_with_its_own_rule_outs(reader):
    signs = """(2025/3/1) lichen planus (2026/9/28) scabies, URI (2026/11/2) r/o acne
    (2026/12/20) plaque on right foot, r/o granuloma annulare, r/o tinea pedis
    r/o psoriasis
    2. r/o rosacea, r/o seborrheic dermatitis"""
    assert _groups(reader, "HTN, DM", signs) == [
        ("問題 1", LAST, "L92.0", False), ("問題 1", LAST, "B35.3", False), ("問題 1", LAST, "L40.9", False),
        ("問題 2", LAST, "L71.9", False), ("問題 2", LAST, "L21.9", False),
        ("問題 3", "2026/11/02", "L70.9", False), ("問題 4", "2026/09/28", "B86", False),       # 舊的感冒不列
        ("問題 5", "2025/03/01　超過三個月", "L43.9", False),
        ("其他病史", "", "I10", False), ("其他病史", "", "E11.9", False)]


def test_definite_diagnoses_are_separate_problems(reader):
    assert _groups(reader, "psoriasis for years", "(2026/12/20) A: acne, scabies, r/o contact dermatitis") == [
        ("問題 1", LAST, "L70.9", True), ("問題 2", LAST, "B86", True), ("問題 2", LAST, "L25.9", False),
        ("問題 3", "過去病史", "L40.9", True)]


def test_a_ticked_older_problem_is_typed_before_the_other_diseases(reader):
    rows = fill.options([("", "")] * 6, reader.read("HTN", "(2026/11/2) acne (2026/12/20) A: scabies", today=TODAY), lambda _code: "")
    assert fill.plan([("", "")] * 6, _ticked(rows, [True] * 3)) == [(0, "B86"), (1, "L70.9"), (2, "I10")]


def test_different_diagnoses_of_one_family_are_all_listed(reader):
    assert [row[2:] for row in _groups(reader, "", "r/o BCC on nose, r/o SCC on nose")] == [("C44.311", False), ("C44.321", False)]
    assert len(_groups(reader, "", "1. r/o SCC on right ear 2. r/o BCC on left ear")) == 2


def test_the_list_does_not_repeat_or_blur_what_is_already_there(reader):
    assert [row[2] for row in _groups(reader, "", "(2026/11/2) psoriasis, eczema, pruritus (2026/12/20) A: psoriasis, atopic dermatitis")] == ["L40.9", "L20.9"]
    assert [row[2] for row in _groups(reader, "", "(2026/11/2) psoriasis (2026/12/20) A: acne", have=["L40.0"])] == ["L70.9"]


def test_dated_skin_diagnoses_older_than_three_months_are_kept_apart(reader):
    assert _groups(reader, "", "(2026/9/22) acne (2026/9/23) scabies (115/12/1) r/o tinea pedis") == [
        ("問題 1", "最近一次　2026/12/01", "B35.3", False), ("問題 2", "2026/09/23", "B86", False), ("問題 3", "2026/09/22　超過三個月", "L70.9", False)]
    assert _groups(reader, "[109/07/08] HTN, psoriasis", "(2026/3/1) acne") == [
        ("問題 1", "2026/03/01　超過三個月", "L70.9", False), ("問題 2", "2020/07/08　超過三個月", "L40.9", False), ("其他病史", "", "I10", True)]             # 慢性病不受限制
    assert _groups(reader, "", "r/o scabies (2026/3/1) acne") == [
        ("問題 1", "沒有寫日期", "B86", False), ("問題 2", "2026/03/01　超過三個月", "L70.9", False)]
    assert _groups(reader, "", "acne, scabies") == [("問題 1", "最近一次", "L70.9", True), ("問題 2", "最近一次", "B86", True)]


def test_an_old_skin_diagnosis_can_still_be_chosen(reader):
    """使用者 2026-12-25「為何沒跳出診斷」：診斷寫在快兩年前，之後只寫 improve。"""
    signs = "(114/01/10) A: scabies\n(114/01/17) nodules with erosions. A: Prurigo nodularis\n(114/02/07) improve\n(114/02/21) improve"
    notes = "(114/01/17) itchy skin lesions\nmedical hx: DM", signs, "UVB: 970 mj/cm2 (31) on (2026/12/18), add 30 each time"
    old = [("問題 1", "2025/01/17　超過三個月", "L28.1", False), ("問題 2", "2025/01/10　超過三個月", "B86", False)]
    assert _groups(reader, *notes) == [*old, ("其他病史", "", "E11.9", True)]
    assert _groups(reader, *notes, have=["A49.9", "L30.9", "E11.9"]) == old
    assert _groups(reader, *notes, have=["L28.1", "B86", "E11.9"]) == []


def test_old_diagnoses_wait_behind_a_button(tk_root):
    rows = [fill.Option("L70.9", "", "acne", None, True, "問題 1", fill.LATEST), fill.Option("L28.1", "", "PN", None, False, "問題 2", "2025/01/17　超過三個月"),
            fill.Option("I10", "", "HTN", None, True, fill.OTHERS)]
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows)
    tk_root.update_idletasks()
    assert [bool(box.master.winfo_manager()) for box in window._boxes] == [True, False, True] and len(window._keys) == 2
    fold, = [child for child in window._boxes[1].master.master.winfo_children() if child.winfo_class() == "TButton"]
    assert fold.cget("text") == "超過三個月的診斷（1）"
    fold.invoke()
    assert window._boxes[1].master.winfo_manager() and window._keys[2] is window._boxes[1]
    window._keys[2].invoke()
    window._accept()
    assert _ticks(window) == [True, True, True]


def test_old_diagnoses_can_be_listed_without_a_button(tk_root):
    rows = [fill.Option("L30.9", "", "", 0, True, fill.EXISTING), fill.Option("L28.1", "", "PN", None, False, "問題 1", "2025/01/17　超過三個月")]
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows, open_old=True)
    tk_root.update_idletasks()
    assert window._boxes[1].master.winfo_manager() and window._keys == [window._boxes[1]]
    assert not [child for child in window._boxes[1].master.master.winfo_children() if child.winfo_class() == "TButton"]
    window._keys[0].invoke()
    window._accept()
    assert _ticks(window) == [True, True]


def test_skin_lesions_is_a_description_and_not_a_diagnosis(codes):
    assert codes("(2026/12/20) itchy skin lesions on trunk", "(2026/12/20) skin lesion on face, A: scabies") == ["B86"]


def test_undated_text_beside_dated_entries_says_so(reader):
    assert [row[1] for row in _groups(reader, "", "r/o scabies (2026/12/20) A: acne")] == [LAST, "沒有寫日期"]


def test_roc_and_western_dates_are_compared_as_the_same_calendar(codes):
    assert codes("", "(2025/3/1) acne (115.12.1) scabies") == ["B86"]
    assert codes("", "(115/12/1) scabies (2025/3/1) acne") == ["B86"]


def test_a_date_inside_a_sentence_does_not_start_a_new_entry(codes):
    assert codes("", "(115/11/08) A: psoriasis", "UVB: 740 mj/cm2 (19) on (2026/12/7), add 30") == ["L40.9"]


def test_a_future_date_is_not_a_visit(codes):
    assert codes("", "(2026/12/1) scabies (2027/1/5) acne") == codes("", "(2026/12/1) scabies acne") == ["B86", "L70.9"]


def test_past_history_comes_in_whatever_the_date(codes, listed):
    notes = "[109/07/08] Hypertension, ESRD under HD, DM", "(2026/12/20) A: scabies"
    assert codes(*notes) == ["B86"] and listed(*notes) == ["I12.0", "N18.6", "E11.22"]          # 這一次沒寫到的：列出、不先勾（使用者 2026-12-27）
    assert codes("dm, htn, dyslipidemia, bph") == ["E11.9", "I10", "E78.5", "N40.0"]
    assert codes("高血壓、痛風") == ["I10", "M10.9"]


def test_old_skin_problems_and_old_colds_stay_out(codes):
    assert codes("", "(2025/3/1) scabies, URI (2026/12/20) A: acne") == ["L70.9"]


def test_undated_skin_history_is_a_long_standing_disease(codes, listed):
    notes = "asthma, AD since childhood", "(2026/12/20) A: scabies"
    assert codes(*notes) == ["B86", "L20.9"] and listed(*notes) == ["J45.909"]


@pytest.mark.parametrize("history", [
    "denied DM, HTN", "否認糖尿病、高血壓", "no HTN", "DM(-), HTN(-)", "DM/HTN(-)", "Family history: DM", "father has DM, HTN",
    "媽媽有糖尿病", "BP 130/80, PR: 80", "age 50, for ten days", "s/p herpes zoster vaccine", "gout was ruled out"])
def test_what_the_patient_does_not_have_is_left_out(codes, history):
    assert codes(history) == []


def test_no_improvement_does_not_mean_no_disease(codes):
    assert codes("", "no improvement of eczema") == ["L30.9"]


def test_who_brought_the_child_is_not_family_history(codes):
    assert codes("brought by mother, atopic dermatitis") == ["L20.9"]


def test_definite_diagnoses_are_ticked_and_rule_outs_follow(codes, listed):
    notes = "", "herpes zoster over left T5, r/o cellulitis"
    assert codes(*notes) == ["B02.9"] and listed(*notes) == ["L03.90"]
    notes = "HTN", "(2026/12/20) r/o tinea pedis, r/o scabies. A: acne"
    assert codes(*notes) == ["L70.9"] and listed(*notes) == ["B35.3", "I10", "B86"]
    assert codes("", "Imp: 1. atopic dermatitis 2. xerosis") == ["L20.9", "L85.3"]
    assert codes("", "suspect bullous pemphigoid vs drug eruption") == [] and listed("", "suspect bullous pemphigoid vs drug eruption")[0] == "L12.0"


def test_words_that_only_describe_the_skin_need_a_label(codes):
    assert codes("", "itchy papules, scar over back, abscess") == []
    assert codes("", "Imp: abscess") == ["L02.91"]


def test_the_site_in_the_sentence_picks_the_code(codes, listed):
    assert codes("", "cellulitis of right leg") == ["L03.115"]
    assert codes("", "右腳蜂窩性組織炎") == ["L03.115"]
    assert codes("", "BCC on nose") == ["C44.311"]
    assert listed("", "r/o SCC on right ear") == ["C44.222"]
    assert listed("", "r/o cellulitis") == ["L03.90"]                        # r/o 的 r 不是「右」
    assert codes("", "A: insect bite") == []                                 # 外傷沒寫部位就不猜


def test_what_the_patient_already_has_is_not_added_again(codes):
    assert codes("Psoriasis for 2 years", have=["L40.0"]) == []
    assert codes("HTN, CKD", have=["I10"]) == ["N18.9"]


def test_the_more_specific_of_the_same_family_wins(codes):
    assert codes("CKD, ESRD") == ["N18.6"]
    assert codes("CKD stage 4") == ["N18.4"] and codes("CKD stage 3b") == ["N18.32"]
    assert codes("", "eczema, atopic dermatitis") == ["L20.9"]


@pytest.mark.parametrize("word, code", [
    ("multiple myeloma", "C90.00"), ("CLL", "C91.10"), ("graves disease", "E05.00"), ("肝硬化", "K74.60"), ("lung cancer", "C34.90"),
    ("prostate cancer", "C61"), ("stroke", "I63.9"), ("IHD", "I25.9"), ("GERD", "K21.9"), ("hyperthyroidism", "E05.90"), ("失智症", "F03.90")])
def test_a_bare_name_never_becomes_a_worse_disease(codes, word, code):
    assert codes(word) == [code]


def test_everything_the_reader_can_give_is_a_current_code(book, reader):
    given = {code for entry in reader._words.values() if entry.code[0] != "@" for code in entry.code.split()}      # 有兩種可能的寫在一起
    assert given <= set(book.row) and given <= set(reader._names)


def test_the_other_departments_only_list_current_codes(book):
    for section in general.CHAPTER[1]:
        assert all(code in book.row for code in section.first.split()), section.name
        assert all(list(book.under(code)) for code in section.rest.split()), section.name


def test_codes_of_the_back_are_on_the_body_map(book):
    assert all(book.sites[book.row[code]] == sites.bit("back") for code in ("L02.212", "L03.312", "L02.222"))


# ── 認欄位 ──────────────────────────────────────────────────────────
def _screen(width=1920, combo=True):
    """照 HIS 的排列做一份控制項清單。"""
    scale, made = width / 1920, []

    def put(kind, left, top, right, bottom):
        made.append(Control(len(made) + 1, kind, round(left * scale), top, round(right * scale), bottom))

    for left, right in ((95, 190), (200, 300), (410, 500), (610, 700), (815, 860), (975, 1020), (1140, 1240)):
        put("teditext", left, 110, right, 132)
    for n in range(6):
        start = 95 + 290 * n
        if n == 0 and combo:
            put("tcombobox", start, 136, start + 118, 158)
        put("teditext", start, 136, start + (98 if n == 0 and combo else 118), 158)
        put("teditext", start + 122, 136, start + 240, 158)
        put("tcheckbox", start + 244, 142, start + 260, 158)
    for top in (240, 340, 440):
        put("tmemo", 100, top, 1840, top + 96)
    put("tedit", 95, 700, 300, 722)
    return made


def _find(controls, width=1920):
    memos = his.find_memos(controls, width)
    return memos, his.find_pairs(controls, memos) if memos else ()


@pytest.mark.parametrize("width", [1920, 1280, 1024])
@pytest.mark.parametrize("combo", [True, False])
def test_fields_are_found_at_every_screen_size(width, combo):
    controls = _screen(width, combo)
    memos, pairs = _find(controls, width)
    assert [memo.top for memo in memos] == [240, 340, 440] and len(pairs) == 6
    assert all(cell.kind == "teditext" and cell.top == 136 for pair in pairs for cell in pair)
    assert all(pair.icd10.left < pair.icd9.left for pair in pairs)


@pytest.mark.parametrize("change", [
    lambda c: [x for x in c if x.kind != "tmemo"],
    lambda c: [*c, c[-2]._replace(hwnd=99, top=540, bottom=636)],                       # 多一個大欄位
    lambda c: c[:9] + c[10:],                                                            # 少一格
    lambda c: [x._replace(left=x.left + 60) if x.hwnd == 13 else x for x in c],         # 組與組的間隔不對
])
def test_an_unfamiliar_screen_is_refused(change):
    _memos, pairs = _find(change(_screen()))
    assert pairs == ()


class Hospital:
    """假的 HIS：記住每一格的內容，打 ICD-10 再按 Enter 就帶出 ICD-9。"""

    NINE = {"L40.9": "696.1", "I10": "401.9", "N18.6": "585.6", "E11.9": "250.00", "L30.9": "692.9"}

    def __init__(self, monkeypatch, texts=("", "", ""), codes=()):
        self.controls = _screen()
        self.memos, self.pairs = _find(self.controls)
        self.text = {c.hwnd: "" for c in self.controls} | {m.hwnd: t for m, t in zip(self.memos, texts, strict=True)}
        for pair, (ten, nine) in zip(self.pairs, codes, strict=False):
            self.text[pair.icd10.hwnd], self.text[pair.icd9.hwnd] = ten, nine
        self.typed, self.ledger, self.main, self.focus = [], [], 7, 0
        self.after_typing = self.enter_works = lambda: True
        self.reachable, self.selected, self.clicked = True, 0, []       # 游標能不能不靠滑鼠放進去

        def rect(_hwnd, box):
            box._obj.left, box._obj.top, box._obj.right, box._obj.bottom = 0, 0, 1920, 1040
            return 1

        monkeypatch.setattr(his.ctypes, "windll", SimpleNamespace(user32=SimpleNamespace(IsIconic=lambda _h: 0, GetWindowRect=rect)))
        monkeypatch.setattr(his, "_FILLED_WITHIN", 0.05)
        for name, stand_in in {
            "_find_hospital_main_window": lambda: self.main, "controls_of": lambda _main: self.controls,
            "_wm_gettext_timeout_ex": lambda hwnd, **_k: (self.text[hwnd], True), "ensure_hospital_foreground": lambda _h: None,
            "focus_control": lambda _h: self.reachable, "wait_field_focus": lambda _h, **_k: self.reachable,
            "_send_message_timeout_ex": self.select, "send_chars_to_window": self.receive, "_replace_edit_text": self.click,
            "send_enter_to_window": self.enter, "foreground_focus": lambda: self.focus,
            "window_is_ancestor": lambda main, focus: main == self.main and 0 < focus < 10000,        # 一萬以上的是別的程式

            "_record_his_action": lambda *a, **k: self.ledger.append((a, k)),
        }.items():
            monkeypatch.setattr(his, name, stand_in)

    def select(self, hwnd, message, start, end):
        assert (message, start, end) == (0x00B1, 0, -1)
        self.selected = hwnd
        return True, 0

    def receive(self, hwnd, code, pause):
        assert self.selected == hwnd             # 沒有全選就打，會接在舊的字後面
        return self.type(hwnd, code)

    def click(self, hwnd, code, main_hwnd=0):
        assert main_hwnd == self.main
        self.clicked.append(hwnd)
        return self.type(hwnd, code)

    def type(self, hwnd, code):
        self.typed.append(code)
        self.text[hwnd] = code
        self.after_typing()
        return True

    def enter(self, hwnd):
        if self.enter_works():
            nine = next(pair.icd9.hwnd for pair in self.pairs if pair.icd10.hwnd == hwnd)
            self.text[nine] = self.NINE.get(self.text[hwnd], "999.9")
        return True

    @property
    def shown(self):
        return [self.text[pair.icd10.hwnd] for pair in self.pairs]


def test_reading_and_writing_fill_the_empty_cells_in_order(monkeypatch):
    hospital, done = Hospital(monkeypatch, codes=[("L40.9", "696.1"), ("", ""), ("B07.9", "078.10")]), []
    chart = his.read_chart()
    assert chart.codes[:3] == (("L40.9", "696.1"), ("", ""), ("B07.9", "078.10"))
    his.write_codes(chart, list(zip(his.targets(chart.codes), ["I10", "E11.9"], strict=False)), done)
    assert hospital.shown == ["L40.9", "I10", "B07.9", "E11.9", "", ""] and done == ["I10", "E11.9"]


def test_the_ledger_only_gets_codes(monkeypatch):
    hospital = Hospital(monkeypatch, texts=("王小明 chart 1234567 HTN", "", ""))
    his.write_codes(his.read_chart(), [(0, "I10")], [])
    (_where, fields), = hospital.ledger
    assert fields["value"].to_payload() == Code("ICD-10", "I10").to_payload() and "violation" not in str(fields["value"].to_payload())
    assert "王小明" not in str(hospital.ledger) and "1234567" not in str(hospital.ledger)


@pytest.mark.parametrize("inside", ["A123456789", "王小明", "12345678"])
def test_unlikely_contents_mean_the_wrong_field(monkeypatch, inside):
    hospital = Hospital(monkeypatch, codes=[(inside, "")])
    with pytest.raises(Stopped) as stopped:
        his.read_chart()
    assert hospital.typed == [] and inside not in str(stopped.value) and inside not in str(hospital.ledger)


def test_a_different_patient_stops_before_the_next_cell(monkeypatch):
    hospital, done = Hospital(monkeypatch, texts=("HTN", "", "")), []
    chart = his.read_chart()
    hospital.enter_works = lambda: hospital.text.update({hospital.memos[0].hwnd: "gout"}) or True
    with pytest.raises(Stopped, match="換了病人"):
        his.write_codes(chart, [(0, "I10"), (1, "E11.9")], done)
    assert hospital.typed == ["I10"]


def test_nothing_more_is_typed_when_the_icd9_does_not_appear(monkeypatch):
    hospital, done = Hospital(monkeypatch), []
    hospital.enter_works = lambda: False
    with pytest.raises(Stopped, match="沒有帶出"):
        his.write_codes(his.read_chart(), [(0, "I10"), (1, "E11.9")], done)
    assert hospital.typed == ["I10"] and done == []


def test_tab_is_tried_when_enter_does_nothing_but_only_inside_the_cell(monkeypatch):
    hospital, pressed = Hospital(monkeypatch), []
    hospital.enter_works = lambda: False
    hospital.focus = hospital.pairs[0].icd10.hwnd

    def press(key):
        pressed.append(key)
        hospital.text[hospital.pairs[0].icd9.hwnd] = "401.9"

    monkeypatch.setattr(his.hotkey_modules, "pyautogui", SimpleNamespace(press=press), raising=False)
    done: list[str] = []
    his.write_codes(his.read_chart(), [(0, "I10")], done)
    assert pressed == ["tab"] and done == ["I10"]


def test_a_misread_cell_stops_before_enter(monkeypatch):
    hospital = Hospital(monkeypatch)
    hospital.after_typing = lambda: hospital.text.update({hospital.pairs[0].icd10.hwnd: "I1"})
    hospital.enter_works = lambda: pytest.fail("不應該按 Enter")
    with pytest.raises(Stopped, match="不一樣"):
        his.write_codes(his.read_chart(), [(0, "I10")], [])


def test_the_mouse_is_left_alone_unless_the_cell_cannot_be_reached(monkeypatch):
    for reachable in (True, False):
        hospital = Hospital(monkeypatch)
        hospital.reachable = reachable
        his.write_codes(his.read_chart(), [(0, "I10")], [])
        assert hospital.shown[0] == "I10" and hospital.typed == ["I10"] and bool(hospital.clicked) is not reachable


def test_a_covered_row_is_not_touched(monkeypatch):
    hospital = Hospital(monkeypatch)
    hospital.reachable = False
    monkeypatch.setattr(his, "_replace_edit_text", lambda *_a, **_k: False)      # 點不到
    with pytest.raises(Stopped, match="擋住"):
        his.write_codes(his.read_chart(), [(0, "I10"), (1, "E11.9")], [])
    assert hospital.typed == []


# ── 一律先勾選再輸入 ────────────────────────────────────────
def _ticked(rows, ticks):
    return [row._replace(ticked=tick) for row, tick in zip(rows, ticks, strict=True)]


def _ticks(window):
    return [row.ticked for row in window.answer]


class App(fill.DiagnosisFillMixin):
    def __init__(self, reader, answer=None):
        self._note_reader, self.answer, self.asked, self.notices = reader, answer, [], []
        self.threshold_settings = {}

    def _whole_book(self):
        return None

    def _show_notice(self, title, message="", level="info", auto_close_ms=4000):
        self.notices.append((title, message, level))

    def _ask_which(self, rows, note, open_old=False):
        self.asked.append(rows)
        self.open_old = open_old
        self.notes = [*getattr(self, "notes", []), note]
        return _ticked(rows, self.answer(rows)) if self.answer else None


def test_the_ticked_ones_go_in_after_asking(monkeypatch, reader):
    hospital = Hospital(monkeypatch, texts=("HTN, ESRD, DM", "A: eczema", ""), codes=[("L40.9", "696.1")])

    def answer(rows):
        assert hospital.typed == []                                           # 還沒勾選之前什麼都不打
        return [row.code != "N18.6" for row in rows]

    app = App(reader, answer)
    assert app._fill_diagnoses_now() is True
    assert [(row.code, row.name) for row in app.asked[0]][:2] == [("L40.9", "乾癬"), ("L30.9", "皮膚炎")]
    assert hospital.shown == ["L40.9", "L30.9", "I12.0", "E11.22", "", ""]
    assert app.notices == []                   # 醫師剛剛才自己勾的，不必再跳提示
    # 先勾好的留下幾個、取消幾個（取消的 N18.6 本來就沒有先勾，不算）
    assert set(diagnosis_kept.load(get_conf_path(App.KEPT_FILE)).values()) == {(1, 0)}


def test_the_cells_end_up_exactly_as_ticked(monkeypatch, reader):
    """六格都滿、勾三個新的：換掉沒勾的那三格，最後診斷欄和勾選的一樣。"""
    was = [("L90.5", "709.2"), ("L70.8", "706.1"), ("L25.9", "692.9"), ("B35.3", "110.4"), ("L50.9", "708.9"), ("L70.0", "706.1")]
    hospital = Hospital(monkeypatch, texts=("HTN, ESRD, DM", "A: eczema", ""), codes=was)
    app = App(reader, lambda rows: [row.place in (0, 1, 2) or row.code in ("L30.9", "I12.0", "E11.22") for row in rows])
    assert app._fill_diagnoses_now() is True and app.notices == []
    assert sorted(hospital.shown) == sorted(row.code for row in _ticked(app.asked[0], app.answer(app.asked[0])) if row.ticked) and len(hospital.typed) == 3


def test_a_code_the_hospital_took_away_again_is_reported(monkeypatch, reader):
    hospital = Hospital(monkeypatch, texts=("", "A: eczema", ""), codes=[("L40.9", "696.1")])
    settled = his._settle

    def taken_away(field):
        settled(field)
        hospital.text[field] = ""

    monkeypatch.setattr(his, "_settle", taken_away)
    app = App(reader, lambda rows: [True for _row in rows])
    assert app._fill_diagnoses_now() is False and "L30.9" in app.notices[0][1]


def test_cancelling_changes_nothing(monkeypatch, reader):
    hospital = Hospital(monkeypatch, texts=("HTN", "", ""))
    app = App(reader)
    assert app._fill_diagnoses_now() is True and len(app.asked) == 1
    assert hospital.typed == [] and app.notices == []


def test_five_are_ticked_beforehand_starting_with_what_was_there(monkeypatch, reader):
    Hospital(monkeypatch, texts=("HTN, ESRD, DM, gout, asthma", "", ""), codes=[("L40.9", "696.1"), ("B07.9", "078.10")])
    app = App(reader)
    app._fill_diagnoses_now()
    rows, = app.asked
    assert [(row.code, row.ticked) for row in rows] == [("L40.9", True), ("B07.9", True), ("I12.0", True), ("E11.22", True), ("N18.6", True),
                                                       ("M10.9", False), ("J45.909", False)]


def test_names_of_rare_and_unknown_codes_do_not_break_the_list(reader):
    names = reader.names(["L40.9", "S82.899A", "Z99.999", ""])
    assert names["L40.9"] == "乾癬" and names["S82.899A"] and names["Z99.999"] == names[""] == ""


def test_what_was_not_ticked_is_replaced_before_empty_cells_are_used():
    now = [("L40.9", "696.1"), ("B07.9", "078.10"), ("L20.9", "691.8"), ("I10", "401.9"), ("", ""), ("", "")]
    found = [SimpleNamespace(code=code, name="", text="", unsure=False, spare=False, problem=0, when="", better=None, against="", plain=None) for code in ("E11.9", "M10.9", "N18.6")]
    rows = fill.options(now, found, lambda _code: "")
    assert fill.plan(now, _ticked(rows, [True, True, False, True, True, True, False])) == [(2, "E11.9"), (4, "M10.9")]
    assert fill.plan(now, _ticked(rows, [True, False, True, True, True, True, True])) == [(1, "E11.9"), (4, "M10.9"), (5, "N18.6")]
    assert fill.plan(now, _ticked(rows, [True] * 6 + [False])) == [(4, "E11.9"), (5, "M10.9")]        # 放得下：原有的都不動


def test_problems_are_explained_and_reported_as_unfinished(monkeypatch, reader):
    hospital, app = Hospital(monkeypatch, texts=("HTN", "", "")), App(reader)
    hospital.main = 0
    assert app._fill_diagnoses_now() is False
    assert app.notices[0][0] == "沒有帶入診斷碼" and app.notices[0][2] == "warn"


def test_an_unexpected_error_is_said_out_loud(monkeypatch, reader, caplog):
    """人在醫院系統裡看不到主程式：不跳提示會以為沒按到。病歷的字不可以進紀錄。"""
    Hospital(monkeypatch, texts=("HTN", "", ""))
    app = App(reader)
    monkeypatch.setattr(app, "_decide", lambda *_a: (_ for _ in ()).throw(ValueError("HTN 病歷原文")))
    assert app._fill_diagnoses_now() is False
    assert app.notices[-1][0] == "帶入診斷碼出了問題" and app.notices[-1][2] == "warn"
    assert "ValueError" in caplog.text and "病歷原文" not in caplog.text


def test_f12_is_passed_on_with_what_was_already_typed(monkeypatch, reader):
    hospital, app = Hospital(monkeypatch, texts=("HTN, DM", "", "")), App(reader, lambda rows: [True] * len(rows))

    def stop():
        if len(hospital.typed) == 2:
            raise SubsystemInterrupted("F12")

    hospital.after_typing = stop
    with pytest.raises(SubsystemInterrupted):
        app._fill_diagnoses_now()
    assert "已輸入：I10" in app.notices[0][1]


def test_an_old_diagnosis_is_explained_and_left_to_the_physician(monkeypatch, reader):
    hospital, app = Hospital(monkeypatch, texts=("", "(2020/1/17) A: Prurigo nodularis", "")), App(reader)
    assert app._fill_diagnoses_now() is True and hospital.typed == []
    assert app.notes[0][0] == "近三個月的病歷裡沒有找到診斷" and app.open_old and "點開" not in app.notes[0][1] and [(row.code, row.ticked) for row in app.asked[0]] == [("L28.1", False)]


@pytest.mark.parametrize("texts, have, opened, title", [
    (("DM, HTN", "(2020/1/17) A: Prurigo nodularis", ""), [], True, ""),                                    # 慢性病每次都有，不算近三個月的診斷
    (("DM", "(2020/1/17) A: Prurigo nodularis", ""), [("E11.9", "250.00")], True, "近三個月沒有找到皮膚科診斷"),
    (("", "(2020/1/17) A: Prurigo nodularis (2099/1/1)", ""), [("L30.9", "692.9")], True, "近三個月的病歷裡沒有找到診斷"),
    (("", "(2020/1/17) A: Prurigo nodularis", "r/o scabies"), [], False, ""),
    (("", "(2020/1/17) A: Prurigo nodularis", "r/o scabies"), [("B86", "133.0")], False, "近三個月的診斷都已經輸入了"),      # 有診斷，只是輸入過了
    (("", "A: scabies", ""), [], False, "")])
def test_old_diagnoses_are_listed_at_once_only_when_nothing_is_recent(monkeypatch, reader, texts, have, opened, title):
    """使用者 2026-12-25：近三個月完全沒有診斷，要讓「超過三個月的診斷」自動展開。"""
    hospital, app = Hospital(monkeypatch, texts=texts, codes=have), App(reader)
    assert app._fill_diagnoses_now() is True and hospital.typed == []
    assert (app.open_old, app.notes[0][0]) == (opened, title)
    assert ("點開" in app.notes[0][1]) is bool(title and not opened)
    assert not any(row.ticked for row in app.asked[0] if row.code == "L28.1")


def test_nothing_new_says_so(monkeypatch, reader):
    hospital, app = Hospital(monkeypatch, texts=("Psoriasis", "", ""), codes=[("L40.9", "696.1")]), App(reader)
    assert app._fill_diagnoses_now() is True and hospital.typed == []
    assert app.notes[0][0] == "病歷裡的診斷都已經輸入了" and app.notices == []


def test_urticaria_already_entered_is_not_reported_as_missing(monkeypatch, reader):
    texts = ("[115/12/23] wheal-like lesions off and on", "[115/12/23] r/o urticaria", "medication")
    app = App(reader)
    Hospital(monkeypatch, texts=texts, codes=[("L50.9", "708.9")])
    app._fill_diagnoses_now()
    Hospital(monkeypatch, texts=("cough", "", ""))
    app._fill_diagnoses_now()
    assert [title for title, _text in app.notes] == ["病歷裡的診斷都已經輸入了", "病歷裡沒有找到診斷"]


# ── 視窗 ───────────────────────────────────────────────────────────
def _rows(count, ticked=5, existing=0):
    return [fill.Option(f"L{n}0", "測試診斷", "", n if n < existing else None, n < ticked) for n in range(count)]


def test_existing_codes_can_only_be_given_up_when_six_cells_are_not_enough(tk_root):
    roomy = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(6, existing=2))
    crowded = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(7, existing=2))
    assert [box.instate(["disabled"]) for box in roomy._boxes[:3]] == [True, True, False]
    assert not any(box.instate(["disabled"]) for box in crowded._boxes[:3])
    roomy.close()
    crowded.close()


def test_a_new_diagnosis_takes_the_place_of_the_last_existing_one(tk_root):
    """原有 4 個再勾 3 個：最後面的原有診斷讓位，新的三個都進得去；取消新的，原有的就回來。"""
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), [row._replace(group=fill.EXISTING if row.place is not None else "問題 1") for row in _rows(8, ticked=4, existing=4)])
    for n in (4, 5, 6):
        window._boxes[n].invoke()
    assert [tick.get() for tick in window._ticks] == [True, True, True, False, True, True, True, False]
    changes = [str(cell.change.cget("text")) for cell in window._six.cells]
    assert changes == ["", "", "", "取代\u00a0測試診斷 L30", "新增", "新增"] and str(window._enter.cget("text")) == "帶入 3 個，換掉 1 個"
    window._boxes[6].invoke()
    assert window._ticks[3].get() and not window._six.cells[3].change.cget("text")
    window._boxes[6].invoke()
    window._boxes[1].invoke()                               # 想換掉的是第二個：取消它，第四個就回來
    assert [tick.get() for tick in window._ticks[:4]] == [True, False, True, True]
    window._accept()
    cells = [(row.code, "1") for row in window.answer[:4]] + [("", "")] * 2
    assert fill.plan(cells, window.answer) == [(1, "L40"), (4, "L50"), (5, "L60")]


def test_a_searched_diagnosis_goes_in_even_when_all_six_cells_are_taken(tk_root, book):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), [row._replace(group=fill.EXISTING) for row in _rows(6, ticked=6, existing=6)], Search(book))
    for code in ("L30.9", "L40.9", "B35.3", "L80", "L63.9", "L70.0"):
        window._add(code, "")
    assert not any(tick.get() for tick in window._ticks[:6]) and all(tick.get() for tick in window._ticks[6:])
    window._add("L82.1", "")
    assert "先取消一個" in window._total.cget("text") and len(window._rows) == 12
    window.close()


def test_earlier_problems_are_folded_only_when_the_list_is_long(tk_root):
    def look(early):
        rows = ([fill.Option("I10", "", "HTN", None, True, fill.OTHERS)] + [fill.Option(f"L0{n}", "", "", None, n == 0, "問題 1", fill.LATEST) for n in range(4)]
                + [fill.Option(f"L1{n}", "", "", None, False, f"問題 {n + 2}", "2026/11/02") for n in range(early)])
        window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows)
        tk_root.update_idletasks()
        return window, [bool(box.master.winfo_manager()) for box in window._boxes]

    short, seen = look(2)
    assert all(seen)
    long, seen = look(4)
    assert seen == [True] * 5 + [False] * 4
    fold, = [child for child in long._boxes[8].master.master.winfo_children() if child.winfo_class() == "TButton"]
    fold.invoke()
    assert all(box.master.winfo_manager() for box in long._boxes) and not fold.winfo_manager()
    long._boxes[8].invoke()
    long._accept()
    assert _ticks(long) == [True, True] + [False] * 6 + [True]
    short.close()


def test_a_long_list_scrolls_instead_of_leaving_the_screen(tk_root):
    fonts = theme.Fonts(tk_root)
    long = fill.Chooser(tk_root, fonts, _rows(40))
    tk_root.update_idletasks()
    assert long.window.winfo_reqheight() < fonts.px(34) * long.SHOWN + fonts.px(180) and len(long._boxes) == 40
    long._boxes[4].invoke()
    long._boxes[39].invoke()
    long._accept()
    assert _ticks(long)[39] is True and sum(_ticks(long)) == 5


def test_nothing_new_ticked_cannot_be_confirmed(tk_root):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(3, ticked=2, existing=2))
    window._accept()
    assert window._enter.instate(["disabled"]) and not window.closed.is_set()
    window._boxes[2].invoke()
    assert window._enter.instate(["!disabled"])
    window.close()


def test_the_seventh_cannot_be_ticked(tk_root):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(8))
    window._boxes[5].invoke()
    assert window._total.cget("text").startswith("已經勾滿 6 個") and window._boxes[6].instate(["disabled"])
    window._boxes[0].invoke()
    assert window._boxes[6].instate(["!disabled"])
    window._accept()
    assert _ticks(window) == [False, True, True, True, True, True, False, False] and window.closed.is_set()


def test_closing_the_window_changes_nothing(tk_root):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(6))
    window.close()
    assert window.answer is None and window.closed.is_set()


@pytest.fixture
def searching(tk_root, book):
    """有搜尋欄的視窗：六列，勾了五個。"""
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _rows(6), Search(book))
    yield window
    window.close()


def _key(window, letter, widget=None, state=0):
    window._typed(SimpleNamespace(char=letter, widget=widget or window.window, state=state))


def _look(window, text):
    window._search.text.set(text)
    window._search._look()
    return window._search._names


def test_number_keys_tick_the_row_with_that_number(searching):
    assert [str(box.cget("text")) for box in searching._boxes] == list("123456")
    _key(searching, "6")
    _key(searching, "1")
    _key(searching, "9")                                # 沒有這一列
    _key(searching, "2", state=4)                       # Ctrl+2 不是勾選
    searching._accept()
    assert _ticks(searching) == [False, True, True, True, True, True]


def test_folded_rows_are_numbered_only_after_they_are_shown(tk_root):
    rows = ([fill.Option(f"L0{n}", "", "", None, n == 0, "問題 1", fill.LATEST) for n in range(4)]
            + [fill.Option(f"L1{n}", "", "", None, False, f"問題 {n + 2}", "2026/11/02") for n in range(4)])
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows)
    assert [str(box.cget("text")) for box in window._boxes] == ["1", "2", "3", "4", "", "", "", ""]
    fold, = [child for child in window._boxes[7].master.master.winfo_children() if child.winfo_class() == "TButton"]
    fold.invoke()
    assert [str(box.cget("text")) for box in window._boxes] == list("12345678")
    window.close()


def test_letters_start_a_search_and_enter_adds_the_first_one(searching):
    _key(searching, "e")
    assert searching._search.busy and searching.answer is None
    assert "L30.9" == _look(searching, "eczema")[0]
    searching._search.take()
    assert not searching._search.busy and not searching.closed.is_set()              # 只是加入，還沒帶入
    searching._accept()
    assert searching.answer[-1][:2] == ("L30.9", "皮膚炎") and searching.answer[-1].ticked
    assert fill.plan([("", "")] * 6, searching.answer)[-1] == (5, "L30.9")


def test_digits_typed_in_the_search_field_are_not_ticks(searching):
    _key(searching, "1", widget=searching._search.entry)
    assert searching._ticks[0].get()


def test_a_seventh_diagnosis_is_refused_with_an_explanation(searching):
    searching._add("L30.9", "皮膚炎")
    searching._add("I10", "高血壓")
    assert "先取消一個" in searching._total.cget("text") and len(searching._rows) == 7


def test_a_listed_diagnosis_that_does_not_fit_is_refused_with_an_explanation(tk_root, book):
    """六個新的都勾著，再搜尋清單裡沒勾的那一個：要說明，不可以默默不勾；讓位的原有診斷也要記得。"""
    new = [fill.Option(code, "", code, None, True, "", "") for code in ("L70.0", "L82.1", "B07.9", "L20.9", "L40.0", "L50.9")]
    rows = [fill.Option("I10", "高血壓", "HTN", 0, False, "", ""), *new, fill.Option("E11.9", "糖尿病", "DM", None, False, "", "")]
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows, Search(book))
    window._gave_way.append(0)
    for code in ("I10", "E11.9"):
        window._add(code, "")
        assert "先取消一個" in window._total.cget("text") and code in window._total.cget("text")
        assert [row.code for row, tick in zip(window._rows, window._ticks, strict=True) if tick.get()] == [one.code for one in new]
    window._ticks[1].set(False)
    window._tick(1)
    assert window._ticks[0].get()                                    # 空出來了，原有的勾回去
    window.window.destroy()


def test_a_diagnosis_already_listed_is_ticked_instead_of_listed_twice(searching):
    searching._add("L50", "")
    assert searching._ticks[5].get() and len(searching._rows) == 6
    searching._add("L50", "")
    assert "已經勾了" in searching._total.cget("text")


def test_a_diagnosis_divided_by_site_lists_its_codes_first(searching, book):
    group = next(name for name in _look(searching, "burn") if name[0] == "@")
    searching._search._take(searching._search._names.index(group))
    codes = searching._search._names
    assert codes and all(code in book.row for code in codes) and len(searching._rows) == 6
    assert _look(searching, searching._search.text.get() + "右腳")                   # 接著打部位可以縮小


def test_codes_without_a_current_icd10_cannot_be_added(searching):
    assert not any(name.startswith("~") for name in _look(searching, "e850"))


def test_a_search_works_when_nothing_was_found_in_the_notes(tk_root, book):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), [], Search(book), ("病歷裡沒有找到診斷", ""))
    assert window._enter.instate(["disabled"])
    _look(window, "psoriasis")
    window._search.take()
    window._accept()
    assert [row.code for row in window.answer] == ["L40.9"]


def test_the_button_sits_on_the_title_bar_and_only_there_when_wanted(tk_root):
    pressed: list[int] = []
    shown = ClinicFloatingWindow(tk_root, geometry=f"{ClinicFloatingWindow._MIN_W}x300+0+0", on_diagnoses=lambda: pressed.append(1))
    plain = ClinicFloatingWindow(tk_root)
    try:
        shown.win.update_idletasks()
        labels = {child.cget("text"): child for child in shown.win.winfo_children()[0].winfo_children()}
        button = labels["帶入診斷碼"]
        gaps = sum(sum(pad) if isinstance(pad := w.pack_info()["padx"], tuple) else 2 * int(pad) for w in labels.values())
        assert sum(w.winfo_reqwidth() for w in labels.values()) + gaps + 2 <= ClinicFloatingWindow._MIN_W              # 最窄時也放得下
        shown._pressed_diagnoses(button, SimpleNamespace(x=3, y=3))
        shown._pressed_diagnoses(button, SimpleNamespace(x=-20, y=3))
        assert pressed == [1]
        assert "帶入診斷碼" not in [child.cget("text") for child in plain.win.winfo_children()[0].winfo_children()]
    finally:
        shown.destroy()
        plain.destroy()


def test_the_code_book_is_prepared_once_even_if_the_button_is_pressed_early(monkeypatch):
    """F7 視窗開著時先在背景準備；還沒好就按按鈕也只做一次。"""
    made = []

    class _Slow:
        def __init__(self, _book):
            time.sleep(0.05)
            made.append(self)

        def warm_up(self, _enough):
            pass

    monkeypatch.setattr("dxcodes.saved.reader", _Slow)
    window = type("_App", (fill.DiagnosisFillMixin,), {"_used_here": lambda _self: True})()
    window._prepare_diagnoses()
    assert window._reader() is window._reader() is made[0] and len(made) == 1
    window._prepare_diagnoses()
    assert len(made) == 1


# ── 右邊的六格 ───────────────────────────────────────────────────
def _shown(window):
    return [str(cell.code.cget("text")) for cell in window._six.cells]


def _with_names(count, ticked, existing):
    return [row._replace(name=f"病名{n}", group=fill.EXISTING if row.place is not None else "問題 1") for n, row in enumerate(_rows(count, ticked=ticked, existing=existing))]


@pytest.mark.parametrize("existing, new", [(0, 4), (2, 7), (4, 3), (6, 2), (6, 8)])
def test_the_six_cells_show_exactly_what_will_be_typed(tk_root, existing, new):
    """隨便按幾十次：右邊的六格，和按「帶入」後真正會打進去的永遠一樣。"""
    rng, rows = random.Random(existing * 10 + new), _with_names(existing + new, existing, existing)
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), rows)
    for _ in range(40):
        if existing and rng.random() < 0.4:
            window._swap(rng.randrange(6))
        else:
            window._boxes[rng.randrange(len(rows))].invoke()
        cells = [(rows[n].code, "") if n < existing else ("", "") for n in range(6)]
        after = [code for code, _old in cells]
        steps = fill.plan(cells, [row._replace(ticked=tick.get()) for row, tick in zip(rows, window._ticks, strict=True)])
        for place, code in steps:
            after[place] = code
        assert _shown(window) == after
        assert str(window._enter.cget("text")).startswith(f"帶入 {len(steps)} 個" if steps else "帶入")
    window.close()


@pytest.mark.parametrize("new", [1, 4])
def test_the_six_cells_stay_right_after_a_finer_choice(tk_root, new):
    """選細過的原有診斷又取消、又被換掉：畫面、「換掉幾個」和真正打進去的還是一樣。"""
    codes = [("L30.9", "皮膚炎"), ("J45.909", "氣喘"), ("N18.9", "慢性腎臟病"), ("L40.9", "乾癬"), ("M10.9", "痛風"), ("B02.9", "帶狀疱疹")]
    rows = [fill.Option(code, name, "", k, True, fill.EXISTING) for k, (code, name) in enumerate(codes)]
    rows += [fill.Option(f"L7{n}.0", f"新的{n}", "x", None, False, "問題 1") for n in range(new)]
    window, rng = fill.Chooser(tk_root, theme.Fonts(tk_root), rows, finer=Finer(Book())), random.Random(new)
    seen = set()
    for _ in range(60):
        if rng.random() < 0.4:
            k = rng.randrange(6)
            if window._cell_words[k].winfo_manager():
                window._cell_words[k].invoke()                              # 「再選細一點」或「改回」
                while window._panel:
                    window._panel[1].choose(1)
        elif rng.random() < 0.6:
            window._swap(rng.randrange(6))
        else:
            window._boxes[6 + rng.randrange(new)].invoke()
        now = [row._replace(ticked=tick.get()) for row, tick in zip(window._rows, window._ticks, strict=True)]
        after, out = [code for code, _name in codes], 0
        for place, code in fill.plan([(code, "") for code, _name in codes], now):
            after[place] = code
            out += not now[place].ticked
        cells = window._six.cells
        assert _shown(window) == after
        assert ("換掉" in window._enter.cget("text")) == bool(out) and (not out or f"換掉 {out} 個" in window._enter.cget("text"))
        for k, (code, name) in enumerate(codes):
            change = str(cells[k].change.cget("text"))
            if now[k].ticked:
                assert change == ""
            elif after[k] == code:
                assert (change, cells[k].name.main.cget("text"), cells[k].name.small.cget("text")) == ("勾新的就換這格", window._english(code), name)
            else:
                assert change == f"取代\u00a0{name} {code}"
            seen.add((now[k].ticked, bool(now[k].was), after[k] == code))
    assert {(False, True, True), (False, True, False)} <= seen              # 兩種情形都真的遇到了
    window.close()


def test_another_cell_can_give_way_with_a_click_or_ctrl_and_its_number(tk_root):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _with_names(8, 6, 6))
    window._cell_key(SimpleNamespace(keysym="3"))               # 還沒勾新的：先取消第 3 格，勾了新的就換這一格
    assert str(window._six.cells[2].change.cget("text")) == "勾新的就換這格"
    window._cell_key(SimpleNamespace(keysym="3"))
    window._boxes[6].invoke()
    assert _shown(window) == ["L00", "L10", "L20", "L30", "L40", "L60"]
    window._six.cells[2].press.invoke()                         # 「換這格」
    assert _shown(window) == ["L00", "L10", "L60", "L30", "L40", "L50"]
    window._cell_key(SimpleNamespace(keysym="3"))               # 「留原來的」：改由最後一格讓位
    assert _shown(window) == ["L00", "L10", "L20", "L30", "L40", "L60"]
    window.close()


def test_cells_cannot_be_given_up_while_everything_fits(tk_root):
    window = fill.Chooser(tk_root, theme.Fonts(tk_root), _with_names(4, 3, 3))
    for k in range(6):
        window._swap(k)
    window._boxes[3].invoke()
    assert _shown(window) == ["L00", "L10", "L20", "L30", "", ""]
    assert not any(cell.press.cget("text") for cell in window._six.cells)
    window.close()
