"""照官方清單的說明選碼：同一個病有嬰兒、男女分開的代碼時用病歷寫的年齡和性別；官方規定不並列的兩個只留一個。

使用者定案（2026-12-30）：未滿 1 歲算嬰兒；官方合併的照書，留一個，另一個列出來不先勾。
"""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from typing import TYPE_CHECKING

from .quick import rule

if TYPE_CHECKING:
    from .notes import Finding

_MONTHS = rule(r"(?<![\d./])(\d{1,2})\s*-?\s*(?:m/o|mo/o|months?[\s-]*old|個?月大)", re.I)
_BABY = rule(r"(?<![\d./])\d{1,3}\s*-?\s*(?:d/o|w/o\b(?= (?:baby|boy|girl|infant|newborn))|(?:days?|weeks?|wks?)[\s-]*old|[天週周]大)|\bnewborns?\b|\bneonates?\b|新生兒", re.I)
_YEARS = rule(r"(?<![\d./])\d{1,3}\s*-?\s*(?:y/?o\b|y\d|yrs?\b|years?[\s-]*old|歲)", re.I)
#: 「60 y/o male」「M/35」「30歲女性」；只寫「45F」的要在一句的開頭（「RTC 3M」是三個月）；「mother (F/60)」前面有親屬就不算
#: 不是性別的：「DM 10 yrs, f/u」、食道癌「M/3」（中段）、「20F Foley」、「18F-FDG」
_AGED = r"(?:y/?o|yrs?[\s-]*old|years?[\s-]*old|year-old|m/o|months?[\s-]*old|歲|個?月大)"
_ALONE = r"\b(?![/-]|\.\w)"
_TUBE = r"(?!\s*[-(（]?\s*(?:Foley|Fr\b|cath|(?:chest |feeding |nasogastric |gastrostomy )?tube|sheath|drain|NG|PCN|DJ|D-?J|double|pigtail|dilat|introducer|FDG|PSMA|DOPA|NaF|F?PET|fluor))"
_SEX = rule(rf"(?<![\d./])\d{{1,3}}\s*-?\s*{_AGED}[\s,，-]*(?:(?P<m1>male\b|man\b|boy\b|M{_ALONE}|男)|(?P<f1>female\b|woman\b|girl\b|F{_ALONE}|女))"
            r"|(?<!\d )(?<![A-Za-z\d])(?:(?P<m0>male)|(?P<f0>female))\s*/\s*\d{1,3}(?!\d|\s*[/%])"
            r"|(?<![A-Za-z\d/])(?-i:(?P<m2>M)|(?P<f2>F))\s*/\s*(?:[1-9]\d|1[01]\d)(?!\d|\s*[/%])"
            rf"|(?:^|[\n;；。]\s*)(?:1[89]|[2-9]\d)(?:(?P<m3>M)|(?P<f3>F)){_ALONE}{_TUBE}(?!\s*(?:post|s/p|f/?u|later|ago|after))", re.I)
_RELATIVE = rule(r"(?:mother|father|sister|brother|wife|husband|spouse|son|daughter|family|FHx?|contact|roommate|[父母爸媽兄弟姊姐妹夫妻兒女][親子兒]?)[^\n;；。]{0,12}$", re.I)

_INFANT = {"L21.0": "L21.1", "L21.8": "L21.1", "L21.9": "L21.1", "L70.0": "L70.4", "L70.9": "L70.4"}
_WOMAN = {"E29.1": "E28.39", "N35.919": "N35.92", "N46.9": "N97.9"}
_MAN = {"N97.9": "N46.9"}
CODES = tuple(dict.fromkeys((*_INFANT.values(), *_WOMAN.values(), *_MAN.values())))

#: （留下的, 只列出來的）：官方「不包括」裡寫明的，兩個一起先勾就只留前面那個
_ONE_OF_TWO = tuple((rule(keep), rule(drop)) for keep, drop in (
    (r"T78\.3|D84\.1", r"L50"), (r"M32", r"L93"), (r"J45", r"J30"), (r"M31\.0", r"L95\.[89]"), (r"L66\.1", r"L43\.9"), (r"M34", r"L94\.2"), (r"M33", r"G72\.9"),
    (r"E10\.[1-8]", r"E10\.9"), (r"E11\.[1-8]", r"E11\.9"), (r"E13\.[1-8]", r"E13\.9"), (r"M62\.84", r"R54"), (r"Q37", r"Q3[56]"), (r"O24", r"E11\.9"), (r"D12", r"K63\.5"), (r"M80", r"M81"), (r"M15", r"M19\.9"), (r"C51|C60|C63\.2", r"C44\.9"), (r"Z01\.4", r"Z12\.4")))


def baby(text: str) -> bool:
    """病歷寫明未滿 1 歲。同時寫了幾歲的（以前的、家人的）不算。"""
    if _YEARS.search(text):
        return False
    months = [int(m[1]) for m in _MONTHS.finditer(text)]
    return max(months) < 12 if months else bool(_BABY.search(text))


