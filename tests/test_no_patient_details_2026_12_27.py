# -*- coding: utf-8 -*-
"""程式碼、測試與文件只放編造的例子。這個版本庫是公開的，密碼掃描認不出中文姓名和病歷號，所以在這裡擋。

寫法：案例一律編號（「案例07 實機 case」），橫幅用「測試甲」這種一看就是假的名字，號碼用不存在的。
這裡認的是常見的寫法，不能代替自己看過一遍。"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SURNAMES = ("王李張劉陳楊黃趙周吳徐孫朱馬胡郭林何高梁鄭羅宋謝唐許鄧蕭馮曾程蔡彭潘袁于董余蘇葉呂魏蔣田杜丁沈姜范江傅鍾盧汪戴崔任陸廖姚"
            "方金邱夏譚韋賈鄒石熊孟秦薛侯雷白龍段郝孔邵史毛常萬顧賴武康賀嚴尹錢施牛洪龔湯陶黎溫莫易樊喬殷顏莊章倪游詹巫卓凃涂童古"
            "尤連管甘阮利柯卞藍簡紀歐柳祝鄔")
#: 一看就是假的名字，以及句子裡剛好以姓氏開頭的字
INVENTED = {"常見", "任何", "關鍵字", "段才有", "安全側", "王小明", "王大明", "李小華", "林書宇", "陳怡安", "張以恩", "吳承翰", "黃品睿", "許若晴", "蔡明哲", "鄭雅文"}
NAME = rf"(?<![一-鿿])([{SURNAMES}][一-鿿]{{1,2}})"
#: 「姓名 + 實機／case」是照光案例的寫法；「姓名(病歷號)性別」是 HIS 病人橫幅；「姓名+病房(床)號碼」是會診清單
CASE = re.compile(NAME + r"\s?(?:實機|case\b|的?處置[:：])|(?:case|image)\s?\d\s?[(（]?([一-鿿]{3})[)）:：\]]"
                  r"|(?:實機|user)\s" + NAME + r"[\]】]", re.I)
BANNER = re.compile(r"([一-鿿○]{2,4})\((\d{6,10})\)\s*[男女]")
ROSTER = re.compile(r"([一-鿿]{2,4})[A-Z][A-Z0-9]*\([0-9A-Z]{1,4}\)\d{9,10}(?!\d)")
PRETEND = re.compile(r"測試|範例|病人|王小明|王大明|李小華|[○某甲乙丙丁]")


def _found(text):
    for number, line in enumerate(text.splitlines(), 1):
        names = [m[1] or m[2] or m[3] for m in CASE.finditer(line)]
        names += [m[1] for pattern in (BANNER, ROSTER) for m in pattern.finditer(line)]
        if any(n not in INVENTED and not PRETEND.search(n) and n not in _doctors() for n in names):
            yield number


def _doctors():
    if not hasattr(_doctors, "names"):
        directory = (ROOT / "src/cmuh_common/doctor_directory_data.py").read_text(encoding="utf-8")
        _doctors.names = set(re.findall(r"'([一-鿿]{2,4})'", directory))
    return _doctors.names


def test_no_file_carries_a_patient_name_or_banner():
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
    bad = []
    for name in listed.split("\0"):
        if not name.endswith((".py", ".pyw", ".md", ".txt", ".ps1", ".bat", ".json", ".toml", ".yml")):
            continue
        path = ROOT / name
        if path.is_file():
            bad += [f"{name}:{number}" for number in _found(path.read_text(encoding="utf-8", errors="ignore"))]
    # 只報位置，不把內容寫進公開的檢查記錄
    assert not bad, "這幾行像是真實病人的資料，請改成編號或明顯的假名：" + "、".join(bad)


def test_the_check_knows_the_usual_ways_of_writing_one():
    name = "陳" + "佳佳"
    number = "12" * 5
    for line in (f"# {name}實機 case: UVB 500", f"({name} case)", f"image 1 ({name}): UVB", f"[user 實機 {name}] excimer",
                 f"早上 103診 1號 -{name}({number[:8]})女 40歲",
                 f'"{name}B7(163){number}(醫師)06/15(08:20)"'):
        assert list(_found(line)) == [1], line
    for line in ("# 案例07實機 case: UVB 500", "常見實機 case", f"測試甲({number[:8]})女 40歲", f"王小明C16(18A){number}"):
        assert not list(_found(line)), line
