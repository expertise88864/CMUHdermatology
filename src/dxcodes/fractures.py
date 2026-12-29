"""骨折、脫位、韌帶與肌腱斷裂、截肢、顱內傷害：從「哪根骨頭、哪一段、哪一側、第幾次來」組出代碼。

`injuries` 的一部分，只是表比較大才另外放。官方的規則：沒寫有沒有移位算移位、沒寫開放性算閉鎖性；第七碼
這一次還在治療是 A，治療完來追蹤是 D，看不出來就兩個都列出來問。病理性、壓力性、人工關節旁的骨折不在這裡。
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from functools import lru_cache
from typing import NamedTuple

from . import same_way


class Story(NamedTuple):
    """整份病歷才看得出來的事。"""
    visit: str = "A"            # 第七碼：A、D；空的是看不出來
    trauma: bool = False        # 寫了怎麼受傷的
    brittle: bool = False       # 有骨質疏鬆
    fainted: str = "A"          # 昏迷多久（顱內傷害的第六碼）；A 是沒有寫
    lefty: bool = False         # 慣用左手
    text: str = ""              # 整份病歷（看中毒是不是故意的）
    emergency: bool = False     # 急診


NOW = Story()


class Broken(NamedTuple):
    start: int
    end: int
    codes: tuple[str, ...]
    sure: bool
    choices: bool


# ── 代碼 ──────────────────────────────────────────────────────────────
# 小寫字母換成數字：n 右1左2沒寫9；z 右1左2沒寫0；d 右1左2沒寫3，沒有移位再加3；l 脫位右4左5沒寫6，半脫位減3；m 右1左2沒寫3；
# q 右6左7沒寫9；g 右7左8沒寫9；f 第幾指；h 昏迷多久；u v w 是顴骨、上頷骨、顴弓。斜線後面是沒有移位時用的。
_BONES = """
clavicle S4200n shaft=S4202d dist=S4203d
scapula S4210n shaft=S4211d acromion=S4212d coracoid=S4213d glenoid=S4214d neck=S4215d
humerus S4230n prox=S4220n shaft=S4230n dist=S4240n neck=S4221d gt=S4225d lt=S4226d head=S4229d supra=S4241d trans=S4247d latcond=S4245d medcond=S4246d latepi=S4243d medepi=S4244d three=S4223n four=S4224n
elbow S4240n
radius S529z prox=S5210n head=S5212d neck=S5213d shaft=S5230n dist=S5250n styloid=S5251d colles=S5253n smith=S5254n barton=S5256n galeazzi=S5237n
ulna S5220n prox=S5200n shaft=S5220n dist=S5260n head=S5260n styloid=S5261d olecranon=S5202d coronoid=S5204d monteggia=S5227n
forearm S529z
wrist S6210n
scaphoid S6200n shaft=S6202d prox=S6203d dist=S6201d
lunate S6212d
triquetrum S6211d
pisiform S6216d
trapezium S6217d
trapezoid S6218d
capitate S6213d
hamate S6214d
mc1 S6220n base=S6223d shaft=S6224d neck=S6225d bennett=S6221m rolando=S6222d
mc S6230f base=S6231f/S6234f shaft=S6232f/S6235f neck=S6233f/S6236f
thumb S6250n prox=S6251d dist=S6252d
finger S6260f prox=S6261f/S6264f mid=S6262f/S6265f dist=S6263f/S6266f
hand S629z
femur S729z neck=S7200n head=S7205n subcapital=S7201n midcervical=S7203d base=S7204d inter=S7214d troch=S7210n gt=S7211d lt=S7212d sub=S722d prox=S7200n shaft=S7230n dist=S7240n supra=S7245d latcond=S7242d medcond=S7243d
patella S8200n
tibia S8220n prox=S8210n plateau=S8214d latcond=S8212d medcond=S8213d spine=S8211d tuberosity=S8215d shaft=S8220n dist=S8230n pilon=S8287d
fibula S8240n prox=S8283n head=S8283n shaft=S8240n dist=S8283n
medmal S825d
latmal S826d
bimal S8284d
trimal S8285d
ankle S8289n
leg S829z
calcaneus S9200n
talus S9210n neck=S9211d chip=S9215d
cuboid S9221d
cunlat S9222d
cunmid S9223d
cunmed S9224d
navicular S9225d
tarsal S9220n
mt S9230n
mt1 S9231d
mt2 S9232d
mt3 S9233d
mt4 S9234d
mt5 S9235d
great S9240d prox=S9241d dist=S9242d
toe S9250d prox=S9251d mid=S9252d dist=S9253d
foot S9290n
ribs S224n
rib S223n
sternum S2220
flail S225
sacrum S3210
coccyx S322
ilium S3230n
acetabulum S3240n
pubis S3250n
ischium S3260n
pelvis S329
vault S020
occiput S02119
cspine S129
dens S1211
temporalbone S0219
skullbase S0210n
nose S022
orbitfloor S023z
orbitmedial S0283n
lefort1 S02411
lefort2 S02412
lefort3 S02413
maisonneuve S8286d
orbit S0285
malar S0240u
maxilla S0240v
zygoma S0240w
tooth S025
mandible S02609 body=S0260z angle=S0265z condyle=S0261z subcondylar=S0262z ramus=S0264z symphysis=S0266
skull S0291
face S0292
"""
_JOINTS = """
shoulder S4300l ant=S4301l post=S4302l inf=S4303l again=M2441n
ac S4310n
sc S4320l
elbow S5310l ant=S5311l post=S5312l again=M2442n
nursemaid S5303m
wrist S6300l again=M2443n
thumb S6310l again=M2444l
finger S6325f again=M2444l
hip S7300l post=S7301l again=M2445n
patella S8300l lat=S8301l again=M220z
knee S8310l ant=S8311l post=S8312l again=M2446n
ankle S930l again=M2447m
toe S9310l again=M2447g
jaw S030z again=M260z
"""
_TEARS = """
acl S8351n
pcl S8352n
mcl S8341n
lcl S8342n
medmeniscus S8324n
medmeniscusbucket S8321n
latmeniscusbucket S8325n
meniscusbucket S8320k
latmeniscus S8328n
meniscus S8320q
achilles S8601n
quadriceps S7611n
hamstring S7631n
bicepslong S4611n
biceps S4621n
cuff S4601n
slap S4343n
tfcc S6359n
atfl S9349n
cfl S9341n
syndesmosis S9343n
thumbucl S6364n
hiplabrum S7319n
calf S8611n
volarplate S6343f
deltoid S9342n
"""
#: 外傷性截肢：全斷、部分斷；沒寫哪一節的手指照索引算掌指關節
_CUT = {"finger": ("S6811f", "S6812f"), "phalanx": ("S6861f", "S6862f"), "thumb": ("S6801n", "S6802n"), "thumbtip": ("S6851n", "S6852n"), "hand": ("S6841n", "S6842n"), "forearm": ("S5811n", "S5812n"),
        "great": ("S9811n", "S9812n"), "toe": ("S9813n", "S9814n"), "foot": ("S9801n", "S9802n"), "below": ("S8811n", "S8812n"), "above": ("S7811n", "S7812n")}
#: 截肢後的狀態、人工關節
_GONE = {"finger": "Z8902n", "phalanx": "Z8902n", "thumb": "Z8901n", "thumbtip": "Z8901n", "hand": "Z8911n", "forearm": "Z8921n", "great": "Z8941n", "toe": "Z8942n", "foot": "Z8943n", "below": "Z8951n", "above": "Z8961n"}
_NEW_JOINT = {"knee": "Z9665", "hip": "Z9664", "shoulder": "Z9661"}
_HEAD_INJURIES = {"concussion": "S060Xh", "edh": "S064Xh", "sdh": "S065Xh", "sah": "S066Xh", "contusion": "S063kh", "ich": "S063jh", "dai": "S062Xh", "tbi": "S069Xh"}


def _table(text: str) -> dict[str, dict[str, str]]:
    rows = (line.split() for line in text.strip().splitlines())
    return {name: {"": usual, **dict(part.split("=") for part in parts)} for name, usual, *parts in rows}


_BONE, _JOINT, _TEAR = _table(_BONES), _table(_JOINTS), {name: row[""] for name, row in _table(_TEARS).items()}
_NTH = {"": "9", "2": "0", "3": "2", "4": "4", "5": "6"}
_FACE = {"u": "AB0", "v": "CD1", "w": "EF2"}


def _fill(stem: str, side: str = "", digit: str = "", shifted: bool = True, partly: bool = False, fainted: str = "A") -> str:
    """把小寫字母換成左右、第幾指；`side` 是 r、l 或空的。"""
    here = {"r": 0, "l": 1}.get(side, 2)
    stem = stem.split("/")[0 if shifted or "/" not in stem else 1]
    finger = _NTH.get(digit, "9") if here == 2 and not digit else "8" if here == 2 else str(int(_NTH[digit]) + here) if digit else "9"
    if partly and stem[:4] == "S632":                      # 半脫位：S63.20-、.21-、.23-、.24-
        stem = f"S632{int(stem[4]) - 5}{stem[5:]}"
    new = {"n": "129"[here], "z": "120"[here], "m": "123"[here], "q": "679"[here], "d": str(here + 1 + 3 * (not shifted)), "l": str(here + 4 - 3 * partly), "f": finger, "h": "9" if stem[:4] == "S060" and fainted in "234" else fainted, "g": "789"[here],
           "k": "123"[here], "j": "456"[here], **{letter: row[here] for letter, row in _FACE.items()}}
    return "".join(new.get(letter, letter) for letter in stem)


def _dotted(stem: str, seventh: str = "") -> str:
    code = f"{stem[:3]}.{stem[3:]}"
    return f"{code.ljust(7, 'X')}{seventh}" if seventh else code


def _seventh(stem: str, visit: str, opened: str, healing: str) -> str:
    """第七碼。前臂、股骨、小腿的開放性骨折分第幾型；`opened`：空的是閉鎖性，1 是第一、二型或沒寫，3 是第三型。"""
    if stem == "S129":                                      # 沒說哪一節的頸椎骨折不分開放、癒合
        return visit
    if stem[:5] in ("S5252", "S5231"):                       # 竹節狀、青枝骨折不分開放
        return healing or visit
    kind = 0 if not opened else 2 if opened == "3" else 1
    if healing:
        if healing == "P" and stem[:2] in ("S0", "S1", "S2", "S3"):       # 軀幹的骨折沒有「癒合不良」
            return ""
        return {"G": "GHJ", "K": "KMN", "P": "PQR"}[healing][kind] if stem[:3] in ("S52", "S72", "S82") else healing
    if stem[:3] in ("S52", "S72", "S82"):
        return ("ABC" if visit == "A" else "DEF")[kind]
    return ("B" if opened else "A") if visit == "A" else "D"


# ── 字 ────────────────────────────────────────────────────────────────
_SIDE = r"(?<![a-z])(?:right|left|bilateral|both|r['’]?t|l['’]?t|bil|bi-?lat|[rl])(?![a-z0-9])\.?(?:\s*(?:side|sided)\b)?|雙側?|兩側?|左側?|右側?"
_DIGITS = {"1": "1|1st|first|第?一", "2": "2|2nd|second|index|食|第?二", "3": "3|3rd|third|middle|long|中|第?三", "4": "4|4th|fourth|ring|無名|第?四", "5": "5|5th|fifth|little|small|pinky|小|尾|第?五"}
_LIST = r"(?:\s*(?:,|/|、|and|&|\+|-|~|to)\s*(?:the\s+)?(?:1st|2nd|3rd|4th|5th|first|second|third|fourth|fifth|index|middle|ring|little|[1-5一二三四五]))*"
_WORD = r"(?:1st|2nd|3rd|4th|5th|first|second|third|fourth|fifth|index|middle|long|ring|little|small|pinky)"
#: 哪根骨頭、哪一段（「骨頭:段」；只有「:段」是接著別的骨頭說的）。長的在前面。
_TOKENS: tuple[tuple[str, str], ...] = (
    ("spine", r"\b[CTL]\s?-?\d{1,2}(?:\s*(?:[-/~,、&+]|and)\s*[CTLS]?\s?-?\d{1,2})*(?!\d|st|nd|rd|th)(?:\s*(?:vertebra[le]?|vertebral body|body|spine))?|第?[一二三四五1-5]腰椎|第?[一二三四五六七八九十1-9]{1,2}胸椎"),
    ("metacarpal", rf"(?:(?P<mcn>{_WORD}{_LIST})\s*)?(?:metacarpals?(?: bones?)?|MC\b)|第?(?P<cmcn>[一二三四五1-5](?:[、,及和]第?[一二三四五1-5])*)掌骨|(?:手?掌骨|手掌骨)"),
    ("metatarsal", rf"(?:(?P<mtn>{_WORD}{_LIST})\s*)?(?:metatarsals?(?: bones?)?|MT\b)|第?(?P<cmtn>[一二三四五1-5](?:[、,及和]第?[一二三四五1-5])*)[蹠跖]骨|[蹠跖]骨"),
    ("great:", r"(?:great|big|1st|first)\s+toes?|hallux|大?[拇姆]趾|大腳趾|第一趾"),
    ("toe:", r"(?:(?:2nd|3rd|4th|5th|second|third|fourth|fifth|little|small|lesser)(?:\s*(?:,|/|and|&)\s*(?:2nd|3rd|4th|5th))*\s+)toes?|[腳足]?小[腳足]?趾|第[二三四五2-5]趾"),
    ("anytoe", r"\btoes?\b|[腳足]趾"),
    ("thumb:", r"\bthumb|(?:大?拇|姆)指"),
    ("nth", rf"(?P<fn>{_WORD}{_LIST})\s*(?:fingers?|digits?)\b|(?:(?<=\bright )|(?<=\bleft )|(?<=\brt )|(?<=\blt )|(?<=\bR )|(?<=\bL ))(?:index|middle|ring|little)(?=\s*(?:$|[,，;；)]|(?:proximal|distal|middle) phal|PP\b|MP\b|DP\b))|(?P<cfn>食|中|無名|小|尾|第[二三四五2-5])指"),
    ("finger:", r"\bfingers?\b|手指"),
    (":prox", r"(?:proximal|\bprox\.?|upper)(?:\s+(?:third|end|pole|1/3))?\b(?:\s+phalan(?:x|ges|geal))?|近端(?:指骨|趾骨)?|近節(?:指骨|趾骨)?|\bP1\b"),
    ("femur:sub", r"sub-?troch(?:anteric)?|轉子下"), ("femur:inter", r"(?:inter|per|trans)-?troch(?:anteric)?|轉子間|粗隆間"),
    ("femur:gt", r"greater trochanter(?:ic)?|大轉子"), ("femur:lt", r"lesser trochanter(?:ic)?|小轉子"), ("femur:troch", r"trochanter(?:ic)?"),
    ("femur:subcapital", r"subcapital"), ("femur:midcervical", r"(?:trans|mid)-?cervical(?= (?:neck|fe|fr|fx))"), ("femur:base", r"basi-?cervical"),
    ("femur:neck", r"\bhips?\b|\bFNF\b(?=)|髖部?|髖關節"),
    (":mid", r"middle phalan(?:x|ges|geal)|\bP2\b|中節(?:指骨|趾骨)?"),
    (":shaft", r"(?:(?:mid|middle|distal|proximal)[\s-]*)?(?:third\s+)?shaft|mid-?shaft|diaphys(?:is|eal)|middle third|骨幹|中段|\bbody\b|\bwaist\b"),
    (":dist", r"(?:distal|\bdist\.?|lower)(?:\s+(?:third|end|1/3))?\b(?:\s+phalan(?:x|ges|geal))?|遠端(?:指骨|趾骨)?|遠節(?:指骨|趾骨)?|末[節端](?:指骨|趾骨)?|\bP3\b|lateral end|acromial end|\btuft\b"),
    ("humerus:neck", r"surgical neck"), (":neck", r"\bnecks?\b|頸(?!椎)部?"), (":base", r"\bbase\b|基部|基底"),
    ("radius:head", r"radial head|橈骨頭"), ("radius:neck", r"radial neck"), ("radius:styloid", r"radial styloid"), ("ulna:styloid", r"ulnar styloid"),
    ("boxer:", r"boxer['’]?s?"), ("radius:colles", r"colles['’]?s?"), ("radius:smith", r"smith['’]?s?"), ("radius:barton", r"barton['’]?s?"), ("radius:galeazzi", r"galeazzi"), ("ulna:monteggia", r"monteggia"),
    ("radius:dist", r"\bDRF?(?= (?:fracture|fx)\b)"),
    (":head", r"\bheads?\b"), (":styloid", r"styloid(?: process)?|莖突"), (":gt", r"greater tuberosity|\bGT\b"), (":lt", r"lesser tuberosity"),
    ("ulna:olecranon", r"olecranon|鷹嘴突?"), ("ulna:coronoid", r"coronoid(?: process)?"),
    (":supra", r"supra-?condylar|髁上"), (":trans", r"trans-?condylar"), (":latcond", r"lateral (?:condyle|condylar|tibial plateau|plateau)"), (":medcond", r"medial (?:condyle|condylar|tibial plateau|plateau)"),
    ("humerus:latepi", r"lateral epicondyl(?:e|ar)"), ("humerus:medepi", r"medial epicondyl(?:e|ar)"), ("humerus:three", r"(?:3|three)-?\s?parts?"), ("humerus:four", r"(?:4|four)-?\s?parts?"),
    ("tibia:plateau", r"(?:tibial )?plateau|脛骨平台|脛骨高原|平台"), ("tibia:spine", r"tibial (?:spine|eminence)"), ("tibia:tuberosity", r"tibial tuber(?:osity|cle)"), ("tibia:pilon", r"\bpilon\b"),
    ("scapula:acromion", r"acromion|acromial process"), ("scapula:coracoid", r"coracoid(?: process)?"), ("scapula:glenoid", r"glenoid"),
    ("mc1:bennett", r"bennett['’]?s?"), ("mc1:rolando", r"rolando['’]?s?"),
    ("clavicle:", r"clavic(?:le|ular)s?|collar ?bone|鎖骨"), ("scapula:", r"scapular?|肩胛骨?"), ("humerus:", r"humer(?:us|al)|肱骨"),
    ("radius:", r"\bradi(?:us|al)\b|橈骨"), ("ulna:", r"\bulnar?\b|尺骨"), ("forearm:", r"both[- ]bones? (?:of )?forearm|forearm both[- ]bones?"),
    ("scaphoid:", r"scaphoid|舟狀骨"), ("lunate:", r"\blunate"), ("triquetrum:", r"triquetr(?:um|al)"), ("pisiform:", r"pisiform"), ("trapezium:", r"trapezium"), ("trapezoid:", r"trapezoid"),
    ("capitate:", r"capitate"), ("hamate:", r"\bhamate"), ("wrist:", r"\bcarpal(?: bones?)?"),
    ("femur:", r"\bfemurs?\b|\bfemoral\b|股骨|大腿骨"), ("patella:", r"patell(?:a|ar|ae)\b|髕骨|膝蓋骨"), ("tibia:", r"\btibial?\b|脛骨"), ("fibula:", r"\bfibular?\b|腓骨"),
    ("medmal:", r"medial malleol(?:us|ar)|內踝"), ("latmal:", r"lateral malleol(?:us|ar)|外踝"), ("bimal:", r"bi-?malleolar|雙踝"), ("trimal:", r"tri-?malleolar|三踝"),
    ("calcaneus:", r"calcane(?:us|al|um)|heel bone|跟骨"), ("talus:", r"\btal(?:us|ar)\b|距骨"), ("cuboid:", r"\bcuboid|骰骨"), ("navicular:", r"navicular"),
    ("cunmed:", r"medial cuneiform"), ("cunmid:", r"intermediate cuneiform"), ("cunlat:", r"lateral cuneiform"), ("tarsal:", r"\btarsal(?: bones?)?"),
    ("ribs:", r"(?:multiple\s+)?\bribs?\s*#?\d+(?:st|nd|rd|th)?(?:\s*(?:[-~,、/&]|to|and)\s*\d+(?:st|nd|rd|th)?)+|(?:multiple\s+)?\bribs\b|(?:\d+(?:st|nd|rd|th)?\s*(?:[-~,、/]|to|and)\s*)+\d+(?:st|nd|rd|th)?\s*ribs?\b|multiple rib|多[根處]肋骨|第?[\d一二三四五六七八九十]+(?:[-~、,到至][\d一二三四五六七八九十]+)+肋骨"), ("rib:", r"(?:\d+(?:st|nd|rd|th)\s*)?\brib\b|第?[\d一二三四五六七八九十]*肋骨"),
    ("dens:", r"odontoid(?: process)?|\bdens\b|齒突"), ("cspinearea:", r"cervical (?:spine|vertebral?)|\bC-?\s?spine\b|頸椎(?!間盤)"),
    ("sternum:", r"\bstern(?:um|al)\b|胸骨"), ("sacrum:", r"\bsacr(?:um|al)\b|薦骨|薦椎"), ("coccyx:", r"coccy(?:x|geal)|尾椎|尾骨"),
    ("acetabulum:", r"acetabul(?:um|ar)|髖臼"), ("ilium:", r"\bili(?:um|ac)(?: bone| wing)?\b|髂骨"), ("pubis:", r"(?:(?:superior|inferior|both)\s+(?:and inferior\s+)?)?pubi(?:s|c)(?: bone| ram(?:us|i))?|恥骨"), ("ischium:", r"ischi(?:um|al)|坐骨"),
    ("pelvis:", r"\bpelvi(?:s|c)\b|骨盆"),
    ("skullbase:", r"(?:skull base|basal skull|base of (?:the )?skull|basilar(?: skull)?)|顱底"), ("vault:", r"(?:frontal|parietal|vertex)(?: (?:skull|bone))|skull vault"), ("occiput:", r"occipital bone|occiput"), ("temporalbone:", r"temporal bone|顳骨"), ("skull:", r"\bskull\b|顱骨|頭骨"),
    ("nose:", r"\bnasal(?: bones?)?|\bnose\b|鼻骨"), ("orbitfloor:", r"orbital floor|blow-?out|眼[眶窩]底"), ("orbitmedial:", r"medial orbital wall|medial wall of (?:the )?orbit|眼[眶窩]內側?壁"), ("lefort1:", r"le\s?fort (?:type )?(?:I|1)\b"), ("lefort2:", r"le\s?fort (?:type )?(?:II|2)\b"), ("lefort3:", r"le\s?fort (?:type )?(?:III|3)\b"), ("temporalbone:", r"frontal sinus"), ("maisonneuve:", r"maisonneuve\W?s?"), ("orbit:", r"\borbit(?:al)?\b|眼眶"), ("malar:", r"\bmalar"), ("zygoma:", r"zygomatico-?maxillary(?: complex)?|zygom(?:atic|a)(?: arch| bone| complex)?|\bZMC\b|顴骨"),
    ("maxilla:", r"maxill(?:ary|a)(?: sinus| bone)?|上頷骨|上顎骨"), ("mandible:body", r"mandib(?:le|ular) body|body of (?:the )?mandible"), ("mandible:angle", r"(?:mandib(?:le|ular) angle|angle of (?:the )?mandible)"), ("mandible:condyle", r"(?:mandib(?:le|ular) )?condyl(?:e|ar)(?= (?:of mandible|process))|mandibular condyle"),
    ("mandible:subcondylar", r"(?:mandib(?:le|ular) )?subcondyl(?:e|ar)(?: process| region)?"), ("mandible:symphysis", r"(?:mandibular )?(?:para)?symphys(?:is|eal)"), ("mandible:", r"mandib(?:le|ular)|下頷骨|下顎骨"), ("face:", r"facial bones?|顏面骨"), ("tooth:", r"\bt(?:oo|ee)th\b|crown|牙齒?"),
    ("elbow:", r"\belbow|手?肘"), ("wristarea:", r"\bwrist|手?腕"), ("anklearea:", r"\bankles?|[腳足]?踝"), ("footarea:", r"\bfoot\b|\bfeet\b|[腳足]部?(?!趾)"), ("handarea:", r"\bhands?\b|手部?(?![腕肘指臂])"),
    ("kneearea:", r"\bknees?\b|膝"), ("legarea:", r"\b(?:lower )?leg\b|小腿"), ("armarea:", r"\b(?:upper )?arm\b|上臂"), ("forearmarea:", r"\bforearm\b|前臂"), ("shoulderarea:", r"\bshoulder\b|肩膀?"),
)
_AREAS = {"cspinearea": "cspine", "wristarea": "wrist", "anklearea": "ankle", "footarea": "foot", "handarea": "hand", "kneearea": "", "legarea": "leg", "armarea": "humerus", "forearmarea": "forearm", "shoulderarea": "", "elbow": "elbow"}
#: 說骨折是哪一種、不影響是哪根骨頭的字
_KIND_WORDS = (r"open|closed|compound|(?:non|un|mini(?:mally)?)-?\s?displaced|displaced|displacement|comminuted|spiral|oblique|transverse|segmental|impacted|avulsion|hairline|linear|simple|complex|complete|incomplete|burst|unstable|stable|compression|wedge|intra-?articular|extra-?articular"
               r"|depressed|greenstick|torus|buckle|chip|traumatic|osteoporotic|fragility|acute|recent|fresh|multiple|single|gustilo|anderson|garden|weber|schatzker|neer|type|grade|gr|I{1,3}[ABCabc]?|IV|V|VI|[ABC](?=\s|$|,)|with|of|the|and|at|to|in|on|a|an|his|her|due|TA|non-?union|mal-?union|delayed|union"
               r"|no|not|bones?|process|site|part|tip|both|\d(?=\s*[,.)]|\s*$)|and|開放性?|閉鎖性?|閉合性?|粉碎性?|移位性?|無移位|壓迫性?|爆裂性?|線性|外傷性?|性|骨|的|及|和|與|處|多處|併|合併")
_GAP = re.compile(rf"(?:\s|[,，、;/&+()（）:：.\-'’]|(?<![A-Za-z])(?:{_KIND_WORDS})(?![A-Za-z]))*", re.I)
_TOKEN = re.compile("|".join([f"(?P<side>{_SIDE})", *(f"(?P<t{n}>{said})" for n, (_name, said) in enumerate(_TOKENS))]), re.I)
_BREAK = re.compile(r"fracture[sd]?|\bf(?:ra?)?x\.?s?\b|骨折|\bfr\.(?=\s|$)", re.I)
_NOT_THIS = re.compile(r"\b(?:stress|fatigue|patholog\w*|insufficiency|birth|prevent\w*|risk of|avoid\w*)\b[^,;，；]{0,30}$|(?:壓力性|疲勞性|病理性|預防|避免|害怕|怕)[^,;，；]{0,6}$", re.I)
_NOT_A_BREAK = re.compile(r"\s*(?:risk|prevention|liaison|clinic|probability|風險|預防|門診)|\s*blisters?", re.I)
_OPEN = re.compile(r"\bopen\b(?!\s*(?:reduction|repair|wound))|\bcompound\b|gustilo|開放性?", re.I)
_THIRD = re.compile(r"(?:gustilo|open|type|grade|gr\.?)[^,;]{0,22}\b(?:III|3)\s?[ABC]?\b|第三型", re.I)
_STILL = re.compile(r"(?:non|un|mini(?:mally)?)-?\s?displaced|no (?:significant )?displacement|hairline|without displacement|無(?:明顯)?移位|未移位|沒有移位", re.I)
_HEALING = ((re.compile(r"non-?\s?union|不癒合|未癒合", re.I), "K"), (re.compile(r"mal-?\s?union|癒合不良|畸形癒合", re.I), "P"), (re.compile(r"delayed[- ]union|延遲癒合", re.I), "G"))
_HEALED = re.compile(r"\bold\b(?!\s*(?:man|woman|age|lady|male|female))|\bhealed\b|(?<!non)(?<!non-)(?<!mal)(?<!mal-)\b(?:united|solid union|bony union)\b|\d+\s*\+?\s*(?:years?|yrs?|y)\s+ago|\d+\s*年前|陳舊性?|舊的?|已癒合|\bh(?:x|istory) of\b", re.I)
_CHINESE_NUMBER = {word: str(n) for n, word in enumerate("一二三四五六七八九", 1)} | {"十": "10", "十一": "11", "十二": "12"}


class _Token(NamedTuple):
    start: int
    end: int
    name: str
    text: str


def _tokens(clause: str) -> list[_Token]:
    found = []
    for m in _TOKEN.finditer(clause):
        name = "side" if m["side"] else next(_TOKENS[n][0] for n in range(len(_TOKENS)) if m[f"t{n}"])
        found.append(_Token(m.start(), m.end(), name, m[0]))
    return found


def _chain(clause: str, tokens: list[_Token], start: int, end: int, back: bool) -> list[_Token]:
    """緊接著的字；中間只能隔著「displaced」「of the」這類字。"""
    chain: list[_Token] = []
    at = start if back else end
    for one in (reversed(tokens) if back else tokens):
        if back and one.end > at or not back and one.start < at:
            continue
        a, b = (one.end, at) if back else (at, one.start)
        if not (gap := _GAP.match(clause, a, b)) or gap.end() != b:
            break
        chain.append(one)
        at = one.start if back else one.end
    return chain[::-1] if back else chain


def _side(text: str) -> str:
    text = text.lower().strip()
    return "b" if re.match(r"b|雙|兩", text) else "r" if text[0] in "r右" else "l"


def _numbers(text: str) -> list[str]:
    """「2nd, 3rd」「2-4th」→ 2 3、2 3 4。"""
    text = text.lower()
    found = [(m.start(), n) for n, said in _DIGITS.items() for m in re.finditer(rf"(?<![a-z0-9])(?:{said})(?![a-z0-9])", text)]
    numbers = [n for _at, n in sorted(set(found))]
    if len(numbers) == 2 and re.search(r"\d\w*\s*(?:-|~|to)\s*\d", text):
        numbers = [str(n) for n in range(int(numbers[0]), int(numbers[1]) + 1)]
    return list(dict.fromkeys(numbers))


class _Place(NamedTuple):
    bone: str
    part: str
    side: str
    digit: str


_HIP = frozenset(("hip", "髖", "髖部", "髖骨", "髖關節"))


def _places(tokens: list[_Token]) -> list[_Place]:
    """一串字 → 每一處骨頭。「distal radius and ulna」兩根都是遠端；「left ankle, bimalleolar」只算後面那個。"""
    if any(one.name.startswith("femur:") and one.text.lower() not in _HIP for one in tokens):       # 「Rt hip intertrochanteric fx」：髖部骨折說的就是那一段，不是另一處
        tokens = [one for one in tokens if one.text.lower() not in _HIP]
    found: list[_Place] = []
    side = waiting = ""
    for one in tokens:
        if one.name == "side":
            side = _side(one.text)
            found = [each if each.side else each._replace(side=side) for each in found]
            continue
        bone, _colon, part = one.name.partition(":")
        if not bone:                                        # 只說哪一段
            if found and found[-1].part in ("dist", "prox") and part not in ("dist", "prox", "shaft"):         # 「distal femur supracondylar」：說得更細的那個
                found[-1] = found[-1]._replace(part=part)
            elif found and not any(each.bone for each in found if not each.part):
                waiting = part
            elif found and all(not each.part for each in found) and one is tokens[-1] or found and not any(":" not in t.name or t.name[0] != ":" for t in tokens[tokens.index(one) + 1:] if t.name != "side"):
                found = [each if each.part else each._replace(part=part) for each in found]
            else:
                waiting = part
            continue
        digits = [""]
        if bone == "spine":
            found += [_Place(level[0], level[1:], side, "") for level in _levels(one.text)]
            continue
        if bone in ("metacarpal", "metatarsal", "nth"):
            digits = _numbers(re.sub(r"metacarpals?|metatarsals?|bones?|fingers?|digits?|\bM[CT]\b|[掌蹠跖]骨|指", " ", one.text, flags=re.I)) or [""]
        short = {"metacarpal": "mc", "metatarsal": "mt", "nth": "finger", "anytoe": "toe"}.get(bone, bone)
        named = part or waiting
        if bone == "boxer":                                 # 拳擊手骨折：第五掌骨頸
            short, named, digits = "mc", "neck", ["5"]
        for digit in digits:
            if short == "mt" and digit:
                found.append(_Place(f"mt{digit}", "", side, ""))
            elif short in ("mc", "finger") and digit == "1":
                found.append(_Place("mc1" if short == "mc" else "thumb", named, side, ""))
            else:
                found.append(_Place(short, named, side, digit))
    if any(each.bone == "finger" and each.digit for each in found):       # 「finger fx, right index」：前面沒寫哪一指的就是後面那一指
        part = next((each.part for each in found if each.bone == "finger" and each.part), "")
        found = [each._replace(part=each.part or part) if each.bone == "finger" else each for each in found if each.bone != "finger" or each.digit]
    named_bones = [each for each in found if each.bone not in _AREAS]
    kept: list[_Place] = []
    for each in named_bones or found:                       # 「ulna, olecranon」「femoral, intertrochanteric」：同一根骨頭
        same = next((n for n, other in enumerate(kept) if other.bone == each.bone and other.digit == each.digit and (not other.part or not each.part) and (not other.side or not each.side or other.side == each.side)), None)
        if same is None:
            kept.append(each)
        else:
            kept[same] = kept[same]._replace(part=kept[same].part or each.part, side=kept[same].side or each.side)
    return kept


def _levels(text: str) -> list[str]:
    """「T12, L1」→ T12 L1；「C5-6」→ C5 C6。"""
    if chinese := re.match(r"第?([一二三四五六七八九十]+|\d+)([腰胸])椎", text):
        return [("L" if chinese[2] == "腰" else "T") + _CHINESE_NUMBER.get(chinese[1], chinese[1])]
    found: list[str] = []
    letter = ""
    for m in re.finditer(r"([CTLS])?\s?-?(\d{1,2})", text, re.I):
        letter = (m[1] or letter).upper()
        if letter:
            found.append(f"{letter}{int(m[2])}")
    return [level for level in found if int(level[1:]) <= {"C": 7, "T": 12, "L": 5}.get(level[0], 0)]


def _vertebra(level: str, clause: str, shifted: bool) -> str:
    """哪一節、哪一種：楔形壓迫 0、爆裂 1（不穩定 2）、沒說明 9；頸椎只分有沒有移位。"""
    n = int(level[1:])
    if level[0] == "C":
        return f"S12{n - 1}0{int(not shifted)}"
    kind = "2" if re.search(r"unstable burst|不穩定.{0,3}爆裂", clause, re.I) else "1" if re.search("burst|爆裂", clause, re.I) else "0" if re.search("compression|wedge|壓迫|壓縮", clause, re.I) else "9"
    row = n if level[0] == "L" or n < 5 else (n + 5) // 2
    return f"{'S32' if level[0] == 'L' else 'S22'}0{row}{kind}"


_SHAFTS = re.compile(r"(S(?:822|824|723|423|523|522))0([129])")
_LINES = (("6", r"segmental|節段"), ("5", r"comminuted|粉碎"), ("4", r"spiral|螺旋"), ("3", r"oblique|斜"), ("2", r"transverse|橫斷?"))


def _shape(stem: str, said: str, shifted: bool) -> str:
    """骨幹斷成什麼樣子（橫、斜、螺旋、粉碎、節段）、肱骨外科頸裂成幾塊：寫了就用有寫明的代碼，沒寫移位照索引當作有。"""
    if stem[:5] == "S5250" and re.search(r"torus|buckle", said, re.I) or stem[:5] == "S5230" and re.search(r"green-?stick", said, re.I):       # 小孩的竹節狀、青枝骨折
        return f"S5252{stem[5]}" if stem[3] == "5" else f"S5231{stem[5]}"
    if stem[:5] == "S5250" and (joint := re.search(r"\b(intra|extra)-?\s?articular", said, re.I)):
        return f"S525{'7' if joint[1].lower() == 'intra' else '5'}{stem[5]}"
    if re.fullmatch(r"S529[0129]", stem) and re.search(r"green-?stick|青枝", said, re.I) and re.search(r"radi|橈", said, re.I):
        return f"S5231{ {"1": "1", "2": "2"}.get(stem[-1], "9")}"
    if (m := _SHAFTS.fullmatch(stem)) and (line := next((digit for digit, words in _LINES if re.search(words, said, re.I)), "")):
        return f"{m[1]}{line}{'129'.index(m[2]) + 1 + 3 * (not shifted)}"
    if re.fullmatch(r"S42(?:20[129]|21[1-6])", stem):
        side = "129".index(stem[-1]) + 1 if stem[3:5] == "20" else (int(stem[-1]) - 1) % 3 + 1
        if re.search(r"(?:2|two)-?\s?parts?", said, re.I):
            return f"S4222{side + 3 * (not shifted)}"
    return stem


def _ends(clause: str, codes: list[str], again: list[str], story: Story, start: int, end: int, sure: bool = True, old: bool = False) -> Broken:
    """看不出是第幾次來的，兩種都列出來問；老早就好了的只列出來。"""
    if old:
        return Broken(start, end, tuple(dict.fromkeys(("Z87.81" if codes and codes[0][:3] in _FRACTURED else "Z87.828", *again))), False, True)
    if story.visit:
        return Broken(start, end, tuple(dict.fromkeys(codes if story.visit == "A" else again)), sure, False)
    return Broken(start, end, tuple(dict.fromkeys(code for pair in zip(codes, again, strict=True) for code in pair)), False, True)


_FRACTURED = frozenset("S02 S12 S22 S32 S42 S52 S62 S72 S82 S92".split())


def _broken(clause: str, tokens: list[_Token], story: Story) -> Iterator[Broken]:
    heads = list(_BREAK.finditer(clause))
    for n, m in enumerate(heads):
        if tired := re.search(r"\b(?:stress|fatigue)\s*$|(?:壓力|疲勞)性$", clause[:m.start()], re.I):
            yield from _tired(clause, story, tired.start(), m.end())
            continue
        if _NOT_THIS.search(clause[:m.start()]) or _NOT_A_BREAK.match(clause, m.end()):
            continue
        low, high = heads[n - 1].end() if n else 0, heads[n + 1].start() if n + 1 < len(heads) else len(clause)
        mine = [one for one in tokens if low <= one.start and one.end <= high and not (one.start < m.end() and m.start() < one.end)]
        left, right = _chain(clause, mine, m.start(), m.end(), True), _chain(clause, mine, m.start(), m.end(), False)
        if re.search(r"peri-?prosthetic|人工關節(?:周圍|旁)", clause[low:m.end()], re.I):
            yield from _by_the_joint(clause, story, m)
            continue
        there = _places(left)
        if there and any(each.bone not in _AREAS for each in there):        # 後面只補「哪一側、哪一節」
            right = [one for one in right if one.name == "side" or one.name[0] == ":" and any(not each.part for each in there) or one.name.partition(":")[0] in {"nth" if each.bone == "finger" and not each.digit else each.bone for each in there}]
        elif n + 1 < len(heads) and there:
            right = []
        places = _places([*left, *right])
        pressed = re.search(r"compression|wedge|壓迫|壓縮", clause[low:high], re.I)
        spinal = bool(pressed) and (not places or places[0].bone in "TL")
        if pressed and spinal and (story.brittle or not places or not story.trauma and not re.search(r"(?<!non-)(?<!non)(?<!a)traumatic", clause, re.I)):
            yield _collapsed(clause, story, places, min([m.start(), pressed.start(), *(one.start for one in left)]), max([m.end(), *(one.end for one in right)]))
            continue
        if not places:
            continue
        if places[0].bone == "skull" and (where := next((name for name, said in (("vault", "parietal|frontal|vertex|[頂額]骨"), ("occiput", "occipit|枕骨"), ("temporalbone", "temporal|顳骨")) if re.search(said, clause, re.I)), "")):
            places[0] = places[0]._replace(bone=where)
        if not any(each.side for each in places) and places[0].bone not in "CTL" and (side := _side_of_the_break(clause, story, places[0].bone)):       # 「s/p R't bipolar for femoral neck fracture」
            places = [each._replace(side=side) for each in places]
        start = min([m.start(), *(one.start for one in left)])
        end = max([m.end(), *(one.end for one in right)])
        said = clause[max(low, start - 40 if not n else low):high]
        if not spinal and (stems := _weak_bones(clause[low:high], story, places)):
            how = [next((letter for pattern, letter in _HEALING if pattern.search(clause)), ""), "A", "D"]
            yield _ends(clause, [_dotted(stem, how[0] or how[1]) for stem in stems], [_dotted(stem, how[0] or how[2]) for stem in stems], story._replace(visit="A") if how[0] else story, start, end, True, bool(_HEALED.search(clause)) and not how[0])
            continue
        shifted = not _STILL.search(said)
        opened = "" if not _OPEN.search(said) else "3" if _THIRD.search(said) else "1"
        healing = next((letter for pattern, letter in _HEALING if pattern.search(clause)), "")
        codes, again = [], []
        for each in places:
            for side in ("r", "l") if each.side == "b" and each.bone not in ("ribs",) else (each.side,):
                if each.bone in ("C", "T", "L"):
                    stem = _vertebra(each.bone + each.part, said, shifted)
                elif each.bone == "dens":                    # 第二頸椎齒突：第二型移位分前後，沒寫照索引算往前
                    third = re.search(r"type (?:III|3|I(?!I)|1)\b", said, re.I)
                    stem = ("S1212" if third else "S1211") + (("0" if shifted else "1") if third else "2" if not shifted else "1" if re.search("posterior", said, re.I) else "0")
                elif each.bone == "ribs" and side == "b":
                    stem = "S2243"
                else:
                    row = _BONE.get(_AREAS.get(each.bone, each.bone), {})
                    if not row:
                        continue
                    if each.bone == "humerus" and re.search(r"[34]-?\s?part|three|four", said, re.I):
                        each = each._replace(part="four" if re.search(r"4-?\s?part|four", said, re.I) else "three")
                    if each.bone == "talus" and re.search(r"avulsion|chip|撕脫", said, re.I):
                        each = each._replace(part="chip")
                    stem = _shape(_fill(row.get(each.part, row[""]), "" if side == "b" else side, each.digit, shifted), clause if len(places) == 1 else said, shifted)
                for visit, into in (("A", codes), ("D", again)):
                    if letter := _seventh(stem, visit, opened, healing):
                        into.append(_dotted(stem, letter))
        if codes and len(codes) == len(again):
            yield _ends(clause, codes, again, story._replace(visit="A") if healing else story, start, end, not re.search(r"dislocation|脫臼", clause[m.end():m.end() + 14], re.I), bool(_HEALED.search(clause)) and not healing)


#: 壓力性骨折（M84.3-）只分到哪一段肢體
_TIRED = {"clavicle": "M8431", "scapula": "M8431", "humerus": "M8432", "radius": "M8433a", "ulna": "M8433b", "mc": "M8434", "mc1": "M8434", "scaphoid": "M8434", "femur": "M8435", "tibia": "M8436a", "fibula": "M8436b", "calcaneus": "M8437b", "talus": "M8437b", "navicular": "M8437b",
          "foot": "M8437b", "mt": "M8437b", **{f"mt{n}": "M8437b" for n in range(1, 6)}, "ankle": "M8437a", "toe": "M8437c", "great": "M8437c"}


def _tired_code(stem: str, side: str) -> str:
    here = {"r": 0, "l": 1}.get(side, 2)
    row = {"M8434": "123", "M8433a": "129", "M8433b": "349", "M8436a": "129", "M8436b": "349", "M8437a": "123", "M8437b": "456", "M8437c": "789", "M8435": "123"}.get(stem, "129")
    return stem[:5] + row[here]


#: 骨質疏鬆的骨折（M80.0-）也只分到哪一段
_WEAK = {**dict.fromkeys(("clavicle", "scapula"), "M8001n"), "humerus": "M8002n", **dict.fromkeys(("radius", "ulna", "forearm", "wrist"), "M8003n"), **dict.fromkeys(("femur",), "M8005n"),
         **dict.fromkeys(("tibia", "fibula", "leg"), "M8006n"), **dict.fromkeys(("ankle", "calcaneus", "foot"), "M8007n")}
_HARD = re.compile(r"\bTA\b|\bcar\b|traffic|scooter|motor|\bMVA\b|ladder|height|stairs|車禍|高處|樓梯|墜|機車", re.I)


def _weak_bones(said: str, story: Story, places: list[_Place]) -> list[str]:
    """骨質疏鬆的人平地跌倒就骨折（官方編碼指引 I.C.13.d.2）：M80.0-，不用外傷的代碼。"""
    if not (re.search(r"osteoporotic|fragility|脆弱性|骨質?疏?鬆性", said, re.I) or story.brittle and not _HARD.search(story.text)):
        return []
    stems = [_WEAK.get(_AREAS.get(each.bone, each.bone), "") for each in places]
    return [_fill(stem, side) for stem, each in zip(stems, places, strict=True) for side in (("r", "l") if each.side == "b" else (each.side,))] if all(stems) else []


#: 人工關節鬆脫、磨損、感染：右髖、左髖、右膝、左膝
_FAILED = (("T8403", "019", r"loosen(?:ing)?|鬆脫"), ("T8406", "019", r"(?:polyethylene |PE |liner |insert )?wear\b|磨損"), ("T845", "", r"\bPJI\b|peri-?prosthetic (?:joint )?infection|infect(?:ion|ed)|感染"))


def _failed_joint(clause: str, story: Story) -> Iterator[Broken]:
    if not (_NEW_ONE.search(clause) or re.search(r"\bPJI\b|prosthe|人工", clause, re.I)):
        return
    for stem, _digits, said in _FAILED:
        if not (m := re.search(said, clause, re.I)) or re.search(r"\b(?:no|without|r/o)\b[^,;]*$|superficial|wound", clause[:m.end()], re.I):
            continue
        joint = next((name for text in (clause, story.text) for name, pattern in _JOINT_OF if re.search(pattern, text, re.I)), "")
        side = next((sides[0] for text in (clause, story.text) if len(sides := _sides_in(text)) == 1 and sides[0] in ("r", "l")), "")
        place = {("hip", "r"): 0, ("hip", "l"): 1, ("knee", "r"): 2, ("knee", "l"): 3}.get((joint, side))
        full = f"{stem}{place + (stem == 'T845') if place is not None else 0 if stem == 'T845' else 9}"
        new = _NEW_ONE.search(clause)
        yield _ends(clause, *_seven(full), story._replace(visit="A") if story.visit != "D" or re.search(r"revis|debrid|admit|arrange|antibiotic|再置換|清創", story.text, re.I) else story,
                    min(m.start(), new.start() if new else m.start()), max(m.end(), new.end() if new else m.end()))
        return


_TAKE_OUT = re.compile(r"(?:for |arrange |plan(?:ned)? (?:for )?|admit for |request )?(?:remov(?:al|e)(?: of)?(?: the)? (?:implants?|plates?|screws?|hardware|internal fixat\w+|nail)|\bROI\b|implant removal|拔(?:除)?(?:鋼釘|鋼板|骨釘|骨板|內固定|釘))", re.I)


def _take_out(clause: str, story: Story) -> Iterator[Broken]:
    """骨折好了，來拔內固定（Z47.2）；因為痛、感染、鬆脫才拔的用併發症的代碼。"""
    if (m := _TAKE_OUT.search(clause)) and not re.search(r"\bs/p\s*$|\bafter\s*$|refuse|\bno\b", clause[:m.start()], re.I) and not re.search(r"infect|loosen|irritat|painful|broken|感染|鬆脫|\bpain\b.{0,12}(?:implant|hardware)", story.text, re.I) and (
            re.search(r"union|united|healed|癒合", story.text, re.I) or not clause[:m.start()].strip(" \t#-0123456789.)") and re.match(r"\s*(?:$|[,，(（]|of\b|from\b|(?:left|right|L|R|lt|rt)\b)", clause[m.end():], re.I)):
        yield Broken(m.start(), m.end(), ("Z47.2",), True, False)


def _tired(clause: str, story: Story, start: int, end: int) -> Iterator[Broken]:
    tokens = _tokens(clause)
    places = _places([*_chain(clause, tokens, start, end, True), *_chain(clause, tokens, start, end, False)])
    if places and (stem := _TIRED.get(_AREAS.get(places[0].bone, places[0].bone))):
        yield _ends(clause, [_dotted(_tired_code(stem, places[0].side), "A")], [_dotted(_tired_code(stem, places[0].side), "D")], story, start, end)


def _by_the_joint(clause: str, story: Story, m: re.Match[str]) -> Iterator[Broken]:
    """人工關節旁的骨折：看是哪一個人工關節（M97.0- 髖、M97.1- 膝、M97.3- 肩）。"""
    joints = [name for name, said in _JOINT_OF if any(re.search(said, one[0], re.I) for one in _NEW_ONE.finditer(f"{clause}\n{story.text}"))] or [name for name, said in _JOINT_OF if re.search(said, clause, re.I) and "femur" not in said]
    sides = _sides_in(clause)
    if len(joints) == 1 and len(sides) == 1:
        stem = {"hip": "M970", "knee": "M971", "shoulder": "M973"}[joints[0]] + ({"r": "1", "l": "2"}.get(sides[0], "") or "")
        if len(stem) == 5:
            yield _ends(clause, [_dotted(stem, "A")], [_dotted(stem, "D")], story, clause.lower().find("peri") if "peri" in clause.lower() else m.start(), m.end())
            return
    yield Broken(m.start(), m.end(), (), False, False)


def _side_of_the_break(clause: str, story: Story, bone: str) -> str:
    """骨折那幾個字旁邊沒寫左右：整句只寫了一側，或病史寫的同一處骨折只有一側，就是那一側。"""
    here = _sides_in(clause)
    if len(here) == 1 and here[0] in ("r", "l"):
        return here[0]
    where = {"femur": r"hip|femoral|femur|髖|股骨", "tibia": r"tibia|leg|小腿|脛", "radius": r"radi|wrist|手腕|橈", "humerus": r"humer|shoulder|elbow|肩|肱"}.get(bone, bone)
    sides = {side for line in re.split(r"[;；。\n,，]", story.text) if (_BREAK.search(line) or re.search("pain|痛|deform|腫", line, re.I)) and re.search(where, line, re.I) for side in _sides_in(line) if side}
    return sides.pop() if len(sides) == 1 and not here[0] and sides <= {"r", "l"} else ""


def _collapsed(clause: str, story: Story, places: list[_Place], start: int, end: int) -> Broken:
    """脊椎壓迫性骨折：有骨質疏鬆是 M80.08-；也沒寫受傷的，外傷性、自己塌陷的都列出來問。"""
    if story.brittle:
        return _ends(clause, ["M80.08XA"], ["M80.08XD"], story, start, end)
    places = [each for each in places if each.bone in ("T", "L") and each.part.isdigit()]                    # 「L-spine T -2.9, hip -2.6」：髖部不是一節脊椎
    fallen = [f"M48.5{'4' if each.bone == 'T' else '6'}XA" for each in places] or ["M48.50XA"]
    stems = [_vertebra(each.bone + each.part, "wedge", True) for each in places]
    return Broken(start, end, tuple(dict.fromkeys((*fallen, *(_dotted(stem, story.visit or "A") for stem in stems)))), False, True)


_OUT = re.compile(r"dislocation|dislocated|sub-?luxation|脫臼|脫位|半脫位|nursemaid'?s? elbow|pulled elbow|(?:(?<=AC joint )|(?<=AC )|(?<=clavicular )|(?<=clavicular joint ))separation", re.I)
_OUT_AT = (("ac", r"\bAC(?: joint)?\b|acromio-?clavicular|肩鎖"), ("sc", r"sterno-?clavicular"), ("jaw", r"\bTMJ|\bjaw|mandib|下巴|下頷|顳顎"), ("patella", r"patell(?:a|ar)\b|髕骨"), ("shoulder", r"shoulder|gleno-?humeral|肩"),
           ("elbow", r"elbow|手?肘"), ("thumb", r"thumb|拇指"), ("finger", r"finger|\b[PD]IP|手指|食指|中指|無名指|小指"), ("wrist", r"\bwrist|手?腕"), ("hip", r"\bhips?\b|髖"), ("knee", r"\bknee|膝"), ("ankle", r"\bankle|踝"),
           ("toe", r"\btoes?\b|趾"))
_FALSE_JOINT = re.compile(r"prosthe|\bTHA\b|\bTKA\b|\bTHR\b|bipolar|hemi-?arthroplasty|arthroplasty|人工", re.I)
_AGAIN = re.compile(r"recurrent|habitual|chronic|repeated|習慣性|復發性|反覆", re.I)
_WAYS = (("ant", r"\banterior|前"), ("post", r"\bposterior|後"), ("inf", r"\binferior"), ("lat", r"\blateral"))


def _around(clause: str, m: re.Match[str]) -> tuple[int, int]:
    """這個傷自己的那一段：到逗號、「and」為止。"""
    stops = [0, *(cut.end() for cut in re.finditer(r"[;；。]|\bwith\b|\bs/p\b|,(?!\s*(?:right|left|r['’]?t|l['’]?t|bil))", clause[:m.start()], re.I))]
    after = re.search(r"[;；。]|\bwith\b|\bs/p\b|,(?!\s*(?:right|left|r['’]?t|l['’]?t|bil|anterior|posterior|complete|partial|medial|lateral|traumatic))", clause[m.end():], re.I)
    return stops[-1], m.end() + after.start() if after else len(clause)


def _sides_in(text: str) -> tuple[str, ...]:
    said = dict.fromkeys(_side(m[0]) for m in re.finditer(_SIDE, text, re.I))
    return ("r", "l") if "b" in said or len(said) > 1 else tuple(said) or ("",)


def _digit_in(text: str) -> str:
    m = re.search(rf"({_WORD})(?=\s+(?:finger|digit))|(食|中|無名|小|尾|第[二三四五2-5])指|(?<=[,，] )(?:(?:right|left|R|L|rt|lt)\.? )?(index|middle|ring|little)(?=\s*(?:$|[,，;；)]))", text, re.I)
    return (_numbers(m[1] or m[2] or m[3]) or [""])[0] if m else ""


def _seven(stem: str) -> tuple[list[str], list[str]]:
    return ([_dotted(stem, "A")], [_dotted(stem, "D")]) if stem[0] in "ST" else ([_dotted(stem)], [_dotted(stem)])


def _dislocated(clause: str, story: Story) -> Iterator[Broken]:
    for m in _OUT.finditer(clause):
        low, high = _around(clause, m)
        said = clause[low:high]
        joint = "nursemaid" if re.match("nursemaid|pulled", m[0], re.I) else next((name for name, pattern in _OUT_AT if re.search(pattern, said, re.I)), "")
        if not joint or _BREAK.search(said) or re.search(r"congenital|developmental|vertebr|spine|lens|先天|頸椎|腰椎", said, re.I):
            continue
        codes, again = [], []
        for side in _sides_in(said):
            if _FALSE_JOINT.search(clause) and joint in ("hip", "knee"):
                stem = {("hip", "r"): "T84020", ("hip", "l"): "T84021", ("knee", "r"): "T84022", ("knee", "l"): "T84023"}.get((joint, side), "T84029")
            else:
                way = "again" if _AGAIN.search(said) else next((name for name, pattern in _WAYS if name in _JOINT[joint] and re.search(pattern, said, re.I)), "")
                if joint == "jaw" and _sides_in(said) == ("r", "l"):
                    stem = "S0303"
                else:
                    row = _JOINT[joint] if joint != "finger" or way else {"": next((new for new, part in (("S6328f", r"\bPIP|近端指間"), ("S6329f", r"\bDIP|遠端指間"), ("S6326f", r"\bMCP|掌指")) if re.search(part, clause, re.I)), "S6325f")}
                    stem = _fill(row.get(way, row[""]), side, _digit_in(said) or (_digit_in(clause) if joint == "finger" else ""), True, bool(re.search("sub-?lux|半脫", m[0], re.I)))
            first, later = _seven(stem)
            codes += first
            again += later
        if codes[0][:3] == "M26":                           # 顳顎關節的習慣性脫臼沒有自己的代碼
            continue
        yield _ends(clause, codes, again, story if codes[0][0] != "M" else NOW, low + len(said) - len(said.lstrip()), m.end(), True, bool(_HEALED.search(clause)) and codes[0][0] != "M")


_TORN = re.compile(r"\btears?\b|\btorn\b|\brupture[sd]?\b|\binjur(?:y|ies)\b|\bsprains?\b|\blesion\b|斷裂|撕裂|破裂|損傷|拉傷|扭傷|\blacerations?\b|\bcut\b|割斷|\bavulsion\b|(?<!eye )(?<!eye)\bstrains?\b|(?<=nerve )(?=s/p)|(?<=FDP )(?=s/p)|(?<=FDS )(?=s/p)|(?<=tendon )(?=s/p)", re.I)
_NERVES = {"mediannerve": "S641z", "ulnarnerve": "S640z"}
_TORN_AT = (("acl", r"\bACL\b|anterior cruciate(?: ligament)?|前十字韌帶"), ("pcl", r"\bPCL\b|posterior cruciate(?: ligament)?|後十字韌帶"), ("mcl", r"\bMCL\b|medial collateral(?: ligament)?|內側副韌帶"), ("lcl", r"\bLCL\b|lateral collateral(?: ligament)?|外側副韌帶"),
            ("medmeniscus", r"medial menisc(?:us|al)|\bMM\b(?= tear)|內側半月板"), ("latmeniscus", r"lateral menisc(?:us|al)|\bLM\b(?= tear)|外側半月板"), ("meniscus", r"menisc(?:us|al|i)|半月板"),
            ("achilles", r"achilles(?: tendon)?|阿基里斯|跟腱"), ("quadriceps", r"quadriceps(?: tendon)?|patellar (?:tendon|ligament)|股四頭肌|髕(?:骨)?(?:肌)?腱"), ("hamstring", r"hamstrings?|腿後肌"), ("bicepslong", r"(?:long head (?:of )?(?:the )?biceps|LHBT?)(?: tendon)?"), ("biceps", r"(?:distal )?biceps(?: tendon)?|二頭肌"),
            ("slap", r"\bSLAP\b"), ("tfcc", r"\bTFCC\b|triangular fibrocartilage(?: complex)?|三角纖維軟骨"), ("syndesmosis", r"syndesmo(?:sis|tic)(?: ligament)?|(?:ankle )?tibiofibular ligament"), ("thumbucl", r"\bUCL\b(?=[^\n;；]{0,24}thumb)|ulnar collateral ligament(?=[^\n;；]{0,24}thumb)"), ("hiplabrum", r"(?:hip |acetabular )?labr(?:um|al)(?=[^\n;；]{0,20}\bhip\b)|(?:hip|acetabular) labr(?:um|al)"), ("cfl", r"\bCFL\b|calcaneo-?fibular(?: ligament)?"), ("calf", r"\bcal(?:f|ves)(?: muscles?)?|gastrocnemius|小腿肌?"), ("volarplate", r"volar plate|掌側板"), ("atfl", r"\bATFL\b|anterior talo-?fibular(?: ligament)?"), ("deltoid", r"deltoid ligament"),
            ("cuff", r"traumatic[^,;]{0,30}rotator cuff|rotator cuff(?=[^,;]{0,20}(?<!non)(?<!non-)\btraumatic)"), ("extensor", r"extensor tendons?|\bEDC\b|\bEPL\b|伸肌腱"), ("flexor", r"flexor tendons?|\bFD[PS]\b|\bFPL\b|屈肌腱"), ("digitalnerve", r"digital nerves?|指神經"), ("mediannerve", r"median nerve|正中神經"), ("ulnarnerve", r"ulnar nerve|尺神經"))
_WORN = re.compile(r"degenerat|\bold\b|chronic|attrition|退化|陳舊|舊", re.I)
_STRAINS = ((re.compile(r"whiplash(?: injury)?|cervical sprain|neck sprain|頸椎?扭傷|揮鞭", re.I), "S134"), (re.compile(r"(?:cervical|neck) (?:muscle )?strain|頸部拉傷", re.I), "S161"),
            (re.compile(r"(?:lumbar|low(?:er)? back|back|lumbosacral) (?:muscle )?(?:sprain and )?strain|腰部?拉傷|閃到腰|閃腰", re.I), "S39012"), (re.compile(r"(?:lumbar|low(?:er)? back|lumbosacral) sprain|腰部?扭傷|腰椎扭傷", re.I), "S335"),
            (re.compile(r"thoracic (?:spine )?sprain", re.I), "S233"))


def _torn(clause: str, story: Story) -> Iterator[Broken]:
    for pattern, stem in _STRAINS:
        for m in pattern.finditer(clause):
            yield _ends(clause, *_seven(stem), story if story.visit else story._replace(visit="A"), m.start(), m.end(), True, bool(_HEALED.search(clause)))      # 扭傷沒寫第幾次來的，和手腳的扭傷一樣當這一次
    for name, pattern in _TORN_AT:
        for m in re.finditer(pattern, clause, re.I):
            low, high = _around(clause, m)
            if "menisc" in name or name in ("volarplate", "digitalnerve"):       # 「bucket handle tear, medial meniscus, left knee」：逗號後面還是同一件事
                low, high = max(clause.rfind(";", 0, m.start()), clause.rfind("；", 0, m.start())) + 1, next((cut.start() for cut in re.finditer("[;；]", clause[m.end():])), len(clause) - m.end()) + m.end()
            hurt = next((one for one in _TORN.finditer(clause, low, high) if abs(one.start() - m.end()) < 40), None)
            if not hurt or name == "meniscus" and re.search(r"(?:medial|lateral)\s*$|[內外]側$", clause[:m.start()], re.I) or name == "biceps" and re.search(r"long head", clause, re.I):
                continue
            said = clause[low:high]
            if name == "meniscus" and len(which := set(re.findall(r"medial|lateral|內側|外側", clause[low:], re.I))) == 1:       # 「meniscus tear, L't medial」
                name = "medmeniscus" if next(iter(which)).lower() in ("medial", "內側") else "latmeniscus"
            start, end = min(m.start(), hurt.start()), max(m.end(), hurt.end())
            if _WORN.search(clause[low:]) and name not in ("cuff", "achilles"):         # 舊的、退化的是另一類代碼（半月板 M23.20-）
                row = {"medmeniscus": "345", "latmeniscus": "012", "meniscus": "679"}.get(name, "")
                horn = "0" if name == "meniscus" else "2" if (back := re.search(r"post(?:erior|\.)? ?horn|後角", clause, re.I)) and name == "medmeniscus" else "5" if back else "0"
                if horn != "0":
                    yield Broken(start, end, tuple(f"M23.2{horn}{ {'r': 1, 'l': 2}.get(side, 9)}" for side in _sides_in(clause)), True, False)
                    continue
                yield Broken(start, end, tuple(f"M23.20{row[{'r': 0, 'l': 1}.get(side, 2)]}" for side in _sides_in(clause[low:])) if row else (), bool(row), False)
                continue
            if name == "calf" and re.search("contus|hematoma|挫傷", clause[low:high], re.I) or name in _NERVES and not re.search(r"lacerat|\bcut\b|割|斷|neurorrhaph|repair|wrist|手腕", clause, re.I):
                continue
            digit = _digit_in(said) or (_digit_in(clause) if name in ("extensor", "flexor", "digitalnerve", "volarplate") else "")
            if "menisc" in name and re.search(r"bucket", clause, re.I):
                name = f"{name}bucket"
            if name in ("extensor", "flexor"):
                said = clause
                if not digit and not re.search("thumb|拇", said, re.I) or not re.search("lacerat|cut|割|斷|ruptur|repair|縫", said, re.I):
                    continue
                stem = ("S6632f" if name == "extensor" else "S6612f") if digit else ("S6622n" if name == "extensor" else "S6602n")
            elif name == "digitalnerve":
                if not digit and not re.search("thumb|拇", clause, re.I):
                    continue
                stem, said = "S6449f" if digit else "S643z", clause
            else:
                stem = _NERVES.get(name) or _TEAR[name]
            codes, again = [], []
            for side in _sides_in(said) if any(_sides_in(said)) or len(_sides_in(clause)) > 1 else _sides_in(clause):        # 「L knee ACL tear, medial meniscus tear」
                first, later = _seven(_fill(stem, side, digit))
                codes += first
                again += later
            fresh = not story.visit and re.search(r"sprain|strain|扭|拉傷", hurt[0], re.I)            # 扭傷、拉傷沒寫第幾次來的：當這一次
            yield _ends(clause, codes, again, story._replace(visit="A") if fresh else story, start, end, True, bool(_HEALED.search(clause)))


_CUT_OFF = re.compile(r"amputat(?:ion|ed)|截肢|斷指|斷趾|截斷|切斷|\b[BA]KA\b", re.I)
_CUT_AT = (("below", r"\bBKA\b|below[- ](?:the[- ])?knee|膝下"), ("above", r"\bAKA\b|above[- ](?:the[- ])?knee|膝上"), ("great", r"(?:great|big|1st|first) toe|hallux|大?[拇姆]趾|大腳趾"), ("toe", r"\btoes?\b|趾"),
           ("thumb", r"thumb|拇指"), ("finger", r"finger|digit|指"), ("forearm", r"forearm|below[- ]elbow|前臂"), ("hand", r"\bhand|手掌|手腕"), ("foot", r"\bfoot|\bfeet|腳掌|足部"))
_PLANNED = re.compile(r"\b(?:arrange[ds]?|plan(?:ned|s)?|suggest(?:ed)?|consider|refer(?:red)?|need(?:s|ed)?|for|may|scheduled|admit(?:ted)?|refuse[ds]?|candidate|await(?:ing)?|discuss|will|if|await)\b[^,;]*$|(?:安排|建議|考慮|需要?|拒絕|等待|預計|計畫|準備)[^,;，；]*$", re.I)
_DONE = re.compile(r"\bs/p\b|\bstatus post\b|\bpost-?op|\bstatus\b|\bstump\b|術後|置換後|後$|\bpost\b|\bprosthe", re.I)


def _cut_off(clause: str, story: Story) -> Iterator[Broken]:
    for m in _CUT_OFF.finditer(clause):
        low, high = _around(clause, m)
        said = clause[low:high]
        if _PLANNED.search(clause[:m.start()]):
            yield Broken(m.start(), m.end(), (), False, False)
            continue
        name = next((name for name, pattern in _CUT_AT if re.search(pattern, said, re.I)), "") or next((name for name, pattern in _CUT_AT if re.search(pattern, clause[low:], re.I)), "")
        if not name:
            continue
        said = clause[low:]
        if name in ("finger", "thumb") and re.search(r"phalan|\btip|\bP[123]\b|\bDIP|\bPIP|指尖|指節|末[節端]|遠端", said, re.I) and not re.search(r"\bMCP|metacarpo", said, re.I):
            name = {"finger": "phalanx", "thumb": "thumbtip"}[name]
        sides, digit = _sides_in(said), _digit_in(said)
        done = _DONE.search(clause) or re.match(r"[BA]KA", m[0]) and re.search(r"phantom|stump|prosthes|義肢|殘肢|幻肢", story.text, re.I)
        today = story.visit == "A" and not re.search(r"\bDM\b|diabet|gangren|necro|ischemi|tumou?r|cancer|壞死|壞疽|糖尿", story.text, re.I)      # 今天才斷的，又不是為了病截掉的
        hurt = re.search("traumatic|composite graft|re-?plant|外傷|接回|切斷|斷指|斷趾|截斷", clause, re.I) or (story.trauma or today) and not done
        if hurt and not re.search(r"\b[BA]KA\b", m[0]):
            stem = _CUT[name][bool(re.search(r"partial|incomplete|部分|不完全", said, re.I))]
            first = [_dotted(_fill(stem, side, digit), "A") for side in sides]
            yield _ends(clause, first, [f"{code[:-1]}D" for code in first], story, low + len(clause[low:m.start()]) - len(clause[low:m.start()].lstrip()), m.end())
        elif done:
            yield Broken(m.start(), m.end(), tuple(_dotted(_fill(_GONE[name], side)) for side in sides), True, False)


_NEW_ONE = re.compile(r"\b(?:TK[AR]|TH[AR]|TSA|RSA|UKA)\b|(?:total|bipolar|unipolar|partial|reverse)?\s*(?:total )?(?:(?:hip|knee|shoulder)\s+(?:joint\s+)?)?(?:hemi-?arthroplasty|arthroplasty|replacement)\b|\bbipolar (?:hip|hemi\w*|prosthesis)|(?<=s/p )bipolar(?! (?:I|II|disorder|affective))\b|人工(?:[膝髖肩]部?)?(?:全)?關節(?:置換)?", re.I)
_JOINT_OF = (("knee", r"\bTK[AR]\b|\bUKA\b|knee|膝"), ("hip", r"\bTH[AR]\b|bipolar|unipolar|\bhip|femoral|femur|髖|股骨"), ("shoulder", r"\b[TR]SA\b|shoulder|humer|肩|肱"))


def _replaced(clause: str, story: Story) -> Iterator[Broken]:
    """「s/p R't TKA」：人工關節。還沒做的（安排、建議）不算；鬆脫、感染、旁邊骨折是另外的代碼。"""
    for m in _NEW_ONE.finditer(clause):
        if m[0] in ("TSA", "RSA") and not re.search(r"shoulder|cuff|glenoid|humer|arthro|肩", story.text, re.I):
            continue                                                    # 「pituitary adenoma s/p TSA」是經蝶竇手術
        if re.match(r"\s*(?:[-=]+>|→)", clause) and not re.search(r"\bs/p\b", clause[:m.start()], re.I) and re.match(r"\s*(?:on |於 ?)?(?:20\d\d/)?\d{1,2}/\d", clause[m.end():]):       # 「-> R TKA 2027/01/11」：排好的日子
            yield Broken(m.start(), m.end(), (), False, False)
            continue
        dated = re.match(r"\s*(?:on |in |於|: ?)?(?:20\d\d|\d{1,2}/\d|\d+ ?(?:weeks?|wks?|months?|days?|years?|yrs?|[wmdy])\b(?:\s*ago)?|\d+ ?[週周月年天]|for \d)", clause[m.end():], re.I)
        if not (re.search(r"\bs/p\b|status post|\bpost-?op|\bafter\b|術後|曾", clause[:m.start()], re.I) or dated or re.match(r"\s*(?:status|術後|後)", clause[m.end():], re.I)) or _PLANNED.search(re.split(r"\bs/p\b", clause[:m.start()], flags=re.I)[-1]) or re.search(
                r"loosen|infect|dislocat|peri-?prosthe|instab|fail|revision|鬆脫|感染|脫臼", clause, re.I):
            if re.fullmatch(r"\s*(?:A|Imp(?:ression)?|Dx|Diagnosis|診斷)\s*[:：]\s*", clause[:m.start()], re.I) and not clause[m.end():].strip():
                continue                                                # 診斷只寫「total knee arthroplasty」：照病名表
            yield Broken(m.start(), m.end(), (), False, False)          # 「bipolar hemiarthroplasty」的 bipolar 不是躁鬱症
            continue
        said = re.split(r"[;；。]", clause[:m.end()])[-1]
        near = clause[m.start():m.end()]
        joint = next((name for text in (near, said, clause) for name, pattern in _JOINT_OF if re.search(pattern, text, re.I)), "")
        if joint:
            wanted = dict(_JOINT_OF)[joint]
            sides = next((sides for text in (said, clause) if (sides := _sides_in(text)) != ("",)), None) or tuple(dict.fromkeys(
                side for line in re.split(r"[;；。\n,，]", story.text) if re.search(wanted, line, re.I) and _NEW_ONE.search(line) for side in _sides_in(line) if side)) or ("",)
            stem = _NEW_JOINT[joint]
            yield Broken(m.start(), m.end(), (_dotted(f"{stem}3") if len(sides) == 2 and joint != "shoulder" else _dotted(_fill(f"{stem}n", sides[0])),), True, False)