def sex(text: str) -> str:
    """「M」「F」；沒寫、或兩種都有寫的是空的。"""
    said = {"M" if m["m0"] or m["m1"] or m["m2"] or m["m3"] else "F" for m in _SEX.finditer(text) if not _RELATIVE.search(text[:m.start()])}
    return said.pop() if len(said) == 1 else ""


#: 會好的病：只寫在「PH:」那一行、這次另外有確定的診斷時，多半已經好了
_HEALS = rule(r"A[04]|B0|B3[5-7]|B8[5-8]|L0|L27|L42|L51|J[0-2]|K3[5-7]|K52|N30|N39\.0|[ST]")
#: 「有AD病史」；「乾癬病史10年」是病了十年，不算
_ONCE_HAD = rule(r"(?:有|曾有|過去有|以前有|本身有)\s*[^\s,，、;；。\n]{1,12}?\s*病史(?!\s*(?:\d|多|約|近|已|好幾|數))")
_SKIN = rule(r"L")
_PAST_LINE = rule(r"(?:PH|PMHx?|past (?:medical )?(?:history|hx)|過去病史)\s*[:：][^\n;；。]*", re.I)


def long_over(found: Sequence[Finding], text: str) -> list[Finding]:
    """「PH: herpes zoster」＋這次的「eczema」：帶狀疱疹改成列出來。這次也寫到的、慢性病不動。"""
    over: set[str] = set()
    for past, which in ((_PAST_LINE, _HEALS), (_ONCE_HAD, _SKIN)):
        if lines := [m[0] for m in past.finditer(text)]:
            said, now = "\n".join(lines).lower(), past.sub(" ", text).lower()
            over |= {one.code for one in found if not one.unsure and which.match(one.code) and one.text.lower() in said and one.text.lower() not in now}
    if not over:
        return list(found)
    if not any(not one.unsure and not one.spare and one.code not in over for one in found):
        return list(found)
    return [one._replace(spare=True) if one.code in over else one for one in found]


_VACCINE = rule(r"vaccin|immuni[sz]ation|疫苗|接種", re.I)
_GIVEN = rule(r"today|given|\bdone\b|\bdose\b|shot|#\s?\d|施打|來打|接種|注射|第\s?[一二三四1-4]\s?劑|今[天日]", re.I)


def _only_ordered(text: str) -> bool:
    """疫苗只寫在一長串醫囑裡（「Anoro 1 puff QD, flu vaccine, 肺復原」），沒有寫這次打了。"""
    lines = [line for line in text.split("\n") if _VACCINE.search(line)]
    return bool(lines) and all(re.search(r"[,，]", line) and not _GIVEN.search(line) for line in lines)


def settle(found: Sequence[Finding], text: str, history: str, names: Mapping[str, str], have: Collection[str]) -> list[Finding]:
    """`text`：這一次的病歷；`history`：其中的病史欄（性別寫在這裡）。"""
    every = list(found)
    if any(one.code in _INFANT for one in every) and baby(text):
        every = _changed(every, _INFANT, names)
    if any(one.code in _WOMAN or one.code in _MAN or one.code[:3] == "C50" for one in every) and (whose := sex(history)):
        every = _changed(every, _WOMAN if whose == "F" else _MAN, names)
        if whose == "M":                                            # C50.-1- 女性、C50.-2- 男性
            men = {one.code: f"{one.code[:5]}2{one.code[6:]}" for one in every if one.code[:3] == "C50" and one.code[5:6] == "1"}
            every = _changed(every, men, names)
    if any(one.code[:3] == "G30" and not one.unsure and not one.spare for one in every):      # 阿茲海默症的失智：F02，不是「未明示的失智症」F03；沒寫輕重時 F03 是 9、F02 是 8
        every = _changed(every, {one.code: f"F02.{one.code[4].replace('9', '8')}{one.code[5:]}" for one in every if one.code[:4] == "F03."}, names)
    ready = [one.code for one in every if not one.unsure and not one.spare]
    if any(code[:3] == "N18" for code in ready) and not any(re.match(r"I1[0-3]", code) for code in (*ready, *have)):       # 病史寫「HTN with CKD」，這次寫「HTN, CKD stage 3b」
        every = [one._replace(spare=False) if one.code == "I12.9" and one.spare and not one.unsure else one for one in every]
    if any(code != "Z23" for code in ready) and "Z23" in ready and _only_ordered(text):
        every = [one._replace(spare=True) if one.code == "Z23" else one for one in every]
    for keep, drop in _ONE_OF_TWO:
        if any(drop.match(code) for code in ready) and any(keep.match(code) for code in (*ready, *have)):
            every = [one._replace(spare=True) if drop.match(one.code) and not one.unsure else one for one in every]
    return every


def _changed(found: Sequence[Finding], table: Mapping[str, str], names: Mapping[str, str]) -> list[Finding]:
    there = {one.code for one in found}
    return [one._replace(code=new, name=names[new], better=None, finer=None, plain=None) if (new := table.get(one.code, "")) and new in names and new not in there else one for one in found]
