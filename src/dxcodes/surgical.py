"""外科、血液科：同一句話寫了嵌頓、復發、穿孔、合併膽囊炎、緩解、部位時，換成說得完整的那一個代碼。

病名表先認出病名（「inguinal hernia」），這裡再看同一句其他的字。寫「no」「r/o」的那幾個字不算；
不同句子之間的合併由 `notes.Reader._together` 處理。
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from datetime import date
from typing import Any

from types import SimpleNamespace

from . import phrases, tumours
from .phrases import DOUBTFUL

#: 病名表沒有的說法；代碼有兩個的只列出來
NAMES = {
    "K57.32": "sigmoid diverticulitis、diverticulitis of sigmoid colon、colon diverticulitis、diverticulitis of colon、大腸憩室炎", "K80.00": "膽結石合併急性膽囊炎、膽囊結石合併急性膽囊炎、急性膽囊炎合併膽結石、急性結石性膽囊炎", "K80.10": "膽結石合併慢性膽囊炎、膽囊結石合併慢性膽囊炎、膽結石合併膽囊炎、慢性結石性膽囊炎",
    "K56.50": "SBO due to adhesion、adhesion SBO、small bowel obstruction due to adhesion、adhesion ileus、adhesive ileus、adhesive small bowel obstruction、腸沾黏阻塞",
    "N60.19": "fibrocystic change、fibrocystic changes、fibrocystic change of breast、fibrocystic breast、fibrocystic disease of breast、fibrocystic breast disease、乳房纖維囊腫、纖維囊性乳房",
    "N60.99": "atypical ductal hyperplasia、atypical lobular hyperplasia", "N61.0": "mastitis、乳腺炎", "C91.00": "T-ALL、B-ALL、T cell ALL、B cell ALL",
    "C86.0": "NK/T cell lymphoma、NK/T-cell lymphoma、extranodal NK/T cell lymphoma、nasal NK/T cell lymphoma", "C83.39 C85.89": "primary CNS lymphoma、PCNSL",
    "H02.409": "blepharoptosis、eyelid ptosis、眼瞼下垂、眼皮下垂", "H02.839": "dermatochalasis、眼皮鬆弛", "T85.44XA": "breast capsular contracture、莢膜攣縮",
    "Q37.9": "cleft lip and palate、cleft lip and cleft palate、唇顎裂", "D61.810": "chemotherapy induced pancytopenia、化療後全血球低下",
    "D51.9": "B12 deficiency anemia、vitamin B12 deficiency anemia、vit B12 deficiency anemia、維生素B12缺乏性貧血、B12缺乏貧血",
    "D70.1": "post-chemotherapy neutropenic fever、post chemotherapy neutropenic fever、post-chemo neutropenic fever、post chemo neutropenic fever、post-chemotherapy neutropenia、post-chemo neutropenia、化療後嗜中性球低下發燒、chemotherapy induced neutropenia、chemotherapy related neutropenia、chemotherapy induced leukopenia、化療後白血球低下、化療後嗜中性球低下",
    "D64.81": "chemotherapy induced anemia、chemotherapy related anemia、化療後貧血", "D69.59": "chemotherapy induced thrombocytopenia、chemotherapy related thrombocytopenia、化療後血小板低下",
    "D73.4": "splenic cyst、脾臟囊腫", "K64.4": "外痔", "K81.0": "GB empyema、gallbladder empyema、empyema of gallbladder、empyema of GB、膽囊蓄膿", "E05.20": "toxic multinodular goiter、toxic nodular goiter、toxic goiter multinodular、毒性多結節性甲狀腺腫",
    "K42.0": "strangulated umbilical hernia、incarcerated umbilical hernia、obstructed umbilical hernia", "K43.0": "strangulated incisional hernia、incarcerated incisional hernia、obstructed incisional hernia",
    "K43.6": "strangulated ventral hernia、incarcerated ventral hernia", "K56.2": "sigmoid volvulus、cecal volvulus、sigmoid colon volvulus、乙狀結腸扭轉", "C83.39": "gastric DLBCL、primary gastric DLBCL、DLBCL of stomach",
    "D17.1": "abdominal wall lipoma、chest wall lipoma、back lipoma", "N64.52": "乳頭分泌物、乳頭異常分泌物、乳頭溢液、乳頭異常分泌",
    "C90.00": "kappa myeloma、lambda myeloma、light chain myeloma、IgG myeloma、IgA myeloma",
    "K64.8": "內外痔、混合痔", "C85.20": "PMBCL、primary mediastinal B-cell lymphoma、primary mediastinal large B-cell lymphoma", "C88.4": "gastric MALT lymphoma、gastric MALToma、MALToma",
    "K63.5": "cecal polyp、cecum polyp、sigmoid polyp、sigmoid colon polyp、ascending colon polyp、transverse colon polyp、descending colon polyp、A-colon polyp、T-colon polyp、D-colon polyp、S-colon polyp",
    "K40.30": "嵌頓性腹股溝疝氣、絞扼性腹股溝疝氣", "K40.91": "復發性腹股溝疝氣", "K80.20": "symptomatic gallstone、symptomatic gallstones、symptomatic GB stone、symptomatic GB stones、symptomatic cholelithiasis", "R18.0": "malignant ascites、惡性腹水",
    "C83.30": "extranodal DLBCL", "C86.5": "angioimmunoblastic T-cell lymphoma、angioimmunoblastic T cell lymphoma、AITL、T-cell lymphoma angioimmunoblastic", "Q36.9": "incomplete cleft lip、complete cleft lip",
    "L90.5": "burn scar contracture、scar contracture、疤痕攣縮", "N61.1": "乳膿瘍、乳房膿瘍、non-puerperal breast abscess、nonpuerperal breast abscess", "O91.23": "lactational mastitis、哺乳期乳腺炎",
    "T86.821": "skin graft failure、skin graft necrosis、植皮失敗、植皮壞死",
    "D63.0": "cancer related anemia、anemia of malignancy、癌症貧血、癌因性貧血",
}

_NOT_BEFORE = re.compile(r"(?:\b(?:no|not|without|w/o|denie[sd]|deny|negative for|r\s*/\s*o|rule out|rather than|prevent|avoid|risk of|if|suspect(?:ed)?|susp\.?|possible|probable)\b|無|未|沒有?|否認|疑似?|避免|預防|\?)[^,，;；。]{0,28}$", re.I)
_NOT_AFTER = re.compile(r"\s*(?:\(?\s*[-−–]\s*\)?(?=\s|$|[,，)])|[:：]?\s*(?:nil|negative)\b|\(?\?|r\s*/\s*o)", re.I)


class _Said:
    """這句話確定寫了什麼。"""

    def __init__(self, clause: str) -> None:
        self.clause = clause

    def __call__(self, pattern: str) -> bool:
        return any(not _NOT_BEFORE.search(self.clause[:m.start()]) and not _NOT_AFTER.match(self.clause, m.end()) for m in re.finditer(pattern, self.clause, re.I))

    def last(self, pattern: str) -> int:
        """最後一次寫在哪裡；沒寫是 -1。"""
        return max((m.start() for m in re.finditer(pattern, self.clause, re.I) if not _NOT_BEFORE.search(self.clause[:m.start()]) and not _NOT_AFTER.match(self.clause, m.end())), default=-1)


_BOTH = r"\b(?:bil(?:ateral(?:ly)?)?|both)\b|雙|兩側|左右|\b(?:right|rt?)\s*(?:and|&|\+)\s*(?:left|lt?)\b"
_RIGHT, _LEFT = r"(?<![a-z/])(?:right|rt|r't)(?![a-z/])|(?-i:(?<![A-Za-z/])R(?![A-Za-z/]))|右", r"(?<![a-z/])(?:left|lt|l't)(?![a-z/])|(?-i:(?<![A-Za-z/])L(?![A-Za-z/\d]))|左"
_OBSTRUCTED = r"incarcerat|irreducib|strangulat|obstruct|嵌[頓閉]|箝[頓閉]|絞[扼勒]|阻塞"
_GANGRENE = r"gangren|necrotic bowel|壞疽|壞死"
_AGAIN = r"\brecurren(?:t|ce)|復發|再發"
_CHEMO = (r"(?:C/T|chemo\w*)[- ](?:induced|related|associated)|(?:after|post|due to|secondary to|2nd to|following|from)[- ]+(?:\w+ )?(?:C/T|chemo\w*)|化療(?:後|引起|相關|導致|造成)")
_BLEEDING = r"(?:due to|2nd to|secondary to|related to|from|with|chronic|cause[ds]? by)[^,，;]{0,25}(?:menorrh|hypermenorr|blood loss|bleed|hemorrh|myoma|melena)|(?:月經|經血|出血|失血|痔瘡|肌瘤)[^,，;]{0,6}(?:引起|導致|造成|所致)|慢性失血"


def _side(said: _Said) -> str:
    """R、L、B；沒寫或看不出來是空的。"""
    right, left = said(_RIGHT), said(_LEFT)
    return "B" if said(_BOTH) or right and left else "R" if right else "L" if left else ""


def _hernia(code: str, said: _Said) -> str:
    stuck, dead, again = said(_OBSTRUCTED), said(_GANGRENE), said(_AGAIN)
    if code[:3] in ("K40", "K41"):
        both = code[4] in "012" or said(_BOTH) or said(_RIGHT) and said(_LEFT) and not said(r"[,，/;]\s*(?:right|left|rt|lt|R|L)\b.*(?:knee|hydro|testi|varico)")
        return f"{code[:3]}.{(0 if both else 3) + (1 if dead else 0 if stuck else 2) + (4 if not both and not dead and not stuck else 0)}{int(again)}"
    if code == "K43.9" and (said(r"incision|切口|疤痕疝") or again):          # 官方索引：ventral, recurrent → incisional
        code = "K43.2"
    kinds = {"K42.9": ("K42.0", "K42.1"), "K43.2": ("K43.0", "K43.1"), "K43.5": ("K43.3", "K43.4"), "K43.9": ("K43.6", "K43.7"), "K44.9": ("K44.0", "K44.1"), "K46.9": ("K46.0", "K46.1")}
    return kinds[code][dead] if code in kinds and (stuck or dead) else code


def _appendicitis(code: str, said: _Said) -> str:
    if code[:3] == "K36" or not (code[:5] in ("K35.8", "K35.3") or code == "K37"):
        return code
    if said(r"absces|膿瘍") and (code == "K35.32" or said(r"perforat|ruptur|穿孔|破裂|periappendi|peri-appendi|intra-?abd|peritoneal")):
        return "K35.33"
    if said(r"generali[sz]ed peritonitis|diffuse peritonitis|瀰漫性腹膜炎"):
        return "K35.20"
    if said(r"perforat|ruptur|穿孔|破裂"):
        return "K35.32"
    if said(r"peritonitis|腹膜炎"):
        return "K35.31" if said(_GANGRENE) else "K35.30"
    return "K35.891" if said(_GANGRENE) and code != "K35.32" else code


_GRADE = re.compile(r"(?:grade?|gr\.?|G|degree|第)\s*(IV|I{1,3}|[1-4一二三四])(?![A-Za-z\d])(?!\s*[-~–/至到]\s*(?:第|gr\.?)?\s*[IV\d一二三四])|(?<![-~–/至到A-Za-z\d])(IV|I{1,3}|[1-4一二三四]|1st|2nd|3rd|4th|first|second|third|fourth)[ -]*(?:degree|度)", re.I)
_GRADES = {word: n for n, words in enumerate(("i 1 一 1st first", "ii 2 二 2nd second", "iii 3 三 3rd third", "iv 4 四 4th fourth")) for word in words.split()}


def _piles(code: str, said: _Said) -> str:
    if code in ("K64.4", "K64.8", "K64.9") and said(r"thrombos|血栓"):
        return "K64.5"
    grades = {_GRADES[(m[1] or m[2]).lower()] for m in _GRADE.finditer(said.clause)}
    if code in ("K64.8", "K64.9") and len(grades) == 1 and not re.search(r"grade?\s*\w+\s*[-~–/]\s*[IV\d]", said.clause, re.I):
        return f"K64.{grades.pop()}"
    return code


_QUARTERS = ((r"\bUOQ\b|upper[- ]outer|outer[- ]upper|外上|上外", 1), (r"\bUIQ\b|upper[- ]inner|inner[- ]upper|內上|上內", 2), (r"\bLOQ\b|lower[- ]outer|outer[- ]lower|外下|下外", 3), (r"\bLIQ\b|lower[- ]inner|inner[- ]lower|內下|下內", 4))


def by_the_clock(text: str, side: int) -> list[int]:
    """「right breast 10 o'clock」：右乳 10 點鐘在外上，左乳在內上；3、6、9、12 點在兩區中間，不算。"""
    hours = {int(m[1]) for m in re.finditer(r"(?<![\d/])(1[01]|[124578])\s*(?:o['’]?\s?clock|點鐘?方向|點鐘)", text, re.I)}
    return list({(1 if hour in (10, 11, 1, 2) else 3) + (hour < 6 if side == 1 else hour > 6) for hour in hours})