_BLED = (("edh", r"\bEDH\b|(?:epi|extra)dural (?:ha?ematoma|ha?emorrhage|bleeding)|硬腦?膜外(?:腔)?(?:出血|血腫)"), ("sdh", r"(?:\b(?:acute|subacute|chronic)\s+(?:on chronic\s+)?)?(?:\b[AC]?SDH\b|subdural (?:ha?ematoma|ha?emorrhage|bleeding))|硬腦?膜下(?:腔)?(?:出血|血腫)"),
         ("sah", r"\b(?:tr?)?SAH\b|subarachnoid (?:ha?emorrhage|bleeding)|蜘蛛[網膜]*下腔出血"), ("ich", r"\bICH\b|intra-?(?:cerebral|cranial) (?:ha?emorrhage|ha?ematoma)|腦出血|顱內出血"),
         ("contusion", r"(?:cerebral|brain|frontal|temporal|parietal|occipital)(?:\s+(?:lobe|brain))?\s+contusion(?:al)?(?: ha?emorrhage)?|contusion of (?:the )?(?:brain|cerebrum)|contusional (?:ha?emorrhage|ICH)|腦挫傷"),
         ("dai", r"diffuse axonal injury|\bDAI\b"), ("tbi", r"\bTBI\b|traumatic brain injury|創傷性腦損傷|腦外傷"), ("concussion", r"(?<!cauda equina )(?<!post-)(?<!post )(?<!spinal cord )(?:cerebral )?concussion|腦震盪(?!後)"))
