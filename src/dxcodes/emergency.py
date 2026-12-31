"""急診常寫的診斷：中毒、異物、熱傷害、頭部外傷，還有「胸痛」「昏厥」這種症狀本身就是診斷的。

中毒要看是不是故意的（1 意外、2 自殺、3 他人加害、4 寫了無法判定）；沒寫就幾種都列出來問，不先勾。
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from .fractures import _ends, Broken, Story, _around, _dotted, _seven, _sides_in
from .quick import rule

# ── 中毒 ──────────────────────────────────────────────────────────────
#: 「*」的地方填是不是故意的。藥名照官方藥物與化學物質表的分類。
_POISONS: tuple[tuple[str, str], ...] = (
    ("T426X*", r"zolpidem|stilnox|zopiclone|imovane|使蒂諾斯|gabapentin|pregabalin|lyrica"),
    ("T424X*", r"benzodiazepines?|\bBZDs?\b|\w{3,}(?:zolam|zepam)\b|xanax|ativan|valium|eurodin|rivotril|安眠鎮靜"),
    ("T391X*", r"acetaminophen|paracetamol|panadol|scanol|tylenol|普拿疼"),
    ("T3901*", r"aspirin|阿斯匹[靈林]"), ("T3939*", r"NSAIDs?|diclofenac|voltaren"), ("T3931*", r"ibuprofen|naproxen"),
    ("T4301*", r"tricyclic|\bTCAs?\b|amitriptyline|imipramine"), ("T4322*", r"\bSSRIs?\b|fluoxetine|sertraline|escitalopram|paroxetine|prozac|zoloft"),
    ("T4359*", r"quetiapine|seroquel|olanzapine|risperidone|antipsychotics?"), ("T4365*", r"methamphetamine|安非他命"), ("T4362*", r"amphetamines?"), ("T4361*", r"caffeine|咖啡因"),
    ("T401X*", r"heroin|海洛因"), ("T403X*", r"methadone"), ("T383X*", r"insulin|metformin|sulfonylurea|glimepiride|胰島素|降血糖藥"),
    ("T461X*", r"amlodipine|calcium channel blockers?|\bCCBs?\b|nifedipine|diltiazem|verapamil"), ("T447X*", r"beta[- ]?blockers?|propranolol|inderal"), ("T460X*", r"digoxin"), ("T4551*", r"warfarin|coumadin"),
    ("T450X*", r"anti-?histamines?|diphenhydramine|抗組織胺"),
    ("T603X*", r"paraquat|glyphosate|herbicides?|round-?up|巴拉刈|年年春|嘉磷塞|除草劑"), ("T600X*", r"organo-?phosph\w*|carbamates?|有機磷"), ("T604X*", r"rodenticides?|superwarfarin|老鼠藥|殺鼠劑"), ("T609*X", r"pesticides?|insecticides?|農藥|殺蟲劑"),
    ("T582X*", r"charcoal[- ]burning|charcoal|燒炭"), ("T581*X", r"(?:utility |natural )?gas (?:heater|leak)|瓦斯|熱水器"), ("T580*X", r"(?:car|vehicle) exhaust|廢氣"), ("T589*X", r"carbon monoxide|\bCO\b(?= (?:intox|poison))|一氧化碳"),
    ("T543X*", r"alkalis?|bleach|drain cleaner|漂白水|通樂|強鹼"), ("T542X*", r"(?:hydrochloric|sulfuric|strong) acids?|acid ingestion|鹽酸|硫酸|強酸"), ("T549*X", r"corrosives?|caustics?|腐蝕"),
    ("T511X*", r"methanol|甲醇"), ("T510X*", r"ethanol(?= (?:poison))"), ("T620X*", r"mushrooms?|毒菇|香菇中毒"), ("T611*X", r"scombroid"), ("T610*X", r"ciguatera"), ("T6177*", r"puffer ?fish|tetrodotoxin|河豚"),
    ("T550X*", r"soaps?|detergents?|清潔劑|洗碗精"), ("T5091*", r"(?:multiple|mixed|poly) ?-?drugs?|多種藥物"), ("T5090*", r"drugs?|medic(?:ation|ine)s?|pills?|unknown substance|藥物|藥|安眠藥"),
)
_TOOK = rule(r"\bover-?dos(?:e|age|ing)\b|\bOD\b(?= of )|\bintoxicat(?:ion|ed)|\bpoisoning\b|\bingestion\b|\btoxicity\b|中毒|過量|誤[食服]|吞[食服藥]|喝農藥|服毒", re.I)
_ON_PURPOSE = rule(r"suicid|self[- ]?harm|self[- ]?inflict|intentional(?<!un)|自殺|自傷|輕生|尋短|燒炭", re.I)
_NOT_ON_PURPOSE = rule(r"accident(?:al|ally)|un-?intentional|by mistake|誤[食服喝]|不慎|不小心|意外", re.I)
_CANNOT_TELL = rule(r"undetermined|intent unknown|unknown intent|無法判定", re.I)


def _why(clause: str, story: Story) -> str:
    text = f"{clause}\n{story.text}"
    denied = re.search(r"\b(?:no|denied|denies|without|not)\b[^,;\n]{0,20}suicid|(?:否認|無|沒有)[^,;，；\n]{0,4}(?:自殺|輕生)", text, re.I)
    return "4" if _CANNOT_TELL.search(text) else "" if denied and not _NOT_ON_PURPOSE.search(text) else "1" if _NOT_ON_PURPOSE.search(text) and (denied or not _ON_PURPOSE.search(text)) else "2" if _ON_PURPOSE.search(re.sub(r"un-?intentional", "", text, flags=re.I)) else ""


def _poisoned(clause: str, story: Story) -> Iterator[Broken]:
    if not (m := _TOOK.search(clause)) or re.search(r"digoxin toxicity|drug toxicity|food poisoning|食物中毒|alcohol|酒精", clause, re.I):
        return
    for stem, pattern in _POISONS:
        if what := re.search(rf"(?:{pattern})", clause, re.I):
            why = _why(clause, story)
            if stem == "T589*X" and re.search("charcoal|燒炭|木炭", story.text, re.I):         # 索引「Charcoal, fumes」
                stem = "T582X*"
            codes = tuple(_dotted(stem.replace("*", each), "A") for each in (why or "124"))
            yield Broken(min(m.start(), what.start()), max(m.end(), what.end()), codes, bool(why), not why)
            return


# ── 異物 ──────────────────────────────────────────────────────────────
_FISH = r"fish ?-?bones?|bones?|meat|food(?: bolus| impaction)?|seeds?|魚[刺骨]|骨頭|肉塊|食物"
_BODY = rule(rf"foreign (?:body|object)|\b(?:insects?|bugs?|cockroach|ants?|moths?) in\b|[小昆飛]蟲|蟑螂|\bFB\b|異物|{_FISH}|\bcoins?\b|硬幣|button batter(?:y|ies)|鈕扣電池", re.I)
_STUCK = (("T172", r"throat|pharyn\w*|tonsil\w*|vallecula|pyriform\w*|喉嚨|咽|扁桃腺|喉"), ("T181", r"esophag\w*|食道"), ("T182", r"stomach|gastric|胃"), ("T171", r"\bnos(?:e|tril)\w*|nasal|鼻"), ("T16", r"\bears?\b|ear canal|\bEAC\b|耳"),
          ("T150", r"corneal?|角膜"), ("T151", r"conjunctiv\w*|結膜"), ("T159", r"\beyes?\b|眼"))
_CAME_OUT = rule(r"sensation|\bfeel(?:s|ing)?\b|感|suspect|疑似|not (?:seen|found)|no (?:FB|foreign)", re.I)


def _stuck(clause: str) -> Iterator[Broken]:
    for m in _BODY.finditer(clause):
        low, high = _around(clause, m)
        said = clause[low:high] if any(re.search(pattern, clause[low:high], re.I) for _stem, pattern in _STUCK) else clause
        where = next((stem for stem, pattern in _STUCK if re.search(pattern, said, re.I)), "")
        plain = re.fullmatch("bones?|骨頭|food|食物|meat", m[0], re.I)
        if not where or _CAME_OUT.search(clause) or plain and not re.search(r"stuck|impact|foreign|異物|卡", clause, re.I):
            continue
        if re.match("insect|bug|cockroach|ant|moth|[小昆飛]蟲|蟑螂", m[0], re.I) and where not in ("T16", "T171"):
            continue
        sides = _sides_in(said)
        if where in ("T172", "T181"):
            kind = "28" if re.search(_FISH, clause, re.I) else "98" if re.search(r"coin|硬幣|batter|電池|toy|玩具|denture|假牙|pill|metal", clause, re.I) else "08"
            stems = [where + kind]
        elif where in ("T171", "T182"):
            stems = [where]
        elif where == "T16":
            stems = ["T16" + {"r": "1", "l": "2", "": "9"}[side] for side in sides]
        else:
            stems = [where + {"r": "1", "l": "2", "": "0"}[side] for side in sides]
        yield Broken(m.start(), m.end(), tuple(_dotted(stem, "A") for stem in stems), True, False)
        return


# ── 只有一個代碼的 ────────────────────────────────────────────────────
_PLAIN: tuple[tuple[str, str], ...] = (
    ("T6701", r"heat ?-?stroke|中暑(?!症狀)|熱中風"), ("T675", r"heat exhaustion|熱衰竭"), ("T671", r"heat syncope|熱昏厥"), ("T672", r"heat cramps?|中暑性?痙攣"), ("T7029", r"high[- ]altitude (?:sickness|illness)|acute mountain sickness|\bAMS\b(?= (?:after|at) )|高山症|高原反應"), ("T68", r"(?<!therapeutic )hypothermia|失溫"),
    ("T751", r"(?:near[- ])?drowning|溺水"), ("T754", r"electric(?:al)? (?:shock|injury)|electrocution|電擊傷|觸電"),
    ("S270", r"traumatic pneumo-?thorax|外傷性氣胸"), ("S271", r"traumatic hemo-?thorax|外傷性血胸"), ("S272", r"traumatic hemo-?pneumo-?thorax|外傷性氣血胸|外傷性血氣胸"),
    ("T59811", r"(?:smoke )?inhalation injury|smoke inhalation|濃煙嗆傷|吸入性(?:嗆傷|灼傷)"), ("T8484", r"(?:implant|hardware|plate|screw) (?:irritation|pain)|painful (?:implant|hardware|plate)"), ("T8509", r"(?:V-?P|ventriculo-?peritoneal|\bVA|LP) shunt (?:malfunction|dysfunction|obstruction)|shunt malfunction|引流管阻塞"),
    ("S36039", r"splenic laceration|spleen laceration|laceration of (?:the )?spleen|脾臟撕裂"), ("S36113", r"(?:liver|hepatic) laceration|laceration of (?:the )?liver|肝臟?撕裂"),
)
_HEAD = rule(r"(?:minor |mild |closed |blunt )?head (?:injury|trauma)|頭部(?:外傷|鈍傷|損傷|受傷)|頭部挫傷(?=後)", re.I)
_LEAFLET = rule(r"\s*(?:sheet|instruction|education|precaution|advice|leaflet|衛教|單張|須知|注意事項)", re.I)
#: 過敏性休克是吃了什麼
_ALLERGIC = rule(r"anaphyla(?:xis|ctic (?:shock|reaction))|過敏性休克", re.I)
_ATE = (("T7801", r"peanuts?|花生"), ("T7802", r"shrimps?|crabs?|shellfish|lobsters?|clams?|蝦|蟹|貝"), ("T7803", r"\bfish|魚"), ("T7805", r"nuts?\b|堅果"), ("T7807", r"milk|牛奶"), ("T7808", r"eggs?|蛋"), ("T7800", r"food|食物"))
_EYES = rule(r"(?:chemical|alkali|acid) (?:injury|burn)s?[^,;]{0,12}\beyes?\b|(?:ocular|eye) chemical (?:injury|burn)|(?:cornea\w*|eye) (?:chemical )?corrosion|眼[^,;，；]{0,4}化學(?:性)?(?:灼傷|傷害)|化學(?:性)?(?:灼傷|傷害)[^,;，；]{0,4}眼", re.I)


_BLACK = rule(r"(?:eyeball|globe|ocular|eye) contusion|contusion of[^,;]{0,12}(?:eyeball|globe|eye)\b|眼球(?:挫傷|鈍挫傷)|眼睛挫傷", re.I)
_TOOTH_OUT = rule(r"#\s?\d\d(?:\s*[,、/]\s*#?\d\d)*\s*(?:avulsion|avulsed|luxation|subluxation|脫落|脫位)|(?:tooth|teeth|dental|incisors?) (?:avulsion|luxation|subluxation)|avuls(?:ed|ion of) (?:tooth|teeth|#\s?\d\d)|牙齒(?:撞掉|脫落|脫位)", re.I)
_CORNEA = rule(r"corneal? abrasion|角膜(?:擦傷|破皮)", re.I)


def _eyes(clause: str) -> tuple[str, ...]:
    """哪一眼；OD、OS、OU 也算。"""
    return next((sides for short, sides in (("OD", ("r",)), ("OS", ("l",)), ("OU", ("r", "l"))) if re.search(rf"\b{short}\b", clause)), None) or _sides_in(clause)


def _pair(stem: str) -> tuple[str, str]:
    return _dotted(stem, "A"), _dotted(stem, "D")


def find(clause: str, story: Story) -> list[Broken]:
    found = [*_poisoned(clause, story), *_stuck(clause)]
    for stem, pattern in _PLAIN:
        found += [Broken(m.start(), m.end(), (_dotted(stem, "A"),), True, False) for m in re.finditer(pattern, clause, re.I)]
    for m in _EYES.finditer(clause):
        sides = _eyes(clause)
        found.append(Broken(m.start(), m.end(), tuple(_dotted(f"T266{'1' if side == 'r' else '2' if side == 'l' else '0'}", "A") for side in sides), True, False))
    if (m := _ALLERGIC.search(clause)) and (stem := next((stem for stem, said in _ATE if re.search(said, clause, re.I)), "")):
        found.append(Broken(m.start(), m.end(), (_dotted(stem, "A"),), True, False))
    if (m := _CORNEA.search(clause)) and not re.search(r"dystrophy|recurrent|erosion syndrome", clause, re.I):
        eyes = [_pair(f"S050{'1' if side == 'r' else '2' if side == 'l' else '0'}") for side in _eyes(clause)]
        found.append(_ends(clause, [first for first, _later in eyes], [later for _first, later in eyes], story if story.visit else story._replace(visit="A"), m.start(), m.end()))
    if (m := _TOOTH_OUT.search(clause)) and not re.search(r"chronic|\bold\b", clause, re.I):
        first, later = _pair("S032XX")
        found.append(_ends(clause, [first], [later], story, m.start(), m.end()))
    if (m := _BLACK.search(clause)) and not re.search(r"eyelid|眼皮|眼瞼", clause, re.I):
        eyes = [_pair(f"S051{'1' if side == 'r' else '2' if side == 'l' else '0'}") for side in _eyes(clause)]
        found.append(_ends(clause, [first for first, _later in eyes], [later for _first, later in eyes], story if story.visit else story._replace(visit="A"), m.start(), m.end()))
    if (m := _HEAD.search(clause)) and not _LEAFLET.match(clause, m.end()) and not re.search(r"\bold\b|hx|history|years? ago|年前", clause, re.I):
        # 有昏迷的「頭部外傷」官方歸到顱內傷害
        stem = f"S069X{story.fainted}" if story.fainted in "12349" else "S0990"
        first, later = _seven(stem)
        found.append(Broken(m.start(), m.end(), tuple(first if story.visit != "D" else later), True, False))
    return sorted(found)


def every_code() -> set[str]:
    found = {_dotted(stem.replace("*", why), "A") for stem, _pattern in _POISONS for why in "124"} | {_dotted(stem, "A") for stem, _pattern in _PLAIN}
    found |= {_dotted(stem, "A") for stem in ("T171", "T182", "T161", "T162", "T169", *(f"{part}{side}" for part in ("T150", "T151", "T159", "T266") for side in "012"), *(f"{part}{kind}" for part in ("T172", "T181") for kind in ("08", "28", "98")))}
    return found | {"S03.2XXA", "S03.2XXD"} | {_dotted(f"S050{n}", how) for n in "012" for how in "AD"} | {_dotted(f"S051{n}", how) for n in "012" for how in "AD"} | {_dotted(stem, "A") for stem, _said in _ATE} | {_dotted(f"S069X{n}", how) for n in "12349" for how in "AD"} | {"S09.90XA", "S09.90XD"}


# ── 症狀就是診斷 ──────────────────────────────────────────────────────
#: 官方索引的說法之外，病歷常寫的
_SYMPTOMS: tuple[tuple[str, str], ...] = (
    ("R10.31", r"(?:RLQ|right lower quadrant|右下腹)(?: abd(?:omen|ominal|\.)?)?\s*(?:pain|痛)"), ("R10.32", r"(?:LLQ|left lower quadrant|左下腹)(?: abd(?:omen|ominal|\.)?)?\s*(?:pain|痛)"),
    ("R10.11", r"(?:RUQ|right upper quadrant|右上腹)(?: abd(?:omen|ominal|\.)?)?\s*(?:pain|痛)"), ("R10.12", r"(?:LUQ|left upper quadrant|左上腹)(?: abd(?:omen|ominal|\.)?)?\s*(?:pain|痛)"),
    ("R10.13", r"abdominal pain,? (?:at |over |in )?(?:the )?epigastri\w+(?: area| region)?|(?:epigastric|epigastralgia|epigastrium|上腹)\s*(?:pain|悶痛|痛)?"), ("R10.30", r"(?:lower abd(?:omen|ominal|\.)?|下腹)\s*(?:pain|痛)"), ("R10.10", r"upper abd(?:omen|ominal|\.)? pain"),
    ("R10.84", r"(?:diffuse|generalized) abd(?:omen|ominal|\.)? pain"), ("R10.9", r"(?:acute )?(?:whole )?abd(?:omen|ominal|\.)? pain|腹痛|肚子痛|flank pain|腰側痛"),
    ("R07.89", r"(?:atypical|non-?cardiac|musculoskeletal|chest wall)(?: chest)? pain|胸壁痛"), ("R07.9", r"chest (?:pain|tightness|discomfort)|胸痛|胸悶"), ("R55", r"(?:near[- ]|vasovagal )?syncope|vasovagal (?:attack|reaction)|fainting|collapse|昏厥|暈厥|暈倒|昏倒"),
    ("R42", r"dizziness|vertigo|頭暈|眩暈|暈眩"), ("R51.9", r"headache|頭痛"), ("R50.9", r"fever(?: of unknown origin)?|\bFUO\b|發燒|發熱"), ("R06.02", r"shortness of breath|\bSOB\b|呼吸急促"), ("R06.00", r"dyspnea|呼吸困難|喘"),
    ("R00.2", r"palpitations?|心悸"), ("R04.0", r"epistaxis|nose ?bleed(?:ing)?|流鼻血|鼻出血"), ("R04.2", r"hemoptysis|咳血"), ("R31.9", r"hematuria|血尿"), ("R33.9", r"(?:acute )?urin(?:e|ary) retention|\bAUR\b|尿滯留"),
    ("R11.2", r"nausea (?:and|with|&) vomiting|\bN/V\b|噁心嘔吐"), ("R11.10", r"vomiting|嘔吐"), ("R11.0", r"nausea|噁心"), ("R19.7", r"diarrhea|腹瀉|拉肚子"), ("R56.9", r"(?:seizure|convulsion)s?(?: attack)?|抽搐"), ("R56.00", r"(?:simple )?febrile (?:seizure|convulsion)s?|熱性痙攣"),
    ("R13.12", r"oropharyngeal dysphagia"), ("R13.10", r"dysphagia|swallowing (?:difficulty|disorder)|吞嚥困難|吞嚥障礙"), ("R47.01", r"aphasia|失語症?"), ("R47.1", r"dysarthria|構音困難"),
    ("R26.9", r"(?:gait|walking) (?:disturbance|disorder|difficulty|abnormality)|步態不穩|走路不穩"), ("R26.89", r"unstead(?:y|iness)(?: gait| of gait)?"), ("R25.2", r"(?:leg |muscle |calf )?cramps?(?: pain)?|抽筋"), ("R27.0", r"ataxia"),
    ("R29.6", r"(?:repeated|recurrent|frequent) falls?|反覆跌倒"), ("R53.81", r"debility|deconditioning|malaise|體能衰退"), ("Z74.01", r"bed-?ridden(?: status)?|長期臥床"), ("R06.4", r"hyperventilation|過度換氣"),
    ("R40.20", r"coma|昏迷"), ("R57.9", r"shock|休克"), ("R73.9", r"hyperglycemia|高血糖"), ("G83.9", r"paralysis"), ("R20.2", r"(?:hand |foot |limb |leg )?numbness|paresthesia|手麻|腳麻|麻木"),
    ("R41.82", r"altered mental status|\bAMS\b|conscious(?:ness)? (?:change|disturbance)|意識(?:改變|障礙|不清|變化|混亂)"), ("R53.83", r"fatigue|tiredness|疲倦|倦怠|容易累"), ("R53.1", r"(?:general(?:ized)? )?weakness|全身無力"), ("R05.9", r"(?:dry )?cough|乾?咳嗽|乾咳"), ("R06.6", r"hiccups?|打嗝"), ("R45.851", r"suicidal ideation|自殺意念"),
)
_HEAD_WORDS = rule(r"^\s*(?:(?:imp(?:ression)?|A|Dx|diagnosis|assessment|診斷)\s*[:：]\s*)?(?:[#*•-]|\(?\d{1,2}[.)、:：])?\s*(?:acute|new(?:[- ]onset)?|sudden(?:[- ]onset)?|severe|recurrent|intermittent|persistent|急性)?\s*", re.I)
#: 症狀後面可以接的話。逗號、分號自己算一項，寫到底的（`.*`）只放最後：每一種寫法只有一種拆法（所以 cause、unknown 各算一項），句子再長也不會卡住。
_TAIL_WORDS = rule(
    r"(?<!\s)\s*(?!\s)(?:(?:[(（:-]\s*|\s+)?(?:cause|(?:of )?unknown(?: origin)?|undetermined|nature\??|to be (?:determined|evaluated)|under (?:evaluation|investigation)|for evaluation"
    r"|\d+ ?個?[天日週月年]|\d+ ?(?:days?|hours?|hrs?|weeks?)|原因(?:不明|待查)|待查)[)）]?|[.。,，;；])*"
    r"(?:(?:[(（:-]\s*|\s+)?(?:etiology\b|suspect\w*\b\W*\w|(?:r/o|rule out)\b\W*\w|favor\b|related to\b|(?!(?:to|has|have|had|been|be|is|are|was|were|already|now|not|less|excluded|ruled|unlikely)\b)\w[\w /,-]{0,39}?\s(?:excluded|ruled out|unlikely)\b|疑似?\W*\w).*)?\s*$", re.I)


#: 哪裡痛、哪個關節積水：痛（右 1、左 2，沒寫是最後一個數字）
_PAIN_AT = (("M25.51", "9", r"shoulders?|肩膀?"), ("M25.52", "9", r"elbows?|手?肘"), ("M25.53", "9", r"wrists?|手?腕"), ("M25.55", "9", r"hips?|髖"), ("M25.56", "9", r"knees?|膝蓋?"), ("M25.57", "9", r"ankles?|腳?踝"),
            ("M79.64", "3", r"hands?|手掌"), ("M79.62", "9", r"upper arms?|上臂"), ("M79.63", "9", r"forearms?|前臂"), ("M79.65", "9", r"thighs?|大腿"), ("M79.66", "9", r"lower legs?|cal(?:f|ves)|小腿"), ("M79.67", "3", r"foot|feet|heels?|腳掌?|足底?|腳跟"),
            ("M79.60", "3", r"arms?|手臂"), ("M79.60", "6", r"legs?|腿"))
_WATER_AT = {"M25.51": "M25.41", "M25.52": "M25.42", "M25.53": "M25.43", "M25.55": "M25.45", "M25.56": "M25.46", "M25.57": "M25.47"}
_SIDED = r"(?:right|left|r['’]?t\.?|l['’]?t\.?|bil(?:ateral|\.)?|both|r|l|右側?|左側?|雙側?|兩側?)"


def ache(clause: str) -> tuple[str, ...]:
    """「R't knee pain」「左膝積水」：整項只有左右、部位、痛（或積水）。"""
    said = re.fullmatch(rf"\s*(?P<one>{_SIDED})?\s*(?P<at>[a-z ]+?|[\u4e00-\u9fff]+?)\s*(?:joint )?(?P<what>pain|soreness|arthralgia|effusion|疼?痛|積水)\s*,?\s*(?P<two>{_SIDED})?\s*", clause, re.I)
    for stem, none, where in _PAIN_AT if said else ():
        if said and re.fullmatch(where, said["at"], re.I):
            side = ((said["one"] or said["two"] or " ").strip(".")[0]).lower()
            base, last = stem, none
            if stem == "M79.60" and none == "6":
                digits = {"r": "4", "右": "4", "l": "5", "左": "5"}
            else:
                digits = {"r": "1", "右": "1", "l": "2", "左": "2"}
            if said["what"].lower() in ("effusion", "積水"):
                if stem not in _WATER_AT:
                    return ()
                base, last = _WATER_AT[stem], "3" if stem == "M25.57" else "9"
            return tuple(base + digits[one] for one in ("r", "l")) if side in "b雙兩" else (base + digits.get(side, last),)
    return ()


