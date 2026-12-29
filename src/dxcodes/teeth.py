"""牙科的寫法：先整理成病名表認得的說法，再把診斷和徵候各寫一半的合起來（哪一面、蛀到哪一層、為什麼缺牙）。

代碼照官方英文索引和列表（K00–K08、M26、M27）；一顆牙一顆牙寫的，每一種蛀牙各一個代碼。
"""
from __future__ import annotations

import re
from collections.abc import Callable

from . import clinics

#: 出現這些字才當成牙科的病歷
DENTAL = re.compile(r"pulp(?:itis|otomy|ectomy)|\bcaries\b|\bRCT\b|#\s?[1-8][1-8]\b|\bcrown\b|牙|denture|\bdental\b|\btooth\b|\bteeth\b|periodont|gingiv|edentul|智齒|\bRAS\b|orthodon|矯正|\bECC\b(?=\s*(?:$|[,，;；(（]|with|multiple))|diastema|\bTM[JD]\b|\bOKC\b|補綴|贋復|white spot|\benamel\b|(?<!cochlear )\bimplant\b|\bdeciduous\b|\bendo-?perio|perio-?endo|\bPPD\s*\d|\bBOP\b", re.I | re.M)
#: 別科的一行裡要有這些字，才換那一行；縮寫別科另有意思（CAP 肺炎、RAS 腎動脈狹窄、骨科的 implant、ortho），不換
_CLEARLY = re.compile(r"pulpitis|\bcaries\b|\bRCT\b(?=\s*#?\s?[1-8][1-8]\b)|牙|\bdentures?\b|\bdental\b|\btooth\b|\bteeth\b|periodont|gingiv|edentul|智齒|pericoron", re.I)
_DENTISTS_SAY = frozenset({r"\bSSC\b", r"\bCAP\b", r"\bECC\b|early childhood caries", r"\bRAS\b", r"\bOKC\b"})
_TEETH = r"#?\s?[1-8][1-8](?:(?:\s*[,，、&+]\s*|\s+)(?:#\s?)?[1-8][1-8]\b)*"
_LAST = r"(?=[\s,，;；。)）]|#|$)"

