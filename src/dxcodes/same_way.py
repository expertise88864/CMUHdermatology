"""同一個診斷的不同寫法先整理成同一種，後面的規則只要認一種。

只動寫法，不動意思：項目符號、「A/P:」、夾在英文裡的「右側」「慢性」、chr.／mod.／B/L；
寫在部位、牙位、嚴重度後面的「?」「r/o」「suspected」「(-)」說的是前面那個病，移到病名前面。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from . import wordings
from .quick import rule

_H = r"[^\S\n]"
_LINE = r"(?m:^)"
_ZH = {"右": "right", "左": "left", "雙": "bilateral", "兩": "bilateral", "慢性": "chronic", "急性": "acute", "輕度": "mild", "中度": "moderate", "重度": "severe", "嚴重": "severe", "復發性": "recurrent", "復發": "recurrent"}
#: 「-> R TKA」「=> f/u」是接下來要做的事，不是項目符號，不動
_SHORT = tuple((rule(pattern), new) for pattern, new in (
    (rf"(?<=\S){_H}{{2,}}(?=\S)", " "),
    (rf"{_LINE}{_H}*(?:A/P|a/p|\[{_H}*(?:Dx|DX|dx|Imp|IMP|A){_H}*\]|(?:Dx|DX|dx|Imp|IMP|A)(?=>)){_H}*[:：>]?{_H}*(?=\S)", "A: "),
    (rf"({_LINE}{_H}*(?:A:{_H}*)?)(?:[*•~]{_H}*|={_H}*|>{_H}*|[-–—]{_H}+)(?=[A-Za-z一-鿿])", r"\1"),
    (r"(?i:\bchr\.)\s?(?=[A-Za-z])", "chronic "), (r"(?i:\bmod\.)(?=\s*(?:[A-Za-z,)]|$))", "moderate"),
    (r"(?<![\w/])[Bb]/[Ll](?![\w/])|(?<![\w/])[Bb]ilat\b\.?", "bilateral"), (r"(?<![\w/])BL(?=\s+(?:[a-z]{4,}|CTS\b))|(?<=[A-Za-z],\s)BL(?=\s*(?:$|[,;\n]))", "bilateral"),
    (r"(?i:(?<![\w/])w/o)(?=\s)", "without"), (r"(?i:(?<![\w/])w/)\s?(?=[A-Za-z])", "with "), (r"(?i:(?<![\w/])d/t)(?=\s)", "due to"),
    (r"(?i:\binfx\b\.?)", "infection"), (rf"(?<=[A-Z]{{3}}){_H}+(?=(?:mild|moderate|severe|early|advanced|quiescent|active|inactive){_H}*(?:$|[\n,，;；]))", ", "), (r"(?i:\bsynd\.)", "syndrome"),
    (r"(?i:(?<=diabetes)\s+mellitus)(?=\s*[(（]\s*[-−–]\s*[)）])", ""),
))
_SIDE_BEFORE = rule(rf"([右左雙兩])[側邊]?{_H}*(?=[A-Za-z]{{3}})")
_SIDE_BEHIND = rule(rf"(?<=[A-Za-z)]){_H}*[,，]?{_H}*([右左雙兩])側(?={_H}*(?:$|[\n,，;；.。(?]))")
_KIND_BEFORE = rule(rf"(?<![一-鿿])(慢性|急性|輕度|中度|重度|嚴重|復發性|復發){_H}*(?=[A-Za-z]{{3}})")
_KIND_BEHIND = rule(rf"(?<=[A-Za-z)])({_H}*[,，]?{_H}*)(慢性|急性|輕度|中度|重度|復發性)(?={_H}*(?:$|[\n,，;；.。]))")
#: 「Onychomycosis - toenails」：連字號前後都空格的是逗號；「AK - 2」「HBV - 」不是
_DASH = rule(rf"(?<=[a-z]{{3}}){_H}+[-–—]{_H}+(?!(?i:acute|chronic)\b)(?=[A-Za-z]{{3}})|(?<=[A-Z]{{3}}){_H}+[-–—]{_H}+(?!(?i:acute|chronic)\b)(?=[A-Za-z]{{2}})")

# ── 寫在後面的懷疑、否認 ──
_PLACES = (r"(?>upper|lower|mid(?:dle)?|distal|proximal|medial|lateral|anterior|posterior|inner|outer|big|great|index|ring|little|face|nose|lips?|cheeks?|forehead|scalp|chin|ears?|neck|nape|trunk|back|chest|abdomen|arms?|forearms?|elbows?|wrists?|hands?|palms?|"
           r"fingernails?|fingers?|thumbs?|thighs?|legs?|knees?|shins?|calf|calves|ankles?|feet|foot|soles?|heels?|toenails?|toes?|nails?|hips?|shoulders?|groins?|axillae?|buttocks?|eyelids?|eyes?|lids?|breasts?|limbs?|extremit(?:y|ies)|side|area|region|lobes?|antrum|fundus|cardia|pylorus|body|sigmoid|rectum|colon|cecum|kidneys?|ureter|lungs?|ovary|gums?|O[DSU]|o[dsu]|part|tongue)")
#: 牙位、脊椎節段、肺葉、大小
_LEVEL = r"(?:(?:tooth|teeth)\s+#?\s?\d\d|#\s?\d\d|[CTL]\s?\d{1,2}\s?[-/]\s?[CTLS]?\s?\d{1,2}|[CTLS]\d{1,2}|[RL](?:UL|ML|LL)|\d+(?:\.\d+)?\s?(?:cm|mm))"
_SIDES = r"(?>right|left|bilateral|both|bil\.?|[RL]['’]t\.?|[RrLl]t\.?|RT|LT|R|L)"
_KINDS = r"(?:mild|moderate|severe|acute|chronic|recurrent|early|advanced|(?:stage|grade|type)\s+(?:\d|I{1,3}|IV)[ab]?)"
_WHERE = rf"(?>(?:{_LEVEL}|the|of|over|on|at|in|{_KINDS}|{_PLACES}|{_SIDES})(?![A-Za-z\d]))"
_REST = rf"(?:(?:{_H}+|{_H}*[,，(]{_H}*){_WHERE}[)]?)+"
_ASKED = rf"(?:{_H}*[,，(]?{_H}*(?:r/o|R/O|(?i:suspected|susp\b\.?|probable|possible|to be ruled out|rule out|to be excluded)|疑似|待排除|待確認){_H}*[)]?|{_H}*[(]?[?？][)]?)"
_REFUSED = rf"(?:{_H}*[(]{_H}*[-−–]{_H}*[)]|{_H}*[:：]{_H}*denied|(?:{_H}+|{_H}*[,，]{_H}*)(?:was |is )?(?i:ruled out|excluded))"
_NOT_PLACE = rf"(?!{_WHERE}(?:{_H}+{_WHERE})*{_H}*(?:[(（)?？,，]|r/o|R/O|susp|ruled|excl|$))"
_HEAD = rf"(?P<before>{_LINE}(?:[^\n;；]*[,，;；:：.]{_H}+|{_H}*(?:\d{{1,2}}[.)]{_H}*)?))(?P<it>{_NOT_PLACE}[A-Za-z][^\n,，;；:：?()]{{1,60}}?)(?P<rest>{_REST})"
_END = rf"[.。]?{_H}*(?=$|[\n;；])"
_ASKED_BEHIND, _REFUSED_BEHIND = rule(_HEAD + _ASKED + _END), rule(_HEAD + _REFUSED + _END)
_ONLY_WHERE = rule(rf"{_WHERE}(?:\s+{_WHERE})*", re.I)
_ALREADY = rule(r"\b(?:r/o|no|not|susp\w*|possible|probable|vs)\b", re.I)
#: 「eczema, both hands, r/o」下一行是「1. …」：問的是後面那一串
_LIST_FOLLOWS = rule(r"\s*\n\s*[(（]?1[.)）、]")
#: 整句最後才說懷疑：「MDD, recurrent, moderate, suspected」「IDA (suspected)」。句子裡只有一種病時，說的就是它
_SUSPECTED = r"(?:suspected|suspicious|probable|possible|r/o|to be (?:ruled out|excluded|confirmed)|疑似|待排除|待確認)"
_BEHIND = rule(rf"(?:[,，(（]\s*(?:susp\b\.?|{_SUSPECTED})|^[^,，]*\ssusp\b\.?|\s{_SUSPECTED})\s*[)）]?\s*[.。]?\s*$", re.I)        # 「Keflex susp」是懸液
#: 「BCC (suspected), left cheek」
_IN_BRACKETS = rule(rf"(?P<before>{_LINE}(?:[^\n;；]*[,，;；:：.]{_H}+|{_H}*(?:\d{{1,2}}[.)]{_H}*)?))(?P<it>[A-Za-z][^\n,，;；:：?()]{{1,60}}?){_H}*[(]{_H}*(?:r/o|R/O|(?i:suspected|susp\.?|probable|possible)|疑似|[?？]){_H}*[)](?P<rest>)(?=\s*[,，])")
#: 「no occlusal caries」：牙面寫到後面，免得被當成另一件事
_DECAY = rule(r"\b(no|r/o) ((?:occlusal|mesial|distal|proximal|interproximal|cervical|buccal|lingual|recurrent|secondary|deep)) caries\b", re.I)
_HEAD_MARK = rule(r"\s*(?:\d{1,2}[.)](?!\d)\s*)?(?:(?:A|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]\s*)?(?:\d{1,2}[.)](?!\d)\s*)?", re.I)

#: 「Imp: melasma, Tri-Luma HS」「BPG 2.4 MU IM」「hair dye (PPD)」「CM follow-up」：睡前、肌肉注射、染劑成分、個管師，不是化膿性汗腺炎、傳染性單核球症、色素性紫斑、隱球菌腦膜炎
_BEDTIME = rule(rf"(?<![\w/])(?P<word>[A-Za-z0-9#%.+)-]+)(?P<gap>{_H}+)(?P<it>HS|IM)\b(?!{_H}*,?{_H}*(?i:hurley|stage|IHS4|axilla|groin|infection|with))")
_BEFORE_A_DISEASE = rule(r"(?:A|Imp|Dx|mild|moderate|severe|r/o|of|with|and|vs\.?|known|chronic|active|suspect(?:ed)?|suspicious|possible|probable|for|old|early|\d{1,2}[.)]|susp\.?|no|has|had|refractory|stable|recurrent|under|flare)$", re.I)
_DYE = rule(r"(?i:\b(?:dye|allergen|patch test)\b[^\n,;]{0,12})\bPPD\b")
#: 「NPO after MN」是午夜；「ILI TA」是病灶內注射，不是類流感
_MIDNIGHT = rule(r"\b(?P<npo>(?:NPO|fast(?:ing|ed)?|禁食)[^\n,，;；。]{0,15}?)\bMN\b|\bMN(?=\s*(?:後|起|開始)?\s*(?:NPO|禁食))", re.I)
_INJECTED = rule(r"(?<![\w/])ILI(?=\s*(?:with |of )?(?:TA\b|triam|kena))", re.I)
_MANAGER = rule(r"\bCM(?=\s+(?i:follow|f/u|visit|education|衛教|收案|追蹤))")

#: 健保名稱的「未伴有阻塞或壞疽」：沒有阻塞、壞疽
_NOT_WITH = rule(r"(?:並)?未(?:伴有?|併有|合併有?|併發)(?=[一-鿿A-Za-z])")
#: 「乳癌個人史」：以前有的
_OWN_PAST = rule(r"(?P<it>[^\n,，;；。:：.]{2,25}?)的?之?個人(?:病)?史(?!\s*[:：])|個人(?:病)?史\s*[:：]\s*(?P<behind>[^\n,，;；。]{2,25})")

# ── 一句話斷成兩行 ──
#: 這一行還沒說完：逗號、with、r/o…結尾
_OPEN = rule(r"(?:[,，、(（]|(?<=\s)[/+&]|(?<![\w/])(?:with|without|of|and|or|due to|secondary to|related to|complicated by|in|on|at|over|the|r/o|rule out|s/p|status post|no|not|denied|denies|suspected|suspect|possible|probable|(?:with|and|of|due to)\s+(?:residual\s+)?(?:left|right|bilateral|acute|chronic|mild|moderate|severe)|疑似?|懷疑|否認|沒有|合併))\s*$", re.I)
#: 「allergy: no」「HTN: denied」「糖尿病：沒有」：已經答完了，不是「no⏎psoriasis」還沒說完
_ANSWERED = rule(r"(?:^|[.;；。])[^\S\n]*(?:\d{1,2}[.)]\s*)?(?P<it>[^.;；。:：]{1,40}?)\s*[:：]\s*(?:no|denied|denies|否認|沒有)\s*$", re.I)
#: 不是在問一件事，是一段的標題或做了什麼檢查：「Imp: no⏎psoriasis」的 no 管下一行
_HEADING = rule(r"(?:.*[\s/])?(?:imp(?:ression)?|dx|ddx|diagnos[ie]s|assessment|plan|problems?|[SOAP]|A/P|SOAP|CC|HPI|PI|PMHx?|PHx?|FHx?|P/?E|ROS|exam\w*|findings?|results?|reports?|imaging|images?|CTA?|CXR|KUB|MRI|MRA|PET|x-?ray|films?|sono\w*|echo\w*|ultrasound|US|"
                r"EKG|ECG|EEG|EMG|NCV|NCS|bx|biops\w+|path\w*|HP|cytology|culture|smear|KOH|lab\w*|blood|U/?A|scope|EGD|PES|colonoscopy|dermoscopy|fundus|skin|note|comments?|hx|history)|.*(?:診斷|評估|印象|計畫|處置|主訴|現病史|病史|檢查|報告|切片|病理|抽血|超音波|影像|理學|皮膚|備註)", re.I)
#: 下一行是接著上一行說的
_GOES_ON = rule(r"\s*(?:[,，)）]|(?:with|without|and|or|of|due to|secondary to|related to|complicated by|associated with|in remission|over|involving)\s)")
_QUALIFIER = rule(rf"\s*{_WHERE}(?:[\s,，]+{_WHERE})*[.。]?\s*")
#: 這些開頭是新的一項、新的一段、醫囑、日期
_NEW = rule(r"\s*(?:[-–—*•~>=#→(（\[]|\d|(?:[A-Za-z][A-Za-z ./]{0,20}|[一-鿿]{1,6})\s*[:：]|(?:keep|add|start|stop|hold|give|check|arrange|refer|consult|follow|f/u|RTC|return|suggest|recommend|continue|cont|change|switch|order|plan|today|observe|educat\w*|explain\w*|Rx|Tx)\b|安排|建議|衛教|追蹤|轉|回診|開|續|繼續|觀察|$)", re.I)
_LOWER, _WORD, _BRACKET = rule(r"[a-z]{2}"), rule(r"[!-~]+|."), rule(r"\((?!\d{1,2}\)|[+-])")
_NARROWEST, _WIDE = 36, 60
_HALF = rule(rf"(?<!,)(?<![,(]\s)(?<![A-Za-z'’/])(?:{_SIDES}|chronic|acute|severe|moderate|mild)\s*$")
_ORDER = rule(r"(?:keep|add|start|stop|hold|give|check|arrange|refer|consult|follow|f/u|return|suggest|recommend|continue|cont|change|switch|order|plan|today|observe|educat\w*|explain\w*|wound|blood|labs?|next|no|he|she|pt|suture|biopsy|excision|topical|oral|pelvic traction|cervical traction|traction|shave|aspirat\w*|remove|removal|\w+(?:ed|ing)|indirect|direct|local|emergent|elective)\b", re.I)

#: 有劑量的一行是醫囑，不是上一行的後半
_DOSE = rule(r"\d\s*(?:mg|mcg|ug|ml|iu|gtt|#)(?![a-z])|\d#|\b(?:qd|bid|tid|qid|prn|qod|qw|q\d+[hdwm]|po|iv)\b", re.I)

# ── 「Right knee: ACL tear, meniscus tear」：部位寫在前面當標題 ──
_WHERE_FIRST = rf"(?:{_SIDES}\s+(?:{_PLACES}\s*)+|(?:{_PLACES}\s+)*{_PLACES}\s*[,，(]\s*{_SIDES}\s*[)]?|O[DSU]|[右左雙]側?(?:眼睛?|耳朵?|膝蓋?|肩膀?|手腕?|手肘|腳踝?|足踝?|髖部?|小腿|大腿|乳房?|腎))"
_HEADED = rule(rf"(?P<lead>{_LINE}{_H}*(?:\d{{1,2}}[.)]{_H}*)?(?:(?i:A|Imp|Dx)[:：]{_H}*)?)(?P<where>{_WHERE_FIRST}){_H}*[:：]{_H}*(?P<rest>[^\n]*)", re.I)
_ITEM = rule(r"\s*(?:[-–—*•]|\d{1,2}[.)](?!\d)|\(\d{1,2}\))\s*")
_OWN_SIDE = rule(rf"(?<![\w/]){_SIDES}(?![\w/'’])|\bO[DSU]\b|[右左雙]")

_HURT = rule(r"\b(?:sprain|strain|contusion|laceration|abrasion|fracture|fx|burn|scald|bite|dislocation|avulsion|crush\w*|(?:cut|open|stab|puncture) wound|LW)\b", re.I)

Known = Callable[[str], Sequence[tuple[int, int, Any]]]


def _moved(word: str, known: Known) -> Callable[[re.Match[str]], str]:
    def moved(m: re.Match[str]) -> str:
        said = m["it"].strip()
        if _LIST_FOLLOWS.match(m.string, m.end()) or _ALREADY.search(said) or _ONLY_WHERE.fullmatch(said):
            return m[0]
        if m["before"].rstrip()[-1:] in (",", "，") and not known(said) and not _HURT.search(said) and re.search(r"episode|type|stage|grade|phase|onset", said, re.I):       # 「MDD, single episode, moderate?」：問的是前面那個病
            return m[0]
        return f"{m['before']}{word} {m['it']}{m['rest']}"
    return moved


def _wide(text: str) -> int:
    """畫面上占幾格：中文兩格。"""
    return len(text) + sum(1 for one in text if one >= "\u2e80") if not text.isascii() else len(text)


def _answered(line: str) -> bool:
    """「DM: no」：問的是冒號前面那一項，和下一行無關。"""
    said = _ANSWERED.search(line)
    return bool(said) and not _HEADING.fullmatch(said["it"].strip())        # type: ignore[index]


def _joined(text: str, known: Known, assessed: bool) -> str:
    """醫院系統會把長句換行：沒說完的一行和下一行接回去。"""
    lines = text.split("\n")
    widest = max(map(_wide, map(str.rstrip, lines)))
    #: 再多一個字就放不下的：寫滿才換的。只有一行這樣、又不長，可能只是剛好最長
    full_at = {n for n, (one, after) in enumerate(zip(lines, lines[1:], strict=False)) if after.strip() and _wide(one.rstrip()) + 1 + _wide(_WORD.match(after.lstrip())[0]) > widest}       # type: ignore[index]
    boxed = widest >= _NARROWEST and len(full_at) > 1 or widest >= _WIDE
    kept = [lines[0]]
    for n, line in enumerate(lines[1:]):
        last, start = kept[-1], line.lstrip()
        broken = False
        if last.strip() and start:
            if boxed and n in full_at and last.rstrip()[-1:].isascii() and (_LOWER.match(start) or _BRACKET.match(start) or _HALF.search(last)) and not _ORDER.match(start) and not _DOSE.search(line):
                broken = True
            elif not _NEW.match(line):
                if _QUALIFIER.fullmatch(line):                          # 「impacted cerumen⏎R」
                    kept[-1] = f"{last.rstrip(' .。')}, {start}"
                    continue
                broken = bool(_OPEN.search(last) and not _answered(last) or _GOES_ON.match(line) or last.count("(") > last.count(")") and line.count(")") > line.count("("))
                if not broken and assessed and _LOWER.match(start) and last[-1:].isalpha() and len(line.split()) < 4 and not re.search(r"\d", line):       # 「SLE with lupus⏎nephritis」：斷在病名中間
                    tail = " ".join(last.split()[-3:])
                    broken = any(a < len(tail) < b for a, b, _entry in known(f"{tail} {start}"))
        if broken:
            kept[-1] = f"{last.rstrip()} {start}"
        else:
            kept.append(line)
    return "\n".join(kept)


def whole_lines(text: str, assessed: bool, known: Known) -> str:
    """換行接回去、別的都不動的原文。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return _joined(text, known, assessed) if "\n" in text else text