def aching(clause: str) -> str:
    """句子裡的「R't foot pain」：手、腳、大腿各有各的代碼。"""
    for m in re.finditer(rf"(?:(?<![a-z]){_SIDED}\s+|{_SIDED}(?=[\u4e00-\u9fff]))?(?:{'|'.join(where for *_two, where in _PAIN_AT)})\s*(?:joint )?(?:pain|soreness|疼?痛)", clause, re.I):
        if len(codes := ache(m[0])) == 1:
            return codes[0]
    return ""


_ACHE_CODES = {code for stem, none, _where in _PAIN_AT for one in (stem, _WATER_AT.get(stem, "")) if one for code in (f"{one}1", f"{one}2", f"{one}{'3' if one == 'M25.47' else none}", *((f"{one}4", f"{one}5") if none == "6" else ()))}


#: 後面寫的是症狀自己被排除、還在懷疑：「syncope, ruled out」「chest pain, r/o」
_ITSELF = rule(r"[\s,，;(（:-]*(?:(?:to|has|have|had|been|be|is|are|was|were|already|now)\s+)*(?:(?:ruled out|excluded|(?:unlikely|less likely)|denied)\b(?:\s+(?:by|on|after|with)\b.*)?|(?:r/o|rule out)\b|已?排除)\W*$", re.I)


