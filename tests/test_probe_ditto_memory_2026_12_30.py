# -*- coding: utf-8 -*-
"""「醫師上次」直接讀取探測:卡號規則,以及用假記憶體走一遍 Delphi 結構。資料全是匿名假資料。"""
import struct
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import probe_ditto_memory as probe  # noqa: E402

TODAY = date(2026, 12, 30)


def visit(days_ago, course, card="0012", dept="皮膚科1天"):
    return probe.Visit(TODAY - timedelta(days=days_ago), "1", dept, card, course)


OLD = [visit(40 + i * 3, c, "0011") for i, c in enumerate("322221")]


def test_advice_for_every_step_of_a_course():
    course = [visit(20, "1")]
    for done, key in ((1, "F2"), (2, "F2"), (3, "F2"), (4, "F2"), (5, "F3")):
        advice = probe.decide(course + OLD, TODAY)
        assert (advice.card, advice.key) == ("0012", key), done
        course.insert(0, visit(20 - done, "2"))
    course[0] = visit(15, "3")
    assert probe.decide(course + OLD, TODAY)[:2] == ("", "F1")


def test_row_of_today_other_departments_and_plain_visits_do_not_count():
    rows = [visit(0, "2"), visit(1, "1", "0014", "復健科1天"), visit(2, "2", "0014", "復健科1天"),
            visit(3, "", "0013"), visit(9, "2"), visit(12, "1")]
    advice = probe.decide(rows, TODAY)
    assert (advice.card, advice.key) == ("0012", "F2")
    assert "已照 2 次" in advice.reason


def test_excimer_without_a_card_is_not_a_first_session():
    assert probe.decide([visit(2, "1", ""), visit(9, "2"), visit(12, "1")], TODAY).card == "0012"
    assert probe.decide([visit(2, "1", "")], TODAY).card == ""


def test_newest_by_date_not_by_position_or_card_number():
    # 跨年:新的一年卡號較小;清單順序也不可信
    today = date(2027, 1, 5)
    rows = [probe.Visit(date(2026, 12, 1), "1", "皮膚科", "0029", "1"),
            probe.Visit(date(2027, 1, 2), "1", "皮膚科", "0001", "1")]
    assert probe.decide(rows, today).card == "0001"
    assert probe.decide(rows[:1], today)[:2] == ("0029", "F2")     # 沿用去年的卡號


@pytest.mark.parametrize("first, last_ok", [
    (date(2026, 12, 19), date(2027, 2, 19)),
    (date(2026, 12, 31), date(2027, 2, 28)),
])
def test_card_is_good_for_two_months(first, last_ok):
    rows = [probe.Visit(first, "1", "皮膚科", "0012", "1")]
    assert probe.decide(rows, last_ok).card == "0012"
    assert probe.decide(rows, last_ok + timedelta(days=1))[:2] == ("", "F1")


@pytest.mark.parametrize("rows", [
    [visit(3, "2", "0013"), visit(9, "1")],          # 卡號不一致
    [visit(3, "2", ""), visit(9, "1")],              # 中間那次沒填卡號
    [visit(9, "1", "IC01"), *OLD],                   # 不是一般卡號 → 不可以退回上一個療程
    [visit(9, "1", "0000"), *OLD],
    [visit(9, "2")],
    [],
])
def test_anything_odd_fills_nothing(rows):
    advice = probe.decide(rows, TODAY)
    assert advice.card == "" and advice.reason


