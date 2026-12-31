"""外傷：從「哪一種傷、哪個部位、哪一側」組出代碼。

外傷的代碼很有規律（S61.2 是手指的開放性傷口、第五碼 1 是撕裂傷、第六碼 0 是右手食指），
一個一個去比名稱容易差一根手指或差一側；照官方的規則組出來就不會。組出來的代碼都要在健保署的
清單裡，測試會把每一種組合都查一遍。部位的歸類照官方英文索引（「scratch」看擦傷、「眉毛」看眼瞼）。
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Sequence
from functools import lru_cache
from typing import NamedTuple

from . import emergency, fractures
from .quick import once, rule

#: 一個部位：名稱、哪一側（r、l、空字串是沒寫）、第幾指
Place = tuple[str, str, str]


class Injury(NamedTuple):
    start: int
    end: int                        # 「dog bite」這幾個字在句子裡的位置
    codes: tuple[str, ...]          # 每一處一個
    sure: bool                      # False：要問醫師
    weak: bool                      # 「傷口」「血腫」這種籠統的說法：只有寫在診斷欄才算
    leads: bool                     # 這句話一開頭就在說這個傷（前面頂多是部位）
    placed: bool                    # 有寫部位
    choices: bool = False           # `codes` 是同一處傷的幾種可能，不是好幾處


# ── 部位 ──────────────────────────────────────────────────────────────
_ORDINAL = {"index": "2", "2nd": "2", "second": "2", "middle": "3", "long": "3", "3rd": "3", "third": "3", "ring": "4", "4th": "4", "fourth": "4",
            "little": "5", "small": "5", "pinky": "5", "5th": "5", "fifth": "5", "食": "2", "二": "2", "2": "2", "中": "3", "三": "3", "3": "3",
            "無名": "4", "四": "4", "4": "4", "小": "5", "小拇": "5", "尾": "5", "五": "5", "5": "5"}
_NTH = r"index|middle|long|ring|little|small|2nd|3rd|4th|5th|second|third|fourth|fifth"
_ENGLISH: tuple[tuple[str, str], ...] = (
    ("thumb", r"thumbs?(?: ?tip| pulp)?|(?:1st|first) (?:finger|digit)"),
    ("great", r"(?:great|big|1st|first) toes?|hallux"),
    ("nth", rf"(?:{_NTH}|pinky) ?finger(?:s\b|[ -]?tip)?|(?:{_NTH})(?=(?:\s*(?:,|/|and|&|\+)\s*(?:and\s+)?(?:{_NTH}))+\s+fingers?\b)|pinky"),
    ("nthtoe", r"(?:little|small|pinky|2nd|3rd|4th|5th|second|third|fourth|fifth|lesser) toes?"),
    ("finger", r"finger(?:s\b|[ -]?tips?)?"), ("toe", r"toes?"),
    ("palm", r"palms?|palmar(?: hand| side of hand)?|thenar(?: area)?"), ("handback", r"dorsum of (?:the )?hands?|dorsal hands?|hand dorsum|back of (?:the )?hands?|dorsal aspect of (?:the )?hands?"),
    ("hand", r"hands?|knuckles?"), ("wrist", r"wrists?"), ("forearm", r"(?:fore|lower )arms?"), ("elbow", r"elbows?|antecubital(?: fossa| area)?"),
    ("arm", r"(?:upper )?arms?|upper (?:limbs?|extremit(?:y|ies))"), ("axilla", r"axillae?|armpits?"), ("shoulder", r"shoulders?|scapular?(?: region| area)?"),
    ("foot", r"dors(?:um|al) (?:of )?(?:the )?(?:foot|feet)|(?:foot|feet)(?: dorsum| sole)?|heels?|soles?|plantar(?: foot| area| surface)?|insteps?"),
    ("ankle", r"ankles?|(?:medial |lateral )?malleol(?:us|i)"), ("thigh", r"thighs?"), ("knee", r"knees?|popliteal(?: fossa| area)?"),
    ("leg", r"(?:lower )?legs?|shins?|cal(?:f|ves)|pretibial(?: area| region)?|lower (?:limbs?|extremit(?:y|ies))"), ("hip", r"hips?"),
    ("scalp", r"scalp|occip(?:ut|ital)(?: area| region| scalp)?|vertex|parietal(?: area| region| scalp)"),
    ("eyelid", r"(?:upper |lower )?eye ?lids?|(?:upper|lower) lids?|eye ?brows?|periorbital(?: area| region)?|canthus"),
    ("ear", r"ears?|ear ?lobes?|auricles?|pinnae?|helix"), ("nose", r"nose|nasal(?: tip| ala| bridge| dorsum)?|nostrils?"),
    ("cheek", r"cheeks?"), ("chin", r"chin"), ("forehead", r"forehead"), ("face", r"face|facial(?: area)?|brow|temples?|jaw|mandibular (?:area|region)|zygoma|malar(?: area)?"),
    ("lip", r"(?:upper |lower )?lips?"), ("mouth", r"tongue|oral cavity|oral mucosa|gums?|palate|buccal mucosa"), ("head", r"head"), ("neck", r"neck|nape"),
    ("breast", r"breasts?|nipples?|areola"), ("chest", r"(?:anterior )?chest(?: wall)?"),
    ("lowback", r"lower back|low back|lumbar(?: area| region)?|sacral(?: area| region)?|sacrum|waist"), ("back", r"(?:upper )?back"),
    ("groin", r"groins?|inguinal(?: area| region)?"), ("abdomen", r"abdom(?:en|inal wall)|abdominal(?: area)?|belly|flanks?"), ("buttock", r"buttocks?"),
    ("penis", r"penis|penile(?: shaft)?|glans(?: penis)?|foreskin"), ("scrotum", r"scrotum|scrotal(?: area)?"), ("vulva", r"vulvar?|labi(?:a|um)(?: majora| minora)?"),
)
#: 「罐頭割傷」「菸頭燙傷」「石頭砸傷」的頭不是部位
_THINGS = "石木磚罐斧榔鎯鎚錘槌菸煙龍插骨針枕碼饅芋拳乳龜鋤水鏡箭線接街念鐵釘鑽噴蓮斷源車床"
_CHINESE: tuple[tuple[str, str], ...] = (
    ("thumb", "大?拇指|姆指|第[一1]指"), ("great", "[腳足]?大?[拇姆]趾|大[腳足]趾|[腳足]第?[一1]趾|第[一1]趾|[腳足]大?[拇姆]指|大[腳足]指"),
    ("nthtoe", "[腳足]?第?[二三四五2345][腳足]?趾|[腳足]?小[腳足]?趾|[腳足]小指"), ("toe", "[腳足]趾頭?|[腳足]指頭?|趾頭?"),
    ("nth", "食指|中指|無名指|小拇指|小指|尾指|第?[二三四五2345]指"), ("finger", "手指頭?|指頭|指尖|指腹"),
    ("palm", "手掌心?|掌心|手心"), ("handback", "手背"), ("wrist", "手?腕"), ("elbow", "手?肘"), ("forearm", "前臂|下臂"), ("arm", "上手?臂|手臂|胳膊|臂|上肢"),
    ("axilla", "腋下|腋窩|腋"), ("shoulder", "肩膀|肩胛|肩"), ("ankle", "[腳足]?踝"), ("foot", "(?<![桌椅床架])[腳足](?![踏架])(?:[底背跟掌]|後跟|板)?"), ("thigh", "大腿"), ("knee", "膝蓋?|膕窩"),
    ("leg", "小腿肚?|脛前|脛|下肢|腿"), ("hip", "髖"), ("hand", "(?<![扶把對])手(?![機錶套推術])"), ("scalp", "頭皮|後腦勺?|枕部"), ("eyelid", "[上下]?眼[皮瞼]|眉毛|眉[頭尾骨]?|眼角|眼[周眶]"),
    ("ear", "耳[朵垂廓]?"), ("nose", "鼻[樑翼頭尖]?"), ("cheek", "臉?頰"), ("chin", "下巴|下頷|下顎"), ("forehead", "前?額頭?"), ("face", "臉|顏面|面部|太陽穴|顴骨?"),
    ("lip", "[上下]?嘴?唇"), ("mouth", "舌頭?|口腔|牙齦|嘴巴內?"), ("head", rf"(?<![{_THINGS}])頭"), ("neck", "脖|頸"), ("breast", "乳[房頭暈]"), ("chest", "前?胸口?"),
    ("lowback", "下背|後?腰|薦骨|尾椎"), ("back", "(?<![椅靠刀])(?:上?後?背)"), ("groin", "鼠蹊|腹股溝"), ("abdomen", "腹|肚[子臍皮]?"), ("buttock", "臀|屁股"),
    ("penis", "陰莖|龜頭|包皮"), ("scrotum", "陰囊"), ("vulva", "外陰|陰唇"),
)
_SIDES = {"right": "r", "rt": "r", "r": "r", "右": "r", "left": "l", "lt": "l", "l": "l", "左": "l"}
_SIDE = r"(?<![a-z])(?:right|left|bilateral|both|r['’]?t|l['’]?t|bil|bi-?lat|[rl](?!['’]t))\b\.?(?:\s*(?:side|sided)\b)?"
_PLACE = rule(
    rf"(?P<side>{_SIDE})?[\s'’-]*(?:the )?(?:(?:lateral|medial|anterior|posterior|dorsal(?! hands?\b)|ventral|volar|distal|proximal|inner|outer|mid|middle(?! (?:finger|and|,|/|&))) )*"
    + r"\b(?:" + "|".join(f"(?P<{name}>{said})" for name, said in _ENGLISH) + r")\b"
    + rf"(?:\s*[,，(]?\s*(?P<after>{_SIDE})(?!\s*(?:[a-z0-9]+\s+)?(?:" + "|".join(said for _name, said in _ENGLISH) + r")\b)\)?)?"
    + r"|(?P<cside>雙側?|兩側?|[左右]側?)?(?:" + "|".join(f"(?P<c{name}>{said})" for name, said in _CHINESE) + r")(?:部|側|面|處|子)*(?:\s*[(,，]?\s*(?P<cafter>[左右雙])側?(?![\u4e00-\u9fff])\)?)?", re.I)
_SIDE_ONLY = rule(rf"\s*[,，(]\s*({_SIDE}|[左右雙]側?)\s*(?=[,，;；.()（）]|$)", re.I)
_SIDED = frozenset("thumb great nth nthtoe finger toe palm handback hand wrist forearm elbow arm axilla shoulder foot ankle thigh knee leg hip eyelid ear cheek breast chest back buttock".split())
#: 部位和部位中間、部位和傷中間可以有的字
_JOIN = rule(r"(?:\s|[,，、;/&+()（）:：.\-]|\band\b|\bwith\b|\bas well as\b|及|和|與|跟|以及)*", re.I)
_OF = rule(r"\s*of\s*(?:the |his |her )?\s*", re.I)
_DORSUM = rule(r"\b(?:dorsum|dorsal (?:side|aspect|surface|part)) of\s*(?:the )?\s*$", re.I)
_SPLITS = rule(r"\band\b|&|\+|、|及|和|與", re.I)
_FILL = rule(
    r"(?:\s|[,，、;/&+()（）:：.~\-]|\b(?:imp(?:ression)?|dx|assessment|diagnosis)(?=\s*[:：])|診斷(?=[:：])|\bby (?:an? |the )?(?:[a-z]+ ){0,2}[a-z]+(?=\s*[,，]|\s+(?:on|over|at|in)\b)|\b(?:over|on|at|of|in|to|the|his|her|a|an|and|with|wounds?|injur(?:y|ies)|sites?|areas?|regions?|skin|multiple|several|small|deep|superficial|mild|infected|fresh|new|acute|recent"
    r"|traumatic|trauma|due to|after|by|from|own|stray|about|today|yesterday|this morning|last night|ago|since|for|days?|hours?|hrs?|weeks?|wks?|sized?|long|length|stepped|s/p|status post|suture[ds]?|repair(?:ed)?|car accident|traffic accident|fall(?:en)?(?: down)?|falling"
    r"|cm|mm|x|pain|tissue|necrosis|gangrene|bleeding|blisters?|bullae?|vesicles?|(?:1st|2nd|3rd|first|second|third|deep second|superficial second)[- ]degree|partial[- ]thickness|full[- ]thickness|hot water|hot oil|hot soup|hot|oil|boiling water|motorcycle|exhaust pipe|knife|glass)\b"
    r"|\d+(?:[./*x×]\d+)*\s*(?:cm|mm|%(?:\s*(?:TBSA|BSA))?)?|公分|公釐|天前?|日前?|小時前?|週前?|周前?|昨天|昨日|今天|今早|剛剛?|被|遭|的|及|和|與|跟|以及|到|在|於|處|多處|多發性?|有|因|外傷性?|傷口|受傷|不慎|不小心|車禍|跌倒|摔倒|摔車|撞到|[淺深]?[一二三123]度|水泡|水疱|感染|熱水|熱湯|熱油|鍋子|排氣管|刀子?|玻璃|約|縫合?|[指趾]甲?)*", re.I)


def _side(text: str | None) -> str:
    text = re.sub(r"[.\s'’側]|sided?$", "", (text or "").lower())
    return _SIDES.get(text, "b" if text else "")


class _Site(NamedTuple):
    start: int
    end: int
    name: str
    side: str
    digit: str


@once
def _sites(clause: str) -> Sequence[_Site]:
    """句子裡的部位；「左手拇指」只算拇指，「right hand and forearm」兩處都是右邊。"""
    found: list[_Site] = []
    for m in _PLACE.finditer(clause):
        name = next(key for key, value in m.groupdict().items() if value and key not in ("side", "after", "cside", "cafter"))
        said = m[name]
        chinese = name[0] == "c" and name[1:] in dict(_CHINESE) and name not in dict(_ENGLISH) or said[0] > "\u4e00"
        name = name[1:] if chinese else name
        side, digit = _side(m["side"] or m["cside"] or m["after"] or m["cafter"]), ""
        if name in ("nth", "nthtoe"):
            word = re.sub(r"[\s-]*(?:fingers?|toes?|tips?).*|[指趾腳足第]", "", said.lower()).strip() or said
            digit = _ORDINAL.get(word, "")
            name = "finger" if name == "nth" else "toe"
        start = m.end() - len(m[0].lstrip(" \t'’-"))
        site = _Site(start, m.end(), name, side if name in _SIDED else "", digit)
        between = clause[found[-1].end:site.start] if found else ""
        if found and _JOIN.fullmatch(between):
            before = found[-1]
            if not side and before.side and name in _SIDED:
                site = site._replace(side=before.side)
            if (before.name in ("hand", "palm") and name in ("thumb", "finger") or before.name == "foot" and name in ("great", "toe")) and not _SPLITS.search(between) and (not side or side == before.side):
                found.pop()
                site = site._replace(start=before.start)
        elif found and _OF.fullmatch(between) and site.name not in ("back", "chest", "abdomen"):        # 「index finger of L hand」「back of right hand」：說的是同一處
            part = found.pop()
            name = {"hand": "handback", "foot": "foot"}.get(site.name, site.name) if part.name == "back" else part.name if part.name in _SIDED else site.name
            site = _Site(part.start, site.end, name, (site.side or part.side) if name in _SIDED else "", part.digit if part.name != "back" else site.digit)
        elif site.name == "hand" and (dorsum := _DORSUM.search(clause, 0, site.start)):
            site = site._replace(start=dorsum.start(), name="handback")
        found.append(site)
    return found


def places_in(clause: str) -> list[tuple[str, str]]:
    """句子裡的部位和左右。"""
    return [(site.name, site.side) for site in _sites(clause)]


# ── 代碼 ──────────────────────────────────────────────────────────────
def _whole(code: str) -> str:
    """補滿到第七碼「A」（這一次受傷的治療中）。"""
    return f"{code[:3]}.{code[3:].ljust(3, 'X')}A"


_HAND = {"palm": "hand", "handback": "hand", "axilla": "arm", "groin": "abdomen", "chin": "face", "forehead": "face"}
_N = {"r": "1", "l": "2", "": "9"}
_ZERO = {"r": "1", "l": "2", "": "0"}


def _nth(side: str, digit: str) -> str:
    """右手食指 0、左手食指 1、右手中指 2……沒寫哪一側 8、沒寫哪一指 9。"""
    return "9" if not digit else "8" if not side else str((int(digit) - 2) * 2 + (side == "l"))


def _toe(name: str, side: str) -> str:
    return {"r": "1", "l": "2", "": "3"}[side] if name == "great" else {"r": "4", "l": "5", "": "6"}[side]


#: 皮膚表面的傷：第五碼是哪一種（1 擦傷、2 水泡、5 異物、6 蟲咬），最後一碼是哪一側
_SURFACE = {"scalp": "S000#", "eyelid": "S002#n", "nose": "S003#", "ear": "S004#n", "lip": "S005#1", "mouth": "S005#2", "cheek": "S008#", "face": "S008#", "head": "S009#",
            "neck": "S109#", "breast": "S201#n", "chest": "S203#n", "back": "S204#n", "lowback": "S308#0", "buttock": "S308#0", "abdomen": "S308#1", "penis": "S308#2",
            "scrotum": "S308#3", "vulva": "S308#4", "shoulder": "S402#n", "arm": "S408#n", "elbow": "S503#n", "forearm": "S508#n", "thumb": "S603#n", "finger": "S604#f",
            "hand": "S605#n", "wrist": "S608#n", "hip": "S702#n", "thigh": "S703#n", "knee": "S802#n", "leg": "S808#n", "great": "S904#t", "toe": "S904#t", "ankle": "S905#n", "foot": "S908#n"}
_CONTUSION = {"scalp": "S0003", "eyelid": "S001z", "nose": "S0033", "ear": "S0043n", "lip": "S00531", "mouth": "S00532", "cheek": "S0083", "face": "S0083", "head": "S0093", "neck": "S1093",
              "breast": "S200z", "chest": "S2021n", "back": "S2022n", "lowback": "S300", "buttock": "S300", "abdomen": "S301", "penis": "S3021", "scrotum": "S3022", "vulva": "S3023",
              "shoulder": "S4001n", "arm": "S4002n", "elbow": "S500z", "forearm": "S501z", "thumb": "S6001n", "hand": "S6022n", "wrist": "S6021n", "hip": "S700z", "thigh": "S701z",
              "knee": "S800z", "leg": "S801z", "great": "S9011n", "toe": "S9012n", "ankle": "S900z", "foot": "S903z"}
#: 開放性傷口：第五碼 0 沒說明、1 撕裂傷、2 撕裂傷有異物、3 穿刺傷、4 穿刺傷有異物、5 咬傷
_WOUND = {"scalp": "S010#", "eyelid": "S011#n", "nose": "S012#", "ear": "S013#n", "cheek": "S014#n", "lip": "S015#1", "mouth": "S015#2", "face": "S018#", "head": "S019#", "neck": "S119#",
          "breast": "S210#n", "chest": "S211#n", "back": "S212#n", "lowback": "S310#0", "abdomen": "S311#9", "penis": "S312#", "scrotum": "S313#", "vulva": "S314#", "shoulder": "S410#n",
          "arm": "S411#n", "elbow": "S510#n", "forearm": "S518#n", "thumb": "S610#n", "finger": "S612#f", "hand": "S614#n", "wrist": "S615#n", "hip": "S710#n", "thigh": "S711#n",
          "knee": "S810#n", "leg": "S818#n", "ankle": "S910#n", "great": "S911#t", "toe": "S911#t", "foot": "S913#n"}
_CRUSH = {"scalp": "S078", "ear": "S070", "nose": "S070", "cheek": "S070", "lip": "S070", "face": "S070", "head": "S079", "neck": "S179", "chest": "S280", "back": "S280", "lowback": "S381", "buttock": "S381",
          "abdomen": "S381", "penis": "S3801", "scrotum": "S3802", "vulva": "S3803", "shoulder": "S47n", "arm": "S47n", "elbow": "S570z", "forearm": "S578z", "thumb": "S670z",
          "hand": "S672z", "wrist": "S673z", "hip": "S770z", "thigh": "S771z", "knee": "S870z", "leg": "S878z", "ankle": "S970z", "great": "S9711n", "toe": "S9712n", "foot": "S978z"}
#: 燙傷：# 是度數
_BURN = {"head": "T20#0", "ear": "T20#1n", "lip": "T20#2", "chin": "T20#3", "nose": "T20#4", "scalp": "T20#5", "forehead": "T20#6", "cheek": "T20#6", "face": "T20#0", "neck": "T20#7", "chest": "T21#1", "breast": "T21#1",
         "abdomen": "T21#2", "groin": "T21#2", "back": "T21#4", "upback": "T21#3", "lowback": "T21#4", "buttock": "T21#5", "penis": "T21#6", "scrotum": "T21#6", "vulva": "T21#7", "forearm": "T22#1n",
         "elbow": "T22#2n", "arm": "T22#3n", "axilla": "T22#4n", "shoulder": "T22#5n", "hand": "T23#0n", "thumb": "T23#1n", "finger": "T23#2n", "palm": "T23#5n", "handback": "T23#6n", "wrist": "T23#7n",
         "thigh": "T24#1n", "hip": "T24#1n", "knee": "T24#2n", "leg": "T24#3n", "ankle": "T25#1n", "foot": "T25#2n", "great": "T25#3n", "toe": "T25#3n"}
_FROST = {"ear": "T3301n", "nose": "T3302", "cheek": "T3309", "face": "T3309", "head": "T3309", "neck": "T331", "chest": "T332", "abdomen": "T333", "arm": "T334z", "wrist": "T3351n", "hand": "T3352n",
          "thumb": "T3353n", "finger": "T3353n", "hip": "T336z", "thigh": "T336z", "knee": "T337z", "leg": "T337z", "ankle": "T3381n", "foot": "T3382n", "great": "T3383n", "toe": "T3383n"}
_SPRAIN = {"shoulder": "S4340n", "elbow": "S5340n", "wrist": "S6350n", "thumb": "S6360n", "finger": "S6361f", "hip": "S7310n", "knee": "S839z", "ankle": "S9340n", "foot": "S9360n", "neck": "S139", "lowback": "S335"}


def _fill(shape: str, name: str, side: str, digit: str, kind: str = "") -> str:
    return _whole(shape.replace("#", kind).replace("n", _N[side]).replace("z", _ZERO[side]).replace("f", _nth(side, digit)).replace("t", _toe(name, side)))


def _surface(name: str, side: str, digit: str, kind: str) -> str:
    return _fill(shape, name, side, digit, kind) if (shape := _SURFACE.get(_HAND.get(name, name))) else ""


def _bruise(name: str, side: str, digit: str, nail: bool = False) -> str:
    if name == "finger":
        return _whole(f"S60{'1' if nail else '0'}{digit}{_N[side]}" if digit else "S6010" if nail else "S6000")
    if nail:
        return _whole({"thumb": "S6011", "great": "S9021", "toe": "S9022"}[name] + _N[side]) if name in ("thumb", "great", "toe") else ""
    return _fill(shape, name, side, digit) if (shape := _CONTUSION.get(_HAND.get(name, name))) else ""


def _wound(name: str, side: str, digit: str, kind: str, nail: bool = False) -> str:
    name = _HAND.get(name, name)
    if name == "buttock":                                   # 臀部的順序和別的部位不同：沒說明的是 9
        return _whole("S318" + {"r": "1", "l": "2", "": "0"}[side] + (kind if kind != "0" else "9"))
    if not (shape := _WOUND.get(name)):
        return ""
    if nail and name in ("thumb", "finger", "great", "toe"):
        shape = {"thumb": "S611#n", "finger": "S613#f"}.get(name, "S912#t")
    return _fill(shape, name, side, digit, kind)


def _crush(name: str, side: str, digit: str) -> str:
    if name == "finger":
        return _whole(f"S6719{_nth(side, digit)}" if digit else "S6710")
    return _fill(shape, name, side, digit) if (shape := _CRUSH.get(_HAND.get(name, name))) else ""


def _burnt(name: str, side: str, digit: str, degree: str, chemical: bool) -> str:
    if name == "eyelid":
        return _whole(f"T26{'5' if chemical else '0'}{_ZERO[side]}")
    return _fill(shape, name, side, digit, str(int(degree) + 4 * chemical)) if (shape := _BURN.get(name)) else ""


def _sprained(name: str, side: str, digit: str) -> str:
    if name == "toe":
        return _whole(f"S9350{ {'r': '4', 'l': '5', '': '6'}[side]}")
    if name == "great":
        return _whole(f"S9350{ {'r': '1', 'l': '2', '': '3'}[side]}")
    if name == "hand":
        return _whole(f"S639{_ZERO[side]}")
    return _fill(shape, name, side, digit) if (shape := _SPRAIN.get(name)) else ""


# ── 哪一種傷 ──────────────────────────────────────────────────────────
_BEAST = r"dog|cat|human|animal|rat|mouse|monkey|hamster|rabbit|squirrel|pig|horse|puppy|kitten"
_CBEAST = "[狗犬貓鼠猴兔豬馬]|動物|老鼠|猴子|人"
_BUG = r"insect|mosquito|bug|bed ?bug|flea|tick|ant|gnat|midge"
_CBUG = "蚊蟲|蚊子?|昆蟲|小?蟲子?|跳蚤|床蝨|壁蝨|蜱蟲?|螞蟻|小黑蚊|不明蟲"
_DEGREE = r"(?:(?:superficial|deep)[ -])?(?:1st|2nd|3rd|first|second|third|i{1,3}|[123])[- ]?(?:degree|deg\.?|°)|(?:superficial |deep )?partial[- ]thickness|full[- ]thickness|[淺深]?[一二三123]度"
_BURNS = (r"(?:(?:scald|thermal|contact|friction|electric(?:al)?|flame|steam|hot (?:water|oil|soup)|chemical|acid|alkali(?:ne)?|laser) )*burns?(?: (?:wounds?|injur(?:y|ies)))?|scalds?(?: (?:wounds?|injur(?:y|ies)))?"
          "|(?:化學性?|強酸|強鹼|酸性?|鹼性?|接觸性?|摩擦性?|電擊?)?(?:燒燙傷|燙傷|燒傷|灼傷)")
_KINDS: tuple[tuple[str, str], ...] = (
    ("skip", rf"(?:{_BUG}|arthropod|dog|cat|spider) bites? (?:reactions?|dermatitis|hypersensitivity|allergy|granuloma|fever|eruption|papules?)|cat[- ]scratch (?:disease|fever)|splinter h(?:a?emorrhages?)|貓抓(?:病|熱)|(?:叮咬|蟲咬)(?:性)?(?:反應|皮膚炎|過敏|丘疹|蕁麻疹)"
             r"|(?:post|old|healed)[- ]?(?:traumatic |surgical |burn )?scars?|(?:lacerations?|burns?|scalds?|abrasions?|bites?|wounds?|trauma(?:tic)?) (?:\w+ )?(?:scars?|keloids?|contractures?|prevention|risk)|(?:燒?[燙燒灼割擦裂咬外]傷)後?(?:性)?(?:疤|瘢|蟹足腫|色素)|sun ?burns?|wind ?burns?|heart ?burn|razor burn|曬傷"
             r"|(?:corneal?|conjunctival?|tendons?|nerves?|muscles?|liver|splenic|spleen|cervical spine|cervix|vaginal|perineal|rectal|lung|pulmonary|cerebral|brain|myocardial|cardiac|renal|kidney|eyeball|bone|dental|tooth|venous|lumbar|arterial) (?:abrasions?|lacerations?|contusions?|punctures?|burns?|hematomas?|injur(?:y|ies))"
             r"|(?:subdural|epidural|intracerebral|intracranial|retroperitoneal|post-?op(?:erative)?|surgical|wound|spinal|auricular|septal|perianal|muscle|rectus|psoas|vulvar|breast|penile) h(?:a?ematomas?)|(?:硬腦膜[上下]|顱內|腦內|後腹腔|術後|耳廓|鼻中隔)血腫"
             r"|(?:lacerations?|contusions?|injur(?:y|ies)) (?:of|to) (?:the )?(?:\w+ )?(?:tendons?|nerves?|cornea|liver|spleen|muscles?|arter(?:y|ies)|cervix|perineum|kidney|lungs?|brain|vagina|ligaments?)|(?:角膜|結膜)(?:擦傷|裂傷|灼傷)"),
    ("nibble", rf"superficial (?:(?:{_BEAST}) )?bites?(?: (?:wounds?|marks?|injur(?:y|ies)))?|bite marks?|淺層?咬傷"),
    ("ray", r"sting ?ray (?:stings?|injur(?:y|ies)|wounds?)|(?:stung|hurt) by (?:a )?sting ?ray|[魟紅]魚(?:[螫叮刺咬]傷?|刺到)"), ("fish", r"(?:scorpion|lion|stone|cat) ?fish (?:stings?|injur(?:y|ies))|(?:獅子魚|石狗公|石頭魚|臭肚魚|鯰魚)(?:[螫叮刺咬]傷?|刺到)"),
    ("sea", r"(?:stung|bitten) by (?:an? )?(?:unknown |unidentified )?(?:sea|marine) (?:creature|animal|urchin)|(?:sea urchin|marine animal|coral) (?:stings?|injur(?:y|ies)|spines?)|(?:海膽|珊瑚|海葵)(?:[螫叮刺咬割]傷?|刺到)"),
    ("caterpillar", r"caterpillar (?:stings?|bites?)|毛毛?蟲(?:[螫叮刺咬]傷?|碰到)"),
    ("bee", r"(?:honey ?)?bee (?:stings?|bites?)|(?:stung|bitten) by (?:a |an )?(?:honey ?)?bees?|蜜蜂(?:叮咬|螫咬|[螫叮刺咬])(?:傷|到)?"), ("wasp", r"(?:wasp|yellow ?jacket) (?:stings?|bites?)|(?:stung|bitten) by (?:a |an )?wasps?|[黃胡]蜂(?:叮咬|螫咬|[螫叮刺咬])(?:傷|到)?"),
    ("hornet", r"hornet (?:stings?|bites?)|(?:stung|bitten) by (?:a |an )?hornets?|虎頭蜂(?:叮咬|螫咬|[螫叮刺咬])(?:傷|到)?"), ("somebee", "蜂(?:叮咬|螫咬|[螫叮刺])(?:傷|到)?"),
    ("jellyfish", r"jelly ?fish (?:stings?|dermatitis|injur(?:y|ies))|(?:stung|bitten) by (?:a )?jelly ?fish|水母(?:[螫叮刺咬]傷?|皮膚炎|灼傷)"), ("centipede", r"centipede (?:bites?|stings?)|bitten by (?:a )?centipede|蜈蚣[咬螫叮]傷?"),
    ("spider", r"spider bites?|bitten by (?:a )?spider|蜘蛛咬傷?"), ("scorpion", r"scorpion (?:stings?|bites?)|蠍子?[螫叮咬]傷?"), ("fireant", r"fire ant (?:bites?|stings?)|(?:紅火蟻|火蟻)(?:叮咬|螫咬|[咬螫叮])傷?"),
    ("snake", r"snake ?bites?|bitten by (?:a )?snake|(?:毒?蛇|青竹絲|龜殼花|雨傘節|眼鏡蛇)咬傷?"),
    ("insect", rf"(?:multiple )?(?:{_BUG}) ?(?:bites?|stings?)(?: wounds?)?|(?:bitten|stung) by (?:an? )?(?:{_BUG})s?|(?:{_CBUG})(?:叮咬|咬叮|叮|咬)(?:傷|到)?"),
    ("bite", rf"(?:infected )?(?:{_BEAST})(?:'s)? bites?(?: (?:wounds?|injur(?:y|ies)))?|(?:bitten|bit) by (?:an? |his |her |own |stray |the )*(?:{_BEAST})|bite (?:wounds?|injur(?:y|ies))|(?:{_CBEAST})(?:咬|啃)(?:傷口?|到)?|咬傷"),
    ("scratch", rf"(?:{_BEAST})(?:'s)? (?:scratch(?:es)?|claw)(?: (?:wounds?|injur(?:y|ies)|marks?))?|scratched by (?:an? |his |her |own )*(?:{_BEAST})|scratch (?:wounds?|injur(?:y|ies))|(?:{_CBEAST})?抓傷|^\s*(?:\d+[.)]\s*)?scratch(?:es)?(?=\s*(?:,|over|on|$))"),
    ("nailbruise", r"(?:traumatic )?subungual h(?:a?ematomas?|a?emorrhages?)|(?:外傷性)?甲下(?:血腫|出血|瘀血|瘀青)"), ("nailtorn", r"traumatic (?:avulsion of (?:the )?nail|nail avulsion|nail loss)|nail avulsion injury|指甲(?:掀起|掀開|撕脫傷?|被?掀掉)"),
    ("nailhurt", r"(?:nail|nail bed) (?:trauma|injury)|(?:trauma|injury) (?:of|to) (?:the )?nails?|avulsion of (?:the )?nails?|[指趾]甲(?:外傷|受傷|撞傷)"),
    ("burn", rf"(?:(?:{_DEGREE}) ?)?(?:of )?(?:{_BURNS})(?:\s*[,，(]?\s*(?:{_DEGREE}))?"),
    ("frost", r"frost ?bites?|(?<!似)凍傷"),
    ("both", "擦挫傷|挫擦傷"),
    ("puncture", r"(?:puncture|stab|prick(?:ing)?)(?: (?:wounds?|injur(?:y|ies)))|(?:nail|thorn|needle|fish ?bone|pin) ?(?:pricks?|puncture)(?: (?:wounds?|injur(?:y|ies)))?|needle[- ]?stick(?: injur(?:y|ies))?|stepp(?:ed|ing) on (?:an? )?(?:rusty |iron )?(?:nail|needle|glass|thorn)"
                 "|穿刺傷|(?<!蜂)(?<!母)(?<!膽)(?:鐵?釘子?|針頭?|魚刺|木頭|竹籤)?刺傷|(?:鐵?釘子?|針頭?)?扎傷|戳傷|針扎|踩到(?:生鏽)?(?:的)?(?:鐵?釘子?|針|玻璃)"),
    ("lac", r"lacerat(?:ions?|ed)(?: (?:wounds?|injur(?:y|ies)))?|(?:cut(?:ting)?|incised|chop(?:ping)?|sharp|torn) (?:wounds?|injur(?:y|ies))|skin tears?(?: (?:wounds?|injur(?:y|ies)))?|(?:knife|glass|paper) cuts?|(?:was |got )?cut (?:by|with) (?:an? |the )?(?:broken )?(?:glass|knife|paper|blade|can|metal|razor|scissors?|cutter)|(?-i:\bL/W\b)|(?:挫|撕|割|銳器|刀)?裂傷(?:口)?|切?割傷|切傷|[刀砍鋸]傷|皮膚撕裂"),
    ("scalped", r"(?:traumatic )?(?:scalp avulsion|avulsion of (?:the )?scalp)|頭皮撕脫傷?"),
    ("blackeye", r"black eyes?|[眼]?眶(?:瘀青|瘀血|挫傷)"),
    ("open", r"open wounds?|traumatic wounds?|trauma wounds?|(?:traumatic )?(?:skin |soft tissue )?avulsion (?:wounds?|injur(?:y|ies))|degloving(?: (?:wounds?|injur(?:y|ies)))?|開放性傷口|外傷性?傷口|撕脫傷|脫套傷"),
    ("abrasion", r"(?-i:\bA/W\b)|(?:friction )?abrasions?(?: (?:wounds?|injur(?:y|ies)))?|abra(?:ded|sion) wounds?|graze[sd]?(?: wounds?)?|road rash|[擦磨]傷|磨破皮|擦破皮"),
    ("contusion", r"contus(?:ions?|ed)(?: (?:wounds?|injur(?:y|ies)))?|鈍?挫傷|瘀傷|撞傷"), ("bruise", "bruises?|瘀青|烏青"),
    ("hematoma", r"(?:traumatic |subcutaneous )?h(?:a?ematomas?)|(?:外傷性?|皮下)?血腫"),
    ("blister", r"(?:friction|traumatic|blood) (?:blisters?|bullae?)|(?:摩擦|外傷)性?(?:後|到)?起?(?:水泡|水疱)|磨[出到破]*起?(?:水泡|水疱|血泡|血疱)|血泡|血疱"),
    ("splinter", r"(?:wood(?:en)? |glass |thorn |bamboo )?splinters?(?: injur(?:y|ies))?|(?:superficial )?foreign bod(?:y|ies) (?:in|of|under) (?:the )?skin|(?:superficial|skin|subcutaneous|glass|wood(?:en)?|metal|thorn) (?:foreign bod(?:y|ies)|FBs?)|[木竹]刺|皮膚異物|皮下異物|玻璃碎片"),
    ("foreign", r"foreign bod(?:y|ies)(?! (?:granuloma|reaction|sensation|giant|type|response|removal))"),
    ("crush", r"crush(?:ing|ed)?(?: (?:wounds?|injur(?:y|ies)))|[壓輾]砸傷|夾傷|砸傷|[輾擠]壓(?:性損)?傷"), ("machine", "(?:機器|機械|車[輛門]?|重物|門|鐵[板捲]門?|輪胎)(?:壓|夾)傷"), ("pressed", "壓傷"),
    ("sprain", r"sprain(?:s|ed)?|扭傷|扭到"),
    ("wound", r"(?<!surgical )(?<!op )(?<!operation )(?<!chronic )(?<!the )wounds?(?! (?:care|dressing|dehiscence|infection|healing|irrigation|exploration|culture|check|clean|closure|debridement|repair|edge|bed|base|disruption|pain|ok|clear|stable|fu|f/u))|(?<!手術)(?<!術後)傷口(?!照|護|感染|癒|換|處理|裂開|清潔|拆線|復原|痛|乾)"),
    ("hurt", r"(?:blunt )?(?:trauma|injury)(?= (?:of|to|over|on)\b)|外傷(?!後|性)"),
)
_HEAD = rule("|".join(f"(?P<{name}>(?<![a-z])(?:{said})(?![a-z]))" for name, said in _KINDS), re.I)
_WHOSE = rule(r"([A-Za-z]+)[ -]+$")
_PLAIN_INJURY = frozenset("a an and at blunt by due finger foot for from hand head knee left minor of old right skin sport sports sustained the tissue to toe traumatic with work".split())
_WEAK = frozenset(("wound", "hurt", "hematoma", "nailhurt", "foreign", "bruise", "somebee"))
#: 沒寫部位：「未明示部位」「未明示的多處」
NOWHERE = ("T14.8XXA", "T07.XXXA", "T30.0", "T30.4")
_NUMBERED = rule(r"(\w\s*[:：])(\s*1[.)][^\n;；]*)")
_VENOM = {"bee": "T63.441A", "wasp": "T63.461A", "hornet": "T63.451A", "jellyfish": "T63.621A", "centipede": "T63.411A", "spider": "T63.301A", "scorpion": "T63.2X1A", "fireant": "T63.421A",
          "ray": "T63.511A", "fish": "T63.591A", "caterpillar": "T63.431A"}
_WITH_BODY = rule(r"(?<!no )(?<!without )(?:with|retained|\+|有|併|留有)\s*(?:an? |retained |glass |wood(?:en)? )*(?:foreign bod(?:y|ies)|FB\b|異物)", re.I)
_WITH_ONE = rule(r"\b(?:with|without|no)\s*(?:(?:an?|retained|glass) )*$|[有無併]\s*$", re.I)       # 「laceration with foreign body」：是撕裂傷的一部分
_WITH_NAIL = rule(r"(?<!no )(?<!without )(?:with|and|,|involving|\+|併|合併|傷及|及)\s*(?:the )?(?:damage (?:to|of) (?:the )?nail|nail(?: bed)? (?:damage|injury|avulsion|involvement|loss|laceration)|nail bed|指甲(?:損傷|受損|脫落|斷裂|受傷)|甲床)|\bnail ?bed (?:laceration|wound|cut)|甲床撕裂", re.I)
_TRAUMA = rule(r"trauma|fall|fell|accident|\bhit\b|contus|injur|外傷|跌|摔|撞|車禍|打到|受傷", re.I)
_REPAIRED = rule(r"(?:s/p|status post|post|after)\s*(?:\w+ ){0,3}(?:repair|sutur\w+|closure)|(?:suture|stitch(?:es)?) (?:removal|removed)|removal of (?:sutures|stitches)|\bold\b|healed|縫合?(?:術)?後|縫過|拆線|舊", re.I)
#: 「keloid after laceration」：傷是以前的，現在看的是疤
_SCARRED = rule(r"keloid|\bscars?\b|\bPIH\b|pigment|疤|瘢|蟹足腫|色素", re.I)
_LATER = rule(r"(?:傷|到|咬|叮|螫)?\s*後|\s*[- ]?(?:induced|related)|\s*(?:scars?|keloids?)", re.I)
_AFTER = rule(r"(?:after|post|from|due to|following|secondary to|since)[- ]?\s*(?:\w+ )?$", re.I)
#: 切片、切除、雷射、引流：後面說的傷口是手術的
_PROCEDURE = rule(r"biopsy|excision|excised|laser|cryo|surgery|surgical|operation|\bop\b|curettage|I ?& ?D|incision|debridement|\bED&?C\b|切除|切片|手術|開刀|雷射|冷凍|電燒|引流|清創", re.I)
_LEFT_BY = rule(r"(?:keloids?|scars?|scarring|PIH|pigmentation|milia|alopecia|fibrosis|疤|瘢|蟹足腫|色素沉[著澱])[^;；]{0,20}(?:after|post|from|due to|following|secondary to|since|因|於)\s*(?:\w+ )?$", re.I)
_CHEMICAL = rule("chemical|acid|alkali|化學|[酸鹼]", re.I)
_ACIDS = r"(?:strong |concentrated |sul(?:f|ph)uric |hydrochloric |hydrofluoric |nitric |trichloroacetic )"
_MEDICINE = rule(r"(?:fusidic|hyaluronic|tranexamic|folic|azelaic|retinoic|ascorbic)\s+$", re.I)
#: 寫在「灼傷」前面的；fusidic acid、夫西地酸是擦的藥
_CORROSIVE_AHEAD = rule(rf"(?:\b(?:chemical|alkali(?:ne)?|caustic)|(?:^|[^A-Za-z\s]\s*|{_ACIDS})acid|化學性?|(?<![一-鿿])[酸鹼]性?|強[酸鹼]性?|[硫鹽硝]酸)\s*$", re.I)
_CORROSIVE = rule(rf"\b(?:by|with|from) (?:an? |the )?{_ACIDS}*(?:acid|alkali|bleach|chemicals?)\b|強[酸鹼]|[硫鹽硝]酸|氫氧化|化學藥|漂白水", re.I)
#: 很久以前的傷，不是這次的
_AGO = r"(?:\d+|one|two|three|four|five|six|ten|many|several|some|[一二兩三四五六七八九十幾數多]+)\+?"
_ONCE_BEFORE = rule(rf"(?:\b(?:h/o|hx of|history of|previous|prior|remote|childhood|last year|{_AGO}\s*(?:years?|yrs?)\s*(?:ago|before)\b)|去年|[早前]年|年前|小時候|兒時|幼時|幼年|以前|曾經?)[^,，;；。:：]{{0,20}}$", re.I)
_ONCE_AFTER = rule(rf"[\s,，(（]*(?:about |since |in |during |as |at |於|在)?(?:(?:a )?child(?:hood)?\b|young\b|last year|{_AGO}\s*(?:years?|yrs?|y)\s*(?:ago|before)|{_AGO}\s*年前|去年|前年|小時候|兒時)", re.I)
_LATELY = rule(r"(?:days?|hours?|hrs?|weeks?|wks?|mins?|minutes?)\s*ago|today|yesterday|last night|this (?:morning|week)|[天日週周時]前|小時前|昨|今[天早日]|剛", re.I)
_YEAR = rule(r"(?<![\d/.\-])((?:19|20)\d\d)(?![\d/.\-]|\s*(?:ml|mg|cc|g|u|iu|元)\b)", re.I)
_BLISTERED = rule(r"(?<!no )(?<!without )(?:with|\+|,|and|併|有|起|及)\s*(?:multiple |tense |large |small )?(?:blisters?|bullae?|vesicles?|水[泡疱])", re.I)
_MANY = rule(r"multiple|several|多處|多發|全身", re.I)
_NOT_THERE = rule(r"\b(?:except|excluding|spar(?:ed|ing)|no|not|without)\b|除了|以外|非", re.I)


def _degree(text: str) -> str:
    text = text.lower()
    if re.search(r"3rd|third|full|\biii\b|三度|3 ?度|\b3[- ]?deg|3°", text):
        return "3"
    if re.search(r"2nd|second|partial|\bii\b|二度|2 ?度|\b2[- ]?deg|2°", text):
        return "2"
    return "1" if re.search(r"1st|first|\bi[- ]?deg|一度|1 ?度|\b1[- ]?deg|1°", text) else ""


def _each(sites: Sequence[_Site]) -> Iterator[Place]:
    for site in sites:
        for side in ("r", "l") if site.side == "b" else (site.side,):
            yield site.name, side, site.digit


def _chain(clause: str, sites: Sequence[_Site], at: int, stop: int) -> list[_Site]:
    """從 `at` 往後，中間只隔著「over the」「2 cm」這類字的部位。"""
    found: list[_Site] = []
    for site in sites:
        if site.start < at or site.end > stop:
            continue
        gap = _FILL.match(clause, at, site.start)
        if not gap or gap.end() != site.start:
            break
        found.append(site)
        at = site.end
    return found


def _before(clause: str, sites: Sequence[_Site], at: int, stop: int) -> list[_Site]:
    """緊接在傷前面的部位（「left knee and right elbow abrasion」），從 `stop` 之後算。"""
    found: list[_Site] = []
    for site in reversed(sites):
        if site.end > at or site.start < stop:
            continue
        gap = _FILL.match(clause, site.end, at) if not found else _JOIN.match(clause, site.end, at)
        if not gap or gap.end() != at:
            break
        found.insert(0, site)
        at = site.start
    return found


#: 寫快好了的
_NEARLY_WELL = rule(r"\bheal(?:ing|ed) well\b|nearly healed|\bburns?\b[^\n;]{0,40}\bimproving\b|癒合(?:良好|中)|快(?:要)?好了|(?<!not )(?<!un)(?<!non-)(?<!no )(?:\bre-?)?\bepithelial?i[sz]ed\b|\bgraft (?:(?:well|good) )?tak(?:e|en)\b|\bs/p (?:debridement (?:and|\+|&) )?[SF]TSG\b[^\n;；]{0,16}(?:\d\s*(?:wks?|weeks?|M\b|months?)|POD)|植皮後[^\n]{0,4}\d", re.I)


@once
def _nearly_well(text: str) -> bool:
    """整份病歷有沒有寫快好了。每一句話都會問，一份病歷只看一次。"""
    return bool(_NEARLY_WELL.search(text))


@once
def find(clause: str, story: fractures.Story = fractures.NOW) -> Sequence[Injury]:
    """一句話裡的外傷，照順序。骨折、脫位、斷裂、顱內傷害看 `fractures`，中毒、異物看 `emergency`；同一段字以它們為準。"""
    deep: list[Injury] = []
    for one in sorted((*fractures.find(clause, story), *emergency.find(clause, story)), key=lambda one: (one.start - one.end, one.start)):
        if not any(one.start < other.end and other.start < one.end for other in deep):
            leads = not _FILL.sub("", re.sub(rf"^[\s\d.#*•:：()]+|{_SIDE}", "", clause[:one.start], flags=re.I), count=1).strip(" #*•:：,，.")
            deep.append(Injury(one.start, one.end, one.codes, one.sure and bool(one.codes), not one.codes, leads, True, one.choices))
    turn = again if story.visit == "D" else str
    if turn is again and _nearly_well(story.text):                       # 燙傷還在換藥是 A，寫快好了才是 D
        turn = _healing
    sewn = bool(_REPAIRED.search(clause)) and (story.emergency or story.visit == "D" and fractures.mending(story.text))                # 「s/p suture」來拆線：說的是這一個傷口
    return sorted([*(one._replace(codes=tuple(map(turn, one.codes)), sure=one.sure or sewn and one.placed) for one in _on_the_skin(clause) if not any(one.start < other.end and other.start < one.end for other in deep)), *deep])


def again(code: str) -> str:
    """扭傷、縫好的傷口來追蹤的：第七碼 D。"""
    return f"{code[:-1]}D" if re.match(r"S\d[13].*A$", code) else code


def _healing(code: str) -> str:
    return f"{code[:-1]}D" if re.match(r"T2[0-5]\..*A$", code) else again(code)


def _on_the_skin(clause: str) -> list[Injury]:
    """擦傷、撕裂傷、挫傷、燙傷、扭傷、咬傷。看得出不是外傷的（疤、反應、內臟、角膜）不算。"""
    if not _HEAD.search(clause):
        return []
    heads = [m for m in _HEAD.finditer(clause) if m.lastgroup not in ("foreign", "splinter") or not _WITH_ONE.search(clause[:m.start()])]
    sites = [site for site in _sites(clause) if not any(site.start < m.end() and m.start() < site.end for m in heads if m.lastgroup != "skip")]
    for n in range(len(heads) - 1, 0, -1):                                  # 「scald L lower leg, 2nd degree burn」：說的是同一處
        if heads[n].lastgroup == heads[n - 1].lastgroup == "burn" and any(heads[n - 1].end() <= site.start < heads[n].start() for site in sites) and not any(
                heads[n].end() <= site.start < (heads[n + 1].start() if n + 1 < len(heads) else len(clause)) for site in sites):
            del heads[n]
    mine: list[tuple[re.Match[str], list[_Site], list[_Site]]] = []
    for n, m in enumerate(heads):
        stop = heads[n + 1].start() if n + 1 < len(heads) else len(clause)
        mine.append((m, _before(clause, sites, m.start(), heads[n - 1].end() if n else 0), _chain(clause, sites, m.end(), stop)))
    found: list[Injury] = []
    for n, (m, before, after) in enumerate(mine):
        kind = m.lastgroup or ""
        ahead = clause[:m.start()]
        if kind == "skip":
            continue
        if _LEFT_BY.search(ahead) or _SCARRED.search(clause) and (_LATER.match(clause, m.end()) or _AFTER.search(ahead)) or (
                kind in ("open", "wound", "hurt") and _PROCEDURE.search(ahead)):      # 「s/p biopsy, open wound」是手術的傷口
            found.append(Injury(m.start(), m.end(), (), False, True, False, False))     # 沒有代碼：病名表也不要認
            continue
        if before and n and mine[n - 1][2] and mine[n - 1][0].lastgroup != "skip" and not mine[n - 1][1]:      # 「laceration forehead, left knee abrasion」：部位給誰
            taken = mine[n - 1][2]
            if after:                                                       # 「abrasion face, contusion left knee」：這一個自己後面有寫
                before = []
            elif len(taken) > 1:
                before = [taken[-1]]
        elif before and after and n and mine[n - 1][0].lastgroup != "skip":
            before = []
        chain = before or after
        first = min([m.start(), *(site.start for site in before)])
        if (_ONCE_BEFORE.search(clause[:first]) or _ONCE_AFTER.match(clause, max([m.end(), *(site.end for site in after)]))) and not _LATELY.search(clause):
            found.append(Injury(m.start(), m.end(), (), False, True, False, False))     # 「burn injury on left hand in childhood」
            continue
        if kind == "hurt" and (whose := _WHOSE.search(ahead)) and whose[1].lower() not in _PLAIN_INJURY:       # 「pressure injury of sacrum」「nerve injury of hand」是別的病
            continue
        if not before and after and n + 1 < len(mine) and mine[n + 1][1] and not mine[n + 1][2] and len(after) > 1:
            chain = after[:-1]
        stop = heads[n + 1].start() if n + 1 < len(heads) else len(clause)
        nearby = clause[(heads[n - 1].end() if n else 0):stop]
        behind = clause[m.end():stop]
        if len(chain) == 1 and chain is before and not chain[0].side and chain[0].name in _SIDED and (behind_side := _SIDE_ONLY.match(clause, m.end())):
            chain = [chain[0]._replace(side=_side(behind_side[1]))]         # 「ear laceration, left」
        leads = not clause[:before[0].start if before else m.start()].strip(" \t.,:：)(-#*•1234567890") or not _FILL.sub("", clause[:before[0].start if before else m.start()], count=1).strip(" #*•:：")
        sure = True
        if not chain and kind != "blackeye" and (somewhere := [site for site in sites if site.start >= m.end() and site.end <= stop] or [site for site in sites if site.end <= m.start() and (not n or site.start >= heads[n - 1].end())]):
            chain, sure = somewhere[:2], False                              # 隔著看不懂的字：要問
        if chain and _NOT_THERE.search(clause[m.end():chain[0].start] if chain[0].start >= m.end() else ""):
            chain, sure = [], False
        found += _made(kind, m, clause, nearby, behind, chain, sure, leads)
    if any(m.lastgroup == "blackeye" for m in heads):                       # 「black eye, left (periorbital contusion)」說的是同一件事
        found = [one for one in found if one.codes != ("S00.10XA",)]
    if any(one.placed and not one.weak for one in found):                   # 「dog bite, L ankle, wound」：同一個傷口
        found = [one for one in found if clause[one.start:one.end].lower() not in ("wound", "wounds", "傷口", "外傷")]
    return found


def joined(text: str) -> str:
    """「Contusion: 1) R knee 2) L lower leg」：編號後面只是部位，接成一句。"""
    def one_line(m: re.Match[str]) -> str:
        return m[1] + re.sub(r"\s*\d[.)]\s*", ", ", m[2]) if all(_PLACE.match(part.strip()) for part in re.split(r"\d[.)]", m[2]) if part.strip()) else m[0]
    return _NUMBERED.sub(one_line, text) if _HEAD.search(text) else text


def _made(kind: str, m: re.Match[str], clause: str, nearby: str, behind: str, chain: Sequence[_Site], sure: bool, leads: bool) -> Iterator[Injury]:
    def out(codes: Sequence[str], certain: bool = True, choices: bool = False) -> Injury:
        return Injury(m.start(), m.end(), tuple(dict.fromkeys(filter(None, codes))), sure and certain, kind in _WEAK or not chain, leads, bool(chain), choices)

    if kind in _VENOM:
        yield out([_VENOM[kind]])
        return
    if kind == "somebee":                                   # 只寫「蜂螫」：蜜蜂、黃蜂、虎頭蜂
        yield out([_VENOM["bee"], _VENOM["wasp"], _VENOM["hornet"]], False, True)
        return
    if kind == "sea":                                       # 不知道是哪一種海洋生物
        yield out(["T63.691A"], False)
        return
    if kind == "scalped":
        yield out(["S08.0XXA"])
        return
    if kind == "blackeye":
        around = re.search(rf"({_SIDE})\s*$", clause[:m.start()], re.I) or _SIDE_ONLY.match(clause + ",", m.end()) or re.search("([左右雙])[眼側]?$", clause[:m.start()])
        chain = [_Site(m.start(), m.end(), "eyelid", _side(around[1]) if around else "", "")]
    places = list(_each(chain))
    chemical = kind == "burn" and bool(_CHEMICAL.search(m[0]) and not _MEDICINE.search(clause[:m.start()]) or _CORROSIVE_AHEAD.search(clause[:m.start()]) or _CORROSIVE.search(nearby))
    if kind == "burn" and len(chain) > 1:                   # 「burn, face 1st degree & R hand 2nd degree」：各有各的度數
        ends = [*(site.start for site in chain[1:]), len(clause)]
        own = [_degree(clause[site.end:stop]) or _degree(m[0]) for site, stop in zip(chain, ends, strict=True)]
        if all(own) and len(set(own)) > 1:
            yield out([_burnt(*place, degree, chemical) for site, degree in zip(chain, own, strict=True) for place in _each([site])], not _REPAIRED.search(nearby))
            return
    nail = bool(_WITH_NAIL.search(nearby)) or kind in ("contusion", "bruise") and bool(re.search("subungual|甲下", clause, re.I))
    foreign = bool(_WITH_BODY.search(nearby))
    fresh = not _REPAIRED.search(nearby)                    # 縫合過、舊的：這次的第七碼可能不是「A」，問醫師
    if re.match(r"\s*(?:care|dressing|packing|check|換藥|照護)", behind, re.I):
        fresh = False
    codes: list[str] = []
    if kind == "snake":                                     # 有沒有毒要醫師判斷；寫了有毒、打了血清的就確定
        if re.search(r"non-?\s?venomous|無毒", clause, re.I):
            yield out([_wound(*place, "5") for place in places] or ["T14.8XXA"], bool(places))
            return
        if re.search("venomous|antiven|血清|毒蛇|青竹絲|龜殼花|雨傘節|眼鏡蛇|百步蛇|鎖鏈蛇", clause, re.I):
            yield out(["T63.001A"])
            return
        if re.search("viper|cobra|krait|habu", clause, re.I):                  # 台灣的青竹絲、龜殼花、雨傘節、鎖鏈蛇，官方歸在「其他」；眼鏡蛇另有代碼
            yield out(["T63.041A" if re.search("cobra", clause, re.I) else "T63.091A"])
            return
        yield out(["T63.001A", *(_wound(*place, "5") for place in places)], False, True)
        return
    if kind == "burn":
        degree = _degree(m[0] + " " + nearby) or ("2" if _BLISTERED.search(behind) else "0")
        if not places:
            yield out(["T30.4" if chemical else "T30.0"], False)
            return
        for side in ("r", "l"):                             # 同一隻手好幾根手指有自己的代碼
            digits = [place for place in places if place[0] in ("finger", "thumb") and place[1] == side]
            if len(digits) > 1:
                which = "4" if any(place[0] == "thumb" for place in digits) else "3"
                places = [place for place in places if place not in digits]
                yield out([_whole(f"T23{int(degree) + 4 * chemical}{which}{_N[side]}")], fresh)
        if not places:
            return
        upper = re.search(r"upper back|上背", nearby, re.I)
        yield out([_burnt("upback" if place[0] == "back" and upper else place[0], *place[1:], degree, chemical) for place in places], fresh)
        return
    if not places and kind == "machine":                    # 「機器壓傷」：不是壓瘡
        yield out([])
    if not places:
        if kind in ("bite", "lac", "abrasion", "contusion", "bruise", "puncture", "crush", "both", "open", "scratch", "insect", "nibble", "hurt"):
            yield out(["T07.XXXA" if _MANY.search(nearby) else "T14.8XXA"], False)
        return
    if kind == "foreign":                                   # 「foreign body, right sole」；耳朵、鼻子、眼睛裡的是另外的代碼
        places = [place for place in places if place[0] in ("hand", "palm", "handback", "finger", "thumb", "foot", "toe", "great", "forearm", "leg", "knee", "thigh", "arm", "elbow")]
    if kind in ("insect", "splinter", "foreign", "blister", "abrasion", "scratch", "both"):
        codes = [_surface(*place, {"insect": "6", "splinter": "5", "foreign": "5", "blister": "2"}.get(kind, "1")) for place in places]
    if kind == "nibble":
        codes = [_surface(*place, "7") for place in places]
    if kind in ("contusion", "bruise", "both", "hematoma", "blackeye"):
        codes += [_bruise(*place, nail) for place in places]
    if kind in ("bite", "lac", "puncture", "open", "wound"):
        digit = {"bite": "5", "lac": "2" if foreign else "1", "puncture": "4" if foreign else "3"}.get(kind, "0")
        codes = [_wound(*place, digit, nail) for place in places]
    if kind in ("nailbruise", "nailhurt"):
        codes = [_bruise(*place, True) for place in places if place[0] in ("thumb", "finger", "great", "toe")]
    if kind == "nailtorn":
        codes = [_wound(*place, "0", True) for place in places if place[0] in ("thumb", "finger", "great", "toe")]
    if kind in ("crush", "machine", "pressed"):
        codes = [_crush(*place) for place in places]
        if kind == "pressed":                               # 「壓傷」：薦骨、腳跟的是壓瘡；手指、手的是夾傷；其他要問
            if all(place[0] in ("lowback", "buttock", "hip", "ear", "foot", "ankle", "back", "head", "scalp", "nose") for place in places):
                return
            if not all(place[0] in ("thumb", "finger", "hand", "great", "toe", "palm", "handback") for place in places):
                yield out([*codes, "L89.90"], False, True)
                return
    if kind == "frost":
        dead = "T34" if re.search("necro|壞死|gangren", nearby, re.I) else "T33"
        codes = [_fill(shape.replace("T33", dead), *place) for place in places if (shape := _FROST.get(_HAND.get(place[0], place[0])))]
    if kind == "sprain":
        codes = [_sprained(*place) for place in places]
    if kind == "hurt":                                      # 只寫「外傷」：開放性傷口還是挫傷
        yield out([code for place in places for code in (_wound(*place, "0"), _bruise(*place))], False, True)
        return
    if any(codes):
        yield out(codes, fresh and kind not in ("wound", "nailhurt", "foreign") and (kind != "hematoma" or bool(_TRAUMA.search(clause))))


def years_ago(clause: str, one: Injury, this_year: int) -> bool:
    """「2020 laceration left forearm」：往年的傷。人工關節、截肢後、沒長好的骨折不受影響。"""
    return not all(code[0] == "Z" or code[-1] in "KMNPQR" for code in one.codes) and any(int(year[1]) < this_year and not re.search("[,，;；。]", clause[min(year.end(), one.end):max(year.start(), one.start)]) for year in _YEAR.finditer(clause)) and not _LATELY.search(clause)


def same_place(clauses: Iterable[str], said: str) -> str:
    """診斷只寫「dog bite」，徵候寫的部位又只有一處：那一處的代碼；不只一處就回空字串。"""
    spots = {(site.name, site.side, site.digit) for clause in clauses for site in _sites(clause)}
    if len(spots) != 1:
        return ""
    name, side, digit = spots.pop()
    m = _HEAD.search(said)
    codes = [code for one in _made(m.lastgroup or "", m, said, said, "", [_Site(0, 0, name, side, digit)], True, True) for code in one.codes] if m else []
    return codes[0] if len(codes) == 1 else ""


def repeats(code: str, others: Iterable[str]) -> bool:
    """同一處已經有更明確的：沒寫度數的燙傷旁邊寫了二度，沒寫部位的旁邊寫了部位。"""
    if code in NOWHERE:
        return any(other in every_code() - {*NOWHERE} for other in others)
    return bool(re.match(r"T2[0-5]\.[04]", code)) and any(other[:3] == code[:3] and other[4] != code[4] and other[5:] == code[5:] for other in others)


def finer(code: str, others: Iterable[str]) -> str:
    """別處已經寫了同一處燙傷是幾度：用那一個。"""
    return next((other for other in others if repeats(code, [other])), code) if code[:2] == "T2" else code


@lru_cache(maxsize=1)
def every_code() -> set[str]:
    """組得出來的每一個代碼（測試用：都要在健保署的清單裡）。"""
    names = (set(_SURFACE) | set(_WOUND) | set(_CONTUSION) | set(_BURN) | set(_CRUSH) | set(_FROST) | set(_SPRAIN) | set(_HAND) | {"eyelid", "buttock", "finger"}) - {"upback"}
    found = {*_VENOM.values(), "T63.001A", "T63.041A", "T63.091A", "T63.691A", "S08.0XXA", *NOWHERE, *(_whole(f"T23{degree}{which}{side}") for degree in "01234567" for which in "34" for side in "12"), _burnt("upback", "", "", "2", False)}
    for name in names:
        for side in ("r", "l", "") if name in _SIDED else ("",):
            for digit in ("", "2", "3", "4", "5") if name in ("finger", "toe") else ("",):
                found |= {_surface(name, side, digit, kind) for kind in "12567"} | {_wound(name, side, digit, kind, nail) for kind in "012345" for nail in (False, True)}
                found |= {_bruise(name, side, digit, nail) for nail in (False, True)} | {_crush(name, side, digit), _sprained(name, side, digit)}
                found |= {_burnt(name, side, digit, degree, chemical) for degree in "0123" for chemical in (False, True)}
                if shape := _FROST.get(_HAND.get(name, name)):
                    found |= {_fill(shape.replace("T33", dead), name, side, digit) for dead in ("T33", "T34")}
    return (found | {_healing(code) for code in found}) - {""}
