"""病歷裡看起來像病名、其實不是的字：平常的英文、檢查值、藥名、量表、疫苗。

`WORDS`：不可以當成拼錯的病名去改的字（candidate 不是 candida）。從各科論文摘要的四萬五千個字裡，
把會被改掉的全部跑過一次挑出來的（2026-12-30）。
`plain`：旁邊的字說明了不是病的縮寫、病名，換成不會認錯的寫法。只換這幾個字，其他的不動。
"""
from __future__ import annotations

import re

from .quick import change, rule

WORDS = frozenset(
    "tabular frailty recurrence systematic inhibitory weighted interosseous relapsed article candidate candidates candidacy statin statins variance supportive treat treats liner polymorphism staged staging variability islander "
    "serologic constricted regulated peripherally implementation colony integral sensitized lived demographic demographics money repaired neurally photon perforator perforators laterally thrombolysis thrombolytic centered centred "
    "typically transfusional woman america spline spine selected select selects selecting selection selective selectively selector selectin withdraws withdrawn alkaloids changed performed performs perform melatonin continual odontoid instance "
    "postoperatively proliferator injure injurie connected ineffective strip strips stripped digitalis acetonide irrigation irrigated neurotoxic validation anteriorly medially posteriorly followed inspection germany relation "
    "mechanics mechanic indeterminant distraction affection doubled phenomena repressive occupation spontaneously lesional formication prosecution persistently conditional speckle adenoides formulation "
    "chang brand angeles inducer stride thermophilic dysbiosis rubbery noncutaneous abnormity pododermatitis infecting nostalgia phenotypic multiplexed prostrate platysma medline readmission readmitted portable "
    "proinflammatory tenon splinting peroral cognition grainy betle centra petrolatum contracting multiplied classifier planetary longitudinally poisson liners removable generic original printed responsible graded "
    "subcutaneously cellulite parentally bradykinin erythropoiesis coexpression associates associative finer inflated acquire cased clause commonly compile constructed displayed formatting inherit inspect invocation literal "
    "locale multiply pickling produce produces simplest specifier specifies traverse inferred compassion medialis contactin distributional surge twister venus artefact auditor auditors augments beige bordering changer "
    "clarification clarified collide compounded conceal conclusion contacted contacting contradicting defeats digitally dispense dispensed distributing dominate doubtfully filer followup format geographical glossary graduated "
    "graduation imitation incarnation insanely inset insufficiently kicking lessons liked liking limiter loosen median metal negatively ordinarily painted pants parenthetical periodical "
    "nothing wording seeking resection positron scoring score convulsive grading committee excluded additive reversed grafting linkage stenting stent sparing serious intradural sealing "
    "marihuana splines transformer slapped determined probation enhancer glutamic prevent preventing prevents charles migrant migrate migrated damaged storing cycling counselling cultured suction squared drooling florida "
    "winging emergence intrarenal diagnose spitting rearing sharing heading heterogeneous flexibility optimal expander controller homogeneous blockade trochlea habitation polished reducer resolves crowned deviates "
    "lactated sitting inertial intracellular remained billion curtain eyelash started blinding alberta intraorbital fireman insolation scratchy thinning bonding argentina consent coastal lighting washing bending propelled "
    "fallout continue ireland impeding ranging identifier invented deleted looking possibly replace discharged enhance pakistan improve complicate dextran clutter addition browser clauses cleared continues defines describe "
    "describes desired duplicate handled listing modifies pointer released replaces reserved carries carried carry".split())

