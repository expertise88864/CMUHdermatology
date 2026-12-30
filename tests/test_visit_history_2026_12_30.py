# -*- coding: utf-8 -*-
"""「醫師上次」：卡號與療程的規則，以及用假的 HIS 記憶體走一遍讀取。資料全是匿名假資料。"""
import logging
import struct
import sys
import threading
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cmuh_common import his_visit_history as history  # noqa: E402

TODAY = date(2026, 12, 30)


def visit(days_ago, course, card="0012", dept="皮膚科1天"):
    return history.Visit(TODAY - timedelta(days=days_ago), "1", dept, card, course)


OLD = [visit(40 + i * 3, c, "0011") for i, c in enumerate("322221")]


def test_every_session_of_a_course():
    course = [visit(20, "1")]
    for done, expected in ((1, 2), (2, 2), (3, 2), (4, 2), (5, 3)):
        advice = history.decide(course + OLD, TODAY)
        assert (advice.card, advice.course) == ("0012", expected), done
        assert f"已照 {done} 次" in advice.reason
        course.insert(0, visit(20 - done, "2"))
    course[0] = visit(15, "3")
    assert history.decide(course + OLD, TODAY)[:2] == (1, "")


def test_row_of_today_other_departments_and_plain_visits_do_not_count():
    rows = [visit(0, "2"), visit(1, "1", "0014", "復健科1天"), visit(2, "2", "0014", "復健科1天"),
            visit(3, "0", "0013"), visit(9, "2"), visit(12, "1")]
    advice = history.decide(rows, TODAY)
    assert advice[:2] == (2, "0012") and "已照 2 次" in advice.reason


def test_excimer_without_a_card_is_not_a_first_session():
    assert history.decide([visit(2, "1", ""), visit(9, "2"), visit(12, "1")], TODAY).card == "0012"
    assert history.decide([visit(2, "1", "")], TODAY)[:2] == (0, "")


def test_newest_by_date_not_by_position_or_card_number():
    # 跨年：新的一年卡號較小；清單順序也不可信
    today = date(2027, 1, 5)
    rows = [history.Visit(date(2026, 12, 1), "1", "皮膚科", "0029", "1"),
            history.Visit(date(2027, 1, 2), "1", "皮膚科", "0001", "1")]
    assert history.decide(rows, today).card == "0001"
    assert history.decide(rows[:1], today)[:2] == (2, "0029")     # 沿用去年的卡號


@pytest.mark.parametrize("first, last_ok", [
    (date(2026, 12, 19), date(2027, 2, 19)),
    (date(2026, 12, 31), date(2027, 2, 28)),
])
def test_card_is_good_for_two_months(first, last_ok):
    rows = [history.Visit(first, "1", "皮膚科", "0012", "1")]
    assert history.decide(rows, last_ok).card == "0012"
    assert history.decide(rows, last_ok + timedelta(days=1))[:2] == (1, "")


@pytest.mark.parametrize("rows", [
    [visit(3, "2", "0013"), visit(9, "1")],          # 卡號不一致
    [visit(3, "2", ""), visit(9, "1")],              # 中間那次沒填卡號
    [visit(9, "1", "IC01"), *OLD],                   # 不是一般卡號 → 不可以退回上一個療程
    [visit(9, "1", "0000"), *OLD],
    [visit(9, "2")],
    [],
])
def test_anything_odd_decides_nothing(rows):
    advice = history.decide(rows, TODAY)
    assert advice[:2] == (0, "") and advice.reason