def _lump(code: str, said: _Said) -> str:
    side = {"R": 1, "L": 2}.get(_side(said))
    if code != "N63.0" or not side:
        return "N63.10 N63.20" if code == "N63.0" and said(_BOTH) else code
    if said(r"axillary tail"):
        return f"N63.3{side}"
    if said(r"sub-?areolar|retro-?areolar|乳暈下"):
        return f"N63.4{side}"
    where = [n for pattern, n in _QUARTERS if said(pattern)]
    where = where or by_the_clock(said.clause, side)
    return f"N63.{side}{where[0] if len(where) == 1 else 0}"


def _breast(code: str, said: _Said) -> str:
    """N60.19 這類：左右都寫了就兩個代碼。"""
    if code[-1] == "9" and (side := _side(said)):
        return " ".join(code[:-1] + digit for digit in {"R": "1", "L": "2", "B": "12"}[side])
    return code


def _veins(code: str, said: _Said) -> str:
    return f"I83.0{int(code[-1]) % 3}9" if code in ("I83.90", "I83.91", "I83.92") and said(r"\bulcer|潰瘍") else code


def _diverticulitis(code: str, said: _Said) -> str:
    if code not in ("K57.32", "K57.92") or code == "K57.92" and not said(r"sigmoid|colon|大腸|結腸|盲腸"):
        return code
    return "K57.20" if said(r"perforat|absces|穿孔|破裂|膿瘍") else "K57.32"


