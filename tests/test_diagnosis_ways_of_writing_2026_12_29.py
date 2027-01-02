"""同一個病的各種寫法、只是提到的病、常見名稱、兩個詞接在一起、資料怎麼壓。例句都是自己編的。"""
from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools" / "diagnosis_codes")]

import packing

from dxcodes import packed, packed_more, saved, sure, tables
from dxcodes.book import Book
from dxcodes.notes import Reader
from main_window import diagnosis_fill as fill

TODAY = date(2026, 12, 28)
DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _read(reader: Reader, department: str, plan: str, history: str = "", signs: str = ""):
    return reader.sort_out(history, signs, plan, today=TODAY, ticked=("通用", *filter(None, department.split("+"))))


def _ticked(reader: Reader, department: str, plan: str, history: str = "", signs: str = "") -> set[str]:
    return {one.code for one in _read(reader, department, plan, history, signs).found if not one.spare and not one.unsure}


# ── 寫法 ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("department, plan, codes", [
    ("骨科與復健", "B/L knee OA", {"M17.0"}),
    ("風濕免疫", "SLE with lupus\nnephritis", {"M32.14"}),
    ("眼科", "Left eye: CSCR", {"H35.712"}),
    ("皮膚科", "Imp: melasma, Tri-Luma HS", {"L81.1"}),
    ("腸胃肝膽", "腹股溝疝氣，未伴有阻塞或壞疽", {"K40.90"}),
    ("腎臟泌尿", "CKD stage 4, NPO after MN", {"N18.4"}),
    ("耳鼻喉", "caries tooth 36, ruled out", set()),
    ("精神", "MDD, recurrent, moderate, suspected", set()),
    ("神經", "headache, 轉神內做失智評估", {"R51.9"}),
    ("血液與腫瘤", "乳癌個人史", set()),
    ("皮膚科", "keloid, ILI TA 10mg/ml", {"L91.0"}),
])
def test_other_ways_of_writing_mean_the_same(reader: Reader, department: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan) == codes


@pytest.mark.parametrize("plan, ticked, listed", [
    ("DM diet", set(), "E11.9"), ("1. eczema\n2. DM diet", {"L30.9"}, "E11.9"), ("糖尿病飲食衛教", set(), "E11.9"),
    ("DM\nDM diet", {"E11.9"}, ""), ("T2DM, diet control", {"E11.9"}, ""), ("DM, DM diet control", {"E11.9"}, ""),
])
def test_a_diet_alone_is_not_a_diagnosis(reader: Reader, plan: str, ticked: set[str], listed: str) -> None:
    """使用者 2026-12-29：只寫「DM diet」的只列出，不先勾。"""
    for department in ("皮膚科", "內分泌與代謝"):
        reading = _read(reader, department, plan)
        assert {one.code for one in reading.found if not one.spare and not one.unsure} == ticked
        assert not listed or listed in {one.code for one in reading.doubtful}


@pytest.mark.parametrize("said, code", [("genital herpes", "A60.00"), ("herpes genitalis", "A60.00"), ("生殖器疱疹", "A60.00"), ("生殖器皰疹", "A60.00"),
                                        ("anogenital herpes", "A60.9"), ("perianal herpes", "A60.1"), ("penile herpes", "A60.01")])
def test_genital_herpes_follows_the_official_index(reader: Reader, said: str, code: str) -> None:
    assert _ticked(reader, "皮膚科", said) == {code}


def test_what_is_only_listed_says_why() -> None:
    assert fill.NOT_SURE == sure.ASK


# ── 固定檢查：改了病名對照就跑 ────────────────────────────────────
#: 健保或官方索引就是另一類的代碼，或本來就有兩種說法；新增一個要先確認
AGREED = {"急性咽喉炎", "幽門螺旋桿菌感染", "H. pylori infection", "Helicobacter pylori infection", "幽門桿菌感染", "胃幽門螺旋桿菌感染", "腸胃炎", "急性腸胃炎", "acute gastroenteritis", "AGE",
          "abnormal liver function", "abnormal LFT", "盲腸炎", "疝氣", "腎盂腎炎", "ASD", "tobacco use", "骨刺", "足跟痛", "肌膜炎", "老花白內障", "PVD", "披衣菌感染", "chlamydia infection",
          "chlamydial infection", "enuresis", "遺尿症"}


