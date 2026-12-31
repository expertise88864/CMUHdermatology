"""病名旁邊寫的種類、嚴重度、這次發作、緩解、侵犯的器官 → 更準的代碼（風濕免疫、神經、精神）。

「MDD, recurrent, severe with psychotic features」是 F33.3，不是 F32.9。做法：
  * 從病名往前、往後一個字一個字讀，只認這一類病自己的用字（`_FAMILIES`）和「type、with」這種接續的字；碰到別的字就停。
  * 逗號、括號後面那一段要整段都認得才算：「MDD, mild anxiety」的 mild 說的是焦慮，「schizophrenia, paranoid ideation absent」說的是沒有。
  * 寫了否認、(-)、問號、r/o 的不算。兩種嚴重度都寫（mild to moderate）時不選。
  * 每一個代碼都要在健保的清單裡。
只當「建議改成…」（`notes.Finding.finer`），讀到的代碼不會自己換掉（使用者定案）。官方要成對的（阿茲海默症 G30.9＋失智 F02.80）一起給。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Container, Iterable, Sequence
from typing import NamedTuple

from .quick import rule

#: 會換成哪些代碼：`Reader` 要先記住它們的名稱
PREFIXES = ("F0", "F1", "F2", "F3", "F4", "F50", "F51", "F53.0", "F90", "G20", "G21", "G30", "G31", "G40", "G43", "G44", "G47", "G62", "G70", "G90.5", "H81", "H82", "I61", "I63", "I69", "Z86.73",
            "M05", "M06", "M10", "M1A.9", "M1A.3", "M31", "M32", "M33", "M34", "M35", "M45", "I73.0")

Said = frozenset[str]

_LEVEL = {"between": r"(?:mild|moderate)\s*(?:-|to|~|/)\s*(?:moderate|severe)|輕中度|中重度|輕到中度|中到重度", "mild": "mild(?:ly)?|輕度", "moderate": "moderate(?:ly)?|中度", "severe": "severe(?:ly)?|重度|嚴重"}
_CONTROL = {"stubborn": r"(?:medically |drug[- ]?|pharmaco-?|treatment[- ]?)?(?:intractable|refractory|resistant)|難治性?|頑固性?|頑性"}
_REMISSION = {"part": r"(?:in |under )?partial(?:ly)? (?:remission|remitted)|部分緩解", "full": r"(?:in |under )?(?:full|complete|sustained full)(?:ly)? (?:remission|remitted)|完全緩解",
              "remit": r"(?:in |under )?(?:(?:early|sustained|stable) )?(?:remission|remitted)|緩解"}
_PSYCHOTIC = {"calm": r"(?:without|w/o|no) psychotic (?:features?|symptoms?)|無精神病症?狀?", "psychotic": r"(?:mood[- ](?:in)?congruent )?psychotic (?:features?|symptoms?)|psychosis|有?精神病症狀"}
_LUNGS = r"(?:RA[- ]|SSc[- ]|CTD[- ])?ILD|interstitial lung disease|(?:interstitial |idiopathic )?(?:pulmonary|lung) fibrosis|(?:interstitial )?pneumonitis|NSIP|UIP|(?:lung|pulmonary|respiratory) involvement|間質性?肺病|肺纖維化|肺部侵犯"
_KIDNEYS = r"(?:lupus )?nephritis(?:,? (?:class|type) ?(?:[IV]+|[1-6])(?:\s*[+/]\s*(?:class )?(?:[IV]+|[1-6]))*)?|(?:renal|kidney)(?: involvement)?|glomerulonephritis|RPGN|GN|LN|腎炎|腎臟?侵犯|腎病變"
_NERVES = r"(?:peripheral |sensory |motor |sensorimotor )*(?:poly)?neuropathy|(?:PNS|peripheral nerve) involvement|周邊神經病變"
_MOOD_NAMES = r"MDD|(?:major )?depressi\w+(?: disorder)?|GAD|(?:generalized )?anxiety(?: disorder)?|bipolar(?: disorder)?|schizophrenia|PTSD|panic disorder|憂鬱症?|焦慮症?|躁鬱症?"

_BEHAVIOUR = {
    "agitated": r"agitat\w*|aggressi\w*|violen\w*|restless\w*|combative\w*|shouting|躁動(?:不安|行為)?|激動(?:行為)?|攻擊(?:行為)?|打人|吵鬧",
    "deluded": r"(?:(?:visual|auditory|persecutory|paranoid)\s*)*(?:delusions?|hallucinations?)(?: of (?:theft|persecution|jealousy|infidelity|stealing))?|VH|paranoia|psychosis|psychotic (?:features?|symptoms?|disturbance)|(?:被害|被偷|嫉妒)?妄想|[視聽]?幻覺?",
    "upset": r"BPSD|behaviou?r(?:al)? (?:disturbances?|symptoms?|problems?|disorder)|(?:and psychological symptoms)|sleep disturbances?|disinhibition|wander\w*|日夜顛倒|遊走|問題行為"}


def _level(said: Said) -> str:
    """只寫了一種嚴重度時是哪一種。"""
    found = said & {"mild", "moderate", "severe"}
    return next(iter(found)) if len(found) == 1 and "between" not in said else ""


def _mood(code: str, said: Said) -> Iterable[str]:
    again = code[:3] == "F33" or "again" in said
    if code == "F32.A" and not again:                   # 只寫「憂鬱」：官方沒有分嚴重度
        return ()
    if "birth" in said:
        return ("F53.0",)
    if said & {"part", "full", "remit"}:
        return ("F33.41" if "part" in said else "F33.42" if "full" in said else "F33.40",) if again else ("F32.4" if "part" in said else "F32.5",)
    how = "3" if "psychotic" in said else {"mild": "0", "moderate": "1", "severe": "2"}.get(_level(said), "9")
    return (f"F3{3 if again else 2}.{how}",)


def _bipolar(code: str, said: Said) -> Iterable[str]:
    if code == "F31.81" or "two" in said:
        return ("F31.81",)
    episode = next((n for n, one in enumerate(("hypo", "manic", "low", "mixed")) if one in said), -1)
    if len(said & {"hypo", "manic", "low", "mixed"}) > 1 and "mixed" not in said:
        return ()
    if said & {"part", "full", "remit"}:                # 沒寫是哪一種發作、或沒寫部分還是完全：官方是「未明示」
        return (f"F31.7{episode * 2 + (2 if 'full' in said else 1)}" if episode >= 0 and "remit" not in said else "F31.70",)
    level, psychotic = _level(said), "psychotic" in said
    if episode == 0:
        return ("F31.0",)
    if episode == 1:
        return ("F31.2",) if psychotic else (f"F31.1{('mild', 'moderate', 'severe').index(level) + 1}",) if level else ("F31.10",) if "calm" in said else ()
    if episode == 2:
        return ("F31.5",) if psychotic else ({"mild": "F31.31", "moderate": "F31.32", "severe": "F31.4"}[level],) if level else ("F31.30",) if "calm" in said else ()
    if episode == 3:
        return ("F31.64",) if psychotic else (f"F31.6{('', 'mild', 'moderate', 'severe').index(level)}",)
    return ()


def _dementia(code: str, said: Said) -> Iterable[str]:
    """失智：先寫原因，再寫失智本身（嚴重度＋行為）。"""
    if code == "G20" and not said & {"dementia"}:
        return ()
    if "early" in said and code[:3] == "G30" or {"early", "alz"} <= said:
        why = "G30.0"
    elif "late" in said and (code[:3] == "G30" or "alz" in said):
        why = "G30.1"
    else:
        why = code if code[:3] in ("G30", "G20", "G31") else next((one for word, one in (("alz", "G30.9"), ("lewy", "G31.83"), ("front", "G31.09"), ("park", "G20")) if word in said), "")
    if "mci" in said:                                   # 病因已知的輕度認知障礙，不用 G31.84
        return (why, "F06.70") if why else ()
    vascular = code[:3] == "F01" or "vascular" in said
    if not why and not vascular and not said:
        return ()
    level = {"mild": "A", "moderate": "B", "severe": "C"}.get(_level(said), "")
    levels = [{"0": "mild", "A": "mild", "B": "moderate", "C": "severe"}.get(code[4:5], "")]      # 「mild dementia」本來就有自己的代碼
    if not level and code[:3] in ("F01", "F02", "F03") and code[4:5] in tuple("ABC") and levels[0]:
        level = code[4]
    how = [digits for word, digits in (("agitated", "11"), ("deluded", "2"), ("upset", "18"), ("sad", "3"), ("anxious", "4")) if word in said] or [code[5:] if code[:3] in ("F01", "F02", "F03") and code[5:] else "0"]
    if "18" in how and len(how) > 1:                    # 「BPSD with agitation」：寫得明確的就夠了
        how.remove("18")
    kinds = [("F02", "8")] if why else []
    kinds += [("F01", "5")] if vascular else [] if why else [("F03", "9")]
    return (*([why] if why else []), *(f"{kind}.{level or plain}{one}" for kind, plain in kinds for one in how))


def _epilepsy(code: str, said: Said) -> Iterable[str]:
    stubborn, status = "stubborn" in said or code[5:6] == "1" and code[4] != "8", "status" in said or code[-1:] == "1" and code[4] != "8"
    if code[4] == "8":
        return (f"{code[:6]}{2 * stubborn + (1 if status else 2)}",) if code[5:6] in tuple("0123") and len(code) == 7 else ()
    kind = next((one for word, one in (("juvenile", "B"), ("absence", "A"), ("temporal", "2"), ("focal", "1"), ("convulsive", "4"), ("idiopathic", "3")) if word in said), code[4])
    return (f"G40.{kind}{int(stubborn)}{1 if status else 9}",)


def _migraine(code: str, said: Said) -> Iterable[str]:
    kind = code[4]
    status = "status" in said or code[-1:] == "1"           # 病名自己就寫了重積、頑固的，不能弄丟
    stubborn = "stubborn" in said or code[5:6] == ("3" if kind == "8" else "1")
    if kind not in "01479" and code[:6] not in ("G43.82", "G43.83"):
        return ()
    kind = "4" if "weak" in said else "1" if "aura" in said else "7" if "long" in said else "0" if "bare" in said else kind
    if "monthly" in said or code[:6] in ("G43.82", "G43.83"):
        return (f"G43.8{3 if stubborn else 2}{1 if status else 9}",)
    return (f"G43.{kind}{int(stubborn)}{1 if status else 9}",)


def _headache(code: str, said: Said) -> Iterable[str]:
    last = "1" if "stubborn" in said else "9"
    if code[:5] == "G44.4":
        return ("G44.41" if "stubborn" in said else "G44.40",)
    if code[:5] == "G44.3":
        return (f"G44.3{1 if 'acute' in said else 2 if 'long' in said else 0}{last}",)
    return (f"{code[:5]}{2 if 'long' in said else 1 if 'episodic' in said else 0}{last}",)


#: 中風後遺症：代碼最後兩碼和是哪一種中風無關
_LEFT_BY_STROKE = (("right_side", "51"), ("left_side", "54"), ("weak", "59"), ("aphasia", "20"), ("dysphasia", "21"), ("dysarthria", "22"), ("dysphagia", "91"), ("face", "92"), ("ataxia", "93"), ("mind", "19"), ("numb", "98"), ("fits", "98"))


def _stroke(code: str, said: Said) -> Iterable[str]:
    """以前的中風＋現在的後遺症 → I69；急性的不換。沒寫慣用手時，左側算非慣用側（和 `notes` 一樣）。"""
    if code[:3] in ("I60", "I61", "I62", "I63") and "old" not in said:
        return ()
    which = {"I60": "0", "I61": "1", "I62": "2"}.get(code[:3]) or (code[4] if code[:3] == "I69" else "3")
    left = [last for word, last in _LEFT_BY_STROKE if word in said]
    if len(left) > 1 and "59" in left and ("51" in left or "54" in left):
        left.remove("59")
    return tuple(dict.fromkeys(f"I69.{which}{last}" for last in left))


def _substance(code: str, said: Said) -> Iterable[str]:
    what, many = code[:3], " " in code
    level = _level(said)
    pattern = "2" if "hooked" in said or many and level in ("moderate", "severe") else "1" if "misused" in said or many and level == "mild" else "" if many else code[4]
    if code[:3] == "F10" and level == "mild" and "disorder" in said:
        pattern = "1"
    if not pattern:
        return ()
    if what == "F17":
        product = "1" if "cigarettes" in said else code[5]
        return (f"F17.2{product}{1 if said & {'part', 'full', 'remit'} else 3 if 'withdrawal' in said else 0}",)
    if said & {"part", "full", "remit"}:
        return (f"{what}.{pattern}1",)
    if "withdrawal" in said:                            # 官方索引：沒有另外說明的戒斷
        plain = f"{what}.{pattern}3{'9' if what in ('F10', 'F13', 'F19') else ''}"
        return (f"{what}.{pattern}31",) if "confused" in said and what in ("F10", "F13", "F19") else (plain,)
    if "drunk" in said:
        return (f"{what}.{pattern}2{1 if 'confused' in said else 9}",)
    if said & {"psychotic", "deluded", "hears"} or code[5:7] in ("50", "51", "59"):
        return (f"{what}.{pattern}5{0 if 'deluded' in said else 1 if 'hears' in said else 9}",)
    return (f"{what}.{pattern}0",) if many or pattern != code[4] else ()


def _rules(text: str) -> Callable[[str, Said], Iterable[str]]:
    """「寫了哪些字=代碼」，由上往下第一個符合的。"""
    rows = [(frozenset(words.split("+")), codes.split("&")) for words, codes in (item.split("=") for item in text.split())]
    return lambda _code, said: next((codes for words, codes in rows if words <= said), ())


class _Family(NamedTuple):
    heads: re.Pattern[str]
    words: re.Pattern[str]
    codes: Callable[[str, Said], Iterable[str]]
    after_with: frozenset[str]          # 前面要有 with、due to 才算：「dementia, depression」是兩個病
    beside: frozenset[str]              # 還是要自己列一個診斷的，不吃掉
    always: bool                        # 旁邊什麼都沒寫也要換（G30.9 要加上 F02.80）


def _family(heads: str, words: dict[str, str], codes: Callable[[str, Said], Iterable[str]] | str, after_with: str = "", beside: str = "", always: bool = False) -> _Family:
    found = "|".join(rf"(?P<{name}>(?:{'' if text.isascii() else '(?:)'}{text}))" for name, text in words.items())
    return _Family(rule(heads), rule(rf"(?<![A-Za-z])(?:{found})(?![A-Za-z])", re.I), _rules(codes) if isinstance(codes, str) else codes,
                   frozenset(after_with.split()), frozenset(beside.split()), always)


_WEAK = r"(?:-?\s*sided?\s*)?(?:limbs?\s*)?(?:spastic\s*)?(?:hemiplegia|hemiparesis|weakness|paralysis|偏癱|無力|癱瘓|肢體無力)"
_FAMILIES = (
    _family(r"F3[23]\.[A9]|F33|F32", {"again": "recurrent|recurrence|復發性?|反覆", "single": "single|單次", **_LEVEL, **_PSYCHOTIC, **_REMISSION, "birth": r"(?:with )?(?:post|peri)-?\s*partum(?: onset)?|產後"}, _mood),
    _family(r"F31", {"two": r"type (?:II|2)|II|第二型", "one": r"type (?:I|1)|I|第一型", "hypo": "hypomani[ac]|輕躁", "manic": "mani[ac]|躁期|躁症", "low": r"depress(?:ed|ion|ive)|鬱期|鬱症", "mixed": "mixed|混合", **_LEVEL, **_PSYCHOTIC, **_REMISSION}, _bipolar),
    _family(r"F20|F29$", {"suspicious": r"paranoid(?!\s+(?:idea|thought|delus|person|symptom))|妄想型", "messy": "disorgani[sz]ed|hebephrenic|混亂型|青春型", "frozen": "catatonic|僵直型", "mixed": "undifferentiated|未分化型?", "rest": "residual|殘餘型|慢性殘餘"},
            "suspicious=F20.0 messy=F20.1 frozen=F20.2 mixed=F20.3 rest=F20.5"),
    _family(r"F25", {"up": "bipolar|manic|躁型|雙相型?", "down": "depressi(?:ve|on)|鬱型"}, "up=F25.0 down=F25.1"),
    _family(r"F90", {"both": "combined|mixed|混合型?", "quiet": r"(?:predominant(?:ly)? )?(?:inattenti(?:ve|on)|attention deficit)|不專注型?|注意力不足型", "busy": r"(?:predominant(?:ly)? )?hyperacti(?:ve|vity)(?:[- /]impulsive)?|過動型"}, "both=F90.2 quiet+busy=F90.2 quiet=F90.0 busy=F90.1"),
    _family(r"F43\.2", {"mixed": r"mixed anxiety and depress(?:ed|ive) mood|mixed (?:anxiety and depression|depression and anxiety)|焦慮(?:及|和|合併)憂鬱", "both": r"mixed disturbance of emotions? and conduct", "low": r"depress(?:ed|ive)(?: mood)?|depression|憂鬱(?:情緒)?", "tense": "anxi(?:ety|ous)(?: mood)?|焦慮(?:情緒)?", "conduct": r"(?:disturbance of )?conduct(?: disturbance)?"},
            "both=F43.25 mixed=F43.23 low+tense=F43.23 low=F43.21 tense=F43.22 conduct=F43.24", after_with="tense"),
    _family(r"F43\.1", {"acute": "acute|急性", "long": "chronic|慢性"}, "acute=F43.11 long=F43.12"),
    _family(r"F41\.0|F40\.0", {"places": "agoraphobia|懼曠症", "panic": "panic(?: (?:disorder|attacks?))?|恐慌症?"}, "places=F40.01 panic=F40.01", after_with="places panic"),
    _family(r"F40\.1", {"wide": "generali[sz]ed"}, "wide=F40.11"),
    _family(r"F50\.0", {"strict": "restrict(?:ing|ive)|節制型", "binge": r"binge[- ]?(?:eating)?(?:[/ -]*purg(?:e|ing))?|purging|暴食清除型"}, "strict=F50.01 binge=F50.02"),
    _family(r"F1[0-9]", {**_LEVEL, "hooked": r"(?:(?:alcohol|heroin|opioid|(?:meth)?amphetamine|cannabis|ketamine|BZD|hypnotic|nicotine|tobacco)\s*)?(?:dependen(?:ce|t)|addiction|依賴|成癮)", "misused": "abuse|濫用", "disorder": "use disorder|使用障礙症?", **_REMISSION,
                         "drunk": r"(?:acute )?intoxicat(?:ion|ed)|中毒", "withdrawal": "withdrawal|戒斷", "confused": "delirium|DTs?|delirium tremens|譫妄", "psychotic": r"(?:induced )?psychotic (?:disorder|symptoms?|features?)|psychosis|精神病", "deluded": "delusions?|妄想",
                         "hears": r"(?:auditory )?hallucinations?|幻聽|幻覺", "cigarettes": r"cigarettes?(?: smoking)?(?:,? \d+(?:\.\d+)? ?(?:PPD|packs?(?:/| per )day)(?: ?[x×*] ?\d+ ?(?:yrs?|years?|y))?)?|紙菸|香菸"}, _substance, after_with="confused deluded hears"),
    _family(r"F0[123]|G30|G31\.(?:83|0)|G20", {**_LEVEL, **_BEHAVIOUR, "mci": r"MCI|mild cognitive impairment", "early": r"early[- ]onset|早發性?", "late": r"late[- ]onset|晚發性?", "vascular": "vascular|血管性?", "alz": r"AD|Alzheimer'?s?|阿茲海默氏?症?", "lewy": r"Lewy bod(?:y|ies)|DLB|路易氏體", "front": r"fronto-?temporal|FTD|額顳葉",
                                                 "park": r"PD|Parkinson'?s?|[帕巴]金森氏?症?", "dementia": r"dementia|失智症?|PDD", "sad": r"depress\w+(?: mood)?|apathy|low mood|憂鬱|冷漠", "anxious": "anxiety|焦慮"}, _dementia, after_with="sad anxious", always=True),
    _family(r"G40", {**_CONTROL, "loose": r"(?:poorly|not well)[- ]controlled|控制不[佳良]", "status": r"status epilepticus|重積(?:狀態|發作)?", "juvenile": r"juvenile myoclonic|JME", "absence": "absence|petit mal|失神性?", "temporal": r"temporal lobe|TLE|complex partial|(?:focal )?impaired awareness|顳葉", "convulsive": r"generali[sz]ed tonic[- ]clonic|GTCS?|tonic[- ]clonic|grand mal|大發作",
                       "idiopathic": r"idiopathic generali[sz]ed|generali[sz]ed idiopathic|IGE", "focal": r"focal(?: onset)?|partial(?: onset)?|locali[sz]ation[- ]related|simple partial|局部性?", "attacks": r"seizures?|epilepsy|癲癇"}, _epilepsy),
    _family(r"G43", {**_CONTROL, "status": "status migrainosus|重積(?:狀態|發作)?|持續狀態", "bare": r"(?:without|w/o|no) aura|無預兆", "aura": "aura|預兆", "long": "chronic|慢性", "often": "episodic|陣發性?", "weak": "hemiplegic|偏癱型?", "monthly": r"menstrual(?:ly related)?|月經"}, _migraine),
    _family(r"G44\.[0234]", {**_CONTROL, "long": "chronic|慢性", "episodic": "episodic|陣發性?", "acute": "acute|急性"}, _headache),
    _family(r"G47\.4", {"drop": "cataplexy|猝倒", "bare": r"(?:without|w/o|no) cataplexy"}, "bare=G47.419 drop=G47.411"),
    _family(r"G47\.0|F51\.0", {"because": _MOOD_NAMES, "first": "primary|原發性?", "long": "chronic|psychophysiolog\\w+|慢性", "adjusting": "adjustment|acute stress", "body": r"(?:chronic )?pain|medical condition|疼痛"}, "because=F51.05 body=G47.01 adjusting=F51.02 first=F51.01 long=F51.04", after_with="because body", beside="because body"),
    _family(r"G70\.0", {"worse": r"(?:acute |in )?(?:exacerbat\w+|myasthenic crisis|crisis|AE)|惡化|危象"}, "worse=G70.01"),
    _family(r"I6[0-3]|I69\.[0-3]|Z86\.73", {
        "old": r"old|previous|prior|remote|past|sequelae?(?: of)?|陳舊性?|舊|後遺症|(?:since |in )?(?:19|20)\d\d(?:/\d+)?|(?:for )?(?:[3-9]|1\d|2\d)\+? ?(?:months?|mo|個?月)(?: ago|前)?|(?:for )?(?:\d+|several|many)\+? ?(?:years?|yrs?|y|年)(?: ago|前)?",
        "right_side": rf"(?:right|rt\.?|R|R't|右側?|右半[側邊身]?)\s*{_WEAK}|(?:hemiplegia|hemiparesis|weakness|偏癱|無力),? ?(?:on )?(?:the )?(?:right|rt|R)(?: side)?", "left_side": rf"(?:left|lt\.?|L|L't|左側?|左半[側邊身]?)\s*{_WEAK}|(?:hemiplegia|hemiparesis|weakness|偏癱|無力),? ?(?:on )?(?:the )?(?:left|lt|L)(?: side)?",
        "weak": "hemiplegia|hemiparesis|偏癱|半側無力", "aphasia": r"(?:global |motor |sensory |Broca'?s? |Wernicke'?s? )?aphasia|失語症?", "dysphasia": "dysphasia", "dysarthria": "dysarthria|slurred speech|構音障礙|口齒不清", "dysphagia": "dysphagia|swallowing (?:difficulty|disorder)|吞嚥困難|吞嚥障礙",
        "face": r"facial (?:palsy|weakness|droop)|顏面(?:神經)?(?:麻痺|無力)|嘴歪", "ataxia": "ataxia|步態不穩|失調", "mind": r"(?:post-?stroke )?cognitive (?:impairment|deficits?|decline)|認知(?:障礙|功能(?:障礙|下降))", "numb": r"(?:(?:right|left|limb|hemi)\s*)*(?:numbness|hypoesthesia|sensory (?:loss|deficit))|麻木|central (?:post-?stroke )?pain", "fits": r"(?:post-?stroke )?(?:epilepsy|seizures?)|癲癇",
        "where": r"(?:(?:right|left|bilateral|rt|lt|R|L)\s*)?(?:MCA|ACA|PCA|ICA|PICA|pontine|pons|thalam\w+|basal ganglia|BG|putamen|cerebellar|brainstem|frontal|parietal|occipital|temporal)(?: territory| infarct\w*| hemorrhage)?", "tight": r"(?:mild |severe |with )*spastic(?:ity)?"}, _stroke, beside="fits"),
    _family(r"M05\.9|M06\.[09]", {"yes": r"sero-?positive|\(?RF\s*(?:\(\+\)|\+(?!/)|positive|陽性)|血清陽性", "none": r"sero-?negative|RF\s*(?:\([-−]\)|[-−](?![A-Za-z])|negative|陰性)|血清陰性", "ccp": r"(?:anti-?)?(?:CCP|ACPA)(?:\s*(?:Ab)?\s*(?:\([-−+]\)|[-−+]|positive|negative|high))?", "lung": _LUNGS,
                                  "vessel": "(?:rheumatoid )?vasculitis", "heart": "carditis|pericarditis|heart involvement", "muscle": "myopathy", "nerve": _NERVES}, "lung=M05.10 vessel=M05.20 heart=M05.30 muscle=M05.40 nerve=M05.50 yes=M05.9 none=M06.00"),
    _family(r"M1A|M10\.[09]", {"lumps": r"toph(?:i|us|aceous)|痛風石", "smooth": r"(?:without|w/o|no) toph(?:i|us)", "long": "chronic|慢性", "kidney": r"(?:CKD|chronic kidney disease|renal (?:impairment|insufficiency)|腎功能不[全佳]|腎病)(?:,? (?:stage|st\.?|G) ?\d[ab]?)?", "again": r"recurrent|acute|attacks?|flare|gouty|arthritis"},
            lambda code, said: ("M1A.9XX1",) if "lumps" in said or code == "M1A.9XX1" else (("M1A.30X0" if "long" in said else "M10.30"),) if "kidney" in said else ("M1A.9XX0",) if "long" in said else (), after_with="kidney", beside="kidney"),
    _family(r"M32\.9|M32\.1", {"kidney": _KIDNEYS, "inside": "tubulo-?interstitial nephritis|TIN", "sac": "(?:lupus )?pericarditis|pericardial effusion", "valve": "(?:Libman[- ]Sacks )?endocarditis", "lung": rf"{_LUNGS}|(?:lupus )?(?:pleuritis|pleurisy)|pleural effusion|(?:diffuse )?alveolar hemorrhage|DAH",
                                  "blood": r"(?:autoimmune )?hemolytic anemia|AIHA|(?:thrombocyto|leuko|lympho|pancyto|cyto)penia|ITP", "other": r"arthritis|polyarthritis|serositis|myositis|NPSLE|CNS (?:lupus|involvement)|(?:neuropsychiatric|hematologic(?:al)?|joint|neurologic(?:al)?|GI) (?:lupus|involvement|manifestations?)|cerebritis|enteritis|腦炎", "drug": "drug[- ]induced|藥物引起"},
            "drug=M32.0 inside=M32.15 kidney+lung=M32.14&M32.13 kidney=M32.14 sac=M32.12 valve=M32.11 lung=M32.13 blood=M32.19 other=M32.19", after_with="blood other sac valve", beside="blood"),
    _family(r"M34\.9|M34\.0", {"lung": _LUNGS, "muscle": "myopathy|myositis", "nerve": _NERVES, "crest": "CREST", "whole": r"(?:diffuse|limited)(?: cutaneous)?|progressive"}, "crest=M34.1 lung=M34.81 muscle=M34.82 nerve=M34.83"),
    _family(r"M35\.0", {"lung": _LUNGS, "eyes": r"KCS|keratoconjunctivitis(?: sicca)?|乾眼症", "muscle": "myopathy|myositis", "kidney": "TIN|tubulo-?interstitial nephritis|RTA|renal tubular acidosis", "filter": "glomerulonephritis|GN", "nerve": _NERVES, "brain": "CNS involvement|myelitis", "joints": "(?:inflammatory )?arthritis|關節炎", "vessel": "vasculitis",
                        "gut": "(?:GI|gastrointestinal) involvement", "teeth": "dental caries|蛀牙", "first": "primary|secondary"}, "lung=M35.02 kidney=M35.04 filter=M35.0A vessel=M35.0B brain=M35.07 nerve=M35.06 muscle=M35.03 joints=M35.05 eyes=M35.01 gut=M35.08 teeth=M35.0C", after_with="eyes joints teeth"),
    _family(r"M33", {"lung": _LUNGS, "muscle": "myopathy", "bare": "amyopathic|without myopathy", "child": "juvenile|幼年"}, lambda code, said: (f"{code[:5]}{1 if 'lung' in said else 3 if 'bare' in said and code[4] != '2' else 2 if 'muscle' in said else code[5]}",)),
    _family(r"M31\.3", {"kidney": rf"{_KIDNEYS}", "lung": rf"{_LUNGS}|lungs?|pulmonary|sinus|ENT|nasal"}, "kidney=M31.31"),
    _family(r"M31\.6|M35\.3", {"pains": "PMR|polymyalgia rheumatica|風濕性多(?:發性)?肌痛症?", "giant": "GCA|giant cell arteritis|temporal arteritis|巨細胞動脈炎"}, "pains=M31.5 giant=M31.5"),
    _family(r"I73\.00", {"dead": r"gangrene|(?:digital|finger|toe) (?:gangrene|necrosis)|壞疽"}, "dead=I73.01"),
)

# ── 一個字一個字讀 ──
_SEPARATOR = rule(r"\s*[,，()（）:：/、\[\]]\s*")
_LINK = rule(r"\s*(?:\b(with|w/|c|having|complicated (?:by|with)|due to|d/t|secondary to|2'? to|related to|because of|caused by|associated with|after|following|post|from)(?![A-Za-z])|(合併|併發|併|伴隨?有?|引起的?|造成的?)|(?:\b(?:and|in|of|the|a|an|is|by|at|on)\b|[+&及和與的之有呈]|-(?=[A-Za-z])))\s*|\s+", re.I)
_FILLER = rule(r"(?:(?:most )?recent|current(?:ly)?|now|sub-?type|type|episodes?|features?|symptoms?|disorder|disease|syndrome|form|onset|degree|severity|specified|active|stable|clinically|型|期|發作|病人|type[:：])(?![A-Za-z])", re.I)
_NO = rule(r"(?:no|not|without|w/o|denied|denies|無|沒有|否認)\s*(?:any\s+|evidence of\s+|obvious\s+)?", re.I)
_REFUSED = rule(r"\s*(?:[(（]\s*[-−–]\s*[)）]|[-−–](?=\s*(?:$|[,，;；]))|absent|denied|neg(?:ative)?\b|r/o|ruled out|[?？]|suspect|risk|[(（]\s*[?？])", re.I)
_CONFIRMED = rule(r"\s*(?:[(（]\s*\+\s*[)）]|\+(?=\s*(?:$|[,，;；)）])))")
#: 後面接著這些字：前面那一段說完了
_DONE = rule(r"\s*(?:$|[;；。.,，)）]|(?:on|under|since|for|keep|kept|stable|s/p|f/u|now|treated|treat|controlled|refer|plan|consider|start|add|taper|under|post|x|in the|with (?:partial|good|poor) response)\b|[a-z]+\s*\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|#|tab|cap)|[控使服用加目持穩])", re.I)
_ADJECTIVES = frozenset(("mild", "moderate", "severe", "between", "long", "acute", "again", "first", "stubborn"))


def _read(text: str, at: int, stop: int, family: _Family, starts: Container[int], whole: bool = False) -> tuple[set[str], int] | None:
    """從 `at` 往後讀：（寫了哪些, 讀到哪裡）。`whole`：到 `stop` 為止都要認得，否則是 None。"""
    said: set[str] = set()
    end = at
    waiting: list[tuple[str, int]] = []                 # 這一段讀到的，段落完整才算
    crossed = linked = False
    since_link = 0

    def settle() -> None:
        nonlocal end
        for word, upto in waiting:
            if word and (word not in family.after_with or upto < 0):
                said.add(word)
            end = max(end, abs(upto)) if word not in family.beside else end
        waiting.clear()

    while at < stop:
        if (no := _NO.match(text, at, stop)) and (one := family.words.match(text, no.end(), stop)) and not family.words.match(text, at, stop):
            at = one.end()
            continue
        if one := family.words.match(text, at, stop):
            if (refused := _REFUSED.match(text, one.end(), stop)):
                if re.search(r"[?？]|r/o|suspect|risk", refused[0], re.I):
                    break
                at = refused.end()
                continue
            word, at = one.lastgroup or "", one.end()
            if sure := _CONFIRMED.match(text, at, stop):
                at = sure.end()
            if word in family.after_with and not linked and not whole:
                at = one.start()
                break
            waiting.append((word, -at if linked or whole else at))
        elif link := _LINK.match(text, at, stop):
            if link[1] or link[2]:
                linked, since_link = True, len(waiting)
            at = link.end()
        elif (filler := _FILLER.match(text, at, stop)) and filler.end() > at:
            at = filler.end()
            if waiting:
                waiting.append(("", at))
        elif mark := _SEPARATOR.match(text, at, stop):
            settle()
            crossed, linked, since_link, at = True, linked and "/" in mark[0], 0, mark.end()
        else:
            break
    if at >= stop:
        settle()
        return said, end
    if whole:
        return None
    if _DONE.match(text, at) and at not in starts or at in starts and waiting and waiting[-1][0] not in _ADJECTIVES and re.search(r"(?:[,，、&+/]|\band|和|及)\s*$", text[abs(waiting[-1][1]):at]):       # 「with ILD and pulmonary hypertension」
        settle()
    elif not crossed:                                   # 「MDD with severe headache」的 severe 說的是頭痛
        while waiting and (len(waiting) > since_link and linked or waiting[-1][0] in _ADJECTIVES or not waiting[-1][0]):
            waiting.pop()
        settle()
    return said, end


class Finer(NamedTuple):
    """「建議改成…」：換成 `codes`；同一段話裡另外讀到的 `instead` 也包含在裡面了。"""
    codes: tuple[str, ...]
    instead: tuple[str, ...] = ()
    also: tuple[int, ...] = ()           # `instead` 是第幾個病名
    clash: bool = False                 # 原來的代碼和寫的不合（寫 recurrent，F32 是單次）：只列出來，不先勾


#: 前後兩類代碼官方說的是相反的事：單次／復發、這次的中風／後遺症、痛風發作／慢性痛風
_OPPOSITE = (("F32", "F33"), ("I60", "I69"), ("I61", "I69"), ("I62", "I69"), ("I63", "I69"), ("M10", "M1A"))
_WORD_START = rule(r"(?<![A-Za-z0-9])[A-Za-z0-9]|[一-鿿]")


def refine(clause: str, terms: Sequence[tuple[int, int, str]], valid: Container[str]) -> list[Finer | None]:
    """每一個病名（從哪裡, 到哪裡, 代碼）旁邊寫的可以換成哪幾個更準的代碼；沒有就是 None。"""
    spans: list[tuple[int, int, Finer] | None] = []
    starts = {start for start, _end, _code in terms}
    taken = 0
    for start, end, code in terms:
        family = None if start < taken else next((one for one in _FAMILIES if one.heads.match(code)), None)
        if family is None or " " in code and code[:2] != "F1":
            spans.append(None)
            continue
        said, last = _read(clause, end, len(clause), family, starts) or (set(), end)
        first = start
        floor = max([taken, *(m.end() for m in re.finditer(r"[;；。\n]|(?:^|\s)\d{1,2}[.)]\s", clause[:start]))])
        marks = [floor, *(m.end() for m in _SEPARATOR.finditer(clause, floor, start))]
        nearest = max((mark for mark in marks if mark <= start), default=floor)
        for word in sorted({floor, *(m.start() for m in _WORD_START.finditer(clause, floor, start))}):
            if word < nearest and (word not in marks or any(floor <= one < start for one in starts)):       # 逗號前面的，要從那一段的開頭就都是在說這個病
                continue
            if (before := _read(clause, word, start, family, starts, whole=True)) and before[0]:
                said, first = said | before[0], word
                break
        new = tuple(one for one in family.codes(code, frozenset(said)) if one in valid) if said or family.always else ()
        if not new or new == (code,):
            spans.append(None)
            continue
        taken = max(end, last)
        others = () if family.beside & said else tuple(n for n, (a, _b, one) in enumerate(terms) if a != start and first <= a < taken and one)
        spans.append((first, taken, Finer(new, tuple(terms[n][2] for n in others), others, (code[:3], new[0][:3]) in _OPPOSITE)))
    return [one and one[2] for one in spans]


def meant(clause: str, start: int, end: int, codes: Sequence[str]) -> str:
    """縮寫有好幾種意思時，後面寫的是哪一種病才有的（精神科的「AD with agitation」是失智，不是適應障礙）；看不出來是空的。"""
    if len(codes) == 1:
        return codes[0]
    fits = [code for code in codes for family in _FAMILIES if family.heads.match(code) and ((_read(clause, end, len(clause), family, ()) or (set(), 0))[0] - _ADJECTIVES)]
    return fits[0] if len(set(fits)) == 1 else ""


# ── 名稱表沒辦法列完的說法 ──
_SIDE = r"(?:(?P<side>right|left|bilateral|bil|rt|lt|R|L|右側?|左側?|雙側)\.?[\s-]*)?"
_VESSEL = r"(?P<vessel>MCA|ACA|PCA|PICA|AICA|SCA|ICA|VA|BA|(?:middle|anterior|posterior) cerebral artery|basilar artery|vertebral artery|internal carotid artery)"
_SPOT = r"(?P<spot>pons|pontine|medulla(?:ry)?|midbrain|brain-?\s?stem|thalam(?:us|ic)|basal ganglia|BG|corona radiata|internal capsule|cerebell(?:um|ar)|putamen|cortical|frontal|parietal|occipital|temporal|hemispheric|cerebral|brain|MCA/ACA|watershed)"
_WHEN = r"(?P<when>(?:(?:acute|subacute|recent|old|previous|prior|remote|chronic|陳舊性?|embolic|cardio-?embolic|thrombotic|multiple)\s+)*)"
_INFARCTS = tuple(rule(rf"(?<![A-Za-z]){text}(?![A-Za-z])", re.I) for text in (
    rf"{_WHEN}{_SIDE}(?:{_VESSEL}|{_SPOT})(?:\s+(?:territory|branch|area))?\s+(?:ischemic\s+)?(?:infarct(?:ion|s)?|stroke)",
    rf"{_WHEN}(?:ischemic\s+)?(?:infarct(?:ion|s)?|stroke)\s*(?:[,，]\s*|\b(?:of|at|in|over|on|involving)\s+(?:the\s+)?|\s){_SIDE}(?:{_VESSEL}|{_SPOT})(?:\s+(?:territory|branch|area))?",
    r"(?P<when>(?:(?:acute|recent|old|previous)\s+)*)cardio-?embolic\s+(?:stroke|infarct(?:ion)?|CVA)(?P<side>)(?P<vessel>)(?P<spot>)"))
_BLEEDS = tuple(rule(rf"(?<![A-Za-z]){text}(?![A-Za-z])", re.I) for text in (
    rf"{_WHEN}{_SIDE}(?P<spot>pons|pontine|brain-?\s?stem|thalam(?:us|ic)|basal ganglia|BG|putamen|putaminal|cerebell(?:um|ar)|lobar)\s+(?:ICH|hemorrhage|bleeding)", rf"{_WHEN}(?:ICH|hemorrhage)\s*[,，]?\s*(?:(?:at|in|over|of)\s+)?{_SIDE}(?P<spot>pons|pontine|brain-?\s?stem|thalam(?:us|ic)|basal ganglia|BG|putamen|cerebell(?:um|ar))"))
#: 官方的哪一段血管：（栓塞的代碼, 沒說原因的代碼）
_VESSELS = (("MCA|middle", "I63.41", "I63.51"), ("ACA|anterior", "I63.42", "I63.52"), ("PCA|posterior", "I63.43", "I63.53"), ("PICA|AICA|SCA", "I63.44", "I63.54"), ("ICA|internal", "I63.13", "I63.23"), ("VA|vertebral", "I63.11", "I63.21"), ("BA|basilar", "I63.12", "I63.22"))
_DRUGS = (("F10", r"alcohol(?:ic)?|EtOH|酒精?"), ("F11", r"opioids?|heroin|morphine|opiates?|fentanyl|海洛因|鴉片類?|嗎啡"), ("F12", r"cannabis|marijuana|THC|大麻"), ("F13", r"BZDs?|benzodiazepines?|hypnotics?|sedatives?|zolpidem|stilnox|sleeping pills?|鎮靜安眠藥?|安眠藥"), ("F14", r"cocaine|古柯鹼"),
          ("F15", r"(?:meth)?amphetamines?|stimulants?|METH|安非他命"), ("F17", r"nicotine|tobacco|cigarettes?|尼古丁|菸草"), ("F18", r"inhalants?|glue|吸入劑|強力膠"), ("F19", r"poly-?substance|substances?|drugs?|multiple drugs|藥物"))
_DRUG = rule("|".join(rf"(?P<{code}>(?<![A-Za-z]){name})" for code, name in _DRUGS), re.I)
_SEVERITY = rule(r"\s*[,，(（]?\s*(?:(?P<mild>mild|輕度)|moderate|severe|[中重]度)(?![A-Za-z]|\s+[a-z]|[^\W\d_])", re.I)
#: 「dysphagia after stroke」「post-stroke aphasia」：官方索引 Sequelae, stroke NOS = I69.3-
_LEFT_NAMES = {"aphasia": "I69.320", "dysphasia": "I69.321", "dysarthria": "I69.322", "dysphagia": "I69.391", "ataxia": "I69.393"}
_LEFT = rule(r"\bpost-?\s?stroke\s+(?P<a>aphasia|dysphasia|dysarthria|dysphagia|ataxia)\b|\b(?P<b>aphasia|dysphasia|dysarthria|dysphagia|ataxia)\s+(?:after|due to|post|following)\s+(?:an? )?(?:old |previous |ischemic )?(?:stroke|CVA|cerebral infarct(?:ion)?)\b", re.I)
_USES = rule(r"\s*(?:(?P<abuse>abuse|misuse|濫用)|(?P<hooked>dependen(?:ce|t)|addiction|依賴|成癮|癮)|(?P<disorder>use disorder|使用障礙症?|使用疾患))(?![A-Za-z])", re.I)


def found(clause: str) -> list[tuple[int, int, str]]:
    """哪一條血管的腦梗塞、哪一處腦出血、哪一種物質的濫用或依賴：（從哪裡, 到哪裡, 代碼）。"""
    terms: list[tuple[int, int, str]] = []
    if re.search("infarct|stroke|CVA", clause, re.I):
        for m in (m for pattern in _INFARCTS for m in pattern.finditer(clause)):
            terms.append((m.start(), m.end(), _infarct(m)))
    if re.search("ICH|hemorrhage|bleeding", clause):
        for m in (m for pattern in _BLEEDS for m in pattern.finditer(clause)):
            code = "I61.3" if re.match("pon|brain", m["spot"], re.I) else "I61.4" if re.match("cereb", m["spot"], re.I) else "I61.1" if m["spot"].lower() == "lobar" else "I61.0"
            terms.append((m.start("spot") if not m["when"] else m.start() + len(m["when"]), m.end(), code))
    terms += [(m.start(), m.end(), _LEFT_NAMES[(m["a"] or m["b"]).lower()]) for m in _LEFT.finditer(clause)]
    for m in _DRUG.finditer(clause):
        if use := _USES.match(clause, m.end()):
            what = m.lastgroup or ""
            level = _SEVERITY.match(clause, use.end()) if use["disorder"] else None
            both = f"{what}.10" if level and level["mild"] else f"{what}.20" if level else f"{what}.10 {what}.20"       # 官方索引：mild 是 F1x.10，moderate、severe 是 F1x.20
            code = f"{what}.10" if use["abuse"] and what != "F17" else f"{what}.20" if use["hooked"] else both
            terms.append((m.start(), use.end(), "F17.200" if what == "F17" else code))
    terms.sort(key=lambda one: (one[0], -one[1]))
    return [one for n, one in enumerate(terms) if not any(other[0] <= one[0] and one[1] <= other[1] and other != one for other in terms[:n] + terms[n + 1:])]


def _infarct(m: re.Match[str]) -> str:
    when = (m["when"] or "").lower()
    if re.search("old|previous|prior|remote|chronic|陳舊", when):
        return "Z86.73"
    embolic = "emboli" in m[0].lower()
    if not m["vessel"]:
        return "I63.40" if embolic else "I63.9"
    side = {"r": "1", "右": "1", "l": "2", "左": "2", "b": "3", "雙": "3"}.get((m["side"] or " ")[0].lower(), "9")
    stem = next(row[1 if embolic else 2] for row in _VESSELS if re.match(row[0], m["vessel"], re.I))
    return stem if stem in ("I63.12", "I63.22") else stem + side
