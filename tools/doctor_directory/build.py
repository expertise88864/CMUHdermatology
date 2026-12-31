"""把院方門診表變成內建的醫師名單（`src/cmuh_common/doctor_directory_data.py`）。

    python tools/doctor_directory/collect.py            # 總院，約 7 分鐘
    python tools/doctor_directory/collect_child.py      # 兒童醫院，約 2 分鐘
    python tools/doctor_directory/build.py 2026-12-24   # 讀這兩支留下的 pages、pages_child
院方網站不讓 AI 的程式讀取，前兩支由使用者自己、或 Windows 工作排程器（monthly.ps1，每月 1 號）執行。
參數是讀取的日期。頁面放在別的資料夾時，寫在日期後面。
不加參數：列出目前內建的名單。
會列出和上次名單的差別。結束代碼：0 已寫入；1 有問題，沒有寫入（人數太少，或一次少了太多醫師或科別，
多半是網頁格式改了或有頁面沒讀到）；3 和上次一樣，不用更新。
"""
from __future__ import annotations

import base64
import lzma
import re
import runpy
import sys
from collections import Counter
from pathlib import Path

import collect

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "src/cmuh_common/doctor_directory_data.py"
_PARTS = ("上午", "下午", "晚上")
_GROUPS = {"內科部與內科系統": "內科", "外科部與外科系統": "外科", "婦兒科系": "婦產科", "感官系統": "皮膚、眼、耳鼻喉、牙科",
           "癌症中心或癌症相關": "癌症", "中醫部門系統": "中醫", "健康檢查與體檢相關": "健康檢查"}
CHILD = "兒童醫院"
#: 院方網頁只寫「一般門診」這類名稱，離開那一頁就看不出是哪一科
_NAMES = {"31700A": "神經內科", "31701A": "神經內科失智門診", "34003A": "婦產科約診", "36002A": "家庭牙醫科", "20311A": "中西醫結合胸腔科",
          "A0007A": "染疫康復者整合門診（西醫）", "A0007B": "染疫康復者整合門診（中醫）", "21101A": "中醫三伏貼（兒童）", "20501A": "中醫三伏貼（成人）"}
#: 一整科拆成好幾張門診表的，另外合成一科
_WHOLE = {"精神科": ("316", "31601A")}
#: 門診表寫法不一致，以掛號頁為準
_SPELLED = {"D38304": "許裴心"}


def name_of(table: str, name: str) -> str:
    """離開院方那一頁也看得懂的科名。"""
    if table in _NAMES:
        return _NAMES[table]
    if table.startswith("316"):
        return f"精神科{name}"
    if table.startswith("2") and not name.startswith(("中醫", "中西醫", "針灸")):
        return {"211": "中醫兒科：", "202": "中醫婦科：", "204": "中醫傷科："}.get(table[:3], "中醫") + name
    return name


def groups(page: str) -> list[tuple[str, dict[str, str]]]:
    """（分類, {門診表代碼: 科名}）。同一張表列在兩類時，算在先出現的那一類。"""
    made, seen = [], set()
    for box in re.split(r'<div class="onlinedivision_box"', re.sub(r"<!--.*?-->", "", page, flags=re.S))[1:]:
        title = collect.words(re.search(r'class="title"[^>]*>(.*?)</div>', box, re.S)[1])       # type: ignore[index]
        tables = {table: name_of(table, name) for table, name in collect.departments(box).items() if table not in seen}
        seen |= tables.keys()
        made.append((_GROUPS.get(title, title), tables))
    return made


def read(folder: Path) -> tuple[list[tuple[str, dict[str, str]]], dict[str, str]]:
    """（分類與科別, {門診表代碼: 網頁}）。"""
    pages, child = folder / "pages", folder / "pages_child"
    listed = groups((pages / "index.html").read_text(encoding="utf-8"))
    text = {table: (pages / f"{table}.html").read_text(encoding="utf-8") for _title, tables in listed for table in tables}
    kids = collect.departments((child / "OnlineAppointment_AppointmentByDivision_flag_first.html").read_text(encoding="utf-8"))
    text |= {table: (child / f"OnlineAppointment_DymSchedule_table_{table}_flag_first.html").read_text(encoding="utf-8") for table in kids}
    return [*listed, (CHILD, {table: re.sub(r"\s", "", name) for table, name in kids.items()})], text