_SCALE = r"(?:scale|inventory|questionnaire|checklist|量表|問卷)"
_TOOL = r"(?:scale|inventory|questionnaire|checklist|screening tool|scoring index|control test|severity index|activity index|quality of life index)"
#: 換掉以後的字不可以讓前後的字變成別的病，也不可以把別的病名切斷
_ROWS = tuple((rule(pattern, flags), new) for pattern, new, flags in (
    # 儀器、手術方式
    (r"\bbi-?polar(?=\s+(?:\w+\s+)?(?:electro\w*|cauter\w*|coagulat\w*|diatherm\w*|forceps|TUR\w*|resection|vapori[sz]\w*|enucleation|electrod\w*|RF\b|radio-?frequency|energy|sealer|sealing|plasma|probe|lead))", "electric", 2),
    (r"\b[Ss]elects?\b", "choose", 0),                         # 「SeLECTS」是一種癲癇
    # 藥名、檢查值
    (r"(?<=\d)(\s?)mCi\b", r"\1units", 0),
    (r"\b(?:GLP-?\s?1|GIP/GLP-?\s?1|TPO)\s?-?\s?RAs?\b", "agonist drug", 0),
    (r"\b(?:IDC|I\.D\.C\.)(?=\s*(?:removal|removed|insert\w*|in situ|change[ds]?|care|training|clamp\w*|\d+\s?Fr|Fr\b|\d+\s?cc|拔除|更換|放置|留置))|(?<=\bon )IDC\b|(?<=\bkeep )IDC\b|(?<=\bremove )IDC\b|(?<=\bwith )IDC(?=\s+in\b)|(?<=[拔換放])IDC", "urinary tube", 0),
    (r"\bCKD-\s?EPI\b", "kidney formula", 0), (r"\bRAI(?=\s*(?:\d|ablation|therapy|treatment|uptake|scan|dose|remnant|\())|(?<=s/p )RAI\b|\bI-?\s?131(?=\s*(?:\d|ablation|therapy))", "radioiodine", 0),
    (r"\bPAC(?=\s*(?:/\s?PRA|/\s?DRC|[:：=]|\d+(?:\.\d+)?\s*(?:ng|pg|pmol)|level))", "aldosterone level", 0),
    (r"\bMPA(?=\s*(?:\d+(?:\.\d+)?\s*(?:mg|g)\b|bid|qd|q12h|BID|level|\(?\s*[Mm]yfortic))", "mycophenolate", 0),
    (r"\bCAP(?=\s*[:：=]?\s*\d{3}\b(?:\s*dB)?|\s*(?:score|value)\s*[:：]?\s*\d)", "attenuation", 0), (r"\bSCC(?=\s*(?:[:：=]\s*)?\d+(?:\.\d+)?\s*(?:ng|ug|μg))", "tumor marker", 0),
    (r"\bPSA(?=\s*(?:levels?|values?|density|velocity|screen\w*|normal|WNL|正常))|(?<=\bfree )PSA\b|(?<=\bserum )PSA\b|(?<=\btotal )PSA\b|(?<=\bcheck )PSA\b|(?<=\brecheck )PSA\b", "prostate antigen", 0),
    (r"\bLP(?=\s+(?:done|performed|for CSF|CSF|showed|arranged|refused|opening pressure|under local|procedure))|(?<=\bs/p )LP\b|(?<=\brefuse )LP\b|(?<=\brefused )LP\b|(?<=\bpost-)LP(?= headache)|\bLP(?=\s*[:：]\s*(?:CSF|WBC|OP\b|clear))", "lumbar puncture", 0),
    (r"\b(\d+(?:\s?-\s?\d+)?\s?)pads?(?=\s*(?:/|per|a|each|every|used|daily|qd|天|日))", r"\1gauze", 2),
    (r"\bUC(?=\s*[:：]?\s*(?:no growth|grew|growth|\d+\s?\^|>\s?\d|mixed|contaminat))|\bU/C(?=\s*[:：])", "urine culture", 2),
    (r"\bPSS(?=\s*(?:score|[:：=]?\s*\d))", "stress score", 0), (r"\bPAO\b", "hip osteotomy", 0), (r"\bDR\.(?=\s+[A-Z])", "Dr.", 0), (r"\bRTA(?=\s+accident)", "traffic", 0), (r"\bCUP(?=\s+of\b)", "cup", 0),
    (r"\bED(?=\s*(?:->|→|=>|visit|referral|to ward))", "emergency room", 0), (r"\bNS(?=\s*(?:\d+\s*(?:ml|cc|L)\b|irrigation|wet|gauze))|(?<=\bwith )NS(?=\s*(?:$|[,.;\n]))", "saline", 8), (r"\bDME(?=\s+(?:order|rental|equipment))", "equipment", 0),
    (r"\bTTP(?=\s*[:：]?\s*\d+(?:\.\d+)?\s*(?:mo|months?)\b)", "time", 0), (r"\bGC(?=\s*(?:[xX]\s?\d|C\d))", "chemotherapy", 0), (r"\bFLAG-\s?IDA\b", "chemotherapy", 0),
    (r"\bCKD\s*,?\s*(?:stage\s*|st\.?\s*|G)?(?:5|V)(?=[\s,，/(]*(?:(?:on|under|with|s/p)\s+)?(?:regular\s+|maintenance\s+|chronic\s+)?(?:H/?D|PD|CAPD|APD|CCPD|hemodialysis|dialysis|洗腎|透析)(?![A-Za-z]))", "ESRD", 2),      # 要長期透析的第五期是 N18.6
    (r"\bsusp\.(?=\s*[A-Za-z一-鿿])", "suspect", 2),
    (r"非肝硬化(?=門脈)", "非肝硬化性", 0),
    # 希臘字母、度數、中間有連字號的人名、寫抗體的皮肌炎
    (r"[βΒ]-?\s?(?=thal)", "beta ", 0), (r"[αΑ]-?\s?(?=thal)", "alpha ", 0), (r"[βΒ]型?(?=(?:重度|重型|輕型|輕度)?(?:海洋性|地中海))", "乙型", 0), (r"[αΑ]型?(?=(?:重度|重型|輕型|輕度)?(?:海洋性|地中海))", "甲型", 0),
    (r"(?<![\d.])1\s?°\s*(?=(?:AV|A-V|atrioventricular)\b)", "1st degree ", 0), (r"(?<![\d.])2\s?°\s*(?=(?:AV|A-V|atrioventricular)\b)", "2nd degree ", 0), (r"(?<![\d.])3\s?°\s*(?=(?:AV|A-V|atrioventricular)\b)", "3rd degree ", 0),
    (r"(史[蒂帝]文[斯生]氏?|史蒂芬斯?|吉蘭|格林|沃爾?夫|斯特奇|[巴帕]金森|亨諾|福克斯)[-‐‑–‧·](?=[一-鿿])", r"\1", 0),
    (r"\b(?:anti-?\s?)?MDA-?\s?5(?:\s?\(\+\)|\s?\+|[- ](?:positive|associated|related))?\s+(?:CA?DM|DM|dermatomyositis)\s*(?:with|\+|and|complicated (?:by|with)|,)\s*(?:RP-?\s?ILD|rapidly progressive (?:ILD|interstitial lung disease)|ILD|interstitial lung disease)\b", "dermatopolymyositis, unspecified with respiratory involvement", 2),
    (r"\b(?:anti-?\s?)?MDA-?\s?5(?:\s?\(\+\)|\s?\+|[- ](?:positive|associated|related))?\s+(?:CA?DM|DM)\b", "dermatomyositis", 0),
    (r"\bRF\s?(?:\(\+\)|\+|[- ]?positive)[,\s]+(?=(?:RA|rheumatoid arthritis)\b)", "seropositive ", 0), (r"\bsequelae? (?:of|from|after) (?:an? |old )*(?:cerebral|brain|ischemic) infarct(?:ion)?s?\b", "sequelae of stroke", 2),
    # 一整串才是一個病名：HELLP、MELAS、PFAPA
    (r"\bha?emolysis,? elevated liver enzymes,?(?: and)? low platelets?(?: count)?(?: syndrome)?(?:\s*[(（]HELLP[)）])?", "HELLP syndrome", 2),
    (r"\bmitochondrial (?:myopathy, |encephalomyopathy, |encephalopathy, )+(?:lactic acidosis,?(?: and)? stroke-?like episodes)(?:\s*[(（]MELAS[)）])?|粒線體腦肌病變[、,，]?乳酸中毒[與及、和]類中風(?:發作)?症候群", "MELAS", 2),
    (r"\bperiodic fever,? aphthous stomatitis,? pharyngitis,?(?: and)? (?:cervical )?adenitis(?: syndrome)?(?:\s*[(（]PFAPA[)）])?", "PFAPA syndrome", 2),
    (r"\bcontact dermatitis((?: (?:due )?to [a-z][a-z -]{2,30})?), (allergic|irritant)(?=\s*(?:$|[\n,;.(]))", r"\2 contact dermatitis\1", 2), (r"\bdruginduced\b", "drug-induced", 2),
    (r"\bC/S\s*(?=[:：])", "culture", 0),
    (r"\bcutaneous (?:SCC|squamous cell carcinoma)s? of (?:the )?head and neck\b", "cutaneous SCC", 2),
    # 「previous dx: herpes zoster」：以前的診斷，不是這一次的
    (r"\b(?:previous|prior|past|former|old)\s+(?:dx|diagnos[ie]s)\s*[:：]\s*", "history of ", 2), (r"(?:以前|先前|之前|過去)的?診斷\s*[:：]\s*", "history of ", 0),
    # 同樣的縮寫、同樣的字，在這裡不是那個病
    (r"\b[Aa]ges(?=\s*:?\s*\d)", "aged", 0), (r"\bchondroitin\b", "supplement", 2), (r"\bIDC(?=,\s*(?:HD|PD|CAPD|Foley)\b)", "foley", 0),
    (r"\bPAC(?=\s*\d+(?:\.\d+)?\s*(?:$|[,;\n]))", "aldosterone", 8), (r"\bHF(?=[ -]?(?:dialy[sz]er|HD\b)|\s*[:：]\s*high)", "high flux", 0),
    (r"(?:腎臟?|肝臟?|心臟|肺臟?|骨髓|器官)移植(?:等候|等待|候補)(?:名單|中|者)?", "等候名單", 0), (r"\bMN(?=\s*\d+\s*(?:am|pm)\b|\s*NPO)", "midnight", 2), (r"\bSAT(?=[,/、\s]+(?:VAT|area)\b)", "fat", 0),
    (r"\bbladder irrigation\b", "washout", 2), (r"\bTB(?=\s*[:：]\s*(?:QFT|IGRA|T-?SPOT))", "test", 0), (r"(?:僵直性脊椎炎|痛風|失智症|阿茲海默症|乳癌|卵巢癌)(?:的)?基因(?!突變)", "基因", 0), (r"(?:補血|貧血)針", "針劑", 0),
    (r"\bBNC(?=\s*(?:remov\w*|change|revision|拔))", "catheter", 0), (r"\bIL-?\s?\d+R?\s?-?\s?RA\b", "receptor drug", 0), (r"\b((?:Fi|Sp|Sa)O2[^\n,;]{0,12}?)\bRA\b", r"\1room air", 0),
    (r"\bMPA(?=\s*\((?:Provera|[Ff]arlutal))|(?<=\bon )MPA\b", "drug", 0), (r"\bGN(?=\s*(?:bacter\w*|rods?|bacilli|coverage|sepsis|infection|cocci|diplococci|菌)\b)", "gram-negative", 0),
    (r"\bGBM(?=\s*(?:thick\w*|thin\w*|\d+\s*nm|deposit\w*|splitting|duplication))", "basement membrane", 0), (r"\bCLE(?=\s*(?:C\d|M\d|<|\())|(?<=PES: )CLE\b", "columnar esophagus", 0),
    (r"\bDM(?=[,\s(]*(?:anti-?\s?)?(?:MDA-?\s?5|Jo-?\s?1|Mi-?\s?2|TIF-?1\w*|NXP-?\s?2|SAE|PL-?\s?(?:7|12)|ARS)\s*(?:\(\+\)|\+|pos))|(?<=\bPM or )DM\b", "dermatomyositis", 0), (r"\bPM(?= or dermatomyositis)", "polymyositis", 0),
    (r"\bPV(?=\s*(?:flow|patent|patency|diameter|velocity|invasion|thromb\w*)\b)", "portal vein", 2), (r"\bAVN(?=\s*(?:block\w*|ablat\w*|re-?entr\w*)\b)", "AV node", 0), (r"\bCTs(?=\s*(?:reviewed|showed|scan))", "scans", 0),
    (r"雙胞胎(?=(?:姊姊|姐姐|妹妹|哥哥|弟弟|兄弟|姊妹|手足)(?!輸血))", "", 0), (r"\b(?:MCDA|DCDA|MCMA|DD|MD) twins?(?=[^\n,;]{0,12}\b(?:years? old|y/o))", "", 0), (r"停經後(?=骨質疏鬆)", "", 0), (r"(?<!男)(?<!女)性發育遲緩", "青春期發育遲緩", 0),
    (r"\b(?:vaginal )?(?:bleeding|spotting) after menopause\b", "postmenopausal bleeding", 2), (r"([一-鿿]{2,10}[病症炎癌瘤])病史(?=[，,、 ]*(?:目前|現在|現)(?:已?無|沒有))", r"history of \1", 0),
    # 病人要注意什麼、什麼情形要回來：不是現在有的
    (r"\b(?:back to|return to|come back to|visit|go to|RTC|return|come back)\s*(?:the\s+)?(?:ER|ED|OPD|clinic|hospital)?\s*(?:early|earlier|soon|immediately|at once)?\s*if\b[^\n.。;；]*", " ", 2),
    (r"[^\n.。;；，,]{2,50}\bif any\b[^\n.。;；]*", " ", 2), (r"(?:教導|衛教|指導)[^\n,，;；。、]{0,14}(?:處理|預防|注意事項|照護|照顧|辨識)", "衛教", 0),
    # 前一胎的事、前面寫過的事：不是這一次的
    (r"前一?胎[^\n,，;；。]{0,6}(?:唐氏|畸形|染色體|先天|異常)[^\n,，;；。]{0,10}", "前一胎", 0), (r"[^\n,，;；。.]{3,40}\b(?:in|during|with) (?:the |her )?(?:previous|prior|last) pregnancy\b", "前一胎", 2),
    (r"(?m)^(\s*(?:(?:\d+[.)]|Imp:|Dx:|A:)\s*)?)([^\n,，;；]{3,40}), (?:history of|hx of|by history)[ \t]*$", r"\1history of \2", 2),
    # 換一種寫法，意思一樣
    (r"次發性(?=[一-鿿])", "續發性", 0), (r"\blupus with nephritis\b", "lupus nephritis", 2), (r"\b((?:dc|lc)?SSc|systemic sclerosis|scleroderma) with (?:ILD|interstitial lung disease)\b", "systemic sclerosis with lung involvement", 2),
    (r"\b(?:SjS|SS|Sj[oö]gren(?:'?s)?(?: syndrome)?) with (?:ILD|interstitial lung disease)\b", "Sjogren syndrome with lung involvement", 2),
    (r"\b(?:DM|T2DM) with periodontitis\b", "diabetic periodontitis", 2), (r"\b(?:DM|T2DM) with (?:third|3rd) nerve palsy\b", "diabetic third nerve palsy", 2), (r"糖尿病自律神經病變", "diabetic autonomic neuropathy", 0),
    (r"\b(?:DM|T2DM) with (?:ED|erectile dysfunction)\b", "diabetic erectile dysfunction", 0), (r"\bC3\s?GN\b", "C3 glomerulonephritis", 0), (r"(?<=esophagus with )LGD\b", "low grade dysplasia", 2),
    (r"\bAML[,，]?\s*(?:\(\s*)?(?:FAB\s*)?M3\b\)?", "APL", 0), (r"\bdel\s?\(5q\)\s*MDS\b|\bMDS\s*(?:with |[,(]\s*)(?:isolated\s+)?del\s?\(5q\)\)?", "5q minus syndrome", 0),
    (r"\b((?:right|left|bil\.?|bilateral|Rt\.?|Lt\.?|R't|L't|R|L)\s+)?(MCA|ICA|ACA|PCA|basilar artery|vertebral artery|VA|BA) (?:stenosis|occlusion|severe stenosis) with (?:acute |recent )?infarct(?:ion|s)?\b", r"\1\2 infarction", 2),
    (r"\bacute infarct(?:ion)? due to ((?:right|left|Rt\.?|Lt\.?|R't|L't|R|L)\s+)?(MCA|ICA|ACA|PCA|basilar artery|vertebral artery) (?:stenosis|occlusion)\b", r"\1\2 infarction", 2),
    (r"([左右]側?)?(?:大腦中動脈|中大腦動脈)(?:嚴重)?(?:狹窄|阻塞)[併合及與]+(?:急性)?腦?梗塞", lambda m: f"{ {'左': 'left ', '右': 'right '}.get((m[1] or ' ')[0], '')}MCA infarction", 0),
    (r"([左右]側?)?內頸動脈(?:嚴重)?(?:狹窄|阻塞)[併合及與]+(?:急性)?腦?梗塞", lambda m: f"{ {'左': 'left ', '右': 'right '}.get((m[1] or ' ')[0], '')}ICA infarction", 0),
    (r"\bs/p (?:KT|kidney transplant(?:ation)?|renal transplant(?:ation)?)[,，]?\s*(?:with )?(?:ABMR|TCMR|(?:acute |chronic |cellular |antibody[- ]mediated )*rejection)\b|\b(?:kidney|renal) transplant(?:ation)?[,，]\s*(?:with )?(?:acute |chronic |cellular |antibody[- ]mediated )*rejection\b", "kidney transplant rejection", 2),
    # 台灣的精神科照手冊寫的順序
    (r"目前為?(躁|鬱|輕躁)症發作", lambda m: f"current episode {'manic' if m[1] == '躁' else 'hypomanic' if m[1] == '輕躁' else 'depressed'}", 0), (r"(?:[，,、]\s*)?(?:併有|伴有|伴隨|合併)精神病性?特徵", "，有精神病症狀", 0), (r"(?<=severe )with psychotic features\b", "with psychotic symptoms", 2),
    (r"\bbipolar (?:I )?disorder[,，] (manic|depressive|depressed|hypomanic) (?:phase|episode)\b", lambda m: f"bipolar disorder, current episode {'depressed' if m[1].lower()[0] == 'd' else m[1].lower()}", 2),
    (r"躁鬱症[，,、 ]*(躁|鬱|輕躁)期", lambda m: f"bipolar disorder, current episode {'manic' if m[1] == '躁' else 'hypomanic' if m[1] == '輕躁' else 'depressed'}", 0), (r"大轉子(?=壓瘡|褥瘡|壓力性損傷)", "髖部", 0), (r"\bdeep dermal burn", "2nd degree burn", 2),
    (r"\btype\s?([12])\s?(?=diabet|DM\b)", r"type \1 ", 2), (r"(?<=[膝肩肘髖踝腕])關節(?=疼痛|僵硬|積水)", "", 0),
    (r"適應障礙症?[，,]?(?:伴隨|伴有|合併)混合焦慮[及與和]憂鬱情緒", "adjustment disorder with mixed anxiety and depressed mood", 0), (r"(?<=adjustment disorder with mixed )anxious and depressed mood", "anxiety and depressed mood", 2),
    (r"[,，]?\s*\b(?:no|without|w/o)\s+(?:major |other |internal )*organ involvement\b", "", 2),
    (r"\babsent breast[,，]?\s*\(?(left|right|bilateral)\)?", r"acquired absence of \1 breast", 2), (r"\b(?:neonatal |newborn )?jaundice[,，]?\s*(?:(?:due|related) to )?breast[- ]?milk(?: related)?\b", "breast milk jaundice", 2),
    (r"\bpost-?partum routine (?:check(?:-?\s?up)?|visit|exam(?:ination)?|f/u|follow-?up)\b", "routine postpartum follow-up", 2), (r"\bsedative[-/ ](?:or )?hypnotics?\s*(?:[(（][A-Za-z ,/]{3,30}[)）]\s*)?(?=dependence)", "sedative ", 2),
    (r"\b(?:GGO|ground[- ]?glass) nodule\b(?!s)", "GGN", 2), (r"[,，]\s*(?:conscious(?:ness)?|consciousness level)\s+(?:has |was |is )?(?:recovered|regained|clear(?:ed)?)\b|[,，]\s*意識(?:已)?(?:經)?(?:恢復|清醒)", "", 2),
    (r"(?<=[Bb]ladder cancer) [(（](?:N?MIBC)[,，]\s*", " (", 0),
    (r"(?:(?:高燒|發燒|血便|黑便|吐血|咳血|呼吸困難|很喘|嘔吐|劇痛|腹痛|頭痛|胸痛|惡化|加劇|不適|紅腫|流膿|出血)[、/]?){1,4}回診(?!追蹤)", "", 0),                   # 什麼時候要提早回來
    # 沒說是哪一種昏迷：三種代碼不一樣，要問；不能當成沒有併發症的糖尿病
    (r"(?:\btype\s?(?:1|I)|\bT1|第\s?[一1]\s?型)\s?(?:DM|diabet(?:es(?: mellitus)?|ic)|糖尿病)\s*(?:with|w/|and|c|合併|併|伴有?)?\s*(?:coma\b|昏迷)", "第一型糖尿病昏迷", 2),
    (r"(?:\btype\s?(?:1|I)|\bT1|第\s?[一1]\s?型)\s?(?:DM|diabet(?:es(?: mellitus)?|ic)|糖尿病)\s*(?:with|w/|and|c|合併|併|伴有?)?\s*(?:hypogly?ca?emic coma\b|低血糖性?昏迷)", "第一型diabetic hypoglycemic coma", 2),
    (r"(?:(?:\btype\s?(?:2|II)|\bT2|第\s?[二2]\s?型)\s?|\b(?=[A-Za-z])|(?=糖))(?:DM|diabet(?:es(?: mellitus)?|ic)|糖尿病)\s*(?:with|w/|and|c|合併|併|伴有?)\s*(?:coma\b|昏迷)", "diabetic coma", 2),
    (r"(?:(?:\btype\s?(?:2|II)|\bT2|第\s?[二2]\s?型)\s?|\b(?=[A-Za-z])|(?=糖))(?:DM|diabet(?:es(?: mellitus)?|ic)|糖尿病)\s*(?:with|w/|and|,|合併|併|伴有?)?\s*(?:hypogly?ca?emic coma\b|低血糖性?昏迷)", "diabetic hypoglycemic coma", 2),
    # 細菌：先換成縮寫，再看是不是帶菌
    (r"\b(?:methicillin|oxacillin)[- ]resistant\s+(?:S\.?|Staph\w*\.?)\s*aureus(?:\s*[(（]MRSA[)）])?", "MRSA", 2), (r"\b(?:methicillin|oxacillin)[- ](?:susceptible|sensitive)\s+(?:S\.?|Staph\w*\.?)\s*aureus(?:\s*[(（]MSSA[)）])?", "MSSA", 2),
    (r"\bMRSA(?:\s*\(\+\))?\s*(?:nasal\s+|nose\s+|skin\s+)*(?:carriers?|carriage|coloni[sz]\w*|decoloni[sz]\w*|帶[原菌]者?|移生)(?:\s+state)?|\b(?:coloni[sz](?:ed|ation) (?:with|by|of)|carriers? of|carriage of) MRSA\b", "MRSA carrier", 0),
    # 等著換器官、評估要不要換：不是已經換了
    (r"(?:等待|等候|評估|排)(?:做|接受)?(?:腎臟?|肝臟?|心臟?|肺臟?|骨髓|幹細胞|器官)移植", "等候名單", 0),
    (r"\b(?:await\w*|waiting (?:list )?for|(?:evaluat\w+|assess\w*|work-?up|candidate|candidacy|listed|list) for)\s+(?:an?\s+)?(?:(?:deceased|living)[- ]donor )?(?:kidney|renal|liver|heart|lung|bone marrow|stem cell|organ|pancreas) transplant\w*", "waiting list", 2),
    (r"\b(?:kidney|renal|liver|heart|lung|bone marrow|stem cell|organ|pancreas) transplant\w*(?=\s+(?:candidate|evaluation|work-?up|waiting|waitlist|assessment|list\b))", "waiting list", 2),
    # 好幾種疫苗連著寫：「麻疹腮腺炎德國麻疹疫苗」（一種一種的「hepatitis B vaccine」本來就認得）
    (r"(?:(?:帶狀[疱皰]疹|水痘|麻疹|腮腺炎|德國麻疹|流行?性?感冒|流感|[ABＡＢ]型肝炎|[AB]肝|子宮頸癌|人類乳突病毒|新冠肺炎|新冠病毒|新冠|肺炎鏈球菌|肺炎雙球菌|(?<!新冠)肺炎|狂犬病|破傷風|白喉|百日咳|登革熱|猴痘|日本腦炎|腦膜炎雙球菌|腦膜炎|傷寒|小兒麻痺|結核|輪狀病毒|天花)[、,，及和與/]?){2,8}+(?:混合|結合|重組|減毒|活性|多醣體?|不活化)*疫苗", "流感疫苗", 0),
    # 量表、評估工具：「hospital anxiety and depression scale」。「psoriasis, scale(+)」是皮屑
    (r"\b(?:hospital |geriatric |generali[sz]ed |patient |self-?rating |state-trait |beck(?:'s)? |hamilton |zung |edinburgh |postnatal |postpartum |center for epidemiologic studies )*(?:anxiety|depression|mania|suicide|dementia|panic|autism|insomnia|delirium|pain|fatigue|sleepiness)"
     rf"(?:\s+(?:and|&)\s+(?:anxiety|depression))?(?:\s+(?:disorder|symptoms?|severity|rating|screening|assessment|7-item|\d+))*\s+{_SCALE}", "questionnaire", 2),
    (rf"\b(?:hyperhidrosis disease severity scale|psoriasis epidemiology screening tool|vitiligo area scoring index|score for toxic epidermal necrolysis|(?:urticaria|angioedema|asthma|rhinitis) (?:control|activity) (?:test|score|questionnaire)|(?:chronic urticaria|eczema|psoriasis|acne|vitiligo|melasma|rosacea|alopecia|hidradenitis|scar|dermatology|skindex)[\w ]{{0,30}}?\s{_TOOL})\b", "questionnaire", 2),
    (r"(?:憂鬱|焦慮|失眠|失智|自殺|躁症|疼痛|疲倦|嗜睡|譫妄|壓力|蕁麻疹(?:控制|活性)?|氣喘控制|濕疹|乾癬|皮膚病)症?(?:與|及|和)?(?:憂鬱|焦慮)?(?:症狀|嚴重度|生活品質|自評|篩檢|評估|程度|控制)*(?:量表|測驗|問卷)", "問卷", 0),
    # 抗體、細胞、實驗
    (r"\banti-?\s?GBM(?=\s*(?:\(\s*Goodpasture|disease|GN\b|nephritis|glomerulonephritis|syndrome))(?:\s*(?:disease|GN\b|nephritis|glomerulonephritis|syndrome))?", "Goodpasture syndrome", 2), (r"\banti-?\s?GBM\b(?:\s*(?:Ab|antibod\w+))?", "autoantibody", 2),
    (r"\bleuk[ae]*mia inhibitory factor\b", "cytokine", 2), (r"\bkeloid(?=\s+(?:fibroblasts?|cells?|tissue culture)\b)", "scar", 2),
    # 皮肌炎寫成 PM/DM；「HTN/DM」「PM/DM/HTN」不算
    (r"(?<![/\w])(?:PM\s?/\s?DM|DM\s?/\s?PM)(?![/\w])", "dermatopolymyositis", 0),
))
_WORTH = rule(r"回診|coma\b|昏迷|organ involvement|absent breast|jaundice|routine|hypnotic|GGO|ground|consciou|意識|MIBC|type\s?[12]|關節(?:疼|僵|積)|躁鬱症|大轉子|dermal burn|性發育|[Aa]ges|chondroitin|HF|等候|等待|候補|MN|SAT|irrigation|TB|基因|貧血針|補血針|BNC|IL-?\s?\d|FiO2|SpO2|SaO2|GN|CLE|PV|AVN|CTs|twin|雙胞胎|停經後|menopause|病史|if|教導|衛教|指導|前一?胎|pregnancy|, (?:history|hx|by history)|次發性|lupus|SSc|sclero|Sj|SS|with|糖尿病自律|AML|del\s?\(|infarct|梗塞|rejection|MR|症發作|精神病|bipolar|適應障礙|head and neck|C/S|(?:previous|prior|past|former|old)\s+d|診斷|contact dermatitis|druginduced|RF|sequela|lysis, |mitochondrial|粒線體|periodic fever|[αβΑΒ°‐‑–‧·]|[一-鿿]-[一-鿿]|MDA|polar|susp|非肝硬化|CKD|cillin|MRSA|PSS|PAO|DR\.|RTA|CUP|ED|NS|DME|TTP|GC|FLAG|select|mCi|RA|IDC|EPI|RAI|131|PAC|MPA|CAP|SCC|PSA|LP|pad|U/?C|移植|transplant|疫苗|scale|inventory|questionnaire|checklist|tool|index|test|score|necrolysis|量表|測驗|問卷|GBM|inhibitory|keloid|DM", 2)