def _eyelid(code: str, said: _Said) -> str:
    if not (side := _side(said)):
        return code
    upper, lower = said(r"upper|上眼|上瞼"), said(r"lower|下眼|下瞼")
    return " ".join(f"{code[:6]}{digit}" for eye, digits in (("R", "123"), ("L", "456")) if side in (eye, "B") for digit in ((digits[0] if upper else "") + (digits[1] if lower else "") or digits[2]))


_REMITTED, _RELAPSED = r"\b(?:in|achieved|complete|molecular|hematologic\w*)\s+(?:complete\s+)?(?:remission|CR)\b|\b(?:\d(?:st|nd|rd)\s*)?CR\d?\b|\bremission\b|緩解", r"\brelaps\w*|\brecurren\w*|復發"
_AFTER_CR = re.compile(r"\b(?:after|since|from|post|following)\s+(?:\w+\s+)?(?:CR\d?|(?:complete )?remission)\b|緩解後", re.I)      # 「relapse after CR」
_AREAS = (("1", r"\bneck\b|cervical|supraclav|head and neck|submandib|頸|鎖骨上"), ("2", r"mediastin|thoracic|hilar|縱[膈隔]"), ("3", r"abdom|mesenter|retroperit|para-?aort|腹腔|腹部|後腹"),
          ("4", r"axilla|腋"), ("5", r"inguin|groin|鼠[蹊蹼]|腹股溝"), ("6", r"pelvi|骨盆"), ("7", r"spleen|splenic|脾"))
