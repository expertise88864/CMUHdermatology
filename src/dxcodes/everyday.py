"""病歷裡看起來像病名、其實不是的字：平常的英文、檢查值、藥名、量表、疫苗。

`WORDS`：不可以當成拼錯的病名去改的字（candidate 不是 candida）。從各科論文摘要的四萬五千個字裡，
把會被改掉的全部跑過一次挑出來的（2026-12-30）。
`plain`：旁邊的字說明了不是病的縮寫、病名，換成不會認錯的寫法。只換這幾個字，其他的不動。
"""
from __future__ import annotations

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
_WORTH = rule(r"polar|susp|非肝硬化|CKD|cillin|MRSA|PSS|PAO|DR\.|RTA|CUP|ED|NS|DME|TTP|GC|FLAG|select|mCi|RA|IDC|EPI|RAI|131|PAC|MPA|CAP|SCC|PSA|LP|pad|U/?C|移植|transplant|疫苗|scale|inventory|questionnaire|checklist|tool|index|test|score|necrolysis|量表|測驗|問卷|GBM|inhibitory|keloid|DM", 2)


def plain(text: str) -> str:
    return change(_ROWS, text) if _WORTH.search(text) else text
