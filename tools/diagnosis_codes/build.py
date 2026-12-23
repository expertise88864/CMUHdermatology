# -*- coding: utf-8 -*-
"""健保署的官方 CSV → `src/dxcodes/packed.py`。

官方檔（政府資料開放平臺，授權：政府資料開放授權條款第 1 版）：
  * https://data.gov.tw/dataset/177507 　2023 年中文版 ICD-10-CM
  * https://data.gov.tw/dataset/177509 　2001 年版 ICD-9-CM 與 2023 年版 ICD-10-CM 對應檔
用法：python tools/diagnosis_codes/build.py ICD10.csv ICD9對應.csv 1150827
"""
from __future__ import annotations

import base64
import csv
import hashlib
import lzma
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SRC))

from dxcodes import catalog, sites  # noqa: E402

_WIDE = str.maketrans("，；：？", "\ue000\ue001\ue002\ue003")
_BACK = str.maketrans("\ue000\ue001\ue002\ue003", "，；：？")


def tidy(text: str) -> str:
    """長得一樣、電腦卻當成不同字的相容字改成一般的字；多餘空白拿掉。"""
    return " ".join(unicodedata.normalize("NFKC", text.translate(_WIDE)).translate(_BACK).split())


def chinese_name(name: str, english: str) -> str:
    """官方檔裡看得出來的錯字：缺字變成「?」的瘻管、腫廇、眼臉。"""
    name = tidy(name).replace("腫廇", "腫瘤").replace("眼臉", "眼瞼")
    if "istula" in english:
        name = name.replace("?管", "瘻管").replace("？管", "瘻管")
    return name


def read(path: str) -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))[1:]


def build(icd10: str, icd9: str) -> tuple[str, dict[str, int]]:
    older: dict[str, dict[str, bool]] = defaultdict(dict)
    names: dict[str, str] = {}
    everything: dict[str, tuple[str, str]] = {}
    for old, en, zh, new, _e, _z, kind, change, _date in read(icd9):
        if old:
            everything[old] = tidy(zh), tidy(en)
        if change == "刪除對應" or not old or not new or not kind:
            continue
        names[old] = tidy(zh)
        older[new][old] = older[new].get(old, False) or kind == "00000"
    groups = [(g.key, re.compile(g.codes), re.compile(g.begins)) for g in catalog.GROUPS]
    lines, headings = [], []
    for code, usable, english, chinese, _state, _date in read(icd10):
        english = tidy(english)
        if usable != "1":                       # 分類的名稱：不能申報，搜尋時用來找到底下的代碼
            headings.append("\t".join((code, chinese_name(chinese, english), english)))
            continue
        group = next((key for key, codes, begins in groups if codes.match(code) and begins.match(english)), "")
        mask = sites.from_english(english)
        if "other parts of face" in english and code[0] == "D":
            mask |= sites.bit("nose")           # 痣、原位癌沒有鼻子自己的代碼，歸在「臉部其他部位」
        lines.append("\t".join((code, chinese_name(chinese, english), english,
                                " ".join(old + "=" * same for old, same in sorted(older[code].items())),
                                group, f"{mask:x}" if mask else "")))
    count = len(lines)
    used = {old for new in older.values() for old in new}
    for old in sorted(everything.keys() - used):            # 沒有現行 ICD-10 的舊碼也查得到；前面加「~」，排在最後
        names[old] = everything[old][0]
        lines.append("\t".join((f"~{old}", *everything[old], f"{old}=", "", "")))
        used.add(old)
    body = "\n".join(lines) + "\f" + "\n".join(f"{old}\t{names[old]}" for old in sorted(used)) + "\f" + "\n".join(headings)
    return body, {"codes": count, "icd9": len(used), "grouped": sum(bool(line.split("\t")[4]) for line in lines)}


def main() -> int:
    icd10, icd9, edition = sys.argv[1:4]
    body, counts = build(icd10, icd9)
    text = base64.b85encode(lzma.compress(body.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode("ascii")
    sums = [hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in (icd10, icd9)]
    rows = "\n".join(f'    r"{text[n:n + 4000]}"' for n in range(0, len(text), 4000))
    (SRC / "dxcodes" / "packed.py").write_text(
        '"""官方診斷碼。由 tools/diagnosis_codes/build.py 產生，不要手改。\n\n'
        f"來源：衛生福利部中央健康保險署，政府資料開放平臺 177507、177509（{edition} 版）。\n"
        f"sha256：{sums[0]}\n　　　　{sums[1]}\n"
        '"""\n# ruff: noqa: E501\n'
        f'EDITION = "{edition}"\nCOUNT = {counts["codes"]}\nDATA = (\n{rows}\n)\n', encoding="utf-8", newline="\n")
    print(counts, len(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