class FakeMemory:
    """照 Delphi 的方式擺放物件。unicode=False 是 2007 以前,True 是 2009 以後。"""

    def __init__(self, unicode):
        self.ptr, self.unicode, self.blocks, self.top = 4, unicode, {}, 0x20000
        self.sparse = self.kind("TSparseList", 16)
        self.array = self.kind("TSparsePointerArray", 40)
        self.row = self.kind("TStringSparseList", 48)
        self.grid_kind = self.kind("TStringAlignGrid", 0x100, self.kind("TStringGrid", 0xF0))

    def put(self, data):
        address = self.top
        self.blocks[address] = bytes(data)
        self.top += (len(data) + 0x1F) & ~0xF
        return address

    def read(self, address, size):
        for base, data in self.blocks.items():
            if base <= address and address + size <= base + len(data):
                return data[address - base:address - base + size]
        return None

    def kind(self, name, size, parent=0):
        text = self.put(bytes([len(name)]) + name.encode() + b"\0\0\0")
        cell = self.put(struct.pack("<I", parent)) if parent else 0
        table = bytearray(260)
        struct.pack_into("<III", table, 200 - (56 if self.unicode else 44), text, size, cell)
        return self.put(table) + 200

    def text(self, value):
        if not value:
            return 0
        if self.unicode:
            return self.put(struct.pack("<HHii", 1200, 2, 1, len(value))
                            + value.encode("utf-16-le") + b"\0\0") + 12
        raw = value.encode("cp950")
        return self.put(struct.pack("<ii", 1, len(raw)) + raw + b"\0") + 8

    def sparse_list(self, items, shift):
        slots = max(items) // (1 << shift) + 1
        directory = [0] * slots
        for slot in range(slots):
            section = [items.get((slot << shift) + i, 0) for i in range(1 << shift)]
            if any(section):
                directory[slot] = self.put(struct.pack(f"<{len(section)}I", *section))
        array = self.put(struct.pack("<IIHHH", self.array, self.put(
            struct.pack(f"<{slots}I", *directory)), slots, (1 << shift) - 1, shift) + b"\0" * 26)
        return self.put(struct.pack("<IIII", self.sparse, array, 0, 0))

    def grid(self, rows):
        lines = {}
        for r, row in enumerate(rows):
            cells = {c: self.put(struct.pack("<II", 0, self.text(t))) for c, t in row.items()}
            fields = [self.row] + [0] * 11
            fields[8] = self.sparse_list(cells, 4)
            lines[r] = self.put(struct.pack("<12I", *fields))
        fields = [self.grid_kind] + [0] * 63
        fields[40] = self.sparse_list(lines, 8)
        return self.put(struct.pack("<64I", *fields))


HEADER = {1: "醫師", 2: "就診科別", 3: "卡號", 4: "療", 5: "時段診號", 17: "Pain"}
ROWS = [HEADER,
        {1: "測試甲", 2: "皮膚科1天", 3: "0012", 4: "2", 5: "1151224-2-102-66", 17: "0"},
        {1: "測試乙", 2: "皮膚科21天", 3: "0012", 4: "1", 5: "1151219-1-101-71", 17: "0"},
        {}]


@pytest.mark.parametrize("unicode", [False, True])
def test_cells_are_read_from_either_generation_of_delphi(unicode):
    memory = FakeMemory(unicode)
    delphi = probe.Delphi(memory, memory.grid([r or {1: ""} for r in ROWS]))
    assert delphi.ancestry() == ["TStringAlignGrid", "TStringGrid"]
    cells = delphi.cells()
    assert cells[0] == HEADER and cells[1] == ROWS[1]
    visits, problem = probe.parse_visits(cells)
    assert not problem
    assert probe.decide(visits, TODAY)[:2] == ("0012", "F2")


def test_an_address_that_is_not_the_grid_is_refused():
    memory = FakeMemory(False)
    with pytest.raises(ValueError):
        probe.Delphi(memory, memory.sparse_list({0: 1}, 4))


@pytest.mark.parametrize("header, row", [
    ({**HEADER, 3: "卡"}, ROWS[1]),                              # HIS 改了表頭
    ({**HEADER, 6: "卡號"}, ROWS[1]),                            # 兩個卡號欄
    (HEADER, {**ROWS[1], 5: "115/12/24"}),
    (HEADER, {**ROWS[1], 5: "1151399-1-101-1"}),
])
def test_unfamiliar_grid_is_refused(header, row):
    visits, problem = probe.parse_visits({0: header, 1: row})
    assert not visits and problem