_OUTSIDE = r"\b(?:gastric|stomach|breast|testi\w*|brain|CNS|bone|lung|colon|cecum|ileum|small bowel|intestin\w*|duoden\w*|orbit\w*|thyroid|liver|kidney|parotid|extranodal|nasal|sinus)\b|胃|乳房|睪丸|腦|骨(?!盆)|肺|腸|眼眶|甲狀腺|肝"
_KINDS = (("C81.9", r"nodular scleros", "C81.1"), ("C81.9", r"mixed cellularity", "C81.2"), ("C81.9", r"lymphocyte[- ]rich", "C81.4"), ("C81.9", r"lymphocyte[- ]deplet", "C81.3"), ("C81.9", r"nodular lymphocyte[- ]predom", "C81.0"),
          ("C82.9", r"(?:grade|gr\.?)\s*(?:III|3)\s*b\b", "C82.4"), ("C82.9", r"(?:grade|gr\.?)\s*(?:III|3)\s*a\b", "C82.3"), ("C82.9", r"(?:grade|gr\.?)\s*(?:III|3)\b", "C82.2"), ("C82.9", r"(?:grade|gr\.?)\s*(?:II|2)\b", "C82.1"), ("C82.9", r"(?:grade|gr\.?)\s*(?:I|1)\b", "C82.0"))


def _blood(code: str, said: _Said) -> str:
    """白血病、骨髓瘤：第五碼是緩解或復發；淋巴瘤：第五碼是哪裡的淋巴結。皮膚的淋巴瘤不動。"""
    if re.match(r"C9[0-5]\..0$", code):
        back, away = said.last(_RELAPSED), _Said(_AFTER_CR.sub(" ", said.clause)).last(_REMITTED)
        return code[:-1] + ("0" if back < 0 and away < 0 else "2" if back > away else "1")
    if not re.match(r"C8[1-5]\..0$", code) or code[:5] in ("C84.0", "C84.1", "C84.A") or said(r"cutan|skin|皮膚"):
        return code
    code = next((new + "0" for old, pattern, new in _KINDS if code[:5] == old and said(pattern)), code)
    areas = [digit for digit, pattern in _AREAS if said(pattern)]
    return code[:-1] + ("9" if said(_OUTSIDE) else "8" if len(areas) > 1 or said(r"multiple (?:LNs?|LAPs?|lymph ?nodes?|nodal|sites)|多處淋巴") else areas[0] if areas else "0")


