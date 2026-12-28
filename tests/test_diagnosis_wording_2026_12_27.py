"""2026-12-27：同一個診斷換個寫法，代碼不能變；r/o 和這一次沒寫到的過去病史列出、不先勾。內容都是編的。"""
from datetime import date

import pytest

from dxcodes.book import Book
from dxcodes.notes import Reader
from main_window import diagnosis_fill as fill

TODAY = date(2026, 12, 27)


@pytest.fixture(scope="module")
def reader():
    return Reader(Book())


def _ticked(reader, plan, history="", have=()):
    return {one.code for one in reader.sort_out(history, "", plan, have, today=TODAY).found if not one.spare}


def _listed(reader, plan, history="", have=()):
    return {one.code for one in reader.sort_out(history, "", plan, have, today=TODAY).found if one.spare}


@pytest.mark.parametrize("number", ["", "1. ", "1) ", "2.", "#1 ", "# 1 ", "(1) ", "1、", "1）", "A: 1. ", "A: 1、", "Imp: #2 "])
@pytest.mark.parametrize("said, code", [("DM type 2", "E11.9"), ("CKD stage 4", "N18.4"), ("CKD 5", "N18.5"), ("psoriasis", "L40.9"), ("CIN 3", "D06.9")])
def test_an_item_number_is_not_a_type_or_a_stage(reader, number, said, code):
    assert _ticked(reader, number + said) == {code}