_WORDS = tuple((re.compile(pattern, flags), new) for pattern, new, flags in (
    (r"\bSSC\b", "crown", 0), (r"\bCAP\b", "chronic apical periodontitis", 0), (r"\bECC\b|early childhood caries", "dental caries", 0), (r"\bRAS\b", "aphthous ulcer", 0), (r"\bOKC\b", "odontogenic keratocyst", 0),
    (r"復發性口瘡性?潰瘍|口瘡性潰瘍", "aphthous ulcer", 0), (r"褥瘡性潰瘍", "denture sore", 0),
    (rf"\s*[(（]\s*{_TEETH}[^()（）\n]{{0,12}}[)）]", "", 0),                                                       # 「localized (#16 26 36), severe」：哪幾顆不影響代碼
    (r"[^\n,，;；()（）]*(?:阻生齒|智齒|impacted|wisdom)[^\n,，;；()（）]*(?:已拔除|已拔|拔除後|extracted)[^\n()（）]*", "", re.I),   # 「阻生齒 #28 #38 已拔除」：這次不是來看阻生齒
    (r"\b((?:deep\s+)?(?:occlusal|mesial|distal|proximal|interproximal|cervical|buccal pits?|buccal|lingual|labial|incisal|pits?(?: and |[/ &]+)fissures?|recurrent|secondary|radiation(?:[- ](?:related|induced))?))\s+(?=(?:root )?(?:caries|decay)\b(?!\s*[,(]?\s*(?:into|penetrating|reaching|to|with) (?:(?:in)?to )?(?:the )?(?:pulp|dentin|enamel)))", r"\1, ", re.I),
    (r"急性\s*(?:智齒|牙冠|冠)(?:冠)?周圍?炎", "acute pericoronitis", 0), (r"(?:智齒|牙冠|冠)(?:冠)?周圍?炎", "pericoronitis", 0),
    (r"根尖(?:周圍?|牙周)炎", "chronic apical periodontitis", 0), (r"(?<!慢性)(?<!急性)根尖膿瘍", "periapical abscess", 0),
    (r"(?<=\d )AAP\b", "asymptomatic apical periodontitis", 0), (r"(?<=\d )SAP\b", "symptomatic apical periodontitis", 0), (r"\bpulpitis\s*[,，(（]\s*(ir)?reversible\b[)）]?", r"\1reversible pulpitis", re.I),
    (r"(?:智齒|wisdom tooth)\s*(?:發炎|inflam\w+)", "pericoronitis", re.I), (r"\benamel[-\s/]*dentin(?:[-\s/]*pulp)? (?=fracture|fx)", "crown ", re.I), (r"\bbone loss (?:around|at|of) (?:the )?implant", "peri-implantitis", re.I),
    (r"\b(?:alveolar|marginal|crestal|vertical|horizontal|crater|severe|generali[sz]ed)\s+bone loss|\bbone loss\b", "alveolar change", re.I), (r"(?<!renal )(?<!ureteral )(?<!urinary )(?<!bladder )(?<!kidney )(?<!dental )(?<!gingival )\bcalculus\b", "dental calculus", re.I),                          # 牙結石、齒槽骨流失：不是尿路結石和骨質疏鬆
     (r"(?<!dental )(?<!cochlear )\bimplant failure|failed implant", "dental implant failure", re.I),
    (r"premature (?:loss|shedding|exfoliation)(?: of)?\s*(?=#?\s?[5-8][1-5]\b)|乳牙(?:過)?早(?:期)?(?:脫落?|喪失)", "premature shedding of primary tooth ", re.I),
    (r"(?:#?\s?[5-8][1-5]\s*)over-?retained", "over-retained deciduous tooth", re.I), (r"(?:全口|局部|活動)?假牙\s*(?:製作|裝戴|試戴|取模|印模|交件)|\b(?:CD|RPD|FPD|denture)\s*(?:delivery|fabrication|try-?in|impression)|(?:fractured|broken) denture|denture fracture", "adjustment of denture", re.I),
    (r"white spot (?:lesions?|caries)?", "white spot caries ", re.I), (r"(?<!congenitally )(?<!congenital )\bmissing (?=#)", "missing tooth ", re.I), (r"\bspacing\s*[,，]\s*(?=(?:midline )?diastema)", "", re.I), (r"\bfailed (?:RCT|root canal(?: treatment)?|endo\w*)", "endodontic failure", re.I),
    (r"\b(?:previous(?:ly)?|prior|old)\s+(?:RCT|RCF|root canal \w+|treated tooth)[^\n,，;；]{0,10}[,，]?\s*(?:under-?filled|short)\b|\b(?:RCT|RCF)\b[^\n,，;；]{0,6}under-?filled", "endodontic underfill", re.I),
    (r"(?:crown|bridge|filling|inlay|onlay|restoration|牙冠|牙套|補綴物|填補物|補牙)\s*(?:#?\s?[1-8][1-8]\s*)?(?:dislodge\w*|debond\w*|decement\w*|fell off|came off|lost|loose\w*|脫落|掉了?|鬆脫)", "dislodged dental restoration", re.I),
    (r"dislodge\w*\s+(?:#?\s?[1-8][1-8]\s*)?(?:crown|bridge|filling|restoration)", "dislodged dental restoration", re.I),
    (r"(?:假牙|denture)\s*(?:#?\s?[1-8][1-8]\s*)?(?:脫落|鬆脫?|不合|不密合|loose\w*|ill-?fitting|unstable)|loose (?:upper |lower |complete |partial |old )*denture|ill-?fitting (?:upper |lower )*denture|假牙修[磨整]|denture (?:adjust\w*|relin\w*|repair)", "adjustment of denture", re.I),
    (r"假牙\S{0,3}(?:壓痛|磨痛|壓傷|磨傷|咬痛)|(?:traumatic|pressure) ulcers?\s*[,，(（]?\s*(?:from |due to |by )?denture", "denture sore", re.I),
    (rf"(?:(?:traumatic\s+)?(?:avuls\w+|sub-?luxat\w+|luxat\w+|intru\w+|extru\w+|concussion)\s*(?:of |,|-)?\s*(?:tooth )?{_TEETH})|{_TEETH}\s*(?:tooth )?(?:(?:lateral|extrusive|intrusive)\s+)?(?:avuls(?:ion|ed)|sub-?luxation|luxation|intrusion|extrusion|concussion){_LAST}", "luxation of tooth", re.I),
    (r"(?:delayed|ectopic|retarded|disturb\w*)\s+(?:tooth )?eruption|(?:萌發|萌出|長牙)(?:延遲|遲緩|異常|障礙)|異位萌[出發]", "disturbance of tooth eruption", re.I),
    (r"(?:over-?retained|prolonged retention of|retained)\s+(?:(?:deciduous|primary|baby|milk)\s*)?(?:tooth |teeth )?(?=#?\s?[5-8][1-5]\b)|(?:over-?)?retained (?:deciduous|primary|baby) (?:tooth|teeth)|乳牙滯留", "over-retained deciduous tooth ", re.I),
    (r"(?:congenital(?:ly)?|developmentally)\s+(?:missing|absent)|先天性?缺牙", "anodontia", re.I),
    (r"post-?(?:extraction|op) (?:bleeding|hemorrhage|oozing)|(?:bleeding|oozing) (?:after|post) (?:tooth |dental )?(?:extraction|odontectomy)|拔牙後?(?:傷口)?(?:持續)?(?:出血|流血|滲血)", "post-extraction hemorrhage", re.I),
    (r"\b(?:orthodontic|ortho)\s+(?:treatment|tx|adjustment|follow-?up|f/u|appliance\w*|retainer\w*)(?:\s*[,，]?\s*(?:monthly |regular )?(?:adjustment|check|visit))?|矯正(?:器|裝置)?(?:調整|回診|追蹤|治療中)", "adjustment of orthodontic device", re.I),
    (r"\bTMJ (?:disc|disk) displacement|\b(?:disc|disk) displacement(?: with(?:out)? reduction)?\s*[,，]?\s*(left|right|bil\w*)?\s*TMJ", r"TMJ internal derangement, \1", re.I),
    (r"\bimplant\s*(?:#?\s?[1-8][1-8]\s*)?(?:follow-?up|f/u|maintenance|check)", "dental implant status", re.I),
))