_BY_ITSELF = re.compile(r"non-?traumatic|spontaneous|aneurysm|hypertensive|\bAVM\b|自發性|動脈瘤|高血壓性", re.I)


_LEFT_BEHIND = re.compile(r"plegia|paresis|cognitive|aphasia|epilep|dysphagia|vegetative|偏癱|失語|認知|癲癇|吞嚥困難", re.I)


def _in_the_head(clause: str, story: Story) -> Iterator[Broken]:
    for name, pattern in _BLED:
        for m in re.finditer(f"(?:外傷性|創傷性)?(?:{pattern})", clause, re.I):
            if re.search(r"traumatic or |spontaneous or |or (?:traumatic|spontaneous)|traumatic (?:vs|versus)", clause, re.I) and name in ("sdh", "sah", "ich"):
                yield Broken(m.start(), m.end(), (_dotted(_fill(_HEAD_INJURIES[name], fainted=story.fainted), story.visit or "A"), {"sdh": "I62.00", "sah": "I60.9", "ich": "I61.9"}[name]), False, True)
                continue
            by_force = bool(re.search(r"(?<!non)(?<!non-)traumatic|外傷性?", clause, re.I)) or story.trauma and not _BY_ITSELF.search(clause)
            if name not in ("concussion", "contusion", "dai", "edh", "tbi") and not by_force or _BY_ITSELF.search(clause):
                continue                                    # 自己出血的是 I60–I62，照病名表
            if re.search(r"\b(?:or|vs\.?|versus)\b|或", clause[m.end():], re.I) and _BY_ITSELF.search(clause[m.end():]):
                continue
            low, high = _around(clause, m)
            stem = _fill(_HEAD_INJURIES[name], (_sides_in(clause[low:high]) + ("",))[0] if len(_sides_in(clause[low:high])) == 1 else "", fainted=story.fainted)
            if name == "tbi" and any(re.search(said, clause, re.I) for other, said in _BLED if other not in ("tbi", "concussion")):
                yield Broken(m.start(), m.end(), (), False, False)          # 「TBI with SAH」：寫明是哪一種就不用未明示的
            elif re.search(r"sequelae?\b|後遺症", clause, re.I) or name != "concussion" and _HEALED.search(clause) and _LEFT_BEHIND.search(story.text):
                yield Broken(m.start(), m.end(), (_dotted(stem, "S"),), True, False)
            else:
                yield _ends(clause, *_seven(stem), story, m.start(), m.end(), True, bool(_HEALED.search(clause)))