_REFINE: tuple[tuple[str, Callable[[str, _Said], str]], ...] = (
    ("K4[0-46]", _hernia), ("K3[57]", _appendicitis), ("K64", _piles), ("N63", _lump), ("N60", _breast), (r"H02\.(?:0[0-5]|1[0-5]|83)", _eyelid), ("K57", _diverticulitis), (r"I83\.9", _veins), ("C8[1-5]|C9[0-5]", _blood), (r"L89\.[02356]0", lambda code, said: f"{code[:5]}1{code[6]} {code[:5]}2{code[6]}" if said(_BOTH) else code),
)
#: 病名表找到的代碼（正規式）｜同一句還寫了｜換成（一樣寫了好幾個時用空格分開）
_ALSO_SAID = (
    ("D50.9", _BLEEDING, "D50.0"), ("D70.[29]", rf"{_CHEMO}|s/p (?:C/T|chemo)", "D70.1"), ("D61.81[89]", rf"{_CHEMO}|s/p (?:C/T|chemo)", "D61.810"), ("D64.9", _CHEMO, "D64.81"), ("D69.6", _CHEMO, "D69.59"),
    ("D64.9", r"anemia\s+(?:in|of|due to|secondary to|related to)\s+[^,，;]{0,25}(?:cancer|\bca\b|malignan|lymphoma|leukemia|carcinoma)|(?:cancer|malignancy|tumou?r)[- ]related", "D63.0"),
    ("E04.1", rf"{_BOTH}|multiple|multi-?nodul|多發|多顆|數顆", "E04.2"), ("K51.90", r"pan-?colitis|全大腸", "K51.00"), ("K51.90", r"left[- ]sided|左側", "K51.50"), ("K56.60[19]", r"adhesi|沾黏", "K56.50"),
    ("C45.9", r"pleura|肋膜|胸膜", "C45.0"), ("C45.9", r"peritone|腹膜", "C45.1"), ("D59.10", r"\bwarm\b|溫抗體", "D59.11"), ("D59.10", r"\bcold\b|冷抗體", "D59.12"),
    ("D56.9", r"帶因|\btrait\b|\bcarrier\b", "D56.3"), ("D70.9", r"(?:drugs?|medication|PTU|methimazole|carbimazole|clozapine)[- ](?:related|induced)|due to (?:drugs?|medication|PTU|methimazole|carbimazole|clozapine)\b|藥物(?:引起|相關|導致)", "D70.2"),
    ("E03.9", r"甲狀腺(?:癌|全?切除)?[^,，;]{0,4}術後|thyroidectomy|post-?(?:op|surgical|thyroid|RAI|ablati|irradiat)|after (?:RAI|I-?131|radioiodine)", "E89.0"),
    ("Q37.9", _BOTH, "Q37.8"), ("Q36.9", _BOTH, "Q36.0"), ("Q69.9", r"thumb|拇指", "Q69.1"), ("Q69.9", r"\btoe|趾", "Q69.2"), ("Q69.9", r"(?<!thumb )finger|小指", "Q69.0"),
)
#: 沒有病名、要看整句才知道的：寫法｜代碼（左右照 `tumours._sided` 的寫法）｜只列出來
_ALSO = (
    (r"\b(?:breast|mammo\w*)\s+(?:\w+\s+)?calcifications?|乳房鈣化", "R92.1", False),
    (r"\bmicro-?calcifications?\b(?=.*(?:breast|mammo|BI-?RADS|乳))|(?:breast|mammo\w*|乳房).{0,25}(?:micro-?calcifications?|微?鈣化)", "R92.0", False),
    (r"\b(?:delayed breast reconstruction|breast reconstruction (?:after|post|following|s/p)[^,，;]{0,20}mastectomy)|乳房切除(?:術)?後[^,，;]{0,4}(?:乳房)?重建", "Z42.1", False),
    (r"\bcapsular contracture\b(?=.*(?:implant|breast|baker|prosthesis))|\bbreast.{0,20}capsular contracture", "T85.44XA", False),
    (r"\b(?:breast |silicone )?implant (?:rupture|leak\w*)|ruptured? (?:breast |silicone )*implant|(?:義乳|果凍矽膠|植入物)破裂", "T85.43XA", False),
    (r"\bs/p\s+(?:allo\S*\s*(?:HSCT|PBSCT|SCT|stem cell transplant\w*)|HSCT)", "Z94.84", False),
    (r"\bhyperplastic polyps?\b(?=.*rect)|rectal hyperplastic polyps?|rect\w*.{0,20}hyperplastic polyps?", "K62.1", False), (r"\bhyperplastic polyps?\b(?=.*(?:colon|cecum|sigmoid))(?!.*rect)|(?:colon|colonic|cecal|sigmoid)\b.{0,20}hyperplastic polyps?", "K63.5", False),
    (r"\badrenal incidentaloma|腎上腺偶發瘤", "D35.0#0- D44.1#0-", True),
    (r"\bcolostomy (?:care|closure|takedown|reversal)|(?:care|closure|takedown) of colostomy|(?:關閉|關)(?:大腸)?造口", "Z43.3", True), (r"\bileostomy (?:care|closure|takedown|reversal)|(?:closure|takedown) of ileostomy", "Z43.2", True),
    (r"\b(?:finger\s?tip|(?:index|middle|ring|little) finger|finger) amputation|amputation[^,，;]{0,8}finger", "S68", True),
)
_VISIT = r"(?:admi(?:t|ssion|tted)\b|\bhere\b|\bnow\b|\btoday\b|this (?:time|visit)|住院|入院|這次|本次|今[日天])[^,，;。]{0,18}?"
_TREAT = (("Z51.11", r"(?:C/T\b|chemo(?:therapy)?\b|CCRT\b|化療|化學治療)"), ("Z51.0", r"(?:R/T\b|(?-i:\bRT\b)(?=\s*(?:$|[,，;；。.)#+/&]|C?\d|today|now|本次|今|for\b|at\b|to\b|course|fraction|and\b|dose))|radio-?therapy\b|radiation therapy|CCRT\b|放療|電療|放射治療)"))
_ONLY_PLANNED = re.compile(r"\b(?:plan\w*|arrange\w*|consider\w*|discuss\w*|candidate|prepar\w*|refer\w*|port-?A?|evaluat\w*|before|refus\w*|suggest\w*|after|finished|completed|s/p|hold|off|not?|need\w*)\b|安排|考慮|建議|討論|準備|拒絕|評估|結束|完成|暫停", re.I)