def symptoms(clause: str) -> tuple[str, ...]:
    """診斷欄的一項整個就是一個症狀（後面頂多接「r/o …」「原因待查」）：它的代碼。"""
    if (tail := _ITSELF.search(clause)) and symptoms(clause[:tail.start()]):
        return ()
    said = _TAIL_WORDS.sub("", clause[_HEAD_WORDS.match(clause).end():])        # type: ignore[union-attr]
    one = next((code for code, pattern in _SYMPTOMS if re.fullmatch(pattern, said, re.I)), "") if said else ""
    return (one,) if one else ache(said)


#: 皮膚科和各科門診常見、上面沒有的主訴
_MORE_HEARD = (("L29.9", r"itch(?:ing|y)?|pruritus|搔癢|皮膚癢|全身癢"), ("R21", r"(?:skin )?rash(?:es)?|皮疹|起疹子?|紅疹"), ("R17", r"jaundice|黃疸"), ("R22.1", r"neck (?:mass|lump|swelling)|頸部腫塊|脖子腫塊"), ("R60.0", r"(?:leg|foot|ankle|pedal) (?:edema|swelling)|腳腫|腿腫|下肢水腫"))
_HEARD = tuple((code, re.compile(rf"(?<![A-Za-z])(?:{said})(?![A-Za-z])", re.I)) for code, said in (*_SYMPTOMS, *_MORE_HEARD) if code not in ("G83.9", "R40.20", "R57.9", "R73.9", "Z74.01", "R45.851", "R29.6"))
_NOT_HEARD = rule(r"\b(?:no|not|without|w/o|den(?:y|ies|ied)|h/o|history|hx|PH|PMH|family|mother|father|if|watch|r/o)\b|[無沒否未]|若|如果|病史|以前|曾", re.I)