class FakeMemory:
    """照 HIS（2007 年以前的 Delphi）的方式擺放物件。"""

    def __init__(self):
        self.blocks, self.top = {}, 0x20000
        self.sparse = self.kind("TSparseList", 16)
        self.array = self.kind("TSparsePointerArray", 40)
        self.row = self.kind("TStringSparseList", 48)
        self.grid_kind = self.kind("TStringAlignGrid", 0x100)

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

    def kind(self, name, size):
        text = self.put(bytes([len(name)]) + name.encode() + b"\0\0\0")
        table = bytearray(260)
        struct.pack_into("<II", table, 200 - 44, text, size)
        return self.put(table) + 200

    def text(self, value):
        if not value:
            return 0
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

    def form(self, *captions):
        """視窗物件，底下每個標籤一段文字（標籤的文字用 StrNew 配置，前面記的是總大小）。"""
        kind = self.kind("TLabel", 16)
        labels = []
        for text in captions:
            raw = text.encode("cp950") + b"\0"
            allocated = self.put(struct.pack("<I", len(raw) + 4) + raw) + 4
            labels.append(self.put(struct.pack("<4I", kind, 5, 0, allocated)))
        return self.put(struct.pack(f"<{len(labels) + 1}I", self.kind("TForm", 4 * len(labels) + 4), *labels))

    def nested(self, *captions):
        """標籤不是視窗物件的欄位，而是放在它名下的框架裡。"""
        labels = struct.unpack(f"<{len(captions)}I", self.read(self.form(*captions) + 4, 4 * len(captions)))
        kind, component = self.kind("TList", 16), self.kind("TFrame1", 0x18)
        for _ in range(2):                          # 標籤 → 框架 → 視窗物件
            owner = self.own(component, kind, labels)
            labels = (owner,)
        return owner

    def own(self, component, kind, parts):
        """一個元件，名下有這些元件；它們的主人是它。"""
        items = self.put(struct.pack(f"<{len(parts)}I", *parts))
        listed = self.put(struct.pack("<4I", kind, items, len(parts), len(parts)))
        owner = self.put(struct.pack("<6I", component, 0, 0, 0, listed, 0))
        for part in parts:
            data = self.blocks[part]
            self.blocks[part] = data[:4] + struct.pack("<I", owner) + data[8:]
        return owner


HEADER = {1: "醫師", 2: "就診科別", 3: "卡號", 4: "療", 5: "時段診號", 17: "Pain"}
ROWS = [HEADER,
        {1: "測試甲", 2: "皮膚科1天", 3: "0012", 4: "2", 5: "1151224-2-102-66", 17: "0"},
        {1: "測試乙", 2: "皮膚科21天", 3: "0012", 4: "1", 5: "1151219-1-101-71", 17: "0"},
        {1: "測試丙", 2: "別科1天", 3: "0099", 4: "0", 5: "1151201-1-201-1", 17: "0"}]


def banner(chart):
    return f"1151230 晚上 101診 105號 -測試甲[{chart}]男 38歲0月 (0771220) #C0900012"


def test_grid_cells_are_read():
    memory = FakeMemory()
    cells = history.Delphi(memory).cells(memory.grid([*ROWS, {1: ""}]))
    assert cells[0] == HEADER and cells[1] == ROWS[1]
    assert history.decide(history.parse_visits(cells), TODAY)[:2] == (2, "0012")


def test_a_part_that_cannot_be_read_is_never_taken_for_empty():
    """任何一塊讀不到，都要整份不採用；不可以少一列或把卡號、療程當成空白。"""
    memory = FakeMemory()
    grid = memory.grid([*ROWS, {1: "", 3: ""}])
    delphi, whole, refused = history.Delphi, history.Delphi(memory).cells(grid), 0
    for address in list(memory.blocks):
        block = memory.blocks.pop(address)
        try:
            assert delphi(memory).cells(grid) == whole
        except ValueError:
            refused += 1
        memory.blocks[address] = block
    assert refused > len(memory.blocks) / 2 and delphi(memory).cells(grid) == whole


@pytest.mark.parametrize("header, row", [
    ({**HEADER, 3: "卡"}, ROWS[1]),                              # HIS 改了表頭
    ({**HEADER, 6: "卡號"}, ROWS[1]),                            # 兩個卡號欄
    (HEADER, {**ROWS[1], 5: "115/12/24"}),
    (HEADER, {**ROWS[1], 5: "1151399-1-101-1"}),
])
def test_unfamiliar_grid_is_refused(header, row):
    with pytest.raises(ValueError):
        history.parse_visits({0: header, 1: row})