def test_output_has_no_names_visit_numbers_or_other_departments(monkeypatch, capsys):
    monkeypatch.setattr(probe, "_LINES", [])
    other = {**ROWS[1], 2: "精神科1天", 3: "0099"}
    assert probe.report({0: HEADER, 1: ROWS[1], 2: ROWS[2], 3: other}, TODAY)
    text = "\n".join(probe._LINES) + capsys.readouterr().out
    assert "0012" in text and "別科" in text
    for private in ("測試甲", "測試乙", "精神科", "0099", "-66", "-71"):
        assert private not in text


def test_probe_asks_for_read_access_only():
    source = Path(probe.__file__).read_text(encoding="utf-8")
    for call in ("WriteProcessMemory(", "VirtualAllocEx(", "PostMessage", "SendMessageW",
                 "keybd_event", "SendInput", "CreateRemoteThread"):
        assert call not in source
    assert source.count("SendMessageTimeoutW(") == 1 and "hwnd, bm_getcheck, 0, 0" in source


COURSE = [visit(d, c) for d, c in ((2, "2"), (6, "2"), (9, "2"), (12, "1"))]


@pytest.mark.parametrize("form", ["民國7碼", "民國7碼(Unicode)", "西元8碼", "日期數值"])
def test_records_already_in_memory_are_recognised(form):
    encoding = "utf-16-le" if "Unicode" in form else "ascii"
    block = b"".join((probe.date_forms(v.day)[form] + b"\x01" * 8
                      + v.card.encode(encoding)).ljust(900, b"\x01") for v in COURSE)
    best = probe.find_traces([(0, block)], COURSE)[0]
    assert (best.form, best.dates, best.paired, best.aligned) == (form, 4, 4, 4)
    assert probe.log_traces("", [best], 4)


def test_stray_dates_are_not_mistaken_for_records(monkeypatch):
    monkeypatch.setattr(probe, "_LINES", [])
    block = b"\x01".join(probe.date_forms(v.day)["民國7碼"] for v in COURSE) + b"\x01" * 900 + b"0012"
    traces = probe.find_traces([(0, block)], COURSE)
    assert traces[0].dates == 4 and not probe.log_traces("", traces, 4)
    assert not probe.log_traces("", probe.find_traces([(0, b"")], COURSE), 4)
    assert "0012" not in "\n".join(probe._LINES)


@pytest.mark.parametrize("text, chart", [
    ("1150101 早上 103診 113號 –測試甲[20000011]男 40歲0月 (0750101) #C0900012", "20000011"),
    ("1150101 早上 103診 113號 -測甲(20000011)女 8歲0月 (1070101) #C0900012", "20000011"),
    ("1150101 早上 103診 113號 –測甲男 8歲 [] (1070101)", None),     # 沒有病歷號 ≠ 生日
    ("曾於 103診 113號 就診 [20000011]", None),
])
def test_banner_gives_the_chart_number_never_the_birth_date(text, chart):
    match = probe.BANNER_RE.match(text)
    assert (match.group(1) if match else None) == chart


@pytest.mark.parametrize("unicode", [False, True])
def test_label_texts_are_found_under_the_form(unicode):
    memory = FakeMemory(unicode)
    delphi = probe.Delphi(memory, memory.grid(ROWS[:2]))
    raw = "處理".encode("utf-16-le" if unicode else "cp950") + b"\0" * (2 if unicode else 1)
    allocated = memory.put(struct.pack("<I", len(raw) + 4) + raw) + 4     # StrNew
    label_kind, form_kind = memory.kind("TLabel", 32), memory.kind("TFOpdditto1", 48)
    label = memory.put(struct.pack("<8I", label_kind, 5, 0, memory.text("上次門診:1151224"),
                                   allocated, *[0] * 3))
    form = memory.put(struct.pack("<12I", form_kind, 0, label, label, 7, *[0] * 7))
    assert list(delphi.texts_under(form)) == [("TLabel", "上次門診:1151224"), ("TLabel", "處理")]