def _spread(text: str, known: Known) -> str:
    """標題的部位寫到後面每一個病名旁邊。"""
    lines, done, where = text.split("\n"), [], ""
    for line in lines:
        m = _HEADED.match(line)
        if m:
            where = m["where"].strip()
            if not m["rest"].strip():
                done.append(line)
                continue
            done.append(m["lead"] + said if (said := _each(m["rest"], where, known)) else line)
            where = ""
            continue
        item = _ITEM.match(line) if where else None
        if item:
            done.append(line[:item.end()] + (_each(line[item.end():], where, known) or line[item.end():]))
            continue
        where = ""
        done.append(line)
    return "\n".join(done)


#: 「r/o glaucoma, uveitis」「no cataract, glaucoma」：前面這個字管到後面每一個，不能拆成一句一句
_FOR_ALL = rule(r"\br\s*/\s*o\b|\brule[\s-]?out|\bsusp|\b(?:no|not|non|nor|neither|without|w/o|never|neg(?:ative)?|den(?:y|ies|ied)|absent|exclu\w+|unlikely|possibl[ey]|probabl[ey]|likely|prob|poss|maybe|vs|versus|consider|favou?r|risk|prevent|avoid|screen\w*|family|fhx?|mother|father|brother|sister|son|daughter)\b|\bd/?dx?\b|[?？]|[疑排考鑑可無沒否未非不勿免防篩父母兄弟姊妹家]", re.I)