def heard(lines: Iterable[str], most: int = 2) -> list[tuple[str, str, str]]:
    """病史裡說的不舒服：（代碼, 寫的字, 那一句），照寫的順序。診斷還不確定時才用得到。"""
    said: dict[str, tuple[str, str, str]] = {}
    for line in lines:
        here = sorted((m.start(), -m.end(), code, m[0]) for code, pattern in _HEARD if (m := pattern.search(line)) and not _NOT_HEARD.search(line[:m.start()]))
        end = -1
        for start, stop, code, word in here:
            if start >= end:
                said.setdefault(code, (code, word, line.strip()[:60]))
                end = -stop
    return list(said.values())[:most]


def explained(clause: str) -> bool:
    """症狀後面寫了是什麼病造成的（「dyspnea due to CHF」）。"""
    return bool(re.search(r"\b(?:due to|caused by|secondary to|related to|from|because of)\b|\b2nd to\b|引起|造成", clause, re.I))


#: 交代病人的話；前面那一項只是懷疑（「syncope, suspected」）
_TOLD_TO = rule(r"\W*(?:\d+[.)、]\s*)?(?:P\s*[:：]\s*)?(?:(?:please |pls )?(?:watch|observe|monitor|beware|warn\w*|return|RTC|come back|recheck)\b(?! (?:room|unit))|if\b|in case\b|SE\s*[:：]|side effects?|若|如[果有]?|注意|留意|觀察|小心)", re.I)
_IN_DOUBT = rule(r"\W*(?:suspect(?:ed)?|susp\.?|probable|possible|likely|疑似?|懷疑)\W*", re.I)