def _visits(clause: str) -> Iterable[str]:
    """這一次就是來做化療、放療的。"""
    for code, treatment in _TREAT:
        for m in re.finditer(rf"{_VISIT}{treatment}|(?:^|[,，]\s*)for (?:\w+ )?{treatment}|{treatment}[^,，;。]{{0,18}}[,，]?\s*(?:today|now|this time|本次|今[日天])\s*C\d|(?:^|[,，]\s*){treatment}\s*(?:today|本次|今[日天])\s*(?=[,，;。]|$)", clause, re.I):
            term: Any = SimpleNamespace(code=code, skin=False)
            if phrases.refused(clause, [(m.start(), m.end(), term)], date.today().year):          # 家人的、沒有的
                continue
            if not _ONLY_PLANNED.search(clause[:m.end()].rsplit(",", 1)[-1].rsplit("，", 1)[-1]) and not re.match(r"\s*(?:port|evaluation|consult|eval|planning|induced|related)", clause[m.end():], re.I):
                yield code
                break


_CKD = re.compile(r"(?:CKD|慢性腎臟?病)\W{0,3}(?:stage|st\.?|g|第)?\s*([345])(a|b)?(?!\d)", re.I)
_FINGERS = (("index|食指", "01"), ("middle|中指", "23"), ("ring|無名指", "45"), ("little|小指", "67"))


def _amputated(clause: str) -> list[str]:
    side = _side(_Said(clause))
    digit = next((pair[side == "L"] for pattern, pair in _FINGERS if side in ("R", "L") and re.search(pattern, clause, re.I)), "9")
    level = "6" if re.search(r"tip|distal|DIP|指尖", clause, re.I) else ""
    return [f"S68.{one}{digit}A" for one in (("61", "62") if level else ("11", "61"))]


#: 「s/p cholecystectomy for GB stone」：已經切掉了
_TAKEN_OUT = re.compile(r"\bs/p\s+(?:[\w-]+\s+){0,3}?(?:\w*(?:ectomy|plasty|rrhaphy)|repair|LC|LA|TEP|TAPP)\s+(?:for|due to)\s+(?:[\w-]+\s+){0,2}$", re.I)


#: 「s/p Lt MRM」是左側，不是肝移植（LT）
_SIDE_NOT_LIVER = re.compile(r"s/p LT\.?\s+(?!for|in|due|on|with|and|x\b|status)[A-Za-z]", re.I)