_CORD = re.compile(r"\bSCI\b|spinal cord (?:injury|contusion|lesion|transection)|(?:central|anterior) cord syndrome|brown-?\s?s[eé]quard(?: syndrome)?|脊髓損傷|脊損|(?:brachial plexus|臂神經叢) ?(?:injury|損傷|受傷|avulsion)", re.I)
_TIGHT = re.compile(r"compartment syndrome|腔室症候群|腔隙症候群", re.I)
_LONG_AGO = re.compile(r"\bold\b|chronic|sequelae?\b|後遺症|陳舊|years? ago|年前|\bsince (?:19|20)\d\d|\b20\d\d\b", re.I)


def _in_the_cord(clause: str, story: Story) -> Iterator[Broken]:
    """脊髓損傷（S14.1-、S24.1-、S34.1-：哪一節、完全或不完全）、臂神經叢損傷。老早受傷的用後遺症（S）。"""
    said = _CORD.search(clause)
    if not said:
        return
    long_ago = _LONG_AGO.search(clause) or any(_LONG_AGO.search(line) and (_CORD.search(line) or _TRAUMA.search(line)) for line in re.split(r"[;；。\n]", story.text)) and story.visit != "A"
    if re.match("brachial|臂", said[0], re.I):
        stem = "S143"
    else:
        level = next((one for one in _levels(clause)), "") or next((letter for letter, name in (("C", r"cervical|neck|頸"), ("T", r"thoracic|胸椎?"), ("L", r"lumbar|腰")) if re.search(name, clause, re.I)), "")
        kind = "5" if re.search(r"incomplete|不完全|ASIA\s*[-:]?\s*[B-D]\b|AIS\s*[-:]?\s*[B-D]\b", clause, re.I) else "1" if re.search(r"complete|完全|(?:ASIA|AIS)\s*[-:]?\s*A\b", clause, re.I) else "0"
        kind = next((n for n, name in (("2", "central"), ("3", "anterior"), ("4", "brown")) if re.match(name, said[0], re.I) or re.search(f"{name}.{{0,12}}(?:cord|s[eé]quard)", clause, re.I)), kind)
        if not level and kind == "2":
            level = "C"
        if not level:
            yield Broken(said.start(), said.end(), tuple(_dotted(stem, "S" if long_ago else story.visit or "A") for stem in ("S14109", "S24109", "S34109")), False, True)
            return
        number = int(level[1:] or 0)
        if level[0] == "C":
            stem = f"S141{kind}{number or 9}"
        elif level[0] == "T":
            stem = f"S241{'5' if kind == '2' else kind}{'9' if not number else '1' if number == 1 else '2' if number < 7 else '3' if number < 11 else '4'}"
        else:
            stem = f"S341{ {'0': '0', '1': '1'}.get(kind, '2')}{number or 9}"
    if long_ago:
        yield Broken(said.start(), said.end(), (_dotted(stem, "S"),), True, False)
    else:
        yield _ends(clause, *_seven(stem), story, said.start(), said.end())


