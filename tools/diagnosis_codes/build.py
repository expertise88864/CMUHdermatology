# -*- coding: utf-8 -*-
"""健保署的官方 CSV → `src/dxcodes/packed.py`。

官方檔（政府資料開放平臺，授權：政府資料開放授權條款第 1 版）：
  * https://data.gov.tw/dataset/177507 　2023 年中文版 ICD-10-CM
  * https://data.gov.tw/dataset/177509 　2001 年版 ICD-9-CM 與 2023 年版 ICD-10-CM 對應檔
美國 CDC 的英文索引與正式條目（公有領域），同一年份：
  * https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Publications/ICD10CM/2023/icd10cm-Tabular-Index-2023.zip
用法：python tools/diagnosis_codes/build.py ICD10.csv ICD9對應.csv 1150827 icd10cm-index-2023.xml icd10cm-tabular-2023.xml
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

_SIDES = frozenset(("left", "right", "bilateral"))
SRC = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SRC))

import packing  # noqa: E402

from dxcodes import catalog, sites, words  # noqa: E402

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


def _title(term: ET.Element) -> str:
    """索引裡括號內的字可有可無，不算在病名裡。"""
    title = term.find("title")
    assert title is not None
    return " ".join(" ".join([title.text or "", *(part.tail or "" for part in title)]).split()).strip(" ,;-")


_NOT_A_NAME = re.compile(r"\([^)]*\)|\b(?:by site|by type|nec|nos|unspecified)\b", re.I)


def _heads(title: str) -> list[str]:
    """主條目「Psoriasis, psoriatic」兩種寫法都是病名；「Fracture, pathological」的後半是限定，不能拿掉，也不能單獨當病名。"""
    first, *others = title.split(", ")
    if all(other[:3].lower() == first[:3].lower() for other in others):
        return list(dict.fromkeys((first, *others)))
    return [title] if first in ("Fracture", "Gout", "Effect") and others[0] != "traumatic" else [title, first]


def _index(path: str) -> Iterator[tuple[int, str, str]]:
    """英文索引：（第幾層, 病名, 代碼）。「見某某」的用那一條的代碼。"""
    found: dict[str, str] = {}
    later: list[tuple[int, str, str]] = []

    def walk(term: ET.Element, above: tuple[str, ...]) -> Iterator[tuple[int, str, str]]:
        path, code, see = (*above, _title(term)), term.findtext("code"), term.findtext("see") or term.findtext("seeAlso")
        name = " ".join(path)
        if code:
            found.setdefault(words.bag(name), code)
            yield len(path), name, code
        elif see:
            later.append((len(path), name, see))
        for lower in term.findall("term"):
            yield from walk(lower, path)

    for main_term in ET.parse(path).getroot().iter("mainTerm"):
        for head in _heads(_title(main_term)):
            for level, name, code in walk(main_term, ()):
                name = head + name[len(_title(main_term)):]
                found.setdefault(words.bag(name), code)
                yield level, name, code
    for _again in range(3):                             # 指過去的那一條可能又指向別條
        for level, name, see in later:
            if words.bag(name) not in found and (code := found.get(words.bag(_NOT_A_NAME.sub(" ", see)))):
                found[words.bag(name)] = code
                yield level, name, code


def terms(body: str, index: str, tabular: str) -> str:
    """英文同義詞 → 可以申報的代碼。只收官方名稱裡查不到的寫法，以及「沒寫細節時用哪一個」。"""
    rows = [line.split("\t") for line in body.split("\f")[0].split("\n")]
    codes = [row[0] for row in rows if not row[0].startswith("~")]
    english, group = {row[0]: row[2] for row in rows}, {row[0]: row[4] for row in rows}

    plain_words = frozenset("unspecified other not elsewhere classified site limb and or of with without in due to initial encounter specified the side by "
                            "disease disorder syndrome condition complicating childbirth less than infection".split())

    def said(text: str) -> set[str]:
        return {words.root(part) for part in re.findall("[a-z]+", text.lower()) if part not in plain_words}

    def usable(code: str, name: str) -> str:
        """索引只給到前幾碼（L02.41-）時補成完整的：名稱沒寫的左右、併發症不猜，有這個病名特有的字的優先，再來才是「未明示」的。"""
        code = code.rstrip("-.")
        if code in english:
            return code
        below = [one for one in codes if one.startswith(code)] if len(code) > 2 else []
        plain = [one for one in below if len(one) < 8 or one[7] in "ABC0"]
        known = said(name)
        sideless = {frozenset(said(english[one]) - _SIDES) for one in plain}
        telling = {word for word in known if sum(word in one for one in sideless) < 3}         # 好幾個代碼都有的字分不出是哪一個

        def rank(one: str) -> tuple[object, ...]:
            own, full = said(english[one]), english[one].lower()
            blamed = bool(re.search("assault|self-harm|undetermined", full)) and not known & said("assault self harm undetermined suicide")
            opposite = bool(re.search(rf"\bwithout {re.escape(name.lower())}\b", full))
            # 中毒、螫咬沒說是誰造成的，官方規則算意外，不能猜成被人下毒；「cataplexy」不能是「沒有 cataplexy」
            return (one[7:] > "A", blamed, opposite, len((own & _SIDES) - known), len(re.findall(r"\bwith\b|(?<!without )ruptured?|in relapse|in remission", english[one])),
                    -len(own & telling), -len(re.findall("nspecified", english[one])), -len(own & known), len(english[one]), one)

        return min(plain, key=rank, default="")

    def included() -> Iterator[tuple[int, str, str]]:
        for diag in ET.parse(tabular).getroot().iter("diag"):
            for block in (*diag.findall("inclusionTerm"), *diag.findall("includes")):
                for note in block:
                    yield 0, re.sub(r"\s*[\[(][^\])]*[\])]", "", "".join(note.itertext())), diag.findtext("name") or ""

    seen: dict[str, tuple[str, str]] = {}
    for _level, name, code in sorted([*_index(index), *included()], key=lambda one: one[0] or 2):
        name = " ".join(words.latin(name).split())
        key = words.bag(name)
        if not key or len(key.split()) > 7 or key in seen:
            continue
        code = usable(code, name)
        if code and not group[code] and ("eyelid" in name or "eyelid" not in english[code]):       # 沒說是眼皮的不能變成眼皮
            seen[key] = name, code
    return "\n".join(f"{name}\t{code}" for name, code in sorted(seen.values(), key=lambda one: (one[1], one[0])))


def main() -> int:
    icd10, icd9, edition, index, tabular = sys.argv[1:6]
    body, counts = build(icd10, icd9)
    extra = terms(body, index, tabular)
    counts["terms"] = extra.count("\n") + 1
    body += "\f" + extra
    text = packing.pack([[line.split("\t") for line in part.split("\n")] for part in body.split("\f")], packing.OFFICIAL)
    sums = [hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in (icd10, icd9, index, tabular)]
    rows = "\n".join(f'    r"{text[n:n + 4000]}"' for n in range(0, len(text), 4000))
    (SRC / "dxcodes" / "packed.py").write_text(
        '"""官方診斷碼。由 tools/diagnosis_codes/build.py 產生，不要手改。\n\n'
        f"來源：衛生福利部中央健康保險署，政府資料開放平臺 177507、177509（{edition} 版）；美國 CDC ICD-10-CM 2023 索引與正式條目。\n"
        "sha256：" + "\n　　　　".join(sums) + "\n"
        '"""\n# ruff: noqa: E501\n'
        f'EDITION = "{edition}"\nCOUNT = {counts["codes"]}\nDATA = (\n{rows}\n)\n', encoding="utf-8", newline="\n")
    print(counts, len(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
