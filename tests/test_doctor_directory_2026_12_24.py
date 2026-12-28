"""全院醫師名單：找得到、代號寫法、科別完整，以及從院方門診表整理出來的過程。"""
import importlib.util
import json
import re
import subprocess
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
    assert doctor_lists.load() == doctor_lists.Lists("皮膚科", {})
    lists = doctor_lists.Lists("骨科部", {"皮膚科": [("D1", "王小明"), ("100234", "陳大文")]}, mine="王小明")
    path, content = doctor_lists.write(lists)
    Path(path).write_text(json.dumps(content), encoding="utf-8")
    assert doctor_lists.load() == lists
    Path(path).write_text('{"department": 5, "mine": 7, "others": {"皮膚科": "x", "眼科": [["D1"], 3]}}', encoding="utf-8")
    assert doctor_lists.load() == doctor_lists.Lists("皮膚科", {})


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


def test_a_monthly_update_says_what_changed_and_refuses_a_broken_page(build):
    old = {"DOCTORS": tuple((f"D{n}", f"王{n}", "眼科", "1上午") for n in range(1000, 1100)), "TABLES": {"眼科": "1"}}
    made = [*old["DOCTORS"][2:], ("D2000", "陳新", "眼科", "2上午")]
    made[0] = ("D1002", "王1002", "眼科", "3上午")
    says, too_many = build.differences(made, {"眼科": "1"}, old)
    assert says == ["新增 1 位：陳新", "離開 2 位：王1000、王1001", "科別或看診時間有改 1 位", "少了 0 科："] and not too_many
    assert build.differences(made[:80], {"眼科": "1"}, old)[1]          # 一次少了二十位
    assert build.differences(list(old["DOCTORS"]), {}, old)[1]          # 整科不見


def test_the_same_list_is_not_written_again(build, tmp_path, monkeypatch, capsys):
    rows = [(f"D{n}", f"王{n}", "眼科", "1上午") for n in range(1000, 1600)]
    monkeypatch.setattr(build, "read", lambda _folder: ([("感官", {"1": "眼科"})], {"1": ""}))
    monkeypatch.setattr(build, "rows", lambda *_: rows)
    monkeypatch.setattr(build.collect, "doctors", lambda _page: ({"D1000": "王1000"}, []))
    build.OUT = tmp_path / "out.py"
    assert build.main(["build.py", "2026-12-24"]) == 0
    before = build.OUT.read_bytes()
    capsys.readouterr()
    assert build.main(["build.py"]) == 0 and capsys.readouterr().out.splitlines()[0] == "　".join(rows[0])      # 不加參數：列出內容
    assert build.main(["build.py", "2027-01-01"]) == 3 and build.OUT.read_bytes() == before
    del rows[:100]
    assert build.main(["build.py", "2027-01-01"]) == 1 and build.OUT.read_bytes() == before
    assert "一次少太多" in capsys.readouterr().out


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 工作排程器用的小程式")
@pytest.mark.parametrize("child, code", [("print('child')", 0), ("import sys; print('沒讀到'); sys.exit(1)", 1)])
def test_the_monthly_reader_runs_both_and_says_how_it_went(tmp_path, child, code):
    """只用假的抓取程式試，不連網、不建立系統排程。資料夾名稱有空白和中文也要能用。"""
    folder = tmp_path / "門診表 1"
    folder.mkdir()
    script = (TOOLS / "monthly.ps1").read_bytes()
    assert script.isascii()                                 # Windows PowerShell 5.1 讀沒有 BOM 的中文會變亂碼
    (folder / "monthly.ps1").write_bytes(script)
    (folder / "collect.py").write_text("print('讀好了')", encoding="utf-8")
    (folder / "collect_child.py").write_text(child, encoding="utf-8")
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "monthly.ps1"), "-Python", sys.executable],
                          capture_output=True, timeout=120)
    lines = (folder / "monthly.log").read_text(encoding="utf-8-sig").split("\n")
    assert done.returncode == code, done.stderr
    assert lines[0].startswith("start ") and "讀好了" in lines[1] and lines[-2].startswith(f"done {code} ")