def find(clause: str, story: Story = NOW) -> list[Broken]:
    """一句話裡的骨折、脫位、斷裂、截肢、人工關節、顱內傷害。"""
    found: list[Broken] = []
    if _BREAK.search(clause):
        found += _broken(clause, _tokens(clause), story)
    if _OUT.search(clause):
        found += _dislocated(clause, story)
    found += _torn(clause, story)
    if _CUT_OFF.search(clause):
        found += _cut_off(clause, story)
    found += _replaced(clause, story)
    found += _in_the_head(clause, story)
    found += _failed_joint(clause, story)
    found += _take_out(clause, story)
    if (m := _TIGHT.search(clause)) and not re.search(r"abdom|chronic|exertion|non-?traumatic", clause, re.I):
        limb = next((digit for digit, said in (("1", r"arm\b|hand|elbow|wrist|upper|前臂|手"), ("2", r"leg\b|calf|thigh|foot|lower|tibia|小腿|大腿|足")) if re.search(said, clause, re.I)), "")
        found.append(_ends(clause, *_seven(_fill(f"T79A{limb}n", (_sides_in(clause[:m.end() + 30]) or ("",))[0]) if limb else "T79A0"), story, m.start(), m.end()))
    if _CORD.search(clause):
        found += _in_the_cord(clause, story)
    return sorted(found)


