"""內科的寫法：同一個病的型別、輕重、急慢性、併發症，順序怎麼寫都看得懂。

「asthma, moderate persistent」「AF, persistent」「stage 4 CKD」「poorly controlled type 2 diabetes with neuropathy」——
官方名稱只有一種順序，病歷卻什麼順序都有。這裡先找到病名（`_Kind.head`），再往前後把緊接著的修飾字接起來
（`_reach`；中間隔了別的病、「no」「r/o」就停），最後照官方英文索引組出代碼。

  * 只讀接在同一個病名上的字；沒有修飾字的交還給原來的病名表（回空的）。
  * 兩個各自寫的病（「MR and TR」）不合併，只由 `better` 提議，要醫師按了才換（使用者定案 2026-12-28）。
  * 兩個字母的縮寫只有勾了那一科才認（`_OWNED`）。
  * 組出來的代碼要在健保署清單裡（`notes.Reader` 查不到就不用；測試把每一種組合都查一遍）。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from functools import lru_cache
from typing import NamedTuple

HEART, CHEST, KIDNEY, HORMONE, GUT, GERMS = "心臟血管", "胸腔", "腎臟泌尿", "內分泌與代謝", "腸胃肝膽", "感染"


class Found(NamedTuple):
    start: int
    end: int
    codes: tuple[str, ...]
    sure: bool = True                   # False：官方沒有寫明用哪一個，幾個都列出來問
    better: str = ""                    # 「建議改成…」


class _Kind(NamedTuple):
    head: re.Pattern[str]
    words: tuple[tuple[str, str], ...]  # 標籤、寫法
    make: Callable[[Mapping[str, str]], tuple[str, ...]]
    peek: frozenset[str]                # 只看、不收進來的：自己也是一個診斷（「COPD with pneumonia」的 pneumonia）


#: 修飾字後面要是這些才算，不然是在說下一個病：「CHF, acute gouty arthritis」
_STOP = r"(?=\s*(?:[,，、;；.()（）/:：+&]|$|(?<=\s)[一-鿿]|(?<![一-鿿])[一-鿿]|\b(?:with|w/|and|due|s/p|under|on|in|c)\b))"
_WITH_EN, _WITH_ZH = r"with|w/|c(?=\s)|due to|d/t|caused by|secondary to|2/2|complicated (?:with|by)|related to", r"合併|併發?|伴有?|引起的?|造成的?|導致的?"
_WITH = rf"\b(?:{_WITH_EN})(?![A-Za-z])|{_WITH_ZH}"
_NEUTRAL = (r"(?:LV)?EF\s*[:=~<]?\s*\d+(?:\s*-\s*\d+)?\s*%?|NYHA\s*(?:Fc|class|func?t?ional class)?\s*[:.]?\s*(?:I{1,3}V?|IV|[1-4])(?:\s*-\s*(?:I{1,3}V?|IV|[1-4]))?|(?:Hb)?A1c\s*[:=]?\s*\d+(?:\.\d+)?\s*%?|on insulin|(?:well[- ]|partly |partially |un)?controlled|stable"
            r"|(?:RVR|SVR|rapid ventricular response)|[1-3]\s*-?\s*V-?D|s/p (?:PCI|CABG|PTCA|stent(?:ing)?|DES|BMS)(?: \d{4})?|GOLD\s*(?:stage |grade )?[1-4A-E]{1,2}|group\s*[A-E]\b|GINA (?:step )?\d|bilateral lungs?|(?:right |left )?(?:upper|middle|lower) lobe|R[UML]L|L[UL]L"
            r"|Child(?:[- ]?Pugh)?\s*(?:class |score )?[A-C]?\d*\b|(?:de)?compensated|poor intake|CD4\s*(?:count)?\s*[:=]?\s*\d+|(?:RPR|VDRL)\s*(?:1\s*:\s*\d+)?|\d+(?:\s*-\s*\d+)?\s*%|CAG(?: showed?| revealed)?|multiple|small|large|recurrent|chronic(?=\s+kidney)")
#: 一次走一步，走過就不回頭（`(?>…)`）：不然「A1c 7.2 A1c 7.5 …」每多一個，時間就變四倍
_GAP = rf"(?>[\s,，、/&+()（）:：\-]|\b(?:{_WITH_EN}|and|the|in|of|by|is|was|its|disease|type|status)(?![A-Za-z])|w/|{_WITH_ZH}|及|和|與|的|為|{_NEUTRAL})*?"
#: 前面的修飾字和病名之間：只有空白，或「與…有關的」
_CLOSE = r"(?>[\s\-]|\b(?:type|related|associated|induced|with|due to|caused by|complicated with|of the|of|in)\b|相關|引起的?|合併|併發?|的|性)*"
#: 緊接在修飾字後面：沒有、還沒確定、只是檢查
_NOT_SO = re.compile(r"\s*(?:[(（]?\s*[-−–](?=\s*(?:[)）,，;；/.]|$))|[(（]?\s*[?？]|[:：]?\s*(?:neg(?:ative)?|pending|ruled out|excluded|denied|absent|screen\w*|survey|vaccin\w*|Ab|Ag|IgM|IgG|PCR|titer|risk|prevention|prophyla\w*|likely|suspected)\b|陰性|待|排除|篩檢|疫苗|檢查|預防|可能)", re.I)
_LETTERS = re.compile(r"[A-Z]{2,4}\d?")


def _kind(head: str, words: Mapping[str, str], make: Callable[[Mapping[str, str]], tuple[str, ...]], peek: str = "") -> _Kind:
    """`words`：標籤 → 寫法。標籤最後是「_」的，後面要接得上（`_STOP`）才算。"""
    return _Kind(re.compile(rf"(?:(?<![A-Za-z\-])(?:{head})(?![A-Za-z]))", re.I), tuple(words.items()), make, frozenset(peek.split()))


@lru_cache(maxsize=None)
def _around(words: tuple[tuple[str, str], ...]) -> tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str]]:
    """（接在後面的一個修飾字, 接在前面的, 病名自己就寫了的（HFrEF、T2DM））。第一次用到才編譯，開程式不多等。"""
    def one(label: str, said: str, last: bool) -> str:
        return rf"(?P<{label.rstrip('_')}>(?:{said}))" + (rf"(?:{_STOP}|(?=[\s\-]+(?:{plain})))" if last and label.endswith("_") else "")
    plain = "|".join(said for _label, said in words)
    every, simple = ("|".join(one(label, said, last) for label, said in words) for last in (True, False))
    edge = r"(?<![A-Za-z])"
    return re.compile(rf"{_GAP}{edge}(?:{every})(?![A-Za-z])", re.I), re.compile(rf"{edge}(?:{simple})(?P<close>{_CLOSE})\Z", re.I), re.compile(simple, re.I)


def _reach(kind: _Kind, clause: str, head: re.Match[str], stop: int) -> tuple[int, int, dict[str, str]]:
    """病名往前、往後接得上的修飾字：（從哪裡, 到哪裡, {標籤: 寫的字}）。"""
    start, end = head.span()
    if not kind.words:
        return start, end, {}
    after, before, inside = _around(kind.words)
    said = {label: text for m in inside.finditer(head[0]) for label, text in m.groupdict().items() if text}
    at = end
    while m := after.match(clause, at, stop):
        label = m.lastgroup or ""
        if m.end() == at or _NOT_SO.match(clause, m.end()):
            break
        said[label] = f"{said[label]} {m[label]}" if label in said else m[label]
        if re.search(_WITH, clause[at:m.start(label)], re.I):
            said["with"] = said.get("with", "") + f" {label}"
        if label in kind.peek:
            break
        at = end = m.end()
    while m := before.search(clause, 0, start):
        label = next(name for name, text in m.groupdict().items() if text and name != "close")
        if m.start() == start or label in kind.peek:
            break
        said[label] = f"{m[label]} {said[label]}" if label in said else m[label]
        said["with"] = said.get("with", "") + f" {label}"
        start = m.start()
    return start, end, said


def _side(text: str, right: str = "1", left: str = "2", both: str = "3", none: str = "9") -> str:
    r, l_ = bool(re.search(r"\b(?:right|rt|r|OD)\b|右", text, re.I)), bool(re.search(r"\b(?:left|lt|l|OS)\b|左", text, re.I))
    return both if r and l_ or re.search(r"\b(?:bilateral|both|bil|OU)\b|雙|兩", text, re.I) else right if r else left if l_ else none


# ── 心臟血管 ──
def _heart_failure(q: Mapping[str, str]) -> tuple[str, ...]:
    kind = "4" if "both" in q or "sys" in q and "dia" in q else "2" if "sys" in q else "3" if "dia" in q else ""
    worse = "worse" in q or "acute" in q and "chronic" in q
    pace = "3" if worse else "1" if "acute" in q else "2" if "chronic" in q else "0"
    if kind:
        return (f"I50.{kind}{pace}",)
    if "right" in q:
        return (f"I50.81{pace}",)
    return ("I50.82",) if "two" in q else ("I50.84",) if "end" in q else ()


def _fibrillation(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("I48.11",) if "long" in q else ("I48.21",) if "perm" in q else ("I48.19",) if "pers" in q else ("I48.0",) if "parox" in q else ("I48.20",) if "chronic" in q else ()


def _flutter(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("I48.4",) if "atyp" in q else ("I48.3",) if "typ" in q else ()


def _coronary(q: Mapping[str, str]) -> tuple[str, ...]:
    if "alone" in q:
        return ("I25.10",)
    if "ua" in q:                                       # 「unstable angina, CAG: 3VD」
        return ("I25.110",) if "vessels" in q else ()
    return next(((code,) for label, code in (("unstable", "I25.110"), ("spasm", "I25.111"), ("refractory", "I25.112"), ("steady", "I25.118"), ("angina", "I25.119")) if label in q), ())


def _infarction(q: Mapping[str, str]) -> tuple[str, ...]:
    return next(((code,) for label, code in (("lm", "I21.01"), ("lad", "I21.02"), ("rca", "I21.11"), ("lcx", "I21.21"), ("ant", "I21.09"), ("inf", "I21.19"), ("lat", "I21.29")) if label in q), ())


def _aortic(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("I35.2",) if "both" in q or "s" in q and "r" in q else ("I35.0",) if "s" in q and "bad" in q else ("I35.1",) if "r" in q and "bad" in q else ()


def _mitral(q: Mapping[str, str]) -> tuple[str, ...]:
    if "s" in q and "r" in q:
        return ("I05.2",)
    return (*(("I34.1",) if "fall" in q else ()), "I34.0") if "r" in q and ("bad" in q or "fall" in q) and "rheum" not in q else ()


_VEINS = (("iliac", "2"), ("fem", "1"), ("pop", "3"), ("tib", "4"), ("pero", "5"), ("muscle", "6"))


def _vein(q: Mapping[str, str]) -> tuple[str, ...]:
    side, old = _side(q.get("side", "")), "chronic" in q and "acute" not in q
    if "arm" in q:
        return (f"I82.{'7' if old else '6'}2{side}",)
    kind = "5" if old else "4"
    if where := [digit for label, digit in _VEINS if label in q]:
        return tuple(f"I82.{kind}{digit}{side}" for digit in where)
    if "prox" in q or "dist" in q:
        return (f"I82.{kind}{'Y' if 'prox' in q else 'Z'}{side}",)
    return (f"I82.{kind}0{side}",) if q.keys() & {"side", "chronic", "acute"} else ()


def _embolism(q: Mapping[str, str]) -> tuple[str, ...]:
    if "chronic" in q and "acute" not in q:
        return ("I27.82",)
    if "saddle" in q:
        return ("I26.02" if "pulmonale" in q else "I26.92",)
    if "sub" in q:
        return ("I26.94" if "many" in q else "I26.93",)
    return ("I26.09",) if "pulmonale" in q else ("I26.99",) if q.keys() & {"acute", "side", "many"} else ()


def _lung_pressure(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("I27.24",) if "clot" in q else ("I27.22",) if "left" in q else ("I27.23",) if "lung" in q else ()


def _pressed_heart(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("I11.0", "I50.9") if "fails" in q else ("I11.9",)


# ── 胸腔 ──
def _asthma(q: Mapping[str, str]) -> tuple[str, ...]:
    if "copd" in q:
        return ("J44.9", "J45.909")
    how = "5" if "sev" in q else "4" if "mod" in q else "3" if "mild" in q else "2" if "inter" in q else ""
    state = "2" if "status" in q else "1" if "flare" in q else ""
    if how:
        return (f"J45.{how}{state or '0'}",)
    return (f"J45.90{state}",) if state else ("J45.991",) if "cough" in q else ("J45.990",) if "sport" in q else ()


def _copd(q: Mapping[str, str]) -> tuple[str, ...]:
    infected = "infection" in q and "infection" in q.get("with", "")
    return (*(("J44.0",) if infected else ()), *(("J44.1",) if "flare" in q else ()))


def _breathing(q: Mapping[str, str]) -> tuple[str, ...]:
    pace = "2" if "onchronic" in q or "acute" in q and "chronic" in q else "0" if "acute" in q else "1" if "chronic" in q else "9"
    gas = [digit for label, digit in (("oxygen", "1"), ("dioxide", "2")) if label in q]
    return tuple(f"J96.{pace}{digit}" for digit in gas or ("0",)) if gas or pace != "9" else ()


def _bronchi(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("J47.0",) if "infection" in q and "infection" in q.get("with", "") else ("J47.1",) if "flare" in q else ()


def _tuberculosis(q: Mapping[str, str]) -> tuple[str, ...]:
    return next(((code,) for label, code in (("pleura", "A15.6"), ("node", "A18.2"), ("miliary", "A19.9"), ("brain", "A17.0"), ("spine", "A18.01"), ("belly", "A18.31"), ("sac", "A18.84"), ("lung", "A15.0")) if label in q), ())


#: 菌名：標籤、寫法、當成病因時的代碼、肺炎的代碼、敗血症的代碼
_GERMS = (
    ("ecoli", r"(?:ESBL[- ]?)?(?:E\.? ?coli|Escherichia coli)|大腸桿菌", "B96.20", "J15.5", "A41.51"),
    ("kp", r"(?:K\.? ?pneumoniae?|Klebsiella(?: pneumoniae?)?|KP(?=\s|$)|克雷伯氏?菌)", "B96.1", "J15.0", "A41.59"),
    ("mrsa", r"MRSA|methicillin[- ]resistant (?:S\.? ?aureus|staph\w*(?: aureus)?)", "B95.62", "J15.212", "A41.02"),
    ("mssa", r"MSSA|methicillin[- ]susceptible (?:S\.? ?aureus|staph\w*(?: aureus)?)", "B95.61", "J15.211", "A41.01"),
    ("staph", r"S\.? ?aureus|staph(?:ylococcus)?\.? aureus|金黃色葡萄球菌", "B95.61", "J15.211", "A41.01"),
    ("pa", r"Pseudomonas(?: aeruginosa)?|P\.? ?aeruginosa|PsA(?=\s+(?:pneumonia|bacteremia|UTI))|綠膿桿菌", "B96.5", "J15.1", "A41.52"),
    ("pneumo", r"pneumococc\w+|S(?:trep(?:tococcus)?)?\.? ?pneumoniae|肺炎(?:鏈球菌|雙球菌)", "B95.3", "J13", "A40.3"),
    ("gas", r"GAS|group A strep\w*|S(?:trep(?:tococcus)?)?\.? ?pyogenes", "B95.0", "J15.4", "A40.0"),
    ("gbs", r"GBS|group B strep\w*|S(?:trep(?:tococcus)?)?\.? ?agalactiae", "B95.1", "J15.3", "A40.1"),
    ("vir", r"viridans(?: group)? strep\w*|strep(?:tococcus)?\.? viridans|VGS", "B95.4", "J15.4", "A40.8"),
    ("ec", r"enterococc\w+|E\.? ?faec(?:alis|ium)|VRE", "B95.2", "", "A41.81"),
    ("prot", r"Proteus(?: mirabilis)?|P\.? ?mirabilis", "B96.4", "J15.6", "A41.59"),
    ("acin", r"Acinetobacter(?: baumannii)?|A\.? ?baumannii|CRAB", "B96.89", "J15.6", ""),
    ("serr", r"Serratia(?: marcescens)?", "B96.89", "J15.6", "A41.53"),
)
_GERM_WORDS = {label: said for label, said, *_codes in _GERMS}
#: 只有肺炎用得到的病原
_LUNG_GERMS = (
    ("myco", r"Mycoplasma(?: pneumoniae)?|黴漿菌", ("J15.7",)), ("hib", r"H(?:a?emophilus)?\.? ?influenzae?", ("J14",)), ("legio", r"Legionella(?: pneumophila)?|退伍軍人菌", ("A48.1",)),
    ("chlam", r"Chlamyd\w+(?: pneumoniae)?", ("J16.0",)), ("rsv", r"RSV", ("J12.1",)), ("adeno", r"adenovir\w+", ("J12.0",)), ("para", r"parainfluenza", ("J12.2",)), ("hmpv", r"hMPV|metapneumovirus", ("J12.3",)),
    ("covid", r"COVID(?:-?\s?19)?(?: infection)?|SARS-CoV-2|新冠", ("U07.1", "J12.82")), ("flu", r"(?:influenza|flu)(?: type)? [AB](?: virus)?|[AB]型流感|流感\s?[AB]型", ("J10.00",)),
    ("pjp", r"PJP|PCP|pneumocystis(?: jirovecii| carinii)?", ("B59",)), ("cmv", r"CMV", ("B25.0",)), ("aspir", r"aspiration|吸入性", ("J69.0",)), ("viral", r"viral", ("J12.9",)),
)


def _pneumonia(q: Mapping[str, str]) -> tuple[str, ...]:
    return (*(lung for label, _said, _cause, lung, _blood in _GERMS if label in q and lung), *(code for label, _said, codes in _LUNG_GERMS if label in q for code in codes))


# ── 腎臟 ──
_STAGES = {"1": "N18.1", "i": "N18.1", "2": "N18.2", "ii": "N18.2", "3": "N18.30", "iii": "N18.30", "3a": "N18.31", "3b": "N18.32", "iiia": "N18.31", "iiib": "N18.32", "4": "N18.4", "iv": "N18.4", "5": "N18.5", "v": "N18.5",
           "一": "N18.1", "二": "N18.2", "三": "N18.30", "四": "N18.4", "五": "N18.5"}
_STAGE = r"(?:(?:end )?(?:stage|st\.?|grade|gr\.?)\s*|G)(?:[1-5]|IV|V|I{1,3})\s?[ab]?(?:/?A[1-3])?|第?[1-5一二三四五]\s?[ab]?期|(?<=[Dd] )[1-5][ab]?|(?<=[CDcd][Kk][Dd])[1-5][ab]?"


def _staged(text: str) -> str:
    m = re.search(r"(iv|v|i{1,3}|[1-5]|[一二三四五])\s?([ab])?(?:/?a[1-3])?期?$", text.strip().lower())
    return "" if not m else _STAGES.get(m[1] + (m[2] or "")) or _STAGES[m[1]]


def _kidney(q: Mapping[str, str]) -> tuple[str, ...]:
    if "hd" in q:
        stage = "N18.6"
    elif not (stage := _staged(q.get("stage", ""))):
        return ()
    return (*(("E11.22",) if "sugar" in q else ()), *(("I12.0" if stage in ("N18.5", "N18.6") else "I12.9",) if "pressure" in q else ()), stage)


def _nephrotic(q: Mapping[str, str]) -> tuple[str, ...]:
    return next(((code,) for label, code in (("minimal", "N04.0"), ("focal", "N04.1"), ("membranoprol", "N04.5"), ("membranous", "N04.2"), ("mesangial", "N04.3"), ("lupus", "M32.14"), ("sugar", "E11.21")) if label in q), ())


def _contrast(_q: Mapping[str, str]) -> tuple[str, ...]:
    return ("N14.11",)


def _kidney_stone(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("N13.2",) if "swollen" in q and "swollen" in q.get("with", "") else ()


# ── 內分泌與代謝 ──
_EYE = {"mild": "2", "mod": "3", "sev": "4"}


def _diabetes(q: Mapping[str, str]) -> tuple[str, ...]:
    kind = "E09" if "drug" in q else "E13" if "pancreas" in q else "E10" if re.search(r"1|(?<![I])I(?![ID])|一|IDDM", q.get("one", ""), re.I) else "E11"
    found = [f"{kind}.{how}" for label, how in _SUGAR if label in q]
    if "eye" in q or "npdr" in q or "pdr" in q:
        edema, side = "macula" in q, _side(q.get("side", ""))
        if "pdr" in q:
            found.append(f"{kind}.35{'1' if edema else '9'}{side}")
        elif "npdr" in q:
            level = next((digit for word, digit in _EYE.items() if re.search({"mild": "mild|輕", "mod": "moderate|中", "sev": "severe|重"}[word], q.get("degree", "") + q["npdr"], re.I)), "2")
            found.append(f"{kind}.3{level}{'1' if edema else '9'}{side}")
        else:
            found.append(f"{kind}.31{'1' if edema else '9'}")
    if "ckd" in q:
        found = [one for one in found if one[-3:] != ".21"]
        found += [f"{kind}.22", *([stage] if (stage := _staged(q.get("stage", ""))) else [])]
    if "dka" in q and kind != "E11" or "dka" in q:
        found.append(f"{kind}.{'11' if 'coma' in q else '10'}")
    if not found and "wild" in q:                       # 「uncontrolled DM」：官方要先分高血糖還是低血糖
        return (f"{kind}.9", f">{kind}.65")
    return tuple(found) or ((f"{kind}.9",) if kind in ("E09", "E13") else ())


_SUGAR = (("high", "65"), ("low", "649"), ("hhs", "00"), ("kidney", "21"), ("poly", "42"), ("auto", "43"), ("nerve", "40"), ("vessel", "51"))


def _graves(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E05.01",) if "storm" in q else ("E05.00",)


def _low_thyroid(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E06.3",) if "hashi" in q else ("E89.0",) if "after" in q else ()


def _low_parathyroid(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E89.2",) if "after" in q else ()


def _adrenal(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E27.2",) if "crisis" in q else ("E27.3",) if "drug" in q else ("E27.1",) if "first" in q else ()


def _cushing(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E24.2",) if "drug" in q else ("E24.0",) if "pituitary" in q else ()


def _lipids(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("E78.2",) if "tg" in q else ()


def _bones(q: Mapping[str, str]) -> tuple[str, ...]:
    if "spine" in q:
        return ("M80.08XA",)
    if "hip" in q:
        return (f"M80.05{_side(q['hip'] + q.get('side', ''), both='9')}A",)
    return ("M81.8",) if "drug" in q else ()


# ── 腸胃肝膽 ──
def _reflux(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("K21.01" if "bleed" in q else "K21.00",) if "burnt" in q else ()


def _cirrhosis(q: Mapping[str, str]) -> tuple[str, ...]:
    drink, water = "drink" in q, "water" in q
    if not q.keys() - {"with"}:
        return ()
    base = f"K70.3{'1' if water else '0'}" if drink else "K74.3" if "pbc" in q else "K74.69" if "crypto" in q else "K74.60"
    varix = (f"I85.1{'1' if re.search('bleed|hemorrh|rupture|出血|破裂', q['varix'], re.I) else '0'}",) if "varix" in q else ()
    return (base, *(("R18.8",) if water and not drink else ()), *varix, *(("K76.82",) if "coma" in q else ()), *(("K76.6",) if "portal" in q else ()), *(("K65.2",) if "sbp" in q else ()),
            *(("B18.1",) if "hbv" in q else ()), *(("B18.2",) if "hcv" in q else ()), *(("K75.81",) if "fat" in q else ()))


def _ulcer(q: Mapping[str, str]) -> tuple[str, ...]:
    organ = "K26" if "duo" in q else "K25" if "gas" in q else "K27"
    bleed, hole = "bleed" in q, "hole" in q
    pace = 0 if "acute" in q else 4
    worst = 2 if bleed and hole else 1 if hole else 0 if bleed else 3
    return (f"{organ}.{pace + worst if worst < 3 else 3 if pace == 0 else 7 if 'chronic' in q else 9}",) if bleed or hole or "acute" in q or "chronic" in q else ()


def _crohn(q: Mapping[str, str]) -> tuple[str, ...]:
    where = "8" if "both" in q or "small" in q and "colon" in q else "0" if "small" in q else "1" if "colon" in q else "9"
    return _bowel("K50", where, q) if where != "9" or q.keys() & _TROUBLE.keys() else ()


def _colitis(q: Mapping[str, str]) -> tuple[str, ...]:
    where = next((digit for label, digit in (("pan", "0"), ("recto", "3"), ("rectum", "2"), ("left", "5")) if label in q), "9")
    return _bowel("K51", where, q) if where != "9" or q.keys() & _TROUBLE.keys() else ()


_TROUBLE = {"bleed": "1", "block": "2", "fistula": "3", "pus": "4"}


def _bowel(kind: str, where: str, q: Mapping[str, str]) -> tuple[str, ...]:
    trouble = [digit for label, digit in _TROUBLE.items() if label in q]
    return tuple(f"{kind}.{where}1{digit}" for digit in trouble) or (f"{kind}.{where}0",)


def _pancreas(q: Mapping[str, str]) -> tuple[str, ...]:
    if "chronic" in q and "acute" not in q:
        return ("K86.0",) if "drink" in q else ("K86.1",)
    dead = "2" if "infected" in q else "1" if "dead" in q else "0"
    cause = "1" if "stone" in q else "2" if "drink" in q else "3" if "drug" in q else "8" if "tg" in q else "9"
    return (f"K85.{cause}{dead}", *(("E78.1",) if "tg" in q else ())) if cause != "9" or dead != "0" else ()


def _gallstone(q: Mapping[str, str]) -> tuple[str, ...]:
    """膽結石、總膽管結石、膽囊炎、膽管炎寫在一起。各自寫的（「GB stone, acute cholecystitis」）不併。"""
    duct, bag, sore, tube = "cbd" in q, "gb" in q, q.get("bladder", ""), q.get("tube", "")
    linked = len([one for one in ("cbd", "gb", "bladder", "tube") if one in q]) > 1 and "with" in q
    if not linked or not (duct or bag):
        return ()
    pace = "6" if "acute" in sore and "chronic" in sore else "2" if re.search("acute|急", sore, re.I) else "4" if re.search("chronic|慢", sore, re.I) else "0"
    if duct and bag:
        return (f"K80.6{pace}",) if sore else ("K80.70",)
    if duct:
        return (f"K80.4{pace}",) if sore else (f"K80.3{'2' if re.search('acute|急', tube, re.I) else '0'}",) if tube else ()
    return ("K80.12" if pace == "6" else "K80.00" if pace == "2" else "K80.10",) if sore else ()


def _pouches(q: Mapping[str, str]) -> tuple[str, ...]:
    if "inflamed" in q:
        return (("K57.21" if "bleed" in q else "K57.20") if "hole" in q else "K57.33" if "bleed" in q else "K57.32",) if "colon" in q else ()
    return ("K57.31",) if "bleed" in q and "colon" in q else ()


def _cdiff(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("A04.71" if "again" in q else "A04.72",)


# ── 感染 ──
def _influenza(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("J10.00" if "letter" in q else "J11.00",) if "lung" in q and "lung" in q.get("with", "") else ()


def _sepsis(q: Mapping[str, str]) -> tuple[str, ...]:
    blood = "B37.7" if "candida" in q else next((code for label, _said, _cause, _lung, code in _GERMS if label in q and code), "A41.9")
    return (blood, *(("R65.21",) if "shock" in q else ("R65.20",) if "sev" in q else ())) if blood != "A41.9" or "shock" in q or "sev" in q else ()


def _bacteremia(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("R78.81", *(cause for label, _said, cause, *_codes in _GERMS if label in q))


_JOINTS = (("shoulder", "1"), ("elbow", "2"), ("wrist", "3"), ("hand", "4"), ("hip", "5"), ("knee", "6"), ("ankle", "7"))


def _joint(q: Mapping[str, str]) -> tuple[str, ...]:
    where = next((digit for label, digit in _JOINTS if label in q), "")
    germ = next(((label, cause) for label, _said, cause, *_codes in _GERMS if label in q), None)
    if not germ or not where:
        return ()
    kind = "0" if germ[0] in ("mrsa", "mssa", "staph") else "1" if germ[0] == "pneumo" else "2" if germ[1][:3] == "B95" else "8"
    return (f"M00.{kind}{where}{_side(q.get('side', ''), both='9')}", germ[1])


def _backbone(q: Mapping[str, str]) -> tuple[str, ...]:
    text = q.get("level", "")
    spots = {letter.upper() for letter in re.findall(r"[CTLS](?=\d)", text, re.I)}
    region = "7" if {"L", "S"} <= spots else "6" if "L" in spots or re.search("lumbar|腰", text, re.I) else "4" if "T" in spots or re.search("thoracic|胸", text, re.I) else "2" if "C" in spots or re.search("cervical|頸", text, re.I) else "0"
    return (f"M46.{'4' if 'disc' in q else '2'}{region}", *(cause for label, _said, cause, *_codes in _GERMS if label in q))


def _hepatitis(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("B18.1" if re.search(r"b", q["virus"], re.I) else "B18.2",) if "chronic" in q and "acute" not in q else ()


def _hiv(q: Mapping[str, str]) -> tuple[str, ...]:
    return ("B20",) if "ill" in q else ("Z21",) if "well" in q else ()


def _always(*codes: str) -> Callable[[Mapping[str, str]], tuple[str, ...]]:
    return lambda _q: codes


# ── 寫法 ──
_ACUTE = {"onchronic": r"acute[- ](?:on|and)[- ]chronic|AoC|慢性.{0,3}急性(?:惡化|發作)", "acute_": r"acute|急性", "chronic_": r"chronic|慢性"}
_FLARE = r"(?:in |with )?(?:acute )?exacerbat(?:ion|ed)|in AE|AE|(?:in )?acute (?:asthma(?:tic)? )?attack|急性(?:惡化|發作)"
_SIDE = r"(?:right|left|bilateral|both|Rt|Lt|bil|OU|OD|OS|[RL])\b\.?(?: side(?:d)?)?|[左右雙兩]側?"
_LRTI = r"(?:(?!no |not |with(?:out)? |and |to )\w+ )?pneumonia|(?:acute )?lower respiratory (?:tract )?infection|LRTI|acute bronchitis|肺炎|下呼吸道感染|急性支氣管炎"
_DRUG = r"(?:(?:long[- ]term |chronic |exogenous )?(?:gluco)?(?:cortico)?steroids?|prednisolone|drug|medication|iatrogenic|exogenous|類固醇|藥物)(?:[- ](?:induced|related|use))?"
_AFTER_OP = r"(?:post[- ]?|after |s/p )(?:op(?:erati(?:ve|on))?|surg(?:ery|ical)|(?:total |sub-?total |near[- ]total )?thyroidectomy|TT|RAI|I-?131|radio-?(?:active )?iodine|ablati(?:on|ve)|irradiation|RT)|postprocedural|術後|手術後|放射(?:性)?碘(?:治療)?後"
_DRINK = r"alcohol(?:ic|ism)?(?:[- ](?:related|induced|associated))?(?: liver)?|酒精性?"
_BLEEDS = r"(?:recent |active |UGI |rectal )?bleed(?:ing|er)?|hemorrhag(?:e|ic)|oozing|出血"
_PLUS = r"\s*(?:infection\s*)?(?:\(\s*\+\s*\)|\+|positive|陽性)"

_KINDS: tuple[_Kind, ...] = (
    _kind(r"(?:congestive |chronic |congested )?(?:heart|cardiac) failure|CHF|ADHF|HF(?:[rp]|mr|imp|rec)?EF|HF|(?:鬱血性|充血性)?心臟?衰竭|心衰", {
        "both": r"(?:combined )?systolic (?:and|&|\+|/) ?diastolic(?: dysfunction)?", "sys": r"systolic(?: dysfunction)?|HFm?rEF|(?:with )?reduced (?:LV)?(?:EF|ejection fraction)|收縮(?:功能不全|性)?", "dia": r"diastolic(?: dysfunction)?|HFpEF|(?:with )?preserved (?:LV)?(?:EF|ejection fraction)|舒張(?:功能不全|性)?",
        "worse_": r"acute[- ]on[- ]chronic|acute(?:ly)? decompensat(?:ed|ion)|decompensat(?:ed|ion)|ADHF|AoC|(?:慢性)?.{0,2}急性惡化", "acute_": r"acute|急性", "chronic_": r"chronic|慢性", "right_": r"right(?: ventricular|[- ]sided)?|右心", "two": r"biventricular|雙心室", "end": r"end[- ]stage|末期"}, _heart_failure),
    _kind(r"a(?:trial|\.)?[ -]?fib(?:rillation)?|A[Ff]|心房(?:纖維)?性?[顫震]動", {
        "long": r"long[- ]?standing persistent|長期持續性", "perm_": r"permanent|永久性", "pers_": r"(?:chronic )?persistent|持續性", "parox_": r"paroxysmal|陣發性", "chronic_": r"chronic|慢性"}, _fibrillation),
    _kind(r"a(?:trial|\.)?[ -]?fl(?:utter)?|AFL|心房撲動", {"atyp": r"atypical|type II", "typ": r"typical|type I|CTI[- ]dependent"}, _flutter),
    _kind(r"CAD|CHD|coronary (?:artery|heart) disease|coronary atherosclerosis|冠狀動脈(?:心臟|硬化|粥狀硬化|疾)?(?:性心臟)?病|冠心病", {
        "unstable": r"unstable angina(?: pectoris)?|UA|不穩定(?:型|性)?(?:心)?絞痛", "spasm": r"(?:variant|prinzmetal'?s?|vasospastic) angina|coronary spasm", "refractory": r"refractory angina(?: pectoris)?",
        "steady": r"(?:chronic )?(?:stable|effort|exertional) angina(?: pectoris)?|angina (?:of|on) effort|angina equivalent|穩定(?:型|性)?心絞痛", "angina_": r"angina(?: pectoris)?|心絞痛"}, _coronary),
    _kind(r"(?<!non-)(?<!non )(?:STEMI|ST[- ]elevation (?:MI|myocardial infarction)|acute MI|AMI|acute myocardial infarction)|急性心肌梗塞", {
        "lm": r"left main|LM", "lad": r"LAD|left anterior descending", "rca": r"RCA|right coronary artery", "lcx": r"LCX|left circumflex", "ant": r"(?:extensive )?ante(?:rior|ro[- ]?(?:septal|lateral))(?: wall)?|前壁", "inf": r"infe(?:rior|ro[- ]?\w+)(?: wall)?|下壁", "lat": r"(?:postero-?)?lateral(?: wall)?|posterior(?: wall)?|側壁|後壁"}, _infarction),
    _kind(r"aortic (?:valve )?(?:stenosis|regurgitation|insufficiency)|AS|AR|ASR|主動脈瓣(?:膜)?(?:狹窄|逆流|閉鎖不全)", {
        "both": r"ASR", "s": r"(?:aortic )?(?:valve )?stenosis|AS|主動脈瓣(?:膜)?狹窄|狹窄", "r": r"(?:aortic )?(?:valve )?(?:regurgitation|insufficiency)|AR|主動脈瓣(?:膜)?(?:逆流|閉鎖不全)|逆流", "bad": r"(?:mild|moderate|severe|critical)(?:[- ]to[- ](?:moderate|severe))?|輕度|中度|重度|嚴重"}, _aortic),
    _kind(r"mitral (?:valve )?(?:stenosis|regurgitation|insufficiency|prolapse)|MR|MS|MVP|二尖瓣(?:膜)?(?:狹窄|逆流|脫垂|閉鎖不全)", {
        "rheum": r"rheumatic|風濕性", "fall": r"mitral (?:valve )?prolapse|MVP|二尖瓣(?:膜)?脫垂", "s": r"(?:mitral )?(?:valve )?stenosis|MS|二尖瓣(?:膜)?狹窄", "r": r"(?:mitral )?(?:valve )?(?:regurgitation|insufficiency)|MR|二尖瓣(?:膜)?(?:逆流|閉鎖不全)", "bad": r"(?:mild|moderate|severe)(?:[- ]to[- ](?:moderate|severe))?|輕度|中度|重度|嚴重"}, _mitral),
    _kind(r"DVT|deep (?:vein|venous) thrombosis|深(?:部|層)?靜脈(?:血栓|栓塞)(?:症)?", {
        **{label.rstrip("_") + "_" * (label != "onchronic"): said for label, said in _ACUTE.items() if label != "onchronic"}, "iliac": r"ilio-?femoral(?: veins?)?|(?:common |external )?iliac(?: veins?)?", "fem": r"(?:superficial |common |deep )?femoral(?: veins?)?|SFV|CFV", "pop": r"popliteal(?: veins?)?",
        "tib": r"(?:posterior |anterior )?tibial(?: veins?)?|PTV", "pero": r"peroneal(?: veins?)?", "muscle": r"(?:soleal|gastrocnemius|calf muscular)(?: veins?)?", "prox": r"proximal(?: (?:leg|lower limb))?|thigh|大腿", "dist": r"distal(?: (?:leg|lower limb))?|calf|小腿",
        "arm": r"upper (?:limb|extremity)|arm|上肢|手臂", "side": _SIDE, "leg": r"(?:lower )?(?:legs?|limbs?|extremit(?:y|ies))|LE|下肢|腿"}, _vein),
    _kind(r"pulmonary (?:thrombo-?)?embol(?:ism|i|us)|PTE|PE|肺(?:動脈)?栓塞(?:症)?", {
        "saddle": r"saddle", "sub": r"(?:single |multiple )?subsegmental", "many": r"multiple|bilateral|雙側", "pulmonale": r"(?:acute )?cor pulmonale", "acute_": r"acute|急性", "chronic_": r"chronic|慢性", "side_": _SIDE}, _embolism),
    _kind(r"pulmonary (?:arterial )?hypertension|PAH|PHT|PH|肺(?:動脈)?高(?:血)?壓", {
        "clot": r"CTEPH|chronic thromboembol\w+|group (?:4|IV)", "left": r"left (?:sided )?heart (?:disease|failure)|group (?:2|II)(?!I)|左心(?:疾病|衰竭)", "lung": r"(?:chronic )?lung disease|COPD|ILD|hypoxi[ac]|group (?:3|III)"}, _lung_pressure),
    _kind(r"hypertensive heart disease|HHD|HCVD|HTN heart disease|hypertensive cardiovascular disease|高血壓性?心臟(?:血管)?(?:疾)?病", {"fails": r"(?:congestive )?heart failure|CHF|HF|心臟?衰竭"}, _pressed_heart),
    _kind(r"unstable angina(?: pectoris)?|不穩定(?:型|性)?心?絞痛", {"ua": r"unstable angina|不穩定(?:型|性)?心?絞痛", "vessels": r"[1-3]\s*-?\s*V-?D|(?:single|double|triple|one|two|three)[- ]vessel disease|CAD"}, _coronary),
    _kind(r"carotid (?:artery )?(?:stenosis|occlusion)|頸動脈(?:狹窄|阻塞)", {"side": _SIDE}, lambda q: (f"I65.2{_side(q.get('side', ''))}",)),
    # 胸腔
    _kind(r"pneumothorax|氣胸", {"tension": r"tension|張力性", "primary": r"primary,? spontaneous|原發性自發性", "secondary": r"secondary,? spontaneous|次發性自發性", "alone": r"spontaneous|自發性", "side": _SIDE},
          lambda q: next(((code,) for label, code in (("tension", "J93.0"), ("primary", "J93.11"), ("secondary", "J93.12"), ("alone", "J93.83")) if label in q), ())),
    _kind(r"(?:bronchial )?asthma|氣喘", {
        "copd": r"COPD overlap(?: syndrome)?", "status": r"status asthmaticus|氣喘積重(?:狀態)?", "sport": r"exercise[- ]induced|運動(?:誘發|引起)(?:型|性|的)?", "cough": r"cough[- ]variant|咳嗽變異(?:型|性)?", "sev": r"severe,? persistent|重度持續(?:型|性)?|嚴重持續性", "mod": r"moderate,? persistent|中度持續(?:型|性)?", "mild": r"mild,? persistent|輕度持續(?:型|性)?",
        "inter": r"(?:mild,? )?intermittent|(?:輕度)?間歇(?:型|性)?", "flare_": _FLARE + r"|(?:acute )?attack|發作"}, _asthma),
    _kind(r"AECOPD|COPD|chronic obstructive (?:pulmonary|lung) disease|慢性阻塞性肺(?:部)?(?:疾)?病", {"flare_": _FLARE + r"|AE(?=COPD)", "infection": _LRTI}, _copd, "infection"),
    _kind(r"respiratory failure|呼吸衰竭", {"oxygen": r"hypox(?:ia|ic|emia|emic)|低血?氧", "dioxide": r"hypercapni(?:a|c)|hypercarbi(?:a|c)|CO2 retention|高(?:碳酸血症|二氧化碳)", "onchronic": _ACUTE["onchronic"], "acute": "acute|急性", "chronic": "chronic|慢性"}, _breathing),
    _kind(r"bronchiectas(?:is|es)|支氣管擴張(?:症)?", {"flare_": _FLARE, "infection": _LRTI}, _bronchi, "infection"),
    _kind(r"(?:pulmonary )?(?:TB|tuberculosis|tuberculous)|結核(?:性|病)?", {
        "pleura": r"pleurisy|pleuritis|(?:pleural )?effusion|empyema|肋膜(?:炎|積水|積液)|胸膜炎|膿胸", "node": r"(?:cervical |neck )?lymph(?:adenitis|adenopathy| nodes?)|LAP|淋巴(?:結|腺)炎?", "miliary": r"miliary|disseminated|粟粒性", "brain": r"meningitis|腦膜炎", "spine": r"spondyl\w+|spine|脊椎炎?",
        "belly": r"peritonitis|腹膜炎", "sac": r"pericarditis|心包(?:膜)?炎", "lung": r"of (?:the )?lungs?|lungs?"}, _tuberculosis),
    _kind(r"(?:community[- ]acquired |hospital[- ]acquired |bacterial )?(?:broncho)?pneumonia|肺炎(?!鏈|雙|球|黴|披|疫)", {**_GERM_WORDS, **{label: said for label, said, _codes in _LUNG_GERMS}}, _pneumonia),
    _kind(r"(?:lung|pulmonary) nodules?|SPN|肺結節", {"many_": r"multiple|bilateral|雙側|多發性?", "several": r"nodules"}, lambda q: ("R91.8",) if q else ("R91.1",)),
    _kind(r"(?:MAC|NTM|mycobacterium avium(?: complex| intracellulare)?)(?:[- ](?:lung|pulmonary))(?: disease| infection)?|pulmonary (?:MAC|NTM)(?: disease| infection)?", {}, _always("A31.0")),
    # 腎臟
    _kind(r"nephrotic(?:[- ]range proteinuria)?(?: syndrome)?|腎病症候群", {
        "minimal": r"minimal change(?: disease| nephropathy)?|MCD|MCNS|微小(?:病)?變(?:化)?(?:型|病)?", "focal": r"FSGS|focal(?: and)? segmental glomerulosclerosis|局部節段性腎絲球硬化(?:症)?", "membranoprol": r"MPGN|membranoproliferative (?:GN|glomerulonephritis)",
        "membranous": r"(?:primary |idiopathic )?membranous (?:nephropathy|GN|glomerulonephritis)|MN|膜性腎(?:病變|絲球腎炎|炎)", "mesangial": r"mesangial proliferative (?:GN|glomerulonephritis)", "lupus": r"lupus nephritis|LN|狼瘡(?:性)?腎炎"}, _nephrotic),
    _kind(r"contrast(?:[- ](?:induced|associated|medium))*[- ](?:nephropathy|AKI|acute kidney injury)|顯影劑(?:引起的?)?腎病變", {}, _contrast),
    _kind(r"(?:renal|kidney|ureter(?:al)?|UVJ|UPJ) (?:stones?|calcul(?:i|us))|(?:腎|輸尿管)結石", {"swollen": r"(?:mild |moderate |severe )?hydronephrosis|hydroureter|腎(?:臟)?(?:積水|水腫)", "side_": _SIDE}, _kidney_stone),
    # 內分泌與代謝
    _kind(r"(?:type|t)[ -]?(?:[12]|I{1,2}) ?(?:DM|diabetes(?: mellitus)?|diabetic)|(?:DM|diabetes(?: mellitus)?),? ?\(?(?:type|typ|t) ?(?:[12]|I{1,2})\)?|T[12]D|NIDDM|IDDM|DM|diabetes(?: mellitus)?|diabetic|第?[一二12]型糖尿病|糖尿病(?!衛教|飲食)", {
        "wild": r"uncontrolled|血糖未控制", "one": r"(?<![A-Za-z])(?:type|t)[ -]?(?:1|I)(?![I2])(?: ?DM|D)?|IDDM|第?[一1]型", "drug": _DRUG, "pancreas": r"(?:post[- ]?|after )(?:total )?pancreatectomy|pancreat(?:ic|ogenic|oprivic)|type 3c|s/p (?:total )?pancreatectomy|胰臟切除後|次發性|secondary",
        "high": r"hyperglyc(?:a)?emia|poor(?:ly)?[- ](?:(?:glyc(?:a)?emic|sugar|glucose|blood sugar|BS) )?control(?:led)?|inadequate(?:ly)? control(?:led)?|out of control|高血糖|(?:血糖)?控制(?:不[佳良好]|差|不理想)", "low": r"hypoglyc(?:a)?emia|低血糖",
        "hhs": r"HHS|HHNK|hyperosmolar(?: hyperglycemic state)?|hyperosmolarity", "dka": r"DKA|(?:diabetic )?ketoacidosis|酮酸(?:血症|中毒)", "coma": r"coma|昏迷",
        "poly": r"(?:poly|peripheral (?:poly)?)neuropathy|DPN|(?:多發性|周邊|週邊)神經病變", "auto": r"gastroparesis|autonomic (?:poly)?neuropathy|胃輕癱|自主神經病變", "nerve": r"neuropathy|神經病變", "npdr": r"(?:mild |moderate |severe )?(?:NPDR|non-?proliferative (?:diabetic )?retinopathy)|非增殖性(?:糖尿病)?視網膜病變",
        "pdr": r"PDR|proliferative (?:diabetic )?retinopathy|增殖性(?:糖尿病)?視網膜病變", "eye": r"(?:diabetic )?retinopathy|DR|視網膜病變", "macula": r"(?:diabetic )?macular edema|DME|ME|CSME|黃斑部?水腫", "degree": r"mild|moderate|severe",
        "ckd": r"(?:diabetic )?(?:CKD|DKD|chronic kidney disease)|慢性腎(?:臟)?病(?:變)?", "stage": _STAGE, "kidney": r"nephropathy|腎病變", "vessel": r"PAOD|PAD|PVD|peripheral (?:arter(?:y|ial)(?: occlusive)?|vascular) disease|周邊(?:動脈|血管)(?:阻塞(?:性)?)?(?:疾)?病(?:變)?", "side": _SIDE + r"(?: eyes?)?|[左右雙]眼"}, _diabetes),
    _kind(r"CKD|DKD|DMKD|(?:diabetic )?(?:chronic )?kidney disease|慢性腎(?:臟|衰竭)?(?:疾)?病(?:變)?", {
        "stage": _STAGE, "sugar": r"DKD|diabetic|DM|diabetes(?: mellitus)?|糖尿病(?:性)?", "pressure": r"hypertensive|高血壓性"}, _kidney),
    _kind(r"Graves'?(?:'?s)?(?: disease| dz)?|葛瑞夫茲氏?病", {"storm": r"thyroid (?:storm|crisis)|thyrotoxic (?:storm|crisis)|甲狀腺(?:風暴|危象)", "over": r"hyperthyroid(?:ism)?|thyrotoxicosis|甲狀腺(?:機能|功能)?亢進(?:症)?"}, _graves),
    _kind(r"hypothyroid(?:ism)?|甲狀腺(?:機能|功能)?低下(?:症)?", {"hashi": r"Hashimoto'?s?(?: thyroiditis| disease)?|橋本氏?(?:甲狀腺炎)?", "after": _AFTER_OP}, _low_thyroid),
    _kind(r"hypoparathyroid(?:ism)?|副甲狀腺(?:機能|功能)?低下(?:症)?", {"after": _AFTER_OP}, _low_parathyroid),
    _kind(r"(?:adrenal|adrenocortical) insufficiency|AI|腎上腺(?:皮質)?(?:機能|功能)?(?:低下|不足)(?:症)?", {"crisis": r"(?:adrenal |Addisonian )?crisis|危象", "drug": _DRUG, "first": r"primary|原發性"}, _adrenal),
    _kind(r"Cushing'?s?(?: syndrome| disease)?|cushingoid|庫欣氏?(?:症候群|症)?", {"drug": _DRUG, "pituitary": r"pituitary(?:[- ]dependent)?(?!\s+(?:micro|macro))|ACTH[- ]secreting pituitary (?:adenoma|tumor)"}, _cushing),
    _kind(r"hypercholesterol(?:emia|aemia)|高膽固醇(?:血症)?", {"tg": r"hypertriglycerid(?:emia|aemia)|HTG|高三酸甘油(?:酯|脂)(?:血症)?"}, _lipids),
    _kind(r"(?:(?:postmenopausal|senile|age-related) )?osteoporo(?:sis|tic)|骨質?疏鬆(?:症)?|骨鬆", {
        "spine": r"(?<!old )(?:[TL]\d{1,2}(?:\s*[-,/&]\s*[TL]?\d{1,2})*\s*)?(?:vertebral |spin(?:al|e) |VCF|compression )+\s*(?:compression )?(?:fractures?|Fx\.?)?|(?:[TL]\d{1,2}(?:\s*[-,/&]\s*[TL]?\d{1,2})*\s*)?(?:脊椎|腰椎|胸椎)?壓迫性骨折", "hip": rf"(?:(?:{_SIDE})\s*)?(?:hip|femoral neck|intertrochanteric)\s*(?:fractures?|Fx\.?)|[左右]?側?髖(?:部|關節)?骨折", "drug": _DRUG, "side_": _SIDE}, _bones),
    # 腸胃肝膽
    _kind(r"GERD|reflux esophagitis|gastro-?(?:o)?esophageal reflux(?: disease)?|(?:胃)?(?:食道)?逆流性食道炎|胃食道逆流(?:症)?", {
        "burnt": r"(?:L\.?A\.? ?)(?:classification |class |grade |gr\.? ?|cl\.? ?)?[-:]? ?[ABCD]|(?<!non-)(?<!non )erosive(?: esophagitis)?|(?:with )?(?:reflux )?esophagitis|食道炎", "bleed": _BLEEDS}, _reflux),
    _kind(r"(?:liver |hepatic )?cirrhosis(?: of (?:the )?liver)?|LC|肝硬化", {
        "drink": _DRINK, "hbv": r"(?:chronic )?(?:HBV|hepatitis B|CHB|B型肝炎|B肝)(?:[- ]?related)?|HBV相關", "hcv": r"(?:chronic )?(?:HCV|hepatitis C|CHC|C型肝炎|C肝)(?:[- ]?related)?|HCV相關", "fat": r"(?:NASH|MASH)(?:[- ]?related)?", "crypto": r"cryptogenic", "pbc": r"primary biliary",
        "varix": r"(?:bleeding |ruptured )?(?:esophageal varic(?:es|eal)|EV|食道靜脈(?:瘤|曲張))(?:,? ?(?:F[1-3]))?(?:\s*(?:with )?(?:bleed(?:ing)?|hemorrhage|rupture|破裂|出血))*", "water": r"(?:refractory |massive |moderate |mild )?ascites|腹水", "coma": r"(?:hepatic )?encephalopathy|HE(?: gr(?:ade)?\.? ?\d)?|肝(?:性)?腦病變", "portal": r"portal (?:hypertension|HTN)|門脈高壓",
        "sbp": r"SBP|spontaneous bacterial peritonitis", "child": r"Child(?:[- ]?(?:Pugh|Turcotte[- ]Pugh))?(?:'s)?\s*(?:class |score |grade )?[- ]?[A-C]\d*"}, _cirrhosis),
    _kind(r"(?:esophageal|oesophageal) varic(?:es|eal)|EV|食道靜脈(?:瘤|曲張)", {"bleed": r"(?:recent |active |variceal )?bleed(?:ing)?|hemorrhage|rupture[d]?|破裂|出血"}, lambda q: ("I85.01",) if "bleed" in q else ()),
    _kind(r"(?:gastric|stomach|duodenal|peptic) ulcers?(?: disease)?|GU|DU|PUD|PPU|(?:胃|十二指腸|消化性)潰瘍", {
        "duo": r"duodenal ulcers?|DU|十二指腸潰瘍", "gas": r"(?:gastric|stomach) ulcers?|GU|胃潰瘍", "acute_": r"acute|急性", "chronic_": r"chronic|慢性", "bleed": _BLEEDS, "hole": r"perforat(?:ed|ion)|PPU|穿孔"}, _ulcer),
    _kind(r"Crohn'?s?(?: ?disease| colitis| ileitis)?|CD|克隆氏?症", {
        "both": r"ileo-?col(?:onic|itis)|small (?:and|&) large (?:bowel|intestine)", "small_": r"(?:of )?(?:the )?(?:small (?:bowel|intestine)|terminal ileum|ile(?:um|al|itis)|jejun(?:um|al)|TI)|小腸|迴腸", "colon_": r"(?:of )?(?:the )?(?:large (?:bowel|intestine)|colon(?:ic)?|colitis|rect(?:um|al)(?! bleed))|大腸|結腸",
        "bleed": r"rectal bleeding|直腸出血", "block": r"(?:intestinal |bowel )?obstruction|ileus|腸阻塞", "fistula": r"(?:(?!no |not |without )\w+ )?fistulas?|瘻管", "pus": r"(?:(?!no |not |without )\w+ )?abscess|膿瘍"}, _crohn),
    _kind(r"ulcerative colitis|UC|潰瘍性(?:大腸|結腸)炎", {
        "pan": r"pan-?colitis|total colitis|全大腸(?:炎)?", "recto": r"(?:recto-?sigmoid|procto-?sigmoid)(?:itis)?", "rectum": r"(?:ulcerative )?proctitis|直腸炎", "left": r"left[- ]sided?(?: colitis)?|left (?:hemi)?colitis|左側(?:大腸炎)?",
        "bleed": r"rectal bleeding|直腸出血", "block": r"(?:intestinal |bowel )?obstruction|腸阻塞", "fistula": r"fistulas?|瘻管", "pus": r"abscess|膿瘍"}, _colitis),
    _kind(r"pancreatitis|胰臟?炎", {
        "acute": r"acute|急性", "chronic": r"chronic|慢性", "stone": r"(?:gall ?stones?|GB stones?|CBD stones?|biliary|膽(?:道)?(?:結石)?性?)(?:[- ](?:related|induced))?", "drink": _DRINK, "drug": r"(?:drug|medication)(?:[- ]induced)?|藥物性", "tg": r"(?:hypertriglyceridemia|hypertriglyceridemic|HTG|TG|hyperlipidemi[ac])(?:[- ](?:related|induced))?|高三酸甘油[酯脂](?:血症)?",
        "infected": r"infected necro(?:sis|tizing)", "dead": r"necro(?:sis|tizing)|壞死性?"}, _pancreas),
    _kind(r"(?:acute |chronic )?calculous cholecystitis|(?:(?:acute|chronic) (?:and chronic |on chronic )?)?cholecystitis|(?:GB|gall ?bladder|CBD|common bile duct|gall) ?(?:stones?|calculi)|gallstones?|cholelithiasis|choledocholithiasis|膽(?:囊)?結石|總膽管結石|[急慢]性膽囊炎", {
        "cbd": r"(?:CBD|common bile duct) ?(?:stones?|calculi)|choledocholithiasis|總膽管結石", "gb": r"(?:GB|gall ?bladder|gall) ?(?:stones?|calculi)|gallstones?|cholelithiasis|膽(?:囊)?結石|calculous", "bladder": r"(?:(?:acute|chronic) (?:and chronic |on chronic )?)?cholecystitis|[急慢]性膽囊炎|膽囊炎",
        "tube": r"(?:acute )?cholangitis|(?:急性)?膽管炎"}, _gallstone),
    _kind(r"diverticul(?:itis|osis|ar|a)(?: disease)?|憩室炎?", {
        "inflamed": r"diverticulitis|憩室炎", "colon": r"(?:of )?(?:the )?(?:sigmoid|(?:ascending |descending |transverse |right |left )?colon(?:ic)?|cec(?:um|al)|large (?:bowel|intestine))|大腸|乙狀結腸|結腸", "bleed": _BLEEDS, "hole": r"perforat(?:ed|ion)|(?:(?!no |not |without )\w+ )?abscess|穿孔|膿瘍"}, _pouches),
    _kind(r"C(?:lostridi\w+|\.)? ?diff(?:icile)?(?:[- ]associated)?(?: (?:infection|colitis|diarrhea|enterocolitis))?|CDI|CDAD", {"again": r"recurrent|relapsed?|recurrence|復發(?:性)?"}, _cdiff),
    _kind(r"(?:HBV|HCV|hepatitis [BC])(?: infection)?|[BC]型肝炎|[BC]肝", {"chronic_": r"chronic|慢性", "acute": r"acute|急性", "virus": r"HBV|HCV|hepatitis [BC]|[BC](?=型?肝)"}, _hepatitis),
    # 感染
    _kind(r"syphilis|梅毒", {"second_": r"secondary|二期"}, lambda q: ("A51.39",) if "second" in q else ()),
    _kind(r"(?<!para)(?:influenza|flu)(?:(?: type)? [AB])?(?: infection)?|[AB]型流感|流感(?:重症)?", {"letter": r"(?:influenza|flu)(?: type)? [AB]|(?:type )?[AB](?![A-Za-z])型?", "lung": r"(?:viral )?pneumonia|肺炎"}, _influenza),
    _kind(r"(?:severe )?sepsis|septic shock|septic[ae]mia|敗血(?:症|性休克)", {**_GERM_WORDS, "candida": r"candida\w*", "shock": r"septic shock|(?<!no )shock|敗血性休克|休克", "sev": r"severe(?= sepsis)"}, _sepsis),
    _kind(r"endocarditis|心內膜炎", _GERM_WORDS, lambda q: ("I33.0", *(cause for label, _said, cause, *_codes in _GERMS if label in q)) if q.keys() - {"with"} else ()),
    _kind(r"candid[ae]mia|念珠菌(?:敗血症|菌血症)", {}, _always("B37.7")),
    _kind(r"bacter(?:a)?emia|BSI|菌血症", _GERM_WORDS, _bacteremia),
    _kind(r"septic arthritis|pyogenic arthritis|化膿性關節炎|敗血性關節炎", {**_GERM_WORDS, "shoulder": r"shoulder|肩", "elbow": r"elbow|肘", "wrist": r"wrist|腕", "hand": r"hand|finger|手", "hip": r"hip|髖", "knee": r"knee|膝", "ankle": r"ankle|foot|踝|足", "side": _SIDE}, _joint),
    _kind(r"(?:vertebral|spinal|spine|[LTC]-?spine|lumbar|thoracic|cervical) osteomyelitis|(?:pyogenic |infectious |septic )?(?:spondylodis[ck]itis|dis[ck]itis|spondylitis(?=[^,]{0,12}(?:MSSA|MRSA)))|脊椎骨髓炎", {
        **_GERM_WORDS, "disc": r"dis[ck]itis|spondylodis[ck]itis", "level": r"[CTLS]\d{1,2}(?:\s*[-/]\s*[CTLS]?\d{1,2})*(?: levels?)?|lumbar|thoracic|cervical|[腰胸頸]椎"}, _backbone),
    _kind(r"(?:HIV|human immunodeficiency virus)(?: infection| disease)?|愛滋病毒感染", {
        "ill": r"AIDS|(?:with )?(?:PJP|PCP|Kaposi'?s? sarcoma|KS|cryptococcal meningitis|toxoplasmosis|CMV retinitis|esophageal candidiasis|disseminated MAC)|愛滋病", "well": r"asymptomatic|no symptoms?|symptom[- ]free|carrier|positive|\(\s*\+\s*\)|無症狀|帶原|陽性"}, _hiv, "ill"),
    _kind(r"AIDS|愛滋病(?!毒)", {}, _always("B20")),
)
#: 兩個字母、常有別的意思的：要大寫，而且勾了那一科
_OWNED = {"AS": HEART, "AR": HEART, "ASR": HEART, "MR": HEART, "MS": HEART, "MVP": HEART, "PE": f"{HEART} {CHEST}", "PH": f"{HEART} {CHEST}", "PHT": HEART, "CHD": HEART, "AFL": HEART, "HF": f"{HEART} 通用", "AF": f"{HEART} 通用", "BSI": GERMS, "SPN": CHEST,
          "AI": HORMONE, "LC": GUT, "EV": GUT, "GU": GUT, "DU": GUT, "PUD": f"{GUT} 通用", "PPU": GUT, "CD": GUT, "UC": GUT, "CDI": f"{GERMS} {GUT}", "TB": f"{CHEST} {GERMS} 通用", "CAD": f"{HEART} 通用", "AIDS": f"{GERMS} 通用 皮膚科", "HHD": f"{HEART} 通用", "DKD": f"{KIDNEY} {HORMONE}"}
#: 只在那一科才算診斷的
_ONLY_IN = {"R91.1": CHEST, "R91.8": CHEST}
#: 有菌名就補上「病原」代碼的感染症；原來的診斷照舊
_INFECTED = r"(?:recurrent |acute |complicated )?(?:UTI|urinary tract infection|cystitis|pyelonephritis|APN|prostatitis|urosepsis|(?:liver|hepatic|renal|psoas|lung) abscess|(?:infective )?endocarditis|IE|SBP|peritonitis|osteomyelitis)|泌尿道感染|腎盂腎炎|膀胱炎|肝膿瘍"
_GERM = "|".join(rf"(?P<{label}>{said})" for label, said in _GERM_WORDS.items())
_GERM_AFTER = re.compile(rf"(?<![A-Za-z])(?:{_INFECTED})(?![A-Za-z])(?:[\s,，(（:：]|\b(?:{_WITH_EN}|in|left|right|bilateral|hematuria)(?![A-Za-z])|{_WITH_ZH}|[左右]側?)*(?<![A-Za-z])(?:{_GERM})(?![A-Za-z])", re.I)
_GERM_BEFORE = re.compile(rf"(?<![A-Za-z])(?:{_GERM})(?:[\s\-]|\brelated\b|ESBL|\(\+\))*(?:{_INFECTED})(?![A-Za-z])", re.I)
_ANY_GERM = re.compile(rf"(?<![A-Za-z])(?:{_GERM})", re.I)
#: 幽門桿菌陽性，寫在潰瘍、胃炎旁邊是病因
_PYLORI = re.compile(rf"(?<![A-Za-z])(?:H\.? ?pylori|HP|Helicobacter pylori|幽門(?:螺旋)?桿菌){_PLUS}", re.I)
#: 幽門桿菌已經除掉了
CURED = re.compile(r"\s*(?:\(\s*\+\s*\)\s*)?(?:infection\s*)?[,，]?\s*(?:(?:was |is |has been )?(?:successfully )?eradicated|s/p (?:successful )?(?:eradication|treatment|triple|quadruple)|已(?:經)?(?:根除|除菌)|(?:根除|除菌)(?:後|成功))", re.I)
_CAUSES = {label: cause for label, _said, cause, *_codes in _GERMS}
#: 這一句有沒有可能用得到：沒有這些字就不必一個一個找
_WORTH = re.compile("|".join(f"(?:{kind.head.pattern})" for kind in _KINDS) + "|" + _INFECTED + r"|pylori|HP\s*\(|幽門", re.I)
#: 只有勾了那一科才認的說法（皮膚科不受影響）。全大寫的要照大小寫；複數一起認。用「?」隔開的：官方沒有寫明是哪一個，列出來問
_SAID = {
    HEART: "DCM=I42.0; dilated CMP=I42.0; ICM=I25.5; ICMP=I25.5; ischemic CMP=I25.5; ischemic CM=I25.5; AVNRT=I47.1; AVRT=I47.1; NSVT=I47.20; nonsustained VT=I47.20; non-sustained VT=I47.20; sustained VT=I47.20; frequent VPC=I49.3; frequent PVC=I49.3; frequent APC=I49.1; frequent PAC=I49.1; "
           "tachy-brady syndrome=I49.5; tachycardia-bradycardia syndrome=I49.5; sinus bradycardia=R00.1; 1st degree AVB=I44.0; 2nd degree AVB=I44.1; 3rd degree AVB=I44.2; Mobitz II=I44.1; Mobitz type II=I44.1; CRBBB=I45.10; CLBBB=I44.7; IE=I33.0; IPAH=I27.0; CTEPH=I27.24; syncope=R55; vasovagal syncope=R55; "
           "cardiogenic shock=R57.0; LV thrombus=I51.3; Takotsubo=I51.81; Takotsubo cardiomyopathy=I51.81; POTS=G90.A; 擴張型心肌病變=I42.0; 缺血性心肌病變=I25.5",
    CHEST: "pleurisy=R09.1; RSV bronchitis=J20.5; pulmonary aspergillosis=B44.1; invasive pulmonary aspergillosis=B44.0; ABPA=B44.81; chronic cough=R05.3; subacute cough=R05.2; lung mass=R91.8; asthma-COPD overlap syndrome=J44.9; ACOS=J44.9; vocal cord dysfunction=J38.3; 慢性咳嗽=R05.3; LRTI=J22; lower respiratory tract infection=J22; parapneumonic effusion=J91.8?J90",
    KIDNEY: "GN=N05.9; MN=N05.2; MPGN=N05.5; crescentic GN=N05.7; CIN=N14.11; RTA=N25.89; asymptomatic microscopic hematuria=R31.21; microscopic hematuria, asymptomatic=R31.21; microscopic hematuria=R31.29; microhematuria=R31.29; gross hematuria=R31.0; albuminuria=R80.9; microalbuminuria=R80.9; VUR=N13.70; "
            "HRS=K76.7; renal mass=N28.89; 腎炎=N05.9; 膜性腎病變=N05.2; 顯微血尿=R31.29; 肉眼血尿=R31.0; 微量白蛋白尿=R80.9; PD peritonitis=T85.71XA?K65.9",
    HORMONE: "DME=E11.311; overweight=E66.3; hyperTG=E78.1; hyper TG=E78.1; TAO=E05.00; subclinical hyperthyroidism=E05.90; diffuse goiter=E04.0; toxic adenoma=E05.10; CAH=E25.0; pituitary microadenoma=D35.2; pituitary macroadenoma=D35.2; short stature=R62.52; 高三酸甘油酯=E78.1; 高三酸甘油脂=E78.1; 泌乳激素瘤=D35.2; 過重=E66.3; central hypothyroidism=E23.0?E03.8; secondary hypothyroidism=E23.0?E03.8; adrenal incidentaloma=E27.8?D35.00; adrenal tumor=D49.7?D35.00; LADA=E10.9?E13.9",
    GUT: "NERD=K21.9; esophageal ulcer=K22.10; GV=I86.4; PUB=K27.4; erosive gastritis=K29.00; superficial gastritis=K29.30; superficial gastritis with bleeding=K29.31; IBS-M=K58.2; constipation-predominant IBS=K58.1; diarrhea-predominant IBS=K58.0; ALD=K70.9; AIH=K75.4; PVT=I81; IHD stone=K80.50; intrahepatic stone=K80.50; biliary stricture=K83.1; "
         "CBD stricture=K83.1; liver tumor=D49.0; 膽息肉=K82.4; 肝內膽管結石=K80.50; 糜爛性胃炎=K29.00; 淺表性胃炎=K29.30; 食道潰瘍=K22.10; IPMN=D49.0?D37.8; abnormal liver function=R94.5?R79.89; abnormal LFT=R94.5?R79.89; elevated LFT=R94.5?R79.89; hemorrhagic gastritis=K29.71?K29.01",
    GERMS: "influenza-like illness=J11.1; ILI=J11.1; IE=I33.0; RSV bronchitis=J20.5; pulmonary aspergillosis=B44.1; invasive pulmonary aspergillosis=B44.0; CMV colitis=B25.8; HZ=B02.9; HFMD=B08.4; PMC=A04.72; SSTI=L08.9; fever of unknown origin=R50.9; 類流感=J11.1; LRTI=J22; KS=C46.9?L91.0; hemorrhagic cystitis=N30.90?N30.91",
}


@lru_cache(maxsize=None)
def _said(dept: str) -> tuple[re.Pattern[str], Mapping[str, str]]:
    table = {name.strip(): code for name, _equals, code in (item.partition("=") for item in _SAID.get(dept, "").split(";"))}
    table.pop("", None)
    every = "|".join((re.escape(name) if name.isupper() else rf"(?i:{re.escape(name)})") + ("s?" if name[-1].isascii() else "") for name in sorted(table, key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z\-])(?:{every or '(?!)'})(?![A-Za-z0-9])"), {name.lower(): code for name, code in table.items()}


#: 「未明示」但不是 9 結尾的：旁邊寫了是哪一種時，用寫明的那一個
VAGUE = frozenset("Q85.00 L89.90 E05.90 I48.91 J96.90 K85.90 K50.90 K51.90 K57.90 K59.00 N30.90 G47.30 I71.00 K72.90".split())
#: 用得到的代碼（這些開頭的，名稱都要先記起來）
FAMILIES = tuple("A04.7 A15 A17.0 A18 A19 A31.0 A40 A41 A48.1 A51.39 B18 B20 B25.0 B37.7 B59 B95 B96 D63.1 E05.0 E06.3 E09 E10 E11 E13 E21.1 E24 E27 E78 E89 I05 I08 I11 I12 I13 I21 I25 I26 I27 I34 I35 I48 I50 I65.2 I82.4 I82.5 I82.6 I82.7 I85 J10 J11 J12 J13 J14 J15 J16.0 J44 J45 J47 J69.0 J93 J96 "
                 "K21 K25 K26 K27 K50 K51 K57 K65.2 K70 K74 K75.81 K76 K80 K85 K86 M00 M32.14 M46.2 M46.4 M80.05 M80.08 M81 N04 N13.2 N14.11 N18 R18.8 R65.2 R78.81 R91 U07.1 Z21".split()) + tuple({code for text in _SAID.values() for item in text.split(";") for code in item.partition("=")[2].split("?")})


def find(clause: str, ticked: Collection[str]) -> Iterator[Found]:
    """這一句裡，型別、輕重、併發症寫在病名前後的內科診斷。"""
    taken: list[tuple[int, int]] = []
    if _WORTH.search(clause):
        yield from _kinds(clause, ticked, taken)
    for dept in ticked:
        pattern, table = _said(dept)
        for m in pattern.finditer(clause):
            if not any(a < m.end() and m.start() < b for a, b in taken):
                codes = tuple((table.get(m[0].lower()) or table[m[0].lower().removesuffix("s")]).split("?"))
                yield Found(*m.span(), codes, len(codes) == 1)
                taken.append(m.span())


def _kinds(clause: str, ticked: Collection[str], taken: list[tuple[int, int]]) -> Iterator[Found]:
    for kind in _KINDS:
        at = 0
        while head := kind.head.search(clause, at):
            at = head.end()
            if any(a < head.end() and head.start() < b for a, b in taken) or not _ours(head[0], ticked):
                continue
            start, end, said = _reach(kind, clause, head, len(clause))
            if head[0] == "CAD" and "皮膚科" not in ticked and not said:         # 沒勾皮膚科：不會是慢性光化性皮膚炎
                said = {"alone": "CAD"}
            codes = tuple(dict.fromkeys(kind.make(said)))
            if codes and not (codes[0] in _ONLY_IN and _ONLY_IN[codes[0]] not in ticked):
                yield Found(start, end, tuple(code for code in codes if code[0] != ">"), better=next((code[1:] for code in codes if code[0] == ">"), ""))
                taken.append((start, end))
                at = max(at, end)
    for pattern in (_GERM_AFTER, _GERM_BEFORE):
        for m in pattern.finditer(clause):
            label = m.lastgroup or ""
            if not any(a < m.end(label) and m.start(label) < b for a, b in taken) and not _NOT_SO.match(clause, m.end(label)):
                yield Found(*m.span(label), (_CAUSES[label],))
                taken.append(m.span(label))
    if m := _PYLORI.search(clause):
        yield Found(*m.span(), ("B96.81",))


def _ours(head: str, ticked: Collection[str]) -> bool:
    """縮寫：大小寫要對，要勾了那一科。"""
    if not _LETTERS.fullmatch(head.upper()) or not head.isascii() or head.lower() == "flu":
        return True
    if len(head) > 3 and not head.isupper():            # Afib
        return True
    owners = _OWNED.get(head.upper())
    return owners is None and (head.isupper() or head.lower() == "dm") or owners is not None and (head.isupper() or head == "Af") and not frozenset(owners.split()).isdisjoint(ticked)


# ── 一整份病歷 ──
#: 同一類（前三碼相同）可以一起勾的：是不同的病，官方也沒有說不能並列
_SIDE_BY_SIDE = tuple(tuple(re.compile(one) for one in pair.split(" ")) for pair in (
    r"I25\.1 I25\.2", r"I25\.1 I25\.5", r"I25\.2 I25\.5", r"I25\.1 I25\.82", r"I49\.1 I49\.3", r"I34\.0 I34\.1", r"I34\.[01] I35", r"J44\.0 J44\.1", r"J96\.(.)1 J96\.(.)2", r"I48\.[0129] I48\.(3|4|92)",
    r"E87\.[01] E87\.[25-7]", r"E87\.2 E87\.[5-7]", r"E87\.6 E87\.[25]", r"E83\.3 E83\.[45]", r"E83\.4 E83\.5", r"K86\.[01] K86\.81", r"K80\.2 K80\.5", r"K76\.0 K76\.[67]", r"K76\.6 K76\.[78]", r"I82\.4(?!0) I82\.4(?!0)"))


def together(one: str, other: str) -> bool:
    """這兩個同一類的代碼可以一起勾。"""
    return one != other and any(a.match(one) and b.match(other) or a.match(other) and b.match(one) for a, b in _SIDE_BY_SIDE)


#: 各自寫的兩個病，官方有一個合起來的代碼：（一個, 另一個, 合起來的）。只提議，不自己換
_COMBINED = tuple((re.compile(a), re.compile(b), code) for a, b, code in (
    (r"I34|I05", r"I36|I07", "I08.1"), (r"I34|I05", r"I35|I06", "I08.0"), (r"I35|I06", r"I36|I07", "I08.2"), (r"J44\.[19]", r"J1[2-8]|J20|J22", "J44.0"), (r"K80\.20", r"K81\.0", "K80.00"), (r"K80\.20", r"K81\.1", "K80.10"),
    (r"K80\.20", r"K80\.50", "K80.70"), (r"K80\.50", r"K83\.09", "K80.30"), (r"N20\.[0129]", r"N13\.30", "N13.2"), (r"N04\.9", r"N05\.0", "N04.0"), (r"N04\.9", r"N05\.1", "N04.1"), (r"N04\.9", r"N05\.2", "N04.2"), (r"J1[01]\.1", r"J18\.9", "J10.00"), (r"N18", r"D64\.9", "D63.1"), (r"E55\.9", r"N25\.81", "E21.1")))


def better(codes: Sequence[str]) -> list[tuple[str, tuple[str, ...]]]:
    """「建議改成…」：（合起來的代碼, 它取代哪幾個）。"""
    offers = []
    for first, second, code in _COMBINED:
        pair = next(((a, b) for a in codes if first.match(a) for b in codes if b != a and second.match(b)), None)
        if pair and code not in codes:
            offers.append((code if pair[0] != "J11.1" else "J11.00", pair[1:] if code in ("D63.1", "E21.1") else pair if code != "J44.0" else pair[:1] if pair[0] == "J44.9" else ()))
    return offers


#: 前一個已經包含後一個：後一個只列出來
_COVERED = tuple((re.compile(a), re.compile(b)) for a, b in ((r"E06\.3", r"E03\.9"), (r"U07\.1|J1[01]\.1", r"J02\.9"), (r"J10\.", r"J11\."), (r"K21\.0", r"K20\.9")))


def covered(code: str, others: Iterable[str]) -> bool:
    """「Hashimoto thyroiditis, hypothyroidism」「COVID-19, sore throat」：同一個病，不必兩個都勾。"""
    return any(b.match(code) and any(a.match(other) for other in others) for a, b in _COVERED)


def lone_cause(code: str, others: Iterable[str]) -> str:
    """「病原」的代碼（B95–B97）不能自己一個：幽門桿菌改成 A04.8，其他的回空的（只列出來）。旁邊有它造成的病就照舊。"""
    if not re.match("B9[5-7]", code) or any(re.match(r"A(?!04\.8)|B(?!9[5-7])|[E-NO]|R78|T8", other) for other in others if code != "B96.81") or code == "B96.81" and any(re.match(r"K2[5-9]|K3[01]|C16|C88\.4|D13\.1", other) for other in others):
        return code
    return "A04.8" if code == "B96.81" else ""