def _each(said: str, where: str, known: Known) -> str:
    parts: list[str] = []
    more: list[str] = []
    for part in re.split(r"\s*[,，]\s*", said):
        if parts and not known(part) and not _HURT.search(part):
            more[-1] += f", {part}"
        else:
            parts.append(part)
            more.append("")
    if len(parts) > 1 and _FOR_ALL.search(said):
        return ""
    found = [(part, bool(known(part)), bool(_HURT.search(part))) for part in parts]
    if len(found) == 1 and (not found[0][1] or more[0] or len(found[0][0].split()) > 4) or all(_OWN_SIDE.search(part) or not (named or hurt) for part, named, hurt in found):
        return ""
    return "; ".join((part if _OWN_SIDE.search(part) or not (named or hurt) else f"{where} {part}" if hurt else f"{part}, {where}") + rest for (part, named, hurt), rest in zip(found, more, strict=True))       # 「left ankle sprain」：外傷的部位要寫在前面


def settled(text: str, assessed: bool, known: Known) -> str:
    """`assessed`：處置欄。`known`：一段文字裡有哪些病名。"""
    if not text:
        return text
    text = wordings.plain(text, known)
    if "\n" in text:
        text = wordings.under_titles(_joined(text, known, assessed), known)
    if assessed and (":" in text or "：" in text):
        text = _spread(text, known)
    for pattern, new in _SHORT:
        text = pattern.sub(new, text)
    text = _SIDE_BEFORE.sub(lambda m: _ZH[m[1]] + " ", text)
    text = _SIDE_BEHIND.sub(lambda m: ", " + _ZH[m[1]], text)
    text = _KIND_BEFORE.sub(lambda m: _ZH[m[1]] + " ", text)
    text = _KIND_BEHIND.sub(lambda m: m[1] + _ZH[m[2]], text)
    text = _DASH.sub(", ", text)
    text = _BEDTIME.sub(lambda m: m[0] if _BEFORE_A_DISEASE.match(m["word"]) else m["word"] + m["gap"] + m["it"].lower(), text)
    text = _INJECTED.sub("intralesional", _MIDNIGHT.sub(lambda m: (m["npo"] or "") + "midnight", text))
    text = _MANAGER.sub("cm", _DYE.sub(lambda m: m[0][:-3] + "paraphenylenediamine", text))
    if "未" in text or "史" in text:
        text = _NOT_WITH.sub("無", text)
        text = _OWN_PAST.sub(lambda m: f"history of {m['it'] or m['behind']}" if known(m["it"] or m["behind"]) else m[0], text)
    text = _IN_BRACKETS.sub(_moved("r/o", known), text)
    text = _REFUSED_BEHIND.sub(_moved("no", known), _ASKED_BEHIND.sub(_moved("r/o", known), text))
    text = _DECAY.sub(r"\1 caries, \2", text)
    return text