@pytest.mark.parametrize("text, chart", [
    ("1150101 早上 103診 113號 –測試甲[20000011]男 40歲0月 (0750101) #C0900012", "20000011"),
    ("1150101 早上 103診 113號 -測甲(20000011)女 8歲0月 (1070101) #C0900012", "20000011"),
    ("1150101 早上 103診 113號 –測甲男 8歲 [] (1070101)", ""),       # 沒有病歷號 ≠ 生日
    ("曾於 103診 113號 就診 [20000011]", ""),
])
def test_banner_gives_the_chart_number_never_the_birth_date(text, chart):
    assert history._chart(iter([text, "上次門診:1151224"])) == chart


def test_two_different_banners_are_nobody():
    assert history._chart(iter([banner("20000011"), banner("20000012")])) == ""


class FakeProcess:
    def __init__(self, memory):
        self.read = memory.read

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


class FakeScreen:
    """一個主畫面（10）和一個清單（20），內容可以隨時換。"""

    def __init__(self):
        self.window, self.ticks, self.place = 0, {1: False, 2: False}, "台中本院"
        self.reads = 0
        self.main_window, self.main_children = 10, []
        self.main("20000011")

    def main(self, *charts, nested=False):
        """標籤依順序擺放；人數相同時，同一個位置的標籤位址也相同。"""
        self.main_memory = FakeMemory()
        make = self.main_memory.nested if nested else self.main_memory.form
        self.main_form = make(*(banner(chart) if chart else "" for chart in charts))

    def main_of(self, _window):
        return self.main_window

    def open(self, chart="20000011", rows=ROWS, window=20):
        self.window = window
        self.memory = FakeMemory()
        self.objects = {window: self.memory.form(banner(chart), "上次門診:1151224"),
                        30: self.memory.grid(rows)}

    def open_list(self):
        return self.window

    def children(self, window):
        if window == 10:
            return self.main_children
        self.reads += 1
        return [("TCheckBox", "相 同 醫 師", 1), ("TCheckBox", "不含療程", 2),
                ("TComboBox", "", 3), ("TStringAlignGrid", "", 30)]

    def ticked(self, box):
        return self.ticks[box]

    def chosen(self, _box):
        return self.place

    def process(self, hwnd):
        return FakeProcess(self.main_memory if hwnd == 10 else self.memory), 1

    def object_of(self, hwnd, _pid):
        return self.main_form if hwnd == 10 else self.objects[hwnd]