def rows(listed: list[tuple[str, dict[str, str]]], text: dict[str, str]) -> list[tuple[str, str, str, str]]:
    spelled: dict[str, Counter[str]] = {}       # 院方偶爾打錯字，用最多頁面的寫法
    departments: dict[str, list[str]] = {}
    times: dict[str, set[tuple[int, int]]] = {}
    for _title, tables in listed:
        for table, department in tables.items():
            for code, name in collect.doctors(text[table])[0].items():
                code = collect.full(code)
                if not re.fullmatch(r"D\d{4,5}|\d{6}", code):
                    raise ValueError(f"{department} 的代號不對：{code} {name}")
                spelled.setdefault(code, Counter())[name] += 1
                whole = [name for name, (start, _table) in _WHOLE.items() if table.startswith(start)]
                departments.setdefault(code, []).extend(one for one in (*whole, department) if one not in departments.get(code, ()))
            for code, day, part, _words in collect.sessions(text[table]):
                times.setdefault(code, set()).add((day, _PARTS.index(part)))
    for code, ways in spelled.items():
        if len(ways) > 1 and code not in _SPELLED:
            print("寫法不一致，用第一個：", code, *(name for name, _n in ways.most_common()))
    return [(code, _SPELLED.get(code, ways.most_common(1)[0][0]), "、".join(departments[code]), " ".join(f"{day}{_PARTS[part]}" for day, part in sorted(times.get(code, ()))))
            for code, ways in spelled.items()]


def differences(made: list[tuple[str, str, str, str]], tables: dict[str, str], old: dict) -> tuple[list[str], bool]:
    """（和上次名單的差別, 是不是少得不合理）。平常一個月只會換幾位。"""
    before, now = ({row[0]: row for row in one} for one in (old["DOCTORS"], made))
    lost_tables = [name for name in old["TABLES"] if name not in tables]
    left, came = [code for code in before if code not in now], [code for code in now if code not in before]
    changed = [code for code in now if code in before and before[code] != now[code]]
    says = [f"新增 {len(came)} 位：" + "、".join(now[code][1] for code in came), f"離開 {len(left)} 位：" + "、".join(before[code][1] for code in left),
            f"科別或看診時間有改 {len(changed)} 位", f"少了 {len(lost_tables)} 科：" + "、".join(lost_tables)]
    return says, len(left) > len(before) * 0.08 or len(lost_tables) > len(old["TABLES"]) * 0.08


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("\n".join("　".join(row) for row in runpy.run_path(str(OUT))["DOCTORS"]))
        return 0
    listed, text = read(Path(argv[2]) if len(argv) > 2 else HERE)
    made = rows(listed, text)
    if len(made) < 500:
        print(f"只有 {len(made)} 位，網頁格式可能改了，沒有寫入。")
        return 1
    shown, tables = [], {}
    for title, found in listed:
        found = {name: table for table, name in found.items() if collect.doctors(text[table])[0]}
        for name, (start, table) in _WHOLE.items():
            if any(one.startswith(start) for one in found.values()):
                found = {name: table} | found
        if found:
            shown.append((title, tuple(found)))
            tables |= {name: "" if title == CHILD else table for name, table in found.items()}
    if OUT.exists():
        old = runpy.run_path(str(OUT))
        says, too_many = differences(made, tables, old)
        print("\n".join(says))
        if too_many:
            print("一次少太多，沒有寫入。請先確認院方網頁。")
            return 1
        if (tuple(made), tuple(shown), tables) == (old["DOCTORS"], old["GROUPS"], old["TABLES"]):
            print("和上次一樣，不用更新。")
            return 3
    write(OUT, argv[1], made, shown, tables)
    print(f"{len(made)} 位醫師，{len(tables)} 科")
    return 0


#: 字典大小不必比資料大：用預設的，每台電腦一開程式就要先登記 64 MB 才解得開
FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 1 << 16}]


def write(out: Path, day: str, made: list[tuple[str, str, str, str]], shown: list[tuple[str, tuple[str, ...]]], tables: dict[str, str]) -> None:
    """每台電腦都要下載這個檔，所以名單壓縮過；要看內容：`python tools/doctor_directory/build.py`。"""
    text = "\n".join("\t".join(row) for row in made)
    data = base64.b85encode(lzma.compress(text.encode("utf-8"), filters=FILTERS)).decode("ascii")
    lines = ['"""全院門診醫師，由 tools/doctor_directory/build.py 產生，不要手動修改（不加參數執行會列出內容）。', "",
             f"來源：中國醫藥大學附設醫院與兒童醫院網站的門診表，{day} 讀取。", '"""', "import base64", "import lzma", "",
             "_DATA = (", *(f'    "{data[n:n + 120]}"' for n in range(0, len(data), 120)), ")", "",
             "#: 代號、姓名、科別、固定看診時間（1 是星期一）",
             'DOCTORS = tuple(tuple(line.split("\\t")) for line in lzma.decompress(base64.b85decode(_DATA)).decode("utf-8").split("\\n"))', "",
             "#: 分類 → 科別，照院方網頁的順序", "GROUPS = (", *(f"    {row!r}," for row in shown), ")", "",
             "#: 科別 → 總院門診表的代碼；兒童醫院的表在另一個網站，留空", "TABLES = {", *(f"    {name!r}: {table!r}," for name, table in tables.items()), "}", ""]
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
