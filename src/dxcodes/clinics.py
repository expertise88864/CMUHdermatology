"""婦產、兒科、泌尿三科自己的寫法和規則。只有勾選這幾科時才用；沒勾時（皮膚科預設）完全不動。

  * `clinic_words.py` 是寫法 → 代碼；這裡把它整理成查詢用的表，再做需要看整份病歷的幾件事。
  * 孕期照寫的週數算（14 週前、28 週前、28 週起，官方 O 章開頭的定義）。「24 週出生」、前一胎、家人的週數都不算；一份病歷寫了兩個不同的週數就不用。
  * 同一項裡寫在一起的（「UVJ stone with hydronephrosis」）讀成合併的代碼；分開寫的只列出來，讓醫師自己換（使用者 2026-12-28）。
  * 性別、年齡只用來避免不可能的代碼：28 天內的用新生兒的代碼；寫著男性的不勾婦產科的代碼。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING

from . import words
from .clinic_words import WORDS

if TYPE_CHECKING:
    from .book import Book
    from .notes import Finding

WOMEN, CHILDREN, URINARY = "婦產", "兒科與先天", "腎臟泌尿"

#: 同一個三碼分類裡是不同的病（官方的其他特定）：兩個都寫了就兩個都要
MANY_KINDS = re.compile(r"O(?:09|26|30|34|36|98|99)|P(?:07|92)|Z(?:30|36)|N(?:13|39|83|89|94)|R(?:3[059]|87|11)")
#: 看診目的、檢查、管路這類代碼：不是病，「疫苗」「陰性」這些字就是它的名稱
VISIT = re.compile(r"Z")
#: 症狀和看診目的：單獨寫成一項才算
ALONE = re.compile(r"[RZ]")
_BEFORE = re.compile(r"(?:.*(?:[,，、+&/(（]|\b(?:with|and|w/|due to|for|s/p)\b|合併|併|及|和|與|因)(?!.*\d\s*$))?\s*(?>(?:GA\s*\d{1,2}(?:\s*\+\s*\d)?\s*(?:weeks?|wks?|w|[週周])?|(?:懷孕|孕)?\s*\d{1,2}(?:\+\d)?\s*[週周]|\d{1,2}[.)]|for|here for|visit for|routine|regular|request(?:s|ed|ing)?|annual|elective|scheduled?|need(?:s|ed)?|要求|來|想|自費|公費|定期|例行|本次|今日?|1st|2nd|3rd|first|second|third|bilateral|chronic|acute|recurrent|persistent|intermittent|severe|mild|painless)\s*[:：]?\s*)*", re.I)
_AFTER = re.compile(r"\s*(?:$|[,，(（、+&/]|f/?u\b|only\b|today\b|given\b|done\b|visit\b|injection\b|administered|(?:the\s+)?(?:1st|2nd|3rd|first|second|third|\d)(?:st|nd|rd|th)?\s*(?:dose|shot|劑)|dose\b|#\s*\d|第.劑|for \d|x\s*\d|since\b|at\s+\d|GA\b|G\d\s*P\d|\d{1,2}\s*(?:\+\s*\d\s*)?(?:w|週|周|months?|m/o|個月|歲|y)|接種|施打|門診|回診|追蹤|完成)", re.I)
#: 多半只是這次要開的檢查、藥、疫苗；換管路、放避孕器、產檢不在內
_ORDERS = re.compile(r"Z(?:0[0-2]|1[12]|23|30\.(?:0|2|41)|3[126]|41)")

#: 縮寫：只在自己那一科是這個意思
_ONLY_THERE = re.compile(r"[A-Z0-9()+/-]{1,7}|[A-Z]{2,5}[- ].{0,8}")

#: 「macrosomia」「臀位」在兒科說的是孩子，在婦產科說的是這一胎
_NOT_SHARED = re.compile(r"[OP]|Z3[34679]|E29")
_SHORT = {word.lower() for table in WORDS.values() for said in table.values() for word in said.split("、") if re.fullmatch(r"[A-Z]{2,6}", word)}

_WEEKS = r"(\d{1,2})(?:\s*(?:\+|\s?[-/]?(?:w(?:ee)?ks?|wk|w|週|周)\s*\+?)\s*[0-6](?!\d)\s*(?:/\s*7|d(?:ays?)?|天)?)?"
_UNIT = r"\s*(?:\+\s*[0-6]\s*(?:/\s*7)?\s*)?(?:w(?:ee)?ks?\b|wks?\b|w(?=\d|\b)|週|周)"
_PREGNANT_AT = tuple(re.compile(pattern, re.I) for pattern in (
    rf"(?<![a-z])(?:GA|AOG|gestational age|EGA)\s*(?:of|is|at|about|約|[:：=~～])?\s*{_WEEKS}(?!\d)",
    rf"\b(?:IUP|pregnan(?:t|cy)|gravida|primigravida|multigravida|G\d\s*P\d(?:\s*(?:A|SA|AA|E)\d)*)[^\n;；。.\d]{{0,16}}\b{_WEEKS}(?!\d){_UNIT}",
    rf"(?:懷孕|妊娠|孕期?|產檢)\s*(?:約|第|滿)?\s*{_WEEKS}{_UNIT}",
    rf"(?<![\d.])(\d{{1,2}}){_UNIT}\s*(?:\d\s*(?:d(?:ays?)?|天)\s*)?(?:of\s+)?(?:pregnan|gestation|IUP|產檢|孕|妊娠)"))
_ONLY_WEEKS = re.compile(rf"\s*(?:at|約)?\s*(\d{{1,2}}){_UNIT}\s*(?:\d\s*(?:d(?:ays?)?|天)\s*)?", re.I)
#: 這一句說的是已經出生的孩子
_BORN = re.compile(r"\b(?:born|birth|BBW|BW \d{3,4}\s*g|preterm (?:baby|infant)|premature (?:baby|infant)|ex-?preemie|old baby)\b|出生|早產兒", re.I)
#: 週數說的不是現在這一胎
_NOT_THIS_ONE = re.compile(r"\b(?:deliver(?:ed|y)|NSVD|NSD at|C/S at|previous(?:ly)?|last (?:pregnancy|baby|child)|prior|history|hx|h/o|sister|mother|wife|daughter|aborted|miscarr\w*|D&C|D&E|TOP|IUFD at|ago|postpartum|PP)\b"
                           r"|出生|生產|早產兒|前一?胎|上一?胎|前次|上次|流產|引產|姊|妹|媽|母親|太太|女兒|產後|年前|第[一二三]胎.{0,6}時", re.I)
_PREGNANCY_WORD = re.compile(r"pregnan|gravid|gestation|\bGA\s*\d|妊娠|懷孕|孕", re.I)
_NURSING = re.compile(r"\blactati|breast-?feeding|哺乳|餵奶|餵母奶", re.I)
_DELIVERED = re.compile(r"\bpostpartum\b|\bpuerper|產後|坐月子", re.I)

#: 懷孕時另外有代碼的病（官方索引 Pregnancy, complicated by；O 章的範圍）→（懷孕的代碼、原來的代碼還要不要；`None`：可能是妊娠高血壓，只列出來）
_IN_PREGNANCY = tuple((re.compile(pattern), code, keep) for pattern, code, keep in (
    (r"N39\.0", "O23.40", False), (r"N30", "O23.10", False), (r"N1[0-2]", "O23.00", False), (r"N34", "O23.20", False), (r"R82\.71", "O23.40", False),
    (r"N7[67]|B37\.3|A59\.0", "O23.599", True), (r"N72", "O23.519", True), (r"I10", "O10.019", None), (r"E11", "O24.119", True), (r"E10", "O24.019", True),
    (r"D5|D6[0-4]", "O99.019", True), (r"D6[5-9]|D[78]", "O99.119", True), (r"E6[6]", "O99.210", True), (r"E", "O99.280", True), (r"F17", "O99.330", True), (r"F", "O99.340", True),
    (r"G", "O99.350", True), (r"J", "O99.519", True), (r"K64", "O22.40", True), (r"K", "O99.619", True), (r"L", "O99.719", True), (r"I83", "O22.00", True), (r"I[02-9]", "O99.419", True),
    (r"B1[5-9]", "O98.419", True), (r"A1[5-9]", "O98.019", True), (r"A5[0-3]", "O98.119", True), (r"A54", "O98.219", True), (r"B20|Z21", "O98.719", True), (r"B0|B2[5-9]|B3[0-4]|A8|A9[0-9]", "O98.519", True),
    (r"N61\.0", "O91.219", False), (r"N93\.9", "O20.9", False), (r"D25", "O34.10", True), (r"N88\.3", "O34.30", False), (r"N83\.2|D27", "O34.80", True)))

#: 出生 28 天內的：成人的代碼 → 官方索引「newborn」的代碼（編碼指引 I.C.16：看不出是不是社區感染時用新生兒的）
_NEWBORN = {"A41.9": "P36.9", "N39.0": "P39.3", "R50.9": "P81.9", "H10.9": "P39.1", "H10.30": "P39.1", "H10.33": "P39.1", "B37.0": "P37.5", "R17": "P59.9", "E16.2": "P70.4", "K55.30": "P77.9", "N61.0": "P39.0",
            "R11.10": "P92.09", "E86.0": "P74.1", "R56.9": "P90", "R63.30": "P92.9", "J18.9": "P23.9", "D64.9": "P61.4", "D69.6": "P61.0", "R06.82": "P22.1", "N43.3": "P83.5", "L92.9": "P83.81"}
_DAYS_OLD = re.compile(r"(?<![\d.])(\d{1,2})[\s-]*(?:d/o|day(?:s)?[\s-]*old|days? of (?:life|age)|天大|日大|日齡)|\bDOL\s*[:#]?\s*(\d{1,2})|出生(?:後)?\s*第?\s*(\d{1,2})\s*[天日]|生後\s*第?\s*(\d{1,2})\s*[天日]|^\s*(\d{1,2})\s*D\b|(?:newborn|新生兒)[^;；\n]{0,20}\bday\s*(\d{1,2})\b", re.I | re.M)
_OLDER = re.compile(r"(?<![\d./])(\d{1,3})[\s-]*(?:m/o|mo\b|months?[\s-]*old|個?月大|個月)|(?<![\d./])(\d{1,3})[\s-]*(?:y/?o\b|yrs?\b|y\b|years?[\s-]*old|歲)|(?<![\d./])(\d{1,2})[\s-]*(?:weeks?|wks?)[\s-]*old", re.I)
_BORN_AT = re.compile(rf"(?:\bborn at|\bGA|gestational age|出生週數|懷孕|妊娠|preterm(?: infant| baby)?|prematurity|premature(?: infant| baby)?|早產兒?)\s*[,，(（:：]?\s*(?:of|at|GA|約)?\s*{_WEEKS}(?!\d)|(?<![\d.])(\d{{2}}){_UNIT}\s*(?:\+?\d\s*(?:d|天)?\s*)?(?:出生|早產|born|preterm|premature)", re.I)
_BIRTH_WEIGHT = re.compile(r"(?:\bB?BW|birth (?:body )?weight|出生體重)\s*[:：]?\s*(\d{3,4})\s*(?:g|gm|公克|克)", re.I)
_WEIGHTS = ((500, "P07.01"), (750, "P07.02"), (1000, "P07.03"), (1250, "P07.14"), (1500, "P07.15"), (1750, "P07.16"), (2000, "P07.17"), (2500, "P07.18"))

#: 泌尿：兩個一起時有自己的代碼（官方名稱本身就寫了兩件事）：（一個, 另一個, 合併的, 第二個還留不留）
_STONE, _SWOLLEN = r"N20\.[0-9]", r"N13\.3"
_PAIRS = tuple((re.compile(one), re.compile(other), joined, keep) for one, other, joined, keep in (
    (_STONE, _SWOLLEN, "N13.2", False), (r"N13\.5", _SWOLLEN, "N13.1", False), (r"N20\.0", r"N20\.1", "N20.2", False), (r"N40\.0", r"R3[3569]|N39\.4|N32\.0", "N40.1", True),
    (r"N30\.00", r"R31", "N30.01", False), (r"N30\.90", r"R31", "N30.91", False), (r"N30\.40", r"R31", "N30.41", False), (r"N30\.10", r"R31", "N30.11", False), (r"N30\.20", r"R31", "N30.21", False),
    (r"N39\.3", r"N39\.41", "N39.46", False)))
#: 只是另一個病的表現：（表現, 那個病）
_PART_OF = tuple((re.compile(sign), re.compile(disease)) for sign, disease in ((r"N89\.8", r"N95\.2|N7[67]|B37\.3|A59\.0"), (r"N92|N93\.[89]", r"O"), (r"R39\.[19]", r"N40\.1|N32\.81"), (r"R31", r"N30\.[0-9]1"), (r"J11", r"J(?:09|10)"), (r"R10\.9", r"N(?:1[0-3]|2)")))
_MALE = re.compile(r"(?:^|[\s,，/(])(?:\d{1,3}\s*(?:y/?o|歲|yrs?)?\s*[,/]?\s*)?(?:male|man|boy|男性?)(?=\s*(?:$|[\s,，)/;]))"
                   r"|(?<![\d.])(?:[2-9]\d\s*|\d{1,3}\s*(?:y/?o|歲)\s*[/,]?\s*)M(?![A-Za-z])(?! ago)|(?:^|\s)M\s*/\s*\d\d", re.I)      # 「1M」是一個月
_FEMALE = re.compile(r"(?:^|[\s,，/(])(?:\d{1,3}\s*(?:y/?o|歲|yrs?)?\s*[,/]?\s*)?(?:female|woman|girl|女性?|F(?!/\s?u))(?=\s*(?:$|[\s,，)/;]))", re.I)
_ONLY_WOMEN, _ONLY_MEN = re.compile(r"O|N(?:7[0-7]|[89])|Z3[3469]|D25|C5[1-8]"), re.compile(r"N(?:4[0-9]|5[0-3])|C6[0-3]|Z12\.5")

#: 有好幾次的、好幾年前的泌尿道感染，前一胎的事：不是這一次的病
_BEFORE_THIS = re.compile(r"\b(?:last|past|previous|prior|h/o|hx of|history of)\b|times? (?:in|per|a|last)\b|\bx\s?\d\b|去年|前年|前一?胎|上一?胎|前次|上次|年前|\b20\d\d\b|\b(?:s/p|ago)\b|\d+\s*次", re.I)

#: 「今天打 MMR+水痘」說的是疫苗
_VACCINES, _GIVEN = re.compile(r"水痘|流感|肺炎|麻疹|腮腺炎|德國麻疹|百日咳|日本腦炎|帶狀疱疹|皮蛇|B肝|A肝|varicella|influenza|flu|zoster|measles|mumps|rubella|pertussis|HPV|hepatitis [AB]", re.I), re.compile(r"[打接施注]|疫苗|vaccin|immuni", re.I)

_TIDY = tuple((re.compile(pattern, re.I), new) for pattern, new in (
    (r"\b(?:urine\s+)?(?:UPT|EPT|pregnancy test|u-?hCG|urine hCG)\s*[:：]?\s*(?:\(\s*\+\s*\)|\+(?!\w)|positive|陽性)", "驗孕陽性"), (r"驗孕\s*[:：]?\s*(?:\(\s*\+\s*\)|\+)", "驗孕陽性"),
    (r"\b(?:urine\s+)?(?:UPT|EPT|pregnancy test|u-?hCG|urine hCG)\s*[:：]?\s*(?:\(\s*[-−–]\s*\)|[-−–](?!\w)|negative|陰性)", "驗孕陰性"), (r"驗孕\s*[:：]?\s*(?:\(\s*[-−–]\s*\)|[-−–])", "驗孕陰性"),
    (r"\b(GBS|NIPT|HPV(?:\s*(?:16|18))?)\s*[:：]?\s*(?:\(\s*\+\s*\)|\+(?!\w))", r"\1 positive"), (r"\bUC\s*(?=q\s*\d|\(|regular|every|\d+\s*min)", "uterine contraction "), (r"(?:更換|換)\s*(?=PCN|D-?J|DBJ|double|Foley|cystostomy|SPC|IUD|mirena)", "change "), (r"(?:移除|拔除?|取出)\s*(?=D-?J|DBJ|double|Foley|IUD|mirena)", "remove "),
    (r"(?:裝|放置?)\s*(?=IUD|mirena)", "insert "), (r"流感\s*([AB])(?![A-Za-z])型?", r"influenza \1"), (r"\bw/o\b", "without"), (r"\bw/\s*", "with ")))


def tidied(text: str, ticked: Sequence[str]) -> str:
    """「UPT(+)」「GBS(+)」：括號裡的正負號是名稱的一部分，換成字。"""
    if any(name in WORDS for name in ticked):
        for pattern, new in _TIDY:
            text = pattern.sub(new, text)
    return text


def alone(clause: str, start: int, end: int) -> bool:
    """症狀、看診目的單獨寫成一項（「2nd dose」「today」這類說明不算別的字）。"""
    return bool(_BEFORE.fullmatch(re.sub(r"^\s*pap(?: smear)?\s*[:：]", "", clause[:start], flags=re.I)) and _AFTER.match(clause, end))


def usable(clause: str, start: int, end: int, ticked: Sequence[str]) -> bool:
    """這幾科的縮寫寫成小寫時，要單獨一項才算；同時勾皮膚科時 ILI 是病灶內注射。"""
    written = clause[start:end]
    if written.lower() not in _SHORT:
        return True
    return not (written.upper() == "ILI" and "皮膚科" in ticked) and (written.isupper() or alone(clause, start, end))


def wordings() -> dict[str, dict[str, str]]:
    """每一科：整理過的寫法 → 代碼（有空格的是好幾種意思，只列出來）。完整的病名三科共用；縮寫、懷孕和新生兒的代碼只算那一科的。"""
    made: dict[str, dict[str, str]] = {}
    for name, table in WORDS.items():
        ours = made[name] = {}
        others = [(code, word) for other, each in WORDS.items() if other != name for code, said in each.items() for word in said.split("、") if not (_ONLY_THERE.fullmatch(word) or _NOT_SHARED.match(code))]
        for code, word in (*((code, word) for code, said in table.items() for word in said.split("、")), *others):
            if not word.isascii():
                ours.setdefault(words.clean(word), code)
                continue
            plain = words.latin(word).strip()
            ours.setdefault(plain, code)
            if " " in plain:
                ours.setdefault(words.key(plain.split()), code)
    return made


def trimesters(book: Book) -> dict[str, tuple[str, str, str]]:
    """「未明示孕期」的代碼 → 第一、二、三孕期的代碼；官方名稱只差這幾個字。沒有的那一期留空的。"""
    by_name = {book.english[n]: code for n, code in enumerate(book.codes) if code[0] == "O"}
    made = {}
    for name, code in by_name.items():
        if "unspecified trimester" in name:
            each = tuple(by_name.get(name.replace("unspecified trimester", f"{which} trimester"), "") for which in ("first", "second", "third"))
            if any(each):
                made[code] = each
    return made


def two_sides(book: Book) -> dict[str, tuple[str, str]]:
    """官方只有右側、左側，沒有雙側的：寫了雙側時兩個都要（編碼指引 I.B.13）。「未明示側」的代碼 → （右, 左）。"""
    by_name = {book.english[n].lower(): code for n, code in enumerate(book.codes) if code[0] in "CDNOQ"}
    made = {}
    for name, code in by_name.items():
        if "unspecified" in name:
            both = tuple(by_name.get(name.replace("unspecified", side, 1), "") for side in ("right", "left"))
            if all(both) and name.replace("unspecified", "bilateral", 1) not in by_name and by_name.get(f"{name.rsplit(',', 1)[0]}, bilateral") is None:
                made[code] = both
    return made


def codes(by_trimester: Mapping[str, tuple[str, str, str]]) -> set[str]:
    """這裡會用到的代碼：要先記下名稱。"""
    found = {code for table in WORDS.values() for each in table for code in each.split()}
    found |= {code for vague, each in by_trimester.items() for code in (vague, *each) if code}
    found |= {code for _pattern, code, _keep in _IN_PREGNANCY} | {*_NEWBORN.values()} | {code for _below, code in _WEIGHTS} | {pair[2] for pair in _PAIRS}
    found |= {"R33.8", "Z3A.01", *(f"Z3A.{n:02}" for n in range(8, 43)), "Z3A.49", "O42.919", "O42.92", "O91.22", "O46.90", "O47.1", "O47.00", "O48.1", "Z00.110", "Z00.111", "Z00.129", "Z22.330",
              *(f"P07.3{n}" for n in range(1, 10)), *(f"P07.2{n}" for n in range(1, 7)), "O24.410", "O24.414", "O24.415", "Z87.51", *(f"Z34.{kind}{n}" for kind in "089" for n in range(4))}
    return found


def weeks_now(lines: Sequence[str]) -> int | None:
    """這一胎現在幾週；沒寫、或寫了差超過一週的兩個數字時不知道。"""
    found = set()
    for line in lines:
        for part in re.split(r"[;；。,，()（）]|(?=[現今]在?\s*(?:GA|孕|懷孕))|\bnow\b", line, flags=re.I) if not _BORN.search(line) else ():
            if not _NOT_THIS_ONE.search(part):
                if re.match(r"\s*[現今]", part) and (at := next((m for pattern in _PREGNANT_AT for m in pattern.finditer(part)), None)):
                    return int(at[1])
                if (only := _ONLY_WEEKS.fullmatch(part)) and _PREGNANCY_WORD.search(line):
                    found.add(int(only[1]))
                found |= {int(m[1]) for pattern in _PREGNANT_AT for m in pattern.finditer(part) if 3 < int(m[1]) < 44}
    return max(found) if found and max(found) - min(found) < 2 else None


def _days_old(note: str) -> int | None:
    """寫明出生幾天：28 天內才有值。"""
    if found := _DAYS_OLD.search(note):
        days = int(next(filter(None, found.groups())))
        return days if days <= 28 else None
    return None


class Visit:
    """這一次的看診：勾起來的、只列出來的，和原文。"""

    def __init__(self, found: Sequence[Finding], fields: Sequence[Sequence[str]], names: Mapping[str, str], have: Sequence[str], chosen: Iterable[str], blank: Finding) -> None:
        self.blank = blank                                          # 新加一個代碼時的空白樣子
        self.found, self.names, self.have = list(found), names, {*have}
        self.history, self.signs, self.plan = fields
        self.planned = "\n".join(self.plan)
        self.chosen = {one.text for one in found if one.code in {*chosen}}
        self.lines = [line for field in fields for line in field]

    def ticked(self) -> list[Finding]:
        return [one for one in self.found if not one.spare and not one.unsure]

    def decided(self, one: Finding) -> bool:
        """診斷欄寫到的（字不一樣、同一個代碼也算：病史「前胎剖腹產」、診斷「Previous C/S」）。"""
        return one.text.split("＋")[0] in self.planned or one.text in self.chosen

    def beside(self, one: Finding) -> str:
        """這個診斷寫在哪一句（診斷欄優先）；合併碼的「甲＋乙」看第一個。"""
        said = one.text.split("＋")[0]
        return next((line for line in (*self.plan, *self.history, *self.signs) if said.lower() in line.lower()), "")

    def change(self, one: Finding, code: str) -> None:
        """換成同一個病寫得更清楚的代碼；已經有的就拿掉重複的。"""
        if code in self.names and code != one.code:
            at = self.found.index(one)
            if any(other.code == code for other in self.found):
                del self.found[at]
                if not one.spare and not one.unsure:        # 列在旁邊沒勾的那一個，現在要勾
                    self.found = [other._replace(spare=False) if other.code == code and not other.unsure else other for other in self.found]
            else:
                self.found[at] = one._replace(code=code, name=self.names[code])

    def add(self, code: str, like: Finding, spare: bool = False, first: bool = False) -> None:
        if code not in self.names or code in self.have:
            return
        if old := next((one for one in self.found if one.code == code), None):
            if spare or not old.spare:
                return
            self.found.remove(old)
        new = like._replace(code=code, name=self.names[code], spare=spare, unsure=False, skin=False, problem=0, doubt="")
        self.found.insert(self.found.index(like) if first and like in self.found else len(self.found), new)

    def put_aside(self, wrong: Callable[[Finding], bool]) -> None:
        self.found = [one._replace(spare=True) if not one.spare and not one.unsure and wrong(one) else one for one in self.found]


def settle(by_trimester: Mapping[str, tuple[str, str, str]], by_side: Mapping[str, tuple[str, str]],
           ticked: Sequence[str], visit: Visit) -> list[Finding]:
    """讀完之後看整份病歷再調整。"""
    first = visit.history[0] if visit.history else ""
    man, woman = bool(_MALE.search(first[:40])), bool(_FEMALE.search(first[:40]))
    if man is not woman:
        impossible = _ONLY_WOMEN if man else _ONLY_MEN
        visit.put_aside(lambda one: bool(impossible.match(one.code)))
    if WOMEN in ticked and not man:
        _pregnancy(visit, by_trimester)
    if CHILDREN in ticked:
        _childhood(visit)
        if WOMEN not in ticked:                                     # 「早產」「雙胞胎」說的是這個孩子出生時的事
            visit.put_aside(lambda one: one.code[0] == "O")
    if URINARY in ticked or WOMEN in ticked:
        _pairs(visit)
    if ticked and any(name in WORDS for name in ticked):
        _both_sides(visit, by_side)
        _episodes(visit)
        _parts_of(visit)
        _orders(visit)
    return visit.found


def _both_sides(visit: Visit, by_side: Mapping[str, tuple[str, str]]) -> None:
    for one in visit.ticked():
        if one.code in by_side and re.search(r"\bbil(?:ateral)?\b|\bboth\b|雙側|兩側", visit.beside(one), re.I):
            right, left = by_side[one.code]
            visit.add(left, one)
            visit.change(one, right)
    for one in visit.ticked():                                      # 同一類寫得比較清楚的已經有了：雙胞胎、哪一種雙胞胎
        if re.match(r"O30\.00", one.code) and any(re.match(r"O30\.0[1-9]", other.code) for other in visit.ticked()):
            visit.found.remove(one)


def _parts_of(visit: Visit) -> None:
    """「BPH with LUTS, weak stream」以外的：萎縮性陰道炎的陰道乾澀、先兆流產的陰道出血，列出來就好。"""
    for sign, disease in _PART_OF:
        if any(disease.match(one.code) for one in visit.ticked()):
            visit.put_aside(lambda one, sign=sign: bool(sign.match(one.code)))


def _orders(visit: Visit) -> None:
    """已經有診斷：檢查、疫苗、避孕藥這些多半只是這次要開的，列出來就好。"""
    if any(not ALONE.match(one.code) for one in visit.ticked()):
        visit.put_aside(lambda one: bool(_ORDERS.match(one.code)))


def _episodes(visit: Visit) -> None:
    """「UTI 3 times last year」「前次 GDM」只寫在病史裡：以前的事。"""
    said = sorted({one.text.lower() for one in visit.ticked() if one.text in visit.planned}, key=len, reverse=True)

    def only_part(text: str) -> bool:
        """徵候寫「abscess」、診斷寫「scrotal abscess」：扣掉比較長的病名，診斷欄沒有再單獨寫到。"""
        longer, left = [each for each in said if text in each and text != each], visit.planned.lower()
        for each in longer:
            left = left.replace(each, " ")
        return bool(longer) and text not in left

    def before(one: Finding) -> bool:
        line = visit.beside(one)
        if only_part(one.text.lower()) or one.text not in visit.planned and _GIVEN.search(line) and _VACCINES.fullmatch(one.text):      # 「今天打水痘」
            return True
        return bool(re.match(r"O(?!34\.21)|N39\.0|N30|N10|N20|P(?!07)", one.code)) and not visit.decided(one) and one.text in line and bool(_BEFORE_THIS.search(line))
    visit.put_aside(before)


def _pregnancy(visit: Visit, by_trimester: Mapping[str, tuple[str, str, str]]) -> None:
    if any(re.match(r"O(?!0[0-8])", one.code) and visit.decided(one) for one in visit.ticked()):       # 診斷欄寫了產科的病：只寫在病史的產科史列出來就好
        visit.put_aside(lambda one: one.code[0] == "O" and not visit.decided(one))
    weeks = weeks_now(visit.lines)
    delivered = any(map(_DELIVERED.search, visit.lines))
    over = any(re.match(r"O0[0-8]|Z33\.2|Z39|O8[5-9]|O9[0-2]|F53|O72|O73", one.code) for one in visit.ticked()) or delivered
    current = not over and (weeks is not None or any(re.match(r"O(?!0[0-8]|8|9[0-2])|Z3[4A]", one.code) for one in visit.ticked()) or any(re.search(r"\bpregnant\b|\bpregnancy\b|懷孕中|孕婦", line, re.I) and not _NOT_THIS_ONE.search(line) for line in visit.plan))
    if current:
        for one in visit.ticked():                                  # 懷孕時另外有代碼的病
            for pattern, code, keep in _IN_PREGNANCY:
                if pattern.match(one.code):
                    code = "O46.90" if code == "O20.9" and (weeks or 0) >= 20 else code
                    together = bool(_PREGNANCY_WORD.search(visit.beside(one)))
                    if keep is None:
                        visit.add(code, one, spare=True)
                    elif together and not keep:
                        visit.change(one, code)
                    else:
                        visit.add(code, one, spare=not together, first=True)
                    break
    elif delivered:
        for one in [one for one in visit.ticked() if one.code == "N61.0" and (_DELIVERED.search(visit.beside(one)) or _NURSING.search(visit.beside(one)))]:
            visit.change(one, "O91.22")
    else:                                                           # 沒有懷孕：「早產史」是過去病史
        for one in [one for one in visit.ticked() if one.code == "O09.219"]:
            visit.put_aside(lambda each, one=one: each is one)
            visit.add("Z87.51", one, spare=True)
    for one in [one for one in visit.found if one.code == "O24.419"]:
        lines = [line for line in visit.lines if one.text in line]
        kinds = {code for line in lines for pattern, code in ((r"insulin(?! resist)|胰島素", "O24.414"), (r"metformin|glyburide|OAD|oral|口服", "O24.415"), (r"\bdiet|A1\b|飲食", "O24.410")) if re.search(pattern, line, re.I)}
        near = kinds or {code for line in visit.plan for pattern, code in ((r"insulin(?! resist)|胰島素", "O24.414"), (r"metformin|OAD", "O24.415"), (r"\bdiet|飲食", "O24.410")) if re.search(pattern, line, re.I)}
        for code in ("O24.414", "O24.415", "O24.410"):              # 又打胰島素又控制飲食：照官方寫胰島素
            if code in near:
                visit.change(one, code) if kinds else visit.add(code, one, spare=True)
                break
    if weeks is not None and not over:
        which = 0 if weeks < 14 else 1 if weeks < 28 else 2
        for one in list(visit.found):
            if one.code in by_trimester and by_trimester[one.code][which]:
                visit.change(one, by_trimester[one.code][which])
            elif one.code == "O42.90":
                visit.change(one, "O42.92" if weeks >= 37 else by_trimester["O42.919"][which])
            elif one.code == "O47.9":
                visit.change(one, "O47.1" if weeks >= 37 else by_trimester["O47.00"][which])
    _supervised(visit, weeks if not over else None, by_trimester)


def _supervised(visit: Visit, weeks: int | None, by_trimester: Mapping[str, tuple[str, str, str]]) -> None:
    """產檢：第幾胎、有沒有別的產科診斷，再加週數。"""
    text = "\n".join(visit.lines)
    once = re.search(r"\bG\s?(\d)\s*P\s?\d", text, re.I)
    gravida = int(once[1]) if once else 1 if re.search(r"第一胎|初產|(?<!非)初孕|\bprimi", text, re.I) else 2 if re.search(r"第[二三四]胎|經產|\bmulti(?:para|gravida|parous)", text, re.I) else 0
    if gravida > 1:
        for one in [one for one in visit.found if one.code[:6] == "O09.51"]:         # 「AMA, multipara」不是高齡初產
            visit.change(one, f"O09.52{one.code[6:]}")
    if weeks is not None and not any(re.match(r"O|Z3[24]", one.code) for one in visit.ticked()) and (said := re.search(r"[^\n;；。]*(?:\bpregnan(?:cy|t)\b|\bIUP\b|產檢|prenatal|antenatal|懷孕|妊娠)[^\n;；。]*", visit.planned, re.I)) and not _NOT_THIS_ONE.search(said[0]):
        visit.add("Z34.90", visit.blank._replace(text=said[0].strip()))              # 「Pregnancy 28 wks, normal」就是產檢
    if re.search(r"low(?:er)? (?:segment )?transverse|\bLS?TCS\b|\bLSCS\b", text, re.I):
        for one in [one for one in visit.ticked() if one.code == "O34.219"]:
            visit.change(one, "O34.211")
    which = "0" if weeks is None else "1" if weeks < 14 else "2" if weeks < 28 else "3"
    checks = [one for one in visit.ticked() if one.code[:3] == "Z34"]
    for one in checks:
        visit.change(one, f"Z34.{'0' if gravida == 1 else '8' if gravida else '9'}{which}")
    if any(re.match(r"O(?!8[0-4])", one.code) for one in visit.ticked()):       # O 章的病和 Z34 不能一起（官方 Excludes1）
        visit.found = [one for one in visit.found if one.code[:3] != "Z34" or one.unsure]
    if any(one.code == "Z32.01" for one in visit.ticked()):         # 只是驗到懷孕，還不是產檢
        visit.put_aside(lambda one: one.code[:3] == "Z34" and bool(re.search("early", one.text, re.I)))
    if weeks is None:
        return
    last = next((one for one in reversed(visit.ticked()) if re.match(r"O|Z34", one.code)), None)
    if last:
        visit.add("Z3A.01" if weeks < 8 else "Z3A.49" if weeks > 42 else f"Z3A.{weeks:02}", last)


def _childhood(visit: Visit) -> None:
    text = "\n".join(visit.lines)
    days = _days_old(text)
    baby = days is not None or bool(re.search(r"\bnewborn\b|\bneonat|新生兒", text, re.I)) and not _OLDER.search(text)
    if baby:
        for one in visit.ticked():
            if one.code in _NEWBORN:
                visit.change(one, _NEWBORN[one.code])
    for one in visit.ticked():
        if one.code in ("Z00.110", "Z00.111", "Z00.129"):
            if days is not None:
                visit.change(one, "Z00.110" if days < 8 else "Z00.111")
            elif one.code != "Z00.129" and _OLDER.search(text):
                visit.change(one, "Z00.129")
            elif one.code != "Z00.129":                             # 沒寫幾天大：8 天內、8 至 28 天是兩個代碼
                visit.add("Z00.111", one, spare=True)
                visit.put_aside(lambda each: each.code == "Z00.110")
        elif one.code == "P07.30":
            at = [m for line in (visit.beside(one), *visit.history) for m in _BORN_AT.finditer(line)]
            week = next((int(m[1] or m[2]) for m in at if 22 < int(m[1] or m[2]) < 37), 0)
            visit.change(one, "P07.30" if not week else f"P07.3{week - 27}" if week > 27 else f"P07.2{week - 21}")
    for one in visit.ticked():
        if one.code in ("P07.10", "P07.00") and (weighed := _BIRTH_WEIGHT.search(text)):
            code = next((code for below, code in _WEIGHTS if int(weighed[1]) < below), "")
            if code[:5] == one.code[:5]:
                visit.change(one, code)


def _said_in(text: str, line: str) -> bool:
    """這一句有沒有寫到：同一個病別處寫 ureter stone、這裡寫 ureteral stone 也算。"""
    return text in line or text.isascii() and all(word[:5] in line.lower() for word in text.lower().split())


def _pairs(visit: Visit) -> None:
    """兩件事合成一個代碼：寫在同一句的直接用，分開寫的只列出來。"""
    for one_kind, other_kind, joined, keep in _PAIRS:
        one = next((each for each in visit.found if one_kind.match(each.code) and not each.unsure), None)
        other = next((each for each in visit.found if other_kind.match(each.code) and not each.unsure and each is not one), None)
        if not one or not other or one.spare and other.spare:
            continue
        line = next((line for line in visit.plan if _said_in(one.text, line) and _said_in(other.text, line)), "")
        if not line:
            if not one.spare:
                visit.add(joined, one, spare=True)
            continue
        visit.found = [each for each in visit.found if each is not other] if not keep else [each._replace(spare=False) if each is other else each for each in visit.found]
        both = one._replace(spare=False, text=f"{one.text}＋{other.text}")
        visit.found = [both if each is one else each for each in visit.found]
        visit.change(both, joined)
    if infected := next((one for one in visit.ticked() if one.code == "T83.511A"), None):      # 官方：另加代碼寫是哪一種感染
        visit.add("N39.0", infected)
    if any(one.code == "N40.1" for one in visit.ticked()):
        for one in visit.found:
            if one.code == "R33.9":                                 # N40.1 底下寫明：合併尿滯留另加 R33.8
                visit.change(one, "R33.8")
                break