@pytest.fixture
def clinic(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(history.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(history.time, "sleep", lambda _s: None)
    screen = FakeScreen()
    seen = history.VisitHistory(screen)

    def look(seconds=1.5):
        clock[0] += seconds
        seen.look()

    return screen, seen, look


def test_the_list_is_remembered_after_it_is_closed(clinic):
    screen, seen, look = clinic
    look()
    assert seen.advice(10, TODAY)[0].reason == history.NOT_SEEN
    screen.open()
    look()
    screen.window = 0
    look()
    advice, chart = seen.advice(10, TODAY)
    assert advice[:2] == (2, "0012") and chart == "20000011"
    look(3700)                                      # 一小時後就忘掉
    assert seen.advice(10, TODAY)[0].course == 0 and seen._kept is None


@pytest.mark.parametrize("forever", [False, True])
def test_every_single_read_may_fail(clinic, forever):
    """第 n 次讀取失敗（只有那一次，或那個位置一直讀不到）：不是拒絕，就是和正確答案相同。"""
    screen, _, _ = clinic
    course = [{**ROWS[1], 4: "1" if day == 1 else "2", 5: f"11512{day:02}-1-101-1"} for day in (15, 11, 8, 4, 1)]
    screen.open(rows=[HEADER, *course, {**ROWS[1], 3: "0007", 4: "1", 5: "1151101-1-101-1"}])
    plain, calls, broken = screen.memory.read, [], [-1]

    def read(address, size):
        calls.append((address, size))
        lost = len(calls) - 1 == broken[0] or (forever and (address, size) == where)
        return None if lost else plain(address, size)

    screen.memory.read, where = read, None
    whole = history.read_list(screen, 20)
    assert history.decide(list(whole.visits), TODAY)[:2] == (3, "0012")
    every, refused = list(calls), 0
    assert len(every) > 200
    for n, where in enumerate(every):
        calls.clear()
        broken[0] = n
        try:
            assert history.read_list(screen, 20) == whole, where
        except ValueError:
            refused += 1
    assert refused > len(every) / 2


def test_an_old_list_is_not_used_before_the_next_look(clinic, monkeypatch):
    """電腦睡一晚醒來，馬上按 F2。"""
    screen, seen, look = clinic
    screen.open()
    look()
    later = history.time.monotonic() + seen.KEEP
    monkeypatch.setattr(history.time, "monotonic", lambda: later)
    assert seen.advice(10, TODAY)[0].card == "0012"
    monkeypatch.setattr(history.time, "monotonic", lambda: later + 1)
    assert seen.advice(10, TODAY) == (history.Advice(0, "", history.NOT_SEEN), "")


def test_the_card_of_another_patient_is_never_offered(clinic):
    screen, seen, look = clinic
    screen.open()
    look()
    for charts in (("20000012",), (), ("20000011", "20000012")):
        screen.main(*charts)
        advice, chart = seen.advice(10, TODAY)
        assert advice[:2] == (0, "") and chart == ""


NOW, LAST = "20000011", "20000012"


@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("before, after, ok", [
    ((NOW, LAST), (NOW, LAST), True),                       # 上一位病人的標籤還留著
    ((LAST, NOW), (LAST, NOW), True),
    ((NOW, LAST), (NOW, "20000013"), True),                 # 別的標籤變了沒關係
    ((NOW, LAST), ("20000013", NOW), False),                # 換了病人，剛才那位變成「上一位」
    ((NOW, LAST), (LAST, NOW), False),                      # 換回上一位
    ((NOW, NOW, LAST), (NOW, NOW, LAST), True),
    ((NOW, NOW, LAST), ("20000013", NOW, LAST), False),     # 只有一個標籤換了人
    ((NOW, NOW, LAST), ("", NOW, LAST), False),             # 只有一個標籤清空了
    ((LAST, "20000013"), (NOW, LAST), False),               # 打開清單時主畫面不是這位
])
def test_labels_of_other_patients_left_on_the_main_screen(clinic, nested, before, after, ok):
    screen, seen, look = clinic
    look()                                                  # 清單還沒打開
    screen.main(*before, nested=nested)
    screen.open(NOW)
    look()
    screen.main(*after, nested=nested)
    advice, chart = seen.advice(10, TODAY)
    assert (advice.card, chart) == (("0012", NOW) if ok else ("", ""))
    screen.main(LAST, "20000013", nested=nested)            # 寫入前再看一次時，已經換了人
    assert seen.chart_on(10) == ""


@pytest.mark.parametrize("before, after", [
    ((NOW, LAST), ("20000013", NOW)),
    ((NOW, NOW), ("20000013", NOW)),                        # 兩個標籤都寫著他，只有一個跟著換人
    ((NOW, NOW, LAST), ("20000013", NOW, NOW)),
])
@pytest.mark.parametrize("opened", [True, False])           # 有沒有看到清單打開的那一刻
@pytest.mark.parametrize("nested", [False, True])
def test_a_label_that_cannot_be_read_never_gives_the_last_patient(clinic, nested, opened, before, after):
    """換了病人以後，任何一次讀取失敗都不可以把上一位當成現在這位。"""
    screen, seen, look = clinic
    if opened:
        look()
    screen.main(*(before if opened else (NOW,)), nested=nested)
    screen.open(NOW)
    look()
    assert seen.chart_on(10) == NOW
    screen.main(*after, nested=nested)
    plain, calls, broken = screen.main_memory.read, [], [-1]

    def read(address, size):
        calls.append(address)
        return None if len(calls) - 1 == broken[0] else plain(address, size)

    screen.main_memory.read = read
    assert seen.chart_on(10) == ""
    for broken[0] in range(len(calls)):
        calls.clear()
        assert seen.chart_on(10) != NOW, broken[0]


@pytest.mark.parametrize("nested", [False, True])
def test_a_label_missed_when_the_list_opens_never_gives_the_last_patient(clinic, nested):
    """清單打開時漏讀了現在這位的標籤，只記到另一個：換病人之後也不可以認成他。"""
    screen, seen, look = clinic
    window = [100]

    def once(broken):
        """清單打開 → 第 `broken` 次讀主畫面失敗 → 換病人。回傳（打開時讀了幾次, 認成誰）。"""
        screen.window = 0
        look()
        screen.main(NOW, NOW, LAST, nested=nested)
        plain, calls = screen.main_memory.read, []

        def read(address, size):
            calls.append(address)
            return None if len(calls) - 1 == broken else plain(address, size)

        screen.main_memory.read = read
        window[0] += 1
        screen.open(NOW, window=window[0])
        look()
        screen.main("20000013", NOW, LAST, nested=nested)
        return len(calls), seen.chart_on(10)

    count, who = once(-1)
    assert count > 20 and who == ""
    for broken in range(count):
        assert once(broken)[1] == "", broken


def test_the_same_list_with_another_patient_does_not_use_the_old_labels(clinic):
    screen, seen, look = clinic
    look()
    screen.main(NOW, LAST)
    screen.open(NOW)
    look()
    screen.main(LAST, LAST)                                 # 沒有關掉清單就換成另一位
    screen.open(LAST)
    look()
    screen.main("20000013", LAST)                           # 再換一位，剛才那位的標籤留著
    assert seen.chart_on(10) == ""


def test_a_patient_changed_before_the_list_was_read_is_noticed(clinic):
    """清單打開時還沒讀到內容，等讀到時已經是另一位。"""
    screen, seen, look = clinic
    look()
    screen.main(NOW, LAST)
    screen.open(NOW)
    screen.objects[30] = 0
    look()
    assert seen._kept is None
    screen.main(LAST, LAST)
    screen.open(LAST)
    look()
    assert seen._kept is not None
    screen.main("20000013", LAST)
    assert seen.chart_on(10) == ""


def test_two_texts_of_one_label_are_both_seen(clinic):
    """同一個標籤的標題和提示可以寫著不同病人。"""
    screen, seen, look = clinic
    memory = screen.main_memory = FakeMemory()
    texts = [struct.unpack("<4I", memory.read(label, 16))[3] for label in struct.unpack(
        "<2I", memory.read(memory.form(banner(LAST), banner(NOW)) + 4, 8))]
    label = memory.put(struct.pack("<4I", memory.kind("TLabel", 16), 5, *texts))
    screen.main_form = memory.put(struct.pack("<2I", memory.kind("TForm", 8), label))
    assert set(history.read_marks(screen, 10).charts.values()) == {NOW, LAST}
    screen.open(NOW)
    look()
    assert seen.chart_on(10) == ""


def test_too_many_parts_are_refused_not_cut_off(clinic, monkeypatch):
    screen, seen, look = clinic
    screen.open(NOW)
    look()
    assert seen.chart_on(10) == NOW
    monkeypatch.setattr(history.Delphi, "MOST", 1)
    assert seen.chart_on(10) == ""


def test_every_text_is_read_only_once(clinic):
    screen, _, _ = clinic
    screen.main(NOW, LAST, nested=True)
    memory, calls = screen.main_memory, []
    shared = [a for a, block in memory.blocks.items() if banner(NOW).encode("cp950") in block][0] + 4
    label = memory.put(struct.pack("<4I", memory.kind("TLabel", 16), 5, 0, shared))
    screen.main_form = memory.own(memory.kind("TFrame1", 0x18), memory.kind("TList", 16), (screen.main_form, label))
    plain = memory.read
    memory.read = lambda address, size: calls.append((address, size)) or plain(address, size)
    assert sorted(history.read_marks(screen, 10).charts.values()) == [NOW, NOW, LAST]
    assert calls.count((shared - 4, 4)) == 1


def test_a_list_that_was_already_open_proves_nothing(clinic):
    """主程式開啟時清單就開著：中間可能換過病人。"""
    screen, seen, look = clinic
    screen.main(LAST, NOW)
    screen.open(NOW)
    look()
    assert seen.advice(10, TODAY)[0].card == ""
    screen.window = 0
    look()
    screen.main(NOW, LAST)
    screen.open(NOW)
    look()
    assert seen.advice(10, TODAY)[0].card == "0012"
    screen.open(NOW, window=21)                             # 沒有先關閉就換成另一個清單
    look()
    assert seen.advice(10, TODAY)[0].card == ""


def test_labels_of_another_main_window_do_not_count(clinic):
    screen, seen, look = clinic
    look()
    screen.main_window = 11
    screen.main_form, form = 0, screen.main_form
    screen.open(NOW)
    look()
    screen.main_form = form
    screen.main(NOW, LAST)
    assert seen.advice(10, TODAY)[0].card == ""


def test_labels_of_other_windows_of_his_are_not_read(clinic):
    """主畫面的主人是整個程式，程式名下還有別的視窗，那裡寫著別位病人。"""
    screen, seen, look = clinic
    look()
    memory = screen.main_memory
    screen.main_form, other = memory.nested(banner(NOW)), memory.nested(banner(LAST))
    memory.own(memory.kind("TApplication", 0x18), memory.kind("TList", 16), (screen.main_form, other))
    screen.open(NOW)
    look()
    assert set(history.read_marks(screen, 10).charts.values()) == {NOW}
    assert seen.advice(10, TODAY)[0].card == "0012"


@pytest.mark.parametrize("nested", [False, True])
def test_a_single_label_is_enough(clinic, nested):
    screen, seen, look = clinic
    screen.open(NOW)
    look()
    screen.main(NOW, nested=nested)
    assert seen.advice(10, TODAY)[0].card == "0012"
    screen.main(LAST, nested=nested)
    assert seen.advice(10, TODAY)[0].card == ""


def test_a_banner_in_a_window_of_its_own_is_read(clinic):
    screen, seen, look = clinic
    screen.open(NOW)
    look()
    screen.main()
    screen.main_children = [("TPanel", banner(NOW), 77)]
    assert seen.advice(10, TODAY)[0].card == "0012"
    screen.main_children = [("TPanel", banner(LAST), 77)]
    assert seen.advice(10, TODAY)[0].card == ""


def test_the_log_tells_why_without_telling_who(clinic, caplog):
    screen, seen, look = clinic
    look()
    screen.main(NOW, LAST)
    screen.main_children = [("TPanel", "103診 9號 測試甲[A20000014]", 77)]
    screen.open(NOW)
    look()
    with caplog.at_level(logging.INFO):
        assert seen.chart_on(10) == NOW
        screen.main("20000013", NOW)
        assert seen.chart_on(10) == ""
        screen.main()
        assert seen.chart_on(10) == ""
    said = [r.getMessage() for r in caplog.records if "主畫面有" in r.getMessage()]
    assert "2 個病人標籤、2 位病人，另有 1 個格式不同；打開清單時這位有 1 個、現在還在 1 個 → 認得出" in said[0]
    assert "現在還在 0 個 → 認不出" in said[1] and "有 0 個病人標籤" in said[2]
    for private in (NOW, LAST, "20000013", "20000014", "測試甲"):
        assert private not in caplog.text


@pytest.mark.parametrize("box, name", [(1, "相同醫師"), (2, "不含療程")])
def test_a_filtered_list_is_not_used(clinic, box, name):
    screen, seen, look = clinic
    screen.ticks[box] = True
    screen.open()
    look()
    advice, _ = seen.advice(10, TODAY)
    assert advice[:2] == (0, "") and name in advice.reason
    screen.ticks[box] = False                       # 取消勾選之後就可以用
    look()
    assert seen.advice(10, TODAY)[0].card == "0012"
    screen.ticks[box] = True                        # 看過完整的，之後再勾也不影響
    look()
    assert seen.advice(10, TODAY)[0].card == "0012"


def test_list_of_another_hospital_branch_is_not_used(clinic):
    screen, seen, look = clinic
    screen.open()
    look()
    screen.place = "別的院所"
    screen.objects[30] = screen.memory.grid([HEADER, {**ROWS[1], 3: "0055", 4: "1"}])
    look()
    assert seen.advice(10, TODAY)[0].card == "0012"


def test_a_list_still_being_filled_waits_for_the_next_look(clinic, monkeypatch):
    screen, seen, look = clinic
    screen.open(rows=ROWS[:2])
    full = screen.memory.grid(ROWS)
    monkeypatch.setattr(history.time, "sleep", lambda _s: screen.objects.update({30: full}))
    look()
    assert seen._kept is None
    look(0.25)                                      # 不必等一秒
    assert seen.advice(10, TODAY)[0].card == "0012"


def test_reading_is_spaced_out_while_the_list_stays_open(clinic):
    screen, seen, look = clinic
    look()
    assert screen.reads == 0                        # 沒開清單就什麼都不讀
    screen.open()
    for _ in range(8):
        look(0.25)
    assert screen.reads <= 4


@pytest.mark.parametrize("break_it", [
    lambda s: s.objects.update({30: 0}),
    lambda s: s.objects.update({20: 0}),
    lambda s: s.memory.blocks.clear(),
    lambda s: setattr(s, "children", lambda _w: [("TStringAlignGrid", "", 30)]),
    lambda s: setattr(s, "ticked", lambda _b: (_ for _ in ()).throw(ValueError("HIS 沒有回應"))),
])
def test_a_changed_his_gives_no_card_and_does_not_stop_the_watch(clinic, break_it):
    screen, seen, look = clinic
    screen.open()
    break_it(screen)
    look()
    assert seen.advice(10, TODAY)[0].course == 0


def test_the_watch_survives_anything_and_stops_when_told(monkeypatch, caplog):
    class Broken:
        def open_list(self):
            stop.set()
            raise OSError("測試甲 20000011")

    stop = threading.Event()
    seen = history.VisitHistory(Broken())
    monkeypatch.setattr(seen, "LOOK", 0.01)
    with caplog.at_level(logging.INFO):
        seen.run(stop)
    assert "OSError" in caplog.text and "20000011" not in caplog.text


def test_nothing_private_is_logged(clinic, caplog):
    screen, seen, look = clinic
    with caplog.at_level(logging.DEBUG):
        screen.open()
        look()
        seen.advice(10, TODAY)
        screen.open(rows=[HEADER, {**ROWS[1], 5: "測試甲"}], window=21)
        look()
    assert "讀到皮膚科 2 筆" in caplog.text
    for private in ("20000011", "0012", "測試甲", "0771220", "0099"):
        assert private not in caplog.text


def test_only_reads():
    source = Path(history.__file__).read_text(encoding="utf-8")
    for call in ("WriteProcessMemory(", "VirtualAllocEx(", "PostMessage", "SendMessageW",
                 "keybd_event", "SendInput", "CreateRemoteThread"):
        assert call not in source
    assert "vm_read, query = 0x0010, 0x0400" in source
    assert source.count("self.ask(") == 2 and "0x00F0" in source and "0x000D" in source