def asks_last(clause: str) -> str:
    """整句最後才說懷疑的，把懷疑移到最前面；沒有的是空字串。"""
    behind = _BEHIND.search(clause)
    if not behind:
        return ""
    head = _HEAD_MARK.match(clause)
    start = head.end() if head else 0
    if "r/o" in behind[0].lower() and not start:                   # 「eczema, r/o」後面可能還有下一行
        return ""
    return f"{clause[:start]}r/o {clause[start:behind.start()].strip()}"


def one_disease(said: Sequence[Any]) -> bool:
    """這一句只說了一種病，而且讀成確定有。"""
    return bool(said) and not any(one.unsure or one.doubt for one in said) and len({one.code[:3] for one in said}) == 1


# ── 提到了，但不是這一次的診斷 ──
_PART = r"[^,，;；。\n]"
_CLINIC = r"(?:[一-鿿]{1,6}科(?:門診)?|(?:神內|心內|腸內|胸內|腎內|感染|風免|新陳代謝|婦產|骨|精神|家醫|復健|他院|外院|診所|原醫師|LMD|CV|GI|GU|GYN|ENT|NEPH|NEURO|META|OPH|PSY|RIA|PMR|ortho|cardio\w*|nephro\w*|neuro\w*|endo\w*)(?:\s*(?:OPD|門診))?)"
#: `it` 是提到的病：轉去別科看的、只是警告的、疫苗預防的、要看有沒有的
_ELSEWHERE = tuple(rule(pattern, re.I) for pattern in (
    r"\b(?:refer(?:red|ral)?|consult(?:ed|ation)?)\s+(?:to\s+)?(?P<it>(?-i:[A-Z]{2,5}))\b",
    rf"(?P<it>{_PART}{{2,30}}?)\s*(?:建議|請|可|需|宜|先)\s*(?:去|至|到|改|先)?\s*(?:看|轉|掛|找){_CLINIC}",
    rf"{_CLINIC}\s*(?:先|再)?(?:看|評估|檢查|確認)\s*(?P<it>{_PART}{{2,30}})",
    rf"(?P<it>{_PART}{{2,30}}?)\s*(?:於|在|由|at|by|(?<=[A-Za-z\s]))\s*{_CLINIC}\s*(?:追蹤|控制|治療|follow|f/u)",
    rf"(?P<it>{_PART}{{2,30}}?)\s*(?:f/u|follow(?:ed)?(?:[- ]?up)?|控制|追蹤)\s*(?:at|by|with|in|於|在)\s*{_CLINIC}",
    rf"(?:轉|會診|照會){_CLINIC}\s*(?:做|評估|排除|確認|檢查)\s*(?P<it>{_PART}{{2,30}})",
    rf"(?P<it>{_PART}{{2,40}}?)\s+(?:was |were )?warned\b",
    rf"\b(?:evaluat\w*|look(?:ing)?|assess\w*)\s+for\s+(?P<it>{_PART}{{2,40}})",
    rf"\b(?:may|might|could)\s+(?:become|turn|get|have)\s+(?P<it>{_PART}{{2,40}})",
    rf"(?:再評估|(?:後|再|下次)看(?!診)|排除|留意|小心)\s*(?P<it>{_PART}{{2,20}})",
    rf"(?P<it>{_PART}{{2,30}}?)\s*(?:時|就|則)?(?:要|請|應|立刻|立即|馬上|隨時)\s*(?:回診|掛急診|到急診|送急診|急診|就醫)|(?P<also>{_PART}{{2,30}}?)\s*掛急診",
    rf"(?P<it>{_PART}{{2,30}}?)\s*(?:球菌|病毒)?\s*(?:疫苗|vaccin\w*)",
    rf"(?:轉介?|掛)\s*(?P<it>{_PART}{{2,8}}?)\s*(?:特別|整合)?門診",
    rf"\bstop\s*(?P<it>{_PART}{{2,10}})藥",
    rf"(?:因|due to|because of)\s*(?P<it>{_PART}{{2,15}}?)\s*(?:而)?(?:拔除|拔掉|\bs/p ext\w*)|(?P<first>蛀牙|齲齒|caries)\s*(?:已|後)?(?:拔除|拔掉|extract\w*)|\bextract(?:ed|ion)\b{_PART}{{0,25}}\bdue to\s+(?P<also>{_PART}{{2,20}})",
    r"\bpre-\s?(?P<it>ESRD|dialysis)|\bnot (?:yet )?(?:on|need(?:ing)?|requir\w+)\s+(?P<also>(?:dialysis|HD|PD|H/D|oxygen)\b)|(?:即|再|就|才|考慮|準備|討論|將來|未來|暫不|尚未|還沒|不用|不需)(?:要|需)?(?:開始)?(?P<more>洗腎|透析)",
))
#: 下次才要做的處置
_CARE_CODE = rule(r"Z4[678]|Z29\.3")
_LATER = rule(r"\bnext\s+(?:week|visit|time|month|mon|tue|wed|thu|fri|sat)|\b(?:in\s+)?\d+(?:\s*[-~]\s*\d+)?\s*(?:days?|d|weeks?|wks?|w)\s*(?:later|for|後)|\br/s\s+(?:in\s+)?\d+|\d+\s*(?:天|日|週|周|個月)後|下次|下週|下周|轉介", re.I)
_TODAY = rule(r"\btoday\b|今天|今日|本日|\bdone\b|已", re.I)


