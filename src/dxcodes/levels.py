"""脊椎節段、牙位、傷口部位旁邊的縮寫：「PIVD L4/5」「#36 PN/AAP」「LW forehead」。

這些縮寫單獨寫時是別的意思（LDH 是檢驗、PN 是結節性癢疹、CTS 是腕隧道），所以只有旁邊真的寫了節段、牙位或部位才換成規則認得的寫法。
"""
from __future__ import annotations

import re

_LEVEL = r"(?:[CTL]\d{1,2}|S1)(?:\s?[-/~]\s?[CTLS]?\d{1,2})?(?![A-Za-z0-9])"
_REGIONS = {"C": "cervical", "T": "thoracic", "L": "lumbar", "S": "lumbar"}
_ON = re.compile(r"\b(L[1-5]|C[2-7])\s+(?:on|over)\s+([LCS])([1-7])\b")
_DISC = (r"(?:PIVD|PLID|HLD|LDH|CDH|HNP|(?:(?:lumbar|cervical|thoracic)\s+)?(?:intervertebral\s+)?dis[ck]\s+(?:protrusion|extrusion|prolapse|herniation|sequestration)"
         r"|(?:prolapsed|extruded|ruptured|herniated|sequestrated|protruded)\s+(?:(?:lumbar|cervical|thoracic|intervertebral)\s+)*dis[ck])")
_WORN = r"(?:DDD|(?:(?:lumbar|cervical|thoracic)\s+)?(?:black|degenerated)\s+dis[ck]|dis[ck]\s+(?:desiccation|degeneration))"
_NARROW = r"(?:(?:central|spinal|canal|lateral\s+recess|lumbar|cervical|thoracic)\s+)*stenosis"
_SLIP = r"(?:(?:degenerative|lytic|isthmic)\s+)?(?:DLS|(?:antero)?listhesis|slip|滑脫)"
_SAID = tuple((re.compile(rf"\b{said}(?![A-Za-z一-鿿])", re.I if said is not _SLIP else 0), now) for said, now in ((_DISC, "HIVD"), (_WORN, "{} DDD"), (_NARROW, "{} spinal stenosis"), (_SLIP, "spondylolisthesis")))
_AFTER, _BEFORE = re.compile(rf"\s*[,，]?\s*(?:(?:at|of|over)\s+)?({_LEVEL})"), re.compile(rf"({_LEVEL})\s*[,，]?\s*$")
#: 「C-spine stenosis」「L-spondylosis」：沒寫哪一節，只寫哪一段
_SPINE = re.compile(r"\b([CTL])-?\s?spine(?=\s+(?:HIVD|(?:canal |spinal )?stenosis|sprain|spondylosis|DDD)\b)|\b([CTL])-(?=spondylosis\b)")

#: 神經性跛行只有腰椎狹窄會有：沒寫哪一段也知道
_LUMBAR = re.compile(r"(?<!lumbar )(?<!cervical )(?<!thoracic )\bspinal stenosis(?=\s+with\s+neurogenic (?:intermittent )?claudication)", re.I)

_TOOTH = r"(?:[1-4][1-8]|[5-8][1-5])"
_DENTAL = {"PN": "pulp necrosis", "AIP": "irreversible pulpitis", "SIP": "irreversible pulpitis", "RP": "reversible pulpitis", "RR": "residual root", "DC": "dental caries", "ITM": "impacted wisdom tooth",
           "CTS": "cracked tooth", "PCO": "pulp canal obliteration", "AAA": "apical abscess", "CAA": "chronic apical abscess", "AAP": "apical periodontitis", "CAP": "chronic apical periodontitis", "SAP": "acute apical periodontitis",
           "DH": "dentin hypersensitivity", "ERR": "external root resorption", "PAP": "apical periodontitis"}
_TEETH = re.compile(rf"(#\s?{_TOOTH}(?:(?:\s*[,、]\s*|\s+)#?{_TOOTH})*)(?:\s*[:：,，]\s*|\s*)((?:{'|'.join(_DENTAL)})(?:\s?/\s?(?:{'|'.join(_DENTAL)}))?)(?![A-Za-z0-9])")
_TEETH_AFTER = re.compile(rf"\bDC\s*[:：]\s*(#?{_TOOTH}(?!\d)(?:[,、 ]+#?{_TOOTH}(?!\d))*)")

