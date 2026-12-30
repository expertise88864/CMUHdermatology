"""整份病歷的上下文：有好幾種意思的縮寫是哪一種、哪些是別的病的表現、同一顆病灶寫在哪裡。

縮寫只在「全名寫在同一份病歷裡」或「旁邊寫了只有那個病才會用的藥、檢查」時才算確定，而且只能符合其中一種意思；其餘照舊列出來問。
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from .quick import rule

_FREEZE = r"\bcryo\w*|\bLN2\b|liquid nitrogen|冷凍|液態氮"
_STEROID = r"\bpred(?:nisolone)?\b|\bMMF\b|cellcept|azathioprine|imuran|cyclosporin"
#: 縮寫（或寫得不完整的病名）→（代碼, 看到什麼字才算）；只能是其中一種，兩種都看到就還是要問
_MEANINGS: dict[str, tuple[tuple[str, str], ...]] = {
    "PV": (("L10.0", rf"pemphigus|天[皰疱]瘡|rituximab|mabthera|\bdsg|desmoglein|\bIVIG\b|{_STEROID}"),
           ("B36.0", r"versicolor|汗斑|\bKOH\b|malassezia|ketoconazole|nizoral|selenium|selsun|itraconazole|fluconazole|sporanox|spaghetti"), ("D45", r"polycythemia|真性紅血球|\bJAK2\b|phlebotomy|放血")),
    "P. vulgaris": (("L10.0", r"pemphigus|天[皰疱]瘡|rituximab|\bdsg|desmoglein|\bPV\b"), ("L40.0", r"psoria|乾癬|牛皮癬|\bPASI\b|UVB|calcipotriol|daivobet|secukinumab|cosentyx|ustekinumab|stelara|\bPsA\b")),
    "PG": (("L88", rf"pyoderma|壞疽性膿皮|infliximab|adalimumab|humira|pathergy|ulcerative colitis|crohn|{_STEROID}"),
           ("L98.0", rf"pyogenic|化膿性肉芽腫|excis|\bshav|electrocaut|electrodesic|silver nitrate|硝酸銀|timolol|\blaser|電燒|切除|{_FREEZE}")),
    "VV": (("B07.8", rf"verruca|\bwarts?\b|疣|salicylic|水楊酸|cantharid|\bsoles?\b|\bpalms?\b|periungual|plantar|{_FREEZE}"),
           ("I83.90", r"varicos|靜脈曲張|stocking|彈性襪|sclerotherapy|硬化劑|\bEVLT\b|\bVNUS\b|phlebectomy|\bCEAP\b|\breflux\b|venous")),
    "NF": (("Q85.00", r"neurofibroma|神經纖維瘤|\bCALMs?\b|caf[eé][- ]au|咖啡牛奶|freckling|\blisch\b|\bMPNST\b"), ("M72.6", r"necroti[sz]ing fasci|壞死性筋膜炎|\bLRINEC\b|debridement|清創|fasciotomy|crepitus")),
    "MM": (("C43.9", r"melanoma|黑色素瘤|dermoscop|sentinel|\bSLNB\b|\bMM,?\s*(?:thickness\s*)?\d+(?:\.\d+)?\s*mm\b|breslow|\bWLE\b|\bBRAF\b|pembrolizumab|nivolumab|\bnev[iu]"),
           ("C90.00", r"myeloma|骨髓瘤|M[- ]?protein|bortezomib|velcade|lenalidomide|thalidomide|\bSPEP\b|\bASCT\b|daratumumab|carfilzomib|pomalidomide|\b[DKV][VKR][dD]\b|bence|血液科|light chain")),
    "CLP": (("Q37.9", r"cleft|palat|cheilo|repair|\bbil|unilat|唇|顎"),),
    "FL": (("C82.90", r"follicular lymphoma|淋巴瘤|R-?CHOP|obinutuzumab|bendamustine|grade\s*3\s*[ab]\b|\bFLIPI\b"),),
    "ALL": (("C91.00", r"leukemia|白血病|\bPh ?\+|dasatinib|blinatumomab|hyper-?CVAD|asparaginase|\b6-?MP\b|lymphoblast"),),
    "BD": (("M35.2", r"beh[cç]et|貝[歇西賽]|genital ulcer|uveitis|葡萄膜炎|colchicine|pathergy"), ("D04.9", rf"bowen|\bSCC\b|imiquimod|aldara|5-?FU|\bPDT\b|excision|切除|{_FREEZE}")),
    "SS": (("M35.00", r"sj[oö]gren|乾燥症|anti-?(?:SSA|Ro)\b|\bSSA\b|sicca|schirmer|dry (?:eyes?|mouth)"), ("M34.9", r"systemic scleros|scleroderma|硬皮症|scl-?70|centromere|sclerodactyly"), ("L00", r"scalded")),
    "RP": (("I73.00", r"raynaud|雷諾"), ("M94.1", r"polychondritis|軟骨炎")),
    "DN": (("D22.9", r"dysplastic|\bnev[iu]|dermoscop|excision|切除|melanoma"), ("E11.21", r"nephropathy|proteinuria|蛋白尿|\beGFR\b|creatinine|腎|\bCKD\b|\bACR\b")),
    "IH": (("D18.01", r"hemangioma|血管瘤|propranolol|timolol"), ("K40.90", r"hernia|疝氣")),
    "MPE": (("L27.0", r"maculopapular|drug|藥物?疹|\brash\b|eruption|antihistamine"), ("J91.0", r"effusion|pleura|肋膜|積水")),
    "VZV": (("B02.9", r"zoster|shingles|帶狀[皰疱]疹|皮蛇|dermatom|\bHZ\b|\bPHN\b"), ("B01.9", r"varicella|chicken ?pox|水痘")),
    "AR": (("J30.9", r"rhinitis|鼻炎|鼻過敏|過敏性鼻|allergic conjunctivitis|atopic|異位性|\bAD\b|\basthma|氣喘"), ("I35.1", r"aortic|\becho\b|\bmurmur|\bMR\b|\bTR\b|\bLVEF\b|\bAVR\b|主動脈")),
    "AS": (("M45.9", r"ankylosing|僵直|HLA|sacroili|back pain|背痛|\bNSAIDs?\b|mab\b"), ("I35.0", r"\becho|aortic|\bAVA\b|\bTAV[IR]\b|\bAVR\b|murmur|主動脈"),),
    "HL": (("", r"\bABVD\b|lymphoma|hodgkin|淋巴瘤|\bstage\b|\bPET\b"),),
    "COM": (("", r"cardio|\becho|\bLVEF\b|\bCHF\b|心臟"),),
    "PTA": (("J36", r"peritonsillar|trismus|uvula|aspirat|\bI ?& ?D\b|drain|膿"), ("", r"\bdB\b|audio|hearing|SNHL|\bCHL\b|mixed|tymp|聽力|\bPTA\s*[:：]")),
    "PSC": (("K83.01", r"\bUDCA\b|ursodiol|\bMRCP\b|\bERCP\b|\bGI\b|cholang|膽"), ("H25.049", r"cataract|白內障|phaco|\blens\b|\bNSC?\b|\bBCVA\b")),
    "TEN": (("L51.2", r"epidermal necrolysis|表皮[^,，]{0,3}壞死|\bBSA\b|scorten|\bIVIG\b|\bSJS\b|nikolsky|detachment|etanercept"),),
    "EN": (("L52", r"nodosum|結節性紅斑|\bshins?\b|小腿|colchicine|\bNSAIDs?\b"), ("Q82.5", r"epidermal n[ae]?evus|表皮痣"), ("", r"enteral|\bNG\b|灌食")),
    "PIH": (("L81.0", r"hyperpigment|色素沉[著澱]|反黑|黑斑|斑|macules?|hydroquinone|\bHQ\b|azela|tretinoin|sunscreen|防曬|\blaser"), ("O13.9", r"pregnan|eclampsia|孕|\bGA ?\d")),
    "TE": (("L65.0", r"effluvium|hair|alopecia|\bAGA\b|\bAA\b|雄性禿|圓禿|圓形禿|掉髮|落髮|脫髮|minoxidil"),),
    "CAD": (("L57.1", r"actinic|光化|光敏|photo|\bUV[AB]\b"), ("I25.10", r"coronary|冠狀|冠心|\bPCI\b|stent|支架|\bCABG\b|angina")),
    "lupus": (("L93.0", r"(?:discoid|cutaneous|chronic cutaneous) lupus|皮膚型?(?:紅斑性)?狼瘡|\bDLE\b"), ("M32.9", r"systemic lupus|全身性(?:紅斑性)?狼瘡|\bSLE\b|nephritis")),
    "PLE": (("L56.4", r"\bsun|\bUV|photo|light eruption|曬|陽光|日光|光敏"),),
    "LM": (("L60.8", r"melanonychia|\bnails?\b|指甲|趾甲|\bthumb|\bfinger|\btoe"), ("D03.9", r"lentigo maligna|cheek|face|facial|forehead|nose|temple|臉|頰|imiquimod")),
    "DF": (("A90", r"dengue|登革|\bNS-?1\b"),),                              # 平常是皮膚纖維瘤
    "contact bleeding": (("N93.0", r"cervi|vagin|\bpap\b|coit|intercourse|\bsex|子宮|陰道|性行為|房事"), ("", r"\A(?![\s\S]*(?:cervi|vagin|\bpap\b|coit|intercourse|\bsex|子宮|陰道|性行為|房事))")),
    "HIV": (("Z21", r"asymptomatic|無症狀|\bcarrier\b|帶原"), ("B20", r"\bAIDS\b|愛滋病|opportunistic|伺機性|kaposi|\bPJP\b|\bPCP\b|toxoplasm")),
    #: 下面這些平常多半不是病：排開刀、會診復健科、抽血、羊水、局部注射、量血壓、打疫苗
    "OP": (("", r"\A(?![\s\S]*(?:osteopor|骨鬆|骨質疏鬆|\bDXA\b|\bBMD\b|T-?score|fosamax|alendron|prolia|denosumab|evista|forteo|evenity|aclasta|organi[sz]ing))[\s\S]*(?:\bOP\s*(?:on|at|date|day|note|room|time|scheduled?|next|後|前|日期|\d)|(?:for|pre-?|post-?|s/p|after|before|arrange|schedule[d]?|排)\s*OP\b)"),),
    "PMR": (("", r"\A(?![\s\S]*(?:polymyalg|多肌痛))[\s\S]*(?:(?:consult|refer(?:red)?(?: to)?|轉介?|會診|照會|to)\s*PMR\b|\bPMR\s*(?:consult|OPD|門診|rehab|for rehab))"),),
    "MVP": (("", r"\bMVP\s*[:=]?\s*\d+(?:\.\d+)?\s*cm|\bAFI\b"),),
    "PSA": (("", r"\A(?![\s\S]*(?:psoria|乾癬|arthr|關節|joint|mab\b|\bMTX\b|enthes|dactyl))[\s\S]*(?:prostate|攝護腺|前列腺|gleason|\bm?(?:HSPC|CRPC)\b|(?:check|arrange|recheck|repeat|pending|free|f/u|F/U|抽|安排|追蹤)\s*PSA\b|\bPSA\s*(?:follow|f/u|recheck|[:=]?\s*\d))"),),
    "ILI": (("", r"\bILI\s*(?:with |of )?(?:TA\b|triam|kena|\d+\s*(?:mg|mL|cc))|keloid|蟹足腫|intralesional"),),
    "EM": (("", r"\bEM\s*[:=]?\s*\d+(?:\.\d+)?\s*mm"),),
    "EAC": (("", r"\bEACs?\s*[:：]?\s*(?:clean|clear|patent|swell|intact|OK|dry|wet)|\bTM\s*(?:intact|perf)"),), "PAP": (("", r"\bPAP\s*(?:therapy|titrat|complian|use)|\bCPAP\b|\bPSG\b"),),
    "SGA": (("", r"\bPG-?SGA\b|\bSGA\s*[:=]?\s*[ABC]\b"),), "flu": (("", r"\bflu\s*(?:shot|vaccin|jab)"),),
    "BP": (("L12.0", r"pemphigoid|類天[皰疱]瘡|\bDIF\b|\bIIF\b|BP ?-?(?:180|230)|\bBMZ\b|bullae|bullous|水[泡皰疱]"),),
    "PD": (("G20", r"parkinson|帕金森|巴金森|madopar|levodopa|sinemet|requip|mirapex|azilect|stalevo|tremor"), ("", r"photodynamic|dialysis|透析|洗腎|\bESRD\b|\bCKD\b|\bCAPD\b|腹膜|\bALA\b|\bMAL\b|PD-?1")),
    "PU": (("L89.90", r"sacr|heel|braden|bedridden|臥床|褥瘡|壓瘡|pressure|coccyx|trochanter|ischi|hip"), ("K27.9", r"peptic|gastric|duoden|\bPPI\b|胃|melena|H\.? ?pylori")),
    "水瘤": (("B08.1", r"軟疣|mollusc|umbilicat|\bMC\b|curett"), ("M67.40", r"digital mucous|mucous cyst|myxoid|末節|\bDIP\b|ganglion")),
    "乾燥症": (("L85.3", r"xero(?:sis|tic)|乾燥[^,，]{0,3}脫屑|皮膚乾|乳液|lotion|emollient"), ("M35.00", r"sj[oö]gren|\bSSA\b|sicca|乾眼|口乾|眼乾|schirmer|dry (?:eyes?|mouth)|免疫")),
    "PRP": (("L44.0", r"pityriasis|rubra|acitretin|follicular|palmoplantar|erythroderm|islands?\b|methotrexate|\bMTX\b|biopsy|毛孔性紅"), ("", r"(?:自費|打|注射)\s*PRP|\bPRP\s*(?:#|第|注射|inj|session|treatment|tx\b|療程|治療|\d|x\s*\d|for (?:hair|scalp|scars?|AGA)\b)|platelet|血小板|\bAGA\b|alopecia|hair|掉髮|落髮|雄性禿|microneedl|微針")),
    "tetanus": (("A35", r"trismus|lock-?jaw|opisthoton|破傷風(?:感染|發作)|牙關緊閉"),
                ("", r"tetanus\s*(?:shot|vaccin|toxoid|inj|booster|IG\b|prophyl)|[打補]\s*破傷風|破傷風(?:針|疫苗|類毒素|免疫)|\bbite|\bwound|lacerat|abras|\bburn|augmentin|咬|傷口|外傷|[擦割燙撕]傷")),              # 多半是打針
    "老人斑": (("L81.4", r"lentig|曬斑|日光性黑子"),),                       # 平常是脂漏性角化症；診斷寫了曬斑就是曬斑
    "plant dermatitis": (("L23.7", r"\ballergic|過敏"), ("L24.7", r"irritant|刺激")),
}
_MEANINGS["破傷風"] = _MEANINGS["tetanus"]
_MEANINGS["紅斑性狼瘡"] = _MEANINGS["狼瘡"] = _MEANINGS["lupus"]
_FIND = {written: tuple((code, rule(clue, re.I)) for code, clue in rows) for written, rows in _MEANINGS.items()}
_WRITTEN = {written: rule(rf"(?<![A-Za-z0-9]){re.escape(written)}(?![A-Za-z0-9])", 0 if written.isupper() else re.I) for written in _MEANINGS}
#: 本來有固定意思，但病歷別處寫了另一種的
OTHERWISE = frozenset(("DF", "contact bleeding", "PRP", "AS", "HL", "COM", "tetanus", "破傷風", "老人斑", "水瘤", "乾燥症", "OP", "PMR", "MVP", "PSA", "ILI", "EM", "EAC", "PAP", "SGA", "flu"))
#: 會用到的代碼
CODES = tuple(dict.fromkeys(code for rows in _MEANINGS.values() for code, _clue in rows if code))


#: 沒勾皮膚科時才看的：精神科、神經科的 AD
_ELSEWHERE = {"AD": (("G30.9", rule(r"alzheimer|dement|失智|aricept|donepezil|memantine|witgen|ebixa|rivastigmine|exelon|galantamine|\bMMSE\b|\bCDR\b|\bBPSD\b|amyloid|hippocamp", re.I)),
                      ("L20.9", rule(r"atopic|eczema|異位性|濕疹|dupilumab|dupixent|\bIGA\b|\bEASI\b|flexur|lichenif", re.I)))}
CODES = tuple(dict.fromkeys((*CODES, *(code for rows in _ELSEWHERE.values() for code, _clue in rows))))


def meanings(text: str, skin: bool = True) -> dict[str, str]:
    """這份病歷裡已經說明是哪一種意思的縮寫 → 代碼；空字串是「說的不是病」。"""
    settled = {}
    for written, find in _WRITTEN.items():
        if find.search(text):
            hits = [code for code, clue in _FIND[written] if clue.search(text)]
            if len(hits) == 1:
                settled[written if written.isupper() else written.lower()] = hits[0]
    for written, rows in _ELSEWHERE.items() if not skin else ():
        hits = [code for code, clue in rows if clue.search(text)]
        if len(hits) == 1:
            settled[written] = hits[0]
    return settled


#: 某個病本來就會有的表現：兩個都寫時，表現只列出來，不先勾
_PARTS = tuple((rule(disease), rule(parts)) for disease, parts in (
    (r"Q85\.0", r"L81\.[23]|D36\.1|H21"), (r"Q85\.1", r"D23|L81\.[568]|D36"), (r"L88|L95|M31\.0|M35\.2|L10|L12|L13|A5[1-3]|D69\.0", r"L97|L98\.4|K12\.[01]|N48\.5|N76\.6|N50\.8"),
    (r"C4[346]|D0[34]|C84", r"L98\.4|L97|L85\.8"), (r"L71", r"I78\.1|L73\.8|L73\.9"), (r"B35\.1|L40|L43|L62", r"L60\.[3589]|L60\.1"), (r"L91\.0", r"L90\.5"), (r"E85\.4", r"L81"), (r"L66\.3|L73\.2|L70\.1", r"L02|L03\.8|L73\.9|L98\.8"),
    (r"B37\.0", r"K13\.[23]"), (r"L56|L57\.1|L23|L24|L25|L27|B86|L20", r"L30\.9|L28\.0"), (r"L95\.0", r"R23\.1|L90\.[589]|L81\.7"), (r"D69\.2|L57\.4", r"L90\.[89]"), (r"M33", r"L94\.4|L53"), (r"M34", r"L94\.3|I78\.1"),
    (r"B35\.0|L63|L64|L65\.0|L66|L93|A51", r"L65\.9"), (r"I87\.2|I83", r"L81\.[789]"), (r"I83\.[0-2]", r"I83\.9"), (r"L58", r"I78\.1|L90\.[89]"), (r"A63\.0|B0[0-8]|B1|B27|B33", r"B34\.9"),
    (r"H34\.8", r"H35\.6|H35\.81|H35\.35|H47\.1"), (r"H35\.32|H44\.2|E1[01]\.3[2-5]", r"H35\.(?:05|6|72|81|35)"), (r"H40\.21", r"H18\.2|H57\.1"), (r"K12\.0|B00\.2|B37\.0|C0[0-6]", r"K12\.1|K13\.0|K14\.0|K13\.7"), (r"K12\.1", r"L98\.4"), (r"S05\.0|T15\.0", r"H11\.4|H57\.1|H16\.1"),
))


_LESION = rule(r"\b(?:biops\w*|bx|excis\w*|excised|punch|shave|OP|suture|stitch\w*|removal|mass|nodule|papule|macule|tumou?r|lump|cyst|lesion|nev(?:us|i)|mole)\b|切片|切除|開刀|拆線|腫塊|腫瘤|硬塊|粉瘤|痣", re.I)
_OTHER_STAGE = rule(r"\b(?:CKD|MF|T\d|TNM|cancer|carcinoma|melanoma|lymphoma|hurley|AJCC|SCC|BCC|DFSP)\b|癌|腎|kidney", re.I)
_STAGE = rule(r"\b(?:stage|st\.?|grade|gr\.?)\s*(iv|i{1,3}|[1-4])\b|第?\s*([1-4一二三四])\s*[期級]|(unstageable|無法分[期級])", re.I)
_STAGES = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "一": "1", "二": "2", "三": "3", "四": "4"}


def names_a_lesion(clause: str) -> bool:
    """這一句說的是切下來化驗的那一顆：報告只寫病名時，部位看這裡。"""
    return bool(_LESION.search(clause))


def ulcer_stage(clause: str) -> str:
    """壓瘡第幾期（「0」是無法分期）；沒寫、或說的是別的病的分期時是空字串。"""
    found = {_STAGES.get(m[1].lower(), m[1]) if m[1] else _STAGES.get(m[2], m[2]) if m[2] else "0" for m in _STAGE.finditer(clause)}
    return found.pop() if len(found) == 1 and not _OTHER_STAGE.search(clause) else ""


def is_part(code: str, others: Iterable[str]) -> bool:
    """這個代碼只是同一份病歷裡另一個病的表現。"""
    return any(parts.match(code) and any(disease.match(other) for other in others) for disease, parts in _PARTS)