def elsewhere(clause: str, said: Sequence[Any]) -> list[Any]:
    """這一句裡只是提到的：不是病人這一次的診斷。"""
    if not said:
        return []
    said = [one for one in said if not one.code.startswith(("Z2", "Z7"))]
    spans = [m.span(name) for pattern in _ELSEWHERE for m in pattern.finditer(clause) for name, text in m.groupdict().items() if text]
    only = []
    for one in said:
        places = [m.span() for m in re.finditer(re.escape(one.text), clause)] if one.text else []
        if places and (one.code[:3] == "K02" or one.code[:2] != "K0") and all(any(start < stop and end > begin for begin, stop in spans) for start, end in places):
            only.append(one)
        elif places and _CARE_CODE.match(one.code):
            start = max(clause.rfind(mark, 0, places[0][0]) for mark in ",，;；。.") + 1
            part = re.split(r"[,，;；。]|\.(?:\s|$)", clause[start:])[0]
            if _LATER.search(part) and not _TODAY.search(part):
                only.append(one)
    return only


#: 「DM diet」「糖尿病飲食衛教」：飲食醫囑，單靠這幾個字不先勾（使用者 2026-12-29）；「DM, diet control」「DM diet control」是在治療這個病
_DIET = rule(r"\s*(?:(?:diet|meals?)\b(?!\s*[- ]?control)|飲食(?!控制)|餐)", re.I)