_PART = (r"(?:face|forehead|scalp|chin|lips?|cheek|nose|eyebrow|eyelid|ear|neck|arm|forearm|upper arm|elbow|wrist|hand|palm|fingers?|thumb|thigh|knee|leg|lower leg|shin|calf|ankle|foot|feet|toes?|heel|back|chest|shoulder|buttock"
         r"|前?額|頭皮|臉|下巴|嘴唇|眉|耳|前臂|上臂|手|肘|腕|指|大腿|小腿|膝|踝|足|腳)")
_WOUND = re.compile(rf"\b([LA])W(?=\s*(?:[,，(（]|at|on|over|of)?\s*(?:the\s+)?(?:(?:left|right|both|bil|[LR]['’]?t|[LR])\.?\s+|[左右雙]\s?)?{_PART})", re.I)
_BROKEN = re.compile(r"(?P<side>\b(?:[Ll]eft|[Rr]ight|[LRlr]['’]?t\.?)\s+)?\b(PHF|TPF|SCF)\b(?=\s*(?:$|[,，;\n]|s/p\b|(?:of\s+)?(?:left|right|humerus|[LR]['’]?t)\b))", re.M)
_BONES = {"PHF": "fracture of proximal humerus", "TPF": "tibial plateau fracture", "SCF": "supracondylar fracture"}
#: TPF 也是化療、SCF 也是鎖骨上窩：同一行要有骨折的線索；PHF、TPF 寫了左右也算
_OF_BONE = re.compile(r"\b(?:ORIF|CRPP|CRIF|fx|fractures?|casts?|splint|Schatzker|Neer|Gartland|humer\w*|tibial?|knee|elbow|shoulder|fell|fall|NWB|K-?wires?|plate)\b|骨折|石膏|跌|摔|撞|車禍", re.I)

#: 眼科：「NS 2+ OU」是核性白內障的程度，「ET 30 PD」是內斜視幾度
_LENS = re.compile(r"\bNS\s?[1-4]\+(?:\s*,?\s*(?:CC|C|PSC?C?)\s?[1-4]\+)*")
_SQUINT = re.compile(r"\b([EX])T(?=\s?\d{1,2}\s?(?:PD|Δ|prism)(?![A-Za-z]))")


def _spine(line: str) -> str:
    line = _LUMBAR.sub("lumbar spinal stenosis", line)
    line = _SPINE.sub(lambda m: _REGIONS[m[1] or m[2]] + ("" if m[1] else " "), _ON.sub(lambda m: f"{m[1]}-{'' if m[2] == m[1][0] else m[2]}{m[3]}", line))
    for said, now in _SAID:
        def named(m: re.Match[str], now: str = now) -> str:
            if m.start() and re.search(r"[A-Za-z一-鿿]\s*$", m.string[:m.start()]) and not _BEFORE.search(m.string[:m.start()]) and not m[0].isupper():
                return m[0]                                     # 「aortic stenosis, L4/5 HIVD」
            level = _AFTER.match(m.string, m.end()) or _BEFORE.search(m.string, max(m.start() - 14, 0), m.start())
            return now.format(_REGIONS[level[1][0]]) if level else m[0]
        line = said.sub(named, line)
    return line


def _broken(m: re.Match[str]) -> str:
    side = m["side"] or (re.match(r"\s*[,，]?\s*(?:of\s+)?(?:left|right|[LR]['’]?t)\b", m.string[m.end():]) or [""])[0]
    line = m.string[m.string.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]
    return (m["side"] or "") + _BONES[m[2]] if _OF_BONE.search(line) or side and m[2] != "SCF" else m[0]


def plain(text: str) -> str:
    """`text` 裡沒有這些寫法時原樣還回去。"""
    if "#" in text or "DC" in text:
        text = _TEETH.sub(lambda m: f"{m[1]} " + f", {m[1]} ".join(_DENTAL[one.strip()] for one in m[2].split("/")), text)
        text = _TEETH_AFTER.sub(lambda m: "dental caries, tooth " + m[1], text)
    text = _SQUINT.sub(lambda m: "esotropia" if m[1] == "E" else "exotropia", _LENS.sub("nuclear sclerotic cataract", text))
    text = _BROKEN.sub(_broken, _WOUND.sub(r"\1/W", text))
    return "\n".join(_spine(line) if re.search(r"claudication|[CTLS]\d|\b[CTL]-?\s?sp", line) else line for line in text.split("\n"))