def tidied(text: str, dentist: bool) -> str:
    """`dentist`：勾了耳鼻喉（牙科、口腔外科）。別科只換明白寫著牙齒的那一行。"""
    if dentist:
        if DENTAL.search(text):
            for pattern, new in _WORDS:
                text = pattern.sub(new, text)
        return text
    if not _CLEARLY.search(text):
        return text
    lines = text.split("\n")
    for n, line in enumerate(lines):
        if _CLEARLY.search(line):
            for pattern, new in _WORDS:
                if pattern.pattern not in _DENTISTS_SAY:
                    line = pattern.sub(new, line)
            lines[n] = line
    return "\n".join(lines)


# ── 整份病歷 ──
_NO_PULP = re.compile(r"\bno (?:pulp|dentin)\w*[^\n,，;；]*|(?:pulp|牙髓)\s*(?:is |was )?(?:not (?:involved|exposed)|free|未暴露|沒有暴露)", re.I)
_DECAYED = re.compile(r"caries|carious|decay|齲|蛀", re.I)
_DEPTH = (("3", re.compile(r"(?:caries|decay|蛀|齲)[^\n;；]{0,24}(?:\binto (?:the )?pulp|\bpulp(?: exposure| exposed| involve\w*)|及牙髓|到牙髓)|(?:with|and) pulp(?:al)? (?:exposure|involvement)|pulp exposed", re.I)),
          ("2", re.compile(r"\bdentin\w*|象牙質|牙本質|approach\w* (?:the )?pulp|near (?:the )?pulp|近(?:牙)?髓|\bdeep\b|深(?:部|層)?(?:蛀|齲)|DEJ", re.I)), ("1", re.compile(r"\benamel\b|琺瑯質|white spot|incipient|初期", re.I)))
_FACE = (("5", re.compile(r"\bbuccal pits?\b|\bocclusal\b|\bpits?\b|\bfissures?\b|咬合面|溝隙|(?<![A-Za-z])O\b(?!\w)", re.I)),
         ("6", re.compile(r"\b(?:proximal|interproximal|mesial|distal|buccal|lingual|labial|palatal|cervical|smooth)\b|鄰接面|平滑面|牙頸|(?<![A-Za-z])(?:M|D|B|MO|DO|MOD|OD|OM|DL|ML|MB|DB)\b(?= )", re.I)))