def only_a_diet(clause: str, said: Sequence[Any]) -> list[Any]:
    """每一次提到都是「某某病的飲食」的那幾個。"""
    if not _DIET.search(clause):
        return []
    return [one for one in said if one.text and (places := [m.end() for m in re.finditer(re.escape(one.text), clause)]) and all(_DIET.match(clause, end) for end in places)]


#: 「Raynaud's (-)」「dry socket 48?」：整句最後的記號緊接著哪一個病
_LAST_MARK = rule(r"\s*(?:(?P<no>[(（]\s*[-−–]\s*[)）]|[,，]?\s*(?:was |is )?(?i:ruled out|excluded))|[(（]?\s*[?？]\s*[)）]?)\s*[.。]?\s*$")
_BETWEEN = rule(rf"(?>['’]s?\b|\s|#?\s?\d\d\b|{_WHERE}|[,，]\s*(?={_WHERE})|flare|mellitus|tooth|teeth|disease|syndrome|disorder|due to(?:\s[a-z]+){{1,3}}|without\s[A-Za-z]+|潰瘍|側|眼|耳|雙|[左右])*")


def marked_last(clause: str, said: Sequence[Any]) -> tuple[list[Any], bool]:
    """整句最後的「?」「(-)」「ruled out」說的是哪幾個，和是不是「沒有」。"""
    mark = _LAST_MARK.search(clause)
    if not mark or not said:
        return [], False
    return [one for one in said if one.text and (at := clause.rfind(one.text, 0, mark.start())) >= 0 and _BETWEEN.fullmatch(clause, at + len(one.text), mark.start())], bool(mark["no"])


