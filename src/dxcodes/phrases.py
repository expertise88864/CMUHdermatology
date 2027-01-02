"""病歷句子怎麼讀：怎麼切句、哪些說法是「沒有」「不確定」「以前有」「家人有」，哪些只是提到而已。

`notes.Reader` 先在一句話裡找到病名的位置，再用 `refused` 看每一個病名寫的是什麼狀態。
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import NamedTuple, Protocol

from . import sites
from .quick import rule

DOUBTFUL, DENIED, FAMILY = "不確定", "病歷寫沒有", "家人"
PAST = "以前有"                     # 已經好了、好幾年前的
TOLD = "別人說的"                    # 「外院當濕疹治療」「以為香港腳」：不一定是
SKIP = "不算"                       # 「避免」「疫苗」「副作用」：不是說病人有沒有


class Entry(Protocol):
    """字典裡的一個詞；這裡只需要代碼，和是不是皮膚科的。"""
    @property
    def code(self) -> str: ...
    @property
    def skin(self) -> bool: ...


Term = tuple[int, int, Entry]                       # （從哪裡, 到哪裡, 是什麼）


# ── 怎麼切句 ──
_SHOWS = r"(?:[:：=]|\b(?:show(?:s|ed)|reveal(?:s|ed)|prove[dn]|disclosed|reported|confirmed)\b"
_REPORT = r"(?:(?:skin|punch|excisional|shave)\s+)?(?:patho?(?:logy|logical|logic)?|biopsy|HP|frozen)\b[^,，;；。:：\n]{0,24}?" + _SHOWS + ")"
#: 後面的「.」不是句點的縮寫（vs.、Rt.）、項目編號（1.）
_NOT_A_STOP = "".join(rf"(?<!\b{word})" for word in ("vs", "rt", "lt", "st", "ca", r"v\.s", "susp", "prob", "poss", "pulm", "seb", "chr", "bil", "[A-Z]", r"\d", r"\d\d"))
#: 「DM type 1. HTN」「CKD 3、HTN」：數字是第幾型、第幾期，不是下一項的編號
_NOT_AN_ITEM = "".join(rf"(?<!\b{word} )" for word in ("type", "stage", "grade", "class", "phase", "ckd", "cin", "vin", "st", "gr", "no", "fc"))
CLAUSE = rule(rf"\n|;|；|。|{_NOT_A_STOP}\.(?=\s|$)"
                    r"|(?=(?<!tentative )(?<!clinical )(?<!clin )(?<!pre-op )(?<!preop )(?<!pathologic )(?<!pathology )(?<!pathological )(?<!r/)\b(?:[SOAP]|imp|impression|dx|assessment|plan|ddx|d/d)\s*[:：])"
                    rf"|(?={_NOT_AN_ITEM}(?<![\w.\-])\d{{1,2}}[.)]\s*[A-Za-z一-鿿])"
                    r"|(?=(?<!鑑別)(?<!臨床)(?<!病理)(?<!初步)(?<!別)(?:診斷|評估|病人|臆斷|處置)\s*[:：])"
                    rf"|(?<!\w)(?={_REPORT})|(?=(?:病理|切片)[^,，;；。:：\n]{{0,8}}?(?:[:：]|為|顯示|(?<![未法不有得])證實))", re.I)
#: 病理、切片報告；後面寫的是結果
PATHOLOGY = rule(rf"\s*(?:{_REPORT}|(?:病理|切片)[^,，;；。:：\n]{{0,8}}?(?:[:：]|為|顯示|(?<![未法不有得])證實))", re.I)
NUMBERED = rule(r"\s*\d{1,2}[.)](?!\d)\s*")
_OTHER_MARKS = rule(rf"((?:^|(?<=[\s:：(（]))(?={_NOT_AN_ITEM})\d{{1,2}})([、）])(?=\s*[A-Za-z一-鿿])", re.I | re.M)
_WRAPPED = tuple((rule(rf"(?:^|[:：]|疑似?|懷疑|待查|r/o|\bsusp\w*\.?)\s*{before}1{after}", re.M | re.I), rule(rf"(?:^|(?<=[\s:：,，;；])){before}(\d{{1,2}}){after}", re.M), mark)
                 for before, after, mark in ((r"[(（]", r"[)）](?=\s*[A-Za-z一-鿿])", ")"), (r"#\s?", r"(?=\s+[A-Za-z一-鿿])", ".")))
#: 項目編號的數字（「1. DM type 2」「A: 1、…」「#1 …」），不是第幾型、第幾期
_ITEM = rule(r"(^\s*(?:(?:[A-Za-z]{1,12}|診斷|評估)\s*[:：]\s*)?[(（]?)\d{1,2}(?=[.)、）](?!\d))|((?<![\w])#\s?)\d{1,2}(?!\d)")
LABEL = rule(r"\s*(?:\d{1,2}[.)]\s*)?(?:A|imp(?:ression)?|dx|diagnosis|assessment|診斷|評估)\s*[:：]", re.I)
#: 這一句只是接著上一句寫鑑別診斷；有編號就是另一個問題
GOES_ON = rule(r"\s*(?:r\s*/\s*o\b|rule[\s-]?out\b|d/dx?\b|ddx\b|vs\b|versus\b|susp|鑑別|疑|待排除)", re.I)
#: 兩個診斷之間：後面的左右、部位說的是另一個病
BETWEEN = rule(r"[,，、;；/+()（）]|\b(?:and|with|w/|plus|s/p)\b|及|與|合併|併")

# ── 不確定 ──
_UNSURE = rule(r"r\s*/\s*o\b|\brule[\s-]?out\b|\bsusp(?:ect(?:ed|ing)?|\.)?(?![a-z])|\bd/?dx?\b|\bd/d\b|\bdifferential\b|\b(?:possible|possibly|probable|probably|likely|"
                     r"maybe|survey(?= (?:for )?(?:occult )?(?:malign|cancer|CTD|autoimm))|doubt(?:ful)?|favou?r(?:s|ed|ing)?|consider|presum(?:ed|ptive|ably)|tentative|questionable|query|suspicio(?:n|us)(?!\s+(?:is |was )?ruled out)|looks? like|resembl\w*|suggest(?:ive|ing) of|"
                     r"(?:cannot|can't|can not|could not) (?:be )?(?:exclude|rule)|(?<!not )exclud(?:e|ing)|exclusion of|either)\b"
                     r"|疑似|懷疑|疑|可能|鑑別|傾向|考慮|無法|(?<![已可])排除|(?:^|(?<=[\s,，(:：]))[?？](?=\s*[A-Za-z一-鿿])", re.I)
_AROUND_ASKING = rule(r"\b(?:the|following|of|for|with|as|to|be|highly|most|very|strongly|clinical(?:ly)?|diagnos[ei]s|dx|imp(?:ression)?|A)\b|診斷|臨床|高度|待|以下|下列|的|是|為|有|[\W_]", re.I)
#: 只會寫在病名前面的懷疑：「eczema r/o 1. …」。「scabies suspected」「乾癬疑似」是在說前面那個病，不算
_ASKS_NEXT = rule(r"(?:\br\s*/\s*o|\brule[\s-]?out|\bsuspicious (?:of|for)|\bd/?dx?|\bd/d|\bconsider|懷疑|考慮|鑑別(?:診斷)?|(?<!\S)疑似?)[\s:：(（#]*$", re.I)


def only_asks(clause: str) -> bool:
    """「懷疑」「possible」「eczema, r/o」：這一段最後在問，後面編號的每一項都是懷疑的。"""
    last = re.split("[,，、]", clause)[-1].replace("待查", "疑")
    return bool(_ASKS_NEXT.search(clause)) or bool(_UNSURE.search(last)) and not _AROUND_ASKING.sub("", _UNSURE.sub("", last))


#: 寫在病名後面的懷疑：「scabies suspected」「乾癬可能性高」
_UNSURE_AFTER = rule(r"\s*[(（]\s*(?:r\s*/?\s*o|rule[- ]?out|suspect(?:ed)?|susp\.?|疑似?|懷疑|待排除)\s*[)）]|\s*(?:\([^)]*\)\s*)?(?:(?:is|was|are|still|also|highly|strongly|most|to|be|can|cannot|can't|not|could)\s+)*"
                           r"(?:suspected|suspicious|likely|probable|possible|favou?red|considered|ruled out|excluded)\b(?!\s+(?:due|related|caused|from|second|induced|triggered))"
                           r"|\s*susp\b|\s*[,，]?\s*(?:(?:病理|切片|biopsy)\s*)?(?:尚未|還沒有?|未)(?:證實|確認|確診)(?![前後])|\s*(?:的)?(?:可能|疑似|待排除|待確認|待查)|\s+or\s+other\b"
                           r"|\s*[,，]\s*(?:(?:most|highly|clinically)\s+)?(?:suspected|suspicious|likely|probabl[ey]|possibl[ey]|susp\b|疑似|懷疑|可能|待排除|待確認|待查)[\s.。;；)）]*$", re.I)
_RULED_OUT = rule(r"\s*(?:is |was |has been |have been )?(?:ruled out|excluded)", re.I)
_VERSUS = rule(r"(?<!graft[- ])\bvs\.?(?![a-z])|\bv\.s\.?(?![a-z])|(?<!graft[- ])\bversus\b", re.I)
_NOT_KNOWN = rule(r"\s*(?:an?y?\s+)?underlying\b", re.I)                # 「r/o underlying SCC」還是懷疑
_KNOWN = rule(r"\b(?:known|underlying|under treatment for|pre-?existing)\b[^,，;；]*$", re.I)
_OR = rule(r"\s*(?:\bor\b|或是?|或者)\s*(?:(?:early|late|mild|other|an?|possible)\s+)?", re.I)
_FOR = rule(r"\bfor\s+(?:\w+\s+){0,2}$", re.I)
_QUESTION = rule(r"\s*(?:(?:on|over|of|at|in)\s+[A-Za-z ]{2,25}|(?:attack|pain|flare|relapse|recurrence|infection))?\s*\(?[?？]", re.I)

# ── 沒有、家人 ──
_NOT_TO_COMMA = rule(r"\bnon[- ](?=(?:DM|HTN|diabet\w*|hypertensive)\b)|\b(?:no|neither|not|without|w/o|never|neg(?:ative)? for|prevent|avoid|risk of)\b(?!\s+(?:(?:significant|obvious|much|further|real|any|big|good|great|remarkable|marked|apparent|definite|clear|skin|more|adequate|well|particular|major|side|adverse|very|satisfactory|noticeable|so|yet|fully|completely)\s+)?(?:improv|chang|better|respon|effect|control))"
                           r"|無(?!菌|法|名|聲流產|色素(?:性|痣|母斑)|症狀|排卵|痛(?:性|的|血|潰|腫|硬|小|結)|功能性|併發症[之的]|抽搐性?癲癇|黑色素(?:性|細胞性))|沒有|未達|並未|未曾|\bunlikely\b|\bless likely\b|\brather than\b|\binstead of\b|\bfree (?:of|from)\b|不像|並非|不是|未見|不支持|不符合?(?!條件)|(?<!尚)(?:未|無法|沒有?)(?:獲得?)?(?:證實|確認|驗出|發現|看到)(?![前後])|非(?!典型|結核|常|特[異定]|何|洲|法|ST|對稱|類固醇|優勢|慣用|肌肉侵犯|肌層)"
                           r"|\bfail(?:s|ed|ure)? to (?:confirm|show|reveal|prove|demonstrate|support|identify)\b|\b(?:inconsistent|incompatible) with\b|\bagainst (?:the )?(?:diagnosis|dx) of\b|\bargu\w+ against\b", re.I)
_NOT_TO_END = rule(r"\b(?:den(?:y|ies|ied)|ruled out|fam(?:il(?:y|ial))?\.?\s*(?:history|hist|hx|h/o|h)|f/?hx?)\b|\b(?:(?:grand)?(?:mother|father)|grand(?:ma|pa)|brother|sister|parents?|son|daughter|wife|husband|spouse|aunt|uncle|"
                         r"cousin|room-?mate|colleague|classmate|co-?worker|friend|caregiver|partner|boyfriend|girlfriend|neighbou?r|bro|sis|mom|mum|dad|cat|dog|pets?|kitten|puppy)(?:'s\b|\s*[:(]|\s+(?:has|had|have|with|also|got|died|passed|suffer\w*|(?:(?:is|was) )?diagnosed)\b)"
                         r"|否認|(?:已|可|陰性[,，]?|negative[,，]?|[(（]-[)）][,，]?)\s*(?:可|以|故)?排除|家族(?!性)|(?<!傳到)(?<!傳給)(?<!傳染)(?<!染給)(?:阿嬤|阿公|阿媽|伯父|伯伯|伯母|叔公|姨媽|姨丈|姑丈|嬸嬸|舅媽|[表堂][哥姊姐弟妹]|姐姐|孫子|孫女|公公|婆婆|岳[父母]|姪子|姪女|外甥|父親|母親|爸爸|媽媽|父母|哥哥|弟弟|姊姊|妹妹|兒子|女兒|太太|先生|丈夫|妻子|室友|同學|同事|家人|爺爺|奶奶|外公|外婆|祖父|祖母|阿姨|叔叔|舅舅|姑姑|看護|照顧者|外傭|外勞|移工|男友|女友|伴侶|鄰居|朋友)也?(?:有|患|得)?|(?<![祖伯師])[父母]\s*(?=[:：(A-Za-z])|\b[FM]\s*[:：](?=.{0,60}\b[FM]\s*[:：])|(?:小孩|孩子|舅舅)(?=也|有|得|患|上週|最近|被)|[貓狗](?=身上|也|的)|[貓狗]\s*有|獸醫|寵物|(?:學校|班上|幼兒園|幼稚園|托兒所|安養院|護理之家|養護中心|養護所|長照機構|機構|宿舍|軍中|部隊|公司|病房)[^,，;；]{0,6}(?:有|流行|爆發|多人|群聚)", re.I)
#: 「否認糖尿病，有高血壓」「denies DM, has HTN」：否認到這裡為止。「with、history of」看不出是不是還在否認的那一串裡
_STILL_HAS = rule(r"[,，;；]\s*(?:(?:and|but|他|她|病人|但|目前|現在|另外?|同時|本身)\s*)*(?:(?:有(?![無沒時])|患有|罹患)|(?:he |she |pt |patient )?has\b(?!\s+(?:no|not|never)\b))", re.I)
_MAYBE_HAS = rule(r"[,，;；]\s*(?:and\s+)?(?:with|(?:past |medical )*(?:history|hx|h/o)(?: of)?)\b", re.I)
_FAMILY = rule(r"fam(?:il(?:y|ial))?\b|f/?hx?|(?:grand)?(?:mother|father)|grand|brother|sister|parent|son|daughter|wife|husband|spouse|aunt|uncle|cousin|room|colleague|classmate|co-?worker|friend|caregiver|partner|boyfriend|girlfriend|neighbou?r|bro|sis|mom|mum|dad|[FM]\s*[:：]|小孩|孩子|舅|cat|dog|pet|kitten|puppy|[貓狗]|獸醫|寵物|學校|班上|幼兒園|幼稚園|托兒所|安養院|護理之家|養護|機構|宿舍|軍中|部隊|公司|病房|姑姑|照顧者|外傭|外勞|移工|男友|女友|伴侶|鄰居"
                     r"|家族|家人|阿嬤|阿公|阿媽|伯父|伯伯|伯母|叔公|姨媽|姨丈|姑丈|嬸嬸|舅媽|[表堂][哥姊姐弟妹]|姐姐|孫子|孫女|公公|婆婆|岳[父母]|姪子|姪女|外甥|[父母]|爸|媽|哥|弟|姊|妹|兒子|女兒|太太|先生|丈夫|妻子|室友|同學|同事|爺爺|奶奶|外公|外婆|祖|阿姨|叔叔|舅舅|看護|朋友", re.I)
_ONLY_AVOID = rule(r"prevent|avoid|risk", re.I)
#: 「AD, father asthma」：家人後面直接接病名
_KIN = rule(r"(?<!by )(?<!per )(?<!to )(?<!with )(?<!from )(?<!told )(?<!nursing )(?<!feeding )\b(?:(?:grand)?(?:mother|father)|grand(?:ma|pa)|brother|sister|parents?|son|daughter|wife|husband|spouse|aunt|uncle|cousin|room-?mate|colleague|classmate|co-?worker|caregiver|partner|boyfriend|girlfriend|neighbou?r|mom|mum|dad)\s+(?:(?:severe|mild|childhood|old|chronic)\s+)?$", re.I)
_BUT = rule(r"\b(?:but|except|however|although)\b|但是?|除了|只有", re.I)
_MINUS = rule(r"\s*(?:[(（]\s*|(?:-+>|=>|→)\s*)(?:(?:been\s+)?(?:ruled out|excluded)|已?排除)\s*[)）]?|\s*:?\s*(?:\(\s*[-−–]\s*\)|[-−–](?=\s*(?:[,;/、，。]|$)))|\s*[(（]\s*(?:denied|否認|無|沒有|no|nil|neg(?:ative)?|陰性)\s*[)）]|\s*:?\s*(?:(?:was |were |is |are )?(?:ruled out|excluded|neg(?:ative)?\b|denied)|已?排除|陰性|否認)|\s*(?:(?:is|was|were|has been|have been)\s+)?(?:not\s+(?:been\s+)?(?:seen|found|noted|present|supported|confirmed|proven|proved|demonstrated|established|identified|favou?red)|unproven|absent)\b|\s*[,，]?\s*(?:(?:病理|切片|biopsy|patho?(?:logy)?|檢查|化驗)(?:報告|結果)?\s*)?(?:(?<!尚)未|沒有?|無法|不)(?:被|獲得?|經)?(?:病理|切片)?(?:證實|支持|確認)(?![前後])|(?:\s+(?:attack|pain|flare|relapse|recurrence|infection))?\s*[?？]+[\"”」]?\s*(?:(?:當時|後來|切片|結果|病理)\s*)*(?:no|not|neg(?:ative)?|不是|沒有|否)(?![a-z])"
                    r"|\s*[,，]?\s*(?:(?:is|was|seems)\s+)?(?:(?:less|un)[ ]?likely|excluded|ruled out)\b|\s*[:：]\s*(?:no|none|nil|無|沒有)(?![a-z])(?!\s+(?!evidence|history|hx|known|definite|sign|at |now|so )[A-Za-z]{2,})|\s*[:：]?\s*(?:normal|WNL|正常)\b(?!\s*(?:saline|skin))", re.I)
_PLUS = rule(r"\s*:?\s*(?:\(\s*\+\s*\)|\+(?=\s*(?:[,;/、，。]|$))|positive|陽性)", re.I)
_MARKS = rule(r"\s*[:：=]?\s*\(?\s*([+\-−–](?:\s*/\s*[+\-−–])+)")                         # 「DM/HTN/HBV: -/+/-」
_PLACE = rule(r"\s+(?:of|on|over|in|at)\s+[A-Za-z ]{3,30}?(?=\s*:?\s*(?:\(|[-−–+](?:\s*(?:[,;/、，。]|$))|was\b|is\b|ruled|excluded|negative|positive))", re.I)
_SLASH = rule(r"\s*[/、]\s*")
#: 一串病名中間、後面不算另外說明的字
_AND = r"(?:[\s,，、/&.+]|\b(?:and|or|nor)\b|以及|及|和|或|跟|與)"
_JOINED = rule(f"{_AND}*(?:(?:no|not|無|沒有)\\s*)?", re.I)
_BARE = rule(rf"(?>{_AND}|\b(?:any|known|other|previous|past|of|history|hx|disease|infection|etc|before|either)\b|病史|疾病|感染|病|史|過|等|的|任何)*", re.I)
_HAS = rule(r"carrier|帶原|^(?:old|post)\b", re.I)          # 這樣寫就是有
_LAST = rule(r"\b(?:or|nor)\s+(?:\w+\s*)?$", re.I)
_ENOUGH = rule(r"[,，、/]|\b(?:and|or|nor)\b|以及|及|和|或|跟|與", re.I)

# ── 只是提到 ──
#: 緊接在病名後面：檢查、用品、衛教，不是病；「中風險」「血尿酸」「天花板」「頭痛經常」是兩個詞剛好接在一起
_AFTER_NO = rule(r"\s*(?:病毒|鏈球菌)?\s*(?:表面|核心|[esc]\s*)?\s*(?:抗體|抗原)|\s*(?:virus\s+)?(?:surface\s+|core\s+|[esc]\s+)?(?:antibod|antigen)"
                       r"|\s*(?:consult|exposure|contact|colonization|tender|knock|percussion|risk|survey|work-?up|surveillance|prophylaxis|prevention|warning|(?:(?:special )?(?:clinic|education|unit))\b|特別?門?診)|\s*(?:接觸|暴露|敲痛|(?:症狀|警訊|徵兆)?衛教|預防|護理|照護|通報)|險|(?<=天花)[板粉]|(?<=[近遠]視)力|(?<=血尿)[酸素]|(?<=[抽驗]血尿)|(?<=氣喘)吁|(?<=[麻癢]疹)子|(?<=[頭胸腰背胃肩膝腿腳手頸肌節骨喉牙]痛經)|前(?:期|病變|兆|息肉)|(?:的)?(?:高危險群?|高風險群?|危險因子)|基因(?:檢測|檢查)|匿名?篩|匿名檢|意願書|同意書|[之的]家屬|不高|(?:肺炎)?(?:鏈|雙)?球菌疫苗|(?:症|病)?(?:志工|病友|護理師|個管師)|指[數標]|[自評]?量表|評估|控制測試|檢查(?!\s*[:：]?\s*(?:陽|異常|為|後|出|發現|結果|確))|\s*(?:vaccin|screen|疫苗|篩檢)"
                       r"|(?:/[A-Za-z]{2,6}){0,3}\s*(?:check\b|(?:亦|也|都|皆)?可用|(?:亦|也|都|皆)適用|不適用|不給付)|\s*(?:pending\b|panel\b|(?:的)?(?:藥膏|軟膏|藥水)|說明書|QFT|IGRA|quantiferon|T-?SPOT|support group|leaflet|handout|協會|病友會)|\s*(?:virus\s+)?(?:-?\s?\d+\.\d(?=\s*(?:$|[,;，]))|-\s?47|Ab|Ag|PCR|prep(?:aration)?|smear|serology|scraping|test(?:ing)?)\b"
                       r"|\s*(?:cream|ointment|soap|shampoo|remover|lotion|paint|patch(?:es)?(?= (?:use|apply)))\b|-like\b| like\b|樣", re.I)
#: 「HSV IgM」「mycoplasma IgG」是檢查；「atopic dermatitis IGA 2」是嚴重度、「urticaria IgE 300」是這個病的數值，前面的病還是有
_ANTIBODY, _INFECTION = rule(r"\s*(?:virus\s+)?Ig[MGAE]\b"), rule("[AB]|J1|U07")
#: 皮膚科的縮寫也是別的意思（LP 腰椎穿刺、PV 內診、AD 右耳）：這樣寫的時候不是病
_NOT_A_DISEASE = rule(r"\s*[:：]?\s*(?:normal|clear|intact|stable|controll?(?:ed)?\b|monitor|elevat|exam|bleed|discharge|spotting|(?:ir)?regular|spine|support|virus|bacteremia|fever|splash|acid\b|exposure|"
                            r"bid|tid|qid|qd|hs|gtt|drops?\b|正常|穩定)", re.I)
_MEDICINE = rule(r"\s*(?:lib\b|given|use[ds]?\b|meeting|SAHA|shunt|last time|refill|cream|wash|scrub|gel\b)", re.I)              # 「AD lib」「PN given」「AK SAHA cream」
#: 「refer RA」「consult DM」：說的是那一科
_REFER = rule(r"(?:\b(?:refer(?:red|ral)?|consult(?:ed|ation)?|sent?|send|transfer(?:red)?)|轉介?|會診|照會|轉診)\s*(?:back\s+)?(?:to\s+|with\s+)?(?:the\s+)?$", re.I)
#: 「switch BP drug」「check BP」：血壓
_PRESSURE = rule(r"\b(?:check|monitor|measure|high|low|home|elevated|control|switch|change|stop|recheck|follow)\s+$|(?:量|測|高|低)\s*$", re.I)
_PRESSURE_AFTER = rule(r"\s*(?:(?:for|due to|d/t)\s+(?:HTN|hypertension)|drugs?|diary|records?|logs?|meds?|medicines?|medications?|pills?|control|control藥|monitor\w*|up\b|down\b|high|low|\d|藥|偏高|偏低|高|低)", re.I)
DENIES = rule(r"(?:\b(?:no|not|without|denied|denies|w/o|less|decreased)\b|無(?!名)|沒有?|否認)[^,，;；]{0,20}$", re.I)
_OFFICE = rule(r"\s*(?:OPD|clinic|doctors?|dept|門診|科)\b|\s*(?:門診|科)", re.I)
_BLISTERS = rule(r"\bSJS\b|necroly|blister|bulla|Nikolsky|mucosal|SCORTEN|表皮|水泡|黏膜", re.I)
_CURRENT = rule(r"hot pack|\bIFC\b|\bPT\b|\bES\b|\bSWD\b|traction|ultrasound|exercise|modalit|stretch|熱敷|電療|牽引|復健|\bTENS (?:for|to|unit|therapy|x|\d)", re.I)
_DONE_TO = rule(r"\bs/p\s*$|\bdrops?\s*$", re.I)
_ROOM_AIR = rule(r"(?:SpO2|SaO2|O2 ?sat\w*|sat|\d\s*%)\W*(?:\d+\s*%?)?\s*(?:under|on|at)?\s*$", re.I)      # 「SpO2 98% RA」：room air
_CYCLE = rule(r"\b(?:irregular|regular|last|since|during|before|after)\s+$|月經\S{0,3}$", re.I)            # 「irregular MC」：月經
_VITALS = frozenset("BP BS BT BW HR PR RR VS PS AC PC MC IOP ICP CV CR GC GA LFT INR AU AS".split())           # 其他的「AD stable」「DLE stable」：病情穩定，還是有這個病
_STEADY = rule(r"\s*(?:stable|controll?ed|穩定)", re.I)
_SPELLED = rule(r"\s*(?:=|[(（])\s*([A-Za-z][A-Za-z\s+&/\-]{4,60})")
_SPELLED_BEFORE = rule(r"([A-Za-z][A-Za-z\s\-]{4,60})[(（]\s*$")
_DEVICE = rule(r"\s*(?:implant|placement|insertion|-?\s?(?:9|10)\b|code)", re.I)


_BIOLOGIC = rule(r"\s*(?:,\s*)?(?:(?:on|under|s/p|using)\s+(?:\w+(?:mab|cept|nib)|humira|enbrel|cosentyx|taltz|simponi|remicade|rinvoq|復邁|恩博)\b|(?:with|and)\s+(?:uveitis|sacroiliitis)|HLA)", re.I)
_HEART = rule(r"\s*(?:s/p\s+(?:AVR|TAVI|TAVR|valve)|with (?:AR|MR|LVH)\b)", re.I)
_CORONARY = rule(r"[\s,]*(?:s/p|post|status post|with (?:\w+ )?angina|\d.?(?:vessel|VD|V-?D)|(?:single|double|two|three|triple)[- ]vessel|II?I?-?VD|with (?:LM|LAD|stent)|on (?:aspirin|plavix|clopidogrel|DAPT|NTG))", re.I)


def heart(clause: str, start: int, end: int) -> bool:
    """AS 平常是僵直性脊椎炎；這樣寫的是主動脈瓣狹窄。"""
    return clause[start:end] == "AS" and bool(_HEART.match(clause, end) or re.search(r"\b(?:severe|critical|moderate|calcified)\s+$", clause[:start], re.I))


def followed(clause: str, start: int) -> bool:
    return bool(_FOLLOWED.search(clause[:start]))


def monitored(clause: str, start: int) -> bool:
    return bool(_MONITOR.search(clause[:start]))


def only_meaning(clause: str, start: int, end: int) -> str:
    """有好幾種意思的縮寫，後面的字已經說明是哪一種：「CAD s/p PCI」不是慢性光化性皮膚炎，「HS, Hurley II」是化膿性汗腺炎。"""
    if clause[start:end] == "CAD" and _CORONARY.match(clause, end):
        return "I25.10"
    if heart(clause, start, end):
        return "I35.0"
    if clause[start:end] == "AS" and _BIOLOGIC.match(clause, end):
        return "M45.9"
    return "L73.2" if clause[start:end] == "HS" and re.search(r"\bhurley\b|\bIHS4\b|\bdraining (?:tunnel|sinus)|\baxilla|\bgroin|腋下|鼠蹊|adalimumab|humira|發作", clause, re.I) else ""


def _initials(phrase: str) -> str:
    return "".join(word[0] for word in re.findall(r"[a-z]+", phrase.lower()) if word not in ("and", "of", "the", "in", "with"))


def spelled_out(clause: str, start: int, end: int) -> bool:
    """「RA (retinoic acid)」「benzoyl peroxide (BP)」：旁邊已經寫出全名，照全名認，不照縮寫認。"""
    letters = clause[start:end].lower()
    after, before = _SPELLED.match(clause, end), _SPELLED_BEFORE.search(clause[:start])
    return bool(after and _initials(after[1]).startswith(letters) or before and re.match(r"\s*[)）]", clause[end:]) and _initials(before[1]).endswith(letters))


def steady(clause: str, end: int) -> bool:
    return bool(_STEADY.match(clause, end))


#: 「refer GS for LC」「arrange LC」「s/p LC」是腹腔鏡膽囊切除，不是肝硬化
_OPERATION = rule(r"\b(?:for|arrange[ds]?|schedule[ds]?|elective|book(?:ed)?|plan(?:ned)?(?: for)?|s/p|status post|after|under(?:go|went)|received?|suggest(?:ed)?|perform(?:ed)?|on list)\s*[:：]?\s*$|(?:安排|排|做|行|接受|預約|建議)\s*$", re.I)


def abbreviation_of_something_else(clause: str, start: int, end: int) -> bool:
    if spelled_out(clause, start, end):
        return True
    if clause[start:end] == "LC" and (_OPERATION.search(clause[:start]) or re.match(r"\s*(?:s/p|done|on \d|today|tomorrow|suggest|advis|recommend|plan|schedul|arrang|next|術後|手術|建議)", clause[end:], re.I) or re.search(r"cholecyst|gall ?(?:bladder|stone)|\bGB\b|\bGS\b|膽", clause, re.I)):
        return True
    if end - start == 2 and (_REFER.search(clause[:start]) or _OFFICE.match(clause, end)):
        return True
    if clause[start:end] not in _VITALS and _STEADY.match(clause, end):
        return False
    if clause[start:end] == "BP" and (_PRESSURE.search(clause[:start]) or _PRESSURE_AFTER.match(clause, end)):
        return True
    if clause[start:end] == "TENS" and (_CURRENT.search(clause) or not _BLISTERS.search(clause)):         # 電療
        return True
    if clause[start:end] == "RA" and (_ROOM_AIR.search(clause[:start]) or re.match(r"\s*(?:SpO2|SaO2|sat\b|O2 sat)", clause[end:], re.I)) or clause[start:end] == "MC" and _CYCLE.search(clause[:start]):
        return True
    return bool(_NOT_A_DISEASE.match(clause, end) or _MEDICINE.match(clause, end) or clause[start:end] == "ICD" and _DEVICE.match(clause, end) or _DONE_TO.search(clause[:start]))


#: 醫囑、衛教、副作用：提到的病不是病人現在有的
_NOT_THE_PATIENT = rule(r"\bwatch(?:ing)?\s+(?:out|for)\b|(?m:^\s*(?:[-#*]\s*)?)watch\s+(?=[a-z])|留意|\b(?:culture|swab|smear|PCR|stain)\s+(?:for|to r/?o)\b|\bbeware\b|\bwarn(?:ed|ing)?\b|\b(?:may|might|could) (?:cause|develop|induce|result)|\b(?:side|adverse) effects?\b|\bSE (?:of|:)|\bSE:|\bif\b|\bin case of\b"
                              r"|\bscreen(?:ing|ed)?(?: test)? for\b|\bprophyla\w+ (?:for|against|of)\b|\bworr\w+ about\b|\bafraid of\b|\bconcern\w* about\b|\bfear of\b|\beducat\w+ (?:about|on)\b"
                              r"|\bvaccin\w*\s+(?:for|against)\b|\bvaccin\w*\s*[:：]|疫苗\s*[:：]|\b(?:leaflet|handout|pamphlet)s?\s*[:：]|衛教單\s*[:：]|\bexam(?:ination)?\s+for\b|\b(?:OPH|ophthal\w*|eye|fundus)\b[^,，;:：]{0,12}\bfor\b|(?:檢查|篩檢|抽血|檢驗|驗)\s*[:：]?\s*(?=(?:TB|結核|[BC]\s*型?肝|肝炎|H[BC]V|HIV|愛滋|RPR|梅毒|甲狀腺|糖尿|血糖|膽固醇))"
                              r"|\bIGRA for\b|\bs/e\b|\bexplain\w*\b|\brisks?\s*(?:of|for|[:：])|\bbefore\b[^,，;:：]{0,25}\bcheck\b|\bmimic\w*|(?<!skin )\b(?:check(?!\s*[:：])|screen|test(?:ed)? for)\b|\b(?:turn|progress|transform|develop)\w* (?:in)?to\b"
                              r"|衛教|說明|告知|提醒|注意(?!力)|小心|擔心|怕|減少|降低|\bto (?:reduce|prevent|avoid|minimi[sz]e)\b|如果|如有|若(?!干)|避免|預防|以防|以免|防止|同意書(?!已?[簽填]|[,，])|\bconsent\b(?!\s*(?:forms?\s*)?(?:for|signed|obtained|given|done|,))|禁忌|\bcontraindicat\w*|健保[^,，)）:：]{0,6}[:：]|健保\s*(?:有|不|沒有?)?給付|\b(?:aggravated|exacerbated|worsened|triggered) by\b|網路[^,，]{0,4}(?:查|看)|會(?:變|轉|演變)|可能會?(?:變|轉|演變|惡化)|轉變成|演變成|風險|機率|副作用|原本?(?:是)?用[於在來]|(?:是|可|能|會)用[於來]治?療?|適應症", re.I)
_TO_THE_END = rule(r"effect|s/?e\b|check|檢查|篩檢|抽血|驗|screen|test|risk|變|轉|風險|機率|副作用|同意書|consent|禁忌|contraindicat|健保", re.I)
_TELLS = rule(r"warn|explain|educat|避免|預防|防止|衛教|說明|告知|提醒", re.I)                      # 後面一整串都是在說明的；中間換了話題就看不出來
_WATCHES = rule(r"watch|beware", re.I)
_LISTS = rule(r"warn|explain|ed by|[:：]$", re.I)                                           # 逗號後面多半還是同一串
_THEN_THINK = rule(r"\s*(?:則|就|再|要|需|考慮|consider|then\b|may\b|will\b)", re.I)       # 「若長輩也癢, 考慮疥瘡一起治療」
_SUSPECTS = rule(r"r\s*/\s*o\b|\brule[\s-]?out\b|\bsusp|疑", re.I)
_LIST_ONLY = rule(r"(?:[\s,，、/&]|\b(?:and|or|possible|w/|skin)\b|和|或|及|與)*", re.I)
_TAUGHT = rule(r"\s*(?:衛教|(?:health |patient )?education)\s*[:：]", re.I)           # 整句都是衛教
_REACTION = rule(r"(?:[(（]|-+>|→|=|\b(?:causing|caused|induced|with|with a history of))\s*(?:severe\s+|mild\s+)?$", re.I)      # 「NSAID (angioedema)」：以前對藥的反應
#: 「used steroid for "eczema" from LMD」：別人說的、照著治過的
_TOLD = rule(r"\b(?:treated|told|diagnosed|used|as|for)\b[^\"“「,，;；]{0,40}[\"“「][^\"”」]*$", re.I)
#: 以前以為是、別家診所說是的：現在不一定是
_OPINION = rule(r"\b(?:previously|initially|formerly|originally|once|first|mis-?)\s*(?:been\s+)?(?:dx(?:ed)?|diagnosed|treated|thought|suspected|labell?ed)\b[^,，;；]{0,12}$"
                      r"|\b(?:treated|thought|labell?ed|mistaken)\s+(?:as|to be)\s+(?:an?\s+)?$|\bLMD\s*(?:dx(?:ed)?|said|diagnosed|told)[^,，;；]{0,12}$|\bself[- ]?(?:dx(?:ed)?|diagnos\w+)\s*(?:as|with|of|:)?\s*(?:an?\s+)?$"
                      r"|(?:當成|當作|當做|當|以為是?|覺得(?:可能)?是|(?:病人|患者|自己|病患)(?:認為|懷疑|猜測?)(?:可能)?是?|(?:曾|被)[經]?(?:被)?診斷[為是成]|誤診為?|誤認為?|(?:外院|診所|別家|之前|先前|他院|LMD|[一-鿿]{2,3}科)[^,，;；]{0,6}(?:說|診斷|認為)是?為?)\s*$"
                      r"|\b(?:patient|pt|he|she|mother|mom|father|wife|husband|family|parents?|google|internet|chatgpt|AI)\s+(?:himself |herself |also )?(?:thinks?|thought|believes?|believed|suspects?|suspected|considers?|says?|said|claims?|afraid|fears?)\b[^,，;；]{0,20}$"
                      r"|(?:google|chatgpt|(?<![A-Za-z])AI|網路上?|上網|網友|藥局|藥師|鄰居|朋友|家人)\s*(?:查到?|搜尋)?[^,，;；]{0,4}(?:說|認為|覺得|查到?|寫)(?:可能)?是?\s*$", re.I)
#: 「皮膚癌??, 其實是老人斑」「urticaria pigmentosa suspected but Darier neg」：前面懷疑的已經不算
_WRONG_CHART = rule(r"[(（]\s*(?:the\s+)?(?:patient|pt|he|she|family|病人|患者)\s*(?:denie[sd]|否認)\s*[)）]|\bper (?:old )?(?:chart|record)s? (?:is|was) (?:an? )?(?:error|wrong|mistake)|(?:是|為)[^,，;；]{0,4}(?:太太|先生|丈夫|妻子|媽媽|爸爸|父親|母親|哥哥|弟弟|姊姊|妹妹|兒子|女兒|家人|室友|同事|別人|他人)的|誤植|貼錯|複製錯|(?:copy|key)\s*錯|不是(?:這個|本)病人|\bwrong (?:chart|patient)\b|please ignore", re.I)
_COPIED = rule(r"\b(?:copied|copy|c/p)(?: from [^:：]{1,20})?\s*[:：]|(?:複製|舊病歷|前次病歷|他院病歷)[^:：,，]{0,6}[:：]", re.I)       # 從以前的病歷貼過來的
_MONITOR = rule(r"\bmonitor(?:ing)?\b[^,，;；]{0,40}$", re.I)                             # 「cyclosporine: monitor renal failure and hypertension」
_ACTUALLY = rule(r"其實是|實際上是|結果是|\bactually\b|\bturn(?:s|ed) out to be\b|\b(?:suspected|suspicious|likely) but\b", re.I)
_USED_FOR, _CLOSED = rule(r"[(（]\s*(?:for|indicated for|用於|治療)\s+(?:\w+\s+)?$", re.I), rule(r"\s*[)）]")          # 「Protopic (for atopic dermatitis)」說的是藥
#: 「(approved for RA, AD, AA)」「(also used in tinea)」：藥的適應症
_APPROVED = rule(r"(?:[(（][^()（）]*?\b(?:approved|indicated|licen[sc]ed|effective)\s+(?:in|for)|\balso\s+(?:used|approved|indicated|effective)\s+(?:in|for)|\bused\s+also\s+(?:in|for)|\boriginally\s+(?:used\s+|developed\s+|approved\s+)?for|\b(?:drugs?|medicines?|medications?|biologics?|agents?|藥)\s*(?:is |are )?(?:also )?used\s+(?:in|for|to treat))\b|\b(?:approved|licen[sc]ed)\s+for\b", re.I)
_INDICATED = rule(r"\bindicated\s+(?:in|for)\s+(?:\w+\s+)?$", re.I)
_KOH_NEGATIVE = rule(r"\s*[(（]?\s*KOH\s*:?\s*(?:[(（]\s*[-−–]\s*[)）]|[-−–](?!\w)|neg)", re.I)       # 「tinea capitis KOH(-)」
_IF_USED = rule(r"\s+if\s+(?:over|long|abus|un(?:treated|controlled)|not\b|use|stop|left\b)", re.I)
_MEDICINE_FOR = rule(r"\s*(?:的)?(?:用藥|的藥)\s*[)）]")
_FOLLOWED = rule(r"(?:\bf/u|追蹤|\bmonitor(?:ing)?|監測)\s*(?:for\s+)?$", re.I)                         # 處置欄的「f/u lymphoma」「眼科追蹤 retinopathy」
_ALLERGIC = rule(r"\b(?:drug\s+)?allerg(?:y|ies)(?:\s+(?:hx|history))?\s*:|\ballergic to\b|藥物過敏史?\s*[:：]|過敏史\s*[:：]?|過敏藥物\s*[:：]", re.I)
_COMMA, _COMMAS = rule(r"[,，]"), rule(r"[,，、]")

# ── 以前有 ──
#: 只得一次的病（感染、藥疹、開掉的癌症）：寫「以前」「2019 年」的不是現在有的
_ONCE = rule(r"B00\.0|B0[1-9](?!\.2)|B86|L0|A30|A46|A5[1-4]|L27|L5[01]|L42|C|D0|I21|I6[0-3]|A15|J1[0-8]|J2[01]|K2[5-7]|I26|I82|K63\.5|N17|N20|N39\.0|G45|O24\.4|I46|G0[0-4]|A49|M80|M48\.5|N87|U07|K3[5-7]|B1[5-9]|C4A|O0|O1[1-5]|O2[01]|O36\.4|O4[0-5]|O6|O7|T14\.91|N75|R87|@[abcdefgklmn]")
_MANY = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|several|many|some|[一二兩三四五六七八九十幾數多]+)"
_BEFORE = rule(rf"(?:\b(?:history of|h/o|hx of|previous(?:ly)?|(?<!since )last (?:year|month)|past|old|post|prior|remote|{_MANY}\s*(?:years?|yrs?)\s*ago)\b|曾|去年|上個月(?!開始|起)|以前|之前|[早前]年|年前|陳舊性?|舊的?|前一?胎|上一?胎|[前上]次)[^,，;；。]{{0,30}}$", re.I)
_LAST_YEAR = rule(rf"\s*(?:\w+\s+)?(?:(?<!since )last (?:year|month|winter|summer)|{_MANY}\s*(?:years?|yrs?)\s*ago|in childhood|as a child)\b", re.I)
_STILL = rule(r"\s*(?:for|x|×)\s*(?:about\s+|over\s+|more than\s+|>\s*)?(?:\d+|many|several)\s*\+?\s*(?:years?|yrs?|y|months?|mos?|wks?|weeks?|days?)\b|\s*多年", re.I)      # 「history of urticaria for 10 years」：到現在還有
_HISTORY_AFTER = rule(r"\s*(?:的)?病史|\s+(?:history|hx)\b", re.I)
_YEAR_BEFORE, _YEAR_AFTER = rule(r"(?<![\d/.\-])((?:19|20)\d\d)\s*年?\s*$"), rule(r"\s*[(（]?((?:19|20)\d\d)(?![\d/.\-])")      # 「2021 stroke」「ICH 2019」
_GOES_AWAY = rule(r"A5[4-6]|A74|B37\.[0148]|B58")               # 「口腔念珠菌治療後」
_GONE = rule(r"(?<!快)好了(?![一很許不多些])|(?:已|已經)?治療(?:後|完成|完畢)|(?<!partially )(?<!nearly )(?<!almost )(?<!not )(?<!yet )(?<!wound )\b(?:resolved(?!\s+(?:edema|oedema|shock|fever|pain|swelling|dyspnea|hypoxi\w+|AKI|delirium)\b)|healed|cured|recovered(?!\s+from\s+(?:ICU|shock|AKI|respiratory failure)\b)|subsided(?! partially)|all gone|cleared|clear now|no (?:local |tumou?r |biochemical |disease |evidence of (?:local |tumou?r |disease )?)?(?:recurrence|relapse|disease)(?! (?:progress|activity))|(?:without|w/o) (?:evidence of )?(?:local |tumou?r )?(?:recurrence|relapse)|NED|disease[- ]free|SVR|s/p polypectomy(?!,? (?:done )?today)|(?:fully |previously )?treated(?! (?:with|by|for|as)\b)|outgr(?:own|ew)|grew out of(?: it)?|s/p (?:complete )?(?:\d+ (?:months?|M) (?:of )?)?(?:(?:anti-?TB )?treatment|(?:HERZ|HREZ|HERZE|anti-?TB)(?: (?:Tx|therapy))?)|treatment completed|no evidence of recurrence|(?:already |all |completely |now )clear(?:ed)?(?: up)?|disappeared|gone)\b"
                   r"|痊癒|治癒|已癒|已好|已消|(?:無|沒有|未見?|無局部|沒有局部)(?:再)?復發", re.I)
_SOME_LEFT = rule(r"(?:\d+\s*/\s*\d+|\d+\s*%|\b(?:one|two|three|some|half|most(?:ly)?|partial(?:ly)?|others?|another|\d+ of \d+)|部分|大半|一半|有些|其他|另一[個顆處]|\d\s*[個顆處])\s*(?:(?:of (?:them|which|the) |is |are |was |were |has |have |been |already |lesions? |已經?))*$", re.I)
#: 「herpes zoster, fever subsided」：好了的是發燒，不是這個病
_SYMPTOM_GONE = rule(r"(?:\b(?:fever|itch\w*|pruritus|pain|swelling|edema|oedema|redness|erythema|heat|warmth|tenderness|discharge|oozing|symptoms?)\s+(?:(?:has|have|had|been|is|are|was|were|much|mostly|already|also|all|now)\s+)*|(?:發燒|燒|癢|痛|腫|紅)(?:已經?|都)?)$", re.I)
_STILL_LEFT = rule(r"\s*[,，]?\s*(?:(?:but|only|still|with)\s+)*(?:(?:one|two|three|\d+|some|a few|few|others?)\b[^,，]{0,20}\b(?:left|remain\w*|residual|persist\w*)|residual\b(?!\s*(?:PIH|PIE|PIPA|scar|hyper|hypo|pigment|erythema|mark|itch|pain))|(?:except|besides|apart from)\b|but\b[^,，]{0,20}\b(?:new|recur\w*|relaps\w*|came back)|(?:其餘|剩|還有|尚有|仍有)[^,，]{0,6}(?:[顆個處]|未)|除了|(?:但|又)[^,，]{0,6}(?:新|長|復發))", re.I)
_YEARS_AGO = rule(r"\b(?:in|s/p\s[^,，;；(（]{0,20}?)\s*(?:(19\d\d|20\d\d)(?![/.\-]\d)|childhood)|\b\d+\s*(?:years?|yrs?|y)\s*ago|[(（](20\d\d)", re.I)


_STROKE = rule("I6[0-3]")
_LENS, _REPLACED = rule("H2[56]"), rule(r"\b(?:s/p|post|after)\b.{0,20}\b(?:op|surgery|operation|IOL|phaco\w*|ECCE)\b|術後", re.I)


_REMOVED = rule(r"\bs/p\s+(?:\w+\s+)?(?:op|surgery|excision|removal|laser)\s+(?:for|of)\b", re.I)
_CURED = rule("A1[5-9]|A5[0-3]|B1[5-9]")                     # 做完一個療程就算好了的：結核、梅毒、C 型肝炎


_CONSUMED = rule(r"(?:可能|考慮|consider|possibly|possible)\s*(?:會|會有|再)?\s*(?:復發|反黑|惡化|留疤|留色素|切片|手術|切除|冷凍|雷射|照光|住院|轉診|停藥|換藥|加藥|減量|"
                       r"(?:skin |repeat(?:ed)? |punch |re-?)?(?:biopsy|bx|excision|recurrence|relapse|laser|cryotherapy|LN2|NBUVB|phototherapy|systemic \w+|refer\w*|admission|surgery|I&D|ILI|patch test|blood test|lab))[^,，]*[,，]", re.I)


class Doubt:
    """這一句話裡，哪個位置的病名是寫不確定的（r/o、vs、疑似、suspected…）。"""

    def __init__(self, clause: str, terms: Sequence[Term]) -> None:
        self._clause = clause
        self._against, self._first = bool(_VERSUS.search(clause)), _UNSURE.search(clause)
        self._either = {(a, b) for n, (a, b, _entry) in enumerate(terms) for m in (n - 1, n + 1)
                        if 0 <= m < len(terms) and _OR.fullmatch(clause[min(b, terms[m][1]):max(a, terms[m][0])])}      # 「eczema or psoriasis」

        for n, (_a, b, _entry) in enumerate(terms):                                            # 「EM / EN?」：問號說的是兩個
            while n and _QUESTION.match(clause, b) and _SLASH.fullmatch(clause[terms[n - 1][1]:terms[n][0]]):
                n -= 1
                self._either.add((terms[n][0], terms[n][1]))

    def at(self, start: int, end: int) -> bool:
        clause, first = self._clause, self._first
        if first is not None and first.start() < start and (turn := next(iter(_ACTUALLY.finditer(clause, first.start(), start)), None)):       # 「皮膚癌??, 其實是老人斑」
            first = _UNSURE.search(clause, turn.end())
        while first is not None and first.start() < start and (over := _CONSUMED.match(clause, first.start(), start)) and over.end() < start:      # 「可能復發, 蟹足腫」「考慮切片, 乾癬」：懷疑的是逗號前面那件事
            first = _UNSURE.search(clause, over.end())
        before, against = first is not None and first.start() < start, self._against
        if (before or against) and _FOR.search(clause[:start]):
            mark = next(iter(reversed(list(_UNSURE.finditer(clause, 0, start)))), None)
            between = clause[mark.end():start] if mark else ""
            if not mark or re.search(r"\w\s+for\b", between) and not re.match(r"r|sus", mark[0], re.I):       # 「consider UVB for vitiligo」：考慮的是治療
                before = against = False
        if before and first and _KNOWN.search(clause[first.end():start]) and not _NOT_KNOWN.match(clause, first.end()):
            before = False
        after = _UNSURE_AFTER.match(clause, end) and not _RULED_OUT.match(clause, end)
        return bool(against or before or after or _QUESTION.match(clause, end) or (start, end) in self._either)


class _Clause(NamedTuple):
    text: str
    terms: Sequence[Term]

    def after(self, n: int) -> int:
        return self.terms[n + 1][0] if n + 1 < len(self.terms) else len(self.text)

    def next_mark(self, at: int, marks: re.Pattern[str], limit: int) -> int:
        """`at` 後面第一個標點在哪裡；沒有就是 `limit`。"""
        return min(next((m.start() for m in marks.finditer(self.text) if m.start() > at), limit), limit)

    def within(self, sign: re.Match[str]) -> bool:
        """這幾個字是病名自己的一部分（「無汗症」「非酒精性脂肪肝炎」「媽媽手」）。"""
        return any(start <= sign.start() < end for start, end, _entry in self.terms)

    def but(self, at: int) -> int:
        return next((m.start() for m in _BUT.finditer(self.text, at)), len(self.text))

    def bare(self, n: int, stop: int) -> bool:
        """病名後面到下一個逗號為止沒有別的說明（「HTN for 10 years」有）。"""
        start, end, _entry = self.terms[n]
        rest = self.text[end:min(self.after(n), stop)]
        return bool(_BARE.fullmatch(_ENOUGH.split(rest)[0])) and not _PLUS.match(rest) and not _HAS.search(self.text[start:end])

    def chain(self, n: int) -> list[int]:
        """用斜線接在一起、到這一個為止的整串。"""
        run = [n]
        while run[0] and _SLASH.fullmatch(self.text[self.terms[run[0] - 1][1]:self.terms[run[0]][0]]):
            run.insert(0, run[0] - 1)
        return run


def refused(clause: str, terms: Sequence[Term], this_year: int) -> dict[int, str]:
    """哪幾個診斷寫的是沒有（DENIED）、家人的、以前的、看不出來（DOUBTFUL）、不算；沒列到的是有。"""
    c, states = _Clause(clause, terms), {}
    _said_no(c, states)
    _said_no_to_the_end(c, states)
    _only_mentioned(c, states)
    _long_ago(c, states, this_year)
    _looked_for(c, states)
    _marked(c, states)
    return states


#: 「非感染性葡萄膜炎」「非結石性膽囊炎」：說的是哪一種，病還是有
_ANOTHER_KIND = rule(r"非[一-鿿]{1,12}?(?:[性型期症]|引起|導致|所致|相關)[之的]?")


def _another_kind(c: _Clause, sign: re.Match[str], states: dict[int, str]) -> bool:
    """「非」說的是病名前面的那幾個字：病列出來問，那幾個字裡的病（結石）不算。病名緊接在「非」後面的（非紅斑性狼瘡）是沒有。"""
    stop = next((at for at in (m.end() for m in _kinds_from(c.text, sign.start())) if any(start in (at - 1, at) for start, _end, _entry in c.terms)), 0)        # 「性葡萄膜炎」：病名有時從「性」算起
    if not stop or any(start == sign.end() and end >= stop for start, end, _entry in c.terms):
        return False
    for n, (start, end, _entry) in enumerate(c.terms):
        if sign.start() <= start and end <= stop:
            states.setdefault(n, SKIP)
        elif start in (stop - 1, stop):
            states.setdefault(n, DOUBTFUL)
    return True


def _kinds_from(text: str, at: int) -> Iterable[re.Match[str]]:
    """從這個「非」開始，每一種可能的斷法（「非化膿性」「非化膿性乳腺炎症」）。"""
    for end in range(at + 3, min(at + 18, len(text)) + 1):
        if m := _ANOTHER_KIND.fullmatch(text, at, end):
            yield m


def _said_no(c: _Clause, states: dict[int, str]) -> None:
    """no、沒有：到逗號為止；「no DM, HBV/HCV」逗號後面還是同一串時一起算。"""
    signs, lists = [sign for sign in _NOT_TO_COMMA.finditer(c.text) if not c.within(sign)], []
    for sign in signs:
        if sign[0] == "非" and _another_kind(c, sign, states):
            continue
        state = SKIP if _ONLY_AVOID.match(sign[0]) else DENIED
        limit = c.but(sign.end())
        stop = c.next_mark(sign.end(), _COMMAS, limit)
        inside = [n for n, (start, _end, _entry) in enumerate(c.terms) if sign.start() <= start < stop]
        for n in inside:
            states.setdefault(n, state)
        if state is DENIED and not inside:
            _no_to_or(c, sign, stop, limit, states)
        if state is DENIED and inside and not re.match("not|rather|instead|不是|並非|不像|less|un", sign[0], re.I):       # 「not scabies, eczema」
            lists.append((sign, inside, stop, limit))
    for sign, inside, stop, limit in lists:
        others, at = "", sign.end()
        for n in inside:
            others, at = others + c.text[at:c.terms[n][0]], c.terms[n][1]
        if not _BARE.fullmatch(others + c.text[at:stop]):               # 「no fever, HTN」：前面不是一串病名，後面的照常算有
            continue
        run, whole = [], False
        for n in range(inside[-1] + 1, len(c.terms)):
            if c.terms[n][0] >= limit or not _JOINED.fullmatch(c.text[c.terms[n - 1][1]:c.terms[n][0]]) or not c.bare(n, limit):
                break
            run.append(n)
            whole = bool(_BARE.fullmatch(c.text[c.terms[n][1]:limit]))
        for n in run:
            states.setdefault(n, DENIED if whole and len(signs) == 1 and not c.terms[n][2].skin else DOUBTFUL)     # 前面每一個都自己寫了 no，這一個沒寫：看不出來


#: 「no fever, chills, 」：病名前面的症狀，一項最多三個字
_PLAIN_LIST = rule(r"(?:\s*[,，]?\s*[A-Za-z][A-Za-z\-]*(?:\s+[A-Za-z\-]+){0,2})?\s*(?:[,，]\s*[A-Za-z][A-Za-z\-]*(?:\s+[A-Za-z\-]+){0,2}\s*)*[,，]\s*", re.I)
_OR_LAST = rule(r"\s*[,，]\s*(?:or|nor)\s+", re.I)


def _no_to_or(c: _Clause, sign: re.Match[str], stop: int, limit: int, states: dict[int, str]) -> None:
    """「no fever, melanoma, or BCC」：最後用 or 接起來的，整串都是沒有。"""
    first = next((n for n, (start, _end, _entry) in enumerate(c.terms) if start >= stop), None)
    if first is None or c.terms[first][0] >= limit or sign[0].lower() not in ("no", "without", "w/o", "not") or not _PLAIN_LIST.fullmatch(c.text[sign.end():c.terms[first][0]]):
        return
    last = first
    while last + 1 < len(c.terms) and c.terms[last + 1][0] < limit and _JOINED.fullmatch(between := c.text[c.terms[last][1]:c.terms[last + 1][0]]):
        last += 1
        if _OR_LAST.fullmatch(between):
            for n in range(first, last + 1):
                states.setdefault(n, DENIED)
            return


def _said_no_to_the_end(c: _Clause, states: dict[int, str]) -> None:
    """否認、家族史：到這一句結束（或「但是」）為止。"""
    starts = {start for start, _end, _entry in c.terms}
    kin = [m for start in starts if (m := _KIN.search(c.text[:start]))]
    for sign in [*(sign for sign in _NOT_TO_END.finditer(c.text) if not c.within(sign)), *kin]:
        if re.match("ruled|.*排除", sign[0], re.I) and (_ENDS.match(c.text, sign.end()) or any(_WAS.fullmatch(c.text[end:sign.start()]) for _start, end, _entry in c.terms if end <= sign.start())):
            continue                                                    # 「melanoma ruled out by pathology, junctional nevus」說的是前面那一個
        if c.text[:sign.start()].rstrip()[-1:] in ("(", "（") and re.match(r"\s*[)）]", c.text[sign.end():]):
            continue                                                    # 「DM (denied), HTN」只說前面那一個
        state = FAMILY if _FAMILY.match(sign[0]) else DENIED
        limit = c.but(sign.end())
        if state is DENIED and (again := _STILL_HAS.search(c.text, sign.end(), limit)):
            limit = again.start()
        maybe = m.start() if state is DENIED and (m := _MAYBE_HAS.search(c.text, sign.end(), limit)) else limit
        comma = c.next_mark(sign.end(), _COMMAS, limit)
        for n, (start, _end, _entry) in enumerate(c.terms):
            if maybe <= start < limit:
                states.setdefault(n, DOUBTFUL)
            elif sign.start() <= start < limit:
                if state is FAMILY and start >= comma and not _LISTED.search(sign[0]) and not any(sign.start() <= other[0] < comma for other in c.terms):
                    if not _entry.skin or _entry.code[0] in "CD":       # 「mother died at 40, breast cancer」
                        states.setdefault(n, DOUBTFUL)
                    continue                                            # 「同住看護也癢, burrow (+), scabies」逗號後面是病人自己的
                chained = bool(_LAST.search(c.text[:start]) or " or " in c.text[start:_end])                # 「denied A, B or C under D」
                states.setdefault(n, state if start < comma or state is FAMILY or chained or c.bare(n, limit) else DOUBTFUL)


_LISTED = rule(r"history|hx|家族|[:：(]", re.I)
_ENDS, _WAS = rule(r"\s*(?:$|[,，;；.。)）]|by\b|→|->)", re.I), rule(r"\s*(?:(?:is|was|has|have|been|be|suspicion)\s*)*", re.I)
_NEXT_ONE = rule(r"\s*[,，]\s*(?:(?:is|was|seems)\s+)?(?:(?:less|un)[ ]?likely|excluded|ruled out)\s*$", re.I)       # 「favor LP, less likely lupus」說的是後面那一個


def _only_mentioned(c: _Clause, states: dict[int, str]) -> None:
    """衛教、副作用、藥物過敏史裡提到的病。"""
    allergic, copied = _ALLERGIC.search(c.text), _COPIED.search(c.text)
    for n, (start, _end, _entry) in enumerate(c.terms):
        if _TAUGHT.match(c.text) or _WRONG_CHART.search(c.text, _end) or allergic and allergic.end() <= start and _REACTION.search(c.text[:start]):
            states[n] = SKIP
        elif not states.get(n) and (_ACTUALLY.search(c.text, _end) or _USED_FOR.search(c.text[:start]) and _CLOSED.match(c.text, _end) or _MEDICINE_FOR.match(c.text, _end)):
            states[n] = DOUBTFUL
        elif not states.get(n) and (_TOLD.search(c.text[:start]) or _OPINION.search(c.text[:start]) or copied and copied.end() <= start):
            states[n] = TOLD
        if not states.get(n) and re.match("B3[5-7]", _entry.code) and _KOH_NEGATIVE.match(c.text, _end):
            states[n] = DOUBTFUL
        if states.get(n) != FAMILY and _IF_USED.match(c.text, _end):       # 「steroid acne if overused」
            states[n] = SKIP
        elif not states.get(n) and _INDICATED.search(c.text[:start]):
            states[n] = DOUBTFUL
    for sign in _APPROVED.finditer(c.text):
        stop = next((m.start() for m in re.finditer(r"[)）]", c.text) if m.start() >= sign.end()), len(c.text))
        states.update({n: SKIP for n, (start, _end, _entry) in enumerate(c.terms) if sign.end() <= start < stop and states.get(n) != FAMILY})
    for signs, marks in ((_NOT_THE_PATIENT, _COMMA), (_ALLERGIC, re.compile(r"[,，、]"))):
        for sign in signs.finditer(c.text):
            stop = len(c.text) if _TO_THE_END.search(sign[0]) else c.next_mark(sign.end(), marks, len(c.text))
            if re.match("若|如|if", sign[0], re.I) and _THEN_THINK.match(c.text, stop + 1):
                stop = len(c.text)
            for n, (start, _end, _entry) in enumerate(c.terms):
                if (sign.end() if signs is _NOT_THE_PATIENT else sign.start()) <= start < stop and states.get(n) != FAMILY:
                    states[n] = "" if signs is _NOT_THE_PATIENT and _SUSPECTS.search(c.text[sign.end():start]) else SKIP
            if stop < len(c.text) and _WATCHES.match(sign[0]):          # 「watch for hepatitis, pancytopenia」：後面別科的病也是要注意的
                for n, (start, _end, entry) in enumerate(c.terms):
                    if start >= stop and not states.get(n):
                        states[n] = DOUBTFUL if entry.skin else SKIP
                continue
            told = [end for start, end, _entry in c.terms if sign.end() <= start < stop]
            if stop < len(c.text) and (told and _TELLS.search(sign[0]) or _LISTS.match(sign[0]) or _LISTS.search(sign[0]) or sign[0] == "注意" and re.match(r"\s*[:：]|(?=[^,，]*$)", c.text[sign.end():]) or told and sign[0] == "注意"):       # 「提醒勿抓, 結節性癢疹」逗號後面是診斷
                at = max(told, default=stop)
                for n, (start, end, _entry) in enumerate(c.terms):
                    if start >= stop and states.get(n) != FAMILY:
                        states[n] = SKIP if len(c.text[at:start].split()) < 4 or _LIST_ONLY.fullmatch(c.text[at:start]) else DOUBTFUL
                        at = end


#: 「HRCT for ILD」「PES to evaluate esophagitis」：為了看有沒有才做的檢查，不是已經診斷
_TO_LOOK = rule(r"\b(?:HRCT|CT|CTA|MRI|MRA|PET(?:-?CT)?|sono(?:graphy)?|ultrasound|echo(?:cardiography)?|X-?ray|CXR|KUB|IVP|EGD|PES|UGI|colonoscopy|sigmoidoscopy|panendoscopy|bronchoscopy|cystoscopy|NCV|EMG|EEG|PSG|BMD|DEXA|angiography|lab|blood test|work-?up|survey|screen(?:ing)?)"
                      r"\s+(?:for|to (?:evaluate|assess|look for|check(?: for)?|detect|survey|exclude|see))\s+(?:possible |any |suspected |occult |the )?$", re.I)


def _looked_for(c: _Clause, states: dict[int, str]) -> None:
    for n, (start, _end, _entry) in enumerate(c.terms):
        if not states.get(n) and _TO_LOOK.search(c.text[:start]):
            states[n] = DOUBTFUL


def _long_ago(c: _Clause, states: dict[int, str], this_year: int) -> None:
    """已經好了、好幾年前的：列出來讓醫師決定。"""
    for n, (start, end, entry) in enumerate(c.terms):
        if states.get(n):
            continue
        rest = c.text[end:c.next_mark(end - 1, _COMMAS, len(c.text)) if _STROKE.match(entry.code) else c.after(n)]          # 「CVA with R hemiplegia 2 yrs ago」
        if _LENS.match(entry.code) and (_REPLACED.search(rest) or _DONE_TO.search(c.text[:start])):       # 白內障開完了
            states[n] = PAST
        gone, ago = _GONE.search(rest), _YEARS_AGO.search(rest)
        if gone and re.search("treat|治療", gone[0]) and not (_CURED.match(entry.code) or "treatment" not in gone[0] and _GOES_AWAY.match(entry.code)):      # 「psoriasis s/p treatment」還是有
            gone = None
        if gone and _SYMPTOM_GONE.search(rest[:gone.start()]):
            gone = None
        if gone and (_SOME_LEFT.search(rest[:gone.start()]) or _STILL_LEFT.match(c.text, end + gone.end())):              # 「warts x 5/6 cleared」「one residual AK, one healed」：還有
            gone = None
        if gone and (n + 1 == len(c.terms) or rest[gone.end():].strip()):          # 「resolved acne」的 resolved 說的是下一個
            states[n] = PAST
        elif _REMOVED.search(c.text[:start]) and ago and int(ago[1] or ago[2] or 0) < this_year:           # 「s/p op for lipoma 5 years ago」
            states[n] = PAST
        elif _ONCE.match(entry.code) and not _STILL.match(c.text, end) and (_LAST_YEAR.match(c.text, end) or _BEFORE.search(c.text[c.terms[n - 1][1] if n else 0:start]) or _HISTORY_AFTER.match(c.text, end)
                                          or ago and int(ago[1] or ago[2] or 0) < this_year
                                          or any(int(year[1]) < this_year for year in (_YEAR_BEFORE.search(c.text[:start]), _YEAR_AFTER.match(c.text, end)) if year)):
            states[n] = PAST


_RELATIVE = rule(r"\s*[(（]\s*(?:父|母|爸|媽|兄|哥|弟|姊|妹|兒|女兒|祖|外公|外婆|夫|妻|先生|太太|father|mother|brother|sister|son|daughter|husband|wife)"
                       r"|\s+in\s+(?:(?:his|her|the|pt'?s?|patient'?s?)\s+)?(?:grand)?(?:father|mother|brother|sister|son|daughter|husband|wife|aunt|uncle|cousin|parents?)\b|\s*(?:family h(?:istory|x)\b|家族史)", re.I)
_ALL_NEGATIVE = rule(r"(?:\s*(?:[/,，、&+]\s*(?:and\s+)?|and\s+)(?!all\b|both\b)[A-Za-z][A-Za-z\-]{1,9})*\s*(?:篩檢|篩檢為|檢查|抽血|都|皆|均|全|:|：|\b(?:all|both|are|were|is|was|tests?|serology|screen(?:ing|ed)?|results?)\b|\s)*\s*(?:陰性|neg(?:ative)?\b|non-?reactive\b|\(\s*[-−–]\s*\))", re.I)
#: 「DM, HTN, CKD: all denied」：說的是前面整串
_ALL_NO = rule(r"\s*[:：]?\s*(?:(?:were|are|was|is)\s+)?(?:\b(?:all|both)\b|皆|均|都|全部?)\s*(?:為|是|were|are|:|：)?\s*(?:(?:neg(?:ative)?|denied|none|nil|no)\b|無|沒有|陰性|否認|[(（]\s*[-−–]\s*[)）]|[-−–](?=\s*(?:[,;，;]|$)))", re.I)
#: 一串寫完才用冒號說沒有
_ALL_AT_ONCE = rule(r"\s*[:：]", re.I)
_LAST_AND, _SAID_NO = rule(r"\s*(?:\b(?:and|or)\b|和|及|與|或)\s*", re.I), rule(r"\s*(?:(?:are|were)\s+)?(?:denied|否認)", re.I)
_GERMS = rule("A1[5-9]|A5[0-3]|B1[5-9]|B2[04]|Z21")


def _marked(c: _Clause, states: dict[int, str]) -> None:
    """緊接在病名後面的 (+)、(-)、negative，還有「HBV 抗體」這種不算病的。"""
    for n, (start, end, _entry) in enumerate(c.terms):
        if (place := _PLACE.match(c.text, end)) and place.end() <= c.after(n) and sites.from_english(place[0].lower()):
            end = place.end()                                           # 「BCC of the nose(-)」
        elif c.text[end:end + 1] in ("症", "病", "變"):
            end += 1
        if _RELATIVE.match(c.text, end):                                # 「DM(父)」「breast cancer family history」
            states[n] = FAMILY
            continue
        if _GERMS.match(_entry.code) and _ALL_NEGATIVE.match(c.text, end):        # 「HIV/RPR 篩檢陰性」：一個陰性說的是整串
            states[n] = DENIED
            continue
        if _ALL_NO.match(c.text, end):
            one = n
            while states.get(one) != FAMILY and not _PLUS.match(c.text, c.terms[one][1]):
                states[one] = DENIED
                if not one or not _JOINED.fullmatch(c.text[c.terms[one - 1][1]:c.terms[one][0]]):
                    break
                one -= 1
            continue
        if _AFTER_NO.match(c.text, end) or c.text[:start].endswith("抗") and c.text[end:].lstrip("症病").startswith("藥") or _INFECTION.match(_entry.code) and _ANTIBODY.match(c.text, end):
            states[n] = SKIP
            one = n                                                     # 「TB QFT, HBV, HCV screening」：前面幾個也是要驗的
            while one and _GERMS.match(c.terms[one][2].code) and _GERMS.match(c.terms[one - 1][2].code) and _JOINED.fullmatch(c.text[c.terms[one - 1][1]:c.terms[one][0]]):
                one -= 1
                states[one] = SKIP
        run = c.chain(n)
        if (marks := _MARKS.match(c.text, end)) and len(each := re.findall(r"[+\-−–]", marks[1])) == len(run):
            states.update({one: "" if mark == "+" else DENIED for one, mark in zip(run, each, strict=True) if states.get(one) != FAMILY})
        elif states.get(n) == FAMILY:                                   # 「FHx: psoriasis (+)」：有的是家人
            continue
        elif _PLUS.match(c.text, end):
            states[n] = ""
        elif _MINUS.match(c.text, end) and not (n + 1 < len(c.terms) and _NEXT_ONE.fullmatch(c.text[end:c.terms[n + 1][0]])):
            for one in reversed(run):                                   # 「DM/HTN(-)」是整串都沒有；自己有寫的除外
                if one != n and (_PLUS.match(c.text, c.terms[one][1]) or _MINUS.match(c.text, c.terms[one][1])):
                    break
                states[one] = DENIED
            _listed_before(c, states, run[0], end)


def _listed_before(c: _Clause, states: dict[int, str], first: int, end: int) -> None:
    """「DM, HTN, CAD: denied」「psoriasis and urticaria denied」：前面自己沒寫有沒有的，也是同一串。皮膚病看不出來，列出來問。"""
    for one in range(first - 1, -1, -1):
        between = c.text[c.terms[one][1]:c.terms[one + 1][0]]
        joined = _JOINED.fullmatch(between) and "." not in between and (_ALL_AT_ONCE.match(c.text, end) or _LAST_AND.fullmatch(between) and _SAID_NO.match(c.text, end))
        if not joined or states.get(one) or _PLUS.match(c.text, c.terms[one][1]) or _MINUS.match(c.text, c.terms[one][1]):
            break
        states[one] = DOUBTFUL if c.terms[one][2].skin else DENIED


def plain_items(text: str) -> str:
    """「1、乾癬 2、濕疹」「1）」「(1)」「#1」的編號換成「1.」「1)」：後面的規則只要認這兩種。長度不變。"""
    for first, each, mark in _WRAPPED:              # 「BCC #2 nose」「縫線 (2) nylon」不是編號：同一份裡要有一項從 1 開始
        if first.search(text):
            text = each.sub(lambda m, mark=mark: f"{m[1]}{mark}".rjust(len(m[0])), text)
    return _OTHER_MARKS.sub(lambda m: m[1] + ("." if m[2] == "、" else ")"), text)


def without_item_numbers(text: str) -> str:
    """編號的數字換成一樣長的空白，位置不變。"""
    return _ITEM.sub(lambda m: (m[1] or m[2] or "").ljust(len(m[0])), text)