# ── 整份病歷 ──────────────────────────────────────────────────────────
_TRAUMA = re.compile(r"\bTA\b|car accident|traffic|collision|\bfell\b|\bfalling\b|\bfall(?:en)?\b(?!\s*(?:risk|prevention|asleep))|slipped|\bhit\b|injur(?:y|ed)|trauma(?!tic)|post-traumatic|twist|sprain|kicked|assault|crash|\bMVA\b|scooter|lifting|landed|車禍|跌|摔|撞|打(?:到|球|籃球|羽球|傷|架)|扭|外傷|墜|被(?:打|夾|砸|切)|夾到|砸|踢|意外|滑(?:倒|坐|落|了一)", re.I)
_OPERATED = r"(?:ORIF|(?:hook |locking )?plate|\bLCP\b|\bIMN\b|PFNA?|\bCMN\b|\bDHS\b|\bIM nail|gamma nail|cephalomedullary|bipolar|K-?wires?|neurorrhaphy|STSG|FTSG|skin graft\w*|植皮|CRPP|CRIF|(?:internal |external )?fixation|\bIM ?N\b|nailing|\bTBW\b|pinning|plating|\bEF\b|\bop\b|operation|surgery|craniotomy|craniectomy|burr hole|ACLR|PCLR|reconstruction|repair(?:ed)?|\w*arthroplasty|vertebroplasty|kyphoplasty|fusion|evacuation|decompression|arthroscop\w*|screws?|手術|開刀|sutur(?:e|es|ed|ing)|stitch(?:es|ed)?|(?:short|long)?[- ]?(?:arm |leg )?cast(?:ing)?|splint(?:ing)?|closed reduction)"
_FIXED = re.compile(rf"(?:\bs/p\b|status post|\bafter\b|\bpost\b)[^;；。\n]{{0,45}}?{_OPERATED}|{_OPERATED}\s*(?:done |performed )?(?:on |at |於 ?)?(?:20\d\d|\d{{1,2}}/\d|\d+\s*(?:weeks?|wks?|months?)\s*ago)|post-?op|\bPOD\s?#?\d|術後|開完刀", re.I)
_MENDING = re.compile(r"(?-i:\bR/S\b)|(?:今[天日]|已)[^\n,，;；]{0,3}(?:移除|拆除|拿掉)[^\n,，;；]{0,3}(?:夾板|石膏)|(?:已|在|於)[^\n,，;；]{0,6}換藥\s*\d+\s*次|remove (?:the )?arch bars?|保守治療中|pendulum exercise|(?:sling|splint|brace|cast) \d+ more|stable vs\.? |graft (?:(?:well|good) )?tak(?:en|e)\b|(?:off|discontinue)[^\n;,]{0,20}(?:splint|brace|cast)|(?:stitch|suture|staple)(?:s|es)?\s*(?:removal|removed|off\b|out\b)|(?<!no )\bcallus|(?<!non-)(?<!non)(?<!mal)\bunion\b|remov\w* (?:of )?(?:the )?(?:stitch|suture|cast|splint|pin|k-?wire|wire|staple)|cast (?:off|in situ|removed)|in cast|ROM (?:exercise|training)|rehab|balance training|\bES\b|gait training|\bTENS\b|本體感覺|weight[- ]bearing|strengthening|healing|拆線|拆石膏|拔釘|復健|癒合中", re.I)
_LONG_FIXED = re.compile(rf"\bs/p\b[^;；。\n]{{0,45}}?{_OPERATED}\s*[,，(（]?\s*(?:\d{{1,2}}|two|three)\+?\s*(?:wks?|weeks?|months?|M\b|週|周|個月)|(?:post-?op|術後)\s*(?:\d{{1,2}}|[一二兩三四五六])\+?\s*(?:wks?|weeks?|months?|M\b|週|周|個月)", re.I)
#: 「車禍後右胸痛 4 天」：兩個禮拜內受的傷
_SORE_FOR_DAYS = re.compile(r"(?:車禍|跌倒|摔|撞|扭|滑倒|受傷)[^\n。]{0,20}[痛腫]\s*(?:了\s*)?(?:\d|1[0-4]|[一二兩三四五六七])\s*[天日](?!後)|\b(?:fell|fall|TA|hit|twist\w*|injur\w*|MVA)\b[^\n.]{0,40}\b(?:pain|swelling)\s*(?:for|x|\*)\s*(?:\d|1[0-4])\s*(?:days?|d\b)", re.I)
_JUST_NOW = re.compile(r"\btoday\b|yesterday|this (?:morning|afternoon|evening|noon)|last night|tonight|just now|(?<!\d)(?:\d+(?:\.\d+)?|an?|one|half an?)\s*(?:hours?|hrs?|h|min(?:ute)?s?)\s*(?:ago|before)|(?<!\d)(?:[1-9]|1[0-4]|one|two|three)\s*days?\s*(?:ago|before)|剛|今[天早日晚晨]|昨|前天|(?<!\d)\d+\s*個?(?:小時|分鐘)前|(?<!\d)(?:\d|1[0-4]|[一二三四五六七])\s*[天日]前", re.I)
_TREATING = re.compile(r"\badmi(?:t|ssion)|\barrange|emergen|\breduced\b|reduction|closed reduction|under sedation|splint|\bcast\b|\bsling\b|figure|buddy|ORIF|CRPP|CRIF|PFNA|\bop\b|operation|surgery|repair|fixation|debridement|elastic bandage|\bRICE\b|\bice\b|icing|\bICU\b|craniotomy|burr hole|vertebroplasty|kyphoplasty|\bTAT\b|"
                       "住院|手術|石膏|固定|復位|副木|護木|冰敷|觀察|轉診", re.I)