#: 骨折、外傷寫明是在恢復中的回診
_RECOVERING = rule(r"(?<!未)[癒愈]合中|[癒愈]合良好|\bcallus\b|(?<!non-)(?<!non)(?<!delayed )(?<!poor )\bhealing\b(?! by)|第\s*(?:[二三四五六七八九十]+|\d+)\s*[週周]\s*(?:回診|複診)|(?:今[天日]|本日)\s*拆(?:除)?石膏"
                         r"|\b(?:[2-9]|1\d)\s*(?:months?|mos?|wks?|weeks?)\s*(?:post[- ]?(?:injury|fracture|op\w*)|f/?u|follow[- ]?up)(?![A-Za-z])", re.I)
_STILL_NEW = rule(r"小時前|今[早晨]|昨[天晚]|剛剛?|\bhours? ago|\bhrs? ago|\byesterday\b|\b(?:arrange|admi(?:t|ssion)|schedule\w*)\b|安排|住院|手術", re.I)


def later_visit(history: str, signs: str, plan: str, emergency: bool) -> str:
    """其他地方看不出第幾次來的時候才問：寫明正在癒合、第幾週回診的是後續（D）。"""
    text = f"{history}\n{signs}\n{plan}"
    return "D" if not emergency and _RECOVERING.search(text) and not _STILL_NEW.search(text) else ""