def every_code() -> Iterable[str]:
    codes = {code for said in NAMES for code in said.split()} | {new for _old, _also, new in _ALSO_SAID} | {code for code, _pattern in _TREAT}
    codes |= {code for _pattern, template, _ask in _ALSO if template != "S68" for one in template.split() for side in ("", "R", "L") for code in tumours._sided(one, side)}
    codes |= {f"S68.{one}{digit}A" for one in ("11", "61", "62") for digit in "012345679"} | {f"H02.{kind}{n}" for kind in "00 01 02 03 04 05 10 11 12 13 14 15 83".split() for n in "123456"} | {"K57.20", "K64.5", "I83.009", "I83.019", "I83.029"} | {f"N60.{n}{side}" for n in "012489" for side in "129"}
    codes |= {f"K4{kind}.{n}{again}" for kind in "01" for n in "012349" for again in "01"} | {f"K{kind}.{n}" for kind in ("42", "44", "46") for n in "019"} | {f"K43.{n}" for n in "01234569"} | {"K43.7"}
    codes |= {f"C{kind}{area}" for kind in ("81.0", "81.1", "81.2", "81.3", "81.4", "81.7", "81.9", "82.0", "82.1", "82.2", "82.3", "82.4", "82.5", "82.6", "82.8", "82.9", "83.0", "83.1", "83.3", "83.5", "83.7", "83.8", "83.9", "84.4", "84.6", "84.7", "84.9", "84.Z", "85.1", "85.2", "85.8", "85.9") for area in "0123456789"}
    codes |= {"K61.0", *(f"L89.{where}{side}{stage}" for where in "02356" for side in "12" for stage in "0123469")}
    codes |= {"K35.20", "K35.30", "K35.31", "K35.32", "K35.33", "K35.80", "K35.891", "K82.A1", "Z85.71", "Z85.72", "R50.81"} | {f"K80.{n}" for n in "00 10 12 20 30 32 34 36 40 42 44 46 50 60 62 64 66 70".split()}
    codes |= {f"K64.{n}" for n in "0123"} | {f"N63.{side}{n}" for side in "12" for n in "01234"} | {f"N63.{part}{side}" for part in "34" for side in "12"} | {"N18.30", "N18.31", "N18.32", "N18.4", "N18.5"}
    codes |= {f"C{kind}{n}" for kind in "81.0 81.1 81.2 81.3 81.4 81.7 81.9 82.0 82.1 82.2 82.3 82.4 82.9 83.0 83.1 83.3 83.5 83.7 83.8 83.9 84.4 84.6 84.7 84.9 85.1 85.2 85.8 85.9".split() for n in "0123456789"}
    return codes | {f"C{kind}{n}" for kind in "90.0 90.1 91.0 91.1 91.4 91.5 91.9 92.0 92.1 92.4 92.9 93.0 93.1 94.0 94.2 95.0 95.9".split() for n in "012"}


def _stones(sure: list[Any], said: _Said) -> tuple[set[str], list[str]]:
    """膽結石合併膽囊炎、膽管炎：（要拿掉的代碼, 換成的代碼）。"""
    codes = {one.code for one in sure}
    bag = any(re.match(r"K80\.[0-2]", code) for code in codes)
    bag = bag or any(code[:3] == "K81" for code in codes) and said(r"(?<!renal )(?<!CBD )(?<!duct )(?:\bstones?\b|\bcalcul|lithiasis)|結石")
    colic = {one.code for one in sure if re.search("colic|絞痛", one.text, re.I)}      # 「GB stone, biliary colic」：石頭在膽囊
    if bag and "K80.50" in colic and not said(r"CBD|duct|總膽管"):
        return {"K80.50"}, []
    duct = any(re.match(r"K80\.[3-5]", code) for code in codes)
    if bag and any(code[:3] == "K85" for code in codes) or bag and said(r"stones?[- ](?:related|induced)|gallstone pancreatitis|結石(?:性|引起)"):
        return {code for code in codes if code[:4] == "K80."}, []       # 「acute pancreatitis, gallstone related」
    if not bag and not duct:
        return set(), []
    kinds = {code for code in codes if code[:3] == "K81"} | ({"K81.0"} if "K80.00" in codes else set()) | ({"K81.1"} if "K80.10" in codes else set())
    acute, chronic = bool(kinds & {"K81.0", "K81.2"}) or bool(kinds) and said(r"\bacute|急性"), bool(kinds & {"K81.1", "K81.2"})
    how = "6" if acute and chronic else "2" if acute else "4" if chronic else "0"
    drop = {code for code in codes if code[:3] in ("K80", "K81")}
    if bag and duct:
        drop |= {code for code in codes if code[:5] == "K83.0"}         # 官方：K83.0 排除「合併總膽管結石」
        new = f"K80.6{how}" if kinds else "K80.70"
    elif bag and kinds:
        new = {"6": "K80.12", "2": "K80.00"}.get(how, "K80.10")
    elif duct and kinds:
        new = f"K80.4{how}"
    elif duct and (tubes := {code for code in codes if code[:5] == "K83.0"}):
        new, drop = "K80.32" if said(r"acute cholangitis|急性膽管炎") else "K80.30", drop | tubes
    else:
        return set(), []
    return drop, [new, *(["K82.A1"] if kinds and said(_GANGRENE) else [])]