def test_everyday_names_do_not_turn_into_another_disease(reader: Reader) -> None:
    """2,040 個常見的中英文病名。"""
    other, right, count = [], 0, 0
    for line in (DATA / "diagnosis_common_names.txt").read_text(encoding="utf-8").splitlines():
        code, _, names = line.partition(" ")
        for name in names.split("; "):
            read = _ticked(reader, "", f"Imp: {name}")
            count += 1
            right += read == {code}
            if read and code[:3] not in {one[:3] for one in read} and name not in AGREED:
                other.append((name, code, read))
    assert not other and count > 2000
    assert right >= 1820, "完全正確的變少了"


def test_ordinary_orders_are_not_diseases(reader: Reader) -> None:
    """3,241 行醫囑、藥名、檢查。"""
    wrong = 0
    for line in (DATA / "diagnosis_ordinary_lines.tsv").read_text(encoding="utf-8").splitlines():
        field, department, text = line.split("\t")
        fields = {"history": "", "signs": "", "plan": "", field: text}
        wrong += any(code[0] != "Z" for code in _ticked(reader, "" if department == "通用" else department, fields["plan"], fields["history"], fields["signs"]))
    assert wrong <= 7


@pytest.mark.parametrize("text", """屬中風險族群 頭痛風險評估 胸痛風險 抽血尿酸 血尿素氮 抽血尿檢查 盯著天花板 天花粉 近視力0.8 遠視力0.6 氣喘吁吁 會癢疹子 雞胸肉可以吃 小口喝水 神經病變症狀改善 皮膚病變症狀
傳染病通報 接觸傳染病 失智評估 失智量表 攝護腺癌指數 肝炎檢查 氣喘控制測試 傾斜頭部 副腎上腺素 結膜變紅 長頭髮 鑑別不明""".split())
def test_two_words_side_by_side_are_not_a_disease(reader: Reader, text: str) -> None:
    reading = _read(reader, "", text)
    assert not {one.code for one in (*reading.found, *reading.doubtful)} - {"G62.9", "R51.9", "R07.9"}


# ── 資料檔 ────────────────────────────────────────────────────────
def test_the_tables_come_back_word_for_word() -> None:
    rows = [("A00.0", "霍亂", "Cholera (classical), unspecified"), ("A00.1", "霍亂，其他", "Cholera (classical), other"), ("B1", "", "x, (y)"), ("B1", "", "x, (y)")]
    assert tables.unpack(packing.pack([rows, rows[:1]], "pcd pcw")) == [[list(column) for column in zip(*some, strict=True)] for some in (rows, rows[:1])]
    assert packed.DATA.split("|", 1)[0] == packing.OFFICIAL and packed_more.DATA.split("|", 1)[0] == packing.MORE


def test_the_corrections_are_in_the_shipped_synonyms() -> None:
    """改了 `corrections.txt` 就要重跑 `correct_more.py`；重跑不會再變。"""
    fixes = dict(line.split("\t") for line in (ROOT / "tools/diagnosis_codes/words/corrections.txt").read_text(encoding="utf-8").splitlines() if line)
    english, chinese, _short = tables.unpack(packed_more.DATA)
    for names, codes, use in (english, chinese):
        for name, code, how in zip(names, codes, use, strict=True):
            if fix := fixes.get(name):
                assert fix != "-" and (how == "F" if fix == "?" else code == fix), name


def test_the_prepared_file_is_small(tmp_path: Path) -> None:
    """每台電腦各存一份：壓縮前 74 MB。"""
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'src'); from dxcodes import saved; saved.reader(sys.argv[1])", str(tmp_path)], cwd=ROOT, check=True)
    assert (tmp_path / saved.NAME).stat().st_size < 20_000_000
    assert saved.book(str(tmp_path)).row["L30.9"] == Book().row["L30.9"]