@pytest.mark.parametrize("plan, codes", [
    ("1. DM type 2 2. CKD stage 4", "E11.22 N18.4"), ("1、DM type 2 2、CKD stage 4", "E11.22 N18.4"), ("DM type 1. HTN", "E10.9 I10"), ("CKD 3、HTN", "N18.30 I12.9"), ("CKD stage 3. HTN", "N18.30 I12.9"),
    ("1. psoriasis 2. tinea pedis 3. CKD stage 4", "L40.9 B35.3 N18.4"),
])
def test_numbers_that_belong_to_the_diagnosis_stay_with_it(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


@pytest.mark.parametrize("plan, codes", [
    ("尋麻疹", "L50.9"), ("麻疹", "B05.9"), ("異味皮膚炎", "L20.9"), ("天泡瘡", "L10.9"), ("皮蛇後神經痛", "B02.29"), ("乾燥性濕疹", "L30.8"), ("herpes zoster, disseminated", "B02.7"),
])
def test_common_misspellings_and_everyday_names(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


@pytest.mark.parametrize("plan, codes", [
    ("DM foot ulcer, right heel", "E11.621 L97.419"), ("DM foot ulcer, left midfoot", "E11.621 L97.429"), ("糖尿病足潰瘍 右足跟", "E11.621 L97.419"), ("DM foot ulcer, left big toe", "E11.621 L97.529"), ("DM foot ulcer", "E11.621"),
    ("foot ulcer, right heel", "L97.419"), ("足潰瘍 右足跟", "L97.419"), ("foot ulcer, right", "L97.519"), ("toe ulcer, left", "L97.529"),
    ("腳潰瘍 右腳跟", "L97.419"), ("糖尿病腳潰瘍 右腳跟", "E11.621 L97.419"), ("feet ulcer, right heel", "L97.419"),
])
def test_the_heel_has_its_own_ulcer_code(reader, plan, codes):
    assert _ticked(reader, plan) == set(codes.split())


def test_a_denial_ends_where_the_patient_does_have_something(reader):
    assert _ticked(reader, "", "否認糖尿病，有高血壓") == {"I10"} and "E11.9" in {one.code for one in reader.sort_out("否認糖尿病，有高血壓", today=TODAY).denied}
    assert _ticked(reader, "", "denies DM, has HTN") == {"I10"}
    assert not _ticked(reader, "", "denies DM, HTN")


@pytest.mark.parametrize("first, second", [("{}) ", " "), ("{}、", " "), ("{}）", "\n"), ("({}) ", " "), ("({})", "\n"), ("（{}）", " "), ("#{} ", "\n"), ("# {} ", " ")])
@pytest.mark.parametrize("head", ["", "A: ", "R/O: ", "疑似 ", "Imp: "])
@pytest.mark.parametrize("one, two", [("scabies", "eczema"), ("nevus", "callus"), ("乾癬", "疑似濕疹"), ("CKD stage 4", "DM type 2"), ("wart, R hand", "no DM")])
def test_every_way_to_number_a_list_reads_the_same(reader, first, second, head, one, two):
    def read(mark, gap, field):
        note = f"{head}{mark.format(1)}{one}{gap}{mark.format(2)}{two}"
        reading = reader.sort_out("", *((note, "") if field == "signs" else ("", note)), today=TODAY)
        return [(row.code, row.spare, row.unsure) for row in reading.found], {row.code for row in reading.doubtful}, {row.code for row in reading.denied}
    for field in ("signs", "plan"):
        assert read(first, second, field) == read("{}. ", second, field)


@pytest.mark.parametrize("plan, code", [("BCC #2 nose", "C44.311"), ("wart #1 on R hand", "B07.9"), ("縫線 (2) nylon, eczema", "L30.9")])
def test_a_number_inside_a_sentence_is_not_an_item(reader, plan, code):
    assert _ticked(reader, plan) == {code}


# ── 使用者 2026-12-27：r/o 和無關的過去病史，列出但不先勾 ──
@pytest.mark.parametrize("plan, code", [("r/o scabies", "B86"), ("r/o melanoma, right sole", "C43.71"), ("suspected syphilis", "A53.9")])
def test_a_suspected_diagnosis_is_listed_and_not_ticked(reader, plan, code):
    assert not _ticked(reader, plan) and _listed(reader, plan) == {code}


@pytest.mark.parametrize("history, plan, ticked, listed", [
    ("PH: DM, HTN", "eczema", "L30.9", "E11.9 I10"), ("PH: lung cancer", "paronychia", "L03.019", "C34.90"), ("PH: DM, HTN", "r/o scabies", "", "B86 E11.9 I10"),
    ("PH: DM", "foot ulcer, right heel", "E11.621 L97.419", ""),                                          # 和這一次的診斷合成一個代碼：有關
    ("PH: CKD stage 3", "HTN", "I12.9 N18.30", ""), ("HTN, DM", "1. HTN 2. DM", "I10 E11.9", ""),       # 這一次的診斷寫到了
    ("PH: DM, HTN, lung cancer", "SLE", "M32.9", "E11.9 I10 C34.90"), ("PH: DM, HTN, lung cancer", "HTN", "I10", "E11.9 C34.90"),      # 這一次的診斷不屬於皮膚科也一樣
    ("(2025/05/01) A: HTN, DM", "(2026/12/20) eczema", "L30.9", "I10 E11.9"), ("", "(2026/10/01) HTN\n(2026/12/20) eczema", "L30.9", "I10"),       # 以前那一次的診斷欄不算這一次
    ("PH: CKD stage 3, CHF", "eczema, DM", "L30.9 N18.30 E11.22", "I50.9"), ("PH: CKD stage 3, CHF", "eczema, HTN", "L30.9 N18.30 I50.9 I13.0", ""),
    ("2026/10/10 photodermatitis, face\n2026/12/12 SLE, HCQ", "", "M32.9", "L56.8"), ("2026/12/12 dermatomyositis, HTN", "wart", "M33.90 B07.9", "I10"), ("PH: SLE", "wart", "B07.9", "M32.9"),
    ("PH: CKD stage 3", "CKD stage 4", "N18.4", ""), ("PH: CKD stage 3", "eczema, CKD stage 4", "L30.9 N18.4", ""),       # 這一次寫的期別優先
    ("PH: CKD stage 3, HTN, DM", "eczema, CKD stage 4", "L30.9 N18.4 I12.9 E11.22", ""), ("(2026/10/01) CKD stage 3\n(2026/12/20) CKD stage 4", "eczema", "L30.9", "N18.4"),
    ("PH: lung cancer, R", "eczema, lung cancer, L", "L30.9 C34.92", "C34.91"),
    ("(2026/10/01) A: HTN\n(2026/12/20) SLE", "", "M32.9", "I10"), ("(2026/10/01) A: HTN\n(2026/12/20) SLE", "A: wart", "M32.9 B07.9", "I10"),
    ("PH: HTN, DM, gout", "A: eczema\nP: refer for DM", "L30.9 E11.9", "I10 M10.9"), ("PH: HTN, DM", "A: eczema\nPlan: 1. HTN: amlodipine 2. moisturizer", "L30.9 I10", "E11.9"),      # 處置寫到的
    ("PH: HTN, DM", "A: eczema\nP: HTN control", "L30.9 I10", "E11.9"), ("", "A: eczema\nP: HTN control", "L30.9", ""), ("PH: HTN, DM", "A: eczema\nP: r/o DM", "L30.9", "E11.9 I10"),
    ("PH: DM, HTN\n(2026/10/01) A: HTN\n(2026/12/20) P: DM control", "", "E11.9", "I10"), ("PH: DM, HTN\n(2026/10/01) A: HTN, wart\n(2026/12/20) P: refer for DM", "", "B07.9 E11.9", "I10"),
    ("PH: HTN", "A: eczema\nP: r/o HTN control", "L30.9", "I10"), ("PH: HTN", "A: eczema\nP: suspected HTN, HTN med?", "L30.9", "I10"), ("PH: HTN", "A: eczema\nP: possible HTN med", "L30.9", "I10"),
    ("PH: HTN", "A: eczema\nP: change HTN med", "L30.9 I10", ""), ("PH: HTN", "A: eczema\nP: pulmonary HTN control", "L30.9", "I10"), ("PH: HTN", "A: eczema\nP: monitor BP for HTN", "L30.9 I10", ""),
    ("PH: DM, HTN", "A: eczema\nP: DM med", "L30.9 E11.9", "I10"), ("PH: DM nephropathy, HTN", "A: eczema\nTx: DM diet control", "L30.9 E11.21", "I10"), ("PH: DM", "A: eczema\nP: r/o DM, sugar control", "L30.9", "E11.9"),
    ("PH: DM, HTN", "A: eczema\nP: DM control, HTN control", "L30.9 E11.9 I10", ""), ("PH: DM, HTN", "A: eczema\nP: HTN med and DM med", "L30.9 E11.9 I10", ""),
    ("PH: DM, HTN", "A: eczema\nP: DM control, no HTN med", "L30.9 E11.9", ""), ("PH: DM, HTN", "A: eczema\nP: HTN control, r/o DM control", "L30.9 I10", "E11.9"),
    ("PH: DM, Zollinger-Ellison syndrome", "A: eczema\nP: DM med", "L30.9 E11.9", "E16.4"), ("PH: T1DM", "A: eczema\nP: DM control", "L30.9 E10.9", ""), ("PH: T1DM", "A: eczema\nP: DM control, check type I hypersensitivity", "L30.9 E10.9", ""),
    ("PH: T2DM", "A: eczema\nP: type 2 DM control", "L30.9 E11.9", ""), ("PH: T1DM", "A: eczema\nP: type 1 DM med", "L30.9 E10.9", ""), ("PH: T1DM", "A: eczema\nP: T2DM control", "L30.9", "E10.9"), ("PH: HTN", "A: eczema\nP: HTN medication refill", "L30.9 I10", ""), ("PH: DM", "A: eczema\nP: r/o DM control", "L30.9", "E11.9"), ("", "A: eczema\nP: DM control", "L30.9", ""),
    ("PH: DM", "A: eczema\nP: monitor sugar for DM (type 1)", "L30.9", "E11.9"), ("PH: T1DM", "A: eczema\nP: DM (type 2) control", "L30.9", "E10.9 E11.9"),
    ("PH: T2DM", "A: eczema\nP: DM diet control (type 1)", "L30.9", "E11.9"), ("PH: T1DM", "A: eczema\nP: DM control (type 1)", "L30.9 E10.9", ""), ("PH: T2DM", "A: eczema\nP: DM f/u, type 1", "L30.9", "E11.9"),
    ("PH: T1DM", "A: eczema\nP: DM control, type 2 reaction?", "L30.9 E10.9", ""), ("", "A: DM, type I hypersensitivity", "E11.9", ""), ("", "A: DM, type 1", "E10.9", ""), ("", "A: DM, type 1, poor control", "E10.65", ""), ("", "A: DM, type 1 without complications", "E10.9", ""),
    ("", "A: diabetes mellitus, type 1, on insulin", "E10.9", ""), ("", "A: diabetes mellitus (type 1), stable", "E10.9", ""), ("", "A: diabetes mellitus, type 2, on insulin", "E11.9", ""), ("", "A: DM, type 1 respiratory failure", "E11.9 J96.90", ""), ("", "A: DM type 2 insulin dependent", "E11.9", ""), ("", "A: insulin dependent DM, type 2", "E11.9", ""),
    ("", "A: type 2 DM, insulin dependent", "E11.9", ""), ("", "A: insulin dependent DM", "E10.9", ""), ("", "A: IDDM, type 1", "E10.9", ""), ("", "A: insulin dependent, type I 糖尿病", "E10.9", ""), ("", "A: (type 2), insulin dependent diabetes mellitus", "E11.9", ""),
    ("", "A: HAE type 1, DM", "D84.1 E11.9", ""), ("", "A: T2DM, type 1 rosacea", "E11.9 L71.9", ""), ("", "A: type 2 DM, type 1 HSV", "E11.9 B00.9", ""), ("", "A: T1DM, type 2 HSV", "E10.9 B00.9", ""),
    ("PH: HTN", "A: eczema\nP: no HTN med", "L30.9", ""), ("PH: HTN, DM", "A: eczema\nP: topical steroid", "L30.9", "I10 E11.9"),
    ("DM with nephropathy", "Dx: diabetic gangrene, R toe", "E11.52", "E11.21"), ("PH: DM nephropathy", "eczema, DM", "L30.9 E11.21", ""), ("PH: CKD stage 3", "wart, CKD", "B07.9 N18.30", ""),
    ("external hemorrhoid", "hemorrhoid", "K64.4", ""),
    ("DM, HTN f/u", "", "E11.9 I10", ""), ("DM, HTN f/u", "P: amlodipine", "E11.9 I10", ""),           # 整份只有這些：就是來看這個的
])
def test_history_is_ticked_only_when_it_belongs_to_this_visit(reader, history, plan, ticked, listed):
    assert _ticked(reader, plan, history) == set(ticked.split()) and _listed(reader, plan, history) == set(listed.split())


@pytest.mark.parametrize("mark", ["1. {} 2. {}", "(1) {} (2) {}", "1、{} 2、{}", "#1 {} #2 {}", "1) {}\n2) {}"])
@pytest.mark.parametrize("asks", ["懷疑", "疑似", "疑", "考慮", "待排除", "待查", "高度懷疑", "臨床懷疑", "鑑別診斷:", "susp.", "susp", "suspect", "suspicious of", "highly suspicious for", "R/O:", "rule out", "possible",
                                  "probable", "likely", "favor", "consider", "D/D:", "DDx", "differential diagnosis:", "Imp: possible", "r/o the following:"])
def test_a_list_under_a_doubtful_heading_is_never_ticked(reader, asks, mark):
    assert _ticked(reader, f"{asks} {mark.format('乾癬', '濕疹')}") == set()
    assert _listed(reader, f"{asks} {mark.format('乾癬', '濕疹')}") == {"L40.9", "L30.9"}
    assert _ticked(reader, f"wart, {asks} {mark.format('乾癬', '濕疹')}") <= {"B07.9"}


@pytest.mark.parametrize("doubt", ["{} suspected", "{} susp.", "{}疑似", "{} 疑似", "{}?", "r/o {}", "懷疑{}", "possible {}", "{}, possible", "{}，待排除", "suspicious of {}", "{} to be ruled out"])
@pytest.mark.parametrize("lead", ["", "A: ", "Imp: ", "(2026/12/20) ", "wart\n"])
@pytest.mark.parametrize("mark", ["1. {} 2. {}", "(1) {} (2) {}", "#1 {} #2 {}", "1. {}\n2. {}"])
def test_a_doubtful_item_does_not_touch_the_next_one(reader, doubt, lead, mark):
    ticked = _ticked(reader, lead + mark.format(doubt.format("乾癬"), "eczema"))
    assert "L30.9" in ticked and "L40.9" not in ticked
    if "possible" not in doubt:
        assert "B07.9" in _ticked(reader, lead + mark.format(f"wart, {doubt.format('乾癬')}", "eczema"))


@pytest.mark.parametrize("before", ["wart, 乾癬 suspected", "wart, 乾癬疑似", "wart, r/o 乾癬"])
def test_a_doubt_on_the_line_above_does_not_touch_the_list(reader, before):
    assert _ticked(reader, f"{before}\n1. eczema\n2. tinea pedis") == {"B07.9", "L30.9", "B35.3"}


@pytest.mark.parametrize("text", ["(2026/12/20) {}", "2026/12/20 {}", "2026/12/20\n{}"])
@pytest.mark.parametrize("mark", ["1. {} 2. {}", "(1) {} (2) {}", "1、{} 2、{}", "#1 {} #2 {}"])
def test_the_date_before_a_list_does_not_hide_its_numbers(reader, text, mark):
    assert _ticked(reader, text.format(mark.format("r/o scabies", "eczema"))) == {"L30.9"}
    assert _ticked(reader, text.format(mark.format("denied DM", "eczema"))) == {"L30.9"}


@pytest.mark.parametrize("disease, codes", [("DM", {"E11.9"}), ("HTN", {"I10"})])
@pytest.mark.parametrize("care", ["{} control", "{} f/u", "{} diet control", "keep {} med", "{} medication refill"])
def test_care_for_a_disease_is_not_a_diagnosis_of_its_own(reader, care, disease, codes):
    plan = f"A: eczema\nP: {care.format(disease)}"
    assert _ticked(reader, plan) == {"L30.9"} and _listed(reader, plan) == set()
    assert _ticked(reader, plan, f"PH: {disease}") == {"L30.9"} | codes
    if disease == "DM":
        assert _ticked(reader, plan, "PH: T1DM") == {"L30.9", "E10.9"} and _listed(reader, plan, "PH: T1DM") == set()


def test_history_beside_an_itch_in_the_signs_is_not_ticked(reader):
    found = reader.sort_out("PH: DM, HTN", "generalized pruritus", "", today=TODAY).found
    assert [(one.code, one.spare) for one in found] == [("E11.9", True), ("I10", True), ("L29.9", False)]


def test_what_is_already_in_the_row_stays_ticked(reader):
    rows = fill.options([("I10", "401.9")] + [("", "")] * 5, reader.sort_out("PH: HTN, DM", "", "eczema", ("I10",), today=TODAY).found, lambda _code: "")
    assert [(row.code, row.ticked) for row in rows] == [("I10", True), ("L30.9", True), ("E11.9", False)]