#: 索引式的倒裝寫法：「arthritis, psoriatic」。後面那個字自己不是病名才放進來（「acne, rosacea」是兩個病）
_TURNED = {noun: frozenset(kinds.split(" / ")) for noun, kinds in {
    "alopecia": "totalis / universalis / androgenetic / androgenic / cicatricial / traction", "angioedema": "hereditary", "anemia": "iron deficiency / pernicious / aplastic / megaloblastic / sickle cell / hemolytic",
    "arthritis": "psoriatic / rheumatoid / gouty / septic / juvenile idiopathic / reactive", "asthma": "cough variant / exercise-induced", "bronchitis": "acute / chronic", "bursitis": "olecranon / prepatellar / trochanteric",
    "cellulitis": "orbital / eosinophilic / periorbital", "cheilitis": "actinic / angular", "conjunctivitis": "allergic / bacterial / viral / vernal", "cyst": "epidermal / pilonidal / ganglion / sebaceous",
    "dermatitis": "herpetiformis / seborrheic / atopic / perioral / stasis / nummular / irritant contact / allergic contact / exfoliative", "eczema": "nummular / dyshidrotic / asteatotic / atopic / stasis / seborrheic",
    "fasciitis": "eosinophilic / plantar / necrotizing", "folliculitis": "decalvans / eosinophilic", "granuloma": "annulare / pyogenic / faciale", "hyperpigmentation": "postinflammatory / post-inflammatory",
    "keratosis": "seborrheic / actinic / pilaris", "lichen": "planus / sclerosus / nitidus / striatus / simplex chronicus", "nevus": "blue / sebaceous / epidermal", "neuralgia": "trigeminal / postherpetic",
    "pemphigoid": "bullous / cicatricial", "pemphigus": "vulgaris / foliaceus / paraneoplastic", "pityriasis": "rosea / versicolor / alba / rubra pilaris", "porphyria": "cutanea tarda / acute intermittent",
    "prurigo": "nodular / nodularis", "psoriasis": "pustular / guttate / erythrodermic", "purpura": "thrombotic thrombocytopenic / idiopathic thrombocytopenic", "sarcoma": "kaposi / kaposi's", "scleroderma": "localized / linear",
    "tinea": "pedis / corporis / cruris / capitis / unguium / versicolor / faciei / manuum / incognito", "urticaria": "cold / cold-induced / cold induced / heat-induced / heat induced / solar / cholinergic / chronic / chronic spontaneous / aquagenic / delayed pressure / heat",
    "vasculitis": "leukocytoclastic / urticarial / cryoglobulinemic", "rosacea": "ocular", "syphilis": "latent / secondary",
}.items()}
_INVERTED = rule(r"\b(?P<noun>" + "|".join(_TURNED) + r"),[^\S\n]+(?P<kind>" + "|".join(sorted({kind for kinds in _TURNED.values() for kind in kinds}, key=len, reverse=True))
                 + r")(?=[^\S\n]*(?:$|[\n,;.(]|\b(?:with|of|on|both|bil\w*|left|right|under|s/p|f/u)\b))", re.I)


def _turned(m: re.Match[str]) -> str:
    noun, kind = m["noun"].lower(), m["kind"].lower()
    if kind not in _TURNED[noun]:
        return m[0]
    return f"{m['noun']} {m['kind']}" if noun in ("lichen", "pityriasis", "tinea", "pemphigus") and kind != "paraneoplastic" or kind.endswith(("tarda", "nodularis", "annulare", "faciale", "herpetiformis", "totalis", "universalis", "decalvans", "pilaris")) else f"{m['kind']} {m['noun']}"


def plain(text: str) -> str:
    if ", " in text:
        text = _INVERTED.sub(_turned, text)
    return change(_ROWS, text) if _WORTH.search(text) else text
