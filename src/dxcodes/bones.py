"""脊椎、關節和中風後遺症：第幾節、有沒有壓到神經、哪一側，照官方名稱換成合適的代碼。

脊椎的部位不列表：官方名稱去掉「cervical region」「C5-C6 level」這幾個字之後一樣的，就是同一個病的不同節段。
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from . import emergency, phrases
from .book import Book, visit
from .fractures import _levels

# ── 第幾節 ────────────────────────────────────────────────────────────
_REGION = re.compile(r",? ?(?:at |in )?\b((?:occipito-atlanto-axial|high cervical|mid-cervical|cervicothoracic|thoracolumbar|lumbosacral|sacral and sacrococcygeal|unspecified cervical|cervical|thoracic|lumbar) region(?:, unspecified level)?|C\d-C\d level|(?:unspecified site|site unspecified))", re.I)
_LEVELS = re.compile(r"(?<![A-Za-z0-9])[CTL]\s?-?\d{1,2}(?:\s*(?:[-/~,、&+]|and)\s*[CTLS]?\s?-?\d{1,2})*(?![\d.])|第?[一二三四五1-5]腰椎|第?[一二三四五六七八九十1-9]{1,2}胸椎", re.I)
_SAID = (("cervical", r"\bcervical\b|\bC[- ]?spine\b|\bneck\b|頸椎?"), ("cervicothoracic", r"cervico-?thoracic"), ("thoracolumbar", r"thoraco-?lumbar|\bTL spine|胸腰椎"), ("thoracic", r"\bthoracic\b|\bT[- ]?spine\b|胸椎"),
         ("lumbosacral", r"lumbo-?sacral|\bLS spine|腰薦椎"), ("lumbar", r"\blumbar\b|\bL[- ]?spine\b|腰椎?"))


def region(clause: str) -> tuple[str, str]:
    """（哪一段, 哪兩節之間）。「L5/S1」是腰薦椎；跨了兩段、看不出來就是空的。"""
    m = _LEVELS.search(clause)
    if not m:
        return next((name for name, said in _SAID if re.search(said, clause, re.I)), ""), ""
    text = m[0] + clause[m.end():m.end() + 3] if re.match(r"\s*[-/~]\s*S1", clause[m.end():], re.I) else m[0]
    levels = _levels(text)
    letters = {level[0] for level in levels}
    if re.search(r"L-?5\s*[-/~]\s*S?-?1\b", text, re.I):
        return "lumbosacral", ""
    if letters == {"C"}:
        numbers = sorted({int(level[1:]) for level in levels})
        between = f"C{numbers[0]}-C{numbers[1]} level" if len(numbers) == 2 and numbers[1] == numbers[0] + 1 else ""
        return "cervicothoracic" if re.search(r"C-?7\s*[-/~]\s*T-?1", clause, re.I) else "cervical", between
    if letters == {"T", "L"}:
        return "thoracolumbar", ""
    if len(letters) != 1:
        return "cervicothoracic" if letters == {"C", "T"} else "", ""
    return {"L": "lumbar", "T": "thoracic"}[letters.pop()], ""


class Spine:
    """每一個脊椎的病：去掉部位的名稱 → 部位 → 代碼。"""

    def __init__(self, book: Book) -> None:
        self._by_name: dict[str, dict[str, str]] = {}
        self._base: dict[str, tuple[str, str]] = {}
        for n in (n for family in ("M4", "M5") for n in book.under(family)):
            if visit(book.codes[n]) in ("", "A") and (m := _REGION.search(book.english[n])):
                base, where = _REGION.sub("", book.english[n]).lower(), m[1].lower()
                self._by_name.setdefault(base, {})[where] = book.codes[n]
                self._base[book.codes[n]] = base, where
        self.codes = frozenset(self._base)

    def at(self, code: str, clause: str) -> str:
        """沒寫部位的代碼 → 句子裡寫的那一節；沒有更明確的回原來的。"""
        code = "M47.819" if code == "M47.9" and region(clause)[0] else code      # 索引「Spondylosis, without myelopathy or radiculopathy」
        if re.match(r"M51\.[0-389]", code) and region(clause)[0] == "cervical":        # M50 沒有許莫氏結節（M51.4）
            code = f"M50.{code[4]}0"
        if code[:5] in ("M48.0",) and (there := region(clause)[0]):
            return ("M48.062" if code == "M48.062" or affirmed(_CLAUDICATION, clause) else "M48.061") if there == "lumbar" else {"cervical": "M48.02", "cervicothoracic": "M48.03", "thoracic": "M48.04", "thoracolumbar": "M48.05", "lumbosacral": "M48.07"}[there]
        base, where = self._base.get(code, ("", ""))
        if not base or not re.match("unspecified|site|cervical|lumbar", where):
            return code
        there, between = region(clause)
        rows = self._by_name[base]
        if code[:3] == "M50" and between:
            return rows.get(between.lower()) or rows.get({"C2-C3 level": "high cervical region", "C3-C4 level": "high cervical region"}.get(between, ""), code)
        return rows.get(f"{there} region", code) if there else code


# ── 兩個寫在一起的 ────────────────────────────────────────────────────
_CLAUDICATION = re.compile(r"neurogenic (?:intermittent )?claudication|\bNIC\b|神經性(?:間歇性)?跛行|間歇性跛行", re.I)
_NO = re.compile(r"\b(?:no|without|denied|denies|not|r/o)\b[^,;，；]{0,25}$|(?:無|沒有|否認)[^,;，；]{0,6}$", re.I)


def affirmed(pattern: re.Pattern[str], clause: str) -> bool:
    """這句話寫了，而且不是「no …」「r/o …」。"""
    return any(not _NO.search(clause[:m.start()]) and not phrases.DENIES.search(clause[:m.start()][-30:]) for m in pattern.finditer(clause))


def joined(codes: Iterable[str], names: Mapping[str, str]) -> dict[str, tuple[str, str]]:
    """一起寫的兩個病有合併的代碼：原來的代碼 → （新的代碼, 併掉的那一個）。官方註明兩個不可以並列（Excludes1）。"""
    codes = list(codes)
    nerve = next((code for code in codes if re.match(r"M54\.[134]", code)), "")
    cord = next((code for code in codes if code in ("G95.9", "G95.20", "G95.29", "G99.2")), "")
    changes: dict[str, tuple[str, str]] = {}
    for code in codes:
        if code[:5] == "M84.4" and any(re.match(r"C79\.5|C4[01]|C90\.0", one) for one in codes) and f"M84.5{code[5:]}" in names:       # 腫瘤造成的病理性骨折
            changes[code] = f"M84.5{code[5:]}", ""
            continue
        if code[:5] == "M48.8" and cord:                    # 後縱韌帶骨化：索引沒有合併的代碼，脊髓病變另寫 G99.2
            if cord != "G99.2":
                changes[cord] = "G99.2", ""
            continue
        for why, digit in ((cord, "0"), (nerve, "1")):
            new = ""
            if why and re.match(r"M5[01]\.[239]", code):
                new = f"{code[:4]}{digit}{code[5:]}"
            elif why and code[:5] == "M47.8":               # 頸椎退化：脊髓病變 M47.1-、神經根病變 M47.2-
                new = f"M47.{int(digit == '1') + 1}{code[-1]}"
            if new and new in names:
                changes[code] = new, why
                break
    if not changes and nerve[:5] == "M54.3" and (back := next((code for code in codes if code[:5] == "M54.5"), "")):
        changes[nerve] = f"M54.4{nerve[-1]}", back
    return changes


# ── 細節 ──────────────────────────────────────────────────────────────
_ARTERY = (("I60.2", r"\bA-?com|anterior communicating|\bACoA\b"), ("I60.3", r"\bP-?com|posterior communicating|\bPCoA\b"), ("I60.4", r"\bbasilar"), ("I60.5", r"vertebral arter|\bVA\b|\bPICA\b"), ("I60.1", r"\bMCA\b|middle cerebral"), ("I60.0", r"\bICA\b|carotid"))
_INSIDE = re.compile(r"cerebral|cranial|brain|frontal|parietal|temporal|occipital|convexity|falx|falcine|sphenoid|parasagittal|\bCPA?\b|cerebello|olfactory|sella|tentori|petrocliv|foramen magnum|腦|顱", re.I)


#: 哪個關節 → 退化性關節炎：沒寫、創傷後、續發、原發
_WORN_JOINT = ((r"\bknees?\b|膝", "M17.9", "M17.30", "M17.5", "M17.10"), (r"\bhips?\b|髖", "M16.9", "M16.50", "M16.7", "M16.10"), (r"\bshoulders?\b|肩", "M19.019", "M19.119", "M19.219", "M19.019"), (r"\belbows?\b|肘", "M19.029", "M19.129", "M19.229", "M19.029"),
               (r"\bwrists?\b|腕", "M19.039", "M19.139", "M19.239", "M19.039"), (r"\bankles?\b|踝", "M19.079", "M19.179", "M19.279", "M19.079"))
#: 官方第六碼都照同一個順序分部位的病：骨髓炎、腱鞘囊腫、關節攣縮、僵直
_AFTER_INJURY = re.compile(r"post-?\s?traumatic|after (?:trauma|fracture)|創傷(?:性|後)", re.I)
_POST_TRAUMATIC = {"M16.1": "M16.5", "M16.0": "M16.4", "M17.1": "M17.3", "M17.0": "M17.2", "M18.1": "M18.3", "M18.0": "M18.2", "M19.0": "M19.1", "M19.9": "M19.9"}
_VESSELS = (("1", r"\barms?\b|\bhands?\b|finger|forearm|shoulder|upper (?:limb|extremity)|手|前臂|上肢"), ("2", r"\blegs?\b|\bfoot\b|\btoes?\b|thigh|calf|knee|lower (?:limb|extremity)|腳|足|腿|下肢"), ("9", r"\bears?\b|\bface\b|cheek|\blips?\b|neck|chest|\bback\b|scalp|耳|臉|唇|頸"))
_BENIGN = (("3", r"calcane|metatars|\btoes?\b|talus|\bfoot\b|patella|趾|跟骨"), ("2", r"femur|femoral|tibia|fibula|\bknee\b|股骨|脛骨|腓骨"), ("1", r"finger|metacarp|phalan|\bhand\b|thumb|手指|掌骨|指骨"), ("0", r"humer|radius|ulna|scapula|肱骨|橈骨|尺骨|肩胛"),
           ("6", r"vertebra|spine|脊椎"), ("7", r"\bribs?\b|sternum|clavicle|肋骨|鎖骨"), ("8", r"pelvi|sacr|ili(?:um|ac)|骨盆"), ("5", r"mandib|lower jaw|下顎"))
_LIMBS = ("M86.1", "M86.6", "M67.4", "M24.5", "M24.6")
_LIMB = (("7", r"\bankles?\b|\btoes?\b|趾|\bfoot\b|\bfeet\b|calcane|metatars|踝|足|腳掌"), ("6", r"\bknees?\b|tibia|fibula|lower leg|膝|小腿|脛骨"), ("5", r"\bhips?\b|femur|thigh|髖|股骨|大腿"), ("4", r"\bhands?\b|finger|metacarp|手掌|手指"),
         ("3", r"\bwrists?\b|radius|ulna|forearm|腕|前臂|橈骨|尺骨"), ("2", r"\belbows?\b|humer|upper arm|肘|肱骨"), ("1", r"\bshoulders?\b|clavicle|scapula|肩"))
#: 下肢深部靜脈栓塞是哪一條靜脈
_VEINS = (("1", r"femoral|股靜脈"), ("2", r"iliac|髂"), ("3", r"popliteal|膕"), ("4", r"tibial|脛"))
_PARTLY, _WHOLLY = re.compile(r"incomplete|不完全|(?:ASIA|AIS)\s*[-:]?\s*[B-D]\b", re.I), re.compile(r"complete|完全|(?:ASIA|AIS)\s*[-:]?\s*A\b", re.I)
_LOBES = (("C71.1", r"frontal|額葉"), ("C71.2", r"temporal|顳葉"), ("C71.3", r"parietal|頂葉"), ("C71.4", r"occipital|枕葉"), ("C71.5", r"ventric|腦室"), ("C71.6", r"cerebell|小腦"), ("C71.7", r"brain ?stem|pons|pontine|medulla|midbrain|腦幹"), ("C71.0", r"thalam|basal ganglia|視丘"))


def finer(code: str, clause: str) -> str:
    """名稱比對找不到、但句子寫明了的細節。"""
    if code[:5] == "M75.1" and code[5:6] == "0":            # 旋轉肌腱：全層、部分
        if re.search(r"\b(?:incomplete|partial)|部分", clause, re.I):
            return f"M75.11{code[-1]}"
        return f"M75.12{code[-1]}" if re.search(r"\bcomplete|full[- ]thickness|massive|全層|完全", clause, re.I) else code
    if code[:3] in ("M16", "M17", "M18", "M19") and _AFTER_INJURY.search(clause) and code[:5] in _POST_TRAUMATIC:
        return _POST_TRAUMATIC[code[:5]] + code[5:]
    if code == "D16.9" and (bone := next((digit for digit, said in _BENIGN if re.search(said, clause, re.I)), "")):       # 骨頭的良性腫瘤：長骨、短骨、上下肢
        return f"D16.{bone}{ {'right': '1', 'left': '2'}.get(only_side(clause), '0')}" if bone in "0123" else f"D16.{bone}"
    if code in ("Q28.2", "Q27.30", "Q27.9") and re.search(r"\bAVM\b|\bAV malform|arterio-?venous|動靜脈畸形", clause, re.I) and (at := next((digit for digit, said in _VESSELS if re.search(said, clause, re.I)), "")):      # 腦以外的動靜脈畸形
        return f"Q27.3{at}"
    if code == "M86.9" and (turned := re.search(r"\b(?:(acute)|chronic|old)\b|(急性)|慢性", clause, re.I)):
        return finer("M86.10" if turned[1] or turned[2] else "M86.60", clause)
    if code in ("G82.20", "G82.50") and (kind := 2 if _PARTLY.search(clause) else 1 if _WHOLLY.search(clause) else 0):
        level = re.search(r"\bC-?([1-7])\b", clause)
        return f"G82.2{kind}" if code == "G82.20" else f"G82.5{kind + 2 * (int(level[1]) > 4)}" if level else code
    if code[:6] == "M79.60":
        return emergency.aching(clause) or code
    if code[:5] in _LIMBS and code[5:] in ("0", "00", "9") and (part := next((digit for digit, said in _LIMB if re.search(said, clause, re.I)), "")):
        return f"{code[:5]}{part}{ {'right': '1', 'left': '2'}.get(only_side(clause), '3' if code[:3] == 'M24' and part == '7' else '9') }"
    if code == "I82.409" and not re.search(r"\barms?\b|upper (?:limb|ext)|subclavian|axillary|brachial|jugular|chronic|\bold\b|上肢|慢性", clause, re.I):
        vein = next((digit for digit, said in _VEINS if re.search(said, clause, re.I)), "0")
        return f"I82.4{vein}{ {'right': '1', 'left': '2'}.get(only_side(clause), '3' if re.search(r'bil|both|雙', clause, re.I) else '9') }"
    if code == "I89.0" and re.search(r"mastectomy|\bMRM\b|乳[房癌][^,;，；]{0,6}(?:切除|術後)", clause, re.I):
        return "I97.2"
    if code == "D18.00" and _INSIDE.search(clause):
        return "D18.02"
    if code == "K57.92" and re.search(r"sigmoid|colon|cec|乙狀|大腸|盲腸", clause, re.I):
        return "K57.32"
    if code[:4] in ("I66.", "I65."):
        artery, kind = next(((artery, kind) for artery, kind, said in (("I66.0", "s", r"\bMCA\b|middle cerebral"), ("I66.1", "s", r"\bACA\b|anterior cerebral"), ("I66.2", "s", r"\bPCA\b|posterior cerebral"), ("I65.0", "s", r"vertebral|\bVA\b"),
                                                                   ("I65.1", "", r"basilar"), ("I65.2", "s", r"carotid|\bC?ICA\b")) if re.search(said, clause, re.I)), ("", ""))
        side = {"right": "1", "left": "2"}.get(only_side(clause), "3" if re.search(r"\bbil|both|雙", clause, re.I) else "9")
        return artery + (side if kind else "") if artery else code
    if code == "G06.2":
        return "G06.1" if region(clause)[0] or re.search(r"spinal|脊", clause, re.I) else "G06.0" if _INSIDE.search(clause) else code
    if code == "I62.00":
        return next((new for new, said in (("I62.02", "subacute|亞急性"), ("I62.03", "chronic|慢性"), ("I62.01", "acute|急性")) if re.search(said, clause, re.I)), code)
    if code in ("M87.9", "M87.00") and re.search(r"femoral head|\bhips?\b|股骨頭|髖", clause, re.I):
        return "M87.059"
    if code == "C71.9":
        return next((new for new, said in _LOBES if re.search(said, clause, re.I)), code)
    if code == "I21.3":
        return next((new for new, said in (("I21.02", r"\bLAD\b"), ("I21.11", r"\bRCA\b"), ("I21.21", r"\bLCX\b"), ("I21.09", r"anterior|前壁"), ("I21.19", r"inferior|下壁"), ("I21.29", r"lateral|posterior|側壁|後壁")) if re.search(said, clause, re.I)), code)
    if code == "D32.9":
        return "D32.1" if re.search(r"spinal|脊[椎髓]|\b[CTL]\d", clause, re.I) else "D32.0" if _INSIDE.search(clause) else code
    if code == "I63.9" and (artery := next((n for n, said in (("1", r"\bMCA\b|middle cerebral"), ("2", r"\bACA\b|anterior cerebral"), ("3", r"\bPCA\b|posterior cerebral"), ("4", r"\b(?:PICA|AICA|SCA)\b|cerebellar arter")) if re.search(said, clause, re.I)), "")):
        side = re.search(r"(?<![a-z])(right|left|r['’]?t|l['’]?t|bil\w*|[rl])(?![a-z])\W*(?:M[1-4]\W*)?(?:MCA|ACA|PCA|PICA|AICA|SCA|middle|anterior|posterior|cerebellar)|([左右])", clause, re.I)
        return f"I63.5{artery}{'9' if not side else {'r': '1', 'l': '2', '右': '1', '左': '2', 'b': '3'}[(side[1] or side[2])[0].lower()]}"
    if code == "I60.9":
        new = next((new for new, said in _ARTERY if re.search(said, clause, re.I)), "")
        side = "1" if re.search(r"(?<![a-z])(?:right|r['’]?t|r)(?![a-z])|右", clause, re.I) else "2" if re.search(r"(?<![a-z])(?:left|l['’]?t|l)(?![a-z])|左", clause, re.I) else "0"
        return new + side if new and new not in ("I60.2", "I60.4") else new or code
    if code in ("M19.90", "M19.91", "M19.92", "M19.93") and (found := next((row for row in _WORN_JOINT if re.search(row[0], clause, re.I)), None)) and not re.search(r"\bCMC|carpo-?metacarpal|thumb base", clause, re.I):
        return found[2 if re.search(r"post-?traumatic|創傷後", clause, re.I) else 3 if re.search(r"secondary|續發", clause, re.I) else 4 if re.search(r"primary|原發", clause, re.I) else 1]
    if code in ("M19.90", "M19.049", "M19.041", "M19.042") and re.search(r"\bCMC|carpo-?metacarpal|thumb base", clause, re.I):
        sides = {"r" if m[0][0].lower() in "r右" else "l" if m[0][0].lower() in "l左" else "b" for m in re.finditer(r"(?<![a-z])(?:right|left|r['’]?t|l['’]?t|bil\w*)(?![a-z])|[左右雙]", clause, re.I)}
        return "M18.0" if "b" in sides or len(sides) > 1 else {"r": "M18.11", "l": "M18.12"}.get(next(iter(sides), ""), "M18.9")
    if code[:6] == "M48.06" and affirmed(_CLAUDICATION, clause):
        return "M48.062"
    return code


#: 官方名稱裡的部位 → 病歷寫哪幾個部位算同一處
SAME_PLACE = {"knee": "knee", "hip": "hip", "shoulder": "shoulder", "elbow": "elbow", "wrist": "wrist", "hand": "hand palm handback finger thumb", "ankle": "ankle", "foot": "foot great toe",
              "arm": "arm hand palm handback finger thumb wrist forearm elbow", "finger": "finger thumb", "thumb": "thumb", "leg": "leg", "toe": "toe great"}


def only_side(clause: str) -> str:
    """整句只提到一側時是哪一側。"""
    right, left = (bool(re.search(said, clause, re.I)) for said in (r"(?<![a-z])(?:right|r['’]?t|r)(?![a-z])|右", r"(?<![a-z])(?:left|l['’]?t|l)(?![a-z])|左"))
    return "" if right is left else "right" if right else "left"


def palsied_side(clause: str, lefty: bool) -> str:
    """偏癱最後一碼：右慣用1、左慣用2、右非慣用3、左非慣用4；沒寫慣用手時右側算慣用側、左側不算。"""
    right, left = (re.search(said, clause, re.I) for said in (r"(?<![a-z])(?:right|r['’]?t|r)(?![a-z])|右", r"(?<![a-z])(?:left(?![- ]?hand)|l['’]?t|l)(?![a-z])|左(?!手慣|撇)"))
    if bool(right) is bool(left):
        return ""
    return ("3" if lefty else "1") if right else ("2" if lefty else "4")


# ── 中風後遺症 ────────────────────────────────────────────────────────
_KINDS = (("0", r"\bSAH\b|subarachnoid ha?emorrhage|蜘蛛[網膜]*下腔出血"), ("1", r"\bICH\b|intra-?cerebral ha?emorrhage|ha?emorrhagic (?:stroke|CVA)|(?:cerebral|putaminal|thalamic|basal ganglia|pontine|cerebellar|brain) ha?emorrhage|腦出血|出血性腦?中風"),
          ("3", r"infarct\w*|ischa?emic (?:stroke|CVA)|腦梗塞|缺血性腦?中風|腦栓塞"), ("", r"\bstrokes?\b|\bCVAs?\b|中風"))
_OLD = re.compile(r"\bold\b|\bs/p\b|sequelae?|\bpost-?|\bafter\b|\bfollowing\b|\bsince\b|\bprevious|\bprior\b|\bhx\b|\bh/o\b|history of|years? ago|yrs? ago|(?<!\d)(?:[2-9]|1\d|two|three|six)\s*(?:months?|mos?)\s*ago|residual|後遺症|陳舊|舊|曾|年前|[2-9二三四五六七八九]\s*個?月前|中風後", re.I)
_ACUTE = re.compile(r"\bacute\b|\brecent\b|new[- ]onset|\btoday\b|hours? ago|hrs? ago|days? ago|yesterday|this morning|r-?tPA|thrombectomy|急性|今天|今早|昨天|小時前|天前", re.I)
_LEFT_WITH = (("20", r"\baphasia|失語"), ("21", r"dysphasia"), ("22", r"dysarthria|slurred speech|構音"), ("91", r"dysphagia|swallowing (?:difficulty|disorder|disturbance)|吞嚥"), ("92", r"facial (?:palsy|weakness|droop)|顏面神經|嘴歪|顏面無力"), ("93", r"ataxia|步態失調|運動失調"),
              ("19", r"cognitive (?:deficit|impairment|dysfunction)|認知"))
_HALF = re.compile(r"hemi-?(?:plegia|paresis|paretic|plegic)|偏癱|半側(?:肢體)?無力|半身不遂|[左右]側?(?:肢體|手腳|偏)無力", re.I)


#: 家人中風；後面才寫沒有、排除；同一句寫了別的病，吞嚥困難、臉歪就是那個病的
_KIN = re.compile(r"\b(?:F/?H|family)\b|\b(?:grand)?(?:father|mother)\b|\b(?:brother|sister|son|daughter|wife|husband|uncle|aunt)\b|家族|家人|[父母兄弟姊姐妹夫妻]", re.I)
_TAKEN_BACK = re.compile(r"(?:\s*[,，(（]?\s*(?:right|left|bilateral|[RL]|[左右]側?)(?![a-z])[)）]?)?\s*(?:[(（]\s*[-−–?？]\s*[)）]|[?？]|[,，(（:]?\s*(?:(?:is|was|has been|to be|already)\s+)*(?:ruled out|excluded|denied|unlikely|less likely|resolved|recovered|negative|r/o|rule out|已?排除|否認|已?恢復))", re.I)
_OTHER_CAUSE = re.compile(r"\bbell|GERD|reflux|esophag|achalasia|parkinson|alzheimer|dement|\bALS\b|\bMS\b|sclerosis|myasthenia|\bMG\b|zoster|ramsay|parotid|tumou?r|cancer|carcinoma|\bNPC\b|\bSCC\b|\bca\b|\bPD\b|\bAD\b|encephal|delirium|depress|trauma|injury|\bTBI\b|cerebell(?:ar degeneration|itis)|貝爾|逆流|食道|失智|巴金森|帕金森|癌|瘤|皰疹|外傷", re.I)
_OLD_STROKE = re.compile("|".join(said for _kind, said in _KINDS), re.I)


def after_stroke(history: Iterable[str], plan: Iterable[str], lefty: bool, this_year: int) -> tuple[list[tuple[str, str]], bool]:
    """以前中風、這次診斷欄寫了留下什麼：（（代碼, 寫的字）…, 確不確定）。出血、梗塞各有各的代碼，兩種都寫過就列出來問。"""
    plan = [clause for clause in plan if not re.search(r"\br/o\b|suspect|疑", clause, re.I)]
    history = [clause for clause in history if not _KIN.search(clause)]
    kinds: set[str] = set()
    old = acute = False
    for clause in (*history, *plan):
        hit = next(((kind, said) for kind, said in _KINDS if affirmed(re.compile(said, re.I), clause)), None)
        if not hit:
            continue
        year = re.search(r"(?<!\d)(20\d\d)(?!\d)", clause)
        old = old or bool(_OLD.search(clause)) or bool(year and int(year[1]) < this_year)
        acute = acute or bool(_ACUTE.search(clause))
        kinds.update(kind for kind, said in _KINDS if affirmed(re.compile(said, re.I), clause))
    if not kinds or not old or acute:
        return [], True
    real = kinds - {""}
    kind = next(iter(sorted(real)), "3")
    found: list[tuple[str, str]] = []
    for clause in plan:
        if affirmed(_HALF, clause) and (m := next((m for m in _HALF.finditer(clause) if not _TAKEN_BACK.match(clause, m.end())), None)):
            said = m[0]                                     # 只看「偏癱」附近的左右：「left MCA infarct with right hemiplegia」
            near = clause[max(0, m.start() - 14):m.end() + 14]
            before = clause[max(0, m.start() - 14):m.end()]
            found.append((f"I69.{kind}5{palsied_side(before, lefty) or palsied_side(near, lefty) or '9'}", said))
        for digits, said in _LEFT_WITH:
            pattern = re.compile(said, re.I)
            if (m := pattern.search(clause)) and affirmed(pattern, clause) and not _TAKEN_BACK.match(clause, m.end()) and (not _OTHER_CAUSE.search(clause) or _OLD_STROKE.search(clause)):
                found.append((f"I69.{kind}{digits}", pattern.search(clause)[0]))        # type: ignore[index]
    return list(dict(found).items()), len(real) < 2


def stroke_codes() -> set[str]:
    return {f"I69.{kind}{digits}" for kind in "013" for digits in ("51", "52", "53", "54", "59", *(digits for digits, _said in _LEFT_WITH))}


CODES = frozenset({"I97.2", *(f"I82.4{vein}{side}" for vein in "01234" for side in "1239"), "M75.110", "M75.111", "M75.112", "M75.120", "M75.121", "M75.122", "G82.21", "G82.22", "G82.51", "G82.52", "G82.53", "G82.54", "D32.0", "D32.1", "I60.2", "I60.4", *(f"I63.5{artery}{side}" for artery in "1234" for side in "1239"), *(f"{artery}{side}" for artery in ("I60.0", "I60.1", "I60.3", "I60.5") for side in "012"),
                   "M87.059", *(new for new, _said in _LOBES), *(code for row in _WORN_JOINT for code in row[1:]), *(f"{stem}{part}{side}" for stem in _LIMBS for part in "1234567" for side in ("123" if stem[:3] == "M24" and part == "7" else "129")), "M50.30", "M50.20", "M50.00", "M50.10", "M50.80", "M50.90", *(f"D16.{n}{side}" for n in "0123" for side in "012"), "D16.5", "D16.6", "D16.7", "D16.8", "M19.149", *(f"{artery}{side}" for artery in ("I65.0", "I65.2", "I66.0", "I66.1", "I66.2") for side in "1239"), "I65.1", "D18.02", "K57.32", "G99.2", "M75.80", "G06.0", "G06.1", *(f"M84.5{n}{side}X{how}" if n == "8" else f"M84.5{n}{side}{how}" for n in "123456" for side in ("1", "2") for how in "AD" if n != "8"), "I21.02", "I21.11", "I21.21", "I21.09", "I21.19", "I21.29", "I62.00", "I62.01", "I62.02", "I62.03", "M47.819", "M18.0", "M18.9", "M18.11", "M18.12", "M48.062", "G81.91", "G81.92", "G81.93", "G81.94", "M54.40", "M54.41", "M54.42", "M80.08XA", "M80.08XD", "M48.50XA"}) | stroke_codes()