def _kind(piece: str) -> str:
    """這一小段寫的蛀牙：哪一面、蛀到哪一層；兩樣都有才算。兩面都有的（DO）是鄰接面。"""
    depth = next((digit for digit, said in _DEPTH if said.search(_NO_PULP.sub(" ", piece))), "")
    faces = [digit for digit, said in _FACE if said.search(piece)]
    if re.search(r"\bpits?\b", piece, re.I):
        faces = ["5"]
    if depth == "1" and not faces and re.search(r"white spot", piece, re.I) and re.search(r"#", piece) and not re.search(r"#\s?[1-8][4-8]", piece):      # 門牙沒有咬合面
        faces = ["6"]
    return f"K02.{'6' if '6' in faces else '5'}{depth}" if depth and faces else ""


def settle(visit: clinics.Visit, more: Callable[..., None]) -> None:
    said = "\n".join(visit.lines)
    ticked = {one.code for one in visit.ticked()}
    if decayed := next((one for one in visit.ticked() if re.match(r"K02\.(?:[56]|9)", one.code)), None):
        kinds: list[str] = []
        for text in ("\n".join(visit.plan), said):                                                      # 診斷欄寫了哪一面、多深，就照診斷欄
            pieces = [piece for piece in re.split(r"[;；\n]|[,，](?=\s*(?:and\s*)?#)", text) if _DECAYED.search(piece) or re.search(r"#?\s?\b[1-8][1-8]\b", piece) and _DECAYED.search(text) and _kind(piece)]
            kinds = kinds or list(dict.fromkeys(filter(None, map(_kind, pieces))))
        kinds = kinds or [kind for kind in (_kind(" ".join(pieces)),) if kind]
        if kinds and len(kinds) < 4:
            if decayed.code not in kinds:
                visit.change(decayed, kinds[0])
            for kind in kinds:
                more(visit, kind, decayed, decayed.text)
    lost = re.search(r"(?:extract\w*|missing|lost|拔|缺牙)[^\n;；]{0,30}(?:caries|decay|蛀|齲)|(?:caries|decay|蛀|齲)[^\n;；]{0,12}(?:extract|拔)", said, re.I)
    if lost and any(code[:4] == "K08." and code.endswith("09") for code in ticked):                      # 「missing #46 (extracted d/t caries)」：缺牙的原因，不是現在的蛀牙
        for one in [one for one in visit.ticked() if one.code in ("K08.109", "K08.409")]:
            visit.change(one, f"{one.code[:-2]}39")
        visit.put_aside(lambda one: one.code[:3] == "K02")
    if "K12.1" in ticked and re.search(r"denture|假牙", said, re.I) and re.search(r"ridge|齒槽|牙床|gingiva|牙齦", said, re.I) and not re.search(r"stomatitis|口炎", said, re.I):       # 壓在牙床上的：K06.2（Hyperplasia, denture／irritative）
        visit.change(next(one for one in visit.ticked() if one.code == "K12.1"), "K06.2")
        ticked.add("K06.2")
    for one in [one for one in visit.ticked() if one.code == "L98.0" and re.search(r"gingiva|gum\b|牙齦|oral", visit.beside(one), re.I)]:
        visit.change(one, "K06.8")
    if "K08.129" in ticked:
        visit.put_aside(lambda one: one.code in ("K05.6", "K08.109"))
    if any(code[:4] in ("K04.", "K05.") for code in ticked):                                             # 牙齒的瘻管
        visit.put_aside(lambda one: one.code == "L98.8")
    if any(code[:5] == "M26.6" for code in ticked):                                                      # 說的是顳顎關節
        visit.put_aside(lambda one: one.code == "M25.50")
    for one in [one for one in visit.ticked() if one.code == "D21.9" and re.search(r"fibroma|纖維瘤", one.text, re.I)]:
        if place := re.search(r"(?P<K>buccal|oral|palat|gingiv|頰|口腔|顎|牙齦)|(?P<T>tongue|舌)|(?P<L>\blip|唇)", visit.beside(one), re.I):
            visit.change(one, {"K": "D10.39", "T": "D10.1", "L": "D10.0"}[str(place.lastgroup)])
    if ticked & {"K06.2", "K12.0", "K12.1"}:
        visit.put_aside(lambda one: one.code in ("L98.499", "L89.90"))


CODES = ("D10.39", "D10.1", "D10.0", "K06.2", "K06.8", "K08.139", "K08.439", *(f"K02.{face}{depth}" for face in "56" for depth in "123"))