#: 「R/S today」說的是今天拆線，不是今天受傷
_TAKEN_OUT_TODAY = re.compile(r"今[天日][^\n,，;；]{0,3}(?:移除|拆除|拿掉)[^\n,，;；]{0,3}(?:夾板|石膏)|(?:(?-i:\bR/S)|remov\w*(?: (?:of )?(?:the )?(?:stitch|suture|staple|K-?wire|pin|splint|cast|arch bar)\w*(?:\s*x ?\d)?(?:\s*(?:&|and|\+)\s*(?:splint|cast|pin)s?)?)?|(?:stitch|suture|staple)\w* (?:off|out)|拆線)[^\n;,，]{0,8}(?:\btoday\b|今[日天])|(?:\btoday\b|今[日天])\s*(?:(?-i:R/S)|拆線|(?:for )?(?:stitch|suture)\w* remov\w*)", re.I)
_CUTS = r"(?:closed reduction|ORIF|CRPP|CRIF|(?:internal |external )?fixation|\bIM ?N\b|nailing|pinning|plating|\bop\b|operation|surgery|craniotomy|\bACLR\b|\bPCLR\b|reconstruction|repair|\w*arthroplasty|vertebroplasty|kyphoplasty|fusion|decompression|arthroscop\w*|手術|開刀)"
_SOON = re.compile(rf"{_CUTS}[^\n;；。]{{0,50}}?(?:(?<![\d/])(\d{{1,2}})/(\d{{1,2}})(?![\d/])|next (?:week|month)|tomorrow|下週|下星期|下個?月|明[天日])|(?:\b(?:arrange|schedule|plan|admit|admission|await|waiting|prepare)\w*|安排|預計|排定|等待)[^\n;；。]{{0,30}}{_CUTS}", re.I)
_HURT_ON = re.compile(r"(?:\bfell\b|\bfall\b|\bTA\b|\bcut\b|\bhit\b|injur\w+|twist\w*|sprain\w*|accident|crash|assault\w*|車禍|跌倒?|摔倒?|撞到?|扭到?|受傷|割到?)[^\n;；。]{0,18}?(?<![\d/])(\d{1,2})/(\d{1,2})(?![\d/])|(?<![\d/])(\d{1,2})/(\d{1,2})(?![\d/])\s*(?:\bfell\b|\bfall\b|\bTA\b|injur\w+|twist\w*|car |traffic|車禍|跌|摔|撞|扭|受傷|割)", re.I)
_WEEKS = re.compile(r"(?<!\d)(\d+|[一二三四五六兩])\s*(weeks?|wks?|w|週|周|months?|mos?|m|個?月)\s*(?:ago|前|後)?(?![a-z])", re.I)
_LOC_NO = re.compile(r"\b(?:no|without|denied|denies)\s+(?:initial\s+)?(?:LOC|ILOC|loss of consciousness)|LOC\s*[:：]?\s*(?:\(\s*-\s*\)|-(?!\d)|no\b|nil)|(?:無|沒有?|未)(?:明顯)?(?:昏迷|意識喪失|失去意識)", re.I)
_LOC_YES = re.compile(r"\bI?LOC\b|loss of consciousness|昏迷|意識喪失|失去意識", re.I)
_HOW_LONG = re.compile(r"(\d+(?:\.\d+)?)\s*(min|分|h|小時|秒|sec|s\b|day|天)", re.I)
_NO_TRAUMA = re.compile(r"(?:\bno|without|denie[sd]|non-?)\s*(?:any |obvious |known |hx of |history of |recent |head )*(?:trauma|injury|fall|TA)\w*|(?:無|沒有?|否認)(?:明顯|明確)?的?(?:外傷|受傷|跌倒|撞到)", re.I)
_BRITTLE = re.compile(r"osteoporo|骨質?疏鬆|骨鬆|T-?score\s*[:=]?\s*-\s*(?:2\.[5-9]|[3-9])", re.I)
_NOT_BRITTLE = re.compile(r"(?:check(?: for)?|screen(?:ing)?(?: for)?|evaluate|exclude|survey)\s+(?:for )?osteoporo|(?:檢查|排除|篩檢)[^\n,，]{0,6}骨質?疏?鬆|(?:no|without|denied|not|r/o)\s+(?:known\s+|history of\s+)?osteoporo|(?:無|沒有|非)骨質?疏?鬆|osteoporosis\s*[:：]?\s*(?:\(\s*-\s*\)|-(?=\s*(?:[,;]|$))|(?:no|nil|denied|negative)\b)|骨質?疏?鬆症?\s*(?:\(\s*-\s*\)|[:：]\s*無)", re.I | re.M)


def mending(text: str) -> bool:
    """寫了拆線、拆石膏、復健這類「正在恢復」的處置。"""
    return bool(_MENDING.search(text))


def _fainted(text: str) -> str:
    """昏迷多久：0 沒有、1 三十分鐘以內、2 一小時以內、3 六小時以內、4 一天以內、9 有但沒寫多久、A 沒有寫。"""
    if _LOC_NO.search(text):
        return "0"
    if not (m := _LOC_YES.search(text)):
        return "A"
    if long := _HOW_LONG.search(text, m.start(), m.end() + 22) or _HOW_LONG.search(text, max(m.start() - 12, 0), m.start()):
        unit = long[2].lower()
        minutes = float(long[1]) * (1 if unit in ("min", "分") else 60 if unit in ("h", "小時") else 1440 if unit in ("day", "天") else 1 / 60)
        return "1" if minutes <= 30 else "2" if minutes < 60 else "3" if minutes < 360 else "4" if minutes <= 1440 else "9"
    return "1" if re.search(r"brief|transient|短暫", text[max(m.start() - 20, 0):m.start()], re.I) else "9"