def settle(clause: str, found: list[Any], names: Mapping[str, str], make: Callable[..., Any]) -> list[Any]:
    """`found`：這句話病名表找到的。回傳換過代碼的；`make`：做一個新的 Finding。"""
    said = _Said(clause)
    new: list[Any] = []
    for one in found:
        if not one.doubt and one.code[0] == "K" and _TAKEN_OUT.search(clause[:max(clause.find(one.text), 0)]):
            one = one._replace(doubt=DOUBTFUL, quote=clause.strip()[:60])
        codes = [one.code]
        if one.doubt in ("", DOUBTFUL) and not one.own:
            for pattern, refine in _REFINE:
                if re.match(pattern, one.code):
                    codes = refine(one.code, said).split()
            codes = next((after.split() for before, also, after in _ALSO_SAID if re.fullmatch(before, codes[0]) and said(also)), codes)
            if not all(code in names for code in codes):             # 拼出來的代碼沒有這一個：用原來的
                codes = [one.code]
        if codes == [one.code]:
            new.append(one)
        else:
            new += [one._replace(code=code, name=names[code], own=one.own or len(codes) > 1) for code in codes]
    if not re.search(r"whipple'?s? disease|惠普爾", clause, re.I):         # 「arrange Whipple」是手術
        new = [one for one in new if one.code != "K90.81"]
    new = [one for one in new if one.code != "Z94.4" or not re.fullmatch(r"s/p lt\.?", one.text, re.I) or one.text[4:6] == "LT" and not _SIDE_NOT_LIVER.search(clause)]
    sure = [one for one in new if not one.doubt and not one.unsure]
    if any(one.code[:3] in ("K80", "K81") for one in sure):
        drop, joined = _stones(sure, said)
        if drop:
            first = next(one for one in sure if one.code in drop)
            new = [one for one in new if one not in sure or one.code not in drop]
            new += [first._replace(code=code, name=names[code], own=True) for code in joined]
    if any(one.code[0] == "C" for one in sure):                      # 「myeloma, bone lesions」
        new = [one for one in new if one.code != "M89.9"]
    hole = next((one for one in sure if re.match(r"K60\.[345]", one.code)), None)
    if hole and said("abscess|膿瘍"):                                  # 官方：K60 排除「合併膿瘍」，要用 K61
        new = [one for one in new if one.code != hole.code and one.code != "L02.91"]
        if not any(one.code[:3] == "K61" for one in new):
            new.append(hole._replace(code="K61.0", name=names["K61.0"], own=True))
    if any(one.code == "K35.33" for one in sure):
        new = [one for one in new if one.code[:3] != "K65" and one.code != "L02.91"]
    elif any(one.code[:4] == "K35." for one in sure):
        new = [one for one in new if one.code not in ("K65.0", "K65.9")]
    fever = next((one for one in sure if one.code[:3] == "D70"), None)
    if fever and said(r"(?<!a)febrile|(?<!no )fever|\bFN\b|發燒|發熱"):
        new = [one for one in new if one.code != "R50.9"] + [fever._replace(code="R50.81", name=names["R50.81"], own=True)]
    kidney = next((one for one in sure if one.code == "D63.1"), None)
    if kidney and (stage := _CKD.search(clause)) and not any(one.code[:3] == "N18" for one in new):
        code = "N18.3" + {"a": "1", "b": "2"}.get((stage[2] or "").lower(), "0") if stage[1] == "3" else f"N18.{stage[1]}"
        new.append(kidney._replace(code=code, name=names[code]))
    if tumours.is_over(clause):                                     # 淋巴瘤完全緩解、沒有在治療：現在的和以前的都列
        for one in [one for one in new if re.match("C8[1-5]", one.code) and not one.doubt and not one.skin]:
            past = "Z85.71" if one.code[:3] == "C81" else "Z85.72"
            new[new.index(one)] = one._replace(doubt=DOUBTFUL, quote=clause.strip()[:60])
            new.append(one._replace(code=past, name=names[past], doubt=DOUBTFUL, quote=clause.strip()[:60]))
    for pattern, template, ask in _ALSO:
        if (m := re.search(pattern, clause, re.I)) and not re.search(r"\b(?:no|without|deny|denied)\b[^,，;]*$|無|沒有", clause[:m.start()], re.I):
            side = _side(said)
            like: Any = SimpleNamespace(code=template.split("#")[0], skin=False)
            state = phrases.refused(clause, [(m.start(), m.end(), like)], date.today().year).get(0, "")
            if state in (phrases.SKIP, phrases.FAMILY):              # 「watch for …」「warned about …」
                continue
            if state == phrases.PAST and re.match(r"Z", template):   # 「s/p allo HSCT」說的就是現在的狀態
                state = ""
            doubt = state if state == phrases.DENIED else DOUBTFUL if ask or state or _NOT_BEFORE.search(clause[:m.start()]) or _NOT_AFTER.match(clause, m.end()) else ""
            for code in _amputated(clause) if template == "S68" else [tumours._sided(one, side)[0] for one in template.split()]:
                if code not in {one.code for one in new}:
                    new.append(make(code, names[code], m[0], doubt=doubt, quote=clause.strip()[:60] if doubt else ""))
    if any(one.code[:3] == "R92" for one in new):
        new = [one for one in new if one.code != "E83.59"]
    visits = [make(code, names[code], clause.strip()[:40]) for code in _visits(clause) if code not in {one.code for one in new}]
    return [*visits, *new]