def among(clause: str) -> list[tuple[str, str]]:
    """診斷欄一句裡的症狀：整句就是一個，或逗號隔開的其中一項（「dizziness, HTN」）；「no …」「r/o …」後面的不算，「syncope?」「watch fever, dyspnea」也不算。"""
    if _TOLD_TO.match(clause):
        return []
    if whole := symptoms(clause):
        return [(code, clause.strip()) for code in whole]
    found: list[tuple[str, str]] = []
    for part in re.split(r"[,，、;；+]|\band\b|[-=]+>|→", clause):
        if _IN_DOUBT.fullmatch(part) or _ITSELF.fullmatch(part):
            found = found[:-1]
            break
        if re.search(r"\b(?:no|not|without|w/o|den(?:y|ies|ied)|r/o|rule out|suspect\w*|due to|with|for)\b", part, re.I):
            break
        found += [] if re.search("[無沒否疑]", part) else [(code, part.strip()) for code in symptoms(part)]
    return found


def in_doubt(clause: str) -> tuple[str, ...]:
    """「Syncope?」「Syncope, suspected」：列出來問。"""
    return symptoms(m[1]) if (m := re.fullmatch(r"(.*?)[\s,，(（]*(?:[?？]|\b(?:suspected|susp\.?|probable|possible|likely)|疑似?)[\s)）.。?？]*", clause, re.I)) and not _TOLD_TO.match(clause) else ()


SYMPTOM_CODES = frozenset(code for code, _pattern in (*_SYMPTOMS, *_MORE_HEARD)) | _ACHE_CODES