def _days_from(month: str, day: str, today: date) -> int | None:
    """「12/30」離今天幾天（後來的是正的）；年份取最近的那一個。"""
    try:
        each = [(date(today.year + more, int(month), int(day)) - today).days for more in (-1, 0, 1)]
    except ValueError:
        return None
    return min(each, key=abs)


def _operation_ahead(text: str, today: date) -> tuple[bool, str]:
    """「ORIF on 12/30」日期還沒到、「ACLR next week」：（手術還沒做, 拿掉這幾段的文字）。"""
    ahead = [m for m in _SOON.finditer(text) if not re.search(r"\bs/p\b[^\n;；。]{0,30}$|status post[^\n;；。]{0,30}$", text[:m.start()], re.I) and (not m[1] or (_days_from(m[1], m[2], today) or 0) > 0)]
    for m in reversed(ahead):
        text = f"{text[:m.start()]} {text[m.end():]}"
    return bool(ahead), text


_IN_DAYS = r"(?:(?:\d{1,2}(?:\s?[-~]\s?\d{1,2})?|one|two|[一二兩三四五六七八九十]+)\s*(?:天|日|個?禮拜|個?星期|週|周|days?|d\b|wks?\b|weeks?|w\b))"
_UNSTITCHED = r"(?:(?<![A-Za-z/])R/S\b|(?:stitch|suture|staple)(?:s|es)?\s*(?:removal|removed|off\b|out\b)|remov\w* (?:of )?(?:the )?(?:stitch|suture|staple)\w*|拆線)"
#: 「5 天後拆線」「R/S 1 week later」「2 weeks for stitches off」：剛縫好，以後才拆；「術後一週拆線」是現在拆
STITCHES_LATER = re.compile(rf"(?<!術後)(?<!術後 )(?<!POD)(?<!POD )(?<!s/p )(?<!\d){_IN_DAYS}\s*(?:後|之後|later|for|再|內|to)?\s*(?:回診|return|come back|OPD)?\s*(?:for )?{_UNSTITCHED}|{_UNSTITCHED}\s*(?:in|after|at|on)?\s*(?:{_IN_DAYS}\s*(?:later|後)?|next (?:week|visit|time|OPD)|下次|下週)(?!\s*(?:ago|前|s/p))|{_UNSTITCHED}\s*on day \d{{1,2}}\b|(?:下次|下週|next (?:week|visit))[^,，;；。\n]{{0,6}}{_UNSTITCHED}", re.I)
_OLD_INJURY = re.compile(r"[^,，;；。\n]*(?:\bold\b(?!\s*(?:man|woman|lady|male|female))|(?<!\d)(?:19\d\d|20[01]\d|202[0-5])(?![\d/-])|陳舊|舊傷)[^;；。\n,，]*", re.I)


#: 「Concussion without LOC, follow-up」「s/p VP, post-op follow up」
_FOLLOWED = re.compile(r"(?:fracture|\bfx|sprain|strain|tear|rupture|dislocation|contusion|concussion|\b[SE]DH|laceration|骨折|扭傷)[^\n;]{0,40}\bfollow-?\s?up[ \t]*$", re.I | re.M)
#: 「2 週前鎖骨骨折，八字帶固定，疼痛減輕」「繼續 brace」：已經在恢復
_KEPT_ON = re.compile(r"(?:繼續|續用|\bkeep\b|\bcontinue\b)\s*(?:the )?(?:\S+ ){0,3}(?:brace|cast|splint|sling|figure|石膏|護具|固定|八字)|(?:保守治療|固定)[^\n]{0,20}(?:減輕|改善|進步)|\bunder (?:cast|splint|brace)|(?:更換|換)[^\n]{0,10}(?:cast|splint|石膏)|打石膏後", re.I)


#: 「Colles fracture, right, cast 4 wks」：同一行寫已經固定了幾週
_CAST_FOR = re.compile(r"(?:fracture|\bfx|骨折)[^\n]{0,40}[,，]\s*(?:s/p |on |under |in )?(?:(?:short|long)[- ]?arm |SAC |LAC )?(?:cast|splint|sling|brace|石膏)\s*(?:for |x ?)?[2-9]\s*(?:wks?|weeks?|w|[週周])(?![a-z\d])(?!\s*[-~])", re.I)


def _visit(history: str, signs: str, plan: str, today: date, emergency: bool) -> str:
    """這一次還在治療（A）還是治療完來追蹤（D）；看不出來是空的。"""
    ahead, text = _operation_ahead(_TAKEN_OUT_TODAY.sub(" R/S ", STITCHES_LATER.sub(" ", f"{history}\n{signs}\n{plan}")), today)
    text = re.sub(r"(?:之後|後續|以後|再)(?:再|開始|安排)?復健", " ", text)
    if ahead:                                                   # 「明天復位 … 術後鼻夾板一週」：還沒開的刀
        text = re.sub(r"術後(?!\s*(?:第|[\d一二三四五六]))", " ", text)
    if _JUST_NOW.search(history):                               # 剛受傷的人，另外寫了以前的骨折
        text = _OLD_INJURY.sub(" ", text)
    fixed, mending = _FIXED.search(text), _MENDING.search(text)
    if ahead and not fixed or emergency and not mending:        # 急診剛復位、剛縫好的還是第一次
        return "A"
    if not ahead and re.search(r"\bf/u visit\b|\bfollow-?\s?up visit\b|\bheal(?:ing|ed) well\b|(?:splint|cast) (?:was )?removed|\bpost (?:composite )?graft\b|\bs/p replantation\b", plan, re.I) and not re.search(r"\btoday\b|今[天日]", f"{history}\n{plan}", re.I):
        return "D"
    if not ahead and not emergency and (_FOLLOWED.search(plan) or _CAST_FOR.search(plan) or _WEEKS.search(history) and _KEPT_ON.search(text)):
        return "D"
    if not ahead and not emergency and re.search(r"來拆線|for (?:suture|stitch\w*) removal", history, re.I):
        return "D"
    before, treated_with = (_TAKEN_OUT_TODAY.sub(" ", each) for each in (f"{history}\n{signs}", plan))
    now = _JUST_NOW.search(before) or _JUST_NOW.search(treated_with)
    if now and fixed and not _JUST_NOW.search(before) and _LONG_FIXED.search(plan):                    # 「s/p vertebroplasty 2 months … Prolia #1 today」：今天說的是打針
        now = None
    if not now and not fixed and not mending and _SORE_FOR_DAYS.search(history):
        return "A"
    if not now and not fixed and not mending and any(-22 < (-99 if (ago := _days_from(m[1] or m[3], m[2] or m[4], today)) is None else ago) < 1 for m in _HURT_ON.finditer(text)):
        return "A"
    if not now and re.search(r"(?:fracture|\bfx|sprain|strain|tear|rupture|dislocation|contusion|concussion|\b[SE]DH|\bSAH|\bICH|laceration|骨折|扭傷)[^\n;]{0,28}\bf/u\b", plan, re.I) and _WEEKS.search(history):
        return "D"
    if fixed and mending and not re.search(r"to|this|hour|hr|just|剛|今|小時", now[0] if now else "", re.I):      # 十天前開刀，今天拆線
        return "D"
    if fixed or mending:
        return "D" if not now else ""
    if now or emergency:
        return "A"
    treating = _TREATING.search(plan)
    if m := _WEEKS.search(history):
        count = int(m[1]) if m[1].isdigit() else "一二三四五六".find(m[1]) + 1 or 2
        long = m[2][0].lower() == "m" or "月" in m[2] or count > 2
        if long and not re.search(r"admi(?:t|ssion)|arrange|ORIF|CRPP|operation|\bop\b|surgery|repair|vertebroplasty|craniotomy|burr hole|住院|手術", plan, re.I):
            return "D" if re.search(r"keep|f/u|follow", text, re.I) and re.search(r"\bcast\b|splint|石膏", text, re.I) else ""
        if not long and not re.search(r"f/u|follow|追蹤|複診|回診", text, re.I):
            return "A"
    return "A" if treating and not re.match(r"\s*(?:f/u|follow)", history, re.I) else ""


def story(history: str, signs: str, plan: str, today: date, emergency: bool = False) -> Story:
    """讀整份病歷：第幾次來、怎麼受傷、有沒有骨質疏鬆、昏迷多久、慣用哪一手。"""
    text = f"{history}\n{signs}\n{plan}"
    return Story(_visit(history, signs, plan, today, emergency) or same_way.later_visit(history, signs, plan, emergency), bool(_TRAUMA.search(_NO_TRAUMA.sub(" ", text))), bool(_BRITTLE.search(text)) and not _NOT_BRITTLE.search(text), _fainted(text),
                 bool(re.search(r"left[- ]?hand(?:ed|edness)|left[- ]?dominant|dominant (?:hand|side)\s*[:：]?\s*(?:left|L\b)|左撇子|慣用左手|左手?慣用", text, re.I)), text, emergency)


@lru_cache(maxsize=1)
def every_code() -> set[str]:
    """組得出來的每一個代碼（`Reader` 要先記名稱；測試查它們都在健保署的清單裡）。"""
    found: set[str] = {*(_dotted(_tired_code(stem, side), how) for stem in _TIRED.values() for side in ("r", "l", "") for how in "AD"), *(f"M23.20{n}" for n in "012345679"), *(f"M23.2{horn}{side}" for horn in "25" for side in "129"), *(f"M97.{joint}{side}X{how}" for joint in "013" for side in "12" for how in "AD"), *(f"S06.9X{n}S" for n in "012349A"), "M80.08XA", "M80.08XD", "M48.50XA", "M48.54XA", "M48.56XA", "Z87.81", "Z87.828", "S22.43XA", "S22.43XB", "S22.43XD", "S22.43XG", "S22.43XK", "S03.03XA", "S03.03XD", *(f"T84.02{n}{how}" for n in "01239" for how in "AD")}
    stems = {stem for row in _BONE.values() for stem in row.values()} - {"S1211"} | {"S12110", "S12111", "S12112", "S12120", "S12121"}
    broken = {_fill(part, side, digit, shifted) for stem in stems for part in stem.split("/") for side in ("r", "l", "") for digit in (("", "2", "3", "4", "5") if part[-1] == "f" else ("",)) for shifted in (True, False)}
    broken |= {_vertebra(f"{letter}{n}", said, shifted) for letter, most in (("C", 7), ("T", 12), ("L", 5)) for n in range(1, most + 1) for said in ("", "burst", "unstable burst", "wedge") for shifted in (True, False)}
    broken |= {_shape(stem, said, shifted) for stem in [*broken] for said in ("torus", "intraarticular", "extraarticular", "greenstick", "segmental", "comminuted", "spiral", "oblique", "transverse", "2-part") for shifted in (True, False)}
    for stem in broken:
        found |= {_dotted(stem, letter) for visit in "AD" for opened in ("", "1", "3") for healing in ("", "G", "K", "P") if (letter := _seventh(stem, visit, opened, healing))}
    others = {stem for name, row in _JOINT.items() for way, stem in row.items() if (name, way) != ("jaw", "again")} | set(_TEAR.values()) | {"S6632f", "S6612f", "S6622n", "S6602n", "S6449f", "S643z", "S6328f", "S6329f", "S6326f", *_NERVES.values()} | {stem for pair in _CUT.values() for stem in pair} | {stem for _pattern, stem in _STRAINS}
    others |= {f"{stem}n" for stem in _NEW_JOINT.values()} | {"Z96653", "Z96643"} | set(_GONE.values()) | set(_HEAD_INJURIES.values())
    found |= {_dotted(_fill(stem, side, fainted=fainted), "S") for stem in _HEAD_INJURIES.values() for side in ("r", "l", "") for fainted in "012349A"}
    cords = {"S143", *(f"S141{kind}{n}" for kind in "012345" for n in "123456789"), *(f"S241{kind}{n}" for kind in "01345" for n in "12349"), *(f"S341{kind}{n}" for kind in "012" for n in "123459")}
    found |= {_dotted(stem, how) for stem in cords for how in "ADS"}
    found |= {_dotted(_fill(stem, side), how) for stem in {*_WEAK.values()} for side in ("r", "l", "") for how in "ADGKP"} | {"Z47.2"}
    found |= {_dotted(f"{stem}{n}", how) for stem in ("T8403", "T8406") for n in "01239" for how in "AD"} | {_dotted(f"T845{n}", how) for n in "01234" for how in "AD"} | {_dotted(f"T79A{limb}", how) for limb in ("0", "11", "12", "19", "21", "22", "29") for how in "AD"}
    for stem in others:
        for side in ("r", "l", ""):
            for digit in ("", "2", "3", "4", "5") if stem[-1] == "f" else ("",):
                if stem == "S6449f" and not digit:
                    continue
                for partly in (True, False) if stem[-1] == "l" or stem[:4] == "S632" else (False,):
                    for fainted in "012349A" if stem[-1] == "h" else "A":
                        first, later = _seven(_fill(stem, side, digit, True, partly, fainted))
                        found |= {*first, *later}
    return found
