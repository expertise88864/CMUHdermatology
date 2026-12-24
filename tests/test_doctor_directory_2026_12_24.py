"""全院醫師名單：找得到、代號寫法、科別完整，以及從院方門診表整理出來的過程。"""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from cmuh_common import doctor_directory as directory, doctor_lists
from cmuh_common.app_settings import DEFAULT_DOCTOR_SETTINGS

TOOLS = Path(__file__).resolve().parents[1] / "tools/doctor_directory"


def test_the_list_is_complete_and_consistent():
    codes = [doctor.code for doctor in directory.everyone()]
    listed = [name for _title, names in directory.GROUPS for name in names]
    assert len(codes) == len(set(codes)) > 700 and all(re.fullmatch(r"D\d{4,5}|\d{6}", code) for code in codes)
    assert len(listed) == len(set(listed)) == len(directory.TABLES) and all(directory.of(name) for name in listed)
    assert {name for doctor in directory.everyone() for name in doctor.departments} == set(listed)
    assert directory.table_of("皮膚科") == "37000A" and not directory.table_of("兒童心臟科") and not directory.table_of("沒有這一科")
    known = {doctor.code: doctor.name for doctor in directory.everyone()}
    assert all(known.get(one["doc_no"], one["name"]) == one["name"] for one in DEFAULT_DOCTOR_SETTINGS)


@pytest.mark.parametrize("typed, code", [("34899", "D34899"), ("d34899", "D34899"), (" 6175 ", "D6175"), ("１０１８２３", "101823"), ("101823", "101823")])
def test_codes_can_be_typed_the_way_the_timetable_prints_them(typed, code):
    assert directory.clean_code(typed) == code == directory.by_code(typed).code


def test_searching_by_name_department_or_both():
    heart = directory.of("心臟科")
    surname = heart[0].name[0]
    assert {one.code for one in directory.find("心臟科")} >= {one.code for one in heart}
    assert directory.find(heart[0].name + "醫師")[0] == heart[0] == directory.find(heart[0].code[1:])[0]
    both = directory.find(f"心臟科 {surname}")
    assert heart[0] in both and all(surname in one.name or surname in "".join(one.departments) for one in both)
    assert not directory.find("") and not directory.find("  ") and not directory.find("沒有這個人")
    assert all("陳" in one.name for one in directory.find("陳"))          # 不混進「新陳代謝科」


def test_schedule_reads_naturally():
    assert directory.Doctor("D1", "王小明", ("骨科部",), ("1上午", "3下午", "3晚上")).schedule == "週一上午、週三下午晚上"


def test_the_department_file(tmp_path, monkeypatch):
    monkeypatch.setattr(doctor_lists, "get_conf_path", lambda name: str(tmp_path / name))
    assert doctor_lists.load() == ("皮膚科", {}, True)
    lists = doctor_lists.Lists("骨科部", {"皮膚科": [("D1", "王小明"), ("100234", "陳大文")]})
    path, content = doctor_lists.write(lists)
    Path(path).write_text(json.dumps(content), encoding="utf-8")
    assert doctor_lists.load() == lists
    Path(path).write_text('{"department": 5, "others": {"皮膚科": "x", "眼科": [["D1"], 3]}}', encoding="utf-8")
    assert doctor_lists.load() == ("皮膚科", {}, True)


@pytest.fixture
def build(monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    spec = importlib.util.spec_from_file_location("doctor_directory_build", TOOLS / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("collect", None)


def _table(*cells):
    return '<table class="table-bordered"><tbody><tr><th>上午</th>' + "".join(
        "<td>" + "".join(f'<a href="/x?flag=1&amp;DocNo={code}&amp;n=1">{name}</a>(自費門診)' for code, name in cell) + "</td>" for cell in cells) + "</tr></tbody></table>"


def test_building_the_list_from_saved_pages(build, tmp_path, capsys):
    link = "<a href='/OnlineAppointment/DymSchedule?table={}&amp;flag=first'>{}</a>".format
    box = '<div class="onlinedivision_box"><div class="title" style="">{}</div>{}</div>'.format
    main, child = tmp_path / "pages", tmp_path / "pages_child"
    main.mkdir(), child.mkdir()
    main.joinpath("index.html").write_text(
        box("內科部與內科系統", link("31700A", "一般門診") + link("30200A", "心臟科(一樓)")) + "<!--" + link("99999A", "舊的科") + "-->"
        + box("精神科", link("31601A", "成人門診")) + box("其他", link("30200A", "心臟科")), encoding="utf-8")
    for table, cells in {"31700A": ([("6175", "王曉明")],), "30200A": ([], [("6175", "王小明"), ("101823", "陳大文")]),
                         "31601A": ([("34899", "林一二"), ("6175", "王小明")],)}.items():
        main.joinpath(f"{table}.html").write_text(_table(*cells), encoding="utf-8")
    child.joinpath("OnlineAppointment_AppointmentByDivision_flag_first.html").write_text(link("C1A", "兒童 心臟科"), encoding="utf-8")
    child.joinpath("OnlineAppointment_DymSchedule_table_C1A_flag_first.html").write_text(_table([("0063", "張三四")]), encoding="utf-8")
    listed, text = build.read(tmp_path)
    assert listed == [("內科", {"31700A": "神經內科", "30200A": "心臟科"}), ("精神科", {"31601A": "精神科成人門診"}), ("其他", {}),
                      ("兒童醫院", {"C1A": "兒童心臟科"})]
    assert build.rows(listed, text) == [("D6175", "王小明", "神經內科、心臟科、精神科、精神科成人門診", "1上午 2上午"), ("101823", "陳大文", "心臟科", "2上午"),
                                        ("D34899", "林一二", "精神科、精神科成人門診", "1上午"), ("D0063", "張三四", "兒童心臟科", "1上午")]
    build.OUT = tmp_path / "out.py"
    assert build.main(["build.py", "2026-12-24", str(tmp_path)]) == 1 and not build.OUT.exists()        # 太少就不寫
