"""病歷句子裡寫的部位、原因 → 該用哪一個代碼。"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from . import catalog, sites, words

HAN = re.compile(r"(?:(?<![A-Za-z0-9])[A-Za-z0-9]{1,3}(?=[一-鿿]))?[一-鿿]+(?:[A-Za-z0-9]{1,3}[一-鿿]+)*")      # 「B型肝炎」「維生素D缺乏」

#: 鱗狀細胞癌寫在這些器官時，是那個器官的癌症，不是皮膚癌
_ORGANS = (("lungs?|bronchus|肺", "C34.90"), ("larynx|laryngeal|glottis|喉", "C32.9"), ("(?:o?esophagus|o?esophageal)|食道", "C15.9"), ("cervix|cervical|子宮頸", "C53.9"),
           ("tongue|舌", "C02.9"), ("bucca|buccal(?: mucosa)?|頰黏膜", "C06.0"), ("gingiva|gingival|gums?|牙齦", "C03.9"), ("oral(?: cavity)?|mouth|口腔", "C06.9"), ("hypopharynx|hypopharyngeal|下咽", "C13.9"),
           ("oropharynx|oropharyngeal|口咽", "C10.9"), ("nasopharynx|nasopharyngeal|鼻咽", "C11.9"), ("tonsils?|扁桃腺", "C09.9"), ("bladder|膀胱", "C67.9"))
_ORGAN = "|".join(f"(?P<o{n}>{names})" for n, (names, _code) in enumerate(_ORGANS))
_ORGAN_AFTER = re.compile(rf"[\s,，(]*(?:(?:of|at|in|over|on)\s+)?(?:the\s+)?(?:(?:(?:left|right|[lr]['’]?t|[lr]|bilateral|upper|lower|middle|anterior|posterior|lateral)(?![a-z'’])\.?|[左右雙])\s*){{0,3}}(?:lobe\s+(?:of\s+)?(?:the\s+)?)?(?:{_ORGAN})(?![a-z])(?!\s*(?:met|轉移|node|lymph))(?=\s*(?:$|[,，、;；.。()（）/+\-?？]|ca\b|cancer|carcinoma|primary|s/p|(?:with|w/|under|post|status)(?![a-z])|st(?:age|\.)|c?T\d|\d|癌|腫瘤|原發|第)|(?<=[一-鿿]))", re.I)
_ORGAN_BEFORE = re.compile(rf"(?<![A-Za-z])(?:{_ORGAN})\s*$", re.I)
ORGAN_CODES = tuple(code for _names, code in _ORGANS)


def inner_organ(clause: str, start: int, end: int) -> str:
    """「SCC, lung」「larynx SCC」的器官癌症代碼；沒有寫器官時是空字串。"""
    found = _ORGAN_AFTER.match(clause, end) or _ORGAN_BEFORE.search(clause[:start])
    return next((code for n, code in enumerate(ORGAN_CODES) if found and found[f"o{n}"]), "")


#: 官方代碼本身就分部位、但名稱不是「某某 of 部位」的（足部的癬是足癬）
_BY_SITE = {
    "B35.9": (("B35.1", r"nails?|toenails?|fingernails?|指甲|趾甲"), ("B35.3", r"foot|feet|toes?|soles?|toe ?webs?|[足腳]"), ("B35.2", r"hands?|palms?|fingers?|手(?!臂)"), ("B35.6", r"groins?|inguinal|鼠蹊|胯"),
              ("B35.0", r"scalp|beard|頭皮"), ("B35.8", r"face|cheeks?|facial|臉"), ("B35.4", r"trunk|chest|back|abdomen|arms?|forearms?|legs?|thighs?|buttocks?|neck|軀幹|背|胸|腹|大腿|小腿")),
    "B00.9": (("B00.1", r"lips?|perioral|mouth|嘴唇|嘴角|唇"), ("A60.01", r"penis|penile|glans|foreskin|prepuce|陰莖|龜頭|包皮"), ("A60.04", r"vulva|vulvar|labia|外陰|陰唇"), ("A60.00", r"genital(?:ia)?(?: area)?|生殖器")),
    "B07.9": (("B07.0", r"soles?|plantar|heels?|足底|腳底"),),
    "B37.9": (("B37.2", r"skin|cutaneous|皮膚|groins?|inguinal|axillae?|axilla|axillary|armpits?|inframammary|submammary|intergluteal|skin folds?|folds?|buttocks?|鼠蹊|腋下"),),
    "D36.10": (("D36.11", r"face|head|neck|scalp|臉|頭|頸"), ("D36.12", r"upper (?:arm|limb)|arms?|forearms?|elbows?|wrists?|hands?|palms?|fingers?|thumb|shoulders?|前臂|上臂|手|肩"),
               ("D36.13", r"thighs?|legs?|knees?|calf|calves|shins?|ankles?|foot|feet|toes?|soles?|heels?|腿|膝|[足腳]"), ("D36.14", r"chest|胸"), ("D36.15", r"abdomen|abdominal wall|腹"), ("D36.17", r"trunk|back|背|軀幹")),
    **{f"{kind}9": ((f"{kind}0", r"face|head|neck|scalp|ears?|cheeks?|forehead|臉|頭|頸"), (f"{kind}10", r"upper (?:arm|limb)|arms?|forearms?|elbows?|wrists?|hands?|palms?|fingers?|thumb|shoulders?|前臂|上臂|手|肩"),
                    (f"{kind}20", r"thighs?|legs?|knees?|calf|calves|shins?|ankles?|foot|feet|toes?|soles?|heels?|腿|膝|[足腳]"), (f"{kind}3", r"chest|胸"), (f"{kind}4", r"abdomen|abdominal wall|腹"),
                    (f"{kind}6", r"trunk|back|背|軀幹")) for kind in ("D21.", "C49.")},
    "I61.9": (("I61.0", r"putam(?:en|inal)|thalam(?:us|ic)|basal ganglia|caudate|subcortical|基底核|視丘"), ("I61.3", r"brain ?stem|pons|pontine|腦幹|橋腦"), ("I61.4", r"cerebell(?:um|ar)|小腦"),
              ("I61.5", r"intraventricular|腦室")),
    "K85.90": (("K85.20", r"alcohol(?:ic)?(?:[- ]induced)?|酒精性?"), ("K85.10", r"gall ?stones?|biliary|GS|膽石性?|膽源性")),
    "K81.0": (("K80.00", r"with (?:GS|gall ?stones?|gallbladder stones?)|合併膽(?:囊)?結?石"),),
    "M65.30": (("M65.319", r"thumb|拇指"),),
    **{code: (("K64.0", r"(?:gr(?:ade)?|stage)\.? ?(?:I|1)|第?一[級度]"), ("K64.1", r"(?:gr(?:ade)?|stage)\.? ?(?:II|2)|第?二[級度]"), ("K64.2", r"(?:gr(?:ade)?|stage)\.? ?(?:III|3)|第?三[級度]"),
              ("K64.3", r"(?:gr(?:ade)?|stage)\.? ?(?:IV|4)|第?四[級度]")) for code in ("K64.8", "K64.9")},
    "C34.90": (("C34.11", r"RUL|right upper lobe"), ("C34.12", r"LUL|left upper lobe"), ("C34.2", r"RML|(?:right )?middle lobe"), ("C34.31", r"RLL|right lower lobe"), ("C34.32", r"LLL|left lower lobe"),
               ("C34.10", r"upper lobe"), ("C34.30", r"lower lobe")),
    "L74.519": (("L74.512", r"palms?|palmar|hands?|手"), ("L74.513", r"soles?|plantar|feet|foot|[足腳]"), ("L74.510", r"axillae?|axillary|腋"), ("R61", "generali[sz]ed|whole body|全身")),
}
_PLACES = {code: tuple((new, re.compile(rf"(?<![A-Za-z])(?:{names})(?![A-Za-z])", re.I)) for new, names in table) for code, table in _BY_SITE.items()}


def by_site(code: str, text: str) -> str:
    """手指甲只算指甲；寫了好幾個部位時是第一個（其餘的看 `other_sites`）。"""
    return (_by_sites(code, text) or [code])[0]


_NOT_THERE = re.compile(r"\b(?:no|not|without|w/o|denied)\s[^,，;；]*", re.I)


def _by_sites(code: str, text: str) -> list[str]:
    text = _NOT_THERE.sub("", text) if code in _PLACES else text        # 「acute pancreatitis, no gallstone」
    hits = [new for new, names in _PLACES.get(code, ()) if names.search(text)]
    return hits[:1] if hits[:1] == ["B35.1"] or code[0] in "CD" else hits


#: 外生殖器的皮膚腫瘤不用皮膚的代碼（C44、C43、D04、D03、D22、D23 都寫明不含）：惡性、原位、良性
_GENITAL = tuple((re.compile(rf"(?<![A-Za-z])(?:{names})(?![A-Za-z])", re.I), codes) for names, codes in (
    ("scrotum|scrotal|陰囊", ("C63.2", "D07.61", "D29.4")), ("penis|penile|glans|foreskin|prepuce|陰莖|龜頭|包皮", ("C60.9", "D07.4", "D29.0")), ("vulva|vulvar|labi(?:a|um)(?: \\w+)?|外陰|陰唇", ("C51.9", "D07.1", "D28.0"))))


def genital(code: str, text: str) -> str:
    """寫在陰囊、陰莖、外陰的皮膚癌、痣、良性腫瘤；沒寫這些地方，或寫了別的部位，就照原來的。"""
    kind = 0 if code[:3] in ("C43", "C44") else 1 if code[:3] in ("D03", "D04") else 2 if code[:3] in ("D22", "D23") else None
    hits = [] if kind is None else [codes[kind] for names, codes in _GENITAL if names.search(text)]
    return hits[0] if len(hits) == 1 else code


def eyelid(code: str, text: str) -> str:
    """眼瞼的接觸性皮膚炎、白斑；針眼、霰粒腫寫了哪一邊、上下眼瞼。"""
    base = {"L80": "H02.73", "H00.19": "H00.1", "H00.019": "H00.01"}.get(code, "H01.11")
    if base[:3] == "H00":
        if _side(text) == 9:
            return code
    elif code not in ("L80", "L23.9", "L24.9", "L25.9") or not re.search(r"eye ?lids?\b|眼[皮瞼]", text, re.I):
        return code
    side = _side(text)
    if side == 9:
        return base + "9"
    part = 0 if re.search(r"\bupper\b|上眼", text, re.I) else 1 if re.search(r"\blower\b|下眼", text, re.I) else 2
    return f"{base}{3 * (side - 1) + part + 1}"


#: 病歷上的部位說法 → 部位表認得的字。官方名稱用不到，所以不放在 `sites`
_ALSO_CALLED = tuple((re.compile(rf"\b(?:{old})\b", re.I), new) for old, new in (
    (r"naso-?labial(?: (?:folds?|grooves?|creases?|areas?))?|malar(?: (?:areas?|regions?|eminences?|prominences?))?|zygoma(?:tic)?(?: (?:areas?|regions?|arch|bone))?|pre-?auricular(?: (?:areas?|regions?))?", "cheek"),
    (r"glabellar?(?: (?:area|region))?", "forehead"), (r"jaw ?lines?|mandible|mandibular (?:area|region|angle)", "chin"), (r"columella|philtrum(?= of nose)|alar? (?:groove|crease|rim)s?|alar?(?= (?:base|area))|nostrils?", "nose"),
    (r"(?:post|retro)-?auricular(?: (?:area|region|fold|sulcus))?|(?:anti-?)?helix|(?:anti-?)?tragus|conchal? bowl|(?<!nasal )concha|ear ?lobules?", "ear"), (r"occipital(?: (?:area|region|scalp))?|hairline", "scalp"),
    (r"flanks?", "abdomen"), (r"(?:pre-?)?sternal (?:area|region)|sternum|inter-?mammary(?: (?:area|fold))?", "chest"), (r"(?:infra|inter)-?scapular(?: (?:area|region))?|waist", "upper back"),
    (r"axillary (?:folds?|area|region|vault)|armpits?", "axilla"), (r"popliteal (?:fossae?|areas?|spaces?|regions?)", "knee"), (r"(?:ante-?)?cubital fossae?", "elbow"), (r"pre-?tibial (?:areas?|regions?|skin)", "shin"),
    (r"(?:greater )?trochanter(?:s|ic (?:area|region))?", "hip"), (r"finger ?tips?|finger ?webs?", "finger"), (r"toe ?webs?", "toe"), (r"sub-?mandibular (?:area|region)|sub-?mental (?:area|region)", "neck"),
    # 部位表只認後面沒有別的字的 shoulder；「right shoulder BCC」說的也是肩膀
    (r"shoulder(?= (?!(?:adhesive|impingement|disloc\w*|fracture|sprain|strain|and|joint|pain|stiff\w*)\b))", "shoulder,")))


def plain(text: str) -> str:
    """部位的別名換成部位表認得的字。"""
    for old, new in _ALSO_CALLED:
        text = old.sub(new, text)
    return text


_SACRAL = re.compile(r"薦|尾骶|骶|\bsacr(?:um|al)\b|\bcoccy", re.I)
_STAGED = re.compile(r"\bstage|\bst\.|\bgrade|第.[期級]", re.I)


def pressure_ulcers(members: Sequence[Member], text: str) -> list[tuple[str, str]]:
    """「multiple pressure injuries: sacrum stage 4, left heel stage 2」：一處一個代碼（和說那一處的字）。"""
    for between in (r"[,，、;；:：]|\band\b", r"[;；]|\band\b"):                     # 第二種：「sacrum, stage 4 and left heel, stage 3」
        parts = [part for part in re.split(between, text) if _STAGED.search(part) and (_SACRAL.search(part) or mentioned(part))]
        if len(parts) > 1:
            return [(chosen("o", members, part), part) for part in parts]
    return []


def other_sites(code: str, text: str) -> list[str]:
    """「tinea on hands and feet」是足癬，還有手癬。"""
    return _by_sites(code, text)[1:]


#: 接觸性皮膚炎後面寫了是什麼引起的：過敏性、刺激性、沒寫哪一種
_CAUSES = tuple((re.compile(rf"(?<![A-Za-z])(?:{names})(?![A-Za-z])|{chinese}", re.I), codes) for names, chinese, codes in (
    ("(?:hair )?dyes?", "染髮|染劑", ("L23.4", "L24.89", "L25.2")), ("nickel|metals?|chromium|cobalt", "鎳|金屬", ("L23.0", "L24.81", "")), ("adhesives?|tapes?|bandages?", "膠帶|貼布|OK繃", ("L23.1", "L24.5", "")),
    ("cosmetics?|make-?up|sunscreen", "化妝品|保養品", ("L23.2", "L24.3", "L25.0")), ("detergents?|soaps?|dish ?washing", "清潔劑|洗碗精|肥皂", ("", "L24.0", "L24.0")),
    ("plants?|mango|poison (?:ivy|oak|sumac)|sumac", "植物|芒果|漆樹", ("L23.7", "L24.7", "L25.5")), ("rubber|latex|gloves?|cement|chemicals?", "橡膠|手套|水泥", ("L23.5", "L24.5", "L25.3")),
    ("epiduo|retinoids?|retinoic acid|tretinoin|adapalene|benzoyl peroxide|BPO|differin|hydroquinone|topical (?:medications?|drugs?|agents?|antibiotics?)|neomycin|ointments?", "藥膏", ("L23.3", "L24.4", "L25.1"))))
#: 寫明是它引起的：「ACD due to gloves」「ACD, from hair dye」
_BECAUSE = re.compile(r"\s*(?:[(（]\s*|[,，]\s*(?!to\b))?(?:(?:is |was )?(?:due to|d/t|caused by|related to|secondary to|2nd to|from|to|by|after)\b\s*|[與因]\s*)(?:the\s+|a\s+)?([^,，;；。.)）]{2,40})", re.I)
#: 只接著寫一樣東西：「ACD (nickel)」「ACD nickel」「ACD, nickel」
_JUST_NAMED = re.compile(r"\s*(?:(?P<inside>[(（])|(?P<comma>[,，]))?\s*(?P<what>[^,，;；。.)）(（\n]{2,40})")
_INDUCED = r"(?:[\s\-]*(?:induced|related|allergy|allergic|exposure|contact)|後|引起的?|造成的?|所?致|過敏)*\s*"
#: 這些也是治療、保養、防護的用品：「ACD, topical ointment」「ICD, wear gloves」不是在說病因
_CARE = re.compile(r"ointment|topical|neomycin|glove|sunscreen|soap|bandage|tape|detergent|wash|藥膏|手套|保養品|貼布|膠帶|OK繃|肥皂|清潔劑|洗碗精", re.I)
_RIGHT_BEFORE = re.compile(r"((?:[A-Za-z]+[\s\-]+){1,3}|[一-鿿]{2,8})$")
_KIND = {"L23.9": 0, "L24.9": 1, "L25.9": 2}


def _named(match: re.Match[str]) -> str:
    """病名後面單獨寫的那一樣東西；看起來是治療或注意事項時不算。"""
    what = match["what"]
    if not match["inside"] and _CARE.search(what):
        return ""
    alone = any(re.match(rf"(?:{cause.pattern}){_INDUCED}{'$' if match['inside'] or match['comma'] else ''}", what, re.I) for cause, _codes in _CAUSES)
    return what if alone else ""


def by_cause(code: str, after: str, before: str = "") -> str:
    """寫在後面（「ACD to nickel」）或緊接在前面（「nickel ACD」）的都算。"""
    kind = _KIND.get(code)
    if kind is None:
        return code
    because, named, ahead = _BECAUSE.match(after), _JUST_NAMED.match(after), _RIGHT_BEFORE.search(before)
    for near in (because[1] if because else "", _named(named) if named and not because else "", ahead[1] if ahead else ""):
        ends = near == (ahead[1] if ahead else "")
        hits = {codes[kind] for cause, codes in _CAUSES if near and (re.search(rf"(?:{cause.pattern}){_INDUCED}$", near, re.I) if ends else cause.search(near))} - {""}
        if hits:
            return hits.pop() if len(hits) == 1 else code
    return code


#: `by_site`、`by_cause`、`paronychia`、耳朵的蜂窩性組織炎會用到的代碼
CODES = frozenset((*(new for table in _BY_SITE.values() for new, _names in table), *(code for _cause, codes in _CAUSES for code in codes if code),
                   *(code for _names, codes in _GENITAL for code in codes), *(f"{lid}{n}" for lid in ("H01.11", "H02.73", "H00.1", "H00.01") for n in (1, 2, 3, 4, 5, 6, 9)),
                   "L03.011", "L03.012", "L03.019", "L03.031", "L03.032", "L03.039", "L03.119", "J34.0", "H60.10", "H60.11", "H60.12"))
_LIMBS = sites.from_english("bilateral leg") | sites.from_english("bilateral arm") | sites.from_english("bilateral foot") | sites.from_english("bilateral hand")
_RIGHT, _LEFT = (re.compile(rf"\b(?:{word})\b(?!\s*/)|{han}", re.I) for word, han in (("right|rt|r't|r", "右"), ("left|lt|l't|l", "左")))


def _side(text: str) -> int:
    """1 右、2 左、9 沒寫或兩邊都寫。"""
    right, left = bool(_RIGHT.search(text)), bool(_LEFT.search(text))
    return 1 if right and not left else 2 if left and not right else 9


def paronychia(text: str) -> str:
    """甲溝炎沒寫哪一指就算手指。"""
    return f"L03.0{3 if re.search(r'toe|hallux|foot|feet|趾|足|腳', text, re.I) else 1}{_side(text)}"


def cellulitis(code: str, text: str) -> str:
    """蜂窩性組織炎：耳朵是外耳的代碼，鼻子也有自己的；寫了手腳但沒寫哪一邊的是「未明示部位的肢體」。"""
    if code[:3] == "L03" and re.search(r"pre-?septal|peri-?orbital|眼周|眼眶周", text, re.I):
        return "L03.213"
    if code != "L03.90":
        return code
    if re.search(r"\bears?\b|auric|耳", text, re.I):
        return f"H60.1{_side(text) % 9}"
    if re.search(r"\bnose\b|\bnasal\b|鼻", text, re.I):
        return "J34.0"
    limb = sites.from_english(text.lower().replace("legs", "leg").replace("arms", "arm").replace("feet", "foot").replace("hands", "hand") + " bilateral")
    return "L03.119" if limb & _LIMBS else code


def specified(code: str, sebaceous: bool = False) -> str:
    """皮膚附屬器癌、乳房外柏哲德氏病…寫明是哪一種的皮膚癌：不是「未明示」，是「其他特定」的那一個。眼瞼的皮脂腺癌有自己的。"""
    return f"{code[:5]}{3 if sebaceous and code[:5] == 'C44.1' else 9}{code[6:]}" if code[:3] == "C44" and code[5:6] == "0" else code


def disc(code: str, text: str) -> str:
    """椎間盤突出寫了是哪一節。"""
    if code != "M51.26" or not (level := re.search(r"(?<![A-Za-z])(?:(L)\s?5\s?[-/~,]?\s?S\s?1|([CTL])\s?\d{1,2})(?![0-9])", text)):
        return code
    return "M51.27" if level[1] else {"C": "M50.20", "T": "M51.24", "L": "M51.26"}[level[2]]


class Member(NamedTuple):
    """部位診斷的其中一個代碼。"""
    code: str
    where: int              # 哪些部位（`sites` 的位元）
    either: int             # 同上，但沒寫左右時左右都算
    english: str


#: 名稱裡的這些小地方，病歷沒寫就不要選
_SMALL = frozenset(("heel", "calf", "ankle", "umbilicus"))
_LOW_BACK = re.compile(r"\b(?:low(?:er)? back|lumbar|flanks?)\b|下背|腰", re.I)
#: 「BCC back」是背部；「came back」「back to clinic」不是
_ONLY_BACK = re.compile(r"(?<!upper )(?<!lower )(?<!low )(?<!\bcome )(?<!\bcame )(?<!\bcomes )(?<!\bcoming )(?<!\bgo )(?<!\bwent )(?<!\bsent )(?<!\brefer )(?<!\breferred )(?<!\bcall )\bbacks?\b(?!\s+(?:to|in|from|again|on|for|if|when|after)\b)")
_NODES = re.compile(r"\b(?:(?:R|L|right|left)\s+)?(?:(?:inguinal|groin|axill\w+|neck|cervical)\s+)?(?:LNs?|lymph nodes?|nodal)\b[^,，;；。]*"
                    r"|\b(?:flaps?|grafts?|[SF]TSG)\s+from\b[^,，;；。]*|\bmet(?:s|astas[ie]s)\s+(?:to|in|at|over)\b[^,，;；。]*"
                    r"|[一-鿿]{0,6}(?:轉移|皮瓣|植皮|取皮)|(?:非|無|沒有|不是)[一-鿿]{1,4}", re.I)
_LIDS = frozenset(("upper", "lower"))
_FACE_PART = re.compile(r"cheek|eyebrow|眉|forehead|chin\b|temple|jaw|glabella|nasolabial|preauricular|頰|額|下巴|太陽穴|法令|耳前|顴|眉心|眉間|下[頷頜]", re.I)
#: 病歷上的說法 → 官方名稱用的字
_SAME = tuple((re.compile(rf"\b{old}\b", re.I), new) for old, new in (("jaw", "chin"), ("nape", "neck"), ("facial", "face"), ("nipples?", "breast"), ("temples?", "forehead"), (r"peri-?anal\b(?! skin)", "anal skin")))
_ONLY_IF_SAID = tuple((re.compile(name, re.I), re.compile(said, re.I)) for name, said in ((r"\bbreast\b", "breast|areola|乳"), (r"\banal\b", r"\ban(?:al|us)\b|肛"), (r"umbilicus", "umbilic|navel|臍")))


_LEG_PART = re.compile(r"thigh|calf|calves|ankle|malleol|midfoot|shin|lower leg|大腿|小腿|踝", re.I)
_HEEL = re.compile(r"\b(?:heel|midfoot|mid-foot)|[足腳]跟", re.I)      # 和「腳的其他地方」是不同的代碼
_LEG_ULCER = re.compile(r"(\bheel|足跟|腳跟)|(\b(?:foot|feet|toes?|plantar|sole|perforans)\b|[足腳]|趾)|\b(?:legs?|lower (?:limb|leg|extremity)s?)\b|[腿]|下肢", re.I)


_BILATERAL = re.compile(r"\bbil(?:at(?:eral)?)?\b\.?|\bboth\b|\b(?:R|L|right|left)\s*(?:/|&|\+|and)\s*(?:R|L|right|left)\b|雙側?|兩側|兩邊|左右兩?側?|[左右]側?[、和跟與及][左右]側?", re.I)

_ONE_SIDE = re.compile(r"[,，、;；+&]|\band\b|[和與及]|(?=\b(?:R|L|Rt|Lt|right|left)\b)|(?=[左右])", re.I)


def chosen(key: str, members: Sequence[Member], clause: str) -> str:
    """要選部位的診斷：句子裡有寫部位就用那個部位，沒有就用「未明示部位」；外傷沒寫部位就不帶。"""
    if key == "p":
        clause = with_heel(clause) or clause
    if _RIGHT.search(clause) and _LEFT.search(clause) and not _BILATERAL.search(clause):       # 「L leg and R arm」：一次看一處，用先寫的那一處
        clause = next((part for part in _ONE_SIDE.split(clause) if mentioned(part)), clause)
    code = _nearest(key, members, clause)
    member = next((m for m in members if m.code == code), None)
    if member and re.search(r"\b(?:right|left)\b", member.english) and _BILATERAL.search(clause):     # 「雙腳」沒有兩側的代碼時，不能挑其中一邊
        code = _nearest(key, members, _BILATERAL.sub(" ", clause))
        member = next((m for m in members if m.code == code), None)
    if member and "unspecified part" in member.english and _FACE_PART.search(plain(clause)):        # 臉頰、額頭、下巴是「臉部其他部位」，不是「未明示部位」
        other = re.sub(r"unspecified parts?", "other parts", member.english)
        return next((m.code for m in members if re.sub(r"other parts?", "other parts", m.english) == other), code)
    return code


def _nearest(key: str, members: Sequence[Member], clause: str) -> str:
    code = _nearest_named(key, members, clause)
    if key == "o":                          # 部位表把上背和薦骨都算「背」、足跟和足背都算「腳」，壓瘡的代碼是分開的
        if code[:6] == "L89.15" and not _SACRAL.search(clause):
            return f"L89.1{_side(clause) % 9}{code[-1]}"
        if code[:5] == "L89.6" and not _HEEL.search(clause):
            return f"L89.89{code[-1]}"
    return code


def _nearest_named(key: str, members: Sequence[Member], clause: str) -> str:
    clause = re.sub("乳房外|乳頭(?=狀|瘤)", "", plain(clause))             # 是病名的一部分，不是部位
    if key in "abcdefghijlmn" and mentioned(first := _NODES.sub("", clause)):     # 「melanoma L sole, LN mets L groin」：淋巴結、轉移、皮瓣在哪裡不是腫瘤的部位
        clause = first
    if key == "o" and _SACRAL.search(clause):
        clause += " sacral region"
    for old, new in _SAME:
        clause = old.sub(new, clause)
    if catalog.GROUP[key].visits:
        clause = re.sub(r"(?<!upper )(?<!lower )\blegs?\b", "lower leg", clause, flags=re.I)
    text = re.sub(r"\b(?:rt|r't|r)\b(?!\s*/)\.?", "right", re.sub(r"\b(?:lt|l't|l)\b(?!\s*/)\.?", "left", clause.lower()))
    text = re.sub(r"\b(back|forearm|shin|cheek|hand|leg|thigh|ear|toe|finger|buttock|arm|knee|elbow)s\b", r"\1", text).replace("shin", "lower leg")
    text = re.sub(r"(?<!upper )(?<!lower )\bback\b", "upper back", text)
    wanted, either = sites.from_english(text), sites.from_english(text + " bilateral")
    for part in HAN.findall(clause):
        for size in range(min(5, len(part)), 0, -1):
            hits = [hit for at in range(len(part) - size + 1) if (hit := sites.from_word(words.clean(part[at:at + size]))[1])]
            if hits:
                either |= hits[0]
                wanted |= hits[0] if re.search("[左右雙]", part) or hits[0].bit_count() == 1 else 0
                break
    said = {*re.findall("[a-z]+", text), *(["upper"] if "上眼" in clause else []), *(["lower"] if "下眼" in clause else []), *(["lower back"] if _LOW_BACK.search(clause) else [])}
    members = [m for m in members if all(said_so.search(clause) or not name.search(m.english) for name, said_so in _ONLY_IF_SAID)] or list(members)

    def unsaid(english: str) -> tuple[int, int]:
        """名稱裡的足跟、小腿肚這種小地方：病歷沒寫的越少越好，有寫的越多越好。"""
        parts = set(re.findall("[a-z]+", english))
        small = _SMALL & parts | (_LIDS & parts if "eyelid" in english else set()) | ({"lower back"} if "lower back" in english else set())
        return len(small - said), -len(small & said)

    if key == "p" and not _LEG_PART.search(text) and (part := _LEG_ULCER.search(text)):            # 只寫腿、腳：未明示部位的那一個
        side = str(_side(text) % 9)
        return f"L97.{'4' if part[1] else '5' if part[2] else '9'}{side}9"
    for place, there in ((wanted, [(m.where, m) for m in members]), (either, [(m.either, m) for m in members if not m.where and not either & ~m.either])):
        fits = [(-(mask & place).bit_count(), (mask & ~place).bit_count(), unsaid(m.english), -m.english.count("nspecified"), len(m.english), m.code)
                for mask, m in there if mask & place]
        if fits:
            return min(fits)[-1]
    if catalog.GROUP[key].visits:
        return ""
    if key == "p":                      # 慢性潰瘍沒寫在哪裡：其他部位
        return "L98.429" if "back" in said else "L98.499"
    return min((m.either != 0 or "limb" in m.english, -m.english.count("nspecified"), len(m.english), m.code) for m in members)[-1]


def with_heel(clause: str) -> str:
    """「foot ulcer, right heel」：寫了足跟就不看 foot，才會選到足跟的代碼；沒寫足跟回傳空字串。"""
    return re.sub(r"\b(?:foot|feet)\b|[足腳](?!跟)", " ", re.sub(r"mid-?foot", "heel", clause, flags=re.I), flags=re.I) if _HEEL.search(clause) else ""


_NOT_PLACE_WORDS = re.compile(r"\b(?:on|over|of|at|the|both|bil|bilateral|bil\.|right|left|rt|lt|r|l|upper|lower|medial|lateral|dorsal|volar|dorsum|tip)\b\.?|[左右雙兩側上下內外前後]", re.I)


def only_places(text: str) -> bool:
    """只寫了部位，沒有別的字。"""
    if not mentioned(text):
        return False
    rest = HAN.sub(lambda part: sites.without_words(words.clean(part[0])), sites.without_places(_ONLY_BACK.sub("upper back", plain(text).lower())))
    return not re.search(r"[a-z\u4e00-\u9fff]", _NOT_PLACE_WORDS.sub(" ", rest))               # 「額頭皮瓣」「頸部轉移」「非頭皮」不是另一處


def mentioned(text: str) -> bool:
    """這段文字有沒有寫部位。"""
    lower = _ONLY_BACK.sub("upper back", plain(text).lower())
    return bool(sites.from_english(lower + " bilateral") or sites.from_english(re.sub(r"s\b", "", lower) + " bilateral")
                or any(sites.from_word(words.clean(part[at:at + size]))[1] for part in HAN.findall(text) for size in range(1, 6) for at in range(len(part) - size + 1)))


def members_of(rows: Iterable[tuple[str, int, str]]) -> list[Member]:
    # 「未明示肢體」的脂肪瘤、膿瘍：手腳都算
    return [Member(code, where, sites.from_english(re.sub(r"(?<!upper )(?<!lower )\blimb\b", "arm leg", english) + " bilateral"), english) for code, where, english in rows]
